# Resource owner (supplement 2): Accountability governance and ownership transfer

## 1. Objectives and scope

In the **Governance** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, a **resource owner** is the subject or role designated by the organization as **accountable for a resource**: defining intended use, proposing or approving appropriate permissions, monitoring risk, reviewing access grants, and ensuring the resource lifecycle has an accountable steward. This ownership must be distinguished from **technical administration** permissions and per-request **operation execution** permissions.

**Resource owner (supplement 2)** focuses on challenges that arise as systems scale: changing owners, multiple participants in governance, delegated permissions, orphaned resources, employee offboarding, multi-tenant data, and audit requirements.

After this lesson, learners will be able to:

- Distinguish between **business/data owner, technical custodian, resource creator, tenant administrator, policy owner**, and authorized consumers.
- Describe owner permissions and responsibilities **without automatically turning an owner into a superuser**.
- Use subject – action – resource – context to verify RBAC, ABAC, and ownership relationships on the server.
- Design the ownership lifecycle, approvals, **transfers**, **delegation**, revocations, and handling of inactive owners.
- Prevent **BOLA/IDOR**, unauthorized owner modification via mass assignment, cross-tenant access, and TOCTOU races during transfers.
- Build a test matrix, audit events, governance metrics, and hands-on exercises for ownership mechanisms.

**Principle:** "My resource" does not mean "I can perform every action." Authorization decisions must still rest on **authenticated identity, active permissions, relationship to the resource, tenant, and context**.

## 2. Who is a resource owner?

In a document management product, an `ownerId` field may represent the person currently assigned responsibility for a document. At an organizational level, a production system may have a **service owner** or **data owner** accountable for data usage and compliance. Though the same word "owner" is used, **accountability scope and technical privileges are not the same**.

| Role | Primary responsibility | Must not be assumed |
| --- | --- | --- |
| **Business/data owner** | Determine intended use, classification, sharing, and exceptions | Permitted to read all sensitive data with a personal account |
| **Resource owner** | Accountable for a specific resource and reviewing permissions/lifecycle | Able to bypass RBAC/ABAC |
| **Technical custodian/operator** | Operations, backups, monitoring, recovery | Authorized to decide who may use the data |
| **Creator** | Initial creator of the object | Permanently the owner even after transfer |
| **Tenant administrator** | Administer a tenant under an assigned role | Permitted to access other tenants or bypass clearance |
| **Policy owner** | Accountable for policy requirements and versions | Able to self-grant cloud admin credentials |
| **Reader/editor/consumer** | Use resources per current permissions | Able to transfer ownership or self-expand permissions |

One individual may hold multiple roles, yet the system should **model and audit those roles separately**. For example, a business owner may approve a data-sharing request, while reading the data themselves still requires meeting classification rules and business need.

### 2.1. Does "resource owner" in OAuth 2.0 mean the same thing?

In the OAuth model, the **resource owner** is an entity capable of granting access to a protected resource (typically an end user). This is a protocol term and **does not necessarily match** a database `ownerId` column or the person accountable for dataset governance.

For instance, a user consenting to let an app read their personal calendar is OAuth authorization; it does not mean the app may edit all calendars in the tenant or skip authorization checks at the resource server. When data is controlled by an organization, governance rules may also restrict who can grant consent and which scopes may be approved.

## 3. Ownership is a policy attribute, not an absolute privilege

Consider a SaaS application with two tenants:

- **Tenant A:** Alice is editor, Bob is viewer, Carol is editor, Dana is tenant admin.
- **Tenant B:** Mallory is editor, with no membership in tenant A.
- **`doc_A1`:** tenant A, owner Alice, status active, classification internal.
- **`doc_A2`:** tenant A, owner Bob, status active, classification restricted.
- **`doc_B1`:** tenant B, owner Mallory.

**Illustrative** policy:

1. Subject must be authenticated, not suspended, and hold an **active membership** in the resource's real tenant.
2. Access token/session must have the appropriate scope; action is determined by the server, never trusting an action in the request body.
3. Viewers may read internal documents; editors may read and edit documents **they own**; tenant admins hold certain administrative permissions within the tenant.
4. Restricted documents require appropriate clearance, **even for tenant admins**.
5. Locked documents cannot be edited or have owners transferred; deletion requires policy-defined role and strong authentication context.
6. Transferring ownership is a distinct action, not inferred from permission to edit title or content.

~~~mermaid
flowchart TD
    REQ[Request: subject / action / resourceId] --> AUTHN[Verify token or session]
    AUTHN --> LOAD[Load real resource and tenant on server]
    LOAD --> MEM[Load membership / role / clearance]
    MEM --> DEC{PDP evaluates policy}
    DEC -->|DENY| NO[Do not execute business logic]
    DEC -->|PERMIT| CHECK[Check state / ownership version]
    CHECK --> TX[Execute within appropriate transaction]
    TX --> LOG[Audit and response]
~~~

General logical model for this example:

~~~text
PERMIT(subject, action, resource, context)
  = authenticated(subject)
    AND membershipActive(subject, resource.tenantId)
    AND scopeAllows(subject, action)
    AND roleAllows(subject.role, action)
    AND objectRuleAllows(subject, resource, action)
    AND attributesAllow(subject, resource, context)
~~~

This is the formula for an **illustrative policy**, not a rigid algorithm for every application. Any exceptions must be explicitly specified and tested, never left to an implicit allow branch.

### 3.1. Three pitfalls to avoid

**Owner does not equal creator.** Alice may have created `doc_A1`; after transfer, Carol becomes owner. Audit preserves `createdBy` as Alice, but ownership-based authorization must evaluate the **current owner**.

**Owner does not equal tenant admin.** Alice owns a document in tenant A, but cannot assign roles to Bob, delete the tenant, or view tenant B documents. Dana administers tenant A, yet does not inherently bypass clearance requirements.

**Owner cannot always delete.** A document under legal hold, retention, or evidence-preservation policy may be protected from modification or deletion even by its owner. Business permissions and compliance obligations must both be evaluated.

### 3.2. Do not trust client-declared owner attributes

Client-sent `ownerId`, `tenantId`, `role`, and `isOwner` fields **are not proof of authorization**. The client may send an **intent** to transfer ownership via `newOwnerId`; the server must still verify the principal, real resource, and recipient.

Example unauthorized update body:

~~~json
{
  "title": "Monthly report",
  "ownerId": "attacker-user",
  "tenantId": "tenant_B"
}
~~~

The backend must not write the entire request body into the document. Use **per-action field allowlists**, and allow owner changes only via a dedicated endpoint/service with separate transfer checks. This prevents mass assignment and parameter-based tenant tampering.

## 4. Governance responsibilities across the resource lifecycle

| Stage | Owner duty | Technical control |
| --- | --- | --- |
| **Create** | Define purpose, initial owner, tenant, and classification | Assign valid owner from server data; prevent tenant spoofing |
| **Grant access** | Propose or approve users with business need and duration | Least-privilege ACL/policy; never grant above approver authority |
| **Use** | Monitor exceptions, quality, and data risk | Server-side per-request enforcement, audit |
| **Periodic review** | Certify needed permissions, remove unused rights | Access review/attestation and revocation workflows |
| **Transfer owner** | Hand over accountability and related workflows | Verify recipient, transfer approval, audit |
| **Offboarding** | Select successor and revoke old delegations | Tenant-scoped reassignment and revocation SLAs |
| **Archive/delete** | Determine retention and legal obligations | Legal hold, retention, policy-driven deletion |

### 4.1. RACI for owner responsibilities

RACI distinguishes who is **Responsible**, **Accountable**, **Consulted**, and **Informed**:

| Decision | Resource owner | Tenant admin | Security/policy owner | Platform operator |
| --- | --- | --- | --- | --- |
| Classify document | A/R | I | C | I |
| Propose external sharing | R | A if approval needed | C | I |
| Change tenant-level access policy | C | R | A | I |
| Configure backup/storage | C | I | C | A/R |
| High-risk owner transfer | R | A | C | I |
| Handle ownerless resources | C when possible | A/R | C | I |

This is an **example table**; each organization must assign one clear Accountable party per decision type. Never leave "owner" ambiguous so everyone assumes someone else will approve access.

## 5. Secure ownership transfer workflow

Changing an owner affects object permissions, notifications, governance duties, delegated rights, and caches. Therefore **transfer** must be a distinct sensitive action, not an arbitrary field edit.

### 5.1. Seven standard steps

1. **Initiate:** an authorized principal requests transferring a resource from the current owner to a new owner.
2. **Verify:** the server verifies principal, real tenant, current membership/role, scope, and `documents:transfer_owner` policy.
3. **Validate recipient:** the recipient is active, belongs to the right tenant, holds an eligible role/capacity, and has clearance if needed.
4. **Assess risk:** restricted documents, legal holds, production resources, or cross-department transfers may require MFA/independent approval.
5. **Prevent races:** update the owner only while the record still matches the checked owner/version via transaction, optimistic lock, or appropriate consistency mechanism.
6. **Adjust related rights:** handle delegations, owner-derived grants, cached `PERMIT`s, and membership metadata.
7. **Audit/notify:** log actor, before/after owner, tenant, object, policy version, approval, and timestamp; notify stakeholders.

~~~mermaid
sequenceDiagram
    participant U as Requester
    participant API as API / PEP
    participant PDP as PDP
    participant DB as Database
    participant AU as Audit
    U->>API: POST transfer-owner(resourceId, newOwnerId)
    API->>DB: Load resource and memberships
    API->>PDP: Check transfer_owner(subject, resource, context)
    PDP-->>API: PERMIT or DENY
    alt PERMIT and recipient valid
        API->>DB: Conditional update on owner/version
        DB-->>API: Success or conflict
        API->>AU: Record before/after event and requestId
        API-->>U: Success or 409
    else DENY or missing attributes
        API-->>U: 403 / 404 / safe error
    end
~~~

### 5.2. Ownership transfer decision matrix

| Request | Expected result per example policy |
| --- | --- |
| Alice transfers `doc_A1` to Carol (active editor in A) | PERMIT if scope, MFA/approval, and active document satisfied |
| Alice transfers `doc_A1` to Mallory in tenant B | DENY due to tenant mismatch |
| Viewer Bob tries to transfer ownership of `doc_A1` | DENY |
| Alice tries to transfer Bob's `doc_A2` | DENY without exception authority |
| Admin Dana lacks clearance for restricted document | DENY per ABAC condition |
| Resource is locked or under legal hold | DENY transfer per policy |
| Two concurrent transfers target same old owner/version | Only one updates; the other conflicts |
| Recipient locked or membership inactive | DENY |

**What rights does the old owner retain after transfer?** Permissions derived **solely from the owner relationship** must expire under current policy. **Independent** permissions from roles or ACLs, if retained, must be reviewed. Never implicitly preserve owner privileges for the creator or former owner.

## 6. Secure backend implementation of ownership transfer

The TypeScript example below demonstrates **pure policy evaluation** for the transfer action. Data is already normalized from verified tokens/sessions and server databases; TypeScript types **do not replace runtime schema validation** at request boundaries.

~~~ts
type Role = "viewer" | "editor" | "tenant_admin";
type Classification = "internal" | "restricted";
type Effect = "PERMIT" | "DENY";

type Principal = {
  id: string;
  suspended: boolean;
  scopes: ReadonlySet<string>;
};
type Membership = {
  userId: string;
  tenantId: string;
  active: boolean;
  role: Role;
  clearance: Classification;
};
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  ownerVersion: number;
  state: "active" | "locked" | "archived";
  classification: Classification;
  legalHold: boolean;
};
type TransferContext = {
  recentMfa: boolean;
  approvedSensitiveTransfer: boolean;
};
type Decision = { effect: Effect; reason: string };

function canTransferOwner(
  actor: Principal,
  actorMember: Membership | null,
  recipient: Membership | null,
  doc: Document | null,
  ctx: TransferContext
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!actor || !actorMember || !recipient || !doc || !ctx) {
    return deny("MISSING_ATTRIBUTES");
  }
  if (!actor.id || !doc.id || !doc.tenantId || !doc.ownerId ||
      typeof actor.scopes?.has !== "function") {
    return deny("INVALID_INPUT");
  }
  if (typeof actor.suspended !== "boolean" ||
      typeof actorMember.active !== "boolean" ||
      typeof recipient.active !== "boolean") {
    return deny("INVALID_ATTRIBUTES");
  }
  if (actor.suspended || !actorMember.active || !recipient.active) {
    return deny("INACTIVE_IDENTITY");
  }
  if (actorMember.userId !== actor.id ||
      actorMember.tenantId !== doc.tenantId ||
      recipient.tenantId !== doc.tenantId ||
      !recipient.userId) {
    return deny("TENANT_OR_MEMBERSHIP_MISMATCH");
  }
  if (!actor.scopes.has("documents:transfer_owner")) {
    return deny("MISSING_SCOPE");
  }
  if (doc.state !== "active" || doc.legalHold !== false) {
    return deny("RESOURCE_NOT_TRANSFERABLE");
  }
  if (!["editor", "tenant_admin"].includes(recipient.role)) {
    return deny("RECIPIENT_NOT_ELIGIBLE");
  }
  if (doc.classification === "restricted") {
    if (actorMember.clearance !== "restricted" ||
        recipient.clearance !== "restricted" ||
        ctx.approvedSensitiveTransfer !== true) {
      return deny("SENSITIVE_RESOURCE_REQUIREMENTS");
    }
  } else if (doc.classification !== "internal") {
    return deny("UNKNOWN_CLASSIFICATION");
  }
  if (ctx.recentMfa !== true) return deny("STEP_UP_REQUIRED");

  const currentOwner = doc.ownerId === actor.id &&
    actorMember.role === "editor";
  const tenantAdmin = actorMember.role === "tenant_admin";
  if (!currentOwner && !tenantAdmin) {
    return deny("ACTOR_NOT_AUTHORIZED_TO_TRANSFER");
  }
  if (recipient.userId === doc.ownerId) {
    return deny("NO_OWNER_CHANGE");
  }
  return { effect: "PERMIT", reason: "TRANSFER_RULE_MATCH" };
}
~~~

**Example assumptions:** editors may transfer only documents they own; tenant admins have an administrative path yet must still satisfy scope, clearance, and MFA. Restricted documents additionally require independent approval. Real implementations require the organization's specific policy model; this example is not a drop-in production authorization library.

### 6.1. API and update controls

Use a dedicated endpoint:

~~~http
POST /api/tenants/tenant_A/documents/doc_A1/transfer-owner
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "newOwnerId": "carol",
  "expectedOwnerVersion": 7
}
~~~

The server must not accept role, tenant, membership state, or an `approved` boolean from the body as proof of authorization. Processing flow:

1. Verify token/session and construct a trusted principal.
2. Validate IDs and payload against an allowlist.
3. Load the document with its real tenant, current owner, and version; load actor/recipient memberships from the DB or authoritative source.
4. Look up granted approvals from a trusted system if transfer requires approval; never trust client-sent flags.
5. Evaluate policy with current data; if dependencies yield no trusted result, **deny**.
6. Perform a conditional update matching old version/owner; if data changed between read and write, return conflict without applying stale authorization.
7. Record audit/outbox and emit controlled notifications.

### 6.2. Optimistic locking against concurrent transfers

Illustrative SQL (`RETURNING` syntax applies to systems such as PostgreSQL):

~~~sql
UPDATE documents
SET owner_id = :new_owner_id,
    owner_version = owner_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :document_id
  AND tenant_id = :trusted_tenant_id
  AND owner_id = :expected_current_owner_id
  AND owner_version = :expected_owner_version
  AND state = 'active'
  AND legal_hold = FALSE
RETURNING id, tenant_id, owner_id, owner_version;
~~~

**Meaning:** update only when the document still matches the checked tenant, owner, version, and state. If zero rows update, the server must distinguish non-existent/invisible resources from version conflicts per API contract without leaking data. Parameters must be bound via prepared statements; never concatenate client input into SQL.

This is **only an update condition**, not a replacement for authorization checks. For systems requiring strong consistency, read relevant data, check eligibility/approvals, update the document, and write audit outbox inside a **transaction** with appropriate isolation/locking. Account for memberships stored outside the DB potentially changing mid-transaction; versioning, conditional writes, or revalidation are architecture-dependent mitigations.

### 6.3. No side effects on DENY

When policy returns `DENY` or fails to yield a trusted decision due to timeout/PIP failure:

- Do not update owner, ACL, or tenant.
- Do not emit a domain event announcing a successful transfer.
- Do not enqueue an owner-transfer task for execution.
- Do not grant data access to the recipient or preserve old-owner access via fallback logic.
- You may **audit the denial event** with a normalized reason code; auditing a DENY is distinct from a business side effect.

## 7. Delegation: Delegating actions without transferring owner accountability

**Transfer** shifts accountability; **delegation** lets another subject perform **specific actions** within a defined scope and timeframe while the accountable owner **remains unchanged**.

For example, Alice owns `doc_A1` and grants Carol review permission for one week. That does not make Carol the document's owner, does not let Carol re-delegate unless policy permits, and grants no access to `doc_B1` in another tenant.

| Delegation attribute | Question to answer |
| --- | --- |
| Grantor | Who grants it, and are they authorized to grant that action? |
| Grantee | Who receives it, and is their membership active? |
| Resource/tenant | Which exact object and tenant? |
| Allowed actions | Read, comment, update, or approve? |
| Conditions | Classification, purpose, status, MFA, device? |
| Validity | Start, expiration, and early revocation support? |
| Re-delegation | Is the recipient permitted to delegate further? |
| Approval/audit | Which decision authorized the grant, and who reviews it? |

Example relationship record:

~~~json
{
  "grantId": "grant_781",
  "tenantId": "tenant_A",
  "resourceId": "doc_A1",
  "grantorId": "alice",
  "granteeId": "carol",
  "actions": ["documents:read", "documents:comment"],
  "expiresAt": "2027-01-15T10:00:00Z",
  "revokedAt": null,
  "delegationVersion": 3
}
~~~

When the server checks Carol's request, it must verify **Carol's token**, membership, real tenant, delegated actions, expiration, revocation status, classification, and general conditions. Never treat a `grantId` in the body as sufficient authorization.

**No automatic privilege amplification:** an owner allowed to read does not necessarily hold permission to grant read to everyone. Granting access must be a distinct action, e.g., `documents:grant_access`; a grant cannot exceed what policy permits the delegator to delegate.

### 7.1. Delegation after transfer and offboarding

When ownership changes, delegations granted by the former owner must be **reviewed or invalidated** per policy. If grants depended on the former owner's status, revoke or re-approve them; if a grant was independently approved by a tenant admin, handle it per clear policy rather than deleting arbitrarily.

When a grantor leaves the organization, inspect all live grants, owner assignments, and access reviews. Avoid letting grants live indefinitely simply because the grantee's access token has not expired.

## 8. Orphaned owners and offboarding workflows

**Orphaned** resources lack a valid owner: the owner was deleted/locked, membership lapsed, the owning group no longer exists, or the owner left the tenant. This poses a governance risk because permissions persist with no one accountable.

### 8.1. Detection and remediation workflow

1. **Detect:** reconcile `ownerId` against the identity directory, tenant memberships, group status, and resource inventory.
2. **Classify:** distinguish temporary absence, inactive account, departed employee, end-of-life resource, and sync errors.
3. **Contain risk:** block invalid grant/transfer actions and revoke delegations per policy; never auto-open access.
4. **Select successor:** choose an eligible subject within the tenant and designate an accountable owner with approval authority.
5. **Approve/transfer:** create a request with reason, approval, and version; avoid dumping sensitive resources onto a global super-admin.
6. **Verify:** review ACLs, retention, export jobs, policies, and caches; audit the accountability handoff.
7. **Monitor:** report ownerless resources and overdue cases to the governance team.

In models with **group owners**, identify which group is accountable, how active group status is checked, and who may act on the group's behalf. Group ownership does not inherently grant every group member read access to data; access remains governed by policy and scope.

### 8.2. Never rewrite audit history

When an employee leaves, never replace the actor in historical audit logs with the new owner. Retain historical IDs per retention and privacy policies; update the **current owner** on the resource while recording a transfer event containing old/new owners and the approver.

## 9. Establishing governance policies and access reviews

An ownership-governance policy should specify at minimum:

- Which resource types require an owner, whether owners are users or groups, valid owner counts, and tenant scoping.
- Who may assign, transfer, delegate, and revoke; which RBAC/ABAC/clearance rules always apply.
- How creators, admins, service accounts, and shared resources are handled.
- Which actions require MFA/independent approval; what happens if approvals expire or policy versions change.
- Maximum SLA to detect/remediate orphaned owners and complete offboarding.
- Access review cadence, evidence, audit retention, and escalation paths.
- Legal hold, data retention, and archived/locked state rules.

### 9.1. Access review and attestation

Owners must periodically review **who has what access, on which resources, and why**, including ACLs, delegations, and group-based permissions. Clicking "Review completed" once does not prove correctness; evidence should capture current rights, confirmed grants, revoked grants, reviewer, policy version, and timestamp.

For sensitive resources, an independent reviewer or cross-check with data governance may be required. When an owner misses a deadline, trigger escalation and policy-defined safeguards rather than extending grants indefinitely.

### 9.2. Governance metrics

| Metric | Question |
| --- | --- |
| Percentage of resources with valid owners | Are there unaccountable resources? |
| Orphaned resource count and backlog age | Is offboarding/reassignment lagging? |
| Transfer completion time | Are workflows stalling at approval or recipient checks? |
| Expired grants/delegations still effective | Are there revocation or cache bugs? |
| Overdue review rate | Are owners actually reviewing access? |
| Anomalous owner-change events | Are there mass transfers or escalations? |
| DENY rate from cross-tenant/owner mismatch | Are boundaries being probed? |
| Owner-based privilege revocation lag | How long do former owners retain privileges? |

Do not chase lower DENY rates blindly. A system **correctly denying** unauthorized access is a positive security outcome; distinguish legitimate DENYs from dependency errors using reason codes and tracing.

## 10. Testing resource owner permissions and governance

A unit test on a transfer function is insufficient: an endpoint might forget to call policy, query the wrong tenant, update before checking, or use a stale `PERMIT` cache. Test the **PDP**, **PEP**, database, and secondary paths such as list, export, jobs, and internal APIs.

### 10.1. Scenario matrix

Default fixture: Alice is active, editor in tenant A, currently owning active/internal `doc_A1`. Carol is an active eligible editor in the same tenant; Alice's token carries transfer scope and recent MFA. All attribute data comes from trusted server sources.

| # | Change from valid fixture | Outcome | What it proves |
| --- | --- | --- | --- |
| 1 | Unchanged; Alice transfers `doc_A1` to Carol | **PERMIT**, owner changes exactly once | Valid transfer path |
| 2 | Alice transfers `doc_A1` to Mallory in tenant B | **DENY** | Tenant isolation |
| 3 | Alice transfers `doc_A2` owned by Bob | **DENY** | Object-level permission |
| 4 | Viewer Bob tries to transfer `doc_A1` | **DENY** | Role and owner check |
| 5 | Alice lacks transfer scope | **DENY** | Scope cannot be bypassed |
| 6 | Alice's membership is inactive | **DENY** | Current subject status |
| 7 | Carol is locked/membership inactive | **DENY** | Valid recipient |
| 8 | Recipient is viewer, ineligible to own | **DENY** | Recipient role |
| 9 | `doc_A1` is locked | **DENY** | ABAC state |
| 10 | `doc_A1` is under legal hold | **DENY** | Retention obligation |
| 11 | `doc_A1` is restricted, missing clearance or approval | **DENY** | Classification, approval |
| 12 | MFA is no longer recent | **DENY** | Step-up authentication |
| 13 | Two concurrent transfers with same initial `ownerVersion` | One succeeds, one conflicts | Race protection |
| 14 | Title update request includes fake `ownerId` and `tenantId` | Ownership/tenant unchanged | Mass assignment prevention |
| 15 | Alice transferred to Carol, then tries owner-based update | **DENY** if only old-owner rights remained | No lingering old-owner rights |
| 16 | PIP/PDP fails or required attributes missing | No access granted; no transfer side effects | Fail closed |
| 17 | Unauthorized transfer returns error | DB and business outbox unchanged | Enforcement before side effects |
| 18 | Offboard old owner, then reassign | Valid owner restored and audit intact | Lifecycle governance |

**How to read tests:** before claiming cross-tenant access is blocked, prove the same principal/action/resource type has a `PERMIT` case when only tenant or recipient changes. If a token lacks scope *and* has the wrong tenant, a `DENY` test does not prove tenant boundaries.

### 10.2. Unit tests for policy decisions

Vitest/Jest example where helpers are hypothetical project fixtures:

~~~ts
it("denies transferring a document to another tenant", () => {
  const fixture = validTransferFixture();
  // Keep other attributes valid to isolate the tenant check.
  fixture.recipient.tenantId = "tenant_B";

  const decision = canTransferOwner(
    fixture.actor,
    fixture.actorMember,
    fixture.recipient,
    fixture.document,
    fixture.context
  );

  expect(decision.effect).toBe("DENY");
  expect(decision.reason).toBe("TENANT_OR_MEMBERSHIP_MISMATCH");
});
~~~

In another case, keep the tenant valid but transfer someone else's document; assert the reason is `ACTOR_NOT_AUTHORIZED_TO_TRANSFER`. If scope were also missing simultaneously, the test might deny with `MISSING_SCOPE` and miss an object-level bug.

### 10.3. Integration tests across HTTP and database

To prove the PEP actually enforces policy, send requests through real authentication/authorization middleware using an isolated test DB and valid test tokens:

~~~ts
it("does not update ownership or emit a success event on DENY", async () => {
  const h = await createIntegrationHarness();
  try {
    const token = await h.tokenFor("bob", {
      scopes: ["documents:transfer_owner"]
    });
    const before = await h.db.documents.find("doc_A1");
    const eventsBefore = await h.events.count("DocumentOwnerChanged");

    const response = await h.http
      .post("/api/tenants/tenant_A/documents/doc_A1/transfer-owner")
      .set("Authorization", "Bearer " + token)
      .send({ newOwnerId: "carol", expectedOwnerVersion: before.ownerVersion });

    expect(response.status).toBe(403);
    expect(await h.db.documents.find("doc_A1")).toEqual(before);
    expect(await h.events.count("DocumentOwnerChanged"))
      .toBe(eventsBefore);
  } finally {
    await h.close();
  }
});
~~~

This is **illustrative harness code**, not standalone runnable code: you must implement `createIntegrationHarness`, issue tokens with test keys, and connect an isolated DB. When a request is denied, the system **may still log a DENY audit event**; what is forbidden is emitting a successful transfer domain event or mutating ownership without authorization.

### 10.4. Post-transfer verification

After Carol receives `doc_A1`:

1. Server queries must return `currentOwnerId` as Carol, an incremented version, and `createdBy` still Alice.
2. For owner-based permissions, Carol can act per policy while Alice is denied; Alice's independent role/ACL rights must be evaluated separately.
3. Grants tied to the former owner must be revoked/re-approved per rules, including cached grants.
4. List, search, download, export, and background jobs must not continue using the old owner if doing so grants excessive access.
5. Audit links `transferId`, actor, old/new owner, tenant, object, and decision; never log raw tokens.

Set a **permission effectiveness SLA** for revoked rights. If the system uses eventual consistency, tests must reflect the published bounds rather than assuming instantaneous cache updates everywhere. For sensitive resources, choose revalidation/invalidation mechanisms that avoid leaving old-owner permissions active too long.

## 11. Lab exercise: Governing owners of multi-tenant documents

**Context:** A system has tenants A and B; Alice, Bob, Carol, Dana, Mallory, and the three documents described above. The application authorizes by subject, action, resource, and context; permissions must be server-enforced.

**Tasks:**

1. Write documentation defining how **owner**, **creator**, **tenant admin**, and **data owner** differ. Identify who is Accountable for reviewing permissions on `restricted` documents.
2. Design a dedicated transfer-owner API; payload accepts only `newOwnerId` and `expectedOwnerVersion`. Verify role, scope, MFA, membership, and tenant from server sources.
3. Write policy allowing current owner or tenant admin to transfer ownership within the tenant, while denying locked/legal-hold documents or ineligible recipients.
4. Implement optimistic locking on owner updates with transaction/outbox for business events. Test two concurrent requests.
5. Create a delegation allowing Carol only to comment on `doc_A1` for a fixed duration, with revocation. Prove delegation grants neither transfer rights nor access to `doc_B1`.
6. Simulate Alice leaving the organization; design the workflow to handle orphaned resources and Alice's granted delegations, with approval and audit.
7. Write at least 12 tests covering both PERMIT and DENY, including cross-tenant, missing scope, mass assignment, former owner, missing clearance, and malformed data.
8. Generate a governance report listing resources without valid owners, overdue reviews, recent transfers, and expired yet unrevoked grants.

**Acceptance criteria:** no path to alter owner via general update endpoints; unauthorized transfers never mutate the database; recipients must be valid in the exact tenant; former owners retain no owner-based privileges post-transfer; no expired or policy-violating grants remain; authorized operations have accurate audit and data.

### Self-check questions

**1. Is a creator differing from the current owner a data bug?** No. After a transfer, creator is a historical attribute while current owner reflects present accountability/relationship.

**2. May an owner delete a document they own while a legal hold is active?** Not under the illustrative policy; retention obligations can block both owners and admins.

**3. If Alice sends a PATCH to change `ownerId` to herself, what must the server do?** Never use client-sent fields to alter ownership relationships. Require a dedicated transfer endpoint with separate authorization and recipient checks.

**4. Why do ownership transfers need race protection?** Two requests may act on the same old owner/version. Without conditional writes, one request can overwrite a later decision.

**5. Does delegation make the recipient an owner?** No. Delegation is a scoped/conditional/time-bounded right to act; owner accountability changes only via a valid transfer.

**6. When an owner is locked out, should all documents automatically be assigned to a super-admin?** Not by default. Follow a tenant-scoped reassignment process with eligibility, approval, and audit to avoid broad privilege expansion.

**7. Does an unexpired token guarantee owner permissions remain valid?** No. Tokens verify identity/scope by design, while ownership, membership, or delegation may have changed; backends must check current effective data per revocation policy.

## 12. Summary

A **resource owner** is accountable for a resource, **not a shortcut bypassing authorization**. Good governance requires distinguishing owners from creators, admins, and policy owners; managing the lifecycle from creation, granting, review, transfer, delegation, and offboarding through archiving/deletion. On every operation, the server must enforce RBAC/ABAC, tenant boundaries, ownership relationships, and current context. Transfers and delegations need dedicated actions, trusted data, concurrency controls, auditing, and anti-BOLA/IDOR test suites. What matters is not merely having an `ownerId` column, but **always having clear accountability and no permissions exceeding policy**.

### References

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — server-side permission checks, deny by default, and least privilege.
- [OWASP API1:2023 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — risks of improper object-level access.
- [NIST SP 800-162 — Guide to Attribute Based Access Control](https://csrc.nist.gov/pubs/sp/800/162/final) — attribute-based authorization models.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — control families such as Account Management, Access Enforcement, and Least Privilege.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749) — definition of resource owner in the OAuth protocol context.
