# Workload Posture — Workload Trust State in Zero Trust IAM

> **Chapter:** Zero Trust IAM  
> **Topic:** Workload posture  
> **Module Scope:** Identity and access lifecycle management under the **Joiner–Mover–Leaver (JML)** model, from verification, identity creation, and provisioning to reviews and revocation upon role changes. This lesson connects IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain **workload posture** as the collection of evidence about a workload's origin, configuration, environment, status, and risk at decision time; distinguish it from **workload identity** and **authorization**.
2. Identify posture signals across **build, deploy, and runtime stages**, including provenance, image digest/signature, admission, security configuration, alerts, and lifecycle status.
3. Design access decisions based on **workload subject + identity + posture + action + resource + context**, combining RBAC/ABAC boundaries with least privilege.
4. Describe workload identity bootstrap/attestation, short-lived tokens, workload identity federation, mTLS, and the limits of such proofs.
5. Link workload registration, owner/permission transfers, version changes, and retirement to **Joiner–Mover–Leaver**, including service accounts, secrets, and third-party integrations.
6. Design handling for **missing, expired, changed, conflicting, or suspected-spoofed** posture signals, along with revocation and incident containment paths.
7. Build tests and metrics for **policy effectiveness, signal freshness, revocation latency, and blast radius**.

## 2. What Is Workload Posture?

A **workload** is a unit of compute executing a task: an application running on a VM, a containerized/Kubernetes service, a serverless function, a batch job, a CI runner, a pipeline, or an integration process. In IAM, a workload is a **machine subject** that can request tokens, call APIs, read secrets, and process data even without an interactive human login.

**Workload posture** evaluates which security and operational conditions that workload currently meets. It may cover:

- **Origin:** did an authorized pipeline produce the artifact? Are build/provenance proof, signatures, and digests verified?
- **Identity and scope:** which principal/namespace/project is the workload bound to? Is the link between credential and running process proven?
- **Deployment configuration:** is the image/version permitted? Are root, privileged mode, host mounts, secrets, or network permissions overly broad?
- **Runtime environment:** does the node/cluster/VM meet baseline? Does runtime show intrusion alerts, config drift, or quarantine status?
- **Lifecycle:** is the service still approved for deployment? Are owner, contract, environment, version, and credentials still valid?
- **Evidence freshness:** when was posture checked, by which source, and is it fresh enough to justify access?

**Workload identity** answers: *"Which workload is requesting?"*  
**Workload posture** answers: *"What evidence do we have regarding the trustworthiness of this workload and its running environment?"*  
**Authorization** answers: *"Is that workload permitted to perform this action on this resource?"*

These three questions relate but do not replace one another. A service with a valid identity may still run an unapproved image or carry overly broad cloud permissions. Conversely, a cleanly built container still does not gain automatic rights to read another tenant's customer data.

### Opening Scenario

A job named **billing-reconcile** uses a workload identity to read invoices and write reconciliation results. The job holds permissions in the cloud system, yet has two runs:

| Attribute | Run A | Run B |
|---|---|---|
| Claimed subject | billing-reconcile | billing-reconcile |
| Artifact | Approved digest with provenance proof | Image swapped for unapproved build |
| Platform | Permitted runner/namespace | Unverified personal runner |
| Requested right | `invoice.read` on tenant A | `invoice.read` on tenant A |
| Runtime | No risk alerts | Alert for anomalous process modification |
| Expected decision | May allow if AuthN/AuthZ and other conditions pass | Deny or quarantine per policy for sensitive workloads |

Presenting the same service name in both runs is not enough. Policy must verify that evidence is **bound to the exact calling workload instance**, especially for sensitive data or high privileges.

## 3. Distinguishing Posture, Identity, Attestation, and Compliance

| Term | Meaning | Limitations |
|---|---|---|
| **Workload identity** | Identity assigned to a service/job/instance, e.g., service principal or SPIFFE ID | Does not itself prove running code and environment are safe |
| **Authentication** | Verifying credentials such as tokens, certificates, mTLS, or federation links | Successful auth does not grant access to every resource |
| **Workload attestation** | Process presenting and verifying proof of workload/environment attributes as supported by the platform | Proven attribute scope depends on source, method, and threat model |
| **Artifact provenance** | Evidence about source code, pipeline, build steps, and output artifact | A valid artifact can still have bugs or be abused at runtime |
| **Artifact signature** | Proof of artifact integrity/authenticity per trusted keys and policies | Valid signature does not prove artifact contents were security-reviewed |
| **Compliance** | Comparison against defined policies/baselines | "Compliant" is a point-in-time result, not permanent trust |
| **Runtime posture** | Actual state while running: config, alerts, environment, risk | Telemetry can lag or drop; zero alerts does not guarantee total safety |
| **Authorization** | Decision permitting an action on a resource in a specific context | Should not be inferred solely from posture state or token scope |

### Attestation Is Not a "Trust" Button

For example, a workload attestation mechanism may verify service account, namespace, environment metadata, or a platform-protected key. It proves only **the exact attributes that mechanism genuinely supports**. Receiving a workload certificate does not justify concluding "the image has zero vulnerabilities" or "the environment is uncompromised."

Strong evidence differs by **trust root, integrity, freshness, and binding to the live process**. An application-sent header like `X-Workload-Compliant: true` is untrustworthy if the PEP cannot verify the issuer and evidence binding.

## 4. Three Stages Where Posture Forms: Build, Deploy, Runtime

Workload posture evolves across the software lifecycle. Checking only at build time or startup does not protect every later request.

| Stage | Evaluation Question | Example Evidence | Control Point |
|---|---|---|---|
| **Build / supply chain** | Did the artifact come from an approved source and pipeline? | Source revision, provenance, signature, digest, scan results, quality policy | CI gate, artifact registry, release approval |
| **Deploy / admission** | May the workload run in this environment with this config? | Namespace, service account, image digest, security context, secret mounts, rights, admission outcome | Deployment controller, admission policy, workload scheduler |
| **Runtime** | Does the running instance still meet policy and current risk? | Instance/workload ID, node state, health/EDR, runtime detection, drift, credential state | Runtime monitor, PDP, API/PEP, secret broker, service mesh |
| **Retire / stop** | Does a stopped workload still leave active keys, tokens, roles, or connections? | Registry owner, deployment state, role grants, secret inventory, revocation receipts | Lifecycle orchestration, IAM, reconciliation |

An image signed and approved at build can still be launched with **privileged** mode, unneeded `hostPath` mounts, broad cloud tokens, or in an unapproved cluster. Thus **artifact attestation does not replace deployment configuration checks**.

Similarly, a workload passing admission at 08:00 may be modified or raise risk signals at 10:00. Systems must decide **when to re-evaluate and which revocation mechanisms act fast enough**.

### Continuous Verification Chain Model

~~~mermaid
flowchart TD
    S["Governed source code"] --> B["Identity-bound, controlled build pipeline"]
    B --> A["Artifact + digest + provenance"]
    A --> G{"Build / release policy"}
    G -->|"Fails"| X["Reject / investigate"]
    G -->|"Passes"| D["Deploy / admission"]
    D --> C{"Config + environment + service identity"}
    C -->|"Fails"| X
    C -->|"Passes"| R["Workload instance"]
    R --> I["Identity issuance / federation"]
    R --> T["Runtime posture / risk signals"]
    I --> P["PEP / API"]
    T --> P
    P --> Q{"PDP: subject + posture + action + resource"}
    Q -->|"Allow"| Z["Execute action within permission scope"]
    Q -->|"Deny / restrict"| X
    E["JML / policy / incident event"] --> T
    E --> I
    Q --> L["Audit & monitoring"]
    L --> E
~~~

Arrows in the diagram indicate **logical responsibility flow**, not a requirement to call one central server on every request. Organizations can verify evidence at multiple stages, issue time-bounded assertions, and propagate revocation events to PEPs.

## 5. Signal Categories to Evaluate

### 5.1. Artifact Origin and Integrity

- Code and dependencies have identified sources, with traceable commits/releases.
- Build pipelines are authorized and separated in privileges from workload runtime.
- Images/packages are referenced by **immutable digest** where appropriate; tags can be reassigned to different artifacts.
- Signatures, provenance, and required attributes are verified prior to deployment.
- Vulnerability/dependency policy scan findings meet risk thresholds; exceptions carry owner, scope, and expiration.
- Artifacts deploy to the right environment with matching release/approval.

**Never read "signed = safe."** A signature verifies origin or integrity under a trust model; it does not guarantee code is bug-free, free of malicious dependencies, or unexploitable.

### 5.2. Deployment Configuration and Runtime Privileges

- Workloads run under dedicated service accounts/identities built for their tasks.
- Avoid root/privileged mode or host-level permissions unless strictly required.
- Drop Linux capabilities, prevent privilege escalation, and constrain filesystem writes and volume mounts per application need.
- Fetch secrets from managed secret stores; never hardcode them into images/repositories.
- Constrain network paths and API call permissions; distinguish allowed connectivity from data permissions.
- Admission policies and environment configs have owners, auditability, and drift handling.

Not every hardening technique transfers verbatim across Windows, VMs, serverless, and Kubernetes. **Baselines must match the real environment**, while narrow privileges and trusted evidence sources remain constant.

### 5.3. Operational Workload Status

- Does the instance still belong to an authorized, unrevoked deployment/release?
- Are there credible runtime alerts for anomalous behavior, unexpected process execution, secret access, or privilege escalation?
- Does the host/node/VM meet requirements for sensitive workloads?
- Is the workload calling out-of-scope APIs/tenants or minting unexpected credentials?
- Is the current posture assertion fresh, unexpired, and bound to the exact instance?
- Have policy, owner, environment, or incident changes triggered permission re-evaluation?

**"Zero alerts" does not mean "proven safe."** Monitoring sources may be down or lack coverage for a given environment. When mandatory signals drop, systems need rules for unknown/stale states.

## 6. Workload Identity and the Start of the Trust Chain

To allow a workload to access a resource, a system typically determines:

1. **Which instance is running?** Where does it run, under which service/namespace/job/environment?
2. **Why is it recognized?** Which platform or attestation mechanism verifies those attributes?
3. **Should credentials be issued?** Is the workload in the trust policy, allowed an identity token/certificate, and for which audience?
4. **What may it call?** Authorization checks action/resource/tenant at the target API or service.
5. **What if conditions change?** What blocks requests, expires credentials, or revokes permissions?

Common models:

| Mechanism | Example Usage | What Must Be Checked |
|---|---|---|
| **Cloud workload identity federation** | CI job/cluster exchanges trusted OIDC token for short-lived cloud credentials | Issuer, audience, subject/claim binding, matching repo/branch/environment, target trust policy |
| **Kubernetes projected service account token** | Pod requests token for designated service account/audience | Namespace, service account, audience, expiry, bound object if supported, effective permissions |
| **SPIFFE/SPIRE or equivalent** | Platform authenticates workload and issues short-lived identities/certs | Trust domain, workload selector, issuance/revocation, instance binding |
| **mTLS service-to-service** | Two services mutually authenticate channel identity | Certificate chain, trust anchor, expiry, principal mapping, action/resource policy |
| **Traditional secrets / API keys** | Legacy integrations lacking federation | Secret vault, owner, scope, rotation, no sharing, revocation timing |

**mTLS proves both channel endpoints hold trusted certificates**, yet does not verify image digests, catch all runtime threats, or replace business permissions. A workload with a valid cert must still be denied when requesting out-of-scope resources.

### Risk of Confusing Identity Claims with Execution Proof

A service name or namespace written inside a token can be a useful claim. Still, verify the token was **issued by an authoritative issuer**, for the right audience, and bound to the calling instance. If a secret/token is stolen, an attacker may impersonate that workload while the credential remains usable, depending on binding controls. Hence consider short-lived credentials, sender constraints, and risk-triggered re-evaluation.

## 7. IAM Decisions Based on Workload Posture

In Zero Trust, an authenticated workload is not automatically permitted to read all data inside an internal network. **Access must be evaluated by subject, resource, action, and context**, with posture forming part of context.

**Decision = Policy(workload_identity, workload_posture, action, resource, runtime_context)**

| Component | Data to Verify | Example |
|---|---|---|
| Identity | Principal ID, issuer, audience, credential validity, owner | svc-billing-reconcile |
| Posture | Approved image digest, deployment, runtime signal, and freshness | Approved digest; prod environment; not quarantined |
| Action | Specific operation | invoice.read |
| Resource | Tenant, owner, classification, API/data scope | Tenant A invoices |
| Context | Project, namespace, sessions/tokens, risk, JML status | ns=finance-prod; active; risk=normal |
| Governance | Effective dates, justification, and privileged approvals | Authorized to operate until service contract end |

### Illustrative Policy

~~~yaml
# Pseudocode: not standard configuration for any IdP, Kubernetes, or policy engine.
policy_id: finance.reconcile.read
decision: allow_if_all_required_conditions_hold
subject:
  principal_id: svc-billing-reconcile
  lifecycle_state: active
  owner_group: finance-platform
  permitted_environment: production
authentication:
  trusted_issuer: workload-identity-provider
  expected_audience: finance-api
  credential_valid: true
workload_posture:
  artifact_digest_in_approved_release: true
  provenance_verified_for_required_policy: true
  deployment_namespace: finance-prod
  deployment_service_account: billing-reconcile
  runtime_risk: acceptable
  evidence_binding: verified_for_current_instance
  evidence_fresh: true
authorization:
  action: invoice.read
  resource_tenant: tenant-A
  resource_classification: approved_for_reconciliation
on_missing_required_signal: deny
on_policy_error: deny
default: deny
audit:
  include: [principal_id, instance_id, action, resource_scope, posture_version, policy_version, decision]
~~~

This policy only describes design intent. **It does not make a workload trustworthy automatically** without systems issuing evidence, binding instances, fetching current state, and having PEPs enforce denies. There is no single runtime risk or freshness threshold for every organization; base them on data sensitivity and technical bounds.

### RBAC and ABAC in the Decision

**RBAC** can grant the job's principal a baseline role such as `finance_report_reader`. **ABAC** adds constraints: `environment=production`, approved namespace, `tenant=tenant-A`, valid release, and passing posture. For multi-tenant data, the backend obtains the **resource's tenant** from a trusted source, never letting a workload self-declare `tenant_id` to bypass boundaries.

A job running the right image that tries to drop a data table must still receive **deny** if its role only allows read. A job holding a read role running on an unapproved runner can likewise be denied by posture policy.

## 8. Provisioning and Re-Evaluating Posture Across Checkpoints

### 8.1. Pre-Deployment — Blocking Bad Artifacts/Configs

Control gates can include:

- Accepting artifacts only from trusted registries and pipelines.
- Verifying digests/signatures and provenance per release policy.
- Checking configurations do not grant `privileged` mode or excessive cloud rights.
- Establishing service account/principal, owner, and scope prior to deploy.
- Approving time-bound exceptions when a baseline cannot yet be met.

Know **who has permission to modify those policies**. If the same pipeline can both publish images and edit admission policies to skip checks, the trust boundary is weakened.

### 8.2. At Workload Startup — Verifying the Instance

Platforms can supply workload attestation/identity based on runtime attributes. Factors like service account, namespace, node, cloud metadata, and deployment status must come from **controlled sources**, not self-asserted environment variables or payloads.

When deploying to another cluster or a different version, decide **whether to reuse old identities and rights**. Never issue production cloud tokens merely because a container claims a matching service name.

### 8.3. At API Access — Per-Request Enforcement

A PEP at the gateway, service mesh, or application verifies credentials and context. The target API continues enforcing resource-level authorization. Short-lived posture assertions or policy-governed caches can avoid querying every pipeline/EDR per request, provided suitable **TTLs and invalidation** exist.

### 8.4. When Signals Change — Blocking Granted Access Paths

If runtime monitoring marks an instance quarantined, a project closes, or a workload is revoked, the system must determine:

- Which credentials must expire/be revoked or rejected at access points?
- Which APIs must re-evaluate permissions? Which caches must be invalidated?
- Must open connections be terminated?
- Can the specific instance be isolated without disrupting healthy workloads of the same service?
- Who is authorized to restore access once fresh evidence exists?

**Initial posture does not grant perpetual access.** Workload, credential, and policy events must propagate into subsequent decisions.

## 9. Workload Posture in the Joiner–Mover–Leaver Lifecycle

JML in IAM modules typically discusses human users. For machine identities, **an analogous conceptual model** applies: a workload or integration is **registered**, **changes role/owner/deployment**, and **retires**. Do not assume every system uses the exact HR Joiner–Mover–Leaver protocol to manage machines.

| Stage | Event | Posture & Identity to Handle | Permissions to Handle |
|---|---|---|---|
| **Joiner / register** | New service/job/integration created | Define owner, purpose, registry, pipeline, environment, identity issuance | Grant exact API, action, tenant, and expiry; limit secrets |
| **Mover / change** | Owner, namespace, release, tenant, deployment, or environment changes | Re-evaluate artifact, posture, attestation policy, trust binding | Remove old rights, update new rights; check stale tokens/secrets |
| **Leaver / retire** | Service stopped, contract ended, integration retired | Revoke credentials, mark principal retired, stop/revoke related instances | Remove roles/grants/delegations, rotate secrets, confirm APIs block |
| **Periodic review** | Scheduled or post-incident review | Confirm owner, deployment status, artifact source, alerts | Revoke orphaned principals, unused rights, overdue exceptions |

### 9.1. Joiner: Registering an Accountable Workload

A new service needs at minimum:

- Principal/service name and **team owner**;
- Business purpose, environment, and deployment source;
- Permitted artifact/release, pipeline, and origin policy;
- Required resources/actions/tenants;
- Authentication mechanism and token/cert issuer;
- Mandatory posture conditions and review/expiry dates;
- Incident handling, credential revocation, and shutdown procedures.

Permissions should be granted **after trusted info and risk-based approval**, rather than assigning admin rights because a workload "is internal."

### 9.2. Mover: Changing Environments or Permissions Must Not Keep Old Rights Indefinitely

For example, a job moves from namespace `sandbox` to `finance-prod`. This is a major change in access tier. Workflows must re-evaluate artifact, runner, owner, service account, and trust federation policies. Old tokens issued for sandbox must never become production-privileged credentials.

Another scenario: the Data Platform team hands a bot over to Finance. Updating only an owner field in a catalog while **a former engineer's personal API key** keeps running leaves access tied to an individual outside process. Migrate to a team-owned workload principal with sufficient narrow scope, then revoke the old credential with confirmation.

### 9.3. Leaver: Stopping the Workload and Revoking Secondary Paths

When an integration retires, items to confirm include:

1. Workload instances have stopped or can no longer start.
2. Principal cannot be issued new tokens/certificates.
3. Unexpired credentials and sessions are bounded or invalidated per platform capability.
4. API keys/PATs/secrets, cloud permissions, database accounts, delegations, webhooks, and related groups are revoked.
5. Resource policies still naming the old principal are reviewed and removed.
6. Audits capture proof that **actual access is blocked** in critical systems.

**Deleting a Kubernetes Deployment does not revoke a cloud IAM role**, just as disabling a user in an IdP does not immediately expire all issued JWT access tokens.

### 9.4. How Does Human JML Affect Workloads?

When an engineer changes roles or leaves the organization, workloads/bots they managed must be inventoried:

- Bots running with **personal credentials**: migrate to workload identities or retire per process.
- Service accounts with a single individual owner: transfer owner/approver if the service must keep running.
- Repositories, CI runners, secret stores, and IAM policies managed by the departing engineer: review direct and inherited permissions.
- Temporary permissions granted to deployers: remove once work completes.

Thus **human identity lifecycle and workload lifecycle** interlock, though each identity class still needs dedicated records and controls.

## 10. Hardening Configuration and Kubernetes Posture

Kubernetes offers a concrete example of workload posture, though it is not the only environment. For containers, evaluate **cluster/node**, **pod/deployment**, and **principal**.

### Illustrative Configuration Sample

~~~yaml
# Illustrative example of a Pod running an app without needing a Kubernetes API token.
# Adjust image, volumes, app runtime, and policies for real systems.
apiVersion: v1
kind: Pod
metadata:
  name: report-reader
  namespace: finance-prod
  labels:
    app: report-reader
spec:
  serviceAccountName: report-reader
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.invalid/report-reader@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          memory: "256Mi"
~~~

This sample shows only **selected privilege-reducing settings**, not a complete production deployment; image/digest are dummy values. Apps may need writable volumes, NetworkPolicies, dedicated auth configs, Pod-level security contexts, and environment-specific settings. `automountServiceAccountToken: false` suits processes not needing Kubernetes API tokens inside the Pod; if the architecture needs projected tokens for workload identity, configure scopes and audiences properly rather than disabling tokens mechanically.

**Writing config in a manifest is insufficient** if the cluster fails to enforce policies or another deployment path bypasses admission. Verify **the actual applied runtime configuration** and audit changes.

### Kubernetes Review Questions

- Can images be swapped via untrusted tags or unauthorized registries?
- Does the Pod use a shared service account holding broad namespace/cluster rights?
- Are `privileged`, `hostPath`, `hostNetwork`, `hostPID`, or unnecessary capabilities enabled?
- Can the Pod read tokens/secrets it does not need?
- Are cloud credentials bound strictly to the right namespace/service account and environment?
- Is network egress restricted to required APIs?
- Do admission outcomes and runtime alerts affect access to sensitive data?
- When a Pod is deleted or replaced, which credentials remain usable outside the cluster?

Do not treat every attribute above as a simple Boolean. For instance, `hostNetwork` may have valid reasons for a system daemon, requiring tailored scope, approval, monitoring, and compensating controls.

## 11. Sessions, Tokens, and Posture Freshness

### 11.1. A Valid Credential Can Still Carry Stale Information

Suppose at 08:00 a workload passes checks and obtains an access token valid until 09:00. At 08:15, a runtime detector confirms instance compromise and marks it **quarantined**. If an API verifies only JWT signature/expiration, it may continue allowing requests until 09:00 despite posture having changed.

Understand three distinct states:

- **Identity issuance:** does the identity source still issue fresh credentials?
- **Token/session validity:** does the API still accept already-issued credentials?
- **Current authorization/posture:** is the workload currently permitted to execute this action?

Mitigate risk by combining short-lived tokens, revocation where supported, current status/permission checks, invalidation events, and risk-tuned cache lifetimes.

### 11.2. Re-Evaluation Timeline

~~~text
08:00  Release A deploys, posture passes, workload receives credential.
08:10  Workload calls finance-api with valid invoice.read permission.
08:15  Runtime monitor flags instance with severe risk.
08:16  Policy state transitions instance to quarantined.
08:17  PEP receives event/invalidates cache or checks fresh status.
08:18  Workload calls finance-api with old token.
08:18  API denies sensitive action based on current posture.
08:25  Operations terminates instance and revokes/rotates related credentials.
08:40  Release is re-verified; new instance gets fresh evidence and identity.
~~~

Without step 08:17, flagging `quarantined` on a dashboard may have zero effect on the API. **Blocking controls must be verified in the data plane**, not just in management consoles.

### 11.3. Event Freshness and Ordering

An old "healthy" event arriving after a newer "quarantined" event can accidentally restore permissions if mishandled. State sources should carry **versions/epochs or effective timestamps**, validate emitters against replay, and process duplicates idempotently. When events drop, reconciliation against authoritative sources must detect drift.

| Data Type | Typical Change Rate | Freshness Strategy |
|---|---|---|
| Release artifact digest | Per release | Bind immutable digest and release approval |
| Owner/role/service principal | Per JML or permission change | Authoritative registry and events/updates |
| Deployment namespace/config | Per rollout/patch | Admission + drift detection |
| Runtime threat/quarantine | Can shift very rapidly | Events, introspection, or sufficiently fresh state for sensitive ops |
| Tokens/certificates | Per lifetime/rotation | Tight lifetimes, issuer/audience, checks/revocation |
| Resource scope/tenant | Per business operations | Fetch from backend at decision time |

There is no universal TTL for all posture types. Design around **revocation SLAs and action sensitivity**, then test using live tokens and instances.

## 12. Responding When Posture Fails or Is Unknown

Not every noncompliant workload has been breached. Yet **missing mandatory evidence must never be treated as passing automatically**.

| State | Meaning | Reference Behavior |
|---|---|---|
| **Compliant / verified** | Fresh, policy-passing evidence bound to the right instance | May allow if AuthN/AuthZ also pass |
| **Noncompliant** | One or more conditions clearly failed | Block sensitive actions, apply controlled remediation |
| **High risk / quarantined** | Strong indicators or incident containment decision | Block in-scope paths; investigate and revoke credentials |
| **Unknown** | Insufficient evidence | Do not auto-allow sensitive data; restrict functions per policy |
| **Stale** | Previously valid evidence exceeded expiry | Re-evaluate or fail closed for freshness-sensitive operations |
| **Indeterminate / policy service error** | Cannot evaluate reliably | Sensitive actions fail closed; alert and follow approved fallback paths |

### When the Posture Source Loses Connectivity

For an API reading low-sensitivity data, using **unexpired, narrowly scoped cached decisions** may be allowed if policy evaluated and accepted the risk. For actions like editing IAM policies, reading production secrets, or bulk exporting data, **fail closed** is normally appropriate when mandatory signals are missing.

Specifically, avoid "if posture service errors, mark all workloads trusted so systems keep running." That removes protections precisely when systems are degraded.

### Safe Recovery After an Incident

Return a workload to permitted status only after:

1. Root cause or risk condition has been identified;
2. New image/config/instance complies with policy;
3. Old suspected-exposed identities/credentials have been handled;
4. Fresh evidence comes from trusted sources and instance binding;
5. Permissions are re-evaluated, granting only necessary scope;
6. Logs/tests confirm legitimate traffic works and bad paths stay blocked.

Do not manually toggle a dashboard status to "healthy" and treat it as sufficient proof to reopen access.

## 13. Special Risks: Supply Chain, CI/CD, and Deployment Rights

CI/CD is where **artifacts and workload identities are born**, so it requires its own posture.

### Common Risk Pathways

- Shared runners retain credentials across jobs of differing trust levels.
- Pipelines ingest untrusted PR/code yet can acquire production tokens.
- Build and deploy jobs share one admin-privileged service account.
- Approved artifacts have mutable tags swapped without checking digests.
- Secrets leak into container images or build logs.
- Admission policies can be altered by the very principal they govern.
- Stopped jobs retain refresh tokens or long-lived secrets.

### Least Privilege Across Stages

| Activity | Permission Need | Avoid Granting |
|---|---|---|
| Build / test | Read source, dependencies, write build artifacts | Production IAM edit permissions |
| Sign / attest | Issue proof for exact build/release | Uncontrolled shared signing keys |
| Deploy staging | Deploy into staging namespace/project | Production permissions |
| Deploy production | Deploy approved releases in narrow scope with conditions | Cluster-wide / cloud-wide admin |
| App runtime | Call only APIs/data needed for business duties | Deployment or pipeline admin credentials |
| Audit / monitoring | Read authorized telemetry | Broad log-deletion or IAM-edit permissions |

For example, a deployment pipeline permitted to create a workload **does not mean** the runtime workload should inherit deployment rights. Separating principals and credential lifetimes limits damage if an app is compromised.

## 14. Relationship with IdP, SSO, SCIM, and Human Identities

Familiar IAM components still apply, though their functions differ:

- **Human IdP/SSO:** authenticates engineers/owners, governs rights to approve releases, create credentials, or act in CI/CD. MFA and JIT protect these actions.
- **Workload IdP/issuer:** issues identities/credentials to services, runners, or instances with appropriate proof; need not be the exact same interactive system used by humans.
- **SCIM/provisioning:** can manage principals/users/groups in integrated apps; not a standard tool for runtime posture measurement or per-request access decisions.
- **RBAC/ABAC:** constrains manager and service principal rights; posture serves as a key ABAC condition.
- **PAM/privileged access:** applies to deployments, operations, human admin rights, and privileged service principal flows where appropriate.
- **Audit:** connects who approved, which workflow deployed, which artifact ran, and which workload instance accessed data.

A sound decision often traces two layers of accountability: **the person or team authorizing the release/permissions** and **the workload instance executing the request**. Never turn an administrator's human identity into a bot's runtime identity—when that person leaves, residual access becomes hard to detect.

## 15. Auditing and Detecting Posture Drift

### Events Worth Recording

| Category | Valuable Events |
|---|---|
| Release / build | Commit/build ID, artifact digest, provenance verification, policy result |
| Admission | Workload principal, namespace, environment, image digest, config, and admit/deny outcome |
| Identity issuance | Issuer, principal ID, audience, credential lifetime, auth policy; never log secrets |
| Runtime posture | Status, signal source, observed time, confidence/version, incident/quarantine |
| Authorization | Subject, instance, action, resource, tenant, policy version, allow/deny, reason code |
| JML / change | Owner change, principal retirement, revoked grants, credential rotation, target confirmation |
| Incident | Who decided quarantine/recovery, evidence, and API blocking timestamps |

### Illustrative Audit JSON

~~~json
{
  "timestamp": "2026-11-23T10:12:15Z",
  "event_type": "authorization_decision",
  "correlation_id": "req-a731",
  "principal_id": "svc-billing-reconcile",
  "workload_instance": "job-820",
  "artifact_digest_ref": "sha256:approved-release-digest-ref",
  "deployment_environment": "production",
  "posture_source": "workload-posture-service",
  "posture_version": 42,
  "posture_status": "quarantined",
  "posture_observed_at": "2026-11-23T10:11:50Z",
  "resource": "finance-api/invoices",
  "resource_scope": "tenant-A",
  "action": "invoice.read",
  "decision": "deny",
  "reason_code": "WORKLOAD_QUARANTINED",
  "policy_id": "finance.reconcile.read",
  "policy_version": 12
}
~~~

This is an illustrative schema; the reference digest is not a valid SHA-256 for direct use. **Never log access tokens, refresh tokens, private keys, API keys, full environment variables, or raw customer data.** Protect log integrity and separate workload operational rights from audit deletion rights.

### Detecting Drift

A system can compare **desired posture** against **observed posture**:

~~~text
Desired:
  artifact = approved release
  namespace = finance-prod
  service principal = svc-billing-reconcile
  privileged = false
  tenant scope = tenant-A

Observed:
  artifact = approved release
  namespace = finance-prod
  service principal = svc-billing-reconcile
  privileged = true       <-- config drift
  tenant scope = tenant-A

Outcome:
  Do not treat workload as meeting posture for sensitive access.
  Generate alert, identify change owner, remediate configuration.
~~~

Drift must be evaluated on **actual applied state**, because a desired manifest can diverge from runtime config via mutating webhooks, manual edits, or deployment issues.

## 16. Testing Workload Posture

A useful test suite deliberately constructs cases with **valid identity/credentials yet failing posture**, and **passing posture yet failing authorization**.

| ID | Scenario | Expected Result |
|---|---|---|
| W1 | Workload has right principal, approved image/release, matching tenant rights | Allow if all other conditions pass |
| W2 | Unapproved artifact uses valid service name | Reject deploy or actions requiring posture |
| W3 | Signed image, yet runtime config enables unauthorized `privileged` mode | Fails baseline, block/remediate per policy |
| W4 | Workload presents token with right issuer yet wrong audience | Deny at resource server |
| W5 | Workload has right identity/posture yet calls another tenant's API | Deny at resource level |
| W6 | Read-only service account tries creating IAM policies | Deny per authorization |
| W7 | Runtime detector marks instance quarantined after token issuance | Block sensitive actions within defined SLA |
| W8 | Posture assertion expires past TTL | Stop treating as compliant indefinitely |
| W9 | Old healthy event arrives after new quarantined event | Do not overwrite newer state with old event |
| W10 | Posture service unavailable | Fail closed for actions requiring mandatory signals |
| W11 | Principal retired yet old secret/API key remains | Stop issuing new credentials; old path revoked within SLA |
| W12 | Staging pipeline attempts federation for production rights | Deny by audience/subject/environment policy |
| W13 | Artifact tag swapped so digest misses approved release | Reject if policy mandates specific digest |
| W14 | Workload lacks owner or owner became Leaver | Flag for review, revoke, or transfer ownership with approval |
| W15 | Admission rejected, yet alternate path bypasses check | Detect/close bypass path and re-test |
| W16 | Runtime recovered with fresh credentials/evidence post-incident | Grant only approved scope, full audit |

**W7 and W11 must be verified at data access points.** Seeing a Pod deleted, principal disabled, or event sent successfully does not prove all old tokens/secrets have lost value.

### Time-Stamped Revocation Testing Procedure

1. Record when the quarantine/retire decision or Mover takes effect.
2. Record when the issuer/IAM/admission/runtime received the change.
3. Use an authorized test workload/token to call a previously permitted action.
4. Record the last time a request was still allowed and when deny took effect.
5. Check secondary paths: inherited service principals, secrets, local credentials, resource policies.
6. Reconcile logs against desired state and confirm all critical targets blocked access.

## 17. Metrics for Assessing Control Capability

| Metric | How to Understand / Measure | Purpose |
|---|---|---|
| **Workload inventory coverage** | Share of workloads/service principals with owner, environment, purpose, and lifecycle state | Surfaces orphaned machine identities |
| **Provenance verification coverage** | Share of in-scope releases with verified artifact/provenance | Measures pre-deploy control coverage |
| **Admission policy coverage** | Share of deployment paths enforcing mandatory config checks | Finds control bypass paths |
| **Runtime posture freshness** | Evidence age at decision time, p95/p99 and TTL breaches | Detects slow/stale telemetry |
| **Posture-to-enforcement latency** | From risk/quarantine event until API blocks sensitive actions | Measures data-plane responsiveness |
| **Credential revocation latency** | From retirement/incident until tokens/secrets fail at targets | Measures residual access |
| **Desired–observed drift** | Count of workloads deviating from approved baseline, by sensitivity | Finds over-privileged configs |
| **Standing privilege footprint** | Machine principals holding standing high rights, scope, and owner | Shrinks blast radius if credentials leak |
| **Unknown/stale decision rate** | Share of actions evaluated while missing evidence | Assesses posture source availability |
| **False posture deny rate** | Share of denies confirmed erroneous across investigations | Improves policy and signal quality |
| **Orphaned credential count** | Keys, tokens, service accounts lacking owners or active deployments | Finds residual access paths |

Do not measure success solely by "100% signed images." A system can still fail if **signatures are unverified, runtime configs carry excessive rights, or APIs skip checking current permissions**.

## 18. Scenario Exercise: A Job with Valid Identity Whose Posture Changes

### Context

A company's Finance system uses a batch job **invoice-sync** to read tenant A invoices via API. The job deploys from CI/CD using workload identity federation to obtain short-lived tokens. Production requires an approved image, proper runner group, dedicated service principal, `invoice.read` on tenant A, and non-privileged execution.

Timeline:

- **08:00:** Release R1 approved, digest D1, job runs in `finance-prod` with compliant posture.
- **09:00:** An engineer transfers departments (Mover). That engineer still owns an old API key for the Invoice Legacy integration.
- **09:10:** A staging pipeline attempts to obtain production rights using a staging runner's OIDC token.
- **09:15:** A new deployment uses the same `invoice-sync` service account, yet uses unapproved image digest D2 and enables `privileged` in security context.
- **09:18:** The new instance still calls `finance-api` using a token from the valid principal.
- **09:20:** Runtime detector catches anomalous secret access and marks the instance quarantined.
- **09:22:** An access token issued before 09:20 has not yet expired.
- **10:00:** Team decides to retire Invoice Legacy; needs to revoke the old key without breaking the legitimate job running under a dedicated identity.

### Questions

1. Which identity, posture, and authorization factors must be checked at 09:10, 09:15, and 09:18?
2. Why is a valid token for `invoice-sync` insufficient to allow an instance running image D2?
3. When runtime transitions to quarantined at 09:20, how do we make the 09:22 request fail even though the token is unexpired?
4. Which credentials/permissions are involved in the engineer's JML and retiring Invoice Legacy? What confusion must be avoided?
5. Design two metrics and three tests proving production access paths are protected.

### Reference Solution Guide

**1. Point-in-time verification.** At 09:10, federation checks issuer/audience/subject and binds the staging runner against production trust policies; staging tokens cannot exchange for production rights. At 09:15, admission must verify digest D2 and security context, rejecting the workload if unmet. At 09:18, PEP/PDP checks credential, principal, instance posture, action, and real tenant at the API; unapproved D2 or disallowed privileged mode causes denial per policy.

**2. Identity does not guarantee posture.** Service account `invoice-sync` identifies the principal; it does not verify image D2 or a compliant runtime environment. A workload instance can reuse the same identity while configuration changed.

**3. Re-evaluation.** The quarantined event is source-authenticated, carries version/epoch, and propagates to PEP/PDP; stale caches invalidate or the API checks sufficiently fresh state. Revoke/constrain credentials and check current rights per architecture. If the API checks JWT signatures offline only, redesign revocation and blocking for sensitive actions.

**4. Lifecycle.** The Mover engineer must lose no-longer-needed admin rights and personal API keys lacking authorization. When retiring Invoice Legacy, revoke only that integration's principal/key/roles. **Do not mistakenly revoke** the still-needed `invoice-sync` job's principal, yet do not leave the Legacy key active out of fear of breaking another job. Cross-check owners, credential usage paths, and dependencies before changes.

**5. Tests and metrics.** Test staging token fails production rights; D2 fails admission despite right service account; after quarantine, old token calls `finance-api` and gets denied; test cross-tenant. Metrics: time from posture quarantine to API deny, and count of ownerless/expired credentials still usable; optionally add admission/provenance coverage.

## 19. Implementation Checklist

- [ ] Inventory of workloads/service principals exists with **owner, environment, purpose, and lifecycle state**.
- [ ] Identity, artifact provenance, workload attestation, deployment compliance, and runtime posture are distinguished.
- [ ] Posture evidence carries **trusted source, version, timestamp, expiration, and instance binding**.
- [ ] Artifacts/releases, digests, and supply-chain policies are verified pre-deploy by risk.
- [ ] Admission/hardening prevents excess privileges and configs, with bypass/drift detection.
- [ ] Every workload uses a dedicated principal, with scoped, audience-bound, appropriately short-lived tokens/certs.
- [ ] CI/CD build, production deploy, and app runtime do not share admin rights.
- [ ] API/PDP checks **principal + posture + action + resource + tenant**, defaulting to deny when mandatory conditions fail.
- [ ] Re-evaluation/revocation paths exist when instances quarantine, permissions change, services retire, or credentials leak.
- [ ] Limits of already-issued JWTs and async SCIM/provisioning are understood.
- [ ] Workloads and owners are reviewed under JML; retired principals/secrets have confirmed revocation.
- [ ] Event/cached posture handles stale, duplicate, out-of-order events, service outages, and reconciliation.
- [ ] Audits link approver, pipeline, artifact, instance, and API decision without logging secrets.
- [ ] Tests cover valid token with bad posture, valid posture with wrong permissions, mid-session quarantine, and cross-tenant.
- [ ] Posture-to-enforcement latency, credential revocation latency, drift, and orphaned principals are measured.

## 20. Glossary and Further Reading

| Term | Meaning |
|---|---|
| **Workload posture** | Evidence of a workload's origin, configuration, environment, and risk at decision time |
| **Workload identity** | Identity representing a service/job/instance during authentication |
| **Workload attestation** | Verifying selected workload/environment attributes via trusted methods |
| **Artifact provenance** | Information proving artifact source and build process |
| **Image digest/signature** | Immutable content reference / integrity and origin proof under a key trust model |
| **Admission policy** | Rules evaluated before a workload is accepted to run |
| **Runtime posture** | Actual operating state and risk signals while a workload runs |
| **SPIFFE ID / SVID** | Workload identity identifier / verifiable identity document concepts in the SPIFFE ecosystem |
| **Federation** | Conditional trust between an identity issuer and a target credential-issuing service |
| **PEP / PDP** | Policy enforcement point / policy decision component |
| **RBAC / ABAC** | Role-based / attribute- and context-based access control |
| **JML** | Joiner–Mover–Leaver, directly applied to humans and analogously to workload lifecycles |
| **Posture freshness** | Age and acceptance window of posture evidence |
| **Residual access** | Permissions, tokens, secrets, or sessions still usable despite ended authorization |
| **Quarantine** | Restricting/isolating a workload upon risk signals per procedure |

### Conceptual References

- **NIST SP 800-207 — Zero Trust Architecture:** access model driven by identity, context, and policy decisions.
- **NIST SP 800-207A — A Zero Trust Architecture Model for Access Control in Cloud-Native Applications in Multi-Cloud Environments:** finer guidance on access control in cloud-native application environments.
- **NIST SP 800-190 — Application Container Security Guide:** risks and controls across containers, images, runtimes, and orchestration.
- **NIST SP 800-218 — Secure Software Development Framework:** secure software development practices and supply-chain protection.
- **NIST SP 800-53 — Security and Privacy Controls:** control families for access, configuration, identification, auditing, and monitoring.
- **SPIFFE/SPIRE:** reference for workload identity models, credential issuance, and attestation.
- **SLSA and Sigstore:** reference for provenance evidence, artifact verification, and corresponding trust conditions.
- **Kubernetes Security and Pod Security Standards:** reference for privilege limits and runtime configuration in Kubernetes environments.
- **RFC 7643/7644 — SCIM:** identity and group sync, helpful when integrating lifecycles into apps though not a substitute for runtime posture.

**Key takeaway:** Workload posture answers **"does the workload calling this API have sufficiently trustworthy origin, configuration, environment, and status for this action at this moment?"** That answer is meaningful only when evidence is verified, bound to the exact instance, suitably fresh, and **used alongside identity and permissions on the real resource**. In Zero Trust IAM, posture must be governed across the entire workload lifecycle, react to JML/incident changes, and prove that **residual credentials or permissions no longer keep unauthorized access paths open**.
