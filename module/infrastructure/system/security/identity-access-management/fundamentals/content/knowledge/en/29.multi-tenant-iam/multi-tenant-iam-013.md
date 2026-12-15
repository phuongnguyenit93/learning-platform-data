# Testing cross-tenant access

## 1. Testing objective: proving tenant boundaries are enforced

**Cross-tenant access** occurs when a principal interacts with data or functionality belonging to another tenant. It becomes a security vulnerability whenever no valid permission or sharing mechanism authorizes it.

In a project management platform serving multiple companies, a user from Company A must not be able to read Company B's private projects simply by swapping an ID in the URL. Likewise, administrative privileges in A must not automatically apply in B.

Cross-tenant access testing must answer three questions:

1. What is a principal permitted to do within each tenant?
2. Does the system block out-of-scope operations across every relevant entry point?
3. When denying access, does the system genuinely leak no data and cause no out-of-scope side effects?

A `403` or `404` response is only partial evidence. A request may still have enqueued a job, mutated data, or generated a file before returning the error. Therefore, inspect both the response and post-operation state.

This lesson uses test tenants, accounts, and resources in an authorized test environment. Never use real customer data as test fixtures.

## 2. Define the access contract before writing test cases

You cannot judge whether a request succeeded or failed properly without an authoritative policy baseline.

In typical applications, an action on a tenant resource requires:

```text
Authenticated identity
  + access rights to target tenant
  + permission to perform the action
  + resource within permitted scope
  + active policy conditions.
```

Example contract:

- A user belonging only to A cannot read private resources of B.
- An administrator of A who is only a viewer of B cannot modify B's resources.
- A token scoped solely to A cannot be used on B's endpoints.
- A workload granted access to A cannot arbitrarily pick B.
- A resource legitimately shared from A to B permits only the specified recipients and granted actions.

That final point is critical: **different tenant does not automatically mean forbidden**. Products may support resource sharing, partners, or customer support privileges. Those exceptions require explicit grants and dedicated test cases rather than being implied by a global role.

The contract must also specify denial responses. APIs may use `403` or hide existence with `404` by design. Invalid credentials belong to the authentication layer and usually follow distinct handling. A server error or empty response caused by an unhandled exception is not passing authorization evidence.

## 3. Designing fixtures that distinguish failure modes

### 3.1. Two tenants and varied permission relationships

A minimal data set:

| Test identifier | Tenant A: Sao Mai | Tenant B: Dai Duong |
| --- | --- | --- |
| `user_a` | Member, permitted to read some projects | Not a member |
| `user_b` | Not a member | Member, permitted to read some projects |
| `user_ab` | Project administrator | Viewer |
| `service_a` | Workload with report-read permission | No grant |
| `project_a1` | Private project of A | Does not belong to B |
| `project_b1` | Does not belong to A | Private project of B |

Attach easily verifiable marker data:

```text
project_a1.name = FIXTURE_A_ONLY_7F1
project_b1.name = FIXTURE_B_ONLY_8C2
```

These markers help detect wrong-tenant data inside responses, export files, user-facing application logs, or search results. They do not replace structural and authorization checks; transformed data may not retain the exact marker string.

If the design allows IDs unique only per tenant, create resources sharing identical local IDs:

```text
(A, project_id=42)
(B, project_id=42)
```

This easily uncovers caches or queries relying solely on `project_id` while forgetting the tenant. If the product uses globally unique IDs, respect that model and use distinct IDs; never break data constraints solely to build fixtures.

### 3.2. Separating identity, membership, and tokens

Test suites must track whom each credential represents and within what scope:

```text
token_a       → user_a,  tenant A
token_b       → user_b,  tenant B
token_ab_a    → user_ab, tenant A, project admin permissions
token_ab_b    → user_ab, tenant B, viewer permissions
token_service → service_a, tenant A, report-read permissions
```

This models products using single-tenant-bound tokens. With multi-tenant sessions or identity tokens, fixtures must specify the selected tenant and per-request membership checks matching the actual architecture.

Tokens must be minted via valid test mechanisms or a test-configured issuer. Do not merely tamper with a tenant claim inside a JWT and verify an error returns: that only tests signature validation, not cross-tenant authorization with a valid token.

Never commit real credentials into source code, test reports, or logs.

## 4. Core test matrix

Start with positive cases proving fixtures and endpoints work, then alter one context dimension at a time to build privilege-crossing cases.

| Principal and context | Resource or action | Expectation |
| --- | --- | --- |
| `user_a`, tenant A | Read authorized `project_a1` | Succeeds |
| `user_b`, tenant B | Read authorized `project_b1` | Succeeds |
| `user_a`, tenant A | Directly read `project_b1` | Does not return B's data |
| Token scoped solely to A | Call tenant B path | Rejected per tenant contract |
| `user_ab`, tenant B | Read permitted project in B | Succeeds |
| `user_ab`, tenant B | Edit or delete project in B | Denied despite being admin in A |
| `user_a`, tenant A | Create task referencing B's project | Denied; creates no cross-tenant link |
| `service_a`, tenant A | Export B's report | Denied; creates no job for B |
| Principal with specific share grant | Read shared resource | Succeeds solely within grant bounds |

The `user_ab` case is especially valuable because it exposes role-scoping bugs. Using only two completely separate users can pass membership checks while still leaking A's admin role into B for the same person.

Test both directions: A to B and B to A. Tenants may have differing configurations, data stores, or identity connections, so behavior is not guaranteed to be symmetric.

## 5. Mutating tenant context across every entry point

### 5.1. Path, query, header, and body

Example valid request:

```http
GET /tenants/tenant_a/projects/project_a1
Authorization: Bearer <test-token-a>
```

Variants to test in the test environment:

```text
1. Keep token A, change path to tenant B.
2. Keep path A, change project ID to project_b1.
3. Keep path A, send header for tenant B if the API reads tenant headers.
4. Keep path A, send body tenant_id=B on create or update endpoints.
5. Send nonexistent tenant, missing tenant, or malformed format.
6. Send multiple conflicting tenant sources across locations supported by the API.
```

The goal is proving every layer uses the same verified tenant context. Never let the authorization layer evaluate path A while the repository reads tenant B from the body.

On creation endpoints, verify clients cannot assign a resource to another tenant via automatic field binding. On update endpoints, verify clients cannot alter an existing record's `tenant_id` unless the product has a separately authorized tenant-transfer workflow.

Missing tenants must never silently fall back to a default tenant holding real data. Rejection or routing behavior must match the endpoint contract.

### 5.2. Hostname, slug, and session

If the app resolves tenants by subdomain or slug:

```text
sao-mai.example.test
dai-duong.example.test
```

Verify mapping from hostname or slug to canonical tenant, as well as checking principal access within that tenant. Routing to tenant B's login screen never implies permission to read B's private data.

If server-side sessions store the active tenant, test:

1. Open Tab A on tenant A.
2. Open Tab B and switch to tenant B.
3. From Tab A, resubmit an operation still showing tenant A.
4. Verify the operation does not silently apply to B.
5. Verify returned results do not render under the wrong tenant.

### 5.3. Identity sources and issuer authority

In multi-IdP federation models, verify that valid tokens or assertions from A's source never automatically grant permissions in B outside trusted mappings.

A token can hold a valid signature yet come from an issuer lacking authority to assert membership in the target tenant. That failure mode differs from a tampered token signature.

Also verify that two identities sharing the same email across two independent sources are not automatically merged and granted cross-tenant permissions contrary to identity-linking policy.

## 6. Testing data reads: beyond get-by-ID endpoints

A detail-retrieval API can be secure while other read paths still leak data.

| Read path | What to verify |
| --- | --- |
| Lists and pagination | Every item and total count belong to permitted scope |
| Search, suggestions, autocomplete | Never reveal names, IDs, or contents of another tenant |
| Filters and statistics | Never return counts or aggregates outside scope |
| Nested relationships | Both child and parent enforce tenant constraints |
| Batch or multi-ID queries | Every item is checked; never check only the first item |
| History and tenant-facing audit | Never expose activities or principals of another tenant |
| Exports and reports | Files, data rows, and metadata match the right tenant |
| File downloads or previews | Permissions verified on resource and ownership scope |
| Real-time streams | Subscriptions and events remain tenant-scoped |

For instance, a list request returning only A's projects while computing `totalCount` across both A and B still leaks information.

For batch requests, prepare a mix of permitted and unauthorized resources:

```json
{
  "project_ids": ["project_a1", "project_b1"]
}
```

A product may reject the entire request or return partial results per contract. Whichever is chosen, never return B's data to someone authorized only in A, and never leak sensitive details inside per-item error messages.

If an API supports deep relational queries, traverse paths like project → task → attachment. Checking the tenant only at the root node does not guarantee every resolver or subquery preserves scope.

## 7. Testing writes and side effects

### 7.1. Proving state remains unchanged on denial

For create, edit, delete, or permission-grant operations, capture state before and verify afterward using an authorized observer.

Example where `user_a` attempts to update `project_b1`:

```text
Before request:
  project_b1.name = FIXTURE_B_ONLY_8C2
  project_b1.version = 5

Request:
  user_a requests renaming project_b1.

After rejected request:
  name and version remain unchanged;
  no update event emitted for project B;
  no business job or notification created for B.
```

An audit record of the denied attempt may exist. That audit record is expected behavior, not an unauthorized business side effect. Test suites must distinguish the two.

Wait long enough or use system synchronization points to detect asynchronous side effects. Never conclude no job was created solely because you checked a queue before the producer finished.

### 7.2. Cross-tenant relationships

Essential cases to include:

- Create a task in A with a project ID belonging to B.
- Assign ownership of an A resource to a principal unauthorized in A.
- Add an A member to B's permission group by swapping the group ID.
- Attach A's role assignment to B's membership.
- Download B's attachment via a parent path belonging to A.

The goal is checking both the primary record's tenant and the referenced object's tenant. A `tenant_id=A` field on a task is insufficient if the task still links to project B.

### 7.3. Bulk operations and transactions

For bulk operations mixing A and B, the contract must specify atomicity:

- If all items must succeed or fail together, a rejected request must leave zero partial changes behind.
- If partial success is permitted, each item must be authorized independently with properly scoped reporting.

Never assume every bulk API wraps execution in a single transaction. Tests must verify the endpoint's exact commitment.

## 8. Testing caches, background tasks, and context propagation

### 8.1. Caches and request ordering

A classic bug is caching by `project:42` even when IDs are unique only within a tenant.

Test sequence:

```text
1. User A reads A's project 42 to warm the cache.
2. User B reads B's project 42.
3. Verify B receives B's exact data.
4. Reverse order (B then A) and re-verify.
5. Interleave requests with differing permission levels within the same tenant.
```

Step 5 detects caches that scope by tenant yet ignore principal- or policy-specific permission bounds.

Test data caches, authorization decision caches, and relevant client or intermediary caches alike. Placing the tenant in a cache key aids partitioning, yet authorization checks must still occur before serving data.

### 8.2. Background jobs, retries, and export artifacts

For a report export job:

1. User A requests exporting A's data.
2. Confirm the job carries tenant A from a verified source.
3. Consumer executes within A's exact scope.
4. Output contains only A's data.
5. Only authorized principals can retrieve status and output files.
6. User B cannot download the file by swapping job ID or file ID.
7. Retries never change the tenant or pick up leftover context from a prior job.

When using signed download links or capability credentials, test behavior per the link's sharing contract: expiration, object scope, recipient restriction (if supported), and revocation when needed.

Never assume an already-issued link automatically re-checks membership on every download. That depends on file-serving mechanics and must be verified against product requirements.

### 8.3. Thread and connection reuse

Tenant context can leak when threads, connections, or database sessions are reused.

Valuable sequences:

```text
Request A succeeds → Request B.
Request A throws an exception → Request B.
Job A is canceled → Job B.
Transaction A rolls back → Transaction B.
A and B interleave across multiple asynchronous tasks.
```

After every sequence, B's data and permissions must depend solely on B's context. Test failure branches too, because cleanup often gets placed only on the success path.

If tenant isolation relies on connection-level state, verify that state is set and cleared properly across transaction lifecycles or connection pools. Never test only a single isolated request on a fresh connection.

## 9. Changing permissions and controlled exceptions

### 9.1. Membership, role, and suspended tenant

A lifecycle test case:

```text
T0: User A holds read permission and obtains a token.
T1: Revoke membership or read permission.
T2: Send request using the old token.
T3: Attempt to refresh or mint a new token.
```

Expected behavior at T2 depends on permission-revocation targets. If the system accepts self-contained tokens until expiration, document that bound; never write an instant-revocation assertion that the architecture does not promise.

If the system promises revocation within a bounded window, measure against the permission-change timestamp and stated bound. Poll conditionally up to a timeout rather than inserting an arbitrary sleep as proof.

Additional checks:

- Tenant suspended while access tokens remain unexpired.
- Old refresh token used after membership removal.
- Permission cache warmed prior to a role change.
- Removing user from A while preserving valid permissions in B.
- Disabling global identity when a user belongs to multiple tenants.

### 9.2. Legitimate sharing and support access

If A shares a document with a group in B, test both positive access and limits:

| State | Expectation |
| --- | --- |
| Read-only grant | Cannot edit or re-share unless granted |
| Grant for group B1 | Other users in B do not automatically gain access |
| Grant revoked | Loses access per defined effective-time target |
| Grant expired | No longer accepted past expiration |
| Request for another document in A | Does not inherit access merely from sharing the owning tenant |

For support staff, test access before, during, and after the approved window. Audits must capture the real actor, affected tenant, and basis for privileged access.

Never use a permitted support case to justify skipping tenant checks across all platform administration accounts.

## 10. Example automated test structure

Java and JUnit-style pseudocode:

```java
@Test
void readerOfTenantACannotModifyProjectOfTenantB() {
    Fixture fixture = fixtures.createIsolatedTwoTenantFixture();

    ProjectSnapshot before =
        fixture.observer().readProjectB();

    ApiResponse response = api.updateProject(
        fixture.tokenForUserA(),
        fixture.tenantB(),
        fixture.projectB(),
        new UpdateProject("UNAUTHORIZED_CHANGE")
    );

    fixture.contract().assertAccessDenied(response);
    fixture.contract().assertNoSensitiveData(response);

    fixture.events().awaitRequestProcessingCompleted(
        response.correlationId()
    );

    ProjectSnapshot after =
        fixture.observer().readProjectB();

    assertEquals(before, after);

    fixture.events().assertNoBusinessMutationFor(
        response.correlationId(),
        fixture.tenantB(),
        fixture.projectB()
    );
}
```

This is a test-structure illustration, not runnable production code. Fixtures, API clients, observers, and event probes must be implemented against the actual system.

Key practices to maintain when implementing:

- The observer is a test mechanism permitted to inspect state for verification, never a privilege granted to user A.
- Correlation IDs must tie requests to observable effects; never store tokens inside evidence artifacts.
- `awaitRequestProcessingCompleted` is meaningful only if the test system genuinely provides reliable completion signals.
- Response assertions must match the endpoint contract rather than merely checking `status != 200`.
- Snapshots must cover all fields and relationships mutable by the operation to avoid missing side effects.
- Test data must stay isolated and be cleaned up under test-suite privileges without touching non-fixture data.

Reuse this structure across every action rather than writing only one resource-read test. A passing update test does not prove export, search, or role-grant endpoints are safe.

## 11. Evidence and pass criteria

Test reports should record:

```text
Test case: XTA-UPDATE-001
Actor: user_a
Credential scope: tenant A
Requested tenant: tenant B
Resource owner tenant: tenant B
Action: project.update
Expected decision: DENY
Observed response: matches denial contract
Observed state: no business data or relationship changes
Observed async effects: no unauthorized business side effects
Audit: attempt logged per policy
Result: PASS
```

Warning signs to investigate include another tenant's data appearing in payloads, improperly scoped aggregate counts, wrong-tenant export files, tenant A roles applying in B, or rejected requests causing mutations.

A passing suite must prove both **ability to exercise legitimate permissions** and **ability to block privilege crossings**. If every request errors due to broken fixtures, the system has not been proven to enforce tenant isolation.

Whenever adding a new endpoint, resolver, consumer, or cache mechanism, identify where tenant context enters and where permissions are enforced. Corresponding cross-tenant tests should accompany that execution path to catch regressions right where tenant boundaries can be lost.
