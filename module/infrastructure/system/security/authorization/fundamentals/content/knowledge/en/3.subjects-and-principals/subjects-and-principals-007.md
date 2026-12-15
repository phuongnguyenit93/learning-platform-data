# Delegated Subject: Represented Subjects in Authorization Requests

Suppose Lan logs into a reporting application and clicks **Export PDF**. The application forwards the request to a PDF generation service. This service directly calls the API to read the report, yet the person authorized for the report is **Lan**. If the API only checks that “the PDF service is logged in” and lets the service read all reports, the system could expose data belonging to other users or other tenants.

This is the **delegated subject** problem: a subject is represented when another entity performs an action *on their behalf*. In an authorization model, you need to know **who is actually calling**, **on whose behalf they are acting**, **what they are delegated to do**, **on which resources**, and **under what conditions**.

Naming varies across platforms (delegated subject, represented user, on-behalf-of subject, effective subject). This lesson uses **delegated subject** to refer to the represented identity, and **actor** to refer to the entity directly making the call. This is a convention for explaining the model, not a mandatory claim name or token structure across all systems.

## 1. Distinguishing Principal, Subject, Actor, and Delegated Subject

**Authentication** proves the identity of the entity sending a request. **Authorization** decides whether that entity is permitted to perform an *action* on a *resource* in the current *context*.

| Term | Meaning in the PDF Export Scenario | Question to Answer |
| --- | --- | --- |
| **Principal** | An identity the system can authenticate, such as Lan or the PDF service | Which identity has the system authenticated? |
| **Actor / calling principal** | The PDF service calling the Reports API | Who is directly making this call? |
| **Delegated subject** | Lan, the person represented by the service in the request | On whose behalf is the call made? |
| **Delegator** | Lan or a component authorized to grant representation on Lan's behalf | Who has authority to issue the delegation? |
| **Delegate / grantee** | The PDF service, the party receiving scoped authority to perform a task | Who is granted the capability to act? |
| **Resource** | Report R-17 belonging to tenant A | What object is being accessed? |
| **Action** | `report.read` or `report.export` | What business operation is taking place? |
| **Context** | Tenant, delegation expiration, report status, timestamp, data classification | What conditions determine permission? |

**Subject** in authorization systems can be understood as the identity the policy is evaluating. In ordinary requests, subject and actor may be the same person. When delegation is involved, policy needs **both the represented user's identity and the actor's identity**, and must never merge these two roles into an identity of unclear provenance.

Example:

```text
Represented user (delegated subject) : Lan, user-42, tenant-A
Direct caller (actor)                : pdf-service
Action                               : report.read
Resource                             : report R-17, tenant-A
Delegation bounds                    : only R-17, read, for 5 minutes
Outcome                              : ALLOW or DENY after checking all conditions
```

If Lan calls the API using her own session, the system does not necessarily need separate delegation proof. If the PDF service calls on Lan's behalf, a mechanism is needed so the Reports API recognizes the **valid representation relationship** and its limits.

## 2. Why Is the Delegated Subject Model Needed?

This model commonly arises when a system distributes work across multiple components:

- **Backend for Frontend (BFF)** calling business services on behalf of a logged-in user.
- **Microservice A** calling **microservice B** to complete an operation initiated by a user.
- **Background tasks** generating reports, sending notifications, or processing documents after the user leaves the page.
- **Integrated applications** consented by a user to read or update a scoped set of data.
- **Automated assistants or workflows** executing an allowed set of actions on behalf of an owner account.

These cases share a common risk: the actor may hold a service account with broad technical privileges, while the represented user has permissions only over a small set of resources.

**Never infer:** “actor authenticated successfully” ⇒ “actor may do everything on behalf of subject.” Service authentication proves the call came from the service; it neither proves Lan delegated authority to the service nor proves Lan has permission on R-17.

### The Difference Between User Permissions and Service Permissions

In the example, the Reports API must consider at least three layers:

1. **Lan's underlying permissions:** Does Lan have `report.read` on R-17 according to RBAC/ABAC and object-level permissions?
2. **Delegated scope:** Has Lan or an authorized component permitted `pdf-service` to read *R-17* to generate a PDF, and is the delegation still valid?
3. **Actor's operational permissions:** Is `pdf-service` permitted to use this API or delegation mechanism?

A mental formula:

```text
ALLOW when:
  actor is authenticated and permitted to call the delegated flow
  AND valid delegation proof exists matching actor, action, resource, and tenant
  AND delegated subject currently has permission for action on resource
  AND all required business/policy conditions are satisfied
Otherwise: DENY or do not execute when evaluation data is missing.
```

Never take the **union** of the actor's and user's permissions, because doing so could inadvertently expand either party's privileges. For bounded representation flows, the effective scope must lie within the **intersection of the required permissions and conditions**.

## 3. Representing a Delegated Call

A standard request can be modeled as:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

To avoid losing information about the executing party, context can be extended for delegated calls:

```text
authorize(
  subject = Lan,
  action = "report.read",
  resource = R-17,
  context = {
    tenant: "tenant-A",
    actor: "pdf-service",
    delegation: grant-981,
    requestedAt: "...",
  }
) -> ALLOW | DENY
```

Another approach is designing the policy API to take `actor` and `delegatedSubject` as two separate parameters. What is decisive is **never losing the provenance of both identities** as the request traverses gateways, intermediary services, and workers.

Delegation information may live in a token issued by a trusted party, or in a server-side delegation record accompanied by a reference identifier. Never assume that a client-sent `userId`, `onBehalfOf`, `X-User-Id`, or `tenantId` field is valid proof of delegation.

### Distinguishing from Similar Mechanisms

| Model | Who Executes? | Whose Permissions Are Evaluated? | Points to Note |
| --- | --- | --- | --- |
| **Direct access** | Lan | Lan | Authenticate Lan's session, check permissions on resource |
| **Delegation / on-behalf-of** | Assigned service or app | Lan's permissions **and** delegation bounds, actor conditions | Must preserve the Lan → actor relationship along with permitted scope |
| **Independent service-to-service** | System sync service | Dedicated policy for service identity | Do not assume a user stands behind it |
| **Administrative impersonation** | Support staff acting under another's identity | Under special impersonation policy | Requires clear authorization, tight bounds, and auditing of real identity |
| **Ownership transfer** | New owner | Permissions per new ownership policy | A change in ownership relationship, not necessarily delegation |

Delegation is not synonymous with transferring an entire role, password, or identity. A user can delegate **reading one report** without delegating **deleting reports, inviting members, or changing roles**.

## 4. How Must Delegation Proof Be Constrained?

A secure delegated subject mechanism should answer the following questions:

| Constraint | Example | Risk if Missing |
| --- | --- | --- |
| **Delegated subject** | `user-42` | Unknown on whose behalf the action is performed |
| **Actor / recipient** | Only `pdf-service` | Another service could use the granted authority |
| **Audience** (receiving target) | `reports-api` | Token meant for one API is misused at another API |
| **Actions / scopes** | `report.read`, no `report.share` | Narrow task permission turns into administrative access |
| **Resource** | Only `report:R-17` | Permission on one report is used to read other reports |
| **Tenant** | Only `tenant-A` | Access crosses tenant boundaries |
| **Expiration** | Valid until a specific timestamp | Delegation persists longer than needed |
| **Grant status** | Grant has not been revoked | Authority remains usable after user revokes grant |
| **Forwardability** | Disallow actor from re-granting to a third service | Delegation spreads unchecked across multiple services |

These constraints must be **checked by the server**, based on verified proof. OAuth 2.0 and *on-behalf-of* token exchange patterns are implementation options; some systems use short-lived tokens, while others store grants and issue reference identifiers. Regardless of technology, never let scopes inside a token become absolute permissions that override server-side resource policies.

For instance, a token allowing `report.read` does not prove the user is still a member of tenant A. Membership may be revoked after token issuance. If permissions change while a delegation remains valid, policy must specify how permissions are re-checked or grants revoked.

### Mapping Scopes to Business Actions

A system might use scope `reports:read` at the OAuth layer and action `report.read` at the business layer. The two are related, yet **do not replace each other**:

- Scope states *what kind of operation the channel is allowed to request*.
- Resource authorization confirms *whether the subject may perform the action on that specific report*.

Even if a token carries scope `reports:read`, the Reports API must still return Deny when data belongs to another tenant or the subject lacks permission to view the resource.

## 5. Processing Flow from User to Delegated Service

Example of generating a PDF from report R-17:

```mermaid
sequenceDiagram
    actor U as Lan
    participant W as Application
    participant I as Delegation Issuer
    participant P as PDF Service (actor)
    participant R as Reports API
    U->>W: Request PDF generation for R-17
    W->>I: Request scoped authority for pdf-service
    I-->>W: Delegation proof with scope, resource, tenant, expiration
    W->>P: Dispatch task + appropriate proof
    P->>R: Call report.read for R-17
    R->>R: Authenticate actor and verify delegation proof
    R->>R: Check Lan's current permissions on R-17
    alt All conditions valid
        R-->>P: Only permitted R-17 data
        P-->>W: Completed PDF
        W-->>U: Return result
    else Missing permission or invalid proof
        R-->>P: Deny or return appropriate error
        P-->>W: Task cannot be completed
    end
```

To avoid confusion, this is a **logical flow**: the application may obtain tokens or request grants via other mechanisms; not every operation by Lan requires displaying a new consent screen. Only an authorized component may issue delegation proof.

At the Reports API, the minimum workflow is:

1. Authenticate the calling **actor** identity via a trusted service-to-service mechanism.
2. Verify the delegation proof (signature or server-side lookup, issuer, audience, expiration, status, and required fields).
3. Match the actual actor against the actor specified in the grant; match the request's action, resource, and tenant.
4. Load membership, roles, ownership, and resource attributes from trusted sources, never trusting self-declared client values.
5. Evaluate the delegated subject's current permissions via RBAC, ABAC, object-level, and tenant checks.
6. Only on **ALLOW** read or mutate data; record an audit log with both subject and actor.

If any mandatory step fails to complete, the action must **not execute**. Failure to retrieve policy can lead to a service error response; do not claim the user attempted privilege escalation if the real cause is the system's inability to evaluate.

## 6. TypeScript Permission Decision Example

The following example focuses on authorization logic. Assume the input objects `actor` and `delegation` have already been verified at the security layer, and `membership`, `report`, and grant status were loaded server-side. **Do not rely on TypeScript types instead of runtime token verification or data validation.**

```ts
type Action = "report.read" | "report.export" | "report.share";
type Role = "viewer" | "analyst" | "owner";

type VerifiedActor = {
  serviceId: string;
  allowedToCallDelegatedReportsApi: boolean;
};

type VerifiedDelegation = {
  subjectUserId: string;
  actorServiceId: string;
  tenantId: string;
  audience: string;
  actions: ReadonlySet<Action>;
  reportIds: ReadonlySet<string>;
  expiresAtMs: number;
  grantId: string;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  state: "ready" | "archived";
  classification: "internal" | "restricted";
};

type Decision = { effect: "ALLOW" | "DENY"; reason: string };

const roleGrants: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["report.read"]),
  analyst: new Set(["report.read", "report.export"]),
  owner: new Set(["report.read", "report.export", "report.share"]),
};

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}

function authorizeDelegatedReport(input: {
  actor: VerifiedActor;
  delegation: VerifiedDelegation;
  membership: Membership | null;
  report: Report | null;
  action: Action;
  nowMs: number;
  grantStillActive: boolean;
}): Decision {
  const {
    actor, delegation, membership, report, action,
    nowMs, grantStillActive,
  } = input;

  // The actual actor must be permitted to invoke the delegated path.
  if (!actor.allowedToCallDelegatedReportsApi) {
    return deny("ACTOR_NOT_PERMITTED");
  }
  if (actor.serviceId !== delegation.actorServiceId) {
    return deny("ACTOR_MISMATCH");
  }
  if (delegation.audience !== "reports-api") {
    return deny("WRONG_AUDIENCE");
  }
  if (nowMs >= delegation.expiresAtMs || !grantStillActive) {
    return deny("DELEGATION_EXPIRED_OR_REVOKED");
  }

  // Delegation scope must match both action and target object.
  if (!delegation.actions.has(action)) {
    return deny("ACTION_OUTSIDE_DELEGATION");
  }
  if (!report || !delegation.reportIds.has(report.id)) {
    return deny("RESOURCE_OUTSIDE_DELEGATION");
  }
  if (report.tenantId !== delegation.tenantId) {
    return deny("TENANT_OUTSIDE_DELEGATION");
  }

  // Evaluate current permissions of the represented user in that tenant.
  if (
    !membership ||
    !membership.active ||
    membership.userId !== delegation.subjectUserId ||
    membership.tenantId !== report.tenantId
  ) {
    return deny("SUBJECT_MEMBERSHIP_INVALID");
  }
  if (!roleGrants[membership.role].has(action)) {
    return deny("SUBJECT_LACKS_ACTION");
  }

  // Additional resource policies (ABAC and ownership).
  if (action === "report.export") {
    if (report.state !== "ready") return deny("REPORT_NOT_READY");
    if (report.classification === "restricted") {
      return deny("EXPORT_RESTRICTED");
    }
  }
  if (action === "report.share" && report.ownerId !== membership.userId) {
    return deny("ONLY_OWNER_MAY_SHARE");
  }

  return { effect: "ALLOW", reason: "DELEGATION_AND_POLICY_VALID" };
}
```

This illustrative snippet does not itself verify signatures, public keys, issuer, token revocation status, service account status, or policy validity across a transaction. Those checks belong to authentication, grant management, policy, and enforcement layers. A real application must also restrict unrecognized actions at the API boundary rather than trusting request strings cast into `Action`.

### Analyzing Outcomes

Suppose Lan is an active `analyst` in tenant A; R-17 belongs to A, is `internal`, and is `ready`. The grant for `pdf-service` includes only action `report.read` on R-17 for 5 minutes.

| Request | Result | Cause |
| --- | --- | --- |
| `pdf-service` reads R-17 while grant is valid | **ALLOW** | Right actor, right action, right report, and Lan has permission |
| `pdf-service` exports R-17 with the same grant | **DENY** | `report.export` is outside granted scope, even though Lan's role can export |
| `pdf-service` reads R-18 also in A | **DENY** | Grant covers only R-17 |
| `pdf-service` reads R-99 in B | **DENY** | Exceeds tenant and resource |
| Another service uses `pdf-service`'s grant | **DENY** | Actor mismatch |
| `pdf-service` reads R-17 after grant is revoked | **DENY** | Grant no longer active |
| `pdf-service` reads R-17 after Lan's membership in A is removed | **DENY** | Lan no longer holds underlying permission |

Lan holding `report.export` **does not** expand a `report.read` grant into `report.export`. Conversely, if the grant lists `report.export` but Lan lacks export permission on R-17, the outcome must also be Deny.

## 7. Multi-Hop Delegation and Background Tasks

A request may traverse multiple hops:

```text
Lan -> Web App -> BFF -> Reports Service -> Export Worker
```

If each service merely attaches an `X-User-Id: user-42` header and forwards it, downstream services cannot tell whether the header came from a trusted source or was altered. Furthermore, each service might inadvertently forward a broad token to a component that should not hold it.

Principles to apply:

- **Do not automatically pass all permissions down the service chain.** Each hop must be permitted to call the target service for the right action and scope; tokens or grants must be issued/exchanged for the target audience.
- **Attenuate permissions when forwarding.** If Reports Service needs to read R-17 to build a PDF, Export Worker should not receive permission to edit projects or read all reports.
- **Preserve the actor chain trail.** Audits need to show Lan initiated, BFF forwarded, and Export Worker executed. Never completely replace the actor identity with Lan's identity.
- **Define onward delegation explicitly.** An authorized actor does not automatically gain authority to re-delegate to further actors.

### When a Job Runs Hours Later

Background tasks introduce timing challenges: Lan's membership may be revoked, the report moved to another tenant, or the grant expired while the job sits in a queue.

For sensitive tasks, store **job ID, initiator, intended actor, resource, action, and a grant reference**; at execution time, retrieve appropriate proof and **re-evaluate permissions that must remain active**. Avoid storing long-lived access tokens inside queues, logs, or job payloads readable by many systems.

If a product allows “an already approved task may complete after the user leaves the system,” that must be an **explicitly designed business policy**, with permission bounds, expiration, revocation mechanisms, and logging. Never treat a job as a full-privilege system account capable of crossing tenant boundaries.

For long-running operations, consider re-checking permissions right before reading data or writing outputs. For mutable attributes like owner, tenant, or report state, use transactions or conditional updates to prevent data from changing between initial authorization and write time.

## 8. Common Security Pitfalls

| Design Flaw | Consequence | Mitigation |
| --- | --- | --- |
| Trusting `onBehalfOfUserId` from request JSON | Client specifies any arbitrary user to represent | Derive subject from server-verified proof |
| Authenticating only the service's token | Service can read entire tenants using technical privileges | Check subject, grant, action, resource, and context together |
| Treating scope as the entire decision | Reads resources the subject no longer has access to | Check object permissions, tenant, and current conditions |
| Using tokens without audience restrictions | Token sent to the wrong API is still accepted | Verify audience matches receiving service |
| Not binding grant to actor | Another actor can reuse the delegation | Bind actor, authenticate real actor, and restrict token spread |
| Grant specifies tenant but query omits tenant filter | IDOR/BOLA: reads another tenant's data | Filter queries by tenant and verify actual resource |
| Using client-declared role or tenant | Spoofed membership or permissions | Read memberships from trusted store |
| Reusing a grant after revocation | Permissions stay effective unintentionally | Check status, expiration, and proper revocation mechanisms |
| Unbounded multi-hop delegation | Permissions widen across hops | Require explicit onward delegation, attenuate scope per hop |
| Running jobs under a full-privilege account | Background tasks bypass user policies | Bind tasks to subject, action, resource, and re-check permissions |
| Audit records only user or only service | Impossible to know who actually operated | Record both subject and actor, plus delegation chain when needed |

Be careful to distinguish **delegation** from **impersonation**. A support engineer “logging in as a customer” can erase accountability for the real identity if logs record only the customer's username. Support tooling should clearly capture who the actor is, whom they represent, which actions are permitted, and why access was granted, with appropriate approvals and auditing.

## 9. Auditing and Grant Management

Every delegated subject evaluation should be able to explain its **ALLOW/DENY** decision without logging secret material. An audit record might include:

```json
{
  "actorId": "pdf-service",
  "delegatedSubjectId": "user-42",
  "tenantId": "tenant-A",
  "action": "report.read",
  "resourceType": "report",
  "resourceId": "R-17",
  "delegationGrantId": "grant-981",
  "decision": "ALLOW",
  "reasonCode": "DELEGATION_AND_POLICY_VALID",
  "correlationId": "req-784"
}
```

Beyond these fields, the system can record timestamp, policy version, and intermediate actors as needed for investigations. **Never log bearer tokens, passwords, secret keys, or sensitive data payloads.** Detailed reason codes should serve server-side auditing; client responses need not disclose the existence of unauthorized resources.

Grants also have a lifecycle: issued, used, expired, revoked. The system should define who may issue or revoke grants, which permission changes invalidate grants, how abnormal usage is detected, and what audit data is retained.

### Essential Test Cases

| Test | Change One Factor | Expected |
| --- | --- | --- |
| 1 | Right actor, subject has permission, valid grant matching R-17 | **ALLOW** |
| 2 | Change actor to another service | **DENY** |
| 3 | Change resource to R-18 outside grant | **DENY** |
| 4 | Change resource tenant to B | **DENY** |
| 5 | Change action `report.read` to out-of-scope `report.export` | **DENY** |
| 6 | Revoke subject's membership | **DENY** |
| 7 | Grant expired or revoked | **DENY** |
| 8 | Subject still has role but resource is `restricted` and action is export | **DENY** per policy |
| 9 | Unable to fetch grant status due to system error | **Do not execute**, return appropriate error response |
| 10 | Call API directly with forged `X-User-Id` header | **DENY** without valid proof |
| 11 | Call via BFF, worker, bulk API, or file download path | **Same policy** for same action and resource |

Test **actual server entry points**, not only the `authorizeDelegatedReport` function. Confirm that on Deny, the service sends no data, produces no files containing forbidden data, emits no downstream work events, and writes no partial out-of-scope mutations.

## 10. Scenario Exercise

An enterprise app has tenants A and B. Minh is an `editor` in tenant A, allowed to view and edit document D-10 in A, but **lacks delete permission**. Minh grants `summarizer-service` `document.read` permission on **D-10** to generate a summary for 10 minutes.

Identify the actor, delegated subject, action, resource, and decision for each request:

| Scenario | Decision and Explanation |
| --- | --- |
| `summarizer-service` reads D-10 within validity window | **ALLOW** if Minh still has read permission and other conditions hold |
| `summarizer-service` updates D-10 | **DENY**: Minh has update permission, but grant includes only `document.read` |
| `summarizer-service` reads D-11 also in A | **DENY**: outside the grant's resource scope |
| `summarizer-service` reads D-20 in B | **DENY**: outside grant and wrong tenant |
| `summarizer-service` deletes D-10 | **DENY**: outside grant and Minh also lacks delete permission |
| Another service reuses `summarizer-service`'s grant | **DENY**: actor mismatch |
| Job starts while grant is valid, executes 15 minutes later | **Do not execute** without fresh, valid delegation proof |
| Minh's membership in A is revoked before job reads D-10 | **DENY** per policy requiring Minh's current permission |

**Open question:** If `summarizer-service` must also call `search-service` to read sections of D-10, how should permissions be granted?

Approach: identify the new actor and new audience; allow only the action to read necessary sections of D-10 within tenant A for a short duration; verify onward delegation permission if applicable; preserve Minh as the delegated subject and audit the processing chain. Never forward a broad-permission token or accept a self-declared `userId` via headers.

## Key Takeaways

**Delegated subject** models permissions when one entity performs work **on behalf of** another entity. Authorization decisions must **simultaneously** examine the authenticated actor identity, represented user, delegation proof and scope, action, resource, tenant, and context. Grant `ALLOW` only when all required conditions are valid; if anything is missing or unverifiable, do not execute. Server-side enforcement, least-privilege scoping, grant lifecycle management, and auditing both actor and delegated subject are essential safeguards against privilege escalation across APIs, microservices, and background tasks.
