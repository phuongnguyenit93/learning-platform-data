# Criticality and Consequences When Code Fails

Code is considered high quality when it meets requirements **in its actual usage context** and can be changed safely. Therefore, when evaluating a bug, the question is not just “is the code wrong?” but also **“if the code fails, who is affected and how severe is the damage?”**

The same rounding bug might cause an internal chart to look slightly off, or it might cause the system to miscalculate refund amounts for thousands of customers. The criticality of code depends on the consequences when it behaves incorrectly.

This lesson helps you assess the severity of a bug, identify areas of code that need stronger protection, and allocate testing, review, and monitoring effort appropriately.

## 1. Distinguishing Criticality, Severity, and Risk

Three related but distinct concepts:

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Function criticality** | How important is this function to the operation of the system? | User authentication determines who is allowed to use the system. |
| **Bug severity / impact** | If a failure occurs, how large are the consequences? | Being able to read another user's account data is a severe consequence. |
| **Risk** | How do the likelihood of an incident and its consequences combine? | A complex authorization rule that changes frequently and lacks tests carries significant risk. |

A simple mental model can be used:

> **Risk ≈ likelihood of incident × severity of consequences when it occurs.**

This is a way to **guide decisions**, not a formula that accurately measures every type of harm. Personal data leaks, impacts on human safety, or violations of legal obligations cannot always be converted into a single score or monetary cost. A very rare incident that cannot be undone may still require strict controls.

**Note:** A bug that is hard to fix is not necessarily severe; a one-line bug can cause massive consequences. Fix priority also depends on the affected scope, detectability, recovery options, and product commitments.

## 2. What Forms Do Consequences Take When Code Fails?

When evaluating code, consider at least six dimensions of consequence:

| Consequence dimension | Bug example | What to consider |
| --- | --- | --- |
| **Business correctness** | Wrong discount applied to an order; tax undercalculated. | Does the result alter money, entitlements, or user decisions? |
| **Data and integrity** | Wrong order status updated; data overwritten. | Can the pre-bug state be accurately restored? |
| **Security and privacy** | Returning User A's data to User B. | Who can view or modify information without authorization? Can exposed data be retracted? |
| **Availability and reliability** | A bug halts the checkout flow. | How many users are disrupted, and for how long? |
| **Safety and compliance** | Bypassing safety limits or storing data beyond permitted scope. | Does it cause danger or violate regulations or contractual obligations? |
| **Reputation and operational cost** | Duplicate transactions, wrong notifications sent, manual reconciliation required. | How much effort is needed to detect, fix, and explain the incident? |

Consequences also depend on the **blast radius**. A bug affecting only a personal draft differs significantly from a bug in a shared library used by hundreds of services. **Time to detection** matters too: discrepancies caught within seconds are easier to control than discrepancies silently accumulating over months.

## 3. Same Bug, Different Consequences by Context

Suppose a currency rounding function is off by one unit in certain edge cases.

- **Context A — internal preview:** Illustrative numbers on a staging UI are off by one unit and are not used for decision-making. Direct consequences may be small.
- **Context B — official invoices:** The same result is used to issue invoices or calculate refunds across many orders. Discrepancies can multiply, causing complaints and forcing reconciliation.
- **Context C — transaction limit:** The result is used to check whether a transaction exceeds a limit. A boundary bug could allow a transaction that should have been rejected.

The difference does not lie in the line count or apparent complexity of the function. It lies in **who uses the result, what the result decides, how often it repeats, and whether the consequences can be repaired**.

Even a “UI-only” bug is not automatically minor: if a public interface displays a wrong price or misleading information that drives a customer's purchase decision, the impact can be major. Always trace the actual data flow and decisions before assigning severity.

## 4. Java Example: An Authorization Bug with Major Consequences Despite Very Short Code

Consider a statement-viewing service. A flawed implementation checks only whether the document exists and returns its content, ignoring who is requesting it:

~~~java
// WRONG: knowing the document ID lets anyone read its content.
String readStatement(Statement statement) {
    return statement.content();
}
~~~

The issue is not Java syntax; it is a **mandatory business condition**: only authorized users may view a statement. If document identifiers can be guessed or are leaked elsewhere, data can be accessed without authorization.

An illustrative version that checks ownership before returning data:

~~~java
public final class StatementService {
    public record Statement(String ownerId, String content) {}

    public String readStatement(String authenticatedUserId, Statement statement) {
        if (authenticatedUserId == null
                || authenticatedUserId.isBlank()
                || statement == null
                || statement.ownerId() == null
                || !statement.ownerId().equals(authenticatedUserId)) {
            throw new SecurityException("Access denied");
        }
        return statement.content();
    }
}
~~~

In this example:

1. The user ID must come from a **trusted server-side authentication context**, not directly from a parameter that the client can modify.
2. If information is missing or the check fails, **deny access**; never allow by default.
3. Data protection conditions must be enforced on the server side, even if the UI already hides the button or route.

Minimal JUnit 5 test cases can be written as follows (placed inside a test method):

~~~java
var service = new StatementService();
var statement = new StatementService.Statement("user-A", "Sensitive data");

assertEquals("Sensitive data",
        service.readStatement("user-A", statement));

assertThrows(SecurityException.class,
        () -> service.readStatement("user-B", statement));

assertThrows(SecurityException.class,
        () -> service.readStatement(null, statement));
~~~

The example is intentionally simple to highlight the **security invariant**: unauthorized users must not read the document. A real system may also need delegated permissions, tenant scoping, fetching documents from a data store, audit logs, HTTP status handling, and other security tests.

**Trade-off lesson:** For a low-impact UI alignment bug, fixing it on the regular schedule may be reasonable. For a bug that can expose statements, priority must go to blocking unauthorized access, assessing impact, fixing it, and adding test evidence immediately according to the system's incident process.

## 5. Assessing Severity Systematically

No single classification scale fits every organization. The table below is a **reference framework** that must be adapted to the business domain, service agreements, and legal requirements.

| Consequence level | Reference indicators | Typically appropriate response |
| --- | --- | --- |
| **Very high / critical** | Causes physical harm; widespread unauthorized data access; uncontrolled financial transactions; unrecoverable loss of critical data. | Isolate or mitigate impact immediately, follow incident procedures, verify root cause, and prevent recurrence. |
| **High** | Core functionality disrupted; wrong data for many customers; significant damage that can still be remediated. | Prioritize rapid fix, verify thoroughly, and monitor after release. |
| **Medium** | A secondary flow fails; wrong results within a limited scope, with a workaround available. | Schedule a fix with testing proportional to the affected scope. |
| **Low** | Minor presentation issue with little impact on decisions or actions, easy to fix or revert. | Fix according to product priority while avoiding unnecessary regression risk. |

Before classifying, ask:

- **Who is affected?** One tester, a subset of customers, or the entire system?
- **What is wrong?** Only display, or are stored data, access permissions, and transactions also altered?
- **How long and how widely does it fail?** Does the bug occur in a single request or repeat across background jobs, queues, and multiple services?
- **Is it detected early?** Are there logs, metrics, alerts, reconciliations, or tests pointing out the discrepancy?
- **Is it recoverable?** Is undoing the change accurate and safe? Can disclosed data be retracted?
- **Are there special commitments?** Safety, legal, contractual, SLA, or needs of vulnerable user groups?

Separate **consequence severity** from **work execution priority**. Execution priority also accounts for likelihood of recurrence, exposure level, temporary mitigations, available resources, and the risk introduced by the fix itself. Even so, an irreversible hazard must still be treated seriously even if unlikely.

## 6. Allocating Control Effort by Risk

Quality does not mean every line of code gets the exact same amount of testing and review. Choose safeguards based on potential consequences:

| Code area | Quality evidence to prioritize |
| --- | --- |
| **Money, access control, critical data** | Business invariant tests; error and boundary cases; independent review; server-side authorization checks; atomicity and duplicate-execution protection for transactions. |
| **High-load core flows** | Integration testing, timeout/retry handling, resilience, monitoring and alerting, deployment or rollback plans. |
| **Reports and decision-support data** | Cross-checking against trusted sources, verifying calculation rules, data lineage tracing, testing anomalous data. |
| **Low-risk presentation** | Checking main behavior, reasonable sanity tests, lightweight review, and user feedback. |

For example, in payment processing, testing only the correct result of a single call is insufficient. You must consider **retrying the same request**, mid-flight network failures, concurrent requests, refunds exceeding the paid amount, and reconcilability. Measures such as transaction locks, data constraints, and idempotency keys must be designed at the proper system boundaries; an in-memory check statement is not enough when multiple processes run.

Conversely, adding dozens of abstraction layers or heavy approval processes for a display label can make code harder to change while barely reducing real risk. **Protection must be proportional to consequences**, while still maintaining baseline quality such as readable and testable code.

## 7. A Short Process Before Modifying or Releasing Code

1. **Identify the function and its users.** State inputs, outputs, mutated state, and dependent systems.
2. **Write down key invariants.** For example: “each transaction is recorded exactly once”, “users cannot read other users' data”, “total refunds cannot exceed the valid paid amount”.
3. **Define failure scenarios.** What happens if input is empty, at boundaries, connection drops, requests repeat, concurrent access occurs, or a dependency returns wrong data?
4. **Estimate consequences and recoverability.** Examine scope, duration, data, money, access rights, compliance, and detectability.
5. **Select appropriate controls.** Add validation, tests, reviews, authorization, storage constraints, logs/metrics/alerts, or rollback plans depending on risk.
6. **Verify after the change.** Check both success and failure cases; monitor real signals after rollout.

When multiple criteria conflict, such as delivery speed and data safety, explicitly document **assumptions, acceptable consequences, conditions that must reject processing, and the rationale for the chosen solution**. Reasoned decisions help the team re-evaluate when scale or context changes.

## 8. Practice Scenarios

**Scenario 1.** A percentage calculation bug causes a staging dashboard to show 21% instead of 20%. The dashboard is not used for decisions or exported reports. Should you immediately halt the entire system?

**Hint:** There is no basis for halting the system. Confirm the actual usage scope, fix the bug, and add tests; priority may be low if consequences are genuinely small.

**Scenario 2.** The same percentage function is reused to determine fee rates on all customer invoices. Does the evaluation change?

**Hint:** Yes. You must check the affected scope, reconcile invoices, verify the correctness of recorded data, and plan remediation. The fact that the function is only a few lines long does not make the consequences small.

**Scenario 3.** An API returns the exact right result for authorized users, yet returns that same data to unauthorized users. The “happy path” test suite passes completely. What is missing?

**Hint:** Tests for cases that **must be rejected**, trust boundary evaluation, and authorization invariants are missing. Returning the right result for valid users is not enough to conclude the feature is safe.

---

**Key Takeaway:** To evaluate code quality and make sound trade-offs, look from the **consequences when code fails**: severity of impact, propagation scope, detectability, and recoverability. Usage context is what determines which areas of code require stricter quality evidence.
