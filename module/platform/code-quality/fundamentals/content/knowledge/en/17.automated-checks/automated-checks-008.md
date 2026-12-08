# Scope of Source, Bytecode, and Configuration Analysis

When a pipeline reports **"static analysis passed,"** that message alone is insufficient to conclude the application is safe or behaves correctly. A tool might only inspect naming conventions in Java files, analyze compiled **.class** files, or scan configurations for risky settings. Each view sees **a different slice of the system** and misses things outside it.

In the **Automated Checks** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, the goal is to understand how source-code properties affect reliability, readability, and modifiability. Therefore, when using automated tools, know **what artifact is inspected**, **which flaw classes can be found**, **what stays unchecked**, and **how to interpret evidence**. This lesson focuses on three core scopes: **source code**, **bytecode**, and **configuration**.

> A check result only has meaning alongside its scope: what did the tool read, which rules did it apply, at which version, and what did it exclude?

## 1. Three input forms, three perspectives

In a typical Java project, tools can sit at different points:

~~~text
                  Repository
                      |
          +-----------+-----------+
          |                       |
          v                       v
    Java source files      Config / build files
   (.java, source AST)    (.yml, .properties,
          |               build.gradle, pom.xml,
          v               Dockerfile, IaC, ...)
   Compile + annotation           |
   processing/generation          v
          |                Config, dependency,
          v                and policy scanning
     JVM bytecode
    (.class, .jar)
          |
          v
    Run with JVM,
    libraries, data,
    live infrastructure
~~~

Checking layers need not run strictly in the order above; some source tools run during compilation, while configuration scans may run before or after build. The diagram shows **the forms of data observed**, not one mandatory pipeline.

| Scope | Typical inputs | Well-suited to check | Cannot directly conclude |
| --- | --- | --- | --- |
| **Source code** | **.java** files, syntax, and abstract syntax trees (**AST**) | Naming, formatting, structure, certain bug patterns and dependency rules | All final bytecode, behavior in live environments |
| **Bytecode** | **.class** files, **.jar** libraries, required classpath | Certain post-compile JVM flows and operations; bug patterns and API calls | Comments, line-wrapping style, full business semantics |
| **Configuration** | YAML, properties, build scripts, manifests, dependency declarations | Options, permissions, risky settings, dependencies, build policies | Unsupplied runtime values, real integration outcomes |

All three are **static analysis** when tools only read inputs and reason without executing business scenarios. To observe live outcomes, **dynamic testing**, integration tests, or runtime monitoring are generally required.

## 2. What can source-code analysis inspect?

**Source-code analysis** reads program text or structures extracted from that text. For Java, tools operate at various levels:

- **Text and token level:** whitespace, line length, naming conventions, imports.
- **AST level:** class structure, methods, expressions, **if**, **switch**, **try** branches.
- **Type-resolved semantic level:** looking up types, method signatures, calls, and data relations aided by the compiler or a type resolver.
- **Control-flow / data-flow level:** inferring whether a value might be null, stay unclosed, or reach sensitive operations.

Do not lump these levels into "source tools read code so they understand all behavior." Different tools differ dramatically in syntactic, type, and path depth.

### 2.1. Conventions and readability

Suppose a project adopts the following constant-naming convention:

~~~java
public final class ShippingSettings {
    private static final long standardFeeVnd = 30_000L;
}
~~~

A naming rule may require constants like this to use **UPPER_SNAKE_CASE**, for instance:

~~~java
public final class ShippingSettings {
    public static final long STANDARD_FEE_VND = 30_000L;

    private ShippingSettings() {}
}
~~~

In the second case, source text alone gives the tool enough data to detect formatting or naming violations. Yet clean naming **does not prove** 30,000 VND is the right shipping fee policy.

Source analyzers include style checkers like **Checkstyle**, or structural/bug-pattern tools like **PMD**. Exact capabilities must be verified for the tool version, rule set, and configuration in use.

### 2.2. Control branches and inferable errors

~~~java
public final class CustomerCode {
    public static int length(String code) {
        if (code == null) {
            return code.length();
        }
        return code.length();
    }
}
~~~

Inside the **code == null** branch, calling **code.length()** will inevitably throw **NullPointerException** when executed. An analyzer understanding control flow and null relations can warn about this bug without running a dedicated test.

However, not every source analyzer shares equal null reasoning. A formatting-only linter will miss it because the style is fine. A deeper analyzer catches many null patterns, yet still has limits on libraries, aliasing, reflection, and complex paths.

### 2.3. Business bugs hard to spot via syntactic rules

~~~java
public static boolean getsFreeShipping(long subtotalVnd) {
    return subtotalVnd > 500_000L;
}
~~~

If the business contract says **"from 500,000 VND and up,"** using **>** is wrong right at the threshold. The code is fully valid in syntax, naming, and types. A static tool without the business contract cannot know **>=** is needed.

To prove or catch this bug, **requirements-based tests** are required, e.g.:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;

class ShippingRuleTest {
    @Test
    void freeShippingStartsAtThreshold() {
        assertTrue(ShippingRules.getsFreeShipping(500_000L));
    }
}
~~~

**ShippingRules** in the test case is an illustrative holder for the rule under test. This case shows source analysis finds many structural mistakes, yet **never replaces a business oracle**.

## 3. What is bytecode and why check at the bytecode level?

In Java, the **javac** compiler turns source code into **.class** files holding **JVM bytecode**, metadata, and other build-dependent details. Bytecode is the format the JVM loads and executes under platform contracts.

Bytecode analysis typically inspects:

- Classes, methods, and fields actually present after compilation.
- JVM instructions, method invocations, and object/value operations.
- Control-flow paths at the bytecode level and exception-handler locations.
- Certain annotations and metadata stored inside class files.
- Library relationships when classpath resolution is sufficient to reason.

For example, for the method:

~~~java
public static long totalVnd(long unitPriceVnd, int quantity) {
    return Math.multiplyExact(unitPriceVnd, quantity);
}
~~~

Bytecode contains the corresponding representation of receiving parameters and invoking **Math.multiplyExact**. An analyzer does not depend on how the code was line-wrapped or how readable local variable names are.

A well-known tool in this category is **SpotBugs**: it analyzes compiled Java code for potential bug patterns. Other checkers run inside the compiler or on intermediate models; do not automatically label all of them "bytecode scanners."

### 3.1. What bytecode analysis can suggest

Bytecode analysis can help surface situations such as:

- Possible dereference of a potentially null value along analyzed flows.
- Confusing uses of comparison, equals, hashCode, or API calls.
- Resources created without being closed along certain paths.
- Patterns tied to concurrency or shared state.
- Inconsistent operations across types and methods.

These are **capabilities dependent on rule sets and inference conditions**; not every bytecode tool detects every flaw above, nor is every warning a guaranteed defect in a particular application.

### 3.2. Differences between source and bytecode

The Java snippet:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    return input.readAllBytes();
}
~~~

is compiled into an instruction sequence and exception-handling edges to close the stream under **try-with-resources** semantics. Bytecode analysis sees the compiled structure; source analysis sees the syntax and intent expressed by **try-with-resources**.

Two tools can examine the same behavior from different representations:

- A source tool can enforce a rule "use try-with-resources when opening resources."
- A bytecode tool can infer paths where a resource is closed or might still leak.
- Dynamic tests can confirm the stream actually closes in configured scenarios.

Do not declare bytecode "better than source" or vice versa. **Each representation carries different signals and information loss.**

### 3.3. Information no longer easily observable

Bytecode typically drops or obscures:

- Whitespace, line breaks, and most source layout.
- Comments explaining business rules.
- Certain local variable names if the build omits corresponding metadata.
- Full high-level source structure exactly as the programmer wrote it.

Source line numbers or local variable names **can be retained** if compiler flags emit that metadata; never assume they are always present or always stripped.

Thus, a bytecode analyzer can raise accurate execution-path warnings, yet cannot replace a formatter or assess Javadoc quality.

## 4. Checking compiler- or tool-generated code

In a modern Java project, executed code does not necessarily come only from handwritten **.java** files.

Examples:

- **Annotation processors** generate extra Java classes or helper code during compilation.
- Frameworks generate proxies, bridges, accessors, or auxiliary components.
- The compiler can synthesize synthetic or bridge methods to satisfy language rules.
- A module may contain libraries written in other JVM languages packaged into **.class** files.
- Build plugins can generate sources or transform bytecode in a separate step.

### 4.1. Why scopes easily drift out of alignment

~~~text
src/main/java  -----> source scanner
      |
      +--> annotation processing
                |
                v
         generated source
                |
                v
         compiled .class ------> bytecode scanner
                |
                v
         packaged application
~~~

If a source scanner only reads **src/main/java**, it can **miss generated sources**. Conversely, a bytecode analyzer running on compiled class directories may see generated classes, depending on how the build creates artifacts and which paths are scanned.

Things to check in real projects:

1. Which source files are fed into analysis tools?
2. Are generated-source directories included, and if so, who owns fixing warnings in them?
3. Which class directories are scanned: main, test, integration test, or all?
4. Are any modules or JARs omitted from building/scanning in the pipeline?
5. Do bytecode transformations happen **after** the analysis step?

A green scanner run over partial inputs **cannot prove** the remaining parts are free of issues.

## 5. Configuration analysis: looking at operational and deployment conditions

Configuration can also render a logically sound application hard to operate or insecure. Examples:

- Overly broad web exposure of administrative endpoints.
- Enabling debug mode or sensitive logging in production.
- Using timeouts or connection pool sizes mismatched to load.
- Declaring container images or dependencies with uncontrolled versions.
- Granting overly broad permissions to workloads or service accounts.
- Committing secrets directly inside configuration files.

**Configuration analysis** commonly reads **YAML, properties, JSON, XML, build scripts, Dockerfiles, manifests, or Infrastructure as Code** to check structures and values against policy.

### 5.1. Spring Boot example: meaningful configuration choices

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "*"
~~~

This illustrative configuration can place many management endpoints under web exposure, depending on framework version and app config. A static rule might flag **"*"** as overly broad.

However, **exposure config alone does not prove unauthorized users can reach those endpoints**. Authentication, authorization, networking, reverse proxies, active profiles, and framework versions also matter.

A tighter declaration when an app only needs a small endpoint set:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Even this setting requires evaluating **returned payload contents**, access control, and operational policy. Config scanners spot declared risks; **they do not replace real access testing**.

### 5.2. Dynamic configuration and profiles

One file may not reflect final runtime values:

~~~yaml
service:
  timeout-ms: 1500
~~~

The actual value may come from an environment variable like **SERVICE_TIMEOUT_MS**, command-line flags, or higher-precedence config per framework rules. If a scanner only reads this file, it sees the declared value **1500**, yet cannot be certain what production actually uses without environment context.

Configuration sources can override one another:

- Application default files.
- Environment-specific files or profiles.
- Environment variables and command-line arguments.
- Config injected by deployment orchestration.
- External secret managers or config services outside the repository.

Thus, distinguish **repository-declared configuration** from **effective runtime configuration**. Rules can use runtime data if supplied, yet never assume a static scanner automatically sees every override source.

## 6. Build and dependency configuration is its own scope

Files such as **pom.xml**, **build.gradle**, version catalogs, and lockfiles dictate how a project picks libraries, plugins, compiler flags, and artifact origins. Scanning them can reveal:

- Dependencies or plugins on versions with known vulnerabilities per the tool's advisory database.
- Unpinned versions or uncontrolled resolution mechanisms, depending on policy.
- Settings that skip tests or analysis in certain jobs.
- Differences between main dependencies and test-only dependencies.
- Unenforced rules for repository origins, checksums, or artifact verification.

### 6.1. Software Composition Analysis differs from bytecode analysis

**Software Composition Analysis (SCA)** typically relies on library inventories, versions, dependency trees, lockfiles, or **Software Bill of Materials (SBOM)**. It can report that a library version matches published vulnerability advisories.

This **does not mean** a bytecode analyzer proved the app calls the exploitable function. Conversely, a JAR with "zero bytecode warnings" can still embed a library carrying a known CVE.

| Analysis | Core question |
| --- | --- |
| **Java source** scan | Do coding style, calls, data flow, and structure reveal flaws? |
| **JVM bytecode** scan | Does compiled code contain suspicious bug patterns or execution paths? |
| **SCA/dependency scan** | Which versions are artifacts/dependencies on, and are there advisories or policy breaches? |
| **Configuration scan** | Do declared settings comply with security/operational policies? |
| **Runtime test** | Does the system in the configured environment honor its contract? |

SCA results also depend on dependency-tree completeness, advisory feeds, package/version mapping, and usage context. Findings may need impact and reachability assessment; **never dismiss an alert merely because no direct call appears in app source code**.

### 6.2. Source sets, scopes, and packaged software

A test-only library may never enter the production artifact. A declared dependency might not package the way a reader guesses. Conversely, a JAR copied into a container image outside the build may not appear in the source tree.

When evaluating SCA, clarify the target:

- Check **all development dependencies** or only runtime dependencies?
- Check **actual deployed artifacts** or only declaration files?
- Are **transitive** dependencies and build plugins covered?
- Are any JARs manually copied into images or deployment folders?

These are questions about **input scope**, not merely tool choice.

## 7. At which layers can a single flaw be caught?

Consider a database query built using an external string:

~~~java
// Anti-pattern illustration with client-supplied input:
String sql = "SELECT id FROM orders WHERE customer_id = '"
        + customerId + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
~~~

Source analyzers tracking input data to SQL execution can warn of injection risk. Bytecode or data-flow analyzers may also spot the pattern given enough context. Yet a formatting linter will miss it, and a configuration scanner cannot prove the query safe.

Separating data from query structure:

~~~java
String sql = "SELECT id FROM orders WHERE customer_id = ?";
try (PreparedStatement query =
             connection.prepareStatement(sql)) {
    query.setString(1, customerId);
    try (ResultSet rows = query.executeQuery()) {
        while (rows.next()) {
            process(rows.getLong("id"));
        }
    }
}
~~~

**process** and surrounding repository variables are illustrative; the snippet focuses on parameter binding and resource closing. PreparedStatement addresses injection for the **customerId value**, yet says nothing about whether the caller is authorized to view those orders.

| Review question | Checking layer that can help |
| --- | --- |
| Does code concatenate data into SQL? | Source/data-flow or bytecode analysis with matching rules |
| Does the query bind values? | Source review, integration tests, and targeted analyzers |
| Can JDBC resources skip closing? | Source/bytecode analysis, failure tests, pool monitoring |
| Does DB config have sensible timeouts? | Configuration scans and operational tests |
| Are drivers and libraries patched? | SCA and deployed artifact inventory |
| Is the caller allowed to read this customerId? | Authorization design, access-control tests |
| Does the query work on the real DB? | Integration tests against matching schema and data |

**Conclusion:** multiple checking scopes yield complementary evidence, yet no single scope covers full correctness and security automatically.

## 8. General limits of static analysis

Static analysis usually cannot enumerate every runtime scenario accurately, especially with:

- **Reflection:** class or method names chosen dynamically from strings.
- **Dynamic class loading / plugins:** code loaded only at runtime.
- **Dependency injection:** concrete objects determined by config or profiles.
- **Native methods or external services:** side effects occurring outside scanned code.
- **Concurrency:** vast numbers of execution schedules and interleavings.
- **Runtime data:** environment variables, database records, and live user requests are not fixed.
- **Generated code and build variants:** final artifacts may differ from what the tool scanned.

Consequences:

1. **False positives** can occur: the tool warns on a path impossible under application contracts.
2. **False negatives** can occur: real bugs go unrecognized by rules or lie outside scanned inputs.
3. Zero warnings is **not proof** the software is bug-free.

### 8.1. Example false positive worth inspecting

Suppose a scanner sees a null value possibly flowing into a non-null method, yet the caller already enforces an invariant the scanner cannot model. That **may** be a false positive.

Do not immediately silence the warning. Better steps:

- Verify the invariant truly holds on every path.
- Express the contract more clearly in code if practical, via validation or tighter types.
- Add appropriate tests if the risk matters.
- Only apply justified, narrowly scoped suppression if the tool still cannot understand it.

### 8.2. Example false negative from missing scope

If a secrets rule scans only **src/main/resources**, a sensitive credential placed in a deployment config file elsewhere may go unexamined. The scanner reports 0 findings simply because **it never read that file**, not because the value is safe.

That is why include/exclude lists, source sets, modules, and artifact-generation steps must be controlled.

## 9. CI checking chain: each layer owns a responsibility

A pipeline can combine multiple check types:

~~~text
Checkout source + build/config
             |
             v
       Source checks
   (style, AST, data-flow)
             |
             v
          Compile
    (javac, processors)
             |
             v
      Bytecode checks
   (.class and classpath)
             |
             v
    Unit/component tests
             |
             v
  Package / inspect artifacts
             |
             v
     Integration tests
             |
             v
   Deploy per policy

  Configuration/SCA scans can run in parallel
  wherever corresponding inputs are ready.
~~~

Some source checks require compilation or type resolution and thus run alongside compile. SCA on packaged artifacts may wait for packaging, while declaration-file scans run earlier. Never treat this diagram as one rigid mandatory sequence.

### 9.1. Example scope table in a multi-module project

| Step | Selected inputs | Evidence produced | Misconceptions to avoid |
| --- | --- | --- | --- |
| Style/AST | All main Java files in target modules | Convention and source rule violations | Does not prove test or generated sources were scanned |
| Compile | Build source sets and dependencies | Syntax, types, and compilable class files | Does not prove runtime behavior is right |
| Bytecode | Newly built main classes | Bug patterns in analyzed bytecode | Does not cover all libraries or dynamic code |
| Configuration | Declared config files, Dockerfiles/IaC | Policy alerts on source values | Does not know all production overrides |
| SCA | Dependency tree and selected artifacts | Packages/versions, advisory warnings | Does not confirm real exploit reachability |
| Unit tests | Code + defined test data | Outcomes for specific oracles | Does not verify every combination |
| Integration tests | Test infrastructure and config | Observed integration behavior | Test environment can still differ from production |

### 9.2. Why omitting one module matters

Suppose a repository has three modules:

~~~text
checkout-api
checkout-domain
checkout-batch
~~~

If scanner configuration covers only **checkout-api** and **checkout-domain**, a bug in **checkout-batch** cannot be detected by that run. An accurate conclusion must be:

> Configured checks completed on the two selected modules; the batch module lacks equivalent evidence.

Never state "the entire system is clean of warnings" when the pipeline has not proven it scanned everything in release scope.

## 10. Reading reports by root cause, not colored badges

An automated report may state:

~~~text
RULE: POSSIBLE_NULL_DEREFERENCE
TARGET: checkout-domain / compiled classes
LOCATION: CustomerCode.length(...)
SEVERITY: warning
CONFIDENCE: medium
~~~

This is a **hypothetical description sample** illustrating what details to read, not output from an executed tool. Key items to extract:

- **Rule:** what symptom type was detected?
- **Target:** which files, modules, classes, or artifacts did the tool inspect?
- **Location:** where in source or config does it trace back?
- **Severity:** tool/policy priority rating, not absolute impact.
- **Confidence:** tool's confidence in its inference, if provided.
- **Path evidence:** does the tool show data flow or related branches?

A "high severity" config warning inapplicable to the active runtime environment still needs scope assessment. Conversely, a low-rated warning recurring on a critical path may deserve priority. **Never count raw warning totals while ignoring nature and impact.**

### 10.1. Warning triage workflow

1. **Confirm scope:** which files, classes, and config versions did the tool read?
2. **Understand the rule:** what are the detection conditions and tool assumptions?
3. **Reproduce rationale:** inspect relevant source, bytecode, or config values.
4. **Cross-check contracts:** does an actual execution path lead to failure?
5. **Decide fix or risk reduction:** prefer fixing code/contracts before suppressing.
6. **If suppression is needed:** record rationale, minimal scope, reviewer, and review conditions.
7. **Keep regression evidence:** add tests, rules, or config guards so the bug does not return.

A "handled" warning can hold distinct states: fixed, time-bound accepted risk, justified false positive, or awaiting analysis. Never lump them all into "no bugs left."

## 11. Baselines and quality gates must reflect scope

When introducing static analysis to a codebase with heavy backlog warnings, teams often use a **baseline** to block newly introduced issues first. Yet baselines easily make dashboards look clean while legacy debt remains intact.

A grounded approach to quality gates:

- **New code:** block high-confidence critical bugs per policy.
- **Legacy code:** maintain a confirmed warning inventory with a reduction plan.
- **New config:** enforce risk policies before merge.
- **Dependencies:** maintain vulnerability triage and update workflows, including transitive dependencies.
- **Waivers:** require rationale, approver, expiration date, or review condition.

Remember that **"0 new issues"** may only reflect comparison against a baseline, **not "0 issues across the software."**

### 11.1. Tool configuration and version are also inputs

Results depend on:

- Scanner version and enabled rule set.
- JDK and bytecode versions supported by the scanner.
- Include/exclude paths and module scopes.
- Classpath, dependency resolution, and config data.
- Build profiles, annotation processors, and generated sources.
- Baselines, suppressions, and quality-gate thresholds.

When upgrading a tool, warning counts may climb due to new rules rather than code suddenly worsening. When warnings drop because rules were disabled, quality did not improve. Always check **coverage and rule versions** alongside warning counts.

## 12. When to check source, bytecode, or configuration first?

Pick checking layers based on the question to answer:

| Goal | Priority check | What to add |
| --- | --- | --- |
| Unify Java naming, formatting, structure | Source/style/AST | Readability review and sensible exceptions |
| Spot null patterns or API misuse | Type-aware source and/or bytecode analyzer | Unit tests for critical paths |
| Audit generated classes and compiled code | Post-build bytecode | Inspect generated sources when needed |
| Control exposed endpoints, privileges, timeouts | Configuration scan | Verify effective runtime configuration |
| Audit vulnerable dependencies | SCA/manifest/SBOM or artifact scan | Impact assessment and update workflow |
| Enforce business thresholds, errors, states | Unit/component/integration tests with oracle | Contract reviews and edge cases |
| Prevent two concurrent requests overwriting data | Concurrency/integration tests, DB constraints | Transaction design and monitoring |
| Confirm features really run in production | Smoke tests / monitoring / runtime observability | Combine static checks with release procedures |

**You do not need to pick only one.** Source and bytecode analysis uncover different risks on the same code; configuration scans surface a risk class the other two often miss.

## 13. Common misconceptions

**"Static analysis is green so the code is definitely right."** Tools only check configured rules and inputs. Business threshold bugs or wrong side effects still need testing.

**"Source analysis sees every class after build."** Generated code, annotation processing, compiler-generated methods, and build variants can make final classes differ from scanned source.

**"Bytecode holds all source information."** Bytecode drops comments, formatting, and high-level clues needed to judge readability.

**"Bytecode scanning replaces compile-time type checking."** Compilation verifies language properties; bytecode analyzers run different rules for risk patterns. Neither replaces the other.

**"YAML scan is green so production config is safe."** Environment variables, profiles, overrides, and infrastructure can make effective config differ from the repository.

**"A CVE in a dependency means the app is definitely exploitable."** Evaluate component, usage, deployment scope, and advisory details—while never ignoring alerts merely because no direct call is obvious.

**"Fewer warnings is always better."** Counts can drop due to exclusions, disabled rules, baseline resets, or unbuilt modules. Verify scope before concluding.

**"Every warning is a guaranteed bug."** Static analysis has false positives. Investigate, document, and gather proper evidence before acting.

**"Tool reported nothing so there are no vulnerabilities."** Tools do not find what is unmodeled, unconfigured, or outside their data scope.

## 14. Practice scenario

A team builds a Java ordering service with three modules:

~~~text
orders-api
orders-domain
orders-worker
~~~

The application uses **Spring Boot**, builds via a Java build tool, ships external library JARs, and uses per-environment config files. Current pipeline:

1. Runs formatter and naming rules on **orders-api** and **orders-domain**.
2. Compiles all three modules.
3. Runs a bytecode analyzer only on **orders-api** classes.
4. Scans default **application.yml** without reading environment override files.
5. Inspects declared dependencies in the API module's build file.
6. Runs several unit tests for subtotal addition.

The CI page reports **"Quality Gate: PASS."**

### Questions

1. Which **modules** and **check types** does the PASS result actually provide evidence for?
2. Is **orders-worker** covered by bytecode analysis? Why does that matter if it runs email sending or status updates?
3. If classes are generated by annotation processors, where do current steps check them? Is it certain all generated classes reach the bytecode scanner?
4. Why is scanning default **application.yml** insufficient to conclude production configuration is valid?
5. Is a library pulled into the worker JAR via a transitive dependency guaranteed to be fully checked?
6. If the free-shipping rule fails at the **500,000 VND** threshold, which check has the best chance of catching it given an oracle?
7. Propose scan scope improvements and how to rewrite the PASS message accurately.

### Self-check hints

- Style rules cover only the two declared modules; worker has no equivalent style evidence.
- The bytecode analyzer only reads API classes, so it tells nothing about domain and worker bytecode. If API contains generated classes, confirm they actually sit inside the scanned path.
- Runtime configuration can be overridden by profiles, environment variables, or deployment manifests; check effective configuration scope when evaluating operational risk.
- SCA inspecting only declared API dependencies can miss worker dependencies and artifacts packaged in other steps.
- Threshold business bugs require unit tests with an independent oracle, e.g., verifying **500,000 VND** gets free shipping if the contract specifies "from 500,000 and up."
- Expand scans to all deliverable modules, state main/test/generated scope explicitly, scan actual packaged dependencies and deployment config, and pair with unit/integration tests. The PASS message should state **which policies ran on which selected artifacts**, never claiming certification that the system has zero bugs.

## 15. Key takeaways

- **Source analysis** observes code and syntactic/type structure; **bytecode analysis** observes compiled JVM code; **configuration scanning** observes build, operational, and deployment declarations. Each layer provides distinct evidence.
- Tools check only the **inputs, modules, rules, classpath, and versions** configured. Unscanned parts cannot be inferred safe.
- Generated sources, compiler-generated bytecode, runtime profiles, and transitive dependencies make **actual scope** trickier than a tool's name suggests.
- **False positives, false negatives, baselines, and suppressions** must be managed transparently for reports to retain meaning.
- Combining source, bytecode, configuration checks, and **oracle-backed tests** lowers risk; never turn a green CI badge into a claim that software is completely correct.
