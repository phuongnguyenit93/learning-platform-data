# Preconditions, Postconditions, and Program Invariants in AOP

## 1. Lesson Objectives

**Design by Contract (DbC)** treats an operation as an agreement between the **caller** and the **supplier**:

- **Precondition:** what must be true before the operation begins within the scope of the contract.
- **Postcondition:** what is guaranteed when the operation finishes along the outcome path described by the contract.
- **Invariant:** a property that must be maintained at valid observation points across the lifecycle of the object/system.

In **Aspect-Oriented Programming (AOP)**, an **aspect** lets you attach cross-cutting logic to **join points** selected by a **pointcut**; **advice** can observe or alter the entry path, exit path, and error path. Therefore, AOP is both a tool for **centralized contract checking** and a **potential source of contract violations** when advice alters parameters, results, exceptions, or state.

Example: an operation that adds to a balance has the contract:

```text
Pre:  delta > 0
Post: newBalance == oldBalance + delta
Inv:  balance >= 0
```

If an around advice returns `oldBalance` instead of the new result without calling the original target, the caller can receive a value of the correct Java type that **violates the postcondition**. If an after advice throws an error after the business logic has already updated the balance, the caller receives an exception, yet the state may still have changed.

This lesson focuses on **AOP in general**, without depending on a specific framework. Syntax such as `around/proceed` in conceptual sections is **pseudocode**; join point capabilities, advice ordering, exceptions, and weaving must be verified against the actual tool.

By the end of this lesson, you should be able to:

1. Distinguish preconditions, postconditions, and invariants from mere input validation or monitoring.
2. Identify contract checking points when before, after-returning, after-throwing, and around advice are present.
3. Recognize how an advice can strengthen, weaken, or distort a contract.
4. Design contracts for both the success path **and** the exception path.
5. Understand the limitations of proxies, weaving, internal calls, and asynchronous data.
6. Write tests that detect contract violations rather than only confirming that a method returns the right type.
7. Use Java 17 to reproduce both normal and exceptional contract paths in full.

## 2. Method Contracts as Hoare Triples

A classic model is:

```text
{ P } Operation { Q }
```

Where:

- `P` is the precondition.
- `Operation` is the operation under consideration.
- `Q` is the postcondition of the **assumed termination path**, typically normal termination unless an exception path is separately defined.

Basic meaning: **if `P` holds before execution, and the operation terminates normally under the appropriate assumptions, then `Q` must hold after the operation**.

This notation **does not by itself guarantee** that the program will terminate, does not imply rollback when an exception is thrown, and does not guarantee that all external side effects are undone.

### 2.1. Stateful Example

A `Counter` object has a `balance` value:

```text
pre_add(delta): delta > 0
post_add(old, delta, result, current):
    result == old + delta
    AND current == result
invariant: current >= 0
```

The precondition binds the **caller's responsibility**. The published postcondition and invariant bind the **implementation's responsibility** once the caller has satisfied the precondition.

For Java's finite integers, an **overflow policy** must also be defined. When using `int`, addition can overflow; a production design might use `Math.addExact` or constrain inputs so they do not exceed the value range. The runnable example below uses small numbers to avoid hitting that case, but this should not be treated as a detail you can ignore when designing a real contract.

### 2.2. Responsibility When a Precondition Is Violated

If `delta <= 0`, the contract above does not commit to executing the addition successfully. The API may choose to throw `IllegalArgumentException` or a custom error, but it must **state this explicitly in the contract**, rather than leaving the caller to guess.

Precondition checking should not be equated with a complete protection mechanism. For a critical security invariant, validation at the trust boundary remains necessary even when a caller is "expected" to supply valid data.

## 3. Distinguishing the Three Kinds of Assertions

| Criterion | Precondition | Postcondition | Invariant |
| --- | --- | --- | --- |
| When is it checked? | Before entering the protected operation | After the operation completes along the described path | At appropriate observable state boundaries |
| What data is it based on? | Parameters, permissions, initial state | Result, new state, old state | Overall state of the object/system |
| Who bears primary responsibility? | Caller meets the contract | Implementation/advice is responsible for guaranteeing | Components managing the lifecycle and state transitions |
| Example | Positive amount | New balance equals old balance plus amount | Non-negative balance |
| What does a violation usually cause? | Call rejection/input error | Correctness bug after an operation | Detection that the object is in an invalid state |
| What cannot be inferred? | Does not confirm the operation ran | Does not guarantee rollback if violated | Need not hold at every internal instruction |

**An invariant does not mean every intermediate state is valid.** An algorithm may temporarily modify multiple fields within a synchronized processing region and then restore consistency before publishing the result. Invariant check boundaries must be defined in advance, not enforced blindly at every line of source code.

## 4. Why Is AOP Useful for Contract Checking?

Certain contracts recur across many operations:

- Non-null parameters within a valid domain.
- The object is in a lifecycle state that permits the operation.
- Non-null results for API groups that promise non-null return values.
- Duration or invocation count within a defined policy limit.
- After an operation, the invariant of a set of objects still holds.
- Upon exiting with an exception, the state remains within the permitted set of valid states.

An aspect can place these checks at appropriate join points without repeating the same block of code in every method.

However, **the wrong pointcut or wrong ordering** can turn contract checking into hard-to-maintain bugs:

- An overly broad pointcut checks methods that do not belong to the contract.
- A before advice inspects data already modified by another advice instead of the original input.
- An after advice checks the result **before** another advice transforms the result.
- An around advice skips `proceed` yet returns a fake success value.
- Contracts only run through a proxy; direct calls to the target bypass them.
- Invariant checks call a getter that is also matched by the pointcut, causing advice recursion.

AOP helps **separate** part of the checking logic, but it does not make correctness an automatic consequence of declaring a pointcut.

## 5. Placing Preconditions in the Before-Advice Chain

Simple model:

```text
Caller
  -> ContractBefore
       -> OriginalMethod
```

Pseudocode:

```text
around add(delta):
    require delta > 0
    return proceed(delta)
```

When `delta <= 0`, a contract advice can reject the call **before the target runs**, provided it sits at the appropriate outer layer.

### 5.1. Ordering with Input-Transforming Advice

Suppose there are two advices:

- `NormalizeAdvice` modifies input data.
- `ContractAdvice` checks the precondition.

Two different orderings:

```text
Contract(Normalize(Business))
Normalize(Contract(Business))
```

If normalization alters parameters, an outer `Contract` checks **the input supplied by the caller**; an inner `Contract` checks **the input after normalization**. Both can make sense depending on the contract, but they are not equivalent.

Example:

```text
Caller passes rawId = "   A   "
Normalize trims to "A"

Contract outer: checks raw input
Contract inner: checks normalized input
```

You must choose clear semantics: **who is responsible for making the data valid?** If the public API contract allows whitespace and actively normalizes it, checking the raw value with an overly strict condition can reject a valid input.

### 5.2. Do Not Turn a Precondition Failure into an Auxiliary Observation Error

If a preceding advice is only for telemetry, do not let a telemetry failure turn into "precondition not met" unless the real contract requires it. Precondition failures generally need **the proper exception/notification type**, separate from failures of the logging mechanism.

## 6. Checking Postconditions After Normal Return

A postcondition may depend on:

- The return value.
- The new state of the object.
- The arguments that were passed.
- The state prior to entering the operation (denoted `old`).
- Side effects promised within the observable boundary.

Pseudocode:

```text
around add(delta):
    old = readBalance()
    result = proceed(delta)
    require result == old + delta
    require readBalance() == result
    return result
```

This is pseudocode not tied to any specific DSL. `require` after `proceed` represents a **postcondition check**, not a semantic precondition.

### 6.1. Why Is `old` Needed?

If you only inspect the post-state:

```text
result >= 0
```

you have not proven that the addition added the exact `delta`. A stronger contract compares the old and new states:

```text
newBalance == oldBalance + delta
```

The `oldBalance` value must be captured **before the operation produces side effects**, and the snapshot must accurately represent the specific object/invocation being checked.

### 6.2. Capturing Snapshots Is Not Free

Copying an entire object graph just to verify a postcondition can cost memory and time, or create cycles when objects reference each other. For large APIs, select **only the necessary properties** and use a snapshot/differencing mechanism with a clear contract.

Distinguish a **value copy** from a reference to a mutable object. Saving `oldList = currentList` and then mutating `currentList` will not yield an independent snapshot for verifying changes.

### 6.3. Postconditions Can Only Check What Is Observable

If an operation sends a message to an external system and returns `accepted`, checking a local variable does not prove the receiving side processed the message. The contract should separate "sent", "accepted by broker", and "processed by consumer", because these are distinct boundaries.

## 7. Object Invariants and Check Boundaries

A **class invariant** expresses the valid state of an object at defined public boundaries.

Example:

```text
Account:
    balance >= 0
    currency in supportedCurrencies
    accountId != null
```

One checking strategy:

1. Check the invariant upon receiving a call to a public operation.
2. Check the operation's precondition.
3. Execute the operation.
4. Check the postcondition on the normal return path.
5. Check the invariant before returning control to the caller.
6. On exception, apply the **exceptional state contract** (if any) rather than assuming all normal postconditions still hold.

**Important point:** not every invariant must hold inside a constructor before all fields are initialized. Calling public methods from within a constructor also carries the risk of observing an "incompletely initialized object".

### 7.1. Invariants and Private/Helper Operations

A public method may call private helpers that leave state temporarily inconsistent and then restore it before returning. If an aspect weaves into every method execution (including helpers), enforcing the invariant on every helper can **report false positives**.

Contracts must be defined at the right boundary (public operation, transaction boundary, quiescent state, etc.), and you must understand the tool's internal interception capabilities.

### 7.2. Shared State and Consistency

In concurrent systems, reading fields individually without proper synchronization can observe an **inconsistent snapshot**. An invariant may hold both before and after an update, yet a checker reading in between can get a wrong result.

Options to consider: locks, immutable snapshots, versioning, atomic state, transaction isolation, or thread confinement rules. Contract checking does not replace synchronization mechanisms and can itself affect thread scheduling.

## 8. Error Paths: Which Contracts Still Apply?

A common mistake is applying the success-path postcondition after **every** exception.

Example:

```text
Pre: transfer amount > 0
Normal Post: debit completed AND credit completed
Exceptional Guarantee: no transfer is confirmed as successful
Invariant: internal total balance satisfies consistency condition
```

If `transfer` throws a network error mid-way, you **cannot** assume Normal Post must still hold. Instead, the contract needs to state clearly:

- Which exceptions can escape?
- Which states remain permitted after an exception?
- Is rollback guaranteed or not?
- Could side effects already have been produced in external systems?
- Under what conditions is the caller allowed to retry?
- Can state be verified again via a request ID/idempotency key?

### 8.1. Three Exception-Safety Guarantee Levels

In exception-safety design, the following goals are commonly distinguished:

| Guarantee | General Meaning | What It Does Not Mean |
| --- | --- | --- |
| **No-throw guarantee** | The operation is designed not to let exceptions escape within its published scope | Does not mean every operation is guaranteed to succeed if another error channel exists |
| **Strong guarantee** | When an operation fails, relevant state is preserved as before, within the defined scope | Does not mean all remote side effects are also rolled back |
| **Basic guarantee** | After an error, the object remains in a valid state with no resource leaks, though part of the state may have changed | Does not mean the operation completed |

These terms are **design-by-contract guarantee levels**, not properties automatically provided by AOP or Java exceptions. An operation can choose the guarantee suited to its business domain.

### 8.2. After-Throwing Can Check Exceptional Invariants

An after-throwing advice can record the cause and then verify that the state remains valid:

```text
try:
    result = proceed()
    checkNormalPost(result)
    return result
catch original:
    checkExceptionalInvariant()
    throw original
```

This is pseudocode. Be careful: if `checkNormalPost` is inside the `try`, an error thrown by **the postcondition check itself** also enters the `catch` and gets misattributed as an error from `proceed`. Scope your `try/catch` blocks to match the exact **error sources you want to classify**.

## 9. Advice Ordering Determines What Contract Is Being Checked

Suppose:

```text
ContractAdvice(
    NormalizeAdvice(
        Business
    )
)
```

The outer Contract sees the raw input and the result **after it has passed through Normalize**.

If reversed:

```text
NormalizeAdvice(
    ContractAdvice(
        Business
    )
)
```

The inner Contract can see the transformed input, but does not see result transformations performed by the outer Normalize after proceeding.

From a correctness perspective, you must decide **which layer's contract** is being checked:

- Contract of the **original target**.
- Contract of the **public facade/proxy** seen by the caller.
- Contract of an **individual advice**.
- Contract of the **composition** comprising all advices.

A system may need multiple layers of checks to ensure **each layer** and **the final outcome** are correct.

### 9.1. Checking Only the Target Is Not Enough

If the target returns a result satisfying its postcondition, but an after advice adds a fee or replaces the returned object, the caller's public contract can be violated **after the target finishes**.

### 9.2. Checking Only the Final Result Is Also Not Enough

If an inner advice produces an improper side effect and an outer advice fixes up the output, the caller might receive a valid result while the system has entered an invalid state.

When internal correctness matters, corresponding invariants/contracts must exist at the layer where side effects occur, not just at the outermost layer.

## 10. How Can Around Advice Break Contracts?

Around advice can make powerful changes:

1. **Skip calling proceed:** blocks the operation.
2. **Call proceed once:** the original logic runs normally.
3. **Call proceed multiple times:** retry/repetition, if the tool allows it.
4. **Modify arguments:** the original logic receives different input from the caller's input.
5. **Modify the result:** the caller receives a different result from what the target produced.
6. **Catch and replace exceptions:** the caller observes a different error type.
7. **Return a fallback:** an error from the original logic becomes a normal result.

Each modification must have a **published contract** and corresponding tests.

### 10.1. Short-Circuiting and Postconditions

If an around advice does not call `proceed` and returns `0`, while the operation's contract requires:

```text
result == old + delta
```

it can violate the postcondition even though Java type-checking passes completely.

If requirements allow returning a fallback, **the contract should describe the fallback state** and ensure the return value does not pretend to represent normal success. For example, "return a cached entry at most 30 seconds old" is a different contract branch from "database updated".

### 10.2. Retries and Postconditions

If `proceed` runs twice, the invariant may hold after each attempt, yet the **postcondition of a single logical operation** is violated (balance doubled). A retry around advice must know whether the operation is idempotent and whether retrying re-executes side effects.

### 10.3. Exception Translation

Translating `IOException` to `DomainUnavailable` can be part of the public contract, but dropping the `cause` makes root-cause diagnosis difficult. If the error taxonomy causes the caller to retry incorrectly, that is also a contract issue, not just a logging detail.

## 11. Runnable Java 17 Code: Pre, Post, Invariant, and Exception Paths

Java has no built-in general AOP weaving syntax in the language. This example uses a **JDK dynamic proxy** as an interceptor layer to illustrate contract checking at **interface-based calls**.

The program has four cases:

- **`ok`:** precondition, postcondition, and invariant all hold.
- **`invalid`:** input violates the precondition; the target is not invoked.
- **`broken-post`:** the target actually mutates state, yet returns a result that violates the postcondition.
- **`throw-after-mutation`:** the target mutates state and then throws an exception; the invariant still holds, but there is no strong rollback guarantee.

Create the file `AopContractDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AopContractDemo {

    interface Counter {
        int add(int amount);
        int value();
    }

    static final class CoreCounter implements Counter {
        private int total;
        private final boolean wrongResult;
        private final boolean failAfterMutation;

        CoreCounter(int initial, boolean wrongResult,
                    boolean failAfterMutation) {
            this.total = initial;
            this.wrongResult = wrongResult;
            this.failAfterMutation = failAfterMutation;
        }

        @Override
        public int add(int amount) {
            total += amount;
            System.out.println("business:add:" + amount + ":total:" + total);

            if (failAfterMutation) {
                throw new IllegalStateException("storage unavailable");
            }

            return wrongResult ? total + 1 : total;
        }

        @Override
        public int value() {
            return total;
        }
    }

    static Counter withContract(Counter target) {
        return (Counter) Proxy.newProxyInstance(
                Counter.class.getClassLoader(),
                new Class<?>[] {Counter.class},
                (Object proxy, Method method, Object[] args) -> {
                    if (!method.getName().equals("add")) {
                        return method.invoke(target, args);
                    }

                    int amount = (Integer) args[0];
                    System.out.println("contract:pre:" + amount);

                    if (amount <= 0) {
                        throw new IllegalArgumentException(
                                "amount must be positive");
                    }

                    int oldValue = target.value();
                    if (oldValue < 0) {
                        throw new IllegalStateException(
                                "entry invariant violated");
                    }

                    System.out.println("advice:before");

                    try {
                        Object raw;
                        try {
                            raw = method.invoke(target, args);
                        } catch (InvocationTargetException wrapped) {
                            Throwable original = wrapped.getCause();
                            System.out.println("advice:throw:"
                                    + original.getClass().getSimpleName());

                            int current = target.value();
                            System.out.println("contract:exceptional-state:"
                                    + current);

                            if (current < 0) {
                                throw new IllegalStateException(
                                        "exceptional invariant violated",
                                        original);
                            }
                            throw original;
                        }

                        int result = (Integer) raw;
                        System.out.println("contract:post:expected:"
                                + (oldValue + amount) + ":actual:" + result);
                        if (result != oldValue + amount) {
                            throw new IllegalStateException(
                                    "postcondition violated");
                        }

                        int current = target.value();
                        System.out.println("contract:invariant:" + current);
                        if (current < 0) {
                            throw new IllegalStateException(
                                    "exit invariant violated");
                        }

                        System.out.println("advice:after");
                        return result;
                    } finally {
                        System.out.println("advice:finally");
                    }
                }
        );
    }

    static void execute(String label, Counter counter, int amount) {
        System.out.println("case:" + label);
        try {
            System.out.println("caller:result:" + counter.add(amount));
        } catch (RuntimeException error) {
            System.out.println("caller:error:"
                    + error.getClass().getSimpleName()
                    + ":" + error.getMessage());
        }
        System.out.println("caller:state:" + counter.value());
    }

    public static void main(String[] args) {
        Counter normal = withContract(new CoreCounter(10, false, false));
        Counter incorrect = withContract(new CoreCounter(10, true, false));
        Counter exceptional = withContract(new CoreCounter(10, false, true));

        execute("ok", normal, 5);
        execute("invalid", normal, 0);
        execute("broken-post", incorrect, 5);
        execute("throw-after-mutation", exceptional, 5);
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac AopContractDemo.java
java AopContractDemo
```

**Exact output:**

```text
case:ok
contract:pre:5
advice:before
business:add:5:total:15
contract:post:expected:15:actual:15
contract:invariant:15
advice:after
advice:finally
caller:result:15
caller:state:15
case:invalid
contract:pre:0
caller:error:IllegalArgumentException:amount must be positive
caller:state:15
case:broken-post
contract:pre:5
advice:before
business:add:5:total:15
contract:post:expected:15:actual:16
advice:finally
caller:error:IllegalStateException:postcondition violated
caller:state:15
case:throw-after-mutation
contract:pre:5
advice:before
business:add:5:total:15
advice:throw:IllegalStateException
contract:exceptional-state:15
advice:finally
caller:error:IllegalStateException:storage unavailable
caller:state:15
```

### 11.1. The `ok` Case

Input `amount=5` satisfies the precondition. Snapshot `oldValue=10`. The target increments `total` to 15 and returns 15, so the postcondition `result == old+amount` holds. The invariant `total>=0` still holds. The caller receives 15.

### 11.2. The `invalid` Case

`amount=0` violates the precondition. The handler throws `IllegalArgumentException` **before entering the block containing the target call**; therefore, there are no `business:add`, `advice:before`, or `advice:finally` lines for this case. State remains 15 from the previous case.

This example shows that **not every `finally` of every advice is guaranteed to run when a precondition fails**: it depends on where the `try/finally` scope is established.

### 11.3. The `broken-post` Case

The target increments state from 10 to 15 but intentionally returns 16. The handler detects the postcondition violation and throws `IllegalStateException`.

**Important observation:** the caller receives an exception **yet the state is already 15**. Detecting a postcondition violation **does not automatically undo mutations**. If a strong exception guarantee is needed, a transaction/compensation mechanism or the transformation design itself must actually provide that guarantee.

### 11.4. The `throw-after-mutation` Case

The target updates state to 15 and then throws `IllegalStateException("storage unavailable")`. The handler checks the **exceptional invariant** `total>=0` and propagates the original error to the caller.

Here, the **basic guarantee** on the invariant can still hold while the **strong guarantee** does not: the state changed relative to before the call.

### 11.5. Limitations of the Example

- This is a **JDK proxy wrapper**, not a tool that parses pointcuts or weaves bytecode.
- Only invocations going through the `Counter` proxy trigger the checks; calling `CoreCounter` directly bypasses the handler.
- The handler enforces the contract specifically for `add`; `value` is delegated as a getter to read state for the example.
- `Method.invoke` wraps exceptions thrown by the target in `InvocationTargetException`; the code unwraps it to preserve the target's cause.
- The example handles `int` with small numbers; production code must handle overflow and concurrent updates.
- The contract is checked at the **proxy boundary**, which does not prove that internal methods or off-proxy calls are protected.

## 12. Why Must Try/Catch Scopes for Postcondition Checks Be Clear?

An error-prone way to write it:

```text
try:
    result = proceed()
    checkPostcondition(result)
    logSuccess()
    return result
catch error:
    logBusinessFailure(error)
    throw error
```

If `checkPostcondition` throws `ContractViolation`, the `catch` also labels it "business failure", even though the original logic may have completed. If `logSuccess` throws an error, the same thing happens.

A clearer boundary organization:

```text
try:
    result = proceed()
catch continuationError:
    checkExceptionalGuarantee(continuationError)
    throw continuationError

checkNormalPostcondition(result)
checkInvariant()
return result
```

You need a defined policy for **errors from the contract check itself**. They should not always be treated the same as errors from `proceed`.

### 12.1. Ordering Between Postcondition Checks and Invariant Checks

One design might choose:

```text
Business return
  -> check normal postcondition
  -> check invariant
  -> return caller
```

Another design might check the invariant before the postcondition. **No single order is guaranteed by every AOP engine**. If one check throws an error, subsequent checks may not run, causing the system to report only one violation out of several.

Define an ordering that serves **semantics and diagnostics**, avoiding reliance on accidental ordering among multiple advices without declared precedence.

## 13. Advice Contracts: Aspects Are Components with Responsibilities Too

Business methods are not the only components with contracts. An advice may also require:

- Context input must contain the required attributes.
- Sensitive data must not be written to telemetry.
- If it only measures duration, it must preserve return values/exceptions according to policy.
- If it performs retries, it must respect attempt limits and idempotency.
- If it replaces the result itself, the replacement result must satisfy the public contract.
- When cleanup fails, primary/suppressed errors must be handled according to policy.
- Do not retain mutable invocation state across two independent requests.
- Do not call `proceed` if a security condition denies access.

### 13.1. Observation Advice Has a "Non-Interference Contract"

For a logging-only aspect, a natural requirement is:

```text
If target returns R: caller still receives R.
If target throws E: caller still receives E.
Target execution count is unchanged.
Advice does not mutate args or domain state.
```

This is an **observational transparency contract**. However, the logger itself can throw exceptions or alter timing/locking, so telemetry failure handling must be designed and tested in practice.

### 13.2. Policy Advice Needs a Stronger Contract

With authorization advice, **changing behavior** is intentional: it may skip calling `proceed` when unauthorized. In that case, the original business operation's postcondition **is not a condition that must hold on the rejected branch**. Instead, a separate contract is needed:

```text
If unauthorized:
    target invocation count == 0
    caller receives appropriate rejection error
    no prohibited side effects occur
```

This is how contracts are described by **execution branch**, avoiding treating every return/throw identically.

## 14. Layered Contract Design: Target, Aspect, Public API

In a system with multiple aspects:

```text
Caller
  -> PublicContract
       -> Normalization
            -> Authorization
                 -> Business
```

We must distinguish:

1. **Target contract:** what Business commits to when called properly.
2. **Aspect contract:** what behavior Normalization/Authorization commits to.
3. **Composed contract:** what the entire chain provides to the caller.

A target may accept normalized strings; the public API may accept unnormalized input and normalize it. Moving the target's precondition outside Normalization without adjustment can **accidentally tighten the public precondition**.

Similarly, if Business returns an internal ID while the public API returns a different token, the public postcondition must check the **token**, not just the inner-layer ID.

### 14.1. Attribution When a Violation Occurs

When a public precondition fails, the caller may have provided invalid input. When a target postcondition fails despite a valid precondition, the implementation or an inner advice may be buggy. When only the public postcondition fails, the cause may be an advice that transformed the result.

**Do not just print "contract violated"** and lose diagnostic context. Record:

- Which boundary's contract failed.
- Which condition was violated.
- Relevant state/values permitted to be logged.
- The corresponding aspect/operation/invocation ID.
- Whether it was a pre, post, or invariant violation.
- The cause chain if another error was involved.

## 15. Subtyping and the Substitution Principle Under Contracts

When a class implements an interface or a subclass substitutes for a parent class, the **substitution principle** prescribes:

- **Do not unexpectedly increase demands on the caller:** a subtype should not require a stronger precondition than the supertype contract.
- **Do not weaken guarantees for the caller:** a subtype should not promise a weaker postcondition than the published contract.
- Preserve invariants relevant to the public substitution contract.

For example, if an interface allows `amount>=0`, but a proxy subclass suddenly allows only `amount>100` without informing the caller, it can reject calls that are valid under the interface, breaking substitutability.

### 15.1. Weakening Preconditions and Strengthening Postconditions

If an implementation accepts **more valid inputs** while still fulfilling the old guarantees, that is usually a safer extension. If an implementation provides **stronger guarantees** on results for valid preconditions, existing callers can continue working.

Conversely, abruptly restricting inputs or lowering output guarantees can break the contract callers rely on.

### 15.2. Policy Aspects Can Intentionally Change Contracts

A security aspect may intentionally deny an operation to unauthorized users. This must be **a published part of the public contract** or trust boundary, not secretly treated as a before advice that "does not change the API".

**When an advice changes a contract, version and document the change as an API/behavior change**, not merely a technical configuration tweak.

## 16. Exceptions and Invariants Are Not Completely Independent

An invocation can fail at multiple stages:

| Stage | Error Example | What to Check |
| --- | --- | --- |
| Precondition check | Invalid input | Has the target run yet? |
| Entry invariant | Object already had invalid state before call | Who corrupted it and is it safe to proceed? |
| Auxiliary before advice | Logger unavailable | Is it allowed to mask/block business logic? |
| Business body | I/O or domain failure | Exceptional guarantee and current state |
| Normal postcondition | Result/state does not match promise | Are there side effects needing recovery? |
| Exit invariant | Object leaves operation in invalid state | Can the object be isolated or publication blocked? |
| Auxiliary after advice | Metrics/audit failed after business | What error does caller see; is retry allowed? |
| Cleanup/finally | Resource release failed | Preserve primary error/cause/suppressed per policy |

If a postcondition throws an exception, that error can propagate to an **outer layer's** after-throwing advice even though the business method returned normally. Therefore, entering a "thrown branch" at one layer does not imply the business body threw the exception.

### 16.1. A Check Exception Is Not a Rollback

A `ContractViolation` can occur **after state has already been mutated**. Rollback requires a transaction or compensation mechanism with its own contract. Do not write tests asserting "if an error occurs, state did not change" unless the operation promises a strong guarantee and has an implementation that enforces it.

## 17. Impact of Around Advice and Multi-Aspect Ordering

Suppose you have:

```text
ContractAround(
    RetryAround(
        Business
    )
)
```

The outer Contract takes a snapshot before **all retry attempts** and checks the final state. If retry causes Business to run twice, the postcondition of "one logical operation" can fail.

Reversing the order:

```text
RetryAround(
    ContractAround(
        Business
    )
)
```

The inner Contract can check **each attempt**, yet the overall retry can still produce wrong side effects for the caller.

Therefore, it is not enough to ask "who runs first"; you must know:

- Is the contract measured per logical invocation or per attempt?
- When is the snapshot taken?
- Is there a way to identify idempotent requests?
- Can an exception from ContractAround itself be caught and retried by RetryAround?
- Is retry allowed to handle a **contract violation**? Usually you should not retry a logic bug simply because an exception is unchecked.

### 17.1. Contract Errors Must Be Distinguished from Transient Errors

If retry catches all `RuntimeException`s, a `PostconditionViolation` can cause the target to run again even though the first run already completed the mutation. **Only retry error categories classified as retryable**, and always consider idempotency and actual state.

### 17.2. Which Aspect Observes the Final Result?

A contract checker placed **inside** a result-transforming advice can check the result before transformation. An **outer** checker can check the transformed API result. When both are needed, define two distinct contracts rather than blindly applying one rule.

## 18. Proxy-Based AOP and Contract Coverage Gaps

A proxy checker can enforce preconditions on a public interface. However, if the application has:

```text
Caller A -> Proxy -> Contract -> Target
Caller B ---------------------> Target
```

then Caller B **does not execute the contract advice**.

Common bypass paths:

- Caller instantiates `new Target()` directly instead of using the factory returning a proxy.
- A reference to the raw target is stored in a cache/registry.
- Target calls `this.otherMethod()` without going back through the proxy.
- An external library constructs objects directly.
- A callback holds the raw target.
- `final`/`private`/`static` methods do not participate in the expected override mechanism.

**Do not assume a contract enforced only on a proxy is an absolute safety guarantee.** For critical invariants or security permissions, enforce them at a trusted boundary and test the direct path. If you need to intercept method bodies or broader call sites, check the weaving capabilities of the actual tool.

### 18.1. Checking Invariants at Public Boundaries vs. Every Helper

A private method may be called internally while the object is temporarily mutating state. Weaving invariant checks onto every helper can report false violations, because invariants are typically specified at externally observable states.

Checkpoints must **match the abstraction boundary**, not run everywhere just because a tool can weave there.

## 19. Contract Assertions vs. Java `assert`

Java provides the statement:

```java
assert amount > 0 : "amount must be positive";
```

This is a Java code snippet. **Java assertions are normally disabled by default**, enabled via runtime flags such as `-ea`; furthermore, assertions have their own semantics and throw `AssertionError` on failure.

Therefore:

- Do not use `assert` as a **mandatory input/security check mechanism** if runtime configuration can disable it.
- An AOP contract checker that actively throws `IllegalArgumentException` or a custom error can still run when Java assertions are disabled, though it depends on invocations going through the interceptor and the advice being enabled.
- A Java program does not automatically have full DbC simply because it contains `assert`.
- If a checker is disabled in production, decide which invariants must still be enforced inside business code.

### 19.1. Contract Checking in Production

You can categorize checks as:

1. **Mandatory validation at trust boundaries:** cannot be arbitrarily disabled.
2. **Internal correctness checks:** can be enabled in test/staging and selectively in production per policy.
3. **Expensive diagnostics:** can be checked via sampling or investigation mode, provided mandatory commitments are unaffected.

Do not label every contract "debug-only". If the caller is promised that a mutation never makes state negative, disabling the checker does not void the promise; the implementation must still be correct.

## 20. Contract Checks Should Have Minimal Side Effects and Be Non-Reentrant

A postcondition check method might call a getter. If the getter matches the same pointcut as the original method, the checker can accidentally re-trigger the same aspect:

```text
ContractAdvice -> checkInvariant() -> getState()
                    ^                   |
                    +---- interception--+
```

Techniques to avoid this:

- Narrow the pointcut to exclude checker methods.
- Define contracts over state-reading APIs designed to be non-reentrant.
- Manage reentrancy per invocation appropriately.
- Do not use a simple global flag that disables checkers for other requests.
- Do not log entire objects with `toString()` if `toString` has side effects or is itself intercepted.
- Verify that accessed values fit the visibility/module and concurrency model.

**An ideal check should be deterministic and have minimal side effects.** If the checker itself mutates state and breaks an invariant, it is no longer a trustworthy observer.

## 21. Pre/Postconditions with Asynchronous APIs

Consider a Java method returning `CompletableFuture<Result>`:

```text
caller -> method executes -> returns Future
                            |
                            +-- task continues
                            |
                            +-- Future completes later
```

If an advice checks the postcondition **right after the method returns the Future**, it may only verify **the handle-return contract**, and cannot conclude the task has finished.

Two boundaries must be defined:

- **Synchronous method postcondition:** the Future is non-null and properly registered/identified.
- **Asynchronous completion contract:** when the Future completes normally, the result satisfies Q; when it completes exceptionally, the error and state satisfy the exceptional guarantee.

An after-throwing advice wrapping method execution may not see errors that happen **later** inside the task. Checking completion requires the appropriate stage/handler API.

### 21.1. Contract-Checking Callbacks Can Introduce Errors

If you attach `handle`, `thenApply`, or `whenComplete` to a stage, the callback itself can throw an exception. It may fail downstream stages or alter the completion path depending on the API and callback type.

Distinguish business errors from errors caused by **the contract checker inside the completion handler**; do not lump every exceptional completion into "business threw".

### 21.2. Context and Snapshots Across Threads

If a postcondition relies on `oldBalance` stored in a `ThreadLocal`, a task running on another thread may lack the right snapshot. Carry context with the invocation/task using an explicit lifecycle, rather than assuming a thread ID represents a request.

## 22. Contracts in Multithreaded Systems

A contract:

```text
post: value == oldValue + delta
```

cannot be checked accurately if **another thread also modifies `value` between snapshot capture and post-check**, unless the operation/contract has an appropriate synchronization model.

Example:

```text
T1: old = 10
T1: add(5) -> total = 15
T2: add(2) -> total = 17
T1: check total == 15 -> false
```

If both additions are valid, T1's checker can report a **false positive** solely because the snapshot and post-check were not inside an atomic region.

Domain-dependent solutions:

- Locks binding pre/body/post into an appropriate critical section.
- Immutable/atomic structures with clear linearization points.
- Comparing against a version or operation result rather than global state after other threads have run.
- Contracts specifying event/session consistency instead of assuming sequential execution.
- Separating thread-safe API contracts from internal data-access contracts.

Automatically wrapping a method with an aspect **does not create atomicity** merely by adding reads before and after. If an advice holds a lock, evaluate deadlock risk, lock ordering, and latency.

## 23. Distributed Contracts and Cross-Object Invariants

A simple invariant like `balance>=0` can be checked locally. However, an invariant like:

```text
totalDebits == totalCredits
```

across multiple data stores or services may require a different design.

Do not use an after advice that queries two databases at a single instant and declares the whole system "in violation" if the system is designed for **eventual consistency** and permits intermediate states.

You need to determine:

1. Is the invariant **immediate** or **eventually achieved**?
2. Is the valid observation point after commit, after message ack, or after saga completion?
3. Is there a compensating operation if a step fails?
4. Is there a correlation ID to join related events?
5. Are there timeouts and indeterminate states?
6. Is there a separate contract for each service/boundary?

AOP can record telemetry or enforce guards at individual APIs, but it **does not automatically turn a distributed system into an atomic transaction**.

## 24. Contract Violations Must Carry Diagnostic Context

When a check fails, distinguish clearly:

| Field | Meaning |
| --- | --- |
| Contract kind | Precondition, normal postcondition, exceptional condition, invariant |
| Boundary | Public proxy, target method, advice, or async completion |
| Operation | Join point kind and meaningful signature |
| Invocation ID | Distinguishes nested or concurrent calls |
| Violation code | Stable code for automation/monitoring |
| Expected predicate | Condition intended to hold, without printing secrets |
| Observed state | Values permitted to be recorded |
| Cause | Root error if a checker wraps/translates an error |
| Build/config ID | Identifies which pointcut/advice policy is active |

Do not log all `args` or domain objects by default. Contract context can contain tokens, financial data, or user data. Use an allowlist of fields, mask/redact sensitive data, and restrict externally exposed details.

### 24.1. Logging Errors Should Not Accidentally Mask the Original Violation

If a checker detects `PostconditionViolation` and logging throws `MetricUnavailable`, the caller might only see the logger error. Define primary/secondary error handling, preserving secondary errors via `suppressed` where appropriate.

However, do not treat every audit failure as an ignorable secondary error: regulatory or security requirements may dictate different behavior.

## 25. Design by Contract Testing Matrix Through AOP

| Case | Precondition | Business/advice | Postcondition / invariant | Expected |
| --- | --- | --- | --- | --- |
| Valid input | True | Business runs once | True | Return result |
| Invalid input | False | Business does not run | Normal post not checked | Clear input error |
| Business returns wrong value | True | Body ran | Post false | Report violation, inspect actual state |
| Business throws before mutate | True | Throws exception | Exceptional guarantee | Original error/contract holds |
| Business throws after mutate | True | State partially changed | Basic invariant may still hold | Do not assume rollback |
| Advice modifies args before target | Boundary-dependent | Target receives different input | Public/target contracts may differ | Test both contract layers |
| Advice returns fallback | May be true | Target may not run | Fallback branch contract | Do not return fake success |
| Advice alters result after body | True | Body completed | Public post may fail | Outer checker catches it |
| Advice after body throws | True | Body succeeded | No normal return at outer layer | Do not mislabel as business error |
| Retry operation | True | Body may run multiple times | Post for logical operation | Do not duplicate side effects |
| Direct target call | Bypasses proxy | Body runs | Proxy checker bypassed | Architecture test detects it |
| Self-invocation | Receiver-dependent | Internal call | Inner method checker may be bypassed | Test actual proxy/weaving |
| Concurrent updates | True | Other thread interleaves | Snapshot may be stale | No false positives from race |
| Future returns before completion | True | Task runs later | Separate completion contract | Do not conclude from method return |
| Cleanup fails alongside root error | True | Business or checker throws | Secondary error also occurs | Cause/suppressed per policy |

### 25.1. Testing Excluded Paths Too

Do not only assert that the checker runs when a method matches the pointcut. Include **negative tests**:

- Out-of-scope methods are not intercepted.
- Constructors/internal helpers are not invariant-checked during intentional temporary inconsistency.
- DTOs/value objects not needing contract advice are not wrapped merely for having similar method names.
- Callers accessing the target directly are detected as bypasses if mandatory policy forbids it.

### 25.2. Checking Exception Order and Identity

If the design propagates the original `IllegalStateException` from the target, you can verify identity `caught == original` when the model allows it. If an advice wraps it, check `getCause()`, the error type contract, and permitted fields.

### 25.3. Checking Against Repeated Side Effects

When a checker detects a postcondition violation after mutation, an outer retry mechanism must not automatically re-run the mutation unless proven safe. Tests should count business executions and inspect final state.

## 26. Workflow for Applying Contracts to a Real AOP Codebase

1. **Write the contract first:** what are valid inputs, normal post, exceptional guarantee, and invariants?
2. **Choose the boundary:** public API, method execution, call site, task completion, or transaction?
3. **Define the pointcut:** select only operations with matching contracts, avoiding overly broad wildcards.
4. **Classify advice:** before, after-returning, after-throwing, finally, or around.
5. **Map precedence:** at which layer does the checker see inputs/results—before or after normalization/error translation?
6. **Select minimal snapshots:** which fields need `old` values, and are they safe under mutable/concurrent state?
7. **Design violation error types:** distinguish caller violation, implementation violation, and exceptional invariant violation.
8. **Preserve causal context:** cause/suppressed/trace ID; protect sensitive data.
9. **Test both success and failure paths:** including errors generated by advice itself.
10. **Measure runtime overhead:** reflection, snapshots, I/O, allocations, locking.
11. **Test bypass paths:** direct target, self-invocation, external objects, async tasks.
12. **Verify production requirements:** which checkers are mandatory vs. debug-only, and who can disable them?
13. **Evaluate recovery:** does detecting a violation require isolating the object, rolling back, or reporting an indeterminate state?
14. **Track API changes:** if the public contract changes, review callers and tests accordingly.

A short contract aspect cannot replace **defining what the contract means**. If `oldState`, outcome, or transaction boundaries are ambiguous, automated checking will produce unreliable results.

## 27. Common Misconceptions

**"A precondition is just an if-check before a method."** Insufficient. It is also part of the caller/supplier agreement and depends on position in the advice chain.

**"A passing postcondition means the program definitely has no bugs."** No. It proves certain checked properties at a specific boundary, not all other properties and side effects.

**"Invariants must hold after every instruction."** Not necessarily. Many invariants are defined at public/quiescent states.

**"If an exception occurs, all postconditions must still hold."** False. Normal postconditions and exceptional guarantees must be separated.

**"A postcondition violation will roll back state."** False. An exception from a checker does not automatically perform compensation.

**"Using after-returning always checks the final result the caller receives."** Not necessarily. An outer advice can still alter the result.

**"Checking contracts only on the target is enough for all aspects."** Not when advice changes args/results/errors or side effects.

**"An aspect on a proxy covers all calls to the class's methods."** Not if callers bypass the proxy or internal calls skip the interceptor.

**"Using Java `assert` always checks contracts in production."** False: assertions are usually off by default and cannot replace mandatory validation/security.

**"A snapshot reference to a mutable object is equivalent to an old-value."** Not if the object continues to be mutated.

**"A racing concurrent check proves the invariant is broken."** Insufficient if reads are not atomic or do not follow the consistency model.

**"A logging-only advice cannot break a contract."** It can throw errors, alter timing, cause reentrancy, or leak data.

**"Retrying every `ContractViolation` will fix the error."** Dangerous: it can duplicate side effects, mask bugs, or corrupt state further.

**"A Future returning normally means the task succeeded."** No. Method return and completion are two different points in time.

**"A checker verifying one property means the distributed system is consistent."** No. Consistency windows and guarantee scopes must be defined.

## 28. Practice Exercises with Answers

### Exercise 1. Precondition Outside or Inside Normalization?

The public API allows `id = "  A  "` and promises to trim it automatically. The target requires a trimmed id. Is placing a contract check requiring "no whitespace" outside normalization right?

**Answer:** It does not fit the stated public contract. The public checker should accept inputs promised to be supported, whereas the target checker can require normalized values.

### Exercise 2. Normal Post After Exception?

A method promises normal post `result == old + delta` yet throws `IOException` after updating state. Must the normal post hold?

**Answer:** Cannot be inferred. Check the exceptional guarantee. Perhaps only a basic invariant is promised; an exception does not automatically roll back mutations.

### Exercise 3. Bug Caused by After Advice?

The target returns the right result, but an after advice modifies the result to a wrong value. Will a checker inside that after advice detect the violation seen by the caller?

**Answer:** Not necessarily. An inner checker may only see the pre-transformation result. You need a checker at the public boundary or a dedicated contract for the result-transforming advice.

### Exercise 4. Retry After Postcondition Violation?

The target has committed a transaction, and the checker detects a postcondition violation and throws an exception. Should an outer retry call it again?

**Answer:** Not automatically. State and idempotency must be verified; `ContractViolation` usually indicates a bug needing fixing/investigation rather than a default transient failure.

### Exercise 5. Invariant Inside a Helper?

A helper temporarily sets `a=0` before updating `b`, then restores the invariant `a+b==10` before the public method returns. What can weaving the checker into every helper exit report?

**Answer:** It can report false positives if the contract only requires the invariant at public boundaries/quiescent states.

### Exercise 6. Race Condition?

T1 reads `old=10` and finishes adding 5; T2 adds 2 before T1 reads `new=17`. T1's check `new==old+5` fails. Can we conclude T1's implementation is wrong?

**Answer:** Not yet. Snapshot and post-check are not within an atomic boundary; an appropriate consistency model or synchronization is needed.

### Exercise 7. Caller Bypasses Proxy?

A class has contract advice on an interface proxy, yet the caller calls a target created with `new`. Is the advice guaranteed to run?

**Answer:** No, under a JDK proxy delegation model; the call does not go through the handler. A body-weaving tool may behave differently.

### Exercise 8. What Does After-Throwing Read?

An inner around advice converts `IOException` into `DomainUnavailable`, and outside it is an after-throwing checker. Which exception does the outer checker see?

**Answer:** It may see `DomainUnavailable` because that is the outcome of the continuation at the outer layer. Finding `IOException` may require `getCause()` if the original error was preserved.

### Exercise 9. Java `assert` Disabled?

If code only uses `assert amount > 0` and assertions are not enabled at runtime, is input guaranteed to be rejected when `amount=0`?

**Answer:** No. Mandatory validation must use a mechanism that always executes at the appropriate boundary.

### Exercise 10. Does a Fallback Have a Contract?

An update method returns `receiptId`. An around advice catches all exceptions and returns `"OK"`. Does matching the `String` type mean the contract is satisfied?

**Answer:** Not yet. A receipt must carry valid confirmation meaning; an error could have occurred after side effects or before commit. You need an explicit contract for the fallback branch or avoid supplying a fake-success fallback.

## 29. Checklist Before Deploying a Contract Aspect

- [ ] Documented preconditions for the public API.
- [ ] Normal postconditions with expected result/state and necessary `old` data.
- [ ] Invariants at proper boundaries, not blindly checking intermediate states.
- [ ] Separate exceptional guarantees, without assuming rollback.
- [ ] Distinguished target contract, advice contract, and composed/public contract.
- [ ] Identified which advices can modify args, results, exceptions, or state.
- [ ] Mapped ordering/precedence between the contract checker and other aspects.
- [ ] Not accidentally checking postconditions before an outer advice modifies the result.
- [ ] Not retrying `ContractViolation` without specific justification and safety mechanisms.
- [ ] Old-state snapshots that cannot be mutated and match the concurrency model.
- [ ] Checked overflow/precision/timezone when predicates involve such data.
- [ ] Contract checks have minimal side effects and do not trigger unintended reentrancy.
- [ ] No global mutable state holding per-invocation context.
- [ ] Tests for direct target calls, self-invocation, and weaving/proxy coverage.
- [ ] Tests for business errors, advice errors, postcondition errors, and cleanup errors.
- [ ] Tests for post-mutation violations showing state does not auto-rollback.
- [ ] Concurrent/async tests if the operating boundary involves them.
- [ ] Safe policies for error types, cause/suppressed, and telemetry.
- [ ] Protected sensitive data when logging contract context.
- [ ] Mechanism to handle objects left in an invalid state after a violation.
- [ ] Measured snapshot/checker overhead on realistic workloads.
- [ ] Not relying on disableable Java assertions for mandatory validation.
- [ ] Process for evolving contracts alongside versions and regression tests.
- [ ] Defined authority for toggling checkers per contract category.
- [ ] Ensured core invariants remain protected at a reliable trust boundary.

## 30. Summary

**A precondition states when an operation is allowed to run; a postcondition states what the operation promises upon finishing along a defined path; an invariant states what state is considered valid at appropriate observation boundaries.**

In AOP, these conditions must be viewed as **contracts of the entire execution path**, not just contracts of the business method body. Before advice can reject before the target; around advice can alter inputs, skip `proceed`, retry, or return fallbacks; after advice can modify results or throw after state has already changed. Consequently, advice ordering, `try/catch` scopes, where old/new state is checked, and exception types all affect correctness.

A durable solution combines **explicitly written contracts**, **checks at appropriate boundaries**, **separate guarantees for exception paths**, **tests covering both bypass paths and side effects**, and an understanding of concurrent/async execution. Detecting a violation is evidence that action is required — **not evidence that the operation was undone**.
