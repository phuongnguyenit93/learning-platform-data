# Selecting Rules by Quality Goals and Project Context

A Java static analysis tool can provide hundreds or thousands of rules: detecting `null` dereferences, dangerous data paths, resource leaks, misuse-prone APIs, hard-to-maintain code, naming conventions, and many other patterns. **Enabling everything does not equate to the best check**. A rule that is useful for an online payment service may have little value for a pure computation library; a rule that makes sense on application code can create noise when applied verbatim to test fixtures or tool-generated code.

Conversely, enabling only rules that rarely report issues to achieve `0 findings` is not a good quality policy either. What matters are the **goals to protect, the properties a rule actually checks, the ability to analyze with sufficient context, and the workflow for handling results**.

The lesson **"Selecting Rules by Quality Goals and Project Context"** belongs to the **Policies and Exceptions** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. Its content connects principles of Java source/bytecode, control flow, data flow, abstract interpretation, false positives, and report quality with how rule sets are organized in **IDE, build, and CI**. The lesson is product-agnostic; all rule IDs, policy configurations, and example numbers are explicitly marked as **illustrative**.

> **Core idea:** Choose a rule because it checks an identified risk or requirement, not simply because it is available in the analyzer. A good policy must be strict enough for critical bugs, clear enough to explain, practical enough to run regularly, and have a managed exception mechanism.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **quality goal**, **checked property**, **rule**, **rule profile**, **quality gate**, **finding**, **exception**, and **risk acceptance decision**.
2. Select rule groups based on **business characteristics, threat model, data, Java technology, code scope, and team operational capacity**.
3. Explain why two projects running the same analyzer may need **two different rule sets and thresholds**, while still preserving essential safety principles.
4. Design separate policies for **production, test, generated code, and libraries** without cutting off important data flows.
5. Read warnings to decide whether to **fix, verify, escalate priority, narrowly suppress, or request a time-bound waiver**.
6. Build a rollout plan from baseline to new-code enforcement in CI and measure noise, coverage, and runtime.
7. Clearly describe quality gate evidence: **what was checked** and **what has not been proven**.

## 2. Terms to Distinguish Before Writing a Policy

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Quality goal** | What must the system avoid or what standard must it meet? | Prevent users from reading another tenant's data |
| **Checked property** | What concrete statement can be examined? | Untrusted data does not enter SQL syntax via string concatenation |
| **Rule** | Which rule looks for signs/violations of the property? | A taint rule detecting source → SQL sink |
| **Rule profile** | Which rules and thresholds are active on a codebase? | Security profile for production services |
| **Finding** | Which specific warning was generated at which location/data path? | `CustomerRepository.java:42` has a source–sink path |
| **Severity** | How large is the potential impact if the finding is a real bug? | Risk of affecting customer data |
| **Confidence** | How strong is the evidence that the finding is a real bug according to the tool/assessment? | Clear taint path, but missing library model |
| **Priority** | Should the team handle/investigate this sooner or later? | Block release, investigate in sprint, backlog |
| **Quality gate** | What condition prevents a build or change from passing? | No new blocker issues within the mandatory scope |
| **Exception / waiver** | Why is a specific finding or requirement temporarily exempted? | Risk acceptance with owner, expiration, and compensating controls |

**Do not conflate layers.** A rule assigned severity `HIGH` does not automatically mean every finding from that rule is exploitable. Conversely, a `WARNING` style rule does not inherently carry security vulnerability meaning. Work prioritization is a decision based on **evidence and context**, not mechanically copying tool labels.

### 2.1. A Policy Is Not a Disconnected List of IDs

A rule set without explanation looks like:

```text
enable A001, A002, B017, C005
disable B018, C006
```

It does not state why rules were selected, which goals are protected, why a rule was disabled, or who is accountable when a risk is missed. A good policy should have a traceability chain:

```text
System goal
   -> Checkable property
   -> Rule and analysis model
   -> Code scope, profile, thresholds
   -> Finding evidence or coverage gap
   -> Decision: fix / verify / exception / add check
```

## 3. Why No Single Rule Set Fits Every Project

### 3.1. Different Business Goals

A string-manipulation library may prioritize **API contracts, nullability, deterministic results, and resources**. A payment collection system must care deeply about **transaction integrity, authorization, secrets, logging, and data flows into the database**. An application accepting user file uploads must pay special attention to **paths, file handling, resource exhaustion, and size limits**.

Choosing rules from a popular list without examining **actual assets and data paths** can miss the system's most critical issues.

### 3.2. Different Architectures and Execution Paths

| Context | Characteristics | Implications for Rule Selection |
| --- | --- | --- |
| Java backend receiving HTTP requests | Untrusted input sources and DB, log, HTTP, file sinks | Prioritize taint/security, validation, resource, and authorization review |
| Public SDK library | Callers outside the author's control; API/contract matters | Prioritize pre/postconditions, nullability, exceptions, compatibility, API misuse |
| File-processing batch job | Long I/O flows, much state, and many resources | Prioritize cleanup, exception paths, path handling, malformed data |
| Multithreaded system | Shared mutable state, executors, locks | Prioritize concurrency rules, while watching Java Memory Model limits |
| Numerical/algorithmic code | Invariants and boundary conditions | Prioritize overflow, division, indexing, invariants, symbolic/path analysis |
| Application with many generated classes | Not all runtime code is hand-written | Keep dataflow through generated code; style findings on generated output may be disabled |
| Multi-module monorepo | Different owners, classpaths, pipelines | Create profiles by module type, not just by folder or package name |

### 3.3. Codebase Maturity and Operational Budget

A greenfield project can establish strict blocking from the start. A legacy project with thousands of backlogged findings may need a **baseline and new-issue policy** for gradual rollout, rather than blocking every commit for months.

That is a way of **rolling out policy**, not permission to ignore all existing bugs. High-risk legacy issues still need triage, owners, and dedicated remediation plans.

### 3.4. Tools Have Real Limitations

A rule requiring call graphs, heap/alias analysis, library models, or path sensitivity can consume extra CPU/RAM and still lack coverage for reflection, native calls, concurrency, or runtime configuration. If the analyzer cannot understand the code being checked, **enabling the rule** does not mean evidence for the goal has been achieved.

## 4. First Step: Identify Goals and Threats

Start with these questions:

1. **What assets** does the system protect: personal data, money, credentials, service availability, business correctness, response time?
2. **Who can control inputs**: public users, partner services, employees, uploaded files, message queues?
3. Where are the **trust boundaries**: HTTP controllers, auth sessions, databases, filesystems, shells, logs, queues, external APIs?
4. Which **harmful behaviors** are priorities: injection, BOLA/IDOR, data loss, service hang, NPE, resource leak, race condition?
5. Are there **organizational standards or policies** requiring specific evidence?
6. How fast must scan results arrive so IDE/PR/CI feedback loops are not broken?

### 4.1. Goal → Property → Evidence Matrix

| System Goal | Property Static Analysis Can Support | Other Evidence Still Needed |
| --- | --- | --- |
| No SQL injection | Source flows not becoming SQL syntax at unsafe sinks | Dynamic query review, injection testing, DB privileges |
| Only resource owners can access | Identity data flow and policy checks at entry points, if suitable rules exist | Authorization tests, tenant isolation review, policy |
| No NPE in main processing paths | Nullability/dataflow at dereferences | Input tests, API contracts, runtime observability |
| I/O resources are closed | Resource state across normal/exception paths | I/O error testing, connection/handle observation |
| No secrets leaked to logs | Secret-to-log flows | Logging config, redaction pipeline, log access controls |
| No severe deadlocks | Certain lock-order/concurrency patterns | Concurrency tests, runtime thread dumps, synchronization design |
| Maintainable code | Complexity, duplication, API usage, naming | Architecture review, test readability, ownership |
| Application uses managed dependencies | Inventory/version rules and complementary SCA tools | Advisory triage, SBOM, runtime dependency verification |

**Important note:** A SAST SQL injection rule does **not** prove authorization; a nullability rule does **not** prove business correctness. A rule list can support many goals, but it is not equivalent to a full system specification.

## 5. An Explainable Rule Selection Method

Instead of deciding by rule name, build a profile for **each risk group and representative rule**:

```text
Rule candidate:
  Rule ID / rule version:      ...
  Intended property:          ...
  Business/security goal:     ...
  Applicable code:            ...
  Expected evidence:          AST pattern / CFG / taint / summary / ...
  Required models:            ...
  Severity / impact:          ...
  Confidence / FP history:    ...
  Runtime / resource cost:    ...
  Ownership / remediation:    ...
  Proposed enforcement:       blocker / warning / observation
  Exceptions allowed:         conditions and review process
```

### 5.1. Filtering Step Before Ranking

A rule is a good candidate when:

- **Goal-aligned**: the property it checks relates to a chosen risk or quality standard.
- **Applicable**: the technology, Java version, code type, and APIs are in scope.
- **Sufficiently informed**: required classpath, bytecode, sources/sinks, library models, generated code, or contracts are present.
- **Actionable**: code authors can understand the cause and fix or assess the risk.
- **Operationally viable**: runtime cost and noise are manageable, or there is a selective deep-scan approach.

An inapplicable rule (for example, a web API sink in a module with no web entry points) may not need to be enabled on that module. However, **"zero warnings in a trial run" does not prove a rule is inapplicable**; there may simply be no triggering scenario yet.

### 5.2. Multi-Criteria Evaluation, Not a Substitute for Mandatory Risk Checks

A team can use the following criteria for discussion:

| Criterion | Question |
| --- | --- |
| **Impact** | How severe is the consequence of a real bug of this pattern? |
| **Exposure** | Does the code accept external input, run in production, or handle sensitive assets? |
| **Evidence quality** | Does the rule typically provide traces, models, and a reasonable false-positive rate? |
| **Coverage** | Does the rule handle key paths, callees, and libraries? |
| **Actionability** | Is there a concrete fix direction and a clear owner? |
| **Cost** | What are the CPU, RAM, PR latency, and triage staffing costs? |
| **Existing controls** | Do other verifications already mitigate part of the risk? |

Dimensions can be scored 1–5 experimentally to set **pilot order**, but this is an illustrative internal scale, **not a standard security formula**. A low total score must never be used to disable a check mandated by legal policy or the threat model.

### 5.3. Hypothetical Evaluation Matrix Example

| Rule Group | Fit for Public API Service | Actionability | Relative Cost | Recommendation |
| --- | --- | --- | --- | --- |
| SQL injection dataflow | Very high | High when a source–sink trace exists | Medium to high | **Block verified new findings**, investigate unclear findings |
| Nullability at dereference | High | High | Low to medium | Block definite bugs, warn on possible cases |
| I/O resource leak | High | High | Medium | Block severe new leaks; review exceptional paths |
| Lock-order analysis | Depends on shared concurrency | Medium | Can be high | Enable in modules with concurrency and sufficient models |
| Private local naming convention | Depends on style guide | High but low impact | Low | IDE/PR warning or formatter |
| Test assertion policy | Outside production behavior | Valuable in tests | Low | Enable in a test-specific profile |

There is no recommendation to "enable these exact levels for every project." This is a **thinking template**: rules must be paired with goals and evidence sources.

## 6. Running Example: Selecting Rules for a Multi-Tenant Order Service

Suppose a Java service receives HTTP requests to query invoices; sensitive data includes amounts and buyer information. Goals include:

- Prevent user input from unexpectedly altering SQL syntax.
- Prevent users from reading another tenant's invoices.
- Handle nulls and JDBC resources safely.
- Avoid writing sensitive information to logs.

### 6.1. One Query with Two Different Types of Risk

An unsafe example, assuming it is called from an endpoint accepting client-supplied `invoiceId`:

```java
static void loadById(
        java.sql.Connection connection, String invoiceId)
        throws java.sql.SQLException {
    String sql =
            "SELECT id, tenant_id, total FROM invoices WHERE id = "
            + invoiceId;

    try (java.sql.Statement statement = connection.createStatement();
         java.sql.ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}
```

If `invoiceId` originates from an untrusted request and is concatenated into SQL, a **SQL injection** rule should treat this as a path worth investigating. Yet even after fixing injection, the system still needs to control **who can view which invoice**.

### 6.2. Bind Parameters Fix One Property, Not All of Security

```java
static void loadByIdBound(
        java.sql.Connection connection, long invoiceId)
        throws java.sql.SQLException {
    String sql =
            "SELECT id, tenant_id, total FROM invoices WHERE id = ?";

    try (java.sql.PreparedStatement ps =
            connection.prepareStatement(sql)) {
        ps.setLong(1, invoiceId);
        try (java.sql.ResultSet rows = ps.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Here `invoiceId` is bound to a **value position** in the SQL literal. Input is not injected as SQL syntax at that position, but the query still **does not check `tenant_id`**. If the calling layer lacks authorization, this can still be an object-level access control flaw (BOLA/IDOR).

**Rule-selection lesson:** You cannot "satisfy the authorization goal" merely by enabling more SQL injection rules.

### 6.3. Adding a Tenant Condition with a Trusted Premise

Assume `authenticatedTenantId` comes from a **verified authentication context**, not an arbitrary client query parameter:

```java
static void loadForTenant(
        java.sql.Connection connection,
        long invoiceId,
        long authenticatedTenantId) throws java.sql.SQLException {
    String sql = """
            SELECT id, tenant_id, total
            FROM invoices
            WHERE id = ? AND tenant_id = ?
            """;
    try (java.sql.PreparedStatement ps =
            connection.prepareStatement(sql)) {
        ps.setLong(1, invoiceId);
        ps.setLong(2, authenticatedTenantId);
        try (java.sql.ResultSet rows = ps.executeQuery()) {
            while (rows.next()) {
                // Process data according to the caller's contract.
                consumeInvoice(rows.getLong("id"));
            }
        }
    }
}
```

The example uses Java text blocks (Java 15+) and assumes a suitable `consumeInvoice` method exists. Having `tenant_id = ?` **supports** the access constraint; you still must verify the origin of `authenticatedTenantId`, other endpoints, caches, DB permissions, and consistency of the authorization policy.

### 6.4. Requirements and Candidate Rules Matrix

| Goal | Useful Rule or Analysis | Responsibility That Must Not Be Offloaded Entirely to Rules |
| --- | --- | --- |
| Prevent SQL injection | Taint source → SQL syntax sink; API misuse | Query design, bind parameters, dynamic query testing |
| Enforce tenant access | Custom authorization rule if modelable, access-control checks | Threat model, cross-tenant tests, policy review |
| No NPE on missing records | Nullability, Optional/contract rules | `not-found` contract, HTTP status, business logic |
| Close JDBC resources | Resource protocol/close rules | Transaction ownership, exception behavior |
| No PII leaked in logs | Secret/PII-to-log taint rules | Logging config, masking policy, log access permissions |

### 6.5. Remediation Should Not Be Decided by Rule Name Alone

If a finding says "possible null dereference" at `record.getName().length()`, the fix depends on the contract: whether the record can be absent, whether the getter allows null, and what business behavior is required when the name is missing. Blindly replacing every null with `""` can mask data bugs.

If a finding says "SQL injection", you should not just call `strip()` or `toLowerCase()` and still concatenate strings. Those two transformations do not create a safe boundary for SQL syntax. Use bind parameters in value positions, or properly designed syntax-context handling.

## 7. Selecting Java Correctness Rules: Is It Actually Checkable?

### 7.1. Nullability and API Contracts

```java
static int displayLength(String raw) {
    String name = java.util.Objects.requireNonNullElse(raw, "guest");
    return name.length();
}
```

The contract of `Objects.requireNonNullElse` guarantees a non-null result on normal completion when the fallback literal `"guest"` is non-null. A nullability rule lacking a library model may report a false positive at `length()`.

**Appropriate policy:** Prioritize critical NPE rules **while** ensuring the analyzer has the classpath/JDK models and an FP verification workflow. Do not disable all nullability rules just because one FP pattern recurs.

### 7.2. Do Not Ignore Effects of Unknown Methods

```java
final class Box {
    String label;
}

interface BoxUpdater {
    void update(Box box);
}

static int readAfterUpdate(Box box, BoxUpdater updater) {
    java.util.Objects.requireNonNull(box);
    java.util.Objects.requireNonNull(box.label);
    updater.update(box);
    return box.label.length();
}
```

If an implementation of `update` sets `box.label = null`, the last line throws an NPE. An analyzer missing the implementation that assumes callees do not write to the heap can **miss it**. If the analyzer conservatively assumes any implementation may write, it may over-report in a project where actual updaters never mutate `label`.

**Implication for rule selection:** Evaluate **call graph/alias/heap models** and verification cost, not just enabling a rule named "possible NPE." A policy may require investigating unknown calls in critical data regions.

### 7.3. Safety Rules Differ from Style Rules

```java
static int average(int total, int count) {
    return total / count;
}
```

If `count == 0`, integer division throws `ArithmeticException`. This is a concrete runtime-checkable property; it may relate to input validation.

Meanwhile, a rule like "variable names should be at least three characters long" mainly serves maintainability conventions. The two findings should not be put under the same criterion of "every warning is a critical production bug."

## 8. Selecting Rules by Code Area: Application, Test, Generated, Libraries

The scanned scope determines how useful a rule set is.

| Code Area | Application Direction | Warnings / Limits to Watch |
| --- | --- | --- |
| **Production application code** | Prioritize security, correctness, resource, and key maintainability rules | Needs sufficient entry points and dependency models |
| **Test code** | Enable runtime bugs, leaked secrets, resource issues; add test-specific rules | Bad-input fixtures may be intentionally crafted for testing |
| **Generated code** | Keep flow analysis through runtime code; policy may suppress style/naming noise | Do not confuse "suppress style reports" with "skip body/effects analysis" |
| **Third-party/JDK code** | Use signatures, bytecode, API contracts, summaries, and complementary SCA | Being on the classpath does not mean the whole library is a direct target |
| **Build scripts/config** | Need appropriate tools/layers for secrets, dependencies, and config | Java source-only analyzers do not cover all config files |

### 8.1. A Single Shared Profile for All Source Sets Can Cause Noise

A test may intentionally do:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;

final class ParserTest {
    @Test
    void rejectsInvalidCount() {
        assertThrows(IllegalArgumentException.class,
                () -> parsePositive("-1"));
    }
}
```

A coarse rule flagging every call passing `"-1"` to a parser as "invalid input" may not fit **error-path tests**. Yet tests can also contain accidental NPEs or resource leaks, so **do not disable all correctness rules for tests**.

### 8.2. Generated Code Should Be Treated as Part of Runtime When Needed

If a generated mapper copies `record.name` to `view.name`, a taint or nullability analysis must know that relation when checking a service calling the mapper. You may suppress thousands of naming warnings in generated output, but dropping **propagation through the mapper** altogether can create false negatives in application code.

### 8.3. Third-Party Libraries Are Not Covered by SAST Alone

Assessing known dependency vulnerabilities and licenses typically requires **Software Composition Analysis (SCA)**. SAST inspects code/flow properties; SCA inventories components and versions and matches them against advisories/policies.

**The two checks complement each other.** Having no SAST SQL injection finding does not prove dependencies have no advisories, and a clean SCA report does not prove business code is bug-free.

## 9. Policy Enforcement Levels: Not Just On or Off

A policy can categorize rules by **how results are used**, not just a checkbox.

| Level | Meaning | Example |
| --- | --- | --- |
| **Blocker** | Policy violation requiring resolution/waiver before merge/release | Newly verified security bug, or definite runtime bug in critical code |
| **Review required** | Needs an accountable person to verify and decide | Possible security taint through a library lacking a clear model |
| **Warning / advisory** | Shown to improve quality, non-blocking | Complexity, style, certain maintainability warnings |
| **Observation / baseline** | Recorded and trended before enforcing a gate | New rules piloted on a legacy codebase |
| **Disabled by rationale** | Not enabled in a defined scope, with justification | Test-only rule not applied to production classes |

These level names are **illustrative organizational policy labels**. An analyzer or CI system may use different severity fields, fail thresholds, and workflows; configure according to the actual tool's mechanisms.

### 9.1. Severity, Confidence, and Team Priority Are Independent Axes

A finding with **high severity** but missing a library model may need **urgent investigation**, not an automatic conclusion of a confirmed violation. A **high-confidence** NPE in a rarely used test fixture may have **lower priority** than a production payment bug.

Keep separate:

```text
source severity       : from analyzer/rule
source confidence     : if available
analysis evidence     : path/source/sink/unknown calls
team priority         : decision after triage
policy action         : block / review / observe / waive
```

**Do not directly equate** SpotBugs rank, PMD priority, CodeQL precision, or SARIF level onto the same scale without versioned definitions. Any conversion should preserve source metadata and document mapping rules.

## 10. How False Positives, False Negatives, and Coverage Affect Rule Selection

A useful rule does not necessarily have `0 false positives`. Conservative analysis may **over-report** due to state/alias merging, whereas reducing warnings by dropping unknown paths can create **false negatives**.

### 10.1. Example FP Due to Lost Branch Correlation

```java
static int safeIfEnabled(boolean enabled) {
    String value = null;
    if (enabled) {
        value = "ready";
    }
    if (enabled) {
        return value.length();
    }
    return 0;
}
```

Under the semantics of this snippet, there is no NPE from `value` being null at `length()`: if the second branch is entered, `enabled == true` and the first branch assigned `"ready"`. A flow-sensitive analyzer that loses correlation may over-report.

**Right policy:** Investigate/improve the rule or prove the FP and narrowly suppress it. Do not drop all nullability warnings project-wide because of this.

### 10.2. Example FN Due to Missing Model

```java
static String normalize(String input) {
    return input == null ? "" : input.strip();
}
```

If a tool treats `strip` as a general SQL sanitizer, it may clear the taint label of data that still depends on input. When the output is concatenated into SQL text, the rule may **miss the injection**. The fault lies in the transformation/sink model, not because "no rule warning" proves the string safe.

### 10.3. Coverage Must Be Read Independently of Finding Count

| Situation | What May Happen | Governance Action |
| --- | --- | --- |
| Target fully scanned, good models | Solid basis to review findings and check quality gate | Maintain regression tests and measure quality |
| Missing classpath / unresolved call | Incomplete interprocedural paths, FP/FN | Fix build inputs/models before trusting the gate |
| Excluded generated classes | Lost flows through runtime implementations | Review exclusion scope and add summaries |
| Timeout / path cutoff | Portion of paths unchecked | Record `UNKNOWN`/partial, set dedicated policy |
| Rule disabled due to too many findings | Corresponding risk is no longer monitored | Review reason, noise-reduction options, re-enable plan |

**Zero warnings** after cutting out part of the code does not prove safety. Record targets, entry points, models, tool version, and unanalyzed portions.

## 11. Exception Policy: When, Why, and Who Approves?

In real projects, not every finding can be fixed immediately. However, **an exception is not an indefinite "hide problem" button**. Every exception needs a type, scope, evidence, owner, and review mechanism.

### 11.1. Distinguish Four Cases

| Case | Nature | Right Decision |
| --- | --- | --- |
| **Verified false positive** | No real bug path for the reported property | Fix model/rule if possible; narrow suppression with evidence |
| **Real risk temporarily accepted** | Bug/risk may exist, deferred for an approved reason | **Risk acceptance/waiver**, with owner and expiration |
| **Rule not applicable** | Code type/architecture outside the rule's target | Disable on defined scope, with rationale and review |
| **Unverified** | Missing code, data, model, or timeout | Do not label FP or silently accept risk; investigate |

A warning simply not being immediately reproducible is **not enough** to call it a false positive. A proven FP also does **not automatically make the rule useless project-wide**.

### 11.2. Exclusion vs. Suppression vs. Waiver

- **Exclusion:** Keeping a code area or file type out of the direct scope of a check.
- **Disable rule:** Not running/applying a set of detection conditions in a profile.
- **Suppression:** Hiding a finding/warning type within a specific scope (file, line, method, or fingerprint level depending on the tool).
- **Risk waiver:** Agreeing not to remediate a specific risk within an approved timeframe/conditions.
- **Baseline:** Recording findings that existed before a new policy took effect; **does not automatically mean accepting every risk**.

The question to ask for every mechanism: **"Are critical data paths still being checked?"** An exclusion on a generated mapper might only hide style warnings or might cut off an entire taint path; those two impacts are completely different.

### 11.3. Minimum Information for an Exception

```text
exception ID
source tool + version + rule ID
finding fingerprint / path / module / line or symbol
exception kind: FP / risk acceptance / non-applicable
technical justification with evidence
business/security impact and compensating controls
owner and independent approver where required
created date, expiry/review date
linked ticket or documentation
conditions that invalidate the exception
```

An exception **without an expiration date and an owner** easily becomes a long-term governance loophole. For severe security risks, policy may require an approver distinct from the exception creator and compensating controls before merge.

### 11.4. Illustrative Exception Manifest Template

The following YAML is a **conceptual model**, not valid configuration syntax for SonarQube, SpotBugs, PMD, or any specific analyzer:

```yaml
exceptions:
  - id: "EX-2026-014"
    rule: "EXAMPLE.NULL_DEREFERENCE"
    module: "billing-service"
    findingFingerprint: "<stable-fingerprint>"
    kind: "false-positive"
    justification: >
      Path to dereference requires enabled=true;
      preceding branch assigns a non-null literal.
    evidence: "review-ticket/ABC-123"
    owner: "billing-team"
    approvedBy: "code-quality-reviewer"
    reviewBy: "2027-01-31"
    invalidateOn:
      - "changes to the guarded method"
      - "change to analyzer/library model"
```

The values in the manifest are **hypothetical data** illustrating traceability requirements, not an actual created or approved exception.

### 11.5. In-Source Java Suppression: Must Check Tool Support

`@SuppressWarnings` is a Java annotation mechanism understood by the compiler and **some** tools, but keys, application levels, and whether a tool honors it **vary**.

Illustrative idea example:

```java
@SuppressWarnings("example-rule-key")
static void legacyMethod() {
    // Example of annotation placement only; rule key must match the real tool.
}
```

**Do not copy** `"example-rule-key"` as a real suppression key. When choosing a real suppression, use the ID and mechanism supported by the running analyzer, record the rationale in review/ticket, and keep the scope as narrow as possible. A package-level suppression for all security warnings is a high-risk decision.

## 12. Designing a Quality Gate: Strict Yet Enforceable

A quality gate is only meaningful when it clearly states **conditions and scope**. It is not proof that the system has "no remaining bugs."

### 12.1. New-Code Gate and Legacy Backlog

In a codebase with heavy technical debt, a practical approach:

1. **Snapshot a baseline** of existing findings on a fixed revision.
2. **Block new issues** in mandatory risk categories on changed code areas and related paths.
3. **Track the legacy backlog** separately, triage by risk, and plan gradual reduction.
4. **Run periodic deep scans** across whole modules to catch interprocedural effects that diff-only scans may miss.
5. **Re-baseline** when upgrading analyzers/rule packs, changing classpaths, or updating policies.

Do not treat every finding in the baseline as "accepted risk"; a baseline is merely a **before/after boundary marker**. High-impact legacy issues may still need to block releases according to policy.

### 12.2. Illustrative Gate Conditions Example

```text
Gate PASS if:
  required scan tasks completed
  AND required application/generated paths are covered
  AND unresolved-class/timeout budget is within approved policy
  AND no new confirmed critical security issue exists
  AND every new high-impact uncertain issue has required review
  AND all active waivers are valid and in scope
```

This is a **policy model**, not a configuration file for a CI product. Some conditions require data from an issue tracker or review workflow, not just a scanner exit code.

### 12.3. Distinguishing Scan Status from Risk Status

| Status | Meaning | Considered "Safe"? |
| --- | --- | --- |
| Scan completed, `0 findings` | No findings under the rules and scope that ran | **No**; issues outside scope may still exist |
| Scan completed, gate PASS | Policy conditions satisfied | **No**; this is a process-based acceptance |
| Scan partial, timeout | Portion unanalyzed | No; must report partial/unknown |
| Rule suppressed | A finding hidden/non-blocking by mechanism | Does not prove the error condition is impossible |
| Finding confirmed FP | Evidence that the reported error path does not exist under the model | **Narrow** conclusion for that finding |
| Finding waived | Risk remains temporarily accepted | No; needs owner and expiration |

### 12.4. Combining Multiple Tools

A project might use Checkstyle for conventions, PMD for code structure/rules, SpotBugs for bytecode bug patterns, a SAST/taint engine for security data paths, and SCA for dependencies.

However, **do not claim these products share the same semantics for severity, priority, or rank**. A combined gate must record **rule ID, tool/version, profile, and evidence** with transparent policy mappings; do not block based on an ungrounded numerical comparison across tools.

## 13. Profiles by Operational Layer: IDE, Build, CI, Deep Scan

| Execution Place | Goal | Suggested Rule Split |
| --- | --- | --- |
| **IDE** | Fast feedback, easy immediate fixes | Local/lightweight rules, nullability, API misuse, appropriate style |
| **Local build** | Consistent checks before push | Key correctness, resource, maintainability with full classpath |
| **Pull-request CI** | Keep critical new bugs out of main | New-code security/correctness, triage new findings, policy waivers |
| **Mainline/nightly** | Deep coverage across modules and interprocedural paths | Taint, path/context-sensitive analysis with higher budget |
| **Release audit** | Reconcile versions, scope, and risks before release | Full scan, dependency inventory, waiver review, evidence archive |

This is a split **by feedback goal**, not necessarily five separate tools or five pipelines. One analyzer may support multiple profiles; others only provide certain modes. Decide based on actual capability and operational cost.

### 13.1. Do Not Drop Important Models Just for Speed

In PR mode, you may choose to display only new findings on application code, but if a modified file calls a generated mapper or library, **analysis still needs the callee's model**. Stripping all dependencies to run faster can reduce finding counts while worsening coverage.

### 13.2. A Build Command Does Not Guarantee Scanners Ran

`mvn verify` and `gradlew check` only run configured plugins and tasks. When designing a policy:

- Verify plugins/tasks actually execute in CI.
- Check Java/JDK targets, source sets, test/production classpaths, and generated classes.
- Save logs when resolution fails, scans are skipped, or timeouts occur.
- Compare generation/compilation order against when the analyzer reads source/bytecode.

**A green build does not mean a security audit is complete.**

## 14. Policy-as-Code: What Can Be Automated?

A policy representation should store **goals, scope, rule groups, enforcement levels, and exceptions**. The following YAML example is for **design illustration**, not syntax for any specific tool:

```yaml
policy:
  id: "java-service-quality"
  version: "1.0"
  goals:
    - "prevent injection at SQL syntax sinks"
    - "reduce actionable null dereference findings"
    - "protect resource lifecycle"
  profiles:
    production:
      targets: ["main application", "runtime-generated classes"]
      contexts: ["runtime dependencies", "library summaries"]
      enforcement:
        - group: "security-taint"
          mode: "block confirmed new critical, review uncertain"
        - group: "nullability"
          mode: "block definite, review possible"
        - group: "resource-protocol"
          mode: "review and fix leaks"
    tests:
      targets: ["test source/classes"]
      enforcement:
        - group: "test-quality"
          mode: "warning"
        - group: "secret-disclosure"
          mode: "review"
    generated:
      styleReporting: "excluded with rationale"
      dataflowContext: "required"
  exceptions:
    requireOwner: true
    requireJustification: true
    requireReviewDate: true
  requiredEvidence:
    - "tool and rule versions"
    - "scope, classpath, and skipped paths"
    - "rule findings with trace where available"
```

**Limits of policy-as-code:** Machines can enforce conditions with explicit data; machines **cannot prove** a finding is an FP just because a user enters a `false-positive` label, nor replace an authorized human in risk acceptance. The `mode` fields above must be translated into concrete configurations for each analyzer and CI workflow.

### 14.1. Policy Versioning and Review

When changing a profile:

1. Create a controlled change and state the **goal-based rationale**.
2. Record rule IDs/versions, scope, thresholds, and old-to-new mappings.
3. Test-run on the same application revision with before/after configurations.
4. Compare findings **by location/trace**, not just total count.
5. Check false positives removed and true positives still detected.
6. Review impact with maintenance/security teams depending on rule type.
7. Record effective date and rollback mechanism if a new model causes heavy noise.

This is **change governance for checks**, not just updating a list of checkboxes.

## 15. Measuring Policy Quality: Are Fewer Warnings Better?

A policy can look good because it has few findings while missing many bug classes. Measure at least four groups:

### 15.1. Detection Effectiveness

If a verified bug set exists:

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

`TP` is true positives, `FP` is false positives, and `FN` is real bugs not reported. **Recall cannot be computed from the findings list alone**, because missed bugs in the evaluation set must be known. Precision from an unrepresentative sample cannot be extrapolated unconditionally to the whole project either.

### 15.2. Actionability

- How many findings have clear owners?
- How many findings are verified within the policy SLA?
- How many findings are fixed at the root cause vs. merely suppressed?
- How many exceptions are overdue or lack justification?
- Which rule groups generate repetitive low-value warnings?

A rule with many FPs that catches a very severe risk may still be worth keeping in **review required** mode rather than disabling.

### 15.3. Cost and Developer Experience

Measure PR/mainline scan time, peak RAM, cache hits, methods analyzed, solver timeouts, failed scan count, and reviewer time needed to verify warnings.

If a path-sensitive rule slows CI down too much, you can:

- Move deep scans to nightly/release.
- Use demand-driven analysis or selective refinement.
- Improve model precision to prune spurious call targets/paths.
- Run only on modules relevant to the threat model.

**Reducing analysis depth can increase false negatives** if fallback mechanisms are not conservative or scope is dropped. Document the trade-off explicitly.

### 15.4. Coverage and Reproducibility

| Metric | What to Observe |
| --- | --- |
| Targets | Are the required source sets/modules/classes covered? |
| Dependencies | Do JARs and library summaries match runtime versions? |
| Exceptions | Are exceptional paths and required cleanups considered? |
| Dynamic dispatch | Are implementations via frameworks/proxies possibly missed? |
| Timeouts | How many parts/paths remain inconclusive? |
| Suppressions | How many exceptions have owners, reasons, and review dates? |
| Tool version | Can the run be reproduced with the same JDK, analyzer, and profile? |

A scan reporting `0 critical findings` while skipping the payment module due to a broken classpath **fails** the coverage goal for the payment service.

## 16. Three Common Policy Decision Scenarios

### 16.1. New Project, Small Codebase

**Context:** New Java API, personal data, team can refactor quickly.

**Policy direction:** Establish core security/correctness rules and a new-code gate from day one; require evidence for suppressions; test null, SQL, and resource paths. Style/maintainability can be enabled at sensible levels since technical debt is low.

**Mistake to avoid:** Treating `0 alerts` as a guarantee that authorization, secret handling, or runtime configuration are all correct.

### 16.2. Legacy Project with Large Finding Backlog

**Context:** 2,000 findings on initial analyzer rollout; CI cannot block every commit.

**Policy direction:** Triage existing high-impact findings; create a versioned baseline for the remainder; enforce a new-code gate; pick a few rules with good true-positive rates to roll out first; burn down debt by owner/milestone.

**Mistake to avoid:** "Accept all" for all 2,000 findings without reviewing severe risks; or disabling rules to bring the chart back to 0.

### 16.3. System with Heavy Generated Code and Libraries

**Context:** Java client generated from OpenAPI, annotation-processor mappers, many runtime dependencies.

**Policy direction:** Separate **reporting target** from **analysis context**; reduce style noise on generated sources if appropriate, but properly model null/taint propagation through generated implementations and libraries. Manage dependencies with complementary SCA.

**Mistake to avoid:** Excluding all generated/runtime library behavior from analysis for speed, then using the green result as proof of safety.

## 17. Policy and Exception Operations Workflow

```mermaid
flowchart TD
    A["Quality goals + threat model"] --> B["Select rules, scope, profile, and rule versions"]
    B --> C["Pilot on code with known true/false issues"]
    C --> D{"Evidence sufficient and noise acceptable?"}
    D -->|"No"| E["Refine models, scope, enforcement levels"]
    E --> C
    D -->|"Yes"| F["Run IDE / Build / CI per policy"]
    F --> G{"Finding / unknown / incomplete scan?"}
    G -->|"No"| H["Record results for scanned scope"]
    G -->|"Yes"| I["Triage: impact + evidence + reachability"]
    I --> J{"Conclusion?"}
    J -->|"Real bug"| K["Fix + regression test"]
    J -->|"Proven FP"| L["Fix rule/model or narrow suppress"]
    J -->|"Temporarily accepted risk"| M["Waiver with owner + expiry + approval"]
    J -->|"Unknown"| N["Investigate / add model / rescan"]
    K --> O["Review metrics, baseline, and policy"]
    L --> O
    M --> O
    N --> O
    H --> O
    O --> B
```

### 17.1. Who Is Accountable?

| Role | Suggested Responsibilities |
| --- | --- |
| **Development team** | Fix code, write regression tests, verify error paths, maintain ownership |
| **Tech lead/maintainer** | Choose applicable rule profiles, review FPs, and oversee module architecture |
| **Security reviewer** | Evaluate threat models, security findings, compensating controls, critical waivers |
| **Build/CI owner** | Ensure scanners cover required scope, versions, and reporting data |
| **Risk owner** | Approve temporary risks if policy allows; review before expiration |

In a small organization one person may hold multiple roles, but for sensitive waivers avoid letting the risk creator self-approve indefinitely if policy calls for independent oversight.

## 18. Scenario Exercises and Solutions

### Exercise 1. Choosing Rules from Goals

A public Java service lets users submit product search queries and has a database, file export, and logging.

**Question:** Pick three priority check groups and explain via data paths.

**Answer:** Prioritize (1) source → SQL sink/SQL injection and bind parameter usage; (2) input source → file path/export/resource handling, including validation, traversal, and close; (3) secret/PII → logs and responses. Nullability and I/O cleanup are also important. Specific APIs, threat model, and scope must be defined; do not assume these three groups cover every risk.

### Exercise 2. SQL Injection and Authorization

A repository migrated from concatenated `Statement` to `PreparedStatement` with placeholders, but only queries `WHERE id = ?` for multi-tenant data.

**Question:** Is passing the SQL injection rule enough to declare the API secure?

**Answer:** No. Value binding separates data from SQL syntax, but does not ensure only authorized users read the right tenant. Authorization review/tests and a trusted identity source are needed. Authorization is a different goal from SQL injection.

### Exercise 3. Selecting Rules on Test Code

An `assertThrows` test intentionally calls the parser with `"-1"` to prove invalid input is rejected. A rule warns "never pass negative numbers."

**Question:** Should all rules on `src/test/java` be disabled?

**Answer:** No. Only the rule/policy ill-suited to bad-input testing needs a tailored profile or justified suppression; tests can still contain resource leaks, secret leaks, or real NPEs. Define a test-specific rule profile and preserve the right goals.

### Exercise 4. A False Positive Due to Lost Correlation

```java
static int length(boolean ok) {
    String value = null;
    if (ok) value = "x";
    if (ok) return value.length();
    return 0;
}
```

**Question:** Is the NPE warning at `value.length()` definitive proof of a bug? How should it be handled?

**Answer:** No. Reaching `length()` implies `ok == true`, so the earlier branch assigned a non-null string; the warning may be an FP from lost correlation. Verify the path, update the analyzer/model, or suppress **that exact finding** with evidence; do not disable all nullability rules.

### Exercise 5. Real Risk Not Yet Fixable

An error-handling path sends PII to production logs. Fixing it requires changing the logging library and testing. The team wants to ship a release in one week.

**Question:** Is this a false positive or a waiver? What is needed?

**Answer:** This is a **real risk**, not an FP. If the organization allows temporary acceptance, it needs a waiver with an owner, appropriate approver, remediation/review deadline, impact assessment, compensating controls such as restricting log access, and ticket tracking. Do not label it FP just to make the quality gate green.

### Exercise 6. Baseline of 1,500 Findings

A legacy codebase enables a new rule set and gets 1,500 findings. A developer suggests turning off the entire scanner so PRs are not blocked.

**Question:** What is a better rollout plan?

**Answer:** Create a versioned baseline, triage high-impact legacy bugs, enforce gates on new issues and critical bugs, track backlog by owner, and pick reliable rules to roll out first. Do not turn the baseline into accepted risk, and do not chase `0 findings` as a goal instead of reducing risk.

### Exercise 7. Generated Mapper

A generated mapper copies a nullable field from a request DTO to a domain object. The scanner excludes all generated classes and reports no taint.

**Question:** Which policy needs fixing?

**Answer:** Distinguish **not reporting style warnings in generated code** from **keeping generated implementations/summaries as dataflow context**. Ensure flows through the mapper are still modeled; otherwise production code may suffer FNs.

### Exercise 8. Priority and Severity

Finding A: a dead store in a test, rated high by the tool under a profile. Finding B: an NPE path with reproducible input affecting checkout, rated medium by the tool.

**Question:** Must A be fixed first just because its severity is higher?

**Answer:** No. Team priority considers real impact, reachability, evidence, and operations. B can be fixed first; keep source severity separate from ticket priority rather than altering original tool metadata to reflect the decision.

### Exercise 9. Scanning with Missing Classpath

CI finishes and reports `0 security findings`, yet logs show many unresolved external calls and a skipped payment module.

**Question:** Can the release pass if policy requires full scanning of the payment module?

**Answer:** Not under that policy. The scanner failed the coverage/completeness condition despite reporting 0 issues. Restore the classpath/module and rerun, or record an incomplete status and handle via formal approval mechanisms.

### Exercise 10. Overly Broad Exception

A developer adds a package-level suppression to hide one nullability warning confirmed as an FP in a single method.

**Question:** Why is this dangerous?

**Answer:** It can hide many real NPE findings in that package later. Suppress narrowly by rule/finding/method with rationale, owner, and review date; ideally fix the model/algorithm when possible.

### Exercise 11. Evaluating a Rule with Metrics

A team verifies 50 findings of a rule: 35 true, 15 false. There is no set of missed bugs.

**Question:** Compute sample precision and state what is missing.

**Answer:** Precision on the 50 findings is `35/(35+15)=70%`. Recall cannot be computed because `FN` is unknown; if the sample is unrepresentative, it cannot be generalized to the whole project either. Coverage, runtime, impact level, and triage cost are also needed.

### Exercise 12. Heavy Rule Slowing Down CI

Path-sensitive taint analysis exceeds the pull-request time budget but catches several important security paths.

**Question:** Are "disable completely" and "block PRs for a very long time" the only two options?

**Answer:** No. Run lightweight rules on PRs and deep scans on demand for high-risk modules, on mainline/nightly, or before release; use summaries/caches/refinement if supported by the analyzer; still document limits and ensure risk handling before release.

### Exercise 13. Green Quality Gate with Waiver

The gate PASSes because a security bug was waived, with 20 days remaining until the review date.

**Question:** Can we state "the application has no remaining vulnerabilities"?

**Answer:** No. Gate PASS means policy allowed release **with a valid waiver** within a defined scope. The risk still exists and requires tracking, an owner, compensating controls, and timely review.

### Exercise 14. Overly General Rule

A tool flags SQL injection on every `PreparedStatement.setString` call receiving request input, even when the SQL is fixed with placeholders.

**Question:** Should all SQL injection rules be disabled or should the model be fixed?

**Answer:** Investigate the sink/model first. For properly bound values, the claim "input is injected into SQL text" lacks evidence. Fix the rule/model or narrowly suppress the proven FP while keeping detection active for real SQL string concatenation.

### Exercise 15. Deciding Whether to Enable a New Rule

A rule detects potential race conditions, but the project is mostly an immutable data-processing library with no mutable shared state on known paths.

**Question:** Should every finding immediately be made a blocker?

**Answer:** Insufficient basis. Verify architecture, where mutable shared state exists, the rule's concurrency model, and pilot results. Enable in observation mode or scope to modules with concurrency, keeping essential concurrency checks where appropriate rather than blocking indiscriminately.

## 19. Checklist for Building an Auditable Policy

1. **Goals:** Which quality/security goals are protected, and which impacts are avoided?
2. **Threat model:** Which input sources, assets, trust boundaries, entry points, and sinks matter?
3. **Rule mapping:** Which rule actually checks which property? Are there gaps without rules?
4. **Applicability:** Which Java versions, frameworks, modules, and code types do the rules cover?
5. **Model quality:** Are classpath, summaries, heap/alias, call graph, and exception paths sufficient?
6. **Profile:** Are production, test, generated, and dependency code handled according to role?
7. **Severity/confidence:** Are impact and evidence distinguished rather than judged solely by color?
8. **Policy action:** Blocker, review, warning, observation, or disabled with rationale?
9. **Baseline:** How is legacy debt managed, with owners and risk-reduction plans?
10. **Exceptions:** Do waivers/suppressions have narrow scope, evidence, approvers, and review dates?
11. **CI completion:** Did scanner tasks actually run and finish? Any timeouts, skips, or unresolved classes?
12. **Metrics:** On what sample is precision measured? What are coverage, scan cost, and triage cost?
13. **Versioning:** Are tool, rule pack, JDK, dependencies, and profiles pinned/recorded?
14. **Review:** When code/models/rule versions change, are exceptions and mappings re-reviewed?
15. **Assurance:** Do reports state limits clearly, avoiding turning `PASS` into a promise of absolute safety?

## 20. Summary

1. Rule selection must start from **quality goals and project context**, not the number of rules available in a tool.
2. Maintain traceability: **goal → property → rule → evidence → decision**; no rule replaces a business specification or threat model.
3. Characteristics of **business domain, data, Java architecture, concurrency, generated code, dependencies, and CI budget** determine the right profile.
4. Categories like **security, correctness, resource, maintainability, and style** have different purposes and enforcement levels; do not lump every warning into one risk type.
5. A valuable rule with many FPs may need **model tuning or review mode**, not necessarily disabling; cutting noise by dropping coverage can create FNs.
6. A **baseline** helps roll out policy in legacy codebases, but **does not automatically accept every old bug**.
7. **Suppression for FP**, **waiver for real risk**, **exclusion for non-applicability**, and **unknown when evidence is insufficient** are distinct states.
8. Accountable exceptions must be **narrow and include evidence, owner, approver, and expiration**; code/model changes can invalidate old exceptions.
9. Quality gates must evaluate **findings, scan completeness, and scope**. `PASS` only means the policy was satisfied under recorded conditions.
10. Effective IDE/build/CI integration usually uses **tiered fast and deep analysis**, versions profiles as code, tests both TP and FP cases, and measures operational cost.

**Conclusion:** A trustworthy Java static analysis policy does not try to turn on the most rules or achieve a "zero warnings" screen at any cost. It selects the right **rules for the goals**, applies them to the right **scope and context**, interprets **evidence and limits** accurately, and manages **exceptions responsibly**. Doing so helps teams reduce real bugs without trading away false negatives for a clean appearance, and preserves check quality across IDE, build, and CI.
