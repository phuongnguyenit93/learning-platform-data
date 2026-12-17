# Reducing Confusion Between Identity and Permission

> **Chapter:** Clear abstractions  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Objective:** Build clear abstractions for identities, authentication proofs, roles, permissions, scopes, and authorization decisions. This lesson integrates least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundaries, attack surface reduction, and pre-implementation architectural review.

## 1. When a Valid Identity Is Mistaken for Blanket Permission

A multi-tenant document platform exposes `GET /documents/{id}`. The backend verifies the access token's signature and expiration, then fetches the record by `id`. The implementer's reasoning is: "We already know who logged in; therefore they are allowed to read the document." That is an **unjustified leap in logic**.

User `alice` in tenant A can log in legitimately, yet document `doc-B-42` belongs to tenant B. Alice's token proves certain identity attributes; it **does not prove Alice holds `document.read` on document B**. If the endpoint returns data solely because the token is valid, the flaw is out-of-scope object access (Broken Object Level Authorization, commonly called BOLA/IDOR).

An even subtler path: a support agent has role `support`, so the system lets them call `/internal/documents/export` from the internal network. The caller genuinely is an employee, and the service genuinely sits inside the VPC. However, permission to view a ticket does not imply permission to export every customer's documents.

**Core principle:** Knowing **who** the principal is serves only as an input to **what they may do, on which resource, under which conditions**. Identity and permission are related abstractions, yet never interchangeable.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish identity, credential, authentication, principal, role, group, tenant, permission, and authorization decision.
2. Design permission decisions based on `subject–action–resource–context` rather than relying solely on `isAuthenticated` or `isAdmin`.
3. Distinguish end-user identities, workload identities, and delegated actions across multiple services.
4. Choose semantically clear permission representations across APIs, domain logic, workers, databases, and object storage.
5. Spot bugs caused by self-asserted claims/headers, unscoped roles, stale `ALLOW` caches, mis-forwarded privileges, and actions executed before checks.
6. Design fitting PEP/PDP/PIP flows and test that authenticated principals lacking permission **cause zero side effects** on protected assets.

## 2. Concept Glossary: Each Term Answers a Distinct Question

| Concept | Question the concept answers | Example | Must not be equated with |
|---|---|---|---|
| **Identity** | Who does the system recognize the actor as? | `user-17`, `report-worker` | Permission to act |
| **Credential** | What proof does the actor present to authenticate? | Session credential, token, certificate | Unrestricted permission list |
| **Authentication (AuthN)** | Has the proof been verified valid? | Token matches issuer/audience/expiry | Permission to read a specific document |
| **Principal/subject** | Which identity is evaluated in the decision? | User, workload, delegated principal | Resource ownership |
| **Role** | What organizational responsibility/capability group is assigned? | `tenant-editor`, `support-agent` | A decision covering every object |
| **Group/membership** | Which group or tenant does the subject belong to, and when? | Member of tenant A | Permission to read all tenant A documents |
| **Permission** | What action may be performed within what scope? | `document.share` on eligible documents | Role or logged-in status |
| **Action** | Which protected operation is being attempted? | `read`, `export`, `delete`, `refund` | HTTP method or endpoint path alone |
| **Resource** | Which specific asset is affected? | `document-42` with owner, tenant, classification | Client-asserted ID treated as sufficient |
| **Context** | Which conditions influence the decision? | Lock state, approval, expiry, delegation mode | A generic `internal` flag |
| **Authorization (AuthZ)** | Is the action allowed on the resource under current policy? | Contextual `ALLOW` or `DENY` | Authentication |
| **Capability** | Scoped proof of permission the holder can present | Signed URL for one object, scoped token | An infinitely lived unguessable URL |
| **Obligation** | Additional condition that must be fulfilled to apply a decision | Mandatory audit, data masking | Optional note skippable on `ALLOW` |

**An especially critical distinction:** `Authentication succeeded` is an **identity verification outcome**; `Authorization allowed document.read on D` is an **object- and action-scoped permission decision**. Never lump both under one name like `isValidUser`.

### 2.1. Identity Is Not Necessarily Just a Username

One person may have multiple accounts; one account may belong to multiple tenants; an API key may represent an integration; a workload identity represents a process, not a specific end user. Any identity treated as a principal must have an **explicit authentication source and context**.

Display names, email addresses, or a `user_id` field in a request body are not proof of principal. Emails change, usernames get recycled, and tokens must be verified per issuer contract. For durable identification, use stable internal identifiers or issuer-bound identifier pairs rather than display names.

## 3. Mental Model: From Identity to a Permission Decision

The proper flow is not `valid token → grant access`. It has distinct stages:

```mermaid
flowchart LR
    REQ["Request: action + resource"] --> AUTHN["AuthN: verify credential"]
    AUTHN --> SUB["Authenticated principal"]
    SUB --> PEP["PEP at use case / asset"]
    REQ --> PEP
    PEP --> PDP["PDP: evaluate policy"]
    PIP["PIP: trusted owner, tenant, membership, state"] --> PDP
    PAP["Approved policy + version"] --> PDP
    PDP -->|"Scoped VALID ALLOW"| PEP
    PDP -->|"DENY / UNKNOWN / ERROR"| PEP
    PEP -->|"Only when permitted"| DATA["DB / storage / business side effect"]
```

Roles:

- **AuthN** verifies credentials and establishes trusted principal details for the relevant scope.
- **PIP (Policy Information Point)** provides authoritative attributes: owner, tenant, membership, state, approval.
- **PDP (Policy Decision Point)** evaluates policy for subject, action, asset, and context.
- **PEP (Policy Enforcement Point)** actually blocks or permits the action; never ignores `DENY`, `UNKNOWN`, or `ERROR`.
- **PAP (Policy Administration Point)** manages policy changes and versions through an approval workflow.

These roles are **logical**, not separate microservices by mandate. One app can evaluate policies via an embedded library and enforce near the transaction; a larger system may use a centralized PDP. What is mandatory is **never conflating responsibilities** and leaving zero permission bypass paths.

### 3.1. An Easy-to-Test Invariant

```text
For a request acting on a protected asset:
  authenticated(principal) does not imply authorized(principal, action, resource).
  only a scope-bound VALID_ALLOW permits execution.
  DENY, UNKNOWN, ERROR, or missing facts produce zero protected side effects.
```

A PEP that calls the right PDP yet writes to the DB **before** checking the result still violates the invariant. Conversely, a resource can be protected at storage via a valid capability without calling a remote PDP on every byte, provided permission semantics still hold.

## 4. Principal, Actor, and Subject: One Request Can Carry Multiple Identities

In simple systems, the logged-in user is also the requester. In distributed systems, separate:

| Role in the action | Example | Required proof |
|---|---|---|
| **Actor** | Support agent `employee-8` acting in console | Identity of the person actually initiating the action |
| **Effective subject** | Customer represented in support session, if policy permits | Scoped delegation with purpose, expiry, and permissions |
| **Calling workload** | `support-api` calling `document-service` | Workload identity and permission to call endpoint/action |
| **Resource owner** | `tenant-B` or owner `user-B` | Authoritative resource metadata |
| **Approver** | Person approving sensitive document export | Approval workflow and separation-of-duties rules |

These five roles can differ and **must not be collapsed into one `userId` field**. An authenticated service does not replace proof that the user behind it has permission. An operator permitted to deploy is not automatically an owner of customer data.

### 4.1. Explicit Delegation Contracts

```text
Delegation:
  actor: verified initiating employee/service
  on_behalf_of: represented subject, if any
  authority_source: authoritative delegation issuer
  allowed_actions: scoped set of actions
  resource_scope: permitted ticket/document/tenant
  purpose: approved business reason/flow
  validity: expiry, version, revocation conditions
  audit: record originating actor, represented subject, and outcome
```

If no delegation exists, never invent `on_behalf_of=admin` from the payload. If an automation holds **independent system permissions** rather than acting on behalf of a user, define that exact workload permission and separate it from user permissions.

### 4.2. Never Let Privileges Widen Across Hops

A user holding `document.read` on D calls service A; A calls service B. A must not turn that request into `document.export_all` by exercising B's credentials. This is the *confused deputy* risk: a high-privilege service performs actions on behalf of an unauthorized initiator.

Every hop needs to know which principal is calling, what delegation exists, which action is permitted, and which asset is touched. **Identity validity does not transitively grant blanket authority.**

## 5. Credentials, Tokens, and Claims: What Proof Is Actually Presented?

A token may include `sub`, `iss`, `aud`, `exp`, `scope`, groups, or roles. However, claims carry **protocol- and issuer-specific semantics** and must not turn into new permissions merely because strings look familiar.

### 5.1. Credentials Are Not Arbitrarily Interchangeable

| Proof | Typical use | What must be verified | Common mistake |
|---|---|---|---|
| **Session** | Binds requests to an active login session | Identity, session lifecycle, anti-hijacking, policy | Logged in = can edit all documents |
| **OIDC ID token** | Provides authentication info to the matching client audience | Issuer, client audience, signature/validity per spec | Using an ID token as an access token for another API |
| **Access token** | Proves scoped authorization to a resource server per protocol | Issuer/audience/scope/time and bindings | Valid signature with wrong audience still accepted |
| **API key** | Identifies or grants capabilities per integration policy | Key owner, scope, storage, rotation, revocation | Key exists = superuser |
| **Workload certificate/mTLS** | Authenticates peer/channel in service-to-service calls | Peer identity and matching trust chain/config | mTLS = caller can read any tenant |
| **Signed URL/capability** | Grants a narrow action on an object within bounds | Signature, object, action, conditions, expiry | Unguessable URL assumed indefinitely safe |

A valid OAuth token can grant access to a specific API, yet **the resource server must still enforce policies matching the token's scope and resource**. `scope=reports.read` describes a class of operation in system semantics; it does not necessarily grant reading *every* report of *every* tenant.

### 5.2. Never Grant Access from a Contextless Claim Alone

```json
{
  "sub": "user-17",
  "role": "editor",
  "tenant": "tenant-A",
  "scope": "documents.read"
}
```

Even when these claims arrive in a token verified for issuer, audience, and expiration, reading `doc-A-7` can still depend on owner, ACLs, lock state, classification, shares, and tenant policies. Accessing `doc-B-9` also checks whether the subject has an authorized relationship to B.

**The distinction:** Claims can serve as **trusted input attributes within a scope**, yet do not prove every resource- and time-dependent condition. For long-lived claims, account for revocation and membership freshness.

### 5.3. Knowing an Identifier Never Creates Permission

Paths like `/users/42`, `/documents/123`, object keys, or emails are **resource identifiers**, not authorization secrets by default. If user A swaps an ID for B's and reads data, the root cause is **missing authorization**, not a guessable ID.

Random UUIDs reduce enumeration, yet never replace permission checks. Capability designs based on unguessable tokens still need scoping, controlled issuance, lifetimes, leak protection, and revocation under their own security model.

## 6. Roles, Permissions, and Scope: Not a 1-to-1 Relationship

**Role-Based Access Control (RBAC)** maps roles to permissions. However, roles **must be scoped**, and decisions also depend on assets and conditions. Being `editor` in tenant A does not make someone `editor` system-wide; being a cluster operations `admin` does not make someone a customer-data `admin`.

### 6.1. Examples of Scoped Roles

| Principal | Role / relationship | Scope | May be permitted | Not automatically permitted |
|---|---|---|---|---|
| Alice | `tenant-editor` | Tenant A | Edit A's documents when policy allows | Edit tenant B documents |
| Bob | `document-viewer` | Document D | Read D | Delete/share D or read other documents |
| Carol | `support-agent` | Ticket T, bounded window | View selected fields needed for T | Export all customer data |
| Deploy bot | `deploy-service` | Service S | Deploy approved artifacts to S | Read customer secrets or edit account-wide IAM |
| Report worker | `report-generate` | Job J / cell C | Generate assigned report | Export outside job or edit bucket policies |
| Tenant owner | `tenant-admin` | Tenant A | Manage certain tenant members/settings | Bypass every user's private-data policy in A |

**Roles should not become a global `isAdmin` boolean.** When admin rights are needed, state **admin of which domain and for which actions**. Sensitive rights like editing policies, viewing data, granting roles, and deleting audits usually need clear separation.

### 6.2. RBAC, ABAC, ReBAC, ACL, and Capabilities Solve Different Problems

| Model | Core question | Best suited for | Watch-outs |
|---|---|---|---|
| **RBAC** | Which role may perform which action type? | Group/functional permissions | Role explosion; wrong scope; stale memberships |
| **ABAC** | Do subject, action, resource, context attributes satisfy rules? | Classification, tenant, expiry, state | Provenance, freshness, rule-combination semantics |
| **ReBAC** | Does a permission graph edge link subject and resource? | Owners, sharing, project membership | Relationship graph lifecycle and authorized updates |
| **ACL** | Whom does this specific resource grant access to? | Files, folders, objects | Large-scale updates, revocation, evaluation |
| **Capability** | Which specific permission does the token holder carry? | File download URLs, single-action bounded grants | Bearer leaks, scope, TTL, revocation policy |

Models can be **combined**. For example, `tenant-editor` is a role, `owner` comes from ReBAC, `shareLocked=false` is an attribute, and result downloads turn into short-lived capabilities. What matters is having **one explainable, testable permission semantics** instead of each layer interpreting rules differently.

### 6.3. Model Permissions Using Meaningful Actions

```text
document.read
document.update
document.share
document.export
document.delete
document.manage_permissions
tenant.manage_members
platform.manage_policy
```

Do not assume `read` grants `export` or `update` grants `manage_permissions`. A `GET` might perform a sensitive export; a `POST` might create non-sensitive data. **HTTP methods alone do not define actions.**

## 7. Tenant and Ownership: Two Concepts Easily Confused with Identity

One person may belong to multiple tenants; a document's owner differs from its tenant; a cross-tenant service task needs explicit authority; a tenant admin might still be barred from restricted records. Therefore distinguish:

- `subject.tenant_id`: which scope the subject belongs to, and from which verified source?
- `resource.tenant_id`: resource attribute supplied by an authoritative data source.
- `resource.owner_id`: active ownership relationship, not identical to `subject.id`.
- `requested_tenant_id`: **client-requested input**, never used alone to grant access.
- `authorized_scope`: set of assets/actions policy allows the subject to use.

### 7.1. Multi-Tenant SaaS Invariants

```text
T1. A user with a valid tenant A token cannot read tenant B documents.
T2. A user permitted to manage one document cannot manage the entire tenant.
T3. Changing path/query/body tenant_id never alters verified scope.
T4. A worker with system privileges must prove its exact task and scope.
T5. Copies, exports, caches, backups, and signed URLs never drop source policies.
```

### 7.2. A Classic IDOR/BOLA Bug

```text
GET /documents/doc-B-42
Authorization: Bearer <valid token for user A>

Insecure:
  requireAuthenticated()
  return documentRepository.findById("doc-B-42")

Expected:
  principal = authenticate()
  document = trustedRepository.load("doc-B-42")
  requireAuthorized(principal, "document.read", document, context)
  return scopedContent(document)
```

This illustrates only **where the permission decision sits**. Real implementations must handle missing/unauthorized disclosure rules, transactions, and caches. Checking `principal.tenant == document.tenant` is **one condition** when policy requires it, yet may be insufficient if ACLs, classifications, locks, or valid cross-tenant sharing exceptions apply.

## 8. Clear Abstractions in Code: Clarify Which Data Is Verified

A major problem is reusing plain `string` for client-sent user IDs, token-derived user IDs, DB owner IDs, and route tenant IDs. Developers then easily pass unverified inputs into authorization functions as though verified.

### 8.1. An Ambiguous API

```typescript
// Anti-pattern illustration.
async function canAccess(userId: string, objectId: string): Promise<boolean> {
  return Boolean(userId && objectId);
}

// Expresses no action, tenant, identity source, policy, or error handling.
if (await canAccess(req.body.userId, req.params.id)) {
  return download(req.params.id);
}
```

The flaw is not only inside the simplistic dummy function: the **interface** `canAccess(userId, objectId)` itself lacks semantics. It hides where identity came from, which action is evaluated, which resource attributes apply, and how dependency errors are handled.

### 8.2. A Clearer Contract

```typescript
// TypeScript interface design illustration, not a complete library.
type VerifiedPrincipal = Readonly<{
  subjectId: string;
  issuer: string;
  audience: string;
  principalType: "user" | "workload";
}>;

type ProtectedAction =
  | "document.read"
  | "document.share"
  | "document.export"
  | "document.delete";

type TrustedDocument = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  classification: string;
  version: number;
}>;

type AuthzRequest = Readonly<{
  principal: VerifiedPrincipal;
  action: ProtectedAction;
  resource: TrustedDocument;
  context: Readonly<{ purpose: string; delegatedActorId?: string }>;
}>;

type Decision =
  | { outcome: "ALLOW"; policyVersion: string; validUntil?: string }
  | { outcome: "DENY"; policyVersion: string }
  | { outcome: "UNKNOWN" | "ERROR"; reasonCode: string };

interface Authorizer {
  evaluate(request: AuthzRequest): Promise<Decision>;
}
```

Type names `VerifiedPrincipal` and `TrustedDocument` **do not manufacture security proof**. Only adapters that verify credentials, issuer/audience, and read metadata from authoritative sources may construct those values; runtime validation and constructor access must be protected per language/framework. In many languages callers can still cast or construct fake objects, so **real trust boundaries and runtime verification logic** remain essential.

### 8.3. Express Failures Without Booleans

A policy service timeout is **neither a policy `DENY`** nor an `ALLOW`. Contracts should distinguish:

- `ALLOW`: conditions satisfied within the evaluated scope.
- `DENY`: policy evaluated and forbade access.
- `UNKNOWN`: missing facts or unable to decide.
- `ERROR`: technical or dependency failure during evaluation.

The PEP executes only on **`VALID_ALLOW` matching subject/action/resource/context and lifetime**. Separating internal states supports accurate operations without creating fail-open paths.

## 9. Where Should Enforcement Sit So It Cannot Be Bypassed?

Separating abstractions does not mean putting all checks in a gateway and skipping them in the backend. Any component capable of triggering side effects or returning sensitive data needs fitting permission controls at the execution point or evaluated capability-issuance boundary.

| Entry point | Possible identities | Policy to check | Enforcement mechanism |
|---|---|---|---|
| Browser → API | User principal from session/access token | Object-level `document.read/share` | Application PEP + scoped queries/roles |
| Service → internal API | Workload principal and delegation if any | Which action workload may call; which object user holds | mTLS/token + service-level authorization |
| Queue → worker | Producer/workload and job reference | Job still valid, action/scope for resource | Worker PEP, task-scoped DB/storage roles |
| User → result CDN/storage | User session or issued capability | Permitted to download exact object, unexpired | Download PEP or storage capability verification |
| Support → admin API | Agent and support session | Purpose, ticket, action, and asset | Scope/session PEP and auditing |
| Runtime → IAM/KMS | Workload identity | Only required system privileges | IAM/key policies; no implicit admin |
| Backup/analytics | Job identity | Processing purpose and copied data scope | Backup roles, retention, and access controls |

**Complete mediation** reminds us every protected access must pass a valid enforcement decision. **Non-bypassability** reminds us no alternate path may achieve the same effect without permission. Returning `403` after already enqueueing a job still violates both.

### 9.1. Application Authorization and Infrastructure Controls Complement Each Other

API-level AuthZ evaluates owners and business state. DB roles/RLS or query predicates limit blast radius if a handler omits a tenant filter. Private storage and scoped IAM block unauthorized direct downloads. These layers do not have to duplicate every policy verbatim, yet must **protect the same invariants from independent angles**.

Never treat `DB connection exists`, `mTLS valid`, or `internal network` as proof of business permission.

## 10. Case Study: Document SaaS with Three Principal Types

A shared document platform serves tenants A and B, with:

- **Alice:** tenant A user, permitted to read `A1`, not permitted to view `B1`.
- **Bob:** tenant A user with `document.share` on `A1`, though sharing on the document can be locked.
- **Support agent:** employee allowed minimal data access per ticket, never bulk downloads.
- **Export worker:** process generating reports with job-scoped system permissions, without full DB admin.
- **Platform operator:** allowed to deploy/recover services within scope, without automatic rights to read customer content.

### 10.1. Flow Diagram

```mermaid
flowchart TD
    USER["User / support actor"] --> GW["Gateway: AuthN and routing"]
    GW --> DOC["Document API: action/resource PEP"]
    DOC --> P["PDP + trusted PIP"]
    P --> DOC
    DOC --> DB[("Metadata + scoped DB")]
    DOC --> Q["Export queue: job reference"]
    Q --> W["Export Worker: workload PEP"]
    W --> DB
    W --> ST["Private result storage"]
    USER --> DL["Download PEP / bounded capability"]
    DL --> ST
    ADMIN["Platform operator / CI-CD"] --> CTRL["Restricted control plane"]
    CTRL -. "Does not replace data read permission" .-> DB
```

**Two independent boundary groups:** user/support/worker are distinct principals; control-plane configuration rights **do not equate** to data-content read rights. An internal path from worker to DB must never export `B1` via arbitrary parameters.

### 10.2. Illustrative Policy Table

| Principal and action | Asset / context | Expected decision | Reason |
|---|---|---|---|
| Alice `document.read` | A1, valid active grant | `ALLOW` | Matching subject, action, resource, and policy |
| Alice `document.read` | B1, no cross-tenant grant | `DENY` | Valid identity but lacks permission on B1 |
| Alice `document.share` | A1, holds read only | `DENY` | `read` does not imply `share` |
| Bob `document.share` | A1, `shareLocked=true` | `DENY` | Functional role exists, yet resource condition forbids |
| Support `document.read` | A1 outside ticket/session | `DENY` | Employee identity creates no blanket scope |
| Worker `report.execute` | Verified, explicitly authorized job J | `ALLOW` within J's scope | Specific system task; never exercises Alice's rights arbitrarily |
| Worker `tenant.manage_policy` | Tenant B | `DENY` | Lacks control-plane permissions |
| Operator `document.read` | B1 without content permission | `DENY` | Infrastructure ops differs from data access |

### 10.3. Permission Decisions Must Travel All the Way to the Protected Effect

Suppose Alice asks the API to create an export job for `reportId=B1`. Even after authenticating Alice, the API **must check `report.export` on B1 before creating the job**. When the worker runs, it verifies job provenance, scope, and execution conditions. Output files remain private, and **download permission** is a separate action enforced by an appropriate PEP/capability.

A single "Alice is logged in" decision cannot substitute for three independent policies: `export.create`, `export.execute`, and `result.download`.

## 11. Mistakes When Using Roles and Boolean Flags as "Blanket Permissions"

Names like these make interfaces hard to reason about:

```text
isValidUser()
isEmployee()
isAdmin()
isTrustedClient()
hasAccess()
isInternal()
isAuthorized()
```

Without action/resource/scope, these are **ambiguous labels**, not sufficient preconditions for protected operations. Someone can be an admin **of tenant A** and logged in from the corporate network yet still lack `payment.refund` on tenant B.

| Anti-pattern | Semantic flaw | Clearer expression |
|---|---|---|
| `if isAuthenticated: return document` | AuthN used as AuthZ | `authorize(document.read, D, context)` |
| `if role == "admin": allow` | Role domain/action undefined | `tenant.manage_members` on tenant A |
| `if isEmployee: exportAll` | Internal job treated as superuser | Support scoped by ticket/action/time |
| `if isInternal: skipAuth` | Network location treated as permission | Workload identity + action/resource policy |
| `if accessToken: allow` | Presence of token treated as verified | Verify issuer, audience, validity, and permissions |
| `if job.authorized: execute` | Message boolean treated as policy | Verify job, scope, state, authority at execution |
| `if user.tenantId == path.tenantId` | Path tenant can be self-asserted | Compare against authoritative resource & membership |
| `if canRead(D): delete(D)` | Non-equivalent actions | Dedicated `document.delete` permission |
| `if featureEnabled: letUserExport` | Feature flag used as permission | Entitlement/availability vs. AuthZ are separate decisions |
| `if userOwnsFolder: readAllChildren` | Undefined permission inheritance | Check per-resource policy or approved inheritance rules |

**A good abstraction makes dangerous choices hard to trigger by misreading a method name.** However, good naming never replaces runtime enforcement, testing, and effective DB/storage privileges.

## 12. Feature Entitlement, Business State, and Permission Are Distinct

Products often have:

- `planAllowsExport`: subscription tier includes export.
- `featureFlagExportEnabled`: feature turned on for environment/beta cohort.
- `resourceIsReady`: report finished generating and is ready to download.
- `userCanExportReport`: user is permitted to export **that specific report**.

These are **conditions that may all be required together**, yet never substitute for one another.

```text
ALLOW export only when:
  principal is verified
  AND principal is authorized for report.export on this report
  AND entitlement allows this functionality
  AND report state permits export
  AND required approval/context conditions are satisfied
```

A feature flag built for rollout may be toggled freely by an ops group; using it as the sole permission check turns **product configuration access** into **customer data access**. Protect entitlements, policies, and the control plane separately.

**Clear abstractions** ensure changing a billing tier never accidentally widens data access, and changing a role never bypasses business state guards.

## 13. Trust Boundaries: Distinguishing Data Sources from Authoritative Sources

A layer may receive identities and attributes from several sources. Before deciding `ALLOW`, ask: **what is this source actually authoritative to assert?**

| Attribute / assertion | Suitable authoritative source | Never accept unverified from |
|---|---|---|
| User principal | Session/token verified per issuer contract | `req.body.userId`, arbitrary `X-User-Id` headers |
| Workload principal | Verified service certificate or access token with exact audience | Caller simply having a VPC IP |
| Tenant membership | Controlled membership store | Client-selected `/tenants/{tenantId}` path or query |
| Resource owner | Authoritative document metadata | `ownerId` inside requester's payload |
| User role | IdP/directory or domain-scoped role store | `isAdmin=true` field in a message |
| Approval | Approval workflow tracking actor, action, resource, expiry | `approved=true` sent by requester |
| Classification | Controlled labeling/classification system | `public` flag set by uploader seeking publication |
| Policy version | Approved, distributed policy artifact | Client requesting "use older policy version" |
| Task output | Verified workload/queue linked to job and object | Arbitrary internal file or log record |

### 13.1. Special Caution with Proxy Headers

Gateways may forward `X-User-Id`, `X-Tenant-Id`, or other assertions to backends. Trust these only under an **explicit trust contract covering channel, origin, stripping/overwriting client headers, and direct-origin blocking**. If a backend accepts internal calls while still trusting caller-settable headers, gateway identity guarantees can be bypassed.

A verified assertion that "the user is Alice" still **does not** answer whether Alice holds `document.delete` on D. Resource-level authorization is still needed wherever the action can be blocked.

### 13.2. Confusion from Words Like `internal`, `system`, `trusted`

An `internal-sync` service may be allowed to sync **one resource subset**. It should not receive database-wide privileges merely because its name contains `internal`. Nor does `systemUser=true` in a DB row suffice if created by an import tool or editable arbitrarily.

**Review rule:** Whenever a name implies "trusted", force it to answer three questions: *trusted for which attribute, verified by whom, and used in which decision?*

## 14. Identities Across Services and the Confused Deputy Risk

In multi-hop requests, several identities may coexist:

- **End-user principal:** person initiating the action.
- **Caller workload principal:** service connecting on the current hop.
- **Effective/delegated subject:** principal on whose behalf the action runs.
- **Resource owner/tenant:** domain owning the targeted data/object.

A sound model never lets a service turn `user A` into `platform-admin` merely because it uses a stronger technical token on a downstream hop.

```mermaid
sequenceDiagram
    participant U as User A
    participant G as Gateway
    participant A as Document API
    participant B as Export Service
    participant P as Policy / trusted attributes
    participant D as Data store
    U->>G: Access token, request export D
    G->>G: Verify issuer/audience/expiry
    G->>A: Source-bound user principal
    A->>P: Check document.export on D
    P-->>A: Scoped decision
    alt User permitted to export D
        A->>B: Scoped job reference, workload identity
        B->>P: Verify job and execution permission
        P-->>B: ALLOW exact job and resource
        B->>D: Read/write within B's credential scope
    else No VALID ALLOW
        A-->>U: Do not execute export
    end
```

### 14.1. Which Questions Do mTLS and Service Identities Answer?

mTLS authenticates peer workloads and protects transport per trust configuration. It does not prove `service-A` may execute `refund.create` on every order. Target services must still check **workload permissions**, and when acting for a user, **user permissions/delegation** within the matching scope.

With OAuth or other delegation schemes, consider token exchange or narrow-scope/audience tokens if supported. Avoid forwarding ID tokens to APIs outside their audience or spraying broad user access tokens across unnecessary queues, logs, and services.

### 14.2. Downstream Call Contract Example

```text
Request to Export Service:
  caller_workload: report-api, verified via channel/token
  job_reference: job-72, with provenance and integrity
  operation: report.export
  resource: report-D, tenant A, matching version
  end_user_or_system_authority: matching granted source
  validity: expiry and revocation conditions

Export Service must:
  1. Authenticate workload and permission to call operation.
  2. Verify job/resource/tenant/action from authoritative source.
  3. Enforce active execution policy/capability.
  4. Use task-scoped DB/storage credentials.
  5. Deny when proof is missing; never trust a payload boolean.
```

**Least privilege** at the data tier is crucial: if Export Service uses a DB superuser reading every tenant, a single permission-check bug still creates massive blast radius. Constraining workload privileges limits fallout when a policy layer fails.

## 15. Async Jobs: Permission to Create a Task Differs from Permission to Execute It

A user creates an export job at 09:00, yet a worker executes it at 10:00. Meanwhile, the user may have lost permissions, the document's classification may have changed, or a delegation may have expired. **User identity and `authorized:true` at enqueue time do not automatically prove permission at execution time.**

| Stage | Actor and permission to check | Impact to control |
|---|---|---|
| **Create job** | User or workload allowed to request action on resource | Never enqueue out-of-scope jobs |
| **Dispatch/consume** | Producer/consumer identity and queue/topic permissions | Reject forged jobs, tenant tampering, out-of-policy replays |
| **Execute** | Valid worker task; pre-granted or live permissions per policy | Never read out-of-scope data or trigger wrong side effects |
| **Publish result** | Service permitted to write output objects with clear sharing policy | Never public by default or written to wrong bucket |
| **Download result** | Downloader with active permission or valid capability per design | Block cross-tenant downloads and expired links |
| **Cancel/retry** | Matching cancel/retry permissions and task state | Never duplicate exports or exceed approval bounds |

### 15.1. When Do You Not Need to Recheck User Permissions at Every Step?

A domain may **grant authority to a long-running task** for a bounded duration: the job completes even if the user logs out, strictly on the granted object/action, with explicit revocation and output rules. That delegation model is valid when **explicitly defined by policy**. When business rules require live permissions at execution, the worker must re-evaluate. Never choose a model merely to skip checks.

### 15.2. Idempotency Is Not Authorization

`idempotencyKey` prevents duplicate processing of the same task, yet does not prove the actor is allowed to create it. Conversely, an authorized job still needs replay protection, expiry checks, and side-effect reconciliation on timeouts. The two layers solve different problems:

- **Authorization:** May this action happen at all?
- **Idempotency/state management:** How many times and when may a valid request execute?

**Separating these two abstractions** is especially vital for refunds, data deletion, notifications, and privilege grants.

## 16. Decision Caching: `ALLOW` Is Not a Permanent Attribute of Identity

A common mistake is caching:

```text
authzCache["user-17"] = true
```

Then every endpoint treats `true` as blanket permission. Permissions are not static user tags; they depend on action, resource, tenant, policy, and time-varying attributes.

### 16.1. Scoped Decision Cache Model

```text
DecisionScope:
  verified_subject
  delegated_actor_if_any
  action
  resource_identity
  relevant_resource_state / version
  verified_tenant / relationship
  policy_version
  relevant_membership_version / revocation state
  expiry_or_invalidation_conditions
```

This models **the factors that must be protected**, without forcing every system to concatenate all fields into string keys. Invalidation mechanisms or bounded TTLs can be used. Define **maximum acceptable revocation lag** per permission class instead of accepting stale `ALLOW` forever.

| Cache risk | Symptom | Mitigation |
|---|---|---|
| Missing action | `ALLOW read` reused for `delete` | Bind action or separate cache structures clearly |
| Missing resource | Permission on D1 applied to D2 | Bind exact resource and permission relationship |
| Missing tenant/context | A's cache serves B | Verify tenant and context per policy |
| Revoked permission | User leaves group yet cache stays `ALLOW` | TTL, invalidation, versioning, or committed revocation |
| Policy rollout | PDP/PEP version skew, mismatched rules | Versioning, compatibility, fail secure on mismatch |
| Cache poisoning | Low-trust workload writes `ALLOW` entries | ACLs, authoritative decision writers, restricted cache access |
| PDP timeout | Reusing any cached `ALLOW` infinitely | Use only decisions still valid per policy; otherwise refuse |

### 16.2. Signed URLs Are Capabilities, Not "Verified Identities"

An API can evaluate `document.download` and issue a signed URL for direct download from storage. That works if the URL is bound to the exact action/object, time-limited, checked at point of use, and satisfies revocation policies. Storage does not need user identity on every byte when the capability is designed properly.

However, URLs are typically **bearer capabilities**: whoever holds the URL can use it within its granted bounds. Never write them to public logs, send them over insecure channels, or set lifetimes exceeding revocation commitments. An unguessable URL lacking controlled issuance **is not an authorization solution**.

## 17. TOCTOU: Permitted at Check Time Does Not Guarantee Permitted at Use Time

**Time-of-check/time-of-use (TOCTOU)** is the window between evaluating conditions and actually accessing assets. This gap opens easily when authorization runs in one layer and mutation in another.

Example:

1. API verifies Bob is owner and permitted `document.share` on D in `UNLOCKED` state.
2. Another task flips D to `LOCKED` or revokes a required grant.
3. API writes the share record using the stale decision without rechecking execution preconditions.

This fails even though Bob's identity was authentic and the PDP originally returned `ALLOW`.

### 17.1. Closing the Gap at Write Time

```sql
-- Illustrative conditions on data at write time.
-- :verified_tenant_id must come from trusted context.
UPDATE documents
SET sharing_state = :next_state,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND sharing_state = :expected_state
  AND version = :expected_version;
```

After executing, inspect the **affected row count**. Never report success if preconditions no longer hold. This SQL addresses only object/state conditions, **not subject and sharing-permission policies**; if memberships can change independently, apply suitable consistency or recheck mechanisms.

### 17.2. RLS and Connection Pools Are Supplemental Controls, Not Complete AuthZ Proof

A database with Row-Level Security can constrain queries by tenant or permission relations when properly configured. Still, evaluate owner/superuser/`BYPASSRLS` roles, how tenant context is set, view/function privileges, connection pools retaining session variables, and data replicas.

If every request uses one DB account able to read everything and the app can freely set tenant context, RLS alone may **fail to bound damage from a compromised app process**. Review threat models and effective privileges rather than merely checking whether an RLS policy exists.

## 18. Fail Secure: Separate "Unknown Caller" from "Unauthorized"

Missing credentials mean identity is unverified. A valid token with incomplete PDP metadata means permission is indeterminate. A revoked role means policy denies. All three **forbid running the protected action**, yet require distinct investigation, logs, and API responses.

| Situation | Common mistake | Appropriate behavior |
|---|---|---|
| Token fails verification | Using request-supplied `userId` | Establish no principal; deny action |
| Valid signature, wrong audience | Treating any valid token as permission | Reject token as proof for this API |
| Valid principal, no grant | Relying on `isAuthenticated` to allow | Decision `DENY`; do not execute |
| Resource metadata missing | Inferring tenant/owner from body or defaulting public | Grant no access; return safe error |
| PDP `UNKNOWN` | Treating "no DENY seen" as `ALLOW` | Do not execute; handle missing facts per policy |
| PDP `ERROR`/timeout | Allowing requests from internal network | Mint no new `ALLOW`; wait or use valid cache only |
| Workload lacks scope | Allowing because service runs inside VPC | Deny unpermitted action/resource |
| Expired job | Using stale `authorized:true` | Never execute outside granted bounds |
| Revoked permission | Reading perpetual `ALLOW` cache | Enforce TTL/invalidation and revocation SLA |
| Mandatory audit fails | Issuing grant first then skipping audit | Use durable/outbox/transactional audit per rules or abort |
| Gateway fails | Opening unauthenticated internal backend route | Provide equivalently controlled fallback, never bypass |
| Break-glass | Staff freely using unrestricted admin credentials | Scoped, time-bounded, strongly authenticated, alerted, audited |

### 18.1. HTTP Status Codes Differ from Security Decisions

Applications may return `401` when unauthenticated, `403` when denied, or `5xx` when dependencies fail, per protocol and anti-enumeration policies. Crucially, error presentation must never **grant permissions**, nor reveal the existence of restricted resources callers are unauthorized to know.

### 18.2. Correct Response Status Alone Is Insufficient

If an API enqueues a job, creates an object, deducts money, or issues a grant **before** checking permissions and then returns `403`, an unauthorized action already occurred. Inspect DB, queues, storage, IAM, and external systems—not just HTTP status codes and `"authorization denied"` logs.

## 19. Architecture Review: Which Questions Catch Identity/Permission Confusion?

To review an architecture, start from **protected actions**, not "do we have an AuthN/AuthZ library?":

1. **Pick actions and assets:** `document.read`, `document.share`, `report.export`, `refund.create`, `iam.grantRole`.
2. **List principals:** users, services, workers, operators, support staff, partners, system tasks.
3. **Trace identity sources:** who issues sessions/tokens/certs, and are issuer/audience/expiry and channels verified?
4. **List roles, groups, tenants, and ownership:** which attributes change, and which sources are authoritative?
5. **Write explicit policies:** subject/action/resource/context, `ALLOW` criteria, defaults, and obligations.
6. **Audit enforcement points:** routes, APIs, workers, DB, storage, CDN, backups, consoles, support tools.
7. **Hunt ambiguous abstractions:** `isInternal`, `isAdmin`, `isValidUser`, `canAccess`, `authorized:true`.
8. **Simulate under-privileged callers:** valid token targeting another tenant's resource; valid service calling an out-of-task action.
9. **Check timing and failures:** revocation, caching, pending jobs, policy versions, TOCTOU, timeouts.
10. **Verify and record ADR:** evidence from final state, policy owners, and residual risks.

### 19.1. Abstraction Review Matrix

| Entry point | Proven identity | Permission to decide | Trusted resource/attributes | Enforcement & evidence |
|---|---|---|---|---|
| Browser → Document API | Verified user principal | `document.read/share` | Owner, tenant, classification, state | API PEP; user A cannot read B |
| Internal service → Document API | Workload + delegation if any | Which action service may call; which object subject holds | Authoritative metadata & delegation scope | mTLS service with wrong action still blocked |
| Support tool | Agent and support session | Minimal data access per ticket/purpose | Ticket, scope, expiry | No access outside session; actor audited |
| Export queue → worker | Producer/consumer identity and job | `report.execute` per job | Job state, resource, policy/authority | Forged/replayed jobs produce no reports |
| Download URL → storage | Capability or session | `result.download` | Object/scope/expiry | Cannot download wrong object or past expiry |
| Runtime → KMS/IAM | Workload principal | Task-scoped key usage, no policy edits | Role/key policies | Runtime credentials cannot escalate |
| Backup → analytics | Job principal | Purpose-scoped data export | Dataset classification/tenant | No unauthorized readable copies |

**Key check:** Every "identity" cell must cite proof; every "permission" cell must name action and scope; every "resource" cell must name its metadata source. Rows saying merely "logged in" or "internal service" are insufficient.

## 20. Testing the Separation Between Identity and Permission

Split tests into three groups: **principal authentication**, **policy semantics**, and **enforcement along real access paths**.

### 20.1. Policy Table Tests

| # | Actor / principal | Action and asset | Expected decision | Significance |
|---|---|---|---|---|
| 1 | Alice, valid login | `read` A's D with grant | `ALLOW` | Valid case |
| 2 | Alice, valid login | `read` B's D without grant | `DENY` | AuthN is not AuthZ |
| 3 | Alice with `read` only | `share` A's D | `DENY` | Permission does not imply another action |
| 4 | Bob with `share` | `share` locked D | `DENY` | Permission depends on state |
| 5 | Tenant A admin | `manage_members` tenant B | `DENY` | Roles must be scoped |
| 6 | Platform deploy operator | `read` B's private content | `DENY` | Infrastructure ops differs from data rights |
| 7 | Support with ticket T session | `read` minimal data for T | Conditional `ALLOW` | Support access bound to session/purpose |
| 8 | Support after session expires | `read` documents like user | `DENY` | Delegation has lifetime |
| 9 | Access token with wrong audience | `read` D | Fails valid principal auth for API | Tokens are not interchangeable |
| 10 | Missing/unproven owner claim | `share` D | `UNKNOWN/ERROR` or deny per policy | Never trust self-asserted facts |

### 20.2. Execution-Path Tests

| # | Test case | What must be observed to PASS |
|---|---|---|
| 1 | Swap `documentId` to another tenant's document | Returns no content; creates no export/link from that document |
| 2 | Client sends `X-User-Id: admin` and `X-Tenant-Id: B` | Principal/tenant unchanged by headers |
| 3 | Call backend directly bypassing gateway | Backend rejects without sufficient permissions |
| 4 | Valid mTLS workload calls out-of-scope action | Zero impact on DB/storage or admin APIs |
| 5 | `authorized:true` message sent by unpermitted producer | Worker refuses to run; exports no data |
| 6 | Alter tenant/resource on existing job | Reads/writes nothing outside granted job and tenant |
| 7 | Revoke permissions while job is queued | Follows defined live-permission execution policy |
| 8 | Cached `read` decision reused for `delete` | Does not delete document |
| 9 | PDP times out or returns `UNKNOWN` | Zero protected side effects |
| 10 | Document state flips between check and use | Guard/transaction prevents invalid write |
| 11 | Expired or wrong-object signed URL | Storage rejects out-of-capability download |
| 12 | Support views outside ticket or expired session | Exports no data; originating actor audited |
| 13 | Export feature flag enabled for unpermitted user | Still cannot export |
| 14 | CI/CD or runtime account tries editing out-of-role IAM | Rejected by IAM/control plane |
| 15 | Request denied after handler ran partial steps | Zero unauthorized jobs, grants, objects, or provider actions |
| 16 | Backup/analytics copy accessed with low-privilege credential | Cannot extract out-of-purpose/out-of-scope data |

### 20.3. A Test Spec Ready for Engineering Teams

```text
TEST: valid-identity-without-object-permission
Initial state:
  - Alice has a valid session and permissions only on tenant A.
  - Document B1 is a private document in tenant B.
Actor:
  - Alice, via Public API or tested internal path.
Attempt:
  - Request document.read, document.export, or result.download for B1.
Expected:
  - Principal stays recognized as Alice; never elevated to admin.
  - No VALID_ALLOW for action/resource B1.
  - No B1 data in responses, caches, queues, or output objects.
  - No new grants or B1-scoped credentials issued.
Evidence:
  - Redacted AuthN/decision logs;
  - DB queries/audits, queue state, storage objects, IAM/role state.
PASS:
  - Valid actions on A continue working;
  - Zero unauthorized side effects on B across all tested paths.
```

**Never run tests against real customer accounts or data** without proper authorization. Use test environments, synthetic fixtures, and least-privilege identities to validate designs safely.

## 21. Illustrative ADR: A Clear Authorization Contract for Document Platform

**Context:** Public API, internal support API, export worker, and download service currently decide permissions via `isAuthenticated`, `isAdmin`, request-supplied `tenantId`, and queue `authorized:true`. Data spans multiple tenants and sensitivity classifications. Sharing policies must evolve without creating conflicting permission paths.

| ADR Item | Content |
|---|---|
| **Assets** | Private documents, sharing permissions, export outputs, worker credentials, control plane |
| **Problem** | Identity, roles, membership, permissions, and access decisions are conflated across handlers |
| **Invariants** | Valid token never implies permission; only action/resource-bound `VALID_ALLOW` executes; zero cross-tenant reads |
| **Option A** | Keep `if isAdmin` per service; standardize variable names |
| **Option B** | `principal/action/resource/context → decision` contract, versioned policy, PEPs at API/worker/download, trusted PIP |
| **Option C** | Put all checks in gateway; treat all internal backends as trusted |
| **Illustrative decision** | Choose B: separate identity from permission and enforce close to actions |
| **Supporting controls** | Least-privilege DB/storage roles, private buckets, audience/scope-bound tokens, expiring support sessions |
| **Error handling** | `DENY/UNKNOWN/ERROR` never open access; scoped caches with revocation policy |
| **Trade-offs** | More policy/attribute contracts, code migration, and tests; potential authorization latency overhead |
| **Evidence** | Policy tests, cross-tenant, delegated support, worker replay, policy timeout, TOCTOU, direct storage |
| **Residual risks** | Shared policy bugs, stale metadata, global admin accounts, backup copies, remaining broad DB grants |
| **Owners** | Product/policy, API, worker, IAM, data/storage, and operations teams |
| **Review triggers** | Tenant model changes, external sharing, stricter revocation SLAs, new services |

**You do not have to build a separate PDP microservice** to execute Option B. A local evaluator with a strong contract beats a centralized service lacking trusted data or easily bypassed. As systems scale, swapping PDP implementations must **preserve permission semantics and enforcement points**.

## 22. Exercise: Fixing an Architecture That Conflates Identity with Permission

Consider the system:

```text
Browser -> Gateway (valid JWT)
        -> Material API (isAuthenticated => allow)
        -> Material DB

Support Tool -> Internal Material API (isEmployee => allow)
Export Queue <- Material API ({materialId, tenantId, authorized:true})
Export Worker -> DB superuser -> Result Bucket (public URL)
CI/CD -> IAM / Policy / Deployment
```

Conditions:

- User A holds a valid tenant A token yet can submit a `materialId` belonging to B.
- A support agent may view ticket T yet `isEmployee=true` opens all course materials.
- Worker relies on `authorized:true` in messages to export.
- Materials can be marked `confidential` or `sharingLocked`, stored in the DB.
- Some users have an export feature flag enabled without `material.export` permission.
- The external PDP can time out; the API previously allowed calls originating from internal subnets.

### Tasks

1. List at least **eight places conflating** identity, credentials, roles, membership, entitlement, permission, or self-asserted data.
2. Define four actions (`material.read`, `material.update`, `material.export`, `material.manage_permissions`) with scopes and attribute sources.
3. Redraw the PEP–PDP–PIP flow across public API, support, worker, and download.
4. Design `VerifiedPrincipal`, `TrustedMaterial`, `AuthorizedAction`, or equivalent interfaces, stating **who can construct** each type.
5. Specify the evidence needed so a support actor can view materials tied to ticket T without viewing every tenant.
6. Describe handling when membership is revoked between job creation and worker execution.
7. Design private export results, object-scoped download permissions, and fitting expiry/revocation.
8. Propose least-privilege DB/storage/IAM rights for API, worker, and CI/CD; identify broad control-plane paths.
9. Write at least **six policy tests** and **six integration/bypass tests**, covering valid token wrong tenant, feature flag without permission, spoofed headers, worker replay, PDP outage, and TOCTOU.
10. Complete an ADR comparing scattered role checks, a shared policy contract, and gateway-only checks, detailing performance and operational trade-offs.

### Solution Direction

- **AuthN first:** verify credentials for issuer/audience/validity. Never use caller-supplied user IDs or headers as principals.
- **Policy second:** evaluate action/resource/context independently of login; tenant/owner/classification come from authoritative sources.
- **Scoped roles:** `tenant-editor` is not global privilege; replace `isEmployee` and `isAdmin` with task/ticket/resource permissions.
- **Separate entitlements:** enabling an export flag never grants read permission on specific documents. Conversely, holding permission without plan support may still be disallowed.
- **Dedicated workers:** workload identity, job scope, execution policy, idempotency, and restricted DB/storage privileges; never read all tenants as superuser.
- **Protect downloads:** private buckets, scoped/expiring capabilities, or a Download PEP; never treat knowing an object key as permission.
- **Fail secure:** without `VALID_ALLOW`, never run protected operations—even on PDP timeouts or internal subnet calls.
- **Test side effects:** inspect DB, queues, objects, policy state, and audits; `403` alone does not prove no data was exported.

**Discussion:** Can a service holding a validly signed access token with `scope=documents.read` download every document in the database? That depends on **the true semantics of the scope and resource policy**. In a multi-tenant SaaS, `documents.read` typically authorizes a class of operation within a bounded scope—not blanket access across every tenant. Object, tenant, role/relationship, and contextual conditions must still be evaluated.

## 23. Pre-Approval Architecture Checklist

- [ ] Are identity, credentials, and authentication outcomes clearly separated from permissions and authorization decisions?
- [ ] Does every protected action have an explicit action name, resource, subject, context, and policy?
- [ ] Are unscoped `isAuthenticated`, `isEmployee`, `isInternal`, or `isAdmin` flags absent from final access decisions?
- [ ] Are access tokens, ID tokens, sessions, API keys, and workload credentials bound to exact audience, issuer, scope, and expiry?
- [ ] Are user principals, workload principals, actors, and delegated subjects distinguished in on-behalf-of actions?
- [ ] Are roles, groups, and memberships scoped by tenant/responsibility domain with a revocation lifecycle?
- [ ] Do tenant, owner, classification, approval, and resource state come from trusted sources rather than client claims?
- [ ] Do `editor` or `admin` roles avoid implying unrelated powers such as viewing customer data or modifying IAM?
- [ ] Does the system separate entitlements/feature flags, state-based availability, and resource permissions?
- [ ] Does the authorization interface carry enough semantics to prevent reusing `ALLOW` across actions/resources/tenants?
- [ ] Can `VerifiedPrincipal` or similar types be built only along controlled verification paths, without relying on type names in place of runtime validation?
- [ ] Are PEPs placed across public/internal/worker/download/backup paths and checked for non-bypassability?
- [ ] Do service-to-service workloads authenticate independently and enforce action/resource/delegation permissions?
- [ ] Do queue jobs carry trusted provenance, scope, TTL, idempotency, and execution/download policies?
- [ ] Do DB/storage/KMS/IAM and the control plane enforce least privilege to limit damage if a policy layer fails?
- [ ] Do permission caches bind scope, policy/attribute versions, or invalidation, meeting revocation commitments?
- [ ] Is TOCTOU mitigated with transactions/versions/write-time preconditions and delayed-job controls?
- [ ] Do `DENY`, `UNKNOWN`, `ERROR`, wrong-audience tokens, and PDP timeouts never turn into `ALLOW`?
- [ ] Are mandatory obligations like auditing or approvals genuinely enforced by the PEP?
- [ ] Are tests covering same-tenant, cross-tenant, wrong-action, expired-role, invalid-delegation, and out-of-scope workload credentials?
- [ ] Do negative tests verify side effects in DB/queues/storage/IAM rather than HTTP responses alone?
- [ ] Are policies and permission-change mechanisms versioned, reviewed, and audited so runtime cannot self-escalate?
- [ ] Does the ADR state owners, assumptions, choices, trade-offs, residual risks, and review triggers?

**Key takeaway:** In *clear abstractions*, **identity answers "who", permission answers "what within which scope", and authorization answers "may this specific request execute now"**. Never turn valid tokens, generic roles, network location, `internal` labels, or `authorized:true` into unconditional passes. Use `subject–action–resource–context` contracts, verify attribute provenance, constrain delegations, enforce at the point of impact, and bound infrastructure privileges. Only when a valid principal is still denied out-of-scope actions does an architecture prove **identity and authority are truly separated**, even across async flows, multiple tenants, and multi-tier services.
