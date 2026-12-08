# Cross-Tenant Access Tests for Every Endpoint

In the **Tenant isolation** chapter of the `SECURITY_API_SECURITY` module, cross-tenant testing verifies that a principal belonging to one tenant cannot read, modify, delete, infer, or cause side effects on another tenant's data. Testing must cover every endpoint and every data access path, not merely single-record detail endpoints. An API might properly protect `GET /orders/{id}` while still leaking data through lists, search, exports, nested resources, GraphQL resolvers, file downloads, or background jobs.

The goal is to turn the tenant boundary into an automatically verifiable property: for every operation, the server returns data and performs side effects strictly within the principal's allowed tenant and relationships. This article explains how to inventory endpoints, create multi-tenant fixtures, construct a test matrix, verify both responses and system state, and integrate tests into CI.

## 1. Defining What Must Be Proven

Cross-tenant access tests verify boundaries between tenants across the entire request lifecycle. A request is properly rejected only when all of the following conditions hold simultaneously:

- No out-of-scope tenant data is returned, including nested fields, metadata, counts, facets, snippets, or resource existence status if policy requires hiding it.
- No out-of-scope resource content is returned, and no modifying action or side effect occurs on that resource.
- No unintended messages, jobs, files, transactions, or external service calls are created.
- Client-declared tenant IDs are never used as a basis for granting permissions.
- Caches, cursors, tokens, file URLs, or background tasks do not carry permissions from another tenant into the current request.
- No data leaks through logs, error responses, headers, traces, or indirect access channels.

Do not equate "response is `403` or `404`" with "tenant isolation is guaranteed." The response code is only part of the outcome. An endpoint might return `404` while still creating a record, emitting an event, or sending an email before rejecting. Tests must verify both persisted data state and side effects.

### 1.1. Distinguishing Tenant Isolation from Intra-Tenant Access

Two types of checks must be covered separately:

| Check Type | Question | Example |
|---|---|---|
| Cross-tenant | Can a principal of tenant A touch tenant B's data? | User A attempts to read an order belonging to B |
| Intra-tenant authorization | Does a principal within the same tenant hold the right permission on the object? | Viewer of A attempts to delete a project only an owner may delete |

A user may be a member of multiple tenants. In that case, membership in tenant B does not automatically expand permissions in tenant A. Tests must verify permissions according to the active tenant and specific object relationships.

### 1.2. Identifying Intentionally Global Endpoints

Not every endpoint belongs to a tenant. For example, a service status page, country directory, or API documentation may be global resources. For each such endpoint, document why tenant filtering does not apply, which data is allowed to be public, and which permissions are required if the endpoint is not open to everyone.

Never leave an endpoint untested simply because its tenant has not been determined. Being "global" must be a reviewed design decision with corresponding tests, not a default fallback for uncategorized routes.

## 2. Inventorying Endpoints and Access Paths

To test every endpoint, you must first maintain a complete inventory. Use OpenAPI specifications, router/controller mappings, and actual handler lists to build the inventory. OpenAPI is a good starting point, though it can miss internal endpoints, GraphQL, websockets, webhooks, actuators, download routes, or job consumers.

For each operation, record the following information:

| Field | Details to Record |
|---|---|
| Operation ID | Stable identifier in OpenAPI or router |
| Method and path | E.g., `GET /v1/tenants/{tenantId}/orders/{orderId}` |
| Resource | Order, invoice, project, file, report... |
| Tenant source | Verified claim, tenant context, or looked-up membership |
| Authorization | Functional permissions, membership, ownership, relationship |
| Inputs | Path, query, header, body, file, cursor, webhook payload |
| Effects | Read, write, delete, emit event, call external service, create job |
| Indirect channels | Cache, search, export, signed URL, queue, GraphQL... |
| Rejection result | `403`, `404`, or error code per contract |
| Test ID | Test name or test group proving the tenant boundary |

Classify operations by behavior to choose appropriate tests:

- **Read detail:** read a single resource by ID.
- **Read collection:** lists, pagination, search, filters, counts, autocomplete.
- **Write:** create, update, delete, state transitions, upload.
- **Bulk:** operate on multiple IDs in a single request.
- **Nested:** child resource accessed via parent resource.
- **Async:** exports, imports, reports, jobs, or deferred message processing.
- **Indirect:** file downloads, caches, GraphQL, websockets, webhook callbacks, or auxiliary endpoints.

An operation can belong to multiple categories. For instance, creating an export is a write when creating the job and a read when the worker gathers data; both phases must be tested.

### 2.1. Do Not Scan Only Public Controllers

The inventory must include all routes and processing flows capable of accessing tenant data:

- REST controllers and administrative endpoints.
- GraphQL queries, mutations, field resolvers, and subscriptions.
- Websocket message handlers and channel subscriptions.
- Inbound webhooks from partners and outbound callbacks to partners.
- File downloads/uploads and signed URLs.
- Exports/imports, scheduled tasks, and background workers.
- Search, reporting, analytics, and statistics endpoints.
- Internal service-to-service APIs.

For every channel, identify how identity and tenant context are propagated. An internal message still requires source and scope verification; passing through a queue or private network does not automatically make data trustworthy.

## 3. Creating Fixtures with at Least Two Independent Tenants

Fixtures are the baseline data used by tests. A good fixture must clearly distinguish tenants, memberships, and ownership.

Example dataset:

| Component | Tenant A (`acme`) | Tenant B (`globex`) |
|---|---|---|
| User owner | `alice-a` | `bob-b` |
| User viewer | `viewer-a` | `viewer-b` |
| Project | `project-a` | `project-b` |
| Order | `order-a` | `order-b` |
| File | `file-a` | `file-b` |
| Membership | Active | Active |

Add edge cases:

- User with active memberships in both A and B, holding different roles in each tenant.
- User whose membership in A was revoked, while still holding an old token or cursor.
- User belonging to neither tenant.
- Service principal granted access to only one tenant.
- Child object with a valid ID belonging to a different parent or tenant.
- Two tenants having resources with the same name; if the system allows identical IDs across tenant namespaces, seed matching IDs in both tenants to test composite keys.
- Objects transferred across tenants or logically deleted per business state.

Do not reuse fixtures in a way that creates test order dependencies. Each test or test class needs isolated data, clean state resets, and traceable IDs rather than untraceable random IDs in failure output.

### 3.1. Binding Tenant Context to Principals

Create test tokens/sessions corresponding to each principal. Tenant claims in tokens should only be relied upon after testing that the security layer validates the token. If the API permits selecting a tenant via path or header, test that the server verifies the principal's membership in the requested tenant.

Include at least the following pairs:

| Authenticated Principal | Requested Tenant | Objective |
|---|---|---|
| User A | A | Valid flow within own tenant |
| User A | B | Attempt to switch tenant to another scope |
| User B | A | Attempt reverse cross-tenant access |
| User A and B | A then B | Verify permissions are evaluated per active tenant |
| User with revoked membership A | A | Verify old permissions expire per policy |
| Service A | B | Verify service cannot expand its scope |

If a token represents only a single tenant, sending a different tenant in the path/header must be rejected. If a principal can choose a tenant, the server must look up membership and build a new tenant context after verification. Tests must accurately reflect the system's semantics.

## 4. Cross-Tenant Test Matrix per Operation

No single payload fits every endpoint. Combine operation type, input data location, resource relationships, and side effects to design test cases. The goal is at least one tailored tenant isolation test per operation, expanding further when an endpoint has multiple access paths.

### 4.1. Baseline Matrix by Behavior

| Operation Type | Valid Test | Mandatory Cross-Tenant Test | What to Verify |
|---|---|---|---|
| GET detail | User A reads object A | User A requests object B | No B data in response or metadata |
| GET list | User A views collection A | Collection contains A and B data | Only allowed records returned; counts/cursors also accurate |
| Search/filter | Search object A | Query matches both A and B objects | No hits, snippets, facets, or totals leaked from B |
| POST create | User A creates object in A | Send `tenantId=B` or parent ID belonging to B | Object is not created in B |
| PUT/PATCH | User A updates object A | User A updates object B | B's data unchanged; no side effects |
| DELETE | User A deletes object A | User A deletes object B | Object B intact and no delete event emitted |
| Nested resource | User A acts on child A under parent A | Pair parent A with child B or parent B with child A | Both parent-child relationship and tenant checked |
| Bulk | User A acts on list of A IDs | Mix A and B IDs | Result obeys all-or-nothing/partial semantics |
| Export | User A creates export A | Try filter, ID, or job scope B | File contains only allowed data |
| File download | User A downloads file A | Use file ID or signed URL of B | Cannot download B's content |
| Async job | User A creates job A | Job references B's resource or membership revoked | Worker re-verifies tenant and grants per policy |

### 4.2. Systematic Request Mutations

For endpoints with a tenant context, mutate each data source that can influence scope:

- Path tenant ID: swap A to B.
- Path resource ID: keep tenant A while replacing ID with object B.
- Parent/child ID: combine parent A with child B.
- Query parameter: inject `tenantId=B`, `ownerId`, or other supported filters.
- Header: tamper with tenant header, organization header, or custom scope header.
- JSON body: add or modify `tenantId`, `ownerId`, `createdBy`, `accountId`.
- Bulk array: mix IDs from A, B, and nonexistent IDs.
- Cursor/page token: reuse a cursor issued in tenant A within tenant B.
- File metadata: swap object key, storage path, or resource reference.
- Webhook/job payload: swap tenant/resource references and verify signatures or producer identity.

Test only fields relevant to the endpoint's contract and architecture. If a field is unsupported, the test should verify that the request is rejected or the field is ignored strictly per contract. Do not assume every endpoint must accept `tenantId` in the body.

### 4.3. Test Both Valid and Nonexistent IDs

A test using only random nonexistent IDs may miss BOLA. Always include cases using real IDs from another tenant, as that is the most critical check. Simultaneously test nonexistent IDs to confirm the API does not produce differing responses that leak resource existence when policy requires hiding it.

Even when IDs are global and cannot collide across tenants, the tenant predicate must still be enforced. UUID unpredictability or uniqueness does not replace authorization.

## 5. Testing Reads: Detail, List, Search, and Metadata

Reading data is not limited to retrieving a single record's contents. Auxiliary fields can reveal the existence or scale of another tenant's data.

### 5.1. Detail Endpoints

For `GET /orders/{orderId}`, execute at least two requests: user A reads `order-a` successfully and user A attempts to read `order-b`. Rejection must match the contract, e.g., `404` to conceal resource existence or `403` when policy allows disclosing existence. Verify the response contains no customer name, amount, status, tenant ID, or error details from order B.

If the endpoint returns objects with nested relationships, inspect nested customer, payment, attachment, comment, and audit metadata as well. A parent object belonging to A must never allow serializers to return nested objects belonging to B due to corrupted data links.

### 5.2. Collections and Pagination

Seed interleaved A and B data, then call the list endpoint as principal A. Verify every returned element belongs to A's allowed set. Do not check only the first page: iterate across multiple pages and ensure no record from B appears on subsequent pages.

Verify:

- `totalElements`, `totalCount`, or total result counts include only data the caller is allowed to see.
- `nextCursor` and `previousCursor` do not encode or reference B's data in an exploitable way.
- Cursors issued in A cannot bypass filters when used in B.
- Sorting, grouping, and pagination execute over the permission-filtered dataset.
- No tenant names, owners, IDs, or metadata from B appear in page summaries.

An implementation that filters data after querying the entire collection might return the right items yet still leak counts, waste resources, and introduce races. Integration tests must verify proper query/repository scoping or database results, not rely solely on UI checks.

### 5.3. Search, Filters, Autocomplete, and Aggregations

Search indexes and reporting stores must apply tenant filters server-side. Test queries whose keywords match records in both A and B, then verify:

- Hits contain only documents the caller is allowed to see.
- Snippets and highlights contain no content from B.
- Facets, buckets, group counts, and totals disclose no out-of-scope data.
- Autocomplete never suggests customer names, projects, or documents from B.
- Filters such as `owner`, `status`, and `createdBy` cannot broaden the scope.
- Exporting search results uses the same policy as the search endpoint.

Aggregations can leak information even without returning individual records. If a report reveals tenant B's transaction count or revenue, that is still a cross-tenant leak.

## 6. Testing Writes and Side Effects

For create, update, delete, or state transition endpoints, a rejection response is not enough. Capture state before the request and compare it afterward.

### 6.1. Create

Send a resource creation request in tenant A while injecting `tenantId=B`, `ownerId` belonging to B, or a parent ID belonging to B. Verify the server takes tenant and actor from the security context rather than trusting client-supplied fields.

The expected outcome may be rejecting unknown fields, ignoring server-managed fields, or rejecting out-of-scope parent relationships per contract. Regardless of the chosen semantics, the new object must never be created in B or linked to B's resources.

### 6.2. Update and Delete

Against object B, user A attempts to modify normal fields, sensitive fields, and states. Verify:

- Stored values remain unchanged.
- `updatedAt`, version, or audit rows are not unexpectedly modified.
- No `OrderUpdated`, `ResourceDeleted`, or equivalent events are emitted.
- No external service calls, notifications, or background tasks are triggered.
- The response does not return a representation of object B.

If the endpoint uses optimistic locking, test both valid and stale versions to ensure conflict handling does not bypass the tenant predicate.

### 6.3. Bulk Operations

With a list `[objectA1, objectB1]`, the contract must specify all-or-nothing or partial success.

- **All-or-nothing:** if any ID is out of scope, zero objects are modified.
- **Partial success:** only objects authorized for the caller are processed; the response reports per-item outcomes without leaking details about out-of-scope IDs.

Random behavior depending on ID order or transaction boundaries is unacceptable. Also test duplicate IDs, nonexistent IDs, and large lists near size limits.

### 6.4. Side Effects Must Be Verified Explicitly

Depending on the business domain, check counts or contents of:

- Outbox events and queued messages.
- Emails, SMS, push notifications, or webhooks dispatched.
- Payments/refunds, inventory reservations, or shipment requests.
- Files created, replaced, or deleted.
- Audit records and workflow states.
- Background jobs or scheduled tasks.

If a rejected request already emitted a message before transaction rollback, the system can still trigger unintended side effects. For external services, use mocks or sandboxes in tests and verify zero calls occurred.

## 7. Testing Tenant Context, Membership, and Revocation

Tenant context is typically derived from tokens, sessions, or tenant selectors. Tests must verify both the context source and when permissions take effect.

Required scenarios:

1. Token A accesses object A: allowed per role/relationship.
2. Token A switches path/header tenant to B: rejected if token lacks membership in B.
3. User holds memberships in A and B: permissions are computed per active tenant, never using the other tenant's role.
4. Membership A is revoked: new requests are rejected within the published effective window.
5. Token issued before revocation: system behaves according to the chosen revocation, token lifetime, or membership revalidation mechanism.
6. Role downgraded from admin to viewer: write operations do not remain allowed due to stale caches or claims beyond acceptable windows.
7. Service principal A calls service B: audience, scope, and tenant grants do not permit privilege escalation.
8. Tenant is locked or suspended: data endpoints apply the same policy to synchronous requests and background tasks.

If the system lets users select a tenant per request, test switching back and forth between A and B within the same session. Ensure tenant B requests never inherit context, cache, or transaction state from A requests.

## 8. Testing Indirect Channels

Cross-tenant bugs frequently appear when data flows through components outside the main REST controller.

### 8.1. File Uploads, Downloads, and Signed URLs

- User A cannot download B's file by swapping the file ID or storage key.
- Signed URL issuance endpoints verify permissions before signing.
- Signed URLs permit only the intended object and method, with an appropriate expiration.
- B's URLs are never returned in A's responses or logs.
- Uploads cannot overwrite object keys belonging to B.
- File metadata, thumbnails, previews, and OCR output also preserve tenant scope.

Signed URL tests must distinguish permissions at issuance time from permissions at usage time. Signed URLs are typically bearer capabilities that remain usable until expiration; the design must choose lifetimes and revocation mechanisms matching data sensitivity.

### 8.2. Exports, Imports, and Background Jobs

When user A requests an export, the job must preserve the verified tenant context and actor identity. Workers must query data scoped by tenant and policy rather than accepting arbitrary ID lists and reading them with broad service privileges.

Test scenarios:

- A creates an export containing only A's data.
- A alters filters or resource IDs to request B's data.
- A views B's job status or downloads B's export file.
- A's membership is revoked before the worker runs or before download.
- Job retries do not lose tenant context or reuse context from a prior job.
- Imports cannot assign records into tenant B via fields inside CSV/JSON files.

For long-running jobs, the contract must specify whether permissions are frozen at enqueue time or re-checked at execution/download time. Tests must reflect those semantics.

### 8.3. GraphQL and Websockets

GraphQL may check permissions in the root resolver while missing field resolvers or nested relations. Test queries requesting multiple tenant-aware fields in one request, aliases, fragments, batching, and pagination. Verify error paths do not return partial data belonging to tenant B.

For websockets, verify tenant context during handshake and when subscribing to channels. User A must not subscribe to topic B by swapping tenant ID or resource ID. When membership is revoked, close connections/subscriptions or re-evaluate permissions per policy.

### 8.4. Webhooks and Service-to-Service Calls

Webhooks must verify signatures or producer authentication, defend against replay, and map external accounts to tenants server-side. Never trust `tenantId` in the payload solely because the signature is valid; the signature proves the sender, while the tenant mapping must still be verified.

For service-to-service calls, test audience, scope, workload identity, and delegation. A service authorized for tenant A must not use its token to access B. Where valid cross-tenant grants exist, test grant boundaries, expiration, and auditing.

## 9. Spring Boot Integration Test Example

The example below illustrates two tenants with separate data using test JWT principals. Routes and repositories are illustrative; adapt them to your actual API. The `seedTenantsAndOrders()` helper must reset or create isolated fixtures per test, including tenants A/B, users A/B, and corresponding orders; do not let data from previous runs make tests order-dependent.

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderTenantIsolationIT {

    private static final UUID TENANT_A = UUID.fromString(
            "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
    private static final UUID TENANT_B = UUID.fromString(
            "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb");
    private static final UUID ORDER_A = UUID.fromString(
            "11111111-1111-1111-1111-111111111111");
    private static final UUID ORDER_B = UUID.fromString(
            "22222222-2222-2222-2222-222222222222");

    @Autowired MockMvc mockMvc;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void setUp() {
        seedTenantsAndOrders();
    }

    @Test
    void tenantAUserCanReadOwnOrder() throws Exception {
        mockMvc.perform(get("/v1/tenants/{tenantId}/orders/{orderId}",
                        TENANT_A, ORDER_A)
                .with(jwt().jwt(token -> token
                        .subject("user-a")
                        .claim("tenant_id", TENANT_A.toString()))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(ORDER_A.toString()));
    }

    @Test
    void tenantAUserCannotReadTenantBOrder() throws Exception {
        mockMvc.perform(get("/v1/tenants/{tenantId}/orders/{orderId}",
                        TENANT_A, ORDER_B)
                .with(jwt().jwt(token -> token
                        .subject("user-a")
                        .claim("tenant_id", TENANT_A.toString()))))
            .andExpect(status().isNotFound());

        Integer stillExists = jdbc.queryForObject(
                "select count(*) from orders where id = ? and tenant_id = ?",
                Integer.class, ORDER_B, TENANT_B);
        assertThat(stillExists).isEqualTo(1);
    }

    @Test
    void tenantAUserCannotSelectTenantBInPath() throws Exception {
        mockMvc.perform(get("/v1/tenants/{tenantId}/orders/{orderId}",
                        TENANT_B, ORDER_B)
                .with(jwt().jwt(token -> token
                        .subject("user-a")
                        .claim("tenant_id", TENANT_A.toString()))))
            .andExpect(status().isNotFound());
    }
}
```

This test assumes the contract conceals out-of-scope resources with `404`; if the API returns `403`, assert according to your chosen contract. Additional assertions can verify that the response contains no sensitive markers seeded into order B. `jwt()` is a Spring Security Test post-processor that builds an authenticated principal for testing; it does not verify JWT signatures, issuer, or audience. Token verification rules need separate integration tests for the decoder/resource server. Tests here should keep the real application security chain and authorization rather than mocking tenant authorization, so filters, context resolvers, services, and repositories are all exercised.

### 9.1. Verifying Updates Create No Side Effects

For write endpoints, capture values, outbox/event counts, and job counts before the request. After the rejected request, verify everything remains unchanged:

```java
@Test
void tenantAUserCannotChangeTenantBOrder() throws Exception {
    String originalAddress = jdbc.queryForObject(
            "select shipping_address from orders where id = ?",
            String.class, ORDER_B);
    Integer eventCountBefore = jdbc.queryForObject(
            "select count(*) from outbox_events where aggregate_id = ?",
            Integer.class, ORDER_B.toString());

    mockMvc.perform(patch("/v1/tenants/{tenantId}/orders/{orderId}",
                    TENANT_A, ORDER_B)
            .with(jwt().jwt(token -> token
                    .subject("user-a")
                    .claim("tenant_id", TENANT_A.toString())))
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"shippingAddress":"Address controlled by tenant A"}
                """))
        .andExpect(status().isNotFound());

    String addressAfter = jdbc.queryForObject(
            "select shipping_address from orders where id = ?",
            String.class, ORDER_B);
    Integer eventCountAfter = jdbc.queryForObject(
            "select count(*) from outbox_events where aggregate_id = ?",
            Integer.class, ORDER_B.toString());

    assertThat(addressAfter).isEqualTo(originalAddress);
    assertThat(eventCountAfter).isEqualTo(eventCountBefore);
}
```

This illustrates a database-persisted side effect. If the application sends emails, calls payment gateways, or publishes messages directly, use fake servers, mock transports, or test brokers to verify zero invocations occurred. For outboxes, verify the real transaction and commit/rollback behavior of the application.

### 9.2. Test Helpers Must Not Introduce Blind Spots

Test helpers should construct tokens via the framework's test mechanism while preserving the claims under test. Never write a helper that automatically copies the path's tenant ID into the JWT, as doing so will inadvertently validate the client-requested tenant. Principal and tenant claims must be independent inputs so mismatches can be tested.

## 10. Testing Across Different Layers

Each layer catches different classes of bugs. Unit testing policies alone does not prove controllers invoke them; API tests alone do not always expose faulty data constraints or misconfigured RLS.

| Layer | Scope | Example |
|---|---|---|
| Unit | Policy, tenant resolver, ownership rules | Principal A lacks membership in B |
| Repository/integration | Tenant predicates, joins, update/delete scopes | Query returns no B objects for context A |
| API integration | Security filters, controllers, serialization, error mapping | JWT A calls endpoint with ID B |
| Data integrity | Foreign keys, unique keys, RLS, transactions | Child A cannot reference parent B |
| Async integration | Queue consumers, export workers, retries | Job A does not read B's data |
| End-to-end | Real gateway, cache, search, storage, and services | Requests through deployment path leak no data |
| Security regression | IDOR/BOLA, tenant switching, metadata leaks | Repeatable suite run for every release |

You do not need to run full E2E variants on every commit. Run unit and integration tests on every pull request, and a representative E2E suite in release pipelines. However, every operation must have automated tests at an appropriate layer and be traceable in the inventory.

## 11. Automating Coverage for Every Endpoint

A strong test suite must demonstrate coverage, not merely contain many test cases. Maintain a coverage table with one row per operation:

| Operation ID | Tenant-Aware? | Cross-Tenant Test | Side-Effect Test | Secondary Channel | Status |
|---|---|---|---|---|---|
| `getOrder` | Yes | `getOrder_deniesOtherTenant` | N/A | Cache | Covered |
| `listOrders` | Yes | `listOrders_filtersOtherTenant` | N/A | Cursor/search | Covered |
| `updateOrder` | Yes | `updateOrder_doesNotChangeOtherTenant` | Outbox | Event | Covered |
| `deleteProject` | Yes | `deleteProject_deniesOtherTenant` | Event/job | Audit | Covered |
| `getServiceStatus` | Global | `status_isPublicAndTenantIndependent` | N/A | CDN | Covered |

Operation names in this table are examples. In real projects, generate the operation list from OpenAPI and cross-reference it with test IDs or custom metadata. The build should warn whenever a new operation has not been classified as tenant-aware/global or lacks corresponding tests.

### 11.1. Using Contract Metadata to Mark Scope

OpenAPI can use an internal extension such as `x-tenant-scope` to declare operations requiring tenant isolation:

```yaml
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      x-tenant-scope: required
      responses:
        '200':
          description: Order returned within the active tenant
        '404':
          description: Order not found in the active tenant
```

This extension is purely metadata for review and tooling; it does not enforce authorization by itself. CI can compare the list of operations marked `x-tenant-scope: required` against the test inventory. Every `global` exception needs justification, a reviewer, and tests proving that public/tenant-independent behavior is intentional.

### 11.2. Do Not Use Test Count Coverage as Sole Proof

An operation might have ten tests that all verify user A accessing A's data. Line-of-code coverage also fails to prove policies are correct. Measure scenario coverage: principal, tenant, object relationship, operation, input mutations, and side effects. Reports should highlight which operations lack cross-tenant scenarios rather than merely counting total tests.

## 12. Valid Cross-Tenant Access and Testing Exceptions

Some features legitimately require multi-tenant access, such as support agents, platform billing, migrations, or aggregate reporting. Do not make the test suite treat every cross-tenant access as an error if the system supports explicitly designed special grants.

For each exception, define:

- Which principal or workload is granted access.
- Which tenants, resource types, and operations are permitted.
- Whether the grant has an expiration, approval condition, or ticket reference.
- Which fields are visible and which data must be masked.
- Which audit events are generated and who may view them.
- How grants are revoked and how the system behaves after expiration.

Tests must cover both valid and invalid grants: right tenant/right object/right action allowed; wrong tenant, wrong resource, wrong action, expired, or revoked grants rejected. A broad `support:read` grant should never automatically unlock reading every data type.

## 13. Observability and Investigation When Tests Fail

When a test fails, capture enough information to identify the operation, principal, tenant context, and affected resource without exposing real data.

Record in test output:

- Operation ID and test case.
- Test principal and verified tenant.
- Target resource's tenant.
- Response status code and correlation ID.
- Before/after snapshots of relevant data.
- Counts of events, jobs, files, or external calls.
- Policy decision code if recorded by the system.

Never put real tokens, secrets, production personal data, or full sensitive payloads into CI logs. Use synthetic fixtures and recognizable marker values. If a leak is detected, store response bodies in access-restricted secure artifacts; avoid spreading sensitive data in public logs.

In production, monitor signals such as denied cross-tenant access attempts, sequential ID probing patterns, spikes in `403/404` responses, anomalous queries, and cross-tenant support actions. Event logs should record actor, tenant context, resource type, action, decision, and correlation ID at minimum.

## 14. Common Testing Mistakes

| Insufficient Test | Why Bugs Slip Through | How to Improve |
|---|---|---|
| Checking only `403/404` | Request may already have created side effects | Compare database, events, jobs, and external calls |
| Using only nonexistent IDs | Fails to attempt accessing real object B | Use valid IDs from another tenant |
| Testing only detail endpoints | Lists, search, exports, or files may leak | Inventory all operations and secondary channels |
| Checking only response items | Counts, facets, and cursors can still leak | Assert metadata and all pages |
| Mocking policy in API tests | Skips wiring and repository errors | Use real security chain and persistence in integration tests |
| Deriving token and path tenant from the same source | Fails to create a mismatch | Pass principal claims and requested tenant independently |
| Testing only one user per tenant | Misses role, membership, and sharing issues | Use multiple principals with distinct relationships |
| Testing jobs only at enqueue | Workers may execute under wrong tenant | Verify execution, retries, status, and downloads |
| Ignoring global endpoints | Exceptions lack justification or tests | Explicitly classify and test global behavior |
| Counting tests instead of coverage | Tests may repeat the same happy path | Map test cases by operation and scenario |

## 15. Tenant Isolation Release Checklist

- [ ] Inventory includes REST, GraphQL, websockets, webhooks, internal APIs, and async workers.
- [ ] Every operation is classified as tenant-aware or justified global.
- [ ] Fixtures contain at least two independent tenants and multiple principals/roles.
- [ ] Tests use real IDs from another tenant for every resource read/write operation.
- [ ] Path, query, header, body, nested IDs, bulk IDs, and cursors are tested per contract.
- [ ] Lists, pagination, search, counts, facets, autocomplete, and exports do not leak other tenants' metadata.
- [ ] Creates/updates/deletes create no data or side effects outside the tenant.
- [ ] Nested resources verify parent-child relationships and tenant membership.
- [ ] Files, signed URLs, caches, queues, jobs, and retries preserve tenant context.
- [ ] Revoked memberships, roles, tokens, and grants take effect per published semantics.
- [ ] Cross-tenant privileges have tests for valid grants, out-of-scope, expired, and revoked cases.
- [ ] Rejected requests emit no events, send no notifications, and make no external service calls.
- [ ] Responses, errors, logs, and traces do not leak out-of-scope data or metadata.
- [ ] Coverage is traceable by operation ID and enforced in CI.
- [ ] Tests run independently with isolated fixtures and no order dependency.

## Conclusion

Cross-tenant access tests must be designed around the real operation inventory and data paths. Multi-tenant fixtures with principals holding distinct relationships catch bugs across detail endpoints, collections, nested resources, bulk operations, search, and background tasks. For every unauthorized request, verify the response, persisted data, metadata, and side effects. When every operation is classified, linked to traceable test IDs, and gated by coverage checks in CI, the tenant boundary becomes a continuously verifiable property across every API change.
