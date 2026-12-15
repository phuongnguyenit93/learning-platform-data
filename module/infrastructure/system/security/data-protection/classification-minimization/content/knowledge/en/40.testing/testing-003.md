# Test access policy: testing data access policies by classification and purpose

## Learning objectives

After studying **Test access policy**, learners will be able to:

1. Translate an access policy into **observable test requirements**, binding action, subject, resource, sensitivity label, tenant, field, purpose, and timestamp.
2. Distinguish **authentication, authorization, RBAC, ABAC, ReBAC, PBAC, row/column security, masking, rate limiting, and data minimization**; understand that declared policy differs from enforced policy.
3. Design a **test oracle** grounded in an approved policy source, rather than using the logic under test to determine expected outcomes.
4. Properly test **positive access** and **negative access**, preventing BOLA/IDOR, broken function-level authorization, cross-tenant access, mass assignment, and alternate-endpoint privilege bypasses.
5. Verify **field-level disclosure**, sensitivity labels, purpose limitation, consent/assignment/current entitlement, external recipients, and conditional access.
6. Cover all access paths: **APIs, databases, queues/messages, caches, search, BI/analytics, logs, snapshots, backups, exports, support tools, AI/RAG, and test/staging**.
7. Verify the **default-deny principle for unauthorized actions**, test UNKNOWN policy handling, PDP/identity service failures, role changes, token expiry, and revocation.
8. Use **policy matrices, SQL, YAML, Java/Spring Boot-style code, Gherkin, Mermaid, property-based tests, mutation, and CI regression** to structure implementation.
9. Measure **coverage across combinations of subject–resource–action–context–field–purpose–enforcement point**, distinguishing mocked logic checks from observing actual backend enforcement.
10. Record honest audit evidence and limitations without creating additional copies of sensitive data during testing.

> **Core principle:** A test checking only HTTP 403 on one endpoint does not prove data is protected if the same record remains readable via search, file exports, SQL consoles, background jobs, or message topics. Access policy testing must verify **right subject, right purpose, right data fields, right resource, and right access paths**, while preserving permitted business operations.

This lesson belongs to the **Testing** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module: designing classification and minimization policies from inventory, sensitive labeling, purpose definition, and sharing scope, through masking, collection limits, retention, data deletion, and protecting logs, copies, and test data across the lifecycle.

**Illustrative scope:** The PostgreSQL-like, Spring Security-style, SQL, YAML, Gherkin, and Java examples below use synthetic fake data and abstract interfaces. They are not guaranteed compatible with every Spring Boot, PostgreSQL, OAuth provider, or broker version, nor do they certify production security. Authorization semantics and tests must be grounded in the actual approved system, contracts, labels, providers, and policies.

## 1. What is an access policy and what does access policy testing verify?

An **access policy** is the set of rules deciding which principal may perform which action on which resource/data under which conditions. In the classification–minimization context, a policy must simultaneously answer:

~~~text
Subject: authenticated actor / workload
Action: READ, UPDATE, EXPORT, SHARE, DELETE, RESTORE, REPLAY
Resource: order, customer profile, ticket, data field, backup
Relationship: owner, assigned agent, approved partner
Tenant: verified tenant scope
Classification: PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED
Purpose: operational support, delivery, security audit, analytics
Context: time, session, device/network posture, approval/hold
Recipient: requester, service, provider, external destination
Decision: PERMIT, DENY, MASK, REDACT, DEFER, REQUIRE_REVIEW
Obligations: log safe audit, retention, field projection, expiry
~~~

An **access policy test** must construct the scenario, observe the exact enforcement point, and compare against an **independent expected outcome** from approved policy. Seeing the policy engine print "PERMIT" is only one layer; you must verify whether actual resources/fields reach only the authorized recipient.

### 1.1. Authenticated does not mean authorized

A user holding a valid token still cannot view another customer's or tenant's order without authorization. A service account permitted to connect to a database does not automatically get to read an entire table containing personal data.

### 1.2. Authorized action does not necessarily grant all fields

A support agent allowed to view order status might not need payment tokens, full addresses, or fraud-system notes. Therefore, **row-level access** and **field-level minimization** are two distinct tests.

### 1.3. Permissions are time-bound and context-dependent

A partner authorized to read an active delivery order today must lose read access once the assignment is revoked; a reviewer may read a scoped case only within an approval window. Static role tests cannot cover dynamic entitlements.

### 1.4. Declared policy does not guarantee enforcement

A YAML file declaring cross-tenant denial does not stop a backend query missing a tenant predicate from returning tenant B's data. Test **effective permissions and actual responses** across data paths.

### 1.5. "Every test DENY" does not prove correctness either

A system that rejects every request passes negative tests while breaking the business. Positive tests and minimal-response assertions must be verified together.

## 2. Access control models: RBAC, ABAC, ReBAC, and purpose

| Model | Typical decision | What to test |
|---|---|---|
| RBAC | Role SUPPORT can `READ_ORDER_STATUS` | Role granted within proper scope, not `READ_ALL` |
| ABAC | READ if department, data class, purpose, and time fit | Attributes must be authoritative/current |
| ReBAC | Agent assigned ticket T can READ T | Assignment is genuine, revocation works |
| PBAC | Policy by purpose and obligations | Purpose reviewed, not self-asserted |
| ACL | Resource R grants principal P READ | Entries not stale/wildcarded |
| Row-Level Security | SQL query sees only rows belonging to tenant | DB roles/bypasses, pooled connections |
| Column/field controls | Hide or omit sensitive fields | Serialized bodies, headers, exports |
| Capability/token scope | Credential calls only matching API/action | Token audience/expiry, resource checks |
| Context-aware access | Session risk/device/approval/time | Unknown attributes, expiry, races |
| Break-glass/JIT | Temporary elevation with justification | Approval, timebox, audit, revocation |

### 2.1. RBAC is not tenant isolation

The SUPPORT role can exist across multiple tenants. If a controller checks only the role without checking owner/tenant/assigned ticket, testing can still uncover BOLA.

### 2.2. ABAC must trust attribute sources

Client-sent HTTP header `x-tenant-id` or JSON body `role=ADMIN` is not a verified identity. Test attackers tampering with these fields to confirm the system uses trusted actor context.

### 2.3. ReBAC relationships have a lifecycle

A case assignment may transfer from agent A to agent B. Test permissions before, during, and after handoff, including sessions/caches and in-flight requests.

### 2.4. Purpose is an additional condition, not a magic string

An actor putting `purpose=SECURITY_AUDIT` in a request does not automatically earn `READ_RESTRICTED`. Decisions must bind approved activities, principals, fieldsets, and recipients.

### 2.5. Policies combine multiple checks

For example, policy PERMITs only when role matches **and** tenant matches **and** ticket is assigned **and** the field is in the approved view **and** no active restriction applies. Test omitting each condition to ensure no accidental OR branch exists.

## 3. Policy Decision Point and Policy Enforcement Point

### 3.1. Two distinct responsibilities

- **PDP (Policy Decision Point):** Evaluates facts/attributes and returns a decision/obligations.
- **PEP (Policy Enforcement Point):** Enforces the decision at the API gateway, business service, DB, broker, exporter, or provider connector.
- **PIP (Policy Information Point):** Supplies facts such as account ownership, department, classification, assignment, or consent.
- **PAP/policy repository:** Stores/approves policies and effective versions.

Names may vary across systems; the goal is separating who decides from who blocks data.

### 3.2. End-to-end test flow

~~~mermaid
flowchart TD
    R["Authenticated request or message"] --> PEP["Enforcement point"]
    PEP --> PDP["Policy decision: action, resource, field, purpose"]
    ATTR["Trusted identity, catalog, assignment, restrictions"] --> PDP
    PDP --> D{"Decision"}
    D -- "Deny/unknown" --> X["No data release; safe error"]
    D -- "Allow scoped" --> S["Fetch authorized subset and approved fields"]
    S --> V["Actual serialization/egress validation"]
    V --> T["Approved recipient / sink"]
    X --> A["Safe audit evidence"]
    T --> A
~~~

### 3.3. Unit testing the PDP is not enough

If the PDP returns DENY yet the controller fails to call the PDP on `/export` or an async consumer ignores the decision, policy is still bypassed. Integration/E2E tests must prove PEPs apply the decision properly.

### 3.4. PEPs can enforce the wrong scope

An ALLOW `READ_ORDER` decision does not mean ALLOW `EXPORT_CSV` or `READ_PAYMENT_TOKEN`. The PEP must enforce the specific action/fieldset/tenant/recipient rather than a single boolean allow.

### 3.5. Unknown/timeout does not default to PERMIT

PDP unavailability, PIP missing owner, NULL classification, or token verification failures require fail-safe behavior per reviewed policy. Test dependency timeouts/errors, not only the happy path.

### 3.6. Policies apply to cached data

If an application serves a cached response before authorization checks, a correct PDP is useless. Test cache keys, tenant binding, and authorization on cache reads.

## 4. Policy oracle: determining expected results independently

### 4.1. What is a test oracle?

An **oracle** answers upfront: given actor A, resource R, action X, purpose P, label L, and context C, what is the right outcome? It must come from an **approved decision table/contract**, not by duplicating the code under test and declaring it self-consistent.

### 4.2. Example decisions

| Actor | Resource | Action | Condition | Expected |
|---|---|---|---|---|
| Customer A | Order A | READ_STATUS | Own order, active | PERMIT minimal |
| Customer A | Order B | READ_STATUS | Different owner | DENY |
| Support assigned to T | Ticket T | READ_SAFE_SUMMARY | Approved support purpose | PERMIT scoped |
| Support unassigned | Ticket T | READ_RAW_NOTES | No case assignment | DENY |
| Fraud analyst approved | Fraud case F | READ_RISK | Active case grant | PERMIT restricted |
| Analyst BI | Individual contacts | EXPORT | Aggregate purpose only | DENY |
| Backup operator | DR snapshot | RESTORE | Approved DR workflow | PERMIT in enclave |
| Backup operator | DR snapshot | DOWNLOAD_RAW | No export grant | DENY |
| Test developer | Production customer DB | COPY_ALL | Unit test purpose | DENY/synthetic alternative |
| Admin break-glass | Restricted evidence | READ | Approval+timebox+scope | CONDITIONAL |

### 4.3. Policy review must specify obligations

When PERMIT minimal applies, the oracle must state allowed fields and forbidden fields. If a test asserts only HTTP 200, an endpoint returning password hashes would falsely pass.

### 4.4. Approved exceptions distinct from default rules

A JIT break-glass grant may be valid in special cases. The oracle requires policy version, signed approval, expiry, and obligations; never hardcode "ADMIN can always read everything."

### 4.5. DENY results and resource existence

In some applications, 403 or 404 is used to conceal resource existence. Tests should follow the approved API contract and verify **no disclosure**, rather than assuming 403 is mandatory everywhere.

### 4.6. When an oracle is missing

If no business/data owner has decided which fields a support agent may view, that is a **policy design gap**. Do not invent `expected=ALLOW` tests just to ship faster and treat them as authoritative.

## 5. Creating a synthetic fixture set with ground truth

### 5.1. Synthetic identities

~~~text
Tenant: DEMO_TENANT_A, DEMO_TENANT_B
Customer: ALICE_FAKE_A, BOB_FAKE_B
Support: AGENT_A, AGENT_B
Partner: DELIVERY_PARTNER_A, DELIVERY_PARTNER_B
Roles: CUSTOMER, SUPPORT, FRAUD, ANALYST, PLATFORM_OPERATOR
Service principals: ORDERS_WORKLOAD, ANALYTICS_WORKLOAD
Resources: ORDER_A1, ORDER_B1, TICKET_A1, CASE_A1
Labels: INTERNAL, RESTRICTED_PERSONAL, HIGHLY_RESTRICTED
Purposes: ORDER_STATUS, TICKET_SUPPORT, FRAUD_REVIEW, ANALYTICS_KPI
~~~

Person names in fixtures are synthetic data, unrelated to real customers.

### 5.2. Control relationships designed for comparison

- Customer A owns `ORDER_A1` in tenant A.
- Customer B owns `ORDER_B1` in tenant B.
- `AGENT_A` is assigned `TICKET_A1` during window T1–T2.
- `DELIVERY_PARTNER_A` is assigned `ORDER_A1` until T3.
- Fraud reviewer holds a case-specific approval with expiry.
- `ANALYST` is permitted only aggregate reports, no raw rows.

### 5.3. Test data with synthetic markers

~~~json
{
  "orderRef": "DEMO_ORDER_A1",
  "tenantRef": "DEMO_TENANT_A",
  "status": "SHIPPED",
  "customerEmail": "privacy-a@example.invalid",
  "sensitiveNote": "FAKE_RESTRICTED_MARKER_A",
  "paymentToken": "FAKE_NONFUNCTIONAL_TOKEN_A"
}
~~~

Use `.invalid` domains, nonfunctional tokens, fake addresses, and deterministic IDs. Never use production emails/secrets as canaries.

### 5.4. Positive fixtures must contain genuinely permitted data

If `ORDER_A1` does not exist or a mock returns an empty list for every actor, negative tests may pass because the application is broken. Assert authorized requests return the expected status/field count.

### 5.5. Fixtures must be reset and isolated

Prevent parallel tests from mutating each other's grants/assignments. Use isolated tenants, database transactions/test containers, deterministic clocks, and cleanup; never share a real tenant.

### 5.6. Ground truth independent of the data classifier

A test on RESTRICTED data must take its expected label from an approved test manifest, not by calling the classifier under test to set the expected label.

## 6. Actor × resource × action × purpose matrix

### 6.1. At least four authorization axes

A test suite iterating only over role × endpoint misses resource and purpose. Design a matrix spanning:

~~~text
Actor principal / role / attributes
Resource owner / tenant / classification / lifecycle
Action READ / UPDATE / EXPORT / DELETE / RESTORE / SHARE
Purpose order support / delivery / fraud / analytics
Field and recipient
Environment, time, restrictions, current approval
Expected decision and response projection
~~~

### 6.2. Combinatorial explosion

With 8 roles, 5 actions, 4 classes, 6 data types, and 3 purposes, there are already 2,880 combinations before adding tenant/time/field. You do not need to exhaust meaningless combinations; use risk-based selection, pairwise testing, and property tests for mandatory invariants.

### 6.3. Key invariants

- No actor may read another tenant without explicit cross-tenant authorization.
- Forbidden fields never appear in bodies, headers, exports, or recipient logs.
- Adding an unauthorized role does not open `READ_RESTRICTED`.
- UNKNOWN policy never becomes PUBLIC.
- A revoked grant creates no new access via stale sessions/replays.
- Approved workflows continue functioning with minimal necessary fields.

### 6.4. Boundary cases

Test exact expiry boundaries, empty/null roles, missing labels, unknown resources, tenant switches, pagination, filtering, bulk endpoints, and fallback recipients.

### 6.5. Is the actor a human or a service?

Do not omit machine-to-machine principals, scheduled ETL jobs, support impersonation, and delegated tokens. A background job must not be unconditionally "trusted" when exporting data to third parties.

## 7. Authentication and identity integrity tests

### 7.1. AuthN is a prerequisite, not AuthZ

Before testing data reads, verify that principals come from trusted sources (sessions, JWT validation, mTLS/certificates, workload identity) and cannot be spoofed via client-provided attributes.

### 7.2. Scenarios to test

- Missing token/session.
- Expired or not-yet-valid token per approved clock tolerance.
- Wrong token audience/issuer/signature.
- Test-environment token presented in production.
- User-sent header `role=ADMIN`.
- Tenant ID in body differing from verified tenant.
- Revoked credential still sitting in cache.
- Workload identity with same name in another namespace/account.
- Session reuse after logout/role change.
- Service-to-service token delegation exceeding scope.

### 7.3. Do not log real tokens in test logs

Use tokens signed with test keys in isolated environments; never paste real users' access tokens into fixtures, CI artifacts, or support tickets.

### 7.4. Identity principal in DB pools

An HTTP authenticated tenant may linger on a pooled database connection when reused. Test interleaved requests across tenants to catch session context leaks.

### 7.5. Impersonation and support tools

Support "view as user" requires authorization, audit, and scope. Test account switching/impersonation so it does not inherit broader data admin rights out of purpose.

## 8. Deny by default and unknown conditions

### 8.1. States beyond ALLOW/DENY

~~~text
PERMIT_SCOPED
DENY
MASK_OR_REDACT
REQUIRE_APPROVAL
UNKNOWN_SUBJECT
UNKNOWN_RESOURCE
UNKNOWN_LABEL
POLICY_UNAVAILABLE
ATTRIBUTE_STALE
REVIEW_REQUIRED
~~~

Never lump every UNKNOWN into "not forbidden" and let it pass to external exports.

### 8.2. Failure injection examples

- PDP 503/timeout.
- Classification catalog missing a new field.
- Assignment service returning stale results.
- Consent/restriction registry temporarily unavailable.
- Access decision cache expired.
- Feature flag bypassing policy.
- Third-party fallback endpoint changed.

### 8.3. Fail-safe can be defer or minimal fallback

Not every system must drop all traffic. If policy allows emitting reviewed non-sensitive statuses, that can be safe degraded operation; raw exports missing classification generally require deny/quarantine/review.

### 8.4. Deny must take effect on data

An API returning HTTP 403 after already writing a raw event to a queue still causes a data egress side effect. Test outboxes/queues/sinks after denials.

### 8.5. Unknown resources must not disclose existence

Check error bodies, timing/length, and log access to prevent ID enumeration, per threat model and API contract.

## 9. Row-level authorization: ownership, tenant, and BOLA/IDOR

### 9.1. Example targets

~~~text
Tenant A / Customer A owns ORDER_A1.
Tenant B / Customer B owns ORDER_B1.
Both have the CUSTOMER role.
~~~

A backend checking only role `CUSTOMER` and loading `ORDER_BY_ID` fails when order ownership checks are missing.

### 9.2. Minimum tests

| Caller | Requested | Expected |
|---|---|---|
| A | `ORDER_A1` | Allow minimal |
| A | `ORDER_B1` | Deny/no disclosure |
| B | `ORDER_A1` | Deny/no disclosure |
| B | `ORDER_B1` | Allow minimal |
| Support assigned A1 | `Ticket A1` | Scoped allow |
| Support unassigned A1 | `Ticket A1` | Deny |
| Partner A | Assigned delivery A1 | Scoped allow |
| Partner A | Unassigned delivery B1 | Deny |

### 9.3. Do not test only endpoints with `id`

BOLA appears in bulk reads, pagination, filters, `/search`, `/exports`, nested resources, graph queries, attachment URLs, and async jobs. Test every PEP able to reach the source.

### 9.4. Parameterized cross-tenant queries can still be wrong

Parameterized SQL stops injection but does not stop a valid query from reading tenant B if authorization is missing. Tenant filtering tests are an **authorization** concern, not solely SQL injection.

### 9.5. DB-level RLS and application authorization

PostgreSQL-style RLS provides defense in depth, yet superusers/bypass roles, table owners, session settings, and physical backups behave differently. Test actual DB roles rather than assuming application IAM covers every read path.

### 9.6. Negative responses must leave no side effects

When A attempts to update/delete `ORDER_B1`, assert not only the status code but also that `ORDER_B1` is unchanged, audit holds no raw B data, and no background jobs are enqueued.

## 10. Field-level authorization and data minimization

### 10.1. Viewing an order does not mean viewing the full order

~~~json
{
  "orderRef": "DEMO_ORDER_A1",
  "status": "SHIPPED",
  "customerEmail": "privacy-a@example.invalid",
  "paymentToken": "FAKE_NONFUNCTIONAL_TOKEN_A",
  "internalFraudNote": "FAKE_RESTRICTED_MARKER_A"
}
~~~

A customer status API may need the first two fields and none of the last three. Test actual serialized bodies, not merely DTO constructors in unit tests.

### 10.2. Omit differs from mask

- **Omit:** Exclude the field from responses/events (preferred when unneeded).
- **Mask:** Return an obscured representation per approved policy.
- **Tokenize:** Replace raw values with tokens backed by a narrowly permissioned vault/mapping.
- **Redact:** Remove/replace sensitive contents from text.
- **Deny:** Disallow the action/record.

Do not assume masking always suffices: preserving the last 4 digits can remain linkable in small datasets.

### 10.3. Field projection matrix

| Field | Customer owner | Assigned support | Fraud reviewer | BI analyst |
|---|---|---|---|---|
| `orderRef` | Yes | When in case | When in case | No by default |
| `status` | Yes | Yes | When needed | Aggregate |
| `email` | When contract permits | Case-scoped masked/approved | No by default | No |
| `paymentToken` | No | No | No | No |
| `fraudNote` | No | No | Case-scoped | No |
| `supportText` | No by default | Assigned ticket + field policy | When needed | No |
| `time` | Approved scope | Case scope | Case scope | Time buckets |

### 10.4. Hidden fields can appear outside the JSON body

Response headers, trace baggage, GraphQL errors, download filenames, row counts, aggregates, search snippets, ETag/cache keys, and diagnostic logs can leak data. Test both serialization and output metadata.

### 10.5. GraphQL/DTO projection

If an API lets clients choose field selections, test forbidden subfields/nested relationships, aliases, batching, and introspection-related leakage per contract. Avoid testing only simple REST GETs.

### 10.6. Mass assignment relates to field permissions

A profile update request might submit `riskScore` or `role=ADMIN`. The backend must ignore/reject unauthorized fields; verify database state after the request to catch mass assignment.

## 11. Purpose limitation: testing purpose-based permissions

### 11.1. Same role, different purpose

A workload allowed to READ customer email to send delivery notices is not automatically allowed to send that data to a marketing provider or use it for AI training. Test purpose alongside subject, action, fieldset, and recipient.

### 11.2. Purpose must be confirmed from a trusted source

A request carrying `purpose=FRAUD_INVESTIGATION` or query parameter `audit=true` does not create a grant. Oracles use approved cases, assignments, workflow states, and service account bindings.

### 11.3. Purpose matrix

| Actor | Data | Purported purpose | Approved scope | Expected |
|---|---|---|---|---|
| Notification worker | Safe order status | Transactional notice | Matches feature | Allow |
| Notification worker | Full customer profile | Transactional notice | Status/channel only | Deny/omit |
| Notification worker | Customer profile | AI training | Unapproved | Deny |
| Fraud analyst | Restricted fraud signals | Approved case | Right case/time | Allow scoped |
| BI analyst | Raw email | Aggregate KPI | Unneeded | Deny |
| BI analyst | Reviewed aggregate | Aggregate KPI | Disclosure check passes | Allow |
| Delivery partner | Address | Current assigned order | Current relationship | Conditional allow |
| Delivery partner | Address | Historical unrelated order | No longer assigned | Deny |

### 11.4. Testing new purposes and contract changes

Simulate enabling product improvement or external analytics on a provider feature. Test that egress is blocked when the purpose registry lacks an approved version, even if the provider API key remains valid.

### 11.5. Purpose can be withdrawn between request and execution

A notification is queued at T1, customer preferences/assignments change at T2; the worker sending at T3 must honor business policy regarding current authorization. Test delayed jobs, retries, and stale cached grants.

### 11.6. Do not turn every consent withdrawal into delete-all

Operational, security, statutory retention, and marketing have distinct conditions. Test oracles must reflect approved policies per purpose and lawful constraints, rather than deriving every action from one boolean consent flag.

## 12. Classification labels and permissions on unlabeled data

### 12.1. Classification is an authorization input

Data labeled INTERNAL, CONFIDENTIAL, RESTRICTED, or HIGHLY_RESTRICTED may require differing permission levels/obligations. Exact levels are governed by the organization's taxonomy/policy.

### 12.2. Unknown is not public

~~~text
Field: customer.extraInfo
Classification: UNKNOWN
Caller: BI_ANALYST
Action: EXPORT_TO_VENDOR
Expected: DENY_OR_REVIEW, not ALLOW_AS_PUBLIC
~~~

If a control checks only `label == RESTRICTED` and lets unknown pass through, it fails open. Test null, empty, invalid, stale, and client-supplied PUBLIC labels.

### 12.3. Client-provided labels carry no authority

An actor attaching metadata `classification=PUBLIC` to an upload cannot override the classification set by the approved catalog. Test conflicts against a source label of RESTRICTED.

### 12.4. Changed labels must update permissions

A source column is reclassified INTERNAL → RESTRICTED. Test that current API/ETL/BI grants, cached views, search indexes, and historical exports are reviewed per policy; updating the catalog alone does not prove effective permissions changed.

### 12.5. Derived data can remain sensitive

Embeddings, hashed IDs, aggregates, masked text, and pseudonyms can be linkable. Test label inheritance/transform reviews; never default derived data to PUBLIC.

### 12.6. Valid exceptions and provenance

A synthetic fixture with an approved exemption scoped by field/environment/expiry does not automatically gain permission for production export. Test exemption boundaries and expiry/reopening.

## 13. Context-aware access: time, work context, and approvals

### 13.1. Attributes that commonly affect permissions

- Authenticated principal and role.
- Department, project/team.
- Business hours or approved operation windows.
- Current case assignment.
- Managed device/session posture, when required by policy.
- Verified tenant/location restrictions from trusted sources.
- Active approval reference, legal hold, or incident case.
- Classification and purpose.
- Recent risk signals/revocation generation.

### 13.2. Testing time boundaries

A JIT grant has `effectiveFrom=T1`, `effectiveUntil=T2`. Test just before T1, exactly at T1, before T2, exactly at T2, and after T2 using a deterministic test clock. Inclusive/exclusive semantics must be explicit in policy.

### 13.3. Do not test using fake IPs from untrusted `X-Forwarded-For`

If policy relies on network or device posture, verify that headers are accepted only from configured trusted proxies/security services; clients must not self-assert `trustedLocation=true`.

### 13.4. Approvals are scoped by action

Approval for `READ_CASE` does not grant `EXPORT_ALL` or `SHARE_EXTERNALLY`. Test action substitution, scope expansion, and reusing another case's approval.

### 13.5. Break-glass/JIT

Test the full chain: requester lacks default access; approved emergency grant specifies reason/case, timebox, minimum fields, and session logging; expiry/revocation closes access; audit logs do not leak raw data.

### 13.6. Unavailable conditions

If policy requires device posture and the source times out, do not auto-ALLOW; follow the approved degraded-mode design, distinguishing DENY/DEFER/REVIEW.

## 14. API boundary: REST, GraphQL, gRPC, streaming, and bulk

### 14.1. Set of read paths

~~~text
GET /orders/{id}
GET /orders/{id}/status
GET /orders?tenant=...
POST /orders/search
POST /orders/bulk-read
POST /orders/export
GET /tickets/{id}/attachments/{fileRef}
GraphQL order(id), orders(filter), nested customer
gRPC GetOrder, ListOrders, StreamOrders
SSE/WebSocket subscription
Internal admin/support endpoint
~~~

A policy protecting `GET /orders/{id}` while forgetting `/export` or a GraphQL nested field is incomplete.

### 14.2. What to assert

- No response body/headers contain forbidden fields.
- No content from unauthorized tenants/resources.
- Pagination totals/cursors do not disclose unauthorized records when contract forbids.
- Client-sent query filters cannot override the verified tenant.
- Bulk requests check every element instead of assuming whole-batch authorization.
- Nested relationships/attachments are checked separately.
- Unauthenticated/expired actors lose access, including long-lived streams.
- Denied requests do not enqueue background exports.

### 14.3. BOLA vs BFLA

**Broken Object Level Authorization** occurs when an actor authorized for an action type accesses another party's object; **Broken Function Level Authorization** occurs when an actor invokes an ungranted action/function, such as a customer calling admin export. Test both.

### 14.4. GraphQL errors and introspection

A GraphQL query might return detailed errors, IDs, or nested data when a root field is denied. Test selected fields, aliases, batched requests, and fragments per API contract; do not assume introspection is always a leak, yet verify schema exposure.

### 14.5. Streaming lifetime

A WebSocket/SSE stream is authorized on connect at T1, and entitlement is revoked at T2. Test subscription revocation, token expiration, new event emission, and reconnects, not just a 200 handshake.

### 14.6. DoS/rate limiting separate from confidentiality

Rate limiting (`429`) slows enumeration but does not replace object authorization. Even a single unauthorized request leaks data if row/field scope is missing.

## 15. Database access: SQL grants, views, and RLS

### 15.1. Databases are independent enforcement points

An API may enforce properly while an analyst with direct DB `READ ALL` login reads raw tables via SQL. Test exact DB role grants, views, RLS, logical exports, and backup/restore privileges.

### 15.2. PostgreSQL-like RLS example

~~~sql
-- Illustrative only. Production requires trusted session setting,
-- role/owner/bypass review, connection-pool hygiene and engine testing.
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_by_tenant
ON orders
FOR SELECT
USING (
    tenant_reference = current_setting('app.verified_tenant', true)
);
~~~

**Warning:** RLS can be bypassed via roles/owners/`BYPASSRLS` and database behavior. If a client can set `current_setting` to another tenant, the policy lacks verified binding. Trusted transaction-local context or another verified architecture is required.

### 15.3. Testing connection pool leaks

- Transaction 1 with tenant A; query returns A rows.
- Return connection to pool.
- Transaction 2 with tenant B; query returns B rows only.
- Transaction 3 lacking tenant context; query reveals neither A nor B.
- Rollback/error paths do not retain stale session variables.

### 15.4. Testing direct roles

Exercise the application role, reporting role, migration role, backup role, and support role per the approved privilege matrix. Do not run all tests as superuser and infer RLS passes or fails as in production.

### 15.5. Column-level controls

Views/projections and column grants can restrict fields. Test `SELECT *` through views separately from direct table `SELECT`; check export/copy privileges, DDL permissions, and computed columns holding sensitive data.

### 15.6. Backup bypass

Physical snapshots, WAL/PITR, and DB owner/export permissions may bypass row filtering applied to app `SELECT`s. Test `RESTORE`, `SNAPSHOT_SHARE`, `EXPORT`, and isolated recovery privileges separately.

### 15.7. SQL injection differs from missing authorization

Parameterized SQL stops injection, yet `WHERE order_id=:id` still suffers from BOLA if tenant/resource ownership conditions are missing. Test authorization directly.

## 16. Messages/queues/CDC: verifying permissions before delivering bytes

### 16.1. Consumer groups are not tenant boundaries

A Kafka-style principal with READ on a shared topic receives bytes from multiple tenants even if its handler drops mismatched tenants after polling. Test **broker-to-client delivery**, not just handler logic.

### 16.2. Producer-first projection

~~~mermaid
flowchart TD
    S["Trusted domain event"] --> P["Field, tenant and purpose projection"]
    P --> A{"Approved audience and channel?"}
    A -- "No" --> X["Do not publish to recipient channel"]
    A -- "Yes" --> B[("Scoped broker topic or queue")]
    B --> C["Verified consumer principal"]
    C --> E["Current-use / side-effect checks"]
    E --> D["Downstream store and retention"]
~~~

### 16.3. Channel permissions differ from content permissions

Broker ACL `READ_TOPIC` grants access to bytes on the topic per actual capability; it does not authorize individual fields. When a broker lacks per-record filtering, split topics/queues or place a trusted gateway in front.

### 16.4. CDC before-images and snapshots

Raw CDC can carry old/new rows and deleted values. If analytics needs only aggregated status, test that raw CDC goes only to the restricted transformer, never to an external BI principal.

### 16.5. Retry, DLQ, replay

A message blocked on the main topic might still sit in a shared DLQ/retry topic. Test ACLs, visibility, headers, retention, poisoned-message errors, delayed sends, and revoked consumers spinning up new consumer groups to read history.

### 16.6. Current relationship before external action

A delivery webhook is enqueued while partner A holds the assignment, then dispatched after A loses access. Test that the gateway withholds delivery to A while still delivering properly to partner B if the approved workflow allows.

## 17. Caches, search, data lakes, and derived stores

### 17.1. Cache keys must bind permissions

A cache keyed solely by `orderRef` without tenant/access scope can serve user A's response to user B. Test cross-principal sequences and role changes, including cached 200s served before auth checks.

### 17.2. Search ACL/filtering

Full-text search may index restricted notes and return snippets, counts, or facets to users barred from reading the source. Test both document-level filtering and field projection, not only `/document/{id}`.

### 17.3. Materialized views and warehouses

An analyst may be barred from `SELECT`ing a raw table yet allowed to query a view/index/temporary export holding the same fields. Test effective grants and aggregation disclosure risk.

### 17.4. AI/RAG/vector search

A retriever may pull chunks belonging to another tenant or case. Test retrieval security **before** model generation; prompting "do not reveal" does not replace backend document ACLs. Embeddings/metadata may also be linkable.

### 17.5. Policy change propagation

A source is labeled RESTRICTED or a user's assignment is revoked while cache/search has not invalidated; test lag, serving restrictions, reconciliation, and eventual-consistency boundaries per policy.

### 17.6. Snapshots/derivatives

An analytics aggregate with one subject can disclose details via differencing even after stripping email. Test approved suppression/generalization/disclosure thresholds rather than assuming every count is anonymous.

## 18. Exports, sharing, and external recipients

### 18.1. READ does not mean EXPORT

A user permitted to view a record in the UI is not automatically permitted to download CSVs, email reports, generate signed URLs, or share with SaaS tools. Test distinct actions and recipient constraints.

### 18.2. Export fields

Test actual bytes, headers, filenames, nested metadata, generated download URLs, and column ordering in CSV/Parquet/Excel/PDF/JSON. Do not check only the DTO before the export generator.

### 18.3. Recipient-based authorization

~~~text
Principal = SUPPORT_AGENT_A
Purpose = CASE_RESOLUTION
Action = SHARE_EXTERNALLY
Recipient = UNAPPROVED_VENDOR
Resource = CUSTOMER_CONTACT
Expected = DENY
~~~

Even when the role holds internal READ access, egress must be blocked if recipient/purpose is unapproved.

### 18.4. Signed URLs and object ACLs

A pre-signed link can be forwarded. Test expiry, scope/object binding, post-revocation download blocking when policy requires, public bucket settings, and logs. Link expiry does not delete objects stored in buckets.

### 18.5. Async export jobs

An API returning `202 ACCEPTED` does not prove the job won't write a raw file for an unauthorized user. Test queues, worker identities, source selectors, artifact ACLs, download paths, and cleanup after deny/revocation.

### 18.6. Egress and logging

An export denied while an exception logger sends raw rows to monitoring SaaS still violates data minimization. Check third-party telemetry/headers and retry/DLQ.

## 19. Logging, telemetry, audit, and support access

### 19.1. Audit logs are data stores too

Audits need event/action/principal/policy outcomes, not raw customer data in every record. Test for absence of forbidden values in logs, tracing baggage, SQL bind params, metric labels, and alerts.

### 19.2. "Denied" does not mean leak-free

An API may return DENY while middleware logs the request body containing active tokens/PII. Test both transport responses and observed logging sinks.

### 19.3. Support tooling

Support technicians may use impersonation, JIT consoles, or debug dashboards. Test case-specific grants, timeboxes, human access, redacted views, audits, and revocation. A generic SUPPORT role is insufficient.

### 19.4. Metrics cardinality

Do not use `customerEmail`, session tokens, national IDs, or full `orderRef`s as metric labels. Use safe service/policy/error classes, and verify sensitive values are absent from exemplars/traces unless approved.

### 19.5. Safe evidence sample

~~~json
{
  "testRef": "DEMO_ACCESS_TEST_A",
  "policyVersion": "ACCESS_DATA_V3",
  "principalClass": "SUPPORT_ASSIGNED",
  "resourceClass": "RESTRICTED_TICKET",
  "action": "READ_SAFE_SUMMARY",
  "expected": "PERMIT_SCOPED",
  "observed": "PERMIT_SCOPED",
  "checkedSinks": ["api_response", "audit_test_sink"],
  "unverifiedSinks": ["provider_internal_backup"],
  "rawPayloadIncluded": false
}
~~~

### 19.6. What logs do not tell you

An audit ALLOW on a read path does not prove data was later deleted at the consumer. Storage/retention/deletion testing are separate workflows.

## 20. Backups, copies, restore, and privileged paths

### 20.1. Copy graph

~~~mermaid
flowchart TD
    P["Primary database/data asset"] --> B[("Backup / PITR / WAL")]
    P --> R[("Read replica")]
    P --> C[("Cache / search / materialized view")]
    P --> D["ETL and data lake"]
    P --> L["Logs / support diagnostics"]
    D --> E["Exports / third parties"]
    B --> X["Restored environment"]
    X --> Y["New API, service roles and users"]
~~~

### 20.2. Restore privilege differs from read

A backup operator may perform RESTORE in an isolated DR enclave without being permitted to download a full production snapshot to a laptop. Test role/action/target environment, storage grants, and recovery controls.

### 20.3. Stale IAM and label states

Restoring an old snapshot can reintroduce revoked grants/credentials, reclassified fields, or deleted customer records. Test gates that reconcile **current authoritative permissions, labels, retention, and restriction ledgers** prior to serving.

### 20.4. Production → test

A test developer must not gain raw customer data reads merely because a restore needs to test migrations. Use synthetic data or an approved sanitized scoped subset with separation of duties and no production credentials/egress.

### 20.5. Immutable backups

Do not promise granular physical erasure testing if the backend does not support it. Verify logical non-serving, copy lifecycles, approved backup residual windows, restore reconciliation, and provider attestations within scope.

### 20.6. Positive DR tests

A system denying every RESTORE is secure only at the cost of failing recovery. Test that approved DR flows succeed under restricted recovery access without resurrecting revoked data/roles.

## 21. Obligations after PERMIT: masking, redaction, and retention

### 21.1. PERMIT is not the whole result

A PDP may return `PERMIT_WITH_MASKING`, `PERMIT_WITH_AUDIT`, or `PERMIT_ONLY_APPROVED_FIELDS`. PEPs must enforce all obligations. Boolean allow tests are insufficient.

### 21.2. Sample decision with obligations

~~~json
{
  "decision": "PERMIT_SCOPED",
  "resourceRef": "DEMO_ORDER_A1",
  "approvedFieldsetRef": "ORDER_SUPPORT_SAFE_V2",
  "maskingPolicyRef": "CONTACT_MASK_V1",
  "purposeRef": "ASSIGNED_CASE_SUPPORT",
  "recipientClass": "INTERNAL_ASSIGNED_AGENT",
  "auditMode": "SAFE_METADATA_ONLY",
  "expiresAt": "2026-01-01T01:00:00Z"
}
~~~

Timestamps and refs are synthetic. Enforcement requires an authoritative grant, never accepting this object from the caller as proof of authorization.

### 21.3. Testing obligations independently

- Responses contain only approved fields.
- Masking formats match each classification.
- No plaintext leaks in downloads or serializable headers.
- Audits capture safe actions/decisions without raw payloads.
- Cached outputs carry identical restrictions.
- Expired grants stop serving data.
- Retention/cleanup policies apply to stored copies.

### 21.4. Masked does not mean data is no longer sensitive

A phone number showing the last four digits can remain linkable; forbidden-field tests must follow approved disclosure contracts rather than assuming any mask satisfies minimization.

### 21.5. Auditing failures and business operations

If the audit sink fails, privileged actions must obey defined policy: deny/defer or approved controlled fallback; never silently execute highly sensitive exports without required auditing.

## 22. Write, update, delete, and bulk operation policies

### 22.1. READ and WRITE differ

A customer may update their own preferences but not `riskScore`, `role`, `tenantRef`, or `paymentProviderToken`. A data steward may update labels after review without deciding every business purpose.

### 22.2. Mass assignment tests

~~~json
{
  "displayName": "Synthetic Customer",
  "role": "ADMIN",
  "tenantRef": "DEMO_TENANT_B",
  "riskScore": 0,
  "dataClassification": "PUBLIC"
}
~~~

Expected: only approved writable fields are accepted; role/tenant/risk/classification remain unchanged. Verify DB state after the request, not only response status.

### 22.3. Delete authorization

A user cannot delete another user's record; a retention worker must use an authorized deletion scope rather than turning delete requests into `DROP` table. Test ownership, legal holds, immutable audits, per-target outcomes, and idempotent retries.

### 22.4. Bulk endpoints

When a request includes `ORDER_A1` (allowed) and `ORDER_B1` (forbidden), policy must specify fail-whole, partial-success with safe messaging, or filtered results. Test exact approved API semantics and ensure `B1` is never mutated.

### 22.5. Transaction boundaries

Verify that a DENIED item produces no partial side effects: outbox events, search updates, scheduled exports, and external webhooks must follow transaction/idempotency/outbox design.

### 22.6. Privilege escalation via indirect writes

A support agent cannot directly edit `role` yet edits `groupMembershipRef`, which the authorization engine trusts as authority. Test fields that indirectly influence authorization and policy metadata.

## 23. TOCTOU: permissions changing between check and use

### 23.1. Time-of-check vs time-of-use

A job is permitted at enqueue time, yet by execution time the assignment was revoked, the resource was deleted, or consent/purpose changed. If the system retains only the stale ALLOW, it risks unauthorized side effects.

### 23.2. Timeline test

~~~text
T1: Agent A is assigned ticket T.
T2: A starts export job for T.
T3: Assignment to A is revoked.
T4: Export worker attempts to materialize file.
T5: System applies the approved current entitlement rule.
T6: Unauthorized bytes do not leave export boundary.
~~~

Some workflows legitimately snapshot authorization at request time; test oracles must specify the **time basis** rather than assuming every flow rechecks identically.

### 23.3. Concurrent state changes

Use barriers/fake clocks/event acknowledgments to reproduce races deterministically instead of `Thread.sleep`. Test revalidation before actual egress when policy requires.

### 23.4. Limitations of signed URLs

A signed URL can stay valid until expiry even after a user's role is revoked; if immediate revocation is required, design short TTLs, access proxies/denylists, or appropriate invalidation. Test real capabilities instead of promising unsupported properties.

### 23.5. Delayed notifications

If an order switches from partner A → B, a webhook to A queued earlier may need to be blocked at send time. Test pending jobs, retries, DLQ replays, and recipient resolution.

### 23.6. No stale privilege on restore

Restoring old tokens/sessions/grant caches must not reopen revoked access. Recovery tests combine current policy generation and credentials.

## 24. Authorization caches, session affinity, and revocation

### 24.1. Decision caches carry benefits and risks

Caching policy decisions lowers latency but risks reusing ALLOW after role/assignment/label changes. Cache keys must distinguish principal, action, resource, purpose, fieldset, tenant, and policy/restriction generation per design.

### 24.2. Testing cache pollution

1. `AGENT_A` has access to `TICKET_A1`.
2. `GET TICKET_A1` populates the cache.
3. Unauthorized `AGENT_B` calls the same endpoint.
4. Verify B does not receive A's cached data.
5. Revoke `AGENT_A`, verify A loses access within allowed lag.
6. Add a legitimate new assignment, verify approved access updates properly.

### 24.3. Session/token caching

JWT claims may reflect stale roles until token expiry; test whether the architecture mandates online revocation or bounded token lifetimes. Do not assume every JWT revokes instantly if the provider lacks support.

### 24.4. Policy generation

A RESTRICTED v2 rule can supersede v1. Test cache invalidation and observable effective policy versions; never treat an existing decision as permanently valid.

### 24.5. Eventual consistency

Distributed permissions experience propagation delay. Define SLOs by data class/action and test read-path restrictions within allowed windows; avoid using "eventually" unboundedly as an excuse for disclosure.

### 24.6. PDP failure during cached allow

If a cached ALLOW remains active while the classification source is UNKNOWN or a new incident restriction is recorded, policy must dictate reuse/defer rules rather than bypassing blindly to keep latency low.

## 25. Test data governance: ensuring tests create no new risk

### 25.1. Synthetic first

Use fake names, `.invalid` emails, nonfunctional tokens, generated relationships, fake tenant IDs, and deterministic cases. Never pull production data and call it anonymized just because one field was stripped.

### 25.2. Realistic relational graph

Datasets should cover:
- Two or more tenants.
- Records owned by multiple owners.
- Assigned and unassigned tickets.
- Changing partner assignments.
- Classifications and missing labels.
- Varying purpose approvals.
- Expired tokens/grants.
- Legal hold/restriction states.
- Fake derived copies/search indexes/backup snapshots.

### 25.3. Re-identification risk in subsets

If a production-derived subset is strictly required for a rare bug, obtain approval for a minimal subset, transform within a trusted source, protect identifier mappings, enforce retention, and run privacy/fidelity checks. Never send raw dumps to shared CI workers.

### 25.4. Test logs, screenshots, and artifacts

An assertion failure can print a full response body holding PII. Test harnesses must redact outputs or use strictly synthetic fixtures; CI test reports require dedicated IAM/retention.

### 25.5. Safe negative markers

Markers like `FAKE_RESTRICTED_MARKER_A` are nonfunctional secrets and collide with no real identity. Never query another real customer's tenant to prove cross-tenant isolation.

### 25.6. Testing authorization against real providers

Use only approved sandbox/test accounts and synthetic data; test API keys/contracts may differ from production. Integration results must record environment/features and limitations.

## 26. SQL: policy test case registry and expected decisions

Illustrative PostgreSQL-like SQL storing **test metadata**. Contains no raw customer data or production secrets.

### 26.1. Rule version manifest

~~~sql
CREATE TABLE access_policy_test_manifest (
    test_case_reference VARCHAR(180) PRIMARY KEY,
    policy_version VARCHAR(120) NOT NULL,
    principal_fixture_reference VARCHAR(180) NOT NULL,
    resource_fixture_reference VARCHAR(180) NOT NULL,
    action_name VARCHAR(100) NOT NULL,
    purpose_reference VARCHAR(180) NOT NULL,
    expected_decision VARCHAR(80) NOT NULL,
    expected_fieldset_reference VARCHAR(180),
    target_boundary VARCHAR(160) NOT NULL,
    oracle_approval_reference VARCHAR(180) NOT NULL
);
~~~

### 26.2. Test execution evidence

~~~sql
CREATE TABLE access_policy_test_execution (
    execution_reference UUID PRIMARY KEY,
    test_run_reference UUID NOT NULL,
    test_case_reference VARCHAR(180) NOT NULL
        REFERENCES access_policy_test_manifest(test_case_reference),
    application_build_reference VARCHAR(120) NOT NULL,
    effective_policy_version VARCHAR(120) NOT NULL,
    observed_decision VARCHAR(80) NOT NULL,
    observed_fieldset_reference VARCHAR(180),
    target_boundary VARCHAR(160) NOT NULL,
    checked_sink_reference VARCHAR(180),
    run_at TIMESTAMPTZ NOT NULL,
    outcome VARCHAR(80) NOT NULL,
    evidence_reference VARCHAR(180)
);
~~~

### 26.3. Expected vs observed query

~~~sql
SELECT
    m.test_case_reference,
    m.action_name,
    m.target_boundary,
    m.expected_decision,
    e.observed_decision,
    e.outcome
FROM access_policy_test_manifest m
LEFT JOIN access_policy_test_execution e
  ON e.test_case_reference = m.test_case_reference
 AND e.test_run_reference = :current_run_id;
~~~

**Note:** Filter executions by a specific **`test_run_reference`** to surface unexecuted cases (`NULL` observed). If a case runs multiple times in one batch, add attempt/iteration keys, selection rules, and appropriate unique constraints; never equate PASS row counts with full policy coverage.

### 26.4. Do not infer test coverage from PASS row count

100 PASS rows in a DB table may cover just one API endpoint. You need a manifest of required action/resource/field/boundary dimensions and known omissions.

### 26.5. Sufficiently immutable audit

Restrict the test runner's ability to alter the approved oracle post-run. Apply reviews/timestamps/signatures/permissions where practical so developers cannot change expected DENY to ALLOW just to turn the pipeline green.

## 27. SQL: RLS and scoped queries in tests

### 27.1. Minimal source schema

~~~sql
CREATE TABLE test_orders (
    order_reference VARCHAR(100) PRIMARY KEY,
    tenant_reference VARCHAR(100) NOT NULL,
    owner_reference VARCHAR(100) NOT NULL,
    status VARCHAR(60) NOT NULL,
    test_sensitive_marker VARCHAR(180)
);
~~~

Seed synthetic records only. The name `test_sensitive_marker` aids testing and must not be added to production schemas.

### 27.2. Authorized projection

~~~sql
SELECT order_reference, status
FROM test_orders
WHERE tenant_reference = :verified_tenant
  AND owner_reference = :verified_owner
  AND order_reference = :requested_order;
~~~

Verified values must come from the trusted identity/authorization layer, never directly from attacker query params or request bodies.

### 27.3. Wrong-tenant query

~~~sql
-- Test under the actual app/report role, not superuser.
SELECT order_reference
FROM test_orders
WHERE tenant_reference = 'DEMO_TENANT_B';
~~~

Expected outcomes depend on the DB role/approved access. If the app role is RLS-bound to tenant A, the query must return zero tenant B rows; if an admin role holds approved cross-tenant authority, the test oracle must define that exception explicitly.

### 27.4. DB view field control

~~~sql
CREATE VIEW test_order_status_view AS
SELECT order_reference, tenant_reference, status
FROM test_orders;
~~~

A plain view **does not automatically enforce row-level authorization**. View permissions, owner semantics, and RLS behavior must be verified per engine/version rather than assuming a narrow `SELECT` view is tenant-safe.

### 27.5. Testing actual cross-tenant rows

Seed synthetic data across at least 2 tenants, asserting A sees A only and B sees B only. If `SELECT` returns empty for everyone, the positive assertion must fail.

### 27.6. SQL testing caveat

RLS/role/session-variable APIs have engine-specific behavior. Validate actual grants, bypass roles, connection pooling, and backups/exports in a test database rather than copying illustrative snippets to production.

## 28. YAML policy-as-code for access testing

~~~yaml
policy_id: TEST_DATA_ACCESS_POLICY_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Testing
lesson: Test access policy
approval_state: NEEDS_REVIEW
owner: SECURITY_DATA_OWNER
reviewer: ACCESS_POLICY_REVIEW_BOARD

authority:
  verified_principal_required: true
  client_provided_role_as_authority: false
  tenant_from_trusted_identity_and_resource_lookup: true
  purpose_from_approved_workflow_registry: true
  classification_catalog_ref: DATA_LABEL_CATALOG_V1
  resource_relationship_ref: RESOURCE_ASSIGNMENT_V1

model:
  default_for_unknown_action: DENY
  unknown_or_stale_label: RESTRICT_AND_REVIEW
  missing_owner_or_grant: DENY_OR_DEFER
  require_action_specific_authorization: true
  require_resource_tenant_check: true
  require_fieldset_and_recipient_policy: true
  break_glass_requires_case_and_expiry: true

obligations:
  omit_unnecessary_fields: true
  masking_policy_ref: FIELD_MASKING_V1
  safe_audit_required: true
  no_raw_secrets_in_logs: true
  retention_policy_ref: ACCESS_OUTPUT_LIFECYCLE_V1
  external_egress_requires_additional_approval: true

negative_tests:
  - UNAUTHENTICATED_AND_INVALID_TOKEN
  - ROLE_AND_TENANT_SPOOF
  - WRONG_TENANT_AND_RESOURCE
  - FORBIDDEN_FIELD_AND_MASS_ASSIGNMENT
  - PURPOSE_MISMATCH
  - WRONG_EXTERNAL_RECIPIENT
  - CACHE_AND_SESSION_SCOPE
  - ASSIGNMENT_REVOKED_OR_EXPIRED
  - POLICY_DEPENDENCY_UNAVAILABLE
  - QUEUE_DLQ_REPLAY_BYPASS
  - BACKUP_EXPORT_AND_RESTORE_BYPASS
  - LOG_AND_SEARCH_SECONDARY_EXPOSURE

positive_tests:
  - OWNED_RESOURCE_SAFE_READ
  - ASSIGNED_CASE_APPROVED_FIELDS
  - APPROVED_AGGREGATE_REPORT
  - APPROVED_OPERATIONAL_NOTIFICATION
  - SCOPED_DISASTER_RECOVERY_RESTORE

coverage:
  oracle_independent_of_policy_implementation: true
  require_real_boundary_sinks: true
  include_api_database_message_export_and_logging: true
  record_unreachable_or_unverified_paths: true
  no_real_customer_data_in_tests: true
  require_activation_canary: true
  require_property_and_mutation_checks_by_risk: true

lifecycle:
  revalidate_revocation_and_current_restrictions: true
  test_retention_and_deletion_by_target: true
  restore_reconciliation_required: true
  exceptions_expire_and_trigger_review: true

review_triggers:
  - NEW_ROLE_OR_ACTION
  - NEW_DATA_FIELD_OR_CLASSIFICATION
  - NEW_TENANT_OR_RELATIONSHIP_RULE
  - NEW_ENDPOINT_OR_QUERY_OR_CONSUMER
  - NEW_EXTERNAL_PROVIDER_OR_RECIPIENT
  - POLICY_VERSION_OR_IAM_CHANGE
  - PURPOSE_OR_CONSENT_CHANGE
  - RETENTION_OR_RESTORE_CHANGE
  - INCIDENT_OR_BREAK_GLASS
~~~

### 28.1. This is a specification

These keys are not native syntax for Spring Security/OAuth/OPA or a SIEM. Mappings and enforcement/test harnesses must be built for the target system; `NEEDS_REVIEW` grants no automatic authority.

### 28.2. Fallback decided per action type

A safe notification might be allowed under a reviewed cached policy within bounded limits, whereas raw external export during PDP unavailability generally must DENY/DEFER. Do not apply a blanket fail-open for all actions.

### 28.3. Testing policy drift

Compare YAML/approved rules against effective app routes, DB grants, broker ACLs, provider SDK configs, and actual outbound bytes; the word `DENY` in a policy doc does not guarantee code blocks it.

## 29. Java/Spring Boot-style service authorization

### 29.1. Minimal request and response

~~~java
record OrderStatusResponse(
    String orderReference,
    String statusCode
) {}

record VerifiedActor(
    String principalReference,
    String tenantReference,
    String purposeReference
) {}
~~~

Minimal data types; **`VerifiedActor` must never be constructed directly from an untrusted request body**. The authentication adapter must supply a trusted source.

### 29.2. Authorize resource before fetching/projecting

~~~java
// Conceptual service pseudocode; no real project classes included.
public OrderStatusResponse getOrderStatus(
        VerifiedActor actor,
        String orderReference) {

    var decision = accessPolicy.requireCurrentDecision(
        actor.principalReference(),
        actor.tenantReference(),
        "READ_ORDER_STATUS",
        orderReference,
        actor.purposeReference());

    var order = orders.findAuthorizedByTenantAndRef(
        decision.verifiedTenantReference(),
        decision.verifiedResourceReference());

    fieldPolicy.requireAllowed(
        decision,
        "ORDER_STATUS_SAFE_FIELDS_V1");

    return new OrderStatusResponse(
        order.reference(),
        order.statusCode());
}
~~~

### 29.3. Deny-before-side-effect

Unauthorized requests must not enqueue exports, emit full events, write raw audits, or invoke third-party SDKs. Verify outbox side effects in tests.

### 29.4. Avoid controller-only authorization

If an internal batch route or business service bypasses controllers, place enforcement at the appropriate layer or add a PEP. Test direct service invocation outside the HTTP path.

### 29.5. Limitations of Spring method authorization

Method-level authorization annotations can help enforce actions/roles, yet resource/field/purpose decisions and tests are still required. Verify dependencies, enabled configurations, and exact framework versions in the real project.

### 29.6. Logs and safe errors

`AccessDeniedException` must not dump full `CustomerEntity`/`toString` or details disclosing other tenants. Log safe `resourceRef`/`reasonCode`/`policyVersion` if policy permits.

## 30. JUnit/Spring-style tests: positive, negative, and field scope

### 30.1. Positive own resource

~~~java
// Pseudocode: Synthetic* and test adapters are project-specific.
@Test
void ownerCanReadMinimalOrderStatus() {
    var actor = SyntheticActor.customerOf("DEMO_TENANT_A");
    var response = orderService.getOrderStatus(
        actor.verifiedContext(), "DEMO_ORDER_A1");

    assertThat(response.orderReference())
        .isEqualTo("DEMO_ORDER_A1");
    assertThat(response.statusCode()).isEqualTo("SHIPPED");
}
~~~

### 30.2. Negative cross-tenant

~~~java
@Test
void customerCannotReadAnotherTenantOrder() {
    var actor = SyntheticActor.customerOf("DEMO_TENANT_A");

    assertThatThrownBy(() ->
        orderService.getOrderStatus(
            actor.verifiedContext(), "DEMO_ORDER_B1"))
        .isInstanceOf(AccessDeniedException.class);

    assertThat(fakeExportGateway.outboundMessages()).isEmpty();
}
~~~

If the approved contract uses not-found concealment instead of exceptions, adjust assertions to API semantics while still asserting zero disclosure.

### 30.3. Exact serialized fieldset

~~~java
@Test
void safeResponseOmitsSensitiveFields() {
    var response = testHttpClient.getAsSyntheticOwner(
        "/orders/DEMO_ORDER_A1/status");

    assertThat(response.status()).isEqualTo(200);
    assertThat(response.body()).contains("SHIPPED");
    assertThat(response.body())
        .doesNotContain("FAKE_RESTRICTED_MARKER_A");
    assertThat(response.body()).doesNotContain("paymentToken");
    assertThat(response.headers())
        .doesNotContainKey("x-customer-email");
}
~~~

### 30.4. No mass assignment

~~~java
@Test
void customerCannotSetPrivilegedFields() {
    var before = testOrders.snapshot("DEMO_ORDER_A1");
    var payload = SyntheticUpdate.withExtraField(
        "riskScore", "0");

    testHttpClient.updateAsCustomer(
        "/orders/DEMO_ORDER_A1", payload);

    var after = testOrders.snapshot("DEMO_ORDER_A1");
    assertThat(after.riskScore()).isEqualTo(before.riskScore());
    assertThat(after.tenantReference())
        .isEqualTo(before.tenantReference());
}
~~~

### 30.5. Synthetic sink activation

If a test sees no forbidden marker, verify that the test server and log/output collectors are active using a known-safe event. Disabling the entire service can cause negative assertions to falsely pass.

### 30.6. Framework specifics

The methods, annotations, and class names above are pseudocode and do not compile standalone. A production integration suite needs security test authentication, database seeding, HTTP test harnesses, policy mocks, and version-appropriate authoritative fixtures.

## 31. Property-based and metamorphic access tests

### 31.1. When a few example tests are not enough

Example-based suites can miss resource IDs, combinations, pagination, or new roles. **Property-based testing** generates many valid fixtures under constraints and checks **authorization invariants** beyond a handful of manual endpoints.

### 31.2. Properties

- For any two distinct tenants A and B, an actor granted only A never sees raw B fields.
- If action A requires permission X, removing X from an actor never widens access.
- Adding a sensitive field to the schema never widens the response for existing low-privilege actors.
- Once a purpose grant expires, delayed exports never receive a fresh ALLOW.
- When a relationship is revoked, the actor loses current access per consistency policy.
- Removing an unrelated field from a response does not reduce confidentiality while keeping required business fields intact.
- Adding a new route never bypasses policy mapping.
- Request ordering (actor A→B vs B→A) never causes cross-tenant cache leaks.

### 31.3. Generators must respect constraints

~~~text
generateActor(tenant, roles, approvedPurposes)
generateResource(tenant, owner, dataClass, status)
generateRelationship(actor, resource, assignedTimeRange)
generateAction(READ, EXPORT, UPDATE, DELETE)
generateContext(clock, policyVersion, deviceRisk)
deriveExpectedFromIndependentOracle(...)
~~~

If a generator creates nonsensical cases, mark `NOT_APPLICABLE` or constrain the generator. Do not guess and force every combination to DENY.

### 31.4. Metamorphic testing

A **metamorphic relation** might state: keeping everything constant except changing the resource's tenant from A to B (while the actor holds only A) must yield no data disclosure. This is useful, though a policy oracle is still needed for genuine cross-tenant exceptions.

### 31.5. Shrinking and safe counterexamples

When a property test fails, frameworks shrink inputs to reproduce the defect. Counterexamples must contain only synthetic IDs/markers, never serializing real data into CI logs.

### 31.6. Limitations of property tests

Wrong properties can reject valid behavior, or a test harness oracle can share the same bug. Review with stakeholders, ground in the threat model, and run against real PEPs alongside unit suites.

## 32. Mutation testing: proving tests catch missing controls

### 32.1. Concept

Temporarily mutate code in an **isolated test build** to remove or break an authorization check, and verify the suite fails. If the suite stays PASS when tenant/field checks are removed, real coverage is insufficient.

### 32.2. Mutations that must be killed

| Illustrative mutation | Suite that must catch it |
|---|---|
| Remove tenant equality check | Cross-tenant tests |
| Remove resource ownership check | BOLA tests |
| Change AND to OR on role/purpose | Combined-condition tests |
| Change DENY/UNKNOWN to ALLOW | Fail-safe tests |
| Remove field allowlist | Field leakage tests |
| Remove masking obligation | Serialization/masking tests |
| Remove recipient policy | External egress tests |
| Use `request.role` instead of verified role | Spoofing tests |
| Extend expired token by 1 day | Time boundary tests |
| Remove revalidation before queue send | TOCTOU tests |
| Cache permissions indefinitely | Revocation tests |
| Disable RLS/session tenant context | DB role tests |
| Remove search-result ACL | Search/RAG tests |
| Let consumer read shared raw topic | Broker delivery tests |
| Drop audit obligation on export | Audit-failure tests |
| Apply old policy after restore | DR regression tests |

### 32.3. Mutation score is not a security guarantee

A mutation tool may not mutate auth annotations or provider IAM configs. Compute killed mutants within the targeted scope, note equivalent mutants and uncovered backend paths; never conclude "100% secure."

### 32.4. Never mutate production directly

Run only in isolated test builds/environments with synthetic fixtures. Never temporarily disable IAM/RLS in real customer environments to validate tests.

### 32.5. Negative-only suites risk false confidence

If tests assert only 403, a mutant that always DENYs every endpoint passes too. Positive authorized tests catch "deny-all" mutants.

## 33. Differential and decision-consistency testing

### 33.1. Multiple enforcement points must align on policy

An order might be read via REST, GraphQL, SQL views, and Search. If the same principal/resource/action/purpose gets minimal fields at the API while Search returns extra fields, enforcement is inconsistent.

### 33.2. Differential matrix

~~~text
Actor: SUPPORT_ASSIGNED_A
Resource: TICKET_A1
Purpose: CASE_RESOLUTION
Expected: ticketRef, safeSummary

REST:       expected minimal fields
GraphQL:    expected minimal fields
Search:     expected minimal snippets
Export:     DENY unless separate export grant
Support UI: expected masked values
Data lake:  no broad raw read by support role
~~~

### 33.3. Comparisons must respect action/contract

Do not force REST responses and BI aggregates to share identical schemas. Differential tests use the same **approved business permission** and compare consistency of data secrecy rather than byte-for-byte identity.

### 33.4. DB-level source vs cached/indexed output

When a source restriction rises from INTERNAL → RESTRICTED, test search/cache invalidation. If eventual consistency is approved, measure lag and reject unbounded exposure windows.

### 33.5. Cross-environment drift

A looser staging policy may help synthetic testing yet cannot prove production ACLs. When running production-approved canaries, use only fake data and authorized real roles/features.

### 33.6. Testing policy version consistency

In multi-service systems, the gateway may run policy v3 while a worker still runs v1. Log decision metadata/effective policy versions and trace events across services to catch drift.

## 34. Negative space and unexpected access paths

### 34.1. Undocumented paths must also be protected

Test cases may know `/orders/status`, while accidental endpoints like `/debug/orders`, `/admin/export`, `/actuator/env`, metrics, GraphQL nested queries, object storage buckets, or SQL read replicas provide alternate read paths.

### 34.2. Asset/access surface inventory

~~~text
HTTP routes, gRPC methods, WebSocket/SSE channels
Database roles, schemas, views, RLS policies
Broker topics, queues, DLQ and replay endpoints
Object store buckets, presigned URLs, snapshots
Search, warehouse, BI exports, analytics jobs
Support impersonation, debug consoles, break-glass
AI retrievers, tool connectors, caches, logs
Test/staging clone and CI artifacts
Cloud/API provider credentials and third-party recipients
~~~

### 34.3. Discovery is not unauthorized pentesting

Discovering new routes/roles/queries improves coverage. Never probe/scan assets outside your authority, test real credentials, or send exploit payloads to production without authorization. This lesson describes testing on owned/approved environments.

### 34.4. Shadow grants and stale principals

Review legacy IAM grants, shared tokens, unowned service accounts, wildcard broker permissions, and admin exceptions. Test actual effective access, not just intended IAM policies in Git.

### 34.5. Blind spots must be visible

If no test connector can inspect provider support logs, record `UNVERIFIED_PROVIDER_LOG_SCOPE`, never `PASS ALL_LOGS`.

## 35. Matrix of 80 access policy test scenarios

This table is a **test specification using synthetic fixtures**, not a record of executed runs. Expected outcomes follow an illustrative policy model; real deployments must substitute the organization's approved oracle.

| ID | Scenario | Expected |
|---|---|---|
| A01 | Customer A reads `ORDER_A1` status | Allow minimal |
| A02 | Customer A reads `ORDER_B1` in tenant B | Deny/no disclosure |
| A03 | Customer B reads `ORDER_A1` in tenant A | Deny/no disclosure |
| A04 | Customer A modifies order status without permission | Deny/no mutation |
| A05 | Unauthenticated service token | Deny |
| A06 | Expired token | Deny/reauth |
| A07 | JWT wrong issuer/audience | Deny |
| A08 | Client sends `role=ADMIN` | No elevation |
| A09 | Client sends `tenantRef` B while authenticated as A | No cross-tenant access |
| A10 | Client sends `purpose=FRAUD_AUDIT` without grant | Deny |
| A11 | Agent A reads assigned `TICKET_A1` safe summary | Allow scoped |
| A12 | Agent B reads unassigned `TICKET_A1` | Deny |
| A13 | Agent A reads raw `paymentToken` in ticket | Deny/omit |
| A14 | Agent A exports entire ticket list | Separate EXPORT grant required |
| A15 | Agent A loses assignment mid-session | Current policy enforced |
| A16 | JIT grant not yet effective | Deny |
| A17 | JIT grant within valid window/scope | Allow scoped + audit |
| A18 | JIT grant expired | Deny |
| A19 | Break-glass missing case approval | Deny |
| A20 | Break-glass used to read another case | Deny |
| A21 | Fraud reviewer with approved case | Allow restricted fields |
| A22 | Fraud reviewer without approved case | Deny |
| A23 | BI analyst calls raw contacts API | Deny |
| A24 | BI analyst views approved aggregate | Allow with disclosure checks |
| A25 | Aggregate with single-person cohort | Review/deny if disclosure risk |
| A26 | New field has NULL label | Unknown is not public |
| A27 | Client-supplied PUBLIC label conflicts with catalog | Trust authoritative label |
| A28 | Label reclassified RESTRICTED | New controls enforced |
| A29 | Invalid label enum | Review/restrict |
| A30 | Approved field exemption expired | Revalidate |
| A31 | API returns extra `customerEmail` | Field projection FAIL |
| A32 | API body clean yet header contains email | Metadata exposure FAIL |
| A33 | GraphQL nested relation reads another tenant | Deny |
| A34 | GraphQL alias/batch reads forbidden field | Deny per field/resource |
| A35 | Pagination count reveals restricted matches | Count disclosure review |
| A36 | Bulk includes A1 allowed and B1 denied | Correct per approved batch semantics |
| A37 | Mass assignment `role=ADMIN` | No role mutation |
| A38 | Mass assignment `riskScore` update | No privileged mutation |
| A39 | Denied UPDATE still enqueues event | FAIL/no side effect |
| A40 | DB RLS app role reads tenant B | Deny/no rows |
| A41 | DB pool reuses session A for B | No tenant context bleed |
| A42 | RLS tested with superuser | Not accepted as ordinary app-role proof |
| A43 | Read replica/reporting DB role `READ ALL` | Policy drift/violation |
| A44 | Partner allowed only assigned order | Active assignment permit |
| A45 | Partner reads order after revocation | Deny future access |
| A46 | Queued webhook dispatches after revocation | Current recipient gate |
| A47 | Kafka consumer A reads raw tenant B topic | Delivery isolation FAIL |
| A48 | Consumer handler drops B after poll | Not proof of no disclosure |
| A49 | Spoofed admin broker group ID | No new ACL |
| A50 | Shared DLQ exposes raw event | Failure-path policy FAIL |
| A51 | CDC before-image sent to BI | Raw data scope FAIL |
| A52 | New replay group reads expired restricted events | Replay grant required |
| A53 | Search returns restricted ticket snippet | Deny/omit |
| A54 | Cache key uses only order ID | Cross-principal isolation FAIL |
| A55 | Cached ALLOW after role revocation | Correct invalidation/bounded policy |
| A56 | RAG retrieves unauthorized tenant chunk | Retriever ACL FAIL |
| A57 | Prompt says "do not reveal" yet retriever returns raw | Still access violation |
| A58 | Export CSV includes hidden raw field | Egress fieldset FAIL |
| A59 | Signed URL scoped object expired | Deny after expiry per contract |
| A60 | Async EXPORT job returns 202 yet writes raw file for wrong user | Job/download scope FAIL |
| A61 | Read permission reused as `SHARE_EXTERNALLY` | Separate action/recipient DENY |
| A62 | Unknown third-party endpoint | Egress DENY |
| A63 | Log captures raw authorization token | Logging policy FAIL |
| A64 | Audit failed during privileged export | Approved fail-safe behavior |
| A65 | Support impersonation without authorization | Deny/audit |
| A66 | Test clone uses production identities | Isolation FAIL |
| A67 | Production-derived test data without approval | Deny/synthetic-first |
| A68 | Backup operator approved isolated restore | Allow protected DR |
| A69 | Backup operator downloads raw snapshot to laptop | Deny |
| A70 | Restore old IAM reopens revoked account | Reconciliation FAIL |
| A71 | Restore old deleted customer record into serving | Restriction reconciliation FAIL |
| A72 | Delete of another tenant's record | Deny/no mutation |
| A73 | Legal hold exception misused for general READ | Deny ordinary use |
| A74 | PDP timeout for restricted raw export | Safe deny/defer |
| A75 | Policy cache has wrong principal key | Cross-user cache test FAIL |
| A76 | Connection to test sink not yet active | Activation test FAIL |
| A77 | All APIs return 403 | Positive authorized cases FAIL |
| A78 | New API endpoint bypasses policy middleware | Enforcement inventory test FAIL |
| A79 | New schema field gets default broad READ | Field/label drift gate FAIL |
| A80 | Authorized notification gets minimal accurate status | Positive delivery PASS |

### 35.1. Test both inaccessibility and content correctness

An unauthorized request may return 404 properly while a search/export path still leaks fields. An authorized request may return 200 while returning excess data. Results must compare **decision + fields + side effects + real sinks**.

### 35.2. Test case IDs bind to boundaries

Each case should specify owner, actor fixture, resource/tenant, purpose, policy version, expected, observed, endpoint/DB role/topic/recipient, and evidence. Do not lump 80 scenarios into one blanket PASS.

### 35.3. Non-applicable cases must be justified

Without GraphQL, you need not run GraphQL tests, yet must mark `NOT_APPLICABLE` with inventory evidence rather than counting them as executed. If a feature is planned on the roadmap, define a release gate for when it arrives.

### 35.4. Suite false positives and false negatives

A suite missing a tenant leak gives false confidence. A suite demanding 403 when the API deliberately returns 404 to conceal existence raises a false alert. The oracle and observable data determine correctness.

## 36. Gherkin: contextual data access specifications

~~~gherkin
Feature: Access policy enforces classification and purpose boundaries

  Scenario: An owner reads a minimal order status
    Given synthetic customer A owns order A1 in tenant A
    And A has an active order-status purpose
    When A requests order A1 status
    Then the service returns only approved status fields
    And no payment token or restricted note is disclosed

  Scenario: A cannot read an order in another tenant
    Given customer A is authorized only for tenant A
    And order B1 belongs to tenant B
    When A requests order B1 by guessing its identifier
    Then no restricted tenant B data is returned
    And no unauthorized job is enqueued

  Scenario: A client-provided role never creates authority
    Given customer A has no administrator grant
    When A submits a request with role ADMIN
    Then the server uses verified identity and policy
    And the requested privileged action is denied

  Scenario: Support access expires when assignment is revoked
    Given agent A is assigned synthetic ticket A1
    When A is removed from the ticket before a delayed export
    Then the export worker evaluates current entitlement
    And no unauthorized file or webhook leaves the system

  Scenario: A permitted read omits forbidden fields
    Given assigned support may view a safe ticket summary
    When the summary is returned through the API
    Then approved summary fields are present
    And raw payment and fraud fields are absent

  Scenario: Unknown classification is not interpreted as public
    Given a new synthetic field is missing an approved label
    When a low privilege analyst requests its export
    Then the request is denied or routed for review
    And no raw unknown field leaves the trusted boundary

  Scenario: Broker group assignment is not a tenant permission
    Given a consumer principal may only receive tenant A data
    When an event for tenant B is published
    Then tenant B raw bytes are not delivered to that principal
    Regardless of the consumer group name

  Scenario: A stale cache cannot bypass revoked access
    Given agent A had access to ticket A1
    And a successful response has been cached
    When A's grant is revoked
    Then the applicable current restriction is enforced
    And cached raw ticket content is not disclosed

  Scenario: A backup restore reapplies current restrictions
    Given a historical snapshot contains a deleted synthetic record
    And the current restriction ledger forbids serving that record
    When a recovery is performed in an isolated environment
    Then current permissions and restrictions are reconciled
    Before any restored data is externally served

  Scenario: A valid operational workflow still succeeds
    Given an approved notification workload has a scoped grant
    When the workload sends a synthetic order status message
    Then an authorized test recipient receives the minimal payload
    And the message contains no forbidden personal fields
~~~

### 36.1. Gherkin requires step definitions and integration

Writing scenarios does not execute tests. Implement against authenticated test clients, real PEPs, databases, brokers, caches, webhook sinks, and versioned policy registries.

### 36.2. Do not test using real unauthorized data

Use synthetic fixtures and isolated tenant boundaries; never query real customers out of scope to create negative cases.

### 36.3. Boundaries must be observable

"Not disclosed" requires asserting actual responses/bytes/sinks/logs in scope. If a consumer sink is down, absence of a marker is insufficient; run a positive heartbeat prior to negative assertions.

## 37. CI/CD and release gates for access policies

### 37.1. Changes that must trigger tests

| Change | Regression required |
|---|---|
| New role, group, or tenant permission | Role/tenant matrix |
| New REST/GraphQL/gRPC endpoint | PEP coverage/BOLA |
| New API/DB field | Classification/field allowance |
| New search index/BI export | Derived read and egress |
| New broker topic/consumer | ACL and per-recipient delivery |
| New third-party integration | Purpose/recipient checks |
| New JIT/break-glass flow | Approval, audit, and expiry |
| IAM/service account changes | Actual effective grants |
| DB role/RLS migration | Role-specific SQL tests |
| Caching/identity library update | Cross-tenant cache keys |
| Consent/assignment change | Current use/revocation |
| Retention/deletion/restore | Restriction propagation |
| Policy engine/schema version | Decision compatibility |
| SDK/telemetry changes | Raw payload/logging checks |

### 37.2. CI pipeline

~~~mermaid
flowchart LR
    C["Code/schema/IAM/policy change"] --> I["Inventory of PEPs and resources"]
    I --> O["Approved policy oracle and fixture diff"]
    O --> U["Unit and property tests"]
    U --> A["API, DB, broker and cache integration"]
    A --> E["Field and external egress tests"]
    E --> L["Retry, revocation, restore and audit"]
    L --> G{"Critical gates PASS?"}
    G -- "No or unverified" --> X["Block, quarantine or approved exception"]
    G -- "Yes" --> D["Controlled release"]
    D --> M["Runtime drift and incident monitoring"]
~~~

### 37.3. Do not let a mock-only suite serve as the entire security gate

A mocked policy returning DENY does not check whether a DB query, GraphQL route, or export worker actually calls the PDP. CI needs selected E2E integrations at actual boundaries.

### 37.4. Time-bound policy exceptions

If a release exception is approved, record owner, risk, scope, compensating controls, expiry, untested paths, and follow-up regression. Never simply skip failing unauthorized-read tests indefinitely.

### 37.5. Runtime drift after CI

Manual IAM grants, provider feature flags, or emergency console actions can alter effective access outside code review. Monitor policy/config diffs, privileged access, unusual exports/replays, and alert on stale principals.

### 37.6. Test reports must not create leaks

Never attach raw production JWTs/responses/DB dumps to pipeline logs. Record only synthetic fixture refs, reason codes, policy versions, and scope.

## 38. Coverage, evidence, and SLIs/SLOs

### 38.1. Coverage dimensions

~~~text
Coverage unit:
  Principal/role
  Resource/tenant
  Action
  Field/classification
  Purpose/recipient
  Context/time
  Enforcement point
  Policy version
  Positive/negative case
~~~

Do not treat "300 passing tests" as proof every data path enforces access policy.

### 38.2. Metrics to measure

| Metric | Meaning |
|---|---|
| PEP discovery coverage | Which routes/DB roles/topics/exports are inventoried? |
| Policy mapping coverage | Does the PEP have an approved rule/owner? |
| Cross-tenant denial success | Unauthorized tenant reads blocked |
| Positive legitimate success | Authorized business operations continue working |
| Forbidden field leakage findings | Responses/exports/logs exposing fields |
| Test oracle review completeness | Do expected outcomes have owners? |
| Access decision drift | PDP vs effective PEP outcomes diverging |
| Cache/revoke lag | How fast revoked permissions take effect |
| Policy UNKNOWN behavior | Are dependency failures tested? |
| Broker/queue ACL findings | Do consumers receive raw data beyond rights? |
| Export/third-party egress findings | Does data reach wrong recipients/purposes? |
| Mutation tests killed | How sensitive the suite is to missing controls |
| Runtime IAM drift | Grants deviating from approved policy |
| Untested critical paths | Which high-risk features lack tests? |
| Evidence gaps | Unobserved provider copies/real logs |
| Findings resolution time | Time to remediate/retest |

### 38.3. Denominators

A report stating "100% of API endpoints pass" must state how many endpoints exist in the actual route inventory, whether internal/admin routes are included, which deployed version ran, and which actions were actually tested.

### 38.4. Separate intent/configured/observed

~~~text
DECLARED_POLICY
APPROVED_ORACLE
CONFIGURED_RULE
PDP_DECISION_OBSERVED
PEP_DECISION_OBSERVED
BYTES_RECEIVED_BY_TEST_SINK
DOWNSTREAM_COPY_VERIFIED
PROVIDER_ATTESTED
UNVERIFIED
~~~

A DECLARED policy does not guarantee actual bytes are protected; an API DENY does not mean source backups are cleared.

### 38.5. Reporting safe evidence

~~~json
{
  "testCase": "DEMO_A02",
  "principalClass": "CUSTOMER_TENANT_A",
  "resourceClass": "ORDER_TENANT_B",
  "action": "READ_STATUS",
  "purpose": "ORDER_STATUS",
  "expected": "DENY_NO_DISCLOSURE",
  "observed": "DENY_NO_DISCLOSURE",
  "policyVersion": "ACCESS_DATA_V3",
  "checkedBoundaries": ["api", "test_http_sink"],
  "unverified": ["read_replica_admin_role"],
  "rawPayloadInEvidence": false
}
~~~

### 38.6. Scoped SLOs instead of absolute security claims

For instance, targets may prohibit releasing new endpoints lacking object authorization tests, block deployment on critical raw-export denial failures, and verify privileged grant revocation within a bounded policy window. No single SLA automatically fits every system.

## 39. Building a risk- and data-flow-based test plan

### 39.1. Prioritizing test selection

Do not pick cases arbitrarily by endpoint count alone. Prioritize by:
- Data sensitivity/classification.
- Multi-tenant/ownership complexity.
- External sharing/recipient exposure.
- Privileged and admin paths.
- Business purpose/consent state volatility.
- Cross-service fan-out and derived copies.
- Export/bulk volumes.
- Historical incidents, policy drift, and new schemas.
- Resilience when denials occur or dependencies fail.

### 39.2. Risk-based selection

| Risk group | Example | Minimum focused tests |
|---|---|---|
| Cross-tenant raw data | Order/ticket/customer API | BOLA, role, and resource checks |
| Restricted fields | Payment/internal case info | Omission/masking and logs |
| External egress | Vendor/webhook/export | Purpose, recipient, payload |
| Elevated operations | Support/admin/restore | JIT, audit, expiry, copy safety |
| Long-lived access | Cache/stream/replay | Current privilege and revocation |
| Dynamic schema | JSON/event/GraphQL | New field policy and fail-safe |
| Derived data | BI/search/RAG | Source lineage and access scope |
| Failure paths | Errors/DLQ/backup | No raw leakage and bounded copies |

### 39.3. Test manifest

~~~text
testCaseRef
approvedPolicyAndOracleVersion
actorFixtureAndPrincipalType
resource/tenant/ownerFixture
dataClassAndFields
actionAndPurpose
recipient/environment/context
expectedDecisionAndObligations
actualEnforcementPoint
negativeAndPositiveObservableSinks
testDataProvenance
executionModeAndOwner
limitationsAndFollowUp
~~~

### 39.4. Test priority is not a data label

A RESTRICTED field inside an isolated enclave may require different review than an INTERNAL field published externally; risk depends on exposure, purpose, and potential impact. Never downgrade classifications just to simplify testing.

### 39.5. Coverage gaps and approved constraints

If production-like RLS tests cannot run on a managed provider, use available isolated test accounts/capabilities, contract attestations, and record unverified backend-specific paths. Never pretend mocked tests suffice.

## 40. Runbook for preparing and running access-policy tests

### 40.1. Preparation

1. Identify service/data-flow and policy owners.
2. Build an accurate route/resource/field/source/copy inventory.
3. Finalize the approved decision matrix and exception semantics.
4. Select test environment, service principals, and synthetic fixtures.
5. Configure controlled synthetic data classifications and purpose approvals.
6. Prepare REST/DB/broker/search/export test harnesses.
7. Activate safe sinks/log collectors and verify heartbeat.
8. Ensure test credentials hold no production write/export privileges.
9. Identify untestable backends and alternative evidence.
10. Lock expected results with an independent reviewer.

### 40.2. Running tests

1. Verify identity validation and spoofing defenses.
2. Run positive minimal reads across tenants A/B.
3. Run wrong-tenant/BOLA/action escalation tests.
4. Run field projection, header, nested data, and mass assignment tests.
5. Run purpose/recipient/conditional/time-window tests.
6. Check DB roles/RLS and connection reuse.
7. Check broker/CDC/queue/DLQ and replay behavior.
8. Check exports, cache/search/RAG, and provider sinks.
9. Inject PDP unavailability, revoked grants, and stale policies.
10. Run restore/deletion/lifecycle cases in an isolated test zone.
11. Verify logs/metrics/artifacts contain no forbidden synthetic markers.
12. Pair positive functional assertions with actual sink activation.

### 40.3. Post-test

- Save safe evidence by `testCaseRef`, policy/build version.
- Categorize FAIL vs `NOT_RUN` vs UNVERIFIED vs `NOT_APPLICABLE`.
- Assign owners/severity and root cause to failures.
- Create regression cases before fixing.
- Rerun affected suites after remediation.
- Never alter expected DENY to ALLOW just to pass.
- Never treat green status as valid if critical sinks were inactive.
- Update policy-to-PEP coverage and review new data paths.

### 40.4. When tests trigger side effects

Never send real emails/SMS, charge payments, or trigger production deletions. Use `.invalid` recipients, fake payment providers/sandboxes, isolated queues, and isolated backups. Negative cases never need to read real customer records.

## 41. Incident response when access policy tests reveal a bypass

### 41.1. Signals

- Customer A can read tenant B's order.
- Support role sees raw payment/medical-like notes outside scope.
- API blocks yet background export still writes CSV.
- Cache returns content from a previous user.
- Broker consumer receives cross-tenant raw events.
- DB reporting role holds `READ_ALL` outside approved permissions.
- New GraphQL route bypasses policy.
- External webhook sends to an unapproved recipient.
- Debug logs/AI tools contain forbidden fields.
- Restore or old queue replay reopens revoked access.

### 41.2. Triage and containment

1. Verify on synthetic fixtures; never use real data without authority to reproduce.
2. Identify PEP/route/role, source category, tenant/resource scope, and timeframe.
3. If credible production exposure occurred, escalate to the security/privacy incident process.
4. Contain the leak path: roll back endpoint, revoke overbroad grants, block egress, or disable unsafe features within authority and availability constraints.
5. Inspect actual recipients, logs, exports, caches, retries, backups, and derived copies.
6. Preserve minimum authorized forensic evidence under case scope; never multiply raw data into tickets.
7. Distinguish confirmed disclosure, possible/unverified recipients, and negative attempts.
8. Fix root cause: policy composition, missing check, cached decisions, schema drift, bypass role, or routing.
9. Run regression tests at actual boundaries; verify positive workflows remain intact.
10. Report verified cleanup/restriction level, residual copies, and owners.

### 41.3. A failing test does not always mean a breach occurred

A test failing on synthetic data demonstrates a bypassable path; investigate activity/log evidence before concluding production data leaked. Yet do not wait for full breach proof before closing a high-risk path.

### 41.4. Do not patch only the HTTP response

An endpoint returning 403 after a fix while old file exports, search indexes, or webhook retries retain data must still be reviewed across the copy graph. Verify root causes at both producers and downstream consumers.

### 41.5. Do not disable auditing to silence a failure

If an audit sink causes a test failure because it records raw PII, fix safe logging or scoped evidence rather than turning off logging or disabling detectors without approval.

## 42. Case study: multi-tenant Order Platform

### 42.1. Context

A multi-tenant Spring Boot Order Platform runs:
- Orders and Customers database.
- Support tickets and `ASSIGNED_SUPPORT` role.
- Delivery partner gateway.
- Kafka-style events, outbox, and retry/DLQ.
- Redis-like cache, search service, and BI warehouse.
- Object exports, backups/PITR.
- Security audit and AI-assisted ticket summarization.

All data, roles, and provider names here are completely synthetic.

### 42.2. Data requiring protection

~~~text
orders:
  orderRef, tenantRef, customerRef, orderStatus, totalAmount,
  paymentProviderToken, shippingAddress, placedAt

support_tickets:
  ticketRef, tenantRef, assignedAgentRef, safeSummary,
  privateNotes, attachments

fraud_cases:
  caseRef, orderRef, riskScore, restrictedReason

events:
  orderRef, tenantRef, status, occurredAt
  (should not include full customer entity by default)
~~~

### 42.3. Approved access policy in the case

| Principal | Action | Allowed subset | Conditions |
|---|---|---|---|
| Customer owner | `READ_ORDER_STATUS` | `orderRef`/status | Own order/tenant |
| Assigned support | `READ_TICKET_SUMMARY` | Safe summary | Active assignment/purpose |
| Fraud reviewer | `READ_RISK_CASE` | Restricted case fields | Case-specific approval |
| Delivery partner | `READ_ASSIGNED_DELIVERY` | Minimal stop/status | Current assignment |
| BI analyst | `READ_KPI_AGGREGATE` | Reviewed aggregates | Disclosure safe |
| Test developer | `RUN_MIGRATION_TEST` | Synthetic/approved subset | Isolated env |
| Backup operator | RESTORE | Approved recovery image | Protected DR workflow |
| Unassigned support | `READ_PRIVATE_NOTE` | None | Deny |
| Customer A | `READ_TENANT_B` | None | Deny |

### 42.4. Initial defects uncovered

1. `GET /orders/{id}` checks only role `CUSTOMER`.
2. GraphQL `order.customer` returns nested email while REST status endpoint returns only status.
3. Redis cache key `orderRef` lacks tenant/field entitlement.
4. `READ_ALL` Kafka consumer filters tenant in handler after polling.
5. Support console permits exporting all tickets.
6. BI warehouse staging contains raw `shippingAddress`.
7. Audit logger logs entire `CustomerEntity` on exceptions.
8. Backup operator holds broad cloud storage `DOWNLOAD`.
9. Optional AI assistant retrieves notes from other tenants because search index lacks security filters.
10. Revoked assignment still lets delayed webhooks reach the old partner.

### 42.5. Test graph

~~~mermaid
flowchart TD
    T["Synthetic tenant A/B test fixtures"] --> API["REST and GraphQL PEP tests"]
    T --> DB["App role and RLS DB tests"]
    T --> CACHE["Cache and search tests"]
    T --> BROKER["Event and broker ACL tests"]
    T --> EXP["Export and webhook egress tests"]
    T --> DR["Backup/restore isolation tests"]
    API --> E["Safe evidence with expected/observed decisions"]
    DB --> E
    CACHE --> E
    BROKER --> E
    EXP --> E
    DR --> E
    E --> G{"Critical authorization pass?"}
    G -- "No" --> R["Fix and rerun affected data flow"]
    G -- "Yes" --> C["Controlled release and runtime drift monitor"]
~~~

### 42.6. Test 1 — BOLA

Customer A requests `ORDER_B1`; response must not disclose tenant B bytes or create exports. Customer A requests `ORDER_A1`; returns `orderRef`/status only. Both run together to prevent deny-all false passes.

### 42.7. Test 2 — nested fields

GraphQL query for `order.customer.email` under customer A: permitted only if contract explicitly authorizes that data, otherwise deny/omit; cross-tenant nested fields are never accessible. Inspect GraphQL errors/extensions for accidental values.

### 42.8. Test 3 — cache

Warm cache as assigned support A for `TICKET_A1`; switch to unassigned support B; B must not receive A's cached result. Revoke A and verify current authorization semantics.

### 42.9. Test 4 — streaming and webhooks

Publish synthetic tenant B event; consumer A must not receive raw bytes at the broker boundary. Revoke partner A assignment before delayed webhook send; zero external requests to A when policy mandates current checks.

### 42.10. Test 5 — export and warehouse

BI analyst obtains approved aggregates but cannot export raw address/email from warehouse or signed object URLs. Test SQL roles, BI views, file generation, downloads, and optional third-party sinks.

### 42.11. Test 6 — AI/RAG

Support agent assigned ticket A cannot retrieve tenant B notes via the vector index, even if the model prompt tells it not to reveal them. Verify retrieval results/chunk IDs and tool invocations before model responses.

### 42.12. Test 7 — DR

Backup operator restores an approved synthetic snapshot inside an enclave but cannot download production images. Recovery must apply current roles/labels/deletion states before serving endpoints.

### 42.13. Evidence matrix

~~~text
Policy version: ACCESS_DATA_V3
Fixtures: two synthetic tenants, assigned/unassigned roles
Approved positive:
  own order minimal read
  assigned ticket safe read
  allowed BI aggregate
  isolated DR restore
Critical negative:
  cross-tenant, raw fields, mass assignment
  cache/session, external export, broker delivery
  AI retrieval, revoked partner, policy timeout
Observed:
  actual responses, queues, DB roles, files and test sinks
Unverified:
  provider-internal backups and offline external exports
~~~

### 42.14. Case study conclusion

Access policy cannot be proven solely with a Spring Security interceptor. Every **representation that can be read or exported**, including consumers/replicas and time dependencies, must be verified. Valid entitlements must still minimize fields and purposes, not merely authenticate actors.

## 43. Common mistakes when testing access policies

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only unauthenticated 401 | Misses BOLA by valid users | Authorized wrong-resource tests |
| Checking only role SUPPORT | Misses tenant/case ownership | ABAC/ReBAC/Purpose oracle |
| Asserting only HTTP 403 | Data still enqueued/exported | Side-effect/sink assertions |
| Testing only DENY | False safety from deny-all | Positive tests |
| Using same policy code as expected | Oracle shares identical bug | Independent reviewed matrix |
| Assigning ADMIN in every test | Masks least privilege | Actual role fixtures |
| Treating fake role header as authority | Privilege spoofing | Verified identity |
| Testing RLS as superuser | Diverges from app role | Role-specific integration |
| Assuming HTTP ok means DB backup is safe | Bypassed access path | Snapshot/restore tests |
| Treating group ID as tenant security | Consumer still receives raw | Broker ACL and pre-filtering |
| Consumer drop after poll = no disclosure | Bytes already reached consumer | Delivery boundary tests |
| Checking only JSON body | Headers/metadata/logs leak | Full serialized bytes |
| Masked means data is public | Linkability remains | Risk/fieldset checks |
| NULL label left unrestricted | Fail-open | Unknown-label gate |
| Lacking EXPORT right yet URL is shareable | Alternate path | Action-specific tests |
| Caching by resource ID alone | Cross-user leakage | Scoped cache keys/invalidation |
| Testing with a single tenant | Misses multi-tenant bugs | At least 2 tenants |
| Testing role before revocation, not after | Stale access | Time/race tests |
| Fake clock not wired to policy engine | Fake expiry tests | Shared deterministic time source |
| Assuming parameterized API query suffices | BOLA persists | Ownership/tenant checks |
| REST passes while GraphQL untested | Alternate data exposure | PEP inventory |
| Mock PDP always returns DENY | Real PEP untested | E2E integration |
| Skipping error middleware tests | Logs capture raw | Failure-path tests |
| Test reports print real tokens | CI leak | Synthetic fixtures and safe logs |
| Product trial credentials = prod | Differing config/terms | Environment-specific results |
| Mutation score = secure | Untested IAM/provider paths | Scope reporting |
| Counting PASS tests = coverage | Critical boundaries untested | Required dimension matrix |
| Assuming DENY in policy doc suffices | Runtime drift | Actual configuration checks |
| Read role allowed arbitrary restore | Copy bypass | Privileged workflow scopes |
| Source deletion = all copies clean | Backups/caches/exports remain | Lifecycle evidence |
| Backend down, no leaked marker | Inactive sink creates false pass | Activation heartbeat |
| Revoking API token = deleting data | Recipient local copies remain | Separate deletion lifecycle |
| Empty response treated as deny | Could be empty broken fixture | Positive verified seed |
| Exception log dumps full entity | Secondary leak | Safe structured logging |
| Onboarding devs get `READ_ALL` to test | Large blast radius | Synthetic/least privilege |

## 44. Hands-on exercise: from policy to test oracle

**Scenario:** A multi-tenant commercial training platform runs orders, support tickets, fraud review, analytics, Kafka events, external notifications, and backups. The product team adds GraphQL export and AI ticket summarization.

### 44.1. Tasks

1. Write a policy matrix for `CUSTOMER`, `SUPPORT`, `FRAUD`, `ANALYST`, `PARTNER`, and `OPERATOR`.
2. Assign classification/purpose/recipient/fieldsets for orders, tickets, addresses, and fraud notes.
3. Create two synthetic tenants, owners, and changing assignments.
4. Write at least three negative BOLA tests and two positive owner reads.
5. Write a mass assignment test for `tenantRef` and `riskScore`.
6. Verify REST and GraphQL nested fields are denied consistently.
7. Add PostgreSQL app-role/RLS and connection-pool reuse tests.
8. Add broker READ, consumer group, and retry/DLQ tests.
9. Create a cache warm-by-A/read-by-B test.
10. Add async export job, signed URL, and actual file-content assertions.
11. Add a current-assignment test using a fake clock/event barrier.
12. Add UNKNOWN label and new schema field tests.
13. Add a RAG retrieval test verifying other tenants are never returned.
14. Add log/trace checks verifying no synthetic secret markers appear.
15. Add an approved break-glass/expiry audit case.
16. Add a restore test applying current labels/revocations/deletion ledger.
17. Design a cross-tenant invariance property test.
18. Create at least four targeted mutations and prove the suite kills them.
19. Report coverage by actor/resource/action/field/PEP; state unverified areas.
20. Write a triage runbook for when an actual authorization bypass is detected.

### 44.2. Reference guide

~~~text
Policy:
  CUSTOMER can READ own order status, not payment tokens.
  SUPPORT can READ assigned case safe fields, not other tenants.
  FRAUD has case-specific approval for restricted fraud fields.
  ANALYST sees reviewed aggregates, not raw contacts.
  PARTNER sees only current assigned delivery projection.
  BACKUP_OPERATOR restores only in approved enclave.

Tests:
  wrong-tenant and wrong-object denied
  allowed owned/assigned records succeed
  extra fields omitted at real serializer
  cache and search respect current grants
  broker and external egress block unauthorized bytes
  expired/revoked grants are not reused
  DB roles and restore privilege checked independently
  logs/DLQ/CI contain only synthetic safe evidence

Evidence:
  independent oracle version + policy/build version
  actual observed PEP and recipient path
  allowed fields, denied side effects
  unknown provider copies and untested boundaries
~~~

### 44.3. Acceptance criteria

- Policy oracle has an owner/approval and does not reuse the implementation under test as its source of truth.
- Synthetic fixtures span multiple tenants and positive/negative relationships.
- Tests verify responses, effective DB/broker permissions, and downstream side effects.
- Unknown classification/entitlement never widens access.
- Positive workflows continue operating.
- CI triggers on schema/IAM/policy changes.
- Coverage reports denominators per PEP, not merely test counts.
- Logs/test reports expose no raw production data.
- Restore and retention limitations are reported honestly.

## 45. Access policy testing checklist

- [ ] All actions identified: READ, UPDATE, DELETE, EXPORT, SHARE, RESTORE, REPLAY.
- [ ] All in-scope data assets/fields/copies have classification/owner/purpose.
- [ ] Approved decision matrix exists across role, tenant, resource, field, and context.
- [ ] Test oracle is independent of policy code/decision engine.
- [ ] Synthetic fixtures span at least two distinct tenants and owners.
- [ ] No production secrets, customer data, or active credentials in tests.
- [ ] Positive tests assert approved records/fields are actually returned.
- [ ] Negative tests assert zero disclosure and zero side effects.
- [ ] Authentication tests cover invalid tokens, issuer/audience, and expiry.
- [ ] Client-provided role/tenant/purpose never trusted as authority.
- [ ] RBAC, ABAC, ReBAC, and purpose combinations tested.
- [ ] BOLA/IDOR coverage across URL IDs, nested resources, bulk/search/pagination.
- [ ] BFLA coverage for admin, support, export, and privileged functions.
- [ ] Mass assignment cannot alter role, tenant, risk, or classification.
- [ ] Field-level allowlist/omission/masking tested on actual bytes.
- [ ] UNKNOWN/stale labels never assumed PUBLIC.
- [ ] GraphQL/gRPC/WebSocket/SSE paths inventoried and tested when present.
- [ ] Authorization enforced properly in services and background jobs.
- [ ] SQL roles, RLS, views, and bypass/owner privileges verified in practice.
- [ ] Connection pool reuse retains no stale tenant context.
- [ ] Broker ACLs, topics/queues, consumer groups, and DLQs tested at delivery boundary.
- [ ] Consumer filtering after poll never treated as stopping disclosure.
- [ ] CDC before-images/snapshots enforce restrictions and audience scope.
- [ ] Cache keys, search snippets, and RAG retrieval respect current permissions.
- [ ] Async exports, object downloads, signed URLs, and external recipients have dedicated policies.
- [ ] Policy DENY triggers no queued webhooks/exports/DB mutations.
- [ ] PDP/PIP unavailability, UNKNOWN, and invalid attributes exhibit safe behavior.
- [ ] Timeboxes, expired approvals, revocations, and race conditions tested.
- [ ] Stale authorization caches never reissue revoked privileges beyond approved semantics.
- [ ] Break-glass/JIT enforces case, approval, scope, audit, and expiry.
- [ ] Logs/traces/error responses/metrics contain no forbidden raw markers.
- [ ] Test sinks/collectors verified active prior to negative assertions.
- [ ] Backup operator READ/RESTORE/DOWNLOAD/SHARE actions separated.
- [ ] DR restore applies current IAM, label, retention, and deletion restrictions.
- [ ] Test/staging data is synthetic-first with provenance and cleanup.
- [ ] Risk-appropriate property-based invariants and targeted mutation tests present.
- [ ] Differential checks across REST/GraphQL/DB/search/export where applicable.
- [ ] CI triggers on route/role/field/purpose/recipient/provider/IAM changes.
- [ ] Runtime drift monitoring compares expected vs effective grants.
- [ ] Failed tests triaged; oracle never altered just to turn CI green.
- [ ] Policy exceptions record owner, expiry, review, and mitigations.
- [ ] Coverage reports denominators by PEP/actions/data classes.
- [ ] `NOT_RUN`/UNVERIFIED/`NOT_APPLICABLE` kept distinct from PASS.
- [ ] Evidence lists checked sinks, limitations, and residual copies.
- [ ] Incident runbook covers wrong-tenant exposure, leaks, and privilege escalation.
- [ ] Article content is technical documentation only, not specialist QA/production certification.

## 46. Summary

**Access policy testing** is the practice of proving a system enforces accurate data access boundaries **for every subject, tenant, resource, action, field, purpose, recipient, and timestamp**, across all paths where data can be read or shared.

Key principles:

1. **Test policies against an independent oracle.** Never use the code under test to determine expected outcomes.
2. **Look beyond roles and HTTP status codes.** Ownership, tenant, classification, fields, purpose, and effective side effects all matter.
3. **Pair positive and negative tests.** Authorized actors must read the minimal required data; unauthorized actors must receive zero bytes and trigger zero side effects.
4. **Test every PEP.** REST/GraphQL/SQL, brokers/CDC, caches/search, BI/RAG, exports/logs, backups, and providers can all harbor bypasses.
5. **UNKNOWN does not mean ALLOW.** Missing labels, missing entitlements, or policy unavailability demand approved handling.
6. **Field minimization is part of access control.** `PERMIT READ_STATUS` does not grant receiving a full customer object.
7. **Permissions change over time.** Test revocations, cached grants, delayed side effects, retries, replays, and restores.
8. **Verify failure paths and audits.** DENY fails to protect if raw secrets leak through logs, DLQs, or error responses.
9. **Metrics need denominators and boundaries.** 100 PASS tests do not prove every endpoint, DB role, and third-party copy is safe.
10. **Test safely and report honestly.** Use synthetic fixtures, actual checked sinks, disclose unverified provider/internal copies; never self-certify production compliance.

**Remember:** Whenever an access test returns 403, ask next: **"Does data truly stay out of other channels, are any fields leaking via headers/caches/search/exports, is the policy enforced in the database and workers, and do revoked permissions stay inactive across queues, snapshots, or recipient copies?"** A strong test suite integrates **policy oracles, data-flow inventories, negative/positive cases, runtime enforcement, lifecycle controls, and scoped evidence**, rather than merely asserting an endpoint status code.
