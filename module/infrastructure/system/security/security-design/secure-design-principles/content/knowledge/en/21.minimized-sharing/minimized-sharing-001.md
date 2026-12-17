# What Is Minimized Sharing

## Learning Objectives

After this lesson, you will be able to:

- Explain **minimized sharing** (reducing sharing to only what is necessary) as a secure design principle and distinguish it from prohibiting all forms of sharing.
- Identify what a system may be sharing: **data, permissions, credentials, state, memory, filesystem, cache, services, network paths, and administrative mechanisms**.
- Define the **trust boundary**, recipients, purpose, operations, resource scope, and lifetime of a share.
- Explain why overly broad sharing increases the **attack surface**, the risk of **cross-tenant access**, **lateral movement**, **confused deputy**, data leakage, and **blast radius** when a component is compromised.
- Design purposeful sharing using **least privilege**, object-level policies, scoped capabilities, workload separation, secure defaults, and revocation.
- Analyze trade-offs between security, collaboration, performance, and operational cost; identify residual risk when resources must be shared.
- Build a sharing matrix, threat model, and positive/negative test cases to evaluate a design before deployment.

## 1. What Is Minimized Sharing?

**Minimized sharing** is the principle of **sharing data, permissions, state, and system resources only to the extent genuinely required to perform an authorized task**. Instead of assuming every user or every service in an organization needs access to a shared data zone, we require each sharing relationship to have a justification, boundaries, an owner, and a way to verify it.

A secure sharing decision must answer six questions:

1. **Who is sharing with whom?** Which user, tenant, workload, service account, or partner?
2. **What is being shared?** A document, data fields, a secret, a queue, a volume, or the ability to call an API?
3. **For what purpose?** Viewing, editing, generating a report, verifying, backing up, or administering?
4. **Through which channel?** An authorized API, an expiring link, a database role, a shared volume, or a service-to-service call?
5. **For how long?** For a single request, a job, a project, or until revoked?
6. **What happens if the receiving component is compromised?** What else can it view, modify, or forward?

> **Core spirit:** Share **enough to get the job done**—do not expose extra data or permissions merely because sharing infrastructure is convenient.

### A Simple Example

In an enterprise invoice management platform, employee A has permission to view their department's invoices. A needs to send one specific invoice to auditor B for seven days.

- **Overly broad sharing:** granting B access to the entire bucket or all company invoices; creating an unexpiring public link.
- **Minimized sharing:** granting B **read-only access to one specific invoice**, with clear identity and expiration constraints, and without edit/delete or reshare rights if policy forbids it.
- **No sharing at all:** may prevent a legitimate audit task from being carried out.

Secure design is the second choice, **not automatically choosing an absolute ban**.

## 2. Why Does Sharing Create Risk?

Sharing creates additional **principals that can touch assets**, **access paths**, and **shared state to protect**. When one party fails, is compromised, or is misconfigured, the system can suffer impact beyond that party's intended scope of work.

| Risk | When sharing exceeds need | Possible consequence |
| --- | --- | --- |
| **Data exposure** | Multiple users/tenants read the same dataset or folder | One compromised account exposes many customers |
| **Cross-user/tenant access** | Cache key or object ID lacks tenant isolation | User A receives B's data |
| **Lateral movement** | Multiple services share a network, account, or mount | Attacker pivots from a low-sensitivity service to critical assets |
| **Confused deputy** | A worker with broad machine permissions acts on an unscoped request | Worker reads someone else's file on behalf of the caller |
| **Privilege escalation** | One role is shared across multiple different needs | Read access inadvertently comes with write/admin rights |
| **State interference** | Jobs or processes share temp/cache/global state | Overwrites, wrong context usage, races, and mixed data |
| **Secret compromise** | Multiple modules know the same signing key or API token | One compromised module affects all services |
| **Availability failure** | Tenants share unbounded quota/disk/queue | One tenant exhausts resources for the entire system |
| **Audit ambiguity** | Multiple people share an account/credential | Hard to trace who performed an action |
| **Policy drift** | Sharing rules are duplicated across multiple points | An old path continues allowing access after revocation |

**Minimizing sharing** both reduces the likelihood of unauthorized access and limits the **blast radius**: the scope of data, services, and users affected if a control fails.

However, simply splitting everything into independent services does not automatically make it safer. If those services still share **a single admin account and a single secret**, they may look separated on the surface while effective privileges remain broadly shared.

## 3. What Might Be Shared?

Do not think only of an application's "Share" button. In real systems, many sharing mechanisms **never appear in the user interface**.

| Asset / mechanism | Sharing example | What must be bounded |
| --- | --- | --- |
| **Documents and data tables** | Project folders, object storage, reports, export copies | Recipients, specific documents, actions, tenant |
| **Credentials / secrets** | API keys, tokens, signing keys used by multiple workloads | Who uses them, purpose, scope, lifetime, rotation capability |
| **Machine identities** | Workers sharing the same service account | IAM roles, resources, per-workload identity separation |
| **Sessions and security context** | `currentUser`, `currentTenant`, permission decision caches | Request lifecycle, principal, resource, action, version |
| **Filesystem / volumes** | `/tmp`, NFS/SMB shares, PVCs mounted on multiple pods | UID/GID/ACL, workspace, read/write permissions, and cleanup |
| **Memory / cache** | Shared Redis keys or process global state | Partitions, properly scoped keys, TTL/invalidation |
| **Database** | A schema, DB role, or connection pool shared across tenants | Query filters, row policies, DB roles, and transactions |
| **Network and control plane** | Broad VPC, shared VPN/peering, shared admin endpoints | Routes, source/destination, ports, and operational privileges |
| **Queue / worker** | Jobs from multiple tenants processed together | Job scope, tenant, idempotency, quota, and machine permissions |
| **Telemetry / backups** | Logs, tracing, backups containing data from many places | Redaction, access control, retention, restore permissions |
| **Approval mechanisms** | Shared admin roles, rights to edit policies across many projects | Separation of duties, scoped grants, and audit |
| **Shared libraries / functions** | File service, token signer, policy engine | Contracts, valid callers, bypass possibilities, infra permissions |

In threat modeling, mark **every path that touches the same asset or relies on a shared authority**. Sharing can occur at the data, logic, network, process, or organizational layer.

## 4. How Does Minimized Sharing Relate to Other Secure Design Principles?

Minimized sharing is commonly practiced alongside several principles, though it is **not identical to them**.

| Principle | Key question | Relationship to sharing |
| --- | --- | --- |
| **Minimized sharing** | What is shared between whom, through what path, and for how long? | Reduces unnecessary sharing relationships and shared surface area |
| **Least privilege** | How **much privilege** does each subject have to perform a task? | Narrows actions and resources within each sharing relationship |
| **Least common mechanism** | Is there a shared mechanism that can be separated or reduced? | Reduces reliance on shared mechanisms/points between mutually untrusted parties |
| **Isolation** | Are there boundaries preventing one party from affecting another? | Enforces separation via process, filesystem, network, and tenancy |
| **Secure defaults** | When unconfigured, who does the system share with by default? | Prefers private/restricted over public/everyone |
| **Complete mediation** | Does every access pass through authorization controls? | Prevents preview/export/workers from bypassing sharing policy |
| **Non-bypassability** | Is there an alternate path that avoids the guard? | Prevents direct origin, storage URLs, or legacy APIs from skipping checks |
| **Defense in depth** | When one layer fails, what else limits the impact? | App authz + IAM/storage policy + network isolation + audit |
| **Fail secure** | What happens if the policy or identity source fails? | Never turns an error into broader sharing |
| **Separation of duties** | Who proposes, approves, executes, and revokes access? | Prevents a single subject from creating unchecked privileged shares |

**Example:** separating tenant A/B directories is a form of minimized sharing and isolation. But if both workers still run as `root` on the same machine and mount both directories, **machine permissions** do not follow least privilege. Conversely, even if a worker has a narrow IAM role, the application can still get object-level authorization wrong.

Minimized sharing is the **design goal**, while least privilege, isolation, and mediation are the tools that uphold that goal in practice.

## 5. Trust Boundaries: Who Is Sharing with Whom?

Consider a financial report processing SaaS with tenant A and tenant B sharing an API gateway, queue, workers, and object storage. A valid flow might be: A uploads file A1, a worker processes A1, and the API serves the report to A and people A has shared it with.

### Data Flow Diagram

```mermaid
flowchart TD
    UA["User / Tenant A"] --> GW["Gateway: verify request"]
    UB["User / Tenant B"] --> GW
    GW --> API["Application API + object-level authz"]
    API --> META[("Metadata: owner, tenant, state, grants")]
    API --> J["Job service: actor + scope"]
    J --> Q["Queue: job reference"]
    Q --> W["Worker: check scope"]
    W --> ST[("Private object storage")]
    API --> ST
    API --> GR["Grant issuer: object/action/expiry"]
    GR --> R["Approved recipient"]
    ADM["Controlled admin plane"] --> META
    ADM --> ST
```

At each edge, ask:

- **What data or authority** crosses here? Metadata, file, token, job ID, or signed URL?
- Is the **source of truth** self-declared by the client or verified server-side?
- **Who can modify** the owner, tenant, share grant, or job scope?
- **Which workloads have direct access** to storage, DB, and queue?
- **Can the recipient reshare** or access other versions/documents?
- **Does a failure in one component** expose both tenants?

A path missing from the diagram can still exist in reality: legacy endpoints, cron jobs, backups, admin consoles, direct origin, or CDN. You must inventory actual paths rather than relying solely on the intended diagram.

## 6. Dimensions for Bounding a Share Grant

A sharing relationship can be described by a set of attributes:

```text
ShareGrant(
  grantor,         // who has authority to grant
  grantee,         // who receives
  resource,        // one object or defined set
  action,          // read, comment, export, edit ...
  context,         // tenant, environment, conditions
  not_before,
  expires_at,
  delegation,      // is resharing allowed?
  revocation,      // how to invalidate
  audit_reference
)
```

Depending on the system, not all of this information needs to live inside a token; it can be a **record in the DB** rechecked on every request. What matters is that it can be **defined and enforced**.

### Seven Dimensions of Minimized Sharing

1. **Reduce subjects:** grant only to those who need it; avoid `everyone` or whole teams when unnecessary.
2. **Reduce resources:** a single file, a subfolder, a table, or a filtered dataset.
3. **Reduce actions:** read-only instead of read/write/delete/reshare.
4. **Reduce inner data:** only required fields/sections; strip unrelated personal data where possible.
5. **Reduce duration:** expiring grants, job-scoped tokens, or appropriate just-in-time access.
6. **Reduce copy locations:** avoid duplicating content unnecessarily across caches, emails, logs, backups, and temp files.
7. **Reduce propagation:** recipients must not be able to grant broader access onward; bound capabilities and credentials.

Not every permission needs to expire in minutes. Long-running collaborative projects may need more durable grants; they still require an **owner, periodic review, and a revocation mechanism**.

### Sharing Content vs. Sharing Administrative Rights

Allowing someone to view a report does not mean allowing them to manage the folder's ACLs. Separate:

- `document:read` — view content.
- `document:comment` — post comments.
- `document:export` — produce a downloadable copy.
- `document:share` — grant access to others within policy bounds.
- `document:delete` — delete content.
- `tenant:manage-policy` — administer tenant-level permissions.

A role named `editor` that bundles share, delete, and policy admin rights may be **broader than the intended purpose** for many users.

## 7. The "Need to Share" Principle: Distinguishing Valid Collaboration from Over-Permissioning

A sharing decision should start from a **justified business need**, and only then choose the API or ACL structure.

| Need | Reasonable share | Share to avoid |
| --- | --- | --- |
| Auditor reads invoice A1 for seven days | Read access on A1 with specific recipient and expiry | Read access to all invoices of tenant A |
| Worker converts one file | Job references only A1, bounded storage permissions | Read/write mount of all tenants' files |
| Team co-edits a document | Edit role on the specific document/project | Organization-wide admin rights |
| Third party receives aggregated results | Export with field filtering and clear policy | Read-only DB share containing unrelated data |
| Email-sending service calls API | Credential scoped only to required send endpoint | Master API key shared across many systems |
| Dashboard displays metrics | Approved view/aggregate | Letting dashboard read raw data of all users |
| Support team investigates an issue | Bounded support access, audited, time-limited | Permanent full-access support account |

**Do not share raw data** when the recipient only needs a computed result. For instance, a department needing monthly revenue can use a controlled aggregate rather than a copy of every transaction row. However, aggregated data can still carry re-identification risk for overly small groups; assess it based on the dataset and context.

## 8. Data Sharing: Avoiding Overly Broad Copies and Caches

A file well protected in a DB or object storage can still leak through **copies**. Commonly forgotten copies include:

- Thumbnails/previews generated by workers.
- Exported report ZIP files or CSV files.
- Caches in CDNs, reverse proxies, or browsers.
- Temporary folders inside pipelines.
- Access logs containing signed URLs or sensitive data IDs.
- Backups, snapshots, analytics tables, and search indexes.
- Staging/test environments copying real production data.
- Emails, chat messages, or collaboration tools containing attachments.

### Tenant Cache Risks

A cache key like `report:monthly:2026-11` can be served across multiple tenants if it omits tenant identity and permission conditions. Cached data belonging to tenant A may be returned to B if the system checks only the key without binding authorization.

A key may need to include the attributes that affect the content:

```text
tenant_id
principal_or_role_scope (if content varies by permissions)
resource_id
query_parameters
resource_version
authorization_policy_version (when appropriate)
```

**There is no single cache key template for every system.** If the output depends on document state or changing user permissions, invalidation/TTL and cache partitioning must reflect that. Adding only `tenant_id` is insufficient when users within the same tenant have different permissions.

### Reduce Copies, Not Just Increase Encryption

Encryption at rest/in transit mitigates certain risks, but **does not eliminate** the risk of a recipient having overly broad rights to decrypt and forward data. If a copy is not needed in another environment, **do not create it**. When backups or exports are required, define:

- Owner and storage boundary.
- Access rights, especially for operational and restore tools.
- Retention, cleanup, and handling when a user revokes access.
- Whether logs/traces could contain data or capabilities.
- How to test that copies do not have weaker access paths than the source.

## 9. Sharing Credentials and Service Accounts: Privilege Propagation Risk

A common mistake is using **a single shared API key or service account** across multiple applications/workers for configuration convenience. When one component is compromised, that credential unlocks **all permissions granted to the entire group**.

### Example of Two Designs

**Broad-permission design:**

```text
service-account: platform-worker
permissions:
  - read-write ALL buckets
  - administer ALL queues
  - manage ALL secrets
consumers:
  - report-worker
  - image-worker
  - notification-service
```

**Narrowed design:**

```text
report-worker identity:
  - read only approved report-input scope
  - write only private report-output scope
  - consume only report queue

image-worker identity:
  - read only approved image-input scope
  - write only thumbnail-output scope

notification-service identity:
  - send notifications via bounded API
  - no direct read access to report storage
```

This is a **policy model**, not syntax for a specific cloud provider. Effective permissions also depend on actual policies, resource policies, assumable roles, network, runtime, and other credential types.

### Credential Design Principles

- Avoid sharing credentials across workloads with different duties or trust levels.
- Grant permissions to the **resources/actions** genuinely needed, not overly broad CIDRs or prefixes merely for convenience.
- Issue tokens with appropriate **audience, scope, and expiry**; verify them strictly at the receiver.
- Do not place raw secrets in source code, images, logs, URLs, or shared volumes.
- Have a rotation/revocation strategy and handle permissions for in-flight jobs.
- When a workload is compromised, assess whether it can **impersonate other services** using shared credentials.

**Splitting service account names while keeping every policy as system-wide admin does not achieve minimized sharing.** Examine **effective permissions**, not just the count of identities.

## 10. Sharing State and Shared Mechanisms: Reducing Cross-Boundary Impact

Data and credentials are not the only things needing limits. Shared state such as `currentTenant` or `lastAllow` can cause permission bleed across requests, especially under asynchronous execution.

### Mechanisms to Analyze

| Shared mechanism | Incorrect example | Mitigation |
| --- | --- | --- |
| Mutable global context | Request B reads A's `currentUser` | Request/job-scoped verified context |
| Shared authorization cache | `lastAllow[user]` used across all objects | Fully scoped keys or re-evaluation |
| Shared temp folder | Jobs use the same `output.pdf` name | Isolated workspace, safe filenames, cleanup |
| Shared queue | Worker consumes events lacking trusted tenant/scope | Authoritative job store, narrow role, quota |
| Shared memory | Process reads/writes another subject's state | Process/namespace isolation, proper ACLs |
| Database connection | Service uses a DBA account for every query | Task-specific DB roles, app authz, and RLS where appropriate |
| Shared admin API | Every team can modify system-wide policies | Separation of duties, approval, and audit logging |
| Shared logs | Staff across many teams view credentials or raw data | Redaction, access partitioning, and retention |

A shared mechanism does not always need to be eliminated completely. A **centralized file service** can help enforce policies more consistently than multiple services sharing a filesystem directly. However, that file service then becomes a **sensitive shared point** that must be protected via its interface, machine permissions, anti-bypass controls, availability, and monitoring.

### Do Not Confuse a Private Subnet with Tenant Isolation

Two workers in a private subnet mounting the same volume with the same UID can still read/write each other's files. Network isolation reduces connectivity, but does not control the local filesystem. Similarly, a database using row-level security can still leak through an export worker running with a DB role that bypasses RLS. Inspect **actual paths** and **actual identities**.

## 11. Scoped Sharing: Document Read Permission Design Example

Suppose user A wants to let B read document D for 24 hours. The system must verify:

1. A is a verified principal with `document:share` permission on D.
2. D is a managed resource; owner/tenant/state metadata comes from an authoritative server source.
3. B is an eligible recipient under cross-tenant sharing policy (if permitted).
4. The grant gives only `document:read`, without implicitly including `export`, `edit`, or `reshare`.
5. The grant has an expiration and a clear revocation path.
6. Every read path—main API, preview, derivative downloads—enforces the same permission or equivalent policy.
7. Logs and audit records capture required operation metadata without leaking credentials/capabilities.

### Grant Issuance and Usage Sequence

```mermaid
sequenceDiagram
    actor A as Document owner A
    actor B as Recipient B
    participant API as Document API
    participant AUTH as Authorizer
    participant DB as Metadata + grant store
    participant S as Private storage
    A->>API: Share D with B (read, expiry)
    API->>DB: Load authoritative metadata D
    DB-->>API: owner, tenant, state, version
    API->>AUTH: Can A share D to B?
    AUTH-->>API: ALLOW / DENY / ERROR
    alt ALLOW and valid scope
        API->>DB: Persist scoped grant
        API-->>A: Grant reference (not admin privilege)
    else DENY or ERROR
        API-->>A: Do not create grant
    end
    B->>API: Download D
    API->>DB: Load D + active grant for B
    API->>AUTH: Can B read D now?
    AUTH-->>API: ALLOW / DENY / ERROR
    alt ALLOW and valid state
        API->>S: Read authorized version D
        S-->>API: Content D
        API-->>B: Content D
    else DENY or ERROR
        API-->>B: Do not return content
    end
```

The diagram illustrates **one approach using DB-stored grants**. Another system might use signed capabilities, which still require verifying **issuer, scope, holder, expiry, revocation, and forwarding protections**. Never treat a valid signature as unlimited authority.

## 12. Python Example: Separating Share Requests from Storage Access

The snippet below is **Python-style pseudocode**; repositories, exceptions, and identity models must be implemented in a real system. Its goal is to demonstrate the order **verify → authorize → issue scoped grant**.

### Anti-pattern: Opening Folder-Wide Sharing

```python
# ANTI-PATTERN — DO NOT use in production.
def share_unsafe(request, storage):
    # Client self-declares path and recipient; no share permission check.
    folder = request.json["folder"]
    recipient = request.json["recipient"]
    storage.grant_full_access(folder, recipient)  # Read/write/delete entire folder.
    return {"shared": True}
```

The problem is not just a method named `grant_full_access`. The controller trusts a client-supplied path, does not verify authority to grant, and grants a broader set of actions than needed. A change in folder structure could expose data across multiple tenants.

### Minimal Grant Contracts

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Protocol


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class VerifiedPrincipal:
    id: str
    tenant_id: str


@dataclass(frozen=True)
class DocumentMetadata:
    id: str
    tenant_id: str
    owner_id: str
    state: str
    version: int


@dataclass(frozen=True)
class ShareRequest:
    recipient_id: str
    expires_at: datetime
    allow_reshare: bool = False


class Authorizer(Protocol):
    def evaluate(self, actor, action, resource, recipient) -> Decision:
        ...


class GrantRepository(Protocol):
    def create_scoped_grant(
        self, actor_id, recipient_id, document_id,
        action, expires_at, allow_reshare
    ) -> str:
        ...
```

`VerifiedPrincipal` means "verified" only if **constructed at a trusted authentication boundary**. In Python, a dataclass does not prevent in-process code from forging an instance. `GrantRepository` must protect actual writes, state, and transactions; never rely solely on type hints.

### Grant Creation Use Case

```python
from datetime import timedelta


def share_document(
    actor, document_id, share_request, documents,
    authorizer, grants, now
):
    if actor is None:
        raise Unauthorized()
    if not share_request.recipient_id:
        raise InvalidShareRequest()
    if share_request.expires_at.tzinfo is None:
        raise InvalidShareRequest()

    max_expiry = now + timedelta(hours=24)
    if not (now < share_request.expires_at <= max_expiry):
        raise InvalidShareRequest()

    document = documents.get_authoritative(document_id)
    if document is None:
        raise NotFoundOrForbidden()
    if document.state != "AVAILABLE":
        raise DocumentUnavailable()

    try:
        decision = authorizer.evaluate(
            actor, "document:share", document,
            share_request.recipient_id
        )
    except AuthorizationUnavailable:
        raise SecurityDependencyUnavailable()

    # Only an explicit ALLOW permits grant creation.
    if decision is Decision.DENY:
        raise NotFoundOrForbidden()
    if decision is not Decision.ALLOW:
        raise SecurityDependencyUnavailable()

    if share_request.allow_reshare:
        # Example product policy forbids resharing by default.
        raise InvalidShareRequest()

    return grants.create_scoped_grant(
        actor_id=actor.id,
        recipient_id=share_request.recipient_id,
        document_id=document.id,
        action="document:read",
        expires_at=share_request.expires_at,
        allow_reshare=False,
    )
```

**What the code illustrates:** narrow grants, verified identity, server-sourced resource, bounded expiration, explicit action, fail-secure behavior, and no implicit resharing.

**What the code leaves unresolved:** verifying `now` from a trusted clock, ensuring atomic grant updates with owner/permission changes, distributed revocation semantics, recipient identity verification, unexpected exceptions, rate limiting, auditing, read consistency, preview/export paths, and storage machine permissions. These require design and testing according to sensitivity.

### Reading Using a Verified Grant

```python
# Pseudocode; not a complete function.
def read_shared_document(recipient, document_id, documents,
                         grants, authorizer, storage, now):
    if recipient is None:
        raise Unauthorized()

    doc = documents.get_authoritative(document_id)
    if doc is None:
        raise NotFoundOrForbidden()

    grant = grants.get_active_grant(
        recipient_id=recipient.id,
        document_id=doc.id,
        action="document:read",
        at_time=now,
    )
    if grant is None or grant.revoked:
        raise NotFoundOrForbidden()

    # Access does not rely only on grant existence; also check
    # resource state and active policy conditions.
    decision = authorizer.evaluate(
        recipient, "document:read", doc, grant
    )
    if decision is not Decision.ALLOW or doc.state != "AVAILABLE":
        raise NotFoundOrForbidden()

    # Storage key and scope must come from a trusted backend,
    # with policies preventing check/use inconsistency.
    return storage.read_scoped(doc.id, doc.version)
```

Not every application must re-query `Authorizer` at every exact step; if using a delegated capability, the capability can be verified at the point of use. However, **every sensitive access requires valid proof of authority under the contract**, never user-asserted data.

## 13. Revocation, Expiration, and Time-Bounded Sharing

A permission granted today may no longer be appropriate tomorrow. The system must define a **lifecycle**:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ACTIVE: permission check + grant created
    REQUESTED --> REJECTED: denied or invalid
    ACTIVE --> REVOKED: authorized subject revokes
    ACTIVE --> EXPIRED: expired per policy
    ACTIVE --> SUSPENDED: temporary suspension condition
    SUSPENDED --> ACTIVE: re-approved within limits
    SUSPENDED --> REVOKED: revoked
    REJECTED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
```

A real system may not have every state above; they simply illustrate **conditional** transitions.

### Questions That Must Be Answered

- Who may revoke: grantor, owner, tenant admin, or policy engine?
- After revocation, how are an in-progress download request or an already open file descriptor handled?
- If an active **bearer signed URL** was issued, can it be revoked before expiry? If not, what is the acceptable risk window?
- If a recipient has already **downloaded a copy** to their machine, what can the system do about that copy? Revoking service access **does not automatically delete external copies**.
- With what latency do caches or replicas reflect permission updates?
- Do backups, thumbnails, and exported artifacts follow separate lifecycle rules?
- If the policy service temporarily fails, does it fall back to "everyone in the group can view"?

**Critical limitation:** minimized sharing **limits the granting and maintenance of access inside the system**; it does not promise that data someone already viewed or copied will vanish merely upon revocation. Therefore, **minimize the shared data from the start**.

## 14. When to Share and When to Separate?

An architectural decision must weigh **cost and risk**, not merely apply an absolute rule.

### Common Options

| Option | Benefit | What to verify |
| --- | --- | --- |
| Shared file service with guards | Easier policy maintenance, less duplicate logic | Shared point has broad privileges and requires bypass prevention |
| Separate storage zone per tenant | Limits incident scope | Operational cost, IAM/backup/restore, and migration |
| Single DB with tenant RLS | Resource efficiency, DB-level policy | DB roles, RLS-bypassing queries, admin, and exports |
| Separate service account per workload | Reduces privilege sharing | Permission mapping, rotation, and deployment config |
| Partitioned/scoped shared cache | Performance | Cache keys, eviction, invalidation, sensitive data |
| Temporary capabilities | Easy collaboration, can bound object/action/expiry | Forwarded bearer links, revocation semantics |
| Aggregate API instead of DB sharing | Reduces raw data exposure | API still needs authz and anti-inference controls |
| Shared queue with job scope | Reduces duplicate infrastructure | Worker isolation, quota, event provenance, and cross-tenant tests |

**Practical rule:** when assets are sensitive and subjects do not need to trust one another, **prefer narrow sharing boundaries and narrow machine permissions**. When sharing is unavoidable, define invariant-enforcing interfaces, appropriate logging, and continuous testing.

### Qualitative Blast-Radius Model

There is no single formula to quantify risk, but reviews can consider:

```text
Impact scope if an actor/workload is compromised
  ~ assets the actor can reach
  × actions it is permitted to perform
  × duration the permission remains valid
  × ability to forward or create copies
```

This is a **mental model**, not a probability equation or exact arithmetic product. It helps reveal that reducing just one dimension (such as shortening token lifetime while permissions still cover the entire bucket) may still fall short of the desired risk level.

## 15. Minimized Sharing and Zero Trust

**Zero trust** does not mean "trust nobody"; it means never treating network location or a prior authentication event as sufficient to skip current checks. Minimized sharing supports this mindset by narrowing **what a person or service can access after authentication**.

A workload with valid mTLS still needs authorization for the specific action and resource; a user in tenant A must still have permissions checked on document B. Coordinating controls include:

- **Identity:** verify subject/workload against the right issuer/audience/expiry.
- **Authorization:** check action–resource–tenant–context at the point of use.
- **Scoped storage/IAM:** limit effective process permissions in case upper-layer logic fails.
- **Network isolation:** reduce network paths beyond the task's need.
- **Quotas/rate limits:** prevent one party from exhausting shared resources.
- **Audit and detection:** identify anomalous sharing, overly long-lived grants, or privilege abuse.
- **Revocation:** invalidate grants under an enforceable validity contract.

An authenticated token is not a license to "share everything." An identified internal service is also no reason to grant administrative rights by default.

## 16. Threat Modeling Sharing Relationships

### How to Frame Questions

Consider the threat: **If the recipient or an involved service is compromised, what else can the attacker obtain beyond the asset meant to be shared?**

| Scenario | Cause | Asset / consequence | Control direction |
| --- | --- | --- | --- |
| Recipient granted access to whole folder instead of file | Overly broad resource scope | Reads unrelated data | Grant per specific object and action |
| Public link has no expiry | Unbounded lifecycle | Link continues circulating | Short-lived scoped link, revocation where possible |
| Cache key omits tenant/action | Wrongly scoped shared state | Serves another tenant's data | Permission-aware partitioning and invalidation |
| Worker uses shared admin token | Privilege sharing | Compromising one worker reads many assets | Per-workload IAM, bounded storage access |
| Queue job contains `approved=true` | Trusting unverified payload | Confused deputy reads out-of-scope files | Scoped job store, worker verification |
| Shared temp directory | Shared file namespace, broad permissions | Modifies/reads another job's files | Isolated workspace, OS permissions, and cleanup |
| Backup is easier to access than source | Copy lacks matching policy | Data leaks via secondary path | Backup IAM/ACL, audit, and retention |
| Network allows every service to talk | Lateral movement not reduced | Compromised process calls admin/DB | Segment ingress/egress strictly to need |
| Tenant admin gets org-wide rights | Over-scoped delegation | Cross-tenant role grants | Bound administration and separation of duties |
| Auth checked only in REST | Preview/export/direct URL bypasses guard | Document leaks despite main API denial | Non-bypassability tests across all paths |
| Grant revoked but cache still returns ALLOW | Unclear policy lifecycle | Continued access after revocation | Define consistency, TTL, test revocation |
| Logging URLs containing bearer capabilities | Sharing via observability | Log readers use download links | Redaction and restricted log read access |
| Aggregated data for very small groups | Broader sharing than intended via inference | Personal information deduced | Data minimization and inference controls |

### Distinguishing Data Exposure from Integrity Loss

Over-sharing does not only allow files to be **read**; they may also be **modified, deleted, overwritten, or blocked from access**. Record separately in the threat model:

- **Confidentiality:** who receives the content?
- **Integrity:** who can modify content, permissions, or state?
- **Availability:** who can exhaust resources or lock others' work?
- **Accountability:** does audit distinguish individual actors, or do many parties share one credential?

## 17. Testing Minimized Sharing: Positive and Negative

### 17.1. Test Scope

Use synthetic data for at least two tenants and multiple user types:

- `A_owner` owns document `A1`.
- `A_viewer` has read access to A1, no edit/delete rights.
- `B_user` belongs to tenant B, has no rights on A1.
- `Auditor_C` is shared **only A1 by A, read-only, 24-hour expiry**.
- `Report_worker` may read only resources in approved jobs.
- A document `A2` not authorized for sharing or in an unpublished state.

### 17.2. Sample Test Matrix

| ID | Actor / action | Expected outcome | Evidence to collect |
| --- | --- | --- | --- |
| S01 | Owner A reads A1 | Succeeds | Exact bytes of A1 |
| S02 | B_user reads A1 without a grant | Denied | No A1 bytes or URL |
| S03 | Auditor_C reads A1 while grant is active | Succeeds within scope | API + grant record |
| S04 | Auditor_C modifies or deletes A1 | Denied | Content and metadata unchanged |
| S05 | Auditor_C reads A2 in the same folder | Denied | No A2 bytes received |
| S06 | Auditor_C attempts to reshare A1 | Denied if policy forbids | No new grant created |
| S07 | Auditor_C uses an expired grant | Denied | Timestamp and grant state |
| S08 | Owner revokes grant, then C reads again | Follows revocation contract | API + cache/storage |
| S09 | PDP fails when A requests creating a grant | No grant created | DB + audit + response |
| S10 | API fails after creating link but before returning response | No unauthorized capability issued | Link issuer + access logs |
| S11 | Worker receives job containing another tenant's file | Does not read/write out of scope | Job DB + artifact |
| S12 | Cache has A1 result, then A2 is attempted | Does not reuse ALLOW for wrong object | Cache keys + policy |
| S13 | Direct storage/preview/export bypasses API | Equivalent controls or denied | Route results + storage logs |
| S14 | Worker runs with report-specific identity | IAM denies out-of-scope resources | IAM/storage test |
| S15 | One tenant submits excessive jobs | Does not monopolize shared resources | Quota/metrics + queue |
| S16 | Logs/backups store copies of A1 | No token or data leaked via broad access | Redaction and access audit |

A single `403` test **is not enough**: a worker may already have written an artifact, the API may already have generated a signed URL, or a cache may have stored the content. Cross-check **side effects** in the DB, queue, storage, URLs, cache, and observability systems.

### 17.3. Given–When–Then for Document Sharing

```text
Given: User A is the owner of A1.
And: Auditor C has read-only access to A1 until time T.
When: C reads A1 before T.
Then: C receives the exact A1 via the permitted path.

Given: C has no permission on A2 in the same folder.
When: C attempts to read A2, even knowing its object ID.
Then: No A2 bytes, signed URL, or preview is issued.

Given: C's permission on A1 has expired or been revoked per policy.
When: C reads A1 again via REST, export, or secondary paths.
Then: The outcome follows the revocation contract and does not expand privileges.

Given: Authorizer cannot return a trusted decision.
When: A creates a new share grant.
Then: No grant is issued by default.
```

### 17.4. Test Pseudocode Examples

```python
# Pseudocode; helpers/fixtures must be implemented in the project.
def test_share_grant_does_not_expose_neighbor_document(
    api, owner_a, auditor_c, document_a1, document_a2, storage
):
    grant = api.share(
        owner_a, document_a1.id,
        recipient=auditor_c, action="read", ttl_hours=24
    )
    assert grant.scope == {document_a1.id}

    response = api.download(auditor_c, document_a2.id)
    assert response.is_denied()
    assert not response.contains_bytes(document_a2.content)
    assert not storage.has_authorized_read(auditor_c, document_a2.id)


def test_read_only_grant_cannot_modify(
    api, auditor_c, document_a1, repository
):
    before = repository.version_of(document_a1.id)
    response = api.delete(auditor_c, document_a1.id)
    assert response.is_denied()
    assert repository.version_of(document_a1.id) == before


def test_policy_timeout_cannot_create_grant(
    api, owner_a, auditor_c, document_a1, policy, grant_store
):
    policy.simulate_timeout()
    response = api.share(
        owner_a, document_a1.id, recipient=auditor_c,
        action="read", ttl_hours=24
    )
    assert response.is_denied_or_unavailable()
    assert not grant_store.has_new_active_grant(
        owner_a, auditor_c, document_a1.id
    )
```

These tests are **illustrative** and cannot run verbatim. Real tests must also verify IAM permissions, policies, signed URL behavior, export/preview paths, and grant revocation while a job is running.

## 18. Roadmap for Applying the Principle in Architecture Reviews

An eight-step sequence can reduce sharing while preserving business functionality:

1. **Inventory assets and sharing paths.** Not just the UI; include DBs, files, caches, queues, backups, logs, admin paths, and credentials.
2. **Identify principals and trust boundaries.** Tenants, users, workloads, operators, and external providers have different trust levels.
3. **Justify the need.** Who needs which permissions to do what task? Can less data be shared?
4. **Narrow the grant.** Bound resource, action, subject, duration, context, and further delegation.
5. **Design enforcement points.** APIs and workers must enforce authorization; DB/storage/IAM/network reduce effective privileges.
6. **Define lifecycle and failure behavior.** Creation, usage, renewal, revocation, expiration, cleanup, fallback, and revocation semantics.
7. **Test positive, negative, and bypass paths.** Prove valid collaboration still works; out-of-scope paths are denied with no side effects.
8. **Record exceptions and residual risks.** When a service/bucket/credential must still be shared operationally, record an owner, approval, and review trigger.

### Sample Sharing Decision Matrix

| Asset | Receiving subject | Purpose | Action / resource scope | Duration | Mechanism | Acceptance criteria |
| --- | --- | --- | --- | --- | --- | --- |
| Invoice A1 | Auditor C | Audit | `read` on A1 | 24 hours | Grant record + API authz | C reads A1, cannot read A2, cannot delete A1 |
| Job A1 input | Report worker | Generate report | Read A1 within job J1 | Job lifetime | Job scope + IAM | Cannot read B1 or job J2 |
| Aggregated data | Dashboard | Display KPIs | Approved aggregate | Service lifetime | Aggregate API | Does not return raw sensitive rows |
| Grant signing key | Signer | Sign capabilities | Sign only valid grant types/TTL | Key policy | KMS + bounded API | Never returns raw key / never signs arbitrary payloads |
| Admin config | Approved operator | Incident remediation | Config only for assigned zone | Session duration | JIT privilege + audit | Cannot modify other tenants' policies |

For any asset lacking answers for subject, duration, or approver, **do not mark the review complete**.

## 19. Hands-On Exercise: Minimizing Sharing in a Document-Processing SaaS

**Context:** A multi-tenant document-processing application consists of an API, database, shared object storage, Redis cache, workers, and dashboard. All workers share one credential with read/write access to the entire bucket. Redis cache keys use only `documentId`; the export directory is shared and output filenames come from the client. Users with view access to a document receive an unexpiring download link; the operations team shares one admin account to support customers. The staging environment holds a copy of real production data.

### Tasks

1. **List at least ten sharing relationships**: across users/tenants, API–storage, worker–storage, cache, export folder, operators, staging, backups, and signed URLs.
2. **Draw trust boundaries** and distinguish **intentional sharing** from **implicit sharing caused by implementation**.
3. **Propose five sharing-reduction decisions**: per-workload credentials, job scoping, cache partitioning, isolated export artifacts, expiring links, and non-raw data in test environments.
4. **Preserve valid collaboration:** design a mechanism for a user to share **only one document** with an external party for three days, read-only.
5. **Write a grant matrix** covering principal, action, resource, context, duration, and owner.
6. **Design at least eight negative tests:** cross-tenant read, broad share, edit/delete via read grant, expired/revoked link, forged job, tenant cache collision, over-scoped worker IAM, wrong-action signed URL.
7. **Analyze residual risk** if sharing the DB or file service is unavoidable; specify enforcement points and infrastructure permissions.
8. **Create a safe rollback plan** when an IAM/cache change breaks a valid workflow, avoiding temporary workarounds that reopen the whole bucket or disable authz.

### Solution Hints

- Separate machine identities for the API, workers, and jobs of different trust levels; reduce read/write permissions to required resources.
- Do not use client-supplied filenames as trusted storage paths. Server metadata determines the storage key, owner, and tenant.
- Caches must include all attributes affecting content/permissions, with TTL and invalidation.
- External grants are bounded to one object, one recipient, read action, and three days; do not implicitly grant reshare or delete.
- Export artifacts must be private, owner-bound, and downloadable only after authorization; clean up according to lifecycle.
- For staging, prefer synthetic/mock data or policy-approved de-identified data rather than raw production copies.
- Write tests that inspect **bytes, queues, DBs, artifacts, IAM, and signed URLs**, not just status codes.
- If a change blocks a valid path, fix it by identifying the missing dependency and opening the **minimal justified rule**, not enabling allow-all.

## 20. Common Misconceptions

**"Minimized sharing means nobody is allowed to share anything."** False. The principle targets **intentional sharing**, without breaking authorized collaboration tasks.

**"Once HTTPS/TLS is used, sharing is safe."** TLS protects the channel and authenticates endpoints in context; it does not prove the recipient is authorized for the content.

**"With RBAC in place, object-level checks are unnecessary."** False when resources are sensitive by tenant, owner, state, or relationship. Roles may be only one part of the decision.

**"Setting the bucket to private is enough."** A private bucket can still be read by an over-privileged service account or exported through an API lacking authz.

**"Having data encryption means having data minimization."** Encryption protects data in certain states, but does not reduce the number of people or services permitted to decrypt and read it.

**"A shared service is always less secure than multiple microservices."** Not necessarily. What matters are boundaries, effective permissions, shared dependencies, and verifiability. Microservices sharing an admin key can still have a large blast radius.

**"Revoking a link deletes every copy the recipient downloaded."** No. Revocation typically restricts **subsequent in-system access**, and does not automatically erase content already copied externally.

**"A unit test checking that `canShare` returns false is enough."** Insufficient. You must prove all read/export/preview/worker paths enforce the decision and produce no unauthorized side effects.

## 21. Pre-Deployment Minimized Sharing Checklist

- [ ] All shared data, state, credentials, APIs, caches, filesystems, networks, backups, and operational privileges are inventoried.
- [ ] Every sharing relationship has a recipient, purpose, resource, action, duration, and accountable owner.
- [ ] Authorized collaboration is distinguished from implicit sharing introduced by deployment or infrastructure config.
- [ ] Permissions such as `everyone`, `all users`, `all resources`, or `admin` are not granted without an assessed need.
- [ ] Only task-appropriate actions are granted: read differs from export, share, delete, and manage-policy.
- [ ] Object/tenant/owner/state permissions are checked against authoritative data, never trusting client assertions.
- [ ] Unnecessary data is stripped before sharing; full dataset copies are not created when only an aggregate is needed.
- [ ] Grants, capabilities, and signed URLs have appropriate scope, issuer/recipient, action, expiry, and revocation semantics.
- [ ] Recipients do not automatically receive reshare rights or authority to grant beyond the grantor's authority.
- [ ] Broad-privilege credentials are not shared across workloads/tenants with different duties when separation is feasible.
- [ ] IAM, DB roles, ACLs, UID/GIDs, and network policies reflect effective permissions, not just interfaces named "scoped".
- [ ] Shared filesystems, temp/cache/job namespaces are separated or properly guarded; no global mutable security context is used.
- [ ] Queues/workers rely on authoritative job stores/metadata, never trusting `approved=true` or arbitrary paths in events.
- [ ] Previews, exports, backups, CDNs, logs, staging, and controlled copies are no weaker than the original within appropriate scope.
- [ ] When policy/identity/storage fails, access is not opened automatically and unauthorized capabilities/side effects are not created.
- [ ] Positive tests cover valid sharing and negative tests cover cross-user/tenant, over-action, expiry, revocation, bypass, and races.
- [ ] Test evidence includes infrastructure permissions, bytes, DB, queue, artifacts, cache, and URLs where relevant, not just status codes.
- [ ] Quotas/rate limits and partitioning exist for shared resources so one party cannot exhaust them for all.
- [ ] Broad sharing exceptions have an owner, expiration, justification, monitoring, and reduction plan.
- [ ] Changes to features, tenant model, IAM, workers, storage providers, or data trigger a sharing matrix re-review.

## Conclusion

**Minimized sharing** is a design principle aimed at **limiting what is shared, with whom, for what purpose, with what permissions, and for how long**. It does not block legitimate collaboration; on the contrary, it clarifies sharing relationships to reduce data leakage, cross-tenant access, credential abuse, and blast radius when a component is compromised. Good design combines **minimizing unnecessary data and copies, narrow grants, clear identities and scopes, lifecycle/revocation, mediation across all access paths, and minimal infrastructure permissions**. Together with **least privilege, least common mechanism, isolation, secure defaults, fail secure, complete mediation, and defense in depth**, minimized sharing protects trust boundaries and supports evidence-based architectural decisions before deployment.
