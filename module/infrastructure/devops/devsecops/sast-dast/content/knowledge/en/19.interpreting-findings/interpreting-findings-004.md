# Distinguishing Severity, Confidence, and Verification Status

## 1. Why Must a Finding Be Read Across Multiple Axes?

When **Semgrep**, **CodeQL**, or **OWASP ZAP** raises a security alert, the result view may show words such as **High**, **Medium**, **Low**, **Error**, **Warning**, **confidence**, **precision**, **confirmed**, **false positive**, or **needs review**. These labels are easily misread as a single conclusion: “There is a dangerous bug and the tool has proven it.” In practice, they usually describe **distinct dimensions** of a security hypothesis.

For example, a DAST tool detects an input point that might cause SQL injection and assigns **high severity**, yet **medium confidence** because it has not observed database impact. A SAST rule may assign **high confidence** that code calls a risky API, yet **low severity** when the function only processes dummy test data. A finding may be **verified as real** while the organization decides to **accept the risk for a bounded time**, or it may remain unverified because the test environment failed.

In the **DEVSECOPS_SAST_DAST** module, the goal is to choose the right **SAST** source-code analysis and **DAST** running-application testing methods, while learning to read evidence, verify results, handle false positives, and configure checks in **CI/CD**. This lesson in the **Interpreting Findings** chapter focuses on three distinct axes:

- **Severity:** If the issue is real in the evaluated context, **how serious is the security impact or risk?**
- **Confidence / precision:** **How strongly do the evidence and detection method** support trusting the tool's hypothesis?
- **Verification status:** What has the team **done to verify it**, what is the current conclusion, and is there enough evidence to close or continue?

The three axes are **not identical, not interchangeable, and must not be inferred from one another**. High severity does not turn a hypothesis into fact. High confidence does not prove high impact. A verified finding does not mean it has been fixed or accepted.

### 1.1. Lesson Objectives

You will be able to:

1. Explain and record **severity, confidence, and verification status** separately for a finding.
2. Distinguish **tool-provided severity**, **technical impact**, **business risk**, **priority/SLA**, and **CVSS score**.
3. Understand how confidence arises from **rules, data paths, responses, browser observations, controls, and tool limitations**.
4. Design **safe, controlled verification steps** for SAST/DAST on a lab application.
5. Classify **confirmed/true positive**, **false positive**, **needs verification**, **not reproducible**, **scan failure**, and **coverage gap**.
6. Read outputs from **Semgrep, CodeQL, and ZAP**, comparing non-equivalent metadata.
7. Assess **remediation priority** without mistaking a confidence label or CWE prevalence for severity.
8. Establish a **finding lifecycle**, triage template, ownership, and **CI/CD gates** that do not turn “falsely green” when tools fail to run.

**Safety boundary:** all testing examples use an **authorized lab/staging environment**, synthetic accounts and data, with bounded side effects. Never send dangerous payloads to production, access another party's data, or use an unverified alert to expand testing permissions.

## 2. Quick Comparison Table of the Three Axes

| Axis | Core Question | Typical Inputs | Example Outcome | Does Not Prove |
| --- | --- | --- | --- | --- |
| **Severity** | How dangerous is this issue if real? | Weakness class, exploit preconditions, confidentiality/integrity/availability impact, business context | High | That the alert is verified |
| **Confidence** | How trustworthy is the current signal? | Rule precision, dataflow, request/response evidence, controls, parser limits | Medium | Actual business damage |
| **Verification status** | How far has the team verified it? | Reproduction, code review, test fixtures, evidence, owner | Confirmed | That it is fixed or risk-accepted |

### 2.1. Example: Findings That Cannot Be Compared by a Single Number

| Hypothetical Finding | Tool Severity | Tool Confidence | Verification Status | Meaning |
| --- | --- | --- | --- | --- |
| F-101: Lab API shows BOLA signal on admin endpoint | High | Low | Needs verification | Serious **if true**, but evidence is weak; verify permissions and fixtures immediately |
| F-102: Preference cookie on public page lacks HttpOnly | Low | High | Confirmed | Cookie attribute verified, yet impact assessment must look at what the cookie is used for |
| F-103: Taint path from request to parameterized SQL query | High | Medium | False positive after review | Scanner suspected an issue; code and tests prove the sink does not concatenate SQL along that path |
| F-104: Stored XSS in lab dashboard, proven with harmless browser test | High | High | Confirmed, remediation pending | Verified defect requiring fix; test fixtures must still be cleaned up |

**F-101 should not be ignored just because confidence is low**, nor should it be presented as a proven vulnerability. **F-102 does not become High** merely because confidence is high. **F-103 is not “Low severity” when the hypothesis is actually refuted**; original tool severity can stay in history while status is false positive with rationale.

## 3. Reading a Finding as an Evidence Dossier

A finding typically contains multiple fields:

~~~text
Finding ID / Fingerprint
Tool and rule/query/plugin ID, tool version
Title / CWE / category
Severity or risk level
Confidence / precision (if provided by tool)
Source location or request URL
Source -> propagation -> sink / HTTP request-response
Evidence / trace / stack / screenshot
Environment, branch/commit, build, identity/tenant
Verification status, owner, timestamp
Remediation, risk acceptance/suppression
~~~

Not every tool emits every field. When **confidence** or **verification status** is missing, do not fill in “High” or “Confirmed”. Record **Not provided by tool**, then add the **triager's assessment** with evidence source, timestamp, and owner.

### 3.1. Separating Data Layers

| Data Type | Origin | Example | Accountable Party |
| --- | --- | --- | --- |
| **Tool observation** | Semgrep/CodeQL/ZAP | Rule match, HTTP 302, query path | Tool and scan configuration |
| **Hypothesis** | Scanner or analyst | “Possible open redirect” | Triager |
| **Reproduction** | Test harness/browser/code review | Lab input makes `Location` point outside policy | Verifier |
| **Impact assessment** | Security + product owner | Redirect in login flow could be abused | Security/product owner |
| **Disposition** | Triage process | Confirmed / FP / Needs verification | Triage owner |
| **Remediation state** | Issue tracker/engineering | Fix in progress / Deployed / Verified fixed | Engineering + verifier |
| **Acceptance/exception** | Authorized decision-maker | Risk accepted until date X | Risk owner per policy |

Do not mark **“confirmed”** simply because a scanner automatically assigns “high confidence” or “verified” under plugin-specific logic. Field names must be interpreted according to the **tool's definition and version**, while organizational conclusions are stored separately.

## 4. Severity: Impact, Preconditions, and Context

### 4.1. Severity Is Not Remediation Priority

**Technical severity** reflects how severe the consequences of a defect would be if triggered under evaluated conditions. **Risk** typically adds likelihood/preconditions, exposure surface, environment, and asset value. **Priority** is an action-ordering decision based on risk together with SLAs, fix effort, dependencies, and operational constraints.

Examples:

- A **High** defect on a public endpoint handling real customer data may need fixing before release.
- A defect with the same CWE in a **demo route excluded from production builds** may carry a different priority once scope is verified.
- A verified **Medium** defect in a critical component or one actively exploited per reliable intelligence may be prioritized higher than an unverified High alert of unclear reachability.

Do not assume a universal formula **priority = severity × confidence**. Confidence mainly reflects **certainty of the evidence**, not attacker exploitation probability or business impact. Multiplying them easily produces distorted rankings.

### 4.2. Reference Severity Tiers

| Label | Typical Interpretation | Application Note |
| --- | --- | --- |
| **Critical** | Potentially massive impact with favorable exploit preconditions per policy | Do not assign automatically to every CWE in a category |
| **High** | Potential severe impact to confidentiality, integrity, or availability | Must verify asset/role/exposure |
| **Medium** | Moderate impact or dependent on significant preconditions | May still require remediation under SLA |
| **Low** | Limited impact in the current context | Does not mean “no bug” |
| **Informational** | Observation or configuration note worth knowing | May not be a vulnerability |

**These are instructional descriptions, not a mandatory scale across all products.** ZAP, Semgrep, CodeQL, and ticketing systems use different labels/metadata; some do not use all five tiers. Internal policy must define mapping criteria and rule versions.

### 4.3. Three Severity Layers Must Be Distinguished

~~~mermaid
flowchart LR
    A["Tool severity: label from rule/plugin"] --> B["Technical assessment: impact and preconditions"]
    B --> C["Business risk and priority: asset, exposure, controls, SLA"]
    C --> D["Remediation decision per owner/policy"]
~~~

**Tool severity** is a helpful starting point, yet it may simply be a rule default unaware of assets and actual exploit paths. **Technical assessment** adds code/runtime evidence. **Business prioritization** requires asset classification, exposure, environment, and data ownership; tools must never make these decisions alone.

### 4.4. Questions to Ask When Assessing Severity

1. Which property is violated: **confidentiality, integrity, availability**, or other business properties?
2. Who can trigger it: **anonymous, authenticated user, partner, internal user, or admin**?
3. Does it require **rare conditions, victim interaction, specific state, or multiple steps**?
4. Is the affected data **synthetic, public, internal, sensitive, or production**?
5. Does the flaw cross **tenants, users, roles, or services**, or only affect a self-owned object?
6. Do existing controls such as **object authorization, CSP, or network isolation** actually bound impact?
7. Is it reproducible in the **deployed build** or only in dead/unused code?
8. Are blast radius and consequences **measured or inferred with explicit bounds**?

**Do not inflate severity just because a vulnerability name sounds scary**, nor downgrade it merely because no public exploit is known. Severity needs **assumptions and evidence**.

## 5. CVSS, CWE, and Severity Are Not Three Names for One Field

### 5.1. CWE Describes Weakness Types

**CWE (Common Weakness Enumeration)** classifies design/coding weaknesses, such as **improper input validation, XSS, SQL injection, authorization**. CWE helps aggregate, categorize findings, and guide remediation. **CWE is neither a severity score nor proof that an issue exists in the application.**

A finding tagged **CWE-79** is not automatically High; you must inspect browser execution capability, roles, origins, and viewer surface. A rule tagged with a CWE can also be a **false positive**.

### 5.2. CVSS Describes Severity Against a Criterion System

**CVSS (Common Vulnerability Scoring System)** describes and scores vulnerability characteristics under a specific standard version. Versions such as **CVSS v3.1** and **CVSS v4.0** differ in metrics and scoring formulas; **do not compare scores across versions without recording the version and vector**.

Example of what a report should record:

~~~text
CVSS version: <3.1 or 4.0, if scoring applies>
CVSS vector: <vector string supplied by tool/analyst>
Base score: <score under the exact version>
Rationale: <assumed attack prerequisites, impact, and environment>
Status: <verified or still a hypothesis>
~~~

This is a **placeholder template**, not a real CVSS vector. Never assign a score like **9.8** solely from a CWE name or an under-evidenced alert. CVSS evaluation must fit the **version, system scope, and organizational policy**.

### 5.3. External Prioritization Signals

Some risk programs also incorporate:

- **CVE**: identifier for a disclosed vulnerability, not a severity rating by itself.
- **EPSS**: probabilistic estimate of exploitation within a time window per source models, **not finding confidence**.
- **KEV or observed exploitation catalogs**: prioritization signal when matching affected asset/software versions, not a substitute for verifying whether the app is actually impacted.
- **Exposure/asset criticality**: internal application metadata used to decide priority.

Do not attach these signals to a custom SAST/DAST finding if they **lack matching identifiers/scope**. A disclosed vulnerability in a third-party library also requires checking **version, reachability, and configuration**, unlike a custom application logic bug.

## 6. Confidence: Signal Strength, Not Impact

### 6.1. Different Sources of Confidence

In SAST, confidence may be expressed via **precision** or rule attributes:

- **Pattern match:** statement resembles a dangerous pattern; untrusted data not yet confirmed.
- **Taint flow:** data flows from source to sink per tool model; may miss sanitizers/custom wrappers.
- **Path-sensitive analysis:** may consider branch conditions, yet still bounded by build scope, library models, and dynamic features.
- **Semantic/context proof:** actual review confirms validation is missing along a reachable path.

In DAST, confidence typically rises with **concrete requests/responses, controlled comparisons, and runtime behavioral proof**:

- Directly observing a header/cookie is strong evidence of **header attributes**.
- A generic error response is insufficient to conclude **SQL injection**.
- A payload appearing as text does not prove **XSS executed**.
- A **200** response with user B's token does not prove BOLA if the body contains none of A's private data.
- A redirect reaching an out-of-policy external host in a lab browser is stronger evidence than a parameter merely named **redirect**.

### 6.2. Illustrative Confidence Scale

| Label | Example Internal Convention | Example |
| --- | --- | --- |
| **Low** | Weak pattern or multiple plausible benign explanations | XSS alert raised solely because a string appears in response |
| **Medium** | Notable data path or response signal, missing controls/guards | Taint path from request into an uninspected SQL wrapper |
| **High** | Clear relevant evidence, low noise, strong preconditions and controls | Response to invalid input sets an out-of-policy `Location` on lab endpoint |
| **Not available** | Tool omits the label or insufficient info exists | Rule metadata provides only severity |

This scale is **strictly an illustrative convention**; products may use labels like **False Positive / Low / Medium / High** or a **precision** field. Never mechanically map **confidence=High** to **verification=Confirmed**.

### 6.3. Confidence Can Change After Triage

Suppose a rule initially reports:

~~~text
Source: HTTP parameter "q"
Sink: JdbcTemplate.query(sql)
Severity: High
Confidence: Medium
Status: Needs verification
~~~

When a reviewer opens the code:

~~~java
// Example query using parameter binding.
String sql = "SELECT id, title FROM docs WHERE category = ?";
return jdbcTemplate.query(sql, rowMapper, requestCategory);
~~~

If the source is only passed as a **bind parameter** and never concatenated into SQL syntax along that path, the finding can be a **false positive** of an overly broad source→sink model. Investigation raises **certainty in the FP conclusion**, not confidence in the **“SQL injection exists” hypothesis**. Reports should store **original tool confidence** and **verified disposition** separately to avoid conflating meanings.

### 6.4. Confidence Can Be High Even When No Vulnerability Exists

For example, a rule accurately matches **window.location.assign(next)**, yet **next is selected from a fixed route ID lookup table**. The tool can be highly confident **the navigation API was called**; that does not mean an open redirect exists. Inspect **source, guards, policy, browser behavior, and scope**.

**Confidence does not measure the truth of every inference drawn from a finding.** It may measure only the reliability of a pattern, heuristic, or path, depending on tool definitions.

## 7. Verification Status: Classifying Collected Evidence

**Verification status** answers: “How far has an approved person or process validated this hypothesis?” It requires a **state transition history**, an owner, and an evidence trail; it cannot be replaced by the color of a severity badge.

### 7.1. Suggested Status Set

| Status | Lesson Definition | Minimum Evidence / Action |
| --- | --- | --- |
| **NEW / UNTRIAGED** | Newly ingested from scanner, not yet reviewed | Record tool, rule, build, location, and owner |
| **NEEDS_VERIFICATION** | Hypothesis exists, evidence is insufficient | Formulate verification questions, locate test data and scope |
| **IN_VERIFICATION** | Under source review / controlled testing | Save test plan, assignee, progress |
| **CONFIRMED / TRUE_POSITIVE** | Violates a security property under tested conditions | Reproduction or sufficiently strong source/config proof, controls, and policy |
| **FALSE_POSITIVE** | Finding hypothesis is wrong for the stated case | Specific rationale, evidence, and reviewer |
| **NOT_REPRODUCIBLE** | Tested within allowed bounds but did not reproduce | Record build, role, token, data, limits; never equate with FP |
| **BLOCKED / UNTESTED** | Missing permissions, fixtures, environment, tool, or test conditions | Record blocker, owner, and resolution step |
| **DUPLICATE** | Same root cause/issue already tracked | Link primary finding and merge basis |
| **OUT_OF_SCOPE** | Outside approved test scope or ownership | Stop testing, route to proper owner |

This is an **illustrative organizational status set**, not mandatory column names in Semgrep, CodeQL, or ZAP. Many systems merge or split states. What matters is **clear definitions and preserving history**.

### 7.2. False Positive Differs from Not Reproducible

A **false positive** means evidence is sufficient to refute the finding's hypothesis under the described conditions, for example:

- Rule flags **SQL injection**, yet untrusted input is **bound strictly as data** on a verified path.
- Scanner flags **missing Secure** on a cookie, yet the cookie is a non-sensitive UI preference and policy confirms the flag is not required; document why it does not apply to the flagged cookie type.
- Rule detects **trust-all TLS** in a unit-test fixture that cannot be deployed and has no runtime path in the current build, backed by verification proof.

**Not reproducible** may stem from **MFA, expired sessions, missing account roles, wrong fixtures, WAFs, caches, mismatched versions, or blocked requests**. That is insufficient to prove the hypothesis false. Record the limitations rather than using “FP” to shrink alert counts.

### 7.3. Confirmed Does Not Mean Fixed

After verifying a vulnerability, organizations also need a **separate remediation status**:

~~~text
Verification:
  CONFIRMED

Remediation:
  OPEN -> FIX_IN_PROGRESS -> FIX_DEPLOYED -> FIX_VERIFIED -> CLOSED

Risk decision:
  STANDARD_REMEDIATION or ACCEPTED_WITH_EXPIRY or MITIGATED
~~~

A finding may be **CONFIRMED + FIX_IN_PROGRESS**, **CONFIRMED + RISK_ACCEPTED_UNTIL_DATE**, or **CONFIRMED + FIX_VERIFIED**. All remain real findings; never relabel them as FP just because they were fixed or risk-accepted.

### 7.4. Risk Acceptance Differs from Suppression

| Action | Purpose | Must Not Be Treated As |
| --- | --- | --- |
| **False positive disposition** | Refute a wrong hypothesis with evidence | Decision to accept a real vulnerability |
| **Risk acceptance** | Authorized acceptance of a known risk with conditions/expiry | Technical fix or confirmation that no bug exists |
| **Suppression/ignore** | Hide or exclude a finding from certain views/gates with rationale | Proof of safety without review |
| **Duplicate link** | Group symptoms of the same root cause | Deleting evidence or dropping accountability |
| **Mitigation** | Reduce impact/likelihood with compensating controls | Always equivalent to eliminating root cause |
| **Fix verified** | Regression proves the fix in the deployed build | Proof that every service/tenant/edge is fixed |

A suppression needs an **owner, rationale, scope, expiration condition, and re-check process**. In particular, never use ignore rules to make a dashboard look clean while the rule still detects a real issue.

## 8. State Lifecycle of a Finding

~~~mermaid
flowchart TD
    A["NEW: receive alert"] --> B["Preflight: data source and scan health"]
    B --> C{"Valid rule/target/build?"}
    C -->|No| D["SCAN_FAILURE / OUT_OF_SCOPE"]
    C -->|Yes| E["NEEDS_VERIFICATION"]
    E --> F["Formulate hypothesis + positive control"]
    F --> G["Bounded reproduce / source review"]
    G --> H{"Conclusive evidence?"}
    H -->|Violation proven| I["CONFIRMED"]
    H -->|Hypothesis refuted| J["FALSE_POSITIVE"]
    H -->|Insufficient| K["BLOCKED / NOT_REPRODUCIBLE"]
    I --> L["Prioritize by impact + asset + policy"]
    L --> M["Remediate / mitigate / accepted risk"]
    M --> N["Regression + verify fix"]
    N --> O["Close with history and evidence"]
    J --> P["Close FP with rationale and reviewer"]
    K --> Q["Owner, blocker, and retest schedule"]
~~~

**Scan health** is evaluated **before** drawing risk conclusions from results. If CodeQL failed to build a valid database or ZAP saw only the login page due to an expired session, branches without alerts cannot be called safe.

### 8.1. Criteria for State Transitions

| From → To | Required | Must Preserve |
| --- | --- | --- |
| NEW → NEEDS_VERIFICATION | Alert parses cleanly, target in scope | Tool metadata, redacted original evidence |
| NEEDS_VERIFICATION → IN_VERIFICATION | Owner and scoped test plan | Build/identity/fixture/hypothesis |
| IN_VERIFICATION → CONFIRMED | Violation proven against policy and test conditions | Controls, reproduction, evidence, and impact |
| IN_VERIFICATION → FALSE_POSITIVE | Evidence refutes assumed source→sink or impact | Specific path/guard/context inspected |
| IN_VERIFICATION → BLOCKED | Objective impediment exists | Owner, cause, next action |
| CONFIRMED → FIX_VERIFIED | Fix deployed, bug no longer reproduces, valid behavior works | Regression evidence, fixed version |
| CONFIRMED → ACCEPTED | Risk owner approves with scope and expiration | Rationale, review deadline, compensating controls |

**Do not force every alert into TP or FP immediately.** Pending verification and setup errors are valid statuses when reported transparently, provided they do not accumulate indefinitely without an owner/SLA.

## 9. Evidence: From Observation to Conclusion

### 9.1. Practical Evidence Levels

| Level | Contains | Example | Value |
| --- | --- | --- | --- |
| **E0 — Metadata** | Rule ID/title/severity only | “Possible SQL injection” | Suggests where to look |
| **E1 — Static trace** | Source/sink/code lines and possible flow | Request parameter reaches query method | Useful for locating; does not prove runtime |
| **E2 — Dynamic observation** | Runtime request/response | Observed 403 or SQL message | Real observation, though multiple causes possible |
| **E3 — Controlled comparison** | Positive + negative on same build/role/fixture | Token A reads A; token B reads A and is denied/allowed | Isolates effect of a single variable |
| **E4 — Verified property violation** | Controls, post-request state, context, and policy | B reads A's private data violating policy | Basis to confirm finding |

This is an **instructional model**, not an official scanner confidence metric. Clear configuration evidence (e.g., production config directly disabling hostname verification) can suffice to confirm a misconfiguration without trying to exploit production. Conversely, an HTTP **200** response may fail to prove access if the body is merely an error message.

### 9.2. “I Observed” vs “I Inferred”

Example of a strong description:

~~~text
Observation:
  Staging app returned Location pointing to receiver.lab.example.test.
  Input next sent by test client; response status 302.

Inference:
  The next parameter likely controls the redirect destination.

Expected policy:
  Login endpoint may only redirect to internal application routes.

Verification:
  In a valid authenticated test session, lab browser followed an external
  allowlist-violating target; control next=/orders still redirected to /orders.

Conclusion:
  Confirmed open redirect under tested conditions.

Not proven:
  No proof that real users were tricked or tokens leaked.
~~~

Avoid replacing “may” with “definitely” for untested impact. Accurate conclusions help developers fix the **root cause** and help managers assign the right **severity**.

### 9.3. Controls to Reduce Noise

| Hypothesis | Control Case | Negative / Change Case | Noise Eliminated |
| --- | --- | --- | --- |
| BOLA | User A reads object A | User B in same role reads object A | Expired token B or missing object A |
| XSS | Harmless string stored and rendered as text | Harmless browser check in lab | WAF, CSP, different template, or different role |
| SQLi | Valid query with normal input | Unusual fixture input with DB observation | 500 from unrelated bug, timeout, rate limit |
| Open redirect | `next=/orders` → `/orders` | `next=lab receiver` → out-of-policy target | SSO redirect, URL parsing, session issues |
| TLS cert | Direct client with right SNI/CA | Lab cert with wrong SAN/CA in fixture | Browser behind intercepting proxy or different trust store |
| Token audience | Valid test-issuer token with right audience & signature | Same conditions except wrong audience | Broken token signature or expired token |

In every test, vary **one significant condition at a time** while holding **build, environment, actor, resource, time, and policy** constant. That is the difference between “an alert appeared” and “a hypothesis was verified.”

## 10. Reading Semgrep Findings: Rule Severity Is Not Confidence

### 10.1. Distinguishing Fields

Semgrep supports rules with metadata such as **id, message, languages, severity, patterns/mode, metadata**. Depending on engine, scan type, and platform, severity presentation in CLI/UI can vary. Traditional rules commonly use **ERROR, WARNING, INFO**; do not map them directly to CVSS Critical/High/Medium/Low.

Illustrative rule example:

~~~yaml
rules:
  - id: training.java.raw-redirect-review
    languages: [java]
    severity: WARNING
    message: "Review redirect destination supplied by a caller"
    pattern: $RESP.sendRedirect($REQ.getParameter(...))
    metadata:
      category: security
      cwe: "CWE-601"
      lesson: interpreting-findings
~~~

**This is a training rule**, catching only a direct call pattern. It does not know whether redirecting is an intended feature or whether a caller can choose an out-of-policy URL, and it may miss helpers/wrappers. In a real codebase, a rule may need **dataflow/taint, sanitizers, and typed object models**; test all behavior with the actual engine version.

### 10.2. Output Example Requiring Careful Reading

~~~text
Rule: training.java.raw-redirect-review
File: src/main/java/lab/ContinueController.java
Line: 42
Rule severity: WARNING
Message: Review redirect destination supplied by a caller
Verification status: Not provided by raw rule output
Business priority: Not yet assessed
~~~

The value **WARNING** is only rule metadata. If an analyst sees the controller calls **sendRedirect** with a constant path resolved from a **server-side route registry**, the warning may be an FP for the open-redirect hypothesis. If the request parameter goes straight to the sink without guards and the lab browser confirms an out-of-policy redirect, it is a TP.

### 10.3. When Pattern and Taint Analysis Have Different Confidence

Example:

~~~java
String next = request.getParameter("next");
String destination = safeRouteRegistry.resolve(next);
response.sendRedirect(destination);
~~~

A simple pattern sees **sendRedirect(destination)** or **request.getParameter**. To conclude, check whether **safeRouteRegistry.resolve** returns only predefined routes or accepts arbitrary URLs. The name **safeRouteRegistry** is not itself a sanitizer; only implementation and tests count.

A taint rule that does not model `resolve` may yield different confidence than a long trace. Confidence here reflects **certainty under the analysis model**, not rule severity.

### 10.4. Triaging a Semgrep Finding

1. Read **rule ID, version, message, severity, and file/line**.
2. Open where source and sink are described; know how deeply the tool supports **taint/dataflow**.
3. Check guards/validation and **reachable conditional branches**.
4. Verify **build/profile/reachability** and scanned file scope.
5. If a lab environment exists, verify **authorized runtime behavior** without triggering real side effects.
6. Record **verification status** from evidence, never substituting rule severity.
7. Retain **fingerprint/rule version** to know whether alerts are new, existing, or shifted after refactoring.

Never treat a falling alert count as progress if modules or rules were **skipped, excluded, or suppressed** outside plan.

## 11. Reading CodeQL Findings: Precision, Security Severity, and Data Paths

### 11.1. Types of CodeQL Metadata

CodeQL provides **query metadata**, results tied to code locations, and can export **SARIF**. Depending on query/version, metadata may describe **precision** (expected query accuracy), **severity**, **security severity**, and **CWE**. Display labels in SARIF-consuming platforms can vary.

| Field / Concept | Meaning | Avoid Confusing With |
| --- | --- | --- |
| **Query ID** | Identifier of the analysis rule | Unique finding ID across files |
| **Precision** | Expected accuracy rating of the query | Certainty of any individual alert |
| **Security severity** | Tool-mechanism rating of the query's issue seriousness | Application CVSS score |
| **Code location** | Related line/expression | Proof that code is reachable in deployed build |
| **Path explanation** | Modeled source→sink flow | May miss sanitizers/wrappers or storage boundaries |
| **SARIF result level** | Message level such as error/warning/note | Ticket priority or verified status |

Some queries carry **high or very-high** precision, yet still require inspecting **code paths, context, rule assumptions, and expected behavior**. Never map **very-high precision → confirmed exploitation**, or “error level → production outage.”

### 11.2. Path Example in a Finding

~~~text
HTTP request parameter (source)
  -> controller
  -> SearchService.buildQuery
  -> QueryWrapper.execute
  -> Database API (sink)
~~~

The reviewer should verify:

- Does the data enter **SQL syntax** or is it **bound as a value**?
- Does the wrapper build SQL via concatenation or identifier allowlisting?
- Is there a **branch guard** making the path unreachable for user input?
- Is there a SQL-context sanitizer/validator?
- Does the query execute in a **test fixture** or production path?
- Does it actually disclose or modify data in an authorized test?

Do not use **query precision** to skip triage, nor infer high severity merely from a long trace.

### 11.3. SARIF: Interchange Format, Not Completed Proof

A SARIF file can contain **tool driver, rules, results, locations, message, level, fingerprints, and properties**. When importing SARIF into a dashboard, mapping to an internal schema may be required.

Abbreviated **conceptual JSON** snippet, not a complete valid SARIF file:

~~~json
{
  "tool": "CodeQL",
  "ruleId": "java/example-security-query",
  "level": "warning",
  "location": "src/main/java/lab/Service.java:87",
  "precision": "high",
  "securitySeverity": "not-assessed-here",
  "verificationStatus": "NEEDS_VERIFICATION",
  "businessPriority": "UNASSESSED"
}
~~~

Fields **verificationStatus** and **businessPriority** here are **added by an internal triage system**, not standard requirements of every CodeQL SARIF result. Never claim importing SARIF automatically verifies findings.

## 12. Reading OWASP ZAP Findings: Risk and Confidence Are Separate Labels

### 12.1. Risk in ZAP

OWASP ZAP typically displays alert **Risk** using levels such as **High, Medium, Low, Informational**. This is a **rule/plugin-assigned** risk level; it does not automatically describe business impact for the exact tested application/tenant.

ZAP can also display **Confidence** levels such as **Low, Medium, High, Confirmed**, plus false-positive states per capability/config. **Specifically:** the **Confirmed confidence label in ZAP** is a **tool/alert representation label**, **not automatically equivalent to an organization's verified CONFIRMED status**.

### 12.2. Comparing Two Different Alerts

| Hypothetical Alert | ZAP Risk | ZAP Confidence | Team Verification | Notes |
| --- | --- | --- | --- | --- |
| Test cookie missing Secure | Medium | High | In verification | Header clearly observed; check whether cookie is sensitive session and check policy |
| Possible SQL injection via error response | High | Low | Needs verification | Severe impact if true, yet error response could stem from another cause |
| Open redirect after login to lab receiver | Medium | High | Confirmed | Verified with controls, proper role, and out-of-policy destination |
| Reflected marker in encoded HTML text | Medium | Medium | False positive on verified path | Marker appearing does not mean script runs |

Risk and confidence levels are scenario illustrations; **not live ZAP scan output**. Do not assume every ZAP plugin classifies identically to these examples.

### 12.3. Fields to Inspect

A ZAP alert can typically provide:

- **Alert/plugin ID**, alert name, and description.
- **Risk**, **Confidence**.
- **URL, method, parameter, attack/evidence**, when provided by the rule.
- Associated request and response or message ID.
- **Reference, CWE, WASC, or solution**, if supplied by the plugin.
- Site/context, user/role, session, and scan timestamp in surrounding metadata.

The **attack/evidence** labels must be read in light of the **rule**. They may just be a probe string or heuristic response match, not necessarily proof of exploitation.

### 12.4. Do Not Confuse Passive Scan and Active Scan

| Type | What It Does | Limitations |
| --- | --- | --- |
| **Passive scan** | Analyzes observed traffic | Cannot know how malicious inputs are handled if never sent |
| **Active scan** | Sends probe requests per enabled rules | May cause side effects; requires auth/fixtures/authorization |
| **Manual/browser verification** | Inspects actual conditions and behavior via browser/API client | Valid only for the tested scope/role/build |

ZAP may report zero alerts because **endpoints were not crawled, test tokens expired, MFA blocked access, CSP blocked probes, or scripts failed to run**. Those are **coverage/scan health** problems, never grounds to say “the application has no vulnerabilities.”

## 13. Correlating the Three Tools Without Double Counting

### 13.1. Different Tools Observe Different Evidence Types

| Aspect | Semgrep | CodeQL | ZAP |
| --- | --- | --- | --- |
| Primary data | Source files and rule patterns/taint | Code analysis database / dataflow queries | HTTP traffic, running endpoints, optional browser integration |
| Detection capability | Patterns, rule-based source-to-sink | Paths, library models, semantic queries | Actual HTTP/app behavior under scan conditions |
| Initial severity | Rule/product metadata | Query/result/security severity | Alert plugin risk |
| Initial confidence | Depends on rule/product; not always present | Query precision metadata on expected accuracy | Alert confidence |
| Organizational verification | Must be added | Must be added | Must be added |
| Blind spots | Custom wrappers, build/env, runtime state | Dynamic behavior, unmodeled libraries, runtime config | Auth/session, unreachable branches, undiscovered routes |

### 13.2. Two Alerts May Represent One Root Cause

Example:

~~~text
Semgrep:
  SearchController → buildQuery(String) concatenates input.

CodeQL:
  source: request q → sink: Statement.executeQuery.

ZAP:
  Query syntax error appears when q contains unusual lab data.
~~~

The three alerts **may** relate to the same root cause, or they may differ:

- SAST sees a different path than the route ZAP called.
- CodeQL flags a taint path through a query service while ZAP hit an unrelated **500 from input validation**.
- ZAP hit an older staging build while SAST analyzed the newer main branch.
- One endpoint has multiple sinks and multiple independent bugs.

To **deduplicate**, compare **service/build, root cause, source, sink, endpoint, patch owner, and evidence**; never merge solely because CWE matches or rule names contain “SQL”.

### 13.3. Preserve Per-Tool Traceability When Merging

~~~text
Canonical issue: SEC-LAB-102
Root cause: untrusted input concatenated into SQL structure
Affected build: lab-commit-abc123

Linked observations:
  Semgrep: rule/example-sqli -> file A:42
  CodeQL: java/example-query -> path A:42 -> B:88
  ZAP: alert/plugin-id -> /lab/search?q=...

Verification:
  Pending safe comparison with test database fixture

Severity assessment:
  Provisional High, review after evidence
~~~

Never delete original alerts when merging. Keep **discovery date, tool version, rule ID, and scan coverage** for traceability if a rule changes or a patch fixes only part of the issue.

## 14. Scenario A — SQL Injection: High Severity, Insufficient Confidence

### 14.1. Setup

The **search-api-lab** app exposes **GET /lab/search?q=...** with synthetic search data. A SAST rule flags a concatenated query, and a DAST probe returns HTTP 500 when given unusual characters.

~~~text
Tool: Static scanner + DAST
Category: Potential SQL injection
Tool severity: High
Tool confidence: Medium
Verification: NEEDS_VERIFICATION
Environment: isolated lab only
~~~

**Do not conclude “SQL injection confirmed” solely from HTTP 500**. Errors can arise from validation, parsing, logging, database constraints, or another dependency, and SAST may misinterpret a custom query builder.

### 14.2. Reading Code and Defining the Hypothesis

Java code to review:

~~~java
String sql = "SELECT id FROM docs WHERE category = '" + category + "'";
try (Statement statement = connection.createStatement()) {
    return statement.executeQuery(sql);
}
~~~

String **category** from the request enters SQL structure via concatenation. This is a clear anti-pattern, yet evaluating a real API finding requires determining:

- Is the method **reachable** in the tested build and role?
- Was **category** constrained to a server-controlled enum/constant earlier?
- Do database permissions of the app account limit impact?
- Is there another path already using safe prepared statements?
- Is the endpoint in test scope?

Root-cause fix recommendation:

~~~java
String sql = "SELECT id FROM docs WHERE category = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, category);
    return statement.executeQuery();
}
~~~

This example covers SQL **values**. If input controls **column names, table names, or sort direction**, value placeholders cannot be used in most drivers; use **mapping to a predefined identifier allowlist**.

### 14.3. Non-Destructive Verification Workflow

1. Verify the endpoint exists and **querying test fixtures** returns expected results.
2. Separate valid input, schema-invalid input, and the scanner's signal.
3. Observe **HTTP status, redacted response body, and lab query/log instrumentation**; never probe other people's tables/data.
4. Inspect **PreparedStatement/binding** or actual concatenation path.
5. If needed to prove SQL behavior changes, use only **team-owned database fixtures** with owner-approved tests and bounded impact.
6. After fixing, run **positive functional regressions** and **negative validation tests**; do not rely solely on the alert disappearing.

### 14.4. Two Different Conclusions

**Case 1: Real bug** — query value reaches SQL structure unguarded, endpoint is reachable, and test fixtures prove policy-violating query behavior. Record:

~~~text
Severity: High (after evaluating lab/prod exposure impact)
Confidence of original alert: Medium
Verification: CONFIRMED
Remediation: OPEN
Evidence: code path + controlled lab reproduction
~~~

**Case 2: False alarm** — service actually uses placeholders, variable is strictly a bind parameter, and HTTP 500 came from unrelated validation. Record:

~~~text
Original tool severity: High
Original tool confidence: Medium
Verification: FALSE_POSITIVE
Disposition reason: value bound as data; unrelated validation exception
Evidence: prepared statement implementation + safe negative test
~~~

Do not lower severity to Low to mask an **FP conclusion**. Preserve original tool labels in history while storing **applied risk assessment** and disposition separately.

## 15. Scenario B — XSS: Marker Present, Execution Unproven

### 15.1. Scenario

A DAST rule detects a client-supplied string in an HTML response of **comments-lab** and reports **XSS potential, risk Medium, confidence Medium**.

Observations can vary:

| Observation | Can Conclude | Cannot Conclude Yet |
| --- | --- | --- |
| Marker appears in response | Data was reflected/returned | Browser executed script |
| Marker is stored and read on moderator page | Data has a storage and render path | Stored XSS is confirmed |
| Marker renders as escaped text | Current renderer uses text/encoding | Every UI surface is safe |
| JavaScript assigns data to `innerHTML` | Sink requires review | Data reaches sink unsanitized |
| Lab browser fires harmless JS signal from approved fixture | Proof of execution under test conditions | Real user accounts were compromised |

### 15.2. Why Confidence and Verification Are Separate

A rule may have **low confidence** because it only looks for reflected markers. When a tester opens the lab browser, they might see:

~~~javascript
// Comment data is rendered as text.
target.textContent = comment.body;
~~~

For the observed and tested render path, the **XSS execution** hypothesis can be refuted even though the marker appears. If another admin page uses **innerHTML** without an appropriate sanitizer, that separate path must be checked; an FP conclusion on the user page **does not cover every sink**.

### 15.3. Cleanup Is an Independent Safety Condition

With stored XSS, test records may persist in **databases, search indexes, queues, notifications, and caches**. A finding verified in a lab browser without cleaning up fixtures is not a **safely completed run**.

**Example with three independent fields:**

~~~text
Finding severity: High
Verification: CONFIRMED
Remediation: OPEN
Test-run cleanup: CLEANUP_PARTIAL (marker remains in search index)
~~~

Do not use **CONFIRMED** status to skip closing the cleanup job; they are separate workflows. If the marker remains visible or poses impact risk, isolate the surface and notify the owner immediately.

## 16. Scenario C — BOLA: HTTP 200 Does Not Automatically Mean Privilege Escalation

### 16.1. Test Data

~~~text
User A: lab-user-a, tenant-a
User B: lab-user-b, tenant-a
Object A1: synthetic resource owned by user A
Token A/B: issued by test issuer, valid, same general read permission
Endpoint: GET /lab/resources/{id}
~~~

Goal: verify the API enforces **object-level authorization**, not just **authentication/scope**.

### 16.2. Comparing Three Cases

| Case | Request | Observation | Appropriate Status |
| --- | --- | --- | --- |
| P1 | User A reads A1 | 200, contains A1 data | Positive control |
| N1 | User B reads A1 | 200 yet body holds an error and no A1 data | No BOLA proof yet; check contract |
| N2 | User B reads A1 | 200, contains A1's private fields, violates policy | Basis for **CONFIRMED** after verifying actor/fixture |

If token B expired and the request returned 401, **do not conclude the endpoint enforces ownership well**. That is merely an authentication failure; object authorization was never exercised. If user B is legitimately shared on object A1, 200 may be policy-compliant.

### 16.3. Assessing Severity

A confirmed BOLA allowing reads of **public metadata** has a different impact than reading **multi-tenant PII/sensitive data**, or performing **writes/deletes**. Do not assign identical severity to every flaw solely because they share the BOLA label.

Questions to answer:

1. Which user accessed the data/action?
2. Who owns the data/resource per policy?
3. Is it reachable via a public endpoint or does it require an internal scope?
4. Is the measured impact **read, update, delete, or async action**?
5. Is there cross-tenant risk, and does test data reflect policy?
6. Have **session mix-ups**, **valid sharing mechanisms**, **caching**, or **bad fixtures** been ruled out?

A successful lab test proves the security property under **tested conditions**; production impact estimates must come from architecture/owners, never by touching real customer data to “prove damage.”

## 17. Scenario D — TLS: Trust Varies by Client

A check reports **certificate verify failed** when curl connects to the lab app, while a browser through the ZAP proxy displays a secure connection icon.

**Do not jump to conclusions** that this is a critical cert bug or that curl is an FP:

- The browser going through ZAP may be verifying the **proxy's certificate**, not the origin certificate.
- curl may use a **different trust store** missing an approved internal CA.
- SNI, hostname, IPv4/IPv6, and the actual edge endpoint may differ.
- Origin may omit an intermediate certificate or serve the wrong SAN.

### 17.1. Verification Procedure

1. Confirm assigned **host/SNI/port** and connect **directly** when verifying origin.
2. Record **tool version, trust store, IP, TLS version, and timestamp**.
3. Inspect SAN, issuer, chain, validity, and hostname verification with an appropriate tool.
4. Check whether the browser uses TLS interception.
5. If only the runner lacked an approved CA, classify as **TEST_SETUP_FAIL**.
6. If the real server sends the wrong SAN/chain to supported clients, classify as **CONFIRMED configuration defect**.
7. Never use **curl -k** or **verify=False** just to get a green result; they skip the very check under evaluation.

### 17.2. Severity Still Needs Asset Context

An expired staging lab certificate may impact test pipeline availability without implying production data compromise. A production client disabling **hostname verification** for outbound HTTPS can have far greater impact depending on connections, credentials, and environment. Evaluate the **exact connection path and trust boundary**.

## 18. Scenario E — “Critical” Alert in Non-Executing Code

Suppose Semgrep flags a **trust-all TLS** helper inside a test-fixture directory. Tool severity is **Critical/High per rule policy**, and confidence is high because the API pattern matches. The team proves:

- The file is packaged only in the **test build**, absent from deployment artifacts.
- Production runtime paths use the **proper trust store and hostname verification**, covered by integration tests.
- No feature flag or dependency pulls the fixture into production builds.

In that case, triage may conclude **FP for production-impact hypothesis** or **out of production scope**, per policy. However, if that utility is shared by both test and main sources, assess **reachability** rather than trusting folder names.

Never downgrade a finding from High to Low just because “devs say it isn't used.” Require **build evidence, source sets/dependencies, deployment manifests, or runtime tests**, plus re-evaluation triggers if code moves.

## 19. Action Prioritization: Combining Severity, Confidence, and Status Properly

### 19.1. Illustrative Decision Matrix

| Potential Severity | Current Confidence | Verification | Suggested Action |
| --- | --- | --- | --- |
| Critical/High | High | Confirmed | Prioritize fix/mitigation per SLA and policy |
| Critical/High | Low | Needs verification | **Prioritize fast verification**; do not claim confirmed exploit |
| Critical/High | High | Reviewed false positive | Do not require fixing non-existent bug; retain time-bound evidence/suppression |
| Medium | High | Confirmed | Fix per actual impact considering exposure surface |
| Low | High | Confirmed | Track and schedule per policy |
| High | N/A | Scan failure | Fix scanner/auth/coverage; never treat as pass |
| Any | Any | Accepted risk (after confirmed) | Track owner, conditions, and acceptance expiry |
| Any | Any | Duplicate | Link to primary issue; preserve evidence |

**High severity + Low confidence** does not mean “Low risk”. It means a **hypothesis with serious consequences that is not yet certain**. Policy may require **urgent triage** and a temporary release hold for certain new alerts on sensitive surfaces, but explicitly label it **policy for unverified alerts**, not confirmed.

### 19.2. Simple Conceptual Formula for Discussion, Not a Standard Method

Conceptually:

~~~text
Security risk decision = f(
  validated impact,
  exposure and preconditions,
  asset/data criticality,
  existing effective controls,
  threat context and policy
)

Evidence confidence = g(
  rule/analysis assumptions,
  observation quality,
  controlled comparisons,
  environment and coverage
)

Verification = workflow state + evidence + owner + timestamp
~~~

Do not plug **scanner confidence** as exploitation probability into quantitative risk formulas unless the tool explicitly defines it as a calibrated probability. Low/Medium/High labels are usually **qualitative categories**, not statistical probabilities.

### 19.3. Separate Short-Term and Long-Term Decisions in Priority

- **Short term:** gather more evidence, isolate a route, fix test config, or block a release?
- **Medium term:** fix root cause, add regression tests, and add compensating controls.
- **Long term:** improve rule sets, source/sink models, coverage, triage workflow, and SLAs.

A **recurring false positive** alert may not represent an application vulnerability yet still raises **triage cost and erodes tool signal**. Rule tuning is valuable, though broad suppressions must never mask unchecked cases.

## 20. False Positive, False Negative, Scan Failure, and Coverage Gap

### 20.1. Four Fundamentally Different Problems

| Situation | Interpretation | Evidence |
| --- | --- | --- |
| **False positive (FP)** | Tool flagged an issue, yet hypothesis fails in the tested case | Guard, encoding, permission check, or test refuting the issue |
| **False negative (FN)** | Real bug exists, yet scanner missed it | Independent test/manual verification or source proof showing missed flaw |
| **Scan failure** | Tool failed to run/analyze properly | Non-zero error exit, missing CodeQL DB, ZAP authentication failed |
| **Coverage gap** | A branch/role/route was insufficiently tested | Inventory vs tested operations/paths, skipped files |

**Zero alerts** only means **zero reported findings for the executed analysis**, never **zero vulnerabilities**. Finding false negatives requires **independent verification** or test cases for behaviors missed by scanners; FN cannot be computed from an empty dashboard alone.

### 20.2. Viewing False Positives in Proper Context

A rule reports XSS upon seeing **innerHTML**, yet the code passes a **server-controlled constant**—that may be an FP for user input. Conversely, merely because the UI currently lacks an input for that field does not guarantee the source stays trusted forever: imports, webhooks, migrations, or admin APIs can populate it.

When closing an FP, record:

1. **Finding ID/fingerprint** and query/rule version.
2. **Exact reason** why the hypothesis is false.
3. **Build/route/source/sink** inspected.
4. **Evidence** of code path/test case.
5. **Reviewer and date**.
6. **Reopen triggers**: code changes, new roles, new endpoints, rule upgrades.

### 20.3. Hard-to-Spot False Negatives

- **SAST:** failed builds, unsupported file parsers, custom frameworks lacking source/sink models, reflection/dynamic dispatch.
- **DAST:** failed login/MFA, under-privileged account, expired session, unimported APIs, crawler missing paths, multi-step business workflows incomplete.
- **Both:** environment differs from production, different feature flags, overly mocked dependencies, missing data or comparison tenants.

**A good report includes a “not tested / limitations” section**, instead of turning “no alerts” into a guarantee of safety.

## 21. Scan Quality: Prerequisite for Using Findings in Decisions

### 21.1. Semgrep/CodeQL Preflight

Check:

- **Repository commit, branch, ruleset/query pack, and tool version**.
- Expected total **files/modules** vs actually scanned files.
- **Skipped paths, ignore patterns, language parsers**, and parse errors.
- For CodeQL: **database extraction/build coverage** and unanalyzed projects/modules.
- Tool runtime errors, disabled rulesets, or unloaded queries.
- Whether the scan can read the right code without reading arbitrary secrets.
- Whether source/sink dataflow has **model versions** matching current libraries.

**Exit code 0 does not guarantee 100% code coverage.** A command can succeed while scanning the wrong directory or skipping critical modules; compare against target inventory.

### 21.2. ZAP Preflight

Check:

- Target, Context, Users, scope, and **blocked external destinations**.
- **Authentication indicator**, verified role/tenant (not just 200).
- Whether imported API specifications include all operations; how well GraphQL/WebSocket/gRPC routers are supported.
- Whether test tokens are valid and hold the required scopes.
- Whether the scanner skipped **POST/DELETE/payment/email** per impact plan.
- **HTTP request count, response categories, redirects, scan rule statuses, errors/timeouts**.
- Whether test fixture setup and cleanup are planned and executed.

If ZAP sends 500 requests and all receive **401 Unauthorized**, the scan **failed to test protected endpoints** as intended; request counts do not prove coverage.

### 21.3. Observation Matrix and Sound Conclusions

| Scan State | Alert Count | Report Conclusion |
| --- | --- | --- |
| Scan ran in scope with assertions and coverage per policy | 0 | No issues detected within tested scope; **never claim absolute safety** |
| Scan ran properly, new alerts present | 5 | 5 signals requiring triage, not automatically 5 vulnerabilities |
| Scanner failed due to auth error | 0 | **SCAN_FAILURE** or **AUTH_SETUP_FAIL** |
| Scanner hit only 20/100 endpoints | 0 | **PARTIAL_COVERAGE** with 80 endpoints untested |
| Scanner has confirmed finding, cleanup failed | 1 | **SECURITY_FAIL + CLEANUP_FAIL** per policy |
| Finding suppressed without owner/expiry | 0 on dashboard | **Reporting governance gap**, not verified clean |

## 22. Measuring Triage Effectiveness Without Creating Bad KPIs

### 22.1. Useful Metrics

| Metric | Meaning | Interpretation Caveat |
| --- | --- | --- |
| **New findings** | New alerts by fingerprint in period | May rise due to improved rules/coverage |
| **Confirmed findings** | Verified true issues | Depends on how much triage has completed |
| **TP rate in triaged set** | Confirmed ratio among findings with evidence-backed disposition | Do not extrapolate to all untriaged findings |
| **FP rate in triaged set** | Refuted ratio among reviewed findings | Requires consistent handling of duplicates/irreproducible items |
| **Time to first triage** | Time from alert to reviewer action | Distinct from **time to fix** |
| **Time to verified fix** | Time until regression passes on fixed build | Do not count “PR merged” as deployed fix |
| **Coverage** | Ratio of targets/routes/roles/transitions tested | Denominator requires a clear inventory |
| **Scan health** | Tool, auth, build, parser, job success | Never conflate with “zero vulnerabilities” |
| **Suppression hygiene** | Suppressions with owner/justification/expiry | Never evaluate by minimizing count alone |
| **Reopen rate** | Findings reopened by regressions or faulty triage | Must identify the root cause of reopening |

### 22.2. Illustrative Calculation

Suppose a set of lab alerts is classified as:

~~~text
Total new alerts: 40
Confirmed: 10
False positive: 12
Duplicate: 5
Needs verification: 8
Blocked/untested: 5
~~~

Only **22 alerts** have a confirmed or FP disposition under this simple definition. **TP rate in the 22 concluded alerts = 10/22**, **FP rate = 12/22**. Do not report **10/40** as “scanner accuracy” when 18 alerts have not been concluded under the same criteria. If duplicates are merged, report both **raw alerts** and **canonical issues**.

These numbers are **examples to illustrate the calculation**, not data from the module/repository. Ratios depend on sample selection, triage workflow, rule versions, application, and TP/FP definitions.

## 23. Triage Form: Recording the Three Axes as Three Independent Fields

A finding management system should keep **original tool assessments** alongside **organizational assessments**. This prevents analysts from altering scan metadata to create the appearance that a finding was resolved.

### 23.1. Record Template

~~~yaml
# Illustrative internal data model, NOT a Semgrep/CodeQL/ZAP schema.
finding:
  id: SEC-LAB-104
  service: search-api-lab
  build: lab-commit-abc123
  environment: isolated-staging
  tool_observation:
    tool: CodeQL
    tool_version: recorded-by-pipeline
    query_or_rule_id: java/example-security-query
    original_severity: High
    original_confidence_or_precision: High
    source_location: SearchController.java:42
    sink_location: SearchRepository.java:88
  assessment:
    technical_severity: High
    business_priority: Needs-owner-assessment
    confidence_assessment: Medium
    verification_status: NEEDS_VERIFICATION
    hypothesis: Input may alter SQL syntax
    evidence:
      - source-to-sink trace from scanner
    limitations:
      - custom query wrapper not reviewed
      - runtime fixture not yet tested
  ownership:
    triage_owner: appsec-lab
    engineering_owner: search-team
    review_due: defined-by-internal-sla
  remediation:
    state: NOT_STARTED
    risk_acceptance: NONE
~~~

Fields **original_severity** and **original_confidence_or_precision** record tool/source metadata; if omitted by the tool, use **NOT_PROVIDED** rather than inventing a value. The analyst's **confidence_assessment** may differ from the tool's rating but must **explain its basis**. Internal severity/priority must have an owner and timestamp.

### 23.2. Helpful Finding Description Template for Fixers

~~~text
Finding: [issue type / ID]
Environment/build: [service, commit, lab tenant]

What the scanner observed:
  [rule ID, source/sink or request/response, original severity/confidence]

What security property is at risk:
  [authorization, confidentiality, integrity, or availability]

What was verified:
  [positive control, negative test, expected vs observed]

What is not yet verified:
  [build, role, edge, protocol, business impact, or side effects]

Severity assessment:
  [level, criteria, assumptions, assessor]

Confidence assessment:
  [level and evidence source]

Verification status:
  [CONFIRMED / FP / NEEDS_VERIFICATION / BLOCKED ...]

Decision and next action:
  [fix, additional test, conditional suppression, accepted risk, owner, due date]

Evidence handling:
  [redacted internal path, access control, retention, cleanup]
~~~

A finding in **NEEDS_VERIFICATION** may still carry **provisional High** severity to prioritize inspection. Marking **provisional** prevents readers from mistaking a hypothetical rating for proven impact.

### 23.3. Minimum Scan Metadata to Retain

| Metadata | Reason |
| --- | --- |
| Rule/query/plugin ID and version | Rules can change detection logic |
| Tool version/flags | Results depend on engine and configuration |
| Repo commit or image digest | Ties to the exact code revision |
| App deploy/build/feature flags | Ensures DAST and SAST refer to the same path |
| URL/endpoint/role/tenant | Prevents verifying under the wrong identity |
| Redacted evidence | Enables reproduction without leaking secrets |
| Target inventory and exclusions | Evaluates coverage accurately |
| Timestamp/timezone | Aligns token expiry, rollouts, and asset state |
| Review owner and status history | Ensures accountability and prevents premature closure |

## 24. Designing CI/CD Gates Based on Severity, Confidence, Verification, and Scan Health

### 24.1. Do Not Simply Write “Fail on High”

If a pipeline fails solely on any rule's High label, new **false positives** can block PRs before triage. If a pipeline fails only on confirmed findings, **unreviewed Critical alerts** may be ignored indefinitely. A nuanced policy is needed:

- **Scan health is a mandatory gate**: tool failed to run, broken database, invalid auth, coverage below threshold → never PASS.
- **Confirmed issues exceeding policy threshold**: block release or require approved mitigation/risk decision.
- **New high-impact unverified alerts**: require triage within a short SLA; depending on the asset, apply a **provisional hold** rather than calling it confirmed.
- **False positives**: exempt from gate only with evidence, owner, and managed scope/suppression.
- **Risk acceptance**: requires owner, expiration, scope, and re-review trigger.
- **Fix**: never close solely on PR merge; require testing on deployed build and regressions.

### 24.2. Example Workflow

~~~mermaid
flowchart TD
    A["PR / scheduled SAST-DAST"] --> B["Preflight: scope, identity, build, rules"]
    B --> C{"Tool and coverage met?"}
    C -->|No| D["SCAN_FAILURE / PARTIAL: do not pass"]
    C -->|Yes| E["Ingest finding, fingerprint, tool metadata"]
    E --> F["Check baseline / valid suppressions"]
    F --> G["Classify new vs existing, required triage"]
    G --> H{"Confirmed exceeds gate threshold?"}
    H -->|Yes| I["SECURITY_FAIL or approved mitigation"]
    H -->|No| J{"New unverified High/Critical?"}
    J -->|Yes| K["NEEDS_TRIAGE / policy hold"]
    J -->|No| L["PASS within tested scope"]
    I --> M["Remediation / risk owner / expiry"]
    K --> M
~~~

### 24.3. Discussion YAML Policy Sketch

~~~yaml
# Describes responsibilities only; not an executable GitHub Actions/ZAP file.
finding_gate:
  preflight:
    require_scanner_exit_success: true
    require_valid_target_and_build: true
    require_authentication_and_role_checks_for_dast: true
    require_coverage_report: true
  observations:
    store_original_severity: true
    store_original_confidence_or_precision: true
    store_tool_and_rule_versions: true
    store_redacted_evidence: true
  triage:
    require_verification_status_for_new_critical_alerts: true
    allow_needs_verification_with_owner_and_due_date: true
    false_positive_requires_rationale_and_reviewer: true
    risk_acceptance_requires_approval_scope_expiry: true
  decision:
    fail_on_confirmed_unaccepted_policy_violation: true
    hold_on_high_impact_unreviewed_alert_when_policy_requires: true
    fail_on_scan_failure_or_required_coverage_gap: true
    report_existing_accepted_risk_separately: true
  post_checks:
    verify_fixed_findings_on_deployed_build: true
    ensure_dast_test_data_cleanup: true
~~~

**Nothing in this YAML sketch enforces a gate on its own.** A real CI system needs scripts/tools integrating the issue tracker, rule/version inventory, policy engine, authorized approvers, secret store, and artifact permissions. If CI cannot retrieve a reliable **verification status**, it must never treat a missing field as **CONFIRMED** or **FALSE_POSITIVE**.

### 24.4. Illustrative Decision Rules

| Situation in a PR | Illustrative Action | Reason |
| --- | --- | --- |
| CodeQL database error, no results produced | **SCAN_FAILURE** | No valid assessment |
| ZAP lost login, all protected APIs return 401 | **AUTH_SETUP_FAIL/PARTIAL** | Business paths untested |
| New untriaged Semgrep High in internet-facing auth code | **Provisional hold / urgent triage** per policy | High potential risk, unconfirmed |
| ZAP Medium, confirmed cross-tenant access, critical asset | **SECURITY_FAIL** after risk reassessment | Business impact may exceed rule label |
| High alert verified FP with owner/rationale and clear scope | **Valid waiver/suppression** per policy | Do not block on false hypothesis |
| Confirmed High issue with active risk acceptance | **Record accepted risk**, enforce owner decision | Never turn into fixed or FP |
| Issue fixed on branch, staging not yet deployed | **FIX_IN_PROGRESS/FIX_DEPLOYED_PENDING_VERIFY** | Fix unverified at runtime |
| DAST stored-XSS test records not cleaned up | **CLEANUP_FAIL/PARTIAL** | Test data may still cause impact |

These are **example decisions**, not official SLAs or organizational policies. Thresholds, holds, waivers, and approval authorities must be defined in real policy.

## 25. Practical Exercise: Coordinating a SAST/DAST Triage Session

### 25.1. Context

A team owns **orders-and-support-lab** exposing:

~~~text
GET  /lab/orders/{id}           - read order belonging to test account
POST /lab/orders                - create synthetic order
POST /lab/comments              - save comment to synthetic database
GET  /lab/admin/comments        - test moderator views comments
GET  /lab/continue?page=...     - redirect to internal route
GET  /lab/health/ready          - read-only health endpoint
~~~

Users A/B are distinct test accounts with synthetic tenants and data. ZAP may scan only the team-owned staging host; **never send real emails or real payments**. Semgrep/CodeQL run on the exact application source commit. The receiver target for redirect verification is team-owned and accessible only inside the lab.

### 25.2. Initial Set of Six Findings

| ID | Tool Signal | Initial Severity | Initial Confidence | Initial Status |
| --- | --- | --- | --- | --- |
| LAB-01 | ZAP sees token B get 200 for GET order A | High | Medium | New |
| LAB-02 | Semgrep sees innerHTML in moderator UI | High | High | New |
| LAB-03 | CodeQL flags request reaching SQL query wrapper | High | Medium | New |
| LAB-04 | ZAP sees Location on `/continue` with client-sent page | Medium | High | New |
| LAB-05 | ZAP has no alerts on `/lab/admin/comments` | No finding | N/A | Scan unassessed |
| LAB-06 | Static rule detects `verify=False` in test helper | High | High | New |

This is **synthetic practice data**, not tool output from a real repository.

### 25.3. Assignments and Evidence to Collect

**LAB-01 — Object Authorization**

1. Verify positive **A reads order A** returns real fixture data.
2. Verify B is **logged in, token valid, same read scope**.
3. Send B to read order A in lab; inspect **body and returned data**, not just 200.
4. Check resource sharing, tenant, and ownership policies.
5. Record **confirmed BOLA**, FP, or needs verification based on evidence.

**LAB-02 — Rendering Stored Content**

1. Check whether data entering **innerHTML** comes from user input.
2. Is there a context-appropriate, tested sanitizer?
3. Does the moderator page actually run in the tested build?
4. Use a **harmless marker** to trace data; test browser execution only inside approved lab fixtures.
5. **Clean up comments and all test copies**, then verify cleanup.

**LAB-03 — SQL Wrapper**

1. Open **source/sink/path** in CodeQL.
2. Check whether the wrapper uses parameter binding or concatenates input into SQL syntax.
3. Verify branches/roles and fixture data.
4. If code is safe, store **concrete FP evidence**. If not, verify lab impact and propose fix.

**LAB-04 — Redirect**

1. Check whether the endpoint accepts a **page ID** or an arbitrary URL.
2. Inspect **Location** and lab browser behavior using an allowed target.
3. If out of policy, record **confirmed**; do not invent account compromise impact.
4. Propose **route mapping/allowlist**, control and negative tests.

**LAB-05 — Scan Health**

1. Check whether ZAP logged in as **moderator-lab** and entered the admin page.
2. Inspect HTTP history, login indicators, responses, and executed operations.
3. If everything redirected to login, mark **AUTH_SETUP_FAIL/PARTIAL**, never “0 vulnerabilities.”
4. Design preflight checks so future jobs detect lost sessions automatically.

**LAB-06 — TLS Client Helper**

1. Determine whether the file belongs to **test-only or production source sets**.
2. Inspect build artifacts and whether the code path is deployed.
3. Check whether the test client calls real URLs or runs in staging runners.
4. Recommend an **appropriate trust bundle** if internal servers require TLS.
5. Provide an evidence-backed disposition; do not rely solely on “test” in the filename.

### 25.4. Learner Result Matrix to Complete

| ID | Reassessed Technical Severity | Evidence Confidence | Verification | Evidence / Next Action | Remediation |
| --- | --- | --- | --- | --- | --- |
| LAB-01 | ? | ? | ? | Positive A, negative B, owner/tenant | ? |
| LAB-02 | ? | ? | ? | Storage, renderer, lab browser, cleanup | ? |
| LAB-03 | ? | ? | ? | Wrapper, binding, code path, fixture | ? |
| LAB-04 | ? | ? | ? | Policy, Location, browser destination | ? |
| LAB-05 | Not assessed | Not applicable | ? | Auth/coverage | ? |
| LAB-06 | ? | ? | ? | Build reachability, client trust policy | ? |

There is **no single rigid answer key** without collecting the new evidence. The goal is to fill in a **reasoned verdict**, not guess labels from finding titles. For LAB-05, a strong submission explicitly notes that **a scan failure is not a refuted finding**.

### 25.5. End-of-Session Exercises

1. Propose a **priority order** for the six items, distinguishing **immediate verification** from **post-verification remediation**.
2. Write a **one-page** report for LAB-01 with four sections: observed, hypothesis, verified, limitations.
3. Propose **regression tests** for one confirmed finding and one FP finding to prevent regression.
4. Identify one case needing **risk owner approval** and one needing **security reviewer confirmation**.
5. Design a **CI gate** that refuses to pass LAB-05 solely because ZAP emitted zero alerts.
6. Explain how to store **original tool severity/precision** separately from **internal verification status** in an issue tracker.
7. Design a **dedup form** if both Semgrep and CodeQL flag LAB-03 on one root cause.
8. Detail the **data cleanup scope** if LAB-02 uses stored test comments.

### 25.6. Acceptance Criteria

| Criterion | Passes When |
| --- | --- |
| Distinguishes three axes | Severity, confidence, and verification have separate definitions and evidence |
| Source/DAST evidence | Concrete code path or redacted HTTP request/response |
| Separates control/negative | Only one factor varies between test cases |
| Accurate auth/fixtures | Actor, role, token, object, and build verified |
| Reasonable impact | Analyzes data/scope without exaggeration |
| Evidenced FP | Guard/implementation and runtime behavior suffice to refute |
| No scan-failure confusion | Reports partial/blocked instead of zero findings = pass |
| Proper remediation tracking | Fix/accepted/suppressed/verified fixed stored separately |
| Valid CI gating | Gates include tool health, coverage, triage, and ownership |
| Safety | No production exploitation, no leaked secrets, lab fixtures cleaned up |

## 26. Self-Assessment Questions

**Question 1.** An alert is rated High severity and Low confidence. Can it be called a confirmed vulnerability?

**Question 2.** An alert has High confidence and Low severity. When does it still need to be fixed?

**Question 3.** In ZAP, does `Confidence: Confirmed` automatically equal the organization's `CONFIRMED` workflow status?

**Question 4.** A CodeQL finding comes from a very-high-precision query. Do we still need to inspect runtime paths/guards?

**Question 5.** Does a Semgrep rule with `severity: WARNING` always equal Medium CVSS security severity?

**Question 6.** Why is **CWE-79** not a CVSS score and not proof of XSS?

**Question 7.** A SQL injection probe returns HTTP 500 on unusual input. What evidence is still missing?

**Question 8.** A BOLA test sends an expired token B and the server returns 401. Can we conclude object authorization blocked B?

**Question 9.** A stored XSS marker renders as escaped text with no browser execution. What status fits?

**Question 10.** A confirmed real finding has its risk accepted by the system owner until next quarter. Should its status be changed to False Positive?

**Question 11.** What is the difference between **not reproducible** and **false positive**?

**Question 12.** ZAP sends 200 requests, all returning 401 because the test session expired. Can we report pass?

**Question 13.** Why should false-positive rate not be computed as FP divided by total alerts when many alerts remain untriaged?

**Question 14.** Two tools report the same CWE in the same file. Can they be deduplicated immediately?

**Question 15.** A finding is fixed in code and merged, yet not yet deployed for retesting. What should its remediation status be?

**Question 16.** Can scanner confidence be plugged directly as exploit probability into a risk-score multiplication?

**Question 17.** If a scanner lacks a confidence field, should we default it to High for easier sorting?

**Question 18.** Why must a certificate error seen in a browser through ZAP be verified directly against the origin?

**Question 19.** When is suppressing an alert appropriate, and what governance conditions are mandatory?

**Question 20.** A case is CONFIRMED yet test data cleanup failed. How should the security job status be reported?

### Suggested Answers

1. **No.** Severity is impact if true, while confidence is signal trustworthiness; evidence-backed verification is required.
2. When it is a genuine bug violating policy or matches business priority; high confidence does not raise severity, yet can speed triage decisions.
3. **No.** That is ZAP's confidence representation; internal verification status must be managed separately.
4. **Yes.** Precision is a query property and does not prove all contexts, guards, and runtime conditions match.
5. **No.** WARNING is rule metadata, not directly a CVSS score or ticket severity.
6. CWE classifies weakness types; actual data path/sink proof and real impact assessment are needed for severity.
7. Source/sink, query execution, controls, actual cause of the 500, policy, and impact on lab fixtures.
8. **No.** A 401 from an invalid token occurs before object authorization; a valid token B is required.
9. Either **needs verification** or an evidence-backed FP **for the tested render path**; a standalone marker does not prove XSS.
10. **No.** Keep CONFIRMED, record risk accepted with owner, scope, expiration, and review policy.
11. Not reproducible has not disproven the hypothesis; false positive requires refuting evidence.
12. **No.** Report auth/setup failure or partial coverage and fix it before claiming the scan completed.
13. Because the denominator includes unknown TP/FP alerts, skewing the rate. State the concluded subset and duplicate handling.
14. **Not yet.** Verify shared root cause, source/sink, build, path, and owner.
15. **FIX_IN_PROGRESS / FIX_DEPLOYED_PENDING_VERIFY** per lifecycle; never mark FIX_VERIFIED until proper regression passes.
16. **Generally no**, unless the tool explicitly defines and calibrates that probability, unlike standard qualitative confidence labels.
17. **No.** Record NOT_PROVIDED and assess separately once evidence arrives.
18. A browser through ZAP may see the TLS-intercepting proxy certificate; measure the origin certificate directly with proper SNI/trust.
19. When backed by verified rationale, owner, scope, expiration, and review triggers; suppression never equals fixing the bug.
20. Record **CONFIRMED** for the finding and **CLEANUP_FAIL/PARTIAL** for the test run; do not close the run as safely completed.

## 27. One-Minute Decision Summary

1. **Read tool metadata:** what does the alert say, what is severity/risk, and how does the **tool** define confidence/precision?

2. **Check scan health:** did the tool actually run on the right branch/build, target, role, scope, and data?

3. **Write a concrete hypothesis:** which security property may be violated, on which endpoint or code path?

4. **Verify with controls:** source → sink, positive/negative tests, request/response, fixture data, role/tenant, side effects.

5. **Assign verification status:** CONFIRMED, FALSE_POSITIVE, NEEDS_VERIFICATION, BLOCKED, or another accurate state with evidence and reviewer.

6. **Assess severity/priority:** technical impact, business asset, exposure, controls, SLA, policy; never mechanically multiply severity by confidence.

7. **Manage actions separately:** remediation, justified suppression, time-bound risk acceptance, dedup, and fix verification are separate dimensions.

8. **Report honestly:** findings, false positives, skipped tests, coverage, scan failures, cleanup status, and bounds on conclusions.

**Remember:** **Severity** answers **“how dangerous is this if true?”**; **confidence** answers **“how trustworthy is the current evidence?”**; **verification status** answers **“what has been verified and concluded?”** With **Semgrep/CodeQL**, inspect rules/queries and data paths; with **ZAP**, inspect requests/responses and login state; then verify in an authorized environment before setting priority and CI/CD gates. An unverified High alert, a confirmed Medium issue, and a scan that failed to run are **three distinct situations** requiring distinct evidence and actions.
