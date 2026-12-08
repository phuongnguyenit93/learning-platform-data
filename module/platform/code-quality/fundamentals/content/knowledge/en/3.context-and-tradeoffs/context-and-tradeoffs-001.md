# Identifying the Users and Goals of the Code Under Consideration

When evaluating code quality, the first question is usually not “Does this code use a good design pattern?” but **“Who needs this code to work, what do they use it for, and what counts as success?”**. The same implementation may be reasonable in an internal tool that runs once a month, yet cause major trouble if placed on a path handling thousands of requests per second.

In **CODE_QUALITY_FUNDAMENTALS**, we examine the properties that make source code reliable, understandable, and changeable. To evaluate those properties, we must first identify the **usage context**: the people receiving value from the software, the systems calling the code, the operators, and the people who will modify the code later. This lesson focuses on finding the right stakeholders and turning their goals into verifiable criteria.

## Learning Objectives

After this lesson, you can:

1. Define the boundary of a piece of code and the groups of people or systems that depend on it.
2. Distinguish between end users, API callers, operators, and maintainers; recognize the needs of each group.
3. Clarify usage goals, operating conditions, failure consequences, and mandatory constraints.
4. Turn general statements such as “fast”, “easy to use”, and “maintainable” into context-appropriate acceptance criteria.
5. Explain why different contexts lead to different design choices and quality trade-offs.

## 1. “Code Users” Are Not Just People Clicking UI Buttons

A shopper does not read Java code, yet their purchase outcome depends on the code. Another service may call an API directly without any UI at all. A developer will have to read and modify the code six months later. When the software fails at midnight, the on-call operator needs to know the cause and how to recover.

Therefore, consider multiple groups of “users” based on their relationship to the **code being evaluated**:

| Group | How do they interact with the code? | What usually matters to them |
| --- | --- | --- |
| **End users** | Use features through an application, website, or device. | Correct results, intuitive actions, appropriate feedback, helpful error messages. |
| **Business users** | Perform work such as data entry, reconciliation, approval, or viewing reports. | Reliable data, error detection, ability to handle real workloads. |
| **Code callers** (*caller/consumer*) | Call methods, libraries, APIs, or consume events. | Stable input/output contracts, handleable errors, compatibility across upgrades. |
| **Maintainers** | Read, test, fix bugs, add features, and refactor. | Meaningful names, separated responsibilities, reliable tests, controllable dependencies. |
| **Operators / support** | Monitor, diagnose, and resolve incidents. | Logs, metrics, traces, recoverability, and error-handling procedures. |
| **Data security owners** | Assess access permissions and information handling. | Least privilege, no exposure of sensitive data, auditability when needed. |

Not every problem involves all of these roles. We only need to identify the roles that **genuinely have needs or are affected**. At the same time, one person can hold multiple roles: a developer is both a caller of a library and its maintainer.

### Direct Users and Indirectly Affected Stakeholders

Consider the `calculateShippingFee()` method in an e-commerce system:

- **Direct caller:** the order creation service.
- **Outcome beneficiary:** the customer, who needs to see accurate shipping fees before confirming.
- **Business-impacted stakeholder:** the finance team, which needs to reconcile exact fee amounts.
- **Long-term dependent:** developers who must add fee rules for new regions.

If we only look at the method signature, we can easily miss requirements such as explaining the fee to the customer or recording the applied rule for reconciliation. However, we should not automatically turn every wish of every group into a feature either: goals need to be confirmed and prioritized with the person responsible for the product or system.

## 2. Precisely Identifying the **Code Under Consideration**

“Who uses it?” only makes sense when we know **which boundary** we are evaluating. A boundary can be a function, a class, a library, an API, or an entire business workflow.

For example, with product quantity input:

~~~text
User interacting with form         Staff importing bulk data
              │                                │
              ▼                                ▼
     Form submission API                File import feature
              │                                │
              └───────────────┬────────────────┘
                              ▼
                  Quantity validation rule
                              │
                              ▼
                  Business processing service
~~~

If we are evaluating the **quantity validation function**, the callers are the two flows above; the shared goal is deciding whether a quantity is valid. If we are evaluating the **entire file import process**, the primary user is the business staff member, and the more important goal may be detecting *all* invalid rows in a single validation pass.

A practical approach:

1. Write down the name and scope of the code: function, API, class, or background job.
2. Find the call sites and incoming/outgoing data flows; distinguish direct callers from end users.
3. Identify who owns the business decision and who bears the consequences if the result is wrong.
4. Check where the data is stored, displayed, or forwarded to see impacts outside the function's scope.

**Do not infer the entire goal solely from a function name.** A method named `process()` or `validate()` does not clearly tell you who uses it, how severe an error is, or what response behavior is expected.

## 3. From Users to the **Job to Be Done**

Knowing that “the user is a warehouse staff member” is still not enough. We need to know what task the warehouse staff member is doing, under what circumstances, and what enables them to complete the work.

A useful structured description is:

> **When** [context or situation], **[role]** needs **[action and outcome]** in order to **[achieve business goal]**.

Example:

> When uploading an inventory sheet with many rows, warehouse staff need to know **which rows have invalid quantities** so they can fix them in one pass, instead of re-uploading the file multiple times to discover all errors.

From there, we can ask specific questions:

| What to learn | Useful questions | Why it affects quality |
| --- | --- | --- |
| **Task** | Which step in the workflow is the user trying to complete? | Helps choose behavior that is truly needed and avoid building features that do not serve the outcome. |
| **Frequency and scale** | How many times per day? How many records per run? | Determines priorities for performance, resource cost, and experience. |
| **Operating context** | Is it interactive, background-running, or batch-processed? | Affects feedback, error reporting, and acceptable response times. |
| **Failure consequences** | Does one wrong record slow down work, lose money, or leak data? | Determines the required level of controls, verification, and evidence. |
| **Volatility** | Do rules change often? Who changes them? | Affects code organization, extensibility, and regression testing. |
| **Dependencies** | Is the API/record used by other systems? | Affects compatibility and contract changes. |
| **Operating conditions** | What if the network is slow, another system fails, or an action is retried? | Clarifies needs for error handling, retry, idempotency, and observability. |

### Do Not Confuse a Proposed Solution with the Goal

Requests like “use a cache”, “add 5 layers”, or “run multi-threaded” are **implementation proposals**. The goal might be “reduce page load time”, “make rules easy to change”, or “process import files on time”. You must grasp the goal first before weighing technical solutions.

For example, if the problem is a slow API caused by querying unnecessary data, adding a cache can increase complexity, introduce stale data, and add cache invalidation overhead. Identifying the job and success criteria helps choose a solution that solves the right problem.

## 4. Turning Goals into Verifiable Criteria

Statements like “the system needs to be fast”, “the code needs to be easy to understand”, or “data entry needs to be convenient” can serve as initial direction, but they are not enough to verify results.

A useful criterion must specify **subject + situation + behavior or outcome + verification condition**.

| General statement | Example of a clearer criterion |
| --- | --- |
| “Customers enter quantities easily.” | When `0` or non-numeric characters are entered, the form displays an error on the quantity field and does not create an order. |
| “Uploading import files is convenient.” | When a file has multiple invalid rows, the validation result lists the position and reason for each invalid row so the user can fix them in one pass. |
| “The system is fast.” | Under agreed load conditions, 95% of lookup requests complete within the latency threshold **confirmed by the team**. |
| “The API is easy to integrate.” | Callers have clear documentation on valid inputs, error codes, response formats, and version compatibility rules. |
| “Easy to modify.” | Quantity validation rules are centralized in one place; rule changes have a regression test suite to detect impact. |
| “Easy to operate.” | When an import job fails, the on-call engineer can identify the failed file/job via a correlation ID without logging sensitive data. |

The criteria in the table are **illustrative examples**, not fixed commitments for every product. Latency thresholds, row counts, how valid records are handled when a file contains errors, and log detail levels must be confirmed for the specific context.

### How Do Goals, Criteria, and Constraints Differ?

- **Goal:** what you want to achieve, such as helping warehouse staff fix data faster.
- **Acceptance criterion:** an observable sign that the goal has been achieved, such as reporting all invalid row positions.
- **Constraint:** a limit that must be respected, such as users only being able to view data within their authorized scope.
- **Trade-off:** a prioritized choice among ways to meet the goal within those limits, such as collecting all errors before responding taking additional processing time.

A system must never bypass correctness, security, or mandatory constraints just to improve a performance number.

## 5. Java Example: Same Rule, Two Users, Two Goals

Suppose a retail system has a rule: **order quantity must be a positive integer**. Two flows need this rule:

**Flow A – customer filling out a form:** the user needs to know immediately where the quantity field is wrong so they can fix it, without advancing to the next step with invalid data.

**Flow B – staff importing files in bulk:** the user needs to validate many rows, get a list of invalid rows and reasons, and then fix the file in one pass.

The core rule is the same; **how errors are presented and aggregated** differs. If we force both into a single function returning UI messages, the validation code will depend on input mechanism details. If we write two separate rule sets, they may gradually produce inconsistent results.

### 5.1. Extracting the Shared Business Rule

~~~java
public final class QuantityRules {
    private QuantityRules() {
    }

    /**
     * Returns a valid quantity; throws an exception if the input is invalid.
     * Contract: input must be a positive integer string.
     */
    public static int parsePositiveQuantity(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            throw new IllegalArgumentException("Quantity is required");
        }

        final int quantity;
        try {
            quantity = Integer.parseInt(raw.trim());
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                    "Quantity must be an integer", ex);
        }

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive");
        }
        return quantity;
    }
}
~~~

This method has only **one responsibility**: converting an input value into a valid quantity according to the contract. It does not know whether the data came from a form or a CSV file, does not create orders itself, and does not write logs itself. That makes the rule easy to test and reuse.

For a form, the caller can validate each value and return an error immediately on the corresponding field:

~~~java
try {
    int quantity = QuantityRules.parsePositiveQuantity(formValue);
    // Proceed to order creation only when input is valid.
} catch (IllegalArgumentException ex) {
    // Map the error type to an appropriate UI message.
    // Do not pass an order with an invalid quantity to the next step.
}
~~~

For bulk data, the caller can accumulate errors instead of stopping at the first invalid row:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class ImportQuantityCheck {
    private ImportQuantityCheck() {
    }

    public static List<String> findErrors(List<String> quantityCells) {
        List<String> errors = new ArrayList<>();
        for (int index = 0; index < quantityCells.size(); index++) {
            try {
                QuantityRules.parsePositiveQuantity(quantityCells.get(index));
            } catch (IllegalArgumentException ex) {
                errors.add("Row " + (index + 1) + ": " + ex.getMessage());
            }
        }
        return errors;
    }
}
~~~

The import snippet above only illustrates the **quantity column validation** step, not a full CSV parser or data write operation. How file saving behaves when some rows fail — rejecting the entire file or accepting valid rows — must be defined as a separate contract before implementation. In a real product, structured error codes are more convenient for localization and per-row display.

### 5.2. Why Does Context Change the Design Decision?

| Criterion | Interactive form | Bulk file validation |
| --- | --- | --- |
| **Primary user** | Customer / order-entry staff. | Data operations staff. |
| **Immediate goal** | Fix input errors immediately to continue the action. | Identify multiple errors at once to fix the file. |
| **Error reporting strategy** | Display on the invalid field; can halt submission flow. | Record the position of each invalid row; continue checking. |
| **Unit of work** | One field or one order. | A list of records. |
| **Observable measure** | Clear message and no invalid data submitted. | Complete error report that can be cross-referenced with the source. |
| **Core rule** | Quantity is a positive integer. | Also a positive integer. |

Identifying users and goals helps **keep one shared business contract** while organizing the surrounding processing to fit each flow. This is a reasoned design decision rather than choosing structure out of habit.

### 5.3. Tests Aligned with Usage Goals

Some JUnit 5 tests matching the illustrative contract:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;

class QuantityRulesTest {
    @Test
    void acceptsValidQuantity() {
        assertEquals(3, QuantityRules.parsePositiveQuantity("3"));
    }

    @Test
    void rejectsZeroAndNonNumericText() {
        assertThrows(IllegalArgumentException.class,
                () -> QuantityRules.parsePositiveQuantity("0"));
        assertThrows(IllegalArgumentException.class,
                () -> QuantityRules.parsePositiveQuantity("abc"));
    }

    @Test
    void batchValidationReportsEachInvalidRow() {
        List<String> errors = ImportQuantityCheck.findErrors(
                Arrays.asList("2", "0", "xyz", "5"));

        assertEquals(2, errors.size());
        assertTrue(errors.get(0).startsWith("Row 2:"));
        assertTrue(errors.get(1).startsWith("Row 3:"));
    }
}
~~~

The core function tests prove the validation rule. The file checker test proves the **specific goal of the import user**: receiving all errors and their corresponding positions. A test suite that only verifies `parsePositiveQuantity("3")` returns `3` will not prove that the import experience meets requirements.

## 6. From Goals to Quality Priorities and Trade-Offs

Code quality dimensions are often interrelated and sometimes create hard choices: correctness, understandability, modifiability, performance, reliability, observability, and implementation cost. **Reasonable priorities depend on who uses it, under what circumstances, and the consequences of failing to meet requirements.**

| Context | What to prioritize or clarify | Trade-offs to consider |
| --- | --- | --- |
| Internal tool run rarely, small data | Correctness, understandability, low maintenance cost. | Building a distributed architecture or complex cache may not bring commensurate benefits. |
| Public API with many integrators | Clear contract, compatibility, error classification, and versioning. | Changing data structures for developer convenience can break caller applications. |
| Financial reconciliation job | Accuracy, traceability, recovery, and discrepancy detection. | Recording audit trails, verification, and extra checks can increase processing time. |
| Frequently used interactive screen | Responsive experience, data consistency, clear error handling. | Using a cache improves speed, but you must decide how much stale data is acceptable. |
| Frequently changing rule set | Modifiability, separation of concerns, and regression testing. | Creating appropriate extension points has upfront cost; premature abstraction can make code hard to read. |

Trade-offs do not mean ignoring mandatory conditions. For instance, if laws and policies require access control on customer data, we cannot skip authorization checks just to reduce latency. The challenge is finding a design that satisfies the **constraints** while optimizing negotiable goals.

### A Brief Decision Framework

When weighing two implementation approaches, write down:

1. **Stakeholders and job:** who benefits or is affected?
2. **What must not be violated:** correctness, data safety, business rules, API contracts.
3. **What is being optimized:** response time, throughput, modification effort, diagnosability, or cost.
4. **Evidence:** measurements, error data, experiments, acceptance examples, or relevant operational experience.
5. **Price to pay:** complexity, resources, stale data risk, new dependencies, and maintenance effort.

For example, if proposing a cache for a lookup page, you must ask users whether they accept seeing delayed updates and how much delay is acceptable; from there, define the refresh mechanism and data correctness tests. Without this information, debating “is a cache good?” lacks grounding.

## 7. How to Gather and Confirm Information

You should not infer the entire context from existing code, because existing code may reflect wrong assumptions or outdated requirements. Combining multiple sources yields a more accurate picture:

- **Business owners and actual users:** brief interviews or workflow observations to learn goals, pain points, and exceptions.
- **Requirements, acceptance criteria, and API contracts:** clarify promised outcomes, valid ranges, and compatibility expectations.
- **Callers and data flows:** identify dependent components and the consequences of changing behavior.
- **Bug reports, logs, and operational metrics:** find failure scenarios, data scale, and actual behavior.
- **Change history and existing tests:** understand rules that were previously fragile, while checking whether they still match current business needs.

When information sources conflict, **record the disagreement and confirm with the decision-maker**, rather than guessing that the currently running implementation is the final standard. If actual latency has not been measured, explicitly note “not yet measured” and build a way to measure before deciding on performance optimizations.

## 8. Short Context Template for a Piece of Code

You can use the following template in design descriptions, issues, or pull requests:

~~~text
Code unit / boundary:
Primary users:
Callers or affected stakeholders:
Actual usage scenario:
Target business outcome:
Inputs, outputs, and error behavior:
Operating conditions (load, frequency, data, dependencies):
Mandatory constraints:
Acceptance criteria / how to measure:
Design decisions and trade-offs:
Confirmation sources / open questions:
~~~

Filled-in example for the bulk quantity check:

| Field | Content |
| --- | --- |
| Code unit | `ImportQuantityCheck.findErrors()`. |
| Primary users | Data import staff. |
| Scenario | Validate the quantity column across multiple rows before importing. |
| Goal | Fix invalid rows in a single pass. |
| Required behavior | List every row whose quantity is missing, not an integer, or not positive. |
| Acceptance criterion | For rows `2, 0, xyz, 5`, report errors at rows 2 and 3. |
| Constraint | Do not write unvalidated rows into the system. |
| Trade-off | Checking the entire list takes more time than stopping at the first error. |
| Open questions to confirm | File size limits and all-or-nothing vs. partial import policy. |

This template is short enough for reviews while forcing the author to connect **technical decisions to real value and constraints**.

## 9. Common Mistakes

**Asking only who calls the method.** Callers matter, but a change can affect customers, operators, and integrators. You need to look through the call to see the end outcome.

**Assuming every group shares the same goal.** Form users want immediate error feedback; file import staff want aggregated errors. Forcing both flows to use the same error-reporting strategy easily creates a poor experience.

**Starting from technology and then looking for a problem.** Choosing caching, multithreading, a generic framework, or microservices before understanding scale and failure consequences makes trade-offs hard to justify.

**Using unmeasurable adjectives.** “Fast”, “safe”, and “maintainable” need to be translated into concrete conditions and verification methods at the right boundary.

**Optimizing only for current users.** An API with integrators or code that is modified frequently also has future users: the developers who will maintain it and the people who will deploy the next version.

**Ignoring error cases.** Usage goals include the user's ability to understand, fix, or recover from errors; a success message alone does not reflect the quality of the whole flow.

**Treating every wish as an absolute constraint.** Separate mandatory requirements from negotiable preferences so trade-offs become transparent.

## 10. Self-Check Questions

**Question 1.** A Java library is used by multiple internal services. The development team wants to change a return type to make the code shorter. Who and what should be identified before making the change?

*Hint:* List the directly calling services, how they use the result, contracts and compatibility requirements, library maintainers, and migration plans. Shorter code must be weighed against the cost of breaking consumers.

**Question 2.** With a 10,000-row import file, should you stop at the first error or validate all rows?

*Hint:* You cannot choose based on row count alone. You need to know how users want to fix the data, time/resource limits, data write policy, expected error count, and how the report is presented. Each option serves a different goal.

**Question 3.** A requirement states “The API must be very fast.” How would you clarify this into a verifiable criterion?

*Hint:* Ask about request type, users, load level, data size, target latency percentiles, measurement conditions, impact when thresholds are exceeded, and data constraints that must not be violated.

## Key Takeaways

- **Start from the code boundary** to understand direct users, indirect users, and stakeholders affected by changes.
- **A role is not yet a goal**: you need to describe the task, situation, desired outcome, and consequences of failure.
- **Verifiable criteria** turn general expectations into clear contracts and measurements.
- **Context determines quality priorities and trade-offs**, while mandatory constraints must still be upheld.
- **Re-evaluate when context changes**: user count, data scale, new requirements, or new API callers can make old decisions no longer suitable.

Before judging a piece of code as “good” or “poor”, make sure you can answer: **Who depends on this code, what are they trying to accomplish, what happens if it is wrong, and what evidence shows the implementation serves that goal?**
