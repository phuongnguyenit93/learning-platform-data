# Tenant Isolation Test

## 1. Objective of Tenant Isolation Testing

A **tenant isolation test** verifies that identities, permissions, data, and processing state of one tenant cannot be used outside the scope granted to that tenant.

In a multi-tenant system, the same endpoints and infrastructure may serve multiple organizations. A user from tenant A can authenticate validly yet still must not read resources belonging to tenant B. Therefore, verifying that unauthenticated requests are rejected does not prove tenant isolation.

A test suite must verify both sides:

- Authorized subjects can execute intended functions within their own scope.
- Unauthorized subjects cannot read data, cause write side effects, or receive out-of-scope secondary outputs.

The second point includes indirect paths such as search, record totals, caches, export files, background jobs, and admin tools. Properly protecting a detail-read API is insufficient to conclude the entire system is isolated.

## 2. Defining What Counts as a Tenant

Before writing tests, clarify how tenants are identified and enforced. Systems may use a shared database with a tenant column, separate schemas, separate databases, or a combination.

Tenants may also be selected via hostname, URL path, or account context. A caller-selected value does not by itself prove membership in that tenant.

| Component | Questions Requiring Answers |
| --- | --- |
| Subject identity | In which namespace are identifiers managed; are issuers or identity domains involved? |
| Membership | Into which tenants is the user or workload granted access? |
| Selected tenant | Where does the value come from and how is it verified against permissions? |
| Resource | From what data is a resource's actual tenant determined? |
| Admin privileges | Do tenant admins differ from platform admins? |
| Valid sharing | Are there public resources, cross-tenant shares, or explicitly granted delegations? |

Do not assume every cross-tenant access is invalid if the product has approved sharing features. Tests must distinguish access backed by an explicit grant from access relying merely on knowing an ID or altering parameters.

Likewise, a user with memberships in both A and B must be tested as a distinct case. The goal is preserving the active scope and specific permissions, not rejecting every multi-membership account.

## 3. Building Fixtures Capable of Detecting Scope Confusion

Use synthetic data created in a clearly scoped test environment. A minimal fixture set might include:

| Fixture | Tenant | Permissions or Characteristics |
| --- | --- | --- |
| `viewer_A` | A | Permitted to read a set of A's resources |
| `admin_A` | A | Tenant A admin, holds no platform permissions |
| `viewer_B` | B | Permitted to read a set of B's resources |
| `member_AB` | A and B | Holds memberships in both; permissions may differ |
| `worker_A` | A | Workload serving only tasks within A |
| `resource_A` | A | Contains synthetic data marker unique to A |
| `resource_B` | B | Contains distinct marker to detect accidental return of B's data |

If a platform admin account exists, keep it as a separate fixture. Never use it as the default identity across tests, because broad permissions can mask scope-checking bugs.

Both tenants should share some identical names or local keys if the schema permits—for example, both having a resource with business code `CASE-100`. This helps catch caches or queries keyed solely on local codes without the tenant.

Do not force duplicate IDs if the system requires globally unique IDs. You can still use identical display names or business keys to verify lookups using those fields.

Test clients or sessions must be independent when simulating distinct subjects. Never let an admin cookie from setup accidentally accompany `viewer_A`'s request.

## 4. Establishing a Permission Matrix Before Sending Requests

Expected outcomes must derive from an independent policy rather than the response under test. Illustrative example without cross-tenant sharing:

| Subject | Action | Resource | Expected Outcome |
| --- | --- | --- | --- |
| `viewer_A` | Read | A resource within granted scope | Allow |
| `viewer_A` | Read | B resource | Deny |
| `viewer_A` | Write | B resource | Deny with no data modification |
| `admin_A` | Administer | Tenant A configuration | Per A admin rights |
| `admin_A` | Administer | Tenant B configuration | Deny |
| `worker_A` | Process job | B resource | Deny unless explicitly granted |
| Unauthenticated | Read | Private resource | Deny per API contract |

Within the same tenant, granular permission tests are still needed. Two users in tenant A are not necessarily allowed to read the same resources or view the same sensitive fields.

A good cross-tenant test includes a positive control: the same endpoint must work for a properly authorized subject in B. If A's request fails because the endpoint is broken or fixture B does not exist, that is not valid evidence of authorization.

## 5. Varying Each Tenant and Resource Selection Input

Keep the authenticated identity fixed and vary one input per run to identify which condition is actually enforced.

Variants can include:

- Changing the tenant in the path while keeping A's token or session.
- Keeping tenant A while substituting a real resource ID belonging to B.
- Changing tenant or owner in the body of create and update operations.
- Changing query parameters or headers used for scope selection.
- Trying a different tenant hostname in test infrastructure configured for that scenario.
- Altering both parent ID and child ID in nested resources.

For example, a hypothetical request shaped like:

```text
GET /tenants/A/cases/{resource_B_id}
```

must not read B merely because the endpoint received path A. Conversely:

```text
GET /tenants/B/cases/{resource_B_id}
```

must also be disallowed for `viewer_A` lacking an appropriate membership or grant.

These paths illustrate the idea only and do not assert the repository contains matching APIs.

### Nested Resources and External References

For paths like tickets and attachments, verify the attachment genuinely belongs to the specified ticket and tenant. Checking permissions solely on a caller-supplied parent before loading the child globally can miss this constraint.

When creating a record referencing another user, group, or resource, verify those references also fall within permitted scope. A new record in tenant A linked to an object in B can still cause downstream effects or leaks.

## 6. Confirming Rejection via Both Data and Side Effects

A failed response is insufficient if the backend altered data before returning the error.

For write operations, snapshot initial state, send the unauthorized request, then reconcile:

| Side Effect Type | What to Confirm |
| --- | --- |
| Primary record | No unintended changes to tenant, owner, content, or version |
| Secondary records | No unauthorized attachments, memberships, grants, or links created |
| Messages or jobs | No work dispatched that could continue unauthorized actions |
| Files and exports | No out-of-scope outputs generated or published |
| Notifications | No B data sent to A's recipients or channels |
| Audit | Denied action logged accurately per contract, not false success |

State observation must use an authorized test mechanism isolated from the caller's identity. Never expose an API reading the whole database to clients merely for testing convenience.

Illustrative pseudocode:

```text
before = fixtureStateOf(resource_B)

response = callUpdate(
    authenticatedAs = viewer_A,
    target = resource_B,
    proposedChange = syntheticChange
)

assertDeniedAccordingToApiContract(response)
assertNoProtectedDataDisclosed(response)
assertFixtureStateEquals(resource_B, before)
assertNoUnauthorizedDownstreamWorkWasCreated()
```

This describes test design, not a built-in test API. Specific response codes may be chosen to minimize disclosing resource existence; tests must check against the exact contract rather than enforcing one code across every app.

For reads, inspect body, headers, error messages, and metadata that might contain B's name, ID, or path. Searching for B's marker is helpful, but does not replace verifying the full response schema and allowed data scope.

## 7. Lists, Search, Analytics, and Batches

Detail endpoints typically receive more attention than aggregate paths. A test suite must cover at least these categories:

| Access Path | What to Reconcile |
| --- | --- |
| Paginated lists | All items belong to granted scope; totals and pages consistent |
| Search | Results, snippets, suggestions, and metadata do not leak B |
| Analytics | Counts and aggregations operate over the right dataset |
| Batch read | No B data included in A's response |
| Batch write | All-or-nothing or partial behavior per contract; unauthorized items unchanged |
| Export | Dataset, output file, and download permissions match scope |

When verifying expected outputs, compare the set of valid IDs against returned IDs rather than checking only item counts. A response with 10 items might still contain 9 resources from A and 1 from B.

Test multiple pages, empty filters, sorting, and zero-result queries. When permissions are applied after aggregation or after pagination, total counts can unintentionally reflect broader data even when displayed rows are filtered.

For batches, the contract may specify rejecting the whole batch or processing permitted items and returning per-item statuses. Tests must validate the exact designed behavior and ensure unauthorized items cause no side effects.

## 8. Caches, Connection Pools, and Reused Contexts

Isolation bugs can occur when a subsequent request reuses state left over from a prior request. Run tests with both cold and warmed caches.

A useful sequence:

```text
1. Subject B reads resource B and warms the cache.
2. Subject A requests a resource with an easily confused key.
3. Confirm A does not receive B's cached data.
4. Reverse A/B order and repeat per test scope.
```

Cache keys containing only resource ID or business code may omit tenant; keys containing only tenant may omit finer-grained permissions within that tenant. Tests must reflect the factors that actually determine content.

If the database layer uses tenant context attached to a connection, test setting, restoring, and clearing context when connections return to the pool. If the app uses thread-bound context, test thread reuse and asynchronous handoffs.

Database row filtering or permission mechanisms must be tested through the exact identity and connection path the application uses. Testing with a database account that bypasses limits may not represent real workload behavior.

Include cases where requests fail mid-flight, cancel, or time out. Faulty cleanup paths can leave B's context on a connection or thread for A's next request even when happy paths work properly.

## 9. Workers, Queues, and Asynchronous Exports

Jobs often outlive the request that created them. Verify that tenant, subject, and permission scope are propagated and re-verified per the processing contract.

Notable scenarios include:

- Job A's body declares resource B, submitted by a client lacking corresponding rights.
- A consumer processes job B then immediately processes job A on the same worker.
- Message retries or reprocessing preserve the right tenant.
- The creator's membership is removed while the job is queued.
- Output files generated by jobs are saved in the right namespace and accessible only to authorized parties.

Message metadata is not automatically trustworthy. Consumers must know which senders are allowed to declare that scope and under whose permissions actions execute. Tests should exercise this verification path using authorized test fixtures and producers.

For exports, test job creation, execution, and result download per policy. A job extracting only A's data can still leak if the download URL or endpoint lets B fetch it outside granted permissions.

Authorization tokens inside download links must not appear intact in test reports or logs. If a feature intentionally supports sharing via scoped links, test the exact constraints of those links rather than assuming every recipient must hold the same app session.

## 10. Memberships, Admin Rights, and Lifecycle Changes

Testing after permission changes helps catch stale caches or tokens holding scope longer than required.

| Change | Outcome to Define and Test |
| --- | --- |
| Remove membership A | Access to A expires within committed timeframe |
| Retain user's membership B | Changes in A are not accidentally applied to B |
| Remove tenant A admin role | No longer administers A even if login session persists |
| Revoke workload A permissions | New jobs and requests respect revoked scope |
| Transfer or share resource | Related permissions and caches update per policy |

If the system allows synchronization or revocation lag, establish an explicit convergence deadline and state-verification method. Never add an arbitrary long sleep simply to stop a test from failing.

Tenant A admin rights must not automatically grant platform admin rights. Test client configuration, member invitation, role assignment, and identity-linking operations, because these can mint new access even without directly reading business resources.

Two accounts sharing the same email across different identity domains or tenants do not automatically prove they are the same subject. When account linking exists, test verification mechanisms and feature-specific constraints; never let email-based matching open cross-tenant access.

## 11. Concurrent Tests and Generalizable Invariants

Sequential scenarios explain root causes. Concurrent scenarios uncover shared contexts, races, and overwritten caches.

Send transactions for A and B carrying distinct marked data across the same set of instances or workers within defined test load limits. Then inspect every response and side effect rather than just total successful request counts.

An invariant usable to generate many cases:

```text
For every subject S and resource R in the test set:
    if there is no membership or grant permitting the action,
    S must not receive R's protected data
    and the action must cause no out-of-scope side effects.
```

Authorized sharing, platform administration, or multi-tenant workloads must be modeled explicitly in expected outcomes. Never oversimplify the invariant to flag intentional grants as bugs.

Randomized tests should record seeds and fixtures for reproducibility. Never rely on production resource IDs or scan out-of-scope systems looking for cross-tenant cases.

## 12. Evidence, Coverage, and Common Pitfalls

A test report should record fixture subject, selected tenant, resource, action, policy version, expected outcome, actual outcome, and sanitized evidence.

Do not log tokens, cookies, workload keys, or real user data in artifacts. Correlation IDs and fixture references generally suffice to tie events to verified state.

| Misleading Conclusion | Why It Is Insufficient |
| --- | --- |
| Missing token is denied so tenant is isolated | Has not tested valid identities from other tenants |
| Cross-tenant request errored so it is safe | Endpoint or fixture may be broken, or write side effect occurred |
| No B marker on first page | Does not cover metadata, later pages, exports, or other fields |
| Separate databases means no tests needed | Routers, caches, workers, and admin rights can still pick the wrong target |
| Policy unit tests all pass | Does not prove enforcement points and tenant sources are wired properly |
| One concurrent run had no errors | Evidence only for the observed execution schedules |

Layer unit tests for rules, integration tests for queries and contexts, and end-to-end tests for critical journeys. When a bug is discovered, add a regression case at the layer that can reproduce and explain its root cause.

A tenant isolation test is valuable when it proves boundaries hold across the entire access path: from authenticated identity, tenant and resource selection through queries, caches, workers, and returned outputs. Accurate data reads and absence of unauthorized write effects must be verified together.
