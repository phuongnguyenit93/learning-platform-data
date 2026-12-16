# Boundaries with Architecture Rules, Dependency Analysis, and Clone Detection

When people mention **static analysis** (*static analysis*), they often picture warnings such as `null` dereferences, unclosed resources, or untrusted data reaching a dangerous API. Yet in a Java project, tools running alongside them in the IDE, build, and CI can also report **a module depending on the wrong layer**, **a dependency cycle**, **a disallowed external library**, or **two notably similar code fragments**.

Those results relate to static analysis, yet **they are not the same problem**. An architecture rule violation is not necessarily a runtime bug. A dependency edge is not necessarily a method call executed at runtime. Two textually similar functions do not necessarily share behavior; conversely, two functions doing the same job may go undetected by a clone detector.

This lesson belongs to the **Rules and Bug Patterns** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. Its goal is to establish clear boundaries among **bug-detection rules**, **architecture rules**, **dependency analysis**, and **clone detection**, and to show how to combine them to assess technical risk, verify findings, reduce false positives, and design quality gates for Java projects.

## Learning Objectives

After this lesson, you can:

1. Distinguish four questions: **what bugs can occur at runtime**, **which structural constraints code violates**, **which components depend on which**, and **which code resembles other code**.
2. Identify different graphs: **CFG**, **call graph**, **dependency graph**, and clone relationship graphs.
3. Explain mechanisms behind architectural layer rules (*layer rules*), package/module boundaries, dependency cycles, and dependencies pointing inward toward domain.
4. Distinguish **declared dependencies** in the build from **actually referenced dependencies** in source/bytecode; understand limits of reflection, classpaths, and generated code.
5. Distinguish clone types **Type-1, Type-2, Type-3**, and **Type-4**, along with differing confidence levels in their results.
6. Classify findings, investigate false positives/false negatives, and configure distinct **bug gates**, **architecture gates**, **dependency gates**, and **duplication gates** in the IDE, build, and CI.

## 1. Four Questions, Four Different Goals

Imagine a Java order-processing application with packages `web`, `application`, `domain`, and `infrastructure`.

- A controller calls `request.getCustomerId().length()` when `getCustomerId()` may return `null`: this is a question about **runtime bugs**.
- A class in `domain` directly imports a repository class in `infrastructure`: this may be an **architecture rule violation**.
- Module `checkout` depends on `orders`, and `orders` depends on `checkout`: this is a **cyclic dependency graph** issue.
- Two services contain 30 lines of similar logic differing only in variable names: this is a **code duplication** candidate.

An aggregated report may group all four under a "Code Quality" table, yet deciding severity and remediation requires understanding **the underlying detection mechanism**.

| Category | Core question | Typical data used | Typical outputs |
|---|---|---|---|
| **Bug-pattern / semantic SAST rule** | Is there an execution path violating a safety property? | AST, CFG, data flow, abstract interpretation, call graph, API contracts | Possible NPE, resource leak, taint to sink |
| **Architecture conformance** | Does code structure obey declared design rules? | Packages, classes, annotations, modules, bytecode dependencies, reference architecture | Domain depends on infrastructure; reversed layer direction |
| **Dependency analysis** | Which components reference, require, or pull in one another? | Build manifests, classpaths, symbols, bytecode, module graphs | Cycles, unused dependencies, module/library coupling |
| **Clone / duplication detection** | Which code blocks resemble each other under the chosen metric? | Text, tokens, AST, structure, or semantic representations | Clone groups, duplicate blocks, duplication ratio |

All four can use static analysis techniques because they **do not require executing the program with concrete inputs** to yield results. Yet "static" only describes **when/how code is observed**; it does not turn every output into proof of a runtime bug.

### 1.1. Distinguishing "Non-Conformant" from "Has a Faulty Execution Path"

An architecture rule might state:

> "Classes in `domain` must not depend directly on classes in `infrastructure`."

If `domain.OrderService` imports `infrastructure.JpaOrderRepository`, the tool can prove a **rule-violating reference exists** under the chosen dependency model. It does not necessarily prove the program will throw an exception or be exploited.

Conversely, a method that violates zero package rules can still dereference `null`. Design quality and execution safety support each other, yet **neither implies the other**.

## 2. The Exact Definition of a "Rule" Depends on the Inspection Category

A rule requires at minimum:

1. **Inspection unit:** statement, expression, method, class, package, module, dependency, or code block.
2. **Violation criterion:** nullness, dependency relation, cycle, similarity level, or a specific contract.
3. **Scope:** source sets, modules, classpath, rule set, version, generated code, test vs. production.
4. **Evidence:** data-flow path, graph edge, pair of snippets, or contract explanation.
5. **Handling policy:** real bug to fix, structural violation to refactor, advisory warning to triage, or metric to monitor.

For example, the same statement:

```java
auditRepository.save(event);
```

can be interpreted along multiple dimensions:

- **Bug pattern:** can `auditRepository` be `null`?
- **Architecture:** is the enclosing class allowed to reference `AuditRepository`?
- **Dependency:** which classes/methods does this statement statically reference? Which module provides `AuditRepository`?
- **Duplication:** do this statement and its neighbors resemble another block?

Different tools may supply parts of these findings. Do not automatically attach the same severity, evidence standard, or soundness assumptions across all categories.

## 3. Distinguishing CFG, Call Graph, and Dependency Graph

These graphs are related, yet **nodes and edges carry different meanings**.

| Graph | Nodes | An edge means | What cannot be inferred directly |
|---|---|---|---|
| **Control-flow graph (CFG)** | Basic blocks or instructions inside a method | Control can pass from one point to another | How many times an external method will be called |
| **Call graph** | Methods or method–context pairs | A call site may invoke a callee | That the callee definitely runs in every execution |
| **Class/package dependency graph** | Classes, packages, or modules | One component has a defined reference/dependency relation to another | That an execution path traverses that edge |
| **Build dependency graph** | Artifacts, build modules, and configurations | An artifact/module requires another to build or run | That application code directly calls APIs in that component |
| **Clone graph** | Code fragments or clone groups | Two fragments are sufficiently similar under a metric/algorithm | That they are semantically equivalent or share the same bug |

Examples:

```text
A.java imports B           => class dependency A ---> B
B.java calls C.run()        => call edge B.run ---> C.run (if dispatch matches)
if (flag) C.run()           => CFG keeps true/false edges to the call site
Snippet S1 ~ Snippet S2     => clone/similarity relationship S1 --- S2
```

The arrow `A → B` has meaning only once you know the **graph kind**. In dependency graphs, the convention is typically **consumer → provider**; in some reporting tools, direction may be inverted. Verify the convention before reading cycles or assessing coupling.

### 3.1. Dependency Does Not Mean Runtime Reachability

```java
import com.example.payments.PaymentClient;

final class Checkout {
    PaymentClient client;

    void optionalPayment(boolean usePayment) {
        if (usePayment) {
            client.charge(100);
        }
    }
}
```

Class `Checkout` has a **type dependency** on `PaymentClient` through the field declaration and call. Yet if `usePayment == false`, this call to `optionalPayment` never executes `charge`.

Even an unused declared field can create a class-dependency edge depending on tool criteria, while the call graph contains no invocation edge to that method. That is why "an import/dependency exists" must not be read as "this execution path definitely runs."

## 4. Architecture Rules: Turning Design Decisions into Checkable Constraints

Software architecture often establishes structural invariants:

- **Presentation layer** may call application layer, yet must not access persistence directly.
- **Domain** must not depend on HTTP, ORM, logging, or external framework details per agreed policy.
- Classes in a package may be accessed only from an allowlisted set of modules.
- No **dependency cycles** across modules at architectural boundaries.
- A group of services interacts only through public APIs, without importing internal classes.
- Adapters depend on inner-layer ports/interfaces, rather than inner layers depending directly on concrete adapters.

These are **team-chosen rules**, not universal Java laws. A small project may accept a simpler structure; a hexagonal architecture enforces stricter policies.

### 4.1. Example of Dependency-Direction Violation

Suppose the desired structure is:

```text
com.example.shop
  web
  application
  domain
  infrastructure
```

A design rule:

```text
web ----------> application ----------> domain
                       ^                  ^
                       |                  |
               infrastructure ------------+
           (infrastructure may depend on domain/ports)

Forbidden: domain --------------------> infrastructure
```

Violating example (each declaration placed in its corresponding file/package):

```java
// In com.example.shop.domain.OrderService.java
package com.example.shop.domain;

import com.example.shop.infrastructure.JpaOrderRepository;

public final class OrderService {
    private final JpaOrderRepository repository;

    public OrderService(JpaOrderRepository repository) {
        this.repository = repository;
    }
}
```

If policy says domain must stay unaware of infrastructure, the field and constructor here pull a **concrete adapter type** into domain. The program may work normally, yet coupling makes domain harder to test in isolation, harder to swap persistence, and erodes intended boundaries.

Another design lets domain or application define a **port**:

```java
// In com.example.shop.domain.OrderRepository.java
package com.example.shop.domain;

public interface OrderRepository {
    void save(String orderId);
}
```

```java
// In com.example.shop.domain.OrderService.java
package com.example.shop.domain;

public final class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public void place(String id) {
        repository.save(id);
    }
}
```

```java
// In com.example.shop.infrastructure.JpaOrderRepository.java
package com.example.shop.infrastructure;

import com.example.shop.domain.OrderRepository;

public final class JpaOrderRepository implements OrderRepository {
    @Override
    public void save(String orderId) {
        // Data-access implementation, omitted for illustration.
    }
}
```

After the change:

```text
OrderService (domain) ------> OrderRepository (domain port)
JpaOrderRepository (infra) -> OrderRepository (domain port)
```

**This is a structural dependency fix**; it does not automatically fix input validation, unclosed resources, or inconsistent transactions inside the implementation. Bug-pattern analysis and behavioral testing are still required.

## 5. How Can Architecture Rules Be Checked Automatically?

In Java, a common approach is writing **architecture tests** over classpath/bytecode. An illustrative example using **ArchUnit**'s API: import the classes under check, specify a rule, and let the test runner report violations.

Example snippet for a project configured with ArchUnit and JUnit 5:

```java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.example.shop")
class LayerRules {

    @ArchTest
    static final ArchRule domain_must_not_depend_on_infrastructure =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("..infrastructure..", "..web..");
}
```

Key points to understand:

1. `@AnalyzeClasses` selects which classes are imported for architecture testing.
2. `noClasses().that()...should()...` defines a structural invariant.
3. `dependOnClassesThat()` inspects **class dependencies** as modeled by ArchUnit, not merely a single runtime call.
4. Running it requires the corresponding dependency/test engine and build configuration; **the snippet itself does not automatically scan every source set**.
5. Package patterns must match the project layout. If a package is renamed or sits outside the import scope, a test can **miss violations**.

This is an API example to illustrate the idea. Imports and syntax may vary across tool versions; verify against documentation for the version in use.

### 5.1. Dependency-Banning Rules Must Specify Depth

A rule may forbid only **direct dependencies**, or also forbid **indirect dependencies** across a longer chain. The two differ:

```text
A -> B -> C
```

- If the rule forbids only A **directly** depending on C, this graph **has no `A → C` edge**.
- If the rule forbids A **having a dependency path to** C, this graph **violates it**.

Do not assume a "depend on" API means transitive if it checks only direct class-level dependencies. For layered architectural boundaries, choosing **direct vs. transitive** determines the outcome.

### 5.2. Architecture Tests Do Not Replace Source-Level Rules

Architecture tests typically inspect compiled/imported classes. They can miss **uncompiled code**, classes in unimported dependencies, or unmodeled dynamic interactions. Meanwhile, a source-level rule can flag disallowed imports immediately as a file is edited.

The two complement each other: fast feedback from source linting and post-compile class-level checks confirming the built artifact. Both must state their **scope**.

## 6. Dependency Analysis Has Multiple Layers of Meaning

Saying "module A depends on module B" can refer to at least four distinct relationships:

| Dependency kind | Where the data comes from | Examples | Question answered |
|---|---|---|---|
| **Build-declared** | Maven POM, Gradle configuration | Module `checkout` declares `orders` | Which artifacts does the build request? |
| **Transitive dependency** | Build tool's dependency resolution graph | `checkout → framework-A → library-B` | Which artifacts get pulled onto the classpath? |
| **Static code dependency** | Imports, extends/implements, signatures, annotations, bytecode references | `OrderService` uses `OrderRepository` | Which classes/packages actually reference which types? |
| **Runtime/dynamic dependency** | Reflection, DI config, ServiceLoader, plugin loading, RPC | Configuration selects implementation at runtime | Which components may be loaded/invoked at runtime? |

A good dependency analyzer states clearly which question it answers. A **build dependency graph** is not automatically a **call graph** or proof that a library vulnerability is exploitable.

### 6.1. Declared, Resolved, Used, and Unused Are Not Synonyms

Consider an illustrative Gradle configuration:

```gradle
dependencies {
    implementation(project(":orders"))
    implementation("com.example:library-a:1.0")
    testImplementation("org.example:test-helper:2.0")
}
```

- **Declared:** configuration lists three entries.
- **Resolved:** entries may pull in transitive dependencies per metadata and resolution settings.
- **Referenced by bytecode:** only classes actively referenced in bytecode appear under standard static inspection.
- **Used at runtime:** the application may load code via reflection/ServiceLoader or other mechanisms without a visible static call site.

Therefore, if a tool marks a dependency **unused in bytecode**, check whether the library supports **runtime registration, annotation processing, plugin loading, or framework configuration** before removing it.

### 6.2. Scopes/Configurations Change the Graph

In the JVM ecosystem, dependencies can belong to compile, runtime, test, annotation-processor, or other source sets. Analyzing only `main compileClasspath` misses dependencies present only on `testRuntimeClasspath`; scanning only test sources misses production classes.

**Essential question:** "Which configuration and which artifact/source set produced this graph?" A dashboard reporting `N dependencies` without naming the scope is insufficient to assess project coupling.

## 7. Illustrating Java Dependency Analysis Tools

The following commands serve as **references for gathering data**, without assuming every project uses the same build tool or has every plugin installed.

### 7.1. Maven: Dependency Tree

In a Maven project with the required configuration/plugin, inspect the resolved dependency graph:

```bash
mvn dependency:tree
```

The report identifies direct and transitive artifacts under active Maven resolution rules. It **does not prove** application code invokes any particular class in those dependencies.

### 7.2. Gradle: Dependency Configuration

In a Gradle project:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

This graph answers which artifacts resolve onto `runtimeClasspath` for the given project/task. In multi-project builds, target the appropriate subproject; different source sets have different configurations.

**Note:** outputs can vary across platforms, Gradle versions, dependency locking, and build settings. Do not use a stale log as evidence for a newer commit.

### 7.3. JDK `jdeps`: Class/Module Dependencies

For code compiled into a JAR, the JDK provides `jdeps` to inspect static bytecode dependencies. Example:

```bash
jdeps --summary --recursive build/libs/application.jar
```

The artifact name is illustrative. `jdeps` can report dependencies at package, module, or class granularity depending on flags, yet:

- Requires supplying an appropriate module path or classpath to resolve external dependencies.
- **Does not** infer all classes loaded via reflection, JNI, or runtime configuration.
- Does not replace Maven/Gradle graphs for **artifact resolution**.
- Bytecode reports reflect the **actual built artifact**, which may not match uncompiled edits in the editor.

If the tool reports missing classes, mark the result as **missing dependencies** rather than treating those reference paths as absent.

## 8. How Do Dependency Cycles and Coupling Differ from Bugs?

Suppose:

```text
checkout ------> orders
    ^               |
    |               v
    +------------- shared
```

This creates the cycle `checkout → orders → shared → checkout`. A dependency-cycle detector can find it using graph algorithms such as **strongly connected components (SCCs)** or DFS traversal.

### 8.1. Defining a Cycle

A cycle has the form:

\[
M_1\to M_2\to\cdots\to M_k\to M_1.
\]

where `M_i` are modules or packages within the analyzed scope. Cycles can:

- Cause edits in one module to trigger rebuilds/retests of others.
- Obscure ownership and release boundaries.
- Complicate extracting a standalone module.
- Violate directional rules in layered architectures.

Yet a cycle **does not by itself prove a deadlock** or infinite loop. A dependency cycle is a **structural** phenomenon; deadlocks and infinite recursion concern **execution paths, lock state, or call stacks**, requiring separate analysis.

### 8.2. At What Granularity Is the Cycle?

- Class cycle: `ClassA` and `ClassB` reference each other.
- Package cycle: package A references B and vice versa.
- Module/build cycle: projects/artifacts depend mutually in the build graph.
- Runtime/service cycle: services call each other over the network, with or without compile-time dependencies.

A **package cycle** is not necessarily a **build-module cycle**: multiple packages may live inside one artifact, or one module may hold many packages. Whenever reporting a "cycle," state the **node kind and edge set**.

## 9. Dependencies Pointing Toward Domain: Limits and Valid Exceptions

In domain-centric architectures, teams often keep the **business model and core rules** independent of persistence, HTTP, messaging, or frameworks. Yet that is a **design constraint**, not a nullness-detection algorithm.

Example:

```text
web controller -> application service -> domain port
database adapter ---------------------> domain port
```

If domain needs database access, it can call a **port interface** defined inside; an outer adapter implements that port. This inverts source-level dependencies.

Still:

- Not every `domain` must import zero libraries. Teams need an explicit **allowlist/denylist**.
- Numeric libraries, logging abstractions, or annotations may be accepted if policy permits.
- An adapter feeding invalid data into domain can still cause bugs even when dependency direction is right.
- A system passing every test can still violate architectural rules and impede long-term maintenance.

**Key distinction:** an architecture rule concludes "violates code-organization model"; a SAST bug rule concludes "may violate a behavioral property." Both need evidence, yet the properties proved are different.

## 10. Clone Detection: Similarity Is Not Dependency

**Clone detection** finds code fragments sufficiently similar under a criterion. Code may duplicate through copy–paste, code generation, implementing the same template, or simply performing a similar job.

Consider two methods:

```java
static int subtotalA(int unitPrice, int count) {
    int amount = unitPrice * count;
    if (amount < 0) {
        return 0;
    }
    return amount;
}

static int subtotalB(int price, int quantity) {
    int sum = price * quantity;
    if (sum < 0) {
        return 0;
    }
    return sum;
}
```

The two snippets differ in variable names yet share nearly identical structure. A token/AST detector normalizing identifiers can group them into a **clone group**.

That alone does not prove both should be merged into one helper: one must inspect **business semantics**, data types, overflow policies, independent change requirements, and API ownership. A hasty refactor can couple two independent business flows so they are forced to change together.

### 10.1. Common Clone Types

| Type | Description | Example | Detectability by method |
|---|---|---|---|
| **Type-1** | Identical code, differing only in whitespace/comments/formatting | Two nearly verbatim blocks | Text comparison after normalization |
| **Type-2** | Identical structure, differing in variable names, literals, or type names per definition | `unitPrice * count` vs `price * quantity` | Token/AST normalization |
| **Type-3** | Similar fragments with added, deleted, or modified statements | One copy adds logging or a guard | Near-miss token/AST matching |
| **Type-4** | Functionally/semantically similar yet syntactically quite different | Summation loop vs Stream API computing an equivalent conditional sum | Semantic analysis, heuristics, tests/symbolic reasoning |

Type-1 through Type-4 is a **standard taxonomy**, though individual detectors set their own thresholds and definitions. In particular, Type-4 detection is **much harder**; a high similarity score does not prove two programs have identical semantics on all inputs.

### 10.2. "Similar Code" Can Share the Same Bug, Yet Not by Default

Two copies of a faulty condition can duplicate a bug. When fixing a defect in copy A, searching for similar fragments in copy B to inspect is a practical benefit of clone detection.

However, a duplication warning **is not equivalent to a bug finding**: concluding there is a bug requires checking the behavior or violated rule in each fragment.

## 11. Clone-Detection Algorithms and Trade-Offs

Clone detection operates at several representation levels.

### 11.1. Text or Line Comparison

- Split source into lines/blocks and normalize whitespace and comments.
- Compare contiguous segments or hash chunks.

**Strengths:** simple, fast, easy to explain. **Limits:** renaming a variable or inserting one statement can cause clones to be missed.

### 11.2. Token Comparison

- Use a lexer to convert code into a token stream.
- Optionally normalize identifiers/literals to detect Type-2 clones.
- Use hashing, suffix structures, or similar-subsequence search.

**Strengths:** resilient to formatting changes and partial renaming. **Limits:** overly aggressive normalization makes semantically distinct fragments look alike.

### 11.3. AST/Structural Comparison

- Parse code into an AST and compare subtrees or node structures.
- Can ignore minor differences in identifiers and literals.

**Strengths:** captures syntactic structure better than raw text. **Limits:** depends on parser and language version; semantically equivalent code with different syntax still fails to match.

### 11.4. PDG or Approximate Semantic Comparison

Some research techniques use **program dependence graphs (PDGs)**, embeddings, or data/control-dependence relations to detect behaviorally similar fragments.

**Strengths:** can uncover similarities hidden from token matching. **Limits:** expensive and heuristic-heavy; general semantic equivalence of programs is undecidable and cannot be fully solved for arbitrary code by a practical detector.

### 11.5. Similarity Thresholds Have No Universal Meaning

Detectors may configure minimum consecutive tokens, clone length, duplicated-line ratio, or a similarity score. Different parameters cause the same repository to yield very different finding counts.

| Lowering the threshold | Raising the threshold |
|---|---|
| Finds smaller or weaker similarities | Retains only strong or longer matches |
| Improves recall for near-clones | May miss smaller clones |
| Usually yields more candidates needing review | Easily overlooks harmful short duplications |

There is no rule "any code over 70% similar must be refactored." Decisions depend on **cost of synchronized maintenance, business independence, size, ownership, and bug-recurrence risk**.

## 12. False Positives and False Negatives in Duplication Rules

Example:

```java
// Two classes share the same validation pattern yet belong to distinct business policies.
if (amount <= 0) {
    throw new IllegalArgumentException("amount");
}
```

Multiple modules may intentionally share similar guards. The detector spots syntactic duplication, yet extracting a shared helper everywhere can increase coupling or obscure local meaning.

### 12.1. False Positives Relative to Review Goals

In clone detection, "false positive" often means **code flagged as similar that is not worth refactoring under policy**, rather than an error in similarity calculation.

Typical situations:

- Code generated from schemas/templates and regenerated automatically.
- Similar fragments required by API boilerplate.
- Two business flows needing to evolve **independently**.
- Overly short fragments or commonplace idioms like getters/null checks.
- Test code with repeated fixture/setup where abstraction harms readability.

### 12.2. False Negatives Relative to Detection Capability

- Copied blocks with extra statements, altered control flow, or reordered expressions.
- Business-equivalent logic implemented with different algorithms.
- Detector scans only `src/main/java` while the copy sits in `test` or another module.
- Parser lacks new Java syntax, or files were skipped/timed out.
- Minimum threshold set too high.

A scan reporting "0 duplicated blocks" holds meaning **only within the stated scope, algorithm, and similarity threshold**. It does not prove the repository contains no conceptually duplicated logic.

## 13. Why One Change Can Affect All Three Inspection Categories

Suppose two classes in `domain` duplicate code calling a persistence class directly. A proposed refactor creates a shared helper.

One must evaluate three dimensions:

1. **Duplication:** does the helper eliminate maintaining identical logic in multiple places?
2. **Architecture:** in which package/layer will the new helper live? If placed in `domain` while importing `JpaRepository`, it may **introduce a new architecture violation**.
3. **Bug semantics:** after refactoring, are nullness guards, resource closing order, transaction boundaries, and exception behavior preserved?

Example of a poorly considered refactor:

```text
Before:
    domain.A  -> custom order-validation logic
    domain.B  -> similar order-validation logic

After:
    domain.A  -> infrastructure.CommonJpaHelper
    domain.B  -> infrastructure.CommonJpaHelper

Duplication decreases,
yet domain directly depending on infrastructure increases.
```

An alternative keeps **pure domain rules** in a domain helper/service while leaving persistence in an appropriate adapter. **Not every duplication should be abstracted**; the goal is reducing total cost and risk rather than minimizing a single metric.

### 13.1. Duplicate Code and Duplicate Dependencies Are Different Phenomena

- **Duplicate code:** multiple similar source fragments.
- **Duplicate dependency/artifact versions:** classpath/build contains multiple dependencies or versions; a dependency-management issue.
- **Diamond dependency:** two paths transitively pull in the same library; does not imply duplicated source code.
- **Shaded/relocated classes:** a JAR repackages copies of classes; requires artifact/package inspection.

The word "duplicate" sounds alike, yet the **measured entities differ**. Never use a source-code clone detector to decide whether a system has dependency version conflicts.

## 14. Boundary with Dependency Vulnerability Checking (SCA)

**Software Composition Analysis (SCA)** primarily inspects **third-party components/dependencies**, versions, component metadata, licenses, or known vulnerabilities, rather than analyzing data paths inside application code alone.

Example:

```text
app -> library-A:1.x -> library-B:2.y
```

If `library-B` has a security advisory matching its version, SCA can warn about a **vulnerable component**. That does not by itself prove the application invokes the vulnerable API, nor prove an attack path exists from user input.

Conversely, a taint/SAST rule can prove a **path from external input to a dangerous sink** inside application code without any dependency having a CVE.

| Question | Primary approach |
|---|---|
| Which third-party libraries are present in the artifact? | Dependency resolution, SBOM, SCA |
| Which version matches a known advisory? | SCA + updated advisory feeds |
| Does an execution path actually invoke the affected code? | Reachability, call graph, supplementary SAST/triage |
| Can external data reach a dangerous sink in internal code? | Data-flow/taint SAST |
| Is a policy banning direct dependency on a library violated? | Architecture/dependency policy |

**Note:** a component with an advisory is not always exploitable in the application; yet do not dismiss warnings merely because no static call site is visible. Reflection, plugins, native code, or dynamic loading can complicate reachability.

## 15. Soundness and Precision Criteria Differ by Tool Category

One cannot judge all four categories using the exact same notion of "soundness."

### 15.1. Data-Flow Bug Rules

Aiming to find every path that can cause an NPE, an over-approximating analysis tries to preserve enough runtime behavior so it **does not miss cases** within its model. It may emit false positives when abstract state spans infeasible paths.

### 15.2. Architecture Rules

If a rule says "no class in `domain` directly references `infrastructure`," analyzing **all class dependencies under the chosen definition** accurately identifies clear structural violations.

Yet if the tool fails to import a module, skips generated bytecode, or does not model reflection, "zero violations" **holds only for the observed portion**.

### 15.3. Dependency Analysis

A resolved dependency graph can be accurate for **build metadata under one configuration**, yet fail to capture all runtime class loading. A bytecode graph accurately records static references in scanned classes yet omits dynamically loaded dependencies.

### 15.4. Clone Detection

Clone detectors are typically evaluated by **precision and recall over a chosen clone definition/ground truth**, not by soundness proofs over all execution paths. For Type-4, general semantic equivalence is not guaranteed by a similarity score alone.

| Category | Where is positive evidence strongest? | When is "no findings" easily misleading? |
|---|---|---|
| Bug rule | Data-flow trace from source to sink with conditions | Timeouts, missing summaries, rule disabled |
| Architecture rule | Specific reference edge violating policy | Missing classes/packages, package rules not covering scope |
| Dependency analysis | Build/class reference edge with clear origin | Wrong scope, missing classpath, dynamic loading |
| Clone detection | Two code regions meeting similarity metric | High threshold, syntactic differences, generated/excluded scope |

**A tool can succeed while failing to inspect the whole system.** Distinguish "0 findings in the analyzed slice" from "every boundary verified."

## 16. Composite Example in a Multi-Module Java Project

Suppose system `shop` is structured into:

```text
shop/
  domain/
  checkout/
  persistence/
  web/
```

Team policy specifies:

- `domain` must not depend on `persistence` or `web`.
- `checkout` uses `domain` only via permitted APIs.
- No dependency cycles among production modules.
- Nullness, resource-leak, and SQL-injection warnings must be resolved.
- Duplicated code above threshold is reviewed, not automatically deemed a bug.

In one analysis run, four reports appear:

| Finding | Tool/meaning | First action |
|---|---|---|
| `checkout.Payments.process` may dereference `null` | Bug-pattern/data-flow | Check trace, guards, inputs, path feasibility |
| `domain.OrderService → persistence.JpaOrderRepository` | Architecture rule violation | Check policy and fix dependency direction/port |
| `checkout → persistence → checkout` | Dependency cycle | Verify nodes/edges and find how to split boundaries |
| Two `calculateDiscount` blocks ~85% similar per detector | Clone candidate | Compare business logic, decide whether to refactor |

Suppose the team fixes only the NPE. The pipeline may clear bug findings yet still fail the **architecture gate**. Suppose the team eliminates duplication by placing a helper in `persistence`; duplication drops yet architecture may worsen.

Therefore **each finding needs its own disposition and appropriate owner**, rather than a single "Fix All" button.

### 16.1. When Classifying Warnings, Ask

- **Is there evidence of an execution path causing a failure?** If yes, prioritize behavioral analysis.
- **Is a formal design rule violated?** If yes, evaluate architecture.
- **Does a graph edge increase coupling or create a cycle?** If yes, inspect dependency level.
- **Is there merely high code similarity?** If yes, this is a similarity/maintainability issue to review.
- **Do multiple categories fire together?** One change might fix several issues, yet **cross-cutting side effects** must be checked.

## 17. Designing Quality Gates for Each Result Type

A CI pipeline should separate **execution status** from **pass/fail policy**. Gates can differ:

| Gate | Illustrative PASS condition | What to avoid |
|---|---|---|
| **Bug gate** | Analyzer completed; no findings exceeding severity/policy | Treating 0 findings after a rule timeout as clean |
| **Architecture gate** | Required rules checked across full class/module scope; no unapproved violations | Importing the wrong package and reporting "compliant" |
| **Dependency gate** | No cycles or banned dependencies per approved graph and scope | Reading build graph as runtime call graph |
| **Duplication gate** | No clones above review threshold, or approved exceptions exist | Treating every clone as a bug and refactoring mechanically |

A practical policy may **block CI** on mandatory architecture violations, **warn for review** on new clones, and **block release** on critical security findings. These are project-governance choices, not universal laws of tools.

### 17.1. Never Let "Skipped" Turn Into "Green"

An empty scan can result from:

- Task never invoked.
- Architecture test failed to import the required packages.
- New project/module never added to scan scope.
- Dependency resolver failed.
- Clone detector skipped generated or test files when team policy required checking them.
- Parser did not support newer Java syntax.
- Analyzer timed out, missed reports, or failed upload.

Keep three distinct statuses:

```text
PASS       = scope/rule completed, satisfies policy
FAIL       = findings violate policy
INCOMPLETE = cannot prove scope/rule ran sufficiently
```

If both findings and incompleteness occur, **keep both**. A rule reporting genuine violations across 80 classes does not compensate for 20 uninspected classes.

### 17.2. Manifests and Provenance

Before trusting an aggregated report, verify:

- Commit, JDK, compiler, plugin, and tool versions.
- Actual modules, source sets, and classpaths.
- Includes/excludes and generated-code policy.
- Rule sets, clone thresholds, architecture baselines, and suppressions.
- Expected unit count vs. successfully analyzed unit count.
- Parse errors, timeouts, skipped items, unresolved dependencies.
- Whether the report actually belongs to the current commit and configuration.

A dashboard showing `bugs=0, cycles=0, duplicates=0` without **completion status** is insufficient grounds to conclude all three properties passed.

## 18. False-Positive Analysis and Category-Specific Handling

### 18.1. Architecture Violations Triggered by Overly Broad Policy

Suppose a rule bans `..infra..` and a package holding **pure DTOs** happens to match the substring. The tool may flag an unrelated class. Check:

1. Exact package definitions and paths.
2. Does the rule apply to **all classes** or only production classes?
3. Does the reference genuinely violate policy?
4. Should code boundaries change or should the rule pattern be refined?

If the policy is right and code violates it, do not suppress merely because the program currently runs.

### 18.2. "Unused" Dependencies May Be Loaded Dynamically

If a resolver/bytecode tool sees no imports for a dependency, that library may still be invoked via reflection, SPI, plugin frameworks, or runtime configuration. Check **runtime registration and integration tests** before removing the artifact.

Stronger evidence maps all object creation paths, configs, and loading mechanisms in production scope. Even then, standard static scans cannot guarantee covering all dynamic code.

### 18.3. Duplicated Code May Be Better Left Alone

Two similar handlers belonging to two independently changing business areas may **not belong** in a shared helper. When receiving a clone warning, answer:

- Do they represent the same **business concept** or merely syntactic similarity?
- When requirements change, must they always change **together**?
- Does refactoring increase coupling, reduce readability, or cross module boundaries?
- Is there a concrete bug being duplicated?
- Is this generated/test fixture code or directly owned source?

A documented decision to "accept duplication" is a valid review outcome even when the metric does not hit 0.

### 18.4. Bug Findings Still Need Traces

A bug rule may report NPE along an infeasible path due to lack of path sensitivity. To confirm, inspect **null sources, assignments, guards, aliases, callees, exceptions, and sinks**.

Never use "the module passes architecture rules" or "duplicates were removed" to dismiss an NPE; the two conclusions are not directly related.

## 19. Cost-Aware Tool Combination Strategy

Do not force one analyzer to do everything. Specialized tools can consume **shared data sources** such as source ASTs, classfiles, and dependency metadata while checking distinct properties.

A tiered strategy:

1. **IDE:** syntax rules, fast bug patterns, basic lint/import restrictions; feedback right at the edit site.
2. **Local build:** compilation, architecture tests, dependency insights, SAST/bytecode checks within acceptable time.
3. **Pull request CI:** run critical rules on changed scope and full mandatory policy scope; flag new clones and new module cycles.
4. **Release CI:** inspect full production scope, dependency graph, security scanning, architecture, and formal reporting.
5. **Periodic review:** audit baselines, exceptions, and technical debt such as duplicated logic, cycles, and dependency risks.

Keep **versions and scope** consistent between where findings appear and where merges/releases are blocked. If the IDE scans only open files, do not cite IDE results as proof that the entire repository obeys architecture rules.

### 19.1. Routing Each Warning to the Right Owner

| Finding | Who typically holds enough context? | Typical remediation target |
|---|---|---|
| NPE or resource leak | Method/module owner | Guards, ownership, exception flow, API contract |
| Dependency-direction violation | Architecture and module owners | Ports/interfaces, moving classes, boundary enforcement |
| Cycle or unnecessary dependency | Build/module maintainers | Build configuration, extracting APIs, module split |
| Code clone | Owners of all duplicated fragments + architecture review | Purposeful abstraction or documented acceptance |
| Dependency vulnerability | Security + dependency owner | Impact reachability assessment, version upgrade / surface reduction |

A single change may need review from multiple owners. Proper classification avoids fixing one metric quickly only to cause architectural or behavioral regressions.

## 20. Practice Exercises

### Exercise 1 — Classifying Findings

Classify each notice as **bug pattern**, **architecture rule**, **dependency analysis**, or **clone detection** (more than one may apply):

1. `service.process()` may be called on a `null` receiver.
2. `domain.CustomerService` imports `web.HttpRequest`.
3. Modules `payment` and `billing` depend on each other.
4. Two services share 45 lines differing only in variable names.
5. Library A is declared in the build yet has no static references in scanned bytecode.
6. Untrusted input reaches `Statement.executeQuery` after string concatenation.

### Exercise 2 — Direct vs. Indirect

Given `A → B` and `B → C` with no `A → C`. Is a rule banning **direct dependency** from A to C violated? What about a rule banning **transitive reachability** from A to C?

### Exercise 3 — Architectural Boundaries

In a ports-and-adapters architecture, `domain.OrderService` holds a field of type `infrastructure.JpaOrderRepository`. Propose how to invert the dependency so orders can still be saved without domain knowing the concrete adapter.

### Exercise 4 — Dependency Graph and Call Graph

A Java class has a field `PaymentService paymentService` yet no method uses it. Can a class dependency exist? Can one infer a runtime call to `PaymentService`? Why?

### Exercise 5 — Missing Classpath

A classfile-reading tool cannot locate the dependency providing `ExternalRepository`. It reports "0 architecture violations." Can one conclude all classes obey policy? Identify what data must be checked.

### Exercise 6 — Clone Types

Provide the approximate classification:

1. Two identical blocks differing only in comments.
2. Two structurally identical blocks with renamed variables and literals.
3. One block copied, then logging and a guard added.
4. Two syntactically different algorithms sharing the same meaning on a specified input set.

Why does the 4th type require special caution?

### Exercise 7 — Duplication Metrics

A detector reports 25% of lines reside in clone groups, yet 70% of total lines are flagged as generated code per allowed configuration. Can one conclude 25% of handwritten logic must be refactored? Name at least two questions to check.

### Exercise 8 — Refactor Causing Regression

Two classes in `domain` duplicate price-checking logic. A PR extracts them into `infrastructure.PriceUtility`. The clone finding disappears, yet an architecture rule reports a violation. How should this be resolved?

### Exercise 9 — Security Dependencies and SAST

A library triggers an advisory. The static call graph shows no call to the affected API. Can one conclude zero risk with certainty? Why? When is SCA needed, and when is SAST/taint analysis needed?

### Exercise 10 — Completeness

A PR report says `0 bugs, 0 architecture violations, 0 clones`, yet the task for a new module was skipped. Should the quality gate be PASS, FAIL, or INCOMPLETE? What principle should guide fixing the pipeline?

### Exercise 11 — Reading Cycles

Given the graph:

```text
A -> B
B -> C
C -> A
C -> D
D -> E
```

Which modules form an SCC containing a cycle? Do `D` and `E` belong to that cycle? Is a tool reporting only cycle length without listing edges enough to fix it?

### Exercise 12 — Building a Small Policy Set

Propose four rules for a new Java service:

- One runtime bug rule.
- One architecture rule.
- One dependency rule.
- One code duplication rule.

For each rule, describe **scope, violation condition, evidence to store, and action when the tool fails to complete**.

### Suggested Answers

- **Exercise 1:** (1) bug pattern; (2) architecture; (3) dependency/architecture cycle per policy; (4) clone; (5) dependency analysis conditioned on scope; (6) taint/security bug pattern.
- **Exercise 2:** Direct rule is not violated because no direct edge `A → C` exists. Transitive rule is violated due to path `A → B → C`.
- **Exercise 3:** Define `OrderRepository` interface in domain/application per chosen architecture, have `JpaOrderRepository` implement it, inject the interface into the service; verify the adapter is wired properly at the composition root.
- **Exercise 4:** A class dependency exists via the field type. One cannot infer a runtime invocation; a call site must exist/be feasible and receiver/callee resolved appropriately.
- **Exercise 5:** No. Inspect the list of successfully imported classes, classpath/module path, parser/resolver errors, executed rules, and mandatory scope.
- **Exercise 6:** Type-1, Type-2, Type-3, Type-4. Type-4 may agree on an input subset yet diverge on other inputs; similarity is not proof of equivalence across all runs.
- **Exercise 7:** No. Check how the detector computes the denominator, whether generated files were excluded, which modules hold clone groups, and whether remaining code shares business intent.
- **Exercise 8:** Do not accept a wrong-layer helper solely to drop a metric. Evaluate placing a pure abstraction in domain or keeping intentional duplication; test behavior after refactoring.
- **Exercise 9:** Not with certainty; reflection, dynamic loading, unseen paths, or configuration-dependent exploitability may exist. SCA identifies components/advisories; SAST analyzes code/data-flow paths and sinks.
- **Exercise 10:** INCOMPLETE because required scope was not scanned. Add the module to task targets, verify reports and manifests; never let skipped checks pass as PASS.
- **Exercise 11:** `A,B,C` form a cyclic SCC; `D,E` are only downstream nodes under the given edges and do not belong to that cycle. Node/edge lists are needed to pick where to break the cycle.
- **Exercise 12:** E.g., NPE rule scanning all production methods; domain must not depend on infra; acyclic module graph; clone blocks above threshold reviewed. Each rule needs manifests and reports; timeouts/skips/errors yield INCOMPLETE instead of clean.

## 21. Checklist When Reading a "Code Quality" Report

- [ ] I have identified whether the warning concerns **runtime behavior, architecture rules, dependency graphs, or clone similarity**.
- [ ] I understand the **nodes/edges/code blocks** the tool uses as analysis units.
- [ ] I know whether the result is a **definite structural rule violation** or an **approximated behavioral hazard**.
- [ ] I know which **entry points, modules, packages, source sets, classpaths, and rule sets** were examined.
- [ ] I distinguish **direct dependencies**, **transitive dependencies**, **runtime dispatch**, and **build artifact resolution**.
- [ ] For architecture, I have an **approved policy** rather than a vague convention.
- [ ] For clones, I know the **clone type, similarity threshold, and generated/test code scope**.
- [ ] For bugs, I inspect **CFG/data-flow traces, guards, aliases, callees, and exception paths**.
- [ ] For external dependencies, I do not equate **having an advisory** with **having a proven exploit path**.
- [ ] I verify **timeouts, skipped files, parser/resolution failures, and report provenance**.
- [ ] I recognize that refactoring to fix one finding can **cause regressions** in another check category.
- [ ] I base actions on **cost, risk, and architectural goals**, not raw warning counts.

## 22. Summary

**Bug-pattern analysis** asks about failure conditions along execution paths; **architecture rules** ask whether code adheres to agreed organization and dependency direction; **dependency analysis** builds and checks dependency relations at build, class, package, or runtime levels; **clone detection** locates similar code regions under a chosen metric and threshold.

They may run side by side in a **Java static analysis** workflow, sharing source/bytecode and reporting on the same files, yet **they cannot substitute for one another's conclusions**. Architecturally clean code can still suffer NPEs; duplicate-free code can still depend on the wrong layer; a build graph is not a runtime trace; clone similarity is not proof of a bug.

When evaluating system quality, clarify **rule goal, model, scope, certainty level, and completion status**. Then organize separate gates for bugs, architecture, dependencies, and duplication, combined with code reviews and testing. This approach uses static analysis to genuinely improve **safety, maintainability, and architectural consistency**, rather than optimizing numbers stripped of context.
