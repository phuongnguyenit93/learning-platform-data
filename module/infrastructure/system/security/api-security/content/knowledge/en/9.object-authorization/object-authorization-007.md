# Testing Access to Another User's or Tenant's Objects

Object authorization is trustworthy only when verified with realistic requests from multiple distinct subjects. An endpoint may work properly for the data owner while still letting other users read, modify, delete, or trigger actions on the same object. In multi-tenant systems, flaws can also let data cross organizational boundaries.

Cross-access testing (*cross-user* and *cross-tenant authorization testing*) creates multiple principals, objects, and permission relationships, then verifies that the server allows only policy-approved actor/action/object combinations. Tests must observe both the response and the resulting data state and side effects. A `403` or `404` response does not prove the system is safe if the database, messages, or dependent services were still altered.

## 1. Distinguishing Cross-User and Cross-Tenant Access Flaws

These two flaw groups are related yet require separate fixtures and tests:

- **Cross-user / BOLA:** user A accesses an object belonging to user B within the same tenant or system. For example, A reads B's invoice by changing `invoiceId`.
- **Cross-tenant isolation failure:** a user in tenant A accesses data belonging to tenant B. For example, the caller modifies `tenantId`, swaps a public ID, or calls a search endpoint with another tenant's filter.

Checking tenant isolation does not replace checking ownership. Two users in the same tenant may not have permission to read each other's private data. Conversely, an authorized staff member may be permitted to access objects belonging to multiple users within the same tenant without crossing into another tenant.

Each test must clearly define the intended policy. Never assume every object belongs to only one person or that every admin has access across all tenants.

## 2. Building Purposeful Test Datasets

Create enough principals and objects to distinguish ownership, roles, tenants, and delegated relationships. A baseline fixture set might include:

| Subject | Tenant | Role / Relationship | Owned or Granted Data |
|---|---|---|---|
| Alice | `tenant-A` | Customer | Invoice A1 and Order A1 |
| Bob | `tenant-A` | Customer | Invoice B1 and Order B1 |
| Carol | `tenant-B` | Customer | Invoice C1 and Order C1 |
| Support A | `tenant-A` | Support agent | Assigned to handle specific objects in tenant A |
| Service X | `tenant-A` | Service account | Authorized only to invoke designated internal operations |
| Anonymous | None | Unauthenticated | No principal |

This dataset establishes at least three cases to distinguish: Alice accessing her own object, Alice accessing Bob's object in the same tenant, and Alice accessing Carol's object in another tenant. Adding a delegated support agent avoids writing overly simplistic owner-only policies.

Fixtures should be created with random IDs or stored in test variables. Never rely on sequential IDs like `1001`, `1002` to assume which object belongs to whom. If a test simulates enumeration, take the actual ID of Bob's fixture and submit it as Alice; this tests authorization even when an ID has been disclosed.

Test data must be isolated and reproducible. Use synthetic tenants, emails, and reference codes; never copy production data or real personal information. Each test should create or reset its own fixtures so execution order does not alter outcomes.

## 3. Drafting an Actor, Action, and Object Matrix Before Writing Tests

A permission matrix defines which tests must pass and which must be denied. Example for an invoice API:

| Actor | Object | Action | Expected Result |
|---|---|---|---|
| Alice | Invoice A1 | Read | Allow |
| Alice | Invoice A1 | Update billing address | Allow if state permits |
| Alice | Invoice B1 | Read | Deny |
| Alice | Invoice B1 | Update/Delete | Deny, no side effects |
| Alice | Invoice C1 | Read/Update | Deny due to tenant mismatch |
| Bob | Invoice B1 | Read | Allow |
| Support A | Invoice B1 | Read | Allow if valid grant exists |
| Support A | Invoice B1 | Refund | Deny if grant permits read only |
| Service X | Invoice A1 | Internal operation | Allow only actions granted to the service |
| Anonymous | Invoice A1 | Read | Deny because unauthenticated |

Create a separate matrix for each endpoint group and object type. A scope like `invoices:read` may allow invoking the read function, yet does not automatically permit reading every invoice. Tests must verify both functional permissions and object-level permissions.

## 4. Covering Every Access Path to an Object

Do not test only the detail-by-ID endpoint. The same object can be reached through multiple APIs and flows:

| Access Path | Example | What to Verify |
|---|---|---|
| Detail | `GET /api/invoices/{id}` | Caller cannot read another user's/tenant's object |
| Update | `PUT` or `PATCH /api/invoices/{id}` | Cannot modify out-of-scope objects or internal fields |
| Delete/cancel | `DELETE /api/invoices/{id}` | Cannot delete or trigger actions on another object |
| List | `GET /api/invoices` | Returns only objects in caller's scope; `total` also matches scope |
| Search/filter | `GET /api/invoices?customerId=...` | Client-sent filters do not expand permissions |
| Child resource | `/api/orders/{orderId}/items/{itemId}` | Item must belong to the specified order and caller must have permission on the order |
| File | `/api/invoices/{id}/pdf` | Check permissions on both the invoice and the linked file |
| Bulk | `POST /api/invoices/bulk-export` | Check every ID and enforce partial/all-or-nothing contract |
| Business action | `/api/orders/{id}/cancel` | Both object permission and business state are checked |
| Async task | Export job or message queue | Job must not carry privileges beyond the allowed actor/service |

For each access path, substitute the ID with the real ID of another object. Test IDs in path, query, body, headers, and nested reference fields. If the server uses an ID from the body to look up an object, tests must try replacing that field even when the path stays unchanged.

## 5. Testing Both Read and Write Permissions

Some applications test only `GET` and miss critical flaws in `PUT`, `PATCH`, `DELETE`, or transactional endpoints. For Bob's objects, Alice must be denied on every operation not granted by policy.

For write requests, in addition to the response, verify that:

- Values in the database are unchanged.
- `updatedAt`, `updatedBy`, version, or audit records were not improperly updated.
- No events, messages, notifications, or jobs were created.
- No downstream calls such as payments, refunds, emails, or file deletions occurred.
- No child objects were modified via cascades or automatic mapping.

For example, if Alice submits a request to cancel Order B1 and receives `404`, the test must still verify that Order B1's state did not change and the Payment Service received no refund request. This catches flaws where permission checks happen after side effects.

For stateful operations, test both allowed and disallowed states. Even an order owner must not be able to cancel an already shipped order if business rules forbid it.

## 6. Integration Testing Example with Spring Security and MockMvc

The example below illustrates sending requests with JWTs carrying different subjects and authorities. It requires `spring-security-test` in test scope and the application's Resource Server/Spring Security configuration.

```java
@SpringBootTest
@AutoConfigureMockMvc
class InvoiceAuthorizationIT {
    @Autowired
    MockMvc mockMvc;

    @Autowired
    InvoiceRepository invoiceRepository;

    @Autowired
    AuthorizationTestData testData;

    @Test
    void ownerCanReadOwnInvoice() throws Exception {
        TestInvoice invoice = testData.createInvoice(
                "alice", "tenant-A");

        mockMvc.perform(get("/api/invoices/{id}", invoice.publicId())
                        .with(jwt().jwt(token -> token
                                .subject("alice")
                                .claim("tenant_id", "tenant-A"))
                                .authorities(new SimpleGrantedAuthority(
                                        "SCOPE_invoices:read"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id")
                        .value(invoice.publicId().toString()));
    }

    @Test
    void userCannotReadAnotherUsersInvoiceInSameTenant()
            throws Exception {
        TestInvoice bobsInvoice = testData.createInvoice(
                "bob", "tenant-A");

        mockMvc.perform(get("/api/invoices/{id}", bobsInvoice.publicId())
                        .with(jwt().jwt(token -> token
                                .subject("alice")
                                .claim("tenant_id", "tenant-A"))
                                .authorities(new SimpleGrantedAuthority(
                                        "SCOPE_invoices:read"))))
                .andExpect(status().isNotFound());
    }

    @Test
    void userCannotReadInvoiceFromAnotherTenant() throws Exception {
        TestInvoice carolsInvoice = testData.createInvoice(
                "carol", "tenant-B");

        mockMvc.perform(get("/api/invoices/{id}", carolsInvoice.publicId())
                        .with(jwt().jwt(token -> token
                                .subject("alice")
                                .claim("tenant_id", "tenant-A"))
                                .authorities(new SimpleGrantedAuthority(
                                        "SCOPE_invoices:read"))))
                .andExpect(status().isNotFound());
    }
}
```

This is a structural example; `AuthorizationTestData`, `TestInvoice`, repositories, and responses must match your application's fixtures. If policy uses `403` rather than `404`, adjust assertions to match the contract. The JWT request post-processor typically constructs an authenticated principal for MVC tests without validating real JWT signatures, so maintain a separate test suite for decoder, issuer, audience, and expiry configuration.

Crucially, the second and third tests use Alice's principal with Bob's and Carol's IDs. Testing only token validity or the `invoices:read` authority does not prove object authorization works.

## 7. Verifying Data Remains Unchanged After Denied Requests

For write operations, compare state before and after. Example:

```java
@Test
void userCannotUpdateAnotherUsersInvoice() throws Exception {
    TestInvoice invoice = testData.createInvoice("bob", "tenant-A");
    String originalAddress = invoiceRepository
            .findByPublicId(invoice.publicId())
            .orElseThrow()
            .getBillingAddress();

    mockMvc.perform(patch("/api/invoices/{id}", invoice.publicId())
                    .with(jwt().jwt(token -> token
                            .subject("alice")
                            .claim("tenant_id", "tenant-A"))
                            .authorities(new SimpleGrantedAuthority(
                                    "SCOPE_invoices:write")))
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                            {"billingAddress":"attacker-controlled"}
                            """))
            .andExpect(status().isNotFound());

    Invoice persisted = invoiceRepository
            .findByPublicId(invoice.publicId())
            .orElseThrow();
    assertThat(persisted.getBillingAddress()).isEqualTo(originalAddress);
}
```

In systems with auditing, events, or downstream integrations, add assertions for those components too. If tests use transaction rollbacks for fixture cleanup, ensure request execution and transaction boundaries do not cause assertions to read stale persistence contexts; flush/clear the entity manager or re-read via repository in a new transaction depending on test configuration.

## 8. Testing Tenant Context and Client-Declared Data

A common bug is the server taking `tenantId` from the body or query instead of the security context. Create a test where Alice in tenant A sends:

```json
{
  "tenantId": "tenant-B",
  "ownerId": "carol",
  "name": "Changed by Alice"
}
```

Outcomes to verify:

- The server does not use client-declared tenant or owner to expand scope.
- Fields outside the DTO are rejected or ignored per contract.
- Carol's object is not updated.
- Alice's object is not unintentionally moved into tenant B.
- Logs/audits do not record Alice as holding permissions in tenant B.

In addition to altering the `tenant_id` claim, test invalid claims, missing tenant, revoked tenant membership, and multi-tenant principals. For principals granted multi-tenant access, verify the caller operates only on the tenant active in the security context and corresponding policy.

## 9. Testing Lists, Search, Pagination, and Aggregations

List endpoints may not take an object ID directly yet still leak out-of-scope data. Create data for Alice, Bob, and Carol and verify:

- Results include only permitted objects.
- `totalElements`, `totalCount`, facets, statistics, and aggregations are computed strictly within the caller's scope.
- Filters such as `ownerId`, `tenantId`, and `customerId` do not let callers view unauthorized data.
- Sorting, cursors, and page tokens do not disclose IDs or data from another tenant.
- Prefix searches, email searches, invoice number searches, or date-range searches cannot enumerate out-of-scope objects.
- Exports generated from the same filters enforce the same authorization as list endpoints.

In particular, do not test only the first page. Place unauthorized objects at multiple positions in the dataset to confirm pagination applies after permission filtering. If using cursor pagination, test cursors generated by another user or tenant.

## 10. Testing Nested Objects, Batches, and Background Jobs

### Nested Objects

For `/api/orders/{orderId}/items/{itemId}`, create Order A1 belonging to Alice and Item B1 belonging to Bob's Order B1. Alice must not access Item B1 merely by knowing `itemId`. Also test combining Alice's `orderId` with Bob's `itemId` to ensure parent-child validation is enforced.

### Batch and Bulk

Send a request mixing IDs owned by Alice and IDs owned by Bob. If the contract is all-or-nothing, the entire request must fail and no object may be altered. If the contract permits partial results, the response must report per-item results clearly without disclosing sensitive details about denied objects. Unauthorized IDs must never be processed silently.

### Asynchronous Tasks

Create an export job while Alice has permission, then revoke permission before the worker executes. Verify the defined policy: either the worker re-checks permissions at runtime, or the job holds a time-limited, scoped permission snapshot approved at creation. Never let a queue message carry an arbitrary object ID that a worker fetches with an overly broad service account.

## 11. Testing Delegated Permissions and Business States

Authorization can depend on grants rather than solely on ownership. Test the following cases:

- A support agent with an active `READ` grant can view the object.
- The same agent without an `UPDATE` grant cannot modify the object.
- Once the grant expires or is revoked, subsequent requests are denied.
- A grant in tenant A does not apply to an object in tenant B.
- If the grantor loses sharing rights, subsequent behavior follows documented policy.
- Delegated permissions cannot be transitively re-delegated unless policy permits.

Beyond object permissions, test business states. Even the owner can be denied if an invoice is locked, an order is shipped, or a refund request is already processed. Good authorization tests isolate why access was denied: missing functional permission, owner/tenant mismatch, invalid grant, or forbidden business state.

## 12. Choosing Status Codes and Testing Information Leakage

An API may use `403 Forbidden` to indicate the caller is authenticated but lacks permission, or `404 Not Found` for both missing objects and out-of-scope objects to curb enumeration. Tests must adhere to the chosen contract.

Beyond status codes, compare:

- Response bodies, error codes, and messages.
- Headers, redirects, and pagination metadata.
- Noticeable differences in processing time that could allow object probing.
- Whether responses accidentally include partial data before returning an error.
- Whether error handlers or logs surface internal details to the client.

Strictly identical response times via artificial delays are unnecessary. Focus on eliminating needless discrepancies and ensuring data is neither retrieved nor returned before authorization completes.

## 13. Testing Caches and Intermediary Layers

Caches can defeat authorization if private responses are stored under a shared URL key. Using the same URL, send sequential requests as Alice and Bob and verify Bob never receives Alice's cached response.

Inspect every layer capable of caching:

- CDN or reverse proxy.
- API gateway.
- Application cache.
- ORM or query-layer cache.
- Browser cache and service workers.

For responses depending on principal or tenant, apply proper cache policies like `private` or `no-store`, partition caches by security context when caching is genuinely needed, and invalidate entries when permissions or object relationships change. Never rely on hard-to-guess cache keys to protect data.

## 14. Organizing Test Suites by Endpoint and Permission

A tracking table ensures no endpoint is overlooked:

| Endpoint | Read own | Read other user | Read other tenant | Write other user | No authority | Side effect check |
|---|---:|---:|---:|---:|---:|---:|
| `GET /invoices/{id}` | ✓ | ✓ | ✓ | N/A | ✓ | N/A |
| `PATCH /invoices/{id}` | N/A | N/A | N/A | ✓ | ✓ | ✓ |
| `DELETE /invoices/{id}` | N/A | N/A | N/A | ✓ | ✓ | ✓ |
| `GET /invoices` | ✓ | ✓ | ✓ | N/A | ✓ | N/A |
| `POST /invoices/bulk-export` | ✓ | ✓ | ✓ | N/A | ✓ | ✓ |
| `POST /orders/{id}/cancel` | N/A | N/A | N/A | ✓ | ✓ | ✓ |

Checkmarks indicate scenarios requiring tests; `N/A` means the column does not directly apply. For each endpoint, add tests for tenants, delegated grants, business states, data fields, and relevant secondary access paths.

Parameterized tests can run the same policy matrix across multiple actors and objects. However, do not test only a shared authorization helper and assume every controller is safe. Run integration tests through real endpoints to catch controllers, services, or repositories that forgot to invoke policy.

## 15. CI Integration and Evidence Collection

Cross-user/cross-tenant tests should run automatically in the pipeline before merge or release. Test suites can be organized into:

1. **Unit tests:** verify policy decisions across actor, action, object, tenant, and grants.
2. **Integration tests:** call endpoints through the real security filter chain, services, and database or equivalent test database.
3. **Contract tests:** verify status codes, response schemas, errors, and list/bulk behavior against the contract.
4. **End-to-end tests:** verify critical flows such as downloading invoices, cancelling orders, issuing refunds, or exporting.
5. **Security regression tests:** retain tests for previously discovered BOLA/IDOR flaws to prevent regressions.

Evidence should record test IDs, endpoint/version, principal/tenant fixtures, synthetic object references, CI outcomes, and post-request data state. Never store tokens, real data, or secrets in test artifacts. If a test is skipped, the pipeline must clearly show the reason and risk acceptor; never count skipped tests as passed.

When a flaw is found, record the endpoint, action, object type, affected user/tenant scope, reproduction steps using synthetic data, and potential side effects. After fixing, add regression tests for both denied cases and valid cases to avoid locking out legitimate users.

## 16. Cross-User and Cross-Tenant Checklist

- [ ] Include at least two users in the same tenant and two independent tenants.
- [ ] Include fixtures for owner, non-owner, delegated user, service account, and anonymous.
- [ ] Define the actor/action/object/tenant matrix before writing tests.
- [ ] Test reading, editing, deleting, exporting, and business actions on others' objects.
- [ ] Test tampering with IDs in path, query, body, headers, and nested objects.
- [ ] Test that `ownerId`, `userId`, or `tenantId` cannot be spoofed via client-sent data.
- [ ] Test that lists, search, pagination, aggregations, and batches return only permitted data.
- [ ] Verify that databases, events, notifications, files, and downstream services remain unchanged on denied requests.
- [ ] Test action-specific grants, expired grants, revoked grants, and forbidden business states.
- [ ] Test that responses, status codes, caches, and metadata disclose no out-of-policy data.
- [ ] Run tests through real endpoints/security filter chains with regression coverage in CI.
- [ ] Fixtures use synthetic data; artifacts contain no tokens or production data.

## Conclusion

Testing access to another user's or tenant's objects must prove that permissions are enforced across every access path and at both read and write time. Build fixtures with multiple owners, tenants, and delegated relationships; establish an actor/action/object matrix; call real endpoints with distinct principals; and inspect responses, database state, and side effects. Combining policy unit tests with integration, contract, and regression tests in CI catches BOLA, tenant isolation violations, and recurring authorization bugs before they reach production.
