# Response field filtering in Field-level Authorization

## 1. Why does permission to read an object not mean permission to read every field?

**Response field filtering** is the technique that ensures an API includes in its response **only the fields a subject is permitted to receive**, for the exact action, resource, tenant, and context of that access. It is part of **field-level authorization**: granting permissions at a granularity finer than an entire object.

For example, a customer support system has a ticket:

```json
{
  "id": "TK-42",
  "tenantId": "T1",
  "subject": "Need to change delivery address",
  "status": "open",
  "description": "Customer wants to change drop-off location",
  "customerEmail": "khach@example.test",
  "internalNotes": "Verifying fraud indicators",
  "riskScore": 87,
  "costToServe": 150000,
  "auditTrail": [{"event": "created", "actorId": "u7"}]
}
```

A `support_agent` assigned to the ticket may need `id`, `subject`, `status`, and `description` to resolve the request, yet does not necessarily have permission to view `internalNotes`, `riskScore`, internal costs, or the full audit trail. A `support_lead` might need additional sensitive data after verifying MFA; an `auditor` might only view a subset of audit information.

If the backend properly checks `ticket:read` permission and then returns the entire ORM object as JSON, the API still **leaks unauthorized fields**, even without a cross-ticket access bug.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson connects the **subject – action – resource – context** model, RBAC/ABAC, and object- and tenant-level checks with controlling **data leaving the server**, policy management, auditing, and testing data leaks.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish **object-level read permission**, **field-level read policy**, **response projection**, and **input field authorization**.
2. Design a testable **role × field × tenant × state × context** matrix.
3. Build response DTOs using an **explicit allowlist** instead of serializing raw records and hoping the frontend hides fields.
4. Apply policies to nested objects, derived fields, lists/search, GraphQL, exports, caches, and event interfaces.
5. Avoid pitfalls such as `SELECT *`, object spreading, mass serialization, shared caches, and metadata leaks through errors/headers.
6. Test for **the absence of forbidden fields** directly in response bytes, not just checking HTTP status codes.

## 2. Distinguishing four data control layers

| Control layer | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is the requester? | Verified session belongs to `u17` |
| **Object-level authorization** | Is `u17` allowed to read ticket `TK-42`? | Ticket is in the same tenant and assigned |
| **Field-level authorization** | On that ticket, which fields may `u17` read? | Allowed `description`, denied `internalNotes` |
| **Response projection/filtering** | Which permitted fields does the backend actually send? | JSON has no `internalNotes` key |

Additionally, distinguish **field-level read** from **field-level write**:

- A user may **read** `status` yet not be allowed to modify `status`.
- A user may **edit** `description` yet not be allowed to read `riskScore`.
- Viewing a partially masked email **does not mean** viewing the original email.
- An API allowing updates to specific fields must still block `ownerId` or `tenantId` smuggled in the payload; that is **write authorization/mass assignment**, not response filtering.

**Principle:** first obtain a decision allowing reads on **the specific object**, then apply the field selection policy and build the response. Field filtering is not a cure for BOLA/IDOR: if the request lacks object permission, never return even a partial subset of unauthorized data from that object.

### Layers can run independently yet must stay consistent

```mermaid
flowchart TD
    A["Request: GET /tickets/TK-42"] --> B["Authenticate and verify tenant"]
    B --> C["PIP loads membership + real ticket in scope"]
    C --> D{"PDP: is ticket:read PERMITTED?"}
    D -->|No| E["PEP does not return object"]
    D -->|Yes| F["Determine field policy for subject/resource/context"]
    F --> G["Project permitted fields via allowlist"]
    G --> H["Serialize controlled DTO"]
    H --> I["HTTP response + appropriate audit"]
```

## 3. Field-level filtering differs from "hiding fields in the UI"

Suppose the frontend has this code:

```tsx
// NOT a security layer: sensitive fields have already reached the browser.
const ticket = await fetch("/api/tickets/TK-42").then(r => r.json());
return <div>{ticket.subject}</div>;
```

If the response still contains `customerEmail`, `internalNotes`, and `riskScore`, anyone inspecting the Network tab or calling the API directly can see them. Even though React/Vue does not render them on screen, the data **has already crossed the trust boundary**.

Approaches that look safe but are insufficient:

- Naming fields `privateNote` or `secretRiskScore` and trusting the frontend not to use them.
- Using CSS `display:none` to hide already rendered values.
- Omitting an "Export" menu item while the export endpoint still includes secret fields.
- Checking `role === "agent"` only inside a frontend component.
- Relying on TypeScript `private`/`readonly`, which do not filter runtime JSON.
- Filtering in an API gateway after sensitive data has already been sent to multiple components that do not need to know it.

**Secure field filtering must run on the server**, at the data-owning layer or appropriate response boundary, before any data is published to an unauthorized recipient.

## 4. Designing the field catalog and sensitivity levels

To filter properly, first know what each field means, which business object owns it, and who may view it.

| Field | Purpose | Illustrative sensitivity | Questions to resolve |
| --- | --- | --- | --- |
| `id` | Ticket identifier | May be sensitive regarding existence | Is viewing the object already allowed? |
| `subject` | Ticket title | Normal | Does it contain personal data? |
| `status` | Processing status | Normal | Are there internal states that must not be exposed? |
| `description` | Request content | May contain PII | Which roles need to view it? |
| `customerEmail` | Contact info | PII | Needs MFA/business need or masked copy only? |
| `internalNotes` | Internal handling notes | High | May agents/customers/auditors view it? |
| `riskScore` | Fraud/risk assessment | High | Only fraud/security team or which roles? |
| `costToServe` | Operational cost | Sensitive internal | Only finance/lead? |
| `auditTrail` | Activity trail | High | Does it contain IP, actor, or internal reasons? |
| `tenantId`, `ownerId` | Relationship/scope properties | Depends on business | Should they appear in public APIs? |

These sensitivity levels are **purely illustrative**; organizations must classify based on actual data, data protection regulations, and intended use. A seemingly harmless field can still become sensitive when combined with other fields.

### Tasks required when adding a new field

Before releasing `customerPhone`, `fraudFlags`, or `internalCostBreakdown`, answer:

1. Which response contract does the new field belong to, and does it hold personal/confidential data?
2. Which roles or subjects genuinely need to read it?
3. Does it require MFA, tenant, object state, or specific relationship checks?
4. Do `list`, `detail`, `export`, `search`, `GraphQL`, webhooks, and events use that field?
5. When policy is not yet declared, does the system **omit the field by default** or auto-serialize it?

A safe design pattern is that **new fields do not appear automatically** simply by being added to a model or database.

## 5. Policy example for a multi-tenant SaaS ticketing system

Suppose tenant roles are `support_agent`, `support_lead`, and `auditor`. Each ticket has `tenantId`, `assigneeId`, `status`, `classification`, `version`, and business fields.

### Conditions to read the object

1. The subject has a verified session and `active` membership in the current tenant.
2. The ticket truly belongs to **the exact verified tenant**.
3. The ticket is not `deleted`.
4. `support_agent` reads only `internal` tickets assigned to them.
5. `support_lead` and `auditor` read tickets within the tenant.
6. For `restricted` tickets, `support_lead`/`auditor` require valid MFA to read the object.
7. If membership, tenant, classification, or state cannot be verified due to a PIP error, **there is no valid `PERMIT`**.

### Field-return matrix once object read is permitted

| Field | Agent with ticket read | Lead with ticket read | Auditor with ticket read |
| --- | --- | --- | --- |
| `id`, `subject`, `status` | Yes | Yes | Yes |
| `description` | Yes (assigned internal ticket) | Yes | No in this example |
| `customerEmail` | No | Yes with MFA | No |
| `internalNotes` | No | Yes with MFA | No |
| `riskScore` | No | No, requires separate fraud role | No |
| `costToServe` | No | No, requires separate finance role | No |
| `auditSummary` minimized | No | No | Yes |
| Full raw `auditTrail` | No | No | Not via this endpoint |

**Every "Yes" still depends on object read permission.** For instance, an auditor in `T1` does not receive `auditSummary` for a `T2` ticket, even though the auditor role is normally allowed to read that field in their own tenant.

If an agent needs the email to contact a customer, design a **specialized action/endpoint** such as `ticket:contact-customer` or adjust the field policy with business justification, limited disclosure, and appropriate auditing; never quietly open the raw email to all agents.

### Examples of correct responses by role

Agent reading an assigned internal ticket:

```json
{
  "id": "TK-42",
  "subject": "Change delivery address",
  "status": "open",
  "description": "Customer requested changing drop-off point"
}
```

Lead in the same tenant with valid MFA:

```json
{
  "id": "TK-42",
  "subject": "Change delivery address",
  "status": "open",
  "description": "Customer requested changing drop-off point",
  "customerEmail": "khach@example.test",
  "internalNotes": "Escalated to complaints handling team"
}
```

Auditor receiving only an approved summary:

```json
{
  "id": "TK-42",
  "subject": "Change delivery address",
  "status": "open",
  "auditSummary": {
    "eventCount": 4,
    "lastAction": "assigned"
  }
}
```

These three responses are **three projections of the same object**, not three cloned records holding different data. `auditSummary` is **designed and reviewed derived data**, not just another label for the full `auditTrail`.

## 6. Using an allowlist: only specified fields appear

Two common approaches:

| Approach | Example | Risk |
| --- | --- | --- |
| **Denylist / blocklist** | Return `...ticket`, then delete `password`, `internalNotes` | New sensitive fields are easily missed and exposed |
| **Allowlist / explicit DTO** | Construct object containing only `id`, `subject`, `status`, and explicitly approved fields | New fields never leak automatically |

### Anti-pattern: spreading the entire model

```ts
// DANGEROUS: ticket loaded from DB may contain new sensitive fields.
return {
  ...ticket,
  internalNotes: undefined,
};
```

This code handles only one known field; `riskScore`, `customerEmail`, nested relations, or new fields like `fraudReviewDetails` can still appear. The fact that `JSON.stringify` normally omits keys with `undefined` values **does not make this approach safe**.

### Designing DTOs by adding only permitted fields

```ts
type TicketBaseResponse = {
  id: string;
  subject: string;
  status: "open" | "closed";
};

type TicketResponse = TicketBaseResponse & {
  description?: string;
  customerEmail?: string;
  internalNotes?: string;
  auditSummary?: {
    eventCount: number;
    lastAction: string;
  };
};

// Construct a new response; never spread the DB-stored object.
const response: TicketResponse = {
  id: ticket.id,
  subject: ticket.subject,
  status: ticket.status,
};
```

The crucial point is that **the response is constructed from explicit fields**, not merely naming a `TicketResponse` type. TypeScript types are erased at runtime; an object holding extra fields can still be serialized if a developer returns it by mistake.

## 7. PEP–PDP–PIP model for field-level reads

At the design level, there are two sequential decisions or one composite decision:

```text
objectDecision = PDP.evaluate(
  subject, "ticket:read", ticket, context
)

If final objectDecision != PERMIT:
  Do not return ticket.

If final objectDecision == PERMIT:
  allowedFields = PDP.evaluateFields(
    subject, "ticket:read-fields", ticket, context
  )

  response = project(ticket, allowedFields)
  Return projected response.
```

Not every policy engine exposes an `evaluateFields` API; this is **pseudocode describing the model**. A system may use individual rules per field or a policy returning a structured field set.

| Component | Role |
| --- | --- |
| **PEP** | At the service/API/serializer, enforces object checks and builds only valid responses |
| **PDP** | Decides whether subject may read the object and which fields on that object |
| **PIP** | Supplies trusted membership, role, tenant, classification, object state, MFA, ACLs |
| **PAP** | Manages policies, field catalogs, rule changes, versions, reviews, and rollbacks |

**Critical mistake:** PDP returns `DENY` for reading the object, yet the API still builds a response containing just `id` or `status` because "those fields aren't sensitive." This can leak the existence or state of an unauthorized object. If public metadata is needed, define a deliberate separate policy/resource type rather than creating an implicit bypass of the object check.

## 8. TypeScript example: normalizing object and data read permissions

This snippet is a framework-agnostic illustrative model. In a real application, data-loading adapters must verify **runtime schemas** and trusted sources rather than relying solely on TypeScript types.

```ts
type Role = "support_agent" | "support_lead" | "auditor";
type Classification = "internal" | "restricted";
type TicketStatus = "open" | "closed" | "deleted";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Ticket = {
  id: string;
  tenantId: string;
  assigneeId: string;
  subject: string;
  description: string;
  status: TicketStatus;
  classification: Classification;
  customerEmail: string;
  internalNotes: string;
  riskScore: number;
  costToServe: number;
  auditTrail: readonly { action: string; actorId: string }[];
  version: number;
};

type AuthContext = {
  subjectId: string;
  verifiedTenantId: string;
  mfaVerified: boolean;
  membership: Membership | null;
  ticket: Ticket | null;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function canReadTicket(ctx: AuthContext): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });
  const m = ctx.membership;
  const t = ctx.ticket;
  if (!m || m.active !== true) return deny("inactive-or-missing-membership");
  if (!t) return deny("ticket-not-found");

  // Reject unexpected roles/states/classifications from runtime data.
  // Adapters must still validate schemas of remaining fields.
  if (
    (m.role !== "support_agent" &&
     m.role !== "support_lead" && m.role !== "auditor") ||
    (t.status !== "open" &&
     t.status !== "closed" && t.status !== "deleted") ||
    (t.classification !== "internal" &&
     t.classification !== "restricted") ||
    typeof ctx.mfaVerified !== "boolean"
  ) {
    throw new Error("invalid-authorization-attributes");
  }
  if (m.userId !== ctx.subjectId ||
      m.tenantId !== ctx.verifiedTenantId ||
      t.tenantId !== ctx.verifiedTenantId) {
    return deny("tenant-or-subject-mismatch");
  }
  if (t.status === "deleted") return deny("deleted-ticket");
  if (m.role === "support_agent") {
    if (t.classification !== "internal" ||
        t.assigneeId !== ctx.subjectId) {
      return deny("agent-object-scope-denied");
    }
  } else if (m.role === "support_lead" || m.role === "auditor") {
    if (t.classification === "restricted" &&
        ctx.mfaVerified !== true) {
      return deny("restricted-object-requires-mfa");
    }
  } else {
    return deny("unsupported-role");
  }
  return { effect: "PERMIT", reasonCode: "ticket-read-allowed" };
}
```

In this example, an agent cannot read `restricted` tickets even when assigned, while leads/auditors require MFA to read restricted objects. This is a sample policy; real systems must align requirements and specific conditions with business owners.

If runtime data supplies a role or classification outside the published enum, **the adapter must treat it as invalid data / an evaluation error**, rather than coercing it to a valid role. A TypeScript function cannot stop a JSON object from having wrongly typed fields at runtime.

## 9. TypeScript: building response projections with field rules

Once the object is confirmed `PERMIT`, field policies are applied to **construct a new object**.

```ts
type AuditSummary = { eventCount: number; lastAction: string };

type TicketView = {
  id: string;
  subject: string;
  status: "open" | "closed";
  description?: string;
  customerEmail?: string;
  internalNotes?: string;
  auditSummary?: AuditSummary;
};

function summarizeAudit(
  events: readonly { action: string; actorId: string }[],
): AuditSummary {
  const latest = events.length > 0 ? events[events.length - 1] : null;
  // This definition avoids returning actorId or sensitive audit details.
  return {
    eventCount: events.length,
    lastAction: latest?.action ?? "none",
  };
}

function projectTicketResponse(ctx: AuthContext): TicketView {
  const decision = canReadTicket(ctx);
  if (decision.effect !== "PERMIT" ||
      !ctx.ticket || !ctx.membership) {
    throw new ForbiddenError();
  }

  const ticket = ctx.ticket;
  const role = ctx.membership.role;
  // Explicit allowlist: do not spread ticket and do not serialize DB entity.
  const response: TicketView = {
    id: ticket.id,
    subject: ticket.subject,
    // canReadTicket verified state is neither deleted nor unknown enum.
    status: ticket.status as "open" | "closed",
  };

  if (role === "support_agent" || role === "support_lead") {
    response.description = ticket.description;
  }
  if (role === "support_lead" && ctx.mfaVerified === true) {
    response.customerEmail = ticket.customerEmail;
    response.internalNotes = ticket.internalNotes;
  }
  if (role === "auditor") {
    response.auditSummary = summarizeAudit(ticket.auditTrail);
  }

  return response;
}
```

Points to understand precisely:

1. `canReadTicket` **blocks object access first**, and only then does `projectTicketResponse` select fields. If the object is unreadable, **not even `id` is returned**.
2. `support_agent` gets only basic + description; even though the in-memory object holds other fields, the projection does not emit them.
3. `support_lead` receives email and internal notes only when `mfaVerified` from a trusted session is `true`.
4. `auditor` receives a **dedicated-schema summary**. Never return the raw `auditTrail` via spreading or secondary serialization.
5. `riskScore`, `costToServe`, `tenantId`, and `assigneeId` **are not in this DTO**, so they do not appear automatically when the model grows.

This code is an **illustrative policy** and does not handle cases where a `description` field contains PII beyond allowed bounds. If free-form text itself needs filtering by security label, add dedicated content/redaction rules. Likewise, `summarizeAudit` may return only `action` values that are cataloged and classified non-sensitive; if `action` can hold arbitrary data or internal labels, whitelist/normalize it before placing it in the summary.

### Why not do `delete ticket.internalNotes`?

```ts
// WRONG if ticket is a shared entity within the request or cache.
delete (ticket as any).internalNotes;
return ticket;
```

This both mutates shared data and misses new fields. Moreover, getters, lazy-loaded relations, custom `toJSON`, or serialization middleware can add extra fields later. **Always build a separate response from approved fields**, and test the serialized output.

## 10. Server handler: verify tenant, object, then return projection

Handler example:

```ts
async function getTicket(request: Request, ticketId: string) {
  const session = await requireAuthenticatedSession(request);
  const tenantId = await resolveVerifiedTenant(session, request);

  let ctx: AuthContext;
  try {
    const [membership, ticket, mfaVerified] = await Promise.all([
      loadMembership(session.userId, tenantId),
      loadTicketByIdAndTenant(ticketId, tenantId),
      readVerifiedMfaState(session),
    ]);
    // Adapters must distinguish valid null from timeout/error.
    ctx = {
      subjectId: session.userId,
      verifiedTenantId: tenantId,
      membership,
      ticket,
      mfaVerified,
    };
  } catch (error) {
    await recordAuthzEvaluationErrorBestEffort({
      action: "ticket:read",
      ticketId,
      reasonCode: "trusted-attributes-unavailable",
    });
    throw new AuthorizationUnavailableError();
  }

  const decision = canReadTicket(ctx);
  if (decision.effect !== "PERMIT") {
    await auditDeniedTicketReadBestEffort({
      actorId: session.userId,
      tenantId,
      ticketId,
      reasonCode: decision.reasonCode,
    });
    // Per contract, 404 may be used to avoid revealing cross-tenant objects.
    throw new ForbiddenOrNotFoundError();
  }

  const response = projectTicketResponse(ctx);
  await auditTicketReadProjectionBestEffort({
    actorId: session.userId,
    tenantId,
    ticketId,
    returnedFieldNames: Object.keys(response),
  });
  return jsonResponse(response, {
    // Do not store permission-personalized responses in shared/public caches.
    "Cache-Control": "private, no-store",
  });
}
```

This is **TypeScript pseudocode**; repository, audit, and response functions must be implemented in the real framework. **Data checked before building the response must not simultaneously be sent into logs or tracing lacking access controls.**

`jsonResponse` here receives only the filtered DTO; no middleware may automatically attach `debugInfo`, `rawEntity`, `relations`, or sensitive fields to the response after projection.

## 11. Clearly understand "omitted field", `null`, and redaction

When a user lacks permission to view an email, different return styles have different meanings:

| Response | Meaning and caveats |
| --- | --- |
| Missing `customerEmail` key | Usually suits **fields without read permission** |
| `"customerEmail": null` | Can lead client to think "email does not exist"; may also leak differences in data presence |
| `"customerEmail": "***"` | Redacted value; still confirms the field exists in schema |
| `"customerEmailMasked": "k***@example.test"` | Can be a **separate field with its own policy** |
| `"hasCustomerEmail": true` | Derived metadata; can still be sensitive, not public by default |

**There is no rule that keys must always be omitted instead of returning `null`.** An API may choose masking/nullable for compatibility contracts, but must clearly define **that it is disclosable data**, who may know it, and how to prevent leaks via differential behavior.

Role-based responses must distinguish **unauthorized field** from **authorized field with missing value**. For example, a lead allowed to view email when the ticket genuinely has no email may receive `null`, whereas an unauthorized agent may **receive no key at all**. Representation must be consistent across OpenAPI/GraphQL schemas and clients.

### Limitations of redaction

Masking a string does not necessarily protect identity if the remaining portion allows correlation with external sources. For example, the last four digits of an account, a distinctive email domain, or an unprotected hash can still be sensitive data. Specifications must define **data minimization goals** and inference risks, never assuming "masking a few characters makes it public."

## 12. Nested objects, relations, and computed fields

Responses are not limited to top-level fields. An object commonly contains:

```json
{
  "id": "TK-42",
  "customer": {
    "id": "C17",
    "displayName": "Customer A",
    "email": "khach@example.test",
    "phone": "0900000000",
    "billingProfile": {"bankAccount": "PRIVATE"}
  },
  "attachments": [
    {"id": "F4", "name": "invoice.pdf", "downloadUrl": "SIGNED_URL"}
  ]
}
```

Removing only `customer.email` while still spreading `customer.billingProfile` or `attachments.downloadUrl` can expose even more sensitive information.

### Rules for nested projections

1. **Each nested resource** (`customer`, `attachment`) needs scope/relationship verification relative to the parent object; knowing `ticketId` does not grant permission to read the customer or file.
2. **Every sensitive field** in nested objects needs its own policy: `customer.email`, `customer.phone`, `customer.billingProfile.bankAccount`.
3. For arrays, filter **both elements and fields within each element**. Never delete a key only on the first element.
4. Fields like `downloadUrl`, `signedUrl`, and `thumbnailUrl` can act as **capabilities** granting access to other data; issuing URLs must be protected like a download action.
5. Computed fields like `riskCategory`, `paymentStatusLabel`, or `displayAddress` can infer secrets from internal data; they require dedicated field policies.

### Pseudocode projection for relations

```ts
function projectCustomerForTicket(
  customer: Customer,
  canReadContact: boolean,
) {
  const out: { id: string; displayName: string; email?: string } = {
    id: customer.id,
    displayName: customer.displayName,
  };
  if (canReadContact) out.email = customer.email;
  return out;
}

function projectAttachmentsForTicket(
  attachments: readonly Attachment[],
  subject: AuthenticatedSubject,
) {
  return attachments
    .filter(a => canReadAttachmentMetadata(subject, a))
    .map(a => ({ id: a.id, name: a.safeDisplayName }));
  // Signed download URLs are generated only in an authorized download action/endpoint.
}
```

In a real implementation, both `Customer` and `Attachment` must be loaded via verified relations and tenant. `safeDisplayName` also requires review because filenames sometimes contain private data; the code above illustrates structure only.

## 13. DB projection: SELECT minimal columns without confusing it with authorization

Two data-reduction layers commonly work together:

- **Data minimization at the DB:** `SELECT` only needed columns, lowering the risk of sensitive data appearing in memory, logs, and traces.
- **Authorization projection:** rely on evaluated policy to decide which fields are actually returned to the subject.

Example query specifically for an agent after the server verified object/scope:

```sql
-- :actor_id and :verified_tenant_id come from valid session and membership.
SELECT t.id, t.subject, t.status, t.description
FROM tickets AS t
WHERE t.id = :ticket_id
  AND t.tenant_id = :verified_tenant_id
  AND t.assignee_id = :actor_id
  AND t.classification = 'internal'
  AND t.status <> 'deleted';
```

This is a **query combining object restriction and field selection** for a specific case; it cannot serve as the sole policy if multiple roles or states exist. Membership/role must still be verified, and selected columns must match the response DTO.

### Risks of `SELECT *` and ORM entities

```ts
// DANGEROUS if returned directly:
const ticket = await db.tickets.findUnique({
  where: { id: ticketId },
  include: { customer: true, auditTrail: true },
});
return ticket;
```

This snippet **omits tenant constraints**, loads sensitive relations, and returns the raw entity. A better approach is a repository **scoped by tenant/object**, using proper projection, and returning only a controlled DTO. Even with narrow SQL `SELECT` columns, **role conditions, field policies, ACLs, and context** must still be checked at the appropriate layer.

### Views, serializers, and ORM decorators

ORM `select` clauses, DB views, or serializers can help restrict fields, but they are safe only when:

1. Configured accurately across **all access paths** and response versions.
2. No endpoint calls another entity/serializer directly.
3. Hidden fields cannot leak via relations, computed getters, logs, or other events.
4. When policy depends on subject/tenant/MFA, the data/serialization layer receives authoritative context.

A "database view without secret columns" is a good layer, yet it does not ensure **the view is used by the right person, for the right object, and for the right action**.

## 14. List, search, pagination, and aggregates

In `GET /tickets`, **two distinct filters** are required:

1. **Row/object filtering:** which tickets is the user allowed to know about?
2. **Field filtering:** for each permitted ticket, which fields may be returned?

Never fetch all tickets, paginate, and merely strip fields to "hide" rows: the list can still disclose IDs, counts, or existence of unauthorized objects.

### Reasonable order

```text
Authenticate subject and tenant
  -> Build policy-approved object-level predicate
  -> Filter rows permitted within exact scope
  -> Apply permitted sorting/filtering
  -> Permission-compliant pagination/count
  -> Project fields per row
  -> Serialize approved data
```

Depending on technology, row filters and field projections can be pushed down to the DB for optimization; what matters is **semantics remain unchanged**. `totalCount`, faceting, autocomplete, search snippets, sorting on secret columns, or messages like "there are X restricted tickets" can all become **indirect leak channels**.

### Search and sort fields also need policies

Suppose an auditor cannot view `customerEmail`, yet the API allows:

```http
GET /tickets?filter.customerEmail=vip@example.test
GET /tickets?sortBy=riskScore
```

Results can disclose whether that email exists or the ticket risk ordering even when the response omits `customerEmail` and `riskScore`. You must decide **filterability/searchability/sortability** per field and scope, not just "whether the value is returned."

For aggregates like `COUNT`, `SUM`, or summary charts, assess inference levels, small groups, and permissions on aggregated data. **Aggregates are not automatically safe** merely because individual records are hidden.

## 15. GraphQL and client-selected fields

GraphQL lets clients select which fields to retrieve:

```graphql
query Ticket($id: ID!) {
  ticket(id: $id) {
    id
    subject
    customerEmail
    internalNotes
  }
}
```

**A field existing in the schema and being requested by the client does not grant permission to read that field.** Resolvers must enforce object and field permissions against context, or use a projection service with equivalent policy.

| Scenario | Mandatory protection layer |
| --- | --- |
| Query `ticket(id)` | Object/tenant authorization |
| Querying `customerEmail` | Field-level authorization |
| Nested `customer.billingProfile` | Relation and nested field permissions |
| Querying multiple aliases for different ticket IDs | Each object/request evaluated properly |
| Fragment requesting sensitive field | Never bypass field resolver |
| Federation across services | Preserve identity, tenant, and appropriate policy/ownership |
| Introspection or schema discovery | Decide metadata visibility; never treat schema as authorization |

### GraphQL nulls and errors

GraphQL typically expresses denied fields via `null` or field errors per schema; if a `Non-Null` field errors, the error can *bubble* up to the parent. Therefore, when designing sensitive fields, choose appropriate **schema contracts and error semantics** so field errors do not accidentally reveal data existence or break object policies.

Never assume "resolver didn't return the field" is identical to HTTP JSON key omission. Inspect **actual responses** in GraphQL, including aliases, fragments, and error paths.

## 16. File downloads, CSV exports, PDFs, and data copies

An API that already filters JSON can still leak data through other features:

| Data export path | Common vulnerability | Control |
| --- | --- | --- |
| CSV export | Includes all entity columns in CSV by default | Export only columns with approved export-action policy |
| Excel export | Hidden sheets or columns still hold values | Build workbook from allowlist; inspect sheets/metadata |
| PDF | Template prints internal notes too | Templates and data sources receive only granted DTOs |
| File attachment | Signed URL points to unauthorized file | Authorize file/parent and scope/TTL of URL |
| Webhook | Event payload includes email/riskScore | Project per event recipient's permissions |
| Event stream | SSE/WebSocket sends raw entity | Project each event before emitting |
| Backup/debug snapshot | Raw objects enter ops tools | Dedicated system permissions and access procedures |

**`ticket:read` action does not automatically grant `ticket:export`.** Even when a user may view some fields via API, bulk export may require separate permissions, MFA, row limits, approval, and auditing. Export field policies can be **narrower** than detail policies due to higher bulk-extraction risk.

### CSV/JSON are not the only places to test

In CSV, leaks occur via column headers, comments, or metadata; in Excel, via hidden sheets; in PDF, via text layers or file metadata. Testing must **inspect the real structure and contents of the artifact** rather than only looking at a UI preview.

## 17. Caching: field permissions depend on user and context

Two readers of the same ticket may receive **two different responses**. If a lead's response containing email/notes is cached and served verbatim to an agent, a field leak has occurred without any bug in the PDP.

```text
Lead (MFA OK) -> GET TK-42 -> response includes customerEmail/internalNotes
        |               |
        v               v
    Shared cache ----> Agent (not permitted) receives lead's response
                         => data leak
```

### Recommended caching rules

1. For sensitive or permission-personalized responses, use `Cache-Control: private, no-store` where appropriate, and configure CDNs/proxies not to share data.
2. If server caching is mandatory, keys must reflect **subject or permission/field set**, tenant, resource, policy version, relevant context/MFA/session, and resource version.
3. Any change in role, ACL, classification, MFA, ticket status, or policy can change the field set; caches must have responsive invalidation/TTL.
4. `ETag` or `Last-Modified` for personalized responses must derive from **the filtered representation**; never let validators of sensitive responses reveal unauthorized data.
5. `304 Not Modified` must also obey current authorization; never return `304` to a client no longer permitted to receive the cached representation.
6. `Vary` on a few headers does not automatically partition by subject/tenant/ACL; never rely on `Vary: Authorization` as the sole guarantee for sensitive caches.

For browser caching on shared accounts or public terminals, consider `no-store`, logout behavior, and actual storage configuration. Never assume a filtered response contains no sensitive information.

## 18. Object/context changes after field selection: consistency

Field conditions can change while a request is processing:

- Lead's role is revoked before the response is sent.
- Ticket changes from `internal` to `restricted`.
- MFA expires before an export operation.
- Customer or attachment ACL changes while generating a signed URL.

This is a **TOCTOU** consistency problem for reads. For fast reads, policy may define an authorization snapshot at decision time; for highly sensitive data or long-running exports, **re-checking before releasing results** may be required.

### Strategies to choose explicitly

| Approach | Meaning | Caveats |
| --- | --- | --- |
| Per-request snapshot | Role, object, and policy evaluated on a consistent snapshot | Must specify validity window when permissions are freshly revoked |
| Transaction/isolation | Read data/attributes within DB consistency scope | Does not cover IAM or external services outside the transaction |
| Recheck-at-release | Re-check before releasing files or highly sensitive responses | Must handle errors and already-triggered side effects |
| Short-lived capability | File retrieval permission packaged with scope and expiry | Capability must not exceed granted object/fields |

**Data already returned to a client cannot be recalled** simply by changing a policy. Thus, field filtering is a **leak-prevention** layer that must be combined with permission limits, sessions, exports, and data-handling processes.

## 19. Enforcing policies across layers without drift

A system may apply filters at the query layer, domain service, serializer, resolver, and API gateway. Defense-in-depth is beneficial, yet dangerous if each layer holds an inconsistent field list.

```mermaid
flowchart LR
    A["Role, ACL, tenant, context"] --> B["Shared authorization policy"]
    B --> C["Object-level PERMIT"]
    B --> D["Field-level allowed set"]
    C --> E["Scoped repository"]
    D --> F["DTO / projector"]
    E --> F
    F --> G["REST / GraphQL / export / events"]
    G --> H["Audit + contract tests"]
```

### Principles to stay consistent

- Maintain **a single source of policy specification** (or rules kept in sync and tested for equivalence), avoiding each controller deciding fields independently.
- Define clear field IDs and response contracts; policy changes must be reviewed like permission changes.
- Repositories load only needed data when possible; **never use SQL optimization as a substitute for authorization**.
- DTOs/projectors emit only permitted fields and never add extra fields automatically.
- Serializers/GraphQL resolvers/tests verify emitted bytes; do not rely on comments or type annotations.
- Create regression tests for REST, legacy API versions, webhooks, events, and exports using the same data.

When a new field is added to the schema, the best rule is **not to expose it by default** until it has a catalog entry, policy, owner, and tests.

## 20. Auditing field filtering without logging sensitive data

An audit event can log **granted/returned fields**, not secret values:

```json
{
  "event": "authorization.response_projection",
  "subjectId": "u17",
  "tenantId": "T1",
  "action": "ticket:read",
  "resourceId": "TK-42",
  "objectDecision": "PERMIT",
  "policyId": "ticket-fields",
  "policyVersion": 4,
  "returnedFields": ["id", "subject", "status", "description"],
  "omittedSensitiveFieldsCount": 4
}
```

`omittedSensitiveFieldsCount` can also disclose metadata and may not suit every system; include it only in internal logs if reviewed for need. Never record `customerEmail`, `internalNotes`, risk scores, tokens, MFA secrets, or raw payloads in audit/tracing.

When denying an **object read**, audits may record reason codes such as `tenant-mismatch`, yet **client responses** should avoid confirming that cross-tenant objects exist. If policies cannot be fetched or attribute sources (PIP) fail, distinguish evaluation errors from permission-denial outcomes.

## 21. Common security mistakes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Returning raw ORM entity after `canReadTicket` | BFLA/BOLA may not occur, yet fields leak | Explicit DTO/allowlist |
| Using denylist `delete password` | New sensitive fields appear automatically | New fields excluded by default |
| Hiding fields only in UI | Values remain in Network response | Filter on server before serialization |
| Returning raw nested relations | Leaks email, bank account, signed URLs | Nested object/field policies |
| Letting client pick arbitrary `fields=*` | Bypasses allowlist | Intersect request with granted field set |
| Using TypeScript DTO yet spreading runtime entity | Types do not filter real data | Build new object with approved keys only |
| List filters columns without filtering rows | Leaks existence/IDs of cross-tenant objects | Object filtering before field projection |
| Allowing filter/sort on forbidden fields | Inference side channel leaks values | Policy for filter/sort/search |
| Exporting directly via `SELECT *` | Bulk data exposure | Separate export permission and column allowlist |
| Caching lead's response for agent | Leaks fields across role/MFA boundaries | Private/no-store or permission-scoped cache keys |
| Returning `customerEmail: null` instead of omitting without contract | Can reveal schema/existence or confuse callers | Define clear representation semantics |
| Audit logging full responses | Secrets move into logs | Log only field names, decision, version |
| Filtering only REST, skipping GraphQL/events | Secondary-path leak | Use shared projection service or equivalent policy |
| PIP errors fall back to returning all fields | Fail-open becomes data leak | Without verified permission, do not disclose |
| Object `DENY` policy still returns `id` | Leaks metadata of unauthorized object | Block before any projection |

## 22. Response field filtering test matrix

**Tests must inspect actual responses**, including field names, nested objects, headers, and artifacts. Checking only HTTP `200` or `403` is insufficient.

| ID | Scenario | Expectation |
| --- | --- | --- |
| RF01 | Agent reads assigned internal ticket in T1 | Only `id`, `subject`, `status`, `description` |
| RF02 | Agent reads same-tenant ticket with another assignee | No object returned, not even `id` |
| RF03 | Agent accesses `restricted` ticket | No object returned per sample policy |
| RF04 | Agent attempts to fetch `customerEmail` via `fields=customerEmail` | No email in output |
| RF05 | Lead in same tenant with valid MFA reads internal ticket | Permitted fields including email/notes |
| RF06 | Lead with `MFA=false` reads internal ticket | Does not return email/notes |
| RF07 | Lead reads `restricted` ticket without MFA | No object returned |
| RF08 | Auditor with ticket read permission | Receives `auditSummary`, not raw `auditTrail` |
| RF09 | Auditor uses GraphQL to query `internalNotes` | Resolver/service does not disclose field |
| RF10 | Subject in T1 swaps ticket ID to T2 object | Returns no metadata or fields of T2 |
| RF11 | Membership revoked | Must not receive object |
| RF12 | `classification` unverifiable due to PIP timeout | No projection executed; evaluation error |
| RF13 | `status=deleted` | Not returned via normal API |
| RF14 | Ticket gains new `fraudFlags` field in database | Does not auto-appear in existing API |
| RF15 | Entity has `toJSON()` getter adding secret field | Final projection omits that field |
| RF16 | Nested `customer` has `bankAccount` | Not exposed via nested DTO |
| RF17 | Attachment has unauthorized signed download URL | URL omitted and file undownloadable |
| RF18 | Client sends `fields=*` | Cannot exceed permitted field set |
| RF19 | Query sorts by `riskScore` for unauthorized role | Blocked or handled per clear policy |
| RF20 | Search by forbidden email | Cannot infer email from results/count |
| RF21 | List mixes authorized and cross-tenant tickets | Only authorized rows; each row gets proper fields |
| RF22 | `totalCount` computed prior to permission filter | Caught; must be computed per permissions |
| RF23 | Agent's CSV export | No `internalNotes`/`riskScore` columns |
| RF24 | PDF template receives raw entity | No unauthorized fields in text layer |
| RF25 | Event/WebSocket to agent | Payload filtered per recipient permissions |
| RF26 | Lead's cached response reused by agent | Must not receive email/notes |
| RF27 | Permissions change while old ETag exists | Must not return `304` serving revoked representation |
| RF28 | Policy allows object read with no rule for new field | New field does not appear |
| RF29 | Serializer or projector error | Never falls back to raw entity |
| RF30 | GraphQL aliases/fragments request forbidden fields | No leak via alternate paths |
| RF31 | Legacy API version exposes sensitive field | Cannot bypass field policy |
| RF32 | User becomes lead in T2 while only agent in T1 | T2 role cannot expose T1 fields |
| RF33 | Email field genuinely has `null` value | Contract-compliant representation without permission leak |
| RF34 | Data updated between check and export | Follows approved snapshot/recheck rules |
| RF35 | Audit/tracing logs response | Contains no policy-forbidden sensitive field values |
| RF36 | Error/validation serialization returns raw object | Leaks no fields outside normal responses |

### Testing exact structure, not just "expected fields present"

```ts
// Pseudocode testing agent projection.
const body = await authorizedAgentReadTicket("TK-42");

expect(Object.keys(body).sort()).toEqual(
  ["description", "id", "status", "subject"].sort()
);
expect(body).not.toHaveProperty("customerEmail");
expect(body).not.toHaveProperty("internalNotes");
expect(body).not.toHaveProperty("riskScore");
expect(body).not.toHaveProperty("costToServe");
expect(body).not.toHaveProperty("auditTrail");
```

In integration tests, inspect **serialized response bytes** to catch serializers or middleware appending fields after the projector. For highly protected data, plant recognizable sentinel values in forbidden fields and assert they **appear nowhere** in responses, headers, files, or relevant logs of the test run.

### Security invariants

```text
Final object-level decision != PERMIT
  => Return no fields belonging to the protected object.

Field not in allowed set for subject/action/object/context
  => Absent from published response.

New field added to entity without updating policy/DTO
  => Does not automatically appear in response.

Subject's role or MFA changes
  => Response/cache must not continue disclosing stale unauthorized fields.

REST/GraphQL/export/events access the same data
  => No side channel may leak fields against policy.
```

## 23. Hands-on exercise: multi-tenant invoice API

A financial system has tenants `A` and `B`, and roles `employee`, `finance_approver`, and `finance_auditor`. Invoice:

```text
Invoice {
  id, tenantId, createdBy, status, amountMinorUnits,
  vendorName, vendorBankAccount, internalRiskFlags,
  approvalComments, auditEvents, version
}
```

Business requirements:

1. `employee` may view invoices **they created** in their tenant, containing only `id`, `status`, `amountMinorUnits`, and `vendorName`.
2. `finance_approver` may view `submitted` invoices in their tenant, adding `approvalComments`, yet may see `vendorBankAccount` only with valid MFA and a policy-permitted approval need.
3. `finance_auditor` may view minimized audit data, without default access to bank accounts or internal risk flags.
4. `voided` invoices must not be returned via regular APIs; historical lookup requires a dedicated endpoint/policy.
5. Lists, search, CSV, PDF, and GraphQL enforce equivalent object/field permissions, while bulk export requires an extra permission.

**Tasks:**

1. Build a **field catalog** and a `role × object-state × field × MFA` matrix.
2. Write `canReadInvoice` conditions including ownership, tenant, status, and membership.
3. Write a `projectInvoice` function returning a DTO via allowlist; no object spreading.
4. Distinguish **omitted fields**, **null fields**, **masked fields**, and computed fields per API contract.
5. Design a DB query for `employee` reading only permitted columns; explain why SQL projection alone cannot replace authorization.
6. List fields from the `vendor` relation needing separate policies, including nested address and banking fields.
7. Design how to block filtering/sorting by `vendorBankAccount` for unauthorized users.
8. Examine how shared caches, `ETag`/`304`, exports, signed URLs, and webhooks might leak data.
9. Propose an audit event **containing no secret values** and a review process for adding `taxIdentifier`.
10. Write at least 12 tests covering: cross-tenant, wrong owner, missing MFA, new field, nested, GraphQL fragment, CSV, stale response cache, and PIP timeout.

**Reference hints:** permission to read an invoice does not mean permission to know `vendorBankAccount`; `finance_approver@A` has no permissions on `B` invoices; `GET`, GraphQL, and CSV accesses must all protect data. Test not only that `amountMinorUnits` renders correctly, but also that **`vendorBankAccount` is absent in forbidden scenarios**.

## 24. Response field filtering implementation checklist

- [ ] Authenticate session and tenant before fetching protected information.
- [ ] Obtain valid final object-level `PERMIT` before constructing any response for an object.
- [ ] Maintain a field catalog with owner, sensitivity, purpose, required role/permission, and context.
- [ ] **Response DTOs use explicit allowlists**, never returning raw entities/ORM models.
- [ ] New fields are excluded by default until policy and contract are reviewed.
- [ ] Field-level policy is enforced on the server, never relying on UI or CSS.
- [ ] Object reads, nested relations, attachments, and derived fields all have proper scope/ACLs.
- [ ] `null`, omit, and masked values have clearly documented semantics in the API contract.
- [ ] Never treat `fields=*` or GraphQL selection sets as proof of permission.
- [ ] Lists/search/count/filter/sort do not leak unauthorized objects or fields via metadata.
- [ ] CSV/PDF/Excel/exports/webhooks/WebSockets/GraphQL/legacy APIs enforce equivalent policies.
- [ ] Caches are `private`/`no-store` or partitioned accurately by subject, tenant, resource, field set, and policy/context.
- [ ] `304` responses, ETags, and signed URLs do not extend or widen stale permissions.
- [ ] When policy/PIP/serializer errors occur, **never fall back to returning raw objects**.
- [ ] Audits log decision, policy version, and necessary field names without logging sensitive values.
- [ ] Tests verify **absence of forbidden fields in returned bytes**, including nested, derived, error, and side-effect cases.

## 25. Key takeaways

**Response field filtering is the enforcement layer for field-level authorization right at the boundary where data leaves the backend.** After verifying the subject and permission to read **the specific object** in the right tenant, the system constructs and returns **only the fields permitted by policy** based on role, action, resource state, ACL, and context such as MFA. **Explicit allowlists**, dedicated DTOs, controls on nested/derived data, and uniform policies across REST, GraphQL, lists, exports, events, and caches prevent secondary-path leaks. When permission data is missing or policy fails, **without a valid `PERMIT`, no data is disclosed**. What tests must prove is not only "users can view valid fields," but also that **no unauthorized field ever appears in real responses**.
