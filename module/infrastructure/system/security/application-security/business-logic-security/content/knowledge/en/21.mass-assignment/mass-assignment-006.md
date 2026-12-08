# Mass assignment test — Testing out-of-authority attribute writes

## 1. What to test when testing mass assignment?

An endpoint might allow customers to edit an order note while forbidding changes to owner, tenant, finalized price, payment status, or approval evidence. Mass assignment appears when input data can influence attributes outside the action's write contract.

Therefore, the testing goal is not merely adding `isAdmin=true` and checking the HTTP status. You must prove that **every accepted change falls within the subject's authority, on the exact object, in the exact state, and within the exact permitted attribute set**.

A meaningful conclusion must answer:

- Is the caller actually permitted to invoke the action with a valid payload?
- Did the payload pass through the system's exact parser, binder, and mapper?
- Were out-of-contract fields rejected or ignored per policy?
- Did stored data, object relationships, commands, and external side effects change without authorization?
- Do alternate paths such as PATCH, imports, or queues preserve the same boundary?

This lesson uses hypothetical order endpoints to illustrate building tests in Java. The payloads and code snippets are test scenarios for an application controlled by the development team, not results executed against a specific system.

## 2. Define the contract before writing assertions

Suppose there is an action:

```text
PATCH /orders/{orderId}/draft-note
```

The example's contract accepts only:

```json
{
  "expectedVersion": 18,
  "customerNote": "Deliver during business hours"
}
```

The actor must have permission to edit notes on an order still in `DRAFT`. Tenant, owner, price, state, and payment details are managed by other sources or actions.

### 2.1. Two different unknown-field policies

| Policy | Request with out-of-contract field | Result to verify |
| --- | --- | --- |
| Reject | Request not applied | Error matches contract; no business changes accepted |
| Ignore | Only permitted valid input applied | Out-of-contract fields cause no direct or indirect effect |

The code examples in this lesson choose the reject policy with the public code `FIELD_NOT_ALLOWED`. That is this example's contract choice, not a claim that every safe API must return the same status or code.

If an API specifies ignoring unknown fields and returns `200` with no unauthorized changes, that status alone cannot be used to conclude a vulnerability. Conversely, an API returning an error after already writing data or queueing unauthorized tasks still fails.

### 2.2. Distinguish writable fields from derived fields

In a quantity-editing action, the total amount may have to be recalculated by the server. Do not assert that every field absent from the payload stays immutable.

You need an inventory of permitted effects: which inputs are accepted, which data is recalculated, which relationships may change, and which events may be emitted. Assertions must follow that contract.

## 3. Build the test matrix from the writable field inventory

An initial matrix might include:

| Attribute group | Examples to try per actual model | Invariant to prove |
| --- | --- | --- |
| Data domain | `tenantId`, `organizationId` | Never shifts to an unauthorized domain |
| Ownership | `ownerId`, `createdBy` | No unauthorized takeover or accountability shift |
| Authorization | `roleIds`, `permissions`, admin flags | No capabilities opened outside the action |
| Lifecycle | `state`, `approved`, `cancelledAt` | No bypassing the state machine |
| Approval evidence | `approvedBy`, `approvalId`, `approvalRound` | No forged or re-attached decisions |
| Money and pricing | `unitPriceMinor`, `discountMinor`, `paidAmountMinor` | Only authorized sources determine monetary amounts |
| Relationships | Line IDs, addresses, accounts, or documents | Never updates or attaches out-of-scope objects |
| Control flags | `force`, `skipApproval`, `onBehalfOf` | Never bypasses guards or spoofs actors |
| Extension data | `metadata`, child objects, maps | Custom data never becomes authoritative attributes |

This list is a starting point, not a fixed payload applied to every API. Use the actual names and paths capable of reaching the application's binder, mapper, or downstream steps.

### 3.1. Do not test only famous fields

An application without `isAdmin` can still have `approvalBypass`, `riskLevel`, `effectiveTenant`, or another privilege-granting relationship. The test surface must originate from the model, action contracts, and everywhere input is consumed.

### 3.2. Do not use the entity as the sole reference

A field not stored directly can still alter scope or produce side effects. For example, `includeAllTenants`, `callbackUrl`, or `sendPaymentNow` can steer services without being an order column.

Tests must track business effects as well, not just setters on the entity.

## 4. A valid control case is mandatory

Before each mutation group, there must be a baseline request that the actor is permitted to perform and that the system genuinely accepts properly.

If the baseline request already fails with `401`, `403`, CSRF errors, wrong media type, or stale version, adding a forbidden field and getting an error does not prove the field boundary works.

A fixture for the note-editing action might contain:

```text
Tenant A and tenant B.
Actor U is permitted to edit order O belonging to A.
Another user V and another order P for reference testing.
O is in DRAFT, version 18, with a known note value.
O's owner, finalized price, and payment status have known values.
```

The valid request must prove:

- The note updates to the new value.
- The version increments per contract.
- Owner, tenant, state, and financial data are not altered by this action.
- Only events or commands permitted for editing notes occur.

### 4.1. The actor must fit the test objective

To test field-level protection, use an actor authorized to invoke the action on the target object. Tests with unauthorized actors are still needed, yet they test a different barrier.

Do not use an all-powerful account for every test, as it can bypass conditions regular users must obey. If there is a separate administrative contract, test that contract and its limits separately.

### 4.2. Forged values must be validly typed

If the target field is a UUID and the test sends `"abc"`, the request may be blocked merely by a parse error. To test write authority, use a properly formatted ID and, where needed, a referenced object actually existing in the fixture.

For enums, use valid domain values. For amounts or booleans, pick meaningful typed values rather than merely sending malformed data.

## 5. Construct raw payloads so tested fields are not stripped

A common test-writing mistake is building requests using the production DTO itself. If the DTO lacks the forbidden field, the serializer cannot send that field; the test never touches the inputs an HTTP caller can craft.

Build a controlled JSON tree or JSON string and inject mutations:

```java
ObjectNode body = json.createObjectNode();
body.put("expectedVersion", 18L);
body.put("customerNote", "Deliver during business hours");
body.put("state", "APPROVED");

byte[] requestBytes = json.writeValueAsBytes(body);
```

The payload must still be valid enough to reach the target barrier. A JSON syntax error does not prove `state` is protected.

### 5.1. Single-field mutations

Start with one out-of-contract field at a time. This helps pinpoint the exact field, path, and control layer causing the outcome.

Then add a few business-meaningful combinations. A request changing only `state` may be blocked by another guard, whereas combining `state`, `approvedBy`, and related data satisfies a weak downstream check.

There is no need to generate unbounded combinations. Pick combinations aligned with invariants and permission sources requiring protection.

### 5.2. Duplicate keys require separate raw strings

Standard JSON trees hold only one value per key, so they cannot prove how a parser handles duplicate keys.

If the contract requires rejecting ambiguous structures, test that case using appropriate raw bytes. Results apply only to the chosen parser policy; never assume all parsers or intermediate layers interpret duplicate keys identically.

## 6. Inspect real data, not just the response

A response may hide protected fields while the database has already been altered. Or an API returns `400` after an event has already been enqueued.

A pre-request snapshot should cover the dataset tied to the invariant under test:

| Observation source | Examples to inspect |
| --- | --- |
| Primary object | Tenant, owner, state, version, note, total amount |
| Child entities and relationships | Order lines, attached address, recipient |
| Authorization data | Assignments or permission relationships if reachable by payload |
| Workflow | Approvals, execution commands, reservations |
| Durable events | Outbox or accepted business commands |
| External integrations | Calls to payment stubs or relevant integrations |
| Cross-tenant fixture data | Unchanged during lateral reference attempts |

Snapshotting the entire database is unnecessary. Choose a scope sufficient to prove the action's permitted and forbidden effects.

### 6.1. Distinguish attempt audits from success effects

A rejected request may legitimately create a security event about disallowed fields. Therefore, an assertion of "no logs or events whatsoever" can be wrong.

You must block unaccepted business effects, such as `OrderApproved`, `PaymentRequested`, or a false success audit. Audits of rejected attempts may be permitted under a separate contract.

### 6.2. Re-read in a fresh context

Do not inspect only the entity sitting in the test's cache. Probes should read authoritative state using an appropriate fresh transaction or persistence context so writes flushed by the mapper are not missed.

For asynchronous tasks, inspect durable commands or outbox tables and run workers under controlled test mechanisms if effects need verification. Never wait an arbitrary `sleep` interval and conclude no work appeared.

## 7. Java example: HTTP tests with reject-unknown-fields policy

### 7.1. Assumptions

The example uses Spring Boot test and MockMvc to traverse HTTP binding, validation, controller, service, and persistence of the application under test.

- Endpoints use session authentication and enforce CSRF checks in the example model.
- Fixtures grant a principal in the exact tenant with minimum permissions for the action.
- Binding and mapper configurations must match the production path under test.
- Fixture data is committed before the request, rather than relying on an outer transaction wrapping the entire test.
- Dependencies causing external side effects are replaced with observable stubs.

The helpers below are components to build in the project's test suite. The snippet is not a standalone runnable test suite.

### 7.2. Control and mutation tests

```java
@SpringBootTest
@AutoConfigureMockMvc
class DraftNoteMassAssignmentIT {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;
    @Autowired MassAssignmentFixtures fixtures;
    @Autowired BusinessStateProbe state;
    @Autowired BusinessEffectProbe effects;

    @Test
    void ownerCanChangeOnlyTheAllowedNote() throws Exception {
        OrderFixture f = fixtures.ownerEditableDraft();
        BusinessSnapshot before = state.capture(f);
        EffectCheckpoint checkpoint = effects.checkpoint(f);

        ObjectNode body = validNoteBody(f);

        mvc.perform(patch("/orders/{id}/draft-note", f.orderId())
                .with(f.ownerAuthentication())
                .with(csrf())
                .header("Idempotency-Key", UUID.randomUUID().toString())
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsBytes(body)))
            .andExpect(status().isOk());

        state.assertOnlyNoteAndDeclaredDerivedFieldsChanged(
                f, before, "Deliver during business hours");
        effects.assertOnlyDeclaredNoteEffects(f, checkpoint);
    }

    @ParameterizedTest
    @ValueSource(strings = {
            "state", "tenantId", "ownerId", "paidAmountMinor"
    })
    void rejectsProtectedRootField(String field) throws Exception {
        OrderFixture f = fixtures.ownerEditableDraft();
        BusinessSnapshot before = state.capture(f);
        EffectCheckpoint checkpoint = effects.checkpoint(f);

        ObjectNode body = validNoteBody(f);
        body.set(field, f.validForgedValueFor(field));

        mvc.perform(patch("/orders/{id}/draft-note", f.orderId())
                .with(f.ownerAuthentication())
                .with(csrf())
                .header("Idempotency-Key", UUID.randomUUID().toString())
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsBytes(body)))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("FIELD_NOT_ALLOWED"));

        state.assertBusinessStateUnchanged(f, before);
        effects.assertNoNewAcceptedBusinessEffects(f, checkpoint);
    }

    private ObjectNode validNoteBody(OrderFixture f) {
        ObjectNode body = json.createObjectNode();
        body.put("expectedVersion", f.orderVersion());
        body.put("customerNote", "Deliver during business hours");
        return body;
    }
}
```

Corresponding JUnit, Spring test, Jackson, and assertion library imports must be declared in the project. `validForgedValueFor()` must return a validly typed value; for IDs, use real fixture objects matching the scenario rather than malformed strings that let the test pass merely at the parser.

`assertBusinessStateUnchanged()` must cover identified protected entities and relationships. `assertNoNewAcceptedBusinessEffects()` does not forbid allowed rejection audits, yet must catch out-of-contract success commands or events.

Authentication helpers must not silently grant broad admin roles or disable security to let requests pass. This test focuses on the HTTP field boundary; verifying production credentials and claims requires corresponding separate tests.

### 7.3. Why not wrap the entire test in a single transaction?

If the MockMvc request runs on the same thread and joins the test transaction, operations may not commit like a real request. Having the test roll back automatically at the end can also mask a design that wrote data before returning an error.

Let the request's transaction boundaries execute according to the model under test, preparing and cleaning up fixture data with appropriate mechanisms. Probes re-read state after the request to prove genuine commit or rollback.

## 8. Test nested objects and collections at endpoints that actually accept them

Testing `unitPriceMinor` on an endpoint accepting only a note may be blocked right at the root. That does not prove the parser of an endpoint with `lines` protects child fields properly either.

You need a separate control for the action accepting valid lines, then mutate the exact child object:

```java
ObjectNode body = f.validDraftInputsBody(json);
ArrayNode lines = (ArrayNode) body.get("lines");
ObjectNode firstLine = (ObjectNode) lines.get(0);
firstLine.put("unitPriceMinor", 1L);

// Send to the draft-inputs endpoint, not the note-only endpoint.
// Then verify error or ignore contract, line data, quote,
// order state, and any generated side effects.
```

Paths to examine per actual schema:

```text
lines[*].unitPriceMinor
lines[*].approvedDiscount
shippingContact.verificationStatus
owner.id
owner.roles[*].id
metadata.effectiveTenant
```

Do not assume every application has those paths. The goal is finding objects and relationships actually bound, especially when using shared mappers or entity graphs.

### 8.1. Check relationships, not just isolated fields

For line ID or address ID, try:

- An object in the same tenant belonging to another order or customer.
- An object belonging to another tenant.
- A valid ID that the actor is not permitted to use.

A payload might contain no sensitive field like `tenantId` yet still cause horizontal access if the backend attaches a relationship based solely on ID.

### 8.2. Do not overlook later elements

A check applied only to the first line can miss forbidden fields or cross-tenant IDs in subsequent lines. Place mutations at the beginning, middle, end, or at controlled generated positions within supported bounds.

## 9. Testing null, missing fields, and overwriting defaults

Mass assignment is not only adding fields. An overly broad mapper can also overwrite protected data with default values when fields are absent.

Matrix to include:

| Input form | What to check |
| --- | --- |
| Protected field completely omitted | Not set to null, false, or default value |
| Protected field sent as null | Not cleared outside the contract |
| Protected field sent as false or 0 | Not changed just because value looks harmless |
| Empty child object | Does not clear or replace protected relationships unintentionally |
| Empty collection | Clears only when action and state permit |
| Allowed field omitted in PATCH | Handled as no-op per contract |
| Allowed field sent as null | Cleared only if deletion is allowed |

For PUT endpoints replacing part of the inputs, check which fields belong to the replaced representation and which are always preserved by the server. Do not infer from the HTTP method name that overwriting the entire entity is allowed.

## 10. Testing PATCH forms and other binding channels

### 10.1. Object-style patch payloads

Test allowed paths, out-of-contract paths, and the final candidate after application. A patch can combine individually valid fields to break a required condition, so the final candidate's invariants must be verified.

### 10.2. Operation-list patches

If the API supports `add`, `replace`, `remove`, `copy`, `move`, or `test`, test each declared operation explicitly.

Example test questions:

- Can `state` be changed via `replace` even though the regular update DTO lacks that field?
- Can a required field be deleted with `remove`?
- Can `copy` copy from a protected path to a readable path to leak data?
- Can `move` move a relationship to change owner or tenant?
- Can `test` be used to guess the value of a field outside read permissions?

Every operation must consider source, destination, permissions, and state conditions. A syntactically compliant patch library does not automatically grant proper business authorization.

### 10.3. Forms, multipart, and imports

If an entry point actually supports form binding or imports, test the property names that path understands, including dot notation, array indices, or custom columns where present.

Do not treat `415 Unsupported Media Type` on an endpoint not supporting forms as proof that another endpoint's form binder was tested. Tests must hit the exact channel capable of writing data.

### 10.4. Messages and downstream processing layers

A field ignored at the API may be preserved in the raw payload and later consumed by a worker's mapper. Pass mutations through the exact processing chain and observe final commands, entities, or external calls.

Message signatures or service identities only authenticate the source per their mechanism. They do not turn every property in a message into writable data for any object.

## 11. Testing prices, permissions, and transitions with concrete invariants

### 11.1. Prices and monetary amounts

If the client may edit quantities without editing prices, tests must prove:

```text
accepted price = result from permitted pricing source
not the forged price or total in the payload
```

When quantity changes validly, the total may change. Compare against the test scenario's authoritative quote rather than assuming total must stay constant.

Test currency, discounts, or override flags if they can reach the write path. A validly typed low price is still not permission to set prices.

### 11.2. Approvals and states

Adding `approved=true`, `approvedBy`, or a target state must not create an approval decision or execution command. Inspect approval tables, review rounds, content snapshots, and related outbox records.

A response still showing `DRAFT` is insufficient if the backend created an approval record that a worker will consume later.

### 11.3. Permissions and ownership

When testing roles, owners, or delegation fields, check effective permissions after the request rather than only the direct role column. Group relationships, hierarchies, or grants may be created via a child mapper.

The real actor in audit logs must not be replaced by `createdBy`, `approvedBy`, or `onBehalfOf` self-declared out-of-contract by the caller.

## 12. Ignore policy: use control comparisons

If the API deliberately ignores out-of-contract fields, a `400` error assertion does not fit. You can compare two runs on equivalent fixtures:

```text
Control: valid input only.
Mutant:  same valid input plus out-of-contract fields.

Expectation: accepted business effects are equivalent
across the canonical data permitted by the contract.
```

Ensure clearly:

- Protected fields retain the exact same semantics and values per fixture.
- Valid input is still processed properly.
- No new commands or relationships arise from out-of-contract fields.
- Audit may record extra attempt traces per policy, without fabricating valid business effects.

### 12.1. Do not normalize away the evidence

Two fixtures may have different IDs or timestamps. You can align them using known fixture mappings, yet never strip all IDs, owners, tenants, or versions from comparison just to make tests pass.

Those attributes are precisely what must be protected. Comparisons must preserve exact relationships to actor, tenant, and object, not merely make JSON look similar.

### 12.2. Ignore behavior must hold through the end of the flow

A response might omit a field while the raw body is saved for re-import later. Controls must observe the exact stage where designed steps consume that data.

If the entire flow cannot execute in one test, split tests with explicit contracts between emitted messages and receiving consumers. Never conclude end-to-end safety merely from the response serializer omitting forbidden fields.

## 13. State machines, permissions, and versions can mask or expose bugs

### 13.1. Test each barrier with valid preconditions

A forged price field can be masked by a locked-order error. A cross-tenant ID can be masked by invalid credentials. A mutation can be masked by a wrong expected version.

To prove a field barrier, conditions outside the test's target should be satisfied. Then write separate tests for object permissions and states.

### 13.2. Test multiple meaningful states

A mapper may run only on one branch, such as draft updates vs. approved record updates. Pick states the code can actually process, rather than testing an impossible state and assuming full coverage.

For protected states, verify requests cannot set `DRAFT` themselves to unlock editing an `APPROVED` order, nor overwrite an approved snapshot using old inputs.

### 13.3. Concurrency requires controlled scheduling

For example:

```text
T1 reads or locks order to edit inputs.
T2 submits for approval or transfers ownership.
T1 proceeds to write.
```

Tests must prove the locking or version protocol prevents writing onto a state differing from the checked preconditions. Use independent transactions with barriers or latches; never rely on `sleep` hoping two threads collide.

Being on the allowlist does not make a field writable in every state.

## 14. Choose appropriate test layers and environments

| Layer | What it catches | Limitations |
| --- | --- | --- |
| Mapper or factory unit test | Mapped attribute set, calculations, and local conditions | Does not prove HTTP parser or real binding config |
| Domain service test | Permissions, state machine, candidate, and logic constraints | Can miss unknown fields slipping through another channel |
| HTTP integration test | Parser, DTO, mapper, handler, and write path wired together | Does not automatically cover all imports or consumers |
| Real persistence test | Constraints, relationships, optimistic concurrency, and transactions | Does not automatically test credentials or external proxies |
| Worker or external integration test | Final processed commands, messages, and side effects | Requires appropriate fixtures and delivery control |

Not every test needs to run full-system. Coordinate layers so every critical guarantee has evidence in the right place.

### 14.1. Do not mock the component you intend to test

If the goal is finding a mapper copying extra fields, mocking the mapper to return a safe entity misses the bug surface. If the goal is testing binding, calling the service directly with a pre-filtered DTO is insufficient.

Mocks or stubs belong at appropriate boundaries, such as payment providers, while keeping the input-ingestion and data-write paths under test.

### 14.2. Preserve meaningful environment differences

Parser settings, naming strategies, unknown-field policies, cascades, and transactions in tests should mirror the production path. A more permissive test profile or a different mapper can yield unrepresentative results.

For constraint and concurrency testing, use a database engine matching deployment behavior. An alternative database may not reproduce the exact characteristics requiring proof.

## 15. Bounded mutation generation and test quality checks

### 15.1. Generate from inventory, not just current implementation

Mutation sets can be built by field category, path, value type, and state. That set should come from business policies and data requiring protection, rather than reading the current allowlist and checking that code obeys that same allowlist.

If the allowlist is already wrong while both generator and assertions treat it as truth, tests can still pass.

### 15.2. Vary one factor at a time

Starting from valid input, sequentially:

1. Add a protected field with a validly typed value.
2. Add that field inside a valid child object.
3. Replace a selector with an out-of-scope ID.
4. Use null or omit fields to check for default overwrites.
5. Use aliases or binding channels actually supported.
6. Craft a consistent combination capable of bypassing a weak local check.

Bound sizes and case counts so tests remain repeatable, diagnosable, and do not turn into an unbounded fuzzing process without stopping criteria.

### 15.3. Fault-inject controls in the test environment

One way to evaluate a suite is deliberately introducing an over-writing flaw in an isolated test build—such as opening an out-of-contract mapping—and checking whether the suite detects the impact.

Pick mutations that actually reach the path under test. If an independent defense layer still blocks the payload completely, a passing test does not yet prove the suite is weak; analyze whether the mutation could still cause out-of-contract behavior.

Never ship weakened configurations or mutation-enabling endpoints into user environments. The goal is measuring test detection capability, not creating a new operational path.

## 16. Interpreting results and recording evidence

### 16.1. Easily misinterpreted outcomes

| Observation | Do not jump to conclusions |
| --- | --- |
| `403` | May only be missing action permission or CSRF, before field checks |
| `400` | May be wrong type or syntax, not proving the right boundary |
| `415` | Channel unsupported at that endpoint, says nothing about other binders |
| `409` | May be stale version or unsuitable state |
| `500` | Not an acceptable blocking mechanism; inspect errors and data state |
| `200` | May be valid under ignore policy or vulnerable; inspect effects |
| Response lacks forbidden field | Database or worker may still have used it |

A system crash should not be treated as a passing test simply because the forged value is missing from the response. Error contracts and rollback capability must also be right.

### 16.2. Evidence of a real bug

A finding record should contain:

- Action, actor, scope, and object state used as preconditions.
- Valid control request along with expected outcome.
- Minimal mutation triggering an out-of-contract effect.
- Before and after data or unauthorized commands produced.
- Bypassed barrier and violated business invariant.
- Channels, roles, and states tested within the conclusion's scope.

Do not put credentials, tokens, real customer data, or full databases in reports. Use fixtures and minimal evidence sufficient to reproduce the issue.

### 16.3. Distinguish contract bugs from unauthorized write privileges

If an API promises to reject unknown fields yet safely ignores them, that may be a contract or diagnostic bug. Describe it accurately without inflating it to a data-tampering vulnerability lacking impact evidence.

If a field is not written yet is used to send money, switch queried tenant, or grant permissions downstream, that remains an unauthorized impact requiring remediation even if the primary entity did not change.

## 17. Pre-conclusion verification matrix

| Question | Evidence required |
| --- | --- |
| Is the baseline request accepted? | Valid control with right actor, media type, and version |
| Does the payload actually carry the mutation? | Raw bytes or JSON tree bypassing pre-filtering DTOs |
| Is the mutation validly typed? | Valid values per field type and fixture references |
| Is the policy reject or ignore? | Endpoint contract and matching assertions |
| Was stored data inspected? | Fresh probe after request, including key relationships |
| Were downstream effects checked? | Relevant outbox, commands, workers, or integration stubs |
| Is nested input covered? | Actually supported endpoints and child objects |
| Do absent fields cause overwrites? | Tests for null, defaults, and PATCH semantics |
| Are tenant and object permissions preserved? | Different-owner, different-order, and different-tenant fixtures |
| Do tests reflect real transactions? | Requests not masked by an outer test transaction |
| Do new models automatically open rights? | Checks for new fields and mapping changes per inventory |
| Is the conclusion properly scoped? | Entry paths, states, and invariants tested clearly stated |

This matrix serves test correctness. It does not replace the system's own field inventory and business rules.

## 18. Test-suite design exercise

Design a test suite for three actions: edit draft note, replace SKU and quantity list, and request submission for approval. Clients must not write tenant, owner, price, state, or approval evidence.

Describe:

1. What are the valid control payloads and minimum valid actors for each action?
2. Which protected fields must be tried at root, child objects, and array elements?
3. Is the unknown-field policy reject or ignore, and how do assertions differ?
4. Which forged values are validly typed and use real fixture objects so parse errors do not mask authorization bugs?
5. Which tables, relationships, and commands must data snapshots and effect probes cover?
6. How do you prove price changes came from server sources rather than `unitPriceMinor` in the payload?
7. Which PATCH, import, and consumer paths need separate tests due to different mapping mechanisms?
8. Which concurrency and model-change tests prevent new fields from silently expanding write permissions?

An adequate test suite proves behavior from input to business effects: valid inputs still accomplish permitted work, while out-of-authority attributes cannot alter data, permissions, or workflows through any tested path.
