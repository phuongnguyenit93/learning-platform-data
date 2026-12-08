# Trade-offs Between External Configuration and In-Code Annotations

## 1. Two Ways to Express AOP Intent, Not Two Kinds of Magic

In **Aspect-Oriented Programming (AOP)**, we want to separate cross-cutting concerns such as tracing, auditing, authorization, metrics, retries, validation, or caching from the bulk of business code. An important design question is **where to place join-point selection information and interception policies**:

- **In-code annotations / declarations:** the source author attaches markers to types, methods, or supported elements, such as `@Observed` or `@Sensitive`. A metadata reader uses these markers when applying pointcuts or building configurations.
- **External configuration:** rules about classes, methods, signatures, annotations, join-point kinds, precedence, or policies reside in configuration files, metadata registries, centralized selectors, build configurations, or separately deployed policy layers.

Example of intent:

~~~text
CODE-CENTRIC:
   @Observed
   public Receipt pay(Request request) { ... }

EXTERNAL:
   "Observe execution of PaymentService.pay(Request)"
   "Include all methods matching PaymentService.*"
   "Exclude status/health methods"
~~~

This is an **illustrative description**, not AOP syntax understood by every engine. Both representations can target the **exact same advice**, yet they create different trade-offs regarding explicitness, coupling to source, policy scope, refactoring, rule mutability, and mismatch risks.

**Core thesis:** annotations as well as configuration files are only **input data**. For advice to actually run, there must be **pointcut/matching rules** and an **interception mechanism** such as proxies, dispatchers, compile-time/binary weaving, or load-time transformations supported by the specific tool.

Without annotations, **you can still have AOP**. With annotations yet without a mechanism, **AOP does not happen automatically**. With an external config file yet without an installed interception mechanism, **AOP does not happen automatically either**.

### Lesson Objectives

After this lesson, you will be able to:

1. Clearly distinguish **rule location**, **metadata**, **join-point matching**, and **runtime interception**.
2. Compare in-code annotations and external configuration across practical criteria.
3. Understand coupling types, policy scope, and refactoring/versioning impacts.
4. Design responsibility boundaries: code authors, security/audit owners, operations, and build pipelines.
5. Explain when to use annotations, external config, or a hybrid model.
6. Verify with Java 17 that the same target can be selected differently without modifying business code.
7. Avoid misconceptions about hot reload, proxy coverage, self-invocation, and runtime limits.
8. Build test suites proving **accurate matching** and **actual advice execution**, including negative coverage.

This lesson focuses on **basic and advanced Aspect/AOP**, without tying to any specific application framework.

## 2. Four Stages That Must Be Separated

An AOP system can be viewed as a chain:

~~~text
1. DECLARE
   in-source annotations, rule files, programmatic registries
           |
2. RESOLVE / MATCH
   types, methods, metadata, signatures, join-point kinds
           |
3. INSTALL INTERCEPTION
   create proxies, weave bytecode, register dispatchers
           |
4. EXECUTE
   when join point occurs: before/after/around/proceed
~~~

**Moving stage 1 from source to a configuration file does not alter the capabilities of stage 3.** For example:

- A JDK interface proxy only observes calls passing through the proxy. Switching rules from annotations to external method names **does not make it intercept private methods or direct field access**.
- A bytecode weaver can instrument join points proxies cannot see, yet it can still use annotations **or** external rules as signals.
- A compile-time weaver may require rebuilding when rules change; a runtime dispatcher may support reloading, though only when designed with appropriate lifecycles and atomic snapshots.

The trade-off is mainly **how intent is expressed and governed**, not an absolute split in the technical power of interception engines.

### 2.1. One Advice, Two Rule Sources

~~~text
                 RULE SOURCES
              /                 \
         SOURCE @Observed       external selectors
              \                 /
               \               /
                pointcut resolution
                       |
                 matched joinpoints
                       |
                   timing advice
                       |
                target executions
~~~

If the final matched set and runtime mechanism are identical, before/after behavior can in principle be identical. Differences lie in **how rules are changed, governed, and verified**.

### 2.2. Do Not Equate External Configuration with Simple String Pointcuts

External rules can be structured data with a type-safe schema, for example:

~~~yaml
policyVersion: 4
rules:
  - concern: metrics
    targetType: example.PaymentService
    method: pay
    parameterTypes:
      - example.Request
    effect: observe
  - concern: metrics
    targetType: example.PaymentService
    method: health
    effect: exclude
~~~

This is an **illustrative schema example**, not configuration usable verbatim across all AOP engines. It shows external rules can carry versions, owners, and explicit exclusions rather than just fragile regex strings.

## 3. In-Code Annotations: Strength of Proximity to the Marked Element

When a method has:

~~~java
@Observed
public String submit(String id) {
    return "saved:" + id;
}
~~~

this is a Java fragment requiring an appropriately defined `Observed` annotation. The intent "this method has `Observed` metadata" sits **right beside the signature and logic** of the method.

Advantages:

- **Discoverability:** developers opening the file see the marker; code reviews easily spot metadata changes when editing methods.
- **Refactor support:** IDEs/compilers handle declarations near code, reducing rename drift in some workflows.
- **Intention ownership:** API authors can declare that a method is meant to be observed.
- **Type-level documentation:** annotations carry elements, defaults, retention, targets, and declarative rules.
- **Precise targeting:** marking a specific method rather than a pattern catching a broad group with many false positives.
- **Reproducible builds:** annotations in source go through code review and version control just like code.

However, these advantages do not automatically become **runtime guarantees**. Annotations take effect only if another component understands them and installs the mechanism. Reviewers must still inspect interceptors/pointcuts, especially for security and transaction concerns.

### 3.1. Coupling to Business Code

Adding `@Observed` makes a business type **aware of the annotation type** at source/import/dependency level. That may be acceptable when `Observed` belongs to the domain contract, or it may couple business code to infrastructure metadata teams prefer to isolate.

Questions to ask:

- Does the annotation live in a stable API module or a version-coupled infrastructure library?
- Why should a domain object carry that dependency?
- Do we want to use the target in another program without AOP?
- Does changing a concern force editing large numbers of source files?
- If an annotation is named `RequiresAudit`, who has authority to remove it?

**Scattering markers across hundreds of methods can raise policy migration costs**, even though each individual marker is easy to spot.

### 3.2. Who Is Responsible for Placing Annotations?

If compliance requires every data-updating operation to be audited, yet auditing depends on developers remembering to add `@Audited` to every method, **coverage omissions** can happen: new methods go unmarked and therefore unaudited.

A broad structural policy or mandatory build-time checks can reduce omission risk. Conversely, an overly broad external rule can audit unsuitable operations, log excessive data, or hurt performance.

### 3.3. Signatures Change and Metadata Can Lose Meaning

When a method splits into two helpers, should `@Observed` stay on the public boundary, on each helper, or both? If a developer moves an annotation from an interface method to the implementation, does the current scanner still see it? On renames, annotations usually stay near the declaration, yet **join-point coverage** can still shift due to proxy/weaving limitations.

Annotations keep intent close to code, without replacing advice lifecycle/semantics design.

## 4. External Configuration: Strength of Centralized Policy Management

Rules placed outside business classes can fit when:

- **One concern applies across many types** based on a stable pattern, e.g. all API boundaries in a module.
- **The policy owner differs from source authors**, such as a tracing operations team or an audit group.
- **You cannot or do not want to edit source** of third-party libraries/code.
- **You want to adjust observation scope** without adding/editing annotations across hundreds of methods.
- **Policies must toggle per environment**, with audit trails and rollouts.
- **You want to keep domain code independent** of engine annotation types.

Conceptual example:

~~~text
EXTERNAL RULE:
  Concern: metrics
  Include: public execution of type pattern *Service
  Exclude: health, readiness
  Configuration owner: observability team
  Config version: 9
~~~

This enables centralized management, yet also makes behavior **not directly visible inside the target's source file**. A developer may open `PaymentService.java` and not realize the method undergoes logging, retries, or authorization without reading external rules.

### 4.1. External Config Also Creates Coupling

Not using annotations does not mean "zero coupling." External config usually binds to **binary/class names, packages, signatures, annotation names, parameter types, or deployment artifact identifiers**.

Renaming `example.PaymentService.pay` to `example.Payments.pay` can leave an old rule **matching nothing**. A regex using `*Service` can accidentally match a new class. Coupling simply **shifts from source/import dependencies to configuration dependencies on program structure**.

### 4.2. External Config Does Not Hot-Reload Automatically

An external selector may be read:
- At **compile time**: requires rebuild/reweave to change rules.
- At **class load time**: requires classloader/restart or retransformation within technology limits.
- At **proxy creation**: requires recreating proxies for new rules if handlers hold immutable snapshots.
- On **every invocation**: can read updates yet requires concurrency, validity, and cost controls.

Therefore "changing config files without deploying" holds only **if the rule-installation architecture supports it with clear scope**. Otherwise, editing files on disk may change nothing at runtime.

### 4.3. Overly Broad External Rules Cause Blast Radius

A selector `all methods named save` can accidentally match:
- Internal methods and helpers with the same name.
- Methods handling sensitive data whose payloads should not be logged.
- High-frequency methods creating heavy overhead.
- Cache/retry paths with unintended semantics.
- New methods added in future versions.

Broad rules are convenient for **default coverage**, yet require exclusions, tests, and API-change policies.

## 5. Comprehensive Trade-Off Table

| Criterion | In-Code Annotations | External Configuration |
| --- | --- | --- |
| **Visibility of intent** | Easy to see right on declaration | Must trace rule registry/files |
| **Scope of updates** | Edit one or multiple source files | Can edit a central policy |
| **Source dependency** | Target must know annotation type | Target may avoid importing annotations |
| **Coupling** | To annotation API/metadata | To names, signatures, package patterns |
| **Method-level precision** | Easy to mark directly | Needs tight selectors and accurate resolvers |
| **Auto-covering new classes** | New classes need marking or meta-rules | Patterns can auto-match new classes |
| **Risk of omission** | Developers forget annotations | Config goes stale on renames/moves |
| **Risk of overmatching** | Low if narrowly marked | High if selectors are broad and unchecked |
| **Policy owner** | Usually code owner | Can be separated to policy/ops owners |
| **Varying by environment** | Needs a separate conditional mechanism | Can be easier if runtime supports it |
| **Refactoring** | IDEs generally track annotations directly | String selectors/regexes break easily on renames |
| **Review / audit** | Via source diffs | Via config diffs/policy approvals |
| **Runtime overhead** | Depends on reader/interceptor | Also depends on reader/interceptor |
| **Usability on third-party types** | Cannot always edit source | Selectors/weavers can cover external code if supported |
| **Rollback** | Tied to source/rebuild/deploy | Depends on snapshot/reload/deployment contract |
| **Core tests** | Annotation discovery + interception | Rule validation + matching + interception |

You cannot decide simply by saying "annotations are more modern" or "config is more flexible." Weigh **concern ownership, coverage breadth, deployment expectations, and consequences of mismatches**.

## 6. Rules in Code Can Also Exist Without Annotations

A Java API can declare rules in code itself:

~~~java
boolean shouldObserve(Method method) {
    return method.getName().equals("submit");
}
~~~

This is an illustrative fragment; `Method` requires an import. That rule lives in code yet **is not annotation metadata**. Thus the real comparison is not merely "annotations vs XML/YAML": there can be **programmatic configuration**, aspect language declarations, policy registries, generated metadata, and combinations thereof.

Two independent axes:

~~~text
WHERE RULE IS STORED:
  source annotation / source selector / external file / central registry

HOW INTERCEPTION HAPPENS:
  proxy / dispatcher / compile-time weaving / binary weaving / load-time weaving
~~~

An external file can select targets for a compile-time weaver; an `@Observed` annotation can be read by a JDK proxy handler. Do not collapse these two axes into one.

## 7. Complete Java 17 Example: Same Target, Two Advice Selection Sources

This example uses a **JDK dynamic proxy**, not an AOP engine with its own pointcut language. The goal is illustrating how **call selection rules** from two sources can differ while **the interception mechanism and target stay identical**.

Definitions:

- `@Observed` with `RUNTIME` retention is placed directly on `Core.submit(String)`.
- `fromAnnotations()` selects implementation methods carrying `@Observed`.
- `fromExternalNames(Set<String>)` uses a set of method names representing **content loaded from external configuration**. In the demo, names are passed via `Set.of` so the program runs without file dependencies; in real applications, you can parse files with schema/validation.
- `wrap()` uses **the exact same JDK proxy handler**, differing only in the `Rule` it receives.
- Two external proxies `externalV1` and `externalV2` demonstrate **two different configuration snapshots**: V1 selects only `inspect`, while V2 selects only `submit`. **No automatic hot reload:** V2 is constructed as a new proxy.
- Raw `core.submit("A")` bypasses proxies, so it runs no advice despite the method's annotation.
- `byAnnotation.internal("E")` goes through the proxy for the unmarked `internal` method; `core` calls `this.submit("E")`, so the nested call bypasses the wrapper.

Create the file `AspectSelectionDemo.java`:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Set;

public final class AspectSelectionDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Observed {}

    interface Work {
        String submit(String id);
        String inspect();
        String internal(String id);
    }

    static final class Core implements Work {
        int submissions;

        @Observed
        public String submit(String id) {
            submissions++;
            System.out.println("CORE submit " + id);
            return "saved:" + id;
        }

        public String inspect() {
            System.out.println("CORE inspect");
            return "healthy";
        }

        public String internal(String id) {
            System.out.println("CORE internal");
            return this.submit(id);
        }
    }

    @FunctionalInterface
    interface Rule { boolean matches(Method implementation); }

    static Rule fromAnnotations() {
        return method -> method.isAnnotationPresent(Observed.class);
    }

    static Rule fromExternalNames(Set<String> methodNames) {
        Set<String> snapshot = Set.copyOf(methodNames);
        return method -> snapshot.contains(method.getName());
    }

    static Object invoke(Work target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException error) {
            throw error.getCause();
        }
    }

    static Work wrap(Work target, Rule rule, String label) {
        return (Work) Proxy.newProxyInstance(
            Work.class.getClassLoader(), new Class<?>[] { Work.class },
            (proxy, interfaceMethod, args) -> {
                Method actual = target.getClass().getMethod(
                    interfaceMethod.getName(), interfaceMethod.getParameterTypes());
                if (!rule.matches(actual)) return invoke(target, actual, args);
                System.out.println(label + " BEFORE " + actual.getName());
                Object value = invoke(target, actual, args);
                System.out.println(label + " AFTER " + value);
                return value;
            });
    }

    static void check(boolean value) {
        if (!value) throw new AssertionError("test failed");
    }

    public static void main(String[] args) {
        Core core = new Core();
        Work byAnnotation = wrap(core, fromAnnotations(), "ANNOT");
        Work externalV1 = wrap(core, fromExternalNames(Set.of("inspect")), "CONFIG_V1");
        Work externalV2 = wrap(core, fromExternalNames(Set.of("submit")), "CONFIG_V2");

        System.out.println("DIRECT " + core.submit("A"));
        System.out.println("ANNOT " + byAnnotation.submit("B"));
        System.out.println("ANNOT_INSPECT " + byAnnotation.inspect());
        System.out.println("CONFIG_V1_SUBMIT " + externalV1.submit("C"));
        System.out.println("CONFIG_V1_INSPECT " + externalV1.inspect());
        System.out.println("CONFIG_V2 " + externalV2.submit("D"));
        System.out.println("INTERNAL " + byAnnotation.internal("E"));
        check(core.submissions == 5);
        System.out.println("ASSERT submissions=5");
    }
}
~~~

Compile with Java 17 or higher:

~~~bash
javac --release 17 -encoding UTF-8 AspectSelectionDemo.java
java AspectSelectionDemo
~~~

Actual output **verified with `javac --release 17` and the JVM**:

~~~text
CORE submit A
DIRECT saved:A
ANNOT BEFORE submit
CORE submit B
ANNOT AFTER saved:B
ANNOT saved:B
CORE inspect
ANNOT_INSPECT healthy
CORE submit C
CONFIG_V1_SUBMIT saved:C
CONFIG_V1 BEFORE inspect
CORE inspect
CONFIG_V1 AFTER healthy
CONFIG_V1_INSPECT healthy
CONFIG_V2 BEFORE submit
CORE submit D
CONFIG_V2 AFTER saved:D
CONFIG_V2 saved:D
CORE internal
CORE submit E
INTERNAL saved:E
ASSERT submissions=5
~~~

### 7.1. Why Does the Same `Core.submit` Sometimes Have Advice and Sometimes Not?

`core.submit("A")` calls the target directly, with no interceptor. `byAnnotation.submit("B")` passes through a proxy with a rule checking `@Observed`, so it prints before/after. `externalV1.submit("C")` passes through a proxy yet rule V1 does not select `submit`, so it prints no advice. `externalV2.submit("D")` also passes through a proxy and rule V2 selects `submit`, so advice runs.

**The proxy mechanism is identical. The rule source changes the selected call set.** And although the annotation sits on `submit` in all four cases, the annotation does not force advice to appear by itself.

### 7.2. Why Is `inspect()` Observed Under V1 Yet Not Under Annotation?

`inspect()` lacks `@Observed`. The annotation rule does not select it, so `byAnnotation.inspect()` runs only core. External rule V1 contains the name `inspect` and selects it, even though `Core.inspect` has no annotation in source.

This is the advantage of external selection when avoiding source edits. Simultaneously, if V1 is misconfigured or overly broad, it can select an unintended method.

### 7.3. Why Does Switching V1 to V2 Not Modify `Core`?

Rule data is passed into `fromExternalNames` as an immutable snapshot `Set.copyOf`. When creating `externalV2`, the program supplies a different rule to a **new proxy instance**. `Core` method declarations and `@Observed` stay untouched.

**Do not infer from the demo that production config files auto-reload.** In reality, updating a live policy requires loaders, validation, publication, and lifecycles.

### 7.4. Why Does `INTERNAL saved:E` Have No Advice?

`byAnnotation.internal("E")` enters the proxy, yet `internal` lacks `@Observed`, so the handler delegates to `core`. Inside `Core.internal`, the call `this.submit("E")` executes on `core` itself, **without passing through the proxy**. The annotation still sits on `submit`, yet interception does not observe that internal execution.

A bytecode weaver instrumenting real execution join points may cover self-calls depending on capability; **changing rules externally or in code does not fix proxy limitations**.

### 7.5. Why Does It Only Count `submissions=5`?

The submit calls are `A`, `B`, `C`, `D`, and `E`. Advice may appear or not, yet in the example each path invoked the target once, so the counter equals `5`. This separates **business execution count** from **advice application count**.

### 7.6. Intentional Limitations of the Demo

- External config is **simulated with a `Set`**, without file parsers, remote registries, or hot reload. It suffices to compare *rule sources* without illustrating real config I/O.
- The external rule checks only `method.getName()`, without distinguishing overloaded signatures. A production system needs tighter selectors.
- The handler does not aim to handle `equals/hashCode/toString`, access policies, or classloader/plugin corner cases completely.
- The demo illustrates interface proxies, not structural introductions or field/constructor weaving.
- Rules V1/V2 wrap the same `core`, reading/writing shared core state; separate proxies do not create transactions/isolation automatically.
- `Set.copyOf` snapshots names; it does not verify schema compatibility or validate rules.
- `println` is used to show event order clearly; in real applications, logging/metrics have their own failure modes, latency, and privacy policies.

## 8. External Rules Need Schemas and Rigorous Validation

Selecting solely by `method.getName()` in the example is intentionally simplified. In production, two overloads:

~~~java
String submit(String id);
String submit(String id, boolean urgent);
~~~

both share `getName() == "submit"`. If a rule targets only one overload, it needs:

- Declaring type / inherited method.
- Method name.
- Parameter types and return type when appropriate.
- Join-point kind: call or execution.
- Public/private/static/final and engine limits.
- Method annotations, type annotations if required by rule.
- Classloader/module scope.
- Include/exclude precedence.

A flawed selector can cause **false positives** (selecting unintended methods) or **false negatives** (missing methods that must be selected).

### 8.1. Avoid Treating Package Names as Immutable Contracts

Package/type names are part of code structure and can change during refactors. If external rules bind directly to names, verify that renames/moves update policies too. You can use marker interfaces, stable annotations, or clearer contracts as anchors, though they also carry trade-offs.

### 8.2. Invalid Configuration Must Have a Policy

Errors to detect:
- Method/type missing in the new version.
- Syntactically valid selector matching 0 join points unexpectedly.
- Rule matching too many join points.
- Conflicting `include` and `exclude` conditions.
- Two policies with undefined precedence.
- Out-of-range values or missing parameters.
- Rule requiring a join-point kind unsupported by the current interceptor.
- External config referencing a nonexistent classloader.

You can **fail-fast**, block rollout, warn, or fall back depending on the concern. For authorization, a rule error silently skipping interception creates a vulnerability; for metrics, contractual fail-open may be acceptable.

## 9. When Policies Are Mandatory: Coverage Matters More Than Rule Location

Distinguish three concern types:

| Concern | If One Method Is Missed | Policy to Consider |
| --- | --- | --- |
| Best-effort metrics | Loses some observability | Alerts/coverage reports, sometimes fail-open |
| Compliance audit | May lose critical evidence | Enforce at trusted boundary, fail-closed or durable audit design |
| Authorization | May permit unauthorized action | Default-deny / policy-as-code, comprehensive bypass tests |
| Retry | May skip retry or apply unsafe retry | Select only idempotent/transient paths |
| Cache | May call business logic unnecessarily or return wrong data | Key/TTL/auth isolation and tests |

**No rule storage location guarantees coverage by itself.**

- In-code annotations: someone can **forget to add the marker**.
- External config: patterns can be **wrong or stale after refactoring**.
- Both: selectors may be **accurate yet runtime calls bypass the proxy**, classes go unwoven, or advice is short-circuited by another layer.

For critical security policies, design enforcement at trust boundaries rather than merely "seeing an annotation" or "having a line in a config file."

### 9.1. Explicit Opt-In vs Default-On

- **Opt-in via annotation:** only marked methods receive the concern. Narrow control, fewer surprises, yet easy to miss one.
- **Default-on via external rule:** all methods in scope receive the concern unless excluded. Broad coverage, yet raises risk of hitting internal helpers, sensitive methods, or performance-critical paths.
- **Hybrid:** broad rules apply only to clear contract markers; exceptions are managed via review; most importantly, tests detect missing coverage.

There is no one-size-fits-all answer. Choose based on the **consequence of false negatives versus false positives**.

## 10. Refactoring: Who Will Catch Drifted Rules?

### 10.1. Renaming a Method When the Annotation Is on the Method

If a developer renames `submit` to `placeOrder` while keeping `@Observed` on the new declaration, metadata stays next to the method. However, runtime interception can still change if another pointcut depends on the old name, the proxy interface changed, or woven classes were not rebuilt.

### 10.2. Renaming a Method When External Rules Match by Name

Config `"submit"` can **fail to match** the new `placeOrder` method. Source builds still succeed if no rule check exists; the bug surfaces only as missing metrics/audits/authorization in production.

Therefore, **configuration-to-code validation** is needed at build/integration time:
- Resolve selectors against the built artifact.
- Assert the expected matched-method set.
- Fail if mandatory rules have 0 matches.
- Assert no matches outside permitted types/modules.
- Diff matched sets across two versions.

### 10.3. Signature Changes and Overloads

A rule matching by method name may not notice parameter type changes. Annotations attached directly to declarations survive refactors better, yet if a method is split apart, annotations do not automatically pick the right boundary. Regardless of rule source, **the business contract owner must re-verify interception intent** after major refactors.

## 11. Versioning: Rules Are Also Part of the Release

An application version includes not only `.java`/`.class` files, but also:

~~~text
Runtime behavior =
  application artifact version
+ aspect/advice implementation version
+ pointcut/config version
+ proxy/weaver/agent version
+ classloader and deployment topology
~~~

If new code runs with old config, external rules may miss renamed methods or match unintended new methods. If old code runs with new config, rules may reference APIs that do not yet exist.

With annotations, code and metadata typically travel in the same commit/build, yet the advice implementation may live in another module with its own version. Both models still require compatibility policies.

### 11.1. Configuration Drift Across Environments

Dev may enable tracing, staging disable it, and production require mandatory auditing. Without an **environment matrix**, teams can test one execution path and release another. Annotation metadata may stay identical while **interpretation** is altered by external settings.

Checklist:
- Active rules per environment.
- Matched join-point lists.
- Aspect/advice ordering.
- Runtime mechanisms and classloaders.
- Policies for missing rules/unknown fields.
- Post-rollout monitoring signals.

### 11.2. Version Rules with the Artifact or Independently?

Independent external configuration offers operational flexibility; however, the more decoupled lifecycles become, the more you need:
- Schema versioning.
- Minimum/maximum compatible application versions.
- Signature validation.
- Owner approvals and change logs.
- Rollback semantics.
- Canary/shadow matching to detect coverage shifts prior to applying.

## 12. When Hot Reload of Dynamic Config Is Needed

If an application wants to change selectors while running, understand **two independent requirements**:

1. Changing the **rule data**.
2. Ensuring the **interception mechanism can observe the new set of join points**.

An existing proxy whose handler reads rules via `AtomicReference<ImmutableRuleSet>` can allow changing matching policies across **methods already passing through the proxy**. Yet it **does not make raw target calls suddenly route through the proxy**, nor does it automatically instrument constructors/fields/private executions.

A compile-time weaver that wove only selected methods may have no hooks on methods outside that set. Updating external config to select a new method **will not give that method an advice hook if it was never instrumented**.

### 12.1. Rule Snapshots Must Never Be Half-Applied

For dynamic config:

~~~text
read and parse candidate config
         |
validate entire schema + references
         |
compute immutable RuleSet version N+1
         |
publish atomically to dispatcher
         |
old in-flight invocations -> policy snapshot N, if contract chooses so
new invocations -> policy snapshot N+1
~~~

This is a **design pattern**, not a built-in API. If a dispatcher reads mutable fields updated piecemeal, two requests can observe a mixed half-old, half-new rule set.

You must also specify **when the snapshot is captured**: at the start of the proxy call, at each join point, or on each retry attempt? If an operation spans multiple calls and policy changes mid-flight, logical-request version pinning may be needed.

### 12.2. Rollback and Authority to Change Rules

If changing an external rule can enable/disable authorization, permission to edit config equals **permission to change security policy**. You need authentication/authorization on the control plane, code reviews or approvals, audit events, immutable histories, and safe rollbacks.

Do not turn "config without code deploys" into "anyone with file-write access can disable security concerns."

### 12.3. Per-Tenant/Request Configuration

A per-tenant policy must clarify trusted tenant identity sources and isolation. Never put a global mutable `currentTenant` for matchers to share across threads. You can pass request context or resolved policy per invocation, while still handling `ThreadLocal` cleanup/async context propagation properly.

**Rule location does not solve thread safety or security context**; those are separate responsibilities.

## 13. Hybrid Model: Annotations as Stable Signals, Config as Policy

An often maintainable approach:

~~~text
SOURCE:
    @BusinessOperation
    public Result execute(...)

EXTERNAL:
    select methods annotated @BusinessOperation
    attach metrics advice in production
    attach test observer in test environment
    configure sampling rates and excludes
~~~

This example is an **architectural description**. The annotation defines a **stable semantic contract**: this is a business operation; configuration decides **which concerns apply and at what level**. The two sides divide responsibilities.

Pros:
- Reduces rule coupling to method names.
- Avoids source edits when changing sampling/observability policies.
- Easy to bound class sets using reviewed metadata.
- Allows centralized tooling to discover annotations across artifacts.

Risks:
- Must inspect two places to understand behavior: source and policy.
- Annotations must be created with retention/targets compatible with consumers.
- Method authors can still forget annotations.
- External rules can still be disabled or missing in an environment.
- Meta-annotation/interface inheritance behavior must be defined clearly.
- If used for security rules, default-deny and coverage tests remain mandatory.

**Hybrid is not automatically safer**; it simply separates types of intent and owning teams.

### 13.1. Distinguishing Marker Annotations from Behavior Configuration

A `@BusinessOperation` marker should not be described as "creates metrics automatically"; it only says **the method belongs to a domain-meaningful set**. External rules can map that marker to advice and parameterize collection levels.

This also avoids changing public code contracts merely to tweak a sampling rate.

## 14. Why Annotations Should Not Contain Every Policy Parameter

An annotation can carry elements:

~~~java
@Observed(level = "verbose", captureArguments = true)
public Receipt pay(Request request) { ... }
~~~

This is an illustrative fragment; `Observed` must declare the corresponding elements. If such parameters involve secrets, external endpoints, operational sampling knobs, or tenant-specific settings, hardcoding them in source easily leads to:
- Forced rebuild/deploy just to tweak a runtime knob.
- Each environment needing different behavior while bytecode annotations remain fixed.
- Risk of exposing info via classfiles/reflection.
- Annotation attribute bloat making APIs unstable.

One direction: annotations express **stable meaning**, while external policies decide **frequency, destinations, filters, or toggle permissions** within security contracts.

Conversely, if a policy requires source-level review due to security impact, moving all parameters into an ungoverned dynamic registry is equally dangerous.

## 15. Trade-Offs in Testing and Debugging

### 15.1. For In-Code Annotations

Key tests:
- Correct `@Target`/`@Retention`.
- Annotation present on **the right element**.
- Does the reader inspect interface or implementation, method or class?
- Are `@Inherited` or meta-annotations supported?
- Overloaded methods are not mismatched.
- Annotation present yet **interceptor does not run** on raw/bypass paths.
- Changing annotation values changes the behavioral contract as intended.

### 15.2. For External Configuration

Key tests:
- Parser/schema validation.
- All named types/methods resolve against the artifact.
- Rules match the **exact set** of join points, not merely a nonempty set.
- Renames fail tests loudly.
- Include/exclude precedence makes sense.
- Rule version is compatible with runtime artifact.
- Hot reload or snapshot publication works properly if supported.
- Failure policy when config is unreadable/invalid.
- Different environments do not drift unintentionally.
- Unauthorized config changes are blocked and audited.

### 15.3. For Both

- Test that proxies/weaving are **actually installed**, not just calling pure matchers.
- Test paths that should run advice and paths that **should not run advice**.
- Test exceptions and `finally` cleanup.
- Test short-circuits/retries do not violate business result contracts.
- Test async completion and `ThreadLocal`/request context if used.
- Test raw vs proxy targets, self-invocation, and classloaders.
- Test running the real release artifact rather than raw builds.
- Measure overhead/p95-p99 and count of instrumented join points.

**Being able to read an annotation or validate a config file is not yet an AOP integration test.**

## 16. Advice Ordering Is Not Purely a Syntax Issue

An application may compose concerns:

~~~text
Authorize
  -> Cache
      -> Transaction
          -> Audit
              -> Target
~~~

Outer/inner ordering affects:
- Whether permission checks run before or after cache hits.
- Whether audit records attempted, returned, or committed events.
- Whether retries sit inside or outside transactions.
- Whether lock scopes are held across network I/O.
- Which exceptions outer advice observes.

Annotations right on a method may list `@Authorized` and `@Cached`, yet **runtime order cannot be inferred automatically** without a precedence rule. External config can express order explicitly, though unvalidated rules can still alter behavior unexpectedly.

**Where rules live does not replace verifying order and boundaries.**

## 17. Mistakes When Thinking "Annotations Refactor Easier Than All External Rules"

Annotations usually follow declarations, yet pitfalls still arise:
- The annotation sits on an **interface method**, while the implementation lives in another class.
- Overriding methods do not automatically inherit method annotations under all reflection lookups.
- Refactoring a method into helpers leaves the annotation off the public boundary needing protection.
- Code generation creates new methods without copying expected metadata.
- Classloaders load an old artifact missing the annotation.
- `SOURCE`-retained annotations vanish if the reader runs at runtime.
- A type-level marker is interpreted differently by scanners across two modules.

Thus annotations reduce some **name-string drift**, without exempting you from integration tests.

## 18. Mistakes When Thinking "External Config Always Toggles Everything Cleanly"

If an external rule updates at runtime, you may encounter:
- Proxy handlers still holding old snapshots.
- Weavers never having instrumented newly selected methods.
- Pointcut match caches not invalidated.
- Different nodes receiving new config at different times.
- An in-flight request seeing two policy versions.
- Rules updating between two retry attempts.
- New config requiring a join-point kind unsupported by the tool.
- Security policy disabled on one node while another node still enforces it.

**Dynamic policy changes are a distributed rollout/version consistency problem**, not merely editing a file.

When behavior must stay consistent across instances, consider coordinated rollouts, version telemetry, canary tests, and safe modes on policy mismatches.

## 19. Reducing Runtime Overhead and Performance Risks

There is no rule that annotation matching is always faster than external matching or vice versa. Costs usually stem from:
- Number of instrumented join points.
- Time resolving `Method` and reading metadata.
- Cost of parsing/compiling external selectors.
- Caching matching tables properly across classloaders/versions.
- Advice execution time (logging, metrics, network, locks).
- Number of `proceed` calls from retries or nested interception.
- Per-invocation allocations / context propagation.

A strategy:
1. Parse, validate, and resolve selectors at startup/build when appropriate.
2. Cache immutable match decisions per method/signature/classloader.
3. Do not scan annotation graphs or regexes from scratch on every hot invocation unnecessarily.
4. Do not hold a global lock across `proceed` just to read config.
5. For live policies, use versioned immutable snapshots with safe publication.
6. Monitor cache size/eviction when dynamic loaders can unload.
7. Benchmark baseline without aspects, annotation selection, and external selection on the **same target/workload**.

**More important than microbenchmarking the matcher is behavioral correctness.** A buggy rule selecting 10,000 methods instead of 100 can cause huge overhead even if each check takes only a few nanoseconds.

## 20. Project Selection Process

### Case A: Method Authors Want to Declare Intent Clearly

Choose annotations when:
- Stable meaning belongs to the API/domain contract.
- You have permission to modify source.
- The team wants markers reviewed alongside code.
- Scope is small and individual methods have clear roles.
- Missing markers are caught by tests or static analysis.

Example: `@DomainCommand` marks methods considered domain operations; external policy can configure logging/metrics for that group.

### Case B: Shared Policies Governed by Multiple Teams

Consider external config when:
- Every method in a scope needs a uniform concern.
- You lack permission to edit library source.
- The observability team wants to adjust sampling or exclusions.
- Approvals/rollouts/audits are needed in a policy control plane.
- Selector drift tests and deployment compatibility checks exist.

### Case C: Mandatory Security or Auditing

Never decide based on convenience alone.
- Identify the **real trust boundary**.
- Define default-deny/fail-closed where appropriate.
- Test all entry paths, including raw and self-invocation.
- Document coverage on the runtime artifact.
- Consider enforcing mandatory rules at a layer that cannot easily be bypassed.
- Separate declarative metadata, enforcement mechanisms, and resource transactions.

### Case D: Need to Separate Code-Domain Intent from Runtime Operations

Consider hybrid:
- Annotations for stable semantic grouping.
- External policies for metric sampling, destinations, allow/exclude lists.
- Immutable versioned snapshots with validation.
- Negative coverage tests.
- Tooling reporting the matched join-point set on each release.

## 21. Practical Decision Matrix

| Question | If "Yes" | Direction to Consider |
| --- | --- | --- |
| Do we own the source and should intent appear next to the method? | Yes | In-code annotations |
| Do we need to instrument a library whose source we cannot edit? | Yes | External selectors, if weaver/proxy coverage supports it |
| Does the concern apply by default across a whole module? | Yes | External scope + exclusions or marker contracts |
| Do policies change frequently for operations? | Yes | External config with designed reload/rollout |
| Is this a mandatory security condition? | Yes | Enforce at trust boundary, test bypasses; never trust markers alone |
| Are method-name rules fragile under refactoring? | Yes | Annotations/markers, typed rules, or generated validation |
| Should every developer see expected behavior when reading source? | Yes | Annotations/documented contracts |
| Want to avoid coupling domain source to infrastructure annotations? | Yes | External rules or domain-stable markers |
| Are there multiple environments? | Yes | Separate semantic intent from operational knobs |
| Is silent no-match unacceptable? | Yes | Fail-fast assertions on the matched set |
| Is there a stable weaving toolchain and ABI tests? | Yes | Can leverage rich rules, still test thoroughly |
| Only need to observe one or two operations? | Yes | Simplest, most explicit, easiest-to-test option |

You do not need to force one approach across the entire application. Each concern carries different risks/costs and can use a different strategy.

## 22. Implementation Checklist

### Defining the Contract

- [ ] Clearly state which concerns and business boundaries need AOP.
- [ ] Distinguish annotation metadata, selector rules, and interception mechanisms.
- [ ] Choose source annotations, external config, or hybrid with concrete reasons.
- [ ] Record owners authorized to edit policies and reviewers.
- [ ] Record expected join points, positive coverage, and negative coverage.

### For Annotations

- [ ] `@Target` and `@Retention` match the consumer.
- [ ] Annotations sit on the right interface/implementation/type/method.
- [ ] Metadata inheritance/meta-annotation/repeatable policies are clear.
- [ ] Declaration/refactor changes fail tests if coverage drops.
- [ ] Do not confuse annotations with security or transaction guarantees.
- [ ] Never stuff secrets/runtime knobs into annotation values.

### For External Config

- [ ] Schema, versioning, and validation exist.
- [ ] Selectors distinguish overloads/signatures properly.
- [ ] Unmatched files or overly broad matches are detected.
- [ ] Include/exclude and advice precedence are defined.
- [ ] Config-to-code compatibility checks run in CI.
- [ ] Reload/snapshot semantics are accurately documented.
- [ ] Permission to update config is controlled with an audit trail.
- [ ] A rollback plan exists for rules.
- [ ] Release environments use the matching versioned policy artifact.

### For the Interception Mechanism

- [ ] Join-point kinds and proxy/weaver coverage are clearly known.
- [ ] Proxy vs raw target calls are tested.
- [ ] Self-invocation, nested calls, and exception/`finally` paths are tested.
- [ ] Concurrent requests and async contexts are tested if needed.
- [ ] Unintended duplicate advice/retries/side effects are avoided.
- [ ] Target classloaders and build/deploy provenance are verified.
- [ ] Matched sets, errors, p95/p99, overhead, and caches are monitored.

## 23. Common Misconceptions

1. **"Having an annotation makes AOP run automatically."** False: annotations are only metadata.
2. **"Having a config file makes proxies appear automatically."** False: interception mechanisms must be installed.
3. **"Without annotations you cannot write AOP."** False: structural, signature, or flow pointcuts can use other sources.
4. **"External rules always need less maintenance."** They can go stale on refactors and require validation.
5. **"Annotations are always better than config for security."** Developers can omit them or code can bypass interceptors.
6. **"External config always hot-reloads."** Depends on build/load/proxy lifecycles and publication.
7. **"Switching V1 to V2 in the demo meant reloading a runtime file."** The demo created a **new proxy** with a different snapshot.
8. **"Source metadata near code means full runtime coverage."** Weavers/proxies and self-calls can still miss paths.
9. **"Config by method name distinguishes overloads."** Not unless parameters are checked.
10. **"Matching the right rule is enough."** Actual invocations must still be intercepted.
11. **"No annotation means a method cannot be instrumented."** It can be selected via external rules.
12. **"If an external rule selects a final class, subclass proxies always work."** Proxy mechanisms have their own constraints.
13. **"Annotations on interfaces automatically exist on implementations."** Lookup semantics must be defined.
14. **"All join-point kinds are supported just because config can describe them."** Tools have capability limits.
15. **"A new wildcard affects only current methods."** It can match classes/methods added later.
16. **"Config owners do not need code reviews because they only edit text."** Config can alter critical security/behavior.
17. **"Annotation review is enough; no tests needed."** Does not prove advice actually runs.
18. **"Updating policy between two requests is always atomic."** Immutable snapshots/publication are required.
19. **"`ThreadLocal` current config auto-propagates across executors."** No.
20. **"Runtime metadata readers automatically see `CLASS`/`SOURCE` annotations."** Retention governs reflection visibility.
21. **"A matcher cache record works regardless of classloader."** It can confuse type identities and leak loaders.
22. **"Adding threads fixes all advice overhead."** Global locks/I/O can still bottleneck.
23. **"In-code is static; external is dynamic."** Those are two independent axes.
24. **"A proxy intercepts all private/self-calls."** JDK interface proxies only see calls routed through the proxy.
25. **"Once rule sources are right, the system cannot be bypassed."** Every entry path needs testing.
26. **"Fail-open is always fine when annotations/config are missing."** Not for mandatory authorization.
27. **"Sampling rates should be hardcoded into annotations on every method."** Makes operational migrations harder.
28. **"To add advice to unwoven methods, just reload config."** Hooks may not exist there.
29. **"New config running against old binaries will definitely match."** Signature/version drift can break matching.
30. **"`Set.copyOf` automatically validates business rules."** It only copies collections per Java contracts.

## 24. Self-Check Questions

**Question 1.** What do annotations and external config have in common?  
**Answer:** Both can act as data sources for selecting join points; neither runs advice on its own.

**Question 2.** Why does `core.submit("A")` have no advice even though `Core.submit` has `@Observed`?  
**Answer:** Because the caller goes straight to the raw target without passing through the proxy.

**Question 3.** Why does `externalV1.inspect()` have advice while `byAnnotation.inspect()` does not?  
**Answer:** V1 selects the name `inspect` via the external rule, whereas the implementation method lacks `@Observed`.

**Question 4.** What risk does renaming a method carry for external selectors?  
**Answer:** Old selectors can match 0 methods or match the wrong ones; validation and matched-set tests are needed.

**Question 5.** Do annotations make security safe automatically?  
**Answer:** No. Enforcement at trust boundaries and bypass tests are required.

**Question 6.** Can changing runtime config make a JDK interface proxy intercept private methods?  
**Answer:** Not by config alone; proxy capability does not support intercepting private execution.

**Question 7.** Why did the demo create `externalV2` instead of mutating `externalV1`?  
**Answer:** Because `Rule` uses an immutable snapshot; the demo is not designed for hot reload, so it creates a wrapper with another policy for comparison.

**Question 8.** Should YAML be parsed and regexes compiled on every invocation?  
**Answer:** Usually no; parse/validate early, cache decisions appropriately, and measure overhead.

**Question 9.** What value does the hybrid model bring?  
**Answer:** Marker annotations can record stable meaning in source, while external policies control operationally changing knobs/concerns.

**Question 10.** If an external rule matches 0 methods yet is syntactically valid, should that be treated as success?  
**Answer:** Not by default; for mandatory policies, fail fast or emit a severe warning per contract.

**Question 11.** When two proxies wrap the same `core`, does choosing different rules create two `core`s?  
**Answer:** No, not in the demo; both delegate to the same `core`, and `submissions=5` totals all executions.

**Question 12.** Why does `this.submit("E")` not print advice?  
**Answer:** Internal calls on the target do not pass through the proxy, even though the method is annotated.

**Question 13.** Can external config introduce risks beyond performance?  
**Answer:** Yes: policy/security risks, sensitive data exposure, version mismatches, and semantic shifts.

**Question 14.** What conditions are required before claiming "config needs no deployment"?  
**Answer:** A mechanism supporting runtime reload, atomic policy publication, and coverage of newly selected join points.

## 25. Summary

**In-code annotations** emphasize **intent sitting right next to declarations**, aiding discoverability, code review, and precise method selection; in return, they add metadata dependencies into source, require multi-file edits when policies change, and carry omission risks. **External configuration** emphasizes **centralized governance and tunability**, supporting cross-cutting rules across modules/third-party code or operational policies; in return, it drifts easily on signature/package changes and demands schema validation, policy ownership, and rollout/rollback controls.

Both are merely **selection sources**. **Pointcut resolution** and the **interception runtime** decide whether advice actually runs. The Java 17 example verified that the exact same `Core` can be observed differently when selecting annotation rules vs external rules, and that having an annotation on `submit` does not automatically intercept raw/self calls.

Good choices stem from **contracts, concern criticality, policy governance, and testability**, not syntactic preference. For long-lived systems, it is usually best to separate **stable semantic intent** from **changeable operational knobs**, version rules, and **test both positive and negative join-point coverage on real artifacts**.
