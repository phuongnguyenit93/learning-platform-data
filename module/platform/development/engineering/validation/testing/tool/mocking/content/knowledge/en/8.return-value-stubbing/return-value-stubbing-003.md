# `thenReturn` with Multiple Values for Consecutive Calls

## 1. When Does a Single Call Need to Return Multiple Results?

In Java unit tests, we often use **Mockito** to isolate dependencies of the class under test (*system under test*). For example, a service might poll a job status via an API, check stock through a repository, or check whether a task has completed. If a dependency can return **different states on consecutive calls**, stubbing only a single fixed value will not reproduce the scenario you want to test.

Mockito supports consecutive stubbing with:

~~~java
when(dependency.method()).thenReturn(value1, value2, value3);
~~~

Each time the method **matching the stub** is called, Mockito returns the next value in the sequence. This lets us simulate, for example:

- First call: the job is queued.
- Second call: the job is running.
- Third call: the job is ready.

The main purpose is to **test the real object's decisions when information from a dependency changes across calls**. There is no need to start a real database or HTTP service for such a unit test.

## 2. Syntax and the Most Important Rule

Suppose an interface has a `status` method:

~~~java
enum JobStatus { QUEUED, RUNNING, READY }

interface JobGateway {
    JobStatus status(String jobId);
}
~~~

We create a mock and stub consecutively:

~~~java
JobGateway gateway = mock(JobGateway.class);

when(gateway.status("JOB-17"))
    .thenReturn(JobStatus.QUEUED,
                JobStatus.RUNNING,
                JobStatus.READY);
~~~

For calls to `gateway.status("JOB-17")`, the results are:

| Call Matching Stub | Return Value | Meaning |
| --- | --- | --- |
| 1 | `QUEUED` | Uses the first value. |
| 2 | `RUNNING` | Uses the second value. |
| 3 | `READY` | Uses the third value. |
| 4 | `READY` | **Continues returning the last value.** |
| 5, 6, ... | `READY` | Does not wrap around to the beginning and does not automatically fail when values run out. |

This is the most important semantic rule: **`thenReturn(a, b, c)` is not a queue that empties out; after `c`, subsequent matching calls still return `c`**.

You can write the equivalent by chaining:

~~~java
when(gateway.status("JOB-17"))
    .thenReturn(JobStatus.QUEUED)
    .thenReturn(JobStatus.RUNNING)
    .thenReturn(JobStatus.READY);
~~~

This is still **one stubbing configuration for the same call**, in value order. Calls to other methods or to the same method with non-matching arguments do not consume values from this sequence.

### Distinguishing from Single-Value `thenReturn`

~~~java
when(gateway.status("JOB-17")).thenReturn(JobStatus.READY);
~~~

With one value, every call matching the stub receives `READY`. With multiple values, Mockito returns each value in turn and then repeats the **last value**. That repetition is stub behavior, **not a reflection of the real API or database workflow** unless the contract specifies it.

## 3. Complete Example with JUnit 5 and Mockito

We want to test `PollingService`: the service queries a `JobGateway` until the status is `READY` or a maximum check limit is reached. Here, `PollingService` is the real object; `JobGateway` is a mock, making no real HTTP calls and waiting no real wall-clock time.

The example uses JDK 17, JUnit Jupiter, and `mockito-junit-jupiter`. In Maven, the test dependencies can be declared as:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>5.15.2</version>
    <scope>test</scope>
</dependency>
~~~

These are pinned illustrative versions. In a real project, use the versions and test runner managed by your build.

Create `src/test/java/demo/SequentialReturnTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class SequentialReturnTest {

    enum JobStatus { QUEUED, RUNNING, READY }

    interface JobGateway {
        JobStatus status(String jobId);
    }

    static class PollingService {
        private final JobGateway gateway;

        PollingService(JobGateway gateway) {
            this.gateway = gateway;
        }

        boolean readyWithin(String jobId, int maxChecks) {
            if (maxChecks <= 0) {
                throw new IllegalArgumentException(
                    "maxChecks must be greater than 0");
            }

            for (int attempt = 0; attempt < maxChecks; attempt++) {
                if (gateway.status(jobId) == JobStatus.READY) {
                    return true;
                }
            }
            return false;
        }
    }

    @Mock
    JobGateway gateway;

    @Test
    void consecutiveValuesThenRepeatLastValue() {
        // Illustrates Mockito's rule.
        when(gateway.status("JOB-17"))
            .thenReturn(JobStatus.QUEUED,
                        JobStatus.RUNNING,
                        JobStatus.READY);

        assertEquals(JobStatus.QUEUED,
                     gateway.status("JOB-17"));
        assertEquals(JobStatus.RUNNING,
                     gateway.status("JOB-17"));
        assertEquals(JobStatus.READY,
                     gateway.status("JOB-17"));
        assertEquals(JobStatus.READY,
                     gateway.status("JOB-17"));

        verify(gateway, times(4)).status("JOB-17");
    }

    @Test
    void stopsPollingAsSoonAsJobIsReady() {
        // Simulates status changing after each query.
        when(gateway.status("JOB-18"))
            .thenReturn(JobStatus.RUNNING, JobStatus.READY);

        PollingService service = new PollingService(gateway);
        boolean ready = service.readyWithin("JOB-18", 5);

        assertTrue(ready);
        // Ready on the 2nd check, so the service does not continue to 5.
        verify(gateway, times(2)).status("JOB-18");
    }

    @Test
    void stopsAtLimitWhenJobNeverBecomesReady() {
        when(gateway.status("JOB-19"))
            .thenReturn(JobStatus.QUEUED);

        PollingService service = new PollingService(gateway);
        boolean ready = service.readyWithin("JOB-19", 2);

        assertFalse(ready);
        verify(gateway, times(2)).status("JOB-19");
    }
}
~~~

What to observe:

1. `@ExtendWith(MockitoExtension.class)` initializes `@Mock JobGateway gateway` per test. Each test has its own stubbing.
2. The first test directly verifies **Mockito's semantics**: returning `QUEUED`, `RUNNING`, `READY` in order, then repeating `READY`.
3. The second test checks the **business rule**: the service stops immediately upon seeing `READY`, even though the limit allows more checks.
4. The third test checks the **limit-exhausted** branch. With a single value `QUEUED`, every call remains `QUEUED` and the service returns `false`.

In this example, `verify(..., times(n))` makes sense because **the query count and stopping condition are part of the behavior under test**. For other business rules, prefer asserting outputs, exceptions, or observable effects; do not verify call counts just because you can.

In a directory containing a `pom.xml` configured with Maven Surefire for JUnit Jupiter, you can run:

~~~powershell
mvn -Dtest=SequentialReturnTest test
~~~

Expected result: **3 tests, 0 failures, 0 errors**. The example code needs no Spring context, database, sleep, or external server.

## 4. The Result Sequence Applies Only to Matching Calls

Mockito matches calls by **mock, method, and stubbed arguments/matchers**. Consider:

~~~java
when(gateway.status("A"))
    .thenReturn(JobStatus.QUEUED, JobStatus.READY);

when(gateway.status("B"))
    .thenReturn(JobStatus.RUNNING, JobStatus.READY);
~~~

The two calls `status("A")` and `status("B")` have independent sequences:

| Operation Order | Returned |
| --- | --- |
| `status("A")` 1st time | `QUEUED` |
| `status("B")` 1st time | `RUNNING` |
| `status("A")` 2nd time | `READY` |
| `status("B")` 2nd time | `READY` |

If you call `status("C")` with no matching stub, Mockito uses the **mock's default value** for that return type; for the `JobStatus` enum, the default value is usually `null`. Avoid letting a business scenario accidentally depend on this default value.

### Be Careful When Using Broad Matchers

~~~java
when(gateway.status(anyString()))
    .thenReturn(JobStatus.QUEUED, JobStatus.READY);
~~~

The stub above applies to calls with a non-`null` `String` argument. If the test calls `status("A")` then `status("B")`, both will consume **the same sequence**, receiving `QUEUED` and `READY` in turn. Mockito does not automatically create a separate counter per `jobId`.

When the job ID is an important part of the contract, use concrete arguments or `eq("JOB-18")` to avoid overly broad stubbing. If a method has multiple parameters, once a matcher is used for one parameter, matchers must be used for **all parameters** of that call; do not mix matchers and raw values in the same invocation.

## 5. Combining Return Values with Errors

Not every repeated scenario ends with a normal result. For instance, the first call succeeds, but on the second call the dependency throws an exception:

~~~java
when(gateway.status("JOB-20"))
    .thenReturn(JobStatus.RUNNING)
    .thenThrow(new IllegalStateException("Gateway unavailable"));
~~~

On the first `status("JOB-20")` call, the result is `RUNNING`; from the second call onward, the configuration above throws `IllegalStateException`, because **the last behavior in the chain continues to be used**. If you want "fail once then recover", you can configure:

~~~java
when(gateway.status("JOB-21"))
    .thenThrow(new IllegalStateException("Temporary failure"))
    .thenReturn(JobStatus.READY);
~~~

If the application has a retry policy, the test must clearly verify **whether the service catches the exception and retries**, and what the retry limit is. `PollingService` in Section 3 does not handle exceptions; in that example, an error from the gateway propagates out immediately. You cannot conclude a service has retry logic simply because a mock is configured with multiple responses.

For **`void` methods**, do not use `thenReturn` because there is no return value; Mockito provides `doNothing()`, `doThrow(...)`, and `doAnswer(...)` to model appropriate behavior. If you need to verify the order of real dispatched commands, define a clear contract rather than turning every internal step into an assertion.

## 6. Multiple `thenReturn` Values and Return Types

Values in `thenReturn(...)` must **match the return type** of the stubbed method:

~~~java
interface StockPort {
    int available(String sku);
    String label(String sku);
}

StockPort stock = mock(StockPort.class);

when(stock.available("BOOK-01")).thenReturn(5, 3, 1);
when(stock.label("BOOK-01"))
    .thenReturn("Processing", "Ready");
~~~

`available` returns `5`, `3`, `1` in order and then repeats `1`; `label` returns the two strings in order and then repeats `"Ready"`. For methods returning **reference types**, `null` can be used if the contract and scenario genuinely call for it:

~~~java
when(stock.label("BOOK-02"))
    .thenReturn(null, "Labeled");
~~~

Conversely, a method returning primitive `int` cannot return `null` as an actual value. Use meaningful data, such as `0` for out of stock. A `null` in a reference-type sequence should not substitute for the business meaning of `Optional.empty()`, a failure result, or an exception if the contract specifies one of those.

## 7. When Should You Use `doReturn(...).when(...)`?

With **plain mocks**, the most common and readable form is:

~~~java
when(gateway.status("JOB-17"))
    .thenReturn(JobStatus.RUNNING, JobStatus.READY);
~~~

Mockito also provides the form:

~~~java
doReturn(JobStatus.RUNNING, JobStatus.READY)
    .when(gateway).status("JOB-17");
~~~

Both produce the same sequential results for matching calls. However, the `doReturn` form is especially useful with a **spy**: `when(spy.method())` can invoke the real method **right during stub setup**, leading to unwanted side effects or errors. `doReturn(...).when(spy).method()` avoids executing the real body during that stubbing step.

Illustrative example:

~~~java
JobGateway realGateway = new JobGateway() {
    @Override
    public JobStatus status(String jobId) {
        throw new IllegalStateException("Must not call real gateway");
    }
};

JobGateway gatewaySpy = spy(realGateway);

doReturn(JobStatus.RUNNING, JobStatus.READY)
    .when(gatewaySpy).status("JOB-17");

assertEquals(JobStatus.RUNNING, gatewaySpy.status("JOB-17"));
assertEquals(JobStatus.READY, gatewaySpy.status("JOB-17"));
~~~

This is an illustration of spy stubbing mechanics, not a reason to spy network-communicating adapters in ordinary tests. Whenever possible, mock the **dependency port** and run the **unit under test** for real; spies should be used intentionally because unstubbed calls can still execute real code.

## 8. Common Mistakes and Misconceptions

| Situation | Why It Goes Wrong | How to Handle |
| --- | --- | --- |
| Expecting `thenReturn(A, B)` to allow only 2 calls | Mockito returns `B` on calls 3, 4, ... | Design and assert the **service's** call limit if that is a requirement, instead of expecting the mock to run out of values. |
| Test passes because mock returns default `null`/`0` | Stub did not match arguments or was missing. | Stub required calls explicitly; ensure meaningful input data. |
| `anyString()` makes jobs share a sequence | Broad matcher applies across all matching calls. | Use concrete job IDs; use a broad matcher only when distinguishing jobs is intentionally unnecessary. |
| A test makes extra calls before `Act` | Inspection/debug calls also consume values. | Configure stubs in `Arrange`, then let the real service consume the sequence from the first call. |
| Defining overlapping stubs for the same call | Later stubs can shadow earlier ones, making results unpredictable. | Write one clear `thenReturn` sequence per scenario; avoid broad stubs in `@BeforeEach`. |
| Test demands exact counts for too many calls | Refactoring breaks the test even when external behavior is right. | Use `verify(times(n))` only when the count is part of the contract or proves a stopping condition. |
| Using `when(spy.method())` on a method with side effects | Real method may run right when stubbing. | Use `doReturn(...).when(spy)` if spying is necessary, or prefer mocking an interface. |
| Configuring 3 results when the test only uses 1 | Scenario may not be passing through the expected states. | Check business flow and call counts; avoid creating long chains with no purpose. |

With `MockitoExtension`, **strict stubbing** helps detect completely unused stubs or parameter mismatches, but it **does not prove** every value in a sequence was consumed, nor does it prove the mock matches the real dependency.

## 9. Writing Just Enough Test to Avoid Refactor Fragility

The polling example in Section 3 checks `times(2)` because the requirement is **to stop after seeing `READY`**; if the service queried three more times, it would violate the contract. In other cases, checking `assertTrue`/`assertFalse`, output state, or expected effects is enough.

Do not set up a long sequence just to check every internal processing step, or add `verifyNoMoreInteractions(...)` to every mock by default. That couples tests tightly to the current implementation. `ArgumentCaptor` is more appropriate when the goal is to inspect whether an object passed to a dependency contains the right data; it does not replace verifying sequential return logic.

Regarding **reliability**, a `thenReturn` sequence only simulates dependency answers under the test's assumptions. It does not verify real timeouts, thread scheduling, transactions, serialization, or live API contracts. Those concerns require contract tests or integration tests with appropriate adapters and environments.

## 10. Practice Exercises and Self-Check Criteria

Try these changes in `SequentialReturnTest`:

1. Change the sequence `QUEUED, RUNNING, READY` to `QUEUED, READY` in the demonstration test, update assertions to the new order, and verify the 3rd call still returns `READY`.
2. In `stopsPollingAsSoonAsJobIsReady`, change `maxChecks` from `5` to `1`: expect `false` and only **one** call, because the service has not yet observed `READY`. Update the test accordingly rather than keeping a passing assertion.
3. Use two job IDs `A` and `B` with two separate sequences, interleave calls to them, and verify neither sequence affects the other.
4. Replace the concrete argument with `anyString()`, call `status("A")` and `status("B")` to observe how **the same sequence** is consumed. Restore the narrow matcher if job ID is part of the contract.

After this lesson, learners should be able to explain three points: **(1)** return values follow the order of calls matching the stub; **(2)** after the last value, Mockito continues returning the last value; **(3)** sequences only set up the scenario, while assertions and verification must focus on **meaningful behavior of the real unit**. Mastering these three points enables using multi-value `thenReturn` for polling, retries, or time-varying status reads while keeping tests clear and maintainable.
