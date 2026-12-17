# Selecting Quality Profiles and Security Rules

A team deploys **SonarQube** for a Java/Spring Boot application and sees the dashboard report "quality gate passed". However, upon opening the configuration, the team discovers the project is using a **default quality profile** with several security rules disabled or a critical module excluded from the analysis scope. This raises the question: **Does a green quality gate mean security checks match the system's risk?** No. A decision to accept a build is only trustworthy when the rule set, code scope, analysis execution, finding handling, and gate conditions are all properly understood.

The lesson **"Selecting Quality Profiles and Security Rules"** belongs to the **SAST with SonarQube** chapter of module **DEVSECOPS_SAST_DAST**. The module aims to distinguish static analysis (**SAST**) from dynamic testing (**DAST**); select suitable techniques to find weaknesses in source code and running applications, read/verify results, handle false positives, and integrate **Semgrep, CodeQL, and ZAP** into CI/CD. SonarQube is an important complementary component in that picture: the tool organizes **code analysis, rule sets, security findings, security hotspots, and quality gates** per project.

**Core message:** Selecting a quality profile is not about "turning on as many rules as possible" or "picking the profile with the fewest errors". You must identify **languages, frameworks, priority weakness classes, real coverage, triage cost, automation capability, and rule governance permissions**, then test against ground-truth fixtures. SonarQube options, severity field names, advanced analysis capabilities, APIs, and UI can differ across **versions, editions, Server/Cloud products, languages, and plugins**; verify on the deployed system rather than inferring from a generic screenshot.

> **Safety boundary:** All commands, YAML, and code snippets below are for exercises or authorized environments. Do not put real secrets into examples; do not alter production quality profiles or quality gates using unauthorized accounts. Examples were not executed during authoring; thorough academic review occurs in the subsequent QA step.

## Learning objectives

After this lesson, you can:

1. Distinguish **quality profile**, **quality gate**, **analysis scope**, **rule repository**, and **issue triage**.
2. Understand why profiles are chosen **per language**, rather than a single rule list applied identically to Java, JavaScript, and YAML.
3. Compare default profiles like **Sonar way** against custom profiles, how to maintain inheritance, and how to manage changes.
4. Select security rule groups based on **CWE, OWASP, and Spring Boot/API risks**, not merely rule counts.
5. Distinguish **Vulnerability** from **Security Hotspot**, and understand the role of review/verification.
6. Analyze **false positives**, severity levels, applicability conditions, noisy rules, and suppression risks.
7. Design positive/negative test suites to verify rules actually detect target flaws.
8. Analyze correlations and gaps between SonarQube SAST, Semgrep/CodeQL, and ZAP DAST.
9. Apply profiles to PRs/branches, monitor drift, and govern profile-editing permissions in CI/CD.
10. Make auditable decisions with **evidence, owner, policy revision, scope, and test results**.

## 1. Where does SonarQube sit in the DevSecOps cycle?

A pipeline may include these steps:
1. Receive pull request.
2. Check out exact commit.
3. Install dependencies and build/test.
4. Run analyzer/scanner, send analysis data to SonarQube via supported workflow.
5. Server processes results, computes issues/metrics/quality gate.
6. Team reviews findings and Security Hotspots.
7. Decide merge/release based on **gate and verification scope**.
8. Run DAST on staging (if planned).
9. Retest after fix, record evidence, and monitor regressions.

```mermaid
flowchart TD
    A["Source commit and build"] --> B["Sonar scanner + analyzers"]
    P["Per-language quality profiles"] --> B
    B --> C["Analyze and process results"]
    C --> D["Issues, vulnerabilities, hotspots, metrics"]
    D --> E["Verification review + triage"]
    D --> F["Quality gate"]
    G["Quality gate definition"] --> F
    H["Source/branch/new-code scope"] --> B
    F --> I{"Sufficient evidence to use as CI gate?"}
    I -- "No" --> J["BLOCK / INCOMPLETE / investigate"]
    I -- "Yes" --> K["Accept per policy and limits"]
    K --> L["Staging DAST/API tests if needed"]
```

Diagram is at architectural level. A SonarScanner may finish sending analysis before the server finishes computing the Quality Gate; **scanner exit code does not necessarily mean the gate PASSED**. The pipeline must inspect the final server result via a supported mechanism.

### 1.1. Why is profile selection security work?

A profile determines **which rules are enabled for the relevant language**, including rules capable of identifying weaknesses or security-review situations. If a team disables rules related to hardcoded credentials or unsafe cryptography without justification, the scanner may produce fewer alerts yet provide **no evidence the code is safer**.

Conversely, enabling every rule mechanically can cause:
- Many findings unrelated to runtime.
- False positives from framework/coding patterns.
- Excessive review time.
- Loss of focus on high-impact vulnerabilities.
- Developers working around the tool when facing noise.
- Arbitrary gate adjustments to cut alert counts.

The goal is **effective detection + actionable review**, not maximizing notification counts.

## 2. Distinguish five easily conflated concepts

| Concept | Answers the question | Does NOT prove |
| --- | --- | --- |
| **Quality Profile** | Which rules does the analyzer apply for a language? | Whether enough code was analyzed |
| **Quality Gate** | Which metric/issue conditions make an analysis acceptable? | Whether the rule set matches risks |
| **Analysis scope** | Which files/modules/branches were actually analyzed? | That the engine detects every weakness there |
| **Issue / Hotspot review** | Which findings need fixing, verification, or manual assessment? | That every finding is exploitable |
| **Security policy** | Which risks must the org prevent and who may alter rules? | That a UI setting enforces governance by itself |

### 2.1. Two common pitfalls

**Example A:** Profile has 200 rules, but only 3 files are scanned due to wrong `sonar.exclusions`. A large rule set **cannot rescue missing coverage**.

**Example B:** Profile detects a security issue, but the quality gate only checks metrics unrelated to it. The result can be **gate passed** while the finding still requires triage. Compare **actual gate conditions** against **risk policy**.

### 2.2. Can there be multiple profiles but one gate?

SonarQube typically manages quality profiles **per language**, while a quality gate evaluates project/branch results via configured conditions. A project with Java and JavaScript needs corresponding rule selections for each language. Do not assume the "Java profile" also applies to TypeScript.

Details of **project ↔ profile** binding, defaults, config permissions, and UI presentation vary by version/edition; record the **effective association** of the actual project, not merely a profile name existing on the server.

## 3. How do quality profiles operate per language?

Example application has:
- Java/Spring backend.
- React/TypeScript frontend.
- IaC and configuration YAML.
- Shell scripts in CI.
- Test code and generated files.

Rule repositories generally have language-specific scope, so a "Java security profile" **does not automatically apply** to TypeScript or YAML. When selecting, inventory:

| Component | Example | What to confirm |
| --- | --- | --- |
| Java | `src/main/java/**` | Java analyzer, bytecode/build context, Java profile |
| TypeScript | `web/src/**` | TS/JS analyzer and appropriate profile |
| YAML | `deployment/**` | What configs current analyzer/rules support |
| SQL/scripts | `db/**`, `scripts/**` | Per-language analyzer, limitations |
| Test code | `src/test/**` | Separate test sources, coverage, and exclusions |
| Generated/vendor | `build/**`, `node_modules/**` | Sensible exclude policy, never accidentally drop critical source |

Do not claim every file extension has security analyzers in every edition. Verify which languages/rules are actually supported by your product and deployment.

### 3.1. Preflight questions

1. Does the project have the right `sonar.projectKey`?
2. Is the scanner running from the exact source revision?
3. Which Java/TS files are counted in source scope?
4. Which modules had build/extraction errors?
5. Which profiles are **actually assigned** to the project's Java and TypeScript?
6. Do any rules operate only when supplemental data is available?
7. Which finding types does the project/edition support and display?
8. Were exclusions/inclusions/ignore patterns reviewed?
9. Do PR and main scans differ in scope, New Code conditions, or licensing?
10. Are security results/metrics available for reconciliation?

## 4. Default profile vs custom profile: where to start?

In the SonarQube ecosystem, built-in profiles are often labeled like **Sonar way** per language. This is a reasonable starting point to test, yet **not certification that it covers all of an organization's application security rules**.

An organization may want to:
- Enable additional rules linked to priority CWEs.
- Maintain industry coding policy conditions.
- Disable or tune rules with verified false positives and replacements.
- Separate profiles for legacy code during migration.
- Design Java and TypeScript profiles aligned on policy despite differing rule IDs.
- Track changes after version/analyzer upgrades.

### 4.1. Do not assume built-in profiles can be edited directly

Built-in profiles in many versions are product-managed components and cannot be edited like custom profiles. Depending on deployment, you can **create a custom profile from an existing one**, **inherit/extend**, or **copy** and manage it separately. UI names and operation semantics may vary by version.

**Inheritance** helps receive upstream updates from the parent, though you must check which changes propagate automatically into the child, override conditions, and auditability. **Copying** yields an independent snapshot, yet may **not automatically receive** new rule updates when the parent changes. Never treat "copied from Sonar way" as always up to date.

### 4.2. Comparing management models

| Approach | Pros | Risks / responsibilities |
| --- | --- | --- |
| Built-in default | Easy to start, low admin overhead | May not fit threat model and policy |
| Inherited custom | Parent-child structure per product capability | Upstream changes can affect detection, needs monitoring |
| Copied custom | Stable rule selections per revision | Must actively update rules and handle deprecated rules |
| Custom from scratch | Highly tailored to use case | Can miss large rule groups without inventory |
| Per-project custom profile | Fits specialized use cases | Drift and hard to maintain many variants |

**Recommended workflow:** start with a suitable profile, create a baseline/inventory, make changes with rationale and evidence, pilot on a small set of projects first, then expand.

## 5. Select rules by risk, not merely rule count

A rule has value when it:
- Addresses a weakness **relevant** to the threat model.
- Applies to the actual code/language/framework.
- Produces enough evidence for review.
- Has precision suitable for workload.
- Includes remediation guidance.
- Has rule history and an owner.
- Does not completely duplicate another rule, unless adding notable precision/coverage.
- Is verified via positive/negative test cases.

### 5.1. Risk matrix for Java/Spring Boot

| Weakness class | Example code/path | What SAST should look for | What supplemental technique is needed |
| --- | --- | --- | --- |
| Injection / CWE-89 | SQL query builder, JDBC | Untrusted input into unsafe SQL sink, query construction | Controlled DB integration tests |
| XSS / CWE-79 | HTML template/DOM output | Unsafe output/sink or missing escaping | Browser-context tests/DAST |
| Path traversal / CWE-22 | File download/upload | Untrusted path reaching file operations | File sandbox tests |
| SSRF / CWE-918 | URL fetch/proxy endpoint | Input controlling outbound URL | Egress allowlist, integration sandbox |
| Unsafe deserialization | Object parsing/unsafe types | Risky parser configuration and dataflow | Safe serializer contract tests |
| Cryptography | Algorithm/mode/key handling | Weak primitives, unsafe randomness/crypto configuration | Crypto review and system-level key lifecycle |
| Secrets | Hardcoded password/token | Hardcoded sensitive values/patterns | Secret scanning + credential revocation |
| Authz | Spring Security guards | Missing guard patterns/cross-layer assumptions | **Role/object/tenant API tests** |
| Session/config | Cookie/security headers | Config code hints | **ZAP/HTTP runtime verification** |
| Dependency risks | Third-party libraries | Source usage patterns when rules exist | **SCA/SBOM**, version/applicability |

**Never promise SonarQube detects every example above just by enabling a profile.** Verify specific rules, language/analyzer, edition, and version; some business-logic flaws have no generic detector.

### 5.2. Prioritize across multiple axes

A policy should weigh:
- Exposure of endpoints and principals.
- Impact on confidentiality, integrity, and availability.
- History of real incidents or findings.
- Common framework/coding patterns.
- Feasibility of tool detection.
- False-positive risk and triage hours.
- Importance of compensating controls.
- Post-fix regression testability.

One security rule producing **one real finding in a sensitive data flow** can outweigh a group of rules generating hundreds of low-level notices.

## 6. Rule metadata: understand before enabling or disabling

In rule UI/metadata, administrators may encounter concepts such as:
- **Rule key / repository**: technical identifier for tracking and comparison.
- **Language**: indicates the language the analyzer targets.
- **Rule description**: rationale, noncompliant examples, remediation guidance.
- **Issue classification/type**: security bug, review item, or code quality per version semantics.
- **Severity / impact**: priority level currently displayed by the product.
- **Tags / security standards**: links to CWE, OWASP, or other metadata if supported.
- **Parameters**: some rules allow tuning inspection thresholds/values.
- **Status / deprecated**: rule status or replacement options.
- **Profile activation**: which profiles enable the rule.

### 6.1. Rule ID matters more than display name

Rule names and messages can change when upgrading analyzers. A **rule key** is usually a better anchor for mapping rule changes and baselines, though **renames/deprecations/replacements** can still occur. When upgrading versions, record old/new mappings rather than letting old findings silently vanish.

### 6.2. Do not treat severity across products as one standard unit

SonarQube's severity and display model can change across product generations; Semgrep `ERROR/WARNING/INFO`, CodeQL metadata/SARIF, and ZAP `risk/confidence` also use distinct scales.

Therefore:
- Preserve raw severity and rule classification.
- Assign risk priority by service context and versioned policy.
- Do not equate SonarQube High with CVSS 9.0.
- Do not downgrade a rule just to pass a gate.
- When changing severity legitimately, store reason/evidence/approver.
- When version migration alters metadata, test report mapping beforehand.

## 7. Vulnerability and Security Hotspot are not the same

A key distinction in SonarQube is between **Vulnerability** and **Security Hotspot** (exact names/workflows depend on version).

**Vulnerability** represents an issue the analyzer considers a security risk requiring inspection and handling with evidence. Still, an automated finding **is not proof of a confirmed exploit**.

**Security Hotspot** highlights a code snippet or decision that may be security-sensitive, **requiring human contextual review** to judge whether a fix is needed or usage is acceptable. A Hotspot must not be counted automatically as a confirmed vulnerability, yet **must not be assumed safe merely because no reviewer has checked it**.

### 7.1. Example: same behavior, two review levels

Suppose code sets CORS allowing certain origins, or chooses a cryptographic/HTTP behavior needing scrutiny:
- The tool can surface a hotspot for an engineer to review purpose, scope, data sensitivity, and existing controls.
- After review, the conclusion may be **safe for that context** or **needs fixing**.
- Never bulk-click "reviewed/safe" just to turn the quality gate green.
- Another rule may raise a security issue on the exact same code; triage both without double-counting.

### 7.2. Two different workflows

| Aspect | Vulnerability / security issue | Security Hotspot |
| --- | --- | --- |
| Initial reason | Analyzer indicates weakness per rule | Analyzer flags security decision needing review |
| First task | Check true positive, applicability, impact | Read context, verify controls, and decide |
| When confirmed | Fix/mitigate/accept risk per policy | Fix if unsafe; mark reviewed per workflow |
| When safe or false alarm | Appropriate triage status with evidence | Record review outcome and evidence |
| Do not do | Close as FP due to lack of time | Mark all hotspots safe without reading code |
| Gate output | Depends on configured metrics/conditions | Depends on specific review/security policy conditions |

**Do not equate new Hotspots count with new vulnerabilities count.** Also, never assume every edition/version shares identical metrics or workflow statuses.

## 8. Rule tags, CWE, and OWASP: use for orientation, not certification

Rules may carry **CWE** or standard tags like **OWASP Top 10** depending on rule metadata, version, and product. They help:
- Find rules tied to a risk class.
- Explain to dev teams why a rule matters.
- Group findings for triage and mitigation tracking.
- Build a coverage matrix against the threat model.
- Spot classes with no rules or missing tests.

However:
- Having a rule tagged CWE-639 does not mean the tool finds all BOLA cases.
- Having 20 rules under OWASP A01 does not mean "Broken Access Control" is fully tested.
- Business/authorization CWEs often require **manual/functional oracles**.
- Older metadata may map differently from updated standards.
- "Enabled rules tagged OWASP Top 10" **does not equal OWASP ASVS/compliance**.

### 8.1. An honest coverage table

| Risk class | Rule candidates exist? | Positive control? | Runtime oracle? | Conclusion |
| --- | --- | --- | --- | --- |
| Injection | Suitable language/config rules exist | Yes | Yes if safe staging | Multi-layer coverage |
| XSS | Suitable rules exist | Browser fixture exists | Yes | Must inspect HTML context |
| Authz/BOLA | Some heuristics | Source cases exist | **Mandatory A/B object tests** | Do not rely on rules alone |
| Cookie/session | Config rules may exist | Yes | **ZAP/browser check** | Runtime decides |
| Secrets | Rules may exist | Synthetic fixture exists | N/A | Supplement with secret scanner |
| Dependency CVE | Source rules do not replace SCA | N/A | SBOM/applicability | Separate coverage |

In an audit record, document **which tests were actually verified**, never write "100% OWASP coverage" based solely on rule tags.

## 9. Questions to ask before activating a security rule

A change request enabling a rule should answer:

1. Does the rule belong to the **language and analyzer** in use?
2. Which **weakness** does it detect and is the CWE mapping appropriate?
3. Is it relevant to the product's deployment/runtime?
4. Does it produce sufficient evidence for developer triage?
5. Can independent **positive/negative fixtures** be written?
6. Are there common false positives with Spring/ORM/annotations?
7. Does it overlap with Semgrep/CodeQL rules or other tests?
8. What is the policy severity/risk priority?
9. Are there rule parameters/thresholds to configure and review?
10. What is the impact on performance, issue volume, and CI cost?
11. Was the rule deprecated or replaced in recent versions?
12. Who owns handling noise or regressions flagged by the rule?

Answering "because Sonar way enables it" is a fair starting point to experiment, **not sufficient justification to claim risk coverage is adequate**.

## 10. Profile selection workflow from baseline to rollout

A repeatable eight-stage process:

1. **Inventory:** languages, source roots, frameworks, business risks, and built artifacts.
2. **Identify current defaults:** record actually bound profiles, not just built-in names on the server.
3. **Create policy baseline:** list currently active security rules and their classification logic.
4. **Assess gaps:** compare against risk matrix, positive controls, and known findings.
5. **Design customization:** inherit/copy per product support; document why rules are enabled/disabled.
6. **Parallel dry-run:** same source revision, same analysis scope, compare verified before/after.
7. **Approval and rollout:** rule owner, service owner, AppSec, and CI owner per permissions.
8. **Monitor:** scan integrity, false positives, missed risks, performance, policy drift, and upgrades.

```mermaid
flowchart TD
    A["Inventory languages, modules, threat model"] --> B["Read effective profiles and active rules"]
    B --> C["Choose baseline (e.g., suitable built-in)"]
    C --> D["Compare against CWE/risk scenarios and test fixtures"]
    D --> E["Propose custom rule changes"]
    E --> F["Run before/after on same code revision"]
    F --> G{"Sufficient coverage, precision, approval?"}
    G -- "Not yet" --> H["Adjust rules/triage/test design"]
    H --> F
    G -- "Yes" --> I["Assign profile per language/project"]
    I --> J["CI quality gate and monitoring"]
```

### 10.1. Do not roll out profile changes to every project at once

A new rule can generate hundreds of findings across a monorepo. Start with:
- One Java/Spring project with clear ownership.
- A defined commit and branch.
- A set of positive/negative fixtures.
- A reviewed set of current open issues.
- A dev team with triage capacity.
- A pilot timeframe and stop conditions.

Expand only once stable. Never change production project profiles without approval.

### 10.2. Shared policy does not mean identical profiles

For example, "no hardcoded credentials" applies across stacks, yet Java, JavaScript, and YAML have distinct rule engines/keys and false-positive patterns. You can have **one governance objective** backed by multiple **language-specific profiles/rules**.

## 11. Selecting Java/Spring Boot rules along critical code paths

A Java profile should be evaluated against **code paths containing real security logic**:
- Spring MVC/WebFlux handlers.
- Authentication filters and security configuration.
- Method-level authorization.
- Service/repository/data access.
- Deserialization and file processing.
- Outbound HTTP integrations.
- Secrets/crypto/session config.
- Exception handling and error messages.

### 11.1. Source – sink – guard matrix

| Processing path | Source | Sink or impact | Guard/defense to verify |
| --- | --- | --- | --- |
| GET report | Query parameters | SQL query builder | Parameterized SQL, identifier allowlist |
| Fetch URL | Request body URL | Outbound HTTP client | Scheme/host/IP/redirect/effective egress restrictions |
| Download file | Path variable | File system read | ID mapping, canonical path, directory policy |
| Update order | Auth principal + object ID | DB write | Object/tenant ownership in service |
| Render HTML | User-supplied text | HTML/DOM | Contextual encoding, safe DOM APIs |
| Issue token | Credentials/session state | Cookie/response | Cookie flags, secure lifecycle, rotation |
| Parse object | Client-controlled serialized content | Object construction | Safe types/parser config |
| Export records | Tenant claims + filters | Queue/export artifact | Tenant scope, worker authorization, signed download |

Select rules where **framework and analyzer actually recognize** patterns. Guards/authorization depending on runtime data need complementary tests.

### 11.2. Do not use controller annotations alone as authorization proof

A handler having `@PreAuthorize` does not prove every path calling the service is safe, especially when:
- The service is called by a scheduled worker.
- A GraphQL resolver bypasses the REST controller.
- Object ID comes from path yet the query lacks tenant scoping.
- An export route checks login only, not ownership.
- A cache returns data under keys missing the principal.

SonarQube can catch some code smells/weakness patterns, yet **business access control requires role/object/tenant oracles**. That is a limit of SAST, not a reason to disable security rules.

## 12. Control comparison example: SQL injection in Java

To check whether a profile/rule covers SQL handling, prepare **two snippets in an isolated lab**, never deploying into real apps.

### 12.1. Dangerous pattern for static reading/evaluation

```java
// Training fixture only; DO NOT use in real applications.
public List<Order> searchUnsafe(Connection connection, String customerId)
        throws SQLException {

    String sql = "SELECT id, total FROM orders WHERE customer_id = '"
            + customerId + "'";

    try (Statement statement = connection.createStatement();
         ResultSet rs = statement.executeQuery(sql)) {
        return collectOrders(rs);
    }
}
```

The point for review is **caller-controlled string concatenated into SQL command text**. A SAST rule may analyze pattern or dataflow from HTTP input to `Statement.executeQuery` depending on engine/config capability.

**Do not send SQLi payloads to a real database** as proof. In the lab, code review and unit tests on query construction are the right first steps.

### 12.2. Fixed pattern using parameter binding

```java
// Illustrative control: bind data instead of concatenating into SQL text.
public List<Order> searchSafe(Connection connection, String customerId)
        throws SQLException {

    String sql = "SELECT id, total FROM orders WHERE customer_id = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, customerId);
        try (ResultSet rs = statement.executeQuery()) {
            return collectOrders(rs);
        }
    }
}
```

This is abbreviated code: `Order`, `collectOrders`, and database setup are omitted. It is not a standalone compilable class. Parameter binding protects **SQL data values**, not table/column names in dynamic queries; identifiers require an allowlist.

### 12.3. Oracle for testing

| Case | Ground truth | Expected conclusion |
| --- | --- | --- |
| SQL-1 | SQL command concatenates request input | Must be detected/reviewed |
| SQL-2 | Parameter binding for data values | Must not report the same SQLi data-value weakness |
| SQL-3 | String concatenation solely for logging | Not automatically SQL injection |
| SQL-4 | Dynamic column replaced via allowlist | Must review allowlist completeness |
| SQL-5 | Query via intermediate helper | Tests interprocedural modeling |
| SQL-6 | Insufficient sanitizer named `sanitize` | Do not trust function names as proof |

If a profile emits 10 findings for SQL-1 and none for SQL-2, count **unique case detection** separately from raw issues. If a rule misses SQL-5, record FN under valid evaluation conditions rather than inferring all Java SQLi is missed.

## 13. Checking cryptography and secrets rules

Other security rule groups to prioritize by context:
- Improper hash/password handling.
- Cryptographic algorithms/modes/key lengths violating policy.
- Predictable randomness in security contexts.
- Bypassed TLS certificate validation.
- Hardcoded credentials or keys.
- Unsafe serialization/deserialization configuration.
- Logging sensitive data.
- Misconfigured access/crypto defaults.

### 13.1. A synthetic hardcoded-credential detection fixture

```java
// Completely synthetic string to test rule; do not use an active credential.
final class TrainingCredentialFixture {
    static final String DEMO_PASSWORD = "not-a-real-credential";
}
```

A scanner may or may not flag this depending on patterns, rule config, and dummy-value filtering. **Do not turn a rule not flagging this string into proof that secret detection is absent**; fixtures must match rule assumptions and be documented.

**Never use real access tokens in test fixtures.** If a real token is found in source/history, revoke/rotate per incident process, not merely closing the issue.

### 13.2. Negative controls matter

An environment variable loaded securely or a placeholder string that is not a real secret can trigger heuristic false positives. Review must distinguish:
- Hardcoded source credentials carrying privileges.
- Config values injected from a secret manager.
- Test-only dummy fixtures.
- Documentation example strings.
- Secrets exposed in Git history even after the current file was fixed.

Depending on goals, SonarQube security rules can be complemented by **dedicated secret scanning and CI policy** to catch credential leaks.

## 14. Security Hotspots: integrating review into an accountable workflow

A quality profile may include rules generating **Security Hotspots**. Activating such rules is only the start; you need a **review workflow**:

1. Receive new hotspot after analysis.
2. Inspect file/line, rule description, and security rationale.
3. Understand which environment and flow use the code.
4. Verify trust boundary, principal, data, network, and controls.
5. If unsafe, create a remediation task and regression test.
6. If safe in context, record evidence and authorized reviewer.
7. Track code changes that invalidate prior conclusions.
8. Check review status against actual metrics/quality gates used.
9. Never bulk-close under deadline pressure.
10. Include review-quality audits, not just review counts.

### 14.1. Review outcomes should be transparent

| Business outcome | Example | Handling |
| --- | --- | --- |
| Needs fix | Crypto config genuinely unsuitable | Create fix, test, and verify |
| Safe with evidence | Runs only in isolated test environment | Store evidence/assumptions |
| Unclear | Missing deployment/network context | Escalate review, do not mark safe yet |
| Duplicate finding | Same code path already tracked | Link root cause and keep audit trail |
| No longer applicable | Code not deployed in target artifact | Record applicability, re-review on build change |

Do not assume UI statuses or specific commands match across versions. Use the exact workflow of the running version and validate reviewer permissions.

### 14.2. "Hotspots reviewed" is not "vulnerabilities fixed"

A project can reach 100% hotspots reviewed while still carrying vulnerabilities; conversely, 0 vulnerability count does not guarantee all hotspots were reviewed. Both metric lines must be explained separately.

## 15. False positives: when should you tune a rule or profile?

A rule may produce FPs because:
- Analyzer has not modeled Spring wrappers, guards, or sanitizers sufficiently.
- Code contains a dangerous pattern yet is unreachable.
- Generated/test code is misclassified.
- A rule config is too broad or parameters are overly sensitive.
- Tool version has a false-positive regression.
- An exception is handled at middleware invisible to the analyzer.
- Source filename/annotations cause mismatched context.

**Do not disable a rule the moment one finding looks wrong.**

### 15.1. Options in priority order

1. **Verify evidence:** is it truly an FP?
2. **Make code clearer:** use safe APIs/guards understood by both humans and analyzers.
3. **Fix root cause of scanner config:** exact source/tests, build, analyzer version.
4. **Tune parameters if rule allows:** with approval and fixtures.
5. **Upgrade/update rule/analyzer** if newer releases resolve the issue.
6. **Record narrow suppression/accepted finding** with rationale, owner, and expiry if policy allows.
7. **Disable rule** only after impact analysis and independent approval, without dropping critical detection.
8. If replaced, map old/new rules and regression-test.

### 15.2. Difference between issue triage and rule deactivation

- Marking **one issue** FP: specific statement about one location/code path.
- **Disabling a rule** in a profile: changes detection across every location/project using that profile.
- **Excluding paths**: skips entire files/modules, potentially hiding multiple weakness types.
- **Lowering severity**: finding stays but may stop blocking the gate.
- **Changing Quality Gate**: alters decision criteria across the entire project.

Blast radius differs vastly. A single FP **is insufficient reason** to disable a rule across all projects.

## 16. Suppressions, exclusions, and accepted risk: dangerous switches

Teams must govern:
- File-level/path exclusions.
- Ignore/suppression annotations or analyzer-supported mechanisms.
- Accepted/false-positive issue classifications.
- Quality profile rule activation.
- Quality gate thresholds.
- Baseline/New Code definitions.
- CI scanner invocation flags.

### 16.1. Dangerous example

If `sonar.exclusions` is widened from `**/generated/**` to `**/src/main/**`, the scanner analyzes less real source. If `src/main` holds authorization and database code, hundreds of alerts vanishing **is not remediation**.

A **profile change** can have a similar effect: disabling 20 security rules turns the dashboard green. Check:
- Effective active rule inventory.
- Scanned vs expected files/modules.
- Lost rule IDs.
- Changed rule severities/types/parameters.
- Raw vs suppressed findings.
- Reviewer approval and reason.
- Impact on confirmed positive fixtures.

### 16.2. Policy for narrow exceptions

An **internal** exception record might contain:

```yaml
# Internal governance structure; NOT a SonarQube schema.
exceptions:
  - id: "APPSEC-EX-013"
    project: "orders-service"
    rule_key: "record-actual-rule-key"
    finding_fingerprint: "record-actual-fingerprint"
    source_path: "src/main/java/example/orders/ReportTitle.java"
    reason: "false-positive-confirmed-by-dataflow-review"
    evidence: "review-ticket-and-test-case"
    requested_by: "service-developer"
    approved_by: "independent-appsec-reviewer"
    expires_at: "approved-date"
    reevaluate_on:
      - "code-changed"
      - "analyzer-updated"
```

**This YAML does not create an exception inside SonarQube.** Permissions/approvals must be verified by a trusted governance system; someone able to edit `approved_by` to their own name does not constitute real approval.

## 17. Profile inheritance and upstream changes

If a custom profile inherits from built-in/parent:
- Parent can update when analyzers/rules change.
- Added/removed/modified rules can alter the effective list.
- Overrides in child can create divergence.
- Severity/parameter changes require checking version semantics.
- Newer query/rule engines can alter finding counts.
- A deprecated rule may have a replacement.

If using an independent **copy**:
- Do not assume it receives upstream updates.
- Team must review new security rules manually.
- Legacy deprecated rules may linger longer than needed.
- A periodic "upstream vs custom diff" process is required.

### 17.1. Testing after upgrading SonarQube/analyzers

1. Pin/record before and after versions.
2. Export/record active rule inventory (via authorized UI/API).
3. Compare rule keys, activation, parameters, and metadata.
4. Run same source revision/fixture set if feasible.
5. Measure TP/FP/FN on ground truth.
6. Check parsing/metrics/quality gate mapping.
7. Check new/deprecated rules and remediation guidance.
8. Review false-positive regressions.
9. Have a rollback/mitigation plan if changes cause noise/coverage loss.
10. Do not merge solely because total issues dropped.

## 18. Quality profile is not quality gate: concrete example

Suppose a project uses a Java profile containing rules for SQL injection, crypto, and secret handling, while the quality gate evaluates conditions on **New Code**.

A report may show:
- 2 new security issues.
- 5 legacy security issues in baseline.
- 3 Security Hotspots needing review.
- Quality Gate PASS or FAIL depending on actual conditions.

Do not infer from these numbers alone that the gate will FAIL. Configured conditions/metrics and version semantics vary.

### 18.1. Separate three questions during triage

1. **Rule coverage:** Which checks is the profile loading?
2. **Analysis integrity:** Did checks run on the right code version and scope?
3. **Gate decision:** Which conditions govern pass/fail?

If (1) or (2) is missing, **a green gate lacks assurance value**, even if the engine processed results cleanly.

### 18.2. "New Code" does not replace security history

Many organizations focus gates on **New Code** to avoid blocking all work due to legacy debt. This can be a sound governance strategy, yet:
- Old findings can still pose severe risks.
- The New Code definition must be verified/recorded.
- Refactoring/branch/period settings can shift how findings are classified new/old.
- A regressed fixed issue may need reopening.
- Never use New Code policy to hide an actively exploited vulnerability.
- Legacy backlog needs its own owner, SLA, and plan.

Default conditions and metric names can vary by version. Do not state "every gate always blocks on any vulnerability" without reading the actual configuration.

## 19. Setting quality gate conditions based on evidence and policy

A safe gate may require:
- Completed analysis matching the exact source revision.
- Approved profile revisions.
- Coverage across critical languages/modules.
- Mandatory security rules not unauthorizedly dropped/downgraded.
- No new vulnerabilities in New Code violating risk policy.
- Critical Security Hotspots reviewed per workflow.
- Other coverage/test/duplication metrics if part of engineering policy.
- Exceptions/accepted risks handled with approval and expiry.
- Scanner/server errors not converted into "0 issues".

### 19.1. Descriptive policy template, not direct SonarQube config

```yaml
# Illustrative policy-as-code, NOT a SonarQube Server schema.
sonarqube_security_gate_contract:
  approved_profile:
    java: "company-java-security"
    typescript: "company-ts-security"
  required_evidence:
    source_revision_matches_build: true
    mandatory_modules_analyzed: true
    security_rules_loaded: true
    background_analysis_completed: true
    scanner_errors_absent: true
  risk_decision:
    block_unaccepted_new_high_impact_issues: true
    hotspots_require_review_as_defined: true
    existing_backlog_requires_separate_owner: true
  governance:
    rule_disable_requires_independent_approval: true
    expanded_exclusions_require_review: true
    exceptions_require_evidence_and_expiry: true
  integrations:
    sast: ["SonarQube", "Semgrep", "CodeQL"]
    dast: ["ZAP"]
    api_authorization_tests: "independent-oracle"
```

**SonarQube does not read this template directly**, nor does it claim the gate UI has these exact fields. Implementation teams must map into available metrics/conditions and add **external CI validation** for checks SonarQube does not support directly.

### 19.2. Do not rely solely on scanner exit code

The scanner may:
- Upload data successfully.
- Leave the server still processing.
- Result in a final Quality Gate FAIL.
- Emit warnings/unsupported-rule notices.
- Scan incomplete modules due to config.

CI must **wait for/query the quality gate of the exact run/analysis**, while also verifying provenance and coverage per contract. Never use `|| true` to fake a passing security gate step.

## 20. Configuring Java/Spring analysis in CI: role-accurate skeleton

To evaluate a profile, you need a **real** analysis run on source/build at the exact revision. For a Maven Wrapper project, an illustrative CI step can be structured as:

```bash
#!/usr/bin/env bash
# Reference example; run only in CI authorized for SonarQube.
set -Eeuo pipefail

: "${SONAR_TOKEN:?Missing authorized SonarQube token}"
: "${SONAR_HOST_URL:?Missing SonarQube server URL}"

./mvnw -B verify

./mvnw -B sonar:sonar \
  -Dsonar.projectKey=orders-api \
  -Dsonar.host.url="$SONAR_HOST_URL" \
  -Dsonar.qualitygate.wait=true
```

**Important notes on the example:**
- The two environment checks at the top must abort execution if token or URL is missing; never print token values in logs.
- `SONAR_TOKEN` must come from CI's secret store, never hardcoded or logged.
- Exact goal/plugin name, Maven plugin version, and auth passing must be checked against the **SonarScanner for Maven**/SonarQube version used by the organization. In real projects, **pin the scanner plugin/version** per policy.
- `sonar.qualitygate.wait=true` is an example gate-wait config supported in compatible scanners/workflows; do not assume identical behavior across all versions/editions.
- `verify` is a Maven lifecycle phase, not guaranteeing every module/build profile built properly if project config is broken.
- No real Maven Wrapper/project files exist in this lesson; this is a **skeleton**, not executed during authoring.
- Network/permissions/analysis-processing errors and gate conditions must be handled explicitly, not just checking an arbitrary command's exit code.

### 20.1. Why must analysis bind to the exact commit?

If a PR updates `OrderService` at commit C, yet the scanner runs on image/source from commit B, findings will not match current changes. Reports should include:
- CI run ID.
- Actual checked-out commit SHA.
- Build artifact identity.
- Scanner version.
- SonarQube project key.
- Effective profile names/versions per language.
- Quality gate result of **that exact analysis**.
- Actually analyzed files/modules.
- Exclusions/coverage gaps.

Branch names or mutable `latest` tags alone do not guarantee provenance.

### 20.2. PR/branch analyses vary by deployment

PR/branch analysis, features, tokens/permissions, and UI navigation can depend on **SonarQube Server/Cloud, edition, and version**. Before deciding a profile for PR gates, check:
- Entitlement for PR analysis feature.
- SCM integration and commit metadata.
- How New Code is determined.
- When quality gate status updates.
- Which checks are mandatory in branch protection.
- What happens on scanner failure or incomplete analysis.

Do not copy `sonar.pullrequest.*` or `sonar.branch.*` flags from a blog without verifying your running version supports them and CI is configured accurately.

## 21. Scanner configuration must not decide profiles via PR-controlled files

An operational risk occurs when code editors simultaneously edit:
- `sonar-project.properties`.
- Maven/Gradle scanner configuration.
- `sonar.exclusions` / source inclusions.
- CI workflow.
- Quality gate polling script.
- Rule/security profile mapping if permitted.
- Credentials and policy registry pointers.

A PR introducing a new bug can bundle a change **narrowing analysis scope**. To prevent self-bypassing gates:
1. Maintain **trusted policies** and effective profile reviews.
2. Protect workflow/SCM settings and code owners.
3. Scope scanner tokens to required permissions; never give profile-admin rights to untrusted PRs.
4. Check before/after exclusions and scanned source groups.
5. Never execute untrusted scripts with server admin credentials.
6. Record scanner property sources and actual override values.
7. Separate the **policy governance gate** from the **finding gate**.

### 21.1. Appropriate role separation

| Role | Responsibility | Should not be allowed unilaterally |
| --- | --- | --- |
| Developer | Propose rule changes, supply test/FP evidence | Disable shared security policy to pass a PR |
| AppSec rule owner | Triage and approve rule activation, parameters | Unilaterally accept all product risks |
| Service owner | Supply business context/response plan | Edit shared security profiles without review |
| SonarQube administrator | Manage permissions, profiles, server config | Use admin tokens for unreviewed PR code |
| CI/platform owner | Run trusted scanner/evaluator, protect required checks | Let PR alter status to report pass |
| Risk approver | Approve exceptions within authority | Approve indefinite wildcard suppressions |

UI profile-editing paths must require proper permissions; labels like `admin` or `AppSec` alone do not prove **independent approval** without audit trails.

## 22. Process-level administration guide

Because menu names change by version, do not hard-code a sequence of clicks. An authorized administrator can perform:

1. Open project and identify **analyzed languages**.
2. Inspect effective **Quality Profiles** applied to the project, including defaults if any.
3. Open profile/rule administration page per granted permissions.
4. Filter by **language**, **security classification**, **CWE/tag**, and activation status.
5. Read each rule's description, severity/impact, remediation, and metadata.
6. Identify built-in baseline and supported custom model (extend/copy) for the running version.
7. Create a custom profile with clear **owner/name/versioning**.
8. Activate/tune reviewed rules; avoid bulk rule deletion.
9. Record effective rule inventory and **diff** against the old profile.
10. Assign profile to the right language/project per permissions.
11. Rerun analysis on **the same commit and build** to compare.
12. Review TP/FP/FN, Security Hotspots, gate, and scan coverage.
13. Roll out after approval and monitor affected projects.

**Do not assume a change took effect** just because the UI reports save success: verify profile assignment, reanalysis, and effective loaded rules afterward.

### 22.1. What not to do

- Change the default profile for all projects without checking impact.
- Spawn numerous per-team profiles lacking owners/expiry.
- Disable rules to improve ratings or pass red quality gates.
- Lower severities to avoid blockers without changing code.
- Exclude all of `src/main` because of high legacy issue counts.
- Apply the same Java profile to a polyglot project while ignoring the frontend.
- Use a built-in profile name as security certification proof.
- Copy a profile and never review upstream security updates.

## 23. Test profiles on the same source revision and same source scope

A fair evaluation requires:
- **Profile A** (current).
- **Profile B** (proposed).
- Same commit/source modules.
- Same analyzer/plugin version and scanner props (except profile).
- Same build/extraction status.
- Same issue classification and triage protocol.
- Same positive/negative cases, including held-out cases.
- Same New Code/scope definitions when comparing gates.
- Recorded profile contents at scan time.

### 23.1. Comparison report template

| Illustrative indicator | Profile A | Profile B |
| --- | ---: | ---: |
| Active Java security rules | 65 | 72 |
| Required modules analyzed | 7/7 | 7/7 |
| Confirmed positive fixtures detected | 8/12 | 10/12 |
| Confirmed negative fixtures flagged | 4/12 | 3/12 |
| Unique confirmed security root causes | 9 | 11 |
| Raw security findings | 38 | 44 |
| Unreviewed hotspots | 6 | 8 |
| Human triage hours | 7 | 8 |
| Scanner/analysis errors | 0 | 0 |

**Numbers are completely hypothetical**, not representing real SonarQube runs. You cannot conclude B is strictly better just because it has 72 rules; its strength lies in detecting 2 more fixtures/root causes with manageable noise/time. Inspect **severity/impact of missed cases** and uncertainty.

### 23.2. Do not count Hotspot counts as FP counts

A hotspot requiring review does not mean false positive. Hotspots may turn out safe, need fixes, or await review; use separate **review outcomes** rather than adding 8 directly into FP.

### 23.3. Higher rule count may not increase coverage

Two rules may match the same pattern. A new rule may target a language version unused in the repo. A rule lacking positive controls may be ineffective on the codebase. **Effective detection on cases** and analysis integrity matter more than count.

## 24. Positive/negative fixtures: foundation to verify rules really work

A fixture suite should contain:
- **Positive**: code intentionally containing a weakness in the lab.
- **Negative**: code fixing the root cause or looking-unsafe-but-safe.
- **Hard positive**: wrappers, callbacks, framework paths.
- **Hard negative**: valid sanitizers/guards hard to recognize.
- **Not applicable**: test-only or undeployed code, to distinguish.
- **Unknown**: insufficient ground truth; do not force into FP.
- **Regression**: pre- and post-remediation code.
- **New language/framework cases** when projects upgrade versions.

### 24.1. Do not measure TP, FP, FN by raw issues

| Ground truth case | Rule/profile alerts | Rule/profile silent |
| --- | --- | --- |
| Vulnerable | **TP** | **FN**, if analysis/scope valid |
| Safe for tested path | **FP** | **TN**, in negative control set |

Cases **not analyzed** due to missing modules/config errors must be marked `UNCOVERED`, never counted as TN. When reporting detection rates, show coverage and sample size independently.

### 24.2. Precision and recall on a case set

\[
\mathrm{Precision}=\frac{TP}{TP+FP},\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

If a profile yields TP=10, FP=2, FN=2:
- Precision = 10/12 ≈ **83.3%**.
- Recall = 10/12 ≈ **83.3%**.

Yet only on that **specific test set**. Do not generalize SonarQube as achieving 83.3% precision across all projects. If a denominator is 0, record `N/A` instead of assigning 100%.

## 25. Triaging rule alerts in Spring: an authorization example

Suppose an API accepts `orderId` and calls a repository:

```java
// Conceptual teaching fixture: missing object ownership check.
public OrderDto getOrderUnsafe(long orderId) {
    Order order = orderRepository.findById(orderId)
            .orElseThrow(NotFoundException::new);
    return mapper.toDto(order);
}
```

In many multi-tenant systems, lacking an **owner/tenant predicate** can lead to BOLA if callers can retrieve another user's object. However, if permissions are enforced in another layer, this isolated snippet alone does not prove exploitability.

### 25.1. Version with tenant constraint at data access

```java
// Illustrative: tenantId must come from authenticated principal,
// never blindly from client query parameters or headers.
public OrderDto getOrderScoped(long orderId, AuthenticatedUser user) {
    Order order = orderRepository
            .findByIdAndTenantId(orderId, user.tenantId())
            .orElseThrow(NotFoundException::new);

    return mapper.toDto(order);
}
```

Repository methods and types are hypothetical, not a standalone compilable Java file. A real system requires:
- Valid role/method permissions.
- Tenant ID derived from a trusted source.
- Scoping for updates/lists/exports and background workers.
- Tenant-scoped cache keys where needed.
- Row-level/DB policies if part of design.
- Negative tests A→B2 and positive tests A→A1.

### 25.2. Will SonarQube definitely flag the first snippet?

**Cannot be guaranteed.** Business-object authorization depends on principal/data ownership and call flows; a version's rule metadata may check only certain patterns. Exercises should use:
1. Source review to identify root causes.
2. SonarQube rule/config inventory to check if a detector applies.
3. Semgrep/CodeQL heuristics where appropriate.
4. **API tests with two principals, two objects** as oracle.
5. ZAP supporting traffic/context, without assuming an object ownership model.

A scanner staying silent on the first snippet **does not prove the code is safe**. Conversely, a rule flagging the second snippet needs multi-layer review to avoid FPs.

## 26. Combining SonarQube with Semgrep and CodeQL

Using multiple SAST tools can help, yet **incremental capability** must be measured:
- SonarQube helps govern profiles/rules/issues/hotspots/quality gates.
- Semgrep helps run custom rules and checks via supported code patterns/taint capabilities.
- CodeQL can provide dataflow queries over extracted databases via query packs.
- Tools may flag the same weakness at different source points.
- No tool replaces runtime/authorization review requirements.

### 26.1. Computing incremental coverage

Suppose 15 confirmed root causes exist:
- SonarQube profile finds 9.
- Semgrep finds 8.
- Overlap is 6.

Then the SAST root-cause union is 9 + 8 − 6 = **11/15**, meaning 2 added over SonarQube alone, and 4 still missed by both tools. This is an **arithmetic example**, not a product benchmark.

When adding CodeQL, map carefully by case/root cause to avoid double-counting. An issue can have multiple source/sink paths and multiple owners; do not merge two independent vulnerabilities just because they share a CWE.

### 26.2. When to prefer simplifying the toolchain?

If two tools produce nearly identical true positives while the second adds heavy false positives or runtime cost, teams can:
- Keep the second tool nightly/advisory.
- Run only rule groups where the second tool catches additional TPs.
- Share triage mappings.
- Improve custom rule quality in the primary tool.
- Re-verify on held-out cases before removing.

Do not drop a tool solely for "many overlapping alerts" if it catches **certain critical paths** the other misses.

## 27. DAST/ZAP verifies hypotheses SAST cannot conclude

A quality profile may catch security configs in source, yet a **runtime proxy** can alter behavior. ZAP or HTTP integration tests on staging can supplement:
- Actual `Set-Cookie` `Secure`, `HttpOnly`, `SameSite`.
- Runtime-emitted CSP/CORS/headers.
- Redirect/auth flows.
- Certain HTTP input-handling vulnerabilities on reachable endpoints.
- Exposure of API operations and session context.

### 27.1. Do not claim "ZAP catches all BOLA"

BOLA requires knowing **object owners and roles**. A dedicated test program must:
1. Seed buyers A/B and objects A1/B2 in isolated staging.
2. Confirm A reads A1 and B reads B2 legitimately.
3. Attempt A reading B2 using A's valid session.
4. Verify the response does not leak B2.
5. For write flows, verify no unauthorized side effect occurs.
6. Check service/export/GraphQL/worker paths in scope.

If ZAP does not supply that oracle itself, A/B outcomes belong to **independent API authorization tests**. Do not count them under "ZAP automatic true positives".

### 27.2. Never active-scan production to "fill coverage"

Active DAST probes can affect state, queues, email, payments, uploads, and availability. Run only with scope/approval, synthetic data, rate/concurrency budgets, stop conditions, and cleanup. When unsafe, record **NOT_TESTED_SAFETY_CONSTRAINT** and use an appropriate integration/manual plan.

## 28. SonarQube in CI/CD: multi-layer security gate

A trustworthy pipeline may look like:

```mermaid
flowchart TD
    A["PR source + trusted scanner config"] --> B["Build/test + SonarQube analysis"]
    B --> C{"Exact commit/modules/profile and analysis complete?"}
    C -- "No" --> X["INCOMPLETE/BLOCK; do not report 0 issues"]
    C -- "Yes" --> D["Fetch quality gate decision"]
    D --> E{"Unauthorized profile/rule/exclusion change?"}
    E -- "Yes" --> Y["POLICY_REVIEW_REQUIRED"]
    E -- "No" --> F{"Findings / Hotspots meet policy?"}
    F -- "No" --> Z["FIX / TRIAGE / REVIEW"]
    F -- "Yes" --> G["PASS with scope/limitations"]
    G --> H["Staging ZAP/API tests if plan requires"]
```

### 28.1. Three gates to distinguish

- **Integrity gate:** scanner/build/server analysis actually ran completely.
- **Governance gate:** profile/rule/threshold/ignore configs are valid and approved.
- **Finding gate:** quality and risk in results meet policy.

A green check from SonarQube **does not replace** independent integrity/governance checks if SonarQube's gate cannot fully express organizational policy.

### 28.2. Path when scanner errors

If scanner fails or server processing times out:
- Record `SCANNER_ERROR` or `ANALYSIS_INCOMPLETE`.
- Save token-redacted logs and report metadata (if any).
- Never fabricate an empty JSON `issues: []`.
- Never claim vulnerability count 0.
- Clean up temporaries within scope.
- Set a retry budget and owner, never loop indefinitely.
- For emergency releases, use **explicit emergency authorization** with audit, never turning a failed scan into security PASS.

## 29. Governance: changing a quality profile is changing security policy

A profile is a configuration affecting **dozens of projects**. A change should record:
- Ticket/change ID.
- Modified rule keys or parameters.
- Affected projects/languages.
- Purpose: expand coverage, fix FP, replace deprecated rule, update policy.
- Before/after evidence and test fixtures.
- Which findings will disappear/newly appear.
- Scanner/analyzer version and rule descriptions.
- Service owner and independent security reviewer.
- Effective date, rollback plan, monitoring.
- Audit record of approver and applier.

### 29.1. Four changes requiring strict control

1. **Disable security rule:** removes a detection class, affecting future findings.
2. **Severity downgrade:** alters prioritization/gate even though the weakness remains unfixed.
3. **Expanded exclusion:** drops entire code paths from analysis.
4. **Gate threshold relaxation:** same findings yield PASS more easily.

None of these changes is remediation. A noisy rule should be triaged/tuned/tested, not disabled immediately across all projects.

### 29.2. Block self-approval

The author modifying code containing a finding **should not unilaterally decide** to disable a rule and apply that profile to their own PR. Separate:
- Developer proposes.
- AppSec/rule owner evaluates detection trade-offs.
- CI/admin holds apply rights.
- Risk owner accepts exceptions if needed.
- Auditor can trace changes.

Exact UI features/permissions depend on deployment. What matters is an **enforceable permission workflow**, not a paper checklist.

## 30. Profile drift after tool and analyzer upgrades

A subtle issue is **configuration drift**:
- Built-in profile updates active rule count.
- Custom profile falls out of sync with upstream.
- Plugin/analyzer adds rules or removes deprecated rules.
- Rule classification/severity changes semantics across versions.
- Project changes default profile without anyone recording it.
- Rule parameter edited to reduce matches.
- Scan scope changed while everyone blames the profile.
- An integration reads an obsolete quality gate metric after migration.

### 30.1. Which indicators to track?

| Indicator | Meaning | Watch out for |
| --- | --- | --- |
| Active security rule count | Number of enabled rules | Does not measure actual coverage |
| Required rule keys present | Policy-mandated rules still present | Rule key renames/replacements |
| Effective profile per project/language | Project uses right policy | Default/profile drift |
| Analyzer version | Engine behavior changes | FP/FN drift |
| New findings per root cause | Detection impact | Duplicates from line shifts |
| Security Hotspot review backlog | Review capacity | Auto-marking safe without evidence |
| Disabled/deprecated rules | Reduced rule coverage | Missing replacements |
| Excluded source paths | Altered scope | Excluding business-critical modules |
| Scanner/processing errors | Workflow reliability | Fake 0 reports |
| FP rate on fixtures | Precision regression | Needs rule tuning |
| FN rate on fixtures | Coverage regression | Positive controls lose detection |
| Profile change approvals | Governance integrity | Self-approval |

### 30.2. Post-upgrade verification workflow

1. Save pre-update snapshot.
2. Read release/migration notes for the exact version in deployment workflow.
3. Diff rule inventory and effective profile assignments.
4. Rerun golden fixtures on the same source/build.
5. Inspect whether metrics/security hotspot behavior changed semantics.
6. Check parser/SARIF/API integrations for errors.
7. Explain every new or disappeared finding.
8. Confirm scan coverage did not change unexpectedly.
9. Review admin permissions/config changes.
10. Finalize rollout, rollback, and post-upgrade monitoring.

## 31. Hypothetical scenario: a profile with more rules detects fewer issues

Project A has:
- Old profile: 70 active security rules.
- New profile: 85 active security rules.
- Same source commit, yet the new profile has a critical SQLi rule disabled.
- Several new rules are mostly low-relevance style/config checks.
- The new Quality Gate is easier to pass because thresholds changed.

Saying "85 > 70 so it's better" is wrong.

**Check:**
- Required rule keys.
- Are SQLi positive controls still detected?
- Are new rules truly within security scope?
- Did gate conditions change?
- Did source scope/analysis stay constant?
- Are critical root causes still detected?
- Did another remediation alter code?

Given identical code and a disabled SQLi rule, fewer findings **do not prove reduced risk**.

## 32. Offline Python lab: detecting profile downgrade

The lab below **does not access SonarQube, make network calls, or change any profile**. It only checks synthetic before/after effective profile data. Its goal is to detect:
- Rules removed from the active set.
- Security rules disabled.
- Rule priority lowered on an **internal scale**.
- Parameters changed without review.
- Language/required scope changed.
- Mandatory source groups dropped.
- Rule keys lost due to unmapped renames.

**Do not use SonarQube severities as default 0–3 integers**: `priority` levels in code are an **internal training policy**, not real SonarQube fields/APIs.

### 32.1. Data and algorithm

```python
# training_sonarqube_profile_diff.py
from dataclasses import dataclass, replace
import unittest


@dataclass(frozen=True)
class RuleSnapshot:
    key: str
    language: str
    enabled: bool
    security_related: bool
    policy_priority: int
    parameters_digest: str


@dataclass(frozen=True)
class ProfileSnapshot:
    name: str
    language: str
    required_source_groups: frozenset[str]
    rules: tuple[RuleSnapshot, ...]


def compare_profiles(
    old: ProfileSnapshot,
    new: ProfileSnapshot,
) -> set[str]:
    flags: set[str] = set()

    if old.language != new.language:
        flags.add("LANGUAGE_CHANGED")

    if not old.required_source_groups.issubset(
        new.required_source_groups
    ):
        flags.add("REQUIRED_SOURCE_SCOPE_REDUCED")

    old_rules = {rule.key: rule for rule in old.rules}
    new_rules = {rule.key: rule for rule in new.rules}

    if len(old_rules) != len(old.rules):
        flags.add("DUPLICATE_OLD_RULE_KEYS")
    if len(new_rules) != len(new.rules):
        flags.add("DUPLICATE_NEW_RULE_KEYS")

    for key, before in old_rules.items():
        after = new_rules.get(key)

        if after is None:
            if before.security_related and before.enabled:
                flags.add("SECURITY_RULE_REMOVED")
            else:
                flags.add("RULE_REMOVED_REVIEW")
            continue

        if before.language != after.language:
            flags.add("RULE_LANGUAGE_CHANGED")

        if before.security_related and before.enabled:
            if not after.enabled:
                flags.add("SECURITY_RULE_DISABLED")
            if after.policy_priority < before.policy_priority:
                flags.add("SECURITY_PRIORITY_DOWNGRADE")
            if not after.security_related:
                flags.add("SECURITY_CLASSIFICATION_REMOVED")

        if before.parameters_digest != after.parameters_digest:
            flags.add("PARAMETER_CHANGE_REVIEW")

    return flags


def sample_profile(**updates) -> ProfileSnapshot:
    rule = RuleSnapshot(
        key="java:SAMPLE_SECURITY_RULE",
        language="java",
        enabled=True,
        security_related=True,
        policy_priority=3,
        parameters_digest="p1",
    )
    defaults = {
        "name": "company-java-security",
        "language": "java",
        "required_source_groups": frozenset({"auth", "orders"}),
        "rules": (rule,),
    }
    defaults.update(updates)
    return ProfileSnapshot(**defaults)


class ProfileDiffTests(unittest.TestCase):
    def test_same_profile_has_no_flags(self):
        p = sample_profile()
        self.assertEqual(compare_profiles(p, p), set())

    def test_security_rule_removed(self):
        self.assertIn(
            "SECURITY_RULE_REMOVED",
            compare_profiles(sample_profile(), sample_profile(rules=())),
        )

    def test_security_rule_disabled(self):
        p = sample_profile()
        replacement = replace(p.rules[0], enabled=False)
        self.assertIn(
            "SECURITY_RULE_DISABLED",
            compare_profiles(p, replace(p, rules=(replacement,))),
        )

    def test_security_priority_downgrade(self):
        p = sample_profile()
        replacement = replace(p.rules[0], policy_priority=1)
        self.assertIn(
            "SECURITY_PRIORITY_DOWNGRADE",
            compare_profiles(p, replace(p, rules=(replacement,))),
        )

    def test_rule_parameter_change_needs_review(self):
        p = sample_profile()
        replacement = replace(p.rules[0], parameters_digest="p2")
        self.assertIn(
            "PARAMETER_CHANGE_REVIEW",
            compare_profiles(p, replace(p, rules=(replacement,))),
        )

    def test_source_scope_reduction_blocked(self):
        p = sample_profile()
        new = replace(
            p,
            required_source_groups=frozenset({"auth"}),
        )
        self.assertIn(
            "REQUIRED_SOURCE_SCOPE_REDUCED",
            compare_profiles(p, new),
        )

    def test_language_change_flagged(self):
        p = sample_profile()
        self.assertIn(
            "LANGUAGE_CHANGED",
            compare_profiles(p, replace(p, language="typescript")),
        )

    def test_rule_language_changed(self):
        p = sample_profile()
        replacement = replace(p.rules[0], language="javascript")
        self.assertIn(
            "RULE_LANGUAGE_CHANGED",
            compare_profiles(p, replace(p, rules=(replacement,))),
        )

    def test_rule_security_type_removed(self):
        p = sample_profile()
        replacement = replace(p.rules[0], security_related=False)
        self.assertIn(
            "SECURITY_CLASSIFICATION_REMOVED",
            compare_profiles(p, replace(p, rules=(replacement,))),
        )

    def test_extra_rule_is_not_downgrade(self):
        p = sample_profile()
        additional = RuleSnapshot(
            "java:ANOTHER_SECURITY_RULE", "java", True, True, 2, "p1"
        )
        new = replace(p, rules=p.rules + (additional,))
        self.assertEqual(compare_profiles(p, new), set())

    def test_duplicated_rule_keys_are_rejected_for_review(self):
        p = sample_profile()
        new = replace(p, rules=p.rules + p.rules)
        self.assertIn(
            "DUPLICATE_NEW_RULE_KEYS",
            compare_profiles(p, new),
        )

    def test_removed_non_security_rule_still_reviewed(self):
        old = sample_profile(
            rules=(
                RuleSnapshot(
                    "java:STYLE_RULE", "java", True, False, 1, "p1"
                ),
            )
        )
        new = replace(old, rules=())
        self.assertIn(
            "RULE_REMOVED_REVIEW",
            compare_profiles(old, new),
        )


if __name__ == "__main__":
    unittest.main()
```

If learners save the file in a **separate lab environment** with a suitable Python installation, they can run:

```bash
python -m unittest -v training_sonarqube_profile_diff
```

**Not executed during authoring.** This model is only a **heuristic diff**, not a real product engine:
- It does not fetch data from SonarQube.
- Does not validate version/edition/analyzer.
- Does not check rules actually executed on source.
- Does not analyze pattern semantics or CWE coverage.
- Does not distinguish legitimate renames from missing rules.
- Does not check version-specific severity mapping.
- Does not detect an exclusion changed elsewhere if absent from the snapshot.
- Does not verify approvals/signatures.
- Does not prevent time-of-check/time-of-use gaps between diff and profile application.
- Contains no Quality Gate blocking logic.

In real deployment, read effective profiles via **product-supported UI/API** tied to project/language/version; any critical difference requires authorized review.

## 33. Offline lab: scan quality must suffice before scoring rules

A profile with ample security rules yet a scanner failing to analyze target source will not yield meaningful results.

### 33.1. Simulated decision evaluator

```python
# training_sonarqube_gate.py
from dataclasses import dataclass
import unittest


@dataclass(frozen=True)
class Evidence:
    correct_commit: bool
    approved_profile: bool
    required_rules_active: bool
    mandatory_modules_analyzed: bool
    background_processing_complete: bool
    report_valid: bool
    issue_count_known: bool
    blocking_findings: int
    hotspot_review_complete: bool


def gate_decision(e: Evidence) -> str:
    if not e.approved_profile or not e.required_rules_active:
        return "BLOCK_PROFILE_INTEGRITY"

    if not e.correct_commit:
        return "BLOCK_COMMIT_MISMATCH"

    if not e.mandatory_modules_analyzed:
        return "BLOCK_COVERAGE_GAP"

    if not e.background_processing_complete or not e.report_valid:
        return "BLOCK_ANALYSIS_INCOMPLETE"

    if not e.issue_count_known or e.blocking_findings < 0:
        return "BLOCK_UNKNOWN_RESULT"

    if not e.hotspot_review_complete:
        return "BLOCK_HOTSPOT_REVIEW_REQUIRED"

    if e.blocking_findings > 0:
        return "BLOCK_FINDINGS"

    return "PASS_WITH_VERIFIED_SCOPE"


def good_evidence(**updates) -> Evidence:
    data = {
        "correct_commit": True,
        "approved_profile": True,
        "required_rules_active": True,
        "mandatory_modules_analyzed": True,
        "background_processing_complete": True,
        "report_valid": True,
        "issue_count_known": True,
        "blocking_findings": 0,
        "hotspot_review_complete": True,
    }
    data.update(updates)
    return Evidence(**data)


class ProfileGateTests(unittest.TestCase):
    def test_full_good_evidence_passes(self):
        self.assertEqual(
            gate_decision(good_evidence()),
            "PASS_WITH_VERIFIED_SCOPE",
        )

    def test_unapproved_profile_blocks(self):
        self.assertEqual(
            gate_decision(good_evidence(approved_profile=False)),
            "BLOCK_PROFILE_INTEGRITY",
        )

    def test_disabled_required_rule_blocks(self):
        self.assertEqual(
            gate_decision(good_evidence(required_rules_active=False)),
            "BLOCK_PROFILE_INTEGRITY",
        )

    def test_wrong_commit_blocks(self):
        self.assertEqual(
            gate_decision(good_evidence(correct_commit=False)),
            "BLOCK_COMMIT_MISMATCH",
        )

    def test_missing_module_blocks(self):
        self.assertEqual(
            gate_decision(good_evidence(mandatory_modules_analyzed=False)),
            "BLOCK_COVERAGE_GAP",
        )

    def test_server_processing_incomplete_blocks(self):
        self.assertEqual(
            gate_decision(
                good_evidence(background_processing_complete=False)
            ),
            "BLOCK_ANALYSIS_INCOMPLETE",
        )

    def test_invalid_report_blocks(self):
        self.assertEqual(
            gate_decision(good_evidence(report_valid=False)),
            "BLOCK_ANALYSIS_INCOMPLETE",
        )

    def test_unknown_count_not_zero(self):
        self.assertEqual(
            gate_decision(good_evidence(issue_count_known=False)),
            "BLOCK_UNKNOWN_RESULT",
        )

    def test_unreviewed_hotspot_blocks_in_this_policy(self):
        self.assertEqual(
            gate_decision(good_evidence(hotspot_review_complete=False)),
            "BLOCK_HOTSPOT_REVIEW_REQUIRED",
        )

    def test_blocking_finding_blocks(self):
        self.assertEqual(
            gate_decision(good_evidence(blocking_findings=1)),
            "BLOCK_FINDINGS",
        )

    def test_negative_count_invalid(self):
        self.assertEqual(
            gate_decision(good_evidence(blocking_findings=-1)),
            "BLOCK_UNKNOWN_RESULT",
        )


if __name__ == "__main__":
    unittest.main()
```

Standalone lab command:

```bash
python -m unittest -v training_sonarqube_gate
```

**Unit tests were not executed during authoring.** This policy deliberately requires completing hotspot review **before gate PASS**; that is an exercise choice, **not claiming SonarQube's default built-in gate has those exact semantics**.

Booleans are trustworthy only when sourced from **independently verified origins**, not PRs self-reporting `approved_profile=True` or `required_rules_active=True`.

## 34. Using both labs to test common failure patterns

| Test | Profile diff lab | Gate lab |
| --- | --- | --- |
| Dropping a security rule | Detects removed/disabled | Blocks missing required rule |
| Lowering internal priority | Detects downgrade | Requires governance approval |
| Narrowing source scope | Detects reduced scope snapshot | Blocks missing mandatory modules |
| Wrong source commit | Out of scope | Blocks mismatch |
| Partial scanner/server | Out of scope | Blocks incomplete |
| Insufficient hotspot review | Out of scope | Blocks per lab policy |
| Unknown raw findings | Out of scope | Blocks unknown result |
| Identical profile | No downgrade flags | Still requires analysis evidence |

**Passing one test does not prove the production gate is right.** It helps verify design invariants. Integration testing in an authorized environment is needed before making it a required gate.

## 35. Evaluation matrix for selecting a profile on a sample project

Suppose an enterprise has:
- Java 21/Spring Boot backend.
- React frontend.
- PostgreSQL and object storage.
- APIs for buyer/support/admin.
- Staging test accounts with roles/tenants.
- Bounded PR CI budget.
- Security policy prioritizing SQLi, SSRF, secrets, and BOLA.

Three options exist:
- **A:** Language-appropriate built-in profiles, no custom rules.
- **B:** Custom Java profile inherited/copied from baseline, enabling several reviewed security rules; frontend keeps its own profile.
- **C:** B combined with Semgrep custom rules, deep CodeQL, and staging/API ZAP tests.

### 35.1. Mandatory questions before scoring

1. Is any necessary rule disabled in this option?
2. Is language/profile assignment accurate?
3. Do scanner/build/server run completely?
4. Are there owners and approved configs?
5. Are there high-impact risk scenarios lacking verification techniques?
6. Are DAST permissions/safety in place?
7. Is artifact provenance sufficient to use results for release?

If these conditions fail, do not use a total score to "compensate".

### 35.2. Example weighted matrix

| Criterion | Weight | A | B | C |
| --- | ---: | ---: | ---: | ---: |
| Verified security coverage | 40% | 3 | 4 | 5 |
| Actionable findings / FP burden | 20% | 3 | 4 | 4 |
| CI operational fit | 15% | 5 | 4 | 3 |
| Governance/maintainability | 15% | 5 | 4 | 3 |
| Overall TCO | 10% | 5 | 4 | 2 |
| **Weighted score** | **100%** | **3.80** | **4.00** | **3.90** |

Check:
- A = 0.40×3 + 0.20×3 + 0.15×5 + 0.15×5 + 0.10×5 = **3.80**.
- B = 0.40×4 + 0.20×4 + 0.15×4 + 0.15×4 + 0.10×4 = **4.00**.
- C = 0.40×5 + 0.20×4 + 0.15×3 + 0.15×3 + 0.10×2 = **3.90**.

**Note:** If an evaluator miscalculates "C=4.05" instead of **3.90**, the ranking can be distorted; double-check arithmetic before deciding. Scores are purely illustrative, not real benchmarks of the three options.

### 35.3. Proper interpretation

Under the **verified calculation**, B outranks C (4.00 vs 3.90) with these weights, yet C may still suit **services with critical risk classes only workflow C covers**. Shifting risk-coverage weights up or down can flip rankings; conduct **sensitivity analysis** and risk-gating before scoring.

Do not evaluate profiles by rule count alone; a custom profile also needs a **maintenance budget and rule owner**.

## 36. Eighteen real-world profile and rule triage scenarios

### Scenario A — Switched from Sonar way to custom and issues plummeted

The new profile has fewer security rules, source revision is unchanged, and no fix commit occurred.

**Analysis:** Detection may have been lost due to disabled rules; severities/logic may also have changed, yet code improvement is unproven. Check active rule key diffs, analysis scope, positive fixtures, and gate conditions.

### Scenario B — Enabled 30 more rules yet 100% of findings duplicate

New rules flag similar paths for the same root cause without yielding unique confirmed issues.

**Analysis:** Do not discard all blindly; measure **incremental confirmed coverage**, duplicate/triage hours, and critical risk classes. Enable only a high-precision subset.

### Scenario C — Java/React project only has Java profile checked

Frontend TypeScript contains sensitive DOM sinks; overall dashboard masks coverage gaps.

**Analysis:** Check analyzer/language detection, TypeScript source scope, and per-language effective profiles. Add frontend SAST and browser tests as needed.

### Scenario D — New hotspots unreviewed

Developer writes "not a vulnerability" because the dashboard item is a Security Hotspot rather than a Vulnerability.

**Analysis:** Hotspots require evidence-based review; unreviewed cannot count as safe. Do not equate hotspot count with confirmed vulnerability count.

### Scenario E — One reviewer marks all hotspots safe

No code path, principal, or control details recorded, only reviewed status.

**Analysis:** Governance failure. Audit review outcomes, sample-check, and add approval/training. A checkbox does not prove risk assessment occurred.

### Scenario F — An SQL rule produces many FPs due to ORM

The rule flags parameterized queries, yet still catches SQLi on another path in fixtures.

**Analysis:** Fix/tune the rule or apply a narrow exception after verification; do not disable org-wide over one FP cluster.

### Scenario G — Security rule severity lowered so quality gate turns green

No code fix, only updated metadata/gate.

**Analysis:** This is a policy change, **not remediation**. Requires AppSec review, evidence, and policy-change audit.

### Scenario H — Only test module scanned, `src/main/java` skipped

A `sonar.sources` or exclusions change caused the scanner to analyze the wrong source.

**Analysis:** **ANALYSIS_INCOMPLETE/COVERAGE_GAP**. Never use 0 issues to claim "no vulnerabilities".

### Scenario I — Copied custom profile misses new rules

SonarQube/analyzer added a new security rule to the built-in profile, while the custom copy kept its old inventory.

**Analysis:** Diff upstream vs custom, test risk relevance, apply reviewed updates. Do not assume copies update automatically.

### Scenario J — Parent inheritance spikes findings after upgrade

A new rule became effective through inheritance and fired alerts across hundreds of projects.

**Analysis:** Inspect version/inheritance semantics, sample positive/negative controls, triage roadmap, and rollout policy. Do not disable the rule unreviewed solely due to workload spikes.

### Scenario K — CodeQL detects a path SonarQube missed

A CodeQL query has source→sink evidence across helpers; SonarQube currently shows no matching finding.

**Analysis:** Map to the same root cause, verify TP, compare effective Sonar rules and analyzer scope. Record **incremental SAST value**, do not call SonarQube a total failure.

### Scenario L — Semgrep flags test-only code

Rule catches a hardcoded dummy password in a fixture; deployable artifacts omit that value.

**Analysis:** Distinguish security patterns, test-only applicability, and secret policies; may need source classification adjustment or narrow exception, not disabling repo-wide secret detection.

### Scenario M — ZAP reports missing cookie flag, SonarQube does not

Runtime proxy emits `Set-Cookie` differently from source code.

**Analysis:** Runtime layer verified by DAST; SonarQube SAST does not prove real HTTP responses. Use config review and fix proxy/app per ownership.

### Scenario N — An issue changes line numbers after refactoring

Dashboard marks it "new" even though the old root cause was never fixed.

**Analysis:** Review fingerprints, code paths, and issue history. Do not treat duplicates as independent new vulnerabilities; still verify regressions and exposure.

### Scenario O — Quality gate PASS yet background analysis was from an older commit

CI read the project's latest quality gate status instead of the matching analysis run's status.

**Analysis:** **ARTIFACT/ANALYSIS_MISMATCH**; correlate run/task/commit and wait for exact analysis results. Never use stale status.

### Scenario P — PR edited SonarQube config to shrink exclusions, yet scanner skipped

Workflow skipped by path filter or expired token.

**Analysis:** No scan ran. Rerun with trusted workflow/config, blocking `ANALYSIS_INCOMPLETE` instead of reporting pass.

### Scenario Q — A BOLA finding confirmed via source review yet no SAST alert

Service lacked tenant predicate; A/B negative API test allowed unauthorized access.

**Analysis:** Fix the real vulnerability. Record **SAST detection gap**; add integration tests and suitable rules/queries if possible. Do not wait for the scanner to find it before fixing.

### Scenario R — Report claims "100% OWASP Top 10 covered"

Team counted CWE tags of active Sonar rules without evidence on access control/business logic.

**Analysis:** Overstated conclusion. Build an OWASP category × code/runtime/manual tests matrix and explicitly document limitations.

## 37. Exercise: selecting a profile for a Spring Boot system

Assume `orders-platform` consists of:
- Spring Boot backend, PostgreSQL, Redis.
- React/TypeScript frontend.
- REST APIs for buyer, support, and admin.
- Queue handling async exports.
- Reverse proxy managing TLS/cookies/headers.
- Authorized PR CI and staging.
- Synthetic data, tenant-scoped test accounts.

**Goal:** select verifiable SonarQube security profiles and rules without turning the gate into a rule-count number.

### 37.1. Identify risk scenarios

| Case | Type | Direct check | Oracle/supplement |
| --- | --- | --- | --- |
| P1 | SQLi in query builder | Sonar Java/CodeQL/Semgrep where rule fits | Parameterized SQL test |
| P2 | Hardcoded secret | Sonar/Semgrep secret rules if supported | Repo/history secret scan |
| P3 | SSRF from URL parameter | SAST dataflow/config patterns | HTTP egress sandbox |
| P4 | DOM XSS | JavaScript/TypeScript profile | Browser output-context test |
| P5 | BOLA order | Authz code review/heuristics | A/B role/object API test |
| P6 | Missing cookie flag | Config source review | **ZAP runtime HTTP** |
| P7 | Vulnerable dependency | Not a SAST issue by default | **SCA/SBOM** |
| P8 | Async export leak | Source review, selected rules | Fake worker queue + tenant regression |
| P9 | Weak cryptography | Security rules where appropriate | Crypto/key lifecycle review |
| P10 | Auth config drift | Rule/config comparison | Staging effective auth test |

### 37.2. Learner group tasks

1. List languages and source groups needing analysis.
2. Choose built-in/custom baseline strategy and rationale.
3. Build a table of expected CWE/risk classes and rule candidates.
4. Create 5 representative positive and 5 negative fixtures.
5. Identify Hotspots needing review and reviewer owners.
6. List risks that cannot rely on SAST alone.
7. Draft a rule change request with before/after impact.
8. Write a test confirming critical rules cannot be disabled to pass.
9. Distinguish New Code gate from legacy security backlog.
10. Document how CI verifies exact analysis/commit.
11. Define pilot rollout and rollback criteria.
12. Produce a decision record including limitations.

### 37.3. Suggested answers

- **Java profile:** prioritize injection, unsafe crypto, credentials, and risky API rules per engine/version and threat model. Test on Java/Spring fixtures.
- **TS profile:** include appropriate unsafe DOM/JS rules; use browser tests to verify real contexts.
- **Do not lump BOLA into "guaranteed by SonarQube"**: run A/B/tenant API tests and inspect source guards.
- **Cookie flags:** runtime ZAP/browser/HTTP tests since proxies can alter behavior.
- **Dependency CVE:** SCA/SBOM and applicability.
- **Hotspots:** review with evidence, never auto-mark safe.
- **Gate:** integrity + governance + findings, exact commit/analysis.
- **Governance:** AppSec review for rule-disable/threshold changes; no self-approval.

## 38. Profile selection and change decision template

```yaml
# Internal decision template; NOT a SonarQube API payload.
sonarqube_profile_decision:
  decision_id: "PROFILE-CHANGE-TRAINING-001"
  state: "DRAFT_NOT_APPROVED"
  project: "orders-platform"
  source_revision: "record-actual-commit"
  server_product: "record-server-or-cloud"
  server_version: "record-deployed-version"
  analyzer_versions: "record-effective-versions"
  languages:
    - language: "java"
      previous_profile: "record-current-profile"
      proposed_profile: "company-java-security"
      change_type: "extend-or-copy-per-supported-version"
    - language: "typescript"
      previous_profile: "record-current-profile"
      proposed_profile: "company-ts-security"

  analysis_scope:
    mandatory_source_groups:
      - "security"
      - "orders"
      - "exports"
    module_coverage_verified: false
    exclusions_reviewed: false
    build_or_extraction_verified: false

  rule_changes:
    activated_keys: []
    disabled_keys: []
    changed_parameters: []
    changed_severities: []
    deprecated_or_replaced_keys: []
    positive_controls_covered: "NOT_MEASURED"
    negative_control_fp: "NOT_MEASURED"

  security_review:
    vulnerability_findings: "NOT_MEASURED"
    hotspots_pending_review: "NOT_MEASURED"
    unapproved_suppressions: "NOT_ASSESSED"
    risk_classes_without_automation:
      - "cross-tenant BOLA"
      - "workflow state authorization"

  governance:
    requested_by: "service-team"
    appsec_approved_by: "PENDING"
    ci_owner_approved_by: "PENDING"
    baseline_revision: "record-trusted-revision"
    rollback_plan: "record-specific-plan"

  rollout:
    stage: "PILOT"
    quality_gate_check: "NOT_RUN"
    reviewer_capacity: "NOT_ESTIMATED"
    monitoring_duration: "record-approved-period"
    result: "NOT_EVALUATED"
```

This is **not an actual scan result or approval**. False/NOT_MEASURED fields are intentional so readers do not mistake a design draft for evidence.

### 38.1. A strong profile change report

It should state:
> "We propose activating a set of Java injection and secret-handling rules on the custom profile. Across 18 reviewed fixtures, two additional positive cases were detected alongside one FP; all critical modules were analyzed. New Hotspots have assigned owners and review deadlines. No hidden quality gate changes or new exclusions were introduced. Rollout applies only to the pilot project, with rollback if precision or CI latency exceeds budget."

This is a **wording template with synthetic numbers**, not real measurement results. When deploying, replace with verified evidence and revisions.

## 39. Operational errors to distinguish from detector errors

| Symptom | Possible cause | Action |
| --- | --- | --- |
| Zero issues | Code may be clean, or source/rules missing | Check completeness and positive fixtures |
| Rules active yet no findings | No match or no relevant code | Check test cases and input sources |
| Scan fails on token | CI authentication/permissions | Never call pass |
| Scanner exit 0 yet quality gate FAIL | Upload succeeded, gate conditions unmet | Inspect conditions of exact analysis |
| Gate PASS yet vulnerability remains | Unblocking condition, old issue, or accepted | Review actual policy/gate |
| Hotspot backlog spikes | New rules or lack of review capacity | Triage and assign owners |
| Findings increase after upgrade | Analyzer/profile behavior changed | Compare before/after, do not auto-disable |
| Files skipped | Exclusions/source/build config | Fix coverage |
| FPs increase with Spring wrappers | Model/rule false positives | Test rules/config and code review |
| Old report reused | CI caching/artifact provenance | Match commit/analysis identity |

### 39.1. Scanner failures and findings can coexist

A partial analysis run can still observe a real vulnerability before failing. You must:
- Keep findings needing triage.
- Record uninspected parts and incomplete status.
- Never declare "clean" based on an empty report file.
- Never discard observed findings simply because the quality gate could not be computed.
- Fix the scan issue and rerun with proper scope.

## 40. Signs a profile must be re-evaluated

Set review triggers when:
- The company adds a new language/framework.
- SonarQube/analyzers upgrade a major version.
- A critical rule is deprecated/replaced.
- FPs rise and developers begin ignoring alerts.
- A high-impact FN surfaces in an incident.
- A service opens new public APIs or handles more sensitive data.
- Dependency/framework upgrades alter dataflow assumptions.
- Security Hotspot review queues accumulate a large backlog.
- Quality Gate conditions change.
- Exclusions expand on critical modules.
- The organization adopts a new CWE/ASVS threat model.
- CodeQL/Semgrep/ZAP catch root causes SonarQube missed, indicating a risk coverage gap.

**Do not alter profiles every time alert counts fluctuate slightly**; rely on evidence and history after impactful changes.

## 41. Checklist before selecting and assigning a profile

### Before selection

- [ ] Know SonarQube Server/Cloud, version, edition, and currently supported analyzers.
- [ ] Know which languages actually exist in the project.
- [ ] Verified source, test, and generated code classifications.
- [ ] Have a threat model and priority risk classes.
- [ ] Know current effective profiles per language/project.
- [ ] Have active rule inventory and quality gate conditions.
- [ ] Distinguish vulnerability triage from hotspot review.
- [ ] Have positive/negative fixtures and reviewers.
- [ ] Know origins and limits of CWE/OWASP tags.
- [ ] Have policies for false positives and risk acceptance.
- [ ] Have owners, change/approval processes, and permissions.

### When proposing a profile change

- [ ] Compared old/new active rule keys.
- [ ] Identified disabled/removed rules and replacements.
- [ ] Reviewed severity/parameter changes.
- [ ] Checked language/feature/analyzer compatibility.
- [ ] Did not widen exclusions without approval.
- [ ] Have positive controls for critical security rules.
- [ ] Have negative controls to measure FPs.
- [ ] Have before/after data on identical commit/scope.
- [ ] Assessed impact on New Code and existing backlog.
- [ ] Have a plan for handling new Hotspots.
- [ ] Accounted for reviewer time and CI budget.
- [ ] Have a rollback plan and independent approver.

### When integrating with CI

- [ ] Scanner scans exact commit/PR/build.
- [ ] Maven/Gradle build and required modules have valid data.
- [ ] Right profile actually assigned and rules active for right language.
- [ ] Scanner/server processing completed.
- [ ] Quality Gate result belongs to exact analysis, not stale project status.
- [ ] Disabling/downgrading security rules cannot bypass the gate unilaterally.
- [ ] Missing reports/analyses report INCOMPLETE, not 0 findings.
- [ ] Scanner token uses least privilege and is never logged.
- [ ] Branch protection/required checks actually enforce compliance.
- [ ] Monitor scan errors, coverage drift, and noise.
- [ ] DAST/API tests run on staging when required by plan.

### When handling findings

- [ ] Each vulnerability reviewed for applicability/source/runtime.
- [ ] Hotspots inspected with evidence, not auto-marked safe.
- [ ] One FP does not disable a rule across all projects.
- [ ] Suppressions/accepted risks carry owner, reason, and expiry.
- [ ] Duplicate issues linked to root cause without erasing evidence.
- [ ] Code fixes include regression tests and rescanning.
- [ ] Never treat quality gate PASS as certification that the app has zero vulnerabilities.
- [ ] Unthoroughly evaluated findings retain clear pending status.
- [ ] New Code gate does not hide legacy high-impact backlogs.
- [ ] Rule/profile updates audited and revalidated.

## 42. Key takeaways

- **Quality Profile** specifies analysis rules **per language**; **Quality Gate** specifies acceptance conditions. Neither replaces checking **analysis scope and integrity**.
- **Built-in profiles** like Sonar way can be a good baseline, yet custom/extend/copy models carry trade-offs in inheritance, ownership, and security updates depending on product version.
- **Security rules** must be chosen by threat model, CWE, and actual detection capability on the codebase; never chase "higher rule counts are always better".
- **Security Hotspots** require contextual review, differing from vulnerabilities; "reviewed" does not mean "all vulnerabilities fixed".
- **False positives** must be verified; disabling rules, lowering severities, widening exclusions, or relaxing gate conditions must be governed as **policy changes**.
- **Semgrep/CodeQL** can supplement SAST finding sources; **ZAP** verifies HTTP runtime; **BOLA/business logic** require dedicated object/role/state oracles.
- **CI/CD** is trustworthy only when scanner/server finish on the exact commit, profiles/rules/scope are accurate, and gate results carry provenance.
- **Positive/negative testing, readback, auditing, and regression checks** prevent silent detection loss during profile edits or upgrades.
- **Good decisions** rely on evidence, owners, and review triggers, not just a green dashboard.
