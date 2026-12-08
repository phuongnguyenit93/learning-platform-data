# Keeping Check Configuration Consistent Across Environments

> **Chapter:** Quality Gates  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understand the attributes that determine whether source code is reliable, understandable, and changeable.

A developer runs tests on their local machine and gets a green result. The pull request is pushed to CI, but CI reports a formatting error, a test fails, and a dependency triggers a security warning. After a few attempts, the team discovers the local machine uses a different JDK, the IDE applies a personal ruleset, and CI runs a scanner with a newer configuration. It is the exact same commit, yet **two environments are evaluating two different sets of conditions**.

This is the issue of **check configuration consistency**. A quality gate is only trustworthy when developers, CI, and verification environments use the same agreed rules, tool versions, check scopes, and result interpretations. If every place has its own set of conditions, a green result in one environment does not ensure the change will pass the next.

The goal is not forcing every machine to have identical hardware, operating systems, or data. The goal is clarifying **which checks must share the same meaning**, which environmental differences are permitted, and how to detect when configurations drift.

After this lesson, you can:

- Distinguish check configuration, application runtime configuration, and environment-specific configuration.
- Identify drift in JDKs, build tools, rulesets, scanners, dependencies, environment variables, and test scopes.
- Store check configuration in source control, pin versions, and share tasks between local and CI.
- Design quality gates with clear statuses when checks fail or cannot run.
- Manage intentional differences without weakening quality gates.
- Verify result reproducibility and record exceptions with an owner, rationale, and expiration date.

## 1. Why Can the Same Commit Yield Different Results?

A software verification process involves many components:

- **Toolchain:** JDK, Gradle/Maven, compiler, and plugins.
- **Rules:** formatter, linter, static analysis, test coverage, dependency scan.
- **Scope:** modules, source sets, test types, excluded files.
- **Inputs:** resolved dependencies, configuration, environment variables, test data.
- **Execution environment:** operating system, locale, timezone, filesystem, database, and external services.
- **Result policy:** pass/fail thresholds, scanner error handling, suppressions, and exceptions.

If any component changes unmanaged, two runs may no longer be equivalent.

| Difference | Observable Consequence |
| --- | --- |
| Local uses JDK 17, CI uses JDK 21 | Compiler, available APIs, warnings, and runtime behavior may differ |
| IDE uses personal formatter, CI uses repository ruleset | Formatting passes in IDE yet fails on CI |
| Local skips integration tests, CI runs full suite | Local "green tests" do not cover the same scope |
| Unpinned dependency versions | Two builds may resolve different dependency graphs |
| Local and CI scanners differ in version or database | Finding counts and classifications shift |
| Tests rely on default timezone | Results may vary by machine or execution time |
| CI ignores errors when scanner cannot reach service | Pipeline may report green despite failing to check |

**Same commit does not mean same check conditions.** To trust a quality gate, you must know which conditions are held stable and which vary intentionally.

## 2. Distinguishing Three Types of Configuration

Not every setting should match across local, CI, staging, and production. First, distinguish:

| Configuration Type | Examples | How to Manage |
| --- | --- | --- |
| **Check configuration** | Build JDK, rulesets, test tasks, coverage thresholds, scanner versions | Should be shared and version-controlled |
| **Environment-specific application config** | Database URLs, service endpoints, feature flags, connection details | Varies per environment, yet must have clear schema and validation rules |
| **Execution infrastructure config** | CPU, memory, OS, runners, container runtime | May differ; must be declared and its impact controlled |

For example:

- Formatters and static analysis rules must match across IDE/CLI/CI.
- Database URLs in local and staging may differ, yet both must satisfy schema contracts and proper access controls.
- Local may run a fast subset of tests for early feedback; CI must still run the full required suite before merge.
- Production may enforce stricter security settings than local, yet should never use a profile that disables input validation needed across all environments.

**Consistency does not mean identical values everywhere.** It means the same rules are interpreted consistently and intentional differences are declared explicitly.

## 3. Establishing a "Source of Truth" for Quality Gates

If rules are defined separately in IDEs, personal scripts, CI, and wikis, copies will inevitably drift apart. Define who owns each configuration type.

| Component | Common Appropriate Owner / Source |
| --- | --- |
| Gradle version | Gradle Wrapper in the repository |
| Java version for compile/test | Java toolchain or equivalent build config |
| Dependencies and resolved versions | Build file, BOM/constraints, and lockfiles |
| Downloaded artifact verification | Reviewed verification metadata |
| Checkstyle/PMD/SpotBugs rules | Versioned configuration files in the repository |
| Coverage config and thresholds | Shared build script or configuration file |
| Standard check task | Named build task with clear contract, e.g., `check` |
| CI workflow | Version-controlled pipeline configuration |
| Environment secrets and endpoints | Secret manager and deployment config, never committed secrets |
| Exceptions | Records with approver, scope, and review date |

**A source of truth need not be a single file.** What matters is that each rule has clear ownership, requires review on changes, and is consumed identically by environments.

### 3.1. IDEs Provide Early Feedback, Not an Independent Rule Source

IDEs can automatically read formatters, compiler settings, or inspection profiles from the repository. If an IDE needs custom display tweaks, those settings must never silently alter quality gate outcomes.

For example, if the project uses Checkstyle, the Checkstyle config file in the repository is the shared authority. Developers may enable extra personal IDE inspections, yet those private rules should not become merge requirements that teammates cannot reproduce.

### 3.2. Configuration Changes Require Review Too

A PR touching Java files gets close scrutiny, yet a PR changing only scanner config easily gets merged quickly. This is dangerous if the change:

- Disables rules checking nullability or access control.
- Excludes an entire directory of difficult code from scope.
- Lowers coverage thresholds.
- Marks all legacy findings as accepted.
- Converts scanner errors into pass statuses.

Configuration reviews must answer **why the change is needed, what scope is affected, and what evidence shows the policy remains sound**. Changing check configuration can alter evaluations across the entire repository even when application code does not change.

## 4. Pinning Toolchains so Builds Are Comparable

### 4.1. Gradle Wrapper

Gradle Wrapper lets a project specify the Gradle version everyone uses. Instead of relying on a globally installed Gradle, use the wrapper committed in the repository:

```bash
./gradlew --version
./gradlew clean check
```

On Windows, the corresponding wrapper script is typically:

```powershell
.\gradlew.bat --version
.\gradlew.bat clean check
```

These commands are instructional examples, not outputs executed in this project. The wrapper standardizes the Gradle version; it **does not automatically pin the JDK, plugins, dependencies, environment variables, or runner images**.

### 4.2. Java Toolchain

An illustrative Gradle Kotlin DSL configuration:

```kotlin
plugins {
    java
    checkstyle
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

checkstyle {
    toolVersion = "10.21.2"
    configFile = rootProject.file("config/checkstyle/checkstyle.xml")
}

tasks.test {
    useJUnitPlatform()
}
```

This illustrates a project choosing Java 17, Checkstyle, and JUnit Platform; tool versions shown are examples, **not mandatory recommendations**. Real projects must choose appropriate versions and verify compatibility with Gradle and JDK.

Toolchains select the right JDK for compilation and test tasks. Still, check:

- Which JDK runs the Gradle daemon itself and plugins?
- Does the compiler use the same release target as production?
- Does CI pull the approved JDK vendor and patch level per policy?
- Do tests run on the runtime actually supported in production?

If a product supports multiple Java versions, a compatibility test matrix may be needed. In that case, **a standard toolchain for building** and **target runtimes for compatibility testing** are two distinct goals.

### 4.3. Pinning Plugins and Dependencies

Build plugins are executable code during builds, so their versions and sources must be managed just like dependencies. Dependency locking records resolved versions; dependency verification checks checksums/signatures against verified metadata.

Example Gradle snippet:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

This snippet illustrates enabling locking for managed configurations; the project still needs a workflow to generate, store, and review lock state. **Lockfiles do not inherently prove artifacts are safe or from a trusted source.** When using verification metadata, adding new checksums/signatures requires validating trusted provenance rather than blindly trusting values from a suspect source.

Avoid dynamic versions like `1.+` for dependencies requiring reproducible builds unless backed by strict controls and clear rationale. Builds at different times can otherwise resolve different versions for the exact same commit.

## 5. Using the Same Check Command Between Local and CI

A common cause of drift is running different command sets in each place:

```text
Developer:
  compileJava
  test

CI:
  clean check
  dependencyScan
  coverageVerification
```

If local skips static analysis or CI runs extra tests unknown to the developer, "green on my machine" does not mean "green on CI."

Create a standard task or entrypoint for mandatory checks:

```bash
./gradlew clean check
```

If the project runs SCA, coverage verification, or schema checks outside `check`, create a clearly named aggregate task or document the corresponding CI command. The key is that **local and CI invoke the same task definition**, rather than duplicating separate command lists in multiple places.

### 5.1. Not Every Test Must Run on Every Local Edit

For fast feedback, teams can define tiers:

| Check Tier | Examples | Purpose |
| --- | --- | --- |
| Fast during coding | Compile, relevant unit tests, formatter | Catch errors early |
| Before pushing | Unit suite, static analysis, related module tests | Self-verify changes |
| Mandatory CI | Full quality gate checks, required integration tests, SCA | Merge decision |
| Pre-release | Artifact checks, migrations, security/dependency scans, smoke tests | Verify deployable build |
| Scheduled | Compatibility matrix, fresh advisory scans, drift checks | Catch post-merge risks |

These tiers differ in **timing and breadth**, yet must not differ in how mandatory rules are interpreted. When local runs a subset, UI and docs must clarify it is **fast feedback**, not a pass of the full quality gate.

### 5.2. Aggregate Tasks Must Truly Include Mandatory Checks

A task named `check` does not guarantee every tool is wired into it. Review the build script to see which tasks depend on which, which tests are excluded, and which reports are generated without failing the pipeline.

An SCA task that generates a report without being wired into the quality gate can show a report in CI while merges still pass. That may be intentional during a trial phase, yet its status must be clearly described.

## 6. Keeping Rulesets and Scan Scopes Consistent

Analysis results are comparable only when **tool, rules, scope, and configuration** are known.

| Component | Must Be Unified or Disclosed |
| --- | --- |
| Formatter | Version, config, file scope, and generated-file handling |
| Linter/style checker | Version, ruleset, severity, suppressions |
| Static analyzer | Version, rule profile, classpath, and source sets |
| Coverage | Tool, class/test scope, exclusions, and thresholds |
| SCA | Scanner version, advisory source, dependency scope, and data timestamp |
| Secret/config scan | Detection rules, excluded paths, and finding handling |
| API/schema checks | Checked schemas, versions, and compatibility mode |

### 6.1. Scope Must Match When Comparing Results

If local scans all of `src/main/java` while CI excludes `legacy/`, warning counts cannot be compared directly. If coverage excludes generated code locally but not in CI, percentages diverge too.

Every report should state:

- Scanned modules and paths.
- Selected source sets or configurations.
- Excluded files/code types and rationale.
- Tool, ruleset, and advisory data versions.
- Corresponding commit/build ID.

**Never expand exclusions just to turn a dashboard green** without reviewing impact. An excluded directory still ships inside the artifact and can harbor real risks.

### 6.2. Ruleset Updates Can Shift the Baseline

When upgrading a scanner version or enabling new rules:

1. Test on a known baseline first.
2. Triage new findings and check for false positives.
3. Assess severity and remediation volume.
4. Announce the configuration change and effective date.
5. Never silently compare before/after metrics as the same measurement when methodology changed.

Seeing more findings after expanding a ruleset may indicate **improved observability**. Distinguish that from new code actually introducing more bugs.

## 7. Different Environments: Standardize Conditions and Declare Differences

Local, CI, staging, and production play different roles. Forcing identical endpoints, data, permissions, or feature flags everywhere can be unsafe. Instead, separate **rules that must be equivalent** from **values allowed to differ**.

| Attribute | Local | CI | Staging/Production |
| --- | --- | --- | --- |
| Build tool and ruleset | Per repository | Per repository | Pre-built artifact; do not rebuild with different rules |
| Compile JDK | Selected toolchain | Same toolchain | Supported target deployment runtime |
| Dependencies | Repository lock/verification | Same graph/metadata | Artifact contains verified dependencies |
| Data | Safe fixtures | Isolated test data | Data governed by environment access and policy |
| Endpoints | Local/mock services | Test services | Real services per deployment config |
| Secrets | Dummy values or controlled personal dev secrets | Scoped CI secrets | Environment secret manager |
| Feature flags | Toggleable for dev | Declared test values | Controlled rollout values |
| Quality gate | Fast or full via standard command | Authoritative merge gate | Artifact checks, smoke/health, and operations |

**Staging does not need production secrets or production data**, and local should never connect to production just to "match the environment." Consistency means **the same contracts and verification rules**, while permissions and data stay appropriate to each environment.

### 7.1. Avoid Relying on Default Locale or Timezone

Example code:

```java
import java.time.LocalDate;

public final class ExpirationPolicy {
    public boolean isExpired(LocalDate expiryDate) {
        return expiryDate.isBefore(LocalDate.now());
    }
}
```

This method uses the current date from the default environment. A test running near midnight can yield different results across machines in different timezones, or across day rollovers.

Make time an explicit dependency:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

public final class ExpirationPolicy {
    private final Clock clock;

    public ExpirationPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    public boolean isExpired(LocalDate expiryDate) {
        return expiryDate.isBefore(LocalDate.now(clock));
    }
}
```

Test with a fixed clock:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ExpirationPolicyTest {
    @Test
    void evaluatesExpiryAtAnExplicitInstantAndZone() {
        Clock fixedClock = Clock.fixed(
                Instant.parse("2026-05-10T00:00:00Z"),
                ZoneOffset.UTC);
        ExpirationPolicy policy = new ExpirationPolicy(fixedClock);

        assertTrue(policy.isExpired(LocalDate.of(2026, 5, 9)));
    }
}
```

This is an example of **making time dependencies explicit**, not a rule that all business logic must use UTC. For regional business dates, choose the timezone per contract and pass it explicitly; avoid relying on machine defaults.

### 7.2. Environment Variables Must Have a Contract

An application might read `PAYMENT_TIMEOUT_SECONDS`. If local defaults to 30 while CI uses 0 or omits it, tests can behave differently.

Specify:

- Which variables are required vs. have defaults.
- Data types, valid ranges, and how invalid configs fail.
- Which values are allowed to differ across environments.
- How secrets are protected and redacted from logs.
- How configuration is validated before the app accepts traffic.

Never commit secrets to config files for the sake of "uniformity." **Shared schema and validation** go hand in hand with **environment-specific values**.

## 8. Distinguishing Fail-Open and Fail-Closed in Quality Gates

When a check cannot run, the pipeline needs a clear status. For example, a dependency scanner cannot reach its advisory source:

- **Fail-open:** allows the pipeline to pass despite lacking check results.
- **Fail-closed:** treats inability to verify as failing until results arrive or an approved exception is granted.

No single choice fits every check. Still, avoid states where **something could not be checked yet appears checked with zero issues**.

| Check | Question When Tool Fails to Run | Handling to Define |
| --- | --- | --- |
| Unit tests | Can you build/merge without running required tests? | Usually block mandatory gate or record emergency decision |
| Static analysis | Can an older report be reused? | Note stale report and age; never pretend it is current |
| SCA/advisories | Is the database up to date? | Unknown/incomplete status, retry, or time-bound exception |
| Formatter | Can it re-run locally or on another runner? | Same version and config; do not silently skip |
| Integration tests | Test service unavailable? | Report environment unavailable, never confuse with test pass |
| Schema compatibility | Reference schema unreachable? | Do not conclude compatibility without comparison source |

For security or sensitive data controls, fail-open decisions require extra scrutiny. If an emergency path exists, specify **who approves, what scope is skipped, duration, and compensating measures**.

## 9. Preventing Drift with Versioned Config and Automated Checks

A pragmatic strategy:

1. **Commit check configuration** alongside the repository: build scripts, formatter, rulesets, coverage, and scanner configs.
2. **Pin toolchain versions**: wrapper, Java toolchain, plugins, and scanners.
3. **Lock and verify dependencies** per project workflow.
4. **Use standard tasks** for local and CI so two independent check lists are not maintained.
5. **Record metadata on every run**: commit, tool versions, ruleset, scope, dependency graph, and advisory data state.
6. **Validate configuration before use**: missing required variables, invalid profiles, or missing rulesets must fail clearly.
7. **Review policy changes** like critical code changes.
8. **Monitor drift periodically** across the repository, CI runners, and deployment targets.

### 9.1. An Illustrative Pipeline

```mermaid
flowchart TD
    A["Commit configuration and code"] --> B["Use Gradle Wrapper + Java Toolchain"]
    B --> C["Resolve dependencies via lock/verification"]
    C --> D["Run shared check task"]
    D --> E["Unit / integration tests"]
    D --> F["Static analysis / style"]
    D --> G["SCA and policy"]
    E --> H{"Do all mandatory checks have results?"}
    F --> H
    G --> H
    H -->|Yes and passing| I["Produce artifact + metadata"]
    H -->|Failed or unknown| J["Block / handle controlled exception"]
```

The diagram is a process model, not a platform-specific CI config. Real pipelines also manage runner permissions, caches, artifacts, timeouts, and report retention.

### 9.2. Metadata Makes Runs Comparable

Each report can record:

| Field | Illustrative Example |
| --- | --- |
| Commit | Commit SHA verified |
| Build ID | CI run identifier |
| Java toolchain | 17 |
| Gradle Wrapper | Committed version |
| Static analyzer | Tool name and version |
| Ruleset revision | Config commit or version |
| Scope | Verified modules and source sets |
| Dependency state | Lockfile or graph digest |
| Advisory data | Data source update timestamp |
| Result | Pass / fail / incomplete / approved exception |

Values are examples of metadata to retain. When configs or tools change, metadata tells you **whether this run is still comparable to the previous one**.

## 10. Managing Intentional Differences

Some differences across environments are necessary:

- Local uses container databases; CI uses ephemeral service databases.
- CI runs tests in parallel; local may run sequentially for debugging.
- Production enables TLS and secret managers; local uses development certificates.
- Staging enables feature flags for test cohorts; production rolls out incrementally.
- CI runs extra integration tests and SCA not executed on every IDE file save.

Differences become dangerous when **undeclared**, or when they silently change a check's meaning without anyone noticing.

### 10.1. Difference Tracking Table

| Difference | Intentional? | How to Control |
| --- | --- | --- |
| Local uses SQLite, CI uses PostgreSQL | Possibly | If production runs PostgreSQL, integration tests must test PostgreSQL |
| Local skips SCA, CI mandates SCA | Possibly | Clarify local is fast feedback; CI is the authoritative gate |
| CI skips integration tests due to missing service | Acceptable only with fallback step and clear status | Never report full-suite pass |
| Production uses business timezone, local uses UTC | Possibly | Code must accept explicit timezones and test boundaries |
| Local disables auth for convenience | Risky | Keep auth/authz tests active and prevent dev config from leaking to prod |
| CI disables rules due to excessive findings | Never do silently | Triage, baseline, approver, and deadline |

### 10.2. Environment Profiles Must Not Alter Core Contracts

For instance, an app may use `local`, `test`, `staging`, and `production` profiles to choose endpoints and credentials. Yet if `local` disables input validation while `production` enables it, local unit tests may miss input bugs the code still has to handle.

Distinguish:

- **Deployment config differences:** URLs, credentials, feature flags, and resources.
- **Core rules:** permission checks, input validation, billing calculations, error handling, and data invariants.

Core rules must stay tested and must never vanish simply because a profile is selected.

## 11. Baselines and Safe Configuration Upgrades

When upgrading JDK, Gradle, Checkstyle, or scanners, error counts may rise. Do not rush to downgrade just to restore green status; nor apply every new rule without assessing impact.

An upgrade process can include:

1. Record current versions and configuration.
2. Run the new tool on the baseline to distinguish code issues from measurement changes.
3. Triage new findings, check false positives, and assess code impact.
4. Update config, fix needed code, or schedule backlog remediation.
5. Re-run with the same scope and store new metadata.
6. Announce clearly from which build the new gate takes effect.

### 11.1. Never Compare Reports Using Different Methods as Equivalent

Suppose a scanner previously skipped test dependencies and now scans test runtime too. Higher total findings do not automatically mean code worsened. Reports must note **expanded scope** and establish a new baseline if needed.

Similarly, when switching coverage tools or file exclusion rules, before/after coverage percentages may not compare directly. Do not plot trend charts that hide methodology shifts.

### 11.2. Rolling Out Gate Changes Incrementally

If a new ruleset creates many findings, teams can:

- Run in report-only mode first to understand impact.
- Block high-risk new findings once evidence is sufficient.
- Create an owned backlog for existing issues.
- Enable rules gradually by module or bug type.
- Set a date for full enforcement and retire trial mode.

This is controlled rollout, not an excuse to keep a report-only gate forever without blocking anything.

## 12. Exceptions and Suppressions Must Preserve Risk Visibility

When a finding cannot be resolved immediately, an exception needs to:

- Identify the specific finding and rule.
- Record the affected component/module/path or version.
- Explain rationale, impact scope, and evidence.
- Have an owner and an approver per policy.
- Set an expiration or review date.
- State compensating controls and remediation plan if applicable.

Example record:

```yaml
# ILLUSTRATIVE TEMPLATE, not suppression schema for a specific scanner.
finding: DEP-DEMO-014
scope: invoice-service/runtime
decision: temporary-acceptance
reason: >
  Compatible patch not yet available; execution path is restricted
  and additional integration tests are active.
owner: invoice-platform-team
approvedBy: security-reviewer
reviewBefore: 2027-02-01
```

Values in the template are completely hypothetical. Exceptions must not be undated "ignore" comments. Upon expiration or scope change, re-evaluate the decision.

### 12.1. Do Not Use Baselines as Permanent Exemption Lists

Baselines help distinguish old and new findings. Yet if an old finding is confirmed as a severe risk, being in the baseline does not make it acceptable. It needs its own risk decision and remediation plan.

### 12.2. Avoid Disabling Gates When Tools Flake

If a scanner temporarily cannot reach its advisory database, the true result is **incomplete/unknown** per policy. Never convert it to "0 findings." You may retry, use cached data with disclosed age, or request a bounded exception; the choice depends on risk level and release requirements.

## 13. Diagnosing Local vs. CI Discrepancies

When a test passes locally yet fails in CI, do not immediately blame CI or the local machine. Gather:

1. Are commit and branch identical?
2. Are JDK vendor/version, Gradle Wrapper, and JVM args identical?
3. Are dependency graphs/lock states identical?
4. Does the test rely on execution order, time, randomness, locale, timezone, or filesystem?
5. Does CI have different environment variables, profiles, or required secrets?
6. Does CI run additional source sets or integration tests?
7. Is there a race condition or shared-resource contention across tests?
8. Did caching inject stale artifacts?
9. Did scanner/ruleset versions or advisory sources change?
10. Does the failure reproduce when running the exact CI command in an equivalent environment?

### 13.1. Provide Exact Reproduction Commands

CI should display the commands, tool versions, and configuration needed for developers to reproduce. For example:

```bash
./gradlew --version
./gradlew clean check --no-build-cache
```

Depending on the project, specific tasks or test profiles may be required. `--no-build-cache` is a diagnostic option for certain cases, not something to disable caching by default on all builds. If errors happen only with integration services, specify the needed dependencies and test environment.

### 13.2. When Failures Occur on Only One Operating System

Not every developer has to run every OS. Yet if the product supports Windows, Linux, and macOS, CI can run a matrix across those environments or verify meaningful differences such as:

- Path separators.
- File permissions and case sensitivity.
- Character encodings and line endings.
- Process signals and termination behavior.
- Native libraries or external tools.

A gate passing on Linux does not prove Windows compatibility if the product commits to supporting Windows.

## 14. Checklist for Keeping Quality Gate Configuration Consistent

| Question | Passing Sign |
| --- | --- |
| Is there clear ownership for every check rule? | Build scripts, rulesets, and pipelines are version-controlled |
| Are JDK and build tool pinned? | Toolchain/Wrapper and versions are explicitly declared |
| Do plugins and dependencies use stable versions? | No accidental reliance on dynamic versions |
| Is locking/verification used intentionally? | Processes exist to update and review metadata |
| Do local and CI share tasks? | Standard commands are documented and reproducible |
| Are ruleset and scanner versions unified? | Reports record versions and configuration |
| Is scope clear and equivalent? | Modules/source sets/exclusions are documented |
| Are environment differences declared? | Endpoints, secrets, timezones, and profiles have contracts |
| Are check errors prevented from turning into pass? | Clear fail/incomplete/unknown statuses |
| Do exceptions have owners and deadlines? | No unexplained indefinite suppressions |
| Is gate configuration reviewed? | Policy-change PRs include impact assessment |
| Can CI results be reproduced? | Commit, build ID, commands, tool versions, and metadata exist |

## 15. Practice Exercise

A Java project has the following setup:

| Component | Developer A's Machine | CI |
| --- | --- | --- |
| Java | JDK 17 | JDK 21 |
| Gradle | Global install 8.x | Wrapper 8.7 |
| Formatter | Personal IDE profile | Repository config file |
| Unit tests | Only modified module | All modules |
| Integration tests | Not run | Run when test services exist |
| Dependencies | No lockfile | Re-resolved every build |
| SCA | Not run | Scanner with advisory data |
| On scanner error | Not applicable | Pipeline currently still passes |

Developer A reports "green on my machine," while CI reports dependency findings and several failing tests. The team wants to standardize so check runs carry consistent meaning.

Complete the following:

1. **Classify the drift points:** toolchain, build, ruleset, scope, dependencies, scanner, and failure policy.
2. Propose authoritative sources for Gradle version, JDK, formatter, scanner, and dependency graph.
3. Design a standard task so developers can run the same check definition CI uses for merges.
4. Identify which checks can serve as local fast feedback vs. remain mandatory in CI.
5. Propose how to handle scanner failures to reach advisory data. Why must that not display as "0 findings"?
6. Identify values **allowed to differ** between local, CI, and production (endpoints, credentials, data), and rules that must stay consistent (validation, permissions, rulesets).
7. Write an illustrative Gradle config using a Java toolchain, Checkstyle, and JUnit Platform. Explain how tool versions should be selected and managed.
8. A test using `LocalDate.now()` only fails in CI near midnight. Analyze timezone/time dependency and propose how to make the test deterministic.
9. Design minimal metadata to compare two scans across a scanner upgrade.
10. Propose a review process for a PR touching only quality gate configuration files, including adding a suppression.

**Hint:** A good solution does not try to make every environment identical. It identifies **which check rules must share the same meaning, which differences are permitted, and how to detect when divergence exceeds design**.

## Key Takeaways

Quality gates are only trustworthy when **the same rules are applied and interpreted consistently** across relevant environments. Manage toolchains, rulesets, dependencies, scopes, and check tasks via versioned configuration; separate them from environment-specific endpoints, secrets, and data; record metadata for reproduction and comparison; and clearly handle fail, incomplete, and exception states. Local runs can execute fast check subsets, yet CI must enforce the agreed mandatory gate. **A green result is meaningful only when we know exactly what was checked, with which versions and configuration.**
