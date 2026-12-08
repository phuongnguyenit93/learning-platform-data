# Evaluating Two Implementations of the Same Requirement

When reviewing a change, we often have to choose between two implementations that both seem reasonable. One approach might use very explicit sequential conditions; the other organizes rules into an extensible list. Both may produce the same result today, yet differ in readability, ease of adding rules, precedence, testing cost, and risk when requirements change.

If you only look at line count or how "modern" a technique looks, it is easy to choose wrong. A general abstraction can help when rules change frequently, but it can also add an extra layer of indirection to a small problem. A sequential method can be very easy to understand right now, yet become hard to extend when there are many independent rules and complex processing order.

In the **Practice** chapter of `CODE_QUALITY_FUNDAMENTALS`, this lesson puts you in the reviewer's seat: **evaluating two implementations of the same requirement** using evidence about behavior, clarity, modifiability, testing, and operational risk. The content ties directly to the module's goal: understanding the attributes that make source code **reliable, understandable, and changeable**.

You will work with a workshop registration problem. Two Java 17 implementations use the same data model, the same rules, and the same result precedence. Your task is to verify whether they are truly equivalent, identify pros and cons, and choose the approach suited to the given context.

After this lesson, you can:

- Translate natural-language requirements into observable rules and test cases.
- Compare two implementations without letting personal style replace evidence.
- Detect differences in boundary values, precedence, and invalid-data handling.
- Evaluate readability, maintainability, reliability, testability, and execution cost.
- Write review comments that clearly state risks, impact, and missing evidence.
- Distinguish an eligibility decision from an actual reservation operation in a concurrent system.

## 1. Practice Scenario: Checking Workshop Registration Eligibility

A workshop platform needs to decide whether a participant is eligible to register for a session. The service has already loaded the required data and built a snapshot containing participant information, the current timestamp, the registration closing timestamp, remaining seats, and whether the person has already registered.

We need to write a pure policy to evaluate the snapshot and return a decision. The policy **does not access the database, does not send notifications, and does not reserve a seat**. It only evaluates the input data.

### 1.1. Confirmed Business Requirements

The rules must be applied in the following order. **The first matching rule determines the result**:

1. If the snapshot is `null`, the participant ID or workshop ID is blank, or the current timestamp/closing timestamp is missing, return `INVALID_INPUT`.
2. If remaining seats are negative, return `INVALID_STATE`. This is invalid data and must not be interpreted as the workshop being full.
3. If the current timestamp is equal to or after the registration closing timestamp, return `REGISTRATION_CLOSED`. The closing timestamp is the point at which **registration is no longer allowed**.
4. If remaining seats equal 0, return `WORKSHOP_FULL`.
5. If the participant has already registered for this workshop, return `ALREADY_REGISTERED`.
6. If none of the conditions above apply, allow registration with `NONE`.

The rules intentionally distinguish `remainingSeats < 0` from `remainingSeats == 0`: a negative number indicates an anomalous data state that needs investigation; 0 is a valid sold-out state.

### 1.2. Precedence Is Also Part of the Contract

If a workshop is both closed and full, the result must be `REGISTRATION_CLOSED`. If a workshop is still open but full and the participant is already registered, the result must be `WORKSHOP_FULL`.

This matters because a decision does not just carry `accepted` or `rejected`; the rejection reason may be displayed by the API, logged, or used to guide the user. Changing the check order can change the external outcome even if both versions reject registration.

### 1.3. Problem Scope

The exercise assumes the snapshot data has already been loaded and passed into the policy. We are evaluating the **eligibility decision**, not performing the registration persistence operation yet.

A correct policy does not by itself guarantee a seat remains available when the request is written to the database. If multiple requests run concurrently, seat reservation must be protected by a transaction, a conditional update, or an appropriate synchronization mechanism. We will return to this boundary later.

## 2. Shared Data Model

Both implementations use the following types. Treat this as the shared input/output contract; when comparing, do not alter the model to favor one option.

```java
import java.time.Instant;
import java.util.Objects;

record RegistrationFacts(
        String participantId,
        String workshopId,
        Instant now,
        Instant registrationClosesAt,
        int remainingSeats,
        boolean alreadyRegistered) {}

enum RejectionReason {
    NONE,
    INVALID_INPUT,
    INVALID_STATE,
    REGISTRATION_CLOSED,
    WORKSHOP_FULL,
    ALREADY_REGISTERED
}

record RegistrationDecision(
        boolean accepted,
        RejectionReason reason) {

    RegistrationDecision {
        Objects.requireNonNull(reason, "reason");

        if (accepted && reason != RejectionReason.NONE) {
            throw new IllegalArgumentException(
                    "Accepted decision must use NONE");
        }
        if (!accepted && reason == RejectionReason.NONE) {
            throw new IllegalArgumentException(
                    "Rejected decision must have a reason");
        }
    }

    static RegistrationDecision allow() {
        return new RegistrationDecision(true, RejectionReason.NONE);
    }

    static RegistrationDecision deny(RejectionReason reason) {
        if (reason == RejectionReason.NONE) {
            throw new IllegalArgumentException(
                    "NONE cannot be a rejection reason");
        }
        return new RegistrationDecision(false, reason);
    }
}

interface RegistrationPolicy {
    RegistrationDecision evaluate(RegistrationFacts facts);
}
```

`RegistrationDecision` enforces a small invariant: an accepted decision must have reason `NONE`, while a rejected decision must have a specific reason. As a result, callers cannot construct a contradictory outcome such as `accepted=true, reason=WORKSHOP_FULL`.

`RegistrationFacts` is a shallowly immutable record. Its `String` and `Instant` fields cannot be mutated through accessors; the policy must not modify the snapshot during evaluation.

## 3. Implementation A: Explicit Sequential Conditions

Approach A expresses the requirements in the exact precedence order described. Each branch returns immediately when the first reason is found.

```java
final class DirectRegistrationPolicy implements RegistrationPolicy {

    @Override
    public RegistrationDecision evaluate(RegistrationFacts facts) {
        if (!hasRequiredInput(facts)) {
            return RegistrationDecision.deny(
                    RejectionReason.INVALID_INPUT);
        }

        if (facts.remainingSeats() < 0) {
            return RegistrationDecision.deny(
                    RejectionReason.INVALID_STATE);
        }

        if (!facts.now().isBefore(facts.registrationClosesAt())) {
            return RegistrationDecision.deny(
                    RejectionReason.REGISTRATION_CLOSED);
        }

        if (facts.remainingSeats() == 0) {
            return RegistrationDecision.deny(
                    RejectionReason.WORKSHOP_FULL);
        }

        if (facts.alreadyRegistered()) {
            return RegistrationDecision.deny(
                    RejectionReason.ALREADY_REGISTERED);
        }

        return RegistrationDecision.allow();
    }

    private static boolean hasRequiredInput(RegistrationFacts facts) {
        return facts != null
                && facts.participantId() != null
                && !facts.participantId().isBlank()
                && facts.workshopId() != null
                && !facts.workshopId().isBlank()
                && facts.now() != null
                && facts.registrationClosesAt() != null;
    }
}
```

Notable points:

- The method progresses from input validation to business checks in precedence order.
- Guard clauses let the reader immediately see each rejection condition and its corresponding reason.
- `hasRequiredInput` keeps mandatory-input validation logic in one place.
- No rule list or extra objects are created per evaluation.
- Precedence order is visible directly inside the method body.

With six fixed rules, a reader can trace top to bottom without looking up a separate configuration.

## 4. Implementation B: Ordered Rule List

Approach B represents each rule as a predicate paired with a reason. The list is iterated sequentially; the first matching rule ends evaluation.

```java
import java.util.List;
import java.util.function.Predicate;

final class OrderedRuleRegistrationPolicy implements RegistrationPolicy {

    private record Rule(
            Predicate<RegistrationFacts> matches,
            RejectionReason reason) {}

    private static final List<Rule> RULES = List.of(
            new Rule(
                    facts -> !hasRequiredInput(facts),
                    RejectionReason.INVALID_INPUT),
            new Rule(
                    facts -> facts.remainingSeats() < 0,
                    RejectionReason.INVALID_STATE),
            new Rule(
                    facts -> !facts.now().isBefore(
                            facts.registrationClosesAt()),
                    RejectionReason.REGISTRATION_CLOSED),
            new Rule(
                    facts -> facts.remainingSeats() == 0,
                    RejectionReason.WORKSHOP_FULL),
            new Rule(
                    RegistrationFacts::alreadyRegistered,
                    RejectionReason.ALREADY_REGISTERED)
    );

    @Override
    public RegistrationDecision evaluate(RegistrationFacts facts) {
        for (Rule rule : RULES) {
            if (rule.matches().test(facts)) {
                return RegistrationDecision.deny(rule.reason());
            }
        }

        return RegistrationDecision.allow();
    }

    private static boolean hasRequiredInput(RegistrationFacts facts) {
        return facts != null
                && facts.participantId() != null
                && !facts.participantId().isBlank()
                && facts.workshopId() != null
                && !facts.workshopId().isBlank()
                && facts.now() != null
                && facts.registrationClosesAt() != null;
    }
}
```

Notable points:

- Rules live in an immutable, ordered list.
- A shared loop handles finding the first matching rule.
- A rule can be added by inserting an element into the list.
- `Predicate` allows conditions to be represented as data that can be passed or configured.
- List order still determines the rejection reason if multiple rules match.

Approach B is not automatically better just because it uses an abstraction. It shifts part of the control flow from `if` statements into a data structure and lambdas. The reader must additionally understand `Rule`, `Predicate`, the `RULES` list, and the "first match wins" rule.

**Note on null:** The first rule must catch all missing-input cases. Later rules only run when the first rule does not match, so they can safely access `facts.remainingSeats()` and the timestamps. If someone moves or deletes the first rule, later rules can throw `NullPointerException`. Here, order serves both as business precedence and as part of the safety precondition.

## 5. Checking Whether Both Approaches Truly Satisfy the Same Requirement

We cannot conclude two approaches are equivalent simply because they look similar. We must check **every rule**, **precedence order**, **boundary values**, and **invalid-input paths**.

### 5.1. Expected Test Case Table

The registration closing timestamp in the examples is `2026-12-01T10:00:00Z`.

| Case | Snapshot | Expected Result |
| --- | --- | --- |
| **T1 – Valid** | Valid IDs, current time before closing, 2 seats left, not registered | `accepted=true`, `NONE` |
| **T2 – Null snapshot** | `facts == null` | `INVALID_INPUT` |
| **T3 – Blank ID** | `participantId` contains only whitespace | `INVALID_INPUT` |
| **T4 – Missing timestamp** | `now == null` | `INVALID_INPUT` |
| **T5 – Negative seats** | `remainingSeats = -1` | `INVALID_STATE` |
| **T6 – Exact closing time** | `now == registrationClosesAt` | `REGISTRATION_CLOSED` |
| **T7 – After closing time** | `now` after `registrationClosesAt` | `REGISTRATION_CLOSED` |
| **T8 – Full** | 0 seats left, still open, not registered | `WORKSHOP_FULL` |
| **T9 – Already registered** | Seats available, still open, `alreadyRegistered=true` | `ALREADY_REGISTERED` |
| **T10 – Closed and full** | Closed, 0 seats left | `REGISTRATION_CLOSED` |
| **T11 – Full and duplicate registration** | 0 seats left, already registered, still open | `WORKSHOP_FULL` |

T10 and T11 are not secondary cases. They test **precedence order**. Without them, two implementations could return different reasons while all basic tests remain green.

### 5.2. Contract Tests Running the Same Suite Against Both Implementations

A useful technique is creating a single test suite for every implementation of `RegistrationPolicy`. In this simple example, we can iterate over both policies directly:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;
import java.util.List;

import org.junit.jupiter.api.Test;

class RegistrationPolicyContractTest {

    private static final Instant BEFORE_CLOSE =
            Instant.parse("2026-12-01T09:59:59Z");

    private static final Instant CLOSES_AT =
            Instant.parse("2026-12-01T10:00:00Z");

    private final List<RegistrationPolicy> policies = List.of(
            new DirectRegistrationPolicy(),
            new OrderedRuleRegistrationPolicy()
    );

    @Test
    void allowsValidRegistration() {
        RegistrationFacts facts = facts(
                BEFORE_CLOSE, CLOSES_AT, 2, false);

        assertForAll(facts, RegistrationDecision.allow());
    }

    @Test
    void rejectsNullSnapshot() {
        assertForAll(
                null,
                RegistrationDecision.deny(
                        RejectionReason.INVALID_INPUT));
    }

    @Test
    void rejectsBlankParticipantId() {
        RegistrationFacts facts = new RegistrationFacts(
                " ", "workshop-1", BEFORE_CLOSE,
                CLOSES_AT, 2, false);

        assertForAll(
                facts,
                RegistrationDecision.deny(
                        RejectionReason.INVALID_INPUT));
    }

    @Test
    void rejectsMissingTime() {
        RegistrationFacts facts = new RegistrationFacts(
                "participant-1", "workshop-1", null,
                CLOSES_AT, 2, false);

        assertForAll(
                facts,
                RegistrationDecision.deny(
                        RejectionReason.INVALID_INPUT));
    }

    @Test
    void distinguishesNegativeSeatsFromFullWorkshop() {
        assertForAll(
                facts(BEFORE_CLOSE, CLOSES_AT, -1, false),
                RegistrationDecision.deny(
                        RejectionReason.INVALID_STATE));

        assertForAll(
                facts(BEFORE_CLOSE, CLOSES_AT, 0, false),
                RegistrationDecision.deny(
                        RejectionReason.WORKSHOP_FULL));
    }

    @Test
    void closesRegistrationAtTheExactDeadline() {
        assertForAll(
                facts(CLOSES_AT, CLOSES_AT, 2, false),
                RegistrationDecision.deny(
                        RejectionReason.REGISTRATION_CLOSED));
    }

    @Test
    void closedReasonTakesPrecedenceOverFullReason() {
        assertForAll(
                facts(CLOSES_AT, CLOSES_AT, 0, false),
                RegistrationDecision.deny(
                        RejectionReason.REGISTRATION_CLOSED));
    }

    @Test
    void fullReasonTakesPrecedenceOverAlreadyRegistered() {
        assertForAll(
                facts(BEFORE_CLOSE, CLOSES_AT, 0, true),
                RegistrationDecision.deny(
                        RejectionReason.WORKSHOP_FULL));
    }

    @Test
    void rejectsAlreadyRegisteredParticipantWhenSeatExists() {
        assertForAll(
                facts(BEFORE_CLOSE, CLOSES_AT, 2, true),
                RegistrationDecision.deny(
                        RejectionReason.ALREADY_REGISTERED));
    }

    private void assertForAll(
            RegistrationFacts facts,
            RegistrationDecision expected) {
        for (RegistrationPolicy policy : policies) {
            assertEquals(
                    expected,
                    policy.evaluate(facts),
                    policy.getClass().getSimpleName());
        }
    }

    private static RegistrationFacts facts(
            Instant now,
            Instant closesAt,
            int remainingSeats,
            boolean alreadyRegistered) {
        return new RegistrationFacts(
                "participant-1",
                "workshop-1",
                now,
                closesAt,
                remainingSeats,
                alreadyRegistered);
    }
}
```

This test suite checks **independent expected outcomes** for both policies. This is the crucial point: if you only write a test asserting that A equals B, two implementations with the same bug would still pass.

In a real project, contract tests can be structured using JUnit 5 `@TestFactory`, a test interface, or parameterized tests. Which organization fits best depends on the number of implementations and the project's testing conventions; this exercise prioritizes simple readability.

### 5.3. Output Parity Checks Do Not Replace Contract Tests

We can add a direct comparison test:

```java
@Test
void bothImplementationsAgreeForRepresentativeInputs() {
    RegistrationPolicy direct = new DirectRegistrationPolicy();
    RegistrationPolicy ordered = new OrderedRuleRegistrationPolicy();

    List<RegistrationFacts> examples = List.of(
            facts(BEFORE_CLOSE, CLOSES_AT, 2, false),
            facts(CLOSES_AT, CLOSES_AT, 0, false),
            facts(BEFORE_CLOSE, CLOSES_AT, 0, true),
            facts(BEFORE_CLOSE, CLOSES_AT, -1, false)
    );

    for (RegistrationFacts example : examples) {
        assertEquals(
                direct.evaluate(example),
                ordered.evaluate(example));
    }
}
```

This test is useful for detecting discrepancies between the two versions on selected cases. However, it does not replace the explicit expectation tests in the previous section. If both implementations wrongly returned `WORKSHOP_FULL` instead of `REGISTRATION_CLOSED`, the parity test would still stay green.

## 6. Comparing Across Quality Dimensions

Both implementations can satisfy the contract. Choosing between them depends on rule scale, change frequency, extensibility needs, and team familiarity.

| Criterion | Approach A – Sequential Conditions | Approach B – Rule List |
| --- | --- | --- |
| **Reading control flow** | Very direct; read top to bottom | Must understand rule, predicate, list, and loop |
| **Precedence visibility** | Expressed directly in the branches | Depends on element order in the list |
| **Adding a fixed rule** | Add one guard clause | Add one `Rule` to the list |
| **Rule reuse** | Requires extracting a method or separate policy | Predicates can be passed/reused, but dependencies must be managed |
| **Null checks** | Relationships between guards are easy to see | Later rules depend on earlier rules filtering invalid input |
| **Debugging** | Simple breakpoints per branch | Must step into predicates and iteration order |
| **Runtime overhead** | Fewer supporting structures | Loop, predicates, and indirection; usually tiny, measure if hot |
| **Configurability** | Not a primary goal | Can fit if the rule list genuinely needs configuration-driven changes |
| **Overengineering risk** | Low for a small rule count | Higher if the list is just a wrapper around a few `if`s |
| **Risk of rule-order mistakes** | Can happen when reordering code | Can happen when moving/adding list elements |

### 6.1. Readability: How Much Must the Reader Keep in Mind?

In Approach A, a newcomer can trace all six branches right inside one method. Conditions and rejection reasons sit next to each other.

In Approach B, the conditions live in a list while the execution mechanism lives in a loop. This can be easy to extend, but the reader must know the "first match wins" rule and ensure rules have no side effects.

If the number of rules is small and fixed, B's abstraction may add concepts without reducing business complexity. If the rule list is managed as an explicitly configured policy pipeline, B can make that structure clearer.

### 6.2. Maintainability: Is Adding a Rule Easy and Safe?

Suppose a new requirement states that suspended participants cannot register. Both approaches can accommodate the rule.

With A, add a guard clause at the proper precedence position. With B, add a `Rule` at the proper position in the list. Neither approach automatically answers **whether the new rule takes precedence before or after existing rules**. That must come from the contract and tests.

If the team frequently adds or removes rules via configuration, plugins, or independent modules, B can provide an intentional extension point. Even then, extra controls are needed: who can register rules, which rules are allowed to run, how order is determined, how errors are handled, and how execution is observed.

### 6.3. Reliability: Are Error Conditions and Ordering Protected?

Both A and B short-circuit: once the first rejection condition matches, subsequent conditions are not evaluated.

With B, if a predicate has side effects or hidden order dependencies, reordering rules can change behavior. Therefore, predicates should be **pure**: do not write data, emit events, mutate the snapshot, or depend on the internal system clock. The `now` timestamp is passed in via the snapshot so results remain reproducible.

Both implementations must also check for null before accessing other fields. B depends more visibly on the first rule, so list ordering must be protected by tests.

### 6.4. Testability: Are Tests Easy to Read and Maintain?

Both approaches implement the same interface, so they can share contract tests. That is an advantage of defining the contract before comparing implementations.

With B, you may also need tests for:

- Non-empty rule list and its intended order.
- Pure predicates without side effects.
- Inserting a new rule at the right position.
- No duplicate or conflicting configured rules.

With A, tests focus on branches and precedence order. There is no need to separately test a list structure that does not exist.

### 6.5. Performance: Do Not Guess From Appearance

With six rules, both approaches perform only a small number of checks. Any runtime difference is likely negligible compared to the cost of reading the database to build the snapshot.

Do not pick A just because it has fewer abstractions and claim it is significantly faster; likewise, do not pick B claiming lambdas are "more optimal." If the policy sits on an ultra-hot execution path, benchmark with a representative workload and measure end-to-end cost. Unless performance is proven to be an issue, readability and modifiability are usually more important decision criteria.

## 7. Both Implementations Can Be Right, Fitting Different Contexts

### 7.1. Current Context: Six Fixed Rules, Team Values Easy Reading

Assumptions:

- The rule set is small and already well-defined.
- Only the team owning the module modifies the code.
- No need to load rules from configuration or plugins.
- Precedence is a critical part of the contract.
- The policy runs after the snapshot has already been built.
- There are no special performance measurement requirements.

In this context, **Approach A is usually the more understandable default choice**. It expresses the logic directly with guard clauses without needing a rule framework. Approach B remains valid if the team finds a rule list clearer, though its extensibility benefit may not justify the indirection.

### 7.2. Changing Context: Rules Configured Per Program

Suppose the platform expands so multiple workshop programs add custom rules while keeping a set of shared rules. Rules are registered in an ordered pipeline with clear ownership.

In that case, Approach B or a strongly typed policy pipeline design may fit better. However, you should not simply pull arbitrary `Predicate` expressions from a config file. Configuration should generally only select **predefined, code-controlled rules**, with explicit ordering, versioning, and scope.

Conceptual configuration example:

```yaml
registrationRules:
  - INVALID_INPUT
  - INVALID_STATE
  - REGISTRATION_CLOSED
  - WORKSHOP_FULL
  - ALREADY_REGISTERED
```

This is a conceptual configuration example, not a recommendation to let users write arbitrary code expressions. If the rule list is configurable, the application must reject invalid rules, detect duplicates, define behavior when mandatory rules are missing, and validate ordering at startup.

### 7.3. When All Rejection Reasons Must Be Returned

The current contract specifies the **first matching reason**. If the product wants to display multiple reasons at once—such as "registration closed" and "workshop full"—both implementations must change their contract.

A can accumulate results across conditions. B can iterate through the entire list instead of stopping at the first match. But you must decide:

- Should all errors be returned or only actionable ones?
- Is there a display order?
- Should input errors block evaluation of business rules?
- How is a rule that cannot run due to missing data represented?
- Do system errors need to be distinguished from business rejection reasons?

This is a requirement change, not an automatic reason to choose B.

## 8. Crucial Boundary: Eligibility Evaluation Is Not Seat Reservation

The two policies above only accept a snapshot. Suppose the snapshot reports one seat remaining:

1. Request A reads `remainingSeats = 1`.
2. Request B also reads `remainingSeats = 1`.
3. Both A and B receive `accepted=true`.
4. If both write the registration without atomic protection, the system can admit two participants into one seat.

This is a defect at the **execution and concurrency boundary**, not a difference between two ways of writing conditions.

A conditional database operation can be part of the solution:

```sql
UPDATE workshops
SET remaining_seats = remaining_seats - 1
WHERE id = ?
  AND remaining_seats > 0;
```

The application must check the affected row count. If it is 0, no seat could be reserved at execution time. Inserting the participant's registration must happen within an appropriate transaction and have a unique constraint on `(workshop_id, participant_id)` to prevent duplicate registrations under contention. If the subsequent operation fails, the transaction must roll back the seat decrement.

This is only an **illustrative snippet**, not a complete transaction design for every database. Details of locking, isolation, retries, and duplicate handling depend on the database engine and the application's write model.

What a reviewer must recognize:

- Both policies can be correct with respect to their input snapshot.
- A snapshot can become stale immediately after being read.
- An eligibility decision does not replace an atomic reservation operation.
- Unit tests on the policy do not prove the system cannot oversell.
- Integration/concurrency tests at the database boundary are needed if this guarantee is required.

## 9. Practice Exercise: Self-Review Before Checking the Hints

Take time to evaluate both implementations in Sections 3 and 4 yourself. Do not read the hints before recording your own observations.

### Task A — Check Equivalence

For each rule in Section 1's requirements, mark:

- Does Approach A implement it?
- Does Approach B implement it?
- Is there an ordering dependency?
- Which test case proves the result?

Pay particular attention to T2, T5, T6, T10, and T11. These cases easily surface differences in null safety, anomalous data, and precedence.

### Task B — Code Quality Review

Write at least three review comments for each implementation:

1. One comment on readability.
2. One comment on modifiability.
3. One comment on reliability or testability.

Each comment must follow this structure:

- **Observation:** Which line of code or structure stands out?
- **Risk/Impact:** What could be confusing, wrong, or costly?
- **Suggestion:** What concrete action can be taken?
- **Condition:** Does the suggestion fit the current requirements?

Avoid comments like "B is better because it is more modern" or "A is bad because it has many ifs." Point to concrete evidence and context.

### Task C — Choose an Option by Context

Choose A or B for each scenario and explain why:

1. Six fixed rules that rarely change; the team wants code easy to debug.
2. Many rules defined across modules, registered in a controlled order.
3. Rules entered directly by end users as expressions.
4. Must return all rejection reasons, not just the first one.
5. Policy sits on the hot path of a high-throughput service without benchmarks yet.

There is no single answer for every case. A strong choice clearly states **assumptions, risks, and missing evidence**.

### Task D — Add a New Rule

New requirement: participants with status `SUSPENDED` cannot register, with reason `PARTICIPANT_SUSPENDED`.

Do the following:

1. Add the appropriate field or information to the snapshot.
2. Determine whether this rule comes before or after `REGISTRATION_CLOSED`.
3. Update both implementations.
4. Add a test for the suspended-only case.
5. Add a test when the participant is suspended and the workshop is closed to protect precedence.
6. Check whether call sites constructing `RegistrationFacts` need updating.

Do not pick the order arbitrarily if the requirement is unspecified. State the question the business owner needs to answer.

### Task E — Review the Execution Boundary

Suppose the service calls `policy.evaluate(facts)` and then `registrationRepository.insert(...)`. Two concurrent requests can use the same snapshot. Describe:

- Which invariants can be broken?
- Which checks must happen inside the transaction?
- Which data constraints can prevent duplicate registrations?
- Which tests must run beyond policy unit tests?

## 10. Grading Rubric: Evidence-Based Evaluation

The suggested total score is **20 points**. This rubric is for self-assessment or peer review, not an absolute metric for every system.

| Criterion | Max Points | Required Evidence |
| --- | ---: | --- |
| **Contract correctness** | 5 | Thoroughly verifies rules, nulls, closing boundary, and precedence |
| **Test quality** | 4 | Independent expected results, boundary values, invalid state, and multi-condition cases |
| **Readability** | 3 | Explains control flow, naming, and level of indirection |
| **Maintainability** | 3 | Evaluates cost of adding/editing rules, blast radius, and order control |
| **Reliability and boundaries** | 3 | Identifies snapshot/concurrency risks and limits of a pure policy |
| **Selection rationale** | 2 | States context, trade-offs, and conditions that would flip the choice |

### 10.1. Interpreting Score Levels

- **0 points:** No evidence or conclusions contradict the requirements.
- **About half credit:** Identifies issues but explanations are vague, lacking tests or context.
- **Full credit:** Specific, verifiable reasoning, separates known facts from assumptions, and states limitations.

An answer choosing A can earn full marks; an answer choosing B can too if its reasoning fits the context. **Do not grade based on matching the reference choice**, but on the quality of analysis.

## 11. Reference Hints and Sample Reasoning

Use this section to compare after completing your own work. It is not the only valid answer; if additional context changes, the conclusion may change too.

### 11.1. Are the Two Implementations Equivalent?

Under the given contract, both A and B:

- Reject null snapshots and missing required fields.
- Distinguish negative seat counts from 0 seats.
- Close registration at the exact moment `now == registrationClosesAt`.
- Prioritize closed status over full seats.
- Prioritize full seats over already registered.
- Allow registration when no rejection condition applies.

B has an important dependency: the first rule must catch invalid data before later predicates access fields. Both rely on the `hasRequiredInput` helper, so they share the same input-validation rules.

This conclusion is based on **code inspection and the described contract tests**; it does not mean the two approaches will remain equivalent across future changes. Whenever a rule is added, tests must be updated and precedence re-verified.

### 11.2. Default Choice for the Current Context

With six fixed rules changed only by the owning module's team, Approach A typically has advantages:

- The rejection flow is directly visible.
- Precedence is obvious without understanding a separate rule mechanism.
- Fewer concepts to hold in mind.
- Easy to set breakpoints and debug.
- No need to introduce an abstraction just to hold a few predicates.

Approach B is not wrong. It can be worthwhile if the rule list is genuinely a structure meant to be extended, configured, or composed under an explicit contract. In that case, document ordering, validate configuration, and write dedicated tests for the pipeline.

### 11.3. Acceptable Review Comments

**For A:**

> "The guard clauses follow the precedence order stated in the requirements, so reviewers can read the rejection flow directly. As long as the rule list stays small and fixed, this structure is easy to understand. When adding a new rule, remember to add tests where it matches alongside another rule to protect precedence."

> "This method currently evaluates only a snapshot, so it cannot guarantee seat reservation under concurrent requests. The service needs a conditional update inside a transaction and must check the affected row count."

**For B:**

> "The `RULES` list gives structure to adding rules, but element order determines the returned reason. Keep contract tests for co-occurring conditions and explicitly document the first-match-wins principle."

> "Subsequent predicates rely on the first rule filtering out `null` and missing fields. Keep the input-validation helper at the start of the pipeline and ensure predicates remain pure with no side effects."

### 11.4. Unsubstantiated Review Comments

- "B is better because it uses functional programming." This is a stylistic preference without proven benefit.
- "A is unmaintainable because it has many `if`s." Six guard clauses can be very easy to understand.
- "B is definitely slower." There is no benchmark or impact evidence.
- "A is safer under concurrency." Both only evaluate a snapshot; both need an atomic reservation boundary.
- "The parity test is green so there are no bugs." Both implementations could be wrong together; independent expected results are required.
- "We should use a rule list because we might need plugins later." Future possibility lacks evidence; weigh the abstraction cost right now.

## 12. What to Revisit When Requirements Change

An implementation that fits today is not a permanent commitment. Re-evaluate both options when requirements evolve.

| Requirement Change | What to Revisit |
| --- | --- |
| Add `SUSPENDED` rule | Precedence position, snapshot, both policies, and conflict tests |
| Return multiple rejection reasons | Is short-circuiting still appropriate? |
| Rules per workshop type | Configuration/versioning and how rules are controlled |
| Rules owned by other modules | Plugin contract, dependencies, and registration permissions |
| Rule count grows to dozens | Grouping rules, naming, observability, and tests |
| Requirement to audit rejection reasons | Stable reason codes, data-controlled logging |
| Snapshot assembled from multiple sources | Consistency and snapshot capture timing |
| Concurrent seat reservation | Transaction, conditional update, unique constraint, and retry |
| Timezone or workshop schedule changes | Time source, timezone, and closing boundary rules |
| Performance evaluation needed | Representative benchmarks and end-to-end profiling |

### 12.1. Do Not Let the Policy Read the System Clock Directly

Both implementations receive `now` via `RegistrationFacts`. This is intentional: results do not depend on when the test machine runs.

If the policy calls `Instant.now()` internally, two evaluations with the same input could yield different results across the closing boundary. Passing time in lets tests pinpoint boundary cases accurately and gives callers control over the time source.

If the system has business timezone requirements, you must define whether the closing time is stored as an instant or as a local date/time with a zone. This exercise uses `Instant` to avoid timezone ambiguity in the example.

### 12.2. Do Not Arbitrarily Log the Entire Snapshot

The snapshot contains participant and workshop IDs. If rejection reasons need to be recorded, use the minimum necessary data along with appropriate retention policies and access controls. Do not dump personal or sensitive data into logs merely for debugging convenience.

## 13. Review Checklist When Evaluating Two Implementations

When comparing two implementations of the same requirement, ask in turn:

1. **Are requirements clear and testable?** Are conditions and outcomes defined?
2. **Do both share the same input/output contract?** Data types, nulls, errors, and rejection reasons?
3. **Are boundary values defined?** Before, at, and after the deadline?
4. **Is precedence part of the contract?** Are there cases where multiple conditions match?
5. **Do both implementations match expected outcomes?** Do tests use independent expected values?
6. **Are there hidden assumptions?** Null safety, timezone, snapshot freshness, side effects?
7. **Is control flow easy to follow?** Can a newcomer find why an outcome occurred?
8. **Does the abstraction provide present value?** Does it remove duplication or create a real extension point?
9. **What changes when adding a new rule?** Code, configuration, ordering, and tests?
10. **Is there impure behavior?** Do predicates read the clock, write data, or call services?
11. **Is performance a confirmed constraint?** Are there representative measurements?
12. **Does the execution boundary protect invariants?** Is the policy confused with the reservation operation?
13. **Is test evidence scoped appropriately?** Unit, integration, concurrency, and contract tests?
14. **Does the choice fit team capability and operations?** Can it be debugged, observed, and changed?
15. **What would trigger re-evaluating the choice?** Are review triggers and conditions clear?

## 14. Extension Exercises

### Exercise 1 — Changing Precedence Order

Product requires that if a participant is already registered, `ALREADY_REGISTERED` is always returned even if the workshop is closed or full.

- Update the rule order.
- Modify both A and B.
- Write at least two conflict tests.
- Explain the impact on user-facing messages.

### Exercise 2 — Returning Multiple Reasons

A new requirement asks to return a list of all rejection reasons.

- Design an appropriate result type.
- Consider whether input errors should block remaining rules.
- Update both implementations with matching semantics.
- Test ordering and stability of the reason list.

### Exercise 3 — Per-Program Rules

Each workshop program can add up to three code-reviewed, pre-registered rules.

- Propose a typed interface for a rule.
- Identify who owns ordering and how duplicate rules are checked.
- Set limits on configuration.
- Explain why configuration must not contain arbitrary Java code.

### Exercise 4 — Inconsistent Data

A service reads `remainingSeats` from cache and `alreadyRegistered` from the database. The two values may come from different points in time.

- What risks arise?
- How can a more consistent snapshot be constructed?
- What can a pure policy solve and what can it not solve?
- Which integration tests or operational checks should be added?

### Exercise 5 — Evaluating Performance

A microbenchmark shows B is slightly slower than A, while the database lookup to assemble the snapshot dominates request time.

- Does the difference affect SLAs?
- At what level should benchmarks be run?
- Is it worth sacrificing readability to optimize?
- What evidence is needed before making changes?

## Key Takeaways

**Evaluating two implementations of the same requirement must start with the contract and evidence before comparing structure.** Verify rules, boundary values, precedence, and error paths using independent expected results. Only then weigh readability, maintainability, reliability, testability, and performance in the actual context.

For a small, fixed rule set, sequential guard clauses are usually easy to read and review. An ordered rule list can fit when a pipeline is an intentional part of the design and truly needs extensibility. **There is no universally best option without context**; a good choice satisfies the contract at a reasonable cost to understand, test, and change.

Finally, always distinguish an eligibility decision from a data-mutation operation. A pure policy can return the right answer for a snapshot without guaranteeing a seat remains available under concurrent requests. Good reviews inspect both the code under comparison and the boundary where the system enforces behavior, keeping code **reliable, understandable, and changeable**.
