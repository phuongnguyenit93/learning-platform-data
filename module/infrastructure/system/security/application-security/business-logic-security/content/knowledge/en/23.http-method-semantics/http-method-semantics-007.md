# Method behavior testing — Testing behavior by HTTP method

## 1. Goal: prove the business effect of each method

In the **HTTP Method Semantics** chapter, method-behavior testing means sending the same path with different methods, identities, and conditions, then verifying both the response and the effects that occurred. An endpoint named `approve` does not prove it accepts only valid approval commands. A `403` response also does not prove data was not written before the error was returned.

Within Business Logic Security, the goal is protecting business rules against switching methods to skip approval steps, alter prices, bypass object-level permissions, or replay commands. Four questions must be answered:

- Which methods actually reach each operation, including methods handled by frameworks or proxies?
- Does each path check the right person, tenant, object, state, and version?
- Do read requests, rejected requests, and retries cause extra business effects?
- Can two concurrent requests break invariants even though each request looks valid individually?

After this lesson, learners will be able to build a method–behavior matrix, write Java integration tests, and determine what needs testing through a real server, proxy, or browser.

## 2. Translating HTTP semantics into test oracles

**Safe** refers to read requests that do not intentionally alter business logic; auxiliary logging may still occur. **Idempotent** refers to the intended effect when repeated, without requiring identical responses. GET and HEAD are safe; PUT and DELETE are idempotent. POST does not inherently carry those properties. HEAD returns no body. When returning `405`, the server must include `Allow`. These form the baseline for designing oracles, per [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html).

In this lesson, an **oracle** is the correctness criterion defined prior to running a test. For instance, the oracle for `GET /orders/O-101` is "reads the authorized projection without creating an approval decision," rather than "whatever the controller currently returns."

Separate three observation layers:

| Layer | Example observations | What must be proven |
| --- | --- | --- |
| Protocol | Status, `Allow`, body, cache headers, redirect if any | Response conforms to API contract |
| Business data | Order status, finalized price, approver, reserved stock | Invariants remain true after commit |
| Downstream effects | Outbox, payment jobs, approval notifications | No unauthorized extra commands emitted or executed |

A new access log after GET does not usually break the oracle. A new `ApprovalGranted` record after GET does. Thus, asserting "the entire database did not change" is often too broad; comparing only status codes is too narrow.

For PATCH, idempotency depends on the designed edit operation. Applying a patch must be atomic: leaving no partial edits when the overall patch fails. These properties are described in [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html).

## 3. Write the method contract before writing tests

Consider a purchase order management application in Java. This is an illustrative contract chosen by the application, not a rule that every system must use these exact URLs or error codes.

| Endpoint | Contract methods | Business behavior |
| --- | --- | --- |
| `/orders/{id}` | GET, HEAD | Read authorized projection; do not submit for review, reserve stock, or finalize price |
| `/orders/{id}/draft-content` | PUT | Replace the entire editable content portion of the draft |
| `/orders/{id}/draft-content` | PATCH, if feature enabled | Partially edit the draft per permitted format and path allowlist |
| `/orders/{id}/submit` | POST | Transition DRAFT to PENDING_APPROVAL after verifying submission conditions |
| `/orders/{id}/approve` | POST | Record one valid decision from an independent approver |
| `/orders/{id}` | DELETE | Delete draft per policy, releasing related reservations if any |
| Above URLs | OPTIONS per deployment config | Describe capabilities or handle preflight; execute no business commands |

`draft-content` is a sub-resource containing only what the client is permitted to replace, such as item list, quantities, and notes. `tenantId`, owner, approval status, and finalized price do not belong to the representation the client may PUT. This boundary clearly defines "replace" without allowing mass assignment across the entire entity.

Invariants of the example:

1. Only the order owner in the same tenant may edit or delete while the order is still DRAFT.
2. Only someone holding approval permission on the specific object, distinct from the creator, may approve a pending order.
3. Effective price is determined server-side; switching methods does not turn a client-sent price into the finalized price.
4. Each valid decision produces only one state transition and one corresponding business event.
5. Releasing a stock reservation must not increase available quantity twice when DELETE is resent.
6. A rejected request must leave behind no business mutations or jobs that execute such mutations.

An already-approved order does not naturally become deletable merely because the caller uses DELETE. If the business allows cancelling an approved order, a cancel command with dedicated conditions, permissions, and compensating entries must be modeled.

### 3.1. Do not treat `Allow` as proof of authorization

`Allow` serves to describe the resource's methods; it does not prove the caller may approve the order. Test both advertised methods and actual requests across identities. The CORS `Access-Control-Allow-Methods` header must also be tested separately from `Allow`.

In this application, a valid approver calling GET on `/approve` will receive `405` with an appropriate `Allow`. An unauthenticated user may be blocked earlier by the authentication layer. Two tests serve different purposes; do not force all identities to receive the same error code.

Methods unrecognized or unimplemented by the server may yield `501`; gateway policies may also block earlier. Do not generalize that every unknown method string must return `405`. This distinction follows [RFC 9110, Method Definitions](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.1).

## 4. Build fixtures and an intentional coverage matrix

Create independent test data, for example:

- Tenant A has Lan as order creator, Minh as assigned approver, and Chi with read-only permission.
- Tenant B has Duc; Duc holds an approver role in tenant B yet may not access tenant A's orders.
- Each test receives its own order in DRAFT, PENDING_APPROVAL, or APPROVED as needed.
- Reference prices, versions, stock holds, and initial decision counts are explicitly established.

Do not use one all-powerful admin account in place of all actors. Those privileges can mask missing ownership or separation-of-duties checks.

A minimum matrix must combine **method × path × actor × tenant × state × request conditions**. High-risk combinations can be prioritized first:

| Case | Intentional variation | Expectation in example app |
| --- | --- | --- |
| M01 | Minh POSTs to approve a valid pending order | Succeeds, exactly one decision |
| M02 | Minh changes POST in M01 to GET or HEAD on fresh fixture | Does not approve; blocked per method contract |
| M03 | Chi uses POST on `/approve` | Denied for lacking approval permission |
| M04 | Lan self-approves an order she created | Denied for violating separation of duties |
| M05 | Duc uses tenant A order ID across each supported method | Cannot read, edit, or infer data outside permitted scope |
| M06 | Lan PUTs content of an already-approved order | Cannot modify locked content |
| M07 | GET with query `action=approve` | Creates no decision whether query is accepted or rejected |
| M08 | POST with override signal to DELETE | Only configured override behavior applies; full permission and state checks still run |
| M09 | Resend the same already-completed command | Creates no second business effect |
| M10 | Two concurrent commands on the same version | Only changes matching concurrency policy commit |
| M11 | PATCH with valid first part and forbidden second part | No partially written changes remain |
| M12 | OPTIONS preflight succeeds then POST by Chi | POST is still denied under actual permissions |

Each negative test group needs a **positive control**: same login method, same body format, and same configuration, but using valid method, actor, and state on a separate object so the operation succeeds. If even the valid case fails due to a broken session, negative cases have not proven the target mechanism.

## 5. Testing read paths: GET, HEAD, and OPTIONS

### 5.1. Measure effects on committed state

Capture a `BusinessView` before the request, send the request, then re-read in a fresh transaction. The snapshot should be immutable data, for instance containing:

```text
BusinessView
  order: id, tenantId, ownerId, status, approvedBy, committedPrice
  draft: editable fields, version used by business updates
  approvals: immutable list of decision IDs and actors
  reservations: reservation ID, quantity, release state
  businessOutbox: immutable list of event IDs, types and payload fingerprints
  businessJobs: commands pending for this order
```

Do not use the same managed JPA entity as both `before` and `after`: it may mutate inside the persistence context, leaving both variables pointing at new data. Do not wrap the entire integration test in an auto-rolling-back transaction and treat that as proof of no committed changes.

For asynchronous tasks, observe at least both enqueued commands and effects when consumers process them. A GET that has not changed `status` yet but pushed `ApproveOrder` onto a queue is still a bug.

### 5.2. Variations to run

For each critical read path, run on independent fixtures or in a defined sequence:

1. First read on a cold cache.
2. Second read on a warm cache.
3. HEAD on the same path by an actor with read permission.
4. HEAD by a cross-tenant actor or one unauthorized to read the object.
5. GET with command-suggestive queries such as `action=approve`, `submit=true`, `price=1`.
6. GET or HEAD to a path accepting only approval commands.
7. OPTIONS to read and write paths.

Inspect the HEAD response directly through an HTTP server: no body; sensitive metadata must not be disclosed to forbidden actors. Every header does not need to match GET identically, as some headers depend on content generation. What matters in security testing is that HEAD opens no broader access path and spawns no business commands.

In Spring MVC, GET can automatically support HEAD; OPTIONS can also be handled by the framework from mappings. Thus, lacking a Java method named `head` does not mean the URL refuses HEAD. This behavior is described in [Spring Framework — Mapping Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html#ann-requestmapping-head-options).

Suppose a read controller calls `ensureReservation()` before returning a DTO. Both the first read, HEAD, or a cache miss can reach that stock-holding code. The oracle should catch reservation creation rather than merely counting `repository.save()` calls; effects may come from another service or queue.

A successful OPTIONS only proves the capability/preflight layer accepts that request. After preflight, send the real command with an unpermitted approver and verify the business decision is still denied. CORS does not replace object-permission checks in the service.

## 6. Varying methods to find authorization bypasses

### 6.1. Keep all other factors valid

To test whether `/approve` can be invoked via PUT, use Minh's valid session, a pending order, matching version, and valid approval body. Vary only the method. Using invalid JSON or missing CSRF can cause early rejection without ever reaching the mapping bug to uncover.

With Spring Security CSRF enabled, tests using protected methods must supply valid tokens when targeting mappings or authorization. Missing/invalid CSRF cases belong in a separate group. Passing tokens in MockMvc is shown in [Spring Security — Testing with CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html).

Repeat tests across actually supported paths:

- PUT/PATCH must not widen edit permissions beyond defined object rules.
- DELETE must not skip tenant or state checks merely because the body is empty.
- HEAD must not use a broader security config than GET to disclose headers of forbidden orders.
- POST must not rely on "this is a write method" to infer the actor may execute any command.

A configuration like "let all GETs pass, check permissions only for POST" is especially dangerous if a command endpoint accidentally accepts GET. Test both combined failures: overly broad mappings and method-based authorization decisions that fail to reflect actual effects.

### 6.2. Test business-meaningful inputs across every path

Try injecting `approvedBy`, `status`, `tenantId`, or `unitPrice` into client-sent data for respective operations. Under the illustrative contract, they must not become authoritative values merely by switching from PATCH to PUT or from POST to method override.

Not every endpoint must handle extraneous fields identically. Applications may choose to reject or ignore them per contract. The general oracle is that protected fields do not change and no side effects arise from them. If the policy is to reject, tests must also check the exact error code and error content per contract.

## 7. Testing retries: PUT, DELETE, PATCH, and POST

### 7.1. PUT: measure replacement outcome, not just response

Create a draft with two item lines. PUT a complete `draft-content` representation, then resend the same request. Verify the final content matches the permitted representation and there are no two additional holds of the same stock or two "content changed" events representing the same change.

If the API uses version preconditions, the repeated request may be blocked due to a stale condition. That is not a failure of idempotency. For that case, verify no second business effect occurred; do not force both requests to succeed.

Add a dedicated test for replacement semantics: omitting a line from the new representation must yield the contract-defined result, rather than quietly keeping the old line like a merge. Puttable fields still must stay confined to draft content.

### 7.2. DELETE: do not release or reverse twice

Suppose a draft has reservation R-9 holding three items. After a valid DELETE, R-9 is released once. Send DELETE again and verify available quantity did not increase by another three items.

The application may specify subsequent calls return `204`, `404`, or `410` depending on the resource model. Tests must follow the API's specific choice while inspecting the reservation ledger. Merely receiving two `204` codes does not prove duplicate handling is sound.

Add a case of two concurrent DELETEs on the same reservation. An inventory-increment statement running independently of marking the reservation released can cause double release, even if sequential runs always pass tests. The amount to release must come from authoritative reservation data, not query or body sent by the caller.

### 7.3. PATCH: examine edit operations and atomicity

With JSON Patch, one can try this operation sequence on a draft:

```http
PATCH /orders/O-101/draft-content HTTP/1.1
Content-Type: application/json-patch+json

[
  { "op": "replace", "path": "/note", "value": "Morning delivery" },
  { "op": "replace", "path": "/approvedBy", "value": "attacker" }
]
```

In this model, `/note` is editable while `/approvedBy` is outside the permitted representation. The entire request must fail per contract; old notes, approver, status, and outbox all remain unchanged. Do not write each operation to the database and then return an error upon hitting the forbidden operation.

JSON Patch defines operations and paths within the patch document; the application still must enforce its field scope and business conditions. Reference [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html).

Add two separate cases: setting quantity to `3` repeatedly and appending an element to an array repeatedly. Expected outcomes must follow the published edit semantics. Do not label "all PATCHes are idempotent" or "no PATCH can be idempotent."

### 7.4. POST: idempotency is part of the application contract

For an approval command with `Idempotency-Key`, resend the exact key and content. The example's expectation is returning the recorded command result without adding decisions, outbox entries, or downstream jobs.

Cases to separate:

| Variant | Business oracle |
| --- | --- |
| Same key, same content, same granted scope | Do not execute decision a second time |
| Same key, different content | Rejected per key-conflict contract; do not modify old command |
| Same key string yet different tenant or actor | Do not cross-read another person's command result |
| New key for already-approved order | State machine and single-decision rule still prevent duplicate effects |
| Two requests with same key arrive concurrently | Only one command result recorded and business event emitted |

Key scope must bind to tenant, authorized actor, operation, and appropriate content fingerprint. The command-result store must not become an unauthorized read path. Also test when object permissions were revoked per the system's result-retrieval policy.

Do not infer exactly-once queue delivery from API idempotency. If a consumer can receive the same message again, test redelivering the same event and verify it does not execute the protected effect a second time.

## 8. Version preconditions and concurrency must be verified at write time

For APIs using `If-Match`, evaluate the condition against the current version before modifying; use strong ETag comparison. Unmet conditions typically lead to `412`, rather than arbitrarily switching to a custom conflict code. Details are in [RFC 9110 — If-Match](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1).

In the example, body `expectedVersion` is another application-defined option and may use `409` per contract. Do not mix the two mechanisms in tests without specifying which is under test.

Concurrency scenario for PUT or PATCH:

1. Two authorized clients both read content at version V7.
2. Client A proposes changing quantity to 4; client B proposes changing to 8.
3. Advance both requests to the contention point using a barrier or latch in the test harness.
4. Under the policy "every write increments version, accepting V7 only once," exactly one change commits.
5. The remaining request receives a precondition/conflict error per contract; reading in a fresh transaction shows one consistent result.
6. No reservations, prices, or outbox entries from the losing change are persisted.

Do not use `Thread.sleep()` and assume a race was created. Nor overwrite the client-sent version with a version freshly read from the database before comparing: that defeats stale-update verification.

For approval POSTs, a similar test must verify the decision is recorded alongside state transition and outbox within the appropriate transaction boundary. If an external service sits outside that transaction, test the outbox, deduplication, and recovery mechanisms designed for that service; database rollback does not retract an external call that already succeeded.

## 9. Method override: test wire method and effective method

A system may accept POST from a form and convert it to DELETE or PATCH. Call the **wire method** the value the client actually sent; the **effective method** is the value after override processing that the application uses to dispatch.

Danger arises when the gateway evaluates one method, the security layer evaluates another, and the router executes a third operation. Signals typically worth inspecting include `_method`, `X-HTTP-Method-Override`, `X-HTTP-Method`, and `X-Method-Override`. Surveying supported methods, access-control bypasses, and overrides falls under [OWASP WSTG — HTTP Methods](https://wstg.owasp.org/latest/06-Configuration_and_Deployment_Management/05-HTTP_Methods/).

Do not assume all signals above work. They only take effect if a proxy, framework, or application code actually implements them. For example, Spring's `HiddenHttpMethodFilter` reads a form parameter from POST with a constrained target method set; check the exact version and configuration in use. It does not prove header overrides are supported. See [Spring — HiddenHttpMethodFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/HiddenHttpMethodFilter.html).

The application's override test matrix should cover:

| Request | What must be verified |
| --- | --- |
| POST with `_method=DELETE` when enabled | Enters the proper DELETE command; still checks owner, tenant, state, and CSRF |
| POST with an unsupported override header | Header is ignored or request rejected per config; does not silently alter meaning |
| GET with override signal to a write operation | Executes no write command under the example app's policy |
| Header says PATCH while form says DELETE | Clear conflict-handling rule; layers must not pick differently |
| Override parameter appears multiple times | No discrepancy in value selection between security layer and router |
| Write method via override missing CSRF | Blocked per CSRF policy just like direct write paths |
| Read-only actor uses override to delete | Still denied under object permissions |

For systems using overrides, normalize in one defined place and ensure downstream security decisions rely on the same effective method. At the network edge, verify that policies for the wire method do not open a broader path when requests are reinterpreted internally.

Send cases through the real deployed gateway and directly to the origin in an authorized test environment. Compare correlation ID, route, wire method, effective method, and final decision. Do not log tokens, cookies, or full sensitive bodies merely for this comparison.

Methods are case-sensitive per [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.1). If testing variants like `post`, record the response at each layer explicitly; do not automatically assume it equals POST and conclude the system tested the same path.

## 10. Java integration test skeleton with Spring MVC

### 10.1. Explicit mapping restrictions

A mapping like the following is overly broad if the intent is only to accept POST:

```java
@RequestMapping("/orders/{id}/approve")
ApprovalReceipt approve(@PathVariable UUID id, @RequestBody ApprovalInput input) {
    return approvalService.approve(id, input);
}
```

Declare the specific method and still keep business checks inside the application service:

```java
@PostMapping("/orders/{id}/approve")
ApprovalReceipt approve(@PathVariable UUID id, @RequestBody ApprovalInput input) {
    return approvalService.approve(id, input);
}
```

Spring documents `@RequestMapping` without method restrictions as matching all methods, whereas annotations like `@PostMapping` restrict explicitly. Mapping behavior must be verified alongside actual class configuration and filters, per [Spring Framework — Mapping Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html).

Changing annotations is insufficient to prove a fix is complete. The service must identify the actor from a trusted context and check tenant, object permissions, separation of duties, state, and version directly in the command execution flow.

### 10.2. Wrong-method cases and positive control

The skeleton below uses JUnit Jupiter, MockMvc, Spring Security Test, and AssertJ. `CommittedFixtures`, `BusinessProbe`, `TestSessions`, `ApprovalFixture`, and `BusinessView` are test components to implement for the application's data model. This is a structural example, not a class copyable into every project to run immediately.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ApprovalMethodIT {
    @Autowired MockMvc mvc;
    @Autowired CommittedFixtures fixtures;
    @Autowired BusinessProbe probe;
    @Autowired TestSessions sessions;

    @ParameterizedTest
    @ValueSource(strings = {"GET", "HEAD", "PUT", "PATCH", "DELETE"})
    void anotherMethodCannotApprove(String method) throws Exception {
        ApprovalFixture f = fixtures.pendingOrderForIndependentReviewer();
        BusinessView before = probe.readInNewTransaction(f.orderId());

        MvcResult result = mvc.perform(request(
                    HttpMethod.valueOf(method),
                    "/orders/{id}/approve", f.orderId())
                .session(sessions.forActor(f.reviewerId()))
                .with(csrf().asHeader())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"expectedVersion\":" + f.version() + "}"))
            .andExpect(status().isMethodNotAllowed())
            .andExpect(header().exists(HttpHeaders.ALLOW))
            .andReturn();

        String allowHeader = result.getResponse().getHeader(HttpHeaders.ALLOW);
        Set<String> allow = Arrays.stream(allowHeader.split(","))
            .map(String::trim)
            .collect(Collectors.toSet());
        assertThat(allow).contains("POST");
        assertThat(allow).doesNotContain(method);

        BusinessView after = probe.readInNewTransaction(f.orderId());
        assertThat(after).isEqualTo(before);
    }

    @Test
    void validPostApprovesExactlyOneDecision() throws Exception {
        ApprovalFixture f = fixtures.pendingOrderForIndependentReviewer();
        BusinessView before = probe.readInNewTransaction(f.orderId());

        mvc.perform(post("/orders/{id}/approve", f.orderId())
                .session(sessions.forActor(f.reviewerId()))
                .with(csrf().asHeader())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"expectedVersion\":" + f.version() + "}"))
            .andExpect(status().isOk());

        BusinessView after = probe.readInNewTransaction(f.orderId());
        assertThat(after.status()).isEqualTo("APPROVED");
        assertThat(after.approvedBy()).isEqualTo(f.reviewerId());
        assertThat(after.approvalCount()).isEqualTo(before.approvalCount() + 1);
        assertThat(after.approvalEventCount())
            .isEqualTo(before.approvalEventCount() + 1);
    }
}
```

Static imports used are `MockMvcRequestBuilders.request/post`, `MockMvcResultMatchers.status/header`, `SecurityMockMvcRequestPostProcessors.csrf`, and AssertJ's `Assertions.assertThat`. Remaining types belong to Java, JUnit Jupiter, and Spring Test respectively.

Conditions for the test skeleton to be meaningful:

- Test profile uses the application's filter chain and mappings; do not disable security just to get `405` easily.
- Fixtures are committed before the request. The login session belongs to a specific actor with exact object approval permission who is not the order creator.
- `BusinessProbe` reads the database in a new transaction and returns an immutable snapshot; do not query through the very endpoint under test.
- The snapshot covers decisions, status, price, reservations, outbox, and related business jobs; it excludes permissible access logs.
- Real business services and real persistence participate in the test. Mocking `approvalService` means no database writes merely reflect that the mock has no effect.
- Each parameterized test invocation has its own data. The positive control uses a different order so negative cases do not fail simply because the order is already approved.

The illustrative code assumes the application lets a valid actor reach the mapping layer and uses `200` when an approval POST succeeds. For APIs choosing another contract, adjust expectations to the approved contract while preserving business oracles. Do not alter assertions to match current responses just to turn tests green.

`Allow` is parsed into a set because listing order is not the target. Add a separate test cross-checking the full published method set for each URL per application config, including OPTIONS if supported. Do not substitute the example's minimal assertions for complete contract testing.

### 10.3. Boundaries of MockMvc

MockMvc is suited to exercising mappings and the filter chain in a test environment, yet it does not automatically test reverse-proxy config, the running servlet container's parser, TLS, edge caches, or browser CORS behavior.

Therefore, supplement with tests through a real server for wire-dependent behaviors: bodyless HEAD, method overrides, duplicate parameter names, case differences, proxy-modified headers, and cache behavior. For CORS cases, use a browser when proving preflight and actual request dispatch under browser policies.

When testing duplicate fields, construct requests preserving order and occurrence count. A `Map<String, String>` dropping duplicate values before sending will fail to test the intended scenario.

## 11. Caches, automated requests, and asynchronous processing

A read URL can be called by link-preview pages, monitoring tools, or prefetching processes. If that URL performs approval or stock reservation, effects depend on who accidentally read the link. Create a concrete test sequence: GET, HEAD, GET again; after each step, confirm no new business commands exist.

For data requiring authorization, test caches across actors in sequence: Minh reads the order, then Chi or Duc requests the same URL. Results must match each person's permissions and projection. A cache key containing only the order ID can return data while bypassing tenant or field-level view permissions.

Response storage and reuse policies also depend on method, status, and cache headers; do not use the claim "every POST is uncacheable" to skip testing deployment behavior. Caching rules are presented in [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html).

If conditional GET exists, add a case where an actor who lost permissions presents an ETag received earlier. In the example app, the request must go through current authorization decisions; a stale ETag is not proof of object ownership. Test both the path to origin and paths where a cache may respond without reaching origin.

With queues/outboxes, a test can fail late. For instance, an unauthorized POST returns `403`, yet an interceptor already enqueued `ReserveStock`. Use a controllable consumer in tests to drain all relevant messages, then confirm no unintended stock holds exist. Set clear wait bounds per test mechanisms; a single read right after the response does not prove no asynchronous effects exist.

If replacing payment or inventory services with fakes, fakes must record commands and support duplicate detection. `verifyNoInteractions()` on a controller-level mock does not cover another worker processing the outbox.

## 12. Reading results and avoiding false conclusions

| Observation | Insufficient conclusion | Additional evidence needed |
| --- | --- | --- |
| PUT to `/approve` returns `403` | "POST mapping is correct" | Resend with valid auth and CSRF; identify rejecting layer |
| GET returns `200` and right JSON | "GET is safe" | Business snapshot and outbox unchanged |
| HEAD returns no body | "HEAD leaks no data" | Headers, error codes, and object permissions still obey policy |
| OPTIONS includes POST in list | "Caller may approve" | Real POST command with specific actor and object |
| Two DELETEs both accepted | "DELETE is idempotent" | Reservation released only once |
| PATCH returns error | "Nothing was written" | Notes and related effects all remain unchanged after commit |
| Test using mock service passes | "Database is protected" | Integration flow with real services and persistence |
| Gateway blocks GET yet origin untested | "Cannot switch methods" | Real path configuration and method normalization across layers |
| Concurrent send shows only one error response | "Race is handled" | Post-commit snapshot, decision count, outbox, and external effects |

A bug report should state clearly:

```text
Test: M02-HEAD-APPROVE
Contract: /approve only executes decision via valid POST
Actor: reviewer in tenant A, distinct from creator
Fixture: fresh order in PENDING_APPROVAL, matching version
Request: wire method = HEAD, override = none
Observed response: 405, Allow contains POST
Observed committed effect: 1 extra ApprovalGranted in outbox
Conclusion: FAIL — response rejected yet business effect created
Layer exercised: server integration; bypassed gateway
```

Here, the bug lies in the committed effect despite an apparently correct status code. The report helps the fixer trace the code emitting the event before request-acceptance checks finish.

When integrating into CI, keep one contract suite for high-risk endpoints and one suite running through deployment infrastructure. Adding routes or changing filters must entail intentional updates to accepted methods, required permissions, and data oracles. Annotation lists or OpenAPI docs are reference inputs, not substitutes for sending real requests.

## 13. Practical exercise

An application has four issues:

```text
A. GET /orders/{id}?submit=true calls submitService.
B. /orders/{id}/approve uses @RequestMapping without method restrictions.
C. DELETE /orders/{id} increments availableStock before marking reservation released.
D. PATCH updates each field before checking whether forbidden fields exist.
```

Design four test groups with separate fixtures:

1. For A, test GET, HEAD, and re-reading after a cache miss. Define how to prove no submission decision or background job was created.
2. For B, create a POST positive control, then vary each method. Separate mapping tests from missing-permission, self-approval, and cross-tenant tests.
3. For C, test sequentially then concurrently on the same reservation. The oracle must measure released amounts and inventory after commit.
4. For D, place a valid field before a forbidden field. Confirm the entire patch leaves behind no changes or events.

For each group, specify pre-state data, request, expected response, post-state, and how to observe asynchronous effects. Do not use an unauthenticated request to prove all internal rules are secure.

A method test suite is valuable when it proves the link between HTTP paths and business invariants: read operations preserve read semantics, write commands execute only when conditions are met, and retries or contention grant no extra permissions or out-of-contract effects.
