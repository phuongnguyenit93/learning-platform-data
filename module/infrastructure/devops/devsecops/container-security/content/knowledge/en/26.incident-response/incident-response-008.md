# Revoking Tokens, Rotating Secrets, and Blocking Affected Images

## Lesson Objectives and Scope

Within the **`DEVSECOPS_CONTAINER_SECURITY`** module, protecting containers does not end when an image is scanned with Trivy/Grype, an SBOM is generated, the artifact is signed, Linux privileges are restricted, and Kubernetes policies are applied. When **a token is suspected leaked, a secret is abused, or an image is tampered with/poisoned**, the incident response (IR) team must **stop ongoing abuse** while preserving evidence, sustaining essential services, and recovering from trusted sources.

This lesson focuses on three closely coupled actions that **cannot substitute for one another**:

1. **Revoking or restricting token/identity permissions:** curbing an attacker's ability to use bearer tokens, refresh tokens, service accounts, OIDC federation, cloud sessions, or registry credentials. Revocation mechanics depend on **the credential type and verifying system**.
2. **Rotating secrets:** generating new values, distributing them to exact consumers, confirming usability, disabling old values, and verifying no leaked copies remain; executed in an order tailored to risk and availability.
3. **Blocking affected images:** identifying the artifact's **immutable digest**, blocking release/admission/pulls, handling running Pods, and replacing with verified artifacts. Removing tags or deleting artifacts from a registry **does not automatically stop running containers**.

**Expected outcomes:** Learners can author an IR runbook with owners/approvals, map blast radius across identity–secret–image–workload, choose revoke-first vs. rotate-first by risk, distinguish bound vs. legacy Kubernetes ServiceAccount tokens and registry pull secrets, design image digest denylists and verified recovery, and produce test evidence showing **old credential fails, new credential succeeds, affected image denied, clean image admitted** without using real tokens/secrets in labs.

> **Safety and ownership:** Never unilaterally revoke accounts, delete Kubernetes Secrets/ServiceAccounts, alter admission policies, isolate nodes, delete images, or restart workloads on shared clusters without approval from the **IR commander, identity/registry/platform owners, and SRE**. High-risk commands are presented as *change plans/pseudocode*; hands-on exercises use only synthetic data or authorized metadata reads. Credential names and values in this lesson are **synthetic and non-functional**.

## 1. Connecting Investigation to Containment Actions

### 1.1. Why "Change Password" or "Delete Image" Does Not End an Incident

A leaked bearer token may already have been copied outside the Pod; updating a Kubernetes Secret does not necessarily block the old token at the verifying server. A malicious image already pulled and running can remain cached on nodes even if the registry deletes its tag. A fresh Pod running a clean image can still inherit **overly broad ServiceAccount RBAC**, cloud identities, or old credentials sitting in app memory. All three remediation streams must work together:

```mermaid
flowchart TD
    D[Detection: suspected credential/image compromise] --> E[Preserve evidence & identify scope]
    E --> I[Identity/token containment]
    E --> S[Secret/key rotation]
    E --> M[Image digest/release containment]
    I --> V[Verify old token cannot authorize]
    S --> W[Verify new secret distributed and old value rejected]
    M --> X[Verify blocked digest cannot be newly admitted]
    V --> R[Trusted workload rebuild/rollout]
    W --> R
    X --> R
    R --> Q[Check running Pods, sessions, logs, data integrity]
    Q --> F[Close only with evidence and residual risk approval]
```

### 1.2. Distinguishing Scenarios

| Detection scenario | Risk to contain | Priority action | Evidence to close finding |
| --- | --- | --- | --- |
| CI/OIDC token leaked | Attacker can call CI, registry, or cloud APIs | Restrict/revoke token or disable federation; halt release pipeline | Old token denied at the **exact verifier**; new jobs use approved identity |
| Kubernetes ServiceAccount token leaked | Kubernetes API access per SA RBAC | Assess TokenRequest vs. legacy; lock down emergency rights or replace object identity per runbook | Authn/authz with old token rejected by API server; new token works properly |
| DB secret/API key leaked in env/logs | Backend access independent of Kubernetes API | Revoke old key at backend, issue and distribute new key | Old key denied; workload uses new key; sessions/caches reviewed |
| Registry pull credential leaked | Pull private images or push if overly scoped | Revoke/replace registry token, narrow scopes, check registry audit | Old credential cannot pull/push; authorized consumers pull clean image |
| Image digest suspected compromised | New and running Pods may execute untrusted code | Block digest via release/admission; inspect running Pods, rebuild from trusted source | Affected digest denied; inventory shows zero unhandled running instances |
| Signing identity/private key leaked | Attacker can forge "signed" artifacts under old identity | Revoke/rotate signer trust and audit all attestations in window | Trust policy rejects old signer/releases per scope; verified artifacts re-attested |

### 1.3. Containment Differs from Eradication and Recovery

- **Containment:** stops ongoing abuse—e.g., blocking old tokens, blocking suspect digests, restricting permissions/egress, pausing release lanes. Does not claim the system is clean.
- **Eradication:** fixes root causes such as secrets leaked in Git/logs, overly broad CI rights, untrusted builders, compromised dependencies, webhook bypasses, or node compromises.
- **Recovery:** ships trusted images, updates credentials, verifies business logic/availability, and monitors for re-compromise.
- **Post-incident:** learns from the timeline; improves rotation automation, TTLs, policy enforcement, drill/test coverage, and owner/approval workflows.

### 1.4. Two Decision Axes: Severity and Continuity

A confirmed leaked token with `cluster-admin` rights may require **revoke-first** despite service disruption; a read-only API credential might rotate with a very brief overlap window to preserve SLOs if no abuse is observed. Never turn "zero downtime" into an excuse to keep accepting a compromised secret. The IR commander and service owner approve order, fallbacks, and explicit timeouts.

### 1.5. Asking the Right Questions Before Acting

1. Which credential/image is suspect? ID, issuer, scope, audience, TTL, digest, owner?
2. Is there evidence of unauthorized use or only **exposure**? Distinguish the two states.
3. Which Pods/Nodes/Namespaces/CI jobs/registries/cloud resources depend on it?
4. **Who verifies the token** and what is that system's actual invalidation mechanism?
5. **Who still caches** the credential/image/connection? Can already-open sessions persist?
6. Do we have a trusted recovery source? Artifacts signed by an unaffected signer? Safe backups?
7. Which operations could destroy evidence, corrupt data, or disrupt other tenants?
8. Who holds approval authority, and who verifies positive/negative tests post-containment?

## 2. Mapping Blast Radius Before Revoking/Rotating/Blocking

### 2.1. Assets and Trust Relationships

```mermaid
flowchart LR
    CI[CI / workload identity] --> REG[OCI registry]
    CI --> SIGN[Signer / KMS / OIDC]
    CI --> K8S[Kubernetes API]
    REG --> IMAGE[Image digest / manifest index]
    IMAGE --> NODE[Container runtime cache]
    NODE --> POD[Running Pod / container ID]
    K8S --> POD
    POD --> SA[Projected ServiceAccount token]
    POD --> SEC[Secret, CSI, env, projected volume]
    SA --> API[Kubernetes API RBAC]
    SEC --> DB[Database / cloud / third-party API]
    SIGN --> TRUST[Admission trust policy]
    TRUST --> POD
```

A CI token might hold both `pull` and `push`, or release signing rights; a Pod might carry both a ServiceAccount token and a cloud workload identity alongside backend secrets. An image may be referenced by **tag, digest, or multi-platform manifest index**. Investigation must trace each path separately; revoking only a registry pull secret does not stop a GitOps controller that still holds push/deploy permissions.

### 2.2. Inventory Across Identity Types

| Identity/credential | Issuing/verifying entity | Where present | Revocation reality |
| --- | --- | --- | --- |
| K8s bound ServiceAccount JWT | Kubernetes API server, bound Pod/SA/other object | Projected token volume, `TokenRequest` | Usually no per-token revocation; lifetime/bound-object lifecycle matters |
| K8s legacy Secret-based SA token | Kubernetes control plane | Secret type `kubernetes.io/service-account-token` | Delete token Secret/SA per runbook and verify at API server |
| Registry PAT/robot token | Registry provider | CI secrets, `dockerconfigjson` `imagePullSecret` | Revoke/rotate in registry; check pull/push scopes |
| CI OIDC federated token | CI issuer + relying party (cloud/registry) | Job runtime | Short TTL, audience/trust conditions; session revocation beyond TTL varies by provider |
| Cloud access/refresh session | Cloud IAM/STS/provider | Workload identity, agents, SDK caches | Revoke/downgrade per provider; existing sessions may need explicit deny/expiry |
| DB password/API key | Database/API issuer | K8s Secret, external manager, env, connection pools | Rotate on **backend verifier**, then inspect connections/sessions |
| TLS private key/cert | CA/service/mTLS trust | Secrets, CSI, ingress, sidecars | Reissue/revoke, update trust/CRL/OCSP per client/server behavior |
| Signing key/identity | KMS/signer OIDC/trust root | CI signing service | Disable signer/trust path, audit artifacts signed during exposure window |

### 2.3. "Token" and "Secret" Are Different Object Types

A **Token** is typically an API credential with an issuer/audience/expiry/scope and a verifying server. A **Secret** is a storage/distribution mechanism for sensitive values (passwords, private keys, registry configs, tokens...). A **Kubernetes Secret** is an API object holding data; updating it does not revoke the underlying value on external servers. An **OCI image** is an artifact distributed via a registry; blocking images requires controlling **artifact identity/pull/admission/runtime**, not merely swapping Secrets.

### 2.4. Minimal Evidence Set Without Capturing Raw Secrets

| Evidence type | Fields to keep | Never store in general tickets |
| --- | --- | --- |
| Credential | Non-secret ID, issuer, last 4 chars if policy permits, audience/scope, created/expires, status | Raw JWTs, API keys, DB passwords, private keys |
| Kubernetes | Cluster/context, Namespace, SA UID, Pod UID, container ID/`imageID`, RBAC revision | Raw `kubectl get secret -o yaml` or mounted tokens |
| Registry | Image repository, tag history, **sha256 digest**, push event ID, signer/provenance IDs | Registry passwords, CI deploy keys |
| Runtime | Node, container status/`imageID`, time window, sensor/hook coverage | Process environment/credential-bearing argv |
| Change/IR | Ticket, approver, actor, UTC timestamps, tested scope, rollback plan | Unredacted customer data, credential screenshots |

**Chain of custody:** save audit exports in an access-restricted vault with sources, timestamps, checksums/retention, and collectors; never delete Pods/Secrets/image manifests before the forensic owner confirms required evidence is secured.

## 3. Priority Workflow in the Initial Minutes

### 3.1. Confirm Incident and Establish Command

Record `incident_id`, severity, and provisional blast radius; designate **IR commander**, Identity owner, Registry/CI owner, Kubernetes platform owner, application SRE, and evidence custodian. Start a UTC timeline. Detection can originate from secret scanning, SIEM, eBPF/Falco/Tetragon events, registry audits, admission alerts, or user reports.

### 3.2. Stop Changes That Broaden Impact

When CI signer/registry compromise is suspected, **pause the affected release lane** with owner approval, lock down branches/tags and release pipelines, and check cluster admission. Halting all CI/registries globally can block security patches and rollbacks; prefer **narrow scoping by project/identity/repository/digest**. For leaked credentials, constrain the abused access path; never disable all ServiceAccounts of the same name or all tenants without checking dependencies.

### 3.3. Preserve Evidence Before Irreversible Actions

- Save API/Kubernetes/events/audit metadata, registry tag→digest history, CI run/signer audits, and cloud API logs into the evidence store.
- Capture **Pod UID, `containerID`, `imageID`, and node** prior to rollout; Pod names get reused.
- If node compromise is suspected, collect via the IR platform; never launch a privileged debug Pod just to read the host.
- Never publish raw secret/token values under the guise of forensics: record metadata/non-reversible provider IDs per policy.
- When immediate revocation is mandatory to stop major harm, **document the urgency and action**, then gather remaining evidence; never delay urgent containment for perfect logs.

### 3.4. Decision Logs Prevent Out-of-Order Changes

```yaml
# SAMPLE DATA; not a real incident decision.
incident_id: IR-CONTAINER-LAB-008
decision_at_utc: "2026-12-14T06:00:00Z"
risk_tier: HIGH_SIMULATED
suspected_assets:
  - registry_robot_credential: demo-ci-publisher
  - image_digest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
ir_commander: NOT_ASSIGNED
identity_owner: NOT_ASSIGNED
registry_owner: NOT_ASSIGNED
service_owner: NOT_ASSIGNED
evidence_snapshot: NOT_COLLECTED
containment_order: PENDING_APPROVAL
production_actions_authorized: false
decision: INCONCLUSIVE
```

The `sha256` value here is a **synthetic digest used to filter lab data**, not a pullable image. All `NOT_ASSIGNED`/`NOT_COLLECTED` fields must be filled from real evidence by owners; never mistake template placeholders for findings.

### 3.5. "Revoked" Must Name the Verifier and Outcome

When claiming "token revoked," specify: **token ID/scope**, **which verifier** (kube-apiserver, DB, registry, cloud provider, IdP), **mechanism** (disable identity, revoke credential, deny grant, delete bound object, wait expiry), **effective timestamp**, and **negative verification**. A client command succeeding does not prove the backend rejects the leaked credential.

## 4. Token Revocation — From Model to Verification

### 4.1. Leaked Bearer Token Differs from Wrong RBAC Permissions

A bearer token lets any holder impersonate the principal until expiry or verifier rejection. **Deleting a RoleBinding** can block authorization for a specific verb/resource, yet does not invalidate authentication; the token can still work for other grants. **Invalidating the token** blocks authentication, yet without checking other account scopes, alternate access paths may persist. Verify **both authentication and authorization** against the exact systems post-remediation.

### 4.2. Common Revocation Mechanisms

| Mechanism | Meaning | Limitations |
| --- | --- | --- |
| Revoke/disable credential at issuer/backend | Server rejects credential per policy | Caching, retries, propagation lag, open sessions |
| Expiry/short TTL | Token loses validity after bounded time | Not instantaneous; attacker can use until expiry |
| Remove permissions / explicit deny | Shrinks API ops principal can perform | Token still authenticates; deny must hit right backend |
| Delete bound object/rotate identity | Invalidates bound tokens tied to object existence/UID | Can cause downtime; meaningful only for verifiers checking bindings |
| Rotate signing/trust keys | Rejects tokens/signatures under old trust if policy updates | Large blast radius; requires trust rollover plan |
| Revoke refresh token/session | Stops issuing new access tokens | Existing access tokens may live until `exp` |
| Network containment | Restricts where credential can reach services | Does not replace revocation; alternate network paths may exist |

### 4.3. Sequencing by Compromise Certainty

**Confirmed privileged compromise:** contain/revoke old credentials and restrict authorization immediately upon approval, check backend status, issue narrowly scoped new identities, and restore functionality. **Suspected low-risk exposure:** generating new credentials and verifying consumers before revoking old ones reduces downtime, yet the **overlap period is an exposure window**—enforce strict TTLs, network scope, and monitoring. **Active attacker:** never keep old values valid merely for a smooth rollout.

### 4.4. Ethical Negative/Positive Verification

Never paste leaked tokens into `curl` or SIEM tickets. Ask the identity owner to run **synthetic test identities/credentials in a sandbox** against a backend holding no real data; expect:

- Old test credential returns **401/unauthenticated** or exact denial method, distinguishing authn vs. authz.
- New test credential performs **only permitted operations**, never logging literal values.
- Operations outside the new credential's scope remain denied.
- Retries/cached sessions measured via metadata; never conclude all sessions died from testing only a fresh HTTP request.
- Where a backend lacks a revoke API: document expiry/compensating deny controls and mark `PARTIAL_CONTAINMENT`.

### 4.5. Avoid "False Success" Across Multiple Systems

Deleting a Kubernetes Secret holding registry auth **does not guarantee the PAT was revoked at the registry**. Disabling a registry PAT **does not purge cached image layers**. Deleting a Pod using a ServiceAccount token **does not rotate a DB key** the Pod previously read. A solid runbook tracks every verifier, credential version, and consumer individually rather than slapping a blanket "ROTATED" label when evidence is incomplete.

## 5. Kubernetes ServiceAccount Tokens: Special Cases to Distinguish Carefully

### 5.1. Projected Bound Tokens and TokenRequest

In modern Kubernetes, kubelet normally uses the **`TokenRequest` API** to obtain time-bound ServiceAccount tokens, mounting them into Pods via **projected volumes** and rotating them proactively before expiry. Tokens specify `audience`, expiry, and object bindings (e.g., to a Pod); `kube-apiserver` checks existence and UID of the bound object. This improves markedly over legacy long-lived Secret tokens. However, **there is no central revocation table to revoke individual `TokenRequest` tokens arbitrarily**: invalidating a Pod-bound token prior to expiry requires acting on the Pod/bound object or ServiceAccount lifecycle and confirming API server rejection. <https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/>

### 5.2. Deleting a Pod Affects Pod-Bound Tokens, Not Every Credential Inside

A Pod-bound token loses validity when its Pod is deleted; however, the Pod may also hold **DB passwords, cloud tokens, registry configs, refresh tokens, or API keys** unrelated to the Pod binding. Deleting the Pod **never invalidates those at external backends**. Nor can you assume "once delete API returns OK, every check fails instantly": deletion timestamps with finalizers, grace periods, and verifier caches affect timing. Test against your exact Kubernetes version/issuer semantics.

### 5.3. Revoking via ServiceAccount UID Replacement Carries Blast Radius

If `TokenRequest` tokens for a ServiceAccount must be invalidated early without per-token revocation, Kubernetes documentation notes **deleting and recreating the ServiceAccount** changes its UID, invalidating old tokens. That is a **workload-identity-breaking operation** impacting every Pod/CI job using that SA, RoleBinding subjects, operators, and automation. Execute only under an approved IR change plan after inventorying owners/consumers, preserving forensic metadata, and planning workload rollouts. External relying parties validating JWTs offline behave differently—verify **every audience/verifier**.

### 5.4. Legacy Secret-Based ServiceAccount Tokens

Older clusters or manually crafted resources may contain Secrets of type `kubernetes.io/service-account-token` holding non-expiring tokens. To invalidate such a token at the Kubernetes API server, Kubernetes documentation describes **deleting the Secret representing the token**, which is a destructive action **excluded from direct lab execution**. Before acting, verify it belongs to the exact SA/cluster, save needed metadata/evidence, and confirm no apps break. Never confuse legacy SA token Secrets with `Opaque` Secrets holding DB passwords or `kubernetes.io/dockerconfigjson` pull secrets.

### 5.5. Should You Just Delete the RoleBinding/ClusterRoleBinding?

During urgent containment, narrowing RoleBinding/ClusterRoleBinding rights or denying a principal can **halt damaging API actions immediately** without waiting for token expiry. Yet the token can still authenticate and might hold default rights, other bindings, or off-cluster access. Never delete RoleBindings of shared platform agents without checking blast radius. Afterward, review effective authorization for the **exact principal** (user/group/ServiceAccount namespace), including `create pods`/`exec`, `secrets`, `tokens`, webhook configs, RBAC `escalate`/`bind`, and indirect cloud IAM.

### 5.6. Audience and Issuer When Tokens Leave the API Server

A ServiceAccount token with an `aud` intended for `kube-apiserver` should not casually be accepted by external services. External verifiers may validate via `TokenReview` or locally via OIDC/JWKS and `exp`. **The Kubernetes API server enforces bound-object checks only at endpoints it controls**; external verifiers checking only signatures and `exp` may remain unaware the bound Pod was deleted. When incidents touch external relying parties, coordinate with **each verifier's owner** to check caching/revocation/audience and ensure old tokens fail.

### 5.7. Action Selection Matrix

| Suspected leaked credential | Technical action potentially needed (owner-approved) | Verification | Never assume |
| --- | --- | --- | --- |
| Projected Pod-bound token | Identify affected Pod, controlled replace/delete Pod, narrow RBAC | API server rejects old token per bound semantics | "Revoked all tokens for entire ServiceAccount" |
| Non-Pod-bound `TokenRequest` | Check bound object/SA identity, TTL, issuer; recreate SA only if needed | Exact verifier rejects, exact audience | There is a per-token revoke button |
| Legacy SA token Secret | Invalidate exact token Secret ID, audit SA consumers | Kubernetes API server rejects old token | Delete every Secret containing "token" |
| Wrong ServiceAccount RBAC | Narrow RoleBinding/ClusterRoleBinding after review | Negative `can-i`/API authz test on principal | Token authentication expired |
| Workload uses cloud federation | Restrict trust/bindings/role/short-lived sessions at cloud verifier | Cloud API deny test and session age audit | Deleting K8s SA always kills cloud sessions |

### 5.8. Hardened Config Example to Reduce Future Token Exposure

```yaml
# ILLUSTRATIVE POD TEMPLATE: placeholder image digest; do not apply verbatim.
apiVersion: v1
kind: Pod
metadata:
  name: invoice-api
  namespace: payments-lab
spec:
  serviceAccountName: invoice-api
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/payments/invoice-api@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 100m, memory: 128Mi}
        limits: {cpu: 500m, memory: 256Mi}
```

`automountServiceAccountToken: false` fits **apps that do not call the Kubernetes API**; it does not prevent exposure of external secret injections/CSI, cloud identities, or environment variables. When an app genuinely needs the Kubernetes API, use short-lived projected tokens with narrow `audience` and minimal RBAC—never create legacy long-lived tokens for convenience.

### 5.9. Read-Only Commands for ServiceAccount Investigation — Bounded

```bash
# READ-ONLY: substitute <approved-namespace> with owner-provided name.
kubectl config current-context
kubectl -n <approved-namespace> get serviceaccounts \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid'
kubectl -n <approved-namespace> get rolebindings \
  -o custom-columns='NAME:.metadata.name,ROLE:.roleRef.name'
kubectl -n <approved-namespace> get pods \
  -o custom-columns='POD:.metadata.name,UID:.metadata.uid,SA:.spec.serviceAccountName'
```

These commands read zero Secret values. If the auditor lacks RBAC, mark `INCONCLUSIVE`—never escalate privileges or assume zero RoleBindings exist. `get rolebindings` alone also misses `ClusterRoleBindings`; the platform owner must run full effective-permission reviews.

## 6. CI, Registry, OIDC, and Cloud IAM Tokens

### 6.1. CI Credentials Span Multiple Systems

One build job may hold an OIDC token for cloud sessions, a PAT to push OCI images, signing-service rights, and a kubeconfig to deploy. When a runner is compromised, **rotating only the production workload pull secret** will not stop an attacker job from pushing another digest or signing artifacts. Map **issuer → subject → audience → roles → artifacts/registries → deployments**. For `CI_JOB_TOKEN`/PAT/OIDC, gather metadata and audit logs—never print raw env.

### 6.2. Revoking Refresh Tokens May Not Kill Active Access Tokens

In OIDC/OAuth2, access tokens may be self-contained JWTs verified offline by relying parties via signature and `exp`; revoking refresh tokens/sessions stops new tokens yet existing access tokens may remain accepted until expiry unless verifiers enforce introspection/revocation lists/denies. **Never claim all OAuth JWTs revoke instantaneously.** In severe incidents, add explicit IAM denies/policy restrictions at relying parties and monitor until token expiry per provider documentation.

### 6.3. Managing Federated Workload Identity

When using short-lived federation instead of static cloud keys, inspect claims such as `issuer`, `audience`, repository/workflow/environment/branch, Kubernetes SA namespace/name/UID (per provider), trust policies, and session TTLs. A compromised issuer or unconstrained claims allow outsiders to mint sessions. Tightening/revoking trust configs must be paired with verifying **new tokens are denied/allowed strictly per scope**. Never copy sample trust policies to production without reviewing subject constraints.

### 6.4. Registry Credentials Have Separate Pull/Push/Delete Scopes

When a registry token leaks, check what it can do: pull private repos, push tags/digests, delete manifests, edit image signing metadata, or manage project ACLs. Revoke the leaked token **at the registry server**, issue a narrower replacement credential, update CI secrets/`imagePullSecrets`/kubelet credential providers, and audit pull/push history. **Updating a `kubernetes.io/dockerconfigjson` Secret without revoking the robot/PAT at the registry leaves the old credential active.**

### 6.5. Never Print Registry Tokens in Shell History

Commands like `docker login -p ...` or `curl -H 'Authorization: Bearer ...'` with real secrets expose values in process lists, shell histories, CI logs, or tracing. In operations, use credential helpers, stdin/secret managers/provider integrations with masked logs and short-lived credentials; never ask learners to type raw tokens. In labs, all credentials are non-functional synthetic markers.

### 6.6. Cloud Sessions Can Outlive Source Secret Revocation

Many cloud providers mint short-lived temporary session credentials. Revoking the source static key or modifying a ServiceAccount may not immediately terminate issued sessions; behavior varies across AWS/Azure/GCP/IdPs and policies. Audit active sessions/role permissions per provider; when containment requires it, apply explicit denies or vendor-supported session invalidations and check propagation times. Never treat one vendor's command as universal.

### 6.7. Image Signing and Builder Provenance Verification

If a signing key, OIDC identity, or CI builder is compromised, a **validly signed** image inside the exposure window cannot be trusted. Inspect `subject digest`, `issuer/subject`, key/cert validity, trusted builder identity, SLSA-style provenance, and policy revision. You may need to revoke/rotate trust keys, rescind release approvals, and rebuild images from **trusted sources/builders**—not merely "re-sign" old images. Retain old artifacts/signatures in an access-restricted vault for forensics rather than wiping everything pre-audit.

### 6.8. Post-Revocation Verifier Matrix

| Suspected leaked source | Negative test in approved sandbox | Positive test |
| --- | --- | --- |
| CI PAT | Old token cannot push/delete test repo | New CI identity pushes/pulls exact project |
| Registry robot token | Old credential cannot pull protected test manifest | New authorized consumer pulls clean image |
| OIDC federated token | Unapproved issuer/subject cannot assume role | Valid workflow/subject still permitted |
| Cloud static API key | Old key rejected by provider | Replacement role has least privilege |
| Signing identity | Signature from compromised trust denied by policy | New release digest with trusted signer admitted |
| K8s SA token | Old token rejected by API/`TokenReview` per semantics | New Pod holds required functional API rights |

If unauthorized to test with real credentials, **identity owners must supply redacted attestations/evidence**. Record `NOT_TESTED` rather than inventing outcomes.

## 7. Secrets Requiring Rotation: Classification and Discovering All Consumers

### 7.1. Not Every Secret Shares the Same Lifecycle

| Type | Actual verifying backend | Common consumers | Rotation considerations |
| --- | --- | --- | --- |
| DB username/password | Database | API Pods, batch jobs, analytics | Connection pools, DB user grants, open sessions |
| Third-party API key | External API | Workers, webhooks, CI | TTL/dual-key support and remote revocation |
| Encryption/data key | KMS/crypto service/app | Databases, storage volumes, secret managers | Losing key risks losing decryption of old data |
| TLS cert/private key | TLS clients/servers/CA policy | Ingress, mesh, app servers | Chain/trust rollover, cert caches, CRL/OCSP |
| Registry pull credentials | OCI registry | Node kubelet, `imagePullSecrets` | Cached images, pull scopes, registry availability |
| CI signing secrets | KMS/signer | Build/publish pipelines | Trust-root rotation and artifact provenance |
| ServiceAccount JWT | Kubernetes API/`TokenReview`/external verifier | Pods, controllers | Bound-object/issuer/audience/expiry semantics |
| External secret provider leases | Vault/cloud secret backend | CSI/External Secrets/apps | Lease renewal/revocation and sync controller timing |

### 7.2. Check Every Place a Credential May Linger

**Source:** Git commits/history, CI variables, deployment manifests, secret manager versions.  
**Storage:** Kubernetes Secret objects, etcd encryption config, external stores, backups/snapshots.  
**Delivery:** projected volumes, CSI volumes, env vars, init scripts, files, sidecars.  
**Runtime:** process memory, connection pools, local caches, debug dumps, crash reports.  
**Evidence:** logs, traces, APM, shell history, tickets, container layers, registry build metadata.  
**Consumers:** ReplicaSets, CronJobs, CI runners, external integrations, disaster recovery systems.

Changing an entry in a secrets manager **does not remove tokens from Git history, backups, or attacker devices**; revoke at the verifier, remediate the leak source, manage backup retention, and automate leak prevention.

### 7.3. Secret Mapping Worksheet

```yaml
incident_id: IR-CONTAINER-LAB-008
credential_id: payments-db/demo-readwrite
credential_kind: DATABASE_PASSWORD
secret_value: NEVER_CAPTURE
issuer_verifier: SANDBOX_DATABASE
owner: app-payments
exposed_since: NOT_VERIFIED
scopes: [payments_schema_only]
consumers:
  - deployment/payments/invoice-api
  - cronjob/payments/monthly-reconcile
delivery:
  - env_var_or_projected_volume: NOT_VERIFIED
old_version_id: version-demo-a
new_version_id: NOT_CREATED
backend_revoke_status: NOT_RUN
application_rollout_status: NOT_RUN
active_session_review: NOT_RUN
cleanup_backup_review: NOT_RUN
evidence_reference: REPLACE_WITH_RESTRICTED_CASE
```

This is **synthetic metadata**. Never place `secret_value` in worksheets, and never rely on short secret fingerprints as sole proof: hashing low-entropy tokens or exposing formats can aid dictionary attacks; record provider credential IDs where supported.

## 8. Safe and Verifiable Secret Rotation Workflow

### 8.1. Choose Strategy: Revoke-First vs. Rotate-First

No single order fits all credentials. **Revoke-first** suits confirmed high-privilege leaks or active attacker usage, accepting controlled disruption. **Rotate-first** suits backends supporting two active credential versions concurrently when abuse is unconfirmed and uptime is critical; however, the **overlap period keeps the old value valid**, requiring strict deadlines, monitoring, and scope limits. Either way, the Incident Commander documents the trade-off.

| Criterion | Revoke-first | Rotate-first with bounded overlap |
| --- | --- | --- |
| Speed cutting off old credential abuse | Faster when verifier supports revocation | Slower until old credential actually revoked |
| Availability | Can break consumers until updated | Preserves SLOs across cutover |
| Applicability | Active threat known or high-privilege secret | Risk owner accepts overlap; backend supports dual versions |
| Evidence | Old credential fails immediately, consumers fail then recover | New credential passes first, old fails post-cutover |
| Primary risk | Outage/data loss if mistargeting shared account | Attacker continues using old secret during overlap |

### 8.2. Standard Workflow with Owners, Checkpoints, and Rollback

1. **Inventory:** identify owner, issuer/verifier, principal, permissions, API consumers, active sessions, dependencies, and cutover window.
2. **Containment:** restrict network/IAM/CI releases during preparation; for high severity, revoke old immediately or add approved explicit denies.
3. **Generate new value:** via secret manager/KMS/provider rotation API—never craft manually and paste into manifests/Slack.
4. **Distribute new secret:** via approved Secret Store/CSI/External Secrets/Kubernetes Secret with RBAC, encryption at rest/backup policies; avoid leaking via command history or logs.
5. **Cut over consumers:** check file watchers, whether apps auto-reload or need rollouts, unscheduled CronJobs/Jobs, sidecars, CI, and DR systems.
6. **Positive test:** app uses **only the new credential** for expected operations on a synthetic account/resource; watch error rates/canary.
7. **Disable old:** revoke/disable old credential at the backend verifier before the approved overlap deadline.
8. **Negative test:** old credential rejected in an owner/issuer-safe test fixture; check cached sessions and unauthorized operations.
9. **Clean up:** purge old versions from active secret stores, config/templates, CI variables; address backup retention and historic exposure per policy.
10. **Reverify and close:** snapshot consumer states, issuer audit, token scopes, metrics, GitOps drift, IR timeline, and residual risk.

### 8.3. Rolling Rotation for Pooled Database Passwords

A DB can often support **two distinct identities** (`app-v1` and `app-v2`) briefly. Provision the new user/credential with **least privilege**, roll consumers forward gradually, verify new connections under the new identity, then revoke the old account's grants/password per approval. If the backend allows only one password per user, changing it breaks active connection pools and scheduled jobs, requiring coordinated rolling restarts/reconnects and maintenance windows. **Terminating old connections** may be mandatory if sessions are suspected hijacked; never assume changing a password closes open TCP sessions.

### 8.4. Encryption Keys Do Not Rotate Like API Keys

If a private encryption key leaks, evaluate **data already encrypted under the old key**, decryption post-revocation, key hierarchies, backups/restores, envelope encryption, and legal retention. **Destroying an old key before re-encrypting/rewrapping data** can cause permanent data loss. Security and data owners must decide whether to decrypt/rewrap, keep the old key in HSM with locked-down access, or schedule destruction after migration. Never run a generic "rotate everything" script.

### 8.5. TLS Certificate/Key Rotation and Trust Transition

For TLS/mTLS, replacing private keys/certificates requires updating servers, sidecars, Ingress, Gateways, client trust bundles, and potentially CA revocation status. Old certs may stay accepted due to client caches or unenforced revocation checks. Verify **certificate serials, issuers, SNI/hostnames, mTLS client-auth identities, and handshake paths** with valid probes rather than merely checking Secret files. If a CA/root key is compromised, blast radius spans beyond one leaf cert: execute a PKI trust-root rollover runbook.

### 8.6. API Key Rotation Should Also Narrow Scope

New credentials must not blindly copy `admin` rights from old keys if the app needs only `read` or scoped `write`. Use the incident to migrate from **static long-lived keys** to scoped short-lived credentials/federation where appropriate. However, architectural changes carry risk; avoid bundling untested migrations into emergency key rotation if it prolongs the exposure window.

### 8.7. Secret Manager/ESO/CSI Have Multiple Sync Layers

With external secrets controllers, `SecretStore`s, or CSI drivers, track **backend version → controller reconciliation → Kubernetes Secret/volume → process reload**. Controller sync success does not prove the app loaded the new value; processes cache values, env vars go stale, and connection pools stick to old keys. With pull-through clients, know cache TTLs/lease renewals/revocation; avoid creating unowned dual "sources of truth."

### 8.8. Statuses to Track on Dashboards

| State | Exact meaning |
| --- | --- |
| `NEW_VERSION_CREATED` | Issuer/secret manager generated new value; consumers may not use it yet |
| `NEW_VERSION_DISTRIBUTED` | Distribution layer confirmed update; process may not have reloaded |
| `NEW_VERSION_ACTIVE` | Positive test proved backend accepts new requests from right consumer |
| `OLD_VERSION_DISABLED` | Backend issuer confirmed old version rejected within scope |
| `SESSIONS_REVIEWED` | Existing sessions/connections/caches evaluated and handled |
| `ROTATION_VERIFIED` | Positive + negative + consumers + blast-radius checks all passed |
| `PARTIAL_CONTAINMENT` | Some verifiers/sessions/consumers remain unverified |
| `INCONCLUSIVE` | Missing audit/permissions/tests; never treat as success |

## 9. Kubernetes Secrets: Updating Objects Does Not Mean Apps Use New Values

### 9.1. Distinguish Four Secret Delivery Mechanisms

| Delivery mechanism | When backend/K8s Secret updates | What must be verified |
| --- | --- | --- |
| Secret via `env.valueFrom.secretKeyRef` | Running process env **does not update automatically** | Roll out/recreate new Pods; verify app loads new secret and backend accepts |
| Standard mounted Secret volume | Kubelet updates projection via **eventual consistency** | Watch TTL/kubelet sync, app reload, process reading new file |
| Secret mounted via `subPath` | **Never receives automated Secret updates** | Recreate Pod/mount and verify |
| External Secrets/CSI/mTLS sidecar | Depends on provider/controller/driver/cache/reload | Backend version, sync, projected file, process state |

Per Kubernetes documentation, volume projection delay can reach **kubelet sync period + cache propagation delay**; never assume instantaneous updates. <https://kubernetes.io/docs/concepts/configuration/secret/>

### 9.2. Updating Secrets Does Not Wipe Process Memory or Connections

A process may load a DB password into heap, logs, or config structs and hold it for its entire lifetime; updating a volume file leaves memory unchanged. While some clients re-read Secrets per request, most apps maintain connection pools. Completing rotation requires **application-aware reloads/rolling rollouts** and backend invalidation, not simply checking `metadata.resourceVersion`.

### 9.3. Container Restart vs. Pod Recreation

If Secrets inject via env at Pod creation, restarting a container inside the **same Pod** may keep env from the Pod/container runtime config initialized earlier; ensuring clean secret rollout per semantics normally requires **controlled Pod recreation** and verification. Never rely on ad-hoc container restarts via `exec`/kill as a safe rotation strategy. For controllers, update a Pod template annotation/revision and perform an owner-approved rolling rollout; check all Deployments/StatefulSets/CronJobs sharing the Secret.

### 9.4. `imagePullSecrets` Are Registry Pull Credentials, Not App Runtime Tokens

Secrets of type `kubernetes.io/dockerconfigjson` supply registry auth for kubelet/container runtimes; they are not app API credentials. Updating/revoking a pull secret affects future Pod pulls/scheduling, **yet does not cut running Pods' backend access** or delete cached layers. Registry robot tokens must still be revoked at the registry, not merely deleted/edited in K8s Secrets.

### 9.5. Never Inspect Secrets via Value-Printing Commands

Avoid these commands against real data:

```text
# DO NOT RUN on real systems:
kubectl get secret <name> -o yaml
kubectl get secret <name> -o jsonpath='{.data.password}' | base64 -d
kubectl exec <pod> -- printenv
docker inspect <container>    # may contain env/credentials
```

Commands printing raw secrets/Env risk leaking them into terminal histories, CI logs, chat, or tickets. Use **metadata-only views**, issuer version IDs, and safe application health probes; let identity owners verify old/new credentials without exposing values.

### 9.6. Illustrative Hardened Pod Consumption Example

```yaml
# SAMPLE; real Secrets must be provisioned by backend/owners.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: payments-lab
spec:
  replicas: 3
  selector:
    matchLabels:
      app: invoice-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile: {type: RuntimeDefault}
      containers:
        - name: app
          image: registry.example.invalid/payments/invoice-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities: {drop: ["ALL"]}
          volumeMounts:
            - name: db-credentials
              mountPath: /run/secrets/db
              readOnly: true
          resources:
            requests: {cpu: 100m, memory: 128Mi}
            limits: {cpu: 500m, memory: 256Mi}
      volumes:
        - name: db-credentials
          secret:
            secretName: invoice-db-credentials
```

This config template holds zero Secret values and a placeholder digest. **Mounting a Secret as a volume does not guarantee app reloads**; test actual behavior. Even signed images and rotated Secrets do not replace RBAC/NetworkPolicy/DB authorization.

### 9.7. When Rolling Back a Release, Never Roll Back Old Credentials

An old Git tag can reference stale secret versions, affected image digests, or static-token configs. **Rolling back application code** does not mean rolling back identity/trust posture. Prior to rollback, audit image signatures/digests, Secret references, and backend revocation status; deploy an older manifest **updated to current credential policies** if needed, never re-enabling a compromised token because "it worked before."

## 10. Affected Images: Identify by Digest Instead of Tag

### 10.1. Tags Are Mutable; Digests Identify Content

OCI images use `repository:tag` (convenient names) and `repository@sha256:<digest>`. **Tags can be re-pushed to point to different digests**; digests point to exact manifests or manifest indexes and remain byte-stable. If an incident involves `sha256:aaa...`, denying `:latest` is insufficient: attackers can point another tag to that digest, or Pods can pull the digest directly. Conversely, if `:latest` updates to a clean image, permanently blocking the tag can paralyze recovery while leaving direct digest references open.

### 10.2. Image Indexes / Manifest Lists and Multi-Architecture

Multi-platform images have an **index digest** and architecture-specific **child manifests/layers**; kubelet/runtimes select the artifact matching the node. Inventories must distinguish `index digest`, platform manifest digests, and runtime-reported `imageID`s. Blocking an index digest may require also scoping its child manifests; blocking one child manifest leaves other platforms exposed if the entire release is tainted. Never assume `imageID` literally equals the Deployment's declared digest: it varies by runtime, tag reference, manifest type, and image resolution.

### 10.3. Scope Table for an Image Finding

| Attribute | Data to collect | Purpose |
| --- | --- | --- |
| Repository | Registry/project/name | Identify account/repository and permissions |
| Tag history | Tag → digest pre/post compromise | Locate mutable aliases |
| Index digest | `sha256:...` if multi-platform | Link entire release index |
| Platform manifest digests | `sha256:...` per OS/arch | Link node pulls |
| `imageID`/content digest | Live Pod/container runtime identity | Confirm what is actually running |
| SBOM/provenance | Components, builder, source/revision | Investigate supply-chain route |
| Signatures/attestations | Issuer/subject/key/CI run | Assess compromised signer trust |
| Build timestamps/audit | Push/pull events, actor/IP | Bound exposure window |
| Kubernetes refs | Deployments/Jobs/DaemonSets/Pods/init/ephemeral | Find all consumers |

### 10.4. Registry Deletion/Quarantine Does Not Stop Running Pods

A started container continues running its local image layers even if the registry deletes the manifest, moves tags, or revokes pull credentials. Depending on `imagePullPolicy`, runtime caches, and registry access, new Pods might still launch from cached layers or hit `ImagePullBackOff`. `imagePullPolicy: Always` tells kubelet/runtime to re-resolve/pull on container start, **yet does not replace admission denylists or signature verification**; cached layers can still run per runtime mechanics. See <https://kubernetes.io/docs/concepts/containers/images/>.

### 10.5. Process to Identify All Workloads Referencing an Affected Digest

1. Extract exact digest/index/platform child manifests from release metadata; log in the IR case, not tags alone.
2. Scan **controller Pod templates**: Deployments, StatefulSets, DaemonSets, Jobs, CronJobs, Helm hooks, custom operators.
3. Scan **actual Pod/container statuses**: main, init, sidecars, and ephemeral containers (`imageID`, `containerID`, Pod UID, node).
4. Cross-check cluster/registry/GitOps/builder caches; some images may sit pulled on nodes without running Pods.
5. Plan containment **by affected digest, signer, repo, and trust policy**; never just "delete tag."
6. Track remaining running Pods, remediation progress, verified clean digest rollouts, and new admission alerts.

### 10.6. Never Run Suspected Compromised Images Just to "Verify"

Never run `docker run`/`kubectl run` on an affected image or invoke its entrypoint in shared environments just to inspect behavior. Use **offline metadata/signatures/SBOMs/scans or an approved malware analysis sandbox** if requested by specialists, while preserving evidence. Even pulling a suspect image carries operational/forensic risks; operate strictly under IR policy.

## 11. Blocking Images Across Multiple Layers, Not Registry Alone

### 11.1. Defense Order by Boundary

| Layer | Can control | Cannot do alone |
| --- | --- | --- |
| CI/release gate | Stop publishing/promoting/signing releases with blocked digests/identities | Stop already-running Pods |
| Registry quarantine/access | Restrict pull/push/manifest access per repo/identity | Purge cached layers on nodes or kill processes |
| Kubernetes admission policy | Reject **Pod creation/updates/subresources** carrying banned digests/refs when properly scoped | Automatically fix already-running Pods |
| Signature/provenance verification | Admit only approved image signers/builders/release attestations | Prove runtime code won't be exploited |
| Runtime inventory/controller reconciliation | Detect and replace affected Pods/controllers | Invalidate leaked tokens |
| Network/identity containment | Restrict egress/API permissions while awaiting rollout | Replace image code or remove malicious code from nodes |

### 11.2. Admission Must Enforce at the Right Stage

`ValidatingAdmissionPolicy` (CEL), admission webhooks, Kyverno/Gatekeeper, or platform policies can reject Pods with offending references/digests. However, **admission inspects API requests**, not already-running processes. Nor does it cover all controller templates/CRDs automatically: a Deployment may be accepted while its generated Pods fail admission, causing a rollout outage. Combine **pre-deploy CI template scans + Pod creation admission denies + live runtime scans**. Rules covering `ephemeralcontainers` and `image volumes` require verifying version-specific support rather than assuming total coverage.

### 11.3. CEL Only Evaluates Request Fields, Not Remote OCI Signatures

A CEL rule like `object.spec.containers.all(c, !blockedDigests.exists(d, c.image.contains(d)))` inspects **the image string inside PodSpec** against a provided denylist, yet cannot resolve tags to digests, verify remote OCI signatures, or query registries itself. Strong enforcement must **require immutable digest references**, verify signatures/provenance using a component holding proper registry/trust-store access, and constrain image mutations/defaults. If mutable tags remain allowed, a digest-string denylist can miss aliases.

### 11.4. Overall Policy Pseudocode

```text
# POLICY DESIGN PSEUDOCODE -- NOT APPLYABLE YAML/KYVERNO/CEL.
for each Pod image source (containers, initContainers, ephemeralContainers):
    resolve canonical OCI digest using trusted verification service
    include index digest and platform-specific manifest when relevant
    if digest in incident_blocklist:
        DENY with incident_id + digest + policy_version
    else if signing_identity or provenance trust is revoked:
        DENY with signer/builder reason
    else if image is not pinned to an approved digest:
        DENY or HOLD according to namespace risk tier
    else:
        ALLOW only if image policy is satisfied

# Separately inspect controller templates, image volumes and running Pod imageIDs.
# Fail/timeout behavior and exceptions require explicit security approval.
```

### 11.5. Fail-Open/Fail-Closed and Blocklist Lifecycles

If an admission webhook loses access to registry/trust policies, "allow on error" lets blocked images slip through, whereas "deny on error" can block all new Pods cluster-wide. Choose per risk tier, high availability, trust-cache freshness, `failurePolicy`/timeouts, and break-glass workflows. **Update blocklists atomically per IR case revision** with timestamps, owners, and rollback tests. Never drop a blocklist solely because a registry tag changed.

### 11.6. Coordinating with GitOps and Autoscalers

If Deployment templates still point to the old digest, controllers will repeatedly try spawning Pods that fail admission, while GitOps might revert manual hotfixes. **Fix the source-of-truth** to the approved artifact and deploy; log old/new digests, controller revisions, rollout events, and sample Pod `imageID`s. Autoscalers/Jobs/CronJobs can unexpectedly launch Pods from stale templates, so inspect scheduled workloads even when zero Pods are currently running.

### 11.7. `ImagePullPolicy` and Image Caches Are Not Revocation Mechanisms

`IfNotPresent` uses node-cached images; `Never` uses only local caches; `Always` forces runtime resolution/pulls yet still permits cache reuse and verifies no signatures. `AlwaysPullImages` admission enforces pull authorization in multi-tenant clusters **without blocking compromised digests by cryptographic identity**. Containment requires image-identity admission denies, trusted signer policies, runtime inventories, and rollouts; registry policies/caching are supplemental.

### 11.8. Compromised Signatures Must Be Scoped by Time and Authority

If a signing key/builder identity leaked between T0 and T1, all images signed in that window may need **quarantine/reverification**, not solely the first digest that alerted. Use registry audits/build provenance to bound the window. Issue a new signer, update trust policies, and rebuild artifacts in a clean environment. Where trusted vs. suspect artifacts cannot be distinguished, mark `UNKNOWN_TRUST` and require risk-tier owner approval.

## 12. Coordinating All Three Streams on a Checkpointed Timeline

### 12.1. Interdependent Actions Must Not Be Executed Arbitrarily

If a registry robot token with `push` rights leaks, an attacker can push a trojanized image to a release tag. Runbooks must not merely rotate the token and let GitOps continue deploying that mutable tag: the manifest may already point to an untrusted digest. Simultaneously **halt new publishes, block the affected artifact, preserve logs, and rebuild the release from trusted sources/builders**; check every Pod that pulled the old artifact.

```mermaid
flowchart TD
  DET[Detect CI registry/token/image incident] --> SNAP[Preserve registry + CI + K8s evidence]
  SNAP --> HOLD[Approved hold affected release channel]
  HOLD --> R1[Revoke leaked publisher token & reduce scope]
  HOLD --> R2[Block compromised digest/index/signing identity]
  R1 --> NEW[Issue new least-privilege publisher credential]
  R2 --> CLEAN[Rebuild from trusted source & trusted builder]
  NEW --> SIGN[Sign/attest clean digest with approved signer]
  CLEAN --> SIGN
  SIGN --> TEST[Canary: old denied / new allowed / digest denied / clean admitted]
  TEST --> ROLL[Approved controlled workload rollout]
  ROLL --> CHECK[Inspect all running Pod imageIDs, secrets, sessions, audit]
  CHECK --> CLOSE{Evidence complete?}
  CLOSE -->|No| INVESTIGATE[Keep incident open; record gap]
  CLOSE -->|Yes| DONE[Recovery + monitoring + postmortem]
```

### 12.2. Practical Phased Sequence

| Phase | Owner | Inputs | Approved actions | Exit criteria |
| --- | --- | --- | --- | --- |
| TRIAGE | IR commander | Alert, time window, asset IDs | Classify exposure vs. misuse, assign owners | Impact map, case ID, confidence |
| FREEZE | CI/registry owner | Affected repo, project, digest | Hold release lane, restrict publish identities | Zero new unauthorized promotions |
| PRESERVE | Forensics/IR | Audit/CI/registry/K8s | Snapshot metadata/logs and chain of custody | Evidence references + hashes |
| CREDENTIAL | Identity/DB/registry owners | Old credential IDs/scopes | Revoke/rotate per verifier and owner approval | Old negative + new positive |
| ARTIFACT | Supply-chain security | Index/child digests, signers | Block affected digests, update trust/releases | Negative admission + clean positive |
| RUNTIME | SRE/Kubernetes owner | Live Pods, `imageID`s, sessions | Rolling replacement/containment; node review if needed | Zero unmanaged running affected instances |
| RECOVERY | Service owner | Trusted release + new credentials | Canary then rollout + SLO checks | Business ops restored, policies enforced |
| CLOSE | IR commander | Full test matrix | Residual risk/retention/postmortem | Evidence-backed closure |

### 12.3. Time-Bounded Change Approvals

Decisions must record **who/what/where/when/why/how**: exact registry repo, digest, namespace, SA/credential ID, tests, blast radius, rollback, and expiry. An emergency exception admitting a **trusted new digest** may be needed to recover, yet never open `allow all images` or enable `privileged` namespace-wide. Audit every break-glass action and alert if exceptions outlive deadlines.

### 12.4. Four Mandatory Verification Checks

1. **Old token negative:** exact old credential (or issuer proof of invalidation) rejected by the right verifier across dangerous scopes.
2. **New token positive:** authorized consumer works with the new credential without broad extra privileges.
3. **Affected image negative:** new Pod requests referencing the affected digest denied by active admission/CI gates.
4. **Trusted image positive + runtime inventory:** approved clean digest deploys, live Pod `imageID`/container IDs verified, and older Pods handled within scope.

If any check remains unexecuted, overall status is **`PARTIAL_CONTAINMENT` or `INCONCLUSIVE`**, never `RESOLVED`.

### 12.5. Never Confuse Token Rotation with Signing-Key Rotation

A registry robot token for pushing/pulling differs from a signing private key or OIDC signer identity. Revoking a PAT stops new pushes yet **does not untrust old signatures**; rotating a root CA signer carries wide blast radius affecting multiple teams' policies. Draft separate change plans for publisher credentials, image signers/trust policies, and workload pull identities—each with its own owner, test, and rollback.

### 12.6. Recover with Verified Images, Not Merely "Newer Images"

An image tag with a newer timestamp built on a compromised runner is not trusted. Recovery baselines require reviewed source revisions, trusted builders, immutable digests, dependency/SBOM scans, fresh signers/policies, admission passes, and canary health. Audit build logs/layers/caches for leaked secrets and **rebuild** upon contamination—never just bump tags to look fixed.

## 13. Lab A — Testing Revocation and Image-Blocking Logic on Synthetic JSONL

### 13.1. Objective and Prerequisites

This lab is **100% offline**. Learners need no registries, clusters, cloud IAM, networks, root, or real tokens. JSONL data uses **synthetic identifiers and digests**. Learners use `jq` on their study machine (where permitted) to verify rule logic, separate authn/authz, and spot remaining runtime instances. Zero real API calls.

`sha256` strings in the fixture are **deliberately repeated 64 `a`/`b` characters** for readability and represent no real artifacts. `credential_id` values are synthetic names, **not bearer tokens**.

### 13.2. Create Study Data by Copying the JSONL Block

Save the **exact 11 lines** below as `ir-events-lab.jsonl` in a personal sandbox folder. This is a learner step, not a file written by a worker outside Markdown lessons.

```jsonl
{"id":"evt-101","kind":"auth","credential_id":"registry-robot-v1","phase":"before","operation":"push","result":"ALLOW","verifier":"sandbox-registry"}
{"id":"evt-102","kind":"auth","credential_id":"registry-robot-v1","phase":"after","operation":"push","result":"DENY","verifier":"sandbox-registry"}
{"id":"evt-103","kind":"auth","credential_id":"registry-robot-v2","phase":"after","operation":"push","result":"ALLOW","verifier":"sandbox-registry"}
{"id":"evt-104","kind":"auth","credential_id":"registry-robot-v2","phase":"after","operation":"admin-delete","result":"DENY","verifier":"sandbox-registry"}
{"id":"evt-105","kind":"auth","credential_id":"payments-db-v1","phase":"after","operation":"db-read","result":"DENY","verifier":"sandbox-database"}
{"id":"evt-106","kind":"auth","credential_id":"payments-db-v2","phase":"after","operation":"db-read","result":"ALLOW","verifier":"sandbox-database"}
{"id":"evt-201","kind":"image","reference":"demo/payments/invoice@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","phase":"new-admission","result":"DENY"}
{"id":"evt-202","kind":"image","reference":"demo/payments/invoice@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","digest":"sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","phase":"new-admission","result":"ALLOW"}
{"id":"evt-203","kind":"image","reference":"demo/alias/invoice@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","phase":"new-admission","result":"DENY"}
{"id":"evt-204","kind":"image","reference":"demo/payments/invoice@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","phase":"running-pod-inventory","result":"STILL_RUNNING"}
{"id":"evt-205","kind":"image","reference":"demo/unresolved:release","digest":null,"phase":"new-admission","result":"INCONCLUSIVE"}
```

### 13.3. Exercise 1 — Event Counts and Initial State

```bash
# LOCAL ONLY: sends zero requests to registries or Kubernetes APIs.
jq -s '{
  records: length,
  auth_events: ([.[] | select(.kind == "auth")] | length),
  image_events: ([.[] | select(.kind == "image")] | length),
  explicit_denials: ([.[] | select(.result == "DENY")] | length),
  unresolved_image_refs: ([.[] | select(.kind == "image" and .digest == null)] | length)
}' ./ir-events-lab.jsonl
```

**Expected:** `records=11`, `auth_events=6`, `image_events=5`, `explicit_denials=5` (old robot, new robot admin-delete, old DB, affected digest under two refs), `unresolved_image_refs=1`. Strictly **counting synthetic records**, not proof production revocation succeeded.

### 13.4. Exercise 2 — Negative Test of Old Credentials

```bash
jq -cr '
  select(.kind == "auth")
  | select(.phase == "after")
  | select(.credential_id | endswith("-v1"))
  | {id, verifier, credential_id, operation, result}
' ./ir-events-lab.jsonl
```

**Expected:** `evt-102` and `evt-105`, both `DENY`. Do not cite these two events as system-wide revocation proof: registry and database are **two separate verifiers**, and other operations/active sessions remain untested in the dataset.

### 13.5. Exercise 3 — Positive Test *and* Scope Limit of New Credential

```bash
jq -cr '
  select(.kind == "auth" and .phase == "after")
  | select(.credential_id | endswith("-v2"))
  | {id, verifier, credential_id, operation, result}
' ./ir-events-lab.jsonl
```

**Expected:** `evt-103` registry push `ALLOW`, `evt-104` admin-delete `DENY`, and `evt-106` DB read `ALLOW`. A new credential that "works" yet also allows unnecessary registry deletes **fails least privilege**; the fixture verifies that boundary.

### 13.6. Exercise 4 — Block by Digest, Not Tag/Repository Alias

```bash
jq -cr '
  select(.kind == "image")
  | select(.digest == "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
  | {id, reference, phase, result}
' ./ir-events-lab.jsonl
```

**Expected:** `evt-201` and `evt-203` both `DENY` new admissions despite differing repo aliases; `evt-204` shares the digest yet shows `STILL_RUNNING` in runtime inventory. Thus claiming "affected image completely eliminated" remains **false**. Admission denies block only new requests; running instances require separate remediation.

### 13.7. Exercise 5 — Unresolved Image Reference

```bash
jq -cr '
  select(.kind == "image" and (.digest == null or .result == "INCONCLUSIVE"))
  | {id, reference, digest, phase, result}
' ./ir-events-lab.jsonl
```

**Expected:** `evt-205` is `INCONCLUSIVE`, not `ALLOW`. In real clusters, mutable tags or registry outages can prevent digest resolution; policy decides fail-closed/approved exceptions per risk tier rather than admitting blank digests automatically.

### 13.8. Report Lab A Results

```yaml
exercise_id: IR-CONTAINER-LAB-A
data_source: SYNTHETIC_JSONL
expected_records: 11
observed_records: NOT_RUN
old_registry_credential_denied: NOT_RUN
old_db_credential_denied: NOT_RUN
new_credential_positive: NOT_RUN
new_credential_least_privilege_negative: NOT_RUN
affected_digest_blocked_under_aliases: NOT_RUN
affected_running_instance_detected: NOT_RUN
unknown_digest_kept_inconclusive: NOT_RUN
secret_values_used: false
actual_cluster_or_registry_api_called: false
result: NOT_RUN
```

Learners flip `NOT_RUN` to `PASS` only after actually executing commands on the **synthetic file**, observing expected outputs, and recording results. The lab neither proves production cluster security nor authorizes destructive actions.

## 14. Lab B — Tabletop: Rotating Secrets Across Two Versions

### 14.1. Purpose, Model, and Limits

Lab B is a **paper/Markdown** exercise creating zero tokens and connecting to no real databases/registries. Assume `invoice-api` uses database credential `db-v1` in a Kubernetes Secret. `db-v1` is reported leaked in logs; the database supports two parallel accounts, yet a critical Job reads env vars injected at startup.

**Objective:** pick containment/rotation order, catch all consumers, avoid leaving old credentials valid indefinitely, verify both positive/negative checks, and define safe rollback conditions.

### 14.2. Scenario Input

```yaml
exercise_id: IR-CONTAINER-LAB-B
scenario: SUSPECTED_DB_PASSWORD_EXPOSURE
environment: FICTIONAL_TABLETOP
credential_old_id: payments-db-v1
credential_new_id: payments-db-v2
backend_supports_parallel_accounts: true
compromise_confirmed: false
active_attacker_signal: false
affected_consumers:
  - deployment/payments-lab/invoice-api
  - cronjob/payments-lab/daily-settlement
  - workflow/ci-payments-e2e-test
delivery_methods:
  invoice-api: secret-volume
  daily-settlement: env-var
  ci-payments-e2e-test: ci-secret-store
expected_containment: rotate-then-revoke-with-short-approved-overlap
old_sessions_reviewed: false
approval: NOT_ASSIGNED
```

This assumes **no active attacker**; with high-confidence exposure or active abuse, the right answer could be **revoke-first** per owner decision, accepting outages.

### 14.3. Exercise 1 — Analyze Three Consumers and Distinct Actions

| Consumer | Where old value may linger | Real-system rotation action needing owner approval | Positive test |
| --- | --- | --- | --- |
| `invoice-api` Deployment | Secret volume, process config/cache, DB pool | Update approved secret backend, verify projection, app reload/rollout | Canary opens connection with `db-v2` on test DB |
| `daily-settlement` CronJob | Env injected at Job Pod start, CronJob spec, running jobs | Update Secret + verify future Jobs, handle active Job separately | Next scheduled run uses new account |
| `ci-payments-e2e-test` | CI secret store, runner cache, job logs | Revoke old CI variable/lease, swap to short-lived identity if suitable | CI test runs with exact test schema rights |

Pod env vars never auto-update on Secret changes; Secret volume projections may update yet **processes don't always reload**. CronJobs run intermittently; checking only Deployments risks failing on the next scheduled trigger.

### 14.4. Exercise 2 — Correct Ordering and Rollback Path

**Illustrative order for the input's risk tier:**

1. Log approval and preserve DB/audit evidence prior to destructive changes.
2. Narrow old network/DB grants if feasible to lower overlap risk.
3. Create `db-v2` with least privilege, storing it in an approved secret manager.
4. Sync `db-v2` to every listed consumer without printing values.
5. Run positive tests per consumer and monitor error/reconnect rates.
6. Revoke `db-v1` at the **DB server** before the overlap deadline.
7. Run negative test on `db-v1` using a sandbox identity; inspect active DB sessions, pools, and delayed Jobs.
8. Monitor for 24h or an approved window justified by transaction/cron schedules rather than picking arbitrary static numbers for production.

If rolling back code, **never re-enable leaked `db-v1`**. Fix forward with `db-v2`-compatible code or an approved temporary least-privilege identity. If revoke-first drops availability, escalate to the Incident Commander and follow recovery protocols—never restore compromised credentials for convenience.

### 14.5. Exercise 3 — Determine Final Status

Suppose post-rollout:

- `invoice-api` canary succeeds with `db-v2`.
- `daily-settlement` CronJob template updated, yet **one already-running Job** still holds a `db-v1` session.
- CI e2e tests switched to `db-v2` and no longer log values.
- Backend revoked `db-v1` for new connections, yet lacks evidence active sessions terminated.

**Correct conclusion:** `PARTIAL_CONTAINMENT`, not `ROTATION_VERIFIED`; handle the active Job/session with the owner and audit backend grants. "New key works" does not prove "old key fails everywhere."

### 14.6. Lab B Worksheet

```yaml
lab: SECRET_ROTATION_TABLETOP
approval_recorded: NOT_DONE
old_credential_backend_disabled: NOT_RUN
new_secret_version_created: NOT_RUN
deployment_new_credential_positive: NOT_RUN
cronjob_next_execution_checked: NOT_RUN
ci_runner_secret_store_updated: NOT_RUN
active_sessions_reviewed: NOT_RUN
old_credential_negative_verified: NOT_RUN
backup_and_log_exposure_assessed: NOT_RUN
result: INCONCLUSIVE
```

### 14.7. Challenge Questions

- If an attacker is active during overlap, how must the strategy change?
- If the DB allows only one password per user, can you do dual-account migration or do you need maintenance?
- If the Secret CSI driver reports sync OK yet the app still uses the old connection, which layer needs evidence?
- If an encryption key leaked instead of a password, why can't you immediately delete the old key?
- If a Job was scheduled just before the Secret changed, which value will it use?

**General answers:** Evaluate verifier/backend, active sessions, Pod lifecycles, and service dependencies. Never infer from a Kubernetes Secret `resourceVersion` or green CI build that all consumers rotated.

## 15. Lab C — Read-Only Inventory of Kubernetes Runtime and Image References

### 15.1. Scope and Permissions

Lab C applies strictly to a **sandbox cluster where the owner granted metadata read access**. Never install admission webhooks, edit Namespace labels, delete Secrets/Pods/images, mint ServiceAccount tokens, or touch runtime sockets. If lacking read access in the approved namespace, mark `NOT_RUN/NOT_AUTHORIZED` and continue with Lab A's synthetic dataset.

### 15.2. Preflight Before Querying Kubernetes

```bash
# READ ONLY. Confirm kubeconfig actually targets the sandbox per platform owner.
kubectl config current-context
kubectl auth can-i list pods -n <approved-namespace>
kubectl auth can-i list deployments -n <approved-namespace>
kubectl auth can-i list jobs -n <approved-namespace>
kubectl auth can-i list serviceaccounts -n <approved-namespace>
```

`can-i=yes` proves only that the client principal can query the API verb/resource per authorizer; it does not authorize handling every tenant's data under organizational policy. Never use `--as`/impersonation unless explicitly granted.

### 15.3. Read Running Pod Image Identity and ServiceAccount Associations

```bash
# READ ONLY: filter required fields; never dump env or Secret values.
kubectl -n <approved-namespace> get pods -o json \
  | jq '[.items[] | {
      pod: .metadata.name,
      pod_uid: .metadata.uid,
      node: .spec.nodeName,
      service_account: .spec.serviceAccountName,
      phase: .status.phase,
      containers: [.status.containerStatuses[]? |
        {name, image, imageID, containerID, ready}],
      init_containers: [.status.initContainerStatuses[]? |
        {name, image, imageID, containerID, ready}],
      ephemeral_containers: [.status.ephemeralContainerStatuses[]? |
        {name, image, imageID, containerID, ready}]
    }]'
```

This is a **metadata-only read**; in real environments it can still expose internal paths/repo names, so keep outputs in an audit store. An `imageID` may reflect a runtime-resolved manifest digest rather than the index digest; reconcile via OCI registry/SBOM provenance. Pods lacking `containerStatuses` may not have started yet—never mark them "free of affected image."

### 15.4. Read Controller Desired Image References

```bash
# READ ONLY: Deployment Pod template references in approved namespace.
kubectl -n <approved-namespace> get deployments -o json \
  | jq '[.items[] | {
      name: .metadata.name,
      uid: .metadata.uid,
      revision: .metadata.annotations["deployment.kubernetes.io/revision"],
      containers: [.spec.template.spec.containers[] |
        {name,image,imagePullPolicy}],
      init_containers: [.spec.template.spec.initContainers[]? |
        {name,image,imagePullPolicy}],
      image_pull_secrets: [.spec.template.spec.imagePullSecrets[]?.name]
    }]'
```

Never print `dockerconfigjson` Secret contents. Expand inventory across DaemonSets, StatefulSets, CronJobs, Jobs, ReplicaSets, custom operators, admission-injected sidecars, and image volumes per API version; scanning Deployments alone **cannot** certify the cluster clean.

### 15.5. Check Kubernetes ServiceAccount Mapping Metadata

```bash
kubectl -n <approved-namespace> get serviceaccounts \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid'
kubectl -n <approved-namespace> get pods \
  -o custom-columns='NAME:.metadata.name,POD_UID:.metadata.uid,SA:.spec.serviceAccountName'
```

Do not mint a `TokenRequest` token just to inspect `aud/exp`, read Secret values, or run `kubectl exec ... printenv`. `RoleBindings`/`ClusterRoleBindings` can grant indirect permissions, so if a suspect token looks over-privileged, platform security must run a full effective RBAC review for that exact SA rather than grepping one RoleBinding.

### 15.6. Lab C Test Matrix

| ID | Check | Expected if authorized | Do not infer |
| --- | --- | --- | --- |
| LAB-C-01 | Context/Namespace confirmed by owner | Valid scope | "List permission" means modify rights |
| LAB-C-02 | Pod `imageID`/`containerID` inventory | Each started container carries identity | No other caches/binaries exist |
| LAB-C-03 | Deployment image refs | Desired templates listed | Pods actually finished rolling out |
| LAB-C-04 | ServiceAccount UID ↔ Pods | Can map Pod owner/principal metadata | Specific tokens were revoked |
| LAB-C-05 | Unresolved image digest mapping | `INCONCLUSIVE`/registry metadata pending | Affected digest allowed |
| LAB-C-06 | Auditor lacks permissions | `NOT_AUTHORIZED` | "Zero affected Pods" |

### 15.7. Lab C Worksheet

```yaml
exercise_id: IR-CONTAINER-LAB-C
environment: APPROVED_K8S_SANDBOX_ONLY
cluster_context: NOT_VERIFIED
namespace: NOT_PROVIDED
read_only_rbac: NOT_VERIFIED
pod_uid_imageid_inventory: NOT_RUN
controller_template_coverage: NOT_RUN
registry_index_child_digest_mapping: NOT_VERIFIED
serviceaccount_uid_mapping: NOT_RUN
image_admission_policy_status: NOT_VERIFIED
affected_running_pods: NOT_ASSESSED
secret_values_read: false
destructive_operations_executed: false
decision: INCONCLUSIVE
```

### 15.8. Lab Scope Conclusions

Lab C **does not verify token revocation effectiveness** and does not prove admission blocking, lacking backend verifier access or policy creation rights. It gathers reliable metadata strictly within granted RBAC. Real revocation/admission checks require identity/security owners supplying sanitized negative/positive outcomes from policy-enforced sandboxes. Never use production credentials or run destructive commands to fill missing evidence.

## 16. Lab D — Verifying Admission Denies via Server-Side Dry-Run in an Approved Sandbox

### 16.1. Objective and Principles

This is an **optional lab**, executed only if the platform owner provisioned a **sandbox namespace and admission policy blocking the synthetic digest**. Learners **do not create/modify policies**. Verify using `--dry-run=server`, creating no real Pods and pulling no images. If lacking a scoped sandbox/policy, replace with a simulation table and mark `NOT_RUN`.

Note: server-side dry-run **may invoke admission webhooks declared side-effect-free**, yet persists no object; if a webhook lacks dry-run support, the request may fail for that reason. Run only on approved sandboxes—never probe production to measure policy impact.

### 16.2. Mandatory Preconditions

- Platform provides cluster context and sandbox namespace, with owner confirming **zero real user data**.
- Platform deployed a test-only denylist: exercise digest `sha256:aaaaaaaa...` denied; approved test release `sha256:bbbbbbbb...` allowed.
- Image admission policy records `policy_revision`, with signature/trust behavior tested separately.
- User holds `create pods` dry-run permission; RBAC denial prevents concluding anything about image admission policies.
- No hidden admission namespace exclusions/exceptions exist.
- Both fixtures share valid Pod `securityContext` settings so PSA denies do not interfere.

### 16.3. Negative Fixture — Blocked Image Digest

```yaml
# FILE: blocked-pod-fixture.yaml
# NEGATIVE, USE ONLY WITH --dry-run=server in an approved SANDBOX.
apiVersion: v1
kind: Pod
metadata:
  name: deny-affected-image-fixture
  namespace: incident-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: synthetic-app
      image: registry.example.invalid/ir/synthetic@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
```

**Expected only when preconfigured image policy matches:** API request returns `DENY` with a reason citing the blocked digest/incident policy. If `admitted`, that is a **FAIL of expected deny** (or missing properly scoped policy); **never drop `--dry-run=server` to "retry."** A `Forbidden` error from RBAC or `PodSecurity` is not proof of image denial.

### 16.4. Positive Fixture — Approved Clean Image

```yaml
# FILE: clean-pod-fixture.yaml
# POSITIVE, USE ONLY WITH --dry-run=server; digest is a test placeholder.
apiVersion: v1
kind: Pod
metadata:
  name: allow-clean-image-fixture
  namespace: incident-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: synthetic-app
      image: registry.example.invalid/ir/synthetic@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
```

In an admission policy **checking only image reference/digest strings**, the positive fixture may pass even if no real image exists (since no Pod pulls). If the policy calls an external registry/signature verifier, the test image must be a **real lab registry artifact trusted by signer/policy**; these placeholders might reject due to unresolvability rather than wrongly blocking clean images. Document this upfront before running.

### 16.5. Dry-Run Commands, Zero Persistence

```bash
# Only on a platform-designated SANDBOX with verified context.
kubectl config current-context
kubectl get namespace incident-lab --show-labels
kubectl auth can-i create pods -n incident-lab

# DO NOT omit --dry-run=server. Files must be lab-created fixtures.
kubectl apply --dry-run=server -f ./blocked-pod-fixture.yaml
kubectl apply --dry-run=server -f ./clean-pod-fixture.yaml
```

These commands create no persistent Pods. Never run live `kubectl create/apply`, `kubectl delete`, or edit admission webhooks to force expected outputs. If a third-party admission component lacks dry-run support, record `NOT_RUN/INCONCLUSIVE` and consult the owner rather than applying live to production.

### 16.6. Expected vs. Observed

| ID | Fixture | Expected if image policy works | What to investigate on failure |
| --- | --- | --- | --- |
| LAB-D-01 | Blocked digest `aaaa...` | `DENY` by image incident policy | Policy selector, denylist version, digest normalization, Pod scope |
| LAB-D-02 | Clean digest `bbbb...` | `ALLOW` by image policy | Registry/signer/other admission/quotas |
| LAB-D-03 | Insufficient RBAC to create Pods | RBAC `DENY` | Never treat as image-policy PASS |
| LAB-D-04 | Namespace uses PSA warn only | Warnings do not block images | Needs separate image policy |
| LAB-D-05 | Registry inaccessible | May `DENY`/`FAIL` per `failurePolicy` | Record failure-mode evidence; do not mark clean/blocked |
| LAB-D-06 | Existing running affected Pod | Admission does not auto-terminate | Needs separate running Pod inventory/approved rollout |

### 16.7. Lab D Worksheet

```yaml
exercise_id: IR-CONTAINER-LAB-D
mode: OPTIONAL_APPROVED_SERVER_SIDE_DRY_RUN
cluster_context: NOT_VERIFIED
namespace: incident-lab
image_policy_revision: NOT_VERIFIED
synthetic_block_digest_configured: NOT_VERIFIED
synthetic_clean_digest_approved: NOT_VERIFIED
auditor_create_dryrun_permission: NOT_VERIFIED
blocked_fixture_response: NOT_RUN
blocked_by_specific_image_policy: NOT_VERIFIED
clean_fixture_response: NOT_RUN
other_admission_denials_excluded: NOT_VERIFIED
existing_pod_imageid_inventory: NOT_RUN
result: INCONCLUSIVE
```

**Never treat one dry-run as proof all runtime images are safe.** It checks a single request against one policy revision at that moment; controller templates/Pod `imageID`s and signer trust still need separate verification.

## 17. Integrated Case Study: Leaked Publisher Token and Replaced Image Tag

### 17.1. Simulated Scenario

A synthetic OCI repository `registry.example.invalid/payments/invoice-api` has tag `stable` previously pointing to digest **B** (known-good). A CI job is suspected of leaking a robot credential holding push rights; audits subsequently show tag `stable` moved to digest **A** (suspicious). The cluster runs 3 replicas of `invoice-api`: 2 Pods report `imageID` matching A, while 1 Pod still runs B from an incomplete rollout. CI also stored a database API token in job logs; no evidence yet shows real data access.

**Key point:** compromise of the **publisher credential** and the **image artifact** are two distinct branches; the database credential leak is a third. Blocking A/revoking the robot PAT does not revoke the DB token, and rotating the DB token does not clean Pod A.

### 17.2. Fictional Timeline

| UTC time (illustrative) | Event | Required evidence |
| --- | --- | --- |
| T0 08:00 | Last trusted build B from approved source revision | Signed provenance, release approval |
| T1 08:12 | CI robot token exposed in debug log | CI run ID, artifact retention, access list |
| T2 08:19 | Registry tag `stable` shifts B → A | Registry push/tag change audit, actor/token ID |
| T3 08:23 | Partial Pod rollout lands A | Pod UID/`imageID`/`containerID`/node |
| T4 08:26 | Runtime detector logs out-of-baseline exec | Sanitized eBPF/Falco/CRI events; hook coverage |
| T5 08:32 | IR commander opens case and freezes release lane | Incident ticket, approvers, scope |
| T6 08:40 | Old publisher token revoked per owner report | Registry issuer status + negative authorization test |
| T7 09:00 | Image digest A added to denylist | Policy revision + negative dry-run |
| T8 09:15 | New DB API credential provisioned | Issuer version IDs, no raw secrets |
| T9 09:30 | Trusted image C rebuilt and re-signed | New source/builder/signer, SBOM/digest |
| T10 10:00 | Canary then production rollout per IR/SRE approval | Pod `imageID`s + availability/error SLOs |
| T11 10:30 | Old DB credential disabled and sessions reviewed | Backend logs, session inventory |

Times are **synthetic** and confirm no real event. Before live operations, require decision logs, rollbacks, and safe service recovery plans.

### 17.3. Recovery Branching Diagram

```mermaid
flowchart TD
    ALERT[Tag stable points to suspicious digest A] --> SNAP[Snapshot audit, Pod imageIDs and source metadata]
    SNAP --> P[Publisher identity compromised?]
    P -->|Yes or likely| R[Revoke publisher token; restrict CI publish]
    P -->|Unknown| T[Investigate token use and registry actor]
    SNAP --> I[Block A index/child digest in release/admission]
    SNAP --> DB[Investigate separate DB credential exposure]
    I --> C[Rebuild clean C from verified source/builder]
    R --> C
    T --> C
    DB --> ROT[Rotate DB credential and verify backend]
    C --> CANARY[Approved canary rollout, clean digest C]
    ROT --> CANARY
    CANARY --> LIVE[Inventory running Pods/Nodes for remaining A]
    LIVE --> D{Old token denied, A absent or isolated, C healthy?}
    D -->|No| HOLD[Keep incident open; remediation gap]
    D -->|Yes| CLOSE[IR signoff and monitoring]
```

### 17.4. Why Simply Pointing Tag `stable` Back to B Is Not Enough

Pointing `stable` back to B stops new tag-based pulls of A, yet Pods already running A stay on nodes. An attacker can point another tag to A or reference digest A directly. CI/GitOps controllers might cache resolutions, and signer/builder trust may have been compromised. You must **deny index/manifest A**, inventory Pod `imageID`s, confirm artifact B remains trusted per source/signer, and execute credential rotation.

### 17.5. Why Simply Deleting Image A from the Registry Is Not Enough

Registry deletion does not kill running container processes and does not purge local node caches. It can also erase manifest/signature evidence before IR preserves it. External mirrors or other registries might still cache the image. SRE and IR must coordinate artifact preservation/quarantine and runtime recovery; never wipe node caches blindly, which can destroy forensic data or break scheduling.

### 17.6. Why Publisher PAT and DB Password Cannot Be Collapsed into "One Credential"

The publisher PAT is verified by the registry; the database password is verified by the DB; an `imagePullSecret` merely delivers registry auth in Kubernetes. Rotating a PAT requires testing repo push/pull; rotating a DB password requires testing app DB operations and active sessions; a cluster ServiceAccount may represent a third identity. **Every verifier needs its own negative test**—there is no single "revoke all" button.

### 17.7. Criteria to Accept Trusted Image C

Promote image C only when source revision is reviewed, builder trust is verified (never reusing an unverified compromised runner), dependency/SBOM/vulnerability checks pass policy, signer identity is uncompromised, OCI digest is pinned, admission passes, canary health passes, and live Pod `imageID`s match C. If C is built on the same compromised builder with a fresh digest, **a new digest does not make malicious code disappear**.

### 17.8. Post-Rollout IR/SRE Checks

- Old registry PAT: backend denied; zero unauthorized pushes post-revocation.
- Old DB credential: backend denied; active sessions/jobs evaluated.
- Digest A: denylist active across all admission scopes; zero uncontrolled running Pods remain.
- B/C: trusted release provenance verified; rollouts and live Pod `imageID`s match.
- Release pipelines: no unauthorized actors can promote; signer trust and rights narrowed.
- Application: latency/errors/data integrity/backup restore paths within approved thresholds.
- Monitoring: SIEM/registry/CRI/CNI/runtime logs covered; zero ongoing suspicious behavior per known indicators.
- Residual risk: gaps and risk-acceptance decisions documented by owners.

### 17.9. Gherkin Acceptance Criteria for the Case Study

```gherkin
Feature: Compromised publisher token and image digest containment

Scenario: Old publisher identity no longer authorizes dangerous actions
  Given the incident owner has revoked registry-robot-v1
  When an approved negative test targets the sandbox registry push operation
  Then the registry verifier denies the old credential
  And the evidence records issuer, scope, time and policy revision

Scenario: Replacement principal is least privileged
  Given registry-robot-v2 has only publish rights for a test repository
  When an approved CI job publishes a trusted test artifact
  Then the registry allows that publish
  And unrelated admin-delete operations remain denied

Scenario: Affected digest is blocked under different references
  Given sha256:aaaaaaaa... is in the active incident denylist
  When a sandbox Pod admission request refers to that digest by any approved alias
  Then the image policy denies the request
  And a separately verified clean digest is not rejected by that rule

Scenario: Existing runtime instances are not hidden by admission results
  Given an existing container has imageID mapping to affected digest A
  When the denylist begins enforcing new Pod admission
  Then the existing container is still tracked as affected until handled
  And the incident remains open until runtime inventory is reconciled

Scenario: Secret rotation is complete only after backend verification
  Given consumers have received payments-db-v2
  When the DB credential issuer rejects payments-db-v1
  And approved health checks succeed with payments-db-v2
  And active sessions have been reviewed
  Then the DB credential rotation may be marked VERIFIED
```

These scenarios are **acceptance criteria**, not live PASS results. When turning them into real tests, bind each scenario to sandbox fixtures, owners, policy versions, reports, and failure/rollback criteria.

## 18. Tracking Progress and Incident Closure Evidence

### 18.1. Never Equate "Command Succeeded" with "Risk Eliminated"

| Claim | Insufficient evidence | Additional evidence required |
| --- | --- | --- |
| "Token revoked" | API returned 200 on revoke call | Negative test at exact verifier, expiry/cache/session context |
| "Secret rotated" | Secret `metadata.resourceVersion` changed | Backend new positive, old denied, process/job/CSI/env consumers updated |
| "Image blocked" | Registry tag deleted | Digest deny active, CI/admission negative, runtime Pod inventory |
| "Pods rolled out new image" | Deployment rollout status green | Pod `imageID`s/container IDs across all replicas/nodes match trusted digest |
| "New signer trusted" | New cert/signature exists | Signer subject/issuer/trust policy, provenance, compromise window reviewed |
| "Abuse stopped" | 0 alerts on one dashboard | Audit/agent coverage, logs, correlation, known indicators, and time window |
| "Recovered" | HTTP 200 on one endpoint | Business transactions, SLOs, dependent CronJobs, backup/rollback tests |

### 18.2. Track Status Independently per Asset

```yaml
# SYNTHETIC control dashboard contract - not live status.
incident_id: IR-CONTAINER-LAB-008
incident_commander: NOT_ASSIGNED
assets:
  registry_publisher_v1:
    backend_revocation: NOT_VERIFIED
    old_credential_negative: NOT_RUN
    new_credential_positive: NOT_RUN
    privilege_scope_test: NOT_RUN
  payments_db_password:
    new_version_distributed: NOT_VERIFIED
    process_and_cronjob_reload: NOT_VERIFIED
    old_version_disabled: NOT_VERIFIED
    active_sessions_reviewed: NOT_RUN
  image_digest_a:
    index_and_children_identified: NOT_VERIFIED
    ci_release_block: NOT_VERIFIED
    pod_admission_block: NOT_VERIFIED
    existing_pods_remediated: NOT_VERIFIED
  trusted_image_c:
    source_and_builder_verified: NOT_VERIFIED
    signer_verified: NOT_VERIFIED
    canary_health: NOT_RUN
    running_imageids_reconciled: NOT_RUN
evidence_custody: NOT_REVIEWED
final_decision: INCONCLUSIVE
```

### 18.3. Verification Control Matrix

| Test ID | Objective | Positive/negative | Evidence source | Owner |
| --- | --- | --- | --- | --- |
| IR-01 | Old registry token denied | Negative | Registry auth audit/test account | Registry owner |
| IR-02 | New registry token works only in scope | Positive + negative outside scope | Registry audit/release job | CI/registry owner |
| IR-03 | Old DB credential rejected | Negative | DB IAM/auth audit | DB owner |
| IR-04 | App new credential works | Positive | Canary business transaction | App SRE |
| IR-05 | Active sessions/CronJobs covered | Inventory + targeted test | DB sessions/Job metadata | App/DB owners |
| IR-06 | Affected digest A blocked | Negative | CI/admission policy response | Supply-chain/platform |
| IR-07 | Clean digest C admitted | Positive | Trusted artifact and canary | Platform/SRE |
| IR-08 | Zero unmanaged running instance A | Inventory | Pod UID/`imageID`/node/status | SRE/IR |
| IR-09 | Signer provenance trusted | Identity/policy verification | Signature and attestation report | Security |
| IR-10 | Zero new attacker actions in covered window | Detection with limits | Registry/K8s/cloud/agent audits | SOC/IR |
| IR-11 | Evidence retained and accessible | Custody audit | Case manifest/checksums | Forensics |
| IR-12 | Rollback path does not restore old secret/image | Negative recovery test | GitOps manifests and runbook | Release owner |

### 18.4. Test Evidence Must State Exact Scope

A solid record captures `incident_id`/`test_id`, exact cluster/env, non-secret actor/principal ID, issuer/verifier, reference digest/Pod UID, expected outcome, redacted observed response code/denial reason, UTC test timestamp, policy/source revision, tool version, and access-controlled evidence link. If testing an old push-capable token only via a read operation, **read-denied does not prove push-denied**; tailor sandboxed tests to the actual risk.

### 18.5. Loss of Visibility Is a Separate Finding

If API audit logs are disabled, registry push events expired, kubelet lacks `imageID`, or Secret consumers lack health probes, a **visibility gap** exists. Never interpret this as clean; report `INCONCLUSIVE` and propose compensating controls. Audit events themselves can contain sensitive metadata requiring redaction/retention and chain of custody.

## 19. Common Mistakes When Revoking Credentials and Blocking Images

| Misconception | Key truth to remember | Appropriate verification |
| --- | --- | --- |
| "Updating the Kubernetes Secret revoked the token." | Secrets only store/distribute; verifiers may be registries/DBs/clouds | Old credential backend negative |
| "Deleting the Pod revokes every credential inside it." | Only specific bound tokens tie to Pods; DB/cloud credentials have separate lifecycles | Inventory per issuer/verifier |
| "Every `TokenRequest` JWT has a per-token revoke API." | Kubernetes has no general central per-token revocation | Bound-object/SA UID/expiry semantics per K8s docs |
| "Deleting a ServiceAccount is harmless." | Can break multiple Pods/CI/automation and alters UID | Consumer inventory, owner/rollback approval |
| "Deleting a RoleBinding expired the token." | RBAC restricts authorization; JWT may still authenticate | Separate authn and authz negative tests |
| "Deleting a legacy token Secret equals deleting an `Opaque` Secret." | Legacy SA tokens are verified by Kubernetes API server; `Opaque` typically by external backends | Check Secret type, issuer, consumers |
| "All ServiceAccount tokens serve only `kube-apiserver`." | May carry custom audiences/external relying parties | Audience, `TokenReview`/JWKS/verifier mapping |
| "Access JWT and refresh token both die on session revoke." | Self-contained JWTs can survive until `exp` unless verifiers enforce revocation | IdP/provider session behavior and expiry |
| "Rotating a cloud IAM source key revokes active sessions." | Temporary sessions may persist until expiry depending on provider | Explicit deny/provider session audit |
| "A registry PAT only pulls images." | Tokens can hold push/delete/admin scopes | Review issuer scopes, audit operations |
| "Updating `imagePullSecret` disables the robot token." | Old credential still works directly against the registry | Revoke at registry, old auth negative |
| "Registry auth is a Kubernetes ServiceAccount token." | Two distinct identities/verifiers | Separate records and negative tests |
| "Secret volume update means app uses new value instantly." | Kubelet eventual consistency plus app caching | Version projection + app/backend positive |
| "Secret env var auto-updates when Secret changes." | Running process env never updates automatically | Controlled Pod recreation/health test |
| "`subPath` Secret volume auto-updates like normal mounts." | `subPath` never receives automated Secret updates | Replace Pod/mount per runbook |
| "Changing DB password disconnects all old connections." | Connection pools/sessions can remain open | DB active session inventory + backend disable |
| "Keeping both old/new credentials long-term is best practice." | Overlap extends the compromise window | Deadline, TTL, owner approval, old negative |
| "Every credential should be revoke-first." | Encryption keys or shared services risk data loss/outages | Classify asset, backend, risk tier |
| "Every credential should be rotate-first for zero downtime." | Confirmed high-risk leaks may mandate immediate revocation | IR risk decision and containment evidence |
| "Deleting the old encryption key is always safest." | Encrypted data/backups may become permanently unreadable | Rewrap/re-encrypt/restore validation |
| "Once a new cert is installed, no client trusts the old cert." | Trust bundles, caches, and revocation checks vary | TLS/PKI verifier tests |
| "Removing a token from Git `HEAD` ends exposure." | Git history, CI logs, backups, attacker copies retain value | Issuer revoke + source remediation + retention |
| "Pointing tag `stable` to a clean digest blocks old images." | Attackers can pull old digests/aliases directly | Digest block + actual Pod `imageID` scan |
| "Tag `v1.2.3` is immutable." | Registries may allow tag overwrites | Digest pinning + registry immutability policy |
| "Newer digest means cleaner image." | Compromised builders can produce new digests carrying malicious code | Trusted builder/source/provenance/SBOM |
| "One image has one SHA across all architectures." | Multi-platform indexes and child manifests have distinct digests | OCI index → platform mapping |
| "`imageID` always equals the digest in Pod spec." | Runtime/manifest/index references can differ | CRI status + registry manifest resolution |
| "Deleting a manifest from registry kills running containers." | Running containers persist; local caches may remain | Running Pod inventory/controller rollout |
| "`imagePullPolicy: Always` is an image admission block." | It forces pulls/resolution without checking signers/denylists | Separate image policy deny test |
| "`AlwaysPullImages` checks signatures and SBOMs." | It enforces pull authorization, not trust checks | Signature/provenance admission policy |
| "CEL policies query registries and verify Cosign signatures." | CEL evaluates request data/params only, lacking default remote OCI trust | Trusted external resolver/verifier component |
| "`ImagePolicyWebhook` updates running Pods." | Admission gates requests, never terminating running Pods | Runtime inventory + controlled replacement |
| "Deployment created successfully means Pods pass image policy." | Controller Pod creation can be denied afterward | ReplicaSet events + actual Pod readiness/`imageID`s |
| "Scanning `containers[]` alone suffices." | Init/ephemeral containers, hooks/CRDs/image volumes can slip past | Full Pod/template coverage per version |
| "Blocking a digest in registry blocks all aliases." | Repo aliases/mirrors and caches differ | Canonical digest/index/manifest inventory |
| "A release image with a valid signature cannot be compromised." | Signers/build environments can be compromised | Signer/issuer/subject + provenance + exposure window |
| "One positive test proves secret rotation is complete." | Needs old negative, all consumers, and sessions | Positive + negative + coverage |
| "Old auth returning `403` means token authentication died." | `403` can mean authorization denial while token still authenticates | Provider-specific 401/403 semantics, principal test |
| "No `401` alerts means attacker stopped using token." | Logging/retention/clock coverage may be incomplete | Issuer audit + independent detection health |
| "Halting all CI/GitOps is completely safe." | Can block emergency fixes, key rotations, and clean rollouts | Scoped freeze + controlled recovery lane |
| "Deleting a Kubernetes Namespace is clean containment." | Can destroy PVCs, workloads, and forensic evidence | IR/SRE approval, backup/reclaim review |
| "Image quarantine means deleting the artifact." | Must preserve hash/provenance evidence and block consumers | Registry quarantine + admission + runtime controls |
| "Rollback always returns the system to safety." | Rollback can reintroduce image A/secret v1 or old CI trust | Rollback manifests checked against current denylist |
| "No evidence of misuse means no IR needed." | Dangerous exposures still require containment | Risk classification and evidence gaps |
| "Testing once in production proves safety." | Negative tests can break services or leak credentials | Synthetic sandbox tests and approved evidence |

## 20. Role-Based Incident Response Checklists

### 20.1. IR Commander and SRE Triage Checklist

- [ ] Incident ID, severity, and UTC timeline created; IR commander, Identity, Registry/CI, Platform, Service SRE, and Forensics owners assigned.
- [ ] **Suspected exposure**, **observed unauthorized use**, and **confirmed compromise** separated without guessing beyond evidence.
- [ ] All credential issuers/verifiers, old IDs, scopes, audiences, TTLs, and session traits identified.
- [ ] Affected OCI repos/tags/digests/index/child manifests/signers/builders and suspect time windows listed.
- [ ] Dependency graph built from CI/registry → image → Pod/runtime and SA/Secret → backends/callers.
- [ ] Service dependencies, CronJobs/CI jobs/DR consumers, app rollout, and rollback constraints documented.
- [ ] Evidence sources/retention, access rights, and data protection requirements established.
- [ ] Containment scope decided: revoke-first vs. rotate-first with overlap deadline.
- [ ] Release lane hold/quarantine approved without breaking recovery lanes.
- [ ] Availability risks reviewed: fail-open admission, registry outage, DB sessions, and data integrity.

### 20.2. Identity/Token Revocation Checklist

- [ ] Old credential revoked/disabled at the **exact backend issuer/verifier** per policy, not just deleting copies.
- [ ] Kubernetes bound ServiceAccount tokens distinguished from legacy SA Secrets and external tokens.
- [ ] If altering SA UID or Pod lifecycles, all consumers reviewed and downtime/rollbacks approved.
- [ ] Expiry/RBAC/Cloud IAM restrictions paired with positive/negative tests; authn and authz separated.
- [ ] Registry token pull/push/delete scopes audited; v2 credential narrower than v1.
- [ ] CI OIDC trust conditions (issuer/audience/subject/environment) and temporary cloud sessions reviewed.
- [ ] Refresh/session invalidation distinguished from access JWT TTLs and relying party caches.
- [ ] Exposed signing keys/trust roots receive dedicated rotation plans and exposure-window artifact audits.
- [ ] Issuer audit proves old identity can no longer execute dangerous ops, with timestamps/context.
- [ ] Where old tokens cannot be safely tested directly, sanitized owner attestations obtained and coverage gaps noted.

### 20.3. Secret Rotation Checklist

- [ ] Database/API/TLS/encryption/registry/CI credentials classified by verifier and consumers.
- [ ] New credentials generated via approved secret manager/KMS/issuer; never copied into Git/logs/tickets.
- [ ] New scopes limited to exact operations/resources, stripping excess admin rights.
- [ ] Stale Secret env vars, volume projection delays, `subPath` limits, CSI/external syncs, and app caches handled.
- [ ] Every Deployment/StatefulSet/Job/CronJob/CI runner/DR consumer tracks cutover status individually.
- [ ] Positive test of new secret uses approved synthetic/test resources without logging literal values.
- [ ] Old secret rejected by backend verifier; overlap deadline closed.
- [ ] Active DB sessions, connection pools, and delayed Jobs inspected.
- [ ] Encryption keys have rewrap/re-encrypt and backup/restore plans prior to destruction.
- [ ] TLS/mTLS cert trust/issuer/client behavior tested with PKI owner.
- [ ] Old secrets retired from active stores and leak sources addressed per retention policy.
- [ ] Application rollbacks avoid reusing compromised credentials or reopening overly broad roles.

### 20.4. Affected Image Blocking Checklist

- [ ] Exact affected digest(s) and platform index/child manifests captured, not `repo:tag` alone.
- [ ] Tag history, registry push/pull audits, builder/source revisions, and signer/attestations preserved.
- [ ] Repo mirrors/aliases/digest references reviewed beyond a single tag.
- [ ] CI/release gates stop promoting affected digests or suspect builder/signer trusts.
- [ ] Registry quarantine restricts exact artifact/publisher permissions without destroying evidence.
- [ ] Kubernetes admission policies deny affected digests on new Pod creations/ephemeral paths in scope.
- [ ] CI scans Pod templates (Deployments/StatefulSets/DaemonSets/Jobs/CronJobs/CRDs) pre-deploy.
- [ ] Negative sandbox server-side dry-run for blocked digest and positive for trusted digest executed where supported.
- [ ] `failurePolicy`/timeouts/namespace selectors/break-glass have owners and avoid unintended fail-open gaps.
- [ ] Live running Pod `imageID`/`containerID`/Pod UID/nodes inventoried; registry block never assumed to kill Pods.
- [ ] Node image caches/exposure assessed per incident; avoid blind runtime wiping before forensics.
- [ ] Clean new digest built from trusted source/builder with verified signer/provenance/SBOM/scan.
- [ ] Canary/rollout health + data integrity passed; GitOps prevented from reverting to old digest.

### 20.5. Incident Verification/Closure Checklist

- [ ] Every asset logs owner, verifier, old/new version, test ID, expected/observed outcome, and timestamp.
- [ ] Negative test on old credential and positive test on least-privilege new credential documented.
- [ ] Negative test on affected digest and positive test on trusted image per policy revision documented.
- [ ] Zero unmanaged running Pods use the affected image, or approved isolation/risk acceptance recorded.
- [ ] Zero active sessions use old credentials outside documented approved exceptions.
- [ ] Backend/registry/K8s/API logs healthy with adequate coverage; unknown gaps disclosed.
- [ ] Evidence retained restricted, redacted, with intact chain of custody.
- [ ] Root cause fixed in source, CI secrets, registry permissions, signing trust, Pod policies, or workloads.
- [ ] Recovery avoids restoring old keys/images/issuer trusts; rollback/DR paths also tested.
- [ ] IR commander and service owner sign off on residual risk; postmortem/regression tests created.

### 20.6. Final Status Labels

| Status | When appropriate |
| --- | --- |
| `EXPOSURE_CONFIRMED` | Credential/image leak verified; misuse not established |
| `ACTIVE_COMPROMISE_SUSPECTED` | Evidence of unauthorized actions; scope still under determination |
| `CONTAINMENT_IN_PROGRESS` | Policy/credential changes applying; verification incomplete |
| `PARTIAL_CONTAINMENT` | Some old credentials/digests/sessions/running Pods remain unhandled |
| `CREDENTIAL_ROTATION_VERIFIED` | Old denied/new positive + consumers/sessions verified within scope |
| `IMAGE_BLOCK_VERIFIED` | New affected admission denied + trusted positive; still requires runtime check |
| `RUNTIME_RECOVERY_VERIFIED` | Live instances migrated to trusted digest or isolated per approval |
| `INCONCLUSIVE` | Missing permissions, lost logs, parser/scanner failure, or unexecuted tests |
| `RESOLVED_WITH_RESIDUAL_RISK` | Owner approves closure despite controlled remaining exceptions/gaps |
| `CLOSED_VERIFIED` | All exit criteria and evidence retention met |

## 21. Self-Assessment Questions with Answers

### Q1. Why is updating a Kubernetes Secret holding a DB password not equivalent to revoking it?

**Answer:** Kubernetes Secrets merely store/distribute values. The database verifies the password, so the old password must be rejected by the DB. Processes may hold old values in env/memory, connection pools, or active sessions. Require **DB-side old negative**, app new positive, and consumer/session inventories.

### Q2. Is there a single general API to revoke individual `TokenRequest` ServiceAccount tokens prior to expiry?

**Answer:** There is no general central per-token revocation API for `TokenRequest` tokens. For bound tokens, deletion/UID lifecycles of the Pod/ServiceAccount/bound object and token TTL govern validity; verify directly against the Kubernetes API server and external relying parties. Deleting/recreating an SA to rotate its UID carries heavy blast radius and requires an approved IR plan.

### Q3. If the ServiceAccount's RoleBinding is removed, is the token still valid?

**Answer:** The token may still **authenticate** while losing **authorization** for specific operations. Separate authn from authz, inspect other RoleBindings/ClusterRoleBindings and off-cluster verifiers, and never claim a token was revoked solely from RBAC edits.

### Q4. Why is rotating a CI PAT insufficient when an image is suspected compromised?

**Answer:** PAT rotation stops future pushes/pulls using the old credential, yet **already-pushed artifacts** and running Pods remain. You still need digest/index inventories, registry/release quarantine, admission denies, provenance/signer checks, trusted rebuilds, and rollouts.

### Q5. Under `imagePullPolicy: Always`, does deleting the tag prevent all new Pods from running the affected image?

**Answer:** No. The policy triggers runtime pull/resolution, yet cached contents, direct digest refs, mirrors, and mutations behave differently, and it verifies neither signatures nor denylists. Enforce image digests/trust at admission/pipelines and audit runtime `imageID`s.

### Q6. Is an image index digest sufficient to check all running Pods?

**Answer:** Check both manifest indexes and platform-specific child manifests/`imageID`s. OCI runtimes may report IDs at differing levels. Map across repositories/indexes/children/OS-arch/nodes and live Pod container statuses; never compare strings blindly without knowing semantics.

### Q7. When choose rotate-first vs. revoke-first?

**Answer:** Risk owners decide. Confirmed active privilege abuse favors rapid revoke/containment. Suspected lower-risk leaks on backends supporting dual keys may use brief rotate-first to preserve SLOs, bounding the risky overlap with TTLs/monitoring/approval. For encryption keys, verify data/backup decryptability prior to destruction.

### Q8. Do Secret volumes and env vars share identical update semantics?

**Answer:** No. Standard Secret volume projections update via **eventual consistency**, though apps may fail to reload; `subPath` never auto-updates; running process env vars never auto-update. Account for kubelet sync/caches, app reloads, Pod recreation, and backend checks.

### Q9. Why can't you declare "image safe" when server-side dry-run denies the blocked fixture?

**Answer:** Denial proves only that **one admission request** in that namespace/policy revision was rejected. Running Pods stay alive, and other controllers/ephemeral containers/CRDs may differ in scope. Also require signed clean digest positive tests, runtime `imageID` reconciliation, and release source remediation.

### Q10. Is rolling back to an image B signed pre-incident always safe?

**Answer:** Only if image B and its signer/builder/source provenance remain trustworthy across the exposure window and current policy. If the signing identity/builder was already compromised earlier, old signatures are insufficient. Rollbacks must never restore old secrets, vulnerable runtime configs, or affected artifacts.

### Q11. Does `Forbidden` when an auditor calls the Kubernetes API prove the token was revoked?

**Answer:** No. `Forbidden` usually reflects authorization or lacking auditor permissions; `Unauthorized` reflects authentication, yet exact HTTP semantics vary by verifier. Test the exact principal/operation safely with issuer/owner attestations and logs.

### Q12. When a Secret token leaks in Git history, is deleting the file from HEAD enough?

**Answer:** No. History/caches/clones/CI logs/backups and attacker copies retain the value. Revoke the old credential at its issuer, create a least-privilege replacement, eliminate the leak source, manage retention, and enable secret scanning. Git history rewrites risk collaboration/evidence loss and belong solely to repo/IR owners.

### Q13. When can an incident be closed?

**Answer:** When **scoped, timestamped records** confirm old credential negative, new credential positive, affected digest denial, trusted digest admission and live Pod verification, active sessions/consumers handled, service SLOs met, forensic evidence preserved, and owners sign off on residual risks. If any critical layer lacks proof, mark `PARTIAL_CONTAINMENT` or `INCONCLUSIVE`.

### Q14. Why shouldn't a CI runner automatically delete registry artifacts upon detection?

**Answer:** It can wipe manifest/index/signature evidence needed to scope blast radius, and a compromised runner cannot be trusted to execute containment. IR/registry owners must preserve and quarantine by repo/digest with approval while updating admission/runtime controls.

### Q15. If a new token holds broader permissions than the old token, does rotation pass?

**Answer:** No. Recovery requires **least privilege**: positive tests for permitted ops and **negative tests for unpermitted ops**. Never grant extra admin permissions merely because backend rotation makes it convenient.

## 22. Official References and Verification Guidance

Consult these references against your **actual Kubernetes minor version, issuers, runtimes, registries, CI systems, and cloud providers**. Never take a sample YAML or deletion command from docs and run it on production without IR/platform owner approval.

### 22.1. Managing ServiceAccounts, Secrets, and Images in Kubernetes

1. [Kubernetes — Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/): `TokenRequest`, bound tokens, legacy token Secrets, per-token revocation limits, and object lifecycles; primary source for Kubernetes token incident workflows.
2. [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): `automountServiceAccountToken`, projected tokens, audience/expiration, and Pod config.
3. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identity model and ServiceAccount scope.
4. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret types, volume projections, eventual updates, env/`subPath` limits, and security considerations.
5. [Kubernetes — Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): permission restriction, encryption, access policies, and exposure minimization.
6. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): tag/digest semantics, `imagePullPolicy`, cache/pull behavior, and `imageID` considerations.
7. [Kubernetes — Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): `AlwaysPullImages`, `ImagePolicyWebhook`, extension points, and admission semantics.
8. [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): validating/mutating webhooks, failure modes, selectors/side effects.
9. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL rules/Bindings and limits of admission-only checks.
10. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): `RoleBinding`/`ClusterRoleBinding`, effective permissions, and ServiceAccount identities.
11. [Kubernetes — Kubelet Image Credential Provider](https://kubernetes.io/docs/tasks/administer-cluster/kubelet-credential-provider/): dynamic registry credential distribution; not equivalent to revoking backend tokens.

### 22.2. OCI, Signatures, and Supply-Chain Trust

12. [OCI — Image Format Specification](https://github.com/opencontainers/image-spec/blob/main/spec.md): manifests, configs, layers, digests, and optional indexes.
13. [OCI — Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md): indexes and platform manifest descriptors.
14. [OCI — Distribution Specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): registry APIs and digest/reference semantics.
15. [Sigstore Cosign — Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/): verifying OCI digest-bound signatures, signer identities/OIDC issuers, and claims.
16. [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/spec/): build provenance, trust boundaries, and release assurances.

### 22.3. Incident Response and Operations Guidance

17. [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): continuous IR management aligned with cybersecurity risk management (final publication April 2025).
18. [CISA — Federal Government Cybersecurity Incident and Vulnerability Response Playbooks](https://www.cisa.gov/resources-tools/resources/federal-government-cybersecurity-incident-and-vulnerability-response-playbooks): containment, access control, credential rotation, evidence preservation, recovery, and decision records.
19. [GitHub Actions — Security hardening with OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect): example identity federation/`audience`/`subject` and trust scoping; claims/permissions vary per CI/IdP.
20. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): inventory, rotation, lifecycles, audits, and leak prevention.

### 22.4. Principles for Consulting Docs in Real Incidents

- **Pin versions and scope:** Kubernetes server minor, runtime/CRI, registry product/version, CI system, IdP issuer, `SecretStore` driver, and admission policy revision.
- **Check exact backends:** API servers, registries, databases, clouds, certificate authorities, and external verifiers each revoke differently.
- **Verify rather than assume:** use synthetic negative/positive tests, issuer attestations, and runtime Pod `imageID` evidence.
- **Never treat destructive doc commands as lab steps:** deleting Secrets/SAs/Pods, destroying KMS keys, purging OCI artifacts, or swapping global trust roots require dedicated IR-approved runbooks.
- **Respect privacy and legal compliance:** incident data can contain PII/credentials, requiring authorization, access-controlled storage, redaction, and retention.

## Conclusion

**Revoking tokens, rotating secrets, and blocking affected images are three distinct remediation streams jointly protecting the trust chain from CI/registry through Kubernetes workloads and backends.** Token revocation is meaningful only when **the verifier stops accepting the old credential**; secret rotation completes only when **all consumers are verified, backends accept the new value and reject the old one**; image blocking works only when **affected digests/signing identities can no longer be promoted/admitted and existing runtime instances are replaced or isolated per approval**.

In `DEVSECOPS_CONTAINER_SECURITY`, combine **immutable OCI digests, signed/trusted provenance, short-lived identities, least-privilege RBAC, managed secret distribution, Pod Security/NetworkPolicies, read-only audits, safe tests, and incident decision logs** to shrink blast radius. Never delete a Kubernetes Secret or tag merely to report "handled": a process holding passwords in memory, a surviving cloud session, an unblocked index digest, or a Pod still running image A can keep the risk alive.

**Incident closure criteria are not exit code 0 from one command, but a complete evidence package:** old credentials rejected by exact verifiers, replacement credentials functioning within least privilege, affected digests denied for new workloads, clean digests signed/verified and running, runtime Pod `imageID`s and sessions audited, evidence preserved securely, and IR/SRE owners signing off on residual risk. Without sufficient proof, **record `PARTIAL_CONTAINMENT`/`INCONCLUSIVE` and keep working under proper authority**—never mark `PASS` merely to finish a checklist.
