# Bugs That Occur Only Under Specific Configurations or Environments

## Learning Objectives

A Java method can run smoothly on a developer's machine yet fail in CI, staging, or production. The cause is not necessarily a change in source code: **configuration, input data, classpath, JDK, operating system, time zone, thread scheduling, and external dependencies** can make an error path feasible in one environment and infeasible in another.

Within the **False Positives and Negatives** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, this lesson explains how static analysis of source/bytecode views those conditions, why a warning can be misjudged as a *false positive*, why a "clean" scan environment can still miss bugs in another environment, and how to verify before bringing tools into IDEs, builds, and CI.

After this lesson, you will be able to:

1. Distinguish **environment-dependent bugs** from **false positives** and **false negatives**.
2. Express error conditions as a conjunction of **source code paths, configuration, and runtime conditions**.
3. Trace conditional Java bugs: environment variables, feature flags, dynamically loaded implementations, classpath, JDK, and operating system.
4. Check whether an analyzer **covers the supported environment set** or analyzes only a single fixed configuration.
5. Build a minimal test matrix, use tests that reproduce error paths, and define the boundaries of verification.
6. Write evidenced triage reports to fix, retain warnings, improve models, or suppress within accurate scope.

## 1. "Works on My Machine" Does Not Prove Every Environment Safe

Suppose the exact same commit runs on two systems:

| Component | Local Machine | Production Environment |
| --- | --- | --- |
| Java code commit | Identical | Identical |
| `STAGE` | `local` | `prod` |
| `REGION` | Unset | Unset due to deployment error |
| Execution path | Uses local fallback value | Takes branch requiring configuration |
| Result | Runs normally | Can throw `NullPointerException` |

From local runs succeeding alone, we **cannot** conclude the production path is also safe. Likewise, a static finding concerning missing `REGION` **is not a false positive merely because a developer never saw the exception on their own machine**.

To speak accurately, define the set of environments the product commits to supporting:

```text
E_supported = {supported combinations of environment and configuration}
I(e)        = set of inputs that can appear in environment e
Error(e, i) = program exhibits defect property in environment e with input i

A bug exists within committed scope if:
    there exists e ∈ E_supported, i ∈ I(e) such that Error(e, i)
```

One error-free run gives only one observation for **one** pair `(e, i)`, proving nothing about safety across **all** remaining pairs.

### 1.1. Distinguishing Four Statements

| Statement | What Can Be Concluded |
| --- | --- |
| "No exceptions locally." | No exception observed on the local runs tried |
| "CI prints no warnings." | The viewed CI report displays no findings; scope/rules/completion unknown |
| "Warning only appears when flag X is enabled." | An environmental condition requires checking; cannot yet conclude true/false |
| "Proven no error path across all supported environments." | Requires coverage evidence, contracts, and matching models for the whole committed scope |

**A bug that can occur only in production is still a real bug** if production is a supported environment and a feasible path satisfies the triggering conditions.

## 2. A General Model for Environment-Dependent Warnings

A simplified analysis state can be written:

```text
State = (pc, store, heap, pathCondition, environmentAssumptions)

pc                     : CFG location
store / heap           : local, field, array values, and aliases
pathCondition          : guards taken along the path
environmentAssumptions : configuration, call targets, classpath, JDK, OS, input contracts ...
```

At a sink, such as `100 / divisor`, the analyzer must ask:

```text
PathCondition
  ∧ EnvironmentConstraints
  ∧ (divisor == 0)

SAT?   => Solution exists in the model; must verify actual feasibility.
UNSAT? => No solution in the model; verify whether assumptions hold.
UNKNOWN / timeout? => Insufficient basis to conclude.
```

For example, if the tool assumes `FAST_MODE=false`, a division-by-zero branch under `FAST_MODE=true` is excluded. That is **not automatically an algorithm bug** if the task checks only local configuration. Yet that result **must not be extended** to claim production with `FAST_MODE=true` is safe.

### 2.1. Often-Overlooked Sources of Variation

| Category | Examples | Why Does It Alter Execution Paths? |
| --- | --- | --- |
| **Feature flags** | `FAST_MODE`, `ENFORCE_AUTH` | Opens/closes computation or check branches |
| **Environment vars / config** | `REGION`, database URL, secrets | Present/absent values, different defaults, different parsers |
| **Build profiles** | debug/release, main/test, selected modules | Active classes and rules can differ |
| **Dependencies / plugins** | Different JARs or `ServiceLoader` implementations | Dynamic calls hit different code |
| **JDK / bytecode targets** | APIs, compiler flags, default charsets | Changes available APIs or platform semantics |
| **OS / filesystem** | Paths, case sensitivity, file permissions | Whether files exist or are readable |
| **Locale / timezone** | `tr-TR`, `UTC`, `America/Los_Angeles` | Formatting, comparisons, and calendar dates differ |
| **Concurrency** | Thread counts, scheduler order, system load | Rare interleavings can surface |
| **External services** | Database schemas, HTTP responses, network timeouts | Different exceptions, payloads, and states |

In particular, having a feature flag in a program **does not guarantee** disabled-branch code is ignored by the analyzer. The analyzer may inspect both branches, one branch, or assume the flag is constant, depending on mode and settings.

## 3. Core Example: Configuration Makes the Same Method NPE or Succeed

Consider an application reading a deployment region name. Developers allow the `local` environment to fall back to `vn`, while other environments must configure `REGION`.

### 3.1. Buggy Version

```java
import java.util.Map;

public final class RegionConfiguration {
    private RegionConfiguration() {}

    public static int unsafeRegionLength(Map<String, String> settings) {
        String stage = settings.getOrDefault("STAGE", "prod");
        String region = settings.get("REGION");

        if ("local".equals(stage) && region == null) {
            region = "vn";
        }

        return region.length();
    }
}
```

This example assumes `settings` is non-null. Passing `null` fails earlier at `settings.getOrDefault`; do not confuse that condition with the bug being studied.

Outcomes with concrete maps:

| `settings` | Actual `stage` | `region` after guard | Outcome |
| --- | --- | --- | --- |
| `Map.of("STAGE","local")` | local | `"vn"` | Returns 2 |
| `Map.of("STAGE","prod","REGION","us")` | prod | `"us"` | Returns 2 |
| `Map.of("STAGE","prod")` | prod | `null` | **NPE** at `region.length()` |
| `Map.of()` | prod (default) | `null` | **NPE** |
| `Map.of("STAGE","staging","REGION","eu")` | staging | `"eu"` | Returns 2 |

`Map.of` is a Java 9+ API forbidding null values; **missing keys** produce `settings.get("REGION")==null` above. Other `Map` implementations can map keys to `null`; the method makes no distinction.

### 3.2. Tracing the CFG and NPE Condition

```mermaid
flowchart TD
    E(["Entry: settings non-null"]) --> S["stage = settings.getOrDefault(STAGE, prod)"]
    S --> R["region = settings.get(REGION)"]
    R --> C{"stage == local && region == null?"}
    C -- "true" --> F["region = vn"]
    C -- "false" --> K["Keep initial region"]
    F --> D["region.length()"]
    K --> D
    D --> X{"region == null?"}
    X -- "yes" --> N["NullPointerException"]
    X -- "no" --> O["Return region length"]
```

The final `region == null?` node is an **analysis query**, not an `if` statement in the code. The NPE path requires `region` to remain null after the guard. Starting with null `region`:

```text
Guard = (stage == "local") ∧ (region == null)

If stage == "local":
    initial region null  -> guard true -> region := "vn" -> NON_NULL

If stage != "local":
    initial region null  -> guard false -> stays NULL
    sink region.length() -> NPE
```

The error condition on the normal path from a non-null map can be written:

```text
PC_error =
    (settings != null)
    ∧ (stage != "local")
    ∧ (settings.get("REGION") == null)
```

There is a clear witness:

```java
RegionConfiguration.unsafeRegionLength(Map.of("STAGE", "prod"));
// Throws NullPointerException.
```

**This is a real configuration-dependent bug, not a false positive**, in any deployment set permitting `STAGE=prod` with missing `REGION`.

### 3.3. Why Might Local Runs Miss the Bug?

If local always sets `STAGE=local`, the fallback path runs whenever `REGION` is missing. Tests running **only under local configuration** never exercise the other branch.

On the other hand, if production startup **guarantees `REGION` is non-null and non-blank** before calling this method, a tool scanning `unsafeRegionLength` **in isolation from callers** may warn of possible NPE even though production calls obey the precondition. It may be judged a false positive within proven scope only when:

1. Every production path passes through that validation step.
2. The configuration value used is the exact validated copy, unchanged between check and use.
3. No other entry point, test harness, callback, or thread bypasses the contract.
4. The analyzer specifically warns on the missing-`REGION` path eliminated by the product contract.

Never rely on "our CI always sets that variable" without inspecting deployment configurations and remaining supported environment variants.

## 4. Fixing with Explicit Contracts and Validation

Business requirements for this example:

- `local` is allowed to omit `REGION` and default to `vn`.
- Other environments **require** a non-null, non-blank `REGION`.
- Invalid configuration must fail **in a controlled way with a clear message**, not a random NPE at a sink.

```java
import java.util.Map;
import java.util.Objects;

public final class SafeRegionConfiguration {
    private SafeRegionConfiguration() {}

    public static int regionLength(Map<String, String> settings) {
        Objects.requireNonNull(settings, "settings");

        String stage = settings.getOrDefault("STAGE", "prod");
        String region = settings.get("REGION");

        if ("local".equals(stage)
                && (region == null || region.isBlank())) {
            region = "vn";
        }
        if (region == null || region.isBlank()) {
            throw new IllegalStateException(
                    "REGION is required for stage " + stage);
        }
        return region.length();
    }
}
```

`String.isBlank()` requires Java 11+. This version does not **invent** a default production region: it rejects missing configuration per policy.

Important trade-offs between two approaches:

| Approach | Advantage | Risk If Misused |
| --- | --- | --- |
| Default to `"vn"` in all environments | Avoids NPE and reduces config | Can silently misroute customers/data |
| Reject invalid config outside local | Catches misconfiguration early | Deployment fails if config is unprepared |
| Trust `REGION != null` precondition from callers | Keeps method small | Must enforce and verify all callers/entry points |

**Fixing a warning does not mean merely making exceptions vanish.** For business configuration, a wrong default can be far more dangerous than an explicit startup failure.

## 5. A Feature Flag Opens a Division-by-Zero Path Only Under Certain Configs

Consider a function taking a fast computation path when `FAST_MODE` is enabled:

```java
import java.util.Map;

public final class FastModeCalculator {
    private FastModeCalculator() {}

    public static int compute(Map<String, String> settings, int input) {
        boolean fast = Boolean.parseBoolean(
                settings.getOrDefault("FAST_MODE", "false"));
        int divisor = fast ? input : 1;
        return 100 / divisor;
    }
}
```

Outcomes:

| `FAST_MODE` | `input` | `divisor` | Result |
| --- | ---: | ---: | --- |
| Key absent (defaults false) | 0 | 1 | 100 |
| `"false"` | 0 | 1 | 100 |
| `"true"` | 2 | 2 | 50 |
| `"true"` | 0 | 0 | **ArithmeticException** |
| `"TRUE"` | 0 | 0 | **ArithmeticException** |
| `"not-a-boolean"` | 0 | 1 | 100 because parseBoolean returns false |

`Boolean.parseBoolean` returns true only for `"true"` ignoring case; all other values, including `null`, parse as false. That is Java library behavior you must understand when analyzing config.

### 5.1. Error Path Constraints

Let `F` be the parsed config result and `I` be `input`:

```text
divisor = (F ? I : 1)

PC_error = F ∧ (I == 0)

Witness:
    FAST_MODE = "true"
    input = 0
```

When the analyzer assumes `FAST_MODE=false`, `PC_error` becomes infeasible **under that config**. Yet if releases allow `FAST_MODE=true`, the target environment set is broader. Dropping the true branch due to local-only config creates a **coverage gap**, not proof of bug absence.

### 5.2. A Fix Respecting Both Modes

If the contract permits 0 and wants an absent result instead of dividing by 0:

```java
import java.util.Map;
import java.util.OptionalInt;

public final class SafeFastModeCalculator {
    private SafeFastModeCalculator() {}

    public static OptionalInt compute(
            Map<String, String> settings, int input) {
        boolean fast = Boolean.parseBoolean(
                settings.getOrDefault("FAST_MODE", "false"));
        int divisor = fast ? input : 1;

        if (divisor == 0) {
            return OptionalInt.empty();
        }
        return OptionalInt.of(100 / divisor);
    }
}
```

Changing the return type from `int` to `OptionalInt` is a **caller-impacting API decision**, not an automatic patch suitable for every project. If the contract requires positive input, throw `IllegalArgumentException` early and keep `int`; if 0 carries distinct business meaning, handle it explicitly.

### 5.3. Security Feature Flags Are Even Riskier

Consider a flag enabling authorization checks:

```java
import java.util.Map;

static boolean authorize(Map<String, String> settings, boolean hasToken) {
    boolean enforce = Boolean.parseBoolean(
            settings.getOrDefault("ENFORCE_AUTH", "false"));
    return !enforce || hasToken;
}
```

If `ENFORCE_AUTH` is **missing or misspelled**, `enforce` becomes false, and unauthenticated requests are accepted. That is a **fail-open** configuration pattern. If production is expected to always verify tokens, add startup validation, fail-closed defaults, and controls over who can edit configuration.

Do not conclude every `Boolean.parseBoolean` call is vulnerable: that depends on the **flag's security meaning** and valid value set. Yet when security rules or reviewers evaluate it, the "missing config" state must be checked, not only `"true"` and `"false"`.

## 6. Distinguishing False Positives, False Negatives, and Conditional Bugs

A warning can be classified accurately **only after locking the scope**: defect class, environment/input set, assumptions, and analyzer capabilities.

| Scenario | More Accurate Classification | Reason |
| --- | --- | --- |
| Rule warns of NPE in `unsafeRegionLength` and production can miss `REGION` | **True positive** | Real NPE path exists within supported scope |
| Rule warns, yet all supported entry points prove `REGION` non-null with no bypass | **Possible false positive** within proven scope | Flagged path is infeasible if contract genuinely holds |
| Fixed `FAST_MODE=false` scan warns nothing, yet release supports true and `input=0` | **Missing config coverage**; can be a false negative if claiming full config coverage | Error path lies outside scanned configuration |
| Tool reports `UNKNOWN` because flag value is unknown | **Inconclusive** | Proves neither defect nor safety |
| Rule disabled, module skipped, or CI shows only new issues | **No conclusion from that run** | Cannot use "0 findings" as proof |

**False positives/negatives are always relative to an expected property and scope.** Do not call every unreproduced warning a false positive; equally, do not label a tool tasked with checking one configuration a false negative if it clearly reported that boundary.

### 6.1. When Is an Error in Another Environment a *Counterexample*?

A strong counterexample typically records:

```text
Code revision:
Runtime/JDK:
OS/architecture:
Relevant config:
Entry point:
Input values:
Branch path:
Sink and observed failure:
Dependency/model assumptions:
```

Example for `FastModeCalculator.compute`:

```text
Code: compute(Map, int) as above
Relevant config: FAST_MODE="true"
Input: input=0
Branch: fast=true -> divisor=input
Sink: 100 / divisor, divisor=0
Failure: ArithmeticException
```

This is a witness for the code's arithmetic bug. It does not depend on CI vendor names; what matters are the **conditions needed to traverse the branch**.

## 7. Environments Can Change Which **Implementations** the Analyzer Sees

Config values are not the only thing that varies; **classes loaded at runtime** can also differ between local and production.

### 7.1. Example via Interfaces and Dependency Injection

```java
interface NamePolicy {
    String normalize(String value);
}

final class FallbackNamePolicy implements NamePolicy {
    @Override
    public String normalize(String value) {
        return value == null ? "unknown" : value;
    }
}

final class PassThroughNamePolicy implements NamePolicy {
    @Override
    public String normalize(String value) {
        return value;
    }
}

public final class PolicyConsumer {
    private PolicyConsumer() {}

    public static int normalizedLength(NamePolicy policy, String name) {
        return policy.normalize(name).length();
    }
}
```

With `name=null`:

| Actual Implementation | `normalize(null)` | Outcome |
| --- | --- | --- |
| `FallbackNamePolicy` | `"unknown"` | Returns 7 |
| `PassThroughNamePolicy` | `null` | **NPE** at `.length()` |

If local loads only `FallbackNamePolicy`, developers may never see the NPE. If deployment uses `PassThroughNamePolicy`, the error path is feasible.

Mechanisms creating such differences:

- Dependency injection selecting beans by profile.
- `ServiceLoader` discovering providers in JARs present only in certain environments.
- Reflection or class-name config present only in production.
- Dependency versions containing different implementations.
- Build shading or packaging adding/removing JARs.

### 7.2. Consequences for Call Graphs and Interprocedural Summaries

Call-graph-based analyzers must determine feasible targets of `policy.normalize`. Modeling only the safe implementation can miss the NPE when deployment loads the other.

Conversely, if production is configured so it **definitely loads only `FallbackNamePolicy`**, yet the analyzer puts `PassThroughNamePolicy` into the call graph, the warning can be a false positive **for the proven production scope**.

**Feasible implementations must be determined from actual artifacts, classpath, and deployment config**, not merely interface names in source.

### 7.3. How Do Source and Bytecode Analysis Differ?

A source analyzer reads classes in the repository yet **cannot see** classes existing only in runtime-loaded JARs. A bytecode analyzer reads packaged artifacts yet still **cannot easily predict reflection or dynamic plugins**.

Classpath for **type resolution** does not automatically make every classpath entry an **analysis target**. Verify **analysis targets**, **auxiliary classpath**, and **dynamic call targets** when inspecting results.

## 8. Differences from JDK, OS, Locale, and Timezone

Some issues are not governed solely by feature flags.

### 8.1. `Locale`: Case Conversion Does Not Always Match

```java
import java.util.Locale;

static String keyUsingDefaultLocale(String key) {
    return key.toLowerCase(); // Depends on JVM default Locale.
}

static String keyIndependentOfUserLocale(String key) {
    return key.toLowerCase(Locale.ROOT);
}
```

For example, lowercasing `I` in Turkish differs from English locales. Thus normalizing technical keys via zero-arg `toLowerCase()` behaves differently when default locale changes.

To test without **mutating the JVM-wide default locale**, pass the locale explicitly:

```java
static String lowerWithLocale(String key, Locale locale) {
    return key.toLowerCase(locale);
}
```

Choose according to requirements: `Locale.ROOT` fits language-independent technical identifiers, not end-user natural-language rules.

### 8.2. `ZoneId`: The Same Instant Can Fall on Two Different Dates

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

static LocalDate dateAt(Instant instant, ZoneId zone) {
    return instant.atZone(zone).toLocalDate();
}
```

For `Instant.parse("2026-01-01T00:30:00Z")`:

- In `UTC`: local date is **2026-01-01**.
- In `America/Los_Angeles`: local date is **2025-12-31**.

Hence code relying on `LocalDate.now()` without specifying zone/clock can compute different deadlines or billing cycles between developer machines and servers. For date-sensitive logic, pass `Clock` or `ZoneId` explicitly and test date boundaries.

### 8.3. Default Charset and File Data

`new String(byte[])` uses the JVM's **default charset**, which can depend on runtime version/configuration. Since JDK 18, the default charset is typically UTF-8 per JEP 400, though exceptions/compatibility flags exist; do not generalize that every JDK and environment shares the same charset.

```java
import java.nio.charset.StandardCharsets;

static String decodeUtf8(byte[] bytes) {
    return new String(bytes, StandardCharsets.UTF_8);
}
```

Specifying the charset makes the decoding contract explicit. If the system genuinely receives multiple charsets, detect or read valid metadata instead of assuming UTF-8 everywhere.

### 8.4. OS and Filesystem

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.IOException;

static String loadConfig(Path path) throws IOException {
    return Files.readString(path);
}
```

`Files.readString(Path)` uses UTF-8 on JDKs supporting this API (Java 11+), rather than an arbitrary default charset. Yet the operation still depends on the filesystem:

- Was the file deployed to the expected path?
- Does the service account have read permission?
- Is the filesystem case-sensitive on filenames?
- Does the path fit the OS, mount points, and sandbox/container?
- Do **path-name characters and encoding**, symlinks, or out-of-bounds files differ?

A "file may not exist" warning cannot be dismissed just because the path exists locally; check real operating conditions.

## 9. Load- and Schedule-Dependent Bugs: Concurrency

Unlike feature flags, a **data race** can exist in both environments yet **reproduce easily only under multi-threading or high load**. Saying "the bug only exists in production" can be imprecise: it may be feasible locally, with the buggy schedule simply rare.

```java
public final class UnsafeCounter {
    private int count;

    public void increment() {
        count++; // Non-atomic read-modify-write.
    }

    public int get() {
        return count;
    }
}
```

Two threads can both read `count=0` and both write `count=1`. If each calls `increment` once, business logic expects 2, yet an update can be lost (*lost update*).

**Do not call this a bug "only on multi-core CPUs."** The flaw is lacking adequate synchronization between conflicting accesses; the environment affects only the **probability of observing the schedule**.

A fix when a simple counter suffices:

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    public int incrementAndGet() {
        return count.incrementAndGet();
    }

    public int get() {
        return count.get();
    }
}
```

`AtomicInteger` increments atomically yet can still wrap around `int`; if the business domain forbids overflow, add explicit policy.

### 9.1. What Must the Analyzer Know?

- Can the object be **shared across threads**?
- Which fields are read/written and can accesses conflict?
- Are matching monitors, `Lock`s, or atomic APIs used?
- Are there **happens-before** edges protecting visibility?
- Does the tool support concurrency analysis or assume sequential execution?

If a tool does not model concurrency, a "safe" result under sequential assumptions **cannot generalize** to thread-safety. If the tool warns yet the object is proven **thread-confined**, that can be a false positive from coarse escape/alias analysis.

## 10. Bugs Depending on External Services and Deployment State

In Java apps, analysis outcomes also depend on the environment code interacts with:

| Situation | Faulty Branch | Risk Type |
| --- | --- | --- |
| Database schema version mismatch | Query reads missing column | SQL exception, contract breach |
| HTTP service returns null body / missing field | Caller dereferences missing field | NPE / validation failure |
| Secret not provisioned to pod | Factory receives null string | Startup failure, unsafe fallback |
| Feature flag toggled at runtime | Guard and operation observe different values | Check-then-act, inconsistent handling |
| Disk full or file permissions changed | Config/file write fails | IOException or lost data |
| Endpoint responds too slowly | Timeout, retry, circuit breaker shifts branch | Resource errors, duplicate work, failure |

Not all of these can be proven by a static rule: the analyzer cannot know live database, network, or provider state. When evaluating reports:

1. Identify which calls **depend on environment**.
2. Check whether the tool has **library summaries** or contracts for them.
3. Verify exceptional paths and return values are modeled.
4. Check whether assumptions hold across **all supported deployments**.
5. If not, record **UNKNOWN/incomplete**, rather than treating a clean run as safety proof.

### 10.1. Security: Configuration Is Also Part of the Threat Model

A taint scanner can trace HTTP inputs to SQL sinks **only when** source/sink models and query implementations are in scope. If production loads a different query plugin or disables a protection flag, scanning only safe local config is insufficient.

Never rely on "production never enables that flag" if it can be toggled at runtime without policies, auditing, or validation preventing unsafe states.

## 11. Verifying a Warning: Record Both Configuration and Path

A practical triage workflow for environment-dependent warnings:

1. **Record the exact defect property.** Null dereference, division by zero, leak, race, authorization bypass, SQL injection, or invalid state?
2. **Record where it was found.** Rule ID, source/bytecode location, commit, analyzer version, JDK, and classpath.
3. **Separate program data from environment.** Which locals/fields come from inputs; which come from config, feature flags, files, services, or schedulers?
4. **Write the path condition.** Write `PC` across guards, `switch`, `return`, exceptions, and method calls to the sink.
5. **List tool assumptions.** Are flags treated as fixed or nondeterministic? Which callees/plugins are in the call graph? What library/OS models apply?
6. **Define the supported environment set.** Local/staging/prod, release profiles, JDK, operating systems, feature combinations, dependency versions.
7. **Check feasibility.** Does any valid `(environment, input)` pair satisfy `PC ∧ Violation`?
8. **Reproduce under control.** Use config injection, fixtures, containers/matrices, or mocked external services; avoid testing by disabling real production safeguards.
9. **Classify by proven scope.** True positive, false positive within proven scope, incomplete/unknown, or rule not applicable?
10. **Fix and add regression tests.** Fix guards, validation, API models, or config; add one failing-environment case and one normal-environment case.
11. **Re-check CI and raw reports.** Ensure rules ran, classes were targeted, and findings did not disappear solely due to suppression, filtering, or budget exhaustion.
12. **Archive evidence.** Record relevant environment keys without pasting real secrets or tokens into reports.

### 11.1. Triage Ticket Template

```text
Finding:
Rule ID and property:
Code revision:
Source / bytecode target:
JDK / OS / dependency profile:
Relevant configuration (redacted):
Entry point and input:
Branch/path condition:
Sink and violation condition:
Analyzer assumptions:
Supported environments considered:
Concrete witness or counterproof:
Raw finding / suppression / run status:
Decision and fix:
Regression tests / CI coverage:
```

Example of a properly scoped assessment:

```text
Issue: NPE at RegionConfiguration.unsafeRegionLength
Witness: STAGE=prod, REGION absent
Conclusion: true positive if deployment permits that state.
Action: validate REGION and verify startup/deploy.
```

For warnings lacking a witness yet, never conclude false positive before assessing models, potentially missing environment data, and untested branches.

## 12. Testing Configuration in Java with JUnit 5

To make tests reproducible, the examples above **take `Map<String,String>` as a parameter** instead of calling `System.getenv` directly. This lets each test control exact config without mutating the running process's environment variables.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import java.util.OptionalInt;
import org.junit.jupiter.api.Test;

class EnvironmentDependentBugTest {
    @Test
    void localFallbackHidesMissingRegion() {
        assertEquals(2, RegionConfiguration.unsafeRegionLength(
                Map.of("STAGE", "local")));
    }

    @Test
    void productionMissingRegionHasRealNullPath() {
        assertThrows(NullPointerException.class,
                () -> RegionConfiguration.unsafeRegionLength(
                        Map.of("STAGE", "prod")));
    }

    @Test
    void safeVersionRejectsMisconfigurationExplicitly() {
        assertEquals(2, SafeRegionConfiguration.regionLength(
                Map.of("STAGE", "local")));
        assertThrows(IllegalStateException.class,
                () -> SafeRegionConfiguration.regionLength(
                        Map.of("STAGE", "prod")));
    }

    @Test
    void fastModeFlagChangesDivisionPath() {
        assertEquals(100, FastModeCalculator.compute(Map.of(), 0));
        assertThrows(ArithmeticException.class,
                () -> FastModeCalculator.compute(
                        Map.of("FAST_MODE", "true"), 0));
    }

    @Test
    void explicitSafeFastModeHandlesZero() {
        assertEquals(OptionalInt.empty(),
                SafeFastModeCalculator.compute(
                        Map.of("FAST_MODE", "true"), 0));
        assertEquals(OptionalInt.of(100),
                SafeFastModeCalculator.compute(Map.of(), 0));
    }

    @Test
    void runtimeImplementationChangesNullness() {
        assertEquals(7, PolicyConsumer.normalizedLength(
                new FallbackNamePolicy(), null));
        assertThrows(NullPointerException.class,
                () -> PolicyConsumer.normalizedLength(
                        new PassThroughNamePolicy(), null));
    }
}
```

These tests demonstrate **real error paths under concrete configs**. They do not prove all production configs are valid or that all call sites match the fixtures; those require deployment contracts and scope checks.

### 12.1. Testing Locale and Timezone Without Mutating Global JVM State

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class PlatformVariationTest {
    @Test
    void caseConversionDependsOnLocale() {
        assertEquals("title", "TITLE".toLowerCase(Locale.ROOT));
        assertEquals("tıtle",
                "TITLE".toLowerCase(Locale.forLanguageTag("tr-TR")));
    }

    @Test
    void oneInstantCanBelongToDifferentLocalDates() {
        Instant instant = Instant.parse("2026-01-01T00:30:00Z");
        LocalDate utc = instant.atZone(ZoneId.of("UTC"))
                .toLocalDate();
        LocalDate losAngeles = instant.atZone(
                ZoneId.of("America/Los_Angeles")).toLocalDate();

        assertEquals(LocalDate.of(2026, 1, 1), utc);
        assertEquals(LocalDate.of(2025, 12, 31), losAngeles);
    }
}
```

In `"tıtle"` above, the dotless *i* (U+0131) illustrates the difference between `tr-TR` and `Locale.ROOT`. When writing platform tests, prefer **passing locale, zone, clock, and config explicitly**; never arbitrarily call `Locale.setDefault` or `TimeZone.setDefault` in parallel tests without isolation.

## 13. Environment Matrix: How Much Is Enough?

The environment set can be a Cartesian product of many variables:

```text
2 feature flags × 3 JDKs × 2 OSs × 2 DB variants
    = 24 combinations
```

With 10 independent boolean feature flags added, theoretical combinations explode. Therefore:

- **Static analysis** reasons over many branches without running every combination.
- **Matrix testing** verifies key supported configurations.
- **Pairwise/covering arrays** shrink case counts when defects likely stem from few-variable interactions, yet **do not guarantee** catching bugs requiring three or more variables together.
- **Boundary tests** target missing, blank, malformed, zero, integer-limit, date-boundary, and timeout values.
- **Threat modeling** prioritizes combinations that disable security checks or fail open.

### 13.1. A Minimal Matrix for the Examples

| Case | `STAGE` | `REGION` | `FAST_MODE` | `input` | What to Check |
| --- | --- | --- | --- | ---: | --- |
| A | local | missing | false | 0 | Local fallback; safe slow branch |
| B | prod | us | false | 0 | Valid production configuration |
| C | prod | missing | false | 0 | Validation catches misconfiguration, no random NPE |
| D | prod | us | true | 0 | Division-by-zero handling in fast mode |
| E | staging | blank | true | 2 | Invalid region detection and normal fast state |
| F | prod | eu | malformed | 0 | Flag parsing policy must be clear: default false or reject? |

This matrix is a **testing proposal**, not implying all example methods read all variables simultaneously. Each case exercises corresponding components and documents inter-component contracts.

### 13.2. Method for Choosing Key Cases

1. List environments and configs **genuinely supported**.
2. Map each flag to the methods/branches it influences.
3. Locate **dangerous sinks** after branches: dereference, division, array access, SQL, authorization, resource closing.
4. Pick at least one case per **branch capable of altering safety properties**.
5. Add **missing/malformed config** cases if possible during deployment or upgrades.
6. Check fallbacks and fail-closed behavior for sensitive settings.
7. Cross-check static analyzer coverage: proven branches, assumed branches, and unanalyzed branches.

## 14. Improving Static Analysis Without Blindly Increasing Warnings

You do not always need to ask the tool vaguely to be "more sensitive." Improvements include:

| Problem | Approach | Risk to Avoid |
| --- | --- | --- |
| Config treated as always holding local values | Also analyze production profiles; model config variables symbolically | Equating local profile with all deployments |
| Callee unknown due to dependency injection | Supply right artifacts/call graph/models for implementations | Falsely omitting runtime-selectable implementations |
| NPE after guard in another method | Use accurate non-null contracts, interprocedural analysis, or validate at entry points | Adding false annotations just to silence warnings |
| Lost correlation between flags and values | Increase path/context sensitivity or keep relations in summaries where supported | State explosion, timeouts |
| Spurious warnings on unshared objects | Prove thread confinement/ownership | Using single-threaded assumptions on multithreaded services |
| Wrong integer/locale/charset model | Fix Java model and explicit API semantics | Raising timeouts does not fix wrong models |
| CI misses bugs in another source set | Expand scan scope and confirm class targets/rule activation | Reading issue counts while ignoring skips/filters |

**Scope and depth** must always be documented. A scan under `FAST_MODE=false` alone can be valid for a narrow goal. Using that result as proof to deploy `FAST_MODE=true` is extrapolating beyond scope.

## 15. Integrating Findings into IDE, Build, and CI

### 15.1. IDE: Fast Feedback, Not Necessarily Deployment Config

In an IDE, developers typically use local classpaths, JDKs, and configs. Paths depending on production plugins, profiles, or secrets may not be loaded. When a warning appears only in CI, compare effective configurations instead of merely opening the same source file.

If the IDE **does not warn** on `RegionConfiguration`, ask whether the rule is enabled, the method was analyzed, and whether the tool models configs beyond local. Do not infer code is correct without a trace.

### 15.2. Build: Source and Bytecode Have Different Scopes

Some Java tools work on source/ASTs; others work on bytecode:

- Build profiles can determine which classes compile or which dependencies attach.
- New JARs can alter implementations loaded at runtime.
- Annotations/summaries must sit on the right classpath at matching versions.
- A source file existing in the repo does not mean its class is an analysis target.

When a bug occurs only in release, verify the **actual release artifact was scanned**. Never substitute scanning dev-configured code for checking the artifact.

### 15.3. CI: Tie Results to Matrices and Evidence

A valuable inspection report should record:

```text
Commit / artifact digest:
Analyzer and rule versions:
JDK / target bytecode:
OS / architecture / timezone / locale (if impactful):
Module/source set/class targets:
Config profiles and flags modeled:
Dependency/plugin versions:
Run status: completed / incomplete / timeout / skipped
Raw findings and filters/baseline:
Environment-dependent assumptions:
Known unverified combinations:
```

When multiple profiles exist, avoid collapsing everything into one "CI green" row. State clearly **which profiles were scanned** and per-profile results. If scanning only changed files, keep the label "changed code" instead of claiming whole-application coverage.

### 15.4. Never Expose Secrets During Triage

Configuration variables can hold passwords or tokens. To reproduce and share findings:

- Record **variable name, present/absent, value shape, profile, and branch taken**.
- Use **placeholder values** with identical logical properties, such as `TOKEN=present` instead of real tokens.
- Never paste raw environment dumps or real secrets into issues, logs, or tests.
- If a bug needs sensitive-shaped data to reproduce, use sanitized fixtures and keep evidence secure.

## 16. Pitfalls When Classifying Warnings

| Hasty Claim | Problem | How to Correct Thinking |
| --- | --- | --- |
| "No local bug, so this is a false positive." | Only tested one environment | Look for witnesses across supported profiles |
| "Prod crashed, the analyzer is broken." | Tool may only have been tasked to scan local | Check scope and coverage claims before calling false negative |
| "Happens only under high load, probably not a logic bug." | Data races/lost updates depend on scheduling | Examine concurrency models and interleavings |
| "All JVMs decode identically." | Charset/locale can vary by runtime | Specify charset and locale explicitly |
| "JAR on classpath means all implementations analyzed." | Auxiliary classpath differs from targets and call graph | Verify call targets and scope |
| "Missing config will make `parseBoolean` throw." | `parseBoolean` returns false on non-true strings | Validate explicitly when flags are sensitive |
| "Warning vanished after switching profile, so fixed." | May have dropped branches or classes from scope | Compare PC, raw findings, rule activation, completion |
| "One passing test proves all platforms safe." | Test ran only one combination | Use matrices and constraint analysis |
| "No need to model exceptional paths." | Exceptions may happen only when files/services differ by environment | Inspect exceptional CFG and API contracts |

## 17. Self-Check Exercises

**Q1.** When local runs succeed yet production throws NPE, why can you not immediately call an analyzer warning a false positive?

**Answer:** Because a production config and concrete input may exist that reach the NPE. False positive is valid only when proving the violating path infeasible within the locked scope.

**Q2.** For `unsafeRegionLength(Map.of("STAGE","local"))`, why is there no NPE?

**Answer:** `REGION` is missing so `region=null`, yet `STAGE=local` triggers the guard assigning fallback `"vn"` before `region.length()`.

**Q3.** For `unsafeRegionLength(Map.of("STAGE","prod"))`, what state reaches the sink?

**Answer:** `region=null` because the local guard does not run; `region.length()` throws `NullPointerException`.

**Q4.** What conditions are required for division by zero in `FastModeCalculator.compute`?

**Answer:** `Boolean.parseBoolean(FAST_MODE) == true` and `input == 0`. When the flag is false, divisor=1.

**Q5.** What does `Boolean.parseBoolean("not-a-boolean")` return, and why does it matter?

**Answer:** Returns `false`. For security flags, malformed config can disable checks if code defaults fail-open.

**Q6.** If the analyzer sees only `FallbackNamePolicy` yet runtime can load `PassThroughNamePolicy`, what risk appears?

**Answer:** The tool can miss an NPE path when the second implementation's `normalize(null)` returns null; verify call graph and real artifacts.

**Q7.** If production is proven to contain only the safe implementation yet the analyzer warns from another unloadable implementation, what is the conclusion?

**Answer:** It may be a false positive within that production scope, after verifying deployment/classpath and confirming no other entry point makes the second implementation feasible.

**Q8.** Why can zero-arg `String.toLowerCase()` return different results across machines?

**Answer:** It uses default `Locale`. When processing language-independent technical identifiers, pass an explicit locale like `Locale.ROOT` if the contract permits.

**Q9.** Can the same instant fall on two different local dates?

**Answer:** Yes. `2026-01-01T00:30:00Z` falls on 2026-01-01 in UTC yet 2025-12-31 in `America/Los_Angeles`.

**Q10.** Does a lost update appearing frequently under high load mean it cannot happen on a single core?

**Answer:** No. The flaw lies in interleaving and missing synchronization; high load merely raises reproduction probability. Check the Java Memory Model and access protocols.

**Q11.** Does a test using only `FAST_MODE=false` prove a release allowing true is safe?

**Answer:** No. It never enters the branch using `input` as divisor; add tests/analysis for the true flag and boundary values.

**Q12.** A finding disappears when switching the classpath to the local build. Is that proof the bug was fixed?

**Answer:** No. The buggy implementation may no longer be loaded or the class no longer targeted; compare call target sets and supported scope.

**Q13.** When can "no issues" be called safety proof?

**Answer:** Only when backed by a sufficiently strong proof for the property, scope, model, and verified assumptions. "0 findings" from an ordinary scan carries no such guarantee by itself.

**Q14.** If a solver returns `UNSAT` after assuming `FAST_MODE=false`, does that imply `FAST_MODE=true` is safe?

**Answer:** No. UNSAT applies only to the formula under the false assumption; changing config requires re-analyzing or proving generally.

**Q15.** Why should you avoid storing raw environment dumps alongside warnings?

**Answer:** They can contain secrets, tokens, or sensitive data. Record only attributes needed for path conditions using redacted/placeholder values.

## Key Takeaways

- **Configuration/environment-dependent bugs can be real bugs**; an error-free local run is no counterproof for production paths.
- **False positives and false negatives must be tied to the supported environment set**, alongside a specific property, scope, and assumptions.
- When reading warnings, write down **path + configuration + input values + sink**, and verify witnesses rather than guessing from environment names.
- **Feature flags, call graphs, JDK, OS, locale, timezone, concurrency, and external services** can change both runtime paths and analyzer reasoning scope.
- In **IDEs, builds, and CI**, archive evidence of **artifacts, effective config, rules, scope, completion status, test matrices, and limitations**, so "unscanned" is never confused with "proven safe."
