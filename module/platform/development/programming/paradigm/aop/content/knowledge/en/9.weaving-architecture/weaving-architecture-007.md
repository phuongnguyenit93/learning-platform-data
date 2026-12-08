# Configuring Included and Excluded Weaving Scope

## 1. Why Is Weaving Scope Configuration an Architectural Decision?

In **Aspect-Oriented Programming (AOP)**, **weaving** is the process of composing aspect/advice behavior with program code at points supported by a mechanism. There are many implementations: transforming source code or intermediate representations at build time, transforming bytecode at compile time or class loading, runtime instrumentation, or another form of interception. Not every AOP system transforms bytecode; proxy/wrapper techniques also have their own observation scopes.

In an application with thousands of classes, we normally **do not want all of them to be targets of weaving**. Modules containing business operations may need logging, tracing, or technical policies; whereas framework libraries, infrastructure, instrumentation code, generated code, class loaders, security internals, or third-party libraries may need to avoid transformation or at least require very careful consideration.

Core question:

> **Which code is permitted to become a candidate for weaving, which code must strictly be excluded, and how do we prove the running artifact actually complies with that policy?**

Configuration is not merely optimization. It affects:

- **Correctness:** does advice appear on necessary execution paths?
- **Safety:** is critical code at risk of being skipped or unintentionally transformed?
- **Performance:** how many classes must the tool scan/transform, and how often does advice run?
- **Stability:** are there conflicts with already-transformed code, generated code, the runtime, or other classloaders?
- **Maintainability:** do newly added modules/classes automatically fall into scope or not?
- **Verifiability:** are there logs/lists/reports of woven classes, unwoven classes, and selected join points?

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **weaving scope**, **pointcut scope**, **advice applicability**, and **runtime call path**.
2. Describe criteria for **include**, **exclude**, module/package/class/loader/artifact boundaries, and exclusion-precedence policies.
3. Formulate a scope policy using **explicit allowlists, intentional denylists, default behavior**, and tested conflict rules.
4. Understand the impact of build-time, load-time, and runtime instrumentation on the set of classes actually transformed.
5. Avoid recursion when an aspect unintentionally intercepts its own logger, metric sink, or weaving-support code.
6. Analyze limits involving interfaces, subclasses, annotations, generated classes, nested classes, classloaders, dependencies, module boundaries, or already-loaded code.
7. Build positive/negative tests, inspect real artifacts, read diagnostics, and track scope changes after refactors.
8. Run a Java 17 example illustrating **include/exclude** rules with a small proxy, while understanding why that illustration **is not a bytecode weaver**.

This content covers **AOP in general**. No single engine's syntax is treated as a standard applying to all technologies.

## 2. Four Layers Deciding Whether Advice Appears

Simply saying "if the pointcut is right, advice will run" is insufficient. We must distinguish four layers.

### 2.1. Layer 1 — Weaving Eligibility Scope (*weaving eligibility*)

A tool may be configured to inspect only classes in a module, package, archive, classloader, or artifacts routed through a transformation step. A class outside scope may **not be transformed by the tool**, regardless of its method names or annotations.

Pseudocode example:

```text
include classes under application.orders
exclude classes under application.instrumentation
exclude classes under application.generated
```

If class `vendor.PaymentClient` does not match `include`, its methods **do not become weaving targets under that configuration**, even if the name `pay` matches a broad pointcut.

### 2.2. Layer 2 — Join Point Set Supported by the Engine

Even when a class is considered, one engine may support only **method execution**; another supports method call, constructor, field get/set, or handler join points as well. For instance, an annotation on a field does not make an interface proxy automatically intercept field writes.

Scope is a condition of **being eligible for consideration**, not a guarantee that every operation in the class has a hook.

### 2.3. Layer 3 — Pointcut and Advice Conditions

Inside an eligible class, a pointcut may match only certain methods with suitable markers, signatures, modifiers, or runtime context. Many eligible classes may have zero selected join points.

Example:

```text
eligible class: app.orders.OrderService
pointcut: execution of methods with marker "Observed"

methods:
  createOrder()  [Observed] -> pointcut can match
  toString()     [none]     -> does not match
```

### 2.4. Layer 4 — Actual Execution Path (*runtime occurrence*)

A woven class and matched pointcut still do not mean advice must run immediately. The code branch might never execute, dynamic conditions might be false, or in a proxy model calls might **go straight to the target**.

Mental model:

```text
All existing code / artifacts
         |
         v
Include/exclude filter at weaving layer
         |
         v
Units eligible for transformation
         |
         v
Join points of kinds supported by the tool
         |
         v
Points actually matched by pointcut/advice
         |
         v
Each occurrence actually happening at runtime
         |
         v
Advice triggered per engine contract
```

**Never use an advisor log or list of woven classes as sole proof that every runtime path is covered.** Conversely, never use a test that never executes a method to conclude weaving does not work.

## 3. Distinguishing Three Frequently Confused Kinds of "Scope"

| Scope kind | Example | Who decides? | What can go wrong if misconfigured |
| --- | --- | --- | --- |
| **Weaving scope** | Transform only classes in `app.billing`, skip `app.generated`. | Build tool, transformer, agent, classloader/engine config. | Desired classes go unwoven; unwanted classes get woven. |
| **Pointcut scope** | Select execution of methods marked `@Audited`. | Pointcut expression/matcher API. | Advice too broad or too narrow within eligible region. |
| **Runtime/interception scope** | Only calls passing through the proxy object. | Object wiring, call paths, runtime weaving. | Callers bypass proxy or points never occur. |

When writing technical documentation, do not just say "the aspect's scope." Specify: **"scope passed through weaving"**, **"pointcut scope"**, or **"runtime path passing through hooks"**.

### 3.1. Scope of the Aspect Itself vs. Target Scope Are Not Identical

A configuration may select:

- Which **target classes** can be intercepted.
- Which **aspect classes** are registered and have active advice.
- Which **dependency artifacts** pass through the transformation step.
- Which **join point kinds** are supported or enabled by the engine.

A loaded/registered aspect does **not** mean all its targets have been woven. Conversely, an eligible target class with no matching aspect/pointcut will also produce no advice.

### 3.2. What Is "Excluded" Can Sit at Different Layers

An exclude in the **transformer** can stop the tool from transforming a class. A `NOT package(internal)` in a **pointcut** filters only join points of the declared advice. Identical results in one test case do not mean the two policies are equivalent.

If a class is excluded from weaving, no aspect relying on that engine's weaving on that class can take effect. If it is excluded from **only one pointcut**, other pointcuts can still select that class.

## 4. Include: Creating an Allowlist (*allowlist*)

In large applications, a safe strategy usually starts with an explicit **positive scope**.

Pseudocode example:

```text
weaving:
  include:
    - app.orders.*
    - app.billing.*
    - shared.applicationapi.*
```

The `*` symbols are illustrative only. A tool may use package names, type expressions, file/class name patterns, resource paths, regular expressions, or other configs. Confirm **the matching technique and wildcard meaning** in your actual tool.

### 4.1. Selecting by Package/Namespace

Advantages:

- Boundaries relatively easy to read and review.
- Scales across new classes in the same domain.
- Easy to organize ownership between teams/modules.

Risks:

- Refactoring package names moves classes out of scope.
- A package may mix business code and helpers, requiring extra exclusions.
- Source package names do not always match resource paths/descriptors seen by transformers.

### 4.2. Selecting by Module or Artifact

In modular systems, the right policy is sometimes **weaving only application modules** without weaving external dependencies. Build-layer configuration typically knows which artifacts are processed; runtime classloaders can also act as boundaries.

Determine which dependencies are **genuinely needed interception targets**. If a policy must observe calls residing inside a specific dependency, excluding all third-party libraries creates coverage gaps. If unnecessary, weaving all dependencies by default raises conflict risks and testing costs.

### 4.3. Selecting by Class or Annotation

Some tools permit matching classes by type, marker, or metadata. For instance:

```text
include types with annotation "Weavable"
```

However, annotations are just metadata. They must be read at the right time, on the right declaration, and the tool must support that criterion in **weaving scope**, not only in pointcuts.

If an annotation has only `SOURCE` retention, runtime reflection cannot read it like a `RUNTIME` marker. A pre-compile source analysis tool can use it; a tool inspecting only runtime classes cannot.

## 5. Exclude: Intentional Exclusion (*denylist*)

An include config may cover many reasonable classes yet require excluding risky regions.

Example:

```text
weaving:
  include:
    - app.*
  exclude:
    - app.instrumentation.*
    - app.generated.*
    - app.bootstrap.*
```

A practical policy must state clearly:

- **Is exclude applied before or after include?**
- If a class matches both, **which rule wins**?
- If no include matches, what is the default?
- Is there any difference among excludes in **build tool**, **classloader**, **transformer**, and **pointcut**?
- Are nested classes or generated methods supported?
- Can a rule in a parent module be overridden by a child module?

There is no universal **"deny always wins"** default across all tools. However, you can adopt **deny-overrides** as an **internal design policy**, then ensure your engine/config implements it according to documentation and tests.

### 5.1. Groups Commonly Considered for Exclusion

| Group | Why consider | Must always exclude? |
| --- | --- | --- |
| Loggers, metrics exporters, tracing internals | Prevent advice from calling back into the observation tool itself, causing recursion or uncontrolled overhead. | Not strictly; other hooks can be placed, though clear layering is needed. |
| Auto-generated / synthetic / bridge code | Code can vary by compiler, many methods do not appear in source and may duplicate signals. | No; sometimes generated code is what must be measured. |
| Bootstrap / infrastructure initialization | Transforming too early can cause circular dependencies or classloading failures. | Depends on engine capability and goals. |
| Third-party dependencies | Prone to version/bytecode conflicts, overly broad scope. | No; some cases require instrumenting dependencies. |
| Tool-generated proxies/helpers | Avoid layered weaving or unintended recursion. | Depends on engine and how helpers are generated. |
| Test fixtures | Can complicate tests and reduce stability. | Depends on whether testing real weaving or pure logic. |
| Secret/sensitive components | Advice logging args/results can leak data. | Should not rely on exclude instead of data minimization/security policies. |
| Extremely hot packages | Advice can multiply overhead. | Benchmark first; may narrow pointcut instead of excluding everything. |

**Do not automatically exclude everything labeled "internal" if those operations are mandatory audit or security requirements.** Exclude is a scope decision requiring justification and ownership.

### 5.2. Excluding to Prevent Recursion Loops

Suppose advice executes:

```text
businessMethod()
  -> advice before
      -> metrics.record()
          -> advice before
              -> metrics.record()
                  -> ...
```

If `metrics.record()` is also a weaving target matched by the same pointcut, the system can enter recursion/reentrancy. One solution is isolating an `instrumentation` module and excluding it at the appropriate weaving or pointcut layer.

Yet keep in mind: **excluding a helper from weaving** can drop other hooks on that helper. If you only want to stop one specific advice, excluding it in that advice's pointcut may be more precise. Choose the layer with the **smallest impact scope sufficient to achieve the goal**.

### 5.3. Exclude Is Not "Turning Off Security"

If an aspect performs access checks, adding an exclude for a new package can accidentally open a bypass path. Critical authorization policies must rely on trusted boundaries and reliable invariants, not solely on a properly configured transformer. Every exclude change should undergo security-impact and audit-coverage review.

## 6. Ordering and Conflicts Between Include/Exclude

Consider the rules:

```text
include app.*
exclude app.internal.*
include app.internal.reports.*
```

Class `app.internal.reports.MonthlyReport` matches **all three**. What is the outcome? Impossible to answer without knowing the tool's rule precedence contract.

At least three models can be defined:

1. **Deny-overrides:** any matching exclude rejects it, regardless of other includes.
2. **Last-match wins:** the last matching rule decides.
3. **Specificity/order-based:** the more specific rule or declared priority decides.

These models yield different outcomes. Never guess from YAML/JSON line order or pattern names alone. Read the contract or run tests on the exact tool chosen.

### 6.1. An Easily Verifiable Policy

If you control the configuration layer design, you can define:

```text
eligible(type) =
    matchesAtLeastOneInclude(type)
    AND NOT matchesAnyExclude(type)
```

That is **allowlist + deny-overrides**. For a type matching no include, `eligible=false`. This is **this lesson's policy**, not a claim that every engine uses the same formula.

| Matches include? | Matches exclude? | Eligible under policy above |
| --- | --- | --- |
| No | No | No |
| No | Yes | No |
| Yes | No | **Yes** |
| Yes | Yes | **No** |

This table should become a unit test for your scope-selection layer. If a tool uses another model, adjust configuration or wrappers to achieve the desired policy and document the difference.

### 6.2. "Eligible Set" Does Not Equal "Advice Execution Set"

Suppose `app.billing.InvoiceService` is eligible. If the pointcut selects only `@Tracked` methods and `invoicePreview()` lacks the marker, that method receives no advice. Conversely, `app.internal.SyncService` has the marker yet is excluded at the weaving layer, so advice using that mechanism is not installed on it.

Separate two tests:

- **Scope test:** is the class allowed to go through weaving?
- **Pointcut/runtime test:** are join points on eligible classes actually selected/triggered at runtime?

## 7. Architectural Sample Configuration (Engine-Neutral)

Suppose a system has modules:

```text
app/
  orders/
  billing/
  internal/
    monitoring/
    bootstrap/
  generated/
  cli/
external/
  paymentclient/
  serializer/
```

Goal: weave application business code in `orders` and `billing`; do not weave internal monitoring, generated classes, or external dependencies. Sample **configuration pseudocode**:

```yaml
weaving:
  eligible:
    include:
      - "app.orders.**"
      - "app.billing.**"
    exclude:
      - "app.internal.**"
      - "app.generated.**"
  policy:
    default: deny
    conflict: deny-overrides
```

This is **not a directly usable config file** for any tool; keys like `eligible`, `policy`, `conflict`, and wildcards only help describe requirements. An engine may require properties, XML, Java APIs, build-plugin DSLs, regexes, package descriptors, or a custom transformer.

### 7.1. Separating Human-Authored Config from What the Engine Understands

When translating policy into concrete config, check:

- Does the engine use **fully qualified class names** or resource paths?
- Does wildcard `*` match dots/package delimiters? How is `**` interpreted?
- Do rules evaluate interfaces, implementations, or both?
- Is there separate include/exclude at the **aspect registration** layer?
- Can individual **archives/modules** be configured besides classes?
- What is the priority between config-file rules and CLI/agent flags?
- Is config locked at build time or mutable at runtime?
- Does a "matched" message refer to class scope or pointcut advice?

A config that looks reasonable yet uses unexpected regex/wildcard semantics can skip batches of classes. Build a **table of sample class names and expected outcomes** before trusting wildcards.

## 8. Build-Time, Load-Time, and Runtime: Where Is Scope Applied?

### 8.1. Weaving at Build or Compile Time

A tool may transform source/bytecode and package an artifact. Weaving scope then depends on:

- List of files/classes passed through the transformation step.
- Source sets, modules, and dependency artifacts in the build graph.
- Compiler/transformer versions and plugin ordering.
- Incremental builds, caches, generated classes, or code from dependencies.
- Whether the running artifact **is truly the transformed artifact**.

**Risk:** changing configuration without properly rebuilding/redeploying artifacts can trick testers into thinking exclusions worked while an old binary is still running.

### 8.2. Weaving at Class Load Time

A class transformer/classloader may inspect each class as it is loaded. Scope then also depends on:

- Which loaders apply the transformer and which do not.
- Whether a class was loaded **before** the transformer activated.
- Module systems, class accessibility, and runtime limits.
- Ordering among multiple transformers/agents.
- Dynamically generated classes or classes loaded in isolated loaders.

An include pattern by class name may be right while the transformer never sees classes from another loader. Do not report "scope matches" based solely on package names if the system uses multiple classloaders.

### 8.3. Runtime Instrumentation / Retransformation

Some mechanisms allow instrumenting/retransforming classes while the runtime is active, yet this capability **has limits**, depending on APIs, class formats, change kinds, and runtime permissions. You cannot assume every already-loaded class can be arbitrarily transformed or reverted to original state simply by changing config.

If updating excludes while running, critical questions are:

- **Are previously woven classes automatically reverted?**
- **Do newly loaded classes follow the new policy?**
- **How are in-flight invocations affected?**

Answers are not universal across engines. For production config, treat weaving scope changes as **artifact/runtime behavior changes needing rollout and rollback plans**, not harmless flag toggles.

### 8.4. Proxies/Wrappers: Scope Lies Where Objects Are Wrapped

An interface proxy can decide whether to wrap a target or return the raw target. This demonstrates allowlist/exclude at one layer, yet **is not bytecode weaving**. Methods of a wrapped class can still be called directly via the original target reference.

In proxy design, check:

- Who creates targets and who hands proxies to callers?
- Do callers still hold original references?
- Does self-invocation route through the proxy?
- Are class/method visibility and interface boundaries suitable?
- Are two proxies nested, causing advice to run twice?

Do not apply these limitations verbatim to every source/bytecode weaving style.

## 9. Runnable Java 17 Example: Simulating a Scope Filter via Proxy

The example uses **standard Java**, a simple allowlist/denylist, and **JDK dynamic proxies**. It **does not perform source/bytecode weaving**; it merely demonstrates how **eligible scope** configuration decides whether to create a proxy/interception for an object.

Policy in the demo:

```text
include: app.*  OR shared.api
exclude: app.internal.* OR app.generated.*
default: deny
conflict: exclude overrides include
```

Create file **`WeavingScopeDemo.java`**:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class WeavingScopeDemo {
    interface Service {
        String run(String id);
    }

    static final class BillingService implements Service {
        @Override
        public String run(String id) {
            System.out.println("TARGET billing " + id);
            return "BILL:" + id;
        }
    }

    static final class HealthService implements Service {
        @Override
        public String run(String id) {
            System.out.println("TARGET health " + id);
            return "HEALTH:" + id;
        }
    }

    static final class VendorService implements Service {
        @Override
        public String run(String id) {
            System.out.println("TARGET vendor " + id);
            return "VENDOR:" + id;
        }
    }

    static final class GeneratedService implements Service {
        @Override
        public String run(String id) {
            System.out.println("TARGET generated " + id);
            return "GEN:" + id;
        }
    }

    static boolean eligible(String module) {
        boolean included =
                module.startsWith("app.")
                || module.equals("shared.api");
        boolean excluded =
                module.startsWith("app.internal.")
                || module.startsWith("app.generated.");
        return included && !excluded;
    }

    static Service instrument(String module, Service target) {
        if (!eligible(module)) {
            System.out.println("CONFIG excluded " + module);
            return target;
        }
        System.out.println("CONFIG included " + module);

        return (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[] { Service.class },
                (proxy, method, args) -> {
                    System.out.println("ADVICE before " + method.getName());
                    try {
                        Object result = method.invoke(target, args);
                        System.out.println("ADVICE returning " + method.getName());
                        return result;
                    } catch (InvocationTargetException ex) {
                        System.out.println("ADVICE throwing " + method.getName());
                        throw ex.getCause();
                    }
                }
        );
    }

    public static void main(String[] args) {
        BillingService originalBilling = new BillingService();

        Service billing = instrument("app.billing", originalBilling);
        Service health = instrument("app.internal.health",
                new HealthService());
        Service vendor = instrument("vendor.adapter",
                new VendorService());
        Service generated = instrument("app.generated.mapper",
                new GeneratedService());

        System.out.println("RESULT " + billing.run("B1"));
        System.out.println("RESULT " + health.run("H1"));
        System.out.println("RESULT " + vendor.run("V1"));
        System.out.println("RESULT " + generated.run("G1"));

        System.out.println("RESULT " + originalBilling.run("DIRECT"));
        System.out.println("CHECK shared.api=" + eligible("shared.api"));
        System.out.println("CHECK app.internal.x="
                + eligible("app.internal.x"));
    }
}
```

Compile and run:

```bash
javac WeavingScopeDemo.java
java WeavingScopeDemo
```

Expected output:

```text
CONFIG included app.billing
CONFIG excluded app.internal.health
CONFIG excluded vendor.adapter
CONFIG excluded app.generated.mapper
ADVICE before run
TARGET billing B1
ADVICE returning run
RESULT BILL:B1
TARGET health H1
RESULT HEALTH:H1
TARGET vendor V1
RESULT VENDOR:V1
TARGET generated G1
RESULT GEN:G1
TARGET billing DIRECT
RESULT BILL:DIRECT
CHECK shared.api=true
CHECK app.internal.x=false
```

### 9.1. What Is Demonstrated Accurately?

**`app.billing`:** matches include, does not match exclude → proxy is created. Calling `billing.run("B1")` goes through the handler, so advice runs.

**`app.internal.health`:** name also starts with `app.`, yet it is explicitly excluded. Under the **exclude wins** policy, `instrument` returns the raw target; calling `health.run` has no advice.

**`vendor.adapter`:** matches no include, so it is excluded by the **default deny** policy, even without a specific exclude rule.

**`app.generated.mapper`:** matches include `app.` yet excluded by `app.generated.`, so it is unwrapped.

**`shared.api`:** the rule checker returns `true`; the demo does not create an instance for this branch. It proves only the `eligible` predicate, not that any real target was proxied.

**`originalBilling.run("DIRECT")`:** even though the target was wrapped in `billing`, the caller still holds a reference to the original target, so a direct call bypasses the proxy. This is a **call-path** boundary of JDK proxies, unrelated to whether `eligible` logic was right or wrong.

### 9.2. What the Example Does Not Prove

- Does not prove `BillingService` bytecode was woven.
- Does not prove constructors, field accesses, or internal method calls are intercepted.
- Has no real pointcut DSL or transformer/classloader configuration.
- Does not prove every call to an eligible class receives advice.
- Does not automatically verify scope for compiler-generated classes.
- Does not provide module/classloader isolation or hot reload.
- Cannot use this stdout to conclude a production AOP tool properly wove artifacts.

**The educational value** of the demo lies in writing and testing the allowlist/denylist policy independently of the mechanism, then verifying **interception paths** separately.

### 9.3. Practice Exercises Modifying Rules

1. Change `module.equals("shared.api")` to `module.startsWith("shared.")` and see which new modules become eligible.
2. Remove `app.generated.` from exclude, predict `CONFIG` and `ADVICE` lines for `GeneratedService`.
3. Change include to only `app.billing`, check results for `app.orders` and `app.internal.x`.
4. Keep rules unchanged yet invoke the `BillingService` target directly, confirming right scope alone **is not enough** for advice to run via proxy.
5. Add a `Service` throwing `IllegalArgumentException`, invoke via proxy, and verify the handler does not accidentally swallow exceptions or skip error classification.

## 10. Type-Level Include/Exclude vs. Join-Point Include/Exclude

Suppose the engine weaves class `app.billing.InvoiceService` yet you only want to observe method `issue`, not `preview`.

There are two architectural config possibilities:

**A. Weaving includes the whole type; pointcut filters methods.**

```text
eligible(type) = type under app.billing
pointcut(method) = execution of issue(...)
```

**B. Exclude the type completely, then try to include one method.**

Some systems **do not allow** a pointcut to "rescue" a method inside a class excluded from the transformer; an untransformed class means advice has nowhere to attach. Option B can be impossible depending on the engine.

Principle: **choose class scope broad enough to contain points needing interception, then use narrow pointcuts to control advice**. However, do not widen class scope so far that the transformer touches too many unnecessary dependencies.

### 10.1. If You Want to Exclude Just One Method

Prefer **pointcut exclusion** if the engine can select methods precisely, rather than excluding the whole class and stripping hooks from other advices.

Pseudocode example:

```text
pointcut:
  execution methods under app.billing
  AND NOT methodName("internalFlush")
```

This is not universal syntax. If `internalFlush` is still selected by another aspect, it may still receive that other aspect's advice, depending on the mechanism.

### 10.2. If You Want to Exclude a Dependency Completely

If the goal is **not transforming a library's bytecode** for stability/compatibility, excluding in weaving scope can fit better than requiring every pointcut to negate the library package. Still verify no critical functionality relies on hooks in that dependency.

## 11. Interfaces, Implementations, Inheritance, and Generated Code

### 11.1. Where Class Names Are Checked

When a class implements an interface, an engine may match by **implementation class**, interface, static type at call site, or runtime receiver, depending on join point kind and matcher. An include rule `app.api.*` does not automatically guarantee weaving the body of an implementation sitting in `vendor.impl.*`.

For JDK proxies, the proxy implements the interface and the handler is invoked through the proxy; attaching rules to the interface does not equal **transforming the implementation class**. For bytecode weaving, know which classes the transformer actually processes.

### 11.2. Inheritance and Method Overrides

A subclass can inherit a method from a superclass in another module. If the transformer weaves only the subclass, the real method body may belong to the superclass; outcomes depend on engine and join point kind. Do not rely solely on the call-receiving class name while ignoring **where code is actually defined**.

If the point to monitor is execution of an inherited method, write tests with superclasses/interfaces in another package and observe where hooks install.

### 11.3. Nested, Anonymous, Lambda, Bridge, and Synthetic Classes/Methods

Compilers can emit auxiliary classes/members not plainly visible in source. In Java:

- **Nested classes** have binary names differing from friendly source names.
- **Anonymous/local classes** have compiler-generated names.
- **Lambdas** may be implemented using specific compiler/runtime mechanisms.
- **Bridge methods** can appear due to generics/type erasure.
- Certain compilers/code generators produce synthetic methods/artifacts.

A wildcard matching only human-imagined source classes can miss or accidentally include generated classes. When expanding scope, tests must check **actual binary class names or real bytecode in artifacts**, not just package names in the source tree.

### 11.4. Generated Code Is an Intentional Decision

Excluding generated code often reduces noise, yet sometimes critical operations (serializers, RPC clients, mappers) truly run inside generated code. If metrics must be measured there, define a stable boundary, perhaps an API wrapper or interface, rather than accidentally excluding it and assuming policy coverage.

## 12. Classloaders, Modules, and Dependencies

### 12.1. Same Class Name, Different Loaders

Two distinct classloaders can define classes with identical binary names that are **different runtime types**. A name-only policy can behave differently from a loader/module-bound policy. A transformer attached to loader A does not necessarily see classes loaded via loader B.

When debugging "class name matches yet not woven," inspect **loader, module, artifact, and load timing**, not only the pointcut expression.

### 12.2. Runtime Module Boundaries

A module system may restrict type access, reflection, or instrumentation. An engine may require module-opening configuration or special privileges; matching a module by pattern cannot be treated as sufficient to bypass runtime restrictions. Follow the tool's official contract and avoid disabling protections more broadly than needed.

### 12.3. Third-Party and Shared Libraries

A library shared across applications may run with different versions/classloaders. If weaving an entire library, test binary compatibility, performance, transformer ordering, and impact on all consumers. You may choose to intercept at the **application boundary** rather than modifying dependency bytecode if the goal is merely measuring calls from the application.

### 12.4. What Happens When a Class Is Already Loaded?

Some hooks apply only at class load time. If a class loaded before the transformer attached, it may go unwoven unless the mechanism supports retransformation and that process runs appropriately. Do not assume changing config post-startup automatically edits all already-loaded classes.

## 13. Weaving Scope and Multi-Aspect Interactions

An application has multiple aspects:

- Tracing.
- Metrics.
- Auditing.
- Retries.
- Technical validation.
- Resource cleanup.

Excluding all of `app.internal.*` at the weaving layer can make **every** aspect relying on that transformer lose the ability to select join points there. Yet adding `NOT internal` only to **Metrics**'s pointcut still allows Tracing or Auditing to apply there.

Thus, represent configuration as a matrix:

| Component | Eligible to weave? | Tracing? | Metrics? | Audit? |
| --- | --- | --- | --- | --- |
| `app.billing.InvoiceService` | Yes | Possible | Possible | Possible |
| `app.internal.metrics.Meter` | Per policy | May be excluded | Avoid self-instrumentation recursion | Per requirement |
| `app.generated.Mapper` | Per policy | Optional | Optional | Per requirement |
| `vendor.PaymentClient` | Per policy | Per system | Observable from outer wrapper | Per requirement |

"Possible" in the table does not assert advice is currently running; it reminds you to check **eligible → pointcut → runtime occurrence** for each concern.

### 13.1. Multiple Weaving Tools on the Same Class

In one runtime, multiple transformers or code-instrumentation tools may coexist. Their execution order can affect input bytecode and compatibility. If a class undergoes multiple transformations, never assume all transformations are independent or commute.

Verify:
- Ownership of each transformer.
- Ordering and version compatibility.
- Idempotency on reweave.
- How duplicate advice/hooks are detected.
- Artifact rollback/inspection procedures.

Do not reorder agents in production without testing against real artifacts and versions.

## 14. Difference Between "Not Woven" and "Woven Yet Advice Did Not Run"

This is a common diagnostic trap.

**Scenario A: class is not woven.**

```text
class: app.internal.Helper
scope exclude: match
transformer: skips weaving the class
pointcut: appears to match method
runtime: no corresponding hook from that transformer
```

**Scenario B: class is woven, yet pointcut does not match.**

```text
class: app.billing.InvoiceService
scope include: match
transformer: processes class
pointcut: @Observed methods only
method: preview() lacks marker
runtime: no advice runs on preview()
```

**Scenario C: hook exists, yet no occurrence happens.**

```text
class eligible, pointcut matched, hook installed
code branch calling the method never executes
=> no advice invocation
```

**Scenario D: proxy eligible, yet bypassed.**

```text
proxy created
caller still invokes original target
=> handler does not run
```

Four causes producing the **same symptom ("no advice log seen")** yet requiring different fixes. Do not just broaden pointcuts when the root cause is a classloader or an unwoven artifact.

## 15. Strategy for Verifying Weaving Scope

### 15.1. Pre-Run: Expected Table

List types and expected outcomes:

| Type / module | Include? | Exclude? | Expected eligible |
| --- | --- | --- | --- |
| `app.orders.OrderService` | Yes | No | Yes |
| `app.billing.InvoiceService` | Yes | No | Yes |
| `app.internal.metrics.Meter` | Yes if including `app.*` | Yes | No if deny-overrides |
| `app.generated.JsonMapper` | Yes if including `app.*` | Yes | No if deny-overrides |
| `vendor.db.Client` | No | No | No if default deny |
| `shared.api.Gateway` | Per rule | Per rule | Read from specific rule |

These are **test inputs**, not class names taken from a live project. Use your application's actual class names when writing production tests.

### 15.2. During Build/Load: Diagnostics Proving Transformation

Many tools provide diagnostic options, woven-code dump/inspection, processed class lists, or messages of recognized join points. Where supported by the tool, verify:

- Which files/classes **were seen by the transformer**?
- Which files/classes **were actually modified**?
- How many shadows/join points matched?
- Which include/exclude rules affected the outcome?
- Were there parse errors, incompatible bytecode, or access errors?
- Does the final artifact contain the weaving output?

Distinguish **"class inspected"** from **"class bytecode changed."** A class may be inspected yet have no matching join points, leaving output unchanged.

### 15.3. At Runtime: Positive and Negative Tests

A test suite needs both sides:

1. **Positive:** eligible type, matching method pointcut, caller passes through mechanism → advice appears properly.
2. **Negative by scope:** excluded type → no hooks from that mechanism.
3. **Negative by pointcut:** eligible type, non-matching method → no specific advice.
4. **Negative by call path:** proxy-eligible, direct target call → no proxy advice.
5. **Conflict rule:** class matches both include/exclude → behavior matches chosen precedence.
6. **Generated/inherited:** nested classes, subclasses, bridge methods, or generated code → matches contract.
7. **Multiple aspects:** excluding one pointcut does not unintentionally strip other advices.
8. **Rebuild/redeploy:** tested artifact matches the artifact actually deployed.

Testing "advice logs on happy path" does not prove excludes work. Conversely, testing "no log" does not prove a class was excluded, since the method might never have run.

### 15.4. Testing Configuration Changes

When editing scope, compare **before/after**:

- Count of eligible classes.
- List of newly woven or newly excluded classes.
- Matched join point counts per aspect.
- Advice frequency under equivalent workloads.
- Build/startup time and runtime overhead.
- Classload/verification errors and conflicts with other transformers.

If scope is managed as code, review wildcard changes and `include + exclude` cases as carefully as critical API/permission changes.

## 16. Performance and Weaving Set Size

Overly broad scope can incur costs across multiple stages:

- **Scan/analysis:** inspecting many classes or bytecode.
- **Transformation:** processing classes that actually need modification.
- **Build/rebuild:** caches/incremental compilation affected by config.
- **Class load/startup:** transformers can increase startup duration.
- **Runtime:** installed hooks may add overhead when join points fire.
- **Diagnostics:** many instrumented points can generate large log/metric volumes.

Yet never claim "excluding more classes always makes runtime faster." Some engines optimize static pointcuts well and insert no hooks when unmatched; most cost lies in **runtime occurrences**, not just eligible class counts. Profile and benchmark on real workloads.

### 16.1. A Small Set Does Not Automatically Guarantee Safety

One hot-path method called millions of times per second can cost far more than hundreds of rarely called classes. Scope filters shrink transformation breadth; **narrow pointcuts, sampling, log aggregation, and efficient advice** reduce runtime cost.

### 16.2. Sensitive Data

Weaving a class performing security/credential operations and having advice print all arguments poses a privacy risk. Type exclusion can be one defensive measure, yet does not replace redaction and minimal telemetry design, especially when multiple types share data.

## 17. Common Configuration Mistakes

**"Pointcut matches, so the class is definitely woven."** False. The class may lie outside eligible scope or be invisible to the transformer.

**"Include `app.*` means include all classes in all subpackages."** Cannot conclude without knowing the engine's wildcard rules.

**"Excluding a package from one pointcut means the engine never modifies those classes."** False. That may filter only one advice, not weaving itself.

**"A class matching both include and exclude always gets excluded."** True only if the engine policy is defined or your config layer implements it that way.

**"Excluding the logger definitely eliminates all recursion."** Not always. Other helpers/callbacks may still match the pointcut, or self-invocation under certain mechanisms.

**"Configuring include for only app modules ensures dependencies are untouched."** Check build classpath, transformers, classloaders, and how the engine identifies artifacts; source module names alone are not enough.

**"Deploying new config automatically unweaves old classes."** No general guarantee. Rebuild/restart/retransform may be required depending on tool capabilities.

**"Missing advice logs prove the class was properly excluded."** False. The method may not have executed or the pointcut may not have matched.

**"Seeing the aspect loaded means targets are woven."** False. Those are two separate states.

**"Generated code should always be excluded."** Not an absolute rule; sometimes the right integration boundary lies inside generated wrappers or serializers.

**"Weaving scope replaces authorization checks at domain boundaries."** False when bypass paths exist or policies do not cover all critical accesses.

**"Real config from one tool works with any AOP engine."** False. Include/exclude examples here are architectural pseudocode; exact syntax follows each tool.

## 18. Exercises and Answers

### Exercise 1 — Rule Precedence

Given:

```text
include app.*
exclude app.internal.*
include app.internal.audit.*
```

If the **published policy** is `included AND NOT excluded`, is `app.internal.audit.Writer` eligible?

**Answer:** No. It matches include yet also matches exclude; exclude wins under the defined policy. If an engine uses last-match wins, the answer may differ, so verify the contract.

### Exercise 2 — Eligible Class Yet No Advice Logs

`app.billing.InvoiceService` is in include. The pointcut selects only `@Observed` methods; `preview` lacks the marker and is called 10 times. Can you conclude weaving failed?

**Answer:** No. An eligible type does not mean every method is selected by advice. Inspect the pointcut/matcher and test a marked method.

### Exercise 3 — Two Kinds of Exclude

You want metrics off on `MetricsWriter` while keeping auditing active. Should you exclude the whole class in weaving scope or exclude it specifically in the metrics pointcut?

**Answer:** Usually consider **excluding from the metrics pointcut** so auditing is not accidentally lost; of course evaluate recursion, engine capability, and actual instrumentation separation policies.

### Exercise 4 — Direct Target Call

An interface proxy was successfully created, yet callers still hold the raw reference. Rule `eligible=true`. Must advice necessarily run?

**Answer:** No. The proxy handler observes only calls through the proxy. Eligibility and runtime paths are two distinct layers.

### Exercise 5 — Load-Time Scope

A class was loaded by loader B before a transformer attached to loader A. The class name matches include. Can you assert its bytecode was woven?

**Answer:** No. Check loaders/transformers, load timing, and retransformation mechanisms. Name matching alone is insufficient.

### Exercise 6 — Generated Code

The compiler emits nested classes with binary names differing from source guesses. Exclusion patterns rely solely on source class names. What is the risk?

**Answer:** Actual classes may fail to be excluded, or other parts excluded by mistake; test against binary/resource names and artifact outputs.

### Exercise 7 — Two Aspects

Tracing and auditing both need `app.orders.OrderService`. A weaving-scope exclude accidentally drops this class. What happens?

**Answer:** If both rely on the same weaving hook on that class, both may lose effect. Distinguish excluding one advice from excluding an entire target from eligible scope.

### Exercise 8 — Performance

Include 20 classes, one method called one million times/sec. Include 500 other classes rarely invoked. From class count alone, can you declare which config is faster?

**Answer:** No. Consider scan/build/startup cost alongside actual runtime frequency and advice overhead.

### Exercise 9 — Changing Scope While Runtime Is Active

Edit an exclude pattern and hot-reload config. Do already-woven classes automatically revert to old code?

**Answer:** Cannot assume so. Check transformation/retransformation contracts, classloaders, and rollout rules; rebuild or restart may be necessary.

## 19. Checklist for Implementing a Reliable Weaving Policy

1. **State the goal clearly:** selecting types for weaving, or join points for a specific advice?
2. **Identify join-point model:** method execution/call, field/constructor, or proxy-based interception?
3. **Declare include:** namespaces/modules/artifacts to inspect; prefer intentional allowlists.
4. **Declare exclude:** instrumentation internals, generated classes, or dependencies with clear rationale.
5. **Define defaults and precedence:** what if both match? What if no include matches?
6. **Test wildcards:** regex, package delimiters, nested/binary class names, case sensitivity.
7. **Determine timing:** build, load, or runtime, and effects of cache/incremental/redeploy.
8. **Determine loaders/modules:** which classes does the transformer actually see?
9. **Distinguish aspects and targets:** does an exclude accidentally drop a class needed by another aspect?
10. **Verify via artifacts:** are there proper inspections/diagnostics proving which classes changed?
11. **Verify at runtime:** are there positive/negative tests for pointcuts and call paths?
12. **Protect correctness:** exclude changes must not open bypasses for critical policies.
13. **Control performance:** constrain hot paths, log/metric volume, and class processing.
14. **Manage changes:** review diffs to the eligible set and test when refactoring modules/packages.
15. **Rollback:** is there a mechanism to revert artifacts or previous config if weaving conflicts arise?

## Conclusion

**Weaving scope** defines **which code units are eligible for the tool to inspect and transform**; **pointcuts** define **which join points are selected**; and **runtime call paths** determine **which executions actually pass through hooks**. These three layers are related yet do not substitute for one another.

To configure included and excluded weaving scope safely, choose intentional includes, specify clear excludes and precedence, mind classloaders/modules/build artifacts, separate weaving-layer exclusions from per-advice exclusions, and prove with tests **both selected points and excluded points**. Do not rely solely on a plausible-looking pointcut expression or a single success log: the quality of weaving architecture lies in **verifiable coverage, clear boundaries, artifact compatibility, and safe evolution without unintended side effects**.
