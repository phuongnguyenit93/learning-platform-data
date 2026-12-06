# Building a Regression Test Suite for Journeys and Persisted Data

## 1. What Must a Successful Upgrade Preserve?

A Spring Web Flow application may start up cleanly after an upgrade yet still lose data when a user clicks Back, fail to read old drafts, or create duplicate orders when resubmitting a confirmation page. Checking dependencies and the landing page is not enough to catch these failures.

This lesson belongs to the **Legacy Application Upgrade** chapter of the **SPRING_WEB_FLOW** module. Its goal is to establish a test suite protecting both state/event navigation and data semantics in multi-step journeys, while also verifying the policy for in-flight sessions during deployment of a new version.

Separate three contracts:

| Contract | Question to Answer |
| --- | --- |
| Journey behavior | Given the same inputs and events, does the user traverse the expected steps and receive the right business outcome? |
| Persisted business data | Are records or drafts created by the old version read, edited, and saved back with intact semantics? |
| In-flight execution state | Can a flow execution created pre-upgrade continue, or terminate under a clear transition policy? |

Never assume runtime snapshots are a long-term storage format for drafts. The two kinds of data have different lifecycles and compatibility guarantees. Your test suite must reflect how the application actually persists them.

Harness examples reference Spring Web Flow **3.0.1** and Java 17 for concrete API anchors. `OLD` and `NEW` in this lesson refer to two application builds being compared, not names of a guaranteed compatible Web Flow version pair.

## 2. Lock the Baseline Before Changing Dependencies

### 2.1. Record Configurations That Affect Behavior

Before making edits, ensure the old build is reproducible and document relevant components:

- JDK, Spring Framework, Spring Web Flow, servlet container, and validation/EL libraries.
- Flow registry, flow IDs, parent XML models, subflows, and invoked action/service beans.
- Conversion services, formatters, validation groups, message bundles, and locale/timezone settings.
- Repository/snapshot factory, session store, timeouts, and back-history policies.
- Business data schema versions, serialization types, and adapters reading legacy data.
- Authentication/authorization configs, transactions, duplicate-submit guards, and external integrations.

You do not need to dump every detail into a giant document. What matters is having enough context to explain differences whenever a test changes results between `OLD` and `NEW`.

### 2.2. Write Expectations Using Business Observations

Example reservation journey:

```text
Enter dates → select guests → review → confirm → complete
                   ↘ edit again ↗
```

Contracts might state:

1. Valid entered dates and guest lists are preserved when going back to edit.
2. Input errors keep the user on the current step and never invoke order persistence.
3. Valid confirmation creates exactly one reservation with the right amount, currency, and owner.
4. Canceling before confirmation creates no reservation.
5. If data changed externally, the user enters the designed conflict-handling branch.

State IDs, error codes, and output mappings need exact assertions where they form technical contracts. Conversely, a valid refactor might adjust intermediate states while preserving user-visible behavior; tests should avoid accidentally turning every implementation detail into an immutable contract.

### 2.3. Do Not Turn Old Bugs Into Must-Keep Requirements

Characterization tests record current behavior. They do not imply every current behavior is correct. If `OLD` creates duplicate orders or allows reading another user's draft, mark that as a bug to fix and document the new expectation—never treat buggy output as a baseline to block the upgrade.

Every intentionally accepted difference should have a case ID, rationale, before/after expectations, and business sign-off. Never bulk-update expected results just to turn `NEW` green.

## 3. Build a Risk-Based Journey Matrix

You do not need every combination of every field. Start with paths likely to lose data, alter business side effects, or depend on upgraded components.

| Case | Setup and Action | What Must Be Confirmed |
| --- | --- | --- |
| J01 | Start a new journey | Initial state, default model, principal, and initial data are accurate |
| J02 | Valid input, Next to review | Conversions succeed, key fields remain intact, order not persisted yet |
| J03 | Enter malformed date/number type | Stays on input step, shows field error, does not persist stale value |
| J04 | Valid type, breaks business rule | Right validation group runs; does not advance past step |
| J05 | Review → Back → edit → Next | Unedited choices stay intact; updated value is used on confirm |
| J06 | Cancel at each critical step | Expected outcome; zero unintended write side effects |
| J07 | Subflow returns success or cancel | Input/output mappings and parent flow data stay accurate |
| J08 | Valid confirm | Saved payload, total, owner, and actual write count are accurate |
| J09 | Resubmit confirmation or use stale page | Duplicate-guard contract prevents extra side effects |
| J10 | Version conflict or room unavailable | Clear recovery branch; never reports false success |
| J11 | Two tabs or two executions in one session | Journey data stays isolated outside intentionally shared scopes |
| J12 | Session/execution expiration | Restart path or draft recovery obeys policy |
| J13 | Switch account/tenant or guess draft ID | Cannot read, edit, or confirm another owner's data |
| J14 | Dependency timeout before or after write | Distinguishes failure from unknown outcome; retries do not corrupt data |

Attach input data, expected state/outcome, DB state, and observable side effects to each case. Checking "page returns HTTP 200" is never enough for a transactional journey.

Spring Web Flow models states, events, subflows, and scopes; these concepts provide natural boundaries for building cases. See the [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/).

## 4. Classify Stored Data Before Creating Fixtures

| Data Category | Examples | Appropriate Verification Method |
| --- | --- | --- |
| Business records in DB | Reservations, totals, statuses, versions | Load old schema, run migrations, read/write through new services |
| Persistent drafts | JSON/XML/row drafts with schema versions | Read old fixture via current adapter, verify values, save back |
| Custom serialized DTOs | App-managed Java serialization blobs | Use bytes produced by `OLD`, read with `NEW`, verify semantics |
| Flow execution snapshots | States, scopes, session stack paused at a view | Restore via app's repository/factory, then dispatch next event |
| HTTP session/conversation | Conversation data, session attributes | Test session save/restore paths if deployment requires it |
| External artifacts | Attachments, reports, temporary uploads | Verify references, read permissions, retention, and file existence |

A DTO readable via `ObjectInputStream` does not prove a flow can resume. Conversely, a working fresh flow does not prove database migrations preserve multi-year legacy records accurately.

CSRF tokens, execution keys, and cookies are context-bound. Never copy raw `OLD` requests expecting their tokens to validate in a fresh `NEW` session. For new-journey tests, extract tokens/keys from that run's responses; for legacy-session continuation tests, reproduce the exact session/repository context under test.

## 5. Create Provenance-Tracked Fixtures With Intact Expectations

### 5.1. Small Dataset Covering Edge Cases

Include fixtures such as:

- Minimal drafts and full multi-guest drafts.
- Vietnamese names with diacritics, empty strings, and special Unicode characters.
- Leap dates, month/year boundaries, and timestamps near midnight in the business timezone.
- Zero amounts if allowed by business rules, fractional amounts, and valid upper bounds.
- Optional fields absent in old versions; legacy enum values; records with older schema versions.
- Drafts already expired, already confirmed, or modified by another actor.
- References to missing files or deactivated entities.

Synthetic fixtures are generally easier to control than real data. When production bug traits must be reproduced, minimize and sanitize data while keeping key relationships, fault structure, and reproduction traits intact. Never commit real passwords, tokens, or PII to test repositories.

### 5.2. Store Metadata Alongside Test Artifacts

Example team-maintained manifest (not a built-in Web Flow format):

```json
{
  "fixtureId": "booking-review-old-001",
  "producerBuild": "OLD-build-id-to-fill",
  "fixtureKind": "flow-repository-export",
  "flowId": "booking",
  "pausedState": "reviewBooking",
  "dataSchemaVersion": 1,
  "locale": "vi-VN",
  "businessZone": "Asia/Ho_Chi_Minh",
  "syntheticData": true,
  "expectedAfterConfirm": {
    "outcome": "completed",
    "successfulBookingWrites": 1,
    "currency": "USD",
    "total": "123.45"
  }
}
```

Populate the producer build value from the actual build that generated the fixture. For binary artifacts, record checksums to detect accidental tampering. Repository export formats and reader utilities are part of application test infrastructure; no single universal `.bin` format fits all repositories.

USD amounts in this lesson are dummy data illustrating two-decimal scale. Do not apply that scale blindly to every currency or alter Vietnamese data currencies arbitrarily.

### 5.3. `OLD` Fixtures Must Genuinely Come From `OLD`

A trustworthy workflow:

```text
Build OLD in an isolated environment
→ seed known data
→ execute event sequence up to pause point
→ export data/snapshot plus required metadata
→ freeze artifact and expectations
→ use NEW to read, resume, and compare
```

Never serialize an object using `NEW` and name the file `old-review.bin`. That test only proves `NEW` reads its own output.

Keep original fixtures immutable during test runs. Copy them into an isolated database/repository per run so migrations or confirmations never dirty the fixture for subsequent cases.

## 6. Split the Test Suite Along Boundaries Requiring Protection

| Layer | Focus | What Remains Unproven If Testing Only This Layer |
| --- | --- | --- |
| Unit/adapter | Value conversion, reading old schemas, default rules | MVC wiring, navigation, or real transactions |
| Flow execution | States/events, action results, scopes, subflows | Real binding and templates if the harness mocks views |
| MVC integration | Request parameters, conversion, validation, security, and flow adapters | Real browser/container behavior across configs |
| Repository/session integration | Saving, restoring, and resuming executions | Business DB schema compatibility unless migrations run too |
| Persistence/migration | Old schema and data semantics through services | Full UX and navigation |
| Selective end-to-end | Key journeys on a running application | Exhaustive edge-case and error combinations |

Do not push every case into browser tests. Value combinations and data adapters deserve fast unit/integration tests; keep just enough cross-layer journeys to catch wiring and deployment bugs.

[MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html) exercises Spring MVC handling with mock requests/responses without a live server. To use it with Web Flow, tests must wire handler mappings/adapters, registry, repository, view factory, and security/validator configs; standalone controller setup does not automatically cover those pieces.

## 7. Example Testing Navigation Alongside Carried-Over Data

### 7.1. Illustrative Flow With Explicit Persistence Side Effects

Assume classpath resource `/flows/booking/booking-flow.xml` contains:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="bookingService.newDraft()"
                  result="flowScope.booking"/>
    </on-start>

    <view-state id="details" model="booking">
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="review" model="booking">
        <transition on="back" to="details" validate="false"/>
        <transition on="confirm" to="save"/>
    </view-state>

    <action-state id="save">
        <evaluate expression="bookingService.confirm(booking)"/>
        <transition on="saved" to="completed"/>
        <transition on="conflict" to="review"/>
    </action-state>

    <end-state id="completed"/>
    <end-state id="cancelled"/>
</flow>
```

In a real application, the confirmation action/service must also enforce authorization, consistency, and duplicate-submit protection. This XML merely defines an observable boundary for the test example.

### 7.2. Harness Verifying Data and Side-Effect Counts

The example below uses `AbstractXmlFlowExecutionTests` from Web Flow 3.0.1. Tests follow the `TestCase` convention; when running on JUnit Platform, a compatible engine like Vintage is required rather than Jupiter alone. See [AbstractFlowExecutionTests](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.java) and [JUnit 5.10.3 User Guide](https://docs.junit.org/5.10.3/user-guide/index.html).

```java
package example.regression;

import java.io.Serializable;
import java.math.BigDecimal;
import org.springframework.webflow.config.FlowDefinitionResource;
import org.springframework.webflow.config.FlowDefinitionResourceFactory;
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.MockFlowBuilderContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class BookingJourneyTests extends AbstractXmlFlowExecutionTests {
    private BookingServiceStub service;

    @Override
    protected void setUp() throws Exception {
        super.setUp();
        service = new BookingServiceStub();
        setCacheFlowDefinition(false);
    }

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory factory) {
        return factory.createClassPathResource(
                "/flows/booking/booking-flow.xml", getClass());
    }

    @Override
    protected void configureFlowBuilderContext(MockFlowBuilderContext context) {
        context.registerBean("bookingService", service);
    }

    public void testBackPreservesDraftAndConfirmUsesEditedValue() {
        startFlow(new MockExternalContext());
        Draft draft = (Draft) getFlowScope().get("booking");
        draft.setGuestName("Nguyễn An");

        send("next");
        assertCurrentStateEquals("review");
        send("back");
        assertCurrentStateEquals("details");
        assertEquals("Nguyễn An", ((Draft) getFlowScope()
                .get("booking")).getGuestName());

        ((Draft) getFlowScope().get("booking")).setGuestName("Trần Bình");
        send("next");
        assertEquals(0, service.successfulWrites);
        send("confirm");

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("completed");
        assertEquals(1, service.successfulWrites);
        assertEquals("Trần Bình", service.savedGuestName);
        assertEquals(0, new BigDecimal("123.45")
                .compareTo(service.savedTotal));
        assertEquals("USD", service.savedCurrency);
    }

    public void testCancelDoesNotWriteBooking() {
        startFlow(new MockExternalContext());
        send("cancel");

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("cancelled");
        assertEquals(0, service.successfulWrites);
    }

    public void testConflictReturnsToReviewWithoutSuccessfulWrite() {
        service.conflict = true;
        startFlow(new MockExternalContext());
        send("next");
        send("confirm");

        assertCurrentStateEquals("review");
        assertEquals(0, service.successfulWrites);
        assertEquals("123.45", ((Draft) getFlowScope().get("booking"))
                .getTotal().toPlainString());
    }

    private void send(String eventId) {
        MockExternalContext context = new MockExternalContext();
        context.setEventId(eventId);
        resumeFlow(context);
    }

    public static class Draft implements Serializable {
        private static final long serialVersionUID = 1L;
        private String guestName = "";
        private BigDecimal total = new BigDecimal("123.45");
        private String currency = "USD";

        public String getGuestName() { return guestName; }
        public void setGuestName(String guestName) { this.guestName = guestName; }
        public BigDecimal getTotal() { return total; }
        public void setTotal(BigDecimal total) { this.total = total; }
        public String getCurrency() { return currency; }
        public void setCurrency(String currency) { this.currency = currency; }
    }

    public static class BookingServiceStub {
        private boolean conflict;
        private int successfulWrites;
        private String savedGuestName;
        private BigDecimal savedTotal;
        private String savedCurrency;

        public Draft newDraft() {
            return new Draft();
        }

        public String confirm(Draft draft) {
            if (conflict) {
                return "conflict";
            }
            successfulWrites++;
            savedGuestName = draft.getGuestName();
            savedTotal = draft.getTotal();
            savedCurrency = draft.getCurrency();
            return "saved";
        }
    }
}
```

How the harness loads resources and registers dependencies is documented in [AbstractXmlFlowExecutionTests](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.java).

The example contains three tests, capturing saved scalar values instead of retaining a mutable reference and comparing it against itself. `successfulWrites` is a counter inside the stub, not proof of real DB row counts or transactions.

These tests modify the model directly in flow scope. They verify state retention and data flow across steps, not HTTP request parameter binding or validation. To cover J03/J04, add tests using your app's real MVC/view factory and assert rejected inputs too.

## 8. Testing Legacy Business Data Through a Read–Edit–Save Cycle

### 8.1. Define Semantics Before Changing Schemas

Suppose a V1 draft has the following representation:

```json
{
  "schemaVersion": 1,
  "draftId": "DRAFT-017",
  "ownerId": "test-user-01",
  "guestName": "Nguyễn An",
  "checkIn": "2027-04-10",
  "checkOut": "2027-04-12",
  "currency": "USD",
  "totalMinor": 12345,
  "status": "DRAFT",
  "version": 7
}
```

This is a synthetic data fixture matching a V1 contract defined for the example. It does not depict a built-in Spring Web Flow schema.

`NEW` may represent `total` as a decimal and add a contact-preference field. Expectations to lock:

- `12345` minor units of USD convert to `123.45`, not `12345.00`.
- Guest name retains Unicode; calendar dates stay unchanged without wrong timezone shifts.
- Owner and draft ID are not overwritten by a default test user.
- Missing new fields follow agreed rules; missing consent never silently becomes consented.
- Status and version follow policy rather than treating every legacy record as an unconfirmed draft.

If supporting multiple currencies, test decimal precision and storage units for every supported currency. Never infer from a field named `amount` whether old records stored major or minor units.

### 8.2. Round-Trip Verification Should Exercise Real Adapters and Persistence

A complete legacy-data case follows these steps:

```text
Load V1 fixture into isolated store
→ run schema migration if applicable
→ read via NEW's adapter/service
→ verify every critical business field
→ edit one permitted field, e.g., guestName
→ save via NEW
→ re-read through a fresh context/connection
→ assert edited field and all fields that must remain unchanged
```

Re-reading through a fresh context prevents assertions from seeing objects still sitting in a persistence context or cache. In migration tests, automatic test-transaction rollback cannot substitute for verifying committed state visible to another process when that durability contract matters.

Example expectations after editing only the guest name:

| Field | Expected |
| --- | --- |
| `draftId` | `DRAFT-017` |
| `ownerId` | `test-user-01` |
| `guestName` | `Trần Bình` |
| `checkIn`, `checkOut` | `2027-04-10`, `2027-04-12` |
| `currency`, `total` | `USD`, `123.45` |
| `status` | Remains the corresponding draft status in `NEW` |
| `version` | Increments per optimistic locking contract; does not reset to default |

Do not check only before/after row counts. Matching row counts can still hide lost owners, shifted currency units, dropped guests, or `null` turned into misleading values.

### 8.3. Compare Numbers, Dates, and Collections Deliberately

For money, `BigDecimal.equals` checks scale as well, whereas `compareTo` compares numeric value. Pick assertions per contract: if guarding monetary value only, use numeric comparison; if formatting or stored scale is part of the contract, assert scale too. See [BigDecimal API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html).

Example JUnit Jupiter assertions for the two separate aspects:

```java
assertEquals(0, new BigDecimal("123.45").compareTo(actualTotal));
assertEquals(2, actualTotal.scale()); // Only when contract requires scale = 2.
```

For collections, sort before comparing only when order is meaningless. A guest list whose first slot designates the "primary guest" cannot be sorted arbitrarily during normalization without masking real bugs.

For time, separate `LocalDate` booking dates from event `Instant` timestamps. Inject a `Clock` to control time in tests instead of relying on CI runner wall clocks. The [Clock API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html) provides deterministic clocks like `Clock.fixed` for stable tests.

```java
Clock fixedClock = Clock.fixed(
        Instant.parse("2027-04-01T16:59:00Z"),
        ZoneId.of("Asia/Ho_Chi_Minh"));
```

Include boundaries just before and after business cutoffs. Never leave a "tomorrow is valid" test with a hardcoded date that quietly turns into the past a few months later.

### 8.4. Test Legacy Data That Violates New Validation Rules

An old draft may lack fields required by `NEW`. Decide explicitly: allow opening to supplement missing fields, treat as read-only, transform automatically from reliable data, or force a restart. Tests must exercise that exact branch.

An already-confirmed reservation does not necessarily have to satisfy every creation-form constraint retroactively. Conversely, permitting reads of historical records does not mean permitting new confirmations with missing required data. Keep clear boundaries between reading history, editing drafts, and committing new actions.

## 9. Testing Snapshots and In-Flight Flow Sessions

### 9.1. Reading Bytes Successfully Is Only Half the Check

Snapshots hold runtime flow state. Beyond DTO classes, resumability depends on flow IDs, state IDs, classloaders, XML definitions, scopes, and transient-reference reattachment.

In Web Flow 3.0.1, `SerializedFlowExecutionSnapshotFactory.restoreExecution` reads the snapshot using the definition's classloader and delegates to the factory to restore execution with definition, key, conversation scope, and locator. See [SerializedFlowExecutionSnapshotFactory](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/execution/repository/snapshot/SerializedFlowExecutionSnapshotFactory.java).

Therefore, `new ObjectInputStream(...).readObject()` is not enough to prove users can click Next on an old session.

### 9.2. Pick Representative Pause Points

Generate `OLD` fixtures at:

1. Initial view right after model initialization.
2. A view holding validation errors or rejected input.
3. Review after guests and selections are populated.
4. A view inside a subflow while the parent flow remains suspended.
5. Right after a subflow returns outputs to its parent.
6. A point carrying transient data requiring reattachment or artifact references.

Do not serialize only an empty model or the very first state. A non-serializable nested object might enter scope only after a search or adding a second guest.

### 9.3. Run Producer–Consumer Tests Across Two Isolated Environments

```mermaid
flowchart LR
    A[OLD process with legacy dependencies] --> B[Data and state fixture at pause point]
    B --> C[Test store or repository export]
    C --> D[NEW process with updated dependencies]
    D --> E[Restore via repository or factory]
    E --> F[Dispatch next event]
    F --> G[Assert state, data, and persistence effects]
```

Running two isolated classpaths/processes prevents shared classes or libraries from masking deployment incompatibilities. Never lump all `OLD` and `NEW` JARs into one test runtime and treat a successful read as upgrade proof.

For session-backed repositories, fixtures may require conversation/session data plus key metadata. For custom persistent stores, snapshot copies must match that store's exact storage format. An execution key alone does not carry enough state to restore.

After restore, verify at least:

- Active state and flow/subflow match the test case.
- Model data is complete and accurate, including nested selections.
- Required transient dependencies reattach through the real restore path.
- Subsequent events follow the right transition and save the expected payload.
- Effects already executed prior to the pause point—such as holds or charges—do not repeat.
- A fresh snapshot written by `NEW` remains readable by `NEW` under the current contract.

### 9.4. Do Not Infer Compatibility From `serialVersionUID` Alone

Java serialization defines compatibility rules for class evolution, yet does not convert arbitrary field type changes or guarantee application semantics. `Externalizable` places full responsibility on class-controlled representation. See [Serialization Specification: Versioning](https://docs.oracle.com/en/java/javase/17/docs/specs/serialization/version.html).

Keeping an identical UID cannot fix a renamed state, removed definition, or altered field semantics. Nor is changing a UID a data migration: it simply makes old streams fail to deserialize.

There is no blanket guarantee that every Web Flow snapshot works across arbitrary version upgrades. If your verification shows old sessions cannot safely resume, adopt a testable rollout policy rather than swallowing exceptions or re-saving fixtures under `NEW` to silence test failures.

### 9.5. Policies That Disallow Resuming Old Sessions Also Need Tests

Some applications intentionally decline to carry executions across release boundaries. The expected case may look like:

```text
User submits legacy execution key
→ system detects unresumable session
→ explains journey must reopen
→ loads durable draft if present and user remains authorized
→ never replays completed operations
```

This differs from "skipping all snapshot tests." Test the controlled failure path, recoverable data, and real transaction state. When no durable draft exists, product rules must specify which inputs users must re-enter.

## 10. Verify Compatibility Directions Required for Deployment

### 10.1. Producer and Consumer Matrix

| Producer / Writer | Consumer / Reader | When to Test |
| --- | --- | --- |
| `OLD` | `OLD` | Proves fixtures and baseline behavior are valid |
| `NEW` | `NEW` | Proves current journeys and read/write paths work |
| `OLD` | `NEW` | Upgrades legacy data and sessions per chosen policy |
| `NEW` | `OLD` | Rollback or mixed-version runs if supported by architecture |

A passing `OLD → NEW` case does not guarantee `NEW → OLD`. Adding enum values or schema fields may work for new readers while breaking old readers.

If rollback reverts only binaries while the database changed incompatibly, theoretical rollback does not protect users. Test `OLD` reading data actually written by `NEW`, or define a dedicated recovery procedure with explicitly accepted data-loss bounds.

### 10.2. Mixed-Version Rolling Operation

During rolling deployments where both versions read the same session/DB store, add tests routing consecutive requests to nodes on different versions. Sticky sessions reduce handoffs, yet do not prove session compatibility during failover.

Options include maintaining compatibility during the transition window, version-aware routing, draining legacy sessions on the old pool, or controlled expiration. Tests must verify the chosen strategy; never assume one pattern fits every system.

For database schemas, expand-and-contract migrations can support periods where both versions coexist. Either way, test intermediate transition states, not solely the initial and final schemas.

## 11. Keep Comparison Results Stable and Meaningful

### 11.1. Compare Business Observations, Not Raw Bytes

A normalized observation record might look like:

```json
{
  "caseId": "J08-old-draft-confirm",
  "outcome": "completed",
  "draftId": "DRAFT-017",
  "ownerId": "test-user-01",
  "guestName": "Trần Bình",
  "currency": "USD",
  "total": "123.45",
  "bookingCountForIntent": 1,
  "paymentEffectCountForIntent": 0
}
```

Effect fields depend on business rules; this example does not require every booking to trigger a payment. Compare by business intent identifier rather than total row counts across the whole environment.

Normalize non-contract values like execution keys, CSRF tokens, random IDs, and technical timestamps through consistent mapping. Never strip owners, currencies, meaningful ordering, or versions just to make diffs shorter.

Byte-for-byte snapshot comparison is overly brittle to serialization internals, while checking only that deserialization throws no exception is too weak. Feed old bytes as input and assert behavioral semantics and resumability at the output.

### 11.2. Distinguish Invocation Counts From Side-Effect Counts

A retry may call a service multiple times while creating only one reservation thanks to idempotency. Therefore, assert call counts, business-key record counts, and committed external effects depending on the case.

Do not test duplicate prevention solely with a mock returning a constant ID. Write integration tests against real unique constraints, transactions, or the application's idempotency store, including lost-response failures after commit.

For background jobs or payments, use a test double recording requests and idempotency keys, and inspect persisted results. Never replay test fixtures against production services to see if effects match.

### 11.3. Isolate Cases and Control Test Data

Give each test case unique data identifiers or an isolated DB copy suited to execution speed. Never share a mutable draft across parallel tests and depend on execution order.

Reset stubs, caches, repositories, and background tasks per fixture lifecycle. Fix clocks and controlled dependency responses. When awaiting async events, use bounded latches/conditions rather than long sleeps or infinite retries.

For serialized fixtures, read only controlled test artifacts and enforce the application's deserialization policies. Never disable serialization filters just to make a broken fixture load; the filter itself is part of what must be tested. See [ObjectInputFilter](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/ObjectInputFilter.html).

## 12. Integrating the Regression Suite Into the Upgrade Workflow

### 12.1. Run Identical Cases on Baseline and Candidate Builds

A practical workflow:

1. Run the suite on `OLD` to verify the harness, fixtures, and expected results.
2. Generate and freeze `OLD` artifacts needed for legacy-data verification.
3. Run unit/adapter and flow tests on `NEW` after every small change.
4. Run migration, repository/session, and MVC integration tests in an isolated environment.
5. Run selected cross-layer journeys, including legacy data and retry/cancel paths.
6. Run `NEW → OLD` or multi-node transition tests if the rollout plan requires them.
7. Classify every discrepancy before approving the candidate release.

Not every layer needs to run at the same cadence, but required cases must complete before the deployment milestone they guard.

### 12.2. Catching Dropped Tests When Changing Test Runners

When upgrading JUnit or build plugins, verify executed test counts and class/method names. A green build is meaningless if `TestCase` suites silently vanish due to missing engines or name/engine filters.

Run a targeted pass over key legacy groups and inspect that run's generated report. An intentional negative test with a broken assertion on a practice branch can verify failure reporting; revert and re-run cleanly before committing changes.

### 12.3. Categorize Discrepancies by Root Cause

| Discrepancy Category | Example | Action |
| --- | --- | --- |
| Behavioral regression | Back drops entered guest details | Fix or block release candidate per risk |
| Data regression | Currency units shift or owner is lost | Halt related data migration and investigate |
| Runtime incompatibility | `OLD` snapshot fails to restore | Enforce chosen legacy-session policy and verify recovery path |
| Accepted change | New required field when confirming old draft | Document rationale and update scoped test cases |
| Fixture/harness bug | Stale token context or mock view skips binding | Fix the test harness and re-run; do not blindly rewrite business expectations |
| Flaky test | Depends on current date or shared state | Pin clocks/fixtures and re-verify |

For each failure, capture case ID, producer/consumer build, fixture ID/checksum, state/event, expected/actual values, and affected data. You do not need to dump entire sessions or customer records into logs to produce actionable reports.

## 13. Sufficiency Criteria and Hands-On Exercise

A regression suite sufficient for an upgrade decision should prove:

- Critical journeys and error/cancel/back branches have test cases with data assertions.
- `OLD` data is read and rewritten by `NEW` without losing business semantics.
- In-flight sessions either resume or terminate/recover cleanly under the chosen deployment policy.
- Persistence side effects, service calls, and retries are tested at layers capable of catching real bugs.
- Compatibility directions required for rolling deploys/rollbacks ran; unsupported directions are explicitly stated.
- Test reports confirm intended tests were actually discovered and executed.

Hands-on exercise:

1. Pick a flow with a multi-step form, at least one Back branch, and a confirmation action that persists data.
2. Author a J01–J14 case list tailored to the domain, flagging cases mandatory before upgrade.
3. Produce one legacy draft fixture and one execution fixture paused at review using the real `OLD` build.
4. Add navigation tests, draft read/edit/save tests, and repository continuation or controlled expiration tests.
5. Deliberately break a field mapping, rename a state ID, or exclude a test engine on a practice branch to confirm the suite catches each failure class.
6. Revert experimental breaks, run `OLD`/`NEW` across the required matrix, and write a root-cause discrepancy report.

These examples guide how to build and verify a regression suite; they do not claim to have been run against a pre-upgraded application. The required deliverable is concrete behavioral and data evidence explaining how users continue their journeys once the new version goes live.
