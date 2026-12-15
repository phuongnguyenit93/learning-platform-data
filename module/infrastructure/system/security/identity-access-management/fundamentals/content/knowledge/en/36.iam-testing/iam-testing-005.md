# Object-Level Authorization Test

## 1. What Does Object-Level Authorization Testing Detect?

An **object-level authorization test** verifies that a subject can perform only permitted actions on the exact target resource object within the proper context. An object could be a specific document, order, course, payment record, or attachment.

Authentication establishes whether a request has a verified identity. Functional permission indicates whether the subject is allowed to invoke that type of operation. Neither fully answers the question: **is this subject allowed to perform this operation on this specific record?**

For example, Alice and Bob both have the `member` role and can invoke the read-document function. Alice can read her own private document, but must not read Bob's private document without a sharing relationship or other policy-granted permission.

A bug at this layer allows an authenticated user to access or modify out-of-scope objects. Hard-to-guess IDs, hidden UI buttons, or a gateway validating tokens cannot substitute for backend object-level permission enforcement.

The test goal is not to reject every object that is "not mine." Systems may involve sharing, assignment, scoped administration, or public resources. Outcomes must rest on the defined policy rather than an overly simplistic ownership assumption.

## 2. Defining Policy as an Independent Source of Expectations

An authorization decision can depend on:

```text
verified subject
+ requested action
+ actual resource object
+ subject-object relationship
+ tenant and relevant context
+ sufficiently fresh policy and state
-> allow / deny per contract
```

Before writing tests, express those rules using clear business examples. If test expectations simply invoke the same authorization function under test, both can share the same bug while tests still pass.

An illustrative policy for private documents in this lesson:

- Owners can read, edit content, and delete their own documents in their corresponding tenant.
- Users granted read-only sharing can read only the specifically shared document.
- Users with the `auditor` role can read documents within their tenant per granted scope, but cannot edit or delete them.
- Regular members have no rights on others' private documents without an appropriate relationship.
- No cross-tenant access is permitted in this illustrative model.

This policy is for lesson purposes. A real system must substitute its own permission contract, including legitimate exceptions if any.

Testing field-level authorization—such as who can edit the `ownerId` field—is related but not synonymous with object-level authorization. You need to know whether a bug lies in access to the object itself or permissions on individual fields of an accessible object.

## 3. Building Fixtures Capable of Distinguishing Boundaries

Use synthetic data within an authorized test environment, with subjects and resources having explicit relationships.

| Subject | Tenant | Role and Relationship in Fixture |
|---|---|---|
| Alice | A | Member; owns document A1 |
| Bob | A | Member; owns document A2 |
| Reader-A | A | Granted read access to A1, not shared A2 |
| Auditor-A | A | Holds audit read access to documents in A per illustrative policy |
| Carol | B | Member; owns document B1 |

| Object | Tenant | Owner | Additional Relationship |
|---|---|---|---|
| A1 | A | Alice | Reader-A allowed to read |
| A2 | A | Bob | Not shared with Alice or Reader-A |
| B1 | B | Carol | Not shared to tenant A |
| Attachment-A1 | A | Belongs to document A1 | Permissions follow parent document contract |

From the policy, part of an expectation matrix can be constructed:

| Subject | Object | Read | Edit Content | Delete |
|---|---|---|---|---|
| Alice | A1 | Allow | Allow | Allow |
| Alice | A2 | Deny | Deny | Deny |
| Reader-A | A1 | Allow | Deny | Deny |
| Reader-A | A2 | Deny | Deny | Deny |
| Auditor-A | A2 | Allow | Deny | Deny |
| Auditor-A | B1 | Deny | Deny | Deny |

A single account with a global admin role is rarely sufficient to uncover authorization separation bugs. You need subjects with the same functional role but different object relationships, alongside subjects in different tenants.

Subjects' credentials must be valid for the application under test. If Alice's token is expired, testing "Alice cannot read A2" might be rejected at authentication without ever exercising object-level authorization.

## 4. Using Positive Controls to Avoid Passing for the Wrong Reason

Before a rejection case, have proof that the call path works and the subject can perform an equivalent valid operation.

For example:

```text
Positive control:
    Alice reads A1 using valid credentials -> receives exact A1 data

Negative case:
    Alice reads A2 using the same auth context -> does not receive A2 data
```

If both requests fail because the endpoint does not exist, a mock is misconfigured, or the environment lacks data, the test suite has not proven the permission boundary.

For write operations, create isolated fixtures or restore the test data belonging to a case before running the next case. Never let a delete-document case cause subsequent tests to fail merely because the object no longer exists.

Positive controls must confirm both content and the active identity. A stale admin session lingering in the test client can cause requests to run under a different principal than the test author intended.

## 5. Essential Cross-Access Cases

### 5.1. Cross-Subject Within the Same Tenant

Keep Alice's credentials constant and change the target object from A1 to A2. Test read, edit, and delete individually per the matrix.

Do not test only read operations. A backend might check ownership on `GET` while forgetting it on an update, file download, or export path.

### 5.2. Cross-Tenant

Use a subject in A to access B1 via a known valid identifier in the fixture. Also test cases where both tenants share identical role names.

Do not rely on B1's ID being hard to guess to consider the boundary secure. Tests must supply real IDs in the test environment to reach the actual authorization condition.

Tenant fields sent by the client in path, query, body, or headers must not override the principal's tenant or the object's real tenant. Test cases must check such mismatches against the API contract.

### 5.3. Same Object, Different Actions

Reader-A can read A1 but cannot edit or delete it. Auditor-A can read A2 but cannot modify its content. These cases detect backends using a single coarse "can access" flag for all actions.

Permissions to invoke administrative functions and permissions to administer a specific object must also be separated. If the system has project- or tenant-scoped admins, include cases proving that role does not exceed its granted scope.

## 6. Checking Every Place an Object Is Referenced

Objects do not appear only in paths like `/documents/{id}`.

| Reference Path | Illustrative Example | What to Test |
|---|---|---|
| Path parameter | Read a document by ID | Permissions on that specific document |
| Query parameter | Filter by project or owner | Filters do not widen the viewable set |
| Request body | Send `documentId` to edit or process | Checks not skipped because ID is in the body |
| List of IDs | Batch read or update multiple documents | Permissions applied per item per contract |
| Parent-child relation | Project, document, and attachment | Child resource truly belongs to specified parent and is accessible |
| Async job | Trigger export then download result | Create, status check, and result download all controlled |
| Event channel | Subscribe to document updates | Subscription and emitted data match scope |
| Download or redirect link | Download attachment | Does not mint or return capabilities beyond granted permissions |

These examples illustrate API shapes, not pre-existing endpoints in a specific system.

If multiple interfaces exist—such as REST, graph queries, WebSockets, or internal APIs—test their respective enforcement points within integration scope. One secure route does not automatically guarantee another route touching the same data enforces permissions.

Changing `ownerId` or `tenantId` in a payload can also involve field-level authorization or mass assignment. Add tests for update rules on these fields without losing permission tests on the original object.

## 7. Nested Objects, Collections, and Batches

### 7.1. Checking More Than Parent Permissions

Suppose an endpoint accepts both a project ID and an attachment ID. Include a case where the project is within the permitted scope, while the attachment actually belongs to a different project or document.

```text
Principal has permission on project A
+ request declares project A
+ attachment actually belongs to an unauthorized document
-> must not read attachment simply because parent project check passed
```

The backend must verify the actual relationship between objects rather than independently checking that each ID exists or trusting relationships declared by the client.

### 7.2. Collections and Search

List tests must inspect the returned dataset, not just the status code or first item count. Pagination might inadvertently apply permission filtering on one page but miss it on subsequent pages.

Examine totals, facets, autocomplete suggestions, search results, and metadata if policy restricts disclosing object existence. Not all aggregate figures necessarily must be hidden, but behavior must match the defined contract.

A useful test populates enough data so unauthorized objects fall at different positions in the result set, then checks across pages without relying on random ordering.

### 7.3. Batches Mixing Authorized and Unauthorized Objects

Submit a batch containing A1 and A2 under Alice's identity. Before testing, know which contract the API uses:

- Reject the entire batch and perform no business changes.
- Process items individually, executing only permitted items and returning appropriate per-item results.

Do not assume either approach applies universally to all APIs. In both cases, unauthorized items must not be read or modified outside the contract.

For batch writes, a single summary error code does not prove no partial unauthorized updates occurred. Inspect the post-processing state of each object.

## 8. Test Oracles Must Include Data and Business Side Effects

An oracle is the basis used to judge whether a result is right or wrong. In authorization testing, checking HTTP status alone is rarely enough.

A denied request might return `403`, or return `404` to avoid disclosing existence per contract. Requests missing valid credentials belong to the authentication layer. Do not write tests accepting any `4xx` code as proof that authorization checks ran properly.

Beyond status and error structure, check:

- No forbidden resource content or attributes appear in the response.
- No download links, redirects, or artifacts enabling unauthorized retrieval are returned.
- Business state was not modified without authorization.
- No unauthorized background jobs, messages, or external tasks were created.
- Audit logs accurately reflect a denied attempt if required by contract.

For instance, an endpoint that updates A2 before returning `403` to Alice is a severe bug that a simple status assertion would pass.

When reconciling state, target the fixture's relevant business data. An audit record of a denied request may be an expected effect; do not treat every database write anywhere as a violation.

Response checks must also align with the system's disclosure policy. Do not demand hiding all existence indicators if business requirements intentionally allow viewing metadata, but verify the exact boundary between visible metadata and hidden content.

## 9. Parameterized Test Example

The following pseudocode illustrates separating expectations, identities, and evidence. It does not depend on a specific framework or library:

```text
cases = [
    {actor: Alice,     object: A1, action: READ,   expected: ALLOW},
    {actor: Alice,     object: A2, action: READ,   expected: DENY},
    {actor: ReaderA,   object: A1, action: UPDATE, expected: DENY},
    {actor: AuditorA,  object: A2, action: READ,   expected: ALLOW},
    {actor: AuditorA,  object: B1, action: READ,   expected: DENY}
]

for case in cases:
    fixture = createIsolatedFixtureFor(case)
    credential = obtainValidTestCredential(case.actor)
    before = snapshotRelevantBusinessState(fixture)

    response = callRealApplicationBoundary(
        credential,
        case.action,
        fixture.objectFor(case.object)
    )

    if case.expected == ALLOW:
        assertAllowedResultMatchesContract(response, fixture)
    else:
        assertDenialMatchesContract(response)
        assertNoForbiddenDataOrArtifact(response, fixture)
        assertNoUnauthorizedBusinessEffect(before, fixture)

    assertExpectedSecurityEvidence(case, fixture)
    cleanupOnlyThisFixture(fixture)
```

`obtainValidTestCredential` must produce a test identity with the right actor, issuer, tenant, and application audience. Do not use an invalid token to stand in for object-level denial cases.

`callRealApplicationBoundary` must traverse the enforcement point the case intends to evaluate. A test calling a repository directly or mocking the authorization component to return `DENY` does not prove the HTTP handler actually enforces that decision.

Snapshots and cleanup should touch only data belonging to that fixture. Failed cases must also be cleaned up per the test environment's mechanism to prevent stale state from affecting subsequent runs.

## 10. Combining Test Layers

| Test Layer | What It Proves | What Still Needs Other Layers |
|---|---|---|
| Policy unit test | Rules for subject, action, and relationship combinations | Does not prove handlers call policy or pass accurate data |
| Backend integration test | Principal, resource queries, and enforcement coordinate properly | May not cover gateways, proxies, or deployment config |
| API or end-to-end test | Real request paths maintain boundaries | Typically slower and requires stable fixtures and credentials |
| Job and event test | Workers, subscriptions, and artifacts preserve permissions | Needs evaluation timing and state-change checks |

In unit tests, explicit policy combinations and mocked inputs can be used. In integration tests, verify that tenant or owner comes from trusted sources and resource relationships are accurate, not merely from the request body.

For backends relying on gateway-injected context, test the trust contract between both components. If deployments expose a direct backend path, verify that path does not accept self-declared identity headers as valid proof. If the backend accepts connections only from an authenticated intermediary, tests must reflect that guarantee.

Do not mock away all enforcement points and consider that full coverage. Understand each mock's limits, and ensure at least critical boundaries have evidence through corresponding real paths.

## 11. Permission Changes, Caching, and Enforcement Timing

Object permissions can change after a session or token has already been created.

An essential test scenario:

1. Reader-A has read access to A1 and reads it successfully.
2. Revoke the sharing relationship using a mechanism within the test scope.
3. Retry using the old session or token at defined timestamps.
4. Verify revocation timing matches the contract and the system's propagation bounds.
5. Confirm revoked state is not wrongly restored by a cache or stale event.

Do not simply fetch a new token and conclude old sessions lost access. Equally, do not demand instantaneous revocation if the contract defines a specific delay; what must be verified is that actual targets and limits are enforced accurately.

Decision caches must include appropriate context keys. Tests must prove a cached decision for Alice reading A1 is not reused for Bob, for A2, for tenant B, or for an edit action.

For sensitive operations with a gap between permission checks and commits, clarify the contract when permissions or ownership change mid-flight. Controlled synchronization points can be used in tests to deterministically create that event ordering rather than relying on hard-to-reproduce random races.

For exports or asynchronous jobs, also determine how permissions are evaluated at request time, processing time, and download time. If the contract requires re-checking, include tests for permissions revoked between those milestones.

## 12. Data-Returning Paths Requiring Dedicated Checks

### 12.1. Exports and Artifacts

Anyone forbidden from reading A2 should not be able to generate or download an export containing A2 through another endpoint, unless policy explicitly grants a distinct permission for that function.

Check permissions on viewing job status, downloading result files, listing exports, and artifact access lifetimes. An unguessable job ID still does not replace an access control contract for results.

### 12.2. Time-Limited Download Links

A signed download link can act as a capability allowing the bearer to use it under certain conditions. Testing must follow the exact contract: who can issue the link, which object it covers, its lifetime, and any additional constraints.

Do not assume every link must expire immediately on logout if the mechanism does not support it. However, verify actual behavior does not exceed published limits and unauthorized users cannot request links for forbidden objects.

### 12.3. Subscriptions and Content Caches

If Alice is permitted to subscribe to updates on A1, attempting to swap the reference to A2 must go through proper permission checks. When permissions change, verify how the system handles open subscriptions per contract.

Response or content caches must also preserve user and tenant scope. An A1 response returned accurately to Alice but reused for an unauthorized subject is still a violation, even if the initial policy logic was correct.

## 13. Making Tests Repeatable and Protecting Test Data

Each case needs an explicit fixture, principal, and policy version. Shared resources across parallel tests easily cause flakiness when one test changes ownership, sharing, or deletes another test's data.

Use isolated test data spaces, unique identifiers per run, and proper cleanup of created resources. Do not use production profiles, tokens, or objects to test permissions beyond authorized scope.

When testing lifetimes or propagation, use a controllable clock at the right layer and bounded waits in integration tests. Never use an arbitrary long sleep and treat eventual rejection as proof of meeting timing targets.

Reports should identify actor, tenant, action group, fixture, and outcome without logging credentials. Response payloads in failure evidence should also be bounded, even when fixtures are synthetic.

In CI, separate fast policy tests from integration tests requiring an IdP or asynchronous subsystems, while preserving traceability to the same business requirements. Never omit cross-tenant cases merely because setting up their fixtures takes more effort than a simple ownership case.

## 14. Evaluating Coverage and Handling Failed Cases

Coverage should reflect verified boundaries rather than just test counts or line coverage percentages.

A traceability table might track:

| Boundary | Required Evidence |
|---|---|
| Owner vs. unrelated user | Same operation, different object, positive and negative controls |
| Read-only sharing relationship | Can read, but cannot edit, delete, or expand to other objects |
| Scoped special permission | Allowed within right tenant or project, denied out of scope |
| Tenant separation | Valid credentials cannot cross into another tenant's resources |
| Parent-child relationship | Cannot access child resources outside actual permitted relation |
| Collections and batches | No data leakage or unauthorized side effects on forbidden items |
| Permission lifecycle | Revocations and relationship changes take effect within defined bounds |
| Secondary channels | Exports, download links, subscriptions, and caches preserve the contract |
| Business side effects | Denials never accompany unauthorized backend state changes |

When a case fails, first verify the fixture, actor, and actual root cause. An authentication error, missing object, or unsynchronized environment can cause unexpected outcomes without indicating an object-level bug.

If permission checks are genuinely missing or wrong, locate the enforcement point and other call paths sharing the same risk. For example, adding a check to one handler is insufficient if batches, exports, or workers still access the same object without applying policy.

A passing test suite proves only the cases, versions, and contexts that were executed. When adding new actions, sharing relationships, tenants, or data-return paths, update the expectation matrix and corresponding verification cases.

An object-level authorization test is valuable when it proves both permitted rights and denied boundaries against real fixture resources. Combining valid principals, independent business expectations, data inspection, and downstream effect checks catches flaws that a simple "logged in" check or single status-code assertion misses.
