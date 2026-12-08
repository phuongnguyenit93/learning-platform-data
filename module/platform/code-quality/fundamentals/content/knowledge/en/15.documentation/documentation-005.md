# Correct Usage Examples and Example Boundaries

API documentation often includes a short code snippet showing "how to call this method". The snippet may compile successfully and return the right result in the illustrative case, yet still mislead readers if it fails to state **valid inputs, expected outputs, possible errors, cleanup responsibilities, or uncovered scenarios**. Usage examples are part of the communication contract between library authors and library users, not merely decoration for documentation.

In the **Documentation** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, the goal is understanding the properties that make source code **reliable, understandable, and easy to change**. This lesson focuses on two tasks that go together: **writing accurate usage examples** and **publishing the boundaries of examples** to avoid turning an abbreviated usage pattern into wrong advice for production environments.

## 1. A Usage Example Is a Verifiable Explanation

A good example helps readers answer:

1. **What problem does it solve?** What is the task and desired behavior?
2. **When does it apply?** Which preconditions must hold?
3. **How is it used?** How do you initialize, call, and receive the result?
4. **What happens?** What are the expected values, exceptions, states, or side effects?
5. **Who is responsible?** Must the caller or the library close resources, manage transactions, and handle errors?
6. **Where are the boundaries?** What is unproven, unsupported, or true only under assumptions?

A snippet that only shows **call syntax** may answer the third question while leaving the other five blank. Therefore, never judge an example solely by brevity or copy-paste convenience.

| Aspect | Informative Example | Under-Specified Example |
| --- | --- | --- |
| Purpose | "Calculate shipping fee for an order by value threshold" | Calls an oddly named function without context |
| Inputs | Includes VND unit, valid range, and concrete values | Uses meaningless variables `x`, `y` |
| Outcome | States computed fee or matching assertion | Prints a value without saying what the right value is |
| Errors | Shows handling negative values or I/O errors | Illustrates only the happy path |
| Side effects | Explicitly states whether DB writes or messages occur | Ignores external effects |
| Lifecycle | States who closes streams, connections, or executors | Opens resources and never closes them |
| Boundaries | States scope, version, assumptions, and unverified parts | Leads readers to think the snippet works as-is in production |

### 1.1. "Correct" Means Correct According to the Contract

No single example is always right for every product. For instance, a money formula can be right for **whole-VND orders**, yet unsuitable for decimal currencies or different rounding policies. A JDBC example using **PreparedStatement** properly to bind parameters may still lack **authorization checks** if copied directly into a public API.

Thus, to judge whether an example is right or wrong, you must first know **the API contract** and **the assumptions of the scenario**.

## 2. Completeness Levels of Examples

Not every snippet in documentation needs to be a standalone runnable application. What matters is **honest labeling**.

| Type | Characteristics | Accurate Way to Introduce |
| --- | --- | --- |
| **Standalone runnable example** | Complete classes, imports, calls, and setup to compile/run in the stated version | "Create file X.java, use JDK Y, run with the following commands" |
| **API usage snippet** | Assumes API is already declared and dependencies exist | "Assuming you have the service and input objects as described..." |
| **Conceptual illustration** | Omits part of the implementation to highlight a mechanism | "Pseudocode/illustration, not a complete program" |
| **Wrong-vs-right comparison** | Explicitly identifies problematic usage then provides the alternative | "Do not use the first version in a real application" |
| **Test example** | Places inputs, expectations, and assertions side by side | "Requires test dependencies and does not prove integration by itself" |

A snippet using names like **repository**, **sender**, or **transactionManager** without declarations can still be very useful to explain architecture. However, do not claim it can be **copied and run immediately**. Likewise, examples using ellipses to omit execution bodies must be treated as illustrations, not complete Java code.

**Principle:** Never force readers to guess whether a snippet is a ready-to-use solution or just a conceptual sketch.

## 3. A Java Example With Usable Setup and Verifiable Output

Suppose a shipping fee API has the business contract:

- Merchandise subtotal is represented as a **long** in **VND**, non-negative.
- Member customers get free shipping if merchandise subtotal is **300,000 VND or more**.
- Non-member customers get free shipping from **500,000 VND or more**.
- All other valid orders pay **30,000 VND**.
- The method only calculates; it does **not** query the DB, process payments, or mutate external state.

### 3.1. Illustrative Implementation of the API

File **ShippingFeePolicy.java**, runnable on JDK 17 or higher:

~~~java
public final class ShippingFeePolicy {
    private static final long MEMBER_FREE_FROM_VND = 300_000L;
    private static final long REGULAR_FREE_FROM_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    private ShippingFeePolicy() {
    }

    /**
     * Returns shipping fee in VND for the given merchandise subtotal.
     *
     * @param subtotalVnd subtotal in whole VND, must be non-negative
     * @param member whether the customer is a member
     * @return shipping fee in whole VND
     * @throws IllegalArgumentException if subtotalVnd is negative
     */
    public static long feeVnd(long subtotalVnd, boolean member) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        if (member && subtotalVnd >= MEMBER_FREE_FROM_VND) {
            return 0L;
        }

        if (subtotalVnd >= REGULAR_FREE_FROM_VND) {
            return 0L;
        }

        return STANDARD_FEE_VND;
    }
}
~~~

Here, **the method name includes the unit** and the Javadoc states preconditions, return value, and exceptions. The function is designed independently of the environment, so identical inputs always produce identical outputs.

### 3.2. Caller Usage Example

File **ShippingFeeExample.java** placed in the same source directory:

~~~java
public final class ShippingFeeExample {
    public static void main(String[] args) {
        long regularSmallOrder =
                ShippingFeePolicy.feeVnd(200_000L, false);
        long memberAtThreshold =
                ShippingFeePolicy.feeVnd(300_000L, true);
        long regularAtThreshold =
                ShippingFeePolicy.feeVnd(500_000L, false);

        System.out.println(regularSmallOrder);
        System.out.println(memberAtThreshold);
        System.out.println(regularAtThreshold);
    }
}
~~~

When both files are in the same directory with no package declaration, you can run:

~~~text
javac ShippingFeePolicy.java ShippingFeeExample.java
java ShippingFeeExample
~~~

Expected output:

~~~text
30000
0
0
~~~

**Strength of the example:** readers clearly see which files to create, how to call the API, parameter units, and three specific expected outputs. The example needs no service accounts, payment gateways, network connections, or external data.

**Boundary of the example:** merchandise subtotal is a pre-computed value; the example **does not** explain taxes, discounts, regional shipping rates, weight, other currencies, or multiple shipping policies. It only demonstrates calling a single function under the published rules.

### 3.3. Do Not Stop at Three "Happy" Examples

To illustrate the contract accurately, address boundaries:

| Scenario | Call | Contract Outcome |
| --- | --- | --- |
| Regular below threshold | `feeVnd(499_999, false)` | 30,000 VND |
| Regular at threshold | `feeVnd(500_000, false)` | 0 VND |
| Member below threshold | `feeVnd(299_999, true)` | 30,000 VND |
| Member at threshold | `feeVnd(300_000, true)` | 0 VND |
| Subtotal equal to 0 | `feeVnd(0, false)` | 30,000 VND |
| Negative subtotal | `feeVnd(-1, false)` | `IllegalArgumentException` |

Thresholds must be written as concrete numbers; if documentation merely says "large orders are free", readers will not know whether exactly **300,000** is free.

### 3.4. Error Examples Must Also Show How to Respond

~~~java
try {
    ShippingFeePolicy.feeVnd(-1L, false);
} catch (IllegalArgumentException invalidInput) {
    System.out.println("Cannot calculate fee for negative subtotal");
}
~~~

This snippet illustrates **the caller handling invalid input**. In a real HTTP API, translating errors into status codes, user messages, and logs must be decided at the request-handling layer. Do not treat **System.out.println** here as a production error-reporting pattern.

## 4. Boundaries Must Be Stated Right Next to the Example

An example may be read by a newcomer, copied into another project, or referenced in code reviews. If boundaries appear only at the bottom of a very long page, readers may miss them and overgeneralize.

A clear phrasing:

> This example uses whole-VND integers, applies the exact two free-shipping thresholds of the illustrative policy, and computes strictly in memory. It does not handle taxes, currency conversion, DB access, concurrency, or order updates. Do not use the output of this example as a full-order quote if your system has additional rules.

Categories of boundaries commonly worth considering:

| Boundary Category | Questions to Answer |
| --- | --- |
| **Version** | Which Java, library, or API version does the example target? |
| **Input assumptions** | What are units, encoding, null rules, scale, timing, or baseline data? |
| **Functional scope** | Which steps does the example perform, and which does it omit? |
| **Errors** | Which errors are shown and which are omitted? |
| **Resources** | Who manages files, connections, executors, or streams? |
| **Security** | Is authentication, authorization, parameterization, or sensitive-data masking needed? |
| **Concurrency** | Does the example assume single-threaded execution or unchanging data during processing? |
| **Performance** | Is the example suitable for large datasets or high request rates? |
| **Side effects** | Is the result committed, merely queued, or only recorded in memory? |
| **Compatibility** | When the API or policy changes, what forces the example to be updated? |

There is no need to repeat the whole table beside every snippet; state **the boundaries that could cause readers to misunderstand or misuse the API in practice**.

## 5. Good Examples Are Honest About Dependencies and Runnability

### 5.1. Distinguish the JDK From External Libraries

The example in section 3 uses standard Java and requires no dependencies outside the JDK. However, if documentation uses **JUnit 5**, **Spring**, **Jackson**, **H2**, **JMH**, or **OWASP Java Encoder**, state explicitly that they **are not built into the JDK** and require corresponding dependency configuration.

Do not write "just run Java" for a snippet importing an external library or relying on an uncreated service. If illustrating an architectural idea, explicitly state **this is pseudocode or abbreviated code**.

### 5.2. Distinguish Assumptions From Guarantees

Example:

~~~java
Order order = repository.findById(orderId);
paymentGateway.charge(order.totalVnd());
repository.markPaid(orderId);
~~~

This snippet illustrates a three-step sequence, yet **Order**, **repository**, and **paymentGateway** are hypothetical components. More importantly, it **does not guarantee atomicity** between charging payment and saving to the DB. If charging succeeds and the DB update fails, state can become partially updated.

Appropriate note:

> This snippet only illustrates orchestration order. Real systems must handle lost connections, indeterminate payment outcomes, idempotency, and reconciliation. Do not treat three consecutive calls as an atomic transaction.

Conversely, saying "this example could lose money" without pointing out where the failure occurs does not help readers either. **Good boundaries are concrete and tied directly to usage.**

### 5.3. Do Not Claim Something Is Tested Without Evidence

An author may consider an example reasonable yet never have compiled it. Documentation should use accurate wording:

- **"Illustrative code"** when written to explain concepts without recorded execution evidence.
- **"Expected output"** when figures are derived from the contract or calculation rather than an observed run.
- **"Verified in CI on JDK 17"** only when a real verification pipeline and result exist.

Only state "tested" if it is traceable to **code version, environment, timestamp, test suite, and actual results**. Polished prose does not create test evidence.

## 6. Resource-Handling Examples: Right for One Use, Not Every Lifecycle

API documentation often guides readers on **Files.lines**, **InputStream**, **Connection**, or **ExecutorService**. These examples must explain **who closes the resource and when**.

### 6.1. Streaming a File With try-with-resources

Suppose you need to count non-blank lines in a UTF-8 file:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public final class TextFileExamples {
    public static long countNonBlankLines(Path file)
            throws IOException {
        try (Stream<String> lines =
                     Files.lines(file, StandardCharsets.UTF_8)) {
            return lines.filter(line -> !line.isBlank()).count();
        }
    }
}
~~~

This snippet shows:

- The parameter is a **Path** to a file the caller is permitted to read.
- Input encoding is **UTF-8**, not relying on the platform default charset.
- **Files.lines** opens a Stream backed by an underlying resource that must be closed.
- **Try-with-resources** attempts to close the Stream even if pipeline processing fails.
- **IOException** when opening the file is propagated as declared in the signature.

**Boundaries to state:** this counts non-blank lines; it is not a CSV parser or a distributed data processing system. I/O errors can arise **while traversing the Stream**, sometimes wrapped in unchecked exceptions per the Stream API; callers must understand the actual error contract. For huge files, evaluate processing cost, time, encoding, and resource limits.

If an example returns the Stream outside the try block and reads it elsewhere, the Stream may already be closed. An example that "returns a Stream for the caller to consume" must **transfer closing responsibility to the caller** and state that clearly in the documentation.

### 6.2. DB Connections: Close the Borrowed Lease, Not the Shared Pool

JDBC example using a connection pool:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class UserLookup {
    private final DataSource dataSource;

    public UserLookup(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<String> findDisplayName(long userId)
            throws SQLException {
        if (userId <= 0) {
            throw new IllegalArgumentException("Invalid user ID");
        }

        String sql =
                "SELECT display_name FROM users WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement query =
                     connection.prepareStatement(sql)) {
            query.setLong(1, userId);

            try (ResultSet rows = query.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(rows.getString("display_name"));
            }
        }
    }
}
~~~

Explicit assumptions of the example: the **users** table exists, the **id** column uniquely identifies a record, **display_name** is non-null, the driver supports the corresponding types, and **DataSource** is already configured by the application.

**True within example scope:** the query binds **userId** as a parameter; **ResultSet**, **PreparedStatement**, and the borrowed **Connection** lease are closed when the method returns.

**Not guaranteed:** whether the caller has permission to read that user ID; whether the DB is available; whether connections have appropriate timeouts; or whether the method participates in a broader transaction. If the application uses a transaction manager that owns the connection, follow the **framework's transaction management contract** instead of arbitrarily closing a framework-managed connection.

Do not turn a single read example into blanket advice that "every repository method must open/close its own Connection" while ignoring the active architecture.

## 7. Asynchronous Examples: Must Clarify When Work Completes

A method returning **Future** or **CompletableFuture** often leads readers to mistakenly assume the work is already done or can be cancelled instantaneously.

Example using standard Java with a method-owned executor:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class FutureExample {
    public static void main(String[] args) throws Exception {
        ExecutorService executor =
                Executors.newSingleThreadExecutor();
        try {
            Future<String> future =
                    executor.submit(() -> "ready");

            try {
                String result =
                        future.get(1, TimeUnit.SECONDS);
                System.out.println(result);
            } catch (TimeoutException timeout) {
                future.cancel(true);
                System.out.println("Timed out while waiting");
            }
        } finally {
            executor.shutdownNow();
        }
    }
}
~~~

**Purpose of the example:** illustrates submitting work, retrieving a result with a wait timeout, and shutting down the lifecycle of an executor created by the method itself.

**Required boundaries to state:**

- **Future.get(timeout)** bounds **the caller's wait time**, not automatically cancelling the task.
- **Future.cancel(true)** only attempts to cancel/interrupt; the task may not stop immediately, especially if I/O or underlying code ignores interruption.
- **shutdownNow()** requests stopping tasks and does not guarantee every task has finished or released resources immediately.
- Actual output depends on scheduling; **ready** is the expected result if the task completes within the deadline. Never use an unobserved output as definitive proof of performance.
- The example does not handle external side effects like payments or sending emails; cancelling a Future does not undo side effects that already happened.

In real systems, executors may be **shared** and owned by the application. A method handling one request **must not shut down a shared executor**. A short Future example cannot substitute for service-wide deadline, cancellation, retry, and resource lifecycle design.

## 8. Safe Examples Must Avoid Teaching Dangerous Habits

Examples written "just to be easy to follow" are easily copied into production code. Therefore, do not omit basic security mechanisms when omitting them teaches readers to misuse the API.

### 8.1. Do Not Concatenate Data Into SQL

An example to avoid:

~~~java
// Do not use this approach with external input:
String sql = "SELECT id FROM users WHERE name = '"
        + userInput + "'";
~~~

Replace with parameter binding:

~~~java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement query =
             connection.prepareStatement(sql)) {
    query.setString(1, userInput);
    // Process ResultSet within appropriate scope.
}
~~~

The safe snippet still only illustrates **passing data separately from SQL structure**. It does not verify access permissions or the correctness of the entire query.

### 8.2. Do Not Put Real Secrets in Examples

Never put real passwords, API tokens, private keys, or URLs containing real secrets into documentation. If an example needs an access key, use a **non-functional dummy placeholder**, environment variables, or an environment secrets manager. Clearly state which variables readers must configure and **not to log tokens or commit them to the repository**.

### 8.3. Simple Patterns Do Not Equal Complete Security

An example reading a file with **Files.readString(path)** may be syntactically valid yet fail to verify the user is allowed to read that path. An example returning data with **PreparedStatement** may prevent SQL injection yet still lack tenant isolation. An example rendering text in HTML must avoid treating untrusted content as DOM markup.

When omitting security to focus on another mechanism, documentation must state **which security parts were omitted** and must never label the example "production-ready".

## 9. Examples Must Clarify Both Boundary Cases and Errors

A sufficiently good usage example does not need to showcase hundreds of test cases. Yet it should point out **key boundaries to prevent API misuse**.

For **ShippingFeePolicy.feeVnd**, distinguish:

- **Normal input:** orders below the threshold pay the fee.
- **Boundary values:** right at the free-shipping threshold and immediately below it.
- **Invalid input:** negative subtotal is rejected.
- **Unusual yet valid data:** subtotal of 0 or very large within `long` limits.

JUnit 5 test example (test dependency is not built into the JDK):

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    @Test
    void regularCustomerPaysBelowThreshold() {
        assertEquals(30_000L,
                ShippingFeePolicy.feeVnd(499_999L, false));
    }

    @Test
    void regularCustomerGetsFreeShippingAtThreshold() {
        assertEquals(0L,
                ShippingFeePolicy.feeVnd(500_000L, false));
    }

    @Test
    void memberGetsFreeShippingAtOwnThreshold() {
        assertEquals(0L,
                ShippingFeePolicy.feeVnd(300_000L, true));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingFeePolicy.feeVnd(-1L, false));
    }
}
~~~

Assertions are derived from **the stated contract**, rather than copying the implementation formula to fabricate expected outcomes. This test example provides evidence for **a calculation function**; it does not prove the entire sales system handles transactions, discounts, or inventory properly.

## 10. Illustrative Docs Differ From Reference Docs

Documentation typically has multiple layers:

| Doc Type | Role | What Not to Assume |
| --- | --- | --- |
| **Quick start** | Helps complete the first task quickly | Does not cover all errors or configurations |
| **Usage example** | Expresses one valid usage in a defined context | Not a complete solution for every scenario |
| **API reference/Javadoc** | Specifies parameters, results, exceptions, side effects, and contracts | Does not replace workflow-level examples |
| **Operations guide** | Presents deployment, configuration, security, backups, monitoring | Does not verify source code logic by itself |
| **Executable tests** | Verifies a set of conditions and outcomes | Not an absolute proof for all possible inputs |

A short example should **guide readers to the contract and related boundaries**, instead of trying to act as the entire system manual. Conversely, an API reference containing only method names and vague definitions is not enough to help users pick the right usage pattern.

### 10.1. A Short Description Template Beside an Example

~~~text
Example name: Basic shipping fee calculation

Purpose:
  Compute fee from whole-VND merchandise subtotal and customer tier.

Preconditions:
  subtotalVnd >= 0; data belongs to this exact shipping policy.

Usage:
  Call ShippingFeePolicy.feeVnd(subtotalVnd, member).

Outcome:
  Whole-VND fee; 0 if threshold met, 30000 otherwise.

Errors:
  IllegalArgumentException when merchandise subtotal is negative.

Side effects:
  No I/O or state mutation.

Boundaries:
  Excludes taxes, discounts, multiple currencies, or transactions.

Environment:
  JDK 17+, standalone example requiring no external libraries.
~~~

This is a **contract-explanation template**, not a configuration every system must adopt. For I/O APIs, add details on timeouts, access permissions, resource-closing duties, or post-failure state.

## 11. Keeping Examples and Real Behavior From Drifting Apart

An example may be accurate when first written yet become wrong after the API changes:

- A method is renamed or switches from returning a value to returning a **Future**.
- A required input switches from an integer to a **value object**.
- Policy threshold changes from **500,000** to **600,000**.
- The API starts throwing a new exception or changes retry policy.
- The framework changes ownership of connections or executors.
- JSON field names or DB schemas change.

Maintenance workflow:

1. **Tag examples with the API or policy version** they illustrate.
2. **Keep important snippets in tests or auto-built examples** when project setup allows.
3. **Use concrete output values** to catch behavior shifts.
4. **Review examples when changing APIs**, not just implementation code.
5. **Check error paths**, resources, and security after changes.
6. **Update boundaries** if a previously unsupported feature is added, or vice versa.

Not every snippet is easy to wire into CI: pseudocode or snippets needing external resources may require mocks and different test steps. When so, **state the verification level explicitly** rather than staying silent and letting readers misunderstand.

## 12. Checklist When Writing and Reviewing Examples

Use these questions:

1. **Problem:** Does it clearly state what the example helps the user accomplish?
2. **Completeness:** Does the reader know what to declare/import/configure to run it?
3. **Version:** Which JDK or library version does the example assume?
4. **Inputs:** Are units, valid ranges, null handling, and assumptions clear?
5. **Outputs:** Can expected results or states be independently verified?
6. **Errors:** Are exceptions, timeouts, and failure cases described accurately?
7. **Side effects:** Does the example write data, send messages, or mutate state without mentioning it?
8. **Resources:** Who closes streams/connections, who owns executors, when is cleanup needed?
9. **Security:** Are parameters bound, permissions checked, secrets protected, or outputs encoded appropriately?
10. **Concurrency:** Does the example assume single requests or no data contention?
11. **Boundaries:** Does the reader know what remains unsolved and should not be generalized?
12. **Maintainability:** Is there a way to re-check the example when the API changes?

A **slightly longer example that clearly declares its contract** is usually better than a tiny snippet that forces readers to guess critical conditions. Still, do not stuff every production detail into every snippet; keep examples focused and link to deeper docs when needed.

## 13. Common Misconceptions

**"Having source code is enough; no explanation needed."** Code only shows one execution path; readers still need outputs, valid inputs, and boundaries.

**"A runnable example is production-ready."** Compiling does not prove authorization, correctness under concurrent requests, retries, or failure recovery.

**"Shorter examples are always better."** Brevity helps reduce noise, yet stripping cleanup, validation, or side-effect notes fosters bad usage habits.

**"Printing a value provides an expected result."** Print statements only observe; documentation also needs to state what the right value is and why.

**"Let users handle error cases themselves."** You do not have to demonstrate every error, but important ones must be described, especially when they affect state or cleanup duties.

**"An example valid on the latest JDK works on all versions."** Java syntax and library behavior can vary; state the target environment.

**"Javadoc is enough to replace examples."** Javadoc defines the contract, while examples clarify usage flow; the two complement each other.

**"No need to update examples because the library has unit tests."** Examples can have stale API names, missing dependencies, or outdated outputs even while internal logic is tested.

## 14. Practice Scenario

A team documents a report export API like this:

~~~java
// Assume service is instantiated elsewhere.
var future = service.export(customerId);
System.out.println("Report exported successfully");
~~~

The team wants readers to use this snippet for on-demand report exports, yet **export** actually submits work to an executor and returns a **CompletableFuture<Path>**. The job may read the DB, write a temporary file, upload the file, and fail at any step.

Answer the following:

1. Is the "successfully" message right after the call guaranteed?
2. Which states or completion milestones need to be clearly described?
3. If the user asks to cancel the Future, can you claim temporary files were deleted and no upload occurred?
4. When exporting a report for another customer, whose responsibility is authorization?
5. Does the snippet need to explain **executor ownership** and temporary file lifecycle?
6. Should the example be labeled "standalone runnable" or "illustration assuming an existing service"?
7. Propose a short example that distinguishes **work submitted**, **success**, **failure**, and cancellation limits.

**A more honest version regarding outcome flow** (illustrative snippet, assuming service and access permissions are set up):

~~~java
CompletableFuture<Path> result = service.export(customerId);
System.out.println("Export request submitted");

result.whenComplete((path, error) -> {
    if (error != null) {
        System.out.println("Report generation failed");
        return;
    }
    System.out.println("Report ready: " + path);
});
~~~

**Boundaries of the revised example:** the callback only illustrates observing the Future's outcome. It does not define which thread runs the callback, how errors propagate to the user, report read permissions, file durability, or cancellation and cleanup mechanisms. If the process terminates early, the callback is not guaranteed to finish; real systems must manage the service's lifecycle and result storage.

**Comparison hints:** the initial call may only submit work, not prove completion. Cancelling a Future does not automatically halt I/O or undo executed steps. Completion points must be described (file created, upload finished, or link ready), authorization enforced, file/executor ownership defined, and key error paths tested. The example must be labeled **illustrative** because it depends on undeclared services, executors, and infrastructure.

## 15. Takeaways

- **Correct usage examples** must show purpose, input preconditions, how to call, expected outputs, and related responsibilities.
- **Example boundaries** state assumptions, environment, and unhandled behaviors; they prevent readers from generalizing a short sample into a production solution.
- Explicitly **distinguish standalone runnable examples, API usage snippets, architectural illustrations, and test examples**.
- For I/O, async operations, and resources, clearly state **side effects, errors, completion points, ownership, and cleanup duties**.
- Examples are part of documentation that evolves with the API. **Outputs and verification claims must be grounded**, never turning expected outputs into already-executed results.
