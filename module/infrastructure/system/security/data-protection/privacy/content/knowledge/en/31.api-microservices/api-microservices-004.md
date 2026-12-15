# Field-Level Authorization in APIs

## 1. Why Record-Level View Permission Is Not Enough

In a customer support application, an agent may be authorized to open a customer's profile to handle a request. However, a profile often contains fields with varying sensitivity levels: display name, order status, email, phone number, address, national ID, and internal notes. Being **allowed to view a profile** does not mean the agent needs to **view or modify every field** in that profile.

Suppose the API returns:

~~~json
{
  "id": "customer-42",
  "displayName": "Nguyen A",
  "orderStatus": "processing",
  "email": "a@example.test",
  "phone": "+84-900-123-456",
  "identityNumber": "012345678901",
  "internalRiskNote": "Manual review needed"
}
~~~

The screen displays only the name and order status, yet if the API sends email, phone number, ID number, and sensitive notes, the user can view them in the **Network tab**, application memory, browser extensions, or error logs. Using CSS to hide fields or stripping them in the UI after the API returns the data does not fix the fact that **the API already disclosed information beyond the permitted scope**.

**Field-level authorization** is the mechanism that decides **who may perform which operation on which data field, on which record, and in which context**. Decisions are enforced on the server/API side, before reading data to return or before accepting data modifications sent by the client.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, field-level access control is a concrete way to implement personal data protection principles: **purpose limitation, minimal collection and disclosure, Privacy by Design, sharing governance, transparency, retention and deletion, supporting data subject rights, and privacy impact assessment**.

### Learning Outcomes

After this lesson, learners will be able to:

- Distinguish endpoint, record, and field authorization; separate read permissions from write permissions.
- Model policies based on roles, ownership relationships, purposes, and contextual attributes.
- Apply **default deny** and field allowlists for read, write, export, and search APIs.
- Prevent excessive field exposure, mass assignment, broken object property level authorization, and leaks through derived data.
- Design anti-privilege-escalation API tests for REST, GraphQL, batch, and microservices.
- Record audit decisions without inadvertently copying personal data into logs.

## 2. Three Authorization Layers to Enforce

| Control Layer | Question | Example |
| --- | --- | --- |
| **Endpoint/action** | Is the caller allowed to invoke this operation? | Is the caller permitted to call the profile update API? |
| **Object/record-level** | Is the caller allowed to operate on this **specific record**? | Does the agent belong to the team assigned to the support ticket for customer 42? |
| **Field/property-level** | Which **specific fields** on that record may the caller read or modify? | Allowed to read masked phone number, but not identity number; allowed to edit support notes, not verification status |

Each layer solves a distinct problem. Merely having permission to call `GET /customers/:id` is not enough to read any record, and merely having permission to read a record is not enough to return every field.

In particular, separate four types of permissions:

1. **Read:** which values may be received—in full, masked, or status-only form?
2. **Write:** which fields may be modified, under what conditions and business workflows?
3. **Filter/sort/search:** which fields may be used in search criteria or sorting?
4. **Export/share/aggregate:** may that data be received through exports, reports, or aggregated results?

Someone prohibited from reading salary fields can still infer salary levels if an API permits **filtering by salary** and returns result counts. Therefore, sanitizing JSON responses alone is insufficient for all cases.

## 3. Concepts to Distinguish

### 3.1. Authentication and Authorization

**Authentication** identifies who the caller is: user, service, machine account, or background job. **Authorization** decides what actions that identity is permitted to perform in a specific context. A valid token only proves that the authentication mechanism accepted the identity/token scope; it does not automatically grant access to any sensitive field.

In microservices architectures, an API gateway may validate tokens, but the service owning the data still needs to make record- and field-level authorization decisions. Gateways typically lack full context regarding ownership, profile state, task assignments, or intended usage.

### 3.2. Data Masking, Redaction, and Field Authorization

| Technique | Goal | Relationship |
| --- | --- | --- |
| **Field authorization** | Decide whether a field may be accessed/modified | Policy decisions must be enforced server-side |
| **Masking** | Reduce granularity of a displayed value | Can be a policy outcome: only trailing digits allowed |
| **Redaction/omission** | Remove a field from returned data or exports | Enforcement method when read access is denied; avoid leaks from other fields |
| **Encryption** | Protect data at rest/in transit | Does not replace authorization; decrypted data still requires viewer checks |
| **Validation** | Check data types, formats, input bounds | Does not replace write permissions: a valid string may still be a field the caller cannot edit |

**Key point:** never rely on UI masking to enforce authorization. If permissions allow only a masked phone number, the API should return **maskedPhone** and omit the full **phone** field from that response.

### 3.3. Context and Purpose-Based Permissions

RBAC (role-based access) is often a starting point, yet roles alone can be too broad. For personal data, field-level decisions may also require:

- **Subject:** caller identity and permission groups.
- **Action:** read, update, reveal, export, filter, etc.
- **Resource:** the record and owning organization/tenant.
- **Field:** the field or field group being accessed.
- **Relationship:** is the user the profile owner, ticket assignee, or relevant team member?
- **Purpose/context:** what task the caller is handling, ticket status, verification state, risk level, grant duration.

ABAC (attribute-based) and ReBAC (relationship-based) models can support these conditions. A purpose merely self-declared by the client, such as sending `purpose=SUPPORT`, is **not enough to grant access**; the server must verify the action is tied to a valid task and approved policy.

## 4. Building a Field-Level Permission Matrix

Suppose a system has three groups: customers managing their own accounts, support agents assigned to tickets, and risk analysts. An **illustrative** policy:

| Customer Field | Account Owner | Support Agent With Valid Ticket | Risk Analyst |
| --- | --- | --- | --- |
| displayName | Read, edit with verification where needed | Read | Read |
| orderStatus | Read | Read | Read when relevant |
| maskedPhone | Read | Read | Read when relevant |
| Full phone | Read, edit via verification flow | View via separate request with purpose check | View only if strictly needed for task |
| identityNumber | Not returned via general profile API; separate workflow | Cannot read | Controlled view within approved workflow |
| internalRiskNote | Cannot read | Cannot read | Read/write per specialist responsibility |
| verificationStatus | Read | Read high-level status | Read; only authorized tasks may edit |
| role, tenantId, accountOwnerId | Cannot edit via general profile update | Cannot edit | Cannot edit via general API |

This matrix is solely an example of structuring policy; it does not assert every organization must grant these exact permissions. It must be tailored to processing purposes, applicable obligations, and risk assessments.

Design rules:

1. **Deny by default.** If no policy exists for a field, neither return it nor allow writes to it.
2. **Separate read/write/reveal/export.** Permission to read a field does not imply permission to modify or bulk-export it.
3. **Bind permissions to objects.** A support agent must not view unrelated customers simply by holding the support role.
4. **Scope by tenant.** Never trust a caller-supplied `tenantId` when determining scope; take the authenticated organization context.
5. **Return only what is needed.** Being authorized to view something does not mean every endpoint must return all data the actor is allowed to see.
6. **Never let the client choose the policy.** Final permissions and field projections must be computed server-side.

## 5. Designing Read APIs: Safe Field Selection at the Source

### 5.1. Response Allowlist Rule

A profile summary API for support might return:

~~~json
{
  "id": "customer-42",
  "displayName": "Nguyen A",
  "orderStatus": "processing",
  "maskedPhone": "•••• 3456"
}
~~~

Do not include email, raw phone number, ID number, or internal notes in the JSON and expect the UI to hide those properties.

When support has a task to verify a phone number, they can invoke a dedicated action:

~~~http
POST /api/customers/customer-42/phone-reveal
Content-Type: application/json

{"caseId":"case-811","purposeCode":"CUSTOMER_CALLBACK"}
~~~

This endpoint must **re-verify** permissions, the relationship between caller, ticket, and customer, ticket status, and allowed purpose; it returns the full number only when conditions are met. Rate limits, temporary display, limited auditing, and step-up authentication may be applied based on risk. Never use query strings containing phone numbers, tokens, or sensitive data.

### 5.2. Separating Internal Data Types and Response Types

TypeScript example (repository/policy functions are illustrative interfaces):

~~~ts
type CustomerRow = {
  id: string;
  tenantId: string;
  displayName: string;
  orderStatus: "processing" | "delivered";
  phone: string;
  email: string;
  identityNumber: string | null;
  internalRiskNote: string | null;
};

type Actor = {
  id: string;
  tenantId: string;
  role: "customer" | "support" | "risk";
};

type CustomerSummary = {
  id: string;
  displayName: string;
  orderStatus: string;
  maskedPhone?: string;
};

function maskPhone(phone: string): string {
  const digits = phone.replace(/\D/g, "");
  return digits.length > 4 ? "•••• " + digits.slice(-4) : "••••";
}

async function readCustomerSummary(
  actor: Actor,
  customerId: string
): Promise<CustomerSummary> {
  // Repository must enforce tenant binding in the query.
  const customer: CustomerRow | null =
    await customerRepo.findByTenantAndId(actor.tenantId, customerId);

  if (!customer || !(await policy.canReadCustomer(actor, customer))) {
    // May return 404 for both non-existent and unauthorized cases
    // to reduce record-existence enumeration.
    throw new NotFoundError();
  }

  const result: CustomerSummary = {
    id: customer.id,
    displayName: customer.displayName,
    orderStatus: customer.orderStatus
  };

  if (await policy.canReadField(actor, customer, "maskedPhone")) {
    result.maskedPhone = maskPhone(customer.phone);
  }
  return result; // Do not spread customer or serialize the full row.
}
~~~

Separating response types prevents accidentally serializing an ORM object containing every attribute to JSON. In particular, **never use** patterns like returning `customer` directly, `Object.assign(result, customer)`, or copying the entire object and deleting a few sensitive keys. Every new column added to a database schema can leak if the default return approach is "everything except a blocklist."

In real implementations, add **query-level projection** so unneeded fields are never loaded from the database. For `maskedPhone`, retrieve the raw field in a controlled manner to compute the mask, or store a masked value separately if design warrants. Protect memory, logs, tracing, and internal data paths as well.

### 5.3. Client-Requested Field Selection Is Not Authorization

An API may support a `fields` parameter:

~~~http
GET /api/customers/customer-42?fields=id,displayName,phone
~~~

Including `phone` in the request does not make it permissible. The server must intersect **client-requested fields**, **endpoint-supported fields**, and **policy-allowed fields**. For disallowed fields, reject the entire request or omit them per API contract; the key rule is never returning unauthorized values.

For nested objects, paths such as `addresses.home.line1`, `paymentMethods.cards`, or `familyMembers[].birthDate` must also be evaluated. Access to a parent object does not grant visibility into every child field.

## 6. Designing Write APIs: Preventing Mass Assignment

Unauthorized reads and **unauthorized writes** are two distinct flaw classes. For example, an endpoint `PATCH /users/me` takes an object and applies it straight to an entity:

~~~ts
// UNSAFE example
await userRepo.update(actor.id, request.body);
~~~

A caller could send:

~~~json
{
  "displayName": "Binh",
  "role": "admin",
  "tenantId": "other-tenant",
  "verificationStatus": "verified"
}
~~~

Even if the UI only has an input box for `displayName`, untrusted clients can modify the request. **Data type validation is not enough**: `role="admin"` is a valid string, yet it is not a writable field for this action.

### 6.1. Write via Action-Specific Allowlists

Example endpoint dedicated to updating display name:

~~~ts
type UpdateProfileInput = { displayName: string };

function parseUpdateProfile(body: unknown): UpdateProfileInput {
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    throw new BadRequestError("Invalid JSON object");
  }
  const obj = body as Record<string, unknown>;
  const keys = Object.keys(obj);
  if (keys.length !== 1 || keys[0] !== "displayName") {
    // Reject unknown fields instead of silently ignoring unauthorized changes.
    throw new BadRequestError("Unsupported field");
  }
  if (
    typeof obj.displayName !== "string" ||
    obj.displayName.trim().length < 1 ||
    obj.displayName.length > 100
  ) {
    throw new BadRequestError("Invalid displayName");
  }
  return { displayName: obj.displayName.trim() };
}

async function updateOwnDisplayName(
  actor: Actor,
  customerId: string,
  body: unknown
) {
  const input = parseUpdateProfile(body);
  const customer = await customerRepo.findByTenantAndId(
    actor.tenantId,
    customerId
  );

  if (!customer || !(await policy.canUpdateCustomer(actor, customer))) {
    throw new NotFoundError();
  }
  if (!(await policy.canWriteField(actor, customer, "displayName"))) {
    throw new ForbiddenError();
  }

  // Pass only allowed fields. Server never accepts role/tenantId from body.
  await customerRepo.updateDisplayName({
    tenantId: customer.tenantId,
    customerId: customer.id,
    displayName: input.displayName
  });
  return { success: true };
}
~~~

In production systems, write permissions should be bound to the updated record and re-checked right at the write boundary or transaction to mitigate race conditions if tenant/assignments change between check and commit. Also handle concurrency/versioning so one user does not overwrite another's newer change.

### 6.2. Easily Overlooked Write Paths

- **PUT/PATCH** with nested fields, JSON Patch paths, merge patches, and null properties.
- **GraphQL mutations** accepting input objects with more fields than the form displays.
- **Bulk updates** via CSV/imports or sync APIs, not only single-record update endpoints.
- **ORM binding** and serializers automatically picking up new fields after migrations.
- **Nested relationship updates** allowing child ID edits or ownership transfers.
- **Admin overrides** and internal support tools lacking contextual permission checks.

With JSON Patch, do not merely inspect field names in a flat JSON body; control every operation (`add`, `remove`, `replace`, `move`, `copy`, `test`), every target path, and the source path in `copy`/`move` operations. Paths can traverse arrays or nested objects. Unless the application genuinely needs flexible JSON Patch, dedicated endpoints with small schemas are easier to secure.

## 7. REST, GraphQL, and gRPC: Same Principles, Different Enforcement Points

| API Style | Typical Risk | Policy Enforcement Point |
| --- | --- | --- |
| REST | Returning full objects, uncontrolled `fields`, mass assignment | Handlers/services and response mappers, tenant-scoped object queries |
| GraphQL | Deep field selection, aliases, fragments, nested resolvers; overly broad mutation inputs | Resolver/field-level policy, DataLoader and service layer; prevent fetching via alternate query paths |
| gRPC | Messages containing sensitive fields, internal services bypassing the gateway | Interceptors paired with service method policies, safe protobuf response mapping |
| Event bus / webhook | Payloads automatically broadcast to many consumers | Minimal event schemas, pre-publish policy, consumer and purpose controls |
| Batch / export | A minor permission used to download thousands of records and fields | Record-set/field permissions, scopes, quotas, and separate approvals |

### 7.1. GraphQL: Resolvers Must Enforce Real Permissions

Example query:

~~~graphql
query {
  customer(id: "customer-42") {
    id
    displayName
    identityNumber
    orders {
      paymentMethod {
        cardholderName
      }
    }
  }
}
~~~

If the `customer` resolver checks only record read permission and the serializer exposes all attributes, GraphQL lets clients request fields absent from the web page. Permissions must be enforced in resolvers or a central policy layer for **identityNumber** and nested data. Never rely on the UI not issuing that query.

An explicit policy can do:

~~~ts
const resolvers = {
  Customer: {
    identityNumber: async (
      customer: CustomerRow,
      _args: unknown,
      context: { actor: Actor }
    ) => {
      if (!(await policy.canReadField(
        context.actor,
        customer,
        "identityNumber"
      ))) {
        // Choose null or GraphQL error per schema and public contract;
        // never return raw data when denied.
        return null;
      }
      return customer.identityNumber;
    }
  }
};
~~~

Returning `null` for a field can prevent clients from distinguishing "no data" from "unauthorized." Errors or status fields can be used per a safe contract, without revealing internal permission structures or object existence to unauthorized users.

### 7.2. gRPC and Inter-Service Calls

Internal calls are not automatically trustworthy just because they run on a private network or use mTLS. Verify **service identity**, on-behalf-of user rules, action, and the minimal data level the downstream service actually needs.

For instance, a notification service needing only a phone number to send a message can receive an authorized delivery job and a one-time secret reference instead of the full customer profile. A reporting service needing only aggregate values should not receive detailed identifier columns.

Never blindly trust client-sent headers like `X-User-Role` or `X-Tenant-Id`. Authorization context must come from a trusted mechanism with verified signatures/origin, scope, and expiration; consuming services must enforce checks appropriate to the data they own.

## 8. Central Policy and Enforcement Points

In microservices, each service may have multiple endpoints and models. If every controller writes ad-hoc `if role === "admin"` checks, permission drift quickly occurs. A sound architecture separates:

- **Policy Decision Point (PDP):** answers whether a subject, action, record, field, and context are permitted.
- **Policy Enforcement Point (PEP):** enforces blocking at the API handler, resolver, service, query, or event publisher.
- **Policy Information Point (PIP):** supplies trusted attributes such as roles, tenant, assignment relationships, ticket status, and account status.
- **Policy Administration:** manages, approves, tests, and versions rules.

~~~mermaid
flowchart TD
    U[User/client or service] --> G[Auth Gateway]
    G --> E[API / PEP]
    E --> P[PDP: subject + action + object + field + context]
    P --> I[PIP: role, tenant, assignment, purpose]
    P -->|Deny| D[Block unauthorized read/write]
    P -->|Permit| S[Service: restricted query/projection/update]
    S --> M[Map response via allowlist]
    M --> R[Return permitted data]
    E --> A[Audit decision, do not log sensitive values]
~~~

**The gateway is one control point, not the sole responsible party.** Data-owning services must defend against gateway bypasses, over-privileged internal callers, overly broad batch jobs, and services invoking endpoints under excessive roles.

Specifically, when policies change or staff permissions are revoked, decision caches must have appropriate TTLs/invalidation rules. For sensitive fields, never reuse decisions across different actors, records, tenants, actions, or purposes. Failures calling the PDP or inability to determine context must behave safely: **fail closed** on sensitive access decisions, with appropriate alerts and monitoring.

## 9. Leak Traps Even When Responses Are Filtered

| Leak Vector | Example | Mitigation |
| --- | --- | --- |
| **Filter/search** | Someone barred from reading salary probes varying `salaryMin` values to infer ranges | Authorize filter fields, limit queries, coarsen results, control statistics |
| **Sort/order** | Sorting a list by an internal field to infer relative ordering | Allow sorting only on an approved field allowlist |
| **Aggregate/count** | Counting records matching a rare medical condition | Block or bucket; evaluate k-anonymity/contextual inference risks |
| **Derived fields** | `riskScore`, segments, or labels indirectly revealing sensitive data | Treat derived data as fields needing authorization and assessment |
| **Errors** | Validation errors echoing `identityNumber` or confirming field existence | Minimal errors, never echo confidential data |
| **Logs/traces** | Middleware logging request bodies, JSON responses, and SQL params | Filter fields, mask properly, never log raw tokens/PII |
| **Caching/CDN** | Response with full `phone` gets cached and served to another account | Scope cache keys accurately or disable caching; consider `Cache-Control: private/no-store` |
| **Bulk/export/report** | UI hides fields, yet CSV, PDF, or emails export full records | Apply shared or stricter policies for exports |
| **Metadata/schema** | GraphQL introspection or errors exposing internal field names | Do not treat schema hiding as a security boundary; authorize resolvers |
| **Nested relations** | Allowed to view `order` yet receives `paymentMethod.billingAddress` | Check every sensitive relation/field in context |
| **Event/CDC** | API filters data, yet change-data-capture publishes full rows to the bus | Design minimal payloads and subscription/consumer permissions |

Hiding field names in documentation or GraphQL schemas does not replace authorization. Metadata harmless to one person can be sensitive to another; threat models must consider combined queries, frequency, and inference risks.

## 10. Purpose-Based Read/Write Permissions and Data Lifecycle

Field-level authorization is not solely for stopping attacks. It is an implementation of **privacy-by-default** across the full lifecycle:

1. **Purpose definition:** state clearly which business task requires each field. If only verifying customer status, return `verificationStatus` instead of `identityNumber`.
2. **Minimal collection and storage:** do not collect fields a service does not need; do not replicate full customer profiles across all microservices.
3. **Controlled sharing:** define schemas and policies per recipient, vendor, and consumer; block data outside the sharing purpose.
4. **Transparency:** inform subjects of data categories, usage purposes, access permissions, and sharing at an appropriate level; do not equate "not displayed" with "not processed."
5. **Retention:** field-level view permissions do not replace deletion schedules; sensitive data may still sit in DBs, backups, search indexes, logs, and archives.
6. **Data subject rights:** for valid access, rectification, or deletion requests, design dedicated controlled workflows rather than putting sensitive edits/deletions into general profile endpoints.
7. **Privacy impact assessment:** examine data scale, sensitivity, inference risks from derived data, internal access permissions, and impact if field-level policies fail.

For special administrative workflows or authorized investigations, design **break-glass** flows that are pre-approved, step-up authenticated, narrowly scoped, short-lived, and independently audited. Never turn break-glass into an everyday "superadmin" role accessing every field across routine APIs.

## 11. Audit Logging for Field-Level Decisions

Audit logs can record sensitive field reveals, denials, permission changes, and data exports. Yet logs themselves can leak personal data if they record raw bodies or field values.

Example event:

~~~json
{
  "eventType": "customer.field.reveal",
  "actorRef": "staff-182",
  "resourceRef": "customer-42",
  "fieldClass": "CONTACT_PHONE",
  "action": "reveal",
  "purposeCode": "SUPPORT_CASE",
  "outcome": "allowed",
  "caseRef": "case-811",
  "occurredAt": "2026-11-30T03:00:00Z"
}
~~~

**Never log full phone numbers, access tokens, or raw national IDs** in audit logs just to "keep evidence." The reference IDs in the example can still link to individuals and require protection via access controls, retention limits, sharing controls, and privacy rights handling.

Consider recording denial reasons at an appropriate policy-code level for internal investigations without exposing permission structures or object existence in client responses. For bulk downloads, record scope, volume, and approver without copying source data.

## 12. Testing Authorization: Actor × Action × Field Matrix

Do not test only the UI. Use standalone HTTP clients, GraphQL queries, or gRPC test clients to probe paths the UI does not directly invoke.

| Test Case | Expectation |
| --- | --- |
| Support agent with valid ticket calls GET customer | Returns only fields permitted for the purpose scope |
| Support agent calls GET unassigned customer | Appropriately denied; no data/record disclosure |
| Replace `customerId` with another tenant's profile | Inaccessible, even if ID is guessable |
| Add `fields=identityNumber` or select sensitive GraphQL field | Unauthorized field not returned |
| Filter/sort query by sensitive field | Rejected or constrained by policy |
| PUT/PATCH sends `role`, `tenantId`, `verificationStatus` | Rejected; those fields remain unchanged |
| JSON Patch `copy`/`move` from sensitive path | Cannot read or write via unauthorized paths |
| Nested fields and object arrays | All nested properties comply with policy |
| Internal service calls bypassing gateway | Downstream still enforces identity and field policies |
| Call CSV/PDF export API or webhook | No out-of-scope fields exported even if regular GET filters them |
| Permissions transferred mid-request or assignment removed | New requests denied; sensitive changes handled consistently |
| PDP timeout/stale cache | Fail closed for sensitive fields; appropriate alerting |
| Call API with different identity hitting same cache key | Does not receive previous caller's data |
| Validation errors, request logs, tracing | Do not reflect sensitive values or tokens |

### 12.1. Two-Way Testing

For every field, test both:

- **Negative tests:** an insufficiently privileged actor attempting to read, write, filter, sort, export, or select nested fields is blocked.
- **Positive tests:** an authorized actor can successfully perform the required operation and receives only the expected data. This catches overly strict policies that block business workflows.

For example, use a test dataset with three tenants, two support agents (one assigned, one unassigned), an owning customer, and a risk analyst. Test the same endpoint and field to verify decisions differ due to configured relationships/permissions, not hardcoded UI lists.

### 12.2. Testing Newly Added Schema Fields

This happens very often: a development team adds `passportScanUrl` or `riskFlag` to an entity, forgetting to add protection rules. If the API serializes the full entity, the new field leaks immediately.

Therefore, enforce **allowlist-based** response contract tests and schema/policy checks: new fields do not appear in existing APIs until assessed and added to policy. With auto-serialization or code generation, verify that exclusion of new fields actually works.

## 13. Practical Scenario: Customer Management Microservices

**Context:** a system has three services:

- Customer Service stores profiles, contacts, identity info, verification status.
- Support Service manages support tickets and agent assignments.
- Notification Service sends messages when tickets update.

Support agents are authorized to view tickets and open customer profiles. Initially, Support Service calls Customer Service to fetch a **CustomerFullProfile** object containing every attribute; the UI masks the ID number, yet internal responses and logs still record all data.

**Problems:**

1. Support Service has broader access than the business purpose warrants.
2. Agents unassigned to a ticket can swap `customerId` to view other profiles.
3. The PATCH endpoint uses object spread, allowing `verificationStatus` modification.
4. CSV exports from Support output full profiles.
5. Notification Service receives entire profiles on the message queue even though it only sends notifications.

**Improved design:**

1. Customer Service provides a dedicated **SupportCustomerSummary** contract containing only `id`, `displayName`, `orderStatus`, and `maskedPhone`.
2. Every request carries trusted caller identity and assignment context; Customer Service verifies tenant, record permissions, role, and field-level need. When verifying assignments from Support Service, the protocol avoids blindly trusting a client-supplied `caseId`.
3. Full contact details are accessed only via a separate reveal action with policy and auditing; clients never receive full profiles for a list table.
4. Update APIs use small DTOs and per-action allowlists, rejecting unexpected fields; changing `verificationStatus` goes through a dedicated workflow with separate permissions.
5. Exports apply an independent stricter policy with scope limits and bulk controls.
6. Notification Service receives notification jobs with minimal fields/appropriate authorization, never full copies of Customer.
7. The organization limits retention for logs, exports, and copies; users receive transparent notices and mechanisms to exercise subject rights under applicable rules.

**Self-assessment questions:**

- If an agent is allowed to view a masked phone number, may the API return the real number and let the frontend mask it? Why or why not?
- Does a customer-level read permission automatically imply permission to read `identityNumber`?
- A field is omitted from JSON responses yet filtering by ID number is still allowed: does risk remain?
- Is successful caller authentication at the gateway enough for an internal service to return all fields?
- A new health-data field is added to an entity. What design ensures existing APIs do not expose it by default?

## 14. Pre-Release Checklist

| Item | Pass Condition |
| --- | --- |
| Permission model | Actor/action/resource/field/purpose matrix exists and is business-approved |
| Default deny | Fields without policy cannot be read, written, filtered, exported, or reached via other paths |
| Object and tenant | Server verifies permission on specific records and tenants; never trusts client-declared IDs/permissions |
| Responses | Allowlist DTOs and projections, never return raw ORM objects; avoid sensitive data in nested relations |
| Inputs | Schema validation and write allowlists; handle JSON Patch, nested inputs, and mass assignment |
| Cross-service | Verify caller/service identity, on-behalf-of context, and permissions where data is owned |
| Cache | Never share responses/policy decisions across differing actors, tenants, or purposes |
| Search | Filter/sort/aggregate/derived fields do not become unauthorized inference channels |
| Audit | Log actions and outcomes, avoid logging sensitive values; define retention and log read permissions |
| Exceptions | Break-glass access is scoped, approved, time-limited, and audited |
| Testing | Positive and negative tests exist for REST, GraphQL/gRPC, bulk/export, and service-to-service |
| Privacy lifecycle | Purpose limits, sharing, notices, retention/deletion, and data subject rights reviewed |

## 15. Takeaways

- **Endpoint, record, and field access are three distinct layers.** Check the right layer, action, and context.
- **Read and write are independent permissions.** Never allow clients to modify arbitrary properties just because they can call an update API.
- **Deny by default, return via allowlists.** New database fields must never automatically appear in responses or become updatable.
- **Every data surface needs a policy.** REST, GraphQL, gRPC, batch, export, search, caches, events, and internal access can all expose sensitive fields.
- **Privacy by Design starts at the source:** minimize processed/shared data, enforce permissions server-side, audit minimally, retain/delete per purpose, and support data subject rights.
