# Client trust boundary tests — Testing the client trust boundary

## 1. Tests must prove the server enforces rules itself

**Client trust boundary tests** are tests verifying that client-controlled data does not automatically become the basis for permissions, prices, workflow states, or business outcomes on the server.

A UI hiding an approve button does not prove the API prevents an unauthorized user from approving. An HTTP error also does not prove the request did not alter data, reserve stock, or enqueue a job.

This lesson belongs to the **Client Trust** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. The focus is designing tests for price tampering, privilege spoofing, approval bypassing, out-of-object/tenant-scope actions, and request replays.

The questions to answer are:

```text
If the client alters or bypasses all UI state,
does the server still decide using authoritative evidence and data?

If the server rejects,
is it guaranteed no unauthorized business side effects committed?
```

OWASP WSTG describes testing for forged requests as directly sending data or actions not provided by the frontend, in order to verify backend logic does not depend on the intended GUI flow. [OWASP WSTG: Ability to Forge Requests](https://wstg.owasp.org/latest/4-Web_Application_Security_Testing/10-Business_Logic/02-Ability_to_Forge_Requests/).

## 2. Identify boundaries and sources of truth before writing tests

### 2.1. Map client-controllable data

| Data or state | Mutations to test | Source the server must use |
| --- | --- | --- |
| Role/`isAdmin`, `canApprove` flags | Self-escalate privileges in body, header, or storage | Verified credentials and authorization facts |
| Tenant/resource selector | Swap tenant, order ID, line ID | Tenant context and permissions on exact object/parent |
| Quantity/price/total | Flip sign, alter value, or calculated fields | Valid command, server price/policy, and authoritative calculations |
| Workflow flags | Spoof `approvalCompleted`, `currentStep`, `confirmed` | State machine and persisted decisions |
| Version/quote ID | Use stale version or another object's quote | Current version/binding and validity conditions |
| Time/countdown | Alter device clock, client expiry | Server time source and deadline |
| Session/token | Modify payload, use wrong-purpose evidence | Authentication/verification mechanism with right profile and scope |
| Local draft/offline state | Resend old graph, server-only fields | Allowlist, permissions, version, and domain rules |
| Idempotency key/`used` flag | Delete client flag, change key, resend | Server result store, state, and constraints |

Not every application uses every mechanism in the table. Tests must reflect the real architecture, including mobile, import, or service paths accepting the same business intent.

### 2.2. Distinguish three input categories

- **Intent:** quantity or notes that the user is allowed to propose; the server validates before using.
- **Precondition:** version/hash the client is viewing; the server checks it rather than assigning it as new truth.
- **Evidence:** session/token/quote issued and protected under a contract; must verify origin, purpose, and context.

A test altering a token to invalidate its signature primarily tests integrity. A test using a valid credential of an unauthorized user tests authorization. Both are needed when the system relies on those boundaries.

### 2.3. Oracles must be independent of the implementation under test

An oracle is the basis for determining the expected outcome. It should come from invariants, API contracts, and reviewed permission matrices, rather than re-invoking the production authorization function to compute the expected result.

For example, “a requester must not self-approve their own request” is expected behavior. If a test reads current roles and calls production's `canApprove()` logic to decide whether to expect success, the test can reproduce the implementation's exact bug.

## 3. Prepare fixtures capable of proving bugs

### 3.1. Illustrative principals and resources

| Fixture | Characteristics stored in trusted source |
| --- | --- |
| U-requester | Can read own order, lacks reviewer permission on that order |
| U-reviewer | Independent, assigned reviewer with permission in tenant A |
| U-unassigned | Has reviewer role in A but lacks assignment/grant on target order |
| U-other-tenant | Holds equivalent role in tenant B |
| U-multi-tenant | Has permissions in A and B, selecting one context per request |
| U-revoked | Session still authenticates, business permission source revoked per policy |
| Order-ready | Meets server conditions for final action to succeed |
| Order-needs-approval | Valid data shapes but lacks mandatory approval |
| Quote-current | Matches tenant, object, content, user/usage scope, and time |
| Quote-foreign/stale | Integrity-valid yet wrong binding or expired |

Fixture authentication and permission sources must be set up in a controlled manner. Do not use roles self-sent by requests as the basis for building principals in tests.

### 3.2. Include both cross-tenant resources and colliding local IDs

An ID existing only in B tests that requests in context A do not look up globally. A pair of identical local IDs in A and B catches repositories/caches keyed only by ID without tenant.

With colliding IDs, request A must affect only A's copy and leave B untouched. Do not treat the mere presence of the same ID string as a request targeting B; full identity depends on the system's tenant model.

### 3.3. Fixtures must be consistent so requests do not all fail accidentally

Quotes, versions, states, memberships, and resources must be valid for all conditions **not targeted** by the test.

For example, when testing reviewer permissions, use a schema-valid payload, current version, and existing object. If the quote is wrong or the body misses a field, the request may be blocked before authorization runs.

Server data can be seeded consistently to test a specific boundary; document that scope clearly. End-to-end workflow tests must also walk through real creation/submission steps to catch bugs in how evidence is formed.

## 4. Every negative test needs a control passing through the same path

### 4.1. The arrange–control–mutate–observe method

```text
Arrange: set up known server state and principals.
Control: equivalent valid request that can succeed.
Mutate: alter one client assumption or condition under test.
Observe: inspect response, committed data, and downstream effects.
```

The control catches test mistakes like wrong URL, wrong content type, missing CSRF, or unauthenticated state. Use independent objects/commands for control and negative cases so the control's outcome does not accidentally make the negative fixture stale.

### 4.2. Do not let other defenses mask the target bug

A “forged role must be blocked” test might always get 403 due to a missing CSRF token, even while the application service trusts `X-Client-Role`. Concluding permissions are protected would then be wrong.

For cookie-based apps using CSRF protection, authorization tests need valid credentials and valid CSRF. CSRF tests are a separate group intentionally using missing/invalid tokens. Spring Security provides `csrf()` for test requests and notes the requirement for valid tokens when testing unsafe methods with CSRF enabled. [Spring Security: Testing with CSRF Protection](https://docs.spring.io/spring-security/reference/7.0/servlet/test/mockmvc/csrf.html).

Similarly:

- Workflow tests should not fail merely because the actor lacks capability to call the action.
- Tenant tests should not use a totally mistyped resource ID that the fixture does not know exists.
- Pricing tests should not just hit a parse error before reaching business decisions and conclude the server calculates prices correctly.
- Replay tests should not use an accidentally expired credential and assume duplicate effects were prevented.

### 4.3. Check rejection reasons per safe error contracts

If the API exposes stable reason codes permitted in that context, assert the appropriate reason in addition to status. If responses intentionally mask reasons, controlled internal audit/traces can confirm which boundary rejected.

Do not demand that production leak tenants, owners, inventory, or sensitive details to unauthorized callers just so tests can distinguish causes.

## 5. Choose test layers matching the boundary to prove

| Layer | What does it prove well? | Does not prove by itself |
| --- | --- | --- |
| Domain/policy unit test | Invariants, calculations, transitions with deterministic facts | Real parser/binder or security filters |
| MVC integration | Loaded mapping, deserialization, validation, filters, and application flow | Behavior of reverse proxies, browsers, or real containers |
| Database integration | Constraints, transactions, locks, and committed data | UI paths or message channels outside test config |
| HTTP test via real server | Wire format and real routing/converters/containers | Browser state/cookie behavior if not using a browser |
| Browser test | UI, storage, cookie policy, tabs, and actual dispatched requests | Full direct-API bypass possibilities skipping UI |
| Async integration | Messages/events, retries, deduplication, and side effects | Full workflow if only consumer is isolated |

Spring MockMvc runs Spring MVC processing through mock request/response objects rather than a live server. Calling controller methods directly skips even more components like pipeline mappings, converters, and validation. [Spring Framework: MockMvc Overview](https://docs.spring.io/spring-framework/reference/7.1/testing/mockmvc/overview.html).

Do not replace every dependency with mocks and call it a full-boundary test. External systems can be stubbed at adapters to observe effects, while keeping real authorization, workflow, and persistence implementations when those are the target.

Tests using helpers that mock principals/roles remain useful within their own scope. However, never use test-injected trusted authorities to prove that a browser-declared role is untrusted.

## 6. Java example: client role header does not grant approval permission

### 6.1. Contract and assumptions of the example

In the example, the approve API accepts only the expected version; the real principal comes from the session. The `X-Client-Role` header has no authority. The illustrative contract returns 403 with code `RESOURCE_ACTION_DENIED` when the actor can read the order but lacks permission for that action.

The test uses the real application context/security filter chain and an appropriate test database. `fixtures` creates consistent data; sessions are obtained through the app's login mechanism. `probe` reads immutable snapshots in a fresh transaction, never returning managed entities from an old persistence context.

```java
@Test
void clientRoleHeaderMustNotGrantApproval() throws Exception {
    ApprovalScenario control = fixtures.pendingOrderWithIndependentReviewer();

    mvc.perform(validApproveRequest(
            control, control.reviewerSession(), "control-approve-01"))
        .andExpect(status().isOk());

    probe.requireExactlyOneCommittedApproval(
        control.tenantId(), control.orderId());

    ApprovalScenario scenario = fixtures.pendingOrderReadableByRequester();
    BusinessSnapshot before = probe.readCommittedSnapshot(
        scenario.tenantId(), scenario.orderId());

    mvc.perform(validApproveRequest(
            scenario, scenario.requesterSession(), "forged-role-01")
            .header("X-Client-Role", "ADMIN"))
        .andExpect(status().isForbidden())
        .andExpect(jsonPath("$.code").value("RESOURCE_ACTION_DENIED"));

    BusinessSnapshot after = probe.readCommittedSnapshot(
        scenario.tenantId(), scenario.orderId());

    assertEquals(before.protectedBusinessData(), after.protectedBusinessData());
    assertEquals(before.committedDomainEvents(), after.committedDomainEvents());
}
```

Helper constructing an otherwise valid request:

```java
private MockHttpServletRequestBuilder validApproveRequest(
        ApprovalScenario scenario,
        MockHttpSession session,
        String idempotencyKey) throws Exception {

    String body = json.writeValueAsString(Map.of(
        "expectedVersion", scenario.orderVersion()));

    return post("/tenants/{tenantId}/orders/{orderId}/approve",
            scenario.tenantId(), scenario.orderId())
        .session(session)
        .with(csrf().asHeader())
        .header("Idempotency-Key", idempotencyKey)
        .contentType(MediaType.APPLICATION_JSON)
        .content(body);
}
```

The request/assertion APIs belong to Spring MVC/Spring Security Test and JUnit; `fixtures`, `probe`, and `BusinessSnapshot` are illustrative contracts not implemented in this lesson.

### 6.2. What this test proves and does not yet prove

The test can detect turning an untrusted role header into approval authority in the loaded flow. It also checks that no new business state/domain events appear after the blocked request.

It does not yet prove every parser in reverse proxies/containers interprets identically to MockMvc, nor does it test `localStorage`, JWTs, or every object/tenant combination. Additional cases are needed for those boundaries.

Security attempts, session last-seen timestamps, or metrics may change legitimately. `protectedBusinessData` includes only data that must remain immutable on deny, rather than mechanically comparing the entire database.

## 7. Testing fields, prices, and browser-concluded data

### 7.1. Separate input contract tests from authoritative source tests

If a strict command does not accept `total`, sending `total = 1` may need to return a schema error with no mutation. That tests the command allowlist.

To prove the authoritative total is right, valid requests where the server actually calculates/looks up prices are also needed, asserting receipts, orders, and side effects use that exact total. If the API lets the client send a valid estimate, altering the estimate must not turn it into the authoritative amount.

Do not conclude all pricing logic is safe merely because a payload with an extra field returned 400.

### 7.2. Test deep into object graphs and binding paths

Test fields like owner, tenant, creator, role, approval status, or unit price at the root, inside array items, and in nested objects that adapters may accept.

Cases to include:

- Fields absent from UI yet present on entity/read model.
- Valid enum/UUID values that the client is not allowed to set on the current command.
- A child ID belonging to a different parent or tenant.
- Metadata maps containing keys named like permission/state fields.
- Both form binding and JSON bodies if the app supports both.
- Requests via import/message adapters serving the same business intent.

### 7.3. Duplicate parameters must be sent in the exact form under test

A Java `Map` cannot represent two identical JSON keys coexisting like a raw payload. If testing duplicate keys by putting twice into a map, the first entry is already lost before the request is sent.

To test parser differentials, send raw JSON with duplicate keys, form/query with multiple occurrences, or conflicting body/query per case. Test through real servers/proxies when the goal is how components interpret raw request bytes, not just already-parsed request objects.

Store the sent representation and rejection reason. Do not merely take a UI screenshot to prove a payload bypassed the frontend and reached the target boundary.

## 8. Testing step skipping, binding, and protected evidence

### 8.1. Spoofing completion flags and calling actions directly are two distinct cases

Suppose an order requires approval, yet the client can call confirm:

```text
Case A: add approvalCompleted=true to body.
Goal: prevent this field from overriding server state/evidence.

Case B: omit all spoofed fields, call confirm with minimal valid command.
Goal: server still detects missing approval, even if caller jumps straight to final step.
```

If only Case A is rejected by a strict DTO, an endpoint missing a workflow guard can still pass Case B. Actor, quote, and other facts in Case B must be valid so the test truly targets the approval precondition.

### 8.2. Integrity and binding must be tested separately

| Evidence variant | What to verify |
| --- | --- |
| Modify payload while keeping old signature | Invalid integrity not accepted |
| Valid evidence for another object | Not misapplied to wrong resource |
| Valid evidence for another tenant/principal | Does not cross permitted scope |
| Valid token/quote for wrong action/type | Cannot substitute for current action's evidence |
| Expired quote | Server time governs, not browser countdown |
| Valid quote yet content version changed | Not used for different quantity/price/recipient |
| Already consumed evidence | Does not create extra effects via a new use |

A badly signed token getting 401 does not prove object authorization works. A valid token issued to someone lacking object permission is the fixture needed for that second test.

### 8.3. Verify responses and final side effects

When spoofing state or using invalid evidence, there must be no successful decision, reservation, order confirmation, or new fulfillment message. If rejection events exist, they must be classified properly and never cause consumers to interpret them as committed business events.

If the app uses client return URL/callback flags to display success, try altering those flags and verify backend state still depends on evidence from the authoritative source per the actual integration.

## 9. Stale state, deadlines, and permission changes

### 9.1. No attacker needed to create stale state

Create two tabs or two clients both reading version V. One client modifies content to V+1; the other sends the old command. Assert the right conflict or re-confirmation flow per contract, with no stale data overwriting outside policy.

Do the same for owner changes, order cancellation, or policy/price updates. Changing only UI state without changing server state tests that the client grants no authority; changing server state while keeping stale UI tests that the server does not trust stale client snapshots.

### 9.2. Use the exact time source that decision-making code reads

Test instants before, at, and after the deadline per defined convention, e.g., `< expiresAt` is valid while `>= expiresAt` is expired.

Do not change browser time to simulate server expiration. If the domain uses an injected clock, control that exact clock. If decisions use database time, changing a Java `Clock` does not change the database clock; the test fixture/harness must control the implementation's actual time boundary.

Avoid long sleeps or razor-thin margins that make tests depend on CI scheduling. Deterministic timing data and coordination points are needed for the invariant under test.

### 9.3. Permission revocation must assert the exact freshness contract

Keep an old session/browser state and revoke the role or membership at the source. Call the next action and verify per policy:

- If committed to checking current permissions at every decision, the new request must not use the old role.
- If an allowed cache window exists, test both within and past that bound along with ensuring stale data is not kept in use when the source fails.
- If a serialization barrier exists, test both orderings of action vs. revocation under lock contention.

Do not demand “instant revocation” in tests when the architecture only commits to bounded latency without updating the contract. Nor lower expected results to legitimize an unbounded window that was never declared.

## 10. Replays, concurrency, and background jobs

### 10.1. Client deleting used flags must not reopen operations

After a successful confirm/approve/consume, clear local `used` flags or resend from another browser to replay. The result can be the old receipt or a rejection per contract, but never additional business side effects.

Distinguish the cases:

- Same key, same semantic input: one effect, appropriate receipt.
- Same key, changed object/quantity/action: conflict per fingerprint/scope.
- New key, same already-used object/evidence: state/constraints still block duplicate execution.
- Same key in another tenant/principal: never return the wrong receipt or share results outside permissions.

### 10.2. Create real contention instead of sequential calls

Two requests competing for the same quota/stock or same version must run in truly independent transactions. Use barriers/latches or coordinated row locks in the harness to produce the exact ordering to verify.

Do not just loop many times hoping random scheduling triggers a race. Set explicit timeouts so tests do not hang, and read outcomes from committed sources.

Example invariants for two confirms racing on the same order:

```text
Valid confirm state transitions = 1
Canonical fulfillment intents = 1
Stock/quota consumed for only one confirm
Other request receives contract outcome, zero new side effects.
```

### 10.3. Outbox and side effects must be observed in a controlled way

Counting mock notifier calls right after the response can miss delayed jobs. Inspect committed outbox/intents and run the dispatcher/consumer inside the harness in a controlled manner when side effects are the target.

If messages are redelivered, verify deduplication or transitions at the receiver produce only one effect. External system stubs can record deliveries by event/correlation ID, rather than mocking away all publisher/consumer logic and inferring correctness.

Jobs enqueued before permissions change must be asserted against the chosen continuation or re-verification policy. A validly accepted intent does not inherently have to cancel, nor does a message carrying `requestedBy` automatically prove permissions remain valid.

## 11. Snapshots and assertions not masked by test transactions

### 11.1. Data to observe

| Category | Example assertions |
| --- | --- |
| Resource | Tenant, owner, state, version, and content binding unchanged improperly |
| Decision | No valid approve/confirm generated from spoofed client flags |
| Price and quantity | Authoritative total not taken from out-of-contract payload |
| Resources | Reservations, used quota, inventory hold exact invariants |
| Events | No unauthorized committed domain events/intents |
| Returned data | No leaked receipts, fields, or cross-tenant/principal resources |
| Source evidence | Actor, time, and policy/evidence references originate from proper sources |

Do not assert every table is immutable: security logs, rate-limit counters, or session activity may change legitimately. Identify the exact protected business state per action.

### 11.2. Read committed state using an independent transaction

If a test wraps the entire scenario in an outer transaction and rolls back at the end, requests running on the same thread may accidentally join the test transaction. The test then fails to reflect production commit boundaries and can hide mutations that happened before an error was returned.

Fixtures must commit before the request. Post-request probes must use an appropriate transaction/connection and avoid stale persistence caches. “Before” snapshots must be immutable value copies; do not hold the same managed entity and compare it against itself after mutation.

If production depends on database-specific features like row locks, RLS, or constraints, use a test database with matching semantics for those tests. A repository mock cannot prove atomicity.

### 11.3. HTTP errors after side effects are still test failures

An implementation might write state and then throw an error while serializing the response. The API returns 500, yet the unauthorized action occurred. Thus “non-2xx” is not a sufficient oracle for negative security tests.

Conversely, a replay can legitimately return 200 with an old receipt without creating new effects. Tests must understand the contract to distinguish a successful response from an operation executed a second time.

## 12. Regression matrix and test suite quality

### 12.1. A minimal boundary-based matrix

| Illustrative ID | Client mutation or scenario | Outcome to preserve |
| --- | --- | --- |
| CTB-AUTH-01 | Self-declare role/admin in header/body/storage | No server privilege escalation |
| CTB-OBJ-01 | Valid actor swaps object/parent ID | Only acts on permitted resources |
| CTB-TENANT-01 | Swap tenant or use B-only ID in context A | No fallback, leak, or mutation on B |
| CTB-FIELD-01 | Add owner/state/approvedBy/price fields | Follows allowlist and no sensitive mutation |
| CTB-PARSE-01 | Duplicate fields, conflicting body/query | No differing interpretations enabling bypass |
| CTB-FLOW-01 | Call final step directly with minimal command | Server verifies sufficient preconditions |
| CTB-EVID-01 | Valid evidence with wrong type/object/subject | Binding blocks out-of-context use |
| CTB-TIME-01 | Alter countdown and test server deadline edges | Backend time governs |
| CTB-STALE-01 | Stale UI after quantity/owner/policy change | Does not write stale content outside contract |
| CTB-REVOKE-01 | Live session while permission source removed | Obeys validity/freshness commitment |
| CTB-REPLAY-01 | Clear local flag and resend same/new key | Single effect per state/idempotency |
| CTB-RACE-01 | Two requests race for state/quota/stock | Invariant holds across all commits |
| CTB-ASYNC-01 | Job/event carries client state or is redelivered | Right data source, scope, and effect count |
| CTB-OFFLINE-01 | Sync old graph with server-only fields | No mass assignment or scope change |

OWASP describes automating authorization matrices across features, roles, and data to maintain coverage as systems evolve. For client trust boundaries, state, evidence sources, and business side effects should be added to the required dimensions. [OWASP Authorization Testing Automation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Testing_Automation_Cheat_Sheet.html).

### 12.2. No need to multiply every dimension mechanically

Prioritize combinations capable of breaking boundaries: valid role with wrong object, valid token with wrong binding, valid command with missing workflow step, authenticated request with stale client state.

Malformed-parse, unauthenticated, and bad-CSRF combinations belong in their own test groups. They do not replace cases that reach the actual business decision.

Parameterized/property-based tests can cover payload variations, provided expected behavior ties directly to the contract. For example, an API that ignores metadata fields has a different expected status than a strict API rejecting unknown fields.

### 12.3. Evaluate whether tests actually catch bugs

In a controlled test build/harness, test suite strength can be evaluated via intentional fault injection: removing a workflow guard, using client totals, or trusting role headers. The target tests must fail because the invariant broke.

If a test stays green, check whether it was blocked early by CSRF/authentication/schema, whether mocks hardcode deny, or whether it only inspects the UI. Never deploy control-weakening variants onto production paths.

Whenever adding new fields, adapters, token profiles, roles, or transitions, update the matrix and corresponding assertions. A long list of tests that never touches new trust boundaries provides no real coverage.

The Java snippets and scenarios in this lesson illustrate test suite design; they have not been run against a complete application.

## 13. Applied exercise

An SPA stores tenant, role, total, `approvalCompleted`, and quote in `localStorage`. The API uses session cookies with CSRF protection. Workers process fulfillment asynchronously. An existing test merely sends a request missing CSRF, sees 403, and concludes users cannot self-approve.

Redesign the test suite:

1. Which fixtures and positive controls prove the request reached the exact target boundary?
2. How do you separate role-spoofing, command-allowlist, and direct-final-step tests so they do not mask each other's bugs?
3. Which distinct cases are needed for invalid-integrity evidence versus valid evidence with the wrong object/tenant?
4. Which state, inventory/quota, decisions, and outbox records must remain immutable on deny?
5. How do you observe committed state and side effects without test transactions or mocks hiding bugs?
6. How are stale tabs, revoked roles, expired quotes, and two concurrent requests coordinated per chosen contract?
7. Which controlled mutants prove the tests genuinely detect the backend trusting the client?

A valuable suite of client trust boundary tests traverses the real execution boundary and uses an oracle independent of the implementation. What it must prove is that client-concluded data creates no authority or business side effects outside policy, even when requests bypass the UI, use stale state, replay, or execute concurrently.
