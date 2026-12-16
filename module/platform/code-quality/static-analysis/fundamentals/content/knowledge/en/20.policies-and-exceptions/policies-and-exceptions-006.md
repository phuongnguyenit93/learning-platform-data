# Recording Rationale, Evidence, Owner, and Review Triggers

A development team may decide **not to fix** a Java static analysis warning immediately. That decision is not necessarily wrong: the warning might be a *false positive*, a style rule with a reasonable exception, or a temporarily approved risk. Problems arise when a team simply clicks **"Ignore"**, **"Won't fix"**, or disables a rule without recording *why*, *based on what*, *who is accountable*, and *when it must be re-evaluated*. Six months later, code, frameworks, and call paths change; the original rationale may no longer hold, yet the exception still masks warnings.

The lesson **"Recording Rationale, Evidence, Owner, and Review Triggers"** belongs to the **Policies and Exceptions** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It is a practical skill for using static analysis tools on Java source and bytecode to detect control-flow, data-flow, nullness, resource, API, and security issues, and then governing results across IDE, build, and CI.

**Core message:** a trustworthy exception is not merely "permission to ignore a warning." It is a **traceable decision record** tied to a **very specific scope**, containing **evidence and accountability**, along with **invalidation conditions**. That record must let others determine whether the exception remains valid or must be reopened when the system changes.

After this lesson, you can:

- Distinguish **evidenced false positive**, **accepted real violation**, **unverified finding**, **baseline**, and **suppression**.
- Record **rationale**, **evidence**, **owner**, **approver**, **scope**, **expiration**, and **review triggers** accurately for an exception.
- Explain why **event-based review conditions** matter alongside expiration dates.
- Apply these practices to Java examples: NPEs after guards, resource APIs with ownership transfer, SQL injection, and generated code violating conventions.
- Outline workflows to request, approve, revalidate, and revoke exceptions in CI without silently losing bug-detection capability.
- Distinguish a "green" warning report from a system whose risks are genuinely governed.

## 1. Why Do Exceptions Need Their Own Record?

Static analysis tools typically detect many different kinds of issues. A rule might:

- Spot a dereference that could receive `null`.
- Trace data from an HTTP request to a SQL statement.
- Recognize an `InputStream` left unclosed in a method.
- Warn on a field name breaking naming conventions.
- Report a method exceeding a complexity threshold.

All of these may appear as a "finding," which does not mean every finding is a confirmed runtime bug. The person responsible must **read the exact claim made by the rule** before deciding to fix, improve the analysis model, or request an exception.

If a finding is ignored without a record:

1. The next reviewer cannot tell whether it is a **false positive** or a **real risk**.
2. When callers are added or APIs change, the premise "the bug path is unreachable" can fail.
3. Upgrading the analyzer may fix the old false positive, yet the suppression continues hiding new warnings.
4. A dependency update may change annotation or sanitizer semantics without anyone re-checking.
5. CI reports may display "0 issues" even while critical violations persist.
6. The previous approver may have changed roles, leaving the decision ownerless.

**Exceptions must be managed like engineering decisions with a lifecycle**, not permanent notification-muting clicks.

## 2. Separate "Technical Conclusion" from "Handling Decision"

Before creating an exception, separate **two axes**:

| Axis | Question | Typical Values |
| --- | --- | --- |
| **Technical verdict** | Did the rule accurately detect a violation under its contract/scope? | `TRUE_POSITIVE`, `FALSE_POSITIVE`, `UNKNOWN`, or `NOT_APPLICABLE` when justified |
| **Disposition** | What does the team decide to do with the finding? | `FIX`, `MODEL_CORRECTION`, `ACCEPT_TEMPORARILY`, `SUPPRESS_WITH_EVIDENCE`, `INVESTIGATE` |

An **accepted true positive** is still a true positive. Switching its label to false positive just to make CI green corrupts metrics. Conversely, a proven false positive is not a "real risk accepted by the project."

An **unknown finding** lacks enough evidence to confirm or refute. Failing to reproduce the bug in tests or having seen no production incidents **is not enough** to turn unknown into false positive.

### Practical Decision Matrix

| Verdict | Interpretation | Appropriate Handling |
| --- | --- | --- |
| **TP — real bug, fixable** | Code or config violates the contract/property | Fix root cause; add regression tests; no long-term exception needed |
| **TP — cannot fix right away** | Violation persists; organization actively accepts risk within limits | Risk acceptance process, compensating controls, owner, approver, review date, remediation plan |
| **Proven FP** | Reported path cannot violate property within proven scope | Prefer fixing model/rule; if not yet possible, narrow suppression with proof |
| **Valid style/metric finding with exception** | Code violates active convention/threshold | Approved convention/design exception in exact scope |
| **Unknown** | Missing data, missing model, or timeout | Gather evidence; if a temporary operational decision is needed, do not misstate the verdict |
| **No longer applies under new policy** | Rule/config out of sync with current policy | Update rule or policy version; record the change rather than arbitrarily marking FP |

**Policy** is a broadly applied rule; **exception** is a decision not to apply the default handling to an identified case. Exceptions should never silently become the new project-wide policy.

## 3. Five Indispensable Fields in a Record

A minimum record can be summarized by five questions:

| Component | Must Answer | Good Example | Insufficient Example |
| --- | --- | --- | --- |
| **Reason** | Why not handle via the default rule? | "NPE warning at `length()` is wrong because `requireNonNull` blocks null before use" | "Tool is noisy" |
| **Evidence** | What can be re-verified? | CFG, contract, null/nonnull tests, analyzer version | "I think it's safe" |
| **Owner** | Who updates or revokes the exception? | Module-owning team and named role-holder | "Some team" |
| **Scope and duration** | Exactly which rule, location, and version are exempted? | One finding in one method, with review milestone | "Disable entire rule forever" |
| **Review triggers** | What change could invalidate the old reason? | Adding callers, changing guard/contract, upgrading tool, or expiry | "Will look when free" |

In practice, add **approver**, **verdict type**, **impact**, **mitigations**, **remediation plan**, **evidence links**, and **lifecycle status**. Yet these five pillars prevent exceptions from losing context.

A good record must be readable by **someone who was not in the original discussion**. If they have to ask the author "what does this exception mean?", the record is incomplete.

## 4. Writing the Reason: Explain Causes, Not Feelings

The **reason** should explain why the decision differs from the default policy. A concrete rationale often follows this structure:

```text
Because [rule property] is assessed as [verdict]
based on [condition/contract],
the team chooses [action] within [scope],
instead of [default action].
```

### Weak vs. Verifiable Reason Examples

| Weak Reason | Verifiable Reason |
| --- | --- |
| "False positive." | "NPE rule ignores normal postcondition of `Objects.requireNonNull`; local `name` is not reassigned before `length()`." |
| "Legacy code." | "Legacy API must keep field name for schema vX compatibility; renaming before migration breaks supported clients' binding." |
| "Already tested." | "Integration test Y hits endpoint with missing field and confirms validation blocks before sink; applies under profile Z." |
| "No risk." | "In deployment A, method is reachable only from guarded handler; all callers checked and no reflection/plugins under current config." |
| "Too costly to fix." | "Risk confirmed, migration requires client contract change; compensating control approved through release B." |

A "better" example is not automatically true: the exception creator must **actually verify** every stated condition. Never copy proof-sounding language into a record based on guesswork.

**Do not use "won't fix" as the sole reason.** That is a disposition, not an explanation of why.

## 5. Evidence: Must Match the Rule's Exact Claim

Good evidence addresses the **specific claim** made by the tool.

- Rule `possible-null-dereference` requires checking **the receiver value at the dereference line**.
- Rule `resource-leak` requires checking **ownership and resource-closing paths**.
- Rule `SQL-injection` requires checking **untrusted sources, propagation, sinks, and parameterization**.
- Rule `unreachable-code` requires checking **entrypoints, call graphs, framework callbacks, and reflection**.
- Rule `naming-convention` requires checking **active conventions and policy-allowed exceptions**.
- Rule `complexity-threshold` requires verifying **the tool's formula/version**, not claiming the metric is wrong just because the team finds the method readable.

### Evidence Hierarchy

| Evidence | Value | Limitations to Note |
| --- | --- | --- |
| **Java semantics + CFG reasoning** | Can prove a guard prevents an error path | Must cover all paths, exceptions, and effects between guard and sink |
| **Verified API contract** | Defines pre/postconditions and ownership | Contract may mismatch implementation or go unenforced |
| **Reproducing unit/integration test** | Confirms behavior on specific inputs/builds | Does not cover all inputs, concurrency, and deployments |
| **Analyzer trace/witness** | Explains the modeled path | Unreplayed SAT/witness is not observed runtime behavior |
| **Artifact/config snapshot** | Ties conclusions to actual versions | Another deployment may use different profiles/entrypoints |
| **Independent reasoned review** | Reduces missed assumptions | Opinion does not replace proof, tests, or contracts |
| **No errors seen in logs** | Observes workloads that occurred | Does not prove untriggered error paths do not exist |
| **"Running in production for years"** | Operational context | Does not prove the warning is wrong or risk stays low forever |

For a **false positive**, evidence should show **why the bug path cannot occur**, not merely "no incidents yet."

For an **accepted true positive**, evidence must acknowledge **the violation is real** and explain **exposure and compensating controls**. Never fabricate a fake "safety proof" for risk acceptance.

## 6. Java Nullness Pattern: Evidenced False-Positive Exception

Consider:

```java
import java.util.Objects;

final class DisplayNames {
    static int lengthOrFail(String name) {
        Objects.requireNonNull(name, "name");
        return name.length();
    }
}
```

Suppose the analyzer flags `possible-null-dereference` at `name.length()`. To conclude that specific finding is a false positive, argue:

1. If `name == null`, `Objects.requireNonNull` throws `NullPointerException` at the check itself.
2. If control reaches `name.length()`, the guard call completed normally, so `name != null`.
3. No reassignment to `name` or operation changes the local variable before dereferencing.
4. Thus **no NPE due to a null receiver occurs at `length()`** along the paths of this snippet.

Example record:

```yaml
finding_id: "EXAMPLE-NPE-014"
rule_id: "possible-null-dereference"
location: "DisplayNames.lengthOrFail: name.length()"
technical_verdict: "FALSE_POSITIVE"
disposition: "MODEL_CORRECTION_PLANNED"
reason: "Analyzer does not propagate the non-null postcondition of Objects.requireNonNull"
evidence:
  - "If name is null, guard throws before reaching length()"
  - "No reassignment of name between guard and length()"
owner: "team-maintaining-the-module"
scope: "Exact finding at the length() call"
review_triggers:
  - "Changes to the guard or dereference expression"
  - "Upgrade of analyzer or library models"
```

This is **illustrative metadata**, not configuration syntax for any specific engine. Real records must fill in exact versions, commits, links, and owners.

### Which Conclusion Must Not Be Drawn?

Do not write "`lengthOrFail` never throws NPE": when a caller passes `null`, NPE still occurs **at the guard**. What was proven is solely **no NPE at the flagged line due to a null receiver**. Scope of the conclusion is part of the evidence.

### When Must the Exception Be Reopened?

If the code changes to:

```java
static int lengthOrFail(String name, String replacement) {
    Objects.requireNonNull(name);
    name = replacement;
    return name.length();
}
```

then `replacement` can be `null`. The old argument **no longer holds**: `name` was reassigned after the guard. This is a **code-change event trigger**, even if the expiration date on the waiver is still far off.

## 7. Real Violation Pattern: SQL Warning Requiring a Risk Acceptance Record

Consider a JDBC example:

```java
static void findUser(String name, Connection connection)
        throws SQLException {

    String sql = "SELECT id FROM users WHERE name = '" + name + "'";

    try (Statement statement = connection.createStatement();
         ResultSet results = statement.executeQuery(sql)) {
        // Process results...
    }
}
```

If `name` receives user-controlled data, direct concatenation into SQL is a **SQL injection hazard pattern**. Depending on call paths and actual input control, an analyzer may report a **potential source–sink path** or strong violation evidence.

Root-cause fix for **value parameters**:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, name);
    try (ResultSet results = statement.executeQuery()) {
        // Process results...
    }
}
```

`Connection`, `Statement`, `PreparedStatement`, `ResultSet`, and `SQLException` belong to JDBC; the example assumes appropriate imports. `PreparedStatement` with placeholders addresses **data value** context, not directly parameterizing table or column names.

If the team **cannot fix immediately** for a deployment and has an approval workflow, the record must state **true positive / accepted risk**, not false positive:

```yaml
finding_id: "EXAMPLE-SEC-SQL-007"
technical_verdict: "TRUE_POSITIVE"
disposition: "RISK_ACCEPTED_TEMPORARILY"
property: "User-controlled data may enter SQL syntax"
reason: "Migration requires coordinated API/database change"
scope:
  deployment: "specific-release-and-profile"
  entrypoint: "verified-handler"
  sink: "specified executeQuery call"
evidence:
  - "Reviewed source-to-sink trace and controllable input"
  - "Documented actual request and database configuration"
controls:
  - "Verified compensating controls, explicitly described"
  - "Monitoring/response plan assigned to operations"
owner: "service-owner"
approver: "authorized-security-or-risk-owner"
remediation: "Replace concatenation with parameterized query"
review_triggers:
  - "New route, caller, role, tenant or internet exposure"
  - "Any change to controls or database permissions"
  - "Deadline reached"
```

These fields are a **template to populate with verified facts**. Never assume an authenticated endpoint is safe from SQL injection; authorized users can still send malicious input.

### Decision Rule

A high risk should not be self-accepted by one individual just to pass CI. **Proper authority** under organizational policy is required. Without approval, the finding must remain **under remediation/review**, never self-marked accepted.

## 8. Resource Pattern: Ownership Evidence Matters More Than `close()`

A Java API may **transfer resource ownership to the caller**:

```java
static InputStream openForCaller(Path file) throws IOException {
    return Files.newInputStream(file);
}
```

If the contract specifies the caller receives and must close the stream, not closing it inside the callee is right. An analyzer that only checks "resource opened but not closed before return" may emit a **false positive due to a missing ownership model**.

An accurate record may state:
- **Claim:** method creates stream without closing it.
- **Contract:** returned stream transfers ownership to caller.
- **Evidence:** `InputStream` return signature, API docs/ownership contract, caller tests using try-with-resources.
- **Scope:** specifically `openForCaller` and the ownership-transfer model.
- **Review trigger:** changing return type, wrappers, callbacks, libraries, callers, or ownership contract.

Conversely:

```java
static String readOneLine(Path file) throws IOException {
    BufferedReader reader = Files.newBufferedReader(file);
    return reader.readLine();
}
```

If the callee keeps ownership, neither returning the stream nor closing it, the finding **is well-founded**. Fix with `try-with-resources`:

```java
static String readOneLine(Path file) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(file)) {
        return reader.readLine();
    }
}
```

A project may temporarily accept a risk, yet must never call the rule a false positive merely because "the process is about to exit." The OS reclaiming handles on process exit does not prove adherence to resource-management contracts inside the program.

## 9. Conventions and Generated Code: Valid Exceptions, Still Requiring Scope

Suppose a team enforces `lowerCamelCase` for instance fields. A generator-produced Java class contains:

```java
final class PartnerPayload {
    String external_customer_id;
}
```

If the field violates the naming standard, the rule reports **accurately under current policy**. However, the team may allow keeping the name because a partner schema uses this exact field name and renaming cannot yet preserve compatibility.

The recorded exception must specify:

- **Reason:** which real schema/serializer dependency requires preserving the name.
- **Evidence:** mapping contract, sample payload, serialization/deserialization tests, generator version.
- **Owner:** team maintaining the schema or code generator.
- **Scope:** one field, one generated class, or an accurately identified generated folder.
- **Review trigger:** schema, generator, serializer, mapping mechanism, or client version changes.
- **Disposition:** approved convention exception, **not** false positive if the current rule genuinely applies.

### Avoid Disabling Rules Across the Whole Repository

Disabling a self-assignment/naming rule because of one generated file can hide real bugs in hand-written source. Example:

```java
final class Customer {
    private String id;

    Customer(String id) {
        id = id; // Parameter self-assignment; field this.id stays null
    }
}
```

Keeping the rule active in hand-written code is valuable because `this.id = id` is normally intended. If the generator cannot be fixed immediately, restrict suppression to **confirmed generated code**, rather than masking the entire category.

**Convention exceptions do not require the same approval level as a confirmed SQL injection**, yet still require rationale, an owner, and re-evaluation conditions.

## 10. Recording "Scope" Without Over-Masking Unintended Code

Exceptions can be identified at multiple levels:

| Scope Level | Example | Assessment |
| --- | --- | --- |
| **Single finding** | Rule + fingerprint + location in method | Usually preferred |
| **Single statement or method** | Only the check at `length()` in `DisplayNames.lengthOrFail` | Reasonable when fingerprints are unstable |
| **Single class** | One generated class sharing a single reason | Verify every finding truly shares the same reason |
| **Source set/directory** | `generated-sources/schema` | Only when clearly generator-managed |
| **Single module** | Drop rule across an entire module | Risks masking new bugs; needs special review |
| **Whole repository** | Disable nullness/taint everywhere | Very hard to justify for a few FPs |

To prevent suppression sprawl, also record:
- **Rule ID** and configuration version.
- **Stable finding ID/fingerprint**, if supported by the tool.
- Full **symbol signature** rather than just a simple name.
- **Module and artifact paths**, not solely line numbers that shift on formatting.
- **Contexts to exclude:** e.g., "does not apply to overloaded methods with the same name."
- **Environment limits** if relying on a specific deployment/profile/caller.

**A broad exception is not inherently wrong**, yet it must be **justified and approved proportionally to its breadth**. For example, a wholly tool-owned generated directory may use a dedicated policy; that differs from disabling a rule on business code just to reduce warning counts.

## 11. Recording Accountable People: Owner Differs from Approver and Reviewer

An exception record needs at least an **accountable maintainer**, yet should separate distinct roles:

| Role | Responsibility |
| --- | --- |
| **Requester / author** | Proposes the exception, provides initial reason and evidence |
| **Technical reviewer** | Verifies code paths, Java semantics, models, and suppression scope |
| **Owner** | Tracks active exceptions, updates when code/config changes, ensures timely review |
| **Approver / risk owner** | Authorizes the exception, especially for real violations carrying risk |
| **Remediation assignee** | Executes code/model fix or migration if planned |

One person may wear multiple hats in small projects, yet high-impact findings should have **independent approval** when policy requires it. Never write `"security approved"` without an actual decision.

### Ownership Should Tie to Components, Not Only Individuals

An individual email or account may leave the organization. Durable records should include:
- **Team owning the module**.
- A specific point of contact right now, if required by process.
- **Handover rules** when teams reorganize, owners change, or repositories transfer.
- Links to tickets/risk registers accessible to successors.

Do not grant "auto-approve all suppressions" rights to everyone with commit access if risk governance requires separate approval authority.

## 12. Review Triggers: Do Not Rely Only on Expiration Dates

A **review trigger** is an event that can invalidate the **premise of the decision**. If an exception was approved because "the method is only called after a guard," **adding a caller** is a trigger. If an exception relied on an API summary, **upgrading the library/analyzer version** is a trigger.

Key trigger categories:

| Category | Event Requiring Re-Review | Why It Matters |
| --- | --- | --- |
| **Code** | Guard, field, API contract, exception, call-flow changes | Old path/semantics proof may break |
| **Call graph** | New entrypoint, public API, callback, reflection, plugin | Previously unreachable paths may become reachable |
| **Framework** | Spring profile, validation, transaction, proxy, DI changes | Inputs and enforced contracts may shift |
| **Dependency/JDK** | Java, library, or analyzer upgrade | Semantics, summaries, rule IDs, or precision may change |
| **Security** | Public exposure, broader permissions, more sensitive data | Impact and exploitability may rise |
| **Compensating control** | Gateway guard removed, ACL changed, monitoring stopped | Accepted risk may no longer be mitigated |
| **Ownership** | Owning team or approver changes | Accountability transfer must be confirmed |
| **Policy** | Naming standard, quality gate, metric threshold changes | Exception may become unnecessary or insufficient |
| **Schedule** | Approved review/expiration date reached | Prevents approvals from continuing without fresh decisions |

### Combine Both Time Milestones and Event-Based Conditions

A strong record might state:

```text
Review no later than: release milestone R
Review immediately if:
  - A new caller can bypass the validated entrypoint.
  - API nullability or resource ownership changes.
  - Analyzer/library model is upgraded.
  - A compensating control is removed.
  - The responsible team changes.
```

Time milestones ensure exceptions are not forgotten when code **does not change**. Event triggers force early review when the **environment changes**. Follow the rule: **whichever comes first—deadline or trigger—initiates re-evaluation**.

Never write "until fixed" as the sole expiration: that is not an objectively checkable condition.

## 13. Records Should Have Clear Lifecycles and States

An illustrative lifecycle:

```mermaid
flowchart TD
    A["Finding appears"] --> B["Triage: verdict and scope"]
    B --> C{"Exception needed?"}
    C -->|No| D["Fix code / model and verify"]
    C -->|Yes| E["Propose: reason, evidence, owner, scope"]
    E --> F{"Review/approval satisfied?"}
    F -->|Not yet| G["Investigate / revise / reject"]
    G --> E
    F -->|Yes| H["Active waiver or risk acceptance"]
    H --> I{"Deadline or trigger hit?"}
    I -->|No| J["Monitor within allowed scope"]
    J --> I
    I -->|Yes| K["Revalidate assumptions and risk"]
    K --> L{"Reason still holds?"}
    L -->|Yes, re-approved| H
    L -->|No| M["Revoke/expire waiver; fix or re-triage"]
    D --> N["Resolved with regression evidence"]
    M --> N
```

An `ACTIVE` status requires an **approval decision** and valid scope. `PENDING` does not grant permission to pass a gate. `EXPIRED` should never auto-renew into `ACTIVE` without a new review.

Example internal states:

```text
PROPOSED       -> Not yet approved
UNDER_REVIEW   -> Needs additional or verified evidence
ACTIVE         -> Approved, within scope and timeframe
REVIEW_DUE     -> Reached milestone for re-evaluation
EXPIRED        -> Approval no longer valid
REVOKED        -> Withdrawn because rationale no longer holds
RESOLVED       -> Root cause or model fixed, verified
```

This is a **conceptual model**, not a mandatory taxonomy for every tool.

## 14. Full Record Template for Tickets or Risk Registers

A template detailed enough for another person to audit:

```yaml
# ILLUSTRATIVE TEMPLATE — not syntax for any specific SAST engine
finding:
  rule_id: "EXAMPLE_RULE_ID"
  fingerprint: "EXAMPLE_STABLE_FINGERPRINT"
  code_location: "src/main/java/.../Example.java"
  symbol: "example.package.Example.method(java.lang.String)"
  analyzed_commit: "REPLACE_WITH_COMMIT"
  analyzer_version: "REPLACE_WITH_VERSION"
  policy_version: "REPLACE_WITH_VERSION"

assessment:
  claim: "Exact description of what the rule warns"
  technical_verdict: "FALSE_POSITIVE | TRUE_POSITIVE | UNKNOWN"
  scope: "Module, artifact, environment, entrypoints"
  reason: "Why an exception is requested over default handling"
  evidence:
    - "Link to reviewed trace or CFG reasoning"
    - "Link to verified test or contract"
  assumptions:
    - "No other callers within proven scope"
    - "Recorded framework/Java version"
  limitations:
    - "Unmodeled paths or subsystems"

decision:
  disposition: "MODEL_CORRECTION | TEMP_ACCEPT | LOCAL_SUPPRESSION"
  impact: "Impact if a real violation occurs"
  compensating_controls: []
  remediation: "Code/model fix plan, if any"
  owner_team: "TEAM_PLACEHOLDER"
  technical_reviewer: "REVIEWER_PLACEHOLDER"
  approver: "AUTHORIZED_APPROVER_PLACEHOLDER"
  approved_at: "PROJECT_DATE_PLACEHOLDER"
  review_by: "PROJECT_DATE_PLACEHOLDER"
  review_triggers:
    - "Related API/contract/guard changes"
    - "Route, caller, deployment, or exposure changes"
    - "Library/framework/analyzer upgrade"
  status: "PROPOSED | ACTIVE | REVIEW_DUE | EXPIRED"

verification:
  regression_test: "Link to testcase"
  analyzer_positive_control: "Rule still catches real bugs"
  analyzer_negative_control: "Rule stays silent on proven-safe case"
  waiver_scope_checked: "Result of exception scope check"
```

**Never fill placeholders as real data.** If evidence for a premise is missing, write `UNKNOWN` and require verification. Creating an elaborate record full of imaginary details is more dangerous than a short, honest one.

### Minimal Form for a Light Case

For a low-impact style exception, this may suffice:

```text
Rule: Java naming convention, field external_customer_id
Verdict: Valid violation of current convention
Reason: Must match legacy partner schema
Evidence: Serialization round-trip test and schema contract
Owner: schema-maintaining team
Scope: This generated field only
Approval: Code owner / style policy reviewer
Review: On schema, generator, serializer or client change
```

Policy should be **proportional to risk**, not demanding a heavy security dossier for one formatting line; core fields should still be present.

## 15. Distinguish Suppression, Baseline, Risk Acceptance, and Model Correction

These actions may all reduce rows in a result table, yet their natures differ fundamentally.

| Mechanism | What Changes | What Does Not Change |
| --- | --- | --- |
| **Code fix** | Bug-causing behavior/condition in the program | Does not prove all other bugs are gone |
| **Model correction** | How the analyzer reasons about Java/APIs/frameworks | Does not fix runtime bugs |
| **Suppression** | Display or handling of a finding/rule | Code and real risk |
| **Baseline** | Separates existing warnings from new warnings | Truthfulness or risk of the old backlog |
| **Risk acceptance** | Organizational decision to carry risk conditionally | Unfixed real violation |
| **Policy exception** | Permits a convention/design exception | General rule stays active outside that scope |

**Do not use baselines as risk acceptance**: an old security finding still needs an owner and impact evaluation. A baseline only says "existed before the quality gate was enabled."

**Do not use suppression as FP proof**: the tool hiding it does not mean the rule was mistaken.

**Do not use model correction as a way to turn off rules:** models must be tested with positive and negative cases. An overly strong summary can hide real bugs.

## 16. IDE Integration: Exceptions Must Be Explainable Inline

In the IDE, developers need warnings in context with enough information to decide what to do. Good workflow:

1. Read rule, location, data source, and branch conditions.
2. Check evidence right in the code: guards, contracts, aliases, call paths.
3. If a real bug, fix the code; do not suppress to "clear the screen."
4. If an evidenced FP, open a model/rule issue; suppress narrowly only if needed.
5. If a valid style exception, add a brief comment referencing the ticket/approval.
6. Never copy a broad suppression annotation onto a whole class just because the IDE flagged many lines.

### Java `@SuppressWarnings` Has No Single Cross-Tool Meaning

Example compiler unchecked warning:

```java
@SuppressWarnings("unchecked")
static <T> T cast(Object value) {
    return (T) value;
}
```

This annotation **silences the matching warning**; it does not confirm the cast is safe at runtime. Moreover, `"unchecked"` is not automatically a suppression key for other Java tools. PMD, Error Prone, SpotBugs, and deep SAST tools have **different suppression mechanisms, rule IDs, and configurations**.

When possible, store evidence in a **ticket/risk register** and put a brief reference in code, rather than embedding a long explanation without owner/review date inside an easily ignored comment.

## 17. In Build/CI: Clarify Who Has Authority to Create Exceptions

A trustworthy pipeline runs not only the analyzer, but also checks the quality of **the exceptions themselves**.

Controls to consider:

| Control | Purpose |
| --- | --- |
| **Mandatory reason** | Prevents empty suppressions or bare "ignore" |
| **Link finding ID and code location** | Avoids accidentally hiding other issues |
| **Owner and approver** | Risk/accountability has a clear decision-maker |
| **Expiration or review trigger** | Exceptions do not persist indefinitely |
| **Disallow arbitrary wildcards** | Preserves detection of new bugs |
| **Log waiver changes** | Audits who changed what, when, and why |
| **Rule still enabled** | New warnings outside exceptions still appear |
| **Positive/negative regression cases** | Model fixes do not mask real bugs |
| **Separate accepted risk from FP** | Dashboards do not distort precision or backlog |
| **Verify scope and artifacts** | Avoids scanning broken builds missing modules/entrypoints |

Not every engine has APIs to enforce this metadata automatically. It can be handled via **review workflows or finding-management platforms** paired with SAST, as long as the control genuinely exists.

### Illustrative Policy Gate

```text
If a NEW high-risk finding appears:
    require investigation and disposition under security policy

If an existing active waiver matches:
    verify exact rule, fingerprint, scope and approval
    verify review date and event triggers
    retain the finding in risk reporting

If waiver has expired or scope no longer matches:
    mark review required; do not silently carry approval forward

If model was changed:
    run both safe and vulnerable regression examples
    ensure source sets, entrypoints and rule configuration still apply
```

This is **conceptual governance logic**, not a standard product policy. For high risks, gate conditions must be defined by authorized organizational roles, never bypassed merely because a waiver file is well-formatted.

## 18. Do Not Let Config Changes Silently Invalidate Exceptions

A rule ID or path may shift after tool upgrades:

- Rules get renamed, merged, or split.
- Line numbers shift from formatting or refactoring.
- Fingerprints change when analyzers upgrade algorithms.
- Method signatures change, classes move, or generated sources change folders.
- Classpath, Java target, dependencies, or source sets change.
- Frameworks add entrypoints CI has not modeled yet.
- Data/taint models change, eliminating old FPs or exposing other bugs.

Thus suppressions should not rely **solely on line numbers**. Combine rule, symbol, path/fingerprint, and context, and **re-verify when matching fails**.

### Two Dangerous Situations

**Exception stops matching**: the old finding reappears. Annoying, yet at least gives a clear signal.

**Exception broadly matches a new finding**: a different bug is hidden with nobody noticing. This is far more dangerous because the pipeline stays green. Auditing scope and "how many findings a suppression hides" helps catch this.

Never blindly widen a path to `**/*` just because an old fingerprint stopped matching.

## 19. Change History and Audit Trails

A record should show **how decisions evolved**:

```text
Created:
  Who requested, rule/location, initial verdict, evidence

Reviewed:
  Who verified semantics, what paths/contracts were inspected

Approved:
  Who authorized scope, controls, dates and disposition

Changed:
  Why owner, scope, risk or review trigger was updated

Revalidated:
  Which test/build/config was used and what still holds

Expired/revoked/resolved:
  Why the exception ended and which finding remains
```

Unrelated personal data is unnecessary; the goal is **job-role accountability and decision reproducibility**. Using a ticket system or version-controlled review history usually provides better traceability than an unreviewed waiver file.

### Metrics to Measure

- Findings **awaiting triage**.
- **TPs fixed** via tested code changes.
- **Accepted TPs** currently active.
- **Verified FPs** and those resolved via model correction.
- Exceptions **expired or overdue for review**.
- Suppressions **with vs. without owner and evidence**.
- New warnings still caught outside exception scopes.
- Areas with recurring waivers, signaling systemic rule/model issues.

**Never treat "warning count = 0" as the sole metric.** A system can reach zero by disabling every rule, which does not improve code quality.

## 20. Two Records to Compare: False Positive vs. Accepted True Positive

### Record A — Spurious NPE Warning After Guard

```text
Claim:
  Possible NPE at text.length()

Technical verdict:
  FALSE_POSITIVE

Reason:
  Objects.requireNonNull(text) either throws first or returns with non-null text.

Evidence:
  Verified CFG and local value; no reassignment between guard and sink.

Disposition:
  Request model correction; if unavailable, narrowly suppress this finding.

Owner:
  Java code-quality tooling maintainer

Review:
  Analyzer upgrade, guard change, or new behavior between guard and call.
```

Exception reason: **analyzer lacked information**. Risk status: **no NPE path at the flagged point** within proven scope.

### Record B — Real NPE in API Retained Temporarily

```java
static int width(String label) {
    return label.length();
}
```

Suppose the published contract allows `label == null` and requires returning 0. `width(null)` throws NPE, so this is a real violation.

```text
Claim:
  Possible NPE in width(String)

Technical verdict:
  TRUE_POSITIVE

Reason for temporary acceptance:
  Public API migration cannot be completed in the selected release.

Evidence:
  Reproducer width(null) -> NPE, contract says return 0.

Compensating control:
  Known callers guard null; verification limited to specified deployment.

Disposition:
  ACCEPT_TEMPORARILY with authorized approval and remediation ticket.

Owner:
  Library service owner

Review:
  New caller, public exposure, contract change, or approved expiry date.
```

Exception reason: **decision to defer fixing a real violation**. Risk status: **still present**; caller guards are merely compensating controls within the checked scope. These two records must never share the verdict `FALSE_POSITIVE`.

## 21. When Must an Exception Be Revoked Immediately?

Do not wait for a scheduled review date if evidence shows:

1. **False premise:** a caller is found bypassing a guard previously claimed mandatory.
2. **Scope changed:** an internal API becomes public or a new endpoint is exposed.
3. **Compensating control failed:** ACL, gateway validation, logging, or monitoring was disabled.
4. **Impact increased:** data became more sensitive, user base grew, or new exploit techniques emerged.
5. **Policy changed:** the organization no longer permits that risk category or old suppression.
6. **New evidence:** tests/traces show a real violation where a false positive was assumed.
7. **Deadline passed:** no valid renewal decision exists.
8. **Owner gone:** nobody maintains or reviews the exception.
9. **Fix became feasible:** migration finished or a new library/model resolved the issue.
10. **Code fix deployed:** the exception is now obsolete; remove it to restore future bug detection.

After revocation, **re-enable the check** or re-triage under current policy. "Closing the ticket" while leaving the suppression in code is not a complete revocation.

## 22. Common Mistakes

| Mistake | Why It Is Dangerous | Right Practice |
| --- | --- | --- |
| "Green CI is enough." | May stem from disabled rules or excluded modules | Check coverage, rules, and accepted findings list |
| "Can't reproduce, so it's an FP." | Tests cover only certain inputs and environments | Keep unknown; require proof/trace matching the claim |
| "Approved exception lasts forever." | Code, callers, and environments change | Set expirations and review triggers |
| "Owner listed as 'team'." | Nobody owns it when teams reorganize | Name specific team, point of contact, and handover process |
| "An explanatory comment is enough." | Comments often lack approval, scope, and expiration | Attach ticket/waiver with minimum metadata |
| "Labeling accepted TP as FP." | Distorts precision, hides real risk | Separate verdict from disposition |
| "Disabling whole rule over one FP." | Can mask similar real bugs elsewhere | Fix model or suppress narrowly |
| "Non-null annotation guarantees runtime." | Depends on analyzer/framework; implementation can be buggy | Check contracts and execution paths |
| "Passing tests prove whole system is safe." | Tests do not exhaust all paths/interleavings | State scope and evidence limits |
| "Baseline equals risk acceptance." | Legacy debt is not auto-approved | Keep baseline separate from risk register |
| "Tool upgrade dropped warnings, so good." | May have lost roots/models or disabled rules | Run positive/negative controls and check config |
| "Only expiration date needed." | Assumptions can break before that date | Add triggers for code, callers, exposure |
| "Repo-wide scope is easier." | Masks bugs unrelated to the exception reason | Prefer one rule, one finding/symbol |
| "Deleting waiver ticket finishes cleanup." | Suppression remains in source/config | Remove suppression and verify rule works |

## 23. Self-Check Exercises

### Exercise 1 — Writing Verifiable Rationale

An analyzer warns of a possible NPE at `s.length()` after `Objects.requireNonNull(s)`. Write a concise rationale proving a false positive **at that line**, plus one review trigger.

### Exercise 2 — False Positive or Accepted Risk?

An endpoint concatenates request values directly into SQL. The team has a test reproducing the data path yet cannot migrate right away. Should they mark `FALSE_POSITIVE` so CI passes? If not, which verdict/disposition applies?

### Exercise 3 — Accountable Roles

A waiver only says `"approved by developers"` with no owner. Why is that insufficient? Which roles must be separated if this is a critical security finding?

### Exercise 4 — Event Invalidating a Proof

An FP record states: "All callers guard `id != null` before calling the helper." Later the team adds a listener calling the helper directly. Is the exception still valid? What must be done?

### Exercise 5 — Scope Check

A naming exception was meant for one field in a generated class, yet suppression config uses a wildcard across all of `src/main/java`. Why is that dangerous? How do you narrow it?

### Exercise 6 — Baseline and Accepted True Positives

CI has 20 pre-existing warnings when the analyzer is enabled; 2 are real resource leaks. Does putting all 20 into a baseline mean the organization approved those two leaks?

### Exercise 7 — Ownership

A method creates an `InputStream` and returns it to the caller under a caller-closes contract. The tool warns of a leak in the callee. What evidence should you collect to propose a model correction or FP waiver?

### Exercise 8 — Schedule or Change?

A waiver has a review date three months out, yet next week the system exposes an internal API to the Internet. Must it be reviewed earlier? Why?

### Exercise 9 — Testing the Model

The tool is updated to understand `Objects.requireNonNull`. Give one case that **should not warn** and one case that **must still warn** to ensure no false negatives were introduced.

### Exercise 10 — Finding Has an Owner Without an Approver

A SQL injection risk is confirmed and the owner wants to defer it. What conditions must be satisfied before marking it `ACTIVE ACCEPTED`?

### Exercise 11 — Metrics and Conventions

A method has cyclomatic complexity 17 while policy sets threshold 15. The measurement is accurate, yet the team allows keeping the method due to parser structure. Is that an FP or a policy exception? What must be recorded?

### Exercise 12 — Resolved Exception

A new analyzer cleanly fixes a false positive previously suppressed in source. Should the suppression stay "just in case"? What is the proper way to close its lifecycle?

### Exercise 13 — Weak Evidence

An NPE waiver states `"current tests pass, production error-free for six months."` Is `"FP proven"` justified? Name two missing evidence types.

### Exercise 14 — Open Library Problem

A `public` method is called only through one guard in app A, yet the artifact is published as a library for external clients. Does a waiver based on "single guarded caller" hold for the library? Name an appropriate trigger.

### Exercise 15 — Creating a Short Record

You are the code owner of a module with an empty `catch` block finding in generated code. The team confirms it is an acceptable convention exception. List at least six fields to record before applying suppression.

### Exercise 16 — Measuring Policy Effectiveness

After cleanup, the dashboard drops from 120 to 20 findings, yet 60 vanished due to disabled rules and 40 due to unjustified suppressions. Can you report "100 bugs fixed"? What checks would you propose?

### Suggested Answers

1. "Guard `requireNonNull(s)` either throws NPE first or returns normally with `s != null`; no reassignment occurs before `length()`. Thus no NPE from a null receiver occurs at the flagged line." Trigger: guard change, receiver reassignment, or analyzer model upgrade.
2. **No.** Record `TRUE_POSITIVE` and `RISK_ACCEPTED_TEMPORARILY` only with proper authority approval; requires owner, compensating controls, scope, review date, and plan to adopt parameterized queries.
3. `"Developers"` does not identify who tracks, re-checks, or approves. Need requester, technical reviewer, owner, and approver/risk owner appropriate for security severity; clear separation of duties.
4. Cannot be kept without re-evaluation. The new listener breaks the old caller-set assumption; review entrypoints, inputs, call graph, add guard/fix helper, or revoke the waiver.
5. The wildcard masks every naming violation in hand-written source. Restrict to the exact rule, generated field/class, and matching path/fingerprint; verify the rule still runs everywhere else.
6. No. A baseline only records legacy debt. The two real leaks require triage, owners, remediation priority, or separate risk-acceptance decisions.
7. Verify ownership contract, actual return path, callers closing resources with try-with-resources, and API/library summaries. Not closing inside the callee can be completely valid; the model should express transfer.
8. **Yes.** Changing exposure alters impact and exploitability. The event-based review trigger fires **before the scheduled date**; fresh evaluation and approval are needed.
9. Safe case: `requireNonNull(x); x.length();` does not warn at `length()`. Unsafe case: `x.length(); requireNonNull(x);` with potentially null `x` must still warn.
10. Requires approval from an authorized role per process, impact/reachability record, verified compensating controls, scope, owner, and review date. An owner self-marking active without approval is improper.
11. This is an **accepted metric/design exception** if the rule applies the threshold accurately. Record value and formula, design rationale, tests, owner, scope, and triggers when the parser changes.
12. Remove the suppression when no longer needed, run the analyzer to confirm safe cases stay silent and unsafe cases are still caught; close the exception citing tool version evidence.
13. Insufficient. Need CFG/invariant reasoning ruling out null paths at the sink, plus scope, callers, contracts, side effects, or boundary tests; passing tests are non-exhaustive.
14. Does not apply automatically. External clients can call directly. Trigger is publishing a public API / adding clients/callers or shifting from closed-world to open-world scope; re-verify or fix API contract.
15. Rule ID, location, technical verdict, reason, evidence on generator source/catch semantics, owner, policy-required approver, scope, review triggers, and generator version.
16. No. Reports must separate fixed bugs, verified FPs, accepted TPs, and findings hidden by rule disabling/suppression. Check rules still enabled, scope, positive/negative tests, owners/approvals, and remaining real warnings.

**Key takeaway:** A static analysis exception has value when a reader can answer four questions: **Why is it skipped? What evidence permits it? Who is accountable? When must it be re-evaluated?** Clearly separate **technical verdict** from **disposition**, confine exceptions to the exact rule/finding, assign **owners and approvers**, store **re-verifiable evidence**, and combine **review dates with triggers when code, dependencies, entrypoints, or exposure change**. Across Java IDE, build, and CI, the goal is not merely shrinking warning counts, but **never masking real bugs, never repeating proven false alarms, and never keeping expired or ownerless exceptions**.
