# Source Code, Tests, and Documentation Serve Different Needs

Suppose a new developer takes over a booking cancellation feature. They read the Java code and see the condition "at least 24 hours before the start time". The test suite has cases for exactly 24 hours and one second before 24 hours. However, the product documentation states "free cancellation before the day of the event". All three sources of information appear to relate to the same feature, yet they **do not answer the same question**; in fact, they are describing different rules.

In the **CODE_QUALITY_FUNDAMENTALS** module, the goal is to understand the properties that make source code **reliable, understandable, and easy to change**. Within the **Documentation** chapter, this lesson clarifies the complementary roles of **source code**, **tests**, and **documentation**. When the development team understands the exact responsibility of each artifact, they can explain the system more clearly, detect discrepancies between intent and implementation earlier, and change the software without forcing users or colleagues to guess.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the questions that source code, tests, and different types of documentation typically answer best.
- Explain why **running code**, **passing tests**, and **published documentation** may not yet mean the system meets the right requirements.
- Express the same business rule using **Java**, **JUnit 5**, and **contract documentation** without pointlessly duplicating every detail.
- Identify which kinds of information belong in comments, API references, READMEs, architecture documentation, ADRs, or runbooks.
- Establish a practice for updating code, tests, and documentation **together** when behavior or contracts change.

## 1. Three Sources of Information, Three Main Purposes

When exploring a system, readers usually ask at least three kinds of questions:

1. **How does the system do it?** You need to look at the source code and the deployed configuration.
2. **What evidence shows that critical behaviors work as expected?** You need to look at tests, test data, assertions, and execution results in an appropriate environment.
3. **What is the system designed to serve, how is it used, and why was this approach chosen?** You need to look at confirmed requirements, contract documentation, user guides, design decisions, and operational documentation.

| Perspective | Source Code | Tests | Documentation |
| --- | --- | --- | --- |
| Strongest question | *How does the program execute?* | *In the tested scenarios, what must happen?* | *What are the purpose, contract, context, and usage?* |
| Typical content | Types, processing flow, algorithms, configuration, integrations | Inputs, expected outputs, errors, invariants, interactions | Business rules, APIs, limits, guides, decisions, diagrams |
| Who usually needs it? | Developers, reviewers, and bug investigators | Developers, QA, CI, reviewers | API consumers, operations, newcomers, product, and maintainers |
| Strengths | Shows the implemented behavior | Provides re-runnable evidence for specific cases | Communicates intent, rationale, and context outside the code |
| Limitations | Does not prove the requirement itself is right; the "why" may be hidden | Does not cover every state or environment | May become outdated or mismatch the actual system |

**The three types do not replace one another.** Readable code does not fully explain decision history. Passing tests do not prove every case is supported. Clear documentation does not automatically make the implementation conform to what was written.

## 2. Source Code Shows Implemented Behavior

The primary job of source code is to **execute behavior**. A Java class with sensible names, data types, and structure tells the reader what is computed, where data flows, which branches reject requests, and which component is responsible.

For example, the product team confirms the following **hypothetical policy** for booking cancellation:

- A booker can cancel **free of charge** if the request is sent **at or before 24 hours** prior to the start time.
- "24 hours" means **24 actual elapsed hours**, not "before the previous day" on a local calendar.
- If the request arrives later than that boundary, the function returns **not eligible for free cancellation**.
- This function only decides **whether the cancellation is eligible to be free**; it does not directly cancel the booking, issue a refund, or write to the database.

A readable Java 17 implementation:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class FreeCancellationPolicy {
    private static final Duration REQUIRED_NOTICE = Duration.ofHours(24);

    private FreeCancellationPolicy() {
    }

    public static boolean isEligible(
            Instant startsAt,
            Instant cancellationRequestedAt) {
        Objects.requireNonNull(startsAt, "startsAt");
        Objects.requireNonNull(
            cancellationRequestedAt, "cancellationRequestedAt"
        );

        Duration notice = Duration.between(
            cancellationRequestedAt,
            startsAt
        );
        return notice.compareTo(REQUIRED_NOTICE) >= 0;
    }
}
~~~

Looking at the code, the reader knows that:

- The inputs use `Instant`, meaning two absolute points in time.
- The rule compares a `Duration` against 24 hours.
- The `>= 0` condition after comparison allows the **exact 24-hour** case.
- The function does not access the system clock, a repository, or external resources; given the same valid inputs, it produces the same result.
- `null` is rejected instead of being implicitly interpreted as "now" or "no deadline".

However, **the code does not answer why 24 hours was chosen** instead of 12 or 48 hours; who decided the policy; which booking types the policy applies to; or whether special customer cases have exceptions. That information belongs to **business contracts and decisions**.

### Meaningful Names Are Better Than Comments Repeating Statements

A comment such as:

~~~java
// Compare notice with REQUIRED_NOTICE.
return notice.compareTo(REQUIRED_NOTICE) >= 0;
~~~

helps very little because it merely restates Java in prose. If there is a non-obvious point worth recording, a comment can explain the **reason**:

~~~java
// The policy requires 24 actual elapsed hours rather than using local
// calendar days as the boundary; therefore Instant and Duration are used.
~~~

Reasons with long-term value should still be recorded in policy documentation or an appropriate decision record, because they may relate to multiple pieces of code and multiple readers beyond developers.

## 3. Tests Illustrate and Verify the Contract

Useful tests do more than just run a method; they must compare the **actual result** against an **expected result derived independently from the rule**.

With a fixed start time of `2026-12-01T15:00:00Z`, the key scenarios include:

| Cancellation Request Time (UTC) | Time Before Start | Eligible for Free Cancellation? |
| --- | --- | --- |
| 2026-11-30 14:59:59 | 24 hours 1 second | Yes |
| 2026-11-30 15:00:00 | Exactly 24 hours | Yes |
| 2026-11-30 15:00:01 | 23 hours 59 minutes 59 seconds | No |
| 2026-12-01 15:00:00 | Exact start time | No |

JUnit 5 tests:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class FreeCancellationPolicyTest {
    private static final Instant STARTS_AT =
        Instant.parse("2026-12-01T15:00:00Z");

    @ParameterizedTest
    @CsvSource({
        "2026-11-30T14:59:59Z, true",
        "2026-11-30T15:00:00Z, true",
        "2026-11-30T15:00:01Z, false",
        "2026-12-01T15:00:00Z, false"
    })
    void followsFreeCancellationBoundary(
            String requestedAtText,
            boolean expected) {
        boolean actual = FreeCancellationPolicy.isEligible(
            STARTS_AT,
            Instant.parse(requestedAtText)
        );
        assertEquals(expected, actual);
    }

    @Test
    void rejectsMissingTime() {
        assertThrows(
            NullPointerException.class,
            () -> FreeCancellationPolicy.isEligible(STARTS_AT, null)
        );
    }
}
~~~

This test suite clearly states **which scenarios were tested** and the expected outcome for each scenario. It is very useful when someone changes `>=` to `>` or misunderstands the 24-hour boundary.

However, tests also have limitations:

- If both the code and the tests use 24 hours while the real policy has changed to 12 hours, the tests may still pass while the behavior no longer meets requirements.
- If the application passes a local timezone timestamp into `Instant` by mistake, unit tests of the pure function will not automatically detect the conversion bug at the integration layer.
- If actual cancellation requires ownership verification or an atomic database update, this test suite has not verified those behaviors.
- High line coverage does not prove that every business scenario, integration bug, or risk has been tested.

**Tests are scoped evidence**, not an executable copy of all product information.

## 4. Documentation Describes Contract Meaning and Usage

API consumers or business owners should not have to read a `Duration.between(...)` expression to guess the policy. A contract documentation excerpt can state:

> **Free Cancellation Eligibility:** The cancellation request must be recorded at least **24 actual elapsed hours** before the booking start time. A request arriving right on the 24-hour boundary is still eligible; a request arriving after the boundary is not eligible for free cancellation. This rule only determines free eligibility and does not perform the cancellation or refund. Both timestamps are represented as `Instant`.

This paragraph helps callers understand the **semantics**, scope, and boundary conditions without looking into the code. It also gives reviewers a clear criterion to compare against the implementation and tests.

### Three Layers of Documentation to Distinguish

| Documentation Type | Question to Answer | Appropriate Content |
| --- | --- | --- |
| **Contract / API reference** | How to call it, what is returned, which errors, what guarantees? | Parameters, units, preconditions, results, errors, valid examples |
| **Design / decision documentation** | Why were the current rules and structure chosen? | Context, options considered, trade-offs, decision, consequences |
| **Usage / operational documentation** | How to install, configure, deploy, and troubleshoot? | Environment prerequisites, run commands, flow diagrams, monitoring, rollback |

Each type serves different readers and moments. An API integrator may need to know that `null` is rejected; a design reviewer needs to know why absolute timestamps are used; an on-call operator needs to know how to spot timezone conversion errors from input data.

**Effective documentation does not need to repeat every Java statement.** It should supplement what readers cannot reliably infer from the code.

## 5. An API Reference Example Sufficient for Correct Use

If `FreeCancellationPolicy` is published as a Java library, a brief description for callers could look like this:

| Component | Contract |
| --- | --- |
| Method | `FreeCancellationPolicy.isEligible(startsAt, cancellationRequestedAt)` |
| `startsAt` | Booking start time, type `Instant`, required |
| `cancellationRequestedAt` | Time the system records the cancellation request, type `Instant`, required |
| Result `true` | Distance to start time is **at least 24 hours** |
| Result `false` | Distance to start time is **less than 24 hours**, including requests arriving after start time |
| `null` input | Rejected with `NullPointerException` in the illustrative implementation |
| Side effects | Does not modify data, does not cancel bookings, does not call external systems |
| Scope limits | Does not decide cancellation authorization, actual fees charged, refunds, or exception policies |

To avoid misunderstandings, documentation should distinguish **eligibility for free cancellation** from **authorization to cancel**. Someone may not qualify for free cancellation yet still be allowed to cancel with a fee; another person may meet the time condition yet lack permission to act on that booking. Two different decisions should not be merged into a single Boolean with ambiguous meaning.

### A Sufficient Javadoc Example

~~~java
/**
 * Determines free cancellation eligibility based on notice duration.
 *
 * <p>The cancellation request must arrive at or before 24 actual elapsed
 * hours prior to the start time. This method does not perform the cancellation.
 *
 * @param startsAt the booking start time as an Instant
 * @param cancellationRequestedAt the time the cancellation request is recorded
 * @return true if the notice duration is at least 24 hours
 * @throws NullPointerException if either parameter is null
 */
public static boolean isEligible(
        Instant startsAt,
        Instant cancellationRequestedAt) {
    // Implementation matches the previous example.
}
~~~

This is an **illustration of Javadoc content**, not a second method to copy into the same class. The documentation focuses on **guarantees**, rather than mentioning that the function uses `compareTo`. In a library with a public API, documentation at the declaration site is a key lookup point; if longer guides or architectural decisions are needed, link to external documentation.

## 6. Design Decisions Preserve the "Why"

Source code and tests typically express **what**, but do not fully preserve **why**. For instance, choosing "24 actual elapsed hours" instead of "one day before the start date" can involve policy, fairness across timezones, and avoiding ambiguity during daylight saving time transitions.

An **Architecture Decision Record (ADR)** or short decision record can be structured as:

~~~text
Decision: Use 24 actual elapsed hours for free cancellation eligibility
Status: Agreed (illustrative example)
Context:
  Customers book appointments across multiple timezones.
  "The day before" is easily interpreted differently across timezone/calendar shifts.
Decision:
  Compare Instant values with Duration.ofHours(24).
  The exact 24-hour boundary remains eligible.
Options considered:
  - Compare by the local calendar date of the venue
  - Use a fixed 24 actual elapsed hours duration
Consequences:
  - Clear boundary rule, easy to test.
  - Requires converting timestamps properly from the user interface.
Confirmation source:
  Policy owner and related requirements version.
~~~

A record must reflect a **decision that was actually approved**; the excerpt above only illustrates the format. Never turn an existing implementation detail into a "business decision" without an authoritative source.

ADRs are useful when multiple options are technically viable. If later someone wants to change to "before 18:00 local time on the previous day", maintainers will understand why the difference exists and which places need to be re-evaluated.

## 7. READMEs and Runbooks Serve Different Audiences

A module **README** should generally answer: what this component is, its scope of responsibility, runtime prerequisites, how to build/test, main entry points, and where to find detailed documentation. Newcomers can use it as a **navigation map**, not a copy of every class.

Example README structure:

~~~markdown
# Cancellation Policy

## Scope
Computes free cancellation eligibility based on the 24-hour mark; does not issue refunds.

## Requirements
JDK matching the version confirmed by the project.

## Verification
Run the policy tests using the project's standard command.

## Contract
See the API reference and boundary scenarios.

## Decisions
See the decision record on how "24 hours" is interpreted.
~~~

Do not fill in an **unverified** Gradle or Maven command, environment variable, or deployment path. Wrong commands or missing prerequisites can cause a README to harm newcomers rather than help them.

**Runbooks** serve on-call operators or incident responders. If an actual cancellation service exists, a runbook might record signs of timezone errors, how to distinguish client-sent request timestamps from server-recorded timestamps, which logs/correlation IDs to inspect, who to contact, and how to recover safely. These are deployment-architecture-dependent operations that cannot be fully inferred from the `isEligible` method.

A crucial factor is the **target audience**. API references must be useful to library callers; READMEs help people getting started; ADRs help people changing designs; runbooks help people troubleshooting the system during incidents. The same piece of information can be linked across documents rather than duplicated in full.

## 8. When the Three Sources Conflict, Which One Do You Trust?

You cannot mechanically apply a rule like "code is always right", "tests are always right", or "docs are always right".

Suppose the code checks 24 hours, the tests also expect 24 hours, but a recently approved policy document specifies 12 hours. Code and tests agree with each other, yet they may **both be wrong against the new requirement**.

Conversely, if the documentation has not yet been updated after an approved policy change, readers of the docs might be relying on an old version; you should not rush to change code to match outdated docs.

Resolution process:

1. **Determine the version and effective date.** Which release runs this code, which commit do the tests belong to, and from what date does the documentation apply?
2. **Distinguish current state from requirement.** Code shows what the system currently does; approved documentation states what is promised; tests represent chosen verification cases.
3. **Find the authoritative decision source.** Cross-check with the business owner, API contract, design decision, or confirmed requirements.
4. **Classify the discrepancy.** Implementation bug, wrong test expectation, outdated documentation, intentional policy change, or unclear requirement.
5. **Synchronize with verification.** Update the parts needing fixes, add regression cases, and document the scope of impact.

### Example Matrix

| Code | Tests | Docs | What to Do? |
| --- | --- | --- | --- |
| 24 hours | 24 hours | 24 hours | Still need to confirm this remains the active policy |
| 24 hours | 24 hours | 12 hours | Check effective date and approval; both code and tests may need changes |
| 12 hours | 24 hours | 12 hours | Tests may be outdated; verify before changing expected values |
| 24 hours | 12 hours | 12 hours | Code may not meet requirements yet; fix and run regression tests |
| 12 hours | 12 hours | 24 hours | Docs may be un-updated; check the source and release version |

**Consistency is necessary but not sufficient**: three sources all describing the same wrong behavior can still create a false sense of security.

## 9. Which Docs Should Live Near Code, and Which Need Separation?

A useful principle is to place information where **those who need it are most likely to find and maintain it**.

| Content | Usually Suitable Location | Reason |
| --- | --- | --- |
| Public method contract | Javadoc, API reference, or linked contract diagram | Close to the signature and API users |
| Explaining why a non-obvious condition exists | Short comment + decision link if needed | Helps someone reading that exact code block |
| Business rules spanning multiple classes | Requirements/policy docs with a clear owner | Avoids mixing into a single class or test |
| Specific verified scenarios | Well-named tests, test data, CI reports | Executable, aids change reviews |
| How to run the project and find entry points | README / developer guide | Geared toward newcomers and maintainers |
| Rationale for architecture or protocol choice | ADR / design doc | Captures context and trade-offs |
| How to investigate and recover from incidents | Runbook / operational docs | Matches operational needs at deployment time |
| Changes affecting users or integrators | Changelog / release notes / migration guide | Helps external consumers adjust usage |

You do not need to create every type of documentation for a small library. Choose documentation based on **system complexity, risk, audience, and pace of change**. A short README, an understandable test suite, and accurate Javadoc may suffice for a simple API; a payment service with many integrations may need separate ADRs and runbooks.

## 10. Avoid Information Duplication That Causes Docs to Rot Quickly

Copying the entire rule across READMEs, wikis, comments, API docs, deployment notes, and tests using varied phrasing creates synchronization overhead. When a policy changes from 24 hours to 12 hours, every copy becomes a place that can be forgotten.

The solution is not deleting every overlapping description. **Some intentional repetition** remains necessary:

- Tests must contain explicit, independent expected values, even though the same business rule is explained in documentation.
- API references need enough content for callers to understand the contract without being forced to read an ADR.
- Comments near code can help explain a special decision even when longer documentation exists.

What to avoid is **multiple sources all claiming to be the sole authority defining a policy** without links, versions, or owners.

A practical organization approach:

~~~text
Confirmed Requirement / Policy
          |
          +----> API reference: guarantees for callers
          |
          +----> Source code: behavior implementation
          |
          +----> Tests: examples and invariants to verify
          |
          +----> ADR: rationale and trade-offs of technical choices
~~~

Links, requirement IDs, policy names, or document paths must be stable enough for readers to **trace**. File names and structures can change, so prefer a reference management mechanism suited to the project rather than relying on an unmaintained path string.

### Examples of Auto-Generated Docs and Executable Docs

If the project can generate API references from signatures, annotations, or schemas, leverage it to avoid hand-writing multiple parameter lists. However, generated docs are only accurate within **the data described in the generation source**; they do not infer business rationale or undeclared exceptions.

Code examples in documentation can be included in compilation checks or smoke tests if the build system supports it. That catches examples using renamed APIs. Still, **an example compiling successfully does not prove the surrounding business description remains accurate**.

## 11. When a Rule Changes: What Must Be Updated?

Suppose the business team decides to change the free cancellation threshold from **24 hours** to **12 hours**, with a confirmed effective date. This is not just changing one constant in Java.

A change checklist:

1. **Confirm the new policy:** 12 actual elapsed hours or 12 hours under another convention? Is the exact boundary still free? Does it apply to existing bookings or only newly created ones?
2. **Update the code:** change the threshold value in the responsible component and ensure no other place computes a separate threshold.
3. **Update tests:** add cases before, at, and after 12 hours; keep a case showing 24 hours is now eligible but no longer the boundary. Separate old-policy tests if the system must still support bookings created before the effective date.
4. **Update contract documentation:** describe the new threshold, scope, units, boundary rules, and errors.
5. **Update decisions and history:** record context, approver, and consequences of the change; do not silently rewrite ADR history without leaving a trace.
6. **Update user/operational docs:** if APIs, UI, operations, or exception handling are affected, fix related guides.
7. **Assess compatibility and rollout:** existing bookings, older client apps, caches, parallel versions, and effective dates may require a transition plan.
8. **Run checks at appropriate levels:** policy unit tests, cancellation flow integration tests, and UI display checks if the application has a UI.

During code review, inspect a change through the lens of **behavior, evidence, and explainability**. A PR that updates code while forgetting tests or documentation may be incomplete; a PR that updates only documentation when the actual system does not yet support the described behavior is equally misleading.

## 12. Checking the Quality of Each Information Type

A short set of questions helps evaluate quality:

| Source | Inspection Questions | Signs Needing Improvement |
| --- | --- | --- |
| **Source Code** | Do names/types express intent, are dependencies clear, where are behavior boundaries? | Many "magic numbers", duplicated logic, meaning hidden in flags |
| **Tests** | Which requirement do expected values come from, are boundary and failure cases covered, are they reliably repeatable? | Tests call functions without asserting, expected values copy the algorithm |
| **Contract Docs** | Can callers use it correctly without guessing units, errors, or scope? | Ambiguity about time, invalid data, and side effects |
| **Design Docs** | Are context, options, rationale, and consequences clearly stated? | Only describes current structure, omits why |
| **Operational Docs** | Can it be followed, verified, and recovered safely? | Outdated commands, missing environment prerequisites, unclear owner |

A long document that fails to answer key questions can be worth less than a short, accurate table. Similarly, tests with many assertions that check the wrong business expectation do not constitute strong evidence.

## 13. Case Study Exercise

You take over a payment reminder notification system. Three sources of information exist:

- **Source code:** sends a reminder when **at or less than 48 hours** remain before the payment due date.
- **Tests:** verify cases with 24 hours and 1 hour remaining send a reminder; there is no case for exactly 48 hours.
- **Documentation:** states "the notification is sent one day before the due date".

**Question A.** Can you conclude the code is wrong solely because the documentation says "one day before"? Why?

**Question B.** Which pieces of information need confirmation before making edits?

**Question C.** If the final confirmed policy is "send only once when entering the 24-hour window before the due date", what must code, tests, and documentation each address?

### Suggested Answers

**A.** Not yet. The documentation could be outdated or overly vague; the code might also mismatch the real policy. You must cross-check the **active authoritative requirement**, applicable scope, and deployed version.

**B.** Clarify what "one day" means: 24 actual elapsed hours or calendar day; a single notification or repeated reminders; calculated in server time or user timezone; how the exact 24-hour/48-hour boundary is handled; whether notifications already scheduled before the policy change need updating.

**C.** **Source code** must implement the "once" policy and 24-hour threshold accurately, including an appropriate tracking or idempotency mechanism so re-running the job does not send duplicates. **Tests** need cases before/at/after the threshold, verification against duplicate sends on re-run, and controllable time sources. **Documentation** must accurately describe the 24-hour mark, time interpretation, scope, and send-once behavior, and record any effective decisions or changes as needed.

## Takeaways

**Source code, tests, and documentation are three complementary forms of knowledge.** Code shows implemented behavior; tests provide evidence for checked scenarios; documentation communicates contracts, purpose, context, and usage or operations. No single source can independently prove the entire system is correct, reliable, and maintainable.

When changing software, trace from **confirmed requirement → documented contract → implementation → verification**, then update the affected information sources. The goal is not producing the most documentation, but helping each person **find the right information, understand the exact meaning, and have reliable enough evidence to keep evolving the system**.
