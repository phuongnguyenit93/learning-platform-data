# Dummy: An Object Solely to Complete Input Parameters

## 1. When a Required Parameter Is Unrelated to the Behavior Under Test

A room booking service has a method for creating a booking that takes three inputs: the booking request, the actor, and audit context information. In a test that only checks the duration calculation rule, the tester must pass all three arguments to invoke the method. However, the test does not use the audit context and the result to be checked does not depend on it. The team can pass a minimal placeholder object to satisfy the method signature.

This placeholder object is a **Dummy**: a test double provided to complete an input list but not used in the behavior under test. A Dummy does not provide business results, does not simulate dependency responses, and is not an object whose interactions the test needs to verify.

A Dummy is useful when an API or constructor requires a parameter that the current test does not care about. It keeps the test focused on the target behavior and avoids setting up unnecessary dependencies. However, if a Dummy is mistakenly used where a Stub, Fake, or Mock is needed, the test can pass without verifying anything important.

In the **Test Doubles** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module, this lesson focuses on one specific type of test double: Dummy. You will learn how to recognize valid cases for a Dummy, create minimal and safe placeholder objects, distinguish Dummy from other doubles, and prevent placeholder data from hiding defects.

After this lesson, you will be able to:

1. Define Dummy and explain why it exists solely to complete inputs.
2. Identify which parameters are genuinely unused in the behavior under test.
3. Create minimal, self-explanatory Dummies that contain no sensitive data.
4. Distinguish Dummy from Stub, Mock, Fake, Spy, and Null Object.
5. Recognize when a Dummy unintentionally affects results or weakens a test.
6. Design tests to prove that an unrelated dependency is not called or read.
7. Choose among Dummy, constructor overloads, builders, factories, or redesigning the API.
8. Document and maintain Dummies when interfaces or constructors change.

**Running scenario (learning hypothetical):** a room booking system has BookingService, RoomRepository, Clock, NotificationGateway, and AuditContext. The class names and data in this lesson are teaching examples, not mandatory structures of a specific product.

## 2. What Is a Dummy?

### 2.1. Definition

A **Dummy object** is an object passed in or stored solely to satisfy a requirement for a parameter, field, or dependency in a call. The behavior under test does not need to read or use it.

For example, a function has a signature accepting four parameters:

- booking request,
- user identity,
- audit context,
- tracing metadata.

If a test only checks how the function validates the booking duration and the contract specifies that the last two parameters do not participate in that logic, the test can pass Dummies for audit context and tracing metadata.

The key point is not whether the object is named Dummy or has empty fields. The key point is that **the object is not used in the execution path being tested**.

### 2.2. A Dummy exists to complete inputs

A Dummy typically appears because:

- A constructor requires a dependency that the test does not need for the target behavior.
- A function accepts multiple parameters, some of which are unrelated to the case under test.
- A legacy interface has required parameters that cannot yet be removed.
- A collaborator is only forwarded through the current class without being accessed in the scenario.
- A test needs to construct a type-valid object without simulating behavior.

Example: a test checking the booking fee calculation function does not need to send email. If BookingService's constructor requires NotificationGateway but the test invokes a branch that does not use the gateway, a Dummy gateway can satisfy the dependency.

### 2.3. A Dummy is not expected data

A Dummy should not be used as an expected result or as a data source that logic needs to read to produce an output. If the test needs a fixed result from a dependency, that is usually the role of a Stub. If the test needs to verify calls, that is the role of a Mock or Spy.

### 2.4. Conceptual example

~~~text
calculateBookingDuration(
    startTime,
    endTime,
    auditContext
)

Test:
    result = calculateBookingDuration(
        09:00,
        10:30,
        DummyAuditContext
    )

Expected:
    result = 90 minutes
~~~

In this example, if the function only uses startTime and endTime, DummyAuditContext merely completes the call. If the function starts reading auditContext to decide the result, the assumption "this parameter is unused" no longer holds and the test needs to be revisited.

## 3. How Does a Dummy Differ from Other Test Doubles?

### 3.1. Overview

Common test double types include Dummy, Stub, Mock, Fake, and Spy. They all replace or support a collaborator in a test, but for different purposes.

| Double Type | Primary Role | Example |
| --- | --- | --- |
| **Dummy** | Only completes input; not used | An audit context object that is not read |
| **Stub** | Returns predefined data or responses | Clock stub returning a fixed instant |
| **Mock** | Records and verifies expected interactions | Verifies NotificationGateway is called once |
| **Fake** | Provides a simple working implementation | Repository storing data in memory |
| **Spy** | Records actual calls, often wrapping or observing an object | Records how many times a method was called |

A framework may use different terms or APIs. Choose by the role in the test, not merely by the class name provided by the framework.

### 3.2. Dummy and Stub

A Stub provides responses to drive execution paths or outputs.

Example: a Clock Stub returns 08:00 to test the rule for canceling a booking 120 minutes before a meeting. The function under test reads the value from Clock, so Clock is not a Dummy.

Conversely, if a metadata parameter is passed in without being read, it can be a Dummy.

Distinguishing questions:

- Does the test need a value from the object to compute the result? Possibly a Stub.
- Is the object only present to satisfy a parameter and not read? Possibly a Dummy.

### 3.3. Dummy and Mock

A Mock is used to verify interactions. A test can check that a collaborator is called the right number of times, with appropriate arguments, or in the required order.

A Dummy is not used to verify interactions. If a test needs to assert that NotificationGateway was not called, a Mock with a zero-calls expectation or a Spy is more appropriate than a Dummy.

Do not pass a silent object and then infer that it was not called. A Dummy might receive calls and do nothing, letting the test stay green even when behavior is wrong.

### 3.4. Dummy and Fake

A Fake is a simple implementation with real behavior to a limited extent—for example, InMemoryBookingRepository storing records in a map. Tests can read records back from the Fake to verify the flow.

A Dummy does not need to provide storing, finding, or computing functionality. It merely fills a parameter slot.

### 3.5. Dummy and Spy

A Spy observes actual interactions. It can record call counts, arguments, or before/after state.

A Dummy does not provide evidence about interactions. If you need to know whether a dependency was used, use a Spy/Mock or an appropriate observation mechanism.

### 3.6. Dummy and Null Object

A **Null Object** is an implementation with intentional behavior, typically providing a safe default response so callers do not need to check for null. For example, NullNotificationGateway can receive a send command and intentionally not send notifications in a configured mode.

A Dummy is not expected to perform such behavior. It exists solely to complete inputs and should not be used in an execution path that requires interaction.

If an object is called and responds according to policy, it is no longer a pure Dummy.

## 4. When Should You Use a Dummy?

### 4.1. Parameter unrelated to the test objective

Example: a test checks a booking label formatting function. The function also receives a context for telemetry, but the context does not affect the label content. If the contract permits a placeholder value and the function does not access it, a Dummy can be suitable.

### 4.2. Dependency only required by the constructor

A service has a constructor taking many dependencies. A test exercises a method independent of some dependencies, yet the current design still requires them when instantiating the service.

A Dummy can reduce setup:

- No need to spin up a full external client.
- No need to start a database if the test branch does not use the repository.
- No need to configure a notification provider when the test only evaluates validation.

However, if a constructor forces many unrelated dependencies for most tests, that may be a design smell indicating the class should be split or use explicit factories/builders.

### 4.3. Parameter for API compatibility

An interface may keep a parameter for compatibility with current callers even though one implementation or scenario does not use it. A Dummy can be useful in tests for that implementation.

Document clearly why the parameter is unused. Do not rely on implicit assumptions because future implementations might start using it.

### 4.4. Object only forwarded elsewhere

A class may pass a context to another API, while the test exercises a branch that never reaches the forwarding point. If the context is neither read nor forwarded in this branch, a Dummy may fit.

If the test verifies forwarding the context, use a Spy/Mock or an assertion on the target object to verify the exact value.

### 4.5. Do not use a Dummy merely to avoid necessary setup

Do not replace a dependency with a Dummy if:

- The behavior under test depends on the dependency's response.
- The test needs to verify calls or absence of calls.
- The object causes important side effects.
- Placeholder values could affect the outcome.
- The Dummy hides code calling the wrong dependency.
- The test needs to verify data saved or read.

In those cases, choose a Stub, Mock, Fake, Spy, or real implementation in an appropriate environment.

## 5. Creating Meaningful and Safe Dummies

### 5.1. Choose minimal valid values

A Dummy should:

- Match the data type or interface.
- Meet minimal constraints so the call is valid.
- Contain no real data or secrets.
- Have no side effects.
- Introduce no extra business assumptions.
- Have a name clearly indicating it is a placeholder value.

Do not use a complex object with many realistic fields if the test does not need them. The more values present, the higher the chance of accidentally influencing results or misleading readers.

### 5.2. Name clearly to avoid confusion

Names can be:

- UNUSED_AUDIT_CONTEXT
- DUMMY_TRACE_METADATA
- unusedPolicyContext
- dummyRequestMetadata

Avoid generic names like data, context, or config if readers cannot tell what role the value plays.

### 5.3. Example with a minimal object

~~~typescript
type AuditContext = {
  actorId: string;
  source: string;
};

function calculateDuration(
  startMinutes: number,
  endMinutes: number,
  auditContext: AuditContext
): number {
  return endMinutes - startMinutes;
}

const UNUSED_AUDIT_CONTEXT: AuditContext = {
  actorId: "TEST-NOT-USED",
  source: "test-placeholder"
};

const duration = calculateDuration(
  9 * 60,
  10 * 60 + 30,
  UNUSED_AUDIT_CONTEXT
);

// Expected: 90
~~~

This example illustrates a parameter present in the signature but unread. If audit context is mandatory under the contract or causes side effects when passed in, do not apply this pattern mechanically.

### 5.4. Example with a constructor

~~~java
class BookingService {
    private final BookingRepository repository;
    private final NotificationGateway notifications;
    private final AuditContext auditContext;

    BookingService(
        BookingRepository repository,
        NotificationGateway notifications,
        AuditContext auditContext
    ) {
        this.repository = repository;
        this.notifications = notifications;
        this.auditContext = auditContext;
    }

    int calculateDuration(int start, int end) {
        return end - start;
    }
}

BookingRepository repository = new UnusedRepositoryDummy();
NotificationGateway notifications = new UnusedNotificationDummy();
AuditContext audit = new UnusedAuditContext();

BookingService service =
    new BookingService(repository, notifications, audit);

assertEquals(90, service.calculateDuration(540, 630));
~~~

This snippet only illustrates the idea. In a real project, if a method does not use repository, notification, or audit, having to instantiate three objects to call a calculation function may indicate that the service bundles too many responsibilities. DurationCalculator can be extracted into a standalone component for simpler testing.

### 5.5. Avoid sensitive data in Dummies

Do not put into a Dummy:

- Real employee emails or phone numbers.
- Tokens, passwords, or API keys.
- Real meeting contents.
- IDs traceable back to production data.
- Shared credentials.

Use synthetic data with test prefixes and test-dedicated domains.

## 6. Dummies Must Not Unintentionally Affect Results

### 6.1. Placeholder values can still be read by code

An object may look like a Dummy yet actually be used:

- A function reads a field of the object.
- A constructor stores and uses the object later.
- A getter has side effects.
- A lazy property initializes a connection.
- A serializer reads all fields.
- Logging records the object's contents.
- The object is passed along to another dependency.

Therefore, naming it UNUSED does not prove the object is genuinely unused.

### 6.2. Inspecting the execution path

To verify whether a parameter is genuinely unused in a scenario:

1. Read the code or contract of the relevant execution path.
2. Check conditional branches and called methods.
3. Inspect constructors, getters, and serializers if any.
4. Observe interactions using a Spy/Mock when necessary.
5. Run the test with minimal placeholder values.
6. Check whether the outcome depends on the Dummy value.
7. When the implementation changes, review the assumption again.

Not every test needs to instrument every field. Choose an observation level proportional to the risk.

### 6.3. Using sentinel values to detect unexpected access

A sentinel value can help catch when code accidentally uses a parameter:

- An object with only minimal fields.
- A getter that throws an error if called, if the language/framework allows.
- A test proxy that records property reads.
- A Mock configured to fail if any unexpected interaction occurs.

When using a fail-on-use mechanism, ensure the test checks the right condition: if the parameter is truly unused, the test completes; if the code accesses it, the test reports clearly. This is a misuse-detection mechanism, not a way to turn a Dummy into a dependency with business behavior.

### 6.4. Do not let a Dummy keep tests permanently green

For example, a NotificationGateway Dummy ignores all send commands. If the test objective is "a Confirmed booking emits a notification event", using a Dummy removes observability and the test can pass even if the event is never emitted.

In that case, use a Mock to verify the send command or a Fake gateway that records messages. A Dummy is only suitable if notification is completely outside the test's claim.

## 7. Dummies Across Testing Levels

### 7.1. Unit testing

A Dummy is often useful in unit tests when a constructor or method requires a parameter unrelated to the behavior under test.

Example: testing a duration calculation, name formatting, or single-field validation function. Dependencies unused in that branch can be Dummies.

If a unit test needs a result from a collaborator, use a Stub. If it needs to check that a collaborator was called, use a Mock/Spy. If it needs simple storage behavior, use a Fake.

### 7.2. Component testing

In testing a component, a Dummy can complete the component's inputs when a context or metadata does not participate in the scenario.

Define the component boundary: if the context crosses the boundary or triggers side effects, you cannot assume it is a Dummy.

### 7.3. Integration testing

Dummies are less suitable in integration tests because the goal is usually to verify interactions between components. Still, a parameter outside the integration scope may remain a placeholder if the contract allows and it does not participate in the flow.

For example, a test integrating the Booking API with a database might not need a metadata field used for analytics. However, if an audit event is part of the integration requirement, you must not replace the audit service with a Dummy.

### 7.4. System and end-to-end testing

In system/E2E tests, flows should generally be verified from a system perspective. A Dummy is only suitable at test-harness extension points or for data outside the claim that is explicitly designed to be ignored.

Do not replace real production dependencies with Dummies if the goal is to verify integration, resilience, or user experience.

### 7.5. Selection table by level

| Level | Where a Dummy May Fit | Warning |
| --- | --- | --- |
| Unit | Unused parameter in a method | Do not hide dependencies that actually affect the result |
| Component | Metadata outside the component scope | Check boundaries and contracts |
| Integration | Secondary field not participating in the integration flow | Do not omit collaborators belonging to the objective |
| System | Test harness context outside the claim | Do not mock away integrations that need verification |
| End-to-end | Usually very limited | Keep dependencies that users actually interact with |

## 8. Example: Testing Booking Duration Calculation

### 8.1. Hypothetical requirement

A helper accepts:

- start time.
- end time.
- audit context.

Rule: duration equals end time minus start time; if end is not after start, return a validation error. Audit context only serves another flow and does not participate in this helper.

### 8.2. Test case with Dummy

**TC-DUMMY-DURATION-01 — Calculate duration independent of audit context**

- **Objective:** verify that the helper calculates duration accurately.
- **Test basis:** confirmed duration rule.
- **Precondition:** helper is called with minute values within the same day.
- **Input:** start = 540, end = 630; minimal DummyAuditContext.
- **Steps:** call helper → read result.
- **Expected:** result is 90 minutes.
- **Oracle:** compare subtraction against the rule.
- **Evidence:** test ID, input, actual, build, and test run.
- **Limitation:** test does not verify audit logging or context propagation.

### 8.3. Boundary tests

| Start | End | Expected per Hypothetical Rule | Role of Dummy |
| ---: | ---: | --- | --- |
| 540 | 630 | 90 minutes | Only completes parameter |
| 540 | 540 | Validation error | Does not affect oracle |
| 630 | 540 | Validation error | Does not affect oracle |
| 540 | 600 | 60 minutes | Only completes parameter |

The Dummy does not make boundary tests right. Expected values still come from the test basis and oracle.

## 9. Example: Constructor with Too Many Dependencies

### 9.1. Problem

A BookingService class requires eight dependencies in its constructor. A test only checks the formatConfirmationMessage method, yet still has to instantiate all eight objects.

A short-term approach is passing Dummies for dependencies unused in the method. However, if many tests constantly have to create a swarm of Dummies, it is a design signal:

- The class may have too many responsibilities.
- The constructor may bundle dependencies for multiple use cases.
- Some methods may belong to another service.
- Tests may depend too heavily on internal structure.

### 9.2. Improving the design

A small component can be extracted:

~~~text
BookingService
    - BookingRepository
    - NotificationGateway
    - AuditService
    - CalendarGateway

ConfirmationMessageFormatter
    - format(booking)
~~~

Testing the formatter only requires a booking input and needs no Dummies for repository, notification, or calendar.

### 9.3. When to keep a Dummy?

If splitting the class is outside the scope of the current change and the constructor contract cannot yet be altered, a Dummy can be a temporary test solution. Document clearly:

- Why the parameter is irrelevant.
- Which tests use the Dummy.
- Which assumptions need review if the implementation changes.
- Whether a design improvement task needs to be created.

Do not turn a workaround into permanent architecture without evaluation.

## 10. Risks and Anti-Patterns When Using Dummies

### 10.1. Dummy with unexpected behavior

A placeholder object opens a connection, writes logs, makes network calls, or mutates state upon initialization. At that point it is no longer a harmless placeholder.

How to prevent:

- Lightweight constructor with no side effects.
- Do not instantiate real clients.
- Do not use real data.
- Prefer immutable, minimal objects.
- Check whether setup generates any I/O.

### 10.2. Using a Dummy where a Stub is needed

If logic reads data from a dependency, an empty Dummy may cause a null error or return an incorrect default value. The test fails its objective.

How to handle: use a Stub with predefined responses and assert the exact expected result.

### 10.3. Using a Dummy where a Mock is needed

If a test needs to verify that no notification is sent, a silent Dummy does not prove it. The code could call the Dummy multiple times and the test would still stay green.

How to handle: use a Mock/Spy and assert call counts, arguments, or order if part of the contract.

### 10.4. Dummies hiding design flaws

Too many Dummies can indicate that a constructor or method has too many parameters, an overly broad interface, or unseparated responsibilities.

How to handle:

- Review the dependency graph.
- Split interfaces by use case.
- Use meaningful parameter objects.
- Separate pure functions from side-effecting services.
- Use builders/factories to create valid test objects.
- Keep Dummies only for parameters genuinely unused.

### 10.5. Dummies corrupting business data

If a Dummy has an invalid ID, tenant, or role and code accidentally reads it, test results can become unrepresentative or skewed.

How to handle:

- Use clear sentinels.
- Do not assume default values are harmless.
- Inspect the execution path.
- If data affects business rules, use a valid fixture instead of a Dummy.

### 10.6. Too many Dummies making tests hard to read

A call with six Dummy arguments makes it hard for readers to tell which arguments matter. Consider:

- Named arguments.
- Builders with valid defaults.
- Factories creating test contexts.
- Splitting methods.
- Meaningful parameter objects.
- Use-case-specific constructors if appropriate for the design.

## 11. How to Verify a Dummy Is Truly Unused

### 11.1. Check from code and contract

Determine:

- Does the method read any fields/getters?
- Is the dependency stored and used later?
- Is the parameter forwarded to a collaborator?
- Does a serializer/logger read the object?
- Is there a callback or lazy evaluation?
- Does another branch of the test case trigger it?

### 11.2. Check with a Spy or Mock in a separate test

If you need to prove a collaborator is not called, you can create a test using a Mock with a zero-call expectation. This is an interaction test, no longer a pure Dummy test.

Example:

~~~text
Arrange:
    notificationMock expects zero calls

Act:
    calculateDuration(start, end, auditContext)

Assert:
    duration = 90
    notificationMock received zero calls
~~~

### 11.3. Result sensitivity check

Replace the Dummy with two different placeholder values, both type-valid but differing in content. If the result changes, the parameter may be influencing logic or the test basis is incomplete.

This is only a diagnostic technique. It does not strictly prove the object was never accessed, especially when access does not affect observable output.

### 11.4. Check for side effects on initialization

Make sure the Dummy does not:

- Open a socket or database connection.
- Read sensitive files.
- Write data.
- Send notifications.
- Create threads or timers.
- Call external services.

A good placeholder should be simple, fast, and free of unintended effects.

## 12. Dummy, API Redesign, or Another Mechanism?

### 12.1. Decision tree

~~~mermaid
flowchart TD
    A["Test needs to pass a parameter/dependency"] --> B{"Does the behavior under test read or call it?"}
    B -->|"No"| C{"Does the contract require the parameter?"}
    C -->|"Yes"| D["Can use a minimal Dummy"]
    C -->|"No"| E["Consider removing parameter or splitting API"]
    B -->|"Yes, needs fixed value"| F["Use Stub"]
    B -->|"Yes, needs interaction verification"| G["Use Mock or Spy"]
    B -->|"Yes, needs simple working implementation"| H["Use Fake"]
    D --> I["Verify no side effects and document limits"]
    E --> I
    F --> I
    G --> I
    H --> I
~~~

### 12.2. Decision questions

- What is the test objective?
- Does the parameter affect the result?
- Is checking calls required or not?
- Is fixed response data needed?
- Is a real storing/working implementation needed?
- Does the interface mandate the parameter?
- Does the Dummy create side effects when instantiated?
- Do multiple Dummies suggest the design needs improvement?

### 12.3. When should you not use a Dummy?

Do not use a Dummy if:

- The dependency is part of the claim.
- The test needs to verify interactions.
- The test needs responses from the dependency.
- Parameter data affects permissions, tenant, or state.
- The Dummy could hide code calling the wrong collaborator.
- Creating the Dummy requires more complex configuration than using a proper fixture.

## 13. Managing Dummies in a Test Suite

### 13.1. Create factories or helpers when repeated

If multiple tests need the same placeholder, create a helper:

~~~typescript
function unusedAuditContext(): AuditContext {
  return {
    actorId: "TEST-NOT-USED",
    source: "test-placeholder"
  };
}
~~~

The helper should have a clear name, contain no real data, and have no side effects. Avoid creating an overly generic factory where readers cannot tell what object is being created.

### 13.2. Avoid shared mutable Dummies

If a Dummy can be mutated, sharing it across multiple tests can cause order dependencies. Prefer:

- Immutable objects.
- Factories creating a fresh instance per test.
- Storing no global state.
- Never sharing mutable objects across parallel tests.

### 13.3. Review when interfaces change

When a constructor or interface adds a field/method:

- Check whether Dummies need type updates.
- Verify whether the new field is genuinely irrelevant.
- Check whether defaults distort meaning.
- Review tests using the Dummy.
- Do not add arbitrary values just to silence compiler errors.
- If the new parameter carries business meaning, update the test basis and test design.

### 13.4. Do not let Dummies become production data

Use dedicated test names, namespaces, and IDs. Prevent Dummy records from being written to production or real external systems. If tests run close to production, strictly control the environment and side effects.

## 14. Practice Exercise: Identifying Which Parameters Need a Dummy

### 14.1. Scenario

A BookingPolicyEvaluator class has methods evaluating duration and booking permissions. Its constructor accepts:

- Clock.
- UserDirectory.
- AuditContext.
- NotificationGateway.
- FeatureFlagProvider.

Two tests need to be written:

- Test A: verify valid duration from start/end.
- Test B: verify whether a user has booking permission by role and tenant.

**Tasks:**

1. Identify which parameters can be Dummies in Test A.
2. Identify which dependency needs a Stub to control time.
3. Identify which dependency needs a Mock/Spy if you want to verify no notification is sent.
4. For Test B, explain why UserDirectory cannot be a Dummy if permissions are read from it.
5. Propose a design separation so Test A does not need to instantiate five dependencies.
6. Write a test case with a Dummy and state the claim it supports.
7. Write a separate test to verify that a collaborator is not called.
8. List risks if a Dummy contains an invalid tenant ID or role and the code accidentally reads them.

### 14.2. Analysis hints

| Component | Test A: calculate duration | Test B: evaluate permissions |
| --- | --- | --- |
| Clock | May be unnecessary if inputs are fixed instants; if the method reads clock, use a Stub | May be needed if policy depends on time |
| UserDirectory | Dummy if definitely unread; if reading role/tenant, needs Stub/Fake | Stub/Fake suitable for providing user and membership |
| AuditContext | Can be Dummy if unused | Can be Dummy if outside the claim |
| NotificationGateway | Dummy if not called and not part of claim; Mock if zero-call verification is needed | Similar, depending on behavior |
| FeatureFlagProvider | Dummy if branch does not read it; Stub if flag controls logic | Stub if policy depends on feature flag |

There is no fixed answer based solely on dependency names. The role depends on the execution path and the claim of each test.

### 14.3. Self-assessment criteria

A good solution will:

- Correctly identify unused parameters.
- Not use a Dummy in place of data that logic needs to read.
- Distinguish Dummy from Stub/Mock/Fake/Spy.
- Provide evidence for the "unused" assumption.
- Recognize signs of a design with too many dependencies.
- Scope conclusions accurately to the tests run.

## 15. Common Mistakes

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Calling every test double a Dummy | Choosing the wrong tool and missing test objectives | Distinguish each role by purpose |
| Using a Dummy to provide results | Logic receives unsuitable data or test cannot control output | Use a Stub |
| Using a Dummy to verify non-invocation | Test fails to detect unintended calls | Use a Mock/Spy |
| Dummy contains real data | Unnecessary information leakage | Use sentinels or synthetic values |
| Dummy has constructor side effects | Test opens connections or alters state unintentionally | Use minimal objects with no I/O |
| Adding arbitrary defaults when interfaces change | Hides contract changes or design defects | Review roles and test basis |
| Too many Dummies in one test | Test becomes hard to read; constructor may be too broad | Builders, factories, or split classes |
| Not checking if the object is read | False assumptions about the Dummy's role | Review code/contract and observe interactions |
| Sharing mutable Dummies | Order-dependent tests or interference in parallel runs | Immutable or fresh instances |
| Using a Dummy in integration tests needing that dependency | Skips the exact flow needing verification | Use real collaborators or appropriate doubles |
| Not documenting test limitations | Readers overgeneralize conclusions | Explicitly note skipped dependencies |

## 16. Project Documentation Templates

### 16.1. Dummy decision record

~~~text
Test ID:
Test objective / claim:
Parameter or dependency:
Why it is not used in this scenario:
Test basis / contract:
Dummy representation:
Required type / minimal fields:
Potential side effects:
How non-use was checked:
What this test does not verify:
Owner / review date:
~~~

### 16.2. Test double selection record

~~~text
Collaborator:
Does the test need its behavior?
Does the test need a fixed response?
Does the test need interaction verification?
Does the test need a working lightweight implementation?
Selected double (Dummy / Stub / Mock / Fake / Spy / Real):
Reason:
Evidence / assertions:
Limitations:
~~~

### 16.3. Review checklist

- [ ] Dummy is used solely to complete inputs.
- [ ] Object has the right type and minimal valid values.
- [ ] Contains no real data, secrets, or production IDs.
- [ ] Has no side effects when created or passed.
- [ ] Execution path does not read or call the Dummy unexpectedly.
- [ ] If fixed results are needed, Stub was considered.
- [ ] If interaction verification is needed, Mock/Spy was considered.
- [ ] If persistence behavior is needed, Fake was considered.
- [ ] Number of Dummies is not masking a design problem.
- [ ] Test limitations are clearly documented.

## 17. Summary: Dummy Only Completes Inputs, Never Replaces Behavior Under Test

A Dummy is a test double with a narrow role: it is passed in to satisfy a method, constructor, or interface signature, yet is not used in the behavior being tested. Accordingly, a Dummy fits when a parameter is unrelated to the claim and the contract still requires passing it.

Remember six principles:

1. **Start from the test objective:** determine whether the parameter affects the behavior under test.
2. **Use minimal values:** right type, clear meaning, no sensitive data or side effects.
3. **Distinguish roles:** Stubs provide responses, Mocks verify interactions, Fakes provide simple implementations, Spies observe calls.
4. **Verify the unused assumption:** do not rely on an UNUSED name to conclude an object is never read.
5. **Spot design issues:** too many Dummies may point to a constructor or service with overly broad responsibilities.
6. **Scope conclusions:** a test using a Dummy does not prove the skipped dependency works properly.

A good Dummy keeps a test focused on target behavior. A misplaced Dummy can keep a test green while an important dependency has never been tested. Choose test doubles based on what needs to be proven and document clearly what falls outside the test's scope.
