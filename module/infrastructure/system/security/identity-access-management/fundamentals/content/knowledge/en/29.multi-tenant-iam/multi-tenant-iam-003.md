# Tenant membership

## 1. What is tenant membership?

In a multi-tenant system, **tenant membership** is the relationship that determines which tenant a principal belongs to, what state that relationship is in, and how permissions can be assigned within that tenant's scope. A tenant can represent a business, a customer organization, or a workspace with its own access boundary.

For example, Lan has an account on a project management platform. Lan is an administrator at Company An and a viewer at Company Binh. These two relationships are independent:

| Principal | Tenant | Membership status | Role in tenant |
|---|---|---|---|
| Lan | Company An | ACTIVE | ADMIN |
| Lan | Company Binh | ACTIVE | VIEWER |
| Lan | Company Cuong | No membership | None |

Lan logging in successfully only confirms Lan's identity. Belonging to Company An does not let Lan view Company Binh's data, and the ADMIN role in Company An does not follow Lan to Company Binh.

You can think of it this way:

> The account answers "who is using the system"; membership answers "what relationship does this principal have with the tenant in question"; authorization policy answers "within that relationship, is the specific action permitted."

Membership is an essential input to an access decision, but it does not replace the full authorization mechanism.

## 2. Distinguishing identity, membership, role, and active tenant

Four frequently conflated concepts must be separated clearly:

| Concept | Question answered | Example |
|---|---|---|
| Identity or account | Who is the principal? | Internal subject `u-174` |
| Tenant | Which organizational or data boundary? | `tenant-an` |
| Membership | Does the principal belong to that tenant and is it valid? | `u-174` is an ACTIVE member of `tenant-an` |
| Role or permission | What can the principal do inside the tenant? | ADMIN may invite members; VIEWER may only read permitted resources |

The "currently selected tenant" in a UI is merely a navigation context. It is not proof that the account is permitted to operate in that tenant. Any tenant ID coming from a URL, header, form, or browser storage must be verified by the server.

Similarly, an account with a globally ACTIVE status may still be SUSPENDED in one tenant. An ACTIVE membership is also insufficient for access if the global account has been locked or the tenant has been disabled under operational policy.

A conceptual formula for reading a document is:

```text
allow =
    identity is authenticated and permitted to operate
    AND target tenant is permitted to operate
    AND membership of the exact subject in the exact tenant is ACTIVE
    AND policy allows the read-document action
    AND the document belongs to the exact target tenant
```

Some systems also evaluate per-resource permissions, access expiration, authentication strength, or device conditions. Therefore, an ACTIVE membership does not mean permission to read all data inside the tenant.

## 3. Data model for membership

### 3.1. Keying the relationship by subject and tenant

A baseline model typically includes:

- `subjects`: stable internal identities for users or supported principal types.
- `tenants`: tenants and their lifecycle states.
- `tenant_memberships`: relationships between subjects and tenants.
- `membership_role_assignments`: roles assigned to a membership.
- `tenant_invitations`: invitations that have not necessarily become active memberships.

In a model keeping one relationship record per subject–tenant pair, an essential constraint is:

```text
UNIQUE (tenant_id, subject_id)
```

This constraint prevents two concurrent requests from creating two separate memberships for the same relationship. If multiple joining periods need to be tracked, event history can be stored alongside the current record. A design storing multiple historical rows in the same table must enforce appropriate constraints so two conflicting active relationships cannot exist.

Do not use email as the membership key. Emails can change, can appear across multiple identity sources, and do not prove authority to join a tenant.

When federating external logins, the system must map the authentication source's stable identifier to an internal subject according to verified linking rules. Never automatically merge two accounts solely because they return the same email string.

### 3.2. Minimal schema example

The SQL example below illustrates the membership relationship. It omits role tables, invitations, audit logs, and full business constraints of a complete application.

```sql
CREATE TABLE tenant_memberships (
    membership_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    subject_id VARCHAR(64) NOT NULL,
    status VARCHAR(16) NOT NULL,
    authorization_version BIGINT NOT NULL DEFAULT 1,
    joined_at TIMESTAMP,
    updated_at TIMESTAMP NOT NULL,
    removed_at TIMESTAMP,
    CONSTRAINT uq_membership_tenant_subject
        UNIQUE (tenant_id, subject_id),
    CONSTRAINT fk_membership_tenant
        FOREIGN KEY (tenant_id) REFERENCES tenants(tenant_id),
    CONSTRAINT fk_membership_subject
        FOREIGN KEY (subject_id) REFERENCES subjects(subject_id),
    CONSTRAINT ck_membership_status
        CHECK (status IN ('PENDING', 'ACTIVE', 'SUSPENDED', 'REMOVED'))
);
```

Meaning of key fields:

| Field | Purpose |
|---|---|
| `membership_id` | Relationship identifier referenced in role assignments and audit logs |
| `tenant_id`, `subject_id` | Precisely identifies the relationship being evaluated |
| `status` | Represents lifecycle usability of the membership |
| `authorization_version` | Helps detect sessions or caches holding stale permission data |
| `joined_at` | Timestamp when the relationship became active under the chosen model |
| `removed_at` | Supports recording tenant departure without deleting history |

`authorization_version` is only useful if the enforcement path actually compares it against authoritative state. Incrementing a number in the database does not by itself invalidate already-issued tokens.

If roles are defined per tenant, role assignments must ensure that the role and membership belong to the same tenant. Composite foreign keys or an equivalent storage-layer constraint can be used; do not rely solely on the UI filtering the role list.

## 4. Membership lifecycle

Status names depend on design, but each status's behavior must be clearly defined.

| Status | Meaning | Permitted for business access? |
|---|---|---|
| PENDING | Request or relationship awaiting completion of onboarding conditions | Not yet |
| ACTIVE | Onboarding conditions completed, neither suspended nor removed | Possibly, if other authorization conditions pass |
| SUSPENDED | Relationship temporarily unusable | No |
| REMOVED | Relationship terminated | No |

An unaccepted invitation may exist solely in the invitation table. There is no requirement to create a subject or a PENDING membership when the invitee does not yet have an account.

Common state transitions:

```text
PENDING   --complete acceptance/approval--> ACTIVE
ACTIVE    --suspend-----------------------> SUSPENDED
SUSPENDED --authorized reinstatement------> ACTIVE
ACTIVE    --leave tenant/removed----------> REMOVED
SUSPENDED --terminate relationship--------> REMOVED
```

Each arrow must have defined conditions and authorized actors. Never expose a generic API allowing clients to send any arbitrary `status` value and update it directly.

Rejoining after REMOVED should be an explicit decision. The system may reactivate the prior record upon a new approval, but it should not automatically restore every privileged role previously held. Historical records serve auditing, not automatic re-granting of privileges.

## 5. Granting membership via invitation

A secure member-invitation flow can follow this sequence:

1. Inviter logs in and selects the tenant.
2. Server verifies the inviter's membership in that tenant is ACTIVE and the inviter has permission to invite members.
3. Server determines which roles may be granted. Having invite permission does not implicitly grant authority to assign OWNER or ADMIN.
4. System creates an invitation bound to the tenant, intended recipient, approved roles, and expiration time.
5. Recipient logs in, proves they meet the invitation acceptance conditions, and confirms joining.
6. Server re-verifies that the invitation and approval conditions remain valid, then creates or activates the membership in an appropriate transaction.
7. System marks the invitation as used and records an audit event.

Invitation tokens must be unguessable, time-limited, revocable, and single-use. Storing only a hash of the token helps limit exposure if storage is compromised. Never log raw tokens.

If an invitation is bound to an email, the application must verify proof of control over that address from a trusted flow; never accept a client-submitted email field as proof. The email on an invitation is a policy acceptance condition, not the primary identifier of the membership.

Accepting an invitation should atomically handle verifying unused state, creating the relationship, and marking it used. Double-clicks or concurrent requests must not create duplicate relationships or assign conflicting role sets. When an invitation has already been successfully accepted by the same subject, the application may return the prior outcome under an idempotency design; do not interpret repeated requests as new privilege grants.

An invitation can also become invalid before its token expiration: the tenant was suspended, the invitation was revoked, or granting the role no longer satisfies policy. The server must enforce rules checking these conditions at acceptance time.

## 6. Granting membership via SSO, directory, and provisioning

SSO authenticates a user, but successful authentication is insufficient to conclude the user belongs to every tenant using the same identity provider.

Authoritative sources for membership must be clearly defined:

| Provisioning method | Basis for creating relationship | What to control |
|---|---|---|
| Manual invitation | Approved by an authorized person in the tenant | Intended recipient, roles, and invitation expiration |
| Admin direct add | An authorized administrative action | Target subject and the admin's grantable permission scope |
| Directory provisioning | Tenant-configured connection and valid sync payload | Tenant scope, status, and deprovisioning rules |
| Just-in-time at login | Policy of an identity connection approved by the tenant | Joining conditions and least-privilege default role |

Do not grant membership merely because an email suffix matches a corporate domain. A domain can be a signal in a configured onboarding workflow, but it must be tied to a specific tenant, proof of domain control, and explicit policy.

A directory group should also not become a system-wide role by matching group names. Mappings must be bound to the exact identity connection and exact tenant. Two tenants might both have a group named "Administrators," yet they do not share privileges.

With JIT, define what happens when a previously REMOVED membership exists. If every SSO login automatically recreates an ACTIVE membership, removing a user inside the application loses effect. The design must specify which source has authority to re-grant the relationship and how that decision is recorded.

If both manual administration and provisioning may update a membership, conflict resolution rules are required. For example, an emergency lock applied in the application may need to persist until lifted by an authorized person rather than being overwritten by the next scheduled sync.

## 7. Checking membership in every access context

### 7.1. Binding three identifiers

For a request accessing tenant data, the server must bind at least:

```text
authenticated subject
       +
verified target tenant
       +
resource truly owned by target tenant
```

Example request:

```http
GET /tenants/tenant-an/documents/doc-82
Authorization: Bearer <access-token>
```

Conceptual processing flow:

```text
subject = obtained from verified authentication context
tenant  = resolve target tenant of the request
membership = look up by (tenant.id, subject.id)

if membership does not exist or is not ACTIVE:
    deny

if policy does not allow membership to perform document.read:
    deny

document = look up by (tenant.id, documentId)

if document does not exist or document-level permission fails:
    deny per API response convention

return document
```

The tenant ID in the URL is request input, not pre-trusted data. The server turns it into an authorized context only after checking the relevant conditions.

Looking up membership solely by `subject_id` is incorrect because a subject may belong to multiple tenants. Checking only membership existence while ignoring status also lets suspended accounts continue using the relationship.

### 7.2. Resource queries always carry tenant scope

A document read query can directly express both tenant and membership constraints:

```sql
SELECT d.document_id, d.title
FROM documents d
WHERE d.tenant_id = :tenant_id
  AND d.document_id = :document_id
  AND EXISTS (
      SELECT 1
      FROM tenant_memberships m
      WHERE m.tenant_id = d.tenant_id
        AND m.subject_id = :authenticated_subject_id
        AND m.status = 'ACTIVE'
  );
```

This only covers relationship and tenant-boundary checks. If the application enforces roles, per-document permissions, or global lock states, those conditions must still be evaluated.

For data updates, bind the tenant inside the write statement as well. Do not check one document and then run a separate `UPDATE` solely by client-supplied document ID while dropping tenant scope.

If membership can be revoked between check time and write time, determine the consistency level the business requires. Sensitive operations may need re-checking inside the same transaction, appropriate locking, or comparing authorization versions to avoid acting on stale check results. A single check at the start of a request does not guarantee permissions remain valid when subsequent operations run.

## 8. Membership in login sessions, tokens, and caches

Tokens may carry an active tenant or an authorization version to aid request processing. However:

- A token with a valid signature does not prove membership is still ACTIVE at the current moment.
- A role snapshotted in a token may already have changed in the database.
- A token issued for tenant A must never be reused as proof of access in tenant B.
- A tenant list shown in the UI may be cached data and must be re-validated upon switching tenants.

When a user switches tenants, the server must verify membership in the new tenant. If a tenant-bound token is issued, issuance must occur after that check. If a multi-tenant session is used, each request must still be evaluated within the specific tenant.

Membership caches need keys containing both tenant and subject:

```text
membership-cache:{tenant_id}:{subject_id}
```

If cached access decisions also depend on roles, resources, or policy versions, the key or invalidation mechanism must reflect those inputs too. Keying only by user ID can cause one tenant's permissions to be mistakenly applied to another tenant.

Short cache lifetimes, invalidation events, authorization versions, and direct lookups for sensitive actions can be combined. The design must specify the maximum window during which a stale decision may remain usable. If immediate revocation is required, you cannot rely solely on tokens expiring naturally without live validity checks.

Never fail open when the membership check service errors. A system allowed to fall back to a valid cached entry during temporary store outages must have an explicit policy regarding cache age and permitted action types, rather than treating lookup failures as ACTIVE membership.

## 9. Membership revocation and privilege management

Removing a member from a tenant must eliminate their ability to exercise that tenant's permissions, not merely remove their name from the admin screen.

Components to address under revocation policy include:

- Transitioning membership to a non-access state and recording the reason.
- Removing or invalidating role assignments dependent on that membership.
- Invalidating related caches, tenant sessions, or token-validation mechanisms.
- Reviewing background tasks, long-lived connections, and active operations using that member's permissions.
- Handling tenant credentials or delegations issued under that relationship.
- Transferring resource ownership if required by business rules while preserving creator history.

Someone removed from tenant A may remain a valid member of tenant B. Revoking tenant A membership should not automatically lock their global account. Conversely, an account takeover incident may require a separate global lock decision.

Do not assume every workload created by a user must be deleted. Distinguish personal credentials acting under member permissions from organization-owned workloads with separate identities. Each type has its own lifecycle, operational owner, and revocation policy.

Regarding administrative privileges:

- Member management permissions must be tied to a specific tenant and action.
- Someone permitted to invite others is not implicitly allowed to grant every role.
- Changing an OWNER or granting sensitive roles may require re-authentication or additional approval.
- Leaving a tenant voluntarily must be governed by separate rules if it would leave the tenant without a valid administrator.

If policy requires a tenant to always have at least one OWNER, two OWNERs leaving concurrently is a race condition that must be handled server-side. Counting OWNERs in two independent requests and letting both leave can leave zero OWNERs. Decisions on the same tenant must be serialized or protected by equivalent consistency controls.

Platform support accounts should not gain cross-tenant access just because a generic role flag appears in a session. Support access, if offered by the product, must be a dedicated privileged workflow with explicit target tenant, scope, time limit, and audit trail.

## 10. Membership auditing

Membership logs must answer who changed which relationship, in which tenant, when, and on what basis.

An event may contain:

```json
{
  "event_type": "tenant_membership.suspended",
  "tenant_id": "tenant-an",
  "membership_id": "m-508",
  "subject_id": "u-174",
  "actor_subject_id": "u-009",
  "previous_status": "ACTIVE",
  "new_status": "SUSPENDED",
  "source": "tenant_admin",
  "reason_code": "ACCESS_REVIEW",
  "request_id": "req-728",
  "occurred_at": "2026-04-08T09:00:00Z"
}
```

The timestamp above is example data. In production implementations, timestamps, actor, and operation source must be recorded by the system from trusted context.

In addition to successful events, unauthorized join attempts, usage of revoked invitations, or attempts to grant roles beyond authority are valuable for incident detection. Logs must never contain invitation tokens, access tokens, or authentication secrets.

When an account leaves a tenant, audit history must still preserve principal identification per retention policy. Deleting or anonymizing profile details should not collapse all historical events into actions by an indistinguishable principal.

## 11. Running scenario: Lan belongs to two tenants

Suppose:

```text
Lan / tenant-an   : ACTIVE, ADMIN
Lan / tenant-binh : ACTIVE, VIEWER
```

Decisions must proceed as follows:

| Scenario | Expected decision | Basis |
|---|---|---|
| Lan invites someone to `tenant-an` | May allow | Membership ACTIVE and ADMIN role permits inviting |
| Lan invites someone to `tenant-binh` | Deny | VIEWER lacks invite permission |
| Lan changes URL from `tenant-an` to `tenant-cuong` | Deny | No membership in `tenant-cuong` |
| Lan uses `tenant-an` but submits a document ID from `tenant-binh` | Do not return document | Query and resource authorization are bound to `tenant-an` |
| Lan is SUSPENDED in `tenant-an` and uses an old token | Deny per designed revocation mechanism | Current state or authorization version no longer permits access |
| Lan continues reading permitted documents in `tenant-binh` | May allow | `tenant-binh` membership remains ACTIVE and read permission holds |

The key takeaway is that every decision is evaluated for the exact subject–tenant pair and exact action. No step takes the ADMIN role from `tenant-an` and applies it to `tenant-binh`.

If the UI still displays `tenant-an` after Lan is suspended because the tenant list has not refreshed, the API must still reject the revoked permissions. Refreshing the UI improves clarity, but access control resides on the server.

## 12. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing one global role on the user for all tenants | Administrative privileges leak across tenants | Assign roles per membership and tenant |
| Trusting client-supplied tenant immediately | Clients can request operations in unauthorized tenants | Verify subject–tenant relationship and action permissions |
| Looking up resources by ID alone | Can read or modify data outside target tenant | Query with tenant scope and verify resource authorization |
| Treating a sent invitation as an ACTIVE membership | Users who have not completed onboarding may gain access | Distinguish invitations from activated relationships |
| Trusting email or group name to auto-grant access | Creates relationships or privileges in the wrong tenant | Verify source and map per tenant |
| Removing a member while keeping old permission caches/tokens indefinitely | Old permissions remain usable | Enforce TTLs and invalidation aligned with revocation requirements |
| JIT automatically reviving any REMOVED membership | Member removal has no lasting effect | Define re-grant authority and blocked states |
| Deleting global account upon leaving one tenant | Disrupts valid relationships in other tenants | Separate account and membership lifecycles |
| Failing to handle concurrency on OWNER changes | Tenant can lose all OWNERs | Enforce consistency on privilege-changing operations |

A sound membership design represents current relationships, preserves history, and checks that relationship in every access decision. Only when membership is combined with RBAC or ABAC, login sessions, provisioning, and auditing can a system uphold least privilege within each tenant.
