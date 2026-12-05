# Dispatch Order When Multiple Components Share a Method

A Spring Data repository can be composed of the store's standard implementation, module-supplied extension components, and multiple custom fragments. When multiple components provide a matching method, the repository proxy must determine where to execute the call.

In Spring Data's composition mechanism, custom fragments take precedence over the base implementation and corresponding repository aspects. When multiple custom fragments contribute the same method signature, fragment declaration order is an important part of the dispatch contract: the matching fragment placed earlier is selected first.

This lesson belongs to the **Proxies and Components** chapter and explains how to read this ordering, construct observable examples, and avoid confusing implementation selection with interceptor chains, declared queries, or Java default method rules.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish the repository proxy, fragments, the base implementation, and interceptors wrapping calls.
- Predict the outcome when two fragments share a method.
- Explain why a fragment can override a standard CRUD method.
- Recognize that selecting a fragment does not mean every fragment gets called.
- Distinguish multiple implementation candidates for a single fragment from method overlap between two fragments.
- Design meaningful dispatch tests while keeping store module boundaries clear.

## 2. A Repository Does Not Necessarily Have Just One Simple Target

Consider a repository built from these parts:

```text
Repository interface
        |
        v
Repository proxy
        |
        +-- call handling and related interceptors
        |
        v
Composition of implementations
        +-- custom fragment A
        +-- custom fragment B
        +-- module extension components, if any
        +-- store base implementation
```

The base implementation supplies standard operations supported by the module. Custom fragments add or replace behavior for specific methods. Module extension components may supply another group of capabilities, such as a corresponding query executor when configured.

In Spring Data documentation, you may see the term **repository aspect** for capability components brought into a repository. Do not assume this term plays the exact same role as a Spring AOP advice that logs or measures duration.

Separate two questions:

1. Which cross-cutting handlers wrap the call, such as transactions or exception translation?
2. Which implementation executes the method the repository is dispatching?

A single call may pass through multiple interceptors while selecting only one implementation fragment to execute that method's body.

## 3. Precedence Rules in Composition

For a method recognized as an implementation method with matching custom fragments, the ordering can be read as follows:

| Group | Interpretation |
| --- | --- |
| Custom fragment | Takes higher precedence than the base implementation and corresponding repository aspects |
| Multiple matching custom fragments | Fragment declaration order determines which fragment is evaluated first |
| Module-supplied components | Coordinated by the module's repository factory and composition |
| Base implementation | Supplies standard behavior when the method routes to base and is not overridden by a matching custom fragment |

The most important rule for application code is that **an earlier custom fragment can decide behavior when signatures overlap**.

This is not a rule that sorts every bean in the container by name. Nor is it a guarantee that every interceptor, default method, and query method sits in a single list readable by `extends` order.

The main example in this lesson uses abstract methods implemented by custom fragments. That makes the composition mechanism directly observable.

## 4. Example: Two Fragments Both Having `describe`

Assume a `Customer` model is mapped for MongoDB and the repository uses `MongoRepository`. The public types below live in separate files in the same package `example.customer.repository`, except for the imported domain model.

### 4.1. Fragment for Display Description

```java
package example.customer.repository;

public interface DisplayDescription {
    String describe(String customerId);
}
```

Implementation following the fragment `Impl` suffix convention:

```java
package example.customer.repository;

public class DisplayDescriptionImpl implements DisplayDescription {
    @Override
    public String describe(String customerId) {
        return "display:" + customerId;
    }
}
```

### 4.2. Fragment for Audit Description

```java
package example.customer.repository;

public interface AuditDescription {
    String describe(String customerId);
}
```

Implementation:

```java
package example.customer.repository;

public class AuditDescriptionImpl implements AuditDescription {
    @Override
    public String describe(String customerId) {
        return "audit:" + customerId;
    }
}
```

Both methods share the same name, parameter types, and return type. Java allows a repository to inherit such compatible abstract declarations.

### 4.3. Repository Declaring Fragments in a Given Order

```java
package example.customer.repository;

import example.customer.model.Customer;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerRepository
        extends MongoRepository<Customer, String>,
                DisplayDescription,
                AuditDescription {
}
```

When implementations are discovered and composition is properly built, the call:

```java
String result = repository.describe("c-001");
```

has the expected result:

```text
display:c-001
```

`DisplayDescription` is declared before `AuditDescription` in the custom fragment group, so its matching implementation is chosen first.

`MongoRepository` appearing first in the `extends` clause does not mean the base implementation takes priority over custom fragments. You must read it according to Spring Data's composition mechanism, not just as a flat left-to-right list of every Java interface.

### 4.4. Swapping the Order of the Two Fragments

If you replace the declaration of the same repository with:

```java
public interface CustomerRepository
        extends MongoRepository<Customer, String>,
                AuditDescription,
                DisplayDescription {
}
```

the expected result changes to:

```text
audit:c-001
```

This is an alternative to the previous declaration, not a request to create a second repository with the same name.

Changing fragment order can change runtime behavior without causing a compile error. Therefore, with intentional signature overlap, inheritance order should be treated as an impactful design decision.

## 5. Conditions for the Example to Actually Go Through the Repository Proxy

Instantiating `new DisplayDescriptionImpl()` yourself and calling `describe` only tests that implementation. It does not test how Spring Data discovers and orders fragments.

To observe composition in a practical application, you need:

- The store module and compatible dependency set.
- Properly mapped domain model.
- Repository scanning enabled for the repository package.
- Fragment implementations detected via the corresponding convention or configuration.
- Store infrastructure needed to create the repository.
- Calls routed through the repository bean provided by Spring Data.

A minimal MongoDB model to illustrate metadata:

```java
package example.customer.model;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "customers")
public class Customer {
    @Id
    private String id;

    private String name;

    protected Customer() {
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

An enabling configuration could be:

```java
import example.customer.repository.CustomerRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

@Configuration
@EnableMongoRepositories(basePackageClasses = CustomerRepository.class)
public class CustomerRepositoriesConfiguration {
}
```

The configuration assumes an appropriate MongoDB template/client is already present and the configuration class is loaded by the context. The `describe` method in the example returns a string to observe dispatch; it performs no document read/write operations.

If a project changes the implementation lookup suffix or registers implementations explicitly, ensure the fragments are composed properly before analyzing call order.

## 6. Selecting One Implementation Does Not Mean Calling Both

With `DisplayDescription` declared first, the conceptual flow is:

```text
repository.describe("c-001")
        -> finds matching implementation via composition
        -> selects DisplayDescriptionImpl.describe
        -> returns "display:c-001"
```

There is no default flow like:

```text
DisplayDescriptionImpl.describe
        -> AuditDescriptionImpl.describe
        -> merges both results
```

The second fragment is not automatically invoked to add side effects or results to the same call.

This matters when a fragment's name makes it feel like a mandatory step. If a fragment performs validation or audit logging and sits after another fragment with the same signature, you cannot rely on its declaration in the repository to conclude that step always runs.

If the business requirement needs both a display description and audit logging, you can:

- Use two methods with clear role names, such as `describeForDisplay` and `describeForAudit`.
- Write a service that coordinates both operations.
- Write a combined implementation with dependencies on the separate components and invoke them explicitly.
- Use appropriate advice if the requirement is genuinely cross-cutting behavior wrapping calls, with clear configuration and scope.

Choose a solution based on behavioral semantics, not out of a desire to exploit a signature conflict.

## 7. No Automatic Fallback Once a Fragment Is Selected

Some common misconceptions:

| Behavior of selected fragment | What must NOT be assumed |
| --- | --- |
| Returns `null` | The proxy will try the next fragment |
| Throws `UnsupportedOperationException` | The proxy will fall back to the base implementation |
| Throws a data access error | Another fragment automatically retries the operation |
| Only logs and returns | The base method body will still run afterward |

Once a matching implementation is selected and executed, the result or exception of that execution path is handled by the repository/proxy mechanism. Composition does not interpret `null` as "I could not handle this, please try the next component".

If fallback is needed, you must define the condition and implement it explicitly. When a fallback involves write operations, you must also check whether part of the work already occurred to avoid unintended duplicate execution.

Likewise, do not treat fragment order as a retry-on-error mechanism. Retry and implementation selection are two distinct decisions.

## 8. Custom Fragments Can Override Standard CRUD Methods

A common need is adding rules around `save`. A fragment can declare the corresponding signature:

```java
public interface CustomizedSave<T> {
    <S extends T> S save(S entity);
}
```

The repository selects the fragment:

```java
import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerRepository
        extends MongoRepository<Customer, String>,
                CustomizedSave<Customer> {
}
```

In this approach, an implementation of `CustomizedSave` must be composed properly. The matching `save` signature lets the custom fragment take precedence over the corresponding base method.

The declaration snippet only shows the contract and override mechanism. It does not yet provide a data-saving algorithm. The implementation must perform validation, persistence operations, and return results fitting the application's goals.

### 8.1. Method Matching Is About Signatures, Not Just Names

You must match:

- Method name.
- Parameter list and types.
- Generics and how the method maps onto the concrete domain type.
- Compatible return type per Java rules and the repository API.

Do not change it to `save(Object value)` or a similar-looking method and assume it overrides the exact operation callers invoke. With generics, pay close attention to erasure, bridge methods, and the original contract signature.

Use `@Override` in the implementation so the compiler helps verify contract implementation. Afterward, still confirm repository composition with a real invocation.

### 8.2. Overriding Means Taking Responsibility for Semantics

If a custom implementation replaces the save path, evaluate:

- How new versus existing entities are distinguished.
- ID, version, and the returned post-save object.
- Related callbacks, auditing, and converters.
- Transactions and optimistic/concurrent update control.
- Error handling.

An implementation calling store APIs directly may behave differently from the base repository. Do not assume it is an identical copy of every base behavior without explicitly verifying the execution path.

Overriding `save` also does not automatically override `saveAll`, specialized update operations, or every other write path. If a rule must apply to all data, list every write path that must be covered.

## 9. Avoid Calling Back Into the Same Proxy to Reach the "Base Method"

Suppose a custom fragment handles `save` and calls `repository.save(entity)` on the very same repository bean injected into it.

The flow can become:

```text
repository.save
    -> custom fragment save
        -> repository.save
            -> custom fragment save
                -> ...
```

That re-enters the same dispatch mechanism rather than requesting "call the next base part". The consequences can be recursion, bean creation issues, or unintended behavior.

If delegation is needed, use a dependency with clear responsibility, such as a separate persistence component or an appropriate store operation API. With JPA this may involve `EntityManager`; with MongoDB this may involve `MongoOperations`. Semantics and transactions must be designed per store.

If the need is to change base behavior across multiple repositories, a custom repository base class mechanism may be preferable to wiring a chain of fragments to mimic `super`.

The exact extension approach depends on the module. There is no universal "next fragment" call achieved merely by calling back into the repository interface.

## 10. Repository Aspects Differ from Call-Wrapping Interceptors

A module can supply a component implementing a group of extension methods. In composition, custom implementations take higher precedence than corresponding repository aspects, per the mechanism supported by Spring Data.

Meanwhile, transaction advice, exception translation, or tracing can wrap the invocation. They are not by default competing candidates taking turns returning results for the same method in the fragment list.

```text
Advice/interceptor wrapping the call
    -> method dispatch
        -> selected implementation
    <- result or exception
<- post-call processing if advice mechanism applies
```

Therefore:

- A selected fragment does not make all other interceptors disappear.
- An advice running first does not mean its fragment implementation has higher precedence.
- `@Order` on an AOP component does not automatically alter custom fragment order from the repository declaration.
- Changes to fragments must be tested alongside actual transaction configuration and resources when the behavior writes data.

Inspect the actual configured mechanism before applying any ordering rule.

## 11. Default Methods and Query Methods Have Separate Handling Paths

### 11.1. Default Methods Are Subject to Java Rules First

If two unrelated interfaces provide conflicting default methods, Java generally requires the inheriting interface or class to resolve the conflict with an appropriate declaration.

You cannot expect Spring Data to use fragment order to fix an inheritance relationship whose Java code does not even compile.

In a repository proxy, default methods have their own handling mechanism. Do not treat a default method body as a custom fragment implementation automatically ordered by the same rule as the `describe` example.

If you want behavior to be replaceable via fragments, an abstract method paired with an explicit fragment implementation is usually easier to reason about than mixing multiple default bodies and overlapping implementations.

### 11.2. Derived Queries and Annotated Queries Must Be Classified Properly

A method without an implementation can be treated by the module as a query method and handled via a derived query or declared query.

When a matching custom implementation exists, the method may follow the implementation composition path. Yet explicit query annotations and module metadata also participate in classification and execution.

Do not use the fragment precedence table to conclude every method with `@Query` or every default method is always replaced by a fragment. For such combined cases, check the mechanism of the specific module and version line in use.

An easily testable design chooses clearly: is this method owned by a custom implementation, or by the query mechanism? Avoid assigning multiple overlapping dispatch intents to the same signature without a specific need.

## 12. Two Kinds of Ambiguity That Require Different Fixes

### 12.1. Two Different Fragments Contribute the Same Method

For example, `DisplayDescription` and `AuditDescription` both have `describe(String)`. This is a composition ordering question between two identified fragments.

Within that scope, custom fragment declaration order is the basis for predicting the selected implementation.

### 12.2. One Fragment Has Multiple Implementation Candidates

For example, there is only one interface `DisplayDescription`, yet multiple classes or beans prevent the implementation lookup mechanism from uniquely determining the desired candidate.

This is a problem of **discovering and binding an implementation for a single fragment**. Check naming conventions, scan scope, bean names, and registration configuration supported by the module.

Changing `DisplayDescription`'s position in `extends` does not tell Spring which of its own multiple implementation classes to pick.

| Question | Mechanism to inspect |
| --- | --- |
| Which implementation does Fragment A use? | Implementation discovery and registration |
| Does Fragment A or B handle an overlapping method? | Fragment composition ordering |
| Which repository bean does a service receive? | Injection, qualifiers, or bean selection |
| Which advice wraps the call? | AOP configuration and corresponding interceptor ordering |

Distinguishing these questions keeps you from using `@Primary` or renaming beans to solve what is actually a fragment ordering problem.

## 13. Verifying Dispatch Order with Observable Results

For the `describe` example, a meaningful test obtains the real repository bean and asserts the result:

```java
assertEquals("display:c-001", repository.describe("c-001"));
```

This assertion assumes the configuration uses the order `DisplayDescription`, then `AuditDescription`. If the design intentionally swaps the order, the expectation must change to match the new contract.

If you need to prove the second fragment was not invoked, you can supply a call recorder in the test fixture, such as an injected recorder. Avoid inferring from a correct return value that all unintended side effects are guaranteed absent.

Scenarios to consider as needed:

| Scenario | Result to verify |
| --- | --- |
| Two custom fragments share a method | Implementation is selected in the designed order |
| Preceding fragment throws an error | Does not automatically fall back to the next fragment outside the contract |
| Custom fragment overrides `save` | Custom path is actually invoked and write semantics are correct |
| Base method is not overridden | Standard behavior still works properly |
| Multiple implementation candidates exist | Configuration selects the right implementation or reports ambiguity clearly |
| Related advice or transactions exist | Wrapping behavior and resource boundaries still meet requirements |

Do not check only the proxy class name or the number of interfaces the proxy implements. Those details do not reveal which implementation executes the call.

Similarly, a unit test instantiating a fragment directly only verifies that fragment's logic. It does not replace testing the composition configuration.

## 14. Diagnostic Procedure for Calls Reaching the Wrong Component

### Step 1: Identify the Exact Method the Caller Invokes

Record the name, parameter types, generics, and interface type visible at the call site. Distinguish overloads from truly matching signatures.

### Step 2: List Components with Matching Implementations

Include custom fragments, the base implementation, and related module extension components. Check default methods or query annotations if present.

### Step 3: Check Discovery Before Checking Order

Verify each fragment is bound to the intended implementation. A class with a similar name that was not composed into the repository will not participate in dispatch.

### Step 4: Read the Custom Fragment Declaration Order

If multiple fragments match, determine which fragment comes first. Check whether changing the order would be an intentional behavioral change.

### Step 5: Inspect Delegation Paths

Look for calls looping back into the same repository proxy, assumed fallbacks, or fragments that only log without actually invoking the next component.

### Step 6: Inspect Results and Side Effects

Observe return values, exceptions, and required data operations. For writes, also inspect transactions, versioning, auditing, or callbacks if business logic depends on them.

## 15. Designing So Order Has Clear Meaning

Not every conflict needs to be eliminated. Intentionally overriding `save` is a valid example. What to avoid is accidental conflict carrying two different business meanings.

Some options:

| Need | Design to consider |
| --- | --- |
| Replace a base operation | Custom fragment with matching signature and complete implementation |
| Two operations with distinct meanings | Two method names with clear roles |
| Need multiple steps to run in sequence | Service or explicit coordinating implementation |
| Need wrapping logging/timing | Appropriate advice with clear scope and rules |
| Need to replace base across many repositories | Module's repository base class mechanism |
| Only want to reuse a few utilities | Shared component invoked directly where appropriate |

If you maintain overlapping signatures across multiple fragments, document the reason for precedence and protect that behavior with meaningful tests. Reordering an interface list to make it "look neater" can change which implementation gets selected.

## 16. Practice Scenario

A repository has `ValidationSave`, `AuditSave`, and base CRUD all providing `save`. The team expects validation, audit logging, and then saving data to run in sequence merely by declaring both custom fragments.

Under implementation selection mechanics, this expectation does not hold automatically. The higher-precedence matching fragment may handle the entire call, while the subsequent fragment is never called for that same method.

The design must clarify:

1. Which operation must validation precede?
2. Does auditing reflect write intent, a successful write, or a completed transaction?
3. Who performs the actual persistence operation?
4. On error, what gets rolled back or needs separate handling?
5. If `saveAll` or direct update paths exist, are the rules still enforced?

You can place the steps in a coordinating implementation or an appropriate service using separate validation and audit components. Then order is expressed via explicit calls, rather than relying on an assumption that all fragments sharing a method automatically chain together.

## 17. Self-Check Questions

### Question 1

Two custom fragments both declare abstract method `describe(String)`. Fragment A is declared before B. Are both automatically called for a single repository invocation?

**Suggested answer:** No. In a matching composition, the prioritized fragment's implementation is selected; ordering does not automatically build a pipeline calling both A and B.

### Question 2

The selected fragment returns `null`. Does Spring Data try the next fragment by default?

**Suggested answer:** No. `null` is that implementation's return value, not a universal fallback signal.

### Question 3

Why is calling `repository.save` from a custom fragment not the way to invoke base `save`?

**Suggested answer:** The call re-enters the same proxy and may be dispatched back to that very fragment, causing recursion. An explicitly designed delegation path is needed.

### Question 4

Does `@Order` on an advice automatically change custom fragment order in a repository?

**Suggested answer:** No. Advice ordering and implementation composition ordering are two separate mechanisms.

### Question 5

A single fragment has two implementation candidates. Does changing the fragment's position in `extends` resolve which implementation is selected?

**Suggested answer:** No. Fix discovery or implementation registration for that fragment first; only then consider ordering across fragments.

### Question 6

A default method conflict prevents Java from compiling. Can you wait for the repository proxy to pick by fragment order?

**Suggested answer:** No. You must satisfy Java's default method inheritance rules before any runtime proxy can exist.

### Question 7

Is overriding `save` enough to prove all write paths are validated and audited identically?

**Suggested answer:** Not enough. You must identify other write paths and the semantics of the selected implementation, including callbacks, transactions, and store mechanisms.
