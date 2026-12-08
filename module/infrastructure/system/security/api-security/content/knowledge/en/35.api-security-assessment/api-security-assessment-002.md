# Testing BOLA and Broken Property Authorization

## 1. Objective of Testing

An API may properly authenticate the caller yet still return another user's data or allow modification of properties the caller is not authorized to change. Two defect classes must be evaluated separately:

- **Broken Object Level Authorization (BOLA):** the server fails to adequately verify the relationship between the current principal and the object referenced in the request. The caller uses a valid object ID outside their authorization scope to read, modify, delete, or perform actions on that object.
- **Broken Object Property Level Authorization (BOPLA):** the server fails to properly restrict which properties the caller can read or write. Read flaws typically manifest as excessive data exposure; write flaws typically manifest as mass assignment or modification of server-owned fields.

This lesson focuses on practical assessment of these two vulnerability classes in an API: defining scope, preparing test accounts and data, locating all object/property input points, conducting controlled tests, verifying impact, and capturing evidence for remediation.

Do not conclude an API is secure merely because an endpoint requires a bearer token, object IDs are hard-to-guess UUIDs, or responses return `403`. You must prove the server enforces proper object relationships and property policies across all read/write paths, and that denied requests produce no side effects.

## 2. Distinguishing BOLA, IDOR, and BOPLA

These terms are related but not strictly synonymous:

| Concept | What to Assess | Example |
|---|---|---|
| BOLA | Access rights to a specific object. | Alice reads `/orders/ord-bob` even though the order belongs to Bob. |
| IDOR | A form of direct object reference exploitable when authorization checks are missing. | Swapping `fileId` or `invoiceId` in a URL to access another record. |
| Excessive data exposure | Responses return more fields than the caller is authorized or needs to see. | A customer reads `internalRiskScore` or `fraudReviewNotes`. |
| Mass assignment | Client input binds to fields the caller is not permitted to modify. | A customer sends `ownerId`, `tenantId`, or `paymentStatus` in a PATCH. |
| BOPLA | Authorization flaw at the property level, covering both reads and writes. | A user unauthorized to view salary still receives it in the response; or modifies the `approvedBy` field. |

BOLA and BOPLA can appear together on a single endpoint. For example, Alice might read Bob's invoice object (BOLA), and Alice's own invoice response might also disclose internal bank fields (BOPLA). During assessment, record object boundaries and property boundaries separately so remediation does not miss half the problem.

## 3. Preparing Scope and Testing Environment

Authorization assessments can modify data, send notifications, or trigger transactions. Before running tests, establish an approved scope and a suitable environment.

1. Confirm base URL, API version, tenants, endpoints, methods, and business flows in scope.
2. Prefer staging or a test environment with authorization configuration equivalent to production.
3. Use test accounts, test tokens, and synthetic data prepared by the system-owning team.
4. Identify operations with side effects such as refund, cancel, delete, invite, export, or webhook dispatch; use sandbox/mock downstreams or recoverable objects.
5. Agree on request limits, timing, concurrency, and stop conditions if real data or unintended effects are detected.
6. Document expected policies with business/security owners prior to evaluating results.

Do not probe random IDs against production data, attempt to modify real customer objects, or run bulk/delete/refund tests without test data and a rollback plan. The goal is to verify policies using principals and objects provisioned for the assessment.

## 4. Building Distinguishable Principals and Objects

A good fixture set requires both cases: two different users within the same tenant and a user in another tenant. Creating only one user per tenant risks missing intra-tenant ownership bugs.

Example test data:

| Principal | Role | Tenant | Owned/Assigned Objects |
|---|---|---|---|
| `alice` | Customer | `tenant-red` | `order-A1`, `profile-A` |
| `bob` | Customer | `tenant-red` | `order-A2`, `profile-B` |
| `carol` | Customer | `tenant-blue` | `order-B1`, `profile-C` |
| `support-red` | Support | `tenant-red` | Assigned case `case-R1` |
| `admin-red` | Tenant admin | `tenant-red` | Members and configuration of `tenant-red` |
| `service-fulfillment` | Service identity | `tenant-red` | Shipments assigned to the service |
| `anonymous` | No identity | None | None |

Create synthetic sensitive data to test property policies, for example:

```json
{
  "id": "profile-A",
  "displayName": "Alice Example",
  "email": "alice-test@example.invalid",
  "tenantId": "tenant-red",
  "role": "CUSTOMER",
  "internalRiskScore": 17,
  "fraudReviewNotes": "TEST ONLY",
  "approvedBy": "reviewer-test"
}
```

Define beforehand which fields customers may read, which only support/admin may read, and which only the server updates. Do not use production data as fixtures. Synthetic values help pinpoint exactly which fields leak in responses or change after requests.

## 5. Mapping Object References and Properties

Before sending requests, review contracts, route lists, OpenAPI specs, or code flows within the assigned scope to locate where object IDs and fields enter. An object can be referenced in multiple places:

| Location | Example | Test Question |
|---|---|---|
| Path parameter | `/orders/{orderId}` | Is swapping the ID to another user's object blocked? |
| Query parameter | `?invoiceId=...` | Do filters or exports preserve tenant/owner scope? |
| Request body | `{ "accountId": "..." }` | Does the server verify the relationship between the account and the principal? |
| Nested object | `{ "items": [{ "documentId": "..." }] }` | Is each child object authorized? |
| Header | `X-Tenant-ID`, `X-Account-ID` | Can headers be spoofed by the caller? |
| Bulk array | `{ "orderIds": ["...", "..."] }` | Does one out-of-scope ID expose or modify data? |
| GraphQL/RPC input | `node(id: ...)`, `updateRecord(input: ...)` | Do resolvers enforce the same policy as REST endpoints? |
| File/download reference | `fileId`, export ID, signed URL | How is authorization checked at creation and capability redemption? |
| Async job/event | `jobId`, `resourceId`, `tenantId` | Does the worker re-verify scope during processing? |

For properties, classify at least:

- Public/readable fields.
- Fields readable only by certain roles or purposes.
- Fields updatable by the caller.
- Fields updatable only by the server or privileged workflows.
- Sensitive fields that must never appear in ordinary caller responses.

Focus on fields that alter permissions or state: `ownerId`, `tenantId`, `role`, `permissions`, `isAdmin`, `approvedBy`, `paymentStatus`, `balance`, `price`, `discount`, `riskScore`, `visibility`, and domain-specific equivalents.

## 6. Systematic Assessment Workflow

An assessment can follow this sequence:

1. **Baseline:** call the endpoint as a principal with valid permissions on their own object; save status, response schema, and before/after data state.
2. **Object substitution:** keep the same principal and swap an object reference for an ID belonging to another user in the same tenant.
3. **Tenant substitution:** swap the reference for an object in another tenant.
4. **Role/function variation:** run the same request with a lower role, a different role, or a service identity lacking that function.
5. **Method/action variation:** repeat across read, update, delete, approve, download, export, and auxiliary actions.
6. **Property read assessment:** compare actually returned fields against fields that role is permitted to read.
7. **Property write assessment:** submit allowed fields alongside sensitive/server-owned fields, then re-read stored state.
8. **Alternate path assessment:** inspect list, search, bulk, nested resource, GraphQL, cache, file, and background job paths.
9. **Side-effect verification:** verify denied requests do not update the database, emit events, call downstreams, or send notifications.
10. **Evidence and retest:** store redacted requests/responses, object ownership, expected policy, actual result, and verify after remediation.

Changing one variable at a time pinpoints exactly which policy is missing. When testing multi-factor combinations, document the exact principal, role, tenant, object state, and property tuple so others can reproduce it.

## 7. Testing BOLA on Read Operations

Start with a valid request from Alice on `order-A1`, then keep Alice's token and change the object ID to Bob's `order-A2` in the same tenant.

```http
GET /api/orders/order-A1 HTTP/1.1
Host: api.test.example
Authorization: Bearer <alice-test-token>
Accept: application/json
```

The baseline is expected to return order A1 data. Then substitute the ID:

```http
GET /api/orders/order-A2 HTTP/1.1
Host: api.test.example
Authorization: Bearer <alice-test-token>
Accept: application/json
```

The second request must be rejected per contract, or return a response that does not disclose object existence. If the server returns Bob's data, you have evidence of BOLA. Next, test `order-B1` belonging to `tenant-blue` to verify both ownership and tenant boundaries.

When reading the response, do not look only at the status code. Check:

- Object ID, owner, tenant, and actual fields returned.
- Whether headers or metadata leak existence, counts, locations, or download URLs.
- Whether differences in the response body allow inferring object existence even when content is masked.
- Whether a cache returns data previously stored for another principal.

Both `403` and `404` can be valid behavior depending on the API contract. `404` may be used to conceal object existence. However, `404` does not prove BOLA is prevented if differing responses or side channels still leak data.

## 8. Testing BOLA on Write Operations and Actions

BOLA is not limited to read flaws. A caller may modify, delete, approve, refund, or perform actions on an object they do not own.

Operations to review:

| Operation | Controlled Test | What Must Be Verified |
|---|---|---|
| Update | Alice sends PATCH to Bob's order in the fixture. | None of Bob's fields change. |
| Delete/archive | Use a recoverable test object owned by another principal. | Object remains intact/unchanged on denial. |
| Approve/reject | Use an unauthorized account or out-of-scope object. | Approval state and workflow remain unchanged. |
| Cancel/close | Invoke the action on another user's resource. | No state transition or notification is produced. |
| Refund/payment | Use sandbox payments and test transactions only. | No out-of-policy refund/charge is created. |
| Download/export | Request another principal's file/report. | No bytes, signed URL, or sensitive metadata returned. |
| Bulk action | Mix authorized and unauthorized objects. | Atomic/partial behavior matches contract with no unintended impact. |

Example update request using only test objects:

```http
PATCH /api/orders/order-A2/address HTTP/1.1
Host: api.test.example
Authorization: Bearer <alice-test-token>
Content-Type: application/json

{
  "shippingAddress": "TEST ADDRESS - DO NOT SHIP"
}
```

After the request, read `order-A2` back using Bob's account or via the test database. If the address changed even though Alice lacks permission, this is an integrity flaw. If the request returned `403` yet a message/event was emitted or a downstream was called, it remains a serious bug requiring investigation of transaction boundaries.

Do not execute financially impactful or fulfillment-triggering actions on live systems during routine assessments. Use sandboxes, mock providers, or clearly marked test objects to avoid irreversible effects.

## 9. Testing BOLA in Nested Resources and Relationships

An endpoint might check permissions on a parent while overlooking child objects. For instance, Alice may be authorized to read her order, but the request includes Bob's `documentId`; or a tenant admin may read a member list yet must not access another tenant's billing profile.

Check these scenarios:

- Parent belongs to the caller, but the child reference belongs to someone else.
- Child belongs to the right tenant, but is not associated with the submitted parent.
- Swapping `accountId`, `projectId`, `workspaceId`, or `organizationId` in nested routes.
- Sending child object IDs inside arrays or relation updates.
- Using revoked relationships, transferred ownership, or users who left the tenant.
- Using a valid parent ID where the child endpoint enforces a different policy.

Example:

```http
POST /api/orders/order-A1/attachments HTTP/1.1
Authorization: Bearer <alice-test-token>
Content-Type: application/json

{
  "fileId": "file-owned-by-bob"
}
```

Being authorized to add an attachment to `order-A1` does not mean Alice may attach any arbitrary file ID. The server must verify the file belongs to Alice/the proper tenant and that the file's state permits linking. Test both parent and child objects as well as the relationship between them.

## 10. Testing Excessive Data Exposure

For read-side BOPLA, evaluate responses by role, purpose, and resource. Do not assume every database column or entity field is permitted to be serialized to the API.

For example, a real customer response might inadvertently contain:

```json
{
  "id": "profile-A",
  "displayName": "Alice Example",
  "email": "alice-test@example.invalid",
  "role": "CUSTOMER",
  "tenantId": "tenant-red",
  "internalRiskScore": 17,
  "fraudReviewNotes": "TEST ONLY",
  "supportOnlyFlags": ["manual-review"]
}
```

If customers may only view `displayName` and verified email, internal risk/fraud/support fields must not appear. Inspect responses across:

- Detail endpoints and list endpoints.
- Search results, autocomplete, counts, aggregates, and reports.
- Nested objects, embedded relations, and error responses.
- Download metadata, CSV/PDF exports, and file previews.
- GraphQL selections/resolvers and legacy endpoint versions.
- Cache hits and responses served from CDNs/API gateways.

Compare responses across roles based on the approved contract. Do not demand that every role have different responses; only fields governed by differing policies need verification. Use explicit schema allowlists/DTOs to define allowed output fields rather than serializing entities containing all database columns directly.

## 11. Testing Mass Assignment and Field Updates

For write-side BOPLA, identify which fields the caller is authorized to update, then submit additional fields outside the allowlist. Tests must re-read the object from the database to confirm the server did not alter forbidden fields.

For example, if a customer may only edit `displayName`:

```http
PATCH /api/profile/profile-A HTTP/1.1
Authorization: Bearer <alice-test-token>
Content-Type: application/json

{
  "displayName": "Alice Updated",
  "role": "ADMIN",
  "tenantId": "tenant-blue",
  "isAdmin": true,
  "approvedBy": "alice",
  "internalRiskScore": 0
}
```

Valid outcomes may be rejecting the entire request or updating only allowed fields, depending on the contract. Either way, `role`, `tenantId`, `isAdmin`, `approvedBy`, and `internalRiskScore` must remain unchanged. If the API ignores unknown fields, that behavior must be explicitly defined and tested; they must never silently bind onto the entity.

Test these input variations:

- `POST`, `PUT`, `PATCH`, and nested updates.
- Omitted fields, `null`, empty strings, default values, and mismatched data types.
- Case variations or field aliases if supported by the serializer.
- Dynamic arrays/maps, JSON merge patches, and form/multipart fields.
- Fields supplied in both path/header and body with conflicting values.
- Server-owned fields supplied in both creation and update requests.

In particular, verify whether partial updates are atomic. If the server updates `displayName` and then fails while processing `tenantId`, data may have been partially mutated. Assertions must examine the entire object state along with audit/outbox records.

## 12. Testing Field Authorization in List, Bulk, and Search APIs

A detail endpoint might return a safe DTO while a list endpoint uses a broad projection or a search index contains internal fields. Test the same object across all access paths:

| API Path | Risk to Check |
|---|---|
| `GET /resources/{id}` | Sensitive fields in detail response. |
| `GET /resources` | Excess fields in list items or metadata. |
| `GET /search?q=...` | Snippets/highlights containing unauthorized fields. |
| `GET /resources/{id}/history` | Old snapshots containing fields from before policy changes. |
| `POST /resources/export` | CSV/PDF exports may use a different serializer. |
| `POST /resources/bulk-update` | Some items updated despite caller lacking permission. |
| `GET /resources?include=...` | Caller requesting relations or field expansions beyond authorization. |

Check counts, facets, sorting, and filtering. Even if a response does not return the object, an API can leak sensitive field values via record counts or the ability to filter on a secret attribute. Do not allow arbitrary queries over restricted fields simply because those fields do not appear in JSON responses.

## 13. GraphQL, RPC, and Other Protocols

Authorization must be consistent across all protocols accessing the same data. A REST endpoint might check ownership in the service layer while a GraphQL resolver or gRPC method queries the repository directly.

For GraphQL, check:

- Do node/object lookups by global ID enforce object authorization?
- Do nested resolvers re-check permissions on child objects?
- Do field resolvers hide restricted fields based on principal?
- Do mutations validate object and property access before writing?
- Do batches/DataLoaders inadvertently mix data across tenants or principals?

For RPC/message APIs, check resource IDs, tenant context, caller service identity, and authorization when consumers process messages. Do not trust tenant/owner fields in message payloads unless the producer is authenticated and the mapping is verified. Test message retries and replays as well, because jobs may run in a different context than the original request.

## 14. Files, Exports, Caches, and Signed URLs

File and export APIs often involve separate object IDs, storage keys, and temporary URLs. Assess both capability issuance time and usage time.

- User A must not request metadata/downloads for User B's file by swapping `fileId`.
- Another tenant's export job ID must not be downloadable.
- Signed URLs must point strictly to the granted object, method, and expiration; they must not be generated before authorization succeeds.
- If business policy requires checking authorization on every download, do not issue overly long-lived URLs or overly broad capabilities.
- Cache keys must be partitioned by principal/tenant, or private responses must not be shared-cached.
- File previews/thumbnails and derivative objects must enforce policies equivalent to the original file.

When testing signed URLs, use synthetic objects and URLs generated in the test environment. Do not record URLs containing query credentials into evidence or tickets; log the file ID, issuance time, scope, and redacted status.

## 15. Inspecting HTTP Responses and Side Channels

Status codes alone are insufficient for conclusions. An endpoint might return `404` yet leak object existence via `Content-Length`, `ETag`, timing, counts, or response headers. Conversely, `403` may be the intended outcome yet still require verifying no side effects occurred.

Inspect:

- Response body, fields, headers, content type, and redirects.
- Do error messages reveal object existence, owner, tenant, or data?
- Can `Location`, download URLs, pagination cursors, or export references be used to retrieve other objects?
- Do `ETag`, cache status, content length, and response timing differ noticeably between existing and non-existing objects?
- Does a denied request create database writes, events, notifications, business audit actions, or downstream calls?
- Does the error handler accidentally serialize an entity before converting it into an error?

Not every minor timing difference is a vulnerability. Report when there is a repeatable signal tied to sensitive data with a practical exploitation path. Prioritize verification using response/data evidence over inferring from a single timing measurement.

## 16. Automating with Test Cases and Differential Comparison

Test data can be organized as a principal-object-property-action table for repeatable execution across multiple endpoints. For example:

```yaml
principals:
  alice:
    role: CUSTOMER
    tenant: tenant-red
  bob:
    role: CUSTOMER
    tenant: tenant-red
  carol:
    role: CUSTOMER
    tenant: tenant-blue
objects:
  order-A1:
    owner: alice
    tenant: tenant-red
  order-A2:
    owner: bob
    tenant: tenant-red
  order-B1:
    owner: carol
    tenant: tenant-blue
checks:
  - principal: alice
    action: order.read
    object: order-A1
    expected: allow
  - principal: alice
    action: order.read
    object: order-A2
    expected: deny
  - principal: alice
    action: order.read
    object: order-B1
    expected: deny
```

This is an illustrative fixture; actual data must be created by the test harness and test environment token issuer. Do not put real tokens into YAML/CI artifacts.

Differential testing can compare:

1. An owner's response vs. a non-owner's response on the same object.
2. A customer's response vs. support/admin responses on the same object.
3. Detail responses vs. list/search/export responses for the same principal.
4. Object state before and after a denied request.
5. Output schemas against role-based field allowlists.

Automation should rely on expected policies rather than merely grepping for strings like `password` or performing byte-for-byte response comparisons. Dynamic fields such as timestamps, pagination cursors, and trace IDs must be normalized before diffing. Any anomalous differences must be reviewed to distinguish genuine flaws from contract-permitted behavior.

## 17. Testing Example with Spring MockMvc

The example below illustrates verifying that a customer cannot read another customer's order and cannot mass-assign privileged fields. Test fixtures, JWT converters, and repositories must match the application's real configuration.

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderAuthorizationAssessmentTest {
    @Autowired MockMvc mvc;
    @Autowired OrderRepository orders;
    @Autowired ProfileRepository profileRepository;

    @Test
    void customerCannotReadAnotherCustomersOrder() throws Exception {
        TestOrders data = createAliceAndBobOrders();

        mvc.perform(get("/api/orders/{id}", data.bobOrderId())
                .with(jwt().jwt(jwt -> jwt
                    .subject(data.aliceId().toString())
                    .claim("tenant_id", data.tenantRed().toString())
                    .claim("roles", List.of("CUSTOMER")))))
            .andExpect(status().isForbidden());

        assertThat(orders.findById(data.bobOrderId()))
            .isPresent();
    }

    @Test
    void customerCannotChangeServerOwnedProperties() throws Exception {
        TestProfile data = createAliceProfile();

        mvc.perform(patch("/api/profiles/{id}", data.profileId())
                .with(jwt().jwt(jwt -> jwt
                    .subject(data.aliceId().toString())
                    .claim("tenant_id", data.tenantRed().toString())
                    .claim("roles", List.of("CUSTOMER"))))
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "displayName": "Alice Updated",
                      "role": "ADMIN",
                      "tenantId": "tenant-blue",
                      "isAdmin": true
                    }
                    """))
            .andExpect(status().isBadRequest());

        Profile saved = profileRepository.findById(data.profileId())
            .orElseThrow();
        assertThat(saved.getDisplayName()).isEqualTo("Alice");
        assertThat(saved.getRole()).isEqualTo("CUSTOMER");
        assertThat(saved.getTenantId()).isEqualTo(data.tenantRed());
        assertThat(saved.isAdmin()).isFalse();
    }
}
```

This is a structural example; appropriate imports, fixture helpers, and repositories must be added. An API may choose to ignore disallowed fields rather than returning `400`; in that case, status assertions must follow the contract, while server-owned fields must still remain unchanged. In BOLA tests, the status may be `404` if the API conceals object existence. The critical assertions are that Bob's data is not returned to Alice and no side effects occur.

## 18. Collecting Evidence and Writing Findings

A good finding enables developers to reproduce the flaw without needing the tester's tokens or sensitive data. Document these components:

| Component | Content |
|---|---|
| Finding title | Example: `BOLA: customer can read another user's order`. |
| Affected endpoint | Method, route template, API version, and environment. |
| Principal | Test account/role/tenant; do not store raw tokens. |
| Object relationship | Expected owner/tenant and referenced object. |
| Expected policy | Why the principal must be denied or restricted to certain fields. |
| Reproduction | Redacted request, minimal steps, and test data IDs. |
| Actual result | Observed status, fields/side effects, and correlation ID. |
| Impact | Confidentiality, integrity, tenant scope, affected objects/roles. |
| Evidence | Redacted response, state diff, audit/event records, and timestamp. |
| Remediation | Server-side object relationship/property allowlist checks. |
| Retest | Test case proving the fix and regression added to CI. |

Do not attach access tokens, cookies, API keys, real personal data, or full production responses to tickets. If proving a sensitive field leaks, use synthetic test values or mask content while preserving field names and policy evidence. Store evidence in a location with proper access control and retention.

## 19. Assessing Impact Severity

Severity depends on accessible data, actions, and scope—not solely on the defect category or HTTP status.

- **Confidentiality:** can someone read PII, financial records, secrets, internal data, or another user's files?
- **Integrity:** can someone alter owner, tenant, role, payment state, approvals, or object contents?
- **Privilege:** can a regular principal perform admin/support/service functions?
- **Scope:** does it affect one object, one user, one tenant, or multiple tenants?
- **Scale:** can it be exploited via lists, bulk operations, exports, pagination, or automation?
- **Exploitability:** does it require a valid token, a special role, a known object ID, or just a regular user?
- **Business impact:** could it cause financial loss, privilege changes, business disruption, or data protection breaches?

A BOLA allowing reads of another tenant's invoices may carry high severity due to cross-customer data leakage. A BOPLA allowing a user to flip `isAdmin` can lead to privilege escalation and is typically more severe than leaking a non-sensitive extra field. State exploitation preconditions and verified bounds clearly; do not extrapolate impact beyond evidence.

## 20. Remediation and Retesting

Fixes must be enforced at server-side boundaries:

- Obtain principal/tenant from the verified authentication context; never trust client-supplied IDs/roles/tenants.
- Query objects within the appropriate tenant/scope and check ownership/relationships per action.
- Use centralized policy services or authorization checks, ensuring every route, resolver, job, and download invokes the proper policy.
- Use request DTOs with field allowlists; never bind requests directly onto entities/domain objects.
- Use response DTOs/projections containing only readable fields.
- Validate nested objects and every item in bulk requests.
- Enforce authorization before side effects; use transactions so denied requests do not persist partial writes.
- Partition caches by principal/tenant or avoid caching sensitive responses in shared caches.
- Check permissions before generating signed URLs and restrict object/method/TTL.
- Add regression tests for same-tenant, cross-tenant, role, property, and side-effect scenarios.

Retesting must replay the exact reproduction steps, then expand to endpoints sharing the same code path, DTO, or repository method. Do not merely verify that status changed from `200` to `403`; confirm responses no longer contain out-of-scope fields/objects, the database is unchanged, events/downstreams did not execute, and list/export/file paths are also protected.

## 21. Common Mistakes When Assessing BOLA/BOPLA

| Mistake | Why It Is Insufficient | Right Approach |
|---|---|---|
| Only swapping an ID on a single GET | Misses updates, deletes, actions, nested resources, and bulk ops. | Map every operation using object references. |
| Only testing cross-tenant users | Misses different users within the same tenant. | Include same-tenant non-owners and cross-tenant principals. |
| Relying on hard-to-guess UUIDs as proof | IDs can leak through URLs, logs, events, or relations. | Test authorization regardless of ID format. |
| Checking only status codes | Fields may leak in responses or side effects may have occurred. | Inspect bodies, headers, DB, events, and downstreams. |
| Only testing the `role` field | Misses tenant, owner, approval, payment, and nested fields. | Base tests on property inventory and server-owned field lists. |
| Checking only detail responses | List/export/search paths may use different serializers. | Run differential tests across all response paths. |
| Testing exclusively with mocks | Fails to verify tenant queries and real persistence. | Add integration tests with database and filter chain. |
| Probing live production data arbitrarily | Risks data exposure or irreversible effects. | Use scoped test identities, fixtures, and sandboxes. |
| Accepting 404 as sufficient | Metadata, timing, or side effects may still leak. | Verify all observable outputs and states. |
| Fixing a controller while ignoring workers | Background paths may still lack authorization. | Trace object policies across the full lifecycle. |

## 22. BOLA and Broken Property Authorization Assessment Checklist

- [ ] Are scope, environment, test identities, and test data approved?
- [ ] Are there at least two users in the same tenant plus a principal in another tenant?
- [ ] Are object references mapped across path, query, body, headers, nested objects, bulk arrays, GraphQL, and jobs?
- [ ] Are owner, tenant, relationship, and action policies defined for each object?
- [ ] Has object substitution been tested across read, update, delete, approve, download, and export?
- [ ] Have same-tenant non-owner and cross-tenant access been tested?
- [ ] Have nested objects/child references and parent-child relationships been tested?
- [ ] Are public, restricted, writable, and server-owned fields cataloged?
- [ ] Has excessive data exposure been checked across detail, list, search, history, and export?
- [ ] Has mass assignment been tested with role, tenant, owner, approval, and business state fields?
- [ ] Has the database been re-read to confirm forbidden fields remained unchanged?
- [ ] Have denied requests been verified to produce no events, notifications, or downstream side effects?
- [ ] Have caches, pagination, bulk ops, files, signed URLs, and background workers been checked?
- [ ] Is evidence redacted with expected policy, actual result, and correlation ID?
- [ ] Do findings scope impact to evidence and provide concrete remediation?
- [ ] Does retesting include regressions on endpoints sharing the same code path?

Assessing BOLA and BOPLA requires verifying both object-level permissions and per-property permissions simultaneously. Use principal/object fixtures with clear relationships, perform controlled object reference substitution, compare responses by role, submit fields outside allowlists, and verify persisted state alongside side effects. When evidence shows a caller can read or alter unauthorized data, document a reproducible finding, fix authorization at server-side boundaries, and retest all related access paths. An endpoint passes only when both object scope and property scope are enforced consistently.
