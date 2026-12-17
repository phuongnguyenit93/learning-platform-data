# Distinguishing Vulnerabilities, Security Hotspots, and Code Quality Issues

## Lesson goals

When a project is analyzed with **SonarQube**, the dashboard may show items tagged with **security**, **reliability**, **maintainability**, or a list of **Security Hotspots** awaiting evaluation. A very common misconception is assuming **every security-related alert is a proven vulnerability**, or conversely, that a Security Hotspot is merely decorative and can be ignored. Both lead to inaccurate triage decisions and Quality Gate outcomes.

This lesson belongs to the **SAST with SonarQube** chapter of module **DEVSECOPS_SAST_DAST**. The module's overarching goal is to distinguish **SAST** source code analysis from **DAST** running-application testing, choose suitable techniques, read and verify results, handle false positives, and integrate security checks into CI/CD alongside tools such as **Semgrep, CodeQL, and OWASP ZAP**.

In this lesson, you learn to read **SonarQube signals** with justification, classify **vulnerability**, **security hotspot**, and **code quality issue** accurately, and link results to review, fixes, testing, and Quality Gates. Field names, severity levels, UI, permissions, and metrics may vary depending on **SonarQube Server/Cloud, version, and edition**; always check against the deployed product in practice. Example issues here are **illustrative scenarios**, not asserting a specific rule ID always produces the exact same issue type across all versions.

After this lesson, you can:

- Distinguish a **vulnerability** from a **security hotspot** without treating hotspots as vulnerabilities by default.
- Explain differences among **bug/reliability**, **code smell/maintainability**, and security issues.
- Conduct a **Security Hotspot review** in context: source, sink, trust boundary, permissions, configuration, and usage.
- Separate **severity, confidence, exploitability, business impact, debt, and fix priority** into distinct assessments.
- Classify **true positive, false positive, risk accepted, needs information** with evidence and authority.
- Read **Quality Gate**, **new code** policies, and actual coverage without confusing scanner status with application quality.
- Compare a SonarQube finding with **Semgrep, CodeQL, and ZAP** without equating SAST with DAST.
- Write reports, fix/retest, and integrate SonarQube scanning into CI/CD under least privilege.

## 1. Three signal groups and three courses of action

The starting point is **the question the tool is asking**, not red or yellow colors on the dashboard.

| Group | What is SonarQube suggesting? | What should be done? | Must NOT be inferred |
| --- | --- | --- | --- |
| **Vulnerability** | A rule detected **a condition that may cause a security issue**, per the analyzer's model | Inspect data path/context, verify, fix, or triage with rationale | "Successful exploitation already occurred in production" |
| **Security Hotspot** | Code uses a **security-sensitive construct or configuration** needing knowledgeable review | **Review security-sensitive code**, decide if sufficiently safe; fix if risky | "Automatically a vulnerability" or "automatically harmless" |
| **Code quality issue** | Code may cause a **bug, lower reliability, hurt maintainability, or add technical debt** | Fix per quality, impact, and project gate | "Completely unrelated to security" or "every code smell is a vulnerability" |

In some versions, SonarQube displays **software qualities** such as **Security, Reliability, Maintainability**, while issue types/classifications, severities, and metrics have their own representations. **Security Hotspots often follow a separate review workflow from regular issues.** Do not rely on one fixed UI label and apply it mechanically across all versions.

### Visualizing the triage flow

~~~mermaid
flowchart TD
    A["SonarQube analysis result"] --> B{"Which signal type?"}
    B -->|Vulnerability| C["Verify weakness path and impact"]
    B -->|Security Hotspot| D["Review security context and controls"]
    B -->|Bug / Code Smell| E["Assess reliability, maintainability, and impact"]
    C --> F{"Real problem?"}
    D --> F
    E --> G["Prioritize per quality policy / business impact"]
    F -->|Yes| H["Fix / authorized risk acceptance + retest"]
    F -->|No| I["Evidence-backed verdict, never just click close"]
    F -->|Unclear| J["Needs information + owner + review"]
    H --> K["Quality Gate / issue tracking / CI evidence"]
    I --> K
    J --> K
    G --> K
~~~

**Vulnerability** and **Security Hotspot** differ primarily in **the meaning of the signal and its verification flow**. A reviewed hotspot may be deemed safe in its specific context; another hotspot may uncover a real flaw requiring a fix. A vulnerability may turn out to be a false positive because the model missed a wrapper/sanitizer, yet this must be proven rather than relabeled to make the dashboard look clean.

## 2. Why can a static scanner not know all risks by itself?

**SonarQube** analyzes source code and supporting data according to language, analyzer, ruleset, edition, and configuration. Information often missing or only partially modeled includes:

- Which user/role/tenant can actually invoke the endpoint.
- How input passes through **gateway, WAF, service mesh, reverse proxy**.
- Which runtime configuration, secrets storage, outbound network policy, or feature flags apply.
- Whether an API lies in a production path or only a test suite/internal utility.
- Whether data sanitization is **contextually right for the sink**.
- Whether a test request actually causes side effects, writes data, or bypasses authorization.

For example, a call to a cryptographic algorithm or file API might:

1. Protect a **token/credential** — demanding strict controls.
2. Compute a **non-security checksum** — a completely different threat profile.
3. Sit behind a verified, permission-enforcing layer — requiring reading the implementation.

A rule detecting that construct is helpful, yet **triaging solely by API name** can fail. For the same reason, a Security Hotspot is an **invitation to review**, not automatically a verified weakness.

### SAST differs from DAST

| Question | SonarQube / Semgrep / CodeQL (SAST) | ZAP / API integration tests (DAST and runtime testing) |
| --- | --- | --- |
| Is a sensitive API call/config in source? | Can check | Usually cannot pinpoint exact source calls |
| Can data flow from source to sink per model? | Possible, depending on rule/engine | Observes requests/responses, does not reconstruct all code paths |
| What are headers/cookies on exact gateway/deploy? | Can only suggest from code/config | Observable over HTTP when hitting exact route |
| Can USER read ADMIN/other tenant's object? | May hint missing guards | Requires role/object fixtures and side-effect assertions |
| Can absence of all vulnerabilities be proven? | No | No |

**"Zero findings" does not equal "zero vulnerabilities".** Parser, rule, source-file, and runtime-path coverage always have boundaries.

## 3. Vulnerability: signal suspecting a dangerous condition

In SonarQube's context, a **vulnerability** is an issue where the analyzer believes code exhibits a security weakness worth addressing, such as injection, improper sensitive-data handling, or weak configuration, depending on the rule set. The word **vulnerability** is a tool classification, **not a record of real-world exploitation**.

### 3.1. Java/Spring example: concatenating HTTP data into SQL

**Insecure** code:

~~~java
@RestController
class CustomerController {
    private final JdbcTemplate jdbc;

    CustomerController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/api/customers/search")
    List<Map<String, Object>> search(@RequestParam String name) {
        // Wrong: external input becomes part of SQL syntax.
        String sql = "SELECT id, name FROM customers WHERE name = '" + name + "'";
        return jdbc.queryForList(sql);
    }
}
~~~

Investigation path:

~~~text
HTTP query parameter: name   (untrusted source)
       |
       v
Java string concatenation   (SQL text construction)
       |
       v
JdbcTemplate.queryForList   (query execution sink)
~~~

If the analyzer supports the relevant rule and extracts sufficient code, this is a **classic example of an injection condition**. Yet the triage conclusion still checks exact API overloads, reachability, input validation, source data, and deployed version.

### 3.2. Fix pattern using parameter binding

~~~java
@GetMapping("/api/customers/search")
List<Map<String, Object>> search(@RequestParam String name) {
    // Fixed SQL template; name is passed as a bind value.
    String sql = "SELECT id, name FROM customers WHERE name = ?";
    return jdbc.queryForList(sql, name);
}
~~~

What makes the fix better is not just the `?` character, but that the method **actually binds the parameter as data**, rather than concatenating it into SQL text. Write unit/integration tests verifying proper query behavior, conditional error handling, and legitimate search functionality after the fix.

**Limitation:** SonarQube may or may not detect this example depending on rule set, language, analyzer version, library modeling, and analyzed scope. Never cite a **specific rule ID** or promise a finding will appear without actually running the tool.

### 3.3. Why not automatically mark "Critical"?

Scanner-assigned severity aids prioritization, yet real impact also depends on:

- Is the sink called in production?
- Does the endpoint enforce authentication, authorization, data limits, and rate limiting?
- Can input trigger unintended queries or only errors?
- Which read/write permissions does the database account hold?
- Do other systems enforce controls, e.g., database views, RLS, gateway? Is there proof?
- What is the data sensitivity and service exposure?

Code concatenating input into SQL still needs a root-cause fix; authorization or a WAF **does not replace parameterization**. Yet scoring priority and verifying impact require evidence rather than a single number.

## 4. Security Hotspot: must review, not automatically confirmed vulnerability

A **Security Hotspot** marks **security-sensitive** code requiring a reviewer to decide whether its usage is safe in context. The emphasis is **deliberate inspection**:

1. Which code/config snippet is sensitive?
2. Which **asset** does it protect, under what **threat model**?
3. Where do inputs and configuration originate? Who can change them?
4. Are **proper and sufficient** safeguards in place?
5. Must it be fixed, verified further, or concluded safe with evidence?

### 4.1. Example: using an older hash function in two contexts

Suppose an analyzer flags **MessageDigest.getInstance("MD5")** as a sensitive case needing review, while the **actual issue type/rule ID depends on version**.

**Context A: fingerprinting to compare test files, not for anti-tampering**

~~~java
byte[] md5ForLegacyDuplicateCheck(byte[] testArtifact) throws Exception {
    MessageDigest digest = MessageDigest.getInstance("MD5");
    return digest.digest(testArtifact);
}
~~~

This context still requires checking business criteria, hash collisions, and how results are consumed, yet **must not automatically assume** a non-security checksum carries the same impact as password storage. If real requirements demand **tamper resistance / active collision adversaries**, MD5 **is unsuitable**.

**Context B: using unsalted MD5 to store passwords**

~~~java
byte[] hashPasswordUnsafe(String password) throws Exception {
    MessageDigest digest = MessageDigest.getInstance("MD5");
    return digest.digest(password.getBytes(StandardCharsets.UTF_8));
}
~~~

This is an **insecure design for password storage**. One cannot conclude "safe" just because a hash function is used: dedicated password hashing like **Argon2id, scrypt, bcrypt, or PBKDF2** per policy and supported libraries is needed, with proper parameters, salts, and related security management.

The example's purpose is **distinguishing API usage contexts**. It **does not claim** SonarQube will classify the two MD5 calls neatly into separate hotspot/vulnerability labels in every version.

### 4.2. Example: randomness for UI vs for tokens?

~~~java
// Used purely for visual display effects:
int bannerIndex = new java.util.Random().nextInt(5);

// DO NOT use this pattern to generate password-reset/session tokens:
String resetTokenUnsafe = Long.toHexString(new java.util.Random().nextLong());
~~~

If users can predict tokens, authentication/account-recovery designs face attack risk. Security tokens require a **CSPRNG**, sufficient entropy, and proper token lifecycle, such as `SecureRandom` in Java paired with safe encoding/storage/expiry/revocation. For UI effect indices unrelated to permissions, regular randomness does not share the same threat.

Thus, when seeing a **security-sensitive randomness** alert, reviewers must trace **how the output is used**, not just the name `Random`.

### 4.3. When must a hotspot become a fix task?

When review confirms missing security controls:

- Sensitive behavior can be controlled by a user/attacker.
- Secrets/credentials are exposed or hardcoded unprotected.
- TLS/certificate validation is disabled without a safe exception.
- Tokens/sessions are created or validated with weak mechanisms.
- CORS/gateway allows dangerous cross-origin flows inconsistent with business policy.
- An API opens permissions/files/network beyond scope controlled by external data.

Do not merely flip review status to "reviewed"; if code is dangerous, **create a fix issue, assign an owner, and capture retest evidence**.

## 5. How is a Security Hotspot concluded safe?

Assume a hotspot involves hash algorithm usage. Reviewers must check:

| Question | Evidence to look for |
| --- | --- |
| What is the hash used for? | Callers, input variables, where output is consumed |
| Is the result used as security proof? | Auth/session, signatures, integrity, password handling |
| Can input be chosen by an attacker? | Trust boundary and access permissions |
| Are collision/preimage resistance required? | Threat model and security policy |
| Is a safer/policy-backed alternative available? | Library, config, migration plan |
| Where is the review conclusion stored? | Review comment/status and evidence path |

A conclusion like:

> "Only for internal deduplication of non-adversarial test files; not used for authentication, signing, or token management. Code references and use-case documentation attached."

is far more valuable than:

> "Not dangerous, ignore."

Conversely, if results verify passwords, fix it. **Do not apply one safe-context proof across all callers**: a helper can be reused in a security path in a later commit.

### Do not confuse hotspot review with indefinite suppression

Review workflows may offer choices such as **safe in context, needs fixing, acknowledged after assessment** depending on product and version. Regardless of UI labels, organizations should record **reviewer, rationale, evidence, scope, and re-review conditions**.

If a hotspot was marked "safe" for a **non-sensitive checksum** and the helper is later reused to **check update integrity**, the prior review no longer suffices: re-evaluate under the new trust boundary.

## 6. Where does a Security Hotspot differ most from a Vulnerability?

| Question | Vulnerability | Security Hotspot |
| --- | --- | --- |
| What is the tool asserting? | There is a **sign of a weakness** per rule | There is **sensitive code needing evaluation** |
| Is review needed? | Yes, verify true/false and impact | **Yes**, review is core to the workflow |
| Is it guaranteed exploitable? | No | No |
| What if code is truly unsafe? | Fix, test, and follow policy | Fix, record evidence, and follow policy |
| What if no risk in exact context? | May be false positive/not applicable per workflow | Can be concluded safe after evidence-backed review |
| What if information is missing? | Needs information/triage pending | Security review incomplete |
| What should the gate check? | New vulnerability issues, policy severity/status | Count/percentage of hotspots needing review and review status per version |

The easiest mistake: **"Security Hotspot is not a vulnerability" does not mean ignore it.** A hotspot is a **triage-requesting signal**, and reviewing it can uncover severe risks.

## 7. Code quality issues: bugs, code smells, and technical debt

SonarQube does not serve security scanning alone. It also helps detect issues affecting **reliability** and **maintainability**.

### 7.1. Bug / Reliability

Java example prone to `NullPointerException`:

~~~java
String normalizeEmail(String email) {
    return email.trim().toLowerCase(Locale.ROOT);
}
~~~

If `email` can be null, calling **trim()** can cause a runtime crash. That is primarily a **reliability issue**; occasionally a bug affects security (e.g., disrupting authentication or availability), yet it is **not automatically a security vulnerability**.

Handling pattern with explicit input policy:

~~~java
String normalizeEmail(String email) {
    if (email == null || email.isBlank()) {
        throw new IllegalArgumentException("Email is required");
    }
    return email.trim().toLowerCase(Locale.ROOT);
}
~~~

This example only illustrates **explicit input handling**. Real email normalization involves domain rules, Unicode, length, and formatting per business needs; **do not treat `lowerCase` as full validation**.

### 7.2. Code Smell / Maintainability

Example of duplicated authorization logic:

~~~java
if (role.equals("ADMIN") || role.equals("SUPPORT")) {
    // Allow exporting report in API A.
}

if (role.equals("ADMIN") || role.equals("SUPPORT")) {
    // Repeated check in API B.
}
~~~

Duplication makes **policy maintenance hard** and risks inconsistency when adding roles/scopes. Depending on rules, this may be flagged as a **quality/maintainability issue**, yet it is **insufficient evidence** of privilege escalation: operations, objects, permission conditions, and side effects must be known.

A cleaner design puts logic into a tested authorization service with **permission/resource scope**:

~~~java
authorizationService.requirePermission(
    currentPrincipal,
    "report:export",
    reportScope
);
~~~

This is **architectural Java pseudocode**: the hypothetical method does not exist in Spring; implementers must build it and write tests. Renaming a helper does not secure the system if the helper **fails to enforce permissions accurately**.

### 7.3. Technical debt does not equal vulnerability severity

A code smell may carry a tool-estimated **remediation effort** and maintainability impact. **Effort** or **technical debt** alone does not tell you:

- Whether the flaw is exploitable.
- How much data is affected.
- Whether it is under active attack.
- Whether it must block release immediately.

**A one-line severe vulnerability can be quick to fix; a huge refactor to reduce code smells may be unrelated to security.** Never use remediation minutes as the sole risk-ranking criterion.

## 8. Quality issues can affect security indirectly

Do not infer "Code Smell = harmless for security". Overly complex authorization code makes review error-prone, leading to permission bugs or regressions. Sloppy exception handling can bypass guards on malformed data. Still, an **indirect relationship** must be demonstrated via concrete tests/cases.

| Code-quality observation | Direct effect | Potential security risk | Further check |
| --- | --- | --- | --- |
| Duplicated authz logic | Hard to maintain | One route misses guard during policy edit | Authorization matrix tests |
| Huge deeply branched function | Hard to review | Missed input/role check path | Control-flow tests |
| Swallowed exceptions | Hard diagnosis, bad state | Code continues after failure if misdesigned | Negative/failure tests |
| Repeated input handling | Inconsistent messages and validation | One endpoint lacks validation | Contract/integration tests |
| Scattered error/config logic | Hard to verify final values | Runtime security drift | DAST/config verification |

Thus, a code smell **near security-critical code** may deserve higher priority than an equivalent smell in static UI code. Document the rationale; never relabel a "quality issue" as a "confirmed vulnerability" on suspicion alone.

## 9. Severity, priority, confidence, and review status are not synonymous

SonarQube may display **severity**, **software quality**, **issue type**, **rule metadata**, and **review/status**. Severity naming has changed across product generations: older docs mention **Blocker/Critical/Major/Minor/Info**, whereas newer models/UIs may use different tiers and labels. When implementing policies, inspect the **actual schema/API/version**, never hard-code classifications from an old screenshot.

| Dimension | Answers the question | Example |
| --- | --- | --- |
| **Signal type** | What did the tool see? | Vulnerability, Security Hotspot, reliability/maintainability issue |
| **Rule-assigned Severity/Impact** | How important might it be per analyzer? | High security-impact alert |
| **Confidence/precision** | How reliably does the rule detect true cases? | Broad pattern needing lots of review |
| **Actual exploitability** | Can attackers abuse it in the deployed build? | Is endpoint reachable with external data? |
| **Business impact** | What is lost if exploited? | Tokens, PII, admin privileges, service outage |
| **Review status** | Has it been checked and decided? | Hotspot awaiting review or already has verdict |
| **Remediation priority** | When must it be addressed? | Pre-release, per SLA, during refactoring |

An issue labeled severe does not automatically have **high exploitability**; a medium issue in payment or password reset may take precedence due to business context. **Do not lower severity solely to make the Quality Gate green** without review and approval.

### Comparative example

~~~text
Observation A:
  Type: Vulnerability
  Code: SQL concatenated from request
  Exposure: public authenticated API
  Asset: customer data
  Triage: verified issue, fix before release per policy

Observation B:
  Type: Security Hotspot
  Code: MD5 used for non-adversarial test file checksum
  Triage: review context and store safety evidence if valid

Observation C:
  Type: Maintainability
  Code: inconsistent variable-formatting helper
  Triage: refactor per quality/technical debt policy
~~~

These are **three hypothetical scenarios**. Do not compare A's severity against C's debt minutes: they measure different dimensions.

## 10. Reading a SonarQube issue systematically

When opening an issue, avoid concluding from the **rule name** alone. A reading workflow may follow this order:

1. Confirm **project/branch/PR**, commit, scanner/analyzer version, and analysis time.
2. Check **issue classification**: vulnerability, security hotspot, or quality issue; check the active software quality model.
3. Read **rule description**: why the rule exists, common false positives, and safe examples.
4. Read **primary location**, surrounding code, callsites, and dataflow/secondary locations if present.
5. Identify **trust boundary**: where data enters and who controls it.
6. Check **security controls before the sink**: authorization, parameter binding, encoding, config, sanitizers.
7. Confirm **scope**: whether the file is built/deployed and which roles/features reach it.
8. Record **verdict** with evidence, owner, and next step.
9. If fixed, add regression tests and rerun on the exact revision/deployment.

### Note differences in display

SonarQube may display **taint vulnerabilities**, source/sink traces, or related details only for supported rules/languages/editions. A finding **without a trace** does not mean the scanner is broken, and a trace **does not prove a runtime exploit**.

A simple structural rule may have only file/line; a dataflow rule may show multiple secondary locations. Before concluding "the alert lacks evidence", check **what that rule type is designed to provide**.

## 11. Runbook for reviewing a Security Hotspot

Establish a consistent playbook so two reviewers examining the same snippet reach compatible conclusions.

### Step 1 — Confirm exact scope

Verify repository, branch, commit, analyzer/rule, file, and **current line**. If the issue sits in a test directory or generated code, do not dismiss immediately: verify whether that directory ships in release artifacts or processes real data.

### Step 2 — State the risk hypothesis

Example:

> "Code uses a hash function unsuitable for security goals. If the output governs authentication or adversarial integrity, protection mechanisms could be bypassed."

Frame the hypothesis around **API purpose and adversary**, never copy "Review this security hotspot" as a conclusion.

### Step 3 — Find all callers and output consumers

A hash helper might serve:

- Deduplicating fixture files.
- Cache keys.
- Checksums.
- Verifying signed content.
- Storing passwords, reset tokens, or session identifiers.

Even **one security-sensitive caller** invalidates a conclusion that "the whole helper is safe".

### Step 4 — Compare against safeguards

For crypto: are algorithms/parameters right for the goal? For TLS: does certificate validation stay intact in production? For CORS: origins/cookies/credentials and final routes? For files/network: are paths and destinations validated after redirects?

### Step 5 — Record evidence-backed verdict

| Situation | Proper conclusion |
| --- | --- |
| Code safe under verified threat model | Review as safe, store reasoning and scope |
| Dangerous config/data path exists | Create/fix security issue, add tests |
| Missing runtime/caller info | Keep pending/needs review, assign owner |
| Finding is an analyzer false alarm | Triage via suitable false-positive workflow with evidence |
| Real flaw yet cannot fix immediately | Approved, time-bound risk acceptance workflow, do not fake "safe" |

Actual **workflow status** names vary by version/edition; the table describes **operational decisions**, not a mandatory SonarQube enum list.

### Step 6 — Monitor changes after review

Reviewing a hotspot does not mean **permanent** safety: configs, frameworks, callers, and data flows change. Re-review triggers should fire when:

- The asset/security purpose of the code changes.
- New callers are added or an API becomes public.
- Threat model, cryptographic policy, or dependencies change.
- Tool/ruleset upgrades provide new evidence.

### Review ticket template

~~~yaml
hotspot_review:
  observation_id: "SONAR-DEMO-HS-014"
  project: "demo-customer-api"
  source_revision: "example-commit-014"
  rule_version: "reviewed-rulepack-example"
  sensitive_operation: "digest generation"
  intended_use: "non-security duplicate check for synthetic fixtures"
  possible_attack_surface: "none in release build, to be verified"
  caller_reviewed:
    - "test-only fixture importer"
  verdict: "safe-in-reviewed-context"
  reviewer: "assigned-appsec-reviewer"
  evidence_ref: "restricted://review/hs-014"
  revisit_condition: "if digest is used for password, token or integrity"
~~~

**This is an illustrative internal report schema, not a native SonarQube format.** Synthetic data and status `safe-in-reviewed-context` are descriptive lesson labels. When recording in SonarQube, use the version-appropriate review statuses/APIs alongside reviewer permissions.

## 12. Triaging vulnerabilities: do not merely accept analyzer severity

Vulnerabilities require **root-cause** investigation.

### Scenario: SAST finding on SQL concatenation

A minimal triage ticket should record:

~~~text
Tool                : SonarQube / CI analyzer version
Issue classification: Vulnerability
Rule               : SQL query construction (illustrative description)
Repository/commit  : demo-customer-api / example-commit-22
Primary location   : CustomerController.java, query construction
Untrusted source    : @RequestParam name
Sink                : JdbcTemplate.queryForList(sql)
Control to verify   : Parameter binding; wrapper; route authorization
Scope               : Approved staging fixture / not production testing
Verdict             : Needs verification / confirmed after code review
Next action         : Parameterized query + regression test
~~~

If the reviewer confirms request input is concatenated directly into SQL and executed, there is **strong basis for a real weakness**. You do not need to run dangerous exploitation to decide to fix code clearly lacking parameter binding.

### A vulnerability differs from any HTTP 500

If DAST on staging sees HTTP 500 on unusual input, that **does not prove SQL injection**. It could be a validation, network, or JSON parser error. To correlate, verify **exact operation, exact deployment, exact role/fixture, and root-cause evidence**.

### False positive and accepted risk

**False positive** means the analyzer warned yet the described security condition **does not apply** in the verified context. **Accepted risk** means a real problem exists yet an authorized authority accepts it under conditions. Never use false positive to hide unfixed issues.

## 13. Quality issues: fix while preserving behavior and security contracts

When refactoring a code smell in security-critical code, **passing the compiler is not enough**. Preserve:

- Authentication still works and tokens/sessions are checked properly.
- Authorization still checks roles/permissions/objects/tenants.
- Validation and output encoding are not removed or reordered.
- Audit logs remain sufficient without exposing secrets.
- Error handling does not leak stack traces or fail open.
- Denied operations produce no side effects before returning errors.

### Refactoring authorization can cause regressions

**Before**:

~~~java
void exportForAdmin(Principal principal, Report report) {
    if (!principal.hasRole("ADMIN")) {
        throw new AccessDeniedException("Not permitted");
    }
    reportExporter.export(report);
}
~~~

**After (INSECURE)**:

~~~java
void exportForAdmin(Principal principal, Report report) {
    // Wrong: refactor kept method name yet dropped the role check.
    reportExporter.export(report);
}
~~~

**Conceptually right After**: centralize the check in a tested **authorization service/policy** executed before side effects:

~~~java
void exportForAdmin(Principal principal, Report report) {
    authorizationService.require(
        principal,
        "report:export",
        report.getScope()
    );
    reportExporter.export(report);
}
~~~

APIs like **Principal.hasRole** and **authorizationService.require** are **illustrative pseudocode**, not real method signatures on Java `Principal` or Spring Security. When implementing in Spring, use authorities, method security, scope checks, and suitable integration tests.

### Minimum tests after refactoring

~~~text
USER without report:export:
  request → denied
  side effect → no export/job created

ADMIN granted report:export for exact scope:
  request → allowed
  side effect → matches fixture

ADMIN outside tenant/scope:
  request → denied
  side effect → no export/job created
~~~

A well-fixed code smell must **reduce technical debt without weakening security**. SonarQube and unit tests complement permission testing, yet do not guarantee the entire business authorization matrix by themselves.

## 14. Quality Profile determines which rules apply

In SonarQube, **Quality Profile** defines the rule/analyzer set applied per language/project config. Therefore:

- Two projects with identical code yet **different profiles** can yield different findings.
- A SonarQube upgrade or profile change can make **issue counts rise or fall even with unchanged source**.
- A profile lacking critical rules can create **scan-process false negatives**.
- Enabling many rules does not automatically yield high precision; measure noise and coverage.

### Configuration record to track

| Item | Why it matters |
| --- | --- |
| Project key and branch/PR | Identifies exact analysis scope |
| Quality Profile applied per language | Knows which rules are mandatory |
| Analyzer/tool version | Explains deltas after upgrades |
| Disabled/enabled rules and reasons | Prevents disabling sensitive rules without review |
| Exclusions and source/test paths | Prevents skipping real code |
| Baseline/New Code definition | Separates new issues from historical debt |
| Build/coverage/source revision | Ties to exact artifacts and completeness |

A custom profile must be managed with **owner, review, versioning, and tests**, rather than edited in the UI leaving developers guessing why the gate shifted.

## 15. New Code: focus on preventing new debt without forgetting old risks

Many teams adopt **Clean as You Code**: requiring new/changed code to meet standards while managing pre-existing debt in a backlog. SonarQube supports **New Code** through various configs, such as reference branches or project milestones.

### Why use New Code?

If a monorepo has many old issues, blocking every PR on the whole backlog can push teams to disable rules. Gates focused on **new code** hold developers accountable for their changes while the team plans **overall codebase** cleanup.

| Scope | Goal | Do not do |
| --- | --- | --- |
| **New Code** | Prevent new issues/coverage gaps per new policy | Call the whole system safe because PR is green |
| **Overall Code** | Track legacy security, reliability/maintainability debt | Leave critical issues open indefinitely |
| **Security Hotspot review** | Properly review new/changed sensitive code per gate and backlog | Measure hotspot counts without reviewing |

**New Code does not always mean "the scanner only reads diff files"**. The system may analyze broad scope while gating/displaying issues tied to new code. Do not sever interprocedural source/sink paths just because the source sits in an older file.

### Changing the New Code definition changes results

For instance, on the same commit, changing the **reference branch** or new-code start date can alter which issues count as new/old. Review such config changes, record decisions, and never quietly **rebaseline** to erase blockers.

## 16. Quality Gate: do not collapse every group into one number

**Quality Gate** is a set of conditions a project must meet—such as new-code quality, issue counts/ratings, coverage, duplication, and hotspot review status—depending on version capabilities and policy. Default conditions vary by product/version, so **do not treat one threshold as universal across all organizations**.

### An illustrative policy for a DevSecOps team

| Condition | Meaning | Handling |
| --- | --- | --- |
| **New high-risk vulnerability** | Do not introduce policy-violating weaknesses into new builds | Fix or valid review/exception |
| **Security Hotspots reviewed** | Sensitive new code must be reviewed per policy | Owner reviews each hotspot; records evidence |
| **Reliability issues** | No new bugs affecting critical behavior | Fix or analyze impact |
| **Maintainability limits** | Do not add technical debt over budget | Tested refactor |
| **New-code test coverage** | Adequate testing within scope | Add meaningful tests, not number padding |
| **Duplications** | Limit copy-pasted logic hurting maintenance | Safe refactor without dropping guards |
| **Scanner completeness** | Results trustworthy and matching exact revision | Never treat missing reports as clean |

This is a **team-designed policy framework**; not every condition is a built-in metric in every edition or directly configurable under those exact table names. Some criteria (like **scanner completeness**) need supplemental checks in CI/orchestrators outside SonarQube's Quality Gate.

### A quality gate requires three parts

~~~mermaid
flowchart LR
    A["Sonar scanner + build/coverage inputs"] --> B["Analysis processing / Quality Gate"]
    C["Security Hotspot review + issue triage"] --> B
    D["CI completeness + revision + report delivery"] --> E["CI release decision"]
    B --> E
    E --> F["Pass / Block / Manual review"]
~~~

**A green Quality Gate is meaningful only when analysis is valid and policy conditions are right.** If the scanner failed to upload, the server did not process, the token failed, or files were excluded, the dashboard may still show stale results; CI must verify the **matching run/revision and latest processing status**.

## 17. Difference between "unreviewed hotspots" and "unfixed vulnerabilities"

Suppose a project shows:

~~~text
New code:
  0 scanner-classified vulnerabilities
  4 security hotspots needing review
  2 maintainability issues

Analysis:
  completed across declared modules

Review:
  0/4 hotspots evaluated
~~~

You cannot conclude **"no security issues"** from 0 vulnerabilities alone. Four hotspots require review to check whether secret handling, cryptography, CORS, logging, or other sensitive areas are involved.

### A right conclusion

> "No new vulnerabilities under the executed rule suite. Four security hotspots remain unreviewed. Review is required before closing this control; SonarQube has not confirmed whether they are safe or risky."

### A wrong conclusion

> "Vulnerabilities = 0 so security gate passes; four hotspots don't count."

Teams must clearly define **hotspot review conditions** for new code vs overall backlog and SonarQube version. A project may require **all new hotspots reviewed** before sensitive releases, while historical hotspots follow a separate SLA. Never merge **unreviewed hotspots** into **verified vulnerability counts**, as they are distinct units.

## 18. Issue statuses and review statuses are not a single source of truth

Operators may encounter issue statuses such as **open/confirmed/fixed/accepted/false positive** or varying hotspot review options depending on version. Do not train by memorizing a fixed enum list; instead align on **operational meaning**:

| Operational conclusion | Required elements | What not to do |
| --- | --- | --- |
| **Confirmed vulnerability** | Verified source/sink and risk conditions | Rely on severity alone |
| **False positive** | Why rule does not apply, full evidence | Mark FP due to lack of review time |
| **Security hotspot safe** | Threat model, callers, and controls reviewed | Close hotspots just because "tool is noisy" |
| **Needs information** | Open questions, owner, and verification step | Leave pending indefinitely |
| **Accepted risk** | Authorized approver, scope, rationale, expiry | Call Accepted "Fixed" or "Safe" |
| **Verified fixed** | Fix commit, tests, and new scan on updated build | Close because finding vanished after disabling rule |

### Accepted risk does not make code safe

An accepted-risk issue remains a **managed active risk**. Decisions need:

- Who accepted it, with proper authority?
- Which assets, routes, versions, and environments are covered?
- Which compensating controls were verified?
- Expiration date and re-review conditions?
- Schedule to fix or reduce risk?

For hotspots, a review can conclude **safe in context**; that **is not the same** as accepting a real unfixed issue. Distinguish them even when UI wording looks similar.

## 19. When is an issue considered a false positive?

A static analyzer may miss:

1. An internal **wrapper** that always uses parameter binding.
2. A **constant or enum mapping** preventing input from controlling a sink.
3. **Validation/authorization** enforced in another layer before the sink.
4. Code excluded from builds yet still present in scanned source.
5. A method sharing a dangerous API name with different semantics.

### False-positive example needing implementation inspection

~~~java
List<User> findByName(String name) {
    return safeQuery.execute(
        "SELECT id, name FROM users WHERE name = ?",
        List.of(name)
    );
}
~~~

If **safeQuery.execute** genuinely uses parameter binding without concatenating data arguments into SQL strings, an injection alert from an overly broad rule may be a false positive. Yet the name **safeQuery** guarantees nothing; you must:

- Inspect the helper **implementation**.
- Check overloads and how SQL/arguments pass through.
- Test boundary inputs on a database fixture.
- Confirm queries execute via **parameter binding**, not hidden string concatenation.
- Create a negative rule fixture if appropriate.

### Not a false positive

~~~java
String sql = "SELECT * FROM users WHERE name='" + name + "'";
return jdbc.queryForList(sql);
~~~

Arguing **"WAF is enabled so we can mark false positive"** does not remove the injection condition in code. A WAF can be a compensating control, not a substitute for proper parameter binding.

### False negatives also need tracking

If SonarQube misses an obviously risky snippet, possible causes include:

- Rule disabled in Quality Profile.
- Language/framework/version unsupported by analyzer.
- Source file excluded or outside scan root.
- Dataflow broken at an unmodeled wrapper/library.
- Issue misclassified, baseline, or branch config altered.
- Scanner/processing did not finish.

That is why you need **positive/negative sample suites**, combined tools, and proper surface reviews.

## 20. Did the scan complete? Scanner errors do not mean "0 findings"

A SonarQube analysis typically involves a **CI-side scanner** sending analysis data to **SonarQube Server/Cloud**, the server **processing a background task**, and only then updating issues/metrics/Quality Gate. Depending on integration and version, not everything finishes the instant the scanner exits 0.

### Three things to verify

1. **Did the scanner run completely?** Source roots, languages, build context, exclusions, and test/coverage reports.
2. **Did the server process the exact analysis?** Right project/branch/revision, background task finished or reliable processing status.
3. **Does the Quality Gate verdict match the new run?** Do not take green status from a previous analysis.

| Error | Right conclusion | Wrong conclusion |
| --- | --- | --- |
| Analysis token rejected | AUTH/UPLOAD_FAILURE | "No issues found" |
| SonarQube host unreachable | UNREACHABLE | "Project green" |
| Source insufficiently extracted | INCOMPLETE_SCOPE | "0 vulnerabilities" |
| Server processing task failed | ANALYSIS_PROCESSING_FAILED | "No new issues" |
| Coverage report not imported | COVERAGE_DATA_MISSING | "0% coverage means team skipped tests" |
| Scanner exit 0 yet gate not returned | PENDING_GATE/UNKNOWN | "Gate PASS" |
| Analysis done yet verified issues exist | COMPLETED_WITH_FINDINGS | "Scanner error" |

**Scanner success** and **Quality Gate PASS** are two different things. The tool can succeed and discover release-blocking flaws. Conversely, if the scanner failed to run, evidence is insufficient for a security verdict.

### Illustrative internal status manifest

~~~yaml
sonarqube_analysis:
  schema_version: "example-v1"
  run_id: "ci-demo-sonar-041"
  project_key: "demo-customer-api"
  source_revision: "example-commit-41"
  scanner_version: "pinned-version"
  server_or_cloud: "approved-instance"
  quality_profile: "reviewed-profile-revision"
  event: "pull-request"

  execution:
    scanner_status: "completed"
    upload_status: "completed"
    processing_status: "completed"
    quality_gate_status: "needs-review"

  scope:
    expected_modules: ["customer-api", "shared-auth"]
    analyzed_modules: ["customer-api", "shared-auth"]
    exclusions_reviewed: true

  observations:
    new_vulnerabilities: 0
    new_security_hotspots_pending_review: 2
    new_maintainability_issues: 3

  decision:
    status: "REVIEW_REQUIRED"
    reason: "Two new security hotspots have not been reviewed"
    owner: "application-security"
~~~

**This is an illustrative DevSecOps team schema, not native SonarQube output.** Status values only convey concepts. Specific metrics must come from your version's API/reports with verified permissions.

## 21. Running SonarQube in CI/CD: controlled examples

An integration may use **SonarScanner CLI**, Maven/Gradle scanners, or CI plugins depending on the system. Choose the scanner matching your build and edition rather than one generic command for all projects.

### 21.1. Example with SonarScanner CLI

~~~bash
# Configure SONAR_HOST_URL and SONAR_TOKEN via CI secret store.
# Avoid echoing tokens to logs or committing to the repository.

sonar-scanner \
  -Dsonar.projectKey=demo-customer-api \
  -Dsonar.sources=src/main \
  -Dsonar.tests=src/test \
  -Dsonar.qualitygate.wait=true
~~~

This is an **illustrative command**; assumes SonarScanner is installed and `SONAR_HOST_URL`/`SONAR_TOKEN` are properly provided. Supported properties, options, and token-passing mechanisms can vary across **scanners/versions and build integrations**; check docs for your version. For Java, analysis may require **bytecode/binaries** or build-tool scanner integration; specifying **sonar.sources** alone does not guarantee all Java semantic rules run. Do not use this demo to judge real coverage without configuring the build.

### 21.2. Waiting for Quality Gate does not replace completeness checks

The **sonar.qualitygate.wait=true** property (when supported by the scanner) can make the CI step **wait for the server-processed Quality Gate verdict**. Yet distinguish:

- Whether the scanner uploaded analysis successfully.
- Whether the background processing task completed.
- Whether gate status belongs to the exact project/branch/revision.
- Whether rules/profiles and scope met mandatory requirements.
- Whether PR policy requires confirmed security hotspot reviews.

If waiting times out or the SonarQube server is unreachable, CI must record **timeout/unreachable**, never treating a skipped check as green.

### 21.3. Skeleton GitHub Actions workflow example

~~~yaml
name: sonar-quality-review

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  analyze:
    runs-on: ubuntu-latest
    timeout-minutes: 35
    steps:
      - uses: actions/checkout@v4
      - name: Build and test
        run: ./ci/build-and-test.sh
      - name: SonarQube analysis
        run: ./ci/security/run-sonar-analysis.sh
      - name: Verify processing, completeness and gate
        if: always()
        run: ./ci/security/verify-sonar-gate.sh
~~~

**This is a workflow skeleton**; it cannot run without scripts, scanner, build tools, server details, and project-supplied secrets. In production, consider **pinning actions to reviewed SHAs/digests**, protecting workflow files, enforcing least privilege, and never running untrusted PR builds on runners carrying privileged tokens or unnecessary internal network access.

### 21.4. Contract for the `verify-sonar-gate.sh` step

~~~text
INPUT:
  - CI run ID, project key, PR/branch, source revision
  - Expected source paths/languages and quality profile
  - Scanner report/task identifier when available
  - Project Quality Gate policy

CHECKS:
  - Scanner completed and uploaded an analysis
  - SonarQube processing task completed for THIS run
  - Gate verdict corresponds to expected revision/branch
  - Required languages/modules/source scope is sufficient
  - New issues and hotspots reflect reviewed policy

OUTPUT:
  - PASS / BLOCK / REVIEW_REQUIRED / INCOMPLETE
  - Rule/profile version, scope, relevant issue summaries
  - A restricted reference to raw evidence
~~~

Do not rely on an empty report file or **matching branch names** to infer results are fresh. Store analyses and evidence-source IDs per authorized permissions.

## 22. Differences between Issue lifecycle and Security Hotspot review lifecycle

The two workstreams differ in nature:

~~~mermaid
flowchart TD
    A["SonarQube observation"] --> B{"Signal type"}
    B -->|Vulnerability / issue| C["Review root cause, determine FP / TP / accept"]
    B -->|Security Hotspot| D["Review security-sensitive context"]
    B -->|Bug / Code Smell| E["Assess reliability/maintainability impact"]
    C --> F["Fix + unit/integration test + rescan"]
    D --> G{"Safe in reviewed context?"}
    G -->|Yes| H["Store explanation, mark valid review"]
    G -->|No| F
    G -->|Unclear| I["Needs information, owner"]
    E --> J["Refactor / test / track debt"]
    F --> K["Gate and issue history"]
    H --> K
    I --> K
    J --> K
~~~

**Reviewing a hotspot** is not merely clicking a button; it requires evaluating **security context**. **Closing a quality issue** also does not prove a vulnerability is fixed if the root cause lies in authorization/architecture or runtime components outside the scanner.

### When reconciling against a new commit

An issue can disappear from the UI because:

- Code was genuinely fixed.
- The file was dropped from scope or the module stopped building.
- The rule was disabled in the Quality Profile.
- Base branch / New Code definition changed.
- Analyzer upgraded and changed location/fingerprints.
- Scanner error or incomplete processing data.

Mark **verified fixed** only after verifying the **root cause was fixed**, with regression tests and analysis on the exact version. **"Issue no longer visible" is insufficient evidence.**

## 23. Correlating SonarQube evidence with CodeQL, Semgrep, and ZAP

Each tool has strengths, yet you should not merge into **a single issue** solely because they share a CWE.

### Combined scenario

| Tool | Hypothetical observation | Scope of proof |
| --- | --- | --- |
| **SonarQube** | Vulnerability flagging SQL concatenation at repository layer | Code indicator per analyzer |
| **Semgrep** | Pattern flagging an SQL query built via concatenation | Code structure matched per rule |
| **CodeQL** | Taint path from controller parameter to SQL sink | Static data path per model |
| **ZAP** | Unexpected response on staging API using safe fixture | Real HTTP behavior within test scope |

### Correlation verification steps

1. Do findings share the same **repository/source revision** or verified deploy → commit mapping?
2. Do they point to the same **root cause/sink** or merely the same CWE?
3. Did ZAP reach the **exact endpoint, method, principal, and fixture**?
4. Is there a control outside the SAST model, e.g., a parameter-binding wrapper?
5. Did DAST complete/scan the right operation without losing auth?
6. Is there a real side effect or behavioral proof, or merely a marker/HTTP 500?

**CodeQL can supply code paths**, SonarQube/Semgrep can pinpoint constructs needing review, and ZAP provides HTTP observations. Never stitch together an exploit narrative when evidence lacks matching revisions/routes.

### Negative DAST does not refute positive SAST

If ZAP reports no issue, possibilities include:

- Crawler never reached the affected endpoint.
- Not logged in with the right role/tenant.
- Inputs/fixtures did not exercise the branch.
- Active scan was restricted or disallowed.
- Staging runs a different artifact from SAST's source.
- DAST rules do not fit the weakness class.

Thus **"ZAP did not report" is insufficient to flip a SonarQube vulnerability to false positive**. Check source conditions and real tests.

## 24. Protecting SonarQube pipeline data and secrets

Running a scanner does not make a system automatically secure. CI/CD holds source access and sends metadata/code snippets to the server; enforce controls:

- **SonarQube Server/Cloud instance** authorized by the org for that source code.
- **Analysis token** with least scope/permission, stored in a secret manager, never committed to the repo.
- Never print tokens in command lines/logs or artifacts; keep TLS validation intact.
- Untrusted PRs must not run build scripts with privileged secrets.
- Quality Profile/Gate/issue triage has explicit edit permissions and audit trails.
- Artifacts holding source snippets, internal paths, and issue data have access controls and retention limits.
- Scanner containers/actions are reviewed and pinned to approved versions/digests.
- Never open broad networks or bypass proxies when scanners fail to connect.

### Operational error example

~~~text
Wrong:
  sonar-scanner -Dsonar.token=real-token-placed-in-log
  Post raw logs to a public issue.

Right in principle:
  Secret retrieved from CI secret store scoped to job.
  Avoid logging tokens in persisted arguments/logs.
  Only authorized owners can view required analysis reports.
~~~

The string **real-token-placed-in-log** is merely an illustrative placeholder, not a credential. When troubleshooting, retain **exit status, task ID, error class**, and redacted log excerpts instead of dumping secrets.

## 25. Practice scenario 1 — Three issues, three distinct responses

Suppose a Spring application has three SonarQube observations:

| ID | Signal group | Code/context snippet |
| --- | --- | --- |
| A-01 | Vulnerability | SQL text concatenates HTTP parameter directly then calls query execution |
| A-02 | Security Hotspot | MD5 hash function used inside a file-checksum processing module |
| A-03 | Code Smell/Maintainability | Permission-check logic duplicated across two controllers |

### Questions

1. Must A-01 wait for ZAP to confirm a successful exploit before fixing?
2. Can A-02 be set to "safe" immediately because it sits in a module named **checksum**?
3. Is A-03 already proven vertical privilege escalation?
4. After fixing A-03 with a shared helper, what tests should exist?
5. If A-01 and A-02 share the same dashboard severity label, can you prioritize solely by comparing that label?

### Reference answers

**1.** No. If code review confirms external input concatenates directly into SQL text without parameter binding, there is strong reason to fix the root cause and add regression tests. ZAP can add runtime evidence, yet **is not a prerequisite for fixing a clearly unsafe pattern**.

**2.** No. Inspect all callers and consumers of the checksum, whether data is adversarial, whether output serves integrity/authentication, and current cryptographic policy. Module names **do not prove safety**.

**3.** Not yet. Duplicated code is a maintainability signal. Test the role/operation/object matrix and side effects to confirm whether authorization is actually flawed.

**4.** Test USER denied, appropriately scoped ADMIN allowed, wrong-tenant/wrong-scope ADMIN denied, and forbidden operations **produce no side effects**.

**5.** No. Weigh **signal type, review status, evidence confidence, business impact, and release policy**.

## 26. Practice scenario 2 — Reviewing a conditional Security Hotspot

An internal library defines:

~~~java
final class DigestSupport {
    byte[] hash(byte[] input) throws Exception {
        return MessageDigest.getInstance("MD5").digest(input);
    }
}
~~~

Two teams share the library:

- **QA team:** matches test fixture files without defending against attacker-crafted collisions.
- **Identity team:** uses hash output to store password authentication data.

### Questions

1. Can the entire class be reviewed "safe"?
2. Do QA and Identity usages carry the same risk?
3. When fixing Identity's part, what approach should be chosen?
4. If QA keeps using a similar helper, what limits/documentation are needed?
5. Why should the two callers not necessarily share one review status?

### Reference answers

**1.** No. The same API serves **two purposes**; review must cover all callers or split responsibilities so an overly broad safe verdict is not misapplied.

**2.** No. QA's non-adversarial context is a separate case; Identity storing passwords with plain MD5 is a weak design requiring remediation.

**3.** Use **dedicated password hashing** such as Argon2id/scrypt/bcrypt/PBKDF2 per policy, with salts and proper parameters. If legacy data exists, plan migration/rehash strategies, compatibility tests, and never expose passwords.

**4.** Restrict the API strictly to non-security uses if genuinely needed, avoid method names like **hashPassword**, document the threat model, add tests, and re-review whenever callers or use cases change.

**5.** Because review conclusions depend on **consumer, asset, input assumptions, and security objectives**, not just class or algorithm.

## 27. Practice scenario 3 — Quality Gate green yet review incomplete

A pipeline reports:

~~~text
PR #demo-217
Source revision             : example-commit-217
Sonar scanner upload        : successful
Sonar processing             : successful
New vulnerability count     : 0
New security hotspots       : 3
Hotspots reviewed            : 0
New bug count                : 0
New code coverage            : meets project condition

Quality Gate (current configuration):
  No condition requiring review of new hotspots.
Result:
  PASS
~~~

### Questions

1. Is **PASS** a technically valid status of the configured gate?
2. Does **PASS** prove the three hotspots are safe?
3. If the team wants to require reviewing new hotspots, what should change?
4. Should each hotspot be manually turned into a vulnerability so the gate blocks?
5. What if the SonarQube edition/version lacks the desired condition?

### Reference answers

**1.** Possibly. If the current gate **does not require** reviewing hotspots, it can PASS strictly per **configured conditions**. That is a fact about the policy, **not about all risks**.

**2.** No. The three hotspots remain **unreviewed**; there is no evidence they are safe or dangerous.

**3.** Align on requirements, owners, deadlines, and review thresholds; add the matching condition to Quality Gate if supported or add a dedicated **CI step checking review status**. Test the workflow with a synthetic hotspot.

**4.** No. That distorts taxonomy. An unreviewed hotspot is not a verified vulnerability; **gate on review status**, do not fake labels.

**5.** Use an **external policy evaluator/automation** with authorized APIs/reports and version-specific logic, or require manual approval in protected branch/release workflows. Do not assume every feature exists in every SonarQube edition.

### Gate rule design exercise

Build a table:

~~~text
Event | SonarQube issue group | Required check
Expected scope | Gate condition | Owner
If incomplete | Exception authority | Retest proof
~~~

In the table, distinguish **Quality Gate metrics** from **CI completeness signals** and **review approvals**.

## 28. Practice scenario 4 — A finding vanishes after an upgrade

Before analyzer upgrade:

~~~text
Source revision       : example-commit-300
Quality Profile       : org-java-security-v1
Scanner/analyzer      : release-A
Vulnerability issues  : 4
Security Hotspots     : 5
Excluded files        : src/generated/**
~~~

After upgrade:

~~~text
Source revision       : example-commit-300 (unchanged)
Quality Profile       : org-java-security-v2
Scanner/analyzer      : release-B
Vulnerability issues  : 2
Security Hotspots     : 6
Excluded files        : src/generated/**, src/main/java/demo/legacy/**
~~~

### Questions

1. Can we conclude two vulnerabilities were fixed?
2. Which factors changed results without code edits?
3. Should the added exclusion be accepted without review?
4. What evidence is needed before claiming the new ruleset is better?

### Reference answers

**1.** No. Code did not change; reduced issue counts may stem from **rules/profiles/exclusions/fingerprints** or models. Do not call verified fixed.

**2.** Analyzer/rule semantic changes, profile rule enable/disable changes, altered exclusion scopes, issue classification shifts, and dedup/fingerprinting.

**3.** No. Excluding another source module can **drop coverage** and hide findings.

**4.** Compare on the same source revision and scope, diff rules, check positive/negative fixtures, severity/type shifts, independent review outcomes, and analysis coverage/speed. Record reasons for changes.

## 29. Turning SonarQube results into an actionable triage ticket

A report merely listing "5 vulnerabilities, 12 hotspots, 40 smells" fails to answer **who does what next**. Sample ticket:

~~~yaml
triage_record:
  observation: "SQ-DEMO-033"
  project: "customer-platform"
  branch: "main"
  source_revision: "example-commit-33"
  sonar_product: "approved-server-or-cloud"
  scanner_version: "pinned-version"
  analyzer_profile: "reviewed-profile-revision"

  classification: "vulnerability"
  rule_summary: "Potential dynamic SQL construction"
  source_location: "CustomerController.java:48"
  evidence:
    external_input: "@RequestParam name"
    sensitive_api: "JdbcTemplate.queryForList"
    dataflow_reviewed: true
    authentication_context: "route-level review required"
    runtime_test_status: "not-run"
  verdict: "needs-information"
  owner: "customer-api-team"
  next_action: "Review data binding and add regression test"
  risk_acceptance: null
  follow_up: "Recheck on fixed source revision"
~~~

These keys are an **illustrative internal schema**, not SonarQube API issue fields. Setting **dataflow_reviewed: true** is only valid after a reviewer actually inspected path info or verified code, **not just because the rule mentions dataflow**.

### A valid triage record requires

1. **Issue identity** plus rule ID, source revision, and product/analyzer profile.
2. **Accurate signal type**: vulnerability, hotspot, or quality.
3. **Source location/caller** and appropriate impact.
4. **Evidence and limitations**, not just a severity label.
5. **Verdict** and reviewer/owner.
6. **Next action**: fix, review, regression, triage, or risk decision.
7. **Retest evidence** on the updated commit/deployment.

If converting a hotspot into a fix task, keep the link to the **hotspot review** rather than erasing provenance and opening a fresh issue just to clean up statistics.

## 30. Common misconceptions to avoid

| Misconception | Why it is wrong | How to fix |
| --- | --- | --- |
| "Security Hotspot = vulnerability" | Hotspot is sensitive code needing review | Implement contextual review |
| "Hotspots aren't vulnerabilities so skip them" | Misses real security risks | Owners/review SLAs and evidence |
| "Vulnerability = exploit already happened" | SAST does not observe production attacks | Separate findings from runtime proof |
| "Issue lacks a trace so it's untrustworthy" | Not all rules are dataflow rules | Check rule type and suitable evidence |
| "Code Smell = security bug" | Maintainability differs from exploit | Test guards/policies if suspicious |
| "Code Smells never relate to security" | Can make auth logic hard to review | Assess impact on security-critical paths |
| "High security rating means fully protected" | Ratings/metrics cover only active rules/scope | Add tests, threat models, and DAST |
| "0 vulnerabilities so skip reviewing hotspots" | Two different signal classes | Review hotspots per policy |
| "Severity = business priority" | Impact depends on exposure and assets | Triage by risk context |
| "Debt estimate = danger level" | Fix effort is not exploitability | Separate cost, severity, and impact |
| "One safe hotspot means all callers safe" | Contexts/callers differ | Review callers and usage conditions |
| "False positive = accepted risk" | FP is a wrong detection; accepted risk is real | Separate workflows and statuses |
| "Rule disabled and issue vanished means fixed" | Detection coverage may be lost | Preserve profile/exclusions/version history |
| "Green New Code means whole codebase safe" | Legacy debt and runtime risks persist | Track overall backlog and deep checks |
| "Quality Gate PASS = scanner ran completely" | Gate may reflect stale data or narrow scope | CI verifies run/revision/completeness |
| "Adding sonar.sources alone covers Java" | Bytecode/build context may be needed | Use proper scanner/build integration |
| "No ZAP alert means SonarQube FP" | DAST may lack auth/coverage | Verify each piece of evidence |
| "An HTTP 500 proves SQL injection" | No proof of mechanism yet | Triage request/response and code |
| "Print scanner token in CLI logs for convenience" | Credential leak | Use CI secrets, redact logs |
| "Reviewed hotspot stays safe forever" | Code/callers/threat models change | Re-review on change triggers |

## 31. Operational checklist

**Signal classification**

- [ ] Distinguish vulnerabilities, hotspots, bugs/reliability, and smells/maintainability.
- [ ] Never classify all security-related findings as confirmed exploitable.
- [ ] New hotspots have owners and an evidence-based review workflow.
- [ ] False positives differ from accepted risks, and both differ from safe hotspot reviews.
- [ ] Severity, confidence, business impact, and repair effort assessed separately.
- [ ] Never treat CWE/rule titles as runtime conclusions.

**Review and remediation**

- [ ] Review matches exact source revision/branch/project/quality profile.
- [ ] Source/sink or API/operation/role context fits the rule.
- [ ] Callers, framework wrappers, and actual controls inspected.
- [ ] A hotspot concluded safe records rationale, scope, and re-review conditions.
- [ ] Real vulnerabilities receive root-cause fixes, not merely disabled rules.
- [ ] Code smells near authorization/validation have pre/post-refactor regression tests.
- [ ] Never close issues solely because they vanished after ruleset or exclusion edits.

**Quality Gate and CI/CD**

- [ ] Quality Profiles and Quality Gates have owners, reviews, and version tracking.
- [ ] New Code policy and overall backlog are not conflated.
- [ ] Security hotspot review policy checked separately if required.
- [ ] Analysis source scope, languages, build context, and exclusions are complete.
- [ ] CI confirms exact run/revision, server processing, and gate verdict.
- [ ] Scanner errors, disconnects, timeouts, or missing reports never auto-PASS.
- [ ] Tokens/sensitive source are never exposed in CI logs/artifacts.
- [ ] Untrusted PR runners never receive high-privilege credentials.
- [ ] Retest process runs on exact commit/deploy within approved scope.

**SAST/DAST correlation**

- [ ] Never let negative ZAP results automatically dismiss positive SAST findings.
- [ ] Never treat source traces as proven runtime exploits.
- [ ] When correlating, align API/operation/role/tenant and source→deploy mapping.
- [ ] Use synthetic fixtures, rate/side-effect bounds, and approved staging.
- [ ] Raw evidence enforces redaction, RBAC, retention, and reviewers.

## Key takeaways

A **Vulnerability** in SonarQube is a **security weakness signal needing verification and risk-based handling**; a **Security Hotspot** is **sensitive code needing human contextual evaluation**, which may turn out safe or require fixing; and **bugs/code smells** primarily reflect **reliability and maintainability** yet can indirectly impact security-critical logic. Never confuse **severity with exploitability**, **technical debt with risk**, **reviewed hotspots with safe hotspots**, or a **green Quality Gate with whole-system security**. When operating SonarQube in DevSecOps, verify **Quality Profile, New Code, analysis scope, review status, and fix evidence**, and pair **Semgrep/CodeQL** for static analysis with **ZAP/API tests** for runtime verification inside CI/CD that never swallows scanner errors.
