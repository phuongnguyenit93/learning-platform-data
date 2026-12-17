# Distinct Service Identities

## Learning Objectives

After this lesson, you will be able to:

- Explain **service identity** (workload/service identity) and distinguish it from **user identity**, **credentials**, **roles/permissions**, and **on-behalf-of delegation**.
- State why each workload with a different trust level or responsibility should have a **verifiable distinct identity**, rather than sharing one over-privileged service account or API key.
- Identify trust boundaries across APIs, workers, queues, databases, object storage, policy services, deployment environments, and tenants.
- Design identities following **least privilege**, with accurate audience/action/resource scoping, expirations, and suitable rotation/revocation mechanisms.
- Analyze service-to-service authentication via workload identities, tokens, and mTLS without **equating service authentication with data authorization**.
- Prevent common flaws such as **confused deputy**, **lateral movement**, cross-environment credential misuse, caller spoofing, and wrong-audience token forwarding.
- Build an IAM matrix, threat model, positive/negative test cases, and a migration path to replace shared identities with scoped identities.
- Evaluate design decisions prior to implementation, including asynchronous systems, multi-tenancy, and fail-secure error handling.

## 1. What Is Service Identity?

**Service identity** is the identity a system uses to recognize **a running service, application, or workload** when it interacts with other components. Examples include `billing-api`, `invoice-export-worker`, `notification-sender`, `policy-evaluator`, or a document processing job.

Service identity helps answer:

> "Which component is calling me, and do I have trustworthy evidence that the identity claim is genuine?"

This identity can be represented via a workload certificate, a token issued by a trusted issuer, a platform service account, or an equivalent workload identification mechanism. The exact mechanism depends on the environment.

**Distinct service identities** means components with **different functions, privilege levels, or trust boundaries** receive distinguishable, independently managed identities. They do not automatically need one identity per *process* or per *request*: choose an appropriate granularity. Replicas of the same workload may share a *logical service identity* under clear policy; however, a worker parsing untrusted files should generally not share the privileged identity of a policy administrator.

### Simple Scenario

A SaaS platform has three components:

- `billing-api` reads invoice metadata to serve users.
- `invoice-export-worker` reads required objects and writes ZIP files for approved jobs.
- `notification-service` sends notification emails and does not need to read invoice contents.

**Weak design:** All three use a `platform-service-admin` credential with permissions to read/write all buckets, edit all tables, and send emails. If `notification-service` is exploited, an attacker gains invoice-processing privileges even though sending notifications does not require them.

**Better design:** Three separate task-scoped identities. A flaw in `notification-service` does not turn it into `export-worker` or a DB administrator; services still verify identities and check permissions before performing sensitive actions.

> **Key message:** Distinct identities help the system **know who is calling, bound the caller's permissions, and trace actions accurately**. It never implies "once a service is authenticated, all of its requests are allowed."

## 2. Distinguishing Identity, Credentials, Permissions, and Users

The following concepts are often lumped under "service account," leading to flawed reviews.

| Concept | Meaning | Example | Do Not Infer |
|---|---|---|---|
| **Service identity** | Verified logical identity of a workload | `invoice-export-worker/prod` | Automatically permitted to read all invoices |
| **Credential** | Evidence proving an identity or accessing resources | mTLS certificate, access token, key | Credential lasts forever or always fits the audience |
| **Role/policy** | Rules governing permitted actions on resources | Read prefix `export-input`, publish report output | Every user forwarded by the service shares those rights |
| **Human identity** | Identity of the user/operator performing business actions | `user-A`, `support-operator` | Equivalent to the process identity handling the request |
| **Delegated authority** | Bounded authority for a service to act for another subject | Export job J for invoice A1 until expiry T | Worker's machine rights cover every user request |
| **Trust anchor/issuer** | Accepted authority certifying identity | Configured CA or issuer | All claims/resources from the issuer are blindly accepted |
| **Workload instance** | A specific running copy of a service | Pod/job/container instance 47 | Every replica always shares identical state and needed rights |

A workload may require **two layers of identity**:

1. **Workload identity:** proves `invoice-export-worker` is calling storage or the policy service.
2. **End-user/job context:** indicates *who requested the export, which resource, which action, and whether permissions remain valid*.

Never replace layer (2) with layer (1). A worker holding a genuine credential can still be exploited as a **confused deputy** if it processes a message requesting documents outside the user's authorization.

### Service Identity Is Not an Arbitrary Name String

Do not trust headers like `X-Service-Name: billing-api` or JSON fields like `service: "billing-api"` as authenticated identity. Those are untrusted inputs until **cryptographically bound to authentication evidence** from a trusted channel and issuer, matching the target audience and lifetime.

## 3. Why Is Sharing a Service Identity Dangerous?

When multiple workloads share one identity, the system struggles to distinguish tasks and ends up granting the **union of all permissions** needed across workloads. This is **privilege aggregation**: permissions grow with every consumer, creating unnecessary blast radius.

### Real-World Consequences

1. **Single credential leak, wide impact:** A compromised low-trust service can access data belonging to another sensitive service.
2. **No functional permission boundaries:** `notification-service` gets invoice-reading rights just because it uses the shared credential.
3. **Hard to revoke selectively:** Rotating a secret stops all consumers; operators hesitate to rotate, so credentials become long-lived.
4. **Ambiguous audits:** Storage sees only `platform-worker`, unable to tell which real service read an object.
5. **Cross-environment access:** Using the same token/role across development and production turns weaker environments into stepping stones.
6. **Lateral movement:** Attackers leverage low-privilege API rights to call admin services or steal shared credentials.
7. **Policy drift:** Teams keep adding permissions to the shared role; very few actively remove obsolete ones.
8. **Poor fault isolation:** You cannot lock only a compromised worker while keeping other components running.
9. **Weak tenant boundaries:** One account reading every tenant becomes a broad data-sharing mechanism even when the app separates folders.
10. **Unintended privilege forwarding:** Because the service is "trusted," backends skip checking the actor/resource the request represents.

### How Impact Differs

| Event | System-Wide Shared Identity | Distinct Task-Scoped Identity |
|---|---|---|
| Notification service compromised | Can abuse shared storage read rights if role is broad | Largely contained to the notification-sending API granted |
| Worker needs report-write permission | Every consumer of the shared role gains that permission | Only the worker's role changes |
| Credential leaked | Must rotate everywhere at once; hard to attribute | Revoke the specific identity/credential and investigate its scope |
| Auditing unauthorized object read | Same machine actor across multiple services | Clear service identity and correlation for tracing |
| Development compromised | Shared credentials allow pivoting into production | Identities/audiences/permissions isolated per environment |

**Warning:** Splitting into two accounts while giving both `*:*` policies accomplishes nothing. You must examine **effective permissions**, role-assumption/spoofing paths, network reachability, and accessible secrets for each workload.

## 4. Choosing Service Identity Granularity

There is no single "one account per container" rule for all architectures. Design around **privilege boundaries and revocation needs**.

### Granularity Options

| Identity Level | Example | When Appropriate | Notes |
|---|---|---|---|
| System-wide | `platform-service` | Rarely, only for very tightly constrained functions | Accumulates broad rights, blurs audits |
| Per application/workload | `billing-api`, `export-worker` | Reasonable default for many systems | Replicas sharing a role must share similar responsibilities |
| Per environment | `billing-api/dev` vs `billing-api/prod` | Almost always required for separate environments | Never let non-prod assume prod roles |
| Per sensitive function | `signer`, `policy-admin`, `backup-reader` | Functions with distinct privileges/impact | Restrict interfaces and network paths |
| Per tenant/data group | `export-worker/tenant-A` | When strong tenant isolation is needed and infrastructure supports it | Identity lifecycle/policy overhead can grow substantially |
| Per job/session | Short-lived credential for job J only | Extremely narrow scopes or processing untrusted inputs | Requires operationally sound issuance, binding, and revocation |
| Temporary admin task | `incident-operator/session-T` | Break-glass or sensitive policy changes | Needs approval, time limits, and auditing |

Decisions should weigh:

- **Difference in required permissions:** Workload A reads files, B only sends emails?
- **Input trustworthiness:** Parsers handling untrusted data are easier to exploit than signers.
- **Acceptable blast radius:** How many tenants, keys, and workloads could one compromised process reach?
- **Independent revocation:** Can one service be disabled without taking down the entire system?
- **Monitoring/auditing:** Need attribution at the application, tenant, process instance, or job level?
- **Performance/operational overhead:** Cost of issuing many short-lived credentials, key rotation, and policy updates?

**Tradeoff example:** Multiple replicas running identical code and permissions can share one logical identity within a trust boundary, with per-instance tokens/certificates issued by the platform. Do not multiply 10,000 long-lived secrets just to claim "one identity per pod"; that increases secret-management exposure.

## 5. Trust Boundaries and Identity Diagram

Consider a multi-tenant invoicing system:

```mermaid
flowchart TD
    U["Users A/B"] --> API["Billing API identity"]
    API --> AUTH["Token verifier / user context"]
    API --> POL["Policy service identity"]
    API --> DB[("Invoice metadata DB")]
    API --> J[("Job store + queue")]
    J --> W["Export worker identity"]
    W --> POL
    W --> O[("Private object storage")]
    W --> OUT[("Export artifact storage")]
    N["Notification identity"] --> MAIL["Email provider"]
    SIGN["Scoped signing identity"] --> KMS[("KMS / key policy")]
    W -. "Call only via granted contract" .-> SIGN
    OPS["Controlled admin identity"] --> POL
```

Each arrow must be evaluated on **two separate questions**:

1. **Caller authentication:** Does the backend know accurately which service/workload is calling?
2. **Action authorization:** Is that service allowed to perform the action on **which resource, with what scope and context**?

An mTLS connection can prove `export-worker`'s identity. It does not prove user A may export B's invoice; the worker still requires an authoritative job scope and authorization checks by design.

### Boundaries to Inventory

- **Client → API:** User tokens, sessions, credentials, and request data must never mix with service identity.
- **API → database:** DB roles hold only required operations; queries use authoritative metadata and tenant policies.
- **API → queue:** Messages can be replayed, altered, or delayed; never treat `approved=true` as sufficient.
- **Queue → worker:** Workers fetch job context from an authoritative source instead of using machine identity to bypass user/object authorization.
- **Worker → storage:** Storage/IAM limits where reads and writes happen. Do not grant full bucket read access when only report job inputs are needed.
- **Service → policy/signer:** Policy/signer authenticates the workload caller **and** action conditions; signing keys stay unexposed.
- **Operator → control plane:** Operators use human identities, approvals, and audits; never borrow worker credentials for administration.

## 6. Design Principles for Distinct Service Identities

### 6.1. Names and Labels Do Not Replace Evidence

The name `report-worker` is just a label. The backend must verify tokens/certificates via a trusted issuer/CA, audience, expiry, subject, and relevant policy constraints.

### 6.2. Align Identities with Environments

`billing-api/staging` must not be treated like `billing-api/prod` simply because they share code. Token issuers, roles, keys, and trust policies must bind environment/namespace/project where required.

### 6.3. Grant Capabilities Only for the Task

`notification-service` may be permitted to call `notifications:send`, without needing `invoice:read` or `policy:admin`. Workload signers should only sign payloads for controlled purposes; never let any service call `sign(arbitrary_bytes)` simply because mTLS succeeded.

### 6.4. Prefer Short-Lived Credentials and Authoritative Issuance

Where supported by the platform, use workload identity/federation or automated short-lived tokens/certificates with rotation instead of copying static API keys into images, source code, or many pods.

### 6.5. Never Rely on Network Location as Proof of Identity

Requests coming from a private subnet, inside a cluster, or through a sidecar do not prove the caller's workload identity. Network segmentation is **supplementary defense**, not a replacement for caller authentication and authorization.

### 6.6. Separate User and Workload in the Contract

A backend may simultaneously require:

```text
caller_service = verified workload identity
on_behalf_of   = verified user/job context, when applicable
action         = specific operation
resource       = authoritative ID + tenant
context        = state, time, policy version, constraints
```

Do not take `on_behalf_of` from a header added arbitrarily by any caller. When delegation is supported, validate provenance, scope, audience, delegation chain, and lifetime of that evidence.

### 6.7. Place Enforcement Points Where Privileges Are Exercised

A worker may receive jobs that passed an API guard, yet if the worker has a path reading storage directly from an unverified message, the system can still be bypassed. Protect both the job and storage paths in accordance with **complete mediation** and **non-bypassability**.

## 7. Separating Workload Authentication from Operation Authorization

Consider four requests arriving at a reporting service:

| Caller | Valid Service Identity? | Request | Desired Decision |
|---|---|---|---|
| `export-worker` | Yes | Read object A1 within granted job J1 | May permit if all constraints hold |
| `export-worker` | Yes | Read object B1 outside J1's scope | **Deny** despite valid service identity |
| `notification-service` | Yes | Access report URL signing API | Deny if task does not require it |
| Unverified workload | No | Sends request with `X-Service: export-worker` | **Deny** despite valid-looking header |

**Successful identification** only tells the system *who*. *What may be done* requires specific policy and resource evaluation. If an API writes `if service == "export-worker": allow_all`, distinct identities become a **privileged backdoor** rather than protection.

### Coordinating Authority Sources

- **IAM/resource policy:** Which prefixes/buckets/DB tables or APIs may the workload access?
- **Application policy:** Is the job/actor authorized for the specific object/tenant/action?
- **Domain state:** Is the document ready and not quarantined/revoked?
- **Capability:** Does the token/grant carry matching scope, issuer, audience, expiry, and replay protection?
- **Network controls:** Can the caller reach the required endpoint?
- **Audit:** Who executed the action and which evidence was used?

No single layer replaces all the others. IAM allowing a worker to read a prefix does not prove it may return tenant B's contents to user A.

## 8. Issuing and Verifying Service Credentials

Multiple valid mechanisms exist: mTLS certificates, platform tokens, OIDC workload federation, or governed service accounts. The general rule is **trusted issuer, exact audience binding, and bounded lifecycle**.

### Logical Steps

```mermaid
sequenceDiagram
    participant W as Workload A
    participant I as Trusted workload issuer
    participant B as Service B
    participant P as Policy
    W->>I: Prove workload identity via platform mechanism
    I-->>W: Short-lived credential for A, audience B
    W->>B: Request + credential
    B->>B: Verify issuer, signature/chain, subject, audience, expiry
    alt Invalid identity evidence
        B-->>W: Do not execute
    else Workload A verified
        B->>P: Authorize A + action + resource + context
        P-->>B: ALLOW / DENY / INDETERMINATE
        alt Explicit ALLOW only
            B-->>W: Result within granted scope
        else DENY or ERROR
            B-->>W: Grant no permission or data
        end
    end
```

Credential issuance steps depend on the platform. Never build custom issuers, JWT validators, or cryptographic algorithms when vetted libraries/solutions exist.

### Properties to Verify

- **Issuer/trust anchor:** Is this the CA/issuer configured for this environment?
- **Subject/workload:** Which caller is asserted; are namespace, project, deployment, or cluster bound?
- **Audience:** Was this credential issued for **this exact receiver** or forwarded from another service?
- **Validity:** `not before`, expiry, rotation/revocation per policy.
- **Integrity:** Signature/certificate and authentication channel validated.
- **Context:** Is the caller identity used appropriately for the action and resource?
- **Errors:** Do missing keys, malformed responses, timeouts, or verifier errors turn into `ALLOW`?

**Never copy bearer tokens** from service A to B/C if the token is scoped only to audience A; arbitrary forwarding breaks context and widens credential exposure.

### What Does mTLS Protect?

mTLS can authenticate **both client and server** via certificates and establish a protected channel. However, a client certificate authenticating a workload is only **identification**. The relying service must still check allowed names/identities, caller → API policies, resources/actions, and any delegated user context.

**Note:** mTLS does not protect a queue message after it is persisted, nor does it guarantee controllers/workers lack object-level authorization bugs.

## 9. Applying the Principle in Kubernetes

Kubernetes provides **ServiceAccount** to give namespace-scoped identity to workloads/pods interacting with APIs or supported identity federation mechanisms. A Pod does not automatically need every permission in its namespace; Kubernetes API privileges depend on **RBAC** and related configuration.

### Configuration Anti-Pattern

```yaml
# Not recommended.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: platform-admin-shared
  namespace: app
---
# Multiple Pods across different functions share:
# serviceAccountName: platform-admin-shared
# RoleBinding with broad cluster privileges.
```

If that shared service account is bound permissions to read secrets or edit resources broadly, compromising a low-trust Pod impacts the rest of the system.

### Two Logical Service Accounts for Two Responsibilities

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: billing-api
  namespace: billing-prod
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-export-worker
  namespace: billing-prod
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-api
  namespace: billing-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: billing-api
  template:
    metadata:
      labels:
        app: billing-api
    spec:
      serviceAccountName: billing-api
      automountServiceAccountToken: false
      containers:
        - name: api
          image: example.invalid/billing-api:reviewed-version
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
          ports:
            - containerPort: 8080
```

This is a **partial illustrative manifest** only. Image/namespace names are not production configs; environments also need NetworkPolicies, resource limits, liveness/readiness probes, secret handling, RBAC, admission policies, and storage configuration.

**Note:** `automountServiceAccountToken: false` stops auto-mounting the default API token into Pods. When a workload **needs** a token to call the Kubernetes API or a workload identity provider, use **supported projection/issuer mechanisms** configured with appropriate audience, expiry, and permissions—never enable broad mounting across all Pods for convenience.

### Audience-Bound Projected Service-Account Token

Example when a workload needs a dedicated token for a relying service that understands and verifies this token type:

```yaml
# Illustrative Pod spec excerpt only. Relying service must verify token.
spec:
  serviceAccountName: invoice-export-worker
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: example.invalid/export-worker:reviewed-version
      volumeMounts:
        - name: workload-identity
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: workload-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: internal-policy-api
              expirationSeconds: 1800
```

**Correct interpretation:**

- The token is requested for `internal-policy-api` and **must not** be forwarded directly to storage or services with other audiences.
- The relying service must use supported issuer/claim/binding verification; **never** trust a token merely because it came from a mounted path.
- Tokens expire and are refreshed by kubelet per deployment mechanics; consumers must read current tokens appropriately rather than caching an old copy forever.
- If a workload needs cloud object storage access, configure separate **workload federation/cloud roles** and policies; never assume a Kubernetes ServiceAccount token inherently grants bucket reads.
- Kubernetes RBAC governs the **Kubernetes API**, not application permissions or cloud IAM. A uniquely named ServiceAccount bound to `cluster-admin` is not least privilege.

### Least-Privilege Review Matrix

| Workload Identity | Kubernetes API | App/API | Data/Cloud IAM |
|---|---|---|---|
| `billing-api` | None if unneeded | Verify user, call policy per action | Read metadata in app scope |
| `invoice-export-worker` | None if unneeded | Read assigned job, call policy | Read inputs/write outputs strictly in job scope |
| `notification-service` | None if unneeded | Send notifications via protected API | No invoice storage reads |
| `policy-service` | Per policy management duties | Serve decision endpoint | Read required policy data |
| `signer` | None if unneeded | Sign valid grant types, check caller | Use only specific keys per KMS policy |
| `cleanup-worker` | Only if managing Pods/Jobs | Clean eligible staging resources | Delete staging only; never delete published artifacts |

**For thorough reviews:** effective privileges span RBAC, cloud IAM, volume mounts, network reachability, role assumptions, resource policies, and auxiliary credentials. A service account name alone never captures all those paths.

## 10. Comparison Example: Shared API Key vs. Workload Identity

### Anti-Pattern: One Key Shared Across Functions

```python
# ANTI-PATTERN — do not use in production.
SHARED_PLATFORM_TOKEN = "static-credential-copied-to-every-service"


def send_notification(mail_client):
    mail_client.send_email(token=SHARED_PLATFORM_TOKEN)


def export_invoice(storage_client, invoice_path):
    # Same token holds read permissions across all storage.
    return storage_client.read_any(
        token=SHARED_PLATFORM_TOKEN,
        path=invoice_path,
    )
```

Not only is there risk of leaking secrets in source code, **what the token can do** exceeds each consumer's task. Even moving the token to environment variables leaves privilege-sharing intact if processes keep sharing one credential.

### Designing Separate Contracts

```python
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


@dataclass(frozen=True)
class VerifiedWorkload:
    service_id: str
    environment: str
    issuer: str


@dataclass(frozen=True)
class VerifiedUser:
    subject_id: str
    tenant_id: str


@dataclass(frozen=True)
class ExportJob:
    id: str
    actor_id: str
    tenant_id: str
    resource_ids: tuple[str, ...]
    state: str
    version: int


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


class JobRepository(Protocol):
    def get_authoritative(self, job_id: str) -> ExportJob | None: ...


class ExportAuthorizer(Protocol):
    def evaluate(self, workload: VerifiedWorkload, job: ExportJob) -> Decision:
        ...


class ScopedStorage(Protocol):
    def read_for_job(self, job_id: str, resource_id: str) -> bytes: ...


def execute_export_job(
    workload: VerifiedWorkload,
    job_id: str,
    jobs: JobRepository,
    authorizer: ExportAuthorizer,
    storage: ScopedStorage,
):
    # Only the export workload in the right environment may run this use case.
    if workload.service_id != "invoice-export-worker":
        raise Forbidden()
    if workload.environment != "prod":
        raise Forbidden()

    job = jobs.get_authoritative(job_id)
    if job is None or job.state != "READY":
        raise JobUnavailable()

    try:
        decision = authorizer.evaluate(workload, job)
    except AuthorizationUnavailable:
        raise SecurityDependencyUnavailable()

    if decision is not Decision.ALLOW:
        raise ForbiddenOrUnavailable()

    # Repo/policy must ensure each resource in the job is authorized.
    # Storage/IAM must bound scope and verify job association.
    return [
        storage.read_for_job(job.id, resource_id)
        for resource_id in job.resource_ids
    ]
```

**Important caveats on the pseudocode:**

- `VerifiedWorkload` is a dataclass and **does not prove** data passed authentication; only the authoritative identity verifier at the trust boundary may instantiate it.
- Checking `service_id` strings inside the use case is only **application-level defense-in-depth**, not a replacement for cryptographic checks at network boundaries or IAM.
- `jobs.get_authoritative` must return a server-controlled record, never a client-supplied job scope.
- `authorizer.evaluate` must verify actor/job permissions, action, and resource per contract; **matching the workload alone is insufficient**.
- If policy denies one resource in a job, never fall back to reading the entire list.
- Actual tokens, IAM, and storage adapters must constrain reads/writes by scope; naming something `ScopedStorage` provides no automatic protection.
- The snippet does not cover TOCTOU, retries, permission revocation, streaming, artifact state, or unexpected exceptions, all of which must be handled explicitly in production.

### Decision Contract on Failure

```text
workload credential invalid/expired/wrong audience
  -> do not establish VerifiedWorkload

workload identity valid but not authorized for service endpoint
  -> DENY

workload authorized but user/job/resource out of scope
  -> DENY

policy timeout, missing data, unknown result
  -> INDETERMINATE / error -> no privileged action

only explicit ALLOW for correct workload + job + resource
  -> perform narrowly scoped operation
```

Turning every error into `ALLOW` to "keep the system running" is **fail-open**. Whether the API returns `403` or `503` depends on the error contract, yet it must **never** perform unauthorized operations.

## 11. Relationship to User Identity and On-Behalf-Of Delegation

In practice, `billing-api` needs to perform actions for user A. When services call downstream services, the system may need to carry:

- **Caller service identity:** proof that `billing-api` is a workload permitted to invoke the endpoint.
- **End-user context:** verified principal A and the action/resource A requests.
- **Delegated authority:** evidence the API may act for A **within a defined scope**.

### Anti-Pattern: Machine Identity "Masking" Every User Request

```text
User A -> Billing API -> Export Worker -> Storage

Worker:
  "I am export-worker, I hold a storage admin key,
   so any documentId in the job can be read."
```

This is a confused deputy. A only has to send a tenant B document ID to trick the worker into abusing its own privileges.

### Safer Model

```mermaid
sequenceDiagram
    actor U as User A
    participant API as Billing API identity
    participant P as Policy
    participant J as Job store
    participant W as Export worker identity
    participant S as Scoped storage
    U->>API: Request export invoice A1
    API->>API: Verify human identity A
    API->>P: Authorize A + export + A1
    P-->>API: ALLOW / DENY / ERROR
    alt Explicit ALLOW
        API->>J: Create authoritative job actor=A, scope=A1, expiry/version
        API-->>U: Job reference
        J-->>W: Dispatch job ID, not arbitrary path
        W->>W: Authenticate own workload identity
        W->>J: Load authoritative job + scope
        W->>P: Validate effective job authorization
        P-->>W: ALLOW / DENY / ERROR
        alt ALLOW
            W->>S: Read only A1 within scoped job
            W->>J: Commit private artifact state
        else DENY / ERROR
            W->>J: Stop without unauthorized output
        end
    else DENY / ERROR
        API-->>U: No authorized export
    end
```

Several ways exist to protect jobs:

1. **Authoritative job records:** Queue passes only `job_id`; worker fetches actor/scope/state from the database and checks validity.
2. **Bound capabilities:** Issued by a trusted issuer for a specific action/resource/job with matching audience/expiry; worker validates before use.
3. **Combined:** Job record rechecked at execution; short-lived tokens bound the caller and storage access.

Not every job needs the exact same pattern. Yet **never promote an `approved=true` payload field into unrestricted machine authority**.

### Revoking Permissions While a Job Is Queued

The design must specify:

- If A loses permissions after job creation, does the worker **recheck** before using data?
- When using a time-bounded grant, when does it expire or get revoked, and how does the worker respond?
- If an artifact was generated before revocation, must the download API recheck current permissions?
- Do retries, replays, and concurrent processing preserve exact actor/scope/version?

Distinct identities tell you what a workload is doing, yet **do not automatically solve time-varying permissions**.

## 12. Distinct Identities in Multi-Tenancy

A SaaS platform may run shared workers for multiple tenants. There are two separate isolation layers:

- **Workload identity:** e.g., `export-worker/prod` responsible for processing export jobs.
- **Tenant/resource authorization:** job J contains only authorized tenant A data; storage and policies restrict access to the necessary scope.

### Choosing the Right Model

| Design | Benefits | Limitations/Risks |
|---|---|---|
| Shared worker identity + object-level authz | Simple and resource-efficient | Compromised worker may hold broad infra privileges without lower-layer scoping |
| Dedicated workers by risk tier | Isolates sensitive data from untrusted parsers | Higher operational and IAM configuration overhead |
| Per-tenant workload identities | Narrows IAM-layer blast radius | Many roles/tokens; complex lifecycle and mix-up prevention |
| Per-job scoped credentials/capabilities | Tight scope/TTL for short jobs | Relies on trusted broker/issuer; replay and revocation require design |
| Per-tenant storage partitions + IAM | Limits asset reach on service compromise | Backups/ops/indexers/DBs still require proper permissions |

**There is no absolute guarantee** that a job-specific token isolates data in the RAM of a single worker process running multiple tenants. If an attacker takes over the whole process, they can read data already loaded into memory. High-risk workloads require **process/container/runtime isolation**, concurrency limits, and network/storage scoping.

### Consequences of Shared Tenant Identity State

If `currentTenant` is a mutable global variable overwritten across concurrent jobs, even a worker with a distinct service identity can read the wrong tenant. Use an **immutable verified job context**, partition request/job state and namespaces properly, and run concurrency tests.

## 13. Service Identity and Credential Lifecycle

A service identity **cannot simply be created and forgotten**. It needs an owner, policies, scoped permissions, and a retirement path.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ACTIVE: approved + provisioned identity/policy
    ACTIVE --> ROTATING: credential near expiry or change
    ROTATING --> ACTIVE: new credential verified
    ACTIVE --> SUSPENDED: suspected leak / incident containment
    ACTIVE --> RETIRED: workload decommissioned
    SUSPENDED --> ACTIVE: controlled recovery
    SUSPENDED --> RETIRED: revoked
    RETIRED --> [*]
```

The **logical identity** can persist while its credentials change. **Credentials** have their own lifecycle: issuance → use → expiry/rotation → revocation/destruction. You do not delete the whole service account on every token rotation.

### Operational Questions

- Who may create or edit identities, trust policies, or role bindings?
- How does a workload prove legitimacy to receive a credential?
- How long does a credential live, and how is it mounted/delivered to the process?
- Can a leaked credential be revoked without disrupting unrelated workloads?
- How do you detect a secret used from an unexpected location or environment?
- How do key/cert rotations work across multiple active instances?
- When a workload is deleted, who removes old roles, trust relationships, policies, and grants?
- Are there emergency revocation and **approved break-glass** procedures?

### Avoiding Long-Lived Static Credentials

If a legacy long-lived API key cannot be replaced immediately:

1. Clearly identify which application uses it and who owns it.
2. Constrain roles, actions, resources, connection origins, and environments wherever possible.
3. Store in a secret manager with tight read permissions—never in source code, images, or logs.
4. Issue a new key, migrate consumers in controlled stages, verify, then deactivate the old key.
5. Monitor last-used timestamps and schedule migration to workload identity/federation.

Never "rotate" a key by issuing a new one while leaving the old one valid indefinitely. Nor should you abruptly disable an active credential without a transition and safe rollback plan; **keep overlap windows bounded and intentional**.

## 14. When Identity Providers or Policy Services Fail

A design with distinct identities often depends on issuers, token brokers, CAs, or policy services. Behavior when those dependencies fail is part of the security architecture.

| Failure | Dangerous Behavior | Safe Behavior |
|---|---|---|
| Cannot fetch new credential | Fall back to hard-coded shared admin key | Halt privileged operation; retry with policy-bounded backoff |
| Token expired | Skip expiry check to keep running | Require valid credential; refresh via supported mechanism |
| mTLS handshake failed | Fall back to unauthenticated connection | Never transmit sensitive data over unverified channel |
| Wrong audience | Accept token because issuer matches | Reject token with wrong audience |
| Policy service timeout | Allow by default to avoid outage | Do not execute sensitive action; fail appropriately |
| Stale permission cache | Reuse `lastAllow` from prior request | Re-evaluate or deny per policy |
| Credential revoked | Keep honoring until another incident surfaces | Enforce revocation/expiry per commitments |
| Role/policy missing | Grant `admin` because "not yet configured" | Default to zero privileges; surface misconfiguration |
| Backup identity compromised | Switch all services to shared admin credential | Use tightly scoped, audited recovery mechanism |

**Fail secure** does not force every error to return HTTP `403`: when an identity/policy dependency is unavailable, `503` may be more accurate. The core rule is **never grant unintended permissions**.

### Availability and Graceful Degradation

When a central identity service fails, caching verified evidence or valid bounded certificates may help, provided you define **lifetimes, revocation conditions, and which data sensitivity tiers may continue**. Never turn an availability requirement into "if verification fails, trust every request."

## 15. Auditing and Observability by Exact Identity

Auditing should answer simultaneously:

- **Which workload** performed the call?
- **Which user/job** initiated the request, if applicable?
- **What action, resource, tenant, and outcome** occurred?
- **Which credential/trust policy version** or verification details applied?
- **Which enforcement point** made the decision?
- **Which correlation ID/job ID** links the steps?

### Sample Event

```yaml
# Illustrative audit event, containing no raw credentials.
event_type: sensitive-resource-access
timestamp: "2026-12-03T03:00:00Z"
caller_service_id: invoice-export-worker
environment: production
workload_instance_ref: worker-instance-opaque
initiating_actor_ref: user-A
job_ref: job-J1
action: invoice:export
resource_ref: invoice-A1
tenant_ref: tenant-A
decision: ALLOW
policy_revision: p-42
credential_subject_ref: workload-subject
correlation_id: trace-opaque
raw_token_logged: false
```

**Never** log raw bearer tokens, private keys, `Authorization` headers, signed URLs, or invoice payloads. Credential subjects/issuers aid investigations, but balance privacy and log-system access controls.

### What Audits Gain from Distinct Identities

If storage sees every action coming from `platform-admin-shared`, investigators cannot separate API flaws from worker flaws. With task-separated identities, audits capture the **caller workload**, helping detect flow anomalies: e.g., `notification-service` trying to read a document bucket flags immediately as unusual.

Still, audits need **actor/job context**; seeing `export-worker` read A1 does not prove user A was authorized to request that export.

## 16. Threat Modeling: What If a Service Is Compromised?

A threat model should not stop at "we gave it a separate service account." Ask what a compromised identity can **access, sign, grant, escalate, or move laterally** to.

| Scenario | Weakness | Potential Impact | Key Controls |
|---|---|---|---|
| Notification workload exploited | Shares admin token with worker | Reads/alters invoices | Separate identities and IAM per function |
| Dev job reaches prod DB | Credentials/roles shared across envs | Production data leak | Separate issuers/roles/trust policies/envs |
| Worker trusts `approved=true` in message | Skips actor/job scope validation | Confused deputy reads other tenant | Authoritative job store + object authz |
| Attacker spoofs `X-Service-Name` | Trusts client-supplied headers | Service impersonation | Verify workload credential/channel |
| Token for A used on service B | Missing audience verification | Token replay / cross-service confusion | Audience binding and expiry |
| Service permitted to assume admin role | Trust policy fails to constrain caller | Privilege escalation | Constrain role assumption, audit |
| Pod reads another Pod's secret | Overbroad Kubernetes RBAC/mounts | Multiple credentials leaked | Distinct SA, tight RBAC and secret access |
| Parser process compromised | Shares identity with signer | Signs unauthorized grants | Separate identities/runtimes, purpose-bound API |
| Credential leaked in logs | Observability copies tokens | Replay of machine privileges | Redaction, rotation, monitoring |
| Policy timeout | Allow-all fallback | Out-of-scope object reads | Fail secure and fault injection |
| Old token usable after revocation | Lifecycle/cache mismatch | Access continues past authorization | TTL/revocation/validation alignment |
| Shared UID/mount despite different account names | OS isolation absent | Reads other workload's data/credentials | Restrict filesystem namespaces/UIDs/mounts |
| Workload calls internal admin endpoint | Overly permissive network and policy | Lateral movement | Network segmentation + caller authz |
| Shared queue routes B's job to worker A | Missing namespace/job scope check | Cross-tenant data access | Scoped job validation and storage IAM |
| Cron/backup reads whole DB | Broad out-of-band admin path | Huge blast radius | Dedicated backup identity, minimal read scope, audit |

### Privilege Boundaries Are More Than Service Identity

A process with a separate service identity that still mounts the Docker socket or runs as root with broad `hostPath` mounts can break out of its intended sandbox. Similarly, two workloads with distinct IAM roles that can both invoke an **arbitrary-payload signer API** achieve the same unauthorized signing capability.

Reviews must assess **aggregate effective privileges**: IAM, RBAC, secret mounts, network reachability, database roles, host privileges, service APIs, and **indirect delegation paths**.

## 17. Positive and Negative Testing for Service Identity

### 17.1. Define Test Data

Set up a test environment containing:

- `billing-api/prod` — permitted to call policy per action.
- `invoice-export-worker/prod` — permitted to process job J1 and resource A1.
- `notification-service/prod` — permitted only to send notifications.
- `billing-api/dev` — zero access to production assets.
- `unregistered-workload` — no recognized identity.
- `user-A` / tenant A and `user-B` / tenant B.
- Job J1 containing A1; job J2 containing B1; scoped object storage isolation.
- Scenarios covering valid tokens, wrong issuer, wrong audience, expired, and revoked tokens.

### 17.2. Test Matrix

| ID | Condition | Expected Outcome | Evidence |
|---|---|---|---|
| ID01 | Export worker calls right API with valid credential | Authenticated as export worker | Identity trace |
| ID02 | Notification calls mail API using its own identity | Succeeds within scope | API + policy |
| ID03 | Notification calls invoice storage | Denied | IAM + storage access log |
| ID04 | Dev identity calls production policy/DB | Denied | Trust policy and integration test |
| ID05 | Caller sends `X-Service-Name=export-worker` without credential | Not authenticated | Service response |
| ID06 | Token has valid signature but wrong audience | Rejected | Verifier + backend |
| ID07 | Expired or not-yet-valid token | No privileged access | Verifier |
| ID08 | Issuer or CA outside trust configuration | Rejected | TLS/token validation |
| ID09 | Export worker has right identity but out-of-scope job | Resource not read | Worker + job DB + storage |
| ID10 | Job J1 contains A1, message tampered to request B1 | B1 not read | Job store + artifact |
| ID11 | User A lacks rights on B1 despite API holding service credential | B1 not exported | Policy + E2E |
| ID12 | Policy service timeout | No `ALLOW` or unauthorized artifact | Fault injection |
| ID13 | Workload credential rotation | New credential works; old invalidated per policy | Lifecycle test |
| ID14 | One service locked/revoked | Unrelated workloads keep running | IAM + regression |
| ID15 | Worker credential exposed in simulated log | Token scrubbed from telemetry | Redaction test |
| ID16 | Export worker role expanded beyond necessity | Policy review/test flags new permission | IAM policy regression |
| ID17 | Direct storage path bypassing API | IAM denies out-of-scope access | Storage policy |
| ID18 | Queue event replayed or actor tampered | Scope not escalated, idempotency preserved | Queue/job integration |
| ID19 | Jobs A and B interleave concurrently | Tenant/security contexts never mix | Concurrency test |
| ID20 | Connection to identity issuer lost | No fallback to shared admin credential | Recovery/fault test |
| ID21 | Workload presents another service's key | Receiver rejects mismatched identity | Authn + role policy |
| ID22 | Signer receives payload outside valid grant types | Does not sign against policy | Purpose-bound signing test |

**Do not check HTTP status alone.** For `DENY` cases, verify DB, queues, signed URLs, storage, artifacts, secret access, and audits where relevant: an API returning `403` after reading or leaking B1's contents still violates the invariant.

### 17.3. Given–When–Then

```text
Given: notification-service has a valid identity and no invoice-reading permissions.
When: notification-service tries to read invoice A1 via object storage/API.
Then: the action is denied.
And: no bytes, URLs, or sensitive side effects are produced.

Given: export-worker holds a valid credential, and job J1 covers only A1.
When: an event requests exporting B1 for an unauthorized user.
Then: the worker does not read B1 and produces no ZIP containing B1.

Given: a token was issued for policy-api and presented to storage-api.
When: storage-api validates the token.
Then: wrong audience, rejected.

Given: the identity issuer cannot issue new tokens.
When: a workload without a valid credential requests a sensitive operation.
Then: it does not fall back to a shared admin credential.
```

## 18. Python Test Example with Spy and Fake

This example illustrates testing the flow from identity to job/storage. It does not generate real credentials, so **contract/integration tests** with real verifiers/IAM in a representative environment remain essential.

```python
# Pytest pseudocode: exceptions/fixtures must be supplied by the project.
import pytest


class StorageSpy:
    def __init__(self):
        self.reads = []

    def read_for_job(self, job_id, resource_id):
        self.reads.append((job_id, resource_id))
        return b"fake-invoice"


class DecisionStub:
    def __init__(self, decision):
        self.decision = decision

    def evaluate(self, workload, job):
        return self.decision


def test_wrong_service_cannot_execute_export(job_j1, jobs):
    storage = StorageSpy()
    wrong_workload = VerifiedWorkload(
        "notification-service", "prod", "trusted-issuer"
    )

    with pytest.raises(Forbidden):
        execute_export_job(
            wrong_workload, job_j1.id, jobs,
            DecisionStub(Decision.ALLOW), storage
        )

    assert storage.reads == []


def test_export_worker_deny_never_reads_storage(job_j1, jobs):
    storage = StorageSpy()
    worker = VerifiedWorkload(
        "invoice-export-worker", "prod", "trusted-issuer"
    )

    with pytest.raises(ForbiddenOrUnavailable):
        execute_export_job(
            worker, job_j1.id, jobs,
            DecisionStub(Decision.DENY), storage
        )

    assert storage.reads == []


def test_export_worker_unknown_never_reads_storage(job_j1, jobs):
    storage = StorageSpy()
    worker = VerifiedWorkload(
        "invoice-export-worker", "prod", "trusted-issuer"
    )

    with pytest.raises(ForbiddenOrUnavailable):
        execute_export_job(
            worker, job_j1.id, jobs,
            DecisionStub(Decision.INDETERMINATE), storage
        )

    assert storage.reads == []
```

**Limitation:** Unit tests prove function flow, not that attackers cannot forge `VerifiedWorkload`, that real Kubernetes tokens are properly verified, or that storage IAM enforces least privilege. Those require integration, configuration, and live-path testing.

### Contract Tests for Identity Validators

A contract suite should cover:

- Tokens/certificates accepted only from configured issuers/CAs.
- Identity mapped accurately to service, environment, and namespace/project where constrained.
- Wrong audience, expiry, signature, issuer, or policy → **no identity granted**.
- Unknown/malformed responses and timeouts never become `ALLOW`.
- Workload A's token cannot act as workload B solely by belonging to the same organization.
- Rotation/revocation and clock skew obey documented policy.
- Relying services never use unauthenticated `X-Forwarded-User` or `X-Service-Name` headers as authority.

## 19. Migration: From Shared Service Accounts to Distinct Identities

Abruptly swapping shared credentials can cause outages. Yet **preserving admin rights while splitting names** yields no real security. Roll out in stages:

### Step 1 — Inventory

Catalog workloads, owners, credentials, cloud roles, RBAC, database accounts, secret mounts, resource policies, networks, queues, and endpoints in use. Determine **effective permissions** across all attached policies, not just directly attached ones.

### Step 2 — Observe Actual Usage

From audits, traces, and business specs, record the actions/resources actually required. Caution: **seeing zero activity over a few days does not prove a permission is unused** for rare tasks; verify with owners and test realistic scenarios.

### Step 3 — Group by Trust Boundary

Separate functions with distinct risk profiles: APIs, workers parsing untrusted files, signers, policy admins, cleanup/backup, notifications. Ensure non-prod and prod have distinct identities and permissions.

### Step 4 — Define Least-Privilege Policies

For each workload, specify:

```text
service identity:
  exact workload name and environment
allowed actions:
  API endpoints / storage methods / DB operations
resource scope:
  tenant/job/bucket prefix/table/object as applicable
allowed delegation:
  what user/job context may be carried
credential lifecycle:
  issuer, audience, TTL, rotation, revocation
evidence:
  tests, logs, owner, review date
```

A policy stating merely "read storage" is incomplete; specify **which objects, which methods, and whether role assumptions are possible**.

### Step 5 — Issue New Identities and Test in Parallel

Configure workload federation or dedicated credential issuance, attach new policies, and run positive/negative tests in representative staging. Where available, use dry-run/observation modes to spot missing permissions **before cutting off legacy credentials**.

### Step 6 — Migrate Workloads Safely

Switch consumer groups to their new identities incrementally. Verify the new credentials are actually in use with no silent fallback to shared tokens. Watch `401`/`403` rates, policy denials, job failures, and latency.

### Step 7 — Revoke Shared Credentials

Once all valid consumers have migrated, **disable and remove** legacy shared tokens, role bindings, and secret mounts. Verify no old images or configs still invoke legacy assume-role paths or credentials.

### Step 8 — Verify Permissions and Safe Rollback

A permission transition can break jobs if a legitimate operation was missed. When fixing, grant **minimum evidenced permissions** to the specific identity—never re-enable `admin-all` across services. Maintain an incident playbook and check for anomalous access paths.

### Step 9 — Maintain Ongoing Reviews

Whenever services, endpoints, storage providers, queues, or actions are added, re-review the identity–permission matrix. Sync configuration via change management, policy tests, and drift detection.

## 20. Architecture Decision Template and Permission Matrix

### Design Matrix

| Identity | Owner | Permitted | Forbidden | Test Conditions |
|---|---|---|---|---|
| `billing-api/prod` | Billing team | Verify users, read required metadata, create guarded jobs | Read raw signing keys, modify system-wide IAM | Right audience tokens; policy denies other objects |
| `invoice-export-worker/prod` | Billing team | Read valid job inputs, write private artifacts | Read arbitrary tenants, manage secrets | Job scope/JWT/IAM negative tests |
| `notification-service/prod` | Messaging team | Call mail API within quota | Read invoice storage or sign URLs | Storage denied |
| `policy-evaluator/prod` | Security platform | Evaluate policies from approved sources | Arbitrarily edit user roles without admin authority | Decision contract tests |
| `policy-admin/prod` | Security operations | Modify policies per approval | Read customer data without matching authority | SoD/admin audit |
| `key-signer/prod` | Security platform | Sign scoped tokens/grants | Return raw private keys or sign arbitrary payloads | KMS permissions + signer contract |
| `cleanup-worker/prod` | Platform team | Delete eligible staging resources | Delete published artifacts out of scope | Delete scope/generation tests |
| `billing-api/dev` | Developer team | Call dev resources | Access prod DB/storage | Cross-environment deny |

### Illustrative ADR

```yaml
# Decision document, not a direct IAM configuration.
decision_id: ADR-IDENTITY-003
title: distinct-workload-identities-by-privilege-boundary
status: proposed
drivers:
  - reduce-shared-credential-blast-radius
  - distinguish-api-export-worker-and-notification
  - prevent-nonprod-access-to-production
decisions:
  - allocate-distinct-service-identities-by-workload-and-environment
  - use-short-lived-workload-credentials-where-supported
  - limit-iam-actions-and-resources
  - require-end-user-or-job-object-authorization
  - no-allow-on-identity-or-policy-failure
  - separate-signing-and-policy-administration
constraints:
  - no-shared-admin-credential-fallback
  - no-client-controlled-service-identity
  - no-cross-environment-role-assumption
verification:
  - credential-issuer-and-audience-tests
  - storage-and-db-iam-negative-tests
  - queue-worker-scope-tests
  - credential-rotation-and-revocation-tests
  - audit-caller-attribution
residual_risks:
  - process-compromise-may-expose-in-memory-data
  - policy-misconfiguration
  - job-authorization-consistency
  - privileged-operator-access
owner: security-and-platform-teams
```

An ADR does not replace actual enforcement. Review role bindings, trust policies, principal claim mappings, deployments, and production access paths before considering the decision implemented.

## 21. Practice Exercise: Splitting Service Identities for an Invoicing SaaS

**Context:** A multi-tenant SaaS runs `billing-api`, `export-worker`, `notification-service`, and `signing-service`. All run in a single Kubernetes cluster using the same `platform-shared` ServiceAccount. Pods can read a secret containing a static cloud key with permissions to read/write all object storage and alter queue policies. Some backend calls rely on an `X-Service-Name` header for self-identification. `export-worker` processes messages with `actorId`, `tenantId`, `invoicePath`, and `approved=true`, without reading a job store. The team wants to separate identities but worries about latency and in-flight jobs.

### Tasks

1. **Draw the current-state diagram** marking service accounts, secret mounts, RBAC, cloud IAM, service-to-service APIs, queues, and storage.
2. **Identify at least eight threats**, including credential sharing, header spoofing, confused deputy, lateral movement, environment mix-ups, policy timeouts, ambiguous audits, and signer abuse.
3. **Propose distinct identities** for the four workloads, plus one for cleanup or policy administration if genuinely needed.
4. **Build a permission matrix** detailing actions, resources, environments, expected audiences, and forbidden capabilities per workload.
5. **Design the export flow** where the worker receives `jobId`, loads authoritative metadata, verifies actor/action/resource, and uses narrow storage permissions.
6. **Explain why mTLS or validly signed JWTs are insufficient**, and how to stop service A from forwarding an A-audience token to B.
7. **Draft a migration plan**: inventory, issue new credentials, test, migrate each service, disable shared tokens, and execute a controlled rollout.
8. **Write at least 10 tests**: notification reading storage, dev → prod, wrong-audience token, spoofed header, policy timeout, forged job, wrong-tenant job, revoked identity, role drift, and out-of-scope signed grant.
9. **Analyze two residual risks** remaining even after splitting identities: process compromise exposing data in RAM and flawed policy/application authorization.
10. **Write a short ADR** capturing owners, trust anchors, role boundaries, rotation schedules, and safe rollback conditions.

### Solution Hints

- Create service identities per workload/environment; isolate signers and administrative functions from APIs and workers.
- Use workload issuers/federation or short-lived credentials where supported, avoiding cluster-wide static cloud keys.
- Never trust `X-Service-Name` or `approved=true` from untrusted sources; verify credentials and job context.
- Workload authentication confirms **the right service**; authorization still checks **the right action/resource/actor**.
- Workers only process records with valid provenance and scope; storage IAM blocks arbitrary cross-tenant asset reads.
- Test IAM on representative infrastructure and verify **bytes, URLs, job artifacts, queues, and DBs** alongside denial outcomes.
- If rollout uncovers a missing permission, grant **the minimum approved permission**, never restoring the shared admin credential as a lasting workaround.

## 22. Common Misconceptions

**"Giving each microservice its own name means it has a distinct service identity."** Insufficient. You need identity verification, issuer/trust policies, credential lifecycles, and separated effective permissions.

**"Services on a private network do not need authentication."** False. Network location neither verifies workload identity nor stops lateral movement.

**"mTLS success means the caller is allowed every action."** False. mTLS authenticates the service, while authorization must still validate endpoint, resource, tenant, and context.

**"A Kubernetes ServiceAccount equals a cloud IAM role."** Not by default. Role/federation bindings are separate platform configurations.

**"Putting a shared key inside a secret manager is good enough."** A secret manager protects parts of storage/delivery; it does not fix too many workloads sharing **the same permissions**.

**"Separate identities automatically fix cross-tenant reads."** Insufficient. Object-level authorization, storage scoping, and testing remain mandatory.

**"Shorter-lived tokens eliminate the need for revocation or incident response."** False. Short TTLs shrink the risk window but do not erase active-window misuse or already-exfiltrated data.

**"One identity per pod is always most secure."** Not necessarily. If all pods perform the same task, giving each pod long-lived keys adds complexity without reducing permissions; prefer a logical identity with per-instance short-lived tokens.

**"Renaming a shared role into several identical roles solves the problem."** False if all of them can assume admin or access the same resources.

**"Seeing no IAM denials in tests means the policy is right."** Insufficient. Tests might hit nonexistent objects or miss real paths. Verify permissions against real resources in test environments and check side effects.

## 23. Pre-Implementation Checklist for Distinct Service Identities

- [ ] Inventoried all workloads, batch jobs, workers, APIs, signers, policy admins, backups, and cleanup services.
- [ ] Distinguished service/workload identity from human identity, credentials, roles, and delegated user/job authority.
- [ ] Assigned distinct identities to workloads differing in **task, privilege, or trust boundary**; avoided shared admin tokens for convenience.
- [ ] Separated identities, credentials, and permissions across production, development, and relevant test environments.
- [ ] Documented owner, purpose, issuer/trust anchor, audience, lifetime, and rotation/revocation procedures per identity.
- [ ] Provisioned credentials via trusted sources; rejected service identities from self-declared headers/bodies.
- [ ] Verified issuer, subject, signature/chain, audience, expiry, and bindings using platform mechanisms.
- [ ] Prevented forwarding bearer tokens to different-audience services or storing tokens in logs, URLs, or images.
- [ ] Inspected **effective permissions** across IAM/RBAC/resource policies/DB roles/networks and secret mounts.
- [ ] Closed privilege escalation paths via role assumption, admin APIs, or arbitrary-payload signers.
- [ ] Ensured service identification does not replace object-level authorization for user/job/action/resource/tenant.
- [ ] Configured queues/workers to rely on authoritative jobs/capabilities rather than trusting `approved=true`, arbitrary paths, or client-supplied scopes.
- [ ] Constrained workload storage reads/writes to exact required sources/destinations; prevented whole-bucket reads via service accounts.
- [ ] Enabled independent revocation of a compromised service without shutting down unrelated workloads.
- [ ] Eliminated shared admin fallbacks, signature-verification bypasses, or allow-all defaults on token/issuer/policy failures.
- [ ] Defined and tested semantics for credential rotation/revocation, delayed jobs, caching, retries, and failover.
- [ ] Configured audits distinguishing caller workload, initiating actor/job, action, resource, policy version, and outcome without logging raw secrets.
- [ ] Added negative tests for cross-service, cross-environment, wrong issuer/audience, spoofing, cross-tenant, and policy timeouts.
- [ ] Covered real machine permissions, DBs, queues, storage, and signed URLs (where applicable) via unit, contract, integration, and E2E tests.
- [ ] Analyzed shared UIDs, volumes, process memory, host privileges, and network paths; documented limits of distinct identities.
- [ ] Created a per-workload shared-credential migration plan verifying real permissions and revoking old credentials.
- [ ] Established re-review triggers for changes to services, policies, clusters, identity providers, storage, or delegated workflows.

## Conclusion

**Distinct service identities** is a central principle of **identity design** in secure architecture: each workload receives a verifiable identity, bounded in permissions by task, environment, and resource, and independently revocable when needed. As a result, a bug or leaked credential in a low-sensitivity component does not inherently grant privileges of a signer, policy administrator, or customer-data worker. Still, **service authentication never replaces object authorization or user identity**; APIs, queues, workers, and storage must continue verifying actor, action, resource, and context. Combining distinct identities with **least privilege, secure defaults, fail secure, complete mediation, non-bypassability, minimized sharing, and defense in depth** shrinks the attack surface, limits blast radius, and yields concrete evidence for pre-implementation architecture reviews.
