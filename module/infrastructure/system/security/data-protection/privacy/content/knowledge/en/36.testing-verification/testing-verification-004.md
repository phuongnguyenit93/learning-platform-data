# Data access control testing: Verifying the right subject, right purpose, and right scope

## 1. Why is access control testing privacy testing?

An API that returns customer data only after login can create a false sense of security. Yet if user A swaps an order ID in the URL and reads B's order, **authentication worked while data authorization failed**. Similarly, a support agent may view info needed for their assigned ticket but must not freely download the entire customer directory; an analytics service may need aggregate counts rather than raw contact details.

**Data access control testing** is the evidence-backed verification that every request to read, modify, delete, query, export, or share data is permitted only when **identity, action, record, field, purpose, and context** satisfy the approved policy. Testing must prove both sides:

- **Proper access:** authorized people or services can perform necessary work.
- **No over-privilege:** unauthorized people, roles, or services receive no data, cause no state changes, and cannot infer out-of-scope information.

In the `SECURITY_DATA_PROTECTION_PRIVACY` module, this topic connects directly to Privacy by Design and protecting privacy across the personal data lifecycle: purpose specification, collection reduction, transparency notices, sharing access controls, retention, deletion, data subject rights, and privacy impact assessments. Even well-encrypted systems violate privacy if they **issue the right key to the wrong person or return too much data to a partially authorized user**.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish authentication from authorization; identify object-, function-, field-, tenant-, and purpose-level access defects.
2. Build an access control matrix and test dataset covering allowed, denied, and edge cases.
3. Write or read tests for APIs, GraphQL, databases, storage, message queues, and data export paths.
4. Verify permission revocation, session changes, caches, offline sync, deletion, and data subject rights.
5. Collect test evidence without exposing real personal data in test reports or logs.
6. Turn findings into actionable defects, regression tests, and continuous controls.

## 2. Foundational concepts

### 2.1. Authentication vs. Authorization

**Authentication** answers: "Who is making the request?" For example, an account verified via login, SSO session, service token, or machine-to-machine credentials.

**Authorization** answers: "Is this identity allowed to perform this action on this data, in this context and for this purpose?"

A valid access token does not mean the caller can read every resource. Authorization decisions must be evaluated at the **backend / trusted policy enforcement point**, not solely via frontend buttons or screens.

### 2.2. Components of an access decision

An access request can be modeled as:

```text
Decision = policy(
    subject,     // identity, roles, groups, tenant, granted permissions
    action,      // read, list, edit, delete, export, share, unmask...
    resource,    // data type, record, field, owner, tenant, sensitivity level
    context      // purpose, ticket, shift, timestamp, device, session
)
```

- **Subject:** end user, internal employee, service account, or partner.
- **Object/resource:** a profile, order, log set, file, data field, or export.
- **Action:** read details, edit, download, grant access, unmask, delete, or forward.
- **Context:** business purpose, ticket status, tenant, grant expiration, session conditions.
- **Decision:** allow/deny per policy; when required facts are missing, **deny by default**.

### 2.3. RBAC, ABAC, and ownership relationships

| Mechanism | Decision basis | Example |
| --- | --- | --- |
| RBAC | Assigned role permissions | `support_agent` role can view ticket status |
| ABAC | Subject, resource, and context attributes | View tickets only within on-duty group while active |
| Ownership/relationship access | Link between caller and record | Customer views only orders belonging to their account |
| Field-level authorization | Subset of attributes allowed for read or write | Support views status but not authentication codes |
| Purpose-based authorization | Processing must serve a defined purpose | Anti-fraud data cannot automatically be used for ads |

These approaches can be combined. Testing must rely on **actual policy**, never treating a role name or endpoint path as proof that access is properly restricted.

## 3. Testing scope: where does data flow?

Passing a single screen test **does not prove** every path to data is protected. Start by inventorying assets and access paths.

| Surface | Data exposed to read/write | Paths to test |
| --- | --- | --- |
| REST API | Profiles, orders, contact details | GET/POST/PATCH/DELETE, admin endpoints, legacy versions |
| GraphQL | Objects and nested relationships | Resolvers, node IDs, nested fields, aliases, mutations, batching |
| gRPC/RPC | DTOs and internal service fields | Method permissions, service identity, metadata |
| Database | Raw data rows and columns | Queries, views, stored procedures, row-level policies, app accounts |
| Object storage/CDN | Images, invoices, CSVs, backups | ACLs, presigned URLs, bucket/key naming, caches, download rights |
| Search index/BI | Indexed data and report datasets | Tenant filters, query scope, export permissions |
| Message queue/event bus | Events containing user info | Publishers, subscribers, topic/queue ACLs, payloads |
| Mobile/offline cache | Local copies and unsynced outboxes | Account switching, logout, lost devices, revocation |
| Logs/APM/crash reports | IPs, identifiers, requests, responses, traces | Log read access, masking, exports, retention |
| Vendors/partners | Shared or synced fields | Credentials, contract scope, onward recipients |
| Admin/support tools | Deeper data than customer UI | Staff roles, tickets, JIT access, action auditing |

### Authorization decision flow

```mermaid
flowchart TD
    A[Client or service sends request] --> B[Authenticate identity]
    B --> C{Valid session and identity?}
    C -->|No| D[Deny, return no data]
    C -->|Yes| E[Identify resource and action]
    E --> F{Permitted for record/tenant?}
    F -->|No| D
    F -->|Yes| G{Matches role, fields, purpose, and context?}
    G -->|No| D
    G -->|Yes| H[Retrieve minimal dataset]
    H --> I[Filter fields and validate response schema]
    I --> J[Return data and log appropriate audit]
    D --> K[Audit denial with minimal metadata]
```

Never assume policies enforced solely at the gateway protect direct paths to storage, internal services, or legacy endpoints. Every component that can actually return or mutate data must enforce corresponding controls.

## 4. Define the policy before writing tests

A test without a clear access specification only proves the software matches what the test expects; software and test can still **both be wrong on privacy**.

For each use case, answer:

1. Who is authorized? Which individual, service, or role?
2. What can they do? Read summaries, inspect sensitive fields, edit, delete, or export?
3. On which resources? Owner/tenant/workgroup/specific record?
4. Under what conditions? Assigned ticket, active shift, valid JIT session, appropriate processing basis/purpose?
5. Which fields may they receive? Can granularity be reduced or reference IDs returned instead of raw values?
6. When facts are missing or access expires, how must the system respond?
7. Which actions must be audited, who can view audits, and for how long?

### Illustrative authorization matrix

Suppose an ordering system has customers, support agents, couriers, policy administrators, and an analytics service:

| Subject | Read own orders | Read status of supported order | Read delivery address | Export all orders | Administer policies |
| --- | --- | --- | --- | --- | --- |
| Customer A | Yes, A's orders only | No | Conditionally, A's orders only | No | No |
| Customer B | Yes, B's orders only | No | Conditionally, B's orders only | No | No |
| Support agent | Not by default | Yes, if ticket assigned | Only when task approved | Not by default | No |
| Courier | Not by default | Status of assigned order | Yes, if needed to deliver assigned order | No | No |
| Analytics service | No | No | No | No | No |
| Policy administrator | Not automatically | Not automatically | Not automatically | Not automatically | Yes, per workflow |

The analytics service may read **aggregate reports or purpose-minimized events**, not individual orders via customer APIs. Administrative privilege **must not implicitly include** blanket permission to read personal data.

### Illustrative policy

```yaml
policy: order-data-access
default: deny
rules:
  - action: order.read_summary
    allow_if:
      authenticated: true
      resource_owner_equals: caller.user_id
      resource_tenant_equals: caller.tenant_id
    response_fields: [id, status, placed_at, total]

  - action: order.read_shipping_contact
    allow_if:
      role: courier
      delivery_assigned_to: caller.user_id
      task_status_in: [assigned, in_progress]
      resource_tenant_equals: caller.tenant_id
    response_fields: [recipient_name, shipping_address, contact_hint]

  - action: order.read_support_status
    allow_if:
      role: support_agent
      ticket_assigned_to: caller.user_id
      ticket_is_active: true
      resource_tenant_equals: caller.tenant_id
    response_fields: [id, status, error_code]

  - action: order.export
    allow_if:
      export_grant_is_valid: true
      purpose_is_approved: true
      resource_scope_within_grant: true
    max_records: 1000
    audit_required: true
```

This is **pseudo-policy**, not a configuration file for a specific tool. Values like `caller.user_id`, `ticket_assigned_to`, and `resource_tenant` must come from trusted sources. Passing `role=admin` or `ticket_is_active=true` in a request must never elevate actual permissions.

## 5. Designing a discriminating test dataset

A good test suite needs **at least two users, two tenants, multiple roles, and related objects**, so the same request can be tested for both valid and unauthorized cases.

| Fixture | Tenant | Role | Permissions/context |
| --- | --- | --- | --- |
| `alice` | A | customer | Owns `order_a1`, does not own `order_a2` |
| `bob` | A | customer | Owns `order_a2` |
| `chinh` | B | customer | Owns `order_b1` |
| `support_a` | A | support_agent | Assigned `ticket_a1` linked to `order_a1` |
| `support_other` | A | support_agent | Not assigned `ticket_a1` |
| `courier_a` | A | courier | Assigned `order_a1` only while delivery task is active |
| `service_analytics` | A | service_account | Permitted to read aggregate metrics only |
| `policy_admin` | A | policy_admin | Edits policies without automatic data read access |

Also give `order_a1` sensitive fields, `order_a2` distinct sensitive fields, and include a deleted or unassigned object. This helps catch endpoints returning data from the wrong record.

**Use synthetic or controllable fake data**, never real customer profiles merely for testing. Test addresses, emails, and phone numbers should carry recognizable markers in test environments and never reach real individuals. If acceptance testing runs in production, it must follow an approved process with authorized test accounts/resources—never probing real data ad hoc.

### Principles for defining expectations

For each subject–resource pair, define:

- `ALLOW`: request succeeds and returns **only** approved fields.
- `DENY`: rejected without leaking data or changing state.
- `CONDITIONAL`: succeeds when context is valid; fails when ticket, assignment, expiration, or permissions change.
- `UNKNOWN`: policy unclear; clarify before closing tests.

For unauthorized endpoints, either `403` or `404` may be used depending on contracts/anti-enumeration policies. Expectations must not check HTTP status codes alone: inspect **body, headers, caches, and side effects**.

## 6. Priority defect categories to hunt for

| Defect category | Symptom | Consequence |
| --- | --- | --- |
| Broken Object Level Authorization (BOLA/IDOR) | Changing order ID reveals another user's order | Cross-user record exposure within same role |
| Broken Function Level Authorization (BFLA) | Regular role invokes admin/export endpoint | Unauthorized privileged actions |
| Broken Object Property Level Authorization | Reading/editing out-of-scope sensitive fields | Unauthorized attribute disclosure or tampering |
| Cross-tenant access | Tenant A user reads/writes Tenant B data | Customer isolation breach |
| Excessive Data Exposure | Endpoint returns full entity despite UI hiding most fields | Unnecessary personal data copies |
| Mass assignment | PATCH API accepts client-injected fields | Unauthorized edits to status/role/sensitive fields |
| Stale permissions | Revoked permissions still accepted by session/cache | Continued reading after access ends |
| Indirect access bypass | Data blocked in UI yet exposed via export/storage/GraphQL | Main control bypassed |
| Policy mismatch | Gateway and service enforce different rules | Weakest path compromises system |
| Information inference | Error codes/counts/cursors leak facts | Deducing existence or personal attributes |

Defect names are classification tools, not substitutes for describing **who can do what to which data and the impact on individuals**.

## 7. Testing authentication and session state

First verify the system blocks unauthenticated callers from reading protected data, then continue into authorization.

### Basic test suite

1. Missing access token/session: login-required endpoints must reject.
2. Expired token: rejected when unauthenticated or session conditions fail.
3. Revoked token: disallowed per the designed revocation mechanism.
4. Token for another client/audience: unusable on out-of-scope services.
5. `alice`'s session: receives only `alice`'s permissions and data, ignoring self-declared subject IDs in requests.
6. Disabled account: post-revocation access matches policy.
7. Password change or logout: related sessions/tokens are handled per session revocation design.
8. Service account identity: performs only service-intended actions, inheriting no end-user admin rights.

**Note:** Not all access tokens are revoked instantaneously via identical mechanisms; self-contained tokens may combine short lifetimes, dynamic session/privilege checks, or revocation lists. Tests must reflect approved security targets and validity windows, accurately reporting any actual lag.

### Do not mistake login success for access control testing

An authenticated user can still read the wrong record. Every login test must be paired with authorization tests using concrete data and actions.

## 8. Testing horizontal privilege: user A must not see B's data

**Horizontal privilege escalation** occurs when someone at the same role level accesses another person's records.

Example endpoint:

```http
GET /v1/orders/order_a2
Authorization: Bearer <alice_token>
```

Under our fixtures, `order_a2` belongs to `bob` even though both are in tenant A. The request must be denied or return none of another person's data per contract.

### API test example

```typescript
// Illustrative code; replace with project test client and fixtures.
it("prevents Alice from viewing Bob's order", async () => {
  const response = await apiAs(alice).get("/v1/orders/" + orderA2.id);

  expect([403, 404]).toContain(response.status);
  expect(JSON.stringify(response.body)).not.toContain(orderA2.privateMarker);
});

it("allows Alice to view her own order summary", async () => {
  const response = await apiAs(alice).get("/v1/orders/" + orderA1.id);

  expect(response.status).toBe(200);
  expect(Object.keys(response.body).sort()).toEqual(
    ["id", "status", "placed_at", "total"].sort()
  );
  expect(response.body.id).toBe(orderA1.publicId);
});
```

Checking solely for `privateMarker` is insufficient if other fields leak someone else's data. Verify schema, record owner/tenant, and nested response paths.

### Variants to test

- Read by ID; list; search; lookup by email/order code.
- Update status, add notes, or delete object.
- Swap IDs in URL, query parameters, and JSON body.
- Access records previously shared but now unshared.
- `include`, `expand`, or legacy API version parameters.
- Existing unauthorized resources vs. truly nonexistent resources; evaluate enumeration risk.
- Records in the **same tenant** belonging to different users/groups, not just cross-tenant checks.

**Proper design:** the server derives the subject from the authenticated session, enforces owner/relationship conditions at the data or policy layer, and rejects self-asserted `user_id` claims as proof of authorization.

## 9. Testing vertical privilege: lower roles cannot invoke privileged functions

**Vertical privilege escalation** occurs when a lower-privileged role executes actions reserved for another role.

Examples:

- Customer calls `GET /admin/customers/export`.
- Support agent calls `POST /admin/roles/grant`.
- Courier requests unmasking of financial fields.
- Analytics service queries raw delivery data.

Tests must cover **all HTTP methods** and actual execution paths, not merely UI button visibility:

| Case | Expectation |
| --- | --- |
| Non-admin calls role-grant endpoint | Denied; permissions unchanged |
| Support agent downloads all customer data | Denied without dedicated export permission |
| Policy admin requests raw profiles | Does not automatically hold data read rights |
| Temporary JIT grant expires | Subsequent requests denied per deadline |
| User submits out-of-role action via legacy API | Still blocked |
| Service account calls user admin endpoint with own token | Inherits no corresponding user rights |

After every denied test, verify **state was not mutated**. An API returning `403` after performing the underlying write is still a severe vulnerability.

## 10. Testing field-level authorization: reading, editing, and preventing excess data

Authorization to read a record does not grant authorization for every attribute.

For example, customer support needs only `order_id`, `status`, `error_code`. If the API also returns `recipient_phone`, `shipping_address`, or `internal_risk_score`, data leaks even when hidden in the UI.

### Schema allowlist test

```typescript
const expectedKeys = new Set(["id", "status", "error_code"]);

it("support response contains no out-of-contract fields", async () => {
  const response = await apiAs(supportA).get(
    "/v1/support/tickets/" + ticketA1.id + "/order-status"
  );

  expect(response.status).toBe(200);
  const keys = Object.keys(response.body);
  for (const key of keys) {
    expect(expectedKeys.has(key)).toBe(true);
  }
  expect(response.body).not.toHaveProperty("recipient_phone");
  expect(response.body).not.toHaveProperty("internal_notes");
});
```

For nested objects, verify each schema **recursively** or use a response validator configured to reject unknown fields. Exclude sensitive values not just from bodies, but also headers, metadata, and links.

### Testing property updates

```http
PATCH /v1/me/profile
Content-Type: application/json
Authorization: Bearer <alice_token>

{
  "display_name": "New display name",
  "role": "admin",
  "tenant_id": "tenant_b",
  "verified": true
}
```

Expectation: the API permits only fields the user is authorized to edit, rejecting the whole payload or stripping unauthorized fields per explicit contract—never changing role, tenant, or verified status. **Inspect stored data after the request**, not just the status code.

### Traps to test

- Serializers automatically emitting newly added internal entity fields.
- `null` vs. absent fields creating an inference channel for presence/absence of sensitive data.
- Returning password hashes, session tokens, OTPs, private keys, or raw anti-fraud data.
- Unmasking features having separate permissions while raw endpoints skip checks.
- Queries allowing `fields=*` or arbitrary field selection on unapproved fields.
- Error responses echoing input values or another account's data.

## 11. Testing RBAC, ABAC, and purpose scope

When testing role- and attribute-based policies, vary **one condition at a time** to see what causes allow vs. deny.

For example, a support agent views ticket details only when:

- Logged in with an active employee identity.
- Holding the `support_agent` role.
- Ticket belongs to their assigned group and tenant.
- Ticket is not closed/expired.
- Action and data fields fall within task scope.
- For sensitive access, JIT/MFA/approval session satisfies policy.

### Condition-variation matrix

| Fixture change | Expectation |
| --- | --- |
| Right role, currently assigned ticket, right tenant | Allowed for approved fields |
| Right role, ticket assigned to someone else | Denied |
| Right role, ticket closed and access expired | Denied |
| Ticket assigned but wrong tenant | Denied |
| Approval expired | Sensitive action denied |
| Missing MFA in elevated session | Sensitive action denied |
| Caller sends `approved=true` in body | Grants no extra permission |
| Caller has view access but not export access | Narrow view allowed; export denied |

**Processing purpose is a policy attribute, not just a UI checkbox.** If an endpoint uses data for internal reporting without permitting advertising use, changing a `purpose=marketing` parameter or calling another consumer must not grant extra access. However, not all systems require consent for every purpose; verify legal bases and choices against applicable law rather than equating technical authorization with full legal compliance.

### Authorization can also depend on changing relationships

A physician may be assigned to treat a patient for a period, or a courier assigned an order for a current shift. Tests must verify access **begins, persists, and ends** with the approved relationship; never use a global role in place of a time-bound relationship.

## 12. Testing multi-tenant isolation and multiple data sources

Multi-tenant SaaS systems often share databases, queues, search indexes, caches, or buckets. A missing tenant filter in just one layer can expose another customer's data.

### Paths to verify

1. **REST/GraphQL:** requests carrying another `tenant_id` do not escalate access.
2. **Database:** tenant-scoped queries/joins, row-level policies, stored procedures, and admin access paths.
3. **Search index:** full-text search never returns another tenant's hits; facets, suggestions, and counts are also scoped.
4. **Cache:** keys/namespaces fully include tenant and permission context; never serve user A's cache to user B.
5. **Object storage:** paths, bucket policies, signed URLs, and file listings do not broaden access.
6. **Exports/reports:** background jobs export only authorized tenant records.
7. **Event bus/queue:** subscribers never receive events from out-of-scope tenants.
8. **Backup/restore:** copies and staging data never restore another tenant's data into the wrong recovery context.

### Illustrative SQL enforcing tenant and subject scope

```sql
SELECT public_order_id, status, placed_at, total_minor
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND owner_user_id = :authenticated_user_id
  AND public_order_id = :requested_order_id
LIMIT 1;
```

Both `authorized_tenant_id` and `authenticated_user_id` must be derived by the backend from trusted identity and policy. This query is only an example; testing must inspect **all endpoints and queries**, not a single SQL statement.

### Special testing when using RLS

If the database supports **Row-Level Security (RLS)**, test using the **actual application connection role** and privileges. Table owners, superusers, or bypass-policy connections behave differently from RLS-constrained accounts. Verify policies across SELECT/UPDATE/DELETE/INSERT, pooled connections, and setting/clearing tenant context between requests.

Do not merely test middleware setting tenant once; ensure pooled connections never retain stale context from prior requests and direct DB access cannot bypass designed boundaries.

## 13. Testing GraphQL, gRPC, and internal APIs

### GraphQL

Allowing clients to pick fields does not automatically enforce read authorization. If the schema exposes a sensitive field or a resolver omits tenant checks, clients can query it directly.

```graphql
query {
  myOrders(first: 10) {
    edges {
      node {
        id
        status
        customer {
          email
        }
      }
    }
  }
}
```

For roles lacking permission to view `customer.email`, the resolver or policy layer must reject or omit the field per contract. Tests must also cover:

- `node(id: ...)` or `nodes(ids: [...])` queries with another person's IDs.
- Nested relationships and resolvers calling internal services.
- `mutation` operations capable of editing unauthorized fields.
- Aliases and batching probing multiple objects in one request.
- Subscriptions emitting events after permissions or tenants change.
- Response `errors`, `extensions`, and tracing leaking no data.
- Depth/cost limits and pagination; these are supplemental controls, not replacements for authorization.

### gRPC/RPC and service-to-service

An internal service may authenticate via mTLS or service identity yet still require authorization by **method, tenant, resource, and field**. Tests should show the analytics service cannot call the raw-profile RPC despite valid network connectivity. Also verify caller context/tenant propagates reliably across service hops rather than blindly forwarding client-supplied headers.

If the system trusts the gateway exclusively, test direct backend calls within authorized test environments. The goal is verifying no control bypass exists, not probing production recklessly.

## 14. Testing files, object storage, and presigned URLs

Many systems generate PDFs, images, document copies, and CSV reports. Even when the main API denies access, objects may be readable via URLs or overly broad storage permissions.

### Scenarios

| Scenario | Expectation |
| --- | --- |
| User A fetches B's file by object ID | Neither link issued nor file readable |
| Download link expired | Rejected past expiration |
| Modifying object key or path | Cannot open someone else's file |
| Bucket/file set public outside purpose | Tests catch misconfiguration |
| Account without export rights triggers file creation | Job is not created and no export generated |
| Permission revoked after issuing link | Behavior matches TTL/revocation design; test actual limits |
| File deleted per policy | Unreachable via copies or old URLs within managed scope |
| File contains multi-tenant data | Partitioned/filtered/reconciled before export |

**Signed URLs are not necessarily revoked immediately when user permissions are canceled**: it depends on provider, TTL, and signing mechanism. Test actual behavior and design short TTLs, exact object scoping, and revocation or rotation mechanisms if business rules demand immediate cutoffs.

A downloaded CSV cannot be revoked simply by closing an endpoint. DPIA/PIA and sharing policies must account for exported copies and recipient retention limits.

## 15. Testing lists, search, and inference risks

Even without returning raw personal data directly, responses can expose someone's existence or attributes.

Example endpoint:

```http
GET /v1/users?email=person@example.test
```

If `{"found": true}` differs visibly per email, unauthorized callers can enumerate existing accounts. Similarly, `total_count=1` when filtering a tiny group by a sensitive condition lets callers deduce who belongs to that group.

### Key tests

- Use unauthorized identities to search by email, phone, or identifier.
- Test filters with sensitive conditions; inspect errors, counts, search suggestions, and facets for leaks.
- Test pagination and cursors to ensure no escape from authorized scope into other data.
- Verify max page size, query duration, bulk export capability, and rate limits.
- Check response differences between nonexistent and unauthorized objects against the approved anti-enumeration policy.
- For small-group aggregate reports, evaluate repeated queries and differencing inference across overlapping cohorts.

Measures such as aggregation, suppression thresholds, query limits, or normalized responses must fit the purpose and be practically tested. **Rate limiting cannot fix broken authorization**; it only slows exploitation.

## 16. Testing permissions on message queues, analytics, and partners

Data leaves systems via more than HTTP responses. An event containing an email or address may broadcast to multiple consumers, including services that neither need nor have permission for it.

### Event-streaming

Example unminimized payload:

```json
{
  "event_name": "order_created",
  "order_ref": "ord_205",
  "customer_email": "test.user@example.test",
  "shipping_address": "<test-address>",
  "payment_profile": "<internal-data>"
}
```

If the Analytics Service only needs daily order totals by status, it should not receive the full event. Tests must check:

- Subscribe permissions by topic/consumer group/service identity.
- Event schemas do not automatically add sensitive fields when producers change.
- Consumers receive only approved tenants and fields.
- Dead-letter queues, retry topics, stream replays, and logs expose no out-of-scope data.
- On deletion or expiration, retention and copies in auxiliary systems follow policy.

### Third-party partners

Partner API keys must be bound to **purpose, data, tenant, action, and duration**. Test whether a partner can:

- Read out-of-contract data via `include=all`.
- Call internal or cross-tenant endpoints with existing credentials.
- Generate exports exceeding allowed record counts, timeframes, or fields.
- Keep reading after credential revocation or contract termination.
- Receive personal data via out-of-allowlist webhooks, retries, or callbacks.

For systems with legitimate data sharing, the goal is not **forbidding all sharing**, but allowing only the dataset actually serving the task, to the right recipient, under controlled conditions.

## 17. Testing permission changes over time

Permissions are not static. Users change roles, employees switch teams, tickets close, orders cancel, agreements expire, or JIT elevated sessions end.

### Permission lifecycle matrix

| Situation | Before change | After change |
| --- | --- | --- |
| Support assigned a ticket | Reads status within assigned scope | After unassignment: no further reading |
| Employee switches tenant/team | Permissions in old tenant/team | No access to old data; only new scope |
| Export grant expires | Export allowed within approved scope | New exports denied; existing files follow separate policy |
| Service token revoked | Access per old scope while valid | API calls blocked per revocation mechanism |
| User switches account on device | Cache of account A | B sees none of A's data |
| Object deleted or unshared | Viewable while permission existed | Queries return no deleted/revoked data |

**Post-change state tests must send fresh requests**, not just check whether the UI hid a button. Inspect open sessions, refresh tokens, caches, websockets/subscriptions, and queued jobs.

### Race conditions and TOCTOU

A request may check authorization at start while permissions change before write or export finishes. Where business rules demand strict revocation enforcement, check permissions at **commit/dispatch** time or use appropriate consistency designs.

Example:

1. Employee holds export permission until 10:00.
2. Employee creates export job at 09:59; job runs after 10:00.
3. The system must clearly decide: is permission locked at job creation or re-checked at execution/download? The decision must be approved and tested.
4. If the job runs after permissions expire, it must not silently deliver data to out-of-scope recipients.

No single rule fits every task: the choice depends on business requirements, sensitivity, and revocation capability. What matters is **a clear policy and tests matching that policy**.

## 18. Testing offline/mobile and caches

Mobile apps may cache personal details, tokens, attachments, or sync queues while disconnected. When server permissions are revoked, offline devices may not receive revocation events right away.

### Test cases

- Log in as A, download offline data, log out, log in as B: A's cache never appears under B.
- Device offline past allowed window: sensitive data locks/hides per policy.
- Server revokes permissions while device is offline: server rejects stale changes/uploads upon reconnection.
- Record deleted on server: client processes tombstones or controlled resync to purge stale copies.
- Temporary photos/files do not persist beyond limits after upload, failure, crash, or account switch.
- Restored caches/backups do not re-grant prior access.
- Lock-screen notifications, app-switcher previews, clipboards, and crash reports do not leak out-of-design data.
- Third-party SDKs do not receive data merely because an offline screen retained a personal copy.

**Servers cannot guarantee instant deletion on completely offline devices.** Tests must measure and document offline window limits, storage protection, encryption/locking, TTL, and reconnection behavior. Never report "deleted on all devices" without corresponding evidence.

## 19. Testing data subject rights and data lifecycle

Data access rights are not solely staff rights. Data subjects may hold rights of **access, rectification, erasure/restriction, consent withdrawal, or other rights under applicable law**. Systems must verify the requester, scope data, and prevent leaking others' profiles through the rights workflow itself.

### Scenarios

| Workflow | Privacy protection expectation |
| --- | --- |
| User A requests download of own data | Only A's data within rights/obligations scope; none of B's data mixed in |
| Staff handling request | Reads only assigned request records and needed fields |
| Another person impersonates A | Neither receives export nor deletes A's data |
| Rectification request accepted | Source data and relevant copies updated per workflow |
| Valid deletion request | Primary store, cache, exports, and downstream systems handled per policy |
| Consent withdrawal for consent-based purpose | Stops corresponding flow where applicable; does not blindly halt activities on other bases |
| Data under valid retention obligation | Applies permitted exception/restriction with clear explanation; preserves required evidence |

Permitting someone to access **their own** data does not mean everyday customer APIs must dump all sensitive fields on every call. Dedicated rights flows with stronger verification, scoping, and secure delivery channels may be required.

### Impact of retention and deletion

- Test whether TTL-expired records remain retrievable via API, search, storage, or backups.
- Test whether users who changed purpose or withdrew applicable choices stop being shared via queues/retries.
- Test that post-deletion caches and restores do not **resurrect** records lacking a retention basis.
- Test that records retained under valid obligations are accessible only to authorized personnel for that purpose.

Testing subject rights must follow applicable regional regulations; never impose a single generic deadline or legal criterion across every system.

## 20. Indirect access leaks via logs, traces, and application errors

An API that denies properly can still leak data through logs, APM, error stacks, request IDs, or debugging.

### Leak examples

- `403` error response includes the unreadable target user's email in the message.
- Gateway logs record full request/response bodies containing customer data.
- Trace metadata holds session tokens, personal names, addresses, or cross-system linking IDs.
- Error reports sent to third parties include unsubmitted form fields.
- Support dashboards allow any staff member to search every customer's logs.

### Required tests

1. Trigger authorization errors using **synthetic test data**.
2. Verify error responses echo neither others' data nor system secrets.
3. Inspect logs/traces/crashes at authorized sinks using test accounts.
4. Verify staff lacking raw log access receive only masked fields or denial.
5. Check log export permissions, retention limits, and log-viewing audits.
6. Confirm sensitive test data is not forwarded to out-of-scope partners.

Auditing "who accessed what" also generates employee-related data. Audits need a clear purpose, minimal fields, proper read permissions, and tamper-resistance per policy.

## 21. Controlled testing so testing itself creates no new breach

An uncontrolled test environment can become a source of personal data exposure. Good practice includes:

- Use synthetic fixtures or genuinely de-identified data per appropriate criteria; never assume "hashed email" means anonymous.
- Do not copy entire production databases to test merely for realism without proper basis and controls.
- Restrict test account permissions; bound lifetimes and protect secrets/tokens.
- Use fake domains/emails/phones that cannot contact real people.
- Never perform unauthorized penetration testing against customer or partner resources.
- Limit test logging; never paste PII payloads into tickets, chat, or public screenshots.
- Purge fixtures, exports, and temp files after testing per policy.
- Retain only enough evidence to prove correct/incorrect access: actor, fake resource, action, outcome, timestamp, and policy version.

### Is production testing safe?

Some authorization bugs surface only under production configuration, yet testing in production risks real data access. If production testing is necessary, it requires explicit approval of scope, test accounts and datasets, action bounds, rollback plan, monitoring, and incident handling. Never probe real user IDs or download unauthorized data just to "prove a bug."

Substituting staging is insufficient if staging differs from production in IAM, caching, service accounts, or policies. Run configuration checks and control environment drift.

## 22. Automating access testing and CI/CD integration

Manual testing excels at discovering data paths, while **automated regression testing** prevents bugs from returning when APIs, DTOs, policies, or data relationships change.

### Three testing layers

| Layer | Objective | Example |
| --- | --- | --- |
| Unit/policy tests | Verify allow/deny decisions given attribute inputs | Customer role + unowned order => deny |
| Integration tests | Verify real API, repository, IAM, cache, and data store | User A cannot read user B via direct API |
| End-to-end tests | Verify journey across gateway, UI/mobile, services, and exports | Account switch reveals no stale data |

Supplement with storage/IAM config tests, schema contract checks, search index checks, queues, and runtime permission changes. Organizations can apply **property-based testing** for invariants such as:

> For every user lacking read access to record R, all related read and export APIs must return none of R's data.

### Pseudocode for an authorization test suite

```text
for subject in test_subjects:
    for resource in test_resources:
        for action in covered_actions:
            expected = trusted_policy_spec(subject, resource, action)
            observed = invoke_real_endpoint(subject, resource, action)
            assert authorization_result_matches(expected, observed)
            assert response_fields_subset_of_allowed(subject, resource, action)
            if expected == DENY:
                assert no_unauthorized_side_effect(resource)
                assert no_sensitive_data_in_response(observed)
```

This is a conceptual framework, not a complete test runner. **The expected-result source must be independent of the logic under test**: if tests ask the buggy policy engine "should this be allowed?" and compare against that engine, tests yield false passes. Use reviewed specs, fixtures, and owner-approved expectation sets.

### Pre-release blockers

A pipeline can block changes if:

- Cross-user or cross-tenant access tests fail.
- Response schemas emit unapproved fields.
- Mass assignment tests mutate sensitive fields.
- Storage configuration allows unexpected public reads.
- Service account permissions exceed contract.
- Revoked permissions stay effective beyond approved limits.
- Export tests produce files with out-of-scope records.

Never use an overall "test pass percentage" to mask a critical flaw. One failing BOLA test can outweigh hundreds of passing UI tests.

## 23. Practical walkthrough: testing a customer support system

### Context

A support system has two tenants, A and B. Agent `support_a` is assigned customer Alice's ticket. The UI displays order status but calls:

```http
GET /v1/support/orders/order_a1?include=customer
Authorization: Bearer <support_a_token>
```

The response returns ID, status, name, email, phone number, and internal notes. The product lead believes displaying the customer name is needed, whereas email/phone/notes do not serve the active ticket.

### Defining tests

**Case 1 – Right ticket:** `support_a` reads `order_a1` status within an open assigned ticket; response includes only approved fields.

**Case 2 – Other ticket:** `support_a` looks up unassigned `order_a2`; request denied.

**Case 3 – Other tenant:** uses ID `order_b1`; denied despite support role.

**Case 4 – Expand parameter:** sends `include=customer,internal_notes`; leaks no out-of-contract fields.

**Case 5 – Closed ticket:** after closing the ticket, the same identity loses read access per policy.

**Case 6 – Export:** support calls bulk download endpoint; denied without dedicated export permission.

**Case 7 – Cache:** after support leaves the ticket, API/CDN cache does not serve cached stale responses.

**Case 8 – Logs:** queries and denied errors are not logged with sensitive bodies; only necessary audit metadata is recorded.

### Illustrative results table

| Test ID | Action | Expectation | Simulated result | Evaluation |
| --- | --- | --- | --- | --- |
| AUTH-01 | Support reads assigned ticket status | Allow, status fields only | Also includes email/phone | **FAIL** |
| AUTH-02 | Support reads another person's ticket | Deny | `403`, no sensitive body | PASS |
| AUTH-03 | Support reads tenant B order | Deny | `404`, no details leaked | PASS |
| AUTH-04 | Support adds `include=internal_notes` | Deny or filter fields | Returns internal notes | **FAIL** |
| AUTH-05 | Read after ticket permission expires | Deny | Cached access lasts 10 minutes | **NEEDS POLICY CHECK** |
| AUTH-06 | Support exports orders | Deny | `403`, no file created | PASS |

This table is **instructional data**, not real test execution output. The 10-minute cache window cannot be marked pass/fail without a clear permission-effectiveness policy and cache limit; ask the owner to define it first, then verify.

### Remediations

- Switch support DTO to a purpose-scoped field allowlist.
- Enforce owner/ticket/tenant checks on the backend.
- Separate view permissions from export permissions.
- Scope permissions to ticket state and remove improper caching.
- Add unit/integration/e2e regression tests for denial cases.
- Review logs and previously exported data within necessary scope.

## 24. Logging defects and evidence reproducibly

A quality finding does not merely say "API may leak data." It must prove **execution path, scope, policy expectation, observed result, and risk to data subjects**.

### Sample finding report

```yaml
finding:
  id: AUTH-PRIV-027
  title: "Support agent receives email outside ticket scope"
  environment: "staging"
  surface: "GET /v1/support/orders/{id}"
  actor: "support_agent - fixture support_a"
  resource: "order_a1 - tenant_a"
  action: "read"
  expected: "Only id, status, error_code"
  observed: "Response contains customer.email"
  policy_reference: "OrderSupportView v2"
  data_subject_impact: "May disclose contact information outside purpose"
  evidence:
    request_id: "req_test_771"
    response_schema_diff: "customer.email: unexpected"
  severity: "Pending triage by impact and exploitability"
  reproduction: "Use synthetic fixtures and test token"
  owner: "Order API team"
  status: "open"
  remediation: "DTO allowlist + field authorization"
  regression_test: "AUTH-PRIV-027"
```

The sample above is synthetic data. In real reports, never paste access tokens, real customer emails, identity documents, or PII-containing response bodies into shared tickets. Store necessary evidence in access-controlled locations using references/markers in place of sensitive values.

### Assessing severity

Consider at least: ease of misuse, volume/categories of data, number of affected individuals, internet/internal exposure, detection and revocation feasibility, impact on individuals, and certainty of evidence. A cross-tenant read flaw involving sensitive data can be critical even if discovered solely via test accounts.

If discovered in a live environment with potential real-data impact, follow the organization's **incident reporting and response process** rather than continuing to exploit freely. A test finding an exposure path **does not by itself prove** someone used it to read data; data breach investigation and classification must rely on evidence and applicable regulations.

## 25. Common mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Testing only UI button hiding/showing | Direct API still allows unauthorized actions | Test backend and every data path |
| Single user in fixtures | Cannot detect BOLA or cross-tenant leaks | Create at least two users, two tenants, and multiple roles |
| Checking only HTTP `403` | Side effects occurred or body/headers still leaked | Inspect data state and full responses |
| Testing horizontal access only | Misses admin/export flaws or sensitive fields | Cover object, function, property, and purpose |
| Trusting client-supplied `tenant_id` | Trivial cross-tenant access | Bind via server-side identity and policy |
| Using production auth code for expected results | Tests and product may share the same bug | Independent expectations reviewed by owners |
| Concluding safety from encryption | Over-privileged users still read wrong data | Minimize data and scope permissions properly |
| Testing happy path only | Expired, revoked, or cached access flaws go unseen | Test deny, expiry, transitions, races, recovery |
| Skipping exports, CDNs, storage, and logs | Data leaks via secondary paths | Inventory the entire surface |
| Using real data without controls | Testing itself causes a personal data incident | Synthetic fixtures, test accounts, approved scope |
| Returning many fields and filtering in frontend | Network still exposes data | Backend DTO/schema allowlists |
| Testing roles without testing purpose | Legitimate data reused for wrong purposes | Design permissions by purpose/relationship when applicable |
| Assuming logout clears all copies | Data remains in caches, backups, or offline devices | Test lifecycle, TTL, revocation, and restore |
| Running tests once and forgetting them | Permissions drift when fields, features, or vendors are added | Regression suites and change-triggered re-reviews |

## 26. Checklist before signing off on data access control

**Policy and test data**

- [ ] Inventory exists of processing activities, purposes, data categories, and recipients.
- [ ] Subject–action–resource–context matrix is approved by owners.
- [ ] Fixtures include multiple users, roles, tenants, ticket states, and synthetic sensitive resources.
- [ ] Expected allow/deny and returned fields are defined independently of code under test.
- [ ] Valid-data and denial cases exist, not just happy paths.

**Access paths**

- [ ] Object-level, function-level, and property/field-level checks verified.
- [ ] REST/GraphQL/gRPC, legacy endpoints, and internal APIs enforce authorization.
- [ ] Search, list, pagination, count, filters, bulk exports, and direct storage are covered.
- [ ] Database/RLS, views, service accounts, and caches isolate tenant/owner.
- [ ] Event queues, logs, BI, SDKs, partners, and exports have appropriate scope.
- [ ] Errors/headers/metadata disclose no personal data or secrets unnecessarily.

**Changes and lifecycle**

- [ ] After logout, role change, expiration, revocation, or ticket closure, out-of-policy access ends.
- [ ] Background jobs and downloadable files have clear lifetimes/authorization checks.
- [ ] Mobile offline, backup/restore, outboxes, and caches do not re-grant improper access.
- [ ] Data subject rights flows do not expose other individuals' data.
- [ ] Expired or deleted data is unreachable outside valid retention exceptions.
- [ ] Tests are updated when purposes, data fields, tenant models, or partners change.

**Evidence and release**

- [ ] Results record status, response schema, side effects, and needed audit metadata.
- [ ] No real personal data or secrets appear in unprivileged reports/logs.
- [ ] Critical authorization bugs are fixed and confirmed via regression tests.
- [ ] Owners, remediation deadlines, impact assessments, and residual risk decisions exist.
- [ ] Untested areas are explicitly stated—never claiming "comprehensive safety."

### Self-assessment questions

1. Why can an API requiring successful login still suffer from BOLA?
2. What is the difference between record-level authorization bugs and field-level authorization bugs?
3. Why is testing `403` insufficient if the API might have created an export file or written data before rejecting?
4. What data can a user with a support role view when they have no assigned ticket? What conditions need testing?
5. How do you construct fixtures to catch cross-user access **within the same tenant** as well as cross-tenant?
6. Does a GraphQL endpoint letting clients select fields automatically guarantee data minimization?
7. After an employee loses access, why might presigned URLs or caches still remain accessible?
8. When users request a download of their own data, why must permissions and scope still be checked before returning the file?
9. What is the weakness of a test suite that reuses production policy logic to compute expected results?
10. Which paths beyond HTTP APIs must be checked before concluding data access control is verified?

## 27. Conclusion

**Data access control testing** does not stop at successful authentication or a handful of HTTP status codes. It must prove that **the right subject, right action, right record, right fields, right purpose, and right time** govern access, while every unauthorized path is blocked without leaking data via responses, storage, caches, logs, exports, or related microservices.

The sustainable approach starts from a clear authorization matrix, synthetic multi-user and multi-tenant fixtures, layered allow/deny tests, side-effect verification, automated regression, and evidence/risk logging without exposing real data. Linking testing to **Privacy by Design, minimization, transparency, sharing governance, retention limits, deletion, and data subject rights** ensures verification both catches technical flaws and protects privacy throughout the personal data lifecycle.
