# `mockingDetails` for Inspecting Mocks, Spies, and Interaction Metadata

## 1. Why Inspect Inside a Mockito Mock?

When writing Java unit tests, Mockito lets you isolate repositories, HTTP clients, or dependencies with external side effects. We typically do three things:

~~~java
when(repository.findById("P-10")).thenReturn(product);

Product actual = service.load("P-10");

assertEquals(product, actual);
verify(repository).findById("P-10");
~~~

This is the preferred **Arrange – Act – Assert** flow. The real service runs business logic, while the test uses selective stubbing and verification to protect behavior.

When a test fails or dependencies are created across multiple factories, however, an author sometimes needs to check:

- Is the held object actually a **Mockito mock**, a **Mockito spy**, or a real Java object?
- Which calls did the mock receive, and with what arguments?
- Which stubbing declarations were created, and which were used?
- What type was the mock created for, and what identifying name does it have?
- Can we view a short diagnostic report of interaction history?

Mockito provides `Mockito.mockingDetails(object)` to help. It returns an `org.mockito.MockingDetails` instance containing information about an object managed by Mockito.

~~~java
MockingDetails details = Mockito.mockingDetails(repository);

boolean isMock = details.isMock();
boolean isSpy = details.isSpy();
~~~

In the **Advanced Configuration** chapter of the **test doubles and Mockito** practice module, this lesson helps read metadata accurately without turning internal test-tool details into business requirements. `mockingDetails` is an **observation and debugging tool**, not a replacement for `verify`, `ArgumentCaptor`, strict stubbing, or testing against real dependencies.

## 2. Overview of `MockingDetails` APIs

| API | Answers the question | How it is used |
| --- | --- | --- |
| `isMock()` | Is this an object mocked by Mockito? | Distinguishes real objects from mocks/spies. |
| `isSpy()` | Is this a Mockito spy? | Investigates cases where unstubbed methods run real logic. |
| `getInvocations()` | Which calls did the mock receive? | Inspects method, arguments, location, and verification metadata. |
| `getStubbings()` | Which stubbings did the test declare? | Finds unused stubs or stubs applied on the wrong branch. |
| `getMockCreationSettings()` | Which settings created the mock? | Inspects type, name, default answer, or creation options. |
| `printInvocations()` | Can a readable description of interactions be viewed? | Prints temporary diagnostics instead of looping over every invocation manually. |

Classification diagram:

~~~text
                   mockingDetails(object)
                            |
                   +--------+--------+
                   |                 |
                isMock()          isSpy()
                   |                 |
            Managed by Mockito?   Spy or not?
                   |
              If mock/spy
                   |
        +----------+-----------+
        |                      |
   getInvocations()       getStubbings()
   Recorded calls         Stubbed behavior
        |                      |
   method, args,          declared when,
   location, verified     wasUsed(), strictness
~~~

**Note:** operations retrieving history and settings are designed for **Mockito mocks/spies**. If the object is a real Java instance, `isMock()`/`isSpy()` can identify it, but you should not assume it carries Mockito invocation history.

## 3. Distinguishing Mocks, Spies, and Real Objects

Suppose we have a plain Java class:

~~~java
class PriceFormatter {
    String display(long cents) {
        return "VND " + cents;
    }
}
~~~

We have three objects:

~~~java
PriceFormatter real = new PriceFormatter();
PriceFormatter mocked = mock(PriceFormatter.class);
PriceFormatter spied = spy(new PriceFormatter());

assertFalse(mockingDetails(real).isMock());
assertFalse(mockingDetails(real).isSpy());

assertTrue(mockingDetails(mocked).isMock());
assertFalse(mockingDetails(mocked).isSpy());

assertTrue(mockingDetails(spied).isMock());
assertTrue(mockingDetails(spied).isSpy());
~~~

| Object | `isMock()` | `isSpy()` | Unstubbed method behavior |
| --- | --- | --- | --- |
| `new PriceFormatter()` | `false` | `false` | Runs real code. |
| `mock(PriceFormatter.class)` | `true` | `false` | Usually uses Mockito's default answer. |
| `spy(new PriceFormatter())` | `true` | `true` | Usually calls the real method. |

**A spy is also a mock in the sense that Mockito manages it**, so both `isMock()` and `isSpy()` return `true` on an ordinary spy.

An **in-memory fake** written by the application itself, such as a `Map`-backed repository, can be a real Java object with `isMock() == false`. The terms *mock, stub, fake, spy* describe test double roles; these two methods only report **Mockito's mechanism**, rather than classifying every test double.

### Why Identify a Spy?

Suppose a test unexpectedly sends a real HTTP request. The cause may be that the dependency was created with `spy(realClient)` instead of `mock(Client.class)`. On a spy, unstubbed methods can execute for real.

Do not treat `isSpy()` as an absolute shield: a mistakenly injected dependency can still make HTTP calls elsewhere. Check **which instance the service actually uses**, and keep real I/O in integration tests where appropriate.

## 4. `getInvocations()`: Inspecting Actual Calls

`getInvocations()` returns a collection of `org.mockito.invocation.Invocation`.

~~~java
repository.findById("P-1");
repository.save(new Product("P-1", 149_000L));

MockingDetails details = mockingDetails(repository);

for (Invocation call : details.getInvocations()) {
    String method = call.getMethod().getName();
    Object[] args = call.getArguments();
    System.out.println(method + ": " + Arrays.toString(args));
}
~~~

Types `Product` and `repository` are defined in the complete example in Section 8. The abbreviated snippet above requires importing `org.mockito.MockingDetails`, `org.mockito.invocation.Invocation`, and `java.util.Arrays`.

Useful metadata on an invocation:

| API | Meaning | What not to infer |
| --- | --- | --- |
| `getMethod()` | The Java method invoked. | Does not say business outcome is correct. |
| `getArguments()` | Arguments recorded by Mockito for the call. | Does not prove the real repository succeeded. |
| `getMock()` | The exact mock instance receiving the call. | Does not prove the whole application is wired properly. |
| `getLocation()` | Source code location useful for investigation. | Do not use file paths/line numbers as stable assertions. |
| `isVerified()` | Whether Mockito marked the call as verified. | Not synonymous with data being "confirmed" at the business level. |
| `getSequenceNumber()` | Sequence information recorded by Mockito. | Does not prove happens-before or completion order across threads. |

**Important limit:** `getInvocations()` reflects history **on one specific mock**. If there are two repositories of the same interface, mock A's history does not automatically include calls to mock B.

Do not place assertions like `getInvocations().size() == 17` into every test when 17 is merely an internal call count. Usually prefer:

~~~java
verify(repository).findById("P-1");
verify(repository).save(expectedProduct);
~~~

When the goal is comparing complex payloads, `ArgumentCaptor` is usually clearer than looping over every invocation manually.

## 5. `getStubbings()` and `Stubbing.wasUsed()`

Stubbing is a **response rule** declared by the test:

~~~java
when(repository.findById("P-2"))
    .thenReturn(new Product("P-2", 220_000L));
~~~

It differs from the business call `service.load("P-2")`. When the service actually calls the mock with matching arguments, Mockito uses the corresponding stub.

`getStubbings()` returns the configured `org.mockito.stubbing.Stubbing` entries. Useful APIs include:

- `getInvocation()`: the template invocation used to set up the stub.
- `wasUsed()`: whether at least one actual call used that stub.
- `getStrictness()`: strictness metadata on the stubbing in supported Mockito versions.

Example:

~~~java
when(repository.findById("P-2")).thenReturn(product);
assertEquals(product, service.load("P-2"));

for (Stubbing stubbing :
        mockingDetails(repository).getStubbings()) {
    assertTrue(stubbing.wasUsed());
    assertEquals(
        "findById",
        stubbing.getInvocation().getMethod().getName());
}
~~~

### How Does `wasUsed()` Differ from `verify(...)`?

| Check | Question answered |
| --- | --- |
| `stubbing.wasUsed()` | Did any call consume this stub answer? |
| `verify(repository).findById("P-2")` | Did a specific interaction occur per verification criteria? |
| `assertEquals(expected, actual)` | Did the service return the result required by contract? |

A stub being used **does not guarantee** the service made the right decision. The service could call the mock with the right ID yet return the wrong data, mishandle an exception, or skip validation. Thus, never rely solely on `wasUsed()` to conclude a business test passed.

### Unused Stubs and `UnnecessaryStubbingException`

In tests using `MockitoExtension` in strict stubbing mode, a stub declared but never used can fail the test at lifecycle teardown:

~~~java
when(repository.findById("P-9")).thenReturn(product);

// Never calls service.load("P-9").
// Under strict stubbing, this stub can cause
// UnnecessaryStubbingException.
~~~

This is an **intentionally wrong** example. The normal fix is **deleting the redundant stub**, moving it to the right test, or fixing expectations about the business branch. Do not make a fake call to the mock just to flip `wasUsed()` to true.

When specifically studying an unused stub's state, a diagnostic test may declare **that single stub** as `lenient()` and observe `wasUsed() == false`. That is a narrow exception for illustrating the API, not a habit to apply to every stub.

## 6. `getMockCreationSettings()`: Mock Creation Metadata

You can create a mock with an explicit name:

~~~java
ProductRepository named = mock(
    ProductRepository.class,
    withSettings().name("primaryRepository"));

MockingDetails details = mockingDetails(named);

assertEquals(
    ProductRepository.class,
    details.getMockCreationSettings().getTypeToMock());
assertEquals(
    "primaryRepository",
    details.getMockCreationSettings().getMockName().toString());
~~~

Mock creation metadata can include the mocked type, name, default answer, extra interfaces, or related options. Names are helpful when a test has multiple mocks of the same interface and error messages need to be readable.

**Do not couple to Mockito's auto-generated names.** When `withSettings().name(...)` is omitted, default names can depend on mock creation mechanism and library version. If you need to know **which instance** the service called, use `verify` or `getMock()` on that exact instance rather than inferring from display names.

Metadata also does not prove that a Spring `ApplicationContext` used this mock. For Spring-managed services, check bean injection/replacement at the right level, not just `getTypeToMock()`.

## 7. `printInvocations()` Is a Diagnostic Report, Not a Contract

~~~java
repository.findById("P-3");

String report =
    mockingDetails(repository).printInvocations();

System.out.println(report);
~~~

The report helps you inspect calls, stubbings, and related info at a glance. When hitting `Wanted but not invoked` or argument mismatches, it serves as a supplementary diagnostic before fixing the test.

**Do not snapshot the full output as an assertion**, because formatting, mock names, code locations, or line numbers can change. If writing an illustrative test, check only minimal traits, such as the string containing the invoked method name.

**Watch sensitive data:** invocation arguments can contain tokens, emails, transaction info, or request payloads. Do not print `printInvocations()` verbatim into public CI logs without proper redaction.

## 8. Complete Java 17, JUnit Jupiter, and Mockito Example

The example below includes a real service with a mocked repository, a spy-friendly class, and standalone introspection tests.

### 8.1. Illustrative Maven Dependencies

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

These are **pinned illustrative versions**, not a claim of the latest release. The project needs a test runner supporting JUnit Jupiter; neither Spring nor a database is required.

### 8.2. Self-Contained Test File

Create `src/test/java/demo/MockingDetailsInspectionTest.java`:

~~~java
package demo;

import java.util.Collection;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockingDetails;
import org.mockito.invocation.Invocation;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.stubbing.Stubbing;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class MockingDetailsInspectionTest {

    record Product(String id, long priceCents) {}

    interface ProductRepository {
        Product findById(String id);
        void save(Product product);
    }

    static final class CatalogService {
        private final ProductRepository repository;

        CatalogService(ProductRepository repository) {
            this.repository = repository;
        }

        Product load(String id) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException(
                    "Invalid product ID");
            }
            return repository.findById(id);
        }

        void persist(Product product) {
            if (product == null) {
                throw new IllegalArgumentException(
                    "Invalid product");
            }
            repository.save(product);
        }
    }

    static class PriceFormatter {
        String display(long cents) {
            return "VND " + cents;
        }
    }

    @Mock
    ProductRepository repository;

    @Test
    void identifiesRealObjectMockAndSpy() {
        PriceFormatter real = new PriceFormatter();
        PriceFormatter ordinaryMock = mock(PriceFormatter.class);
        PriceFormatter formatterSpy = spy(new PriceFormatter());

        assertFalse(mockingDetails(real).isMock());
        assertFalse(mockingDetails(real).isSpy());

        assertTrue(mockingDetails(ordinaryMock).isMock());
        assertFalse(mockingDetails(ordinaryMock).isSpy());

        // A spy is also a Mockito mock.
        assertTrue(mockingDetails(formatterSpy).isMock());
        assertTrue(mockingDetails(formatterSpy).isSpy());
    }

    @Test
    void collectsRecordedMethodCallsAndArguments() {
        Product toSave = new Product("P-1", 149_000L);
        CatalogService service = new CatalogService(repository);

        // No stub needed: simply observe calls on the mock.
        assertNull(service.load("P-1"));
        service.persist(toSave);

        MockingDetails details = mockingDetails(repository);
        Collection<Invocation> calls = details.getInvocations();

        assertEquals(2, calls.size());

        Invocation lookup = calls.stream()
            .filter(inv -> inv.getMethod().getName()
                .equals("findById"))
            .findFirst()
            .orElseThrow();

        assertSame(repository, lookup.getMock());
        assertEquals("P-1", lookup.getArguments()[0]);

        Invocation saveCall = calls.stream()
            .filter(inv -> inv.getMethod().getName()
                .equals("save"))
            .findFirst()
            .orElseThrow();

        assertEquals(toSave, saveCall.getArguments()[0]);

        // Contracts should still be expressed with verify.
        verify(repository).findById("P-1");
        verify(repository).save(toSave);
    }

    @Test
    void reportsThatAConfiguredStubWasUsed() {
        Product product = new Product("P-2", 220_000L);
        when(repository.findById("P-2")).thenReturn(product);

        CatalogService service = new CatalogService(repository);
        assertEquals(product, service.load("P-2"));

        Collection<Stubbing> stubs =
            mockingDetails(repository).getStubbings();

        assertEquals(1, stubs.size());
        Stubbing stub = stubs.iterator().next();

        assertTrue(stub.wasUsed());
        assertEquals(
            "findById",
            stub.getInvocation().getMethod().getName());

        verify(repository).findById("P-2");
    }

    @Test
    void showsUnusedStubInAControlledDiagnosticTest() {
        // Only in a metadata-study test: intentionally unused.
        lenient().when(repository.findById("UNUSED"))
            .thenReturn(new Product("UNUSED", 1_000L));

        Collection<Stubbing> stubs =
            mockingDetails(repository).getStubbings();

        assertEquals(1, stubs.size());
        assertFalse(stubs.iterator().next().wasUsed());

        // lenient() is only to avoid a strictness failure in this
        // example that intentionally creates an unused stub.
    }

    @Test
    void readsTypeAndExplicitMockName() {
        ProductRepository named = mock(
            ProductRepository.class,
            withSettings().name("primaryRepository"));

        MockingDetails details = mockingDetails(named);

        assertTrue(details.isMock());
        assertEquals(
            ProductRepository.class,
            details.getMockCreationSettings().getTypeToMock());
        assertEquals(
            "primaryRepository",
            details.getMockCreationSettings()
                .getMockName().toString());
    }

    @Test
    void printsDiagnosticsWithoutDependingOnExactFormat() {
        repository.findById("P-3");

        String report =
            mockingDetails(repository).printInvocations();

        assertNotNull(report);
        assertTrue(report.contains("findById"));

        // Do not assert the full report because formatting/code locations
        // are not part of the test's contract.
        verify(repository).findById("P-3");
    }

    @Test
    void verificationMarksAnInvocationAsVerified() {
        repository.findById("P-4");

        Invocation recorded =
            mockingDetails(repository).getInvocations()
                .stream()
                .findFirst()
                .orElseThrow();

        assertFalse(recorded.isVerified());

        verify(repository).findById("P-4");
        assertTrue(recorded.isVerified());
    }

    @Test
    void invalidInputLeavesNoRepositoryInvocations() {
        CatalogService service = new CatalogService(repository);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.load(" "));

        assertTrue(
            mockingDetails(repository).getInvocations().isEmpty());

        // Clearer contract expression than introspection.
        verifyNoInteractions(repository);
    }

    @Test
    void spyRunsRealMethodUnlessExplicitlyStubbed() {
        PriceFormatter formatterSpy = spy(new PriceFormatter());

        // doReturn avoids calling the real method when stubbing the spy.
        doReturn("MOCKED").when(formatterSpy).display(100L);

        assertEquals("MOCKED", formatterSpy.display(100L));
        assertEquals("VND 200", formatterSpy.display(200L));

        MockingDetails details = mockingDetails(formatterSpy);
        assertTrue(details.isMock());
        assertTrue(details.isSpy());
        assertEquals(1, details.getStubbings().size());

        verify(formatterSpy).display(100L);
        verify(formatterSpy).display(200L);
    }

    @Test
    void differentMockInstancesHaveIndependentHistories() {
        ProductRepository second = mock(ProductRepository.class);

        repository.findById("P-A");
        second.findById("P-B");

        List<String> firstArguments =
            mockingDetails(repository).getInvocations()
                .stream()
                .map(inv -> (String) inv.getArguments()[0])
                .toList();
        List<String> secondArguments =
            mockingDetails(second).getInvocations()
                .stream()
                .map(inv -> (String) inv.getArguments()[0])
                .toList();

        assertEquals(List.of("P-A"), firstArguments);
        assertEquals(List.of("P-B"), secondArguments);

        verify(repository).findById("P-A");
        verify(second).findById("P-B");
    }
}
~~~

The example contains **ten** independent tests. These tests primarily illustrate how to read metadata. In real business tests, continue preferring `assertEquals`, `assertThrows`, and `verify` to protect user-observable behavior.

Run in Maven with Surefire supporting JUnit Jupiter:

~~~powershell
mvn -Dtest=MockingDetailsInspectionTest test
~~~

The **expected** result is `10 tests, 0 failures, 0 errors` in a suitable environment. This is not a claim that the build/tests were executed while authoring this lesson.

## 9. Interpreting the Introspection Tests

### 9.1. Real Objects Have No Mockito History

`identifiesRealObjectMockAndSpy` shows that a real `PriceFormatter` is not a mock, whereas a spy is both a mock and a spy. A hand-written fake will still yield `isMock() == false`, because fakes do not need to be created via Mockito.

### 9.2. An Unstubbed Call Is Still a Call

In `collectsRecordedMethodCallsAndArguments`, `repository.findById("P-1")` is unstubbed and returns `null` per the default mock answer for `Product`. Mockito still records the call for `verify` and introspection.

The key point is that **call information is not synonymous with a valid business outcome**. Even though `getInvocations()` includes `findById`, the test must still verify that the service handles the return value per contract.

### 9.3. Used Stubbing Differs from Verification

In `reportsThatAConfiguredStubWasUsed`, the service hits one stub and `wasUsed()` returns `true`. In `showsUnusedStubInAControlledDiagnosticTest`, the stub is never called, so `wasUsed()` returns `false`.

The second test uses `lenient()` **solely to observe the unused case** without causing `MockitoExtension` to report strict stubbing at teardown. In real projects, delete unnecessary stubs rather than applying `lenient()` broadly.

### 9.4. `isVerified()` Is Tool Metadata

`verificationMarksAnInvocationAsVerified` creates an invocation, reads `isVerified()`, and then runs:

~~~java
verify(repository).findById("P-4");
~~~

Mockito can mark that invocation as verified. This only states that a **verification in the test** confirmed the interaction; it does not mean the database committed, an API returned HTTP 200, or real data exists.

### 9.5. Two Mocks of the Same Interface Do Not Share History

`differentMockInstancesHaveIndependentHistories` calls two different repository mocks, then reads `getInvocations()` on each. Each mock manages its own history.

If `verify(primaryRepository)` reports no calls while `backupRepository` has them, check **which instance the service holds**; changing matchers to `anyString()` will not fix injecting the wrong instance.

## 10. When Is `mockingDetails` Not Enough?

| Misconception | Reality | Appropriate tool/strategy |
| --- | --- | --- |
| `isMock()` proves the service received the right dependency | Only classifies the object being inspected. | Inject mocks clearly; verify on the exact instance. |
| `getInvocations()` proves data was saved | Only records calls on the mock. | Integration tests with a real repository/database. |
| `getStubbings()` proves all branches were tested | Only lists declared stubbings. | Review business scenarios and assertions. |
| `wasUsed()` replaces `verify` | Only reports whether a stub was used. | `verify` when the interaction is part of the contract. |
| `printInvocations()` has a permanently stable format | Content is meant for diagnostics. | Avoid snapshotting verbatim strings. |
| Sequence numbers prove true ordering in multithreading | Does not prove happens-before. | Futures/latches or executors with guaranteed ordering. |
| `mockingDetails` catches races inside an `Answer` | Does not inspect test-written shared state. | `AtomicInteger`, thread-safe collections, concurrency tests. |
| Spies run every real method | Stubbed methods can use fake answers. | Check stubbing and verify actual behavior. |

### Static and Constructor Mocking Are Not Ordinary Instance Mocks

`MockedStatic<T>` and `MockedConstruction<T>` are Mockito **scope controllers**. Do not pass a `MockedStatic` handle to `mockingDetails(...)` expecting it to be a complete history of every static call in the JVM.

For static mocking, use `MockedStatic`'s own API:

~~~java
try (MockedStatic<LegacyClock> clock =
         mockStatic(LegacyClock.class)) {
    clock.when(LegacyClock::today).thenReturn("2030-01-15");
    assertEquals("2030-01-15", LegacyClock.today());
    clock.verify(LegacyClock::today);
}
~~~

This is an illustrative snippet, not part of the main test file because `LegacyClock` and the `MockedStatic` import are omitted. For construction mocking, `MockedConstruction.constructed()` supplies the mock instances created inside the scope; you can verify on **those instances themselves**.

Static/constructor mocking is typically scoped to the thread that opened the scope. Introspection does not propagate that scope to worker threads or merge histories across all threads like a tracing service.

## 11. Introspection in Asynchronous Tests

If a service runs in an `ExecutorService` and calls a mock from a worker, `getInvocations()` read **before the worker finishes** reflects only the history at the moment of reading.

~~~text
JUnit thread                        Worker thread
------------                        -------------
Declare stubbing
                                    findById("P-1")
Read getInvocations()
                                    save(product)
Read getInvocations() a second time
~~~

Tests must not interpret the first read as the final interaction list. If the service returns a future representing the full workflow:

~~~java
CompletableFuture<Product> future =
    service.loadAsync("P-1");

Product loaded = future.get(5, TimeUnit.SECONDS);
verify(repository).findById("P-1");

MockingDetails details = mockingDetails(repository);
~~~

This example assumes a service with a `loadAsync` API and requires importing `CompletableFuture` and `TimeUnit`. `CatalogService` in the self-contained file in Section 8 is **synchronous**, so it has no `loadAsync`.

In concurrent tests, avoid mutating stubbings, resetting, or verifying while workers are still using the same mock. The workflow should be **Arrange first → run workers → await completion → verify/read metadata afterward**. An `Answer` with shared state must use thread-safe structures where needed.

## 12. Combining with Strictness and Lifecycle

`MockitoExtension` usually enforces strict stubbing, which helps catch unused stubs (`UnnecessaryStubbingException`) and certain cases where call arguments mismatch stubbing (`PotentialStubbingProblem`). `mockingDetails` helps inspect stubs/calls to find the root cause, yet **does not replace** the extension or strictness settings.

A practical troubleshooting workflow when a test fails:

1. Read the **original assertion/exception**: wrong result, wrong interaction, or configuration error?
2. Verify the real service was created and its dependency holds the right mock instance.
3. Check IDs, arguments, and matchers in stubbing.
4. If still unclear, inspect `getInvocations()` or `printInvocations()`.
5. Delete/move redundant stubs instead of defaulting to `lenient()`.
6. Add `verify` only for contract-level interactions, without verifying every getter just for a "neat" history.

`reset(mock)` clears stubbing and invocation history; `clearInvocations(mock)` clears only call history while keeping stubbing configuration. Therefore, read metadata reflects the mock's state at observation time. In normal tests, prefer creating fresh mocks per test via `MockitoExtension` instead of resetting shared mocks between scenarios.

## 13. Common Practice Mistakes

| Sign | Cause | How to handle |
| --- | --- | --- |
| `isSpy() == true` and test runs real method unexpectedly | Dependency is a spy; unstubbed method calls real implementation. | Use a mock when full isolation is needed; check spy stubbing. |
| `getInvocations()` is empty even though service "called repository" | Service may use another instance, or Act step has not run yet. | Check mock identity, injected object, and observation timing. |
| `wasUsed() == false` | Branch did not call method, or arguments did not match stub. | Clean up unused stubbing or fix data/logic per contract. |
| `printInvocations()` makes tests fail after refactoring | Test compares diagnostic report verbatim. | Use only for debugging; use `verify` and business assertions. |
| Test needs `lenient()` on nearly every stub | Overly broad setup or unreadable shared fixture. | Move stubbing into each test that needs it. |
| Two mocks of the same type but wrong one verified | Multiple distinct instances exist. | Track object identity; verify on the instance actually injected. |
| Using `getSequenceNumber()` to enforce concurrent task order | No execution-schedule guarantee. | Synchronize properly and use `InOrder` only when required by contract. |
| Logging raw arguments from invocations | Can expose sensitive information. | Redact data; limit log scope and retention. |

## 14. Practice Exercises

Practice with `MockingDetailsInspectionTest`, making each scenario a separate test:

1. **Mock or spy?** Create a real `PriceFormatter`, a mock, and a spy; predict `isMock/isSpy` before running.
2. **Inspect history:** call `findById` and `save`, retrieve `getInvocations()` to compare methods/arguments, then write equivalent `verify` calls.
3. **Used stub:** declare a stub for `"P-7"`, have the service call that exact ID, then check `wasUsed()`.
4. **Unused stub:** declare stubbing without executing the matching branch; observe strictness, then fix by deleting the stub rather than using lenient broadly.
5. **Spy running real logic:** stub one value `display(100L)` with `doReturn`; call `display(200L)` and confirm real logic.
6. **Mock name:** create a mock with `withSettings().name("backupRepository")`, then inspect `getMockCreationSettings()`.
7. **Verified status:** read `Invocation.isVerified()` before/after `verify(...)` and explain that it is test metadata.
8. **Captor vs. introspection:** inspect a saved `Product`; compare iterating invocations manually against `ArgumentCaptor`.
9. **Two instances:** create repository mocks A and B, call each with a different ID, and check independent histories.
10. **Report:** print `printInvocations()` locally for debugging, avoid asserting the whole string, and redact sensitive info.
11. **Multithreading:** run the service via an executor, wait for future completion before reading invocations; explain why reading too early can miss interactions.

### Checklist Before Using `mockingDetails`

- Is the goal **debugging metadata** or **protecting business behavior**?
- Is the object truly a Mockito mock/spy?
- Is the service using the **exact instance** being observed?
- Have relevant workers/futures completed before reading history?
- Is an unused stub because the right branch does not need it, or because arguments are wrong?
- Is `wasUsed()` being mistaken as a replacement for verification/assertions?
- Can the requirement be expressed more clearly with `verify` or `ArgumentCaptor`?
- Are tests locking onto auto-generated names, line numbers, full reports, or arbitrary order?
- Could printing arguments to logs leak private information?

**Completion criterion:** learners can use `Mockito.mockingDetails(...)` to distinguish mocks/spies, inspect invocations/stubbings, check `wasUsed()`, read mock creation metadata, and print diagnostics, while knowing the limits of introspection in business, async, and integration tests.

**Takeaway:** `mockingDetails` is **Mockito's magnifying glass**, not a measure of business quality. Use it to investigate "is this a mock/spy?", "what was called?", and "which stub was used?". Keep running the real service, assert outcomes, `verify` only necessary interactions, and avoid turning tool metadata into tests that break easily during refactoring.