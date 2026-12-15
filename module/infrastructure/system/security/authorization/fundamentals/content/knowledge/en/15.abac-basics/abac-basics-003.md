# Resource attribute: resource attributes in ABAC

Suppose Lan is an `editor` in tenant A. This role allows her to edit documents, but it does not mean Lan can edit **every** document. A document belonging to tenant B must be blocked; a `PUBLISHED` document in tenant A may be locked; a `CONFIDENTIAL` document may require a higher access level; a private document owned by someone else may require a specific ACL. That information resides on the **requested resource**, not just on the user.

A **resource attribute** is an attribute describing a resource and used in an **Attribute-Based Access Control (ABAC)** decision: for example `tenant_id`, `owner_id`, `classification`, `state`, `visibility`, or `project_id`. The policy evaluates those attributes alongside **subject – action – context** to answer: *is this principal allowed to perform this operation on this exact resource, under the current conditions?*

This lesson belongs to the **ABAC basics** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It connects RBAC with ABAC, object- and tenant-level permissions, PEP/PDP decisions, attribute source verification, server-side enforcement, policy governance, auditing, and access vulnerability testing.

## 1. Learning objectives

After this lesson, you will be able to:

- Define **resource attribute** and distinguish it from subject, action, and environment/context attributes.
- Design a resource attribute set including identifier, tenant, owner, project, security label, state, and sharing info.
- Identify **authoritative sources** for each attribute; avoid trusting self-declared values from request bodies or HTTP headers.
- Write ABAC conditions combining roles/permissions with `resource.tenant_id`, `resource.owner_id`, `resource.state`, and `resource.classification`.
- Distinguish permissions on a **resource type** from permissions on an **exact object**, and distinguish list/search read permissions from detail read permissions.
- Handle missing, stale, mistyped, conflicting, concurrently modified, or multi-source attributes.
- Perform server-side checks and protect operations with transactions, conditional updates, and **TOCTOU** defenses.
- Build a test matrix for ABAC, BOLA/IDOR, cross-tenant, mass assignment, PDP/PIP failures, and cache contamination.

## 2. Place of resource attributes in the ABAC model

In the attribute-based authorization model, a decision can be represented generally as:

```text
Decision = Evaluate(
  subjectAttributes,
  actionAttributes,
  resourceAttributes,
  environmentAttributes,
  policy
)
```

| Attribute group | Description | Examples |
| --- | --- | --- |
| **Subject** | Requesting subject and their security standing | `principal_id`, `tenant_roles`, `department`, `clearance` |
| **Action** | Business operation to control | `document:read`, `document:update`, `document:export` |
| **Resource** | Characteristics of the **exact object** being accessed | `tenant_id`, `owner_id`, `classification`, `state` |
| **Environment / context** | Conditions of request execution | Timestamp, authentication strength, purpose, device posture |
| **Policy** | Rules combining the attributes | Only same-tenant editor edits drafts with object permission |

This is a conceptual model. A system may call environmental information `context` and categorize an attribute into another group depending on design. What matters is that **semantics, trusted sources, and controls** are clear.

### Same principal, same action, different resource

Lan has the `editor` role in tenant A and calls `document:update`:

| Resource | Relevant attributes | Illustrative decision |
| --- | --- | --- |
| `doc-1` | Tenant A, owner Lan, `DRAFT` | `PERMIT` if other conditions hold |
| `doc-2` | Tenant A, owner Minh, `DRAFT`, no edit grant | `DENY` |
| `doc-3` | Tenant A, owner Lan, `PUBLISHED` | `DENY` if only `DRAFT` may be edited |
| `doc-4` | Tenant B, owner Lan, `DRAFT` | `DENY` because current principal belongs to A |
| `doc-5` | Tenant A, owner Lan, `DRAFT`, `RESTRICTED` label | May `DENY` if clearance is insufficient |

**Having a role does not mean having permission on every object.** ABAC uses resource attributes to narrow permissions based on the specific characteristics of each resource.

## 3. What do resource attributes include?

There is no mandatory list of attributes for every application. Common groups:

| Group | Example attributes | Role in authorization |
| --- | --- | --- |
| **Identity** | `id`, `type`, `version` | Uniquely identify the object and evaluation version |
| **Organizational scope** | `tenant_id`, `organization_id`, `project_id` | Restrict tenant, project, workspace |
| **Ownership and relations** | `owner_principal_id`, `created_by`, `acl_version` | Check owner, collaborators, and object permissions |
| **Security classification** | `classification`, `sensitivity` | Compare with clearance, data policies |
| **Lifecycle state** | `state`, `is_archived`, `is_deleted` | Restrict actions by state |
| **Visibility and sharing** | `visibility`, `sharing_policy` | Private, tenant-wide, public rules |
| **Compliance and retention** | `legal_hold`, `retention_until` | Prohibit deletion/modification or restrict data export |
| **Domain-specific conditions** | `region`, `business_unit`, `customer_tier` | Permissions by market, org unit, and scope |
| **Governance trail** | `policy_tag`, `data_owner_id`, `attribute_version` | Verify source and changes |

The names above are **example application schemas**. Not every field is an authorization attribute. For example, `title` is usually display content; if the policy does not rely on `title`, do not dump confidential titles into PDP logs just because the field is handy.

### Identifier vs. attributes used for permission checks

`resource.id` answers **which object**; `resource.tenant_id` answers which tenant the object belongs to; `resource.owner_principal_id` answers who currently owns it per current data. They cannot substitute for one another. A document `doc-42` might only be uniquely numbered **within a tenant**; in that case you must include tenant in the canonical identifier or always scope queries by tenant.

Example:

```json
{
  "id": "doc-42",
  "type": "document",
  "tenant_id": "tenant-A",
  "project_id": "project-A1",
  "owner_principal_id": "tp-A-17",
  "classification": "INTERNAL",
  "state": "DRAFT",
  "visibility": "PRIVATE",
  "legal_hold": false,
  "version": 8
}
```

This is an example of **resource attributes loaded and verified by the server**, not a body that the client can self-declare to ask for permission.

## 4. Distinguishing resource attributes from subject attributes

A useful rule of thumb: **do not put data on the wrong side of the comparison**.

```text
subject.tenant_id == resource.tenant_id
subject.id        == resource.owner_principal_id
subject.clearance >= resource.classification
resource.state    == "DRAFT"
```

| Attribute | Where does it live? | Why? |
| --- | --- | --- |
| Lan has `editor` role at A | Subject or tenant principal | Role is a privilege/standing granted to the subject |
| `doc-42` belongs to tenant A | Resource | The object's tenant is a fact about the object |
| `doc-42` has owner Lan | Resource | Ownership relation is stored/verified per resource |
| Lan has `CONFIDENTIAL` clearance | Subject | Access tier is a characteristic of the principal |
| `doc-42` is labeled `RESTRICTED` | Resource | Sensitivity level of the data |
| Request uses MFA | Context | Authentication level of the current request/session |

Do not store `userCanEdit=true` on the resource itself as a universal truth if permissions vary by user, time, role, or tenant. That can only be an **evaluation result at a point in time**, not an immutable property of the object.

### Derived attributes

Some attributes are **derived** rather than sitting directly in a single column:

- `effective_classification` may be the maximum of the document label and the project label.
- `is_owner` is a comparison relation between the current subject and `resource.owner_id`.
- `has_active_share_grant` derives from ACLs and grant expiration.
- `is_editable` may be computed from state, legal hold, and business rules.

Derived attributes must still have a **defined data source and version**. Do not let the PEP compute `is_editable` differently from the PDP or let the client send `is_owner=true`.

## 5. Authoritative sources: where to trust resource attributes from?

ABAC is **not automatically secure** just because the rules look right. If input attributes are spoofed, the PDP can grant permissions erroneously.

Dangerous example:

```http
PATCH /api/tenants/tenant-A/documents/doc-42
Authorization: Bearer <valid-token>
Content-Type: application/json

{
  "title": "New content",
  "tenant_id": "tenant-A",
  "owner_principal_id": "tp-A-17",
  "state": "DRAFT",
  "classification": "PUBLIC"
}
```

If the server **takes attributes from the body** to query the PDP without looking up the actual document, an attacker can spoof owner, state, or classification. Even if the PDP applies the right rules, it decides on false data.

### Trusted data sources table

| Attribute | Recommended authoritative source | Do not trust |
| --- | --- | --- |
| Document's `tenant_id` | Business database or object management system | Client-declared tenant ID to "prove" access |
| `owner_principal_id` | Protected document/ownership table | Update body or `X-Owner` header |
| `state` | State machine and current record | `state=DRAFT` from body when policy checks access |
| `classification` | Data classification service or controlled DB | Labels from unauthorized forms |
| `visibility` | Authorized sharing settings | Query `?visibility=PUBLIC` |
| `acl_version` and grants | Permission store/ACL service | Collaborator list provided by caller |
| `legal_hold` | Compliance/retention system | `false` value from client |
| `project_id` | Managed project–resource relationship | Project ID arbitrarily changed by client |

The **PIP (Policy Information Point)** can supply these attributes to the PDP. In another architecture, the PEP loads the resource using a trusted repository and passes metadata into the PDP request. Both approaches require clear trust boundaries and contracts.

### PIP metadata also needs authorization

A PDP having permission to query the PIP does not mean every caller may see raw object metadata. The PIP should verify service identity, limit scope, use protected connections, and avoid exposing owners, classifications, or ACLs of other tenants in public responses/logs. It may return only minimal data needed for policy evaluation.

## 6. Schema design: types, values, and completeness

Resource attributes need a **typed and constrained schema**, not just arbitrary strings.

| Attribute | Suggested type | Values/constraints |
| --- | --- | --- |
| `id` | Canonical identifier | Non-empty; valid only within identifier scope |
| `tenant_id` | Tenant identifier | Must be bound to the current object |
| `owner_principal_id` | Principal ID or governed nullable | Must be a valid principal in business scope |
| `classification` | Enum | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` |
| `state` | Enum | `DRAFT`, `IN_REVIEW`, `APPROVED`, `PUBLISHED`, `ARCHIVED` |
| `visibility` | Enum | `PRIVATE`, `TENANT`, `PUBLIC` per policy |
| `legal_hold` | Boolean | `true`/`false` from compliance source |
| `version` | Monotonically increasing integer | Used to detect data modifications |
| `updated_at` | Timestamp | Aids freshness observation, does not replace version |

**Enums do not have a natural ordering.** For instance, `"RESTRICTED" > "PUBLIC"` via string comparison does not produce a reliable security classification ordering. If classification/clearance must be compared, define an **explicit precedence table** and reject unknown labels.

### Missing attributes and invalid values

Suppose a policy requires:

```text
resource.classification <= subject.clearance
AND resource.state == "DRAFT"
```

If a resource is missing `classification`, the system **must not assume PUBLIC**. If a PIP error prevents verifying `state`, it must not assume `DRAFT`. Depending on the policy engine, this is `Indeterminate` or a non-matching rule; at the PEP, **only a valid Permit may execute**.

Distinguish:

- Attributes **irrelevant** to the policy being evaluated may not need to be loaded.
- **Mandatory** but unavailable attributes must prevent the evaluation from granting permission.
- **Optional attributes with approved defaults** may take schema defaults; such defaults must never automatically open extra permissions.
- **Unrecognized** or **mistyped** values must be rejected/fail closed per contract.

## 7. Tenant attribute: mandatory object boundary

In multi-tenant SaaS, `resource.tenant_id` is one of the most important attributes. Lan's `editor` role in tenant A does not grant permission to edit tenant B's documents.

```text
subject.tenant_id = "tenant-A"
resource.tenant_id = "tenant-B"
action = "document:update"

Result: DENY (tenant condition not met).
```

**The tenant in the URL is only the tenant the client is requesting**, not the verified tenant of the resource. The server must load the object with a tenant constraint, or look up a canonical ID safely and check the tenant relationship before disclosing data.

### Tenant-constrained SQL lookup

```sql
SELECT id, tenant_id, owner_principal_id,
       classification, state, visibility, version
FROM documents
WHERE tenant_id = :requested_tenant_id
  AND id = :requested_document_id
  AND deleted_at IS NULL;
```

Avoid:

```sql
-- INSUFFICIENT in a multi-tenant system:
SELECT * FROM documents WHERE id = :requested_document_id;
```

If `id` is not globally unique, a query without a tenant constraint can return the **wrong object**. Even if IDs are globally unique, the query may still accidentally load out-of-scope data before authorization is checked.

### Composite identity and caching

If a document is identified within a tenant scope, the cache key must include **tenant + resource ID + policy-affecting attributes**. Do not cache `resource["doc-42"]` if two tenants both have ID `doc-42`. Likewise, a cached `PERMIT` decision for A must not be reused for B.

## 8. Ownership attribute: owner does not automatically have full control

`owner_principal_id` may represent the creator, responsible party, or object manager, but **the meaning of each relationship must be defined separately**:

| Relationship | Possible meaning | Should not infer |
| --- | --- | --- |
| `created_by` | User who originally created the record | Creator is always current owner |
| `owner_principal_id` | Current domain owner | Owner can delete regardless of legal hold |
| `data_owner_id` | Person responsible for data governance | Permitted to read all PII fields |
| `approver_principal_id` | Designated approver | Permitted to edit content |
| `shared_with` or ACL | Principal with specific grant | Every collaborator can share/delete |

Example update rule:

```text
PERMIT document:update when:
  subject has document:update permission in tenant;
  subject.tenant_id == resource.tenant_id;
  (subject.id == resource.owner_principal_id
   OR has active ACL grant document:update);
  resource.state == DRAFT;
  resource.legal_hold == false.
```

If object ownership is transferred, owner-based policies must apply to the **current owner**, not the owner from token issuance time or page load time. Changing owner is usually a **separate sensitive action** like `document:transfer_ownership`, not included by default in `document:update`.

### Is an ACL an attribute or a relationship?

An ACL can be modeled as a set of resource attributes or stored in a separate relationship table. At large scale, there is no need to load the entire ACL into the PDP request; the PIP can be queried: "does this principal have an active `document:update` grant on this resource?". Ensure the PIP result has tenant scope, freshness, and is not a client-declared value.

## 9. Classification attribute: security labels and clearance

A policy may require the subject's clearance level to be high enough to access the resource:

```text
PUBLIC          = 0
INTERNAL        = 1
CONFIDENTIAL    = 2
RESTRICTED      = 3

AllowRead only when:
  subject.clearance_rank >= resource.classification_rank
  AND role/tenant/ACL/context conditions are also valid.
```

This is an **illustrative hierarchical model**, not an automatic rule for every organization. In formal information security models, there may also be **compartments**, intended purposes, geographic regions, legal labels, or dedicated information-flow rules. Sufficient clearance **does not replace** "need to know," RBAC, or ACLs.

### Example decision table

| Subject clearance | Resource classification | Result for clearance condition alone |
| --- | --- | --- |
| `INTERNAL` | `PUBLIC` | Satisfied |
| `INTERNAL` | `INTERNAL` | Satisfied |
| `INTERNAL` | `CONFIDENTIAL` | Not satisfied |
| `CONFIDENTIAL` | `INTERNAL` | Satisfied |
| `RESTRICTED` | `RESTRICTED` | Satisfied |
| Unknown | `INTERNAL` | No basis for granting |
| `CONFIDENTIAL` | Unknown label `TOPSECRET_X` | No basis for granting |

**The source of resource labels must be controlled.** If a user with `document:update` can directly edit `classification="PUBLIC"` via the body, they can downgrade the label to bypass policy. Labeling/downgrading operations require separate permissions, workflows, and audits.

### Classification during data export and aggregation

An export containing multiple documents may carry the sensitivity of the **combined dataset**; checking the classification of a single item is insufficient. In some systems, the effective classification of an artifact needs to be at least the highest sensitivity of its sources or follow organizational classification policies. Rows, fields, export destinations, recipients, and artifact release methods must all be checked against approved rules.

## 10. State attribute: actions dependent on resource lifecycle

`resource.state` describes the **current business state**:

```mermaid
flowchart LR
    D["DRAFT"] -->|"document:submit"| R["IN_REVIEW"]
    R -->|"document:approve"| A["APPROVED"]
    A -->|"document:publish"| P["PUBLISHED"]
    R -->|"document:reject"| D
    P -->|"document:archive"| X["ARCHIVED"]
```

| Action | Illustrative valid source states | Additional conditions |
| --- | --- | --- |
| `document:update` | `DRAFT` | Editor and allowed owner/ACL |
| `document:submit` | `DRAFT` | Submit permission, valid data |
| `document:approve` | `IN_REVIEW` | Approver, no self-approval per SoD |
| `document:publish` | `APPROVED` | Publisher with permission and obligations |
| `document:archive` | `PUBLISHED` | Archive permission, appropriate retention |
| `document:delete` | Certain states per policy | No `legal_hold`, allowed retention period |

A user with `document:publish` sending a request to publish a document in `DRAFT` is **not eligible**. Action authorization and the state machine must coordinate, never allowing the client to change `resource.state` itself so a rule matches.

### Current state must be checked at execution time

Dangerous flow:

```text
t1: Server loads doc-42, state=DRAFT, version=8.
t2: PDP returns PERMIT document:update.
t3: Reviewer transitions doc-42 to IN_REVIEW, version=9.
t4: Server runs UPDATE by id alone, overwriting the document submitted for review.
```

Solution: apply a **conditional update** on tenant, version, and the state/owner/ACL conditions the policy depends on. On change, return conflict or re-evaluate. A decision that was valid at `t2` does not grant a perpetual license.

## 11. Inherited attributes and nested resources

Many resources do not stand alone:

```text
tenant-A
  └── project-A1 (classification=CONFIDENTIAL, region=VN)
        └── folder-F7 (visibility=PRIVATE)
              └── document-42 (classification=INTERNAL, state=DRAFT)
```

If policy stipulates that a document cannot have an effective classification lower than its container, then:

```text
effectiveClassification(document-42)
  = max(classification(project-A1), classification(document-42))
  = CONFIDENTIAL
```

**Inheritance rules must be designed explicitly.** Not all attributes inherit the same way:

| Attribute | Example combination rule | Must specify |
| --- | --- | --- |
| Classification | Strictest level in hierarchy | Whether labels can be lowered; who allows it |
| Region/residency | Constraint from parent and object | Whether moving regions is allowed |
| Visibility | Does private parent restrict public child? | Precedence and exceptions |
| Retention/legal hold | A legal hold on parent may block deleting child | Effective time and revocation |
| ACL | Inherit grants, deny override, or no inheritance | Avoid unintended privilege expansion |

Derived attributes can be **materialized** for optimization. When a project changes classification or ACL, related children must be refreshed and staleness windows controlled. If derived attributes cannot be guaranteed accurate for sensitive actions, re-evaluate or fail closed.

## 12. How PEP, PDP, and PIP use resource attributes

```mermaid
flowchart TD
    C["Client requests document:update"] --> A["Authentication: actor verified"]
    A --> PEP["Server-side PEP"]
    PEP --> DB["Resource repository: load exact tenant/id/version"]
    DB --> PEP
    PEP -->|"subject, action, resource, context"| PDP["PDP evaluates ABAC/RBAC"]
    PIP["PIP: trusted owner, classification, ACL, state"] -->|"Verified attributes"| PDP
    PAP["PAP: policy governance/versioning"] --> PDP
    PDP -->|"PERMIT / DENY / error"| PEP
    PEP --> DEC{"Valid PERMIT + full obligations?"}
    DEC -- "No" --> STOP["Do not execute; appropriate audit"]
    DEC -- "Yes" --> ENF["Read/write constrained by tenant, object, version"]
    ENF --> OUT["Authorized response and audit"]
```

Two common integration patterns:

1. **PEP supplies resource attributes:** server loads the object from the database and sends needed attributes to the PDP. Advantage: close to business data; requires aligned schemas and avoiding client-controlled fields.
2. **PDP queries PIP:** PEP sends resource ID/type, PDP retrieves owner/state/classification from authoritative sources. Advantage: policy engine controls attribute fetching; requires PIP authorization, handling latency, freshness, and multi-tenant scoping.

Both can be combined. However, **never allow an attribute with the same name to come from two conflicting sources without an explicit precedence rule**. For example, PEP sending `classification=PUBLIC` while PIP returns `RESTRICTED` must be treated as a consistency issue and handled under safe policies, never arbitrarily picking the value easiest to Permit.

### Data contract passed to the PDP

An illustrative evaluation request:

```json
{
  "subject": {
    "principal_id": "tp-A-17",
    "tenant_id": "tenant-A",
    "roles": ["editor"],
    "clearance": "CONFIDENTIAL"
  },
  "action": "document:update",
  "resource": {
    "type": "document",
    "id": "doc-42",
    "tenant_id": "tenant-A",
    "owner_principal_id": "tp-A-17",
    "state": "DRAFT",
    "classification": "INTERNAL",
    "legal_hold": false,
    "version": 8
  },
  "context": {
    "request_id": "req-851",
    "authentication_strength": "mfa"
  }
}
```

This is an **illustrative internal JSON contract**, not a mandatory AuthZEN schema. If implementing OpenID AuthZEN Authorization API 1.0, use the `subject`, `action` with `name`, `resource` with `type`/`id` and `properties` structure per specification; domain attributes like owner/state/classification go into `properties` per contract. The PDP/PEP must validate and check responses in the corresponding format.

## 13. Writing ABAC rules with resource attributes

Example policy allowing reading a document when:

1. Subject is active in tenant and has `document:read` permission.
2. `subject.tenant_id == resource.tenant_id`.
3. Resource classification does not exceed subject clearance.
4. Resource is not deleted.
5. Object belongs to subject, has `TENANT` visibility, or has a corresponding read grant.

Allow updating only when:

1. Subject has `document:update` in the right tenant.
2. Classification/tenant are valid.
3. Resource is in `DRAFT` and not under legal hold.
4. Subject is the owner (or has an equivalent edit grant if policy specifies).

### Illustrative Rego (OPA)

This is a simple **Rego v1** policy example. Input consists of **server-verified** attributes:

```rego
package documents.authz

import rego.v1

default allow := false

same_tenant if {
  input.subject.membership_active == true
  input.subject.tenant_id == input.resource.tenant_id
}

has_action_permission if {
  some i
  input.subject.permissions[i] == input.action
}

classification_allowed if {
  levels := {
    "PUBLIC": 0,
    "INTERNAL": 1,
    "CONFIDENTIAL": 2,
    "RESTRICTED": 3
  }
  required := levels[input.resource.classification]
  granted := levels[input.subject.clearance]
  granted >= required
}

can_read_object if {
  input.resource.owner_principal_id == input.subject.principal_id
}

can_read_object if {
  input.resource.visibility == "TENANT"
}

can_read_object if {
  some i
  input.resource.reader_principal_ids[i] == input.subject.principal_id
}

allow if {
  input.action == "document:read"
  same_tenant
  has_action_permission
  classification_allowed
  input.resource.state != "DELETED"
  can_read_object
}

allow if {
  input.action == "document:update"
  same_tenant
  has_action_permission
  classification_allowed
  input.resource.owner_principal_id == input.subject.principal_id
  input.resource.state == "DRAFT"
  input.resource.legal_hold == false
}
```

**Interpretation:** if role/permission does not allow the action, tenant differs, classification is invalid, or state is not satisfied, `allow` defaults to `false`. Labels absent from `levels` must not be automatically downgraded to `PUBLIC`. The example does not define write ACLs, cross-project sharing, or mandatory security obligations; real systems must extend it to match exact schemas and policies.

**Important limitation of the example:** `reader_principal_ids` only illustrates small-scale object ACLs; in real products ACLs may reside in a PIP, and principal IDs must carry tenant scope. `visibility="TENANT"` in the example only permits people who **already have read permission in the same tenant and sufficient clearance**, without making the document public on the Internet.

### Combining RBAC and ABAC, not choosing one over the other

```text
RBAC candidate permission: "document:update"
ABAC resource check: same tenant, state=DRAFT,
                     classification allowed
Object relation: principal owner or has writer ACL
Environment: authentication strength/purpose satisfies policy

All mandatory conditions valid => may PERMIT.
```

Roles are a way of assigning permissions by responsibility; resource attributes are conditions evaluating the **exact object and point in time**. Do not use a Boolean `hasEditorRole` in place of the full check.

## 14. TypeScript PEP: load the real resource before evaluating permissions

A controller updating a document should load the resource within the tenant before evaluation. Functions in the example are illustrative interfaces, not a prebuilt library:

```ts
type DocumentResource = {
  id: string;
  tenantId: string;
  ownerPrincipalId: string;
  projectId: string;
  state: "DRAFT" | "IN_REVIEW" | "APPROVED" | "PUBLISHED";
  classification: "PUBLIC" | "INTERNAL" | "CONFIDENTIAL" | "RESTRICTED";
  legalHold: boolean;
  version: number;
};

type Decision =
  | { effect: "PERMIT"; obligations?: unknown[] }
  | { effect: "DENY" | "NOT_APPLICABLE" }
  | { effect: "INDETERMINATE"; reason?: string };

async function updateDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);

  // Accept only editable fields; do not allow client to write owner/state/label
  // in a normal document:update action.
  const fields = validateEditableDocumentFields(req.body);

  const principal = await tenantPrincipals.findActive({
    actorId: actor.id, tenantId
  });
  if (!principal) throw new ForbiddenError();

  // Load exact resource, preventing BOLA/IDOR or reading wrong tenant.
  const document: DocumentResource | null =
    await documents.findOne({ tenantId, documentId });
  if (!document) throw new NotFoundError();

  let decision: Decision;
  try {
    const raw: unknown = await pdp.evaluate({
      subject: {
        principalId: principal.id,
        tenantId,
        permissions: principal.currentPermissions,
        clearance: principal.clearance
      },
      action: "document:update",
      resource: {
        type: "document",
        id: document.id,
        tenantId: document.tenantId,
        ownerPrincipalId: document.ownerPrincipalId,
        projectId: document.projectId,
        classification: document.classification,
        state: document.state,
        legalHold: document.legalHold,
        version: document.version
      },
      context: { requestId: req.id }
    });
    decision = parseAndValidateDecision(raw);
  } catch (error) {
    await audit.recordPdpError({
      tenantId, actorId: actor.id, documentId,
      reason: classifyPolicyFailure(error)
    });
    // Do not turn PDP/PIP errors into default Allow.
    throw new ServiceUnavailableError();
  }

  if (decision.effect === "INDETERMINATE") {
    throw new ServiceUnavailableError();
  }
  if (decision.effect !== "PERMIT") {
    await audit.recordDeny({
      actorId: actor.id, tenantId, documentId,
      action: "document:update"
    });
    throw new ForbiddenError();
  }

  // Proceed only if mandatory obligations can be enforced.
  await obligationEnforcer.ensureSupported(decision.obligations);

  const updated = await documents.updateIfCurrent({
    tenantId,
    documentId,
    expectedVersion: document.version,
    expectedOwnerPrincipalId: document.ownerPrincipalId,
    expectedClassification: document.classification,
    expectedState: "DRAFT",
    requireLegalHoldFalse: true,
    fields
  });
  if (!updated) throw new ConflictError();

  // Mandatory audit/obligations need durable transaction/outbox mechanisms.
  await audit.recordUpdate({
    actorId: actor.id,
    tenantPrincipalId: principal.id,
    tenantId, documentId,
    action: "document:update",
    result: "UPDATED"
  });
  return res.status(200).json({ id: updated.id, version: updated.version });
}
```

The example intentionally **simplifies transaction and obligation mechanisms** to emphasize the attribute trust boundary. In production:

- You may need to re-check membership, ACL, clearance, or policy version before commit; the document's `expectedVersion` is **not enough** to detect every permission change located in other tables.
- If `audit` is a mandatory obligation, write the audit/outbox within the same transaction or appropriate consistency mechanism rather than committing and hoping log writing succeeds.
- With a PDP using a Boolean `decision` such as AuthZEN, the adapter must validate the response and map it to internal semantics; the snippet uses a hypothetical enum to explain `PERMIT/DENY/INDETERMINATE`.
- `ownerPrincipalId`, `classification`, and `state` must come from a trusted repository/PIP; never take them directly from `req.body`.

### Why check attributes in two places?

The PDP evaluates policy on an attribute snapshot; the repository/transaction protects **data conditions when using that decision**. This is not running two conflicting policies, but preventing the resource from changing between the two points in time. If the policy is more complex than SQL can express, a safe re-evaluation mechanism or a transaction consistent with the relevant attribute sources is required.

## 15. SQL protecting resource attributes from TOCTOU

Suppose document `doc-42` currently has `version=8`, owner Lan, `classification=INTERNAL`, `state=DRAFT`. Before writing, a reviewer may transition state or an admin may change owner. An illustrative conditional update:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :document_id
  AND version = :expected_version
  AND owner_principal_id = :expected_owner_id
  AND classification = :expected_classification
  AND state = 'DRAFT'
  AND legal_hold = FALSE
RETURNING id, version;
```

If no row is returned, the resource may have changed version/owner/state/classification and no longer satisfies the conditions. The server must not retry **dropping the conditions** to force the update. It may return `409 Conflict`/`412 Precondition Failed` per contract after applying metadata-hiding policies.

**Limitation:** this SQL does not check membership or ACLs in other sources. If those sources can change independently, the solution must meet consistency requirements: same transaction where possible, lock/version fencing, permission re-checking, or equivalent mechanisms. You cannot obtain `PERMIT` once and assume it stays true forever.

### Changing resource attributes is a permissioned operation

Changes to `owner`, `tenant`, `classification`, `visibility`, `legal_hold`, or `state` can **alter access rights for many people**. Do not lump them into `document:update` if policy requires separate administrative permissions:

```text
document:update_content
document:transfer_ownership
document:change_classification
document:change_visibility
document:publish
document:place_legal_hold
```

These action names are examples. When executed, the PEP must evaluate **before/after attributes**, verify who is authorized to make the change, validate, and audit. In particular, downgrading security labels or transferring tenants may require separate approval workflows.

## 16. Resource attributes in list, search, count, and export

For a single object, checking policy via `document:read` is relatively straightforward. For **lists**, simply asking "does the user have `document:list` permission?" is insufficient when individual items have different owners/classifications/visibilities.

### Illustrative SQL filtering by resource attributes

```sql
SELECT d.id, d.title, d.state
FROM documents AS d
WHERE d.tenant_id = :tenant_id
  AND d.deleted_at IS NULL
  AND d.classification_rank <= :verified_clearance_rank
  AND (
    d.owner_principal_id = :tenant_principal_id
    OR d.visibility = 'TENANT'
    OR EXISTS (
      SELECT 1
      FROM document_acl AS a
      WHERE a.tenant_id = d.tenant_id
        AND a.document_id = d.id
        AND a.principal_id = :tenant_principal_id
        AND a.action = 'document:read'
        AND a.status = 'ACTIVE'
    )
  );
```

**Mandatory conditions outside the sample SQL:** the actor must have the appropriate business permission (`document:list`/`document:read` per design), be an active tenant member, have verified clearance, and all other state/project/region policies must also be applied. This SQL is only an example when the classification catalog is stored as a trusted `classification_rank`, **not a policy engine replacing every rule**.

### Why filtering in the database matters

If the server loads 10,000 records and returns a total count of `10,000` to a user allowed to see only 3 records, the **count** itself leaks information. Similarly:

- Search facets can reveal tags/owners/classifications of out-of-scope objects.
- Pagination over an unfiltered set can produce odd empty pages or leak counts.
- Autocomplete, dashboard aggregations, and reports can leak data without opening a detail page.
- Exports run by a worker with broad database privileges must still filter **rows, columns, and artifacts** per the actor's policy.

For complex queries, you can use PDP Resource Search, policy-engine-supplied predicates, or a unified SQL/filter layer. Whichever approach you choose, **never rely on the UI to hide unauthorized items**.

### Field-level classification

A document is labeled `INTERNAL` but contains a `salary` field marked `CONFIDENTIAL`. If policy requires field-level labels, granting `document:read` at the document level may require **redaction** or separately checking `document:read_sensitive_fields`. The PEP must ensure field-filtering obligations run before returning data. Never release the full JSON object and expect the frontend to hide sensitive attributes.

## 17. Freshness, caching, and attribute changes

Resource attributes have **different volatility**:

| Attribute | Common changes | Caching risk |
| --- | --- | --- |
| `tenant_id` | Controlled resource move/merge | Using object data from old tenant |
| `owner_principal_id` | Ownership transfer | Cache still grants to old owner |
| `state` | Each workflow step | Allows editing approved documents |
| `classification` | Sensitivity upgrade/downgrade | Releases data under old lower label |
| `visibility` | Switch private/tenant/public | Accidentally exposes object |
| ACL/grants | Share/revoke, expiry | Grant revoked while cached Permit remains |
| `legal_hold` | Enabled/disabled by compliance | Deletes document under hold |

An `ALLOW` result cache needs keys matching **subject, tenant, action, resource, relevant context, policy version, and attribute versions**. Yet not all versions reside in one record: ACLs, memberships, and security labels can change in other sources.

### Principles when attributes are stale

1. **Do not reuse `ALLOW` beyond TTL/revocation commitments** or across different tenants/objects.
2. Implement event-driven invalidation, versions/epochs, or re-evaluation for sensitive actions.
3. If the PIP/PDP fails or critical attributes cannot be fetched from trusted sources, **fail closed**.
4. Caching `DENY` for too long can cause false denials after permissions are granted, so a refresh policy is also needed.
5. Cache keys must account for composite resource identifiers and contexts affecting decisions; not just `userId:action`.

A decision cache is **not automatically safe** just because it includes `resource.version` if permissions also depend on membership tables, ACLs, or newly published policies. Model all influencing sources to set appropriate TTLs/invalidation.

## 18. When resource attributes live across multiple systems

Organizations may distribute information:

```text
Document DB      -> owner, state, tenant, version
Classification   -> classification, retention
Permission store -> object ACL, group grants
Project service  -> project membership, data residency
PDP/PIP adapter  -> normalize attributes and evaluate policy
```

When joining data, specify:

- **Source of truth** for each field; do not allow arbitrary servers to modify `classification`.
- **Identity and scope:** the same `documentId` must be looked up in the exact tenant/project.
- **Snapshot point in time:** if attributes come from different sources, decisions might be based on out-of-sync versions.
- **Safe fallback:** missing PIP classification does not mean the resource is `PUBLIC`.
- **Schema/version:** enum, field-name, or semantic changes must be rolled out together with policies.
- **PIP query permissions:** do not use an overly privileged service as an oracle for other tenants.

### Conflicting cases

Document DB returns `classification=CONFIDENTIAL`; classification service returns `RESTRICTED`. Without a consistency rule, the PDP might grant access based on the lower value.

The solution is not necessarily always "take max": you need a policy specifying the authoritative source, synchronization processes, and allowed inference cases. When a safe result cannot be proven, **deny the sensitive operation and log a data error** rather than picking the most permissive result.

## 19. Auditing resource attributes without leaking data

Audits should explain **which attributes influenced the decision**, without logging the entire resource.

Example:

```json
{
  "eventType": "authorization_evaluated",
  "requestId": "req-851",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-42",
  "attributeVersion": 8,
  "policyVersion": "document-abac-v12",
  "decision": "DENY",
  "reasonCode": "RESOURCE_STATE_NOT_EDITABLE",
  "enforcementOutcome": "NOT_EXECUTED"
}
```

This is an **illustrative internal event**. Retention and audit-viewing policies are needed because even resource IDs, reason codes, or classifications can be sensitive. Do not log access tokens, private keys, unnecessary personal info, document contents, or full ACL lists.

Distinguish:

- **Decision audit:** PDP Permitted/Denied or could not evaluate.
- **Enforcement audit:** whether the resource was read/written/exported or the operation was blocked.
- **Attribute change audit:** who changed owner, classification, visibility, state, or ACL.
- **Policy change audit:** which rules/version the PAP published that altered evaluation semantics.

A log line saying "DENY" is not enough if code already updated the database beforehand. Testing and investigations must inspect actual side effects.

## 20. Resource attribute test matrix

Test setup data:

- Lan has `editor` and `CONFIDENTIAL` clearance in tenant A, principal `tp-A-17`.
- Minh has `viewer` and `INTERNAL` clearance in tenant A.
- Tenant B has `doc-B-1`; Lan has no membership in B.
- `doc-A-1`: owner Lan, `DRAFT`, `INTERNAL`, `PRIVATE`, version 8.
- `doc-A-2`: owner Minh, `DRAFT`, `INTERNAL`, `PRIVATE`, not shared with Lan.
- `doc-A-3`: owner Lan, `PUBLISHED`, `INTERNAL`.
- `doc-A-4`: owner Lan, `DRAFT`, `RESTRICTED`.
- PIP/PDP failures, ACL/state/classification changes, and stale caches can be simulated.

| Test case | Condition / input | Expected |
| --- | --- | --- |
| Valid owner and state | Lan updates `doc-A-1` | Permit if permissions and all other conditions are valid |
| Wrong owner | Lan updates `doc-A-2` without ACL | Deny, no update |
| Wrong state | Lan updates `PUBLISHED` `doc-A-3` | Deny, no write |
| Wrong classification | Lan reads `RESTRICTED` `doc-A-4` | Deny due to lower clearance |
| Other tenant | Lan uses tenant A URL to access `doc-B-1` | Do not load/release B's data |
| Non-existent tenant B principal | Lan calls tenant B directly | Must not use role from A |
| Duplicate resource ID across tenants | Same `doc-42` in A and B | Select only object in exact tenant |
| Spoofed owner in body | Client sends `owner_principal_id=Lan` | PDP uses owner from DB, not fooled |
| Spoofed state in body | Client sends `state=DRAFT` to edit PUBLISHED document | Cannot bypass state machine |
| Spoofed classification | Client sends `classification=PUBLIC` | Does not downgrade label and does not Permit against policy |
| Mass assignment | Body contains `visibility=PUBLIC` during title update | Does not modify visibility |
| Valid owner change | Actor has `transfer_ownership` permission | Controlled change, audit, and invalidation |
| Unknown classification | Label not in schema | Do not default to PUBLIC |
| Missing mandatory classification | PIP returns data missing the field | Do not produce Permit |
| Wrong type for `legal_hold` | PIP returns string `"false"` instead of Boolean | Validate reject/fail closed |
| Legal hold enabled | Attempt to delete document under legal hold | Deny even if actor has admin role per policy |
| Dedicated read ACL | Minh reads object with active read grant | Permit within appropriate scope and clearance |
| Expired ACL | Minh reads object with expired grant | Deny |
| Revoked ACL | Stale cache retains Permit after revoke | Do not use stale Allow beyond commitment |
| Inherited classification | `CONFIDENTIAL` project contains `INTERNAL` document | Use effective label per inheritance rule |
| Parent label change | Project upgrades classification while child cache is stale | Do not allow under old label against commitment |
| Data owner differs from creator | Object changes owner after creation | Policy uses current owner, not `created_by` erroneously |
| List metadata | List includes out-of-ACL private objects | Do not leak unauthorized items/counts/facets |
| Mixed-scope export | Batch contains A and B documents or differing labels | Do not release file with unauthorized objects/fields |
| Field-level classification | Read object containing sensitive `personalId` field | Redact or deny field per policy |
| TOCTOU state | `DRAFT -> IN_REVIEW` after Permit before UPDATE | Conditional update rejects |
| TOCTOU owner | Ownership transferred after evaluation | Do not update using old-owner decision |
| PDP timeout | No valid decision received | Fail closed, zero side effects |
| PIP timeout | Missing attributes needed for policy | Fail closed, do not assume safe defaults |
| Attribute conflict | DB and classification service return conflicting labels | Handle per source-of-truth; do not auto-downgrade |
| Cross-tenant cache | Cache Permit A for object with same ID as B | Do not reuse Permit |
| Valid role but wrong ACL | Editor has update action but object is someone else's private doc | Deny |
| Service principal | Worker runs export without permission on object | Do not use system privileges to bypass |
| Audit | Deny/Permit/error and attribute mutation | Log exact actor/action/object/tenant/version, no secrets leaked |

### Invariant testing with property-based testing

```text
Invariant 1:
  subject.tenant_id != resource.tenant_id
  => do not execute protected action.

Invariant 2:
  mandatory resource.attribute untrusted or undetermined
  => no PERMIT may be assumed.

Invariant 3:
  Resource classification increases above subject clearance
  => read access does not continue via stale cached ALLOW.

Invariant 4:
  Resource state/owner/version changes after evaluation
  => protected write must revalidate or abort.

Invariant 5:
  Caller lacks action to change classification/owner/visibility
  => cannot alter these attributes via mass assignment.

Invariant 6:
  Has RBAC action permission only, while object is outside scope/ACL
  => DENY.
```

Test suites should verify **HTTP responses, database, job queues, export files, signed URLs, audits, attribute stores, caches, and policy versions**. Do not only assert the endpoint returns `403`: if the database was already written before rejecting, the vulnerability still exists.

## 21. Common design mistakes

**1. Trusting client-provided resource attributes.** The server queries the PDP on spoofed `owner`, `state`, or `classification` and grants access erroneously.

**2. Checking only roles, skipping object attributes.** Having the `editor` role is assumed to allow editing documents in another tenant, belonging to another user, or already published.

**3. Confusing the tenant in the URL with the object's tenant.** Clients swap IDs or paths to read another tenant's object.

**4. Using `created_by` instead of `owner_id`.** Old permissions remain after ownership transfer, or creators receive privileges not specified by policy.

**5. Undefined schema/missing-value behavior.** Unknown labels or empty `state` default to the easiest-to-Permit value.

**6. Downgrading classification via normal update actions.** A content editor accidentally gains permission to change sensitivity or visibility.

**7. Ignoring inherited attributes.** A project's security level is raised while children keep old labels in cache.

**8. `ALLOW` cache lacking tenant, resource, and attribute versions.** Permissions for one object apply erroneously to another.

**9. PDP/PIP errors defaulting to allow.** Timeouts, malformed bodies, or missing attributes are treated as having no prohibiting rules.

**10. Returning all data and letting the UI filter.** Lists, searches, counts, exports, and sensitive fields leak before the UI hides them.

**11. Not handling TOCTOU.** State/owner changes after PDP Permit but before commit.

**12. Conflicting data sources.** PDP uses a different classification than the repository, or uses stale snapshots without a consistency strategy.

## 22. Resource attribute design checklist

- Are **resource type/id** and ID uniqueness scope—especially per tenant—defined?
- Are `tenant_id`, `owner_principal_id`, `classification`, `state`, `visibility`, `legal_hold`, and the attributes the policy genuinely needs clearly specified?
- Does each attribute have a typed schema, enum, valid values, and authoritative source?
- Are critical values fetched from trusted server/PIP sources, never from client body/headers?
- Are subject attributes, resource attributes, action, and environment/context distinguished?
- Are RBAC permissions combined with tenant/object/ABAC conditions instead of only matching role names?
- Do missing/mistyped mandatory attributes or PIP errors lead to **no Permit**?
- Is precedence defined when DB, PIP, or inherited metadata conflict?
- Do classification/clearance have explicit precedence, without string comparisons or defaulting unknown labels to PUBLIC?
- Do changes to owner/visibility/classification/state have separate actions/approvals/audits when needed?
- Are SQL queries and caches bound to exact tenant, object, and source versions without mixing other users' ACLs?
- Do list/search/count/export/download enforce resource/field-level permissions on the server?
- Is there TOCTOU protection when state, owner, legal hold, membership, or ACL changes?
- Does auditing log exact decisions and execution outcomes while avoiding metadata/credential leaks?
- Does testing cover BOLA/IDOR, cross-tenant, mass assignment, stale caches, missing attributes, and valid role on unauthorized objects?

## Summary

**Resource attributes** are the set of information describing the **exact requested resource**, such as tenant, owner, classification, state, visibility, and legal hold. In **ABAC**, those attributes are combined with subject, action, and context to evaluate policy. What decides security is not just **which fields exist**, but **who controls the values, whether values match the exact object/tenant and are fresh, how missing data is handled, and how the PEP enforces decisions**. By using trusted attribute sources, combining RBAC with ABAC and ACLs, protecting transactions against TOCTOU, applying deny by default, and testing down to actual side effects, systems can grant permissions in the right context without expanding privileges or leaking data across tenants.
