# Build-Time Warnings or Errors to Enforce Architecture Rules in AOP

In **Aspect-Oriented Programming (AOP)**, aspects are not limited to using advice to handle runtime calls. Some aspect models integrate into the program during **compile-time or post-compile weaving**, enabling checks on **code structure and static join point shadows** right during the build process. When an architecture rule is violated, the tool can emit a **warning** for author review, or an **error** to refuse producing the artifact.

For example, a software organization specifies that **domain code must not directly depend on infrastructure-layer implementations**; or that a legacy API is only allowed during a transition period. Instead of waiting for real requests to run and inspecting logs, a build-time checker can detect **type dependencies, API signatures, certain call sites, or type-structure changes** according to its analysis capabilities.

This lesson belongs to the **Structural Changes** group: when an aspect supports **introduction/inter-type declaration**, it can add interfaces, members, or type relationships. Architecture rules must describe the **desired structure before/after changes**, not merely the set of methods intercepted by advice. The lesson focuses on designing rules, choosing severities, locating errors, coordinating with weaving, building test suites, and integrating results into CI.

**Scope:** **general** basic and advanced AOP knowledge. There is no single warning/error syntax or static join point kind across all AOP tools. The Java 17 example below uses the **Java Compiler API and an annotation processor** to clearly demonstrate generating real diagnostics from source; this processor is **not a bytecode weaver**, yet is a useful complementary mechanism when architecture needs type-level structure checks beyond a pointcut's capabilities.

## 1. Foundation: program structure and inspection timing

- **Aspect:** a collection of crosscutting concerns, pointcuts/advice, and sometimes structural change declarations.
- **Join point:** a program point where intervention is possible; e.g., method call or method execution if supported by the model.
- **Pointcut:** condition selecting a set of join points; has statically determinable parts and runtime-dependent parts.
- **Advice:** before/after/around or other behavior running at selected join points.
- **Weaving:** integrating aspects into source, compiled code, at class loading, or via proxies.
- **Introduction/inter-type declaration:** bringing members, interfaces, or structural relationships into a type via a supporting AOP mechanism.
- **Architecture invariant:** a property that software structure must preserve, such as dependency direction between layers or allowed API types.
- **Build diagnostic:** a warning/error emitted by a compiler, weaver, processor, or analyzer during the build.

With multiple aspects, distinguish:
1. **Point selection:** which call sites or execution points a pointcut can select.
2. **Structural change:** which new members/type relations an introduction can create.
3. **Verification:** rules reading source, type models, bytecode, or effective post-weave structure.
4. **Enforcement:** runtime advice is still needed when conditions are only determinable at runtime.

### 1.1 Static checking differs from runtime advice

| Criterion | Build-time warning/error | Runtime advice |
| --- | --- | --- |
| When | Analyzing source, types, or bytecode | When actual invocations occur |
| Requires a request? | No | Yes |
| Evidence | Type dependencies, signatures, static calls, artifact structure | Args, identity, target, context, control flow |
| Outcome | Diagnostic or build failure | Logs, metrics, returned result, or exception |
| Limitations | Cannot fully know dynamic values, reflection, late-loaded implementations | Can be bypassed if calls skip the interception boundary |
| Handled by | Developer, build, and CI | Caller, service, operators |

A static architecture flaw can be caught before the program runs. However, **PASS at build time does not prove all runtime behavior is protected**. For example, an annotation "requires permission check" appearing in source does not prove the user actually has permission when a request runs.

### 1.2 Phases where rules can appear

~~~text
Source + architecture rules
          |
          v
Parse / symbol and type resolution
          |
          v
Static architecture checks
          |             |
       WARNING         ERROR
          |             |
          v             +--> build FAIL
Weaving / introductions (if supported)
          |
          v
Post-weave structural checks
          |
          v
Tests -> Package / release
~~~

This is a **conceptual pipeline**. Do not assume every tool executes in that exact order: some systems integrate weaving into the compiler, some transform binaries after compilation, or only use runtime proxies. An invariant targeting the **post-weave artifact** must be checked on the effective structure at the right phase; checking source before introductions is insufficient.

## 2. Warnings and errors must reflect policy

### 2.1 Warning – requires review without automatically blocking the artifact

Warnings make sense when:
- A legacy API is still permitted yet on a migration path.
- A type shows signs of coupling or suspicious naming conventions.
- A method has incomplete metadata requiring manual evaluation.
- A call site risks going through an old API without certainly violating policy.
- A structural introduction may create points needing review in the next release.

Good warnings carry a **rule ID, location, evidence, and remediation hint**; vague warnings are easily ignored when numerous.

### 2.2 Error – blocks build when an invariant is broken

Errors fit when policy has sufficient evidence:
- Domain declares a field depending on a forbidden concrete infrastructure type.
- Public API exposes a forbidden internal type.
- An introduction creates an invalid type/member per compiler/weaver rules.
- The module dependency graph contains an edge or cycle forbidden by policy.
- A static method-call join point goes from domain to a forbidden API, if the analyzer can determine it.

Distinguish **real structural flaws** from runtime suspicions unprovable from source. If a rule has high false positives, do not automatically promote it to an error without defining an exception policy.

### 2.3 Graduating warnings to errors on a roadmap

~~~text
Discover baseline -> Warn -> Fix new violations -> Reduce debt -> Enforce error
~~~

Practical roadmap:
1. Collect rule output on a clean build to establish a baseline.
2. Remove inaccurate warnings, refine matchers and documentation.
3. Block or require review for **new** violations.
4. Shrink existing exceptions with owners and expiration dates.
5. Promote to error once an invariant is clear enough and consistently applied.

**Warning-as-error** is a separate policy. The Java compiler has the **`-Werror`** option in appropriate circumstances to fail builds on warnings; other analyzers/weavers have their own mechanisms. Do not assume every warning stops the build automatically.

## 3. Writing a verifiable architecture rule

A rule should have:

| Component | Example |
| --- | --- |
| ID | ARC001 |
| Goal | Domain must not depend on concrete infrastructure |
| Scope | Types belonging to the domain package |
| Condition | Field declared with a type belonging to the infrastructure package |
| Severity | ERROR |
| Location | The field causing the dependency |
| Message | domain depends on infrastructure |
| Remediation | Invert dependency through an appropriate abstraction |
| Exceptions | Bounded, justified, with an owner |
| Tests | One PASS fixture, one FAIL fixture |

**Pseudo-rule** example, not a universal configuration language:

~~~text
ARCH-RULE ARC001:
    scope = types in demo.domain
    if declared field type belongs to demo.infra:
        ERROR "depend on an appropriate port instead"

ARCH-RULE ARC002:
    scope = types in demo.domain
    if declared field type belongs to demo.legacy:
        WARNING "review and migrate legacy dependency"
~~~

**Conditions must be narrow and precise.** The two rules above only check **field types**. They do not block method calls, constructor parameters, method returns, generic type arguments, or reflection. Do not document "forbids all uses of infrastructure" when the implementation checks only one reference form.

### 3.1 Call-site rules must observe the exact call point

Suppose source has:

~~~text
domain.OrderService.submit()
         |
         +---- call infra.SqlRepository.persist()
                              ^
                              prohibited call edge
~~~

If the invariant forbids **dependencies from a domain caller to an infra callee**, a rule on **method calls** can be useful. Selecting only **method execution** of `persist` is insufficient to determine **which layer the caller belongs to**.

Some AOP languages allow declaring warnings/errors when a **static pointcut** matches determinable call sites at build time, conceptually:

~~~text
aspect ArchitectureGuard:
    when domain-layer call site targets an infrastructure API:
        declare ERROR "[ARC001] Direct call prohibited"

    when a visible call uses legacy API:
        declare WARNING "[ARC002] Legacy call requires review"
~~~

**This is pseudocode**, not syntax compatible with every AOP compiler. Static call matching depends on call-join-point semantics, owner types, symbol resolution, classpath, and generated/bridge method rules.

### 3.2 Type-level rules do not have to be pointcuts

To check requirements such as:
- A class must implement the right interface.
- Public APIs must not expose implementation types.
- Classes in package A must not declare fields from package B.
- A type must not have duplicate members caused by introduction.

We can use **type checkers, annotation processors, AST analyzers, or bytecode scanners** instead of forcing everything into a pointcut. Architecture governance can combine multiple tool types, as long as evidence and execution timing are clear.

## 4. Java 17 example generating real compile-time diagnostics

The program **BuildArchitectureRulesDemo.java** runs an in-memory compilation task using the **Java Compiler API**. An **annotation processor** inspects fields of type `demo.domain.OrderService` and:
- Permits fields of type **`demo.port.Store`**.
- Emits **ERROR ARC001** if a field has type **`demo.infra.*`**.
- Emits **WARNING ARC002** if a field has type **`demo.legacy.*`**.

This example is **not an Aspect compiler/weaver**; it teaches the build-time diagnostic mechanism an architecture rule enforcement system can apply alongside AOP. For rules checking **static call join points**, an analyzer better suited to method bodies or bytecode is needed.

Save the entire file below as **BuildArchitectureRulesDemo.java**:

~~~java
import java.net.URI;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.ToolProvider;

public class BuildArchitectureRulesDemo {
    static final class Source extends SimpleJavaFileObject {
        final String source;

        Source(String className, String source) {
            super(URI.create("string:///" + className.replace('.', '/')
                    + JavaFileObject.Kind.SOURCE.extension),
                  JavaFileObject.Kind.SOURCE);
            this.source = source;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreErrors) {
            return source;
        }
    }

    @SupportedAnnotationTypes("*")
    @SupportedSourceVersion(SourceVersion.RELEASE_17)
    public static final class ArchitectureProcessor
            extends AbstractProcessor {
        @Override
        public boolean process(
                Set<? extends TypeElement> annotations,
                RoundEnvironment round) {
            if (round.processingOver()) return false;

            for (Element type : round.getRootElements()) {
                if (!(type instanceof TypeElement t)
                        || !t.getQualifiedName().contentEquals(
                                "demo.domain.OrderService")) {
                    continue;
                }

                for (Element field : t.getEnclosedElements()) {
                    if (field.getKind() != ElementKind.FIELD) continue;
                    String usedType = field.asType().toString();

                    if (usedType.startsWith("demo.infra.")) {
                        processingEnv.getMessager().printMessage(
                            Diagnostic.Kind.ERROR,
                            "ARC001 domain depends on infrastructure: "
                                    + usedType,
                            field);
                    } else if (usedType.startsWith("demo.legacy.")) {
                        processingEnv.getMessager().printMessage(
                            Diagnostic.Kind.WARNING,
                            "ARC002 review legacy dependency: "
                                    + usedType,
                            field);
                    }
                }
            }
            return false;
        }
    }

    static void check(String scenario, boolean bad) {
        List<JavaFileObject> files = new ArrayList<>();
        files.add(new Source("demo.port.Store",
                "package demo.port; public interface Store {}"));
        files.add(new Source("demo.infra.SqlStore",
                "package demo.infra; public class SqlStore {}"));
        files.add(new Source("demo.legacy.LegacyClient",
                "package demo.legacy; public class LegacyClient {}"));

        String fields = bad
                ? "demo.infra.SqlStore sql; "
                  + "demo.legacy.LegacyClient legacy;"
                : "demo.port.Store store;";
        files.add(new Source("demo.domain.OrderService",
                "package demo.domain; public class OrderService { "
                + fields + " }"));

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("JDK required");
        }

        DiagnosticCollector<JavaFileObject> collector =
                new DiagnosticCollector<>();
        JavaCompiler.CompilationTask task = compiler.getTask(
                null, null, collector,
                List.of("-proc:only", "--release", "17"),
                null, files);
        task.setProcessors(List.of(new ArchitectureProcessor()));

        boolean successful = Boolean.TRUE.equals(task.call());
        System.out.println("CASE " + scenario);

        collector.getDiagnostics().stream()
                .filter(d -> d.getKind() == Diagnostic.Kind.ERROR
                        || d.getKind() == Diagnostic.Kind.WARNING)
                .map(d -> d.getKind().name() + " "
                        + d.getMessage(Locale.ROOT))
                .sorted(Comparator.naturalOrder())
                .forEach(System.out::println);

        System.out.println(
                "RESULT " + (successful ? "PASS" : "FAIL"));
    }

    public static void main(String[] args) {
        check("allowed", false);
        check("violation", true);
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac --release 17 BuildArchitectureRulesDemo.java
java BuildArchitectureRulesDemo
~~~

Output verified by compiling and running the Java code:

~~~text
CASE allowed
RESULT PASS
CASE violation
ERROR ARC001 domain depends on infrastructure: demo.infra.SqlStore
WARNING ARC002 review legacy dependency: demo.legacy.LegacyClient
RESULT FAIL
~~~

### 4.1 Why does `allowed` PASS?

Type **`demo.domain.OrderService`** only has field **`demo.port.Store`**. This is an allowed abstraction under the example's policy. The processor emits no diagnostics, so the compilation task succeeds.

**Limitation:** depending on an interface does not guarantee perfect architecture; it merely **does not violate** the defined rules.

### 4.2 Why does `violation` have both an error and a warning?

Both fields in the violating version are checked by two conditions:
- Concrete dependency **`demo.infra.SqlStore`** -> ERROR ARC001.
- Legacy dependency **`demo.legacy.LegacyClient`** -> WARNING ARC002.

An error causes the compilation task to return failure. The warning is still collected and displayed, and does not by itself fail the build without an error or warning-as-error policy.

Diagnostics are sorted when printed to yield **deterministic stdout**. A production builder/analyzer itself should define a reproducible output format.

### 4.3 Why use `-proc:only`?

The **`-proc:only`** option runs annotation processing without generating class output artifacts of a normal compilation. In the demo, this is convenient to separate the **checking step** from the **packaging step**. Production builds can place checkers inside the real compiler or a separate build step; using this option is not mandatory for every project.

### 4.4 Limited scope of the processor

This processor intentionally inspects only:
- **A single type**, named `demo.domain.OrderService`.
- **Fields** declared on that type.
- **Field type name strings** starting with `demo.infra.` or `demo.legacy.`.

It **does not** check:
- Constructor/method parameter or return types.
- Method calls inside method bodies.
- Generics with forbidden types inside type arguments.
- Unused imports, reflection, dynamic class loading.
- All other classes in the domain package.
- Type hierarchy after an AOP structural introduction.
- Runtime authorization, cache bypass, or async behavior.

Therefore, **PASS in the demo is not an application-wide architecture certificate**. A production analyzer must traverse all committed element kinds and inspect the right representations.

## 5. Warnings/errors when structural introductions alter types

An AOP language can **add interfaces or methods** to types via introductions. Conceptual example:

~~~text
Before weaving:
  class Ledger { ... }

Structural introduction:
  add interface Auditable to Ledger
  add auditKey() member to Ledger

After weaving:
  Ledger implements Auditable
  Ledger has auditKey()
~~~

Rules must be defined:
1. Is an aspect allowed to alter `Ledger`'s public API?
2. If `Ledger` already has an `auditKey` method with an incompatible signature, what does the compiler report?
3. Does the introduced type belong to the right architectural layer?
4. Does the new member create a direct dependency from domain to infra?
5. Do rules check **pre-weave source** or **post-weave effective structure**?
6. Do other pointcuts select the new member, and could that cause recursion/advice overlap?

**There is no fixed rule that every introduction is allowed or forbidden.** Errors/warnings must follow invariants defined by the architecture owner.

### 5.1 Pre-weave vs post-weave are two different questions

| Phase | Example invariant | Limitation |
| --- | --- | --- |
| Pre-weave | Domain source declares no direct infra fields | Does not yet see introduced members |
| Post-weave | Effective `Ledger` actually implements `Auditable` | Depends on pipeline and post-weave metadata |
| Post-compile/classfile | Classfile contains no forbidden dependencies | May lose useful source-level information |
| Runtime | Audit actually emits events at appropriate invocations | Cannot be deduced from a single type declaration |

If a checker runs before introduction while the invariant speaks about the **post-weave artifact**, a PASS result is only a **single-phase check**, not proof of the final state.

### 5.2 Order of multiple transformations

Weaver A can add a method that Weaver B uses to select join points; changing processing order can alter the set of points B sees. Concept:

~~~text
W2(W1(Program)) may differ from W1(W2(Program))
~~~

Thus, manage build order, versions, classpath, generated code, and reweaving rules per the real tool. Do not assume transformations commute or that the same artifact can be rewoven repeatedly without changing behavior.

## 6. Rule quality: eliminating false positives and false negatives

**False positive:** a rule reports a violation when the structure is valid under policy.

**False negative:** a forbidden structure is not reported.

Common causes:
- Matching class names by substring without symbol resolution.
- Confusing same-named packages/types across different modules.
- Missing constructor parameters or API return types.
- Missing nested generic types and arrays.
- Failing to distinguish method call from method execution.
- Missing code generation at a later phase.
- Failing to see reflection/dynamic loading.
- Scanning source unaware of hierarchies altered by introductions.
- Incremental build caches holding stale metadata.
- Rules being accidentally disabled/suppressed.

**Checking via symbol/type models** is usually far more reliable than searching strings in source comments. Yet even a type model must clearly distinguish **declared types** from **runtime implementations** when checking dependencies.

### 6.1 Accurately reporting coverage

An architecture report should state:
- Set of sources/modules checked.
- Number of types/call sites observed.
- Which rule IDs are enabled.
- Which dependency kinds are checked and unchecked.
- Warning/error/suppression counts by ID.
- Whether the analyzer ran pre-weave or post-weave.
- Classpath, generated sources, and build variant.
- Whether clean/incremental validation ran.

If the checker did not run, **seeing no errors is not a PASS**. CI should fail if a mandatory checker was skipped because a plugin was disabled or a task did not execute.

## 7. Test fixtures: valid must pass, invalid must fail

A good rule must be tested in both directions.

| Test | Expected |
| --- | --- |
| Domain field references allowed port | PASS |
| Domain field references concrete infra | ERROR ARC001, build FAIL |
| Domain field references legacy API | WARNING ARC002 |
| Valid type with same simple name in different package | Not falsely reported |
| Domain constructor receives infra when rule covers constructors | ERROR from extended rule |
| Domain public API returns infra type if forbidden | ERROR |
| Static call from domain to infra method if call rule supported | ERROR |
| Reflection string merely containing text `SqlStore` | Not falsely reported as type reference |
| Valid introduction | PASS post-weave |
| Introduction creating member conflict | ERROR if compiler/weaver specifies |
| Source after fixing forbidden dependency | PASS in clean and incremental |
| Processor did not run despite being mandatory | CI FAIL on check configuration |

### 7.1 High-value boundary tests

- **Overloads:** methods with the same name but different parameter types.
- **Generic erasure:** bridge methods can appear in bytecode.
- **Inner/nested types:** package, visibility, and target name resolution.
- **Interface calls:** a call through an interface can lead to another concrete runtime implementation.
- **Default methods:** static rules must specify the exact call/execution point checked.
- **Generated sources:** generation and analysis order can differ.
- **Reflection:** a type can be loaded without a direct dependency detectable by scanners.
- **Multi-module:** does the analyzer actually know the full dependency graph?

Do not write a rule "forbid ALL runtime calls to module X" and then only scan source text for module name X. Scope wording strictly to identifiable evidence and add runtime controls where needed.

## 8. Organizing CI and handling results

A strict pipeline can look like:

~~~text
compile inputs
  |
  +--> source/type architecture checks
  |
  +--> aspect weaving / structural checks
  |
  +--> bytecode consistency checks
  |
  +--> unit/integration/architecture regression tests
  |
  +--> package artifact only if required checks pass
~~~

### 8.1 Enforcement policy

- **ERROR:** mandatory invariant broken -> do not release.
- **WARNING:** displayed, triaged, has an owner; fail CI only if policy requires.
- **CHECKER FAILED:** tool/config error distinct from rule violation; never silently treat as PASS.
- **CHECKER SKIPPED:** must not be treated as checked.
- **SUPPRESSION:** must have justification, specific scope, and expiration date; do not disable entire rules uncontrolled.

### 8.2 Diagnostics more useful than a generic message

A suggested message:

~~~text
ERROR ARC001
At: demo.domain.OrderService.sql
Observed: demo.infra.SqlStore
Invariant: domain must not directly reference infrastructure types
Suggestion: introduce a domain-owned port and wire adapter elsewhere
~~~

This **is not stdout of the demo**, but a development message template. Rules should record **exact locations** when the compiler has source position metadata; passing the field element in the processor helps the compiler attach the diagnostic to the relevant element.

### 8.3 Warning baselines and suppressions

If a system already has many legacy violations:
- Baseline only approved cases.
- Prevent the baseline from growing freely.
- Require justification and expiration deadlines for suppressions.
- Do not suppress mandatory errors if policy forbids it.
- Track reports over time to reduce architectural debt.
- When a rule changes semantics, rerun fixtures and baselines instead of trusting old suppression lists.

## 9. Clean builds vs incremental builds

A source change can alter type hierarchies or call edges across multiple modules. If an incremental build fails to invalidate relevant outputs, the checker might **report no new error**, whereas a clean build FAILS.

Test the pipeline:
1. Clean build with valid code -> PASS.
2. Add forbidden dependency -> ARC001 ERROR, FAIL.
3. Remove dependency -> PASS.
4. Change shared interface or structural introduction -> affected consumers must be rechecked.
5. Run the same sequence on incremental builds -> rule outcomes stay consistent.
6. Verify the final artifact uses the right code and weaver order.

If a rule checks **post-weave members** while CI only runs a pre-weave task, that is a check-configuration bug, not valid architectural evidence.

### 9.1 Dependency and precedence cycles

An architecture graph might have module edges A->B, B->C, C->A. If policy requires a DAG, the analyzer must detect cycles and report the specific path.

However, distinguish:
- **Module dependency cycle:** loop in the type/package/module graph.
- **Advice precedence cycle:** constraints A outside B, B outside C, C outside A; no valid order exists.
- **Runtime recursion:** advice calls a helper selected again by the same pointcut.

These three cannot be handled by a simple sort over an aspect list. A build-time rule must state clearly **which kind of edge** it actually analyzes.

## 10. Coordinating with runtime controls

A clean architecture can still suffer bugs:
- Direct target calls bypass proxy advice.
- Outer around advice short-circuits and skips inner permission checks.
- Async completion occurs after method return, so after-returning runs too early.
- Caches return another tenant's data due to a missing component in cache keys.
- Reflection or dynamic classloading activates an unchecked implementation.
- Retries repeat non-idempotent side effects.

These cases need proper **runtime authorization, validation, tracing, or testing**; static warnings/errors cannot replace them. Conversely, runtime advice alone does not guarantee all structural dependencies are clean.

Architectural policy should split:
- **Static rules:** what the compiler/weaver/analyzer can prove.
- **Runtime invariants:** what depends on identity, args, flow, side effects, or environment.
- **Test coverage:** proving every necessary entry path is actually controlled.

## 11. Common misconceptions

1. **"AOP only has runtime advice."** Some mechanisms support structural declarations and diagnostics at build time.
2. **"Every AOP proxy automatically reports architecture errors at compile time."** No; capability depends on the model.
3. **"Warnings must always fail."** Only when a warning-as-error policy is applied.
4. **"Errors are always syntax errors."** They can be custom architectural rule errors.
5. **"Seeing no ARC001 means no dependencies remain."** Only true within the scope of the checker that actually ran.
6. **"A field-only processor catches method calls."** No.
7. **"A method execution pointcut tells which caller violated."** Insufficient if the invariant concerns call direction.
8. **"Pre-weave PASS guarantees all post-weave members are right."** No.
9. **"An interface introduction always resolves wrong dependencies."** Not if the underlying relation remains forbidden.
10. **"Static analysis always recognizes reflection and every runtime implementation."** No.
11. **"Only 1 violation test is needed."** Positive and boundary fixtures are required.
12. **"Checker configured not to run defaults to PASS."** It must be treated as unverified.
13. **"Incremental PASS definitely matches clean PASS."** Caches and invalidation must be tested.
14. **"All warnings should be suppressed for clean output."** Destroys triage value.
15. **"Turning warnings into errors replaces runtime security."** No.
16. **"A rule with a broad name automatically covers all dependency types."** State exact data model and scope.
17. **"Generated code isn't worth caring about."** It can be the final artifact bound by policy.
18. **"Just changing weaving order resolves every conflict."** Contradictory invariants still have no solution.
19. **"A diagnostic without ID/location is good enough."** Lacks traceability and fast remediation.
20. **"Build PASS means the system cannot violate at runtime."** Static and dynamic proofs differ.

## 12. Checklist for practice and real-world deployment

- [ ] Write the architectural invariant as a short falsifiable sentence.
- [ ] Specify whether source, typed AST, compiled bytecode, or effective post-weave type is checked.
- [ ] Define scope: type, field, method signature, call site, or execution join point.
- [ ] Choose WARNING/ERROR severity consistent with policy.
- [ ] Assign rule ID, location, observed type/call, and remediation hint.
- [ ] Choose AOP declarations if supported by the model; use complementary processors/analyzers when needed.
- [ ] Check whether structural introductions alter the representation.
- [ ] Write valid PASS and violating FAIL tests.
- [ ] Write separate tests verifying warnings do not fail under default policy.
- [ ] Write boundary cases: overloads, generics, reflection, generated code, module graph.
- [ ] Verify the checker always runs in CI and is never skipped.
- [ ] Run clean + incremental builds to detect stale caches.
- [ ] Manage suppressions/baselines with owners and expiration dates.
- [ ] Do not log sensitive data in diagnostics or tests.
- [ ] Preserve runtime authentication/authorization outside static rules.
- [ ] Do not produce a release artifact if a mandatory invariant FAILS.

## 13. Self-check questions

**Question 1.** Domain declares a concrete infra field forbidden by policy. Warning or error?

**Answer:** ERROR if a mandatory constraint has clear evidence, such as ARC001.

**Question 2.** A legacy API is still used during migration, and we want to mark it for review?

**Answer:** WARNING fits; can be promoted to ERROR once policy forbids usage.

**Question 3.** Does the demo processor check method body calls?

**Answer:** No. It only inspects fields inside one type. AST/call analysis or a bytecode scanner is needed to check calls.

**Question 4.** Why must a rule forbidding calls from domain to infra distinguish call from execution?

**Answer:** The invariant concerns **dependency direction** from the caller. Execution of the callee does not identify a forbidden call site.

**Question 5.** A type gains an interface via AOP after the analyzer ran. Does pre-weave PASS prove the final type implements the interface?

**Answer:** Not yet; the effective post-weave structure must be checked.

**Question 6.** Why is the warning in the demo output not the sole reason for `RESULT FAIL`?

**Answer:** There is ARC001 ERROR. Warnings do not fail by default without warning-as-error.

**Question 7.** With the same source, a clean build reports ARC001 while an incremental build does not. Is it safe to release?

**Answer:** No. Check caching/invalidation and ensure the checker task observes the right representation.

**Question 8.** If a runtime user is unauthorized, can an error on package dependencies protect against it?

**Answer:** No. Static architecture rules do not verify runtime identity and permissions.

**Question 9.** If the checker was disabled yet output shows no errors, is that PASS?

**Answer:** No. That is **unchecked**; mandatory checks need a failure policy.

**Question 10.** Why does an architecture rule also need valid fixtures?

**Answer:** To detect false positives, ensuring the rule does not block cases allowed by policy.

## 14. Conclusion

**Build-time warnings or errors to enforce architecture rules** turn architecture from prose guidelines into an **automatically verifiable constraint system**. In AOP with structural changes, this is especially important because introductions or weaving steps can make post-build types and join point sets differ from initial source.

To design properly:
1. **Define invariants and analysis phases before writing rules.**
2. **Warnings serve review; errors block disallowed violations.**
3. **Rules must have evidence, IDs, locations, and two-way test suites.**
4. **Do not overpromise static analysis or use it to replace runtime security.**
5. **Integrate checks into CI, manage baselines, and cross-check clean/incremental builds.**

Remember: **A build PASS is only meaningful when you know the checker actually ran on the right structure, the right scope, and the right artifact version.**