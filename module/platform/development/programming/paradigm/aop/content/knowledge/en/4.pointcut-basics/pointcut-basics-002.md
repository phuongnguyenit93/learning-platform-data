# Scoping Pointcuts by Package, Module, or Component in AOP

A **pointcut** is a rule that selects the interception points (*join points*) where the additional behavior (*advice*) of an *aspect* is applied. The practical problem is not only "when should advice run?" but also **"which exact part of the program is allowed to be affected?"**. A timing policy meant only for the order-processing layer should not accidentally run inside object-construction code, external libraries, or unrelated compute-intensive components.

Scoping pointcuts by **package**, **module**, or **component** helps express application boundaries, reduces unintended interference, and clarifies policy ownership. However, the scope that **matches according to the rule** and the scope **actually intercepted by the AOP mechanism** are two things that must be verified separately. Pointcut syntax, supported join point kinds, and weaving behavior depend on the specific technology.

## 1. What Should You Understand After This Lesson?

- Why broader pointcuts are more prone to side effects, and why overly narrow pointcuts easily miss behaviors that need observation.
- How to construct scope conditions by package name, class/type, logical module, or component with an explicit contract.
- How to distinguish a Java package, an architectural module, and a Java Platform Module System (JPMS) module; avoid mistaking packaging mechanisms for a pointcut language.
- How to distinguish the location of the **code containing the join point** from the **target type/object** and the **caller**, because all three filters can yield different results.
- How to combine scope conditions with operation conditions, such as executing a request-handling method, rather than relying solely on package names.
- Understand the limits of proxies, bytecode weaving, internal call paths, access permissions, and testability.
- Verify scope yourself through a Java 17 example and a matrix of success cases, out-of-scope cases, bypassed call paths, and architectural changes.

## 2. Foundational Mindset: Select the Right Points, the Right Part of the Program

Suppose an application consists of:

```text
app
├── catalog          (product lookup)
├── order            (order processing)
│   ├── application  (task orchestration)
│   └── domain       (business rules)
├── payment          (payment interactions)
├── reporting        (reporting)
└── observability    (technical monitoring)
```

This is an **architectural module diagram**; it does not assert that every branch must be a Java package or a JPMS module.

We want to record the duration of operations belonging to `order.application`, without measuring every computation in `order.domain` and without recording reporting operations. A proper pointcut must express two layers of conditions:

1. **Which kind of join point?** For example, executing a method supported by the AOP mechanism.
2. **Which scope does the join point belong to?** For example, methods in a group of types handling order tasks.

Knowing only that a component "belongs to order" is not enough: inside it there may be internal methods called millions of times; applying advice everywhere can create huge overhead and telemetry volume.

### 2.1. Pointcut, Advice, and Weaving Do Three Different Jobs

| Concept | Responsibility |
| --- | --- |
| **Join point** | An execution point that can be intercepted under the AOP model in use |
| **Pointcut** | Selects a set of join points via conditions on operation kind, type, name, scope, or context |
| **Advice** | Behavior executed before, after, or around the selected points, depending on technology |
| **Aspect** | Encapsulates a policy consisting of a pointcut together with additional behavior |
| **Weaving / runtime integration** | Injects the policy into the execution path at selected and supported points |

For example, the pointcut "public method executions in the order-handling group" is a **filter**. It does not yet state whether to log, measure time, or check permissions; that belongs to advice. Likewise, merely declaring a pointcut does not guarantee the program runs advice: code or calls must actually pass through the integration mechanism.

### 2.2. Application Scope Differs from Access Control

A package or JPMS module helps organize and enforce certain source-level access relationships. A pointcut condition only describes **where to select AOP behavior**. It does not automatically become a security boundary, transaction boundary, or mandatory access-control enforcer. If an execution path is not intercepted, the policy may not run on that path.

## 3. Scoping by Package

In Java, the `package` declaration defines the package of a type. For example:

```java
package example.order.application;

public final class SubmitOrderService {
    public void submit() {
        // Order orchestration logic.
    }
}
```

A policy might select join points inside types belonging to `example.order.application`. What needs to be determined is whether this means **only that exact package** or **also subpackages** like `example.order.application.internal`.

### 3.1. Exact Package vs. Subpackage Tree

Two condition styles usually need to be distinguished:

- **Exact package:** only types residing directly inside `example.order.application`.
- **Package subtree:** types in `example.order.application` and packages starting with `example.order.application.`.

In Java, `example.order.application.internal` is a **separate package**, not a member of `example.order.application` in terms of package-private access rules. Dot-separated naming conventions are useful for organization and selection expressions, but they do not automatically create access-inheritance relationships between two packages.

Also avoid filtering with a prefix missing the dot:

```java
name.startsWith("example.order")
```

That expression also selects `example.ordersystem`. If you want to include the root package and subpackages, the proper description is:

```java
name.equals("example.order") || name.startsWith("example.order.")
```

This is an **illustrative Java string condition**, not standard pointcut syntax for every AOP technology.

### 3.2. Filter by Where the Type Is Defined, Where It Runs, or Where It Is Called?

Suppose code in `example.order.application` calls `example.payment.PaymentClient.charge()`.

A condition "join point resides **inside `order.application` code**" can select the `charge()` **call** site on the order side, if the model supports *method call join points*. A condition "method execution of type **`PaymentClient`**" instead inspects the target method side, belonging to payment. The two conditions differ even though both participate in one call.

Therefore, you must determine:

- **Lexical location of the join point:** Which type does the bytecode/code containing the execution point belong to, and where does it sit?
- **Declaring type of method/field:** Which component defines the member being called or accessed?
- **Actual type of the object:** The called object might be a subclass, delegate, or proxy in another package.
- **Caller:** The site issuing the call may lie outside the target component's package.

An expression relying solely on `target.getClass().getPackageName()` filters by the **runtime target class**; it is not synonymous with selecting every join point written inside a package. Many scoping bugs begin by confusing these two concepts.

### 3.3. Example Selection Syntax in a Specific AOP Model

Some pointcut languages, such as AspectJ's, have concepts like `within` and `execution`. The two expressions below **merely illustrate that model's syntax**; they are neither standalone Java nor universal syntax applicable to every tool:

```text
within(example.order.application..*)
execution(* example.order.application..*.*(..))
```

Conceptually:

- `within(example.order.application..*)` selects join points whose **lexical location** is inside types belonging to the specified package/package tree, according to the tool's semantics.
- `execution(* example.order.application..*.*(..))` selects **method execution** join points matching the type and name/signature pattern. This is a point set with a more specific operation kind.

The `..` symbol has a specific meaning in this type-pattern language; you should not carry it over into a Java `startsWith` expression or a different pointcut system without verifying the syntax.

Selecting by package **does not necessarily** include inherited methods or dynamically generated proxy classes as originally intended. Test every runtime type and call boundary your application uses.

### 3.4. When Is Filtering by Package Appropriate?

It fits well when packages reflect a **consistently maintained architectural boundary**: for example, a package containing only application entry points where every operation needs measurement. If the same policy applies to classes across multiple packages, a rule based on role or contract may be clearer.

Do not use package name as the sole condition if one package holds public APIs, internal algorithms, data models, and event emitters together. That scope is too broad for many kinds of advice.

## 4. Scoping by Module: Define What "Module" Means

In real projects, "module" has several meanings:

| Usage | Example | Meaning of Boundary |
| --- | --- | --- |
| **Logical/architectural module** | `order`, `payment`, `reporting` | A group of responsibilities organized by business or technical domain |
| **Build/artifact module** | A separate JAR library or build subproject | Unit of compilation, packaging, and dependency |
| **JPMS module** | `module example.orders { ... }` | Official Java module unit with dependency declarations and package exports |
| **Deployment unit** | A service running as an independent process | Process/network boundary and deployment lifecycle |

**Do not assume** a "module-scoped" pointcut condition understands all four meanings. An AOP tool might only understand types/packages, or provide filters by class origin, module descriptor, class loader, artifact, or custom metadata.

### 4.1. Logical Module

An `order` module might contain multiple packages:

```text
example.order.api
example.order.application
example.order.domain
example.order.infrastructure
```

Scoping by logical module can be realized through:

- A **group of packages** following a stable convention;
- A shared **type contract** for monitored entry points;
- Metadata such as role-marking annotations;
- An explicit list of components permitted to receive the policy;
- Configuration rules of the weaver, if supported.

These are different ways to express **the same architectural boundary**. Choose what best fits the module owners and API stability. Avoid writing a pattern matching all of `example.order..` just because the module is named order, if the policy truly applies only to inbound APIs.

### 4.2. Java's JPMS Modules

Java 9 and above provide the **Java Platform Module System (JPMS)**. Example of a simple module descriptor:

```java
module example.orders {
    exports example.orders.api;
}
```

This is an **illustrative** `module-info.java` file, requiring matching packages and compilation in a valid module layout. `exports` allows other modules to access `public` types in the exported package under JPMS rules; it **does not** mean every method in that package is automatically intercepted by an aspect.

In code running on the JVM, you can inspect a class's runtime module via `SomeType.class.getModule()` and its name via `getName()`; the name can be `null` for an unnamed module. This is information for building filters **when the mechanism permits**, not a universal pointcut operation.

Concepts to distinguish:

- **`requires`** describes a module dependency that is read.
- **`exports`** exposes `public` types in a package for access by other modules under module rules.
- **`opens`** relates to deep reflection capability for an opened package.
- **Weaving/instrumentation** has its own capabilities and requirements; do not infer "exported means woven" or "not exported guarantees not woven."

Bytecode transformation tools, reflection, and class loading may face different access and module restrictions. Check specific documentation and test with the **actual module path configuration**, rather than testing only on the classpath.

### 4.3. Build Modules and Artifact Boundaries

A standalone artifact determines which classes are compiled/packaged or supplied to the weaver. However, JAR filenames, subproject names, or source directories do not automatically appear in the join point model. To apply an aspect to classes in an artifact, you must configure the **scope of classes loaded or transformed**, and then verify the actual join points inside those classes.

Situations can occur where dependency classes are packaged together, or a class is loaded from a different class loader, causing "JAR boundary" and "package boundary" not to align.

### 4.4. Deployment Units

If `payment` is a service in a separate process, weaving inside the `order` process **cannot automatically intercept bytecode running in the payment process**. You can measure HTTP or RPC calls on the **client side** of order, but that differs from directly measuring every method inside payment.

Across network boundaries, distinguish pointcuts inside each process's code from trace-context propagation mechanisms between services. This is an architectural choice; giving two services similar names does not create a cross-process pointcut.

## 5. Scoping by Component or Role

A **component** here is a piece of software with a defined responsibility/contract: a command handler, external connector, price calculator, or event writer. A component can be a class, group of classes, or interface; it need not coincide with a package or artifact.

Scoping by role is often more resilient than filtering by package names when architecture or directory layout changes.

### 5.1. Selecting by Interface or Type

Suppose inbound tasks all implement:

```java
public interface CommandHandler<C, R> {
    R handle(C command);
}
```

This is an **illustrative code snippet**, not a full program. A mechanism supporting type filtering can select executions of `handle` belonging to the `CommandHandler` family rather than "every method in the application package." The policy meaning becomes concrete: it applies at the **command-handling boundary**.

Still, distinguish:

- Does the mechanism select by **declared type**, **runtime type**, or which inheritance relationship?
- If a class implements multiple interfaces, which methods get selected?
- When delegates/proxies exist, does the runtime type alter the condition?
- If the selected point is **method execution**, does an internal call to another method automatically produce a supported point?

Do not infer solely from `instanceof CommandHandler` that every call on that object is already woven.

### 5.2. Selecting by Annotation/Metadata

A marker can signify a role:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface ObservedComponent {}
```

This is an **illustration of a marker type**, which must be placed in `ObservedComponent.java` if compiled. An AOP tool can have selection rules based on annotations, provided the join point kind and metadata reading are supported.

An annotation marks the **intent** to apply a policy; it does not transform code on its own or guarantee calls pass through advice. Subclasses, dynamic proxies, or components instantiated outside the expected path may require separate verification.

### 5.3. Selecting by Explicit Component List

If a policy is highly sensitive, an exact list of type names, functions, or ports may be easier to audit than an overly broad automatic filter. The trade-off is having to update the list when adding new components. This works well when application points must be approved case by case.

In summary, selecting by **package** answers "in which code area?", selecting by **module** answers "in which management unit?", and selecting by **component** answers "playing which role?". A good pointcut typically combines these criteria with operation conditions.

## 6. Combining Conditions: Scope + Operation Kind + Exclusions

A single scope condition may not suffice. For a timing policy, the desired rule is usually:

```text
Select join point when:
  1. It is a method execution supported by the mechanism;
  2. The method belongs to the command-handler group of the order module;
  3. The method represents an entry point to measure;
  4. It does not belong to the monitoring system's own code;
  5. It is not an unrelated internal technical helper.
```

That is a **logical specification**, not syntax for a specific AOP framework. The Boolean condition can be viewed as:

```text
SELECT = JOIN_POINT_KIND
         AND MODULE_SCOPE
         AND COMPONENT_ROLE
         AND INCLUDED_OPERATION
         AND NOT EXCLUDED_INTERNAL
```

By combining them, the same module can contain many components while only **public entry points** are intercepted. Exclusion conditions also help avoid logging recursively when the logger itself runs.

### 6.1. Inclusion and Exclusion Rules

**Inclusion** conditions specify the target set to measure. **Exclusion** conditions can skip tracing code, low-level utility functions, basic object methods, or sensitive call paths.

However, do not start with "everything" and exclude an endlessly growing list. If the target set is well known, a narrow inclusion expression named by role is usually easier to verify.

### 6.2. Static Decision Points and Dynamic Conditions

Conditions by package, type, or signature can often be evaluated at configuration or weaving time, depending on technology. Conditions based on **arguments, object state, or execution context** must be checked at runtime.

For example: on the same `CommandHandler`, measure only commands that have diagnostics enabled. Here, the role selection part can be static; the "is diagnostics enabled?" part is dynamic. Dynamic conditions can add overhead and risk differing selection across runs. Clearly specify what must be observed *always* and what is measured only conditionally.

### 6.3. Call Paths and Weaving Scope Determine the Final Result

A pointcut description can select the right class yet still **not run advice** if:

- The class or join point lies outside the bytecode scope processed by the weaver;
- The call path goes directly to the target object instead of through a proxy;
- An internal call does not loop back through that object's proxy;
- The operation point (field access, constructor, private/static call, etc.) is unsupported by the technology;
- The class was loaded before the class-load transformer took effect;
- Module, class loader, or access configurations prevent the mechanism from working as expected.

**Matched scope ≠ effective interception.** This is a distinction that must be verified in a real program.

## 7. Java 17 Example: Applying Policy Only to the Billing Package

The example below uses a **JDK dynamic proxy** to simulate a policy applied only to components in the `example.billing` package. This is a runtime **interface-call** wrapping mechanism. It is useful for learning how to express *scope*, but it is **not a weaver capable of intercepting every join point**.

Create the file structure:

```text
src/
└── example/
    ├── Work.java
    ├── ScopeDemo.java
    ├── billing/
    │   └── ChargeWork.java
    └── reporting/
        └── ReportWork.java
```

### 7.1. Shared Interface

File `src/example/Work.java`:

```java
package example;

public interface Work {
    String execute();
}
```

### 7.2. Component in the Monitored Package

File `src/example/billing/ChargeWork.java`:

```java
package example.billing;

import example.Work;

public final class ChargeWork implements Work {
    @Override
    public String execute() {
        return "Payment processed";
    }
}
```

### 7.3. Out-of-Scope Component

File `src/example/reporting/ReportWork.java`:

```java
package example.reporting;

import example.Work;

public final class ReportWork implements Work {
    @Override
    public String execute() {
        return "Report generated";
    }
}
```

### 7.4. Conditional Application by Package Name

File `src/example/ScopeDemo.java`:

```java
package example;

import example.billing.ChargeWork;
import example.reporting.ReportWork;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public final class ScopeDemo {
    private static boolean inBillingPackage(Class<?> type) {
        String name = type.getPackageName();
        return name.equals("example.billing")
                || name.startsWith("example.billing.");
    }

    private static Work monitorWhenInBilling(Work target) {
        if (!inBillingPackage(target.getClass())) {
            return target;
        }

        return (Work) Proxy.newProxyInstance(
                Work.class.getClassLoader(),
                new Class<?>[]{Work.class},
                (proxy, method, arguments) -> {
                    if (method.getDeclaringClass() == Work.class
                            && method.getName().equals("execute")) {
                        System.out.println("[TRACE] "
                                + target.getClass().getSimpleName());
                    }

                    try {
                        return method.invoke(target, arguments);
                    } catch (InvocationTargetException ex) {
                        throw ex.getCause();
                    }
                });
    }

    public static void main(String[] args) {
        Work billing = monitorWhenInBilling(new ChargeWork());
        Work reporting = monitorWhenInBilling(new ReportWork());

        System.out.println(billing.execute());
        System.out.println(reporting.execute());
    }
}
```

Compile/run from the directory containing `src`, with Java 17 or later:

```bash
javac -encoding UTF-8 -d out src/example/Work.java src/example/billing/ChargeWork.java src/example/reporting/ReportWork.java src/example/ScopeDemo.java
java -cp out example.ScopeDemo
```

Output:

```text
[TRACE] ChargeWork
Payment processed
Report generated
```

### 7.5. Example Analysis

1. `inBillingPackage` checks only the **package of the runtime class**. It accepts `example.billing` exactly or a package tree under it, and rejects `example.reporting`.
2. `monitorWhenInBilling` creates a proxy for `ChargeWork`. For `ReportWork`, it returns the target object itself, creating no proxy and producing no log.
3. Filtering the name `execute` only simulates an operation-kind condition. It does not prove every method execution/call join point has been selected.
4. `InvocationTargetException` is unwrapped to propagate the real cause of any target method error.
5. Calling `new ChargeWork().execute()` directly produces **no** log because it bypasses the proxy. Internal calls inside the target class also do not loop back through this proxy.
6. If another proxy wraps this or the runtime component is a dynamically generated class in a different package, filtering by **runtime class** may differ from intending to filter by the **original business class**. Choose the type of information used for classification explicitly.
7. If the condition in the example needs to switch from package to an interface role or annotation, you must replace the **deciding function for which object gets wrapped**; the nature of the proxy path remains unchanged.

This example highlights: scope is decided **before creating the proxy**, so "class is in the right package" is insufficient if callers do not use the proxy. A weaver transforming class code directly may have a different scope, depending on configuration and supported join point kinds.

## 8. From Example to an AOP Model with Fuller Pointcuts

In a model supporting **execution** and **within** conditions, a pointcut over a group of methods can express the target more clearly:

```text
execution(* example.billing..*.*(..))
```

This is AspectJ pointcut language syntax, used **for illustration**: selecting method execution points matching the type, name, and parameter pattern in the package tree. It is not Java and cannot be compiled with `javac`.

To narrow down to a clearer entry point, the rule can be expressed conceptually:

```text
Method execution
AND payment task handling type
AND operation name to measure
AND NOT belonging to monitoring code
```

Combined conditions must use the exact syntax of the implementing tool. There is no single expression for all AOP technologies.

### 8.1. Moving from Package to Module

If a logical module is spread across packages without a shared prefix, replace filtering a single package tree with an **enumerated set of packages**, a type contract, or role metadata. If the application uses JPMS modules, adding a runtime module criterion only works when the selector can access the module and supports that condition.

Do not confuse "getting the module name via Java Reflection" with "a weaving model that has module filters." Being able to read metadata does not mean a weaver automatically uses that metadata.

### 8.2. Moving from Module to Component

A `BillingGateway` component may change packages while its role stays the same. Here, a pointcut by interface or annotation fits better than a fixed package name string. Still, if the component has multiple methods, you must choose **which methods**: measure at the `charge()` boundary, or internal validation/helper methods too? Contract boundaries should be preferred over "all methods of this class."

## 9. Advanced Scoping Issues

### 9.1. One Object with Multiple Roles

A class might implement both `CommandHandler` and `HealthCheck`. If a pointcut selects **the entire object by type**, advice may apply to unrelated health-check operations. A better condition is selecting **role + operation**.

Conversely, if one method on a class belongs to both command handling and maintenance, clarify the business intent instead of trying to infer everything solely from class names.

### 9.2. Inheritance Hierarchies and Declaring Types

When a subclass in package A inherits a method declared in package B, a condition on the **method's declaring type** and a condition on the **object's runtime type** may not match identically. With overrides, compiler-generated bridge methods, generics, or proxies, the number of points and signatures recognized by the AOP model can also differ from expectations.

Test with the actual type being called and the interception points the mechanism supports. Do not infer from the subclass's package name that every inherited method receives the same policy.

### 9.3. Packages and Trust Boundaries

An access-control policy applied by package does not protect every call path on its own if internal services, direct data access, reflection, or other paths bypass advice. **Security must reside at trusted boundaries**, with proper protection rules; AOP can be a way to structure part of the checks, but only when all required access paths are covered.

Package names, annotations, or module names must not be treated as proof that a caller is authorized to perform an action.

### 9.4. Interference Between Multiple Aspects

A group of methods may match both a system-wide monitoring aspect and a billing-module-specific audit aspect. If both have around advice, nesting order affects measurement results and error handling:

```text
Observe(Audit(Operation))
Audit(Observe(Operation))
```

The two structures are not always equivalent. When retries, timeouts, transactions, or permission checks are involved, changing order can noticeably alter behavior. Precedence rules must be defined according to the execution mechanism and tested on both success and error paths.

### 9.5. Scope of Woven Code

With compile-time/binary weaving, ensure classes in the expected scope are actually inside the processed artifact. With load-time weaving, confirm classes are loaded after the transformer takes effect and are not excluded. With proxies, confirm all expected callers use the proxy.

Class loader, JPMS, and access restrictions can cause a class with a valid package name to still **not be intercepted**. Thus, a report saying "pointcut matched 20 classes" does not prove advice executed in those 20 classes.

### 9.6. Overhead and Event Volume

If a pointcut matches an internal method called millions of times, logging/counting/tracing on every call can cause significant impact. Package scoping **does not automatically impose rate limits**. Consider measuring at business boundaries or using appropriate sampling if data quality allows.

Note: sampling may be acceptable for performance metrics, but does not naturally fit mandatory auditing or safety decisions. Distinguish purposes before reducing event volume.

### 9.7. Generated Code, Package Renaming, and Refactoring

Renaming a package or splitting a module can unintentionally add/remove applied join points, even when method bodies do not change. A name-only filter can become wrong after refactoring. If tying a policy to a **stable contract**, check whether component boundaries describe it better.

In addition to business method tests, include test cases confirming key components remain covered after every architectural change.

## 10. How to Design and Verify a Scoped Pointcut

Follow this sequence:

1. **Identify the behavior to guarantee.** For instance, "measure once per payment command at the entry point" differs from "measure every method in the payment library."
2. **Choose a supported join point kind.** Method execution, method call, field access, or another kind, depending on the AOP model.
3. **Choose the architectural boundary.** Exact package, package subtree, logical/JPMS/artifact module, or component role.
4. **Choose operation conditions.** Signature, declaring type, interface/annotation, name, or dynamic criteria if truly needed.
5. **Define exclusions.** Avoid advice code, internal instrumentation, auxiliary components, or unrelated call paths.
6. **Verify weaving capability.** Which classes are actually transformed or which calls pass through proxies?
7. **Test applied and non-applied paths.** Success calls, errors, self-invocation, multiple implementations, concurrency, and refactoring.
8. **Control side effects.** Do not swallow errors, alter results, repeat operations, or log sensitive data if the policy is purely observational.

### 10.1. Sample Test Matrix

| Scenario | Expectation |
| --- | --- |
| Entry-point method in the right module/role | Advice runs the exact expected number of times |
| Method in the same package but different role | Not applied if role is a required condition |
| Type in a subpackage within selected scope | Applied or not according to declared exact/subtree rule |
| Package with a similar prefix | Not mistakenly matched |
| Reporting component outside module | Payment module's advice not applied |
| Call going directly to target in a proxy mechanism | Exhibits the expected bypass limitation |
| Inherited/overridden method | Matches declaring/runtime type rules |
| Unwoven artifact/class | Detected rather than mistaken for a bad pointcut |
| Two aspects matching together | Order and errors follow contract |
| Concurrent tasks | Contexts and metrics do not leak into each other |

### 10.2. Signs a Pointcut Is Too Broad or Too Narrow

**Too broad** if logs appear in unrelated internal utility methods, repeat many times per request, touch external libraries, or contain unnecessary sensitive information.

**Too narrow** if a new implementation has no logs, another call path bypasses the proxy, a subpackage is unintentionally excluded, or only part of an artifact is woven.

Do not fix a pointcut by arbitrarily adding wildcard characters. First determine whether the limitation stems from the **selection rule** or from **actual integration capability**.

## 11. Practice Exercises

### Exercise 1: Packages with a Shared Prefix

You want to select all types in `com.shop.order` and its subpackages, but not `com.shop.ordering`. Why is `startsWith("com.shop.order")` incorrect? Write a suitable package name condition.

**Answer:** A prefix without a dot allows matching `com.shop.ordering`. A valid illustrative condition in Java is `name.equals("com.shop.order") || name.startsWith("com.shop.order.")`.

### Exercise 2: Modules and Packages

The logical `shipping` module comprises `app.shipping.api`, `app.shipping.domain`, and `app.integrations.carriers`. Can you select the entire module using `app.shipping..`?

**Answer:** Insufficient: `app.integrations.carriers` lies outside the prefix. You need an explicit module model, role contract, or an enumerated group of package conditions. Package name patterns do not automatically understand logical modules.

### Exercise 3: Call Site Differs from Execution Site

Code in `app.order.application` calls `app.payment.Client.send()`. Is a pointcut scoped to *code containing the call* in order the same as a pointcut selecting *execution of Client* in payment?

**Answer:** No. The call point on the caller side differs from the execution point on the target side; they have different locations and support capabilities. You must choose the right join point kind and scope condition.

### Exercise 4: Proxy Bypass

A proxy is created for `BillingWork` in the monitored package, yet a caller still holds a reference to the original object. Why does `original.execute()` produce no log even though the package name matches?

**Answer:** The package filter only decides **whether to create a proxy**. Calls via the original reference bypass the proxy, so they are not intercepted. You must unify how objects are provided or choose a suitable mechanism if all call paths must be intercepted.

### Exercise 5: JPMS and Security

A package is exported via `exports` in `module-info.java`. Does that mean every call in the package automatically gets advice and access control?

**Answer:** No. `exports` belongs to JPMS type-accessibility rules; pointcuts and weaving are separate mechanisms. Access control also requires trusted boundaries and testing of access paths.

### Exercise 6: Policy Interference

A pointcut on `payment` measures total time, while a pointcut on `PaymentGateway` performs retries. Do you place `Timing(Retry(Operation))` or `Retry(Timing(Operation))` if you want to measure the total duration of the entire retry chain?

**Answer:** Use the conceptual structure `Timing(Retry(Operation))` to measure the whole chain. Measuring inside retry yields the duration of each individual attempt if advice is invoked per attempt. Check the actual ordering of the AOP mechanism and do not blindly retry operations with side effects.

## 12. Takeaways

- Scoping pointcuts by **package, module, or component** clarifies *where* an AOP policy applies; you still must specify **join point kind and operation**.
- **Exact package** differs from **package subtree**; similar prefixes do not automatically share the same scope.
- **Logical modules, artifacts, JPMS modules, and deployment processes** have different boundaries; do not conflate them.
- **Role-based components** (interfaces, annotations, explicit contracts) can be more stable than package names across refactors, yet you still must pick the methods and execution paths.
- **A matching pointcut condition** is not enough: the weaving/proxy mechanism must actually intercept the right call paths.
- A good pointcut must be **sufficiently narrow, intentional, testable, and preserve business contracts**, especially when multiple aspects affect the same location.
