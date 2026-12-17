# Using CVSS Alongside Application Context to Prioritize Remediation

In a system producing hundreds of alerts from **Semgrep**, **CodeQL**, **OWASP ZAP**, dependency checks, and manual reports, engineering teams cannot fix everything at once. Yet sorting strictly from **CVSS 10.0 down to 0.0** easily leads to bad decisions: a library with a very high CVSS score that is unused in the current deployment may be less urgent than a serious authorization bug in a public payment API exposed on the Internet.

The lesson **"Using CVSS Alongside Application Context to Prioritize Remediation"** belongs to the **Triage and Prioritization** chapter of the **DEVSECOPS_SAST_DAST** module. The module's goal is to distinguish **SAST** from **DAST**, choose appropriate techniques, read and verify findings, handle false alarms, and integrate checks into CI/CD. This lesson focuses on the **post-finding decision step**: combining CVSS metrics with weakness applicability, exposure status, exploitation evidence, business impact, finding confidence, and real-world controls.

A sound prioritization decision does not just answer "what is the CVSS score?"—it clearly answers:

1. **Is there a real vulnerability or weakness on the deployed version?**
2. **Who, under what conditions, can reach and leverage it?**
3. **If triggered, what impact hits systems, data, users, and business operations?**
4. **Is there evidence of active exploitation, targeting, or reliable defenses?**
5. **What immediate action is needed: patch, isolate, restrict privileges, deploy compensating controls, or continue verifying?**

> **Core principle:** **CVSS is one input for evaluating vulnerability severity, not an automatic work queue.** Remediation priority must be decided using **evidence, application context, and organizational risk policy**.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the differences among **CWE, CVE, CVSS, EPSS, CISA KEV**, scanner severity, and remediation priority.
2. Read the metric groups of **CVSS v3.1 and CVSS v4.0**, understanding qualitative ratings and Base score limitations.
3. Evaluate **unverified findings**, confirmed findings, false positives, not-applicable cases, and coverage gaps before ordering fixes.
4. Combine **reachability, required privileges, affected data/tenants, business roles, exploitation evidence, and compensating controls**.
5. Establish handling tiers like **P0/P1/P2/P3** under internal policy rather than mechanically mapping a single CVSS number.
6. Write triage records containing **evidence, owner, affected assets, vector/score provenance, treatment plan, deadline, and retesting**.
7. Differentiate prioritization for findings from **Semgrep, CodeQL, ZAP**, and CVE-bearing library reports.
8. Write appropriate regression tests/CI gates and prevent **a failed scanner run** from being interpreted as "0 bugs".
9. Practice decision-making on illustrative scenarios and validate prioritization rules using a pure-data Python model.

## 1. Concepts Commonly Conflated

| Concept | Question answered | Example | Does NOT prove alone |
| --- | --- | --- | --- |
| **CWE** | What class of weakness is this? | `CWE-89` — SQL injection | Not a specific vulnerability in your system |
| **CVE** | What is the disclosed vulnerability identifier? | A `CVE-YYYY-NNNN` ID in a product/library | Whether that ID applies to your deployment |
| **CVSS** | How are exploitation traits and technical impact scored? | CVSS v3.1/v4.0 score and vector | Real-world likelihood of exploitation at a specific organization |
| **EPSS** | For this CVE, what is the modeled probability of wild exploitation in the forecast window? | Daily EPSS score and percentile | Business consequences or exact exploit probability on your asset |
| **CISA KEV** | Is the CVE in the catalog with evidence of active wild exploitation? | CVE appears in KEV catalog | Whether it is deployed or reachable in your system |
| **Scanner severity** | How does the tool categorize the finding's severity? | ZAP High, Semgrep WARNING, CodeQL security-severity | That this is a fully assessed CVSS score |
| **Confidence** | How strong is the detection evidence? | CodeQL path evidence, ZAP response pair | Magnitude of business impact |
| **Priority** | What must the team tackle first? | P0 urgent handling, P1 early fix, P2 scheduled in sprint | A single CVSS score |
| **Risk acceptance** | Who formally accepts residual risk per process? | Exception with owner, rationale, expiry | That the vulnerability disappeared |

A **CVE** may carry a **CVSS Base** score, whereas a SAST finding like "controller lacks permission check" typically **has no CVE**. We must still assess impact and priority; **do not invent fake CVEs or ungrounded CVSS scores**.

### 1.1. Severity and Priority Are Two Distinct Axes

**Severity** describes the seriousness of a security condition under a scoring rubric. **Priority** is the action sequence in the **current environment**.

Examples:

- A library has a very high CVSS score, yet the affected version **is absent from the running image**: after verification, it may be **not applicable** for that image.
- A **BOLA/IDOR** flaw exposes customer data on a production API, rated Medium by a scanner unaware of data scale: it may require **P0/P1** in reality.
- An XSS flaw in an internal admin interface requiring a user to click a link with strict CSP in place may carry a different priority from zero-interaction XSS on a public page, despite sharing the same CWE.

**Do not downgrade technical severity just to fit the backlog.** If priority needs adjustment, record the **environmental rationale**.

## 2. What Is CVSS and What Is It Used For?

The **Common Vulnerability Scoring System (CVSS)** is a scoring system based on a vulnerability's exploitation characteristics and technical impact. It provides:

- **Vector string**: selected set of metrics and values.
- **Numerical score**: score computed per the corresponding version.
- **Qualitative severity rating**: None, Low, Medium, High, or Critical buckets.
- Additional metric groups for contextual interpretation in supporting versions.

In this lesson, distinguish **CVSS v3.1** (still common in many databases and reports) from **CVSS v4.0** (updated metric structure). Always retain the **version** of any vector/score, and do not compare numbers across two versions as if calculated identically.

### 2.1. Standard Qualitative Score Ranges

| CVSS score | Qualitative rating |
| --- | --- |
| **0.0** | None |
| **0.1–3.9** | Low |
| **4.0–6.9** | Medium |
| **7.0–8.9** | High |
| **9.0–10.0** | Critical |

These ranges group **CVSS severity**, **not mandatory remediation schedules**. A CVSS 9.8 does not mean every system gets the same deadline; a CVSS 6.5 cannot be ignored if the application is actively exploited.

### 2.2. Base Score and Deployment Context

**Base** is a starting score comparing standardized technical characteristics. However, it:

- Does not know whether your organization uses the affected product/feature.
- Does not know whether the endpoint is Internet-facing, VPN-only, or test-only.
- Does not know whether data is public, internal, or highly sensitive.
- Does not know whether WAF/gateway/mTLS/feature flags block the exploitation path.
- Does not know whether a CVE has already seen exploitation attempts in your environment.
- Does not know whether a scan had false positives, unreachable routes, or mismatched build artifacts.

**A high CVSS Base is a signal to pay attention**, yet prioritization must layer those contextual dimensions on top.

## 3. CVSS v3.1: Reading the Base Vector

The **Base** metric groups of CVSS v3.1:

| Code | Metric | Practical question |
| --- | --- | --- |
| **AV** | Attack Vector | Does the attacker need Network, Adjacent, Local, or Physical access? |
| **AC** | Attack Complexity | Are the technical exploitation conditions complex? |
| **PR** | Privileges Required | What privileges are needed prior to exploitation? |
| **UI** | User Interaction | Does another user need to interact? |
| **S** | Scope | Does impact cross the vulnerable component's security authority? |
| **C** | Confidentiality | Degree of impact on information confidentiality? |
| **I** | Integrity | Degree of impact on data integrity? |
| **A** | Availability | Degree of impact on service availability? |

Illustrative CVSS v3.1 vector example:

```text
CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H
```

This vector typically corresponds to **Base 9.8** under the CVSS v3.1 calculator: network-accessible, low complexity, no privileges or user interaction, Scope Unchanged, high C/I/A impact. This is a **metric model**, not a rule that every "remote" bug scores 9.8.

### 3.1. Common Misinterpretations

- **AV:N** does not necessarily mean the endpoint **is currently public on the Internet**. An internal corporate-network service can still have a network attack vector under Base rules, while deployment exposure is assessed separately.
- **PR:N** does not mean the endpoint has no auth; it expresses privileges required **prior to exploiting** in the scored scenario. An authorization flaw for logged-in users may score PR:L.
- **UI:R** does not automatically make a finding harmless; an easy social action can still yield major impact.
- **S:C** does not just mean "affects another system on the network"; it refers to crossing security authority scope as defined in v3.1.
- **C:H/I:H/A:H** assesses technical impact, not specific customer record counts in a given business environment.

### 3.2. Temporal and Environmental in v3.1

Beyond Base, CVSS v3.1 includes:

- **Temporal metrics**, covering exploit code maturity, remediation level, and report confidence.
- **Environmental metrics**, covering C/I/A security requirements and modified Base metrics tailored to an environment.

Environmental scores help reflect **deployment traits**, yet do not replace **work prioritization**. Always record whether a score is **Base, Temporal, or Environmental**, its version, and who scored it.

**Never call a gut-feel number "CVSS Environmental"** without applying the official formula, metrics, and calculator.

## 4. CVSS v4.0: Notable Changes

CVSS v4.0 continues using metrics to capture exploitation conditions and impact, yet reorganizes metric groups differently from v3.1.

### 4.1. Base Metrics in v4.0

| Group | Code | Meaning |
| --- | --- | --- |
| Exploitability | **AV** | Attack Vector |
| Exploitability | **AC** | Attack Complexity |
| Exploitability | **AT** | Attack Requirements |
| Exploitability | **PR** | Privileges Required |
| Exploitability | **UI** | User Interaction |
| Vulnerable System Impact | **VC, VI, VA** | Confidentiality, Integrity, Availability of the vulnerable system |
| Subsequent System Impact | **SC, SI, SA** | Confidentiality, Integrity, Availability of subsequently impacted systems |

**There is no longer a v3.1-style `S` (Scope) metric**; v4.0 uses **Vulnerable System** and **Subsequent System** assessments to express impact propagation. **AT** separates certain deployment/execution prerequisites from AC; **UI** has finer categories. Vectors **cannot be converted between versions by simple renaming**.

Syntax example **for illustration only**:

```text
CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N
```

Do not attach a guessed numerical score to that string here; use the **official CVSS v4.0 calculator/specification** when scoring. If a source gives only CVSS v3.1, never treat Base 3.1 as Base 4.0.

### 4.2. Threat, Environmental, and Supplemental in v4.0

- **Threat metrics** express exploit maturity/activity using v4.0's standardized metric group.
- **Environmental metrics** adjust environmental traits and security requirements.
- **Supplemental metrics** supply useful operational metadata such as automatability, recovery, or vendor-reported urgency. **Supplemental metrics are not an arbitrary numerical add-on to Base score.**

When reading reports, record **version, score type, vector**, and scorer provenance. Do not mix:

- CVSS v3.1 Temporal with CVSS v4.0 Threat as identical fields.
- Base scores from vendor A with internal Environmental numbers without attribution.
- Supplemental metrics as if they always alter a Base score.

### 4.3. Policy When Multiple Scores Exist for the Same CVE

One CVE can have:

- Vendor CVSS v3.1.
- Another analysis source with v3.1 or v4.0.
- Internal team's Environmental score.
- Daily EPSS.
- KEV status and vendor advisories.

**Do not average scores.** Keep each record noting:

1. Who scored it?
2. Version and vector?
3. Applies to which product/build?
4. What assumptions exist around privileges, features, or exploit paths?
5. Why do the vectors differ?
6. Which evidence drives the priority decision?

When two sources conflict, **review assumptions** rather than mechanically picking the highest or lowest number.

## 5. CVSS, CVE, and CWE in SAST/DAST Findings

Scanners may report:

- Semgrep: rule tagged `CWE-89` for spotting unsafe SQL construction.
- CodeQL: `source -> sink` path with dataflow evidence.
- ZAP: request/response suggesting SQL injection or missing defensive headers.
- SCA: library version has a published **CVE**, plus feed-provided CVSS.
- Penetration test: application exploit chain with no CVE because it is app-specific.

These sources **do not share the same unit of information**.

| Finding | Usually has CWE? | Usually has CVE? | Should you infer CVSS? |
| --- | --- | --- | --- |
| Dangerous SQL pattern from Semgrep | Possibly | Usually no | Only with grounded detailed assessment |
| CodeQL XSS dataflow detection | Possibly | Usually no | Never compute from severity label alone |
| ZAP flags missing `HttpOnly` | Possibly | Usually no | Check if cookie holds credentials and real impact |
| Dependency with CVE | May have mapping | Yes | Use provenance-backed score/vector, verify applicability |
| BOLA on order endpoint | May map `CWE-639` or matching CWE | Usually no | Assess individually by context and evidence |
| Auth flaw in commercial product | Possibly | Possibly | Use CVSS if scored for exact weakness/version |

**Not every finding needs a CVSS score** to be prioritized. When data is insufficient to score CVSS properly, mark **needs assessment** and use a clearly documented internal risk matrix instead of inventing vectors.

## 6. First Step of Triage: Verify Finding Before Prioritizing

An unverified finding can turn out to be:

- **True positive:** reflects a real weakness in code/runtime.
- **False positive:** pattern/response does not prove a weakness in actual context.
- **Inconclusive:** missing data, privileges, session, logs, or environmental checks.
- **Not applicable:** CVE/code path absent or applicability conditions false in the exact artifact.
- **Duplicate/shared root cause:** multiple alerts stemming from one flaw needing a single shared fix.
- **Suppressed/accepted:** handled per policy with owner and rationale; does not mean the flaw vanished.

### 6.1. "Triage First, Fix Later" Does Not Mean Delaying Emergencies

If there is **evidence of active exploitation** or sensitive data currently leaking, trigger **incident response/containment controls immediately**, while continuing scope verification. Never wait for a formal scoring meeting before blocking a dangerous path.

Conversely, if a scanner labels Critical on a pattern that never reaches a sink and is absent from the deployed build, do not rush a risky production change solely because of the label.

### 6.2. Six Verification Questions

1. **Is it the right commit/image and affected environment?**
2. **Do source/sink or request/response prove an impact path?**
3. **Does any compensating control/authorization already block the path?**
4. **Did the scanner have permission and actually reach the handler/service?**
5. **Does the finding duplicate another root cause or advisory?**
6. **Is there independent evidence from tests, code review, or observability?**

For DAST, use **non-destructive checks**, test accounts, and isolated fixtures. Never run data-altering or disruptive exploits just because priority is high.

## 7. CVE Applicability Must Be Verified

A vulnerability advisory states that a product or library version **can** be affected under specific conditions. A dependency scanner seeing a package name/version does not automatically prove the vulnerable code runs.

### 7.1. Verification Flow for Library Vulnerabilities

```mermaid
flowchart TD
    A["CVE in advisory / SCA report"] --> B{"Exact affected product and version?"}
    B -- "No" --> X["NOT_APPLICABLE for this artifact"]
    B -- "Yes" --> C{"Component inside deployed image?"}
    C -- "No" --> X
    C -- "Yes" --> D{"Affected feature/code path used?"}
    D -- "Unclear" --> R["NEEDS_ASSESSMENT"]
    D -- "Yes" --> E{"Can attacker meet exploitation prerequisites?"}
    E -- "Yes" --> F["Assess exposure + impact + exploit evidence"]
    E -- "No, with proof" --> G["Document limiting conditions and residual risk"]
    R --> F
```

**Having a package in an SBOM** proves **presence**, not **reachability**. Conversely, "no direct function call visible" does not guarantee unexploitability when reflection, dynamic loading, framework autoconfiguration, or data-driven entrypoints exist.

### 7.2. Useful Supporting Evidence

- SBOM/versions from the **running image**.
- Lockfile manifests and dependency resolution trees.
- Runtime artifact/package hierarchy.
- Environment-specific feature flags and configs.
- Call graphs/code paths or integration tests.
- Advisory stating affectedness conditions.
- Gateway/filter/firewall policies.
- Reachable URL, method, and principal.
- Confirmation via approved safe checks if authorized.
- Compensating controls: mTLS, allowlists, WAF rules, least privilege, hardening.

When reachability is unclear, do not close the finding; record **unknown** and apply cautious policy.

## 8. Assessing Exposure: "On the Network" Is Too Vague

**Exposure** describes who can actually touch the relevant entrypoint in the **real deployment**.

| Surface tier | Example | Questions to check |
| --- | --- | --- |
| Public Internet | Public API, login service | Auth, WAF, rate limits, direct routes present? |
| Partner-access | API via partner mTLS/VPN | How many principals/partners and what trust level? |
| Internal corporate | Internal dashboard | Who has network access; lateral movement risk? |
| Service mesh | RPC restricted to issued service identities | Is service-to-service authorization enforced? |
| Local-only | CLI, dev tool, loopback bind | Can it be triggered via files/inputs/email/integrations? |
| Disabled/unreachable | Feature off, port unpublished | Solid runtime evidence available? |
| Non-production | Local/test/staging | Any real credentials, real data, or shared dependencies? |

Exposure is **current point-in-time** data needing timestamps/revisions. A VPN-only endpoint can still be critically sensitive if compromised by an internal user; do not auto-mark low for being "non-public".

### 8.1. "Non-Public" Does Not Mean Unworthy of Fixing

Risk can arrive via:

- Stolen internal accounts.
- Lateral movement from a compromised service.
- Developer workstations or CI runners.
- Untrusted content ingested through the system.
- Webhooks or background jobs accepting Internet-originated data.
- Semi-trusted tenants/customers with access.

Evaluate **indirect entry paths**, not just Internet-open ports.

## 9. Business Impact: Different Contexts Change Priority Order

A vulnerability can impact:

- **Confidentiality:** exposing personal data, API keys, contracts, or internal secrets.
- **Integrity:** altering orders, fund transfers, access rights, or audit records.
- **Availability:** disrupting payments, logins, APIs, or workers.
- **Safety:** harm to people or physical operations in control systems.
- **Trust/compliance:** loss of customer trust, regulatory reporting duties.
- **Business continuity:** delayed order processing, account lockouts, operational halt.
- **Blast radius:** affecting one user, one tenant, multiple tenants, or the entire system.
- **Recovery:** can data be restored, and how long does it take?

### 9.1. What Is Asset Criticality?

Priority assets often include:

- Identity providers and authorization services.
- Payment systems or financial ledgers.
- Data warehouses holding sensitive data.
- APIs managing accounts, tenants, or keys.
- CI/CD pipelines holding deployment credentials.
- Core backend dependencies shared by many products.

**Business criticality is not publicness.** An internal-only API capable of minting production tokens can threaten a far larger ecosystem than a public marketing webpage.

### 9.2. Ask Specific Impact Questions

Instead of writing a generic "Confidentiality: High", ask:

- **Which data types** can leak?
- How many records can **one request** expose under real conditions?
- Does it cross a **tenant boundary**?
- Which actions can be **modified/canceled/approved**?
- How broad are the service account's system privileges?
- Can tokens be forged or roles elevated?
- Do audit trails and revocation/recovery mechanisms exist?
- Does impact propagate to other systems via queues/events?

Never put real customer data into tickets to prove scale; use masked IDs/aliases and test data.

## 10. Exploitation Evidence: How Do KEV and EPSS Help?

### 10.1. CISA Known Exploited Vulnerabilities (KEV)

The **CISA KEV** catalog compiles CVEs with confirmed evidence of real-world exploitation. If a CVE applies to a running component with an access path, this is a **strong prioritization signal**.

However:

- KEV operates at the **CVE level**, not proof a specific host is currently exploited.
- A feature/version condition might not apply to your product.
- CISA deadlines carry legal force for organizations under specific mandates; they do not automatically impose identical legal dates on every company.
- A flaw **absent from KEV** can still be dangerous or actively exploited without yet being cataloged.

**Never use "not in KEV" as a conclusion of safety.**

### 10.2. Exploit Prediction Scoring System (EPSS)

EPSS provides a **forecast probability that a CVE will be exploited in the wild over a modeled window**, typically interpreted as the next 30 days. You may encounter:

- **EPSS probability/score:** predicted probability value.
- **EPSS percentile:** relative rank compared to other CVEs in the model dataset.

Do not confuse:

- High EPSS **does not mean high technical impact**.
- EPSS percentile 95 does not mean a **95% probability** of exploitation.
- EPSS is a CVE/time-based model, not a personalized exploit probability for a specific server.
- EPSS does not replace CVSS or applicability checks.

When using EPSS, record **data date, probability value, and percentile**, plus source and version where inspectable. Historical numbers shift over time.

### 10.3. Advisories, PoCs, and Threat Intelligence

Additional signals:

- Vendor security advisories and patches.
- Observed exploit attempts in logs/IDS.
- Credible threat intelligence and campaigns targeting the specific product.
- Published proof-of-concepts, though **PoC existence does not equal widespread exploitation**.
- Exploit techniques that are automatable and observed across many systems.
- Specific threat warnings targeting your organization's stack.

You do not need to download or run public exploits to prioritize. Rely on **defensive evidence** and verified descriptions.

## 11. Compensating Controls: Proven Enforcement, Not "We Have a WAF"

An organization may deploy:

- WAF rules or API gateway policies.
- mTLS/service identity.
- IP allowlists.
- Rate limits/quotas.
- Service-level authorization.
- Feature flags disabling functionality.
- Network segmentation.
- Input validation, SQL parameterization, output encoding.
- Monitoring/alerting and exploit detection capabilities.

These controls can **reduce likelihood or impact scope**, yet that reduction must be verified.

### 11.1. Distinguishing Restricting Claims from Proven Controls

| Claim | Required evidence |
| --- | --- |
| "Not on public Internet" | Network path/proxy config, point-in-time reachability check |
| "WAF blocks payloads" | Actively enforced rules, not just config; safe tests and redacted logs |
| "Normal users can't call admin routes" | Negative authorization test with the right principal |
| "Feature is off" | Runtime feature flag across all entrypoints and deployments |
| "Vulnerable function unused" | Call graph, reflection/framework behavior, appropriate tests |
| "Data is encrypted so zero impact" | Threat model, decryption/key location, and service permissions |
| "Rate limit mitigates DoS" | Pre-backend-work validation, per-tenant quotas, concurrency/cancellation |

Self-reported configuration claims are insufficient to lower priority without **runtime evidence** or analysis of bypass paths.

### 11.2. Do Not Let Compensating Controls Replace Patches Permanently

For emergency risk reduction:

- Block routes at the gateway or temporarily disable features.
- Revoke excess privileges.
- Restrict network ingress and egress.
- Monitor exploit indicators.

These serve as **short-term mitigation**. Maintain a **remediation plan** and recheck when software or policies update. A WAF rule may miss certain payloads or entrypoints.

## 12. Confidence Differs from Severity and Priority

Tools may annotate findings with:

- **Severity:** estimated impact.
- **Confidence/precision:** certainty of the detection.
- **Status:** unverified/verified/false positive.
- **Priority:** post-triage handling urgency.

Examples:

- ZAP reports **High risk, Low confidence**: may require **rapid triage** because potential impact is high despite weak proof; do not auto-assign P0 remediation before checking conditions.
- CodeQL reports **High precision** on a dataflow: more trustworthy for modeled patterns, yet production route reachability remains unknown.
- Broad Semgrep rule reports **ERROR**: YAML rule severity is set by the rule author, not a substitute for CVSS.
- Manual test proves BOLA in staging: high confidence for that test, yet production image/feature/version parity must be checked.

### 12.1. "Uncertain" Does Not Mean "Low Priority"

If a finding **could cause massive impact** yet remains unverified, prioritize **immediate investigation** rather than immediate patching. Two separate work streams apply:

- **Verification priority:** how quickly must it be verified?
- **Remediation priority:** once confirmed, how quickly must it be fixed?

A good report records `verify_by` before setting `fix_by`. Never quietly drop a severe yet inconclusive finding into a low-priority backlog.

## 13. From Detection to Decision: A Seven-Step Workflow

```mermaid
flowchart TD
    A["SAST / DAST / SCA / manual finding"] --> B["S1: Provenance + scan coverage"]
    B --> C["S2: Exact artifact and applicable?"]
    C --> D["S3: Confirm / FP / inconclusive"]
    D --> E["S4: CVSS vector + technical severity"]
    E --> F["S5: Exposure, impact, KEV/EPSS, compensating controls"]
    F --> G["S6: Priority + action + owner + due date"]
    G --> H["S7: Fix / mitigate / retest / close"]
```

1. **Ingest finding and check provenance:** tool/version, commit, target, rule, scanner errors, and coverage.
2. **Identify asset:** deployed component/route/package/version and business owner.
3. **Verify validity:** source–sink data, request–response, principal/object, applicability.
4. **Technical assessment:** CWE/CVE/CVSS version, vector, and impact; if facts are missing, mark unknown.
5. **Contextual assessment:** Internet exposure, tenants, data class, business criticality, exploit activity, controls, and blast radius.
6. **Prioritize action:** patch, mitigate, isolate, investigate further, swap dependency, or accept risk with owner.
7. **Verify fix and close:** SAST/DAST regression, inspect new deployment, store evidence, and monitor recurrence.

**Steps need not run strictly sequentially during an active incident**; containment may proceed in parallel with steps 2–5.

## 14. Defining P0–P3 Tiers Under Internal Policy

An organization might structure policy as follows. **Tiers below are training examples only**, not CVSS thresholds, legal standards, or mandatory SLAs.

| Priority | Interpretation | Example deciding factors | Action |
| --- | --- | --- | --- |
| **P0 — Urgent** | Severe active risk demanding immediate containment/incident response | Production exploitation evidence; credential leak enabling wide takeover; applicable KEV on dangerous public path | Activate on-call/incident, cut exposure, prepare patch |
| **P1 — High** | Needs priority in nearest release plan | Confirmed high-impact flaw on critical service, Internet-reachable, significant exploitability | Clear owner, early fix/mitigate, mandatory retest |
| **P2 — Medium/backlog** | Real risk, less urgent than P0/P1 | Bounded impact or tight prerequisites, no urgent exploitation signal | Fix on approved schedule, monitor controls |
| **P3 — Track/improve** | Low impact or constrained conditions with evidence | Non-sensitive config flaw, low exposure, effective controls | Owned backlog, periodic review |

Some organizations add P4 or separate **INFO/ACCEPTED**. What matters is that rules are **owned, consistent, reviewed, and reflect context**.

### 14.1. Internal SLA Example — Not a Benchmark

To understand governance flow, consider:

| Priority | Response | Illustrative target remediation window |
| --- | --- | --- |
| P0 | Immediate coordination | Same-day containment; patch per incident plan |
| P1 | Prompt owner pickup | Within a few business days or nearest patch |
| P2 | Triaged and scheduled | Within one or a few sprints |
| P3 | Backlog tracking | Per improvement/risk-review cycle |

Real targets must be approved by the organization based on capacity, risk, system type, contractual duties, and applicable law. Never use this table to justify delaying an actively exploited incident.

### 14.2. "Override" Rules Need Clear Rationale

A CVSS Medium score can become P0 if:

- The bug allows altering critical payment data.
- Current exploitation evidence exists.
- Multiple tenants are affected.
- No reliable control or rollback exists.

A CVSS Critical can become **not applicable** if:

- Inventory proves the affected component/version is absent from the deployed image.
- The flawed route does not exist in the product and the dependency is unused there.
- The advisory applies only to a feature absent and impossible to enable in the real system.

**Not applicable differs from "P3 so we don't fix it"**: document applicability evidence. If simply unclear, do not auto-close.

## 15. An Illustrative Risk Matrix Model

Many organizations use a **likelihood x impact** matrix for communication. It aids business discussions, yet must never claim to be a CVSS formula.

| Likelihood (per current evidence) | Low impact | Medium impact | High impact |
| --- | --- | --- | --- |
| **Low** | Monitor | Owned backlog | Investigate/reduce risk |
| **Medium** | Backlog | Prioritize handling | Fix promptly |
| **High/actively exploited** | Fix promptly | Urgent priority | Incident/containment |

**Never multiply CVSS by EPSS and call it a standard risk score.** CVSS is not probability; EPSS does not measure impact; their scales and distributions differ. Any internal formula must:

- Be labeled a **heuristic/decision support**.
- Be calibrated against organizational data and policy.
- Never mask override conditions like active exploitation or safety risks.
- Retain raw inputs so reviewers can explain outcomes.
- Allow owner overrides with documented rationale and audit trails.

### 15.1. When Data Is Missing

If reachability, data sensitivity, or controls are **unclear**, select `NEEDS_ASSESSMENT`. Never assume "unknown = low". Teams can assign a **short verification deadline** based on potential impact.

## 16. Minimum Evidence Matrix per Finding

| Dimension | Recommended fields | Test data example |
| --- | --- | --- |
| Identity | Finding ID, tool, rule ID, version | `SAST-2026-123` |
| Location | Repo path/line, route, API operation | `OrderController.java:87` |
| Artifact | Commit SHA, image digest, deployment | `build-xyz` |
| Technical | CWE, CVE if any, CVSS version/vector/score | `CWE-862`, CVSS unknown |
| Confidence | Confirmed/FP/inconclusive and rationale | Regression test exists |
| Affected assets | Service, tenant, environment, owner | `orders-api`, test tenant |
| Exposure | Public, partner, internal, local | `public-api` |
| Preconditions | Auth role, feature flags, data state | Buyer, order A1 |
| Business impact | C/I/A, data class, blast radius | Can read other tenant's order |
| Threat | KEV/EPSS if CVE, incident signals | `not-applicable-to-non-CVE` |
| Controls | WAF, authorization, mTLS, feature gating | Verified/unverified |
| Decision | P0–P3, verify/fix/mitigate/accept | P1 pending confirmation |
| Ownership | Team, due, status, and exception | `team-orders` |
| Evidence | Sanitized request/response, trace, code path | Contains no real tokens |
| Closure | Fix commit, deployment, retest | DAST regression pass |

**Unknown information must be recorded as "unknown"**, never left blank and assumed safe.

## 17. Prioritizing Semgrep Findings

Semgrep typically detects patterns or code paths using rules of varying sophistication. Rule metadata can include:

- `id`.
- Semgrep `severity` (e.g., ERROR/WARNING/INFO per configured scheme).
- `metadata.cwe`, `owasp`, or internal tags.
- Confidence tier if defined by rule authors.
- Message and remediation guidance.

### 17.1. Java Review Rule Example

```yaml
rules:
  - id: training.spring.review-admin-only-authenticated
    languages: [java]
    severity: WARNING
    message: >-
      Review admin handler checking only authentication.
      Verify function-level permission at service/gateway.
    metadata:
      category: security
      cwe:
        - "CWE-862"
      triage_hints:
        - "Check function-level authorization"
        - "Confirm production entrypoint"
    patterns:
      - pattern: |
          @PostMapping(...)
          @PreAuthorize("isAuthenticated()")
          $RET $METHOD(...) {
            ...
          }
```

The rule is **strictly a review heuristic**, not a general BFLA detector:

- Authorization might live in `SecurityFilterChain`, the service, or the gateway.
- A POST handler may legitimately serve every logged-in user.
- Annotation ordering/styles may cause pattern misses.
- Routes not using `@PostMapping` will not match.
- Patterns do not determine business impact.

**Do not translate `severity: WARNING` into "CVSS Medium".** To prioritize, inspect real call paths, policies, and assets.

### 17.2. Semgrep Triage Flow

1. Read rule ID and message; understand what syntax/dataflow it detects.
2. Verify files, languages, and scanner scope are complete.
3. Determine whether the handler/service is deployed.
4. Inspect permission checks across other layers.
5. Test authorized/unauthorized principals in a sandbox when permitted.
6. Determine blast radius, assets, and data classification.
7. Record FP or confirmed with code/DAST evidence.
8. Assign priority and add regression tests.
9. Do not suppress merely to zero out a dashboard.

Semgrep **no finding** does not guarantee zero bugs; if the scanner failed to load rules or scanned 0 files, that is **analysis incomplete**.

## 18. Prioritizing CodeQL Findings

CodeQL can trace **data paths from untrusted sources to sinks**; well-matched queries offer higher confidence than single patterns. Yet a code path may:

- Be theoretical without a runtime entrypoint.
- Pass through a sanitizer/validator unrecognized by the query.
- Be gated by auth/feature flags.
- Be absent from the running image.
- Handle data in a non-sensitive context.

### 18.1. Severity in CodeQL/SARIF

Some CodeQL queries supply metadata like **security-severity**; SARIF can include `level`, `ruleId`, `message`, `locations`, and sometimes codeflows. **Do not assume every CVSS-looking numeric value represents a full CVSS vector assessment.** Check:

- Query documentation and tool/version.
- Whether an actual CVSS vector exists.
- What assumptions underlie the severity.
- Evidence of source/sink and sanitizer.
- Whether source files/modules were completely extracted.

SARIF `results: []` means only that zero results were emitted in that run; database build or query suite issues may have occurred. **Scan integrity is a prerequisite before using scores to prioritize.**

### 18.2. A CodeQL Finding May Need Priority Raised or Lowered

For a `user input -> SQL sink` path:

- If inside an undeployed test fixture: **not applicable** to production.
- If reachable from an unauthenticated public API to a customer table query: potentially **P0/P1** once confirmed.
- If parameterized queries/sanitizers block the impact path: potential false positive.
- If reachable only via internal admin roles: exploitation prerequisites differ; do not automatically call harmless.

CodeQL identifies **spots to inspect**; it does not automatically know full data scale or tenant boundaries.

## 19. Prioritizing ZAP and DAST Findings

ZAP can attach rule/scanner-based **risk** (e.g., High/Medium/Low/Informational) and **confidence**. This is **runtime detection metadata**, not automatically equivalent to CVSS Base.

### 19.1. Evidence Holds Value Only When Requests Reach Target Logic

A ZAP XSS or SQL injection finding requires checking:

- Which host, route, and method received the request?
- Did the scanner use the right principal?
- Was it redirected to login or blocked by CSRF before the handler?
- Did the response genuinely reflect the flaw indicator or merely echo harmless text?
- Do data/encoding conditions alter the conclusion?
- Are specialized owner-approved tests needed?
- Does the endpoint affect production or a sandbox?

### 19.2. Examples Where Risk and Confidence Diverge Order

| Finding | Scanner risk | Confidence | Triage focus |
| --- | --- | --- | --- |
| Theme cookie lacks `HttpOnly` | Possibly Low/Medium per rule | High on missing flag | Is it a credential? |
| Response reflects test string | Possibly Medium | Low/Medium | Does it enter an executable context? |
| BOLA confirmed via two test accounts | May not be auto-detected by ZAP | High per manual test | Data scope, tenant blast radius |
| Header lacks CSP | Possibly Medium | High on header | XSS sinks, page context, policy |
| Export API lacks permission check | Potential manual finding | High if test proves | Data exfiltration impact |

**Never score CVSS from a ZAP risk level alone.** Verify impact potential and scope first.

### 19.3. Zero DAST Alerts Does Not Lower Priority of Source-Confirmed Bugs

For instance, CodeQL confirms a severe code path, yet ZAP misses it because:

- The scanner never logged in.
- The endpoint wasn't crawled.
- Rules didn't cover the payload/context.
- A WAF blocked scanner probes while other paths remained exposed.
- The feature was disabled in staging yet enabled in production.

This is a **coverage issue**, not proof refuting the CodeQL finding.

## 20. SAST and DAST Complement Decisions

```mermaid
flowchart LR
    S["SAST: Semgrep / CodeQL"] --> T["Triage: source/sink and code guards"]
    D["DAST: ZAP + controlled tests"] --> T
    C["CVE/SBOM/advisories"] --> T
    T --> A["Applicability + confidence"]
    A --> R["CVSS + asset context + threat evidence"]
    R --> P["Priority P0–P3 / verify now"]
    P --> F["Owned fix / mitigate / accept / defer"]
    F --> V["Regression + deploy + retest"]
```

Example:

- SAST spots `@PreAuthorize("isAuthenticated()")` on an export endpoint.
- DAST calls the route in approved staging using a synthetic account lacking `REPORT_EXPORT`.
- If synthetic data exports against policy, you have **BFLA evidence**.
- Priority then weighs production data, exposure, tenant scope, and blast radius.
- Fix at the service/gateway, add regressions, deploy the exact image, and retest.
- Never force the finding into a fake CVE or treat scanner severity as CVSS.

## 21. Avoid Misprioritizing Due to Misunderstood SAST/DAST Coverage

An empty report **does not mean vulnerabilities were eliminated**.

| Issue | Impact on prioritization |
| --- | --- |
| Semgrep 0 files scanned | Never use "0 new findings" to lower risk |
| CodeQL database failed to extract auth module | Auth bugs in that module remain unchecked |
| ZAP saw only public login | Do not infer private APIs lack BOLA |
| Report filtered by severity/suppression | Visible 0 does not equal raw 0 |
| Scanned an old staging image | Never use results to close findings on a new release |
| DAST hit 403 due to CSRF | Cannot say function authorization passed |
| Tools found issues before job timed out | Must triage seen findings while logging partial scan |

An **analysis integrity gate** is part of prioritization: if a scanner failed to run properly, prioritize **fixing coverage**, not downgrading other findings.

## 22. Scenario Matrix: Same CVSS, Different Order

Suppose three issues all rate high across technical sources, yet differ in context:

| Case | Technical info | Application context | Illustrative decision |
| --- | --- | --- | --- |
| A | CVE with CVSS Critical | Affected version absent from running image | **Not applicable** after inventory verification |
| B | CVE with CVSS Critical | Component running on public API, KEV applicable, no mitigation | **P0/P1**, evaluate containment immediately |
| C | CVE with CVSS Critical | Component present, yet dangerous feature proven off, sandbox only | **Needs assessment / lower** per policy; continue monitoring |
| D | BOLA without CVSS | User can read other tenant's orders in production | **P0/P1** if data and scope are severe |
| E | Scanner Medium XSS | Reflects string safely inside JSON, non-executable | **False positive** if verified |
| F | SAST High SQL pattern | Real public unparameterized path to financial DB | **P0/P1** after confirmation, even without CVSS |

This table **does not auto-score** each case. Its goal is recognizing how **context and evidence alter actions**.

## 23. Differences Among Verify, Mitigate, and Remediate

| Action | Meaning | What to verify |
| --- | --- | --- |
| **Verify** | Determine if vulnerability is real/applicable | Harm neither data nor availability |
| **Contain** | Block urgent exploitation path | Block exact entrypoint without breaking unintended valid flows |
| **Mitigate** | Reduce exploitation likelihood/impact | Control genuinely active, with owner and expiry |
| **Remediate** | Fix root cause | Regression tests, deploy exact revision |
| **Monitor** | Track exploitation signs and shifts | Accurate alerts, redacted logs, ownership |
| **Accept risk** | Organization retains residual risk per policy | Authorized approver, rationale, review date |
| **Close FP/NA** | Close inaccurate/inapplicable finding | Sufficient evidence, not just a "won't fix" comment |

### 23.1. Containment Example for Unprotected Export API

Upon discovering a sensitive data export API accessible to principals without permission:

1. Confirm the faulty path on test fixtures or existing evidence.
2. If active exploitation indicators appear, trigger incident response.
3. Temporarily **disable the operation or tighten the gateway** per approval.
4. Fix **authorization before side effects** at the service boundary.
5. Test roles with/without permissions plus object/tenant boundaries.
6. Ensure every entrypoint invoking the same function enforces policy.
7. Verify the patch deployed with no equivalent bypass paths.
8. Revoke unauthorized export artifacts/jobs per runbook if needed.

**Never export real data** just to prove a finding.

## 24. Grouping Multiple Findings by Root Cause

One bug can generate many alerts:

- Semgrep flags 8 SQL concatenations.
- CodeQL reports 4 dataflow paths.
- ZAP logs 2 suspicious requests.
- Pen-test points to one shared query builder.

If all trace back to a single `buildUnsafeSql()` helper, prioritize **fixing the root cause** first, then verify all entrypoints.

However, **do not merge every finding sharing a CWE into one bug**. There may be:

- Different sinks.
- Different permissions/tenants.
- Different dependencies/versions.
- Some parts patched while others remain unpatched.
- Two routes with different blast radii.

### 24.1. Controlled Grouping

Grouping can rely on:

- Source root cause and commit.
- Shared library or policy.
- Source->sink dataflow.
- Service and corresponding entrypoints.
- Common configuration cause.
- Planned fix touching the same change.

Retain **child findings** and per-route evidence so regression tests miss nothing. Grouping organizes work—**never use it to hide distinct impacts**.

## 25. Fix Feasibility Does Not Equal Priority

An easy patch does not make a finding P0. Conversely, a flaw requiring architectural rework must not drop in priority merely because it is hard to fix.

Separate:

- **Risk-based priority:** how urgently must risk be addressed?
- **Delivery sequencing:** what can the team complete first?
- **Mitigation sequencing:** while full fix awaits, what interim controls apply?
- **Resource allocation:** which teams and dependencies must coordinate?

Example: a P0 authorization bug takes two sprints for architectural fixes:

- Temporarily disable the feature same-day.
- Restrict network/roles and add monitoring.
- Phase service-boundary refactoring.
- Keep P0 until risk drops to policy-acceptable levels, then re-evaluate **with evidence**.

**Never extend an SLA simply by relabeling P0 as P3.**

## 26. Risk Acceptance Must Have an Owner and Review Date

An exception should record:

- Finding/CVE, asset, version, and applicability.
- Technical severity and current priority.
- Rationale for not fixing now and impact if triggered.
- Verified compensating controls.
- Decision-maker authorized to accept risk.
- Expiration date or review triggers.
- Early re-review triggers: new exploit, KEV, rising EPSS, exposure shift, incident.
- Replacement or long-term remediation plan.
- Evidence and sign-off.

### 26.1. Never Use "Risk Accepted" to Hide Weaknesses

An accepted-risk finding **still exists**. Reports should distinguish:

- **Open confirmed**.
- **Mitigated but unpatched**.
- **Accepted until date**.
- **Remediated and verified**.
- **False positive**.
- **Not applicable**.

For some issues, contractual or regulatory duties may forbid internal-only risk acceptance. Follow policy and seek specialist advice where applicable.

## 27. A Complete Triage Record Template

```yaml
# Internal report template, NOT a standard CVSS/SARIF/ZAP schema.
finding:
  id: "AUTHZ-ORDER-2026-005"
  title: "Buyer can read another tenant's order"
  detection:
    sources:
      - "CodeQL review"
      - "authorized API regression"
    tool_versions: "record-from-run"
    scanner_coverage: "verified-for-tested-operation"
  source:
    path: "src/main/java/.../OrderService.java"
    sink: "readOrderById"
  runtime:
    environment: "isolated-staging"
    deployment_revision: "record-actual-image-digest"
    route: "GET /api/orders/{id}"
    principal_alias: "buyer-a-test"
    object_alias: "order-b-test"
  classification:
    cwe: "CWE-639"
    cve: null
    cvss:
      version: null
      type: null
      score: null
      vector: null
      rationale: "not formally assessed"
    scanner_severity: "record-original-label"
    confidence: "confirmed-in-test-scope"
  context:
    affected_service: "orders-api"
    owner_team: "orders-team"
    exposure: "internet-facing-authenticated"
    auth_required: true
    tenant_boundary_crossed: true
    data_classification: "customer-order-data"
    business_criticality: "high"
    blast_radius: "needs-production-scope-verification"
    exploitation_observed: "unknown"
    compensating_controls: "none-verified"
  priority:
    level: "P1"
    rationale: "confirmed cross-tenant read in approved test"
    verify_production_applicability: true
    immediate_action: "review containment and access controls"
    fix_due: "set-under-approved-policy"
    accountable_owner: "orders-team"
  evidence:
    redacted_request_response: "attach-securely"
    regression_test: "buyer-a-cannot-read-order-b"
    production_customer_data_used: false
  closure:
    status: "OPEN"
    remediation_commit: null
    deployment_verified: false
    retest: "pending"
```

**All example data is hypothetical.** Never copy `confidence: confirmed`, `P1`, or `exposure: internet-facing` onto a real finding without matching evidence.

### 27.1. Why Leaving CVSS Null Is Acceptable

BOLA in a custom application API usually lacks a CVE and may lack a formal CVSS assessment. Assigning a score without a vector and methodology creates **false precision**. You can still act immediately based on:

- Evidence of unauthorized impact.
- Tenant/data sensitivity.
- Exposure.
- Blast radius.
- Threat signals.
- Risk response policy.

A score can be computed later if needed and sufficient facts exist; **never delay containment merely for lack of a number**.

## 28. Reading CVSS Data in SBOM/SCA Without Creating False Precision

A dependency vulnerability feed may attach:

- CVE ID, description.
- Affected version range.
- Fixed version or mitigation.
- CVSS v3.1 Base and/or v4.0.
- Daily EPSS if provided by feed.
- KEV membership.
- Exploit/advisory links.
- Package name, ecosystem, and installed version.

Prioritization adds **runtime applicability**:

- Which images actually run the package?
- Are there transitive dependencies or duplicate versions?
- Is the module loaded at runtime?
- Is the vulnerable path invoked?
- Is the package build/test-only or runtime?
- Are multiple deployments running different versions?
- Is the patch compatible and regression-tested?
- Are any compensating controls verified?

### 28.1. Do Not Downgrade Priority Just Because "Not Directly Called"

Frameworks can invoke libraries via reflection, hooks, deserialization, or auto-configuration. **Seeing no simple callsite does not prove unreachability.**

### 28.2. Do Not Auto-Escalate Every Transitive CVE to P0

If a package is present yet lacks affected conditions, analyze **affectedness**. Prioritize rapid verification and adjust with evidence; avoid rushing disruptive production updates that risk availability solely over one advisory line.

## 29. Python Exercise: Simulating Transparent Priority Rules

The code below is a **pure-data training model**—making no network calls, reading no live KEV/EPSS feeds, and running no exploits. It illustrates **evidence-backed overrides, unknown states, and priority selection**; it is **not a CVSS calculator, standard risk model, or production policy**.

```python
# training_priority_triage.py
from dataclasses import dataclass
from typing import Optional
import unittest


@dataclass(frozen=True)
class Finding:
    identified: bool
    confirmed: bool
    false_positive: bool
    applicable: Optional[bool]
    exploited_in_our_environment: bool
    known_exploited_cve: bool
    reachable: Optional[bool]
    internet_exposed: bool
    business_critical: bool
    high_impact: bool
    verified_compensating_control: bool
    cvss_base: Optional[float]


def decide(f: Finding) -> str:
    # Labels are lesson-defined to illustrate policy, not CVSS.
    if not f.identified:
        return "NEEDS_ASSESSMENT"
    if f.false_positive:
        return "FALSE_POSITIVE"
    if f.applicable is False:
        return "NOT_APPLICABLE"

    # Observed exploitation in our environment triggers urgent response,
    # even before scoring completes.
    if f.exploited_in_our_environment:
        return "P0_INCIDENT_RESPONSE"

    if (
        not f.confirmed
        or f.applicable is None
        or f.reachable is None
    ):
        return "VERIFY_URGENTLY"

    # Example applying KEV priority for a real CVE on a reachable component.
    if f.known_exploited_cve and f.reachable:
        return "P0" if f.business_critical else "P1"

    # Remaining rules are purely training heuristics:
    if f.reachable and f.internet_exposed and f.high_impact:
        if not f.verified_compensating_control:
            return "P1"

    if f.reachable and f.high_impact:
        return "P2"

    # Some CVSS scores may be high, yet when impact is unverified
    # or the component is unreachable, further context review is needed.
    if f.cvss_base is not None and f.cvss_base >= 9.0:
        return "REVIEW_CRITICAL_SCORE_CONTEXT"

    return "P3_OR_REVIEW"


def example(**overrides) -> Finding:
    params = {
        "identified": True,
        "confirmed": True,
        "false_positive": False,
        "applicable": True,
        "exploited_in_our_environment": False,
        "known_exploited_cve": False,
        "reachable": True,
        "internet_exposed": True,
        "business_critical": True,
        "high_impact": True,
        "verified_compensating_control": False,
        "cvss_base": None,
    }
    params.update(overrides)
    return Finding(**params)


class PriorityDecisionTests(unittest.TestCase):
    def test_confirmed_public_high_impact(self):
        self.assertEqual(decide(example()), "P1")

    def test_actual_exploitation_triggers_incident(self):
        self.assertEqual(
            decide(example(exploited_in_our_environment=True)),
            "P0_INCIDENT_RESPONSE",
        )

    def test_false_positive_not_prioritized_as_vulnerability(self):
        self.assertEqual(
            decide(example(false_positive=True)),
            "FALSE_POSITIVE",
        )

    def test_non_applicable_cve(self):
        self.assertEqual(
            decide(example(applicable=False)),
            "NOT_APPLICABLE",
        )

    def test_unknown_applicability_requires_verification(self):
        self.assertEqual(
            decide(example(applicable=None)),
            "VERIFY_URGENTLY",
        )

    def test_unconfirmed_high_impact_requires_verification(self):
        self.assertEqual(
            decide(example(confirmed=False)),
            "VERIFY_URGENTLY",
        )

    def test_known_exploited_reachable_critical_asset(self):
        self.assertEqual(
            decide(example(known_exploited_cve=True)),
            "P0",
        )

    def test_known_exploited_on_noncritical_asset(self):
        self.assertEqual(
            decide(example(
                known_exploited_cve=True,
                business_critical=False,
            )),
            "P1",
        )

    def test_verified_control_can_change_path(self):
        self.assertEqual(
            decide(example(verified_compensating_control=True)),
            "P2",
        )

    def test_internal_high_impact_still_needs_fix(self):
        self.assertEqual(
            decide(example(internet_exposed=False)),
            "P2",
        )

    def test_cvss_critical_alone_not_automatic_p0(self):
        f = example(
            reachable=False,
            high_impact=False,
            business_critical=False,
            cvss_base=9.8,
        )
        self.assertEqual(
            decide(f), "REVIEW_CRITICAL_SCORE_CONTEXT"
        )

    def test_low_impact_is_not_auto_emergency(self):
        self.assertEqual(
            decide(example(high_impact=False)), "P3_OR_REVIEW"
        )


if __name__ == "__main__":
    unittest.main()
```

If learners save this file in their own lab, they can run:

```bash
python -m unittest -v training_priority_triage
```

**Code was not executed during lesson authoring.** This is an exercise in **decision policy transparency**, not a deployable scoring scale. Compensating controls and KEV handling are **heavily simplified**; a control only helps if verified, and an inapplicable CVE does not default to P0.

### 29.1. Limitations of the Model

- Does not calculate CVSS Base/Threat/Environmental using official formulas.
- Does not fetch live EPSS/KEV or threat intelligence.
- Lacks deadlines or response ownership.
- Does not model multiple assets/deployments.
- Does not score blast radius, data classification, or safety on full scales.
- Does not distinguish remediation effort from risk treatment beyond one label.
- Unaware of product-specific regulatory/contractual duties.
- Does not prove whether a mitigation can be bypassed.
- Does not replace security owner sign-off.

A production system must enforce **approved policy**, maintain audit trails, and validate against operational data.

## 30. Common Prioritization Scenarios

### Scenario A — CVSS 9.8 Yet Package Absent from Image

SCA flags a Critical CVE from a lockfile; the production image stripped the package before build.

**Analysis:** Inspect SBOM/runtime artifact and deployment. If component absence is verified, mark **not applicable** for that image. Do not use a stale lockfile as proof of production impact.

### Scenario B — CVSS 9.8, Package Present and Actively Exploited

CVE is in KEV, public app uses the affected feature, no patch or reliable mitigation exists yet.

**Analysis:** Urgent priority per P0/P1 policy, containment/patching, exposure check, monitor indicators. No need to run exploits against production yourself.

### Scenario C — BOLA Without a CVE

Buyer A can read tenant B's orders via an API in an approved test.

**Analysis:** This is an app-specific finding; without a CVE it can still be severe. Inspect customer data, tenant counts, publicness, and affected scope.

### Scenario D — ZAP High Yet Low Confidence

Scanner suspects SQL injection from error responses, yet responses do not differ on controls.

**Analysis:** High verification priority if potential impact is high; do not auto-mark confirmed. Use code review/SAST and scoped non-destructive checks.

### Scenario E — Semgrep WARNING on Admin API

Rule spots `@PreAuthorize("isAuthenticated()")`, yet the service invokes mandatory `requirePermission("USER_ADMIN_CREATE")`.

**Analysis:** If all call paths are verified to enforce the permission, this can be a heuristic-rule false positive. Document evidence; do not inspect annotations alone.

### Scenario F — CodeQL Dataflow in Undeployed Service

A test-only module contains an unsafe data path absent from the runtime image.

**Analysis:** Classify per release scope; test utilities can still be fixed, yet do not assign production risk from a nonexistent route.

### Scenario G — Non-Public Yet Related to IAM

An internal endpoint can mint tokens/update roles across many services.

**Analysis:** High asset criticality and blast radius warrant priority; do not auto-drop to P3 just because VPN/internal.

### Scenario H — High EPSS Percentile

A CVE's EPSS percentile sits in the top tier, yet probability differs substantially from a large percentage.

**Analysis:** Use **both score and percentile, plus date**; never misread percentile as exploit probability. Combine with KEV and real exposure.

### Scenario I — Absent from KEV

An app-specific SQL injection is confirmed on a public API.

**Analysis:** KEV catalogs only a subset of CVEs with exploitation proof; it does not imply unpublished or uncataloged bugs are harmless. Never lower priority because KEV lacks an entry.

### Scenario J — WAF Claimed Without Evidence

Operations claims the WAF blocks all payloads.

**Analysis:** Verify active rules, scope, and bypass paths; never assume control effectiveness. Never lower priority on marketing claims.

### Scenario K — Hotfix Ready, Staging Undeployed

Source fixed the authorization flaw and CI SAST passed; DAST still probes the old image.

**Analysis:** Do not close the runtime finding. Verify artifact/revision, then retest.

### Scenario L — Multiple Findings Sharing Root Cause

Semgrep 10 alerts, CodeQL 3 paths, and DAST 2 routes all call one unsafe SQL builder.

**Analysis:** Group under one root-cause remediation while keeping separate entrypoint mappings and regression tests.

### Scenario M — CVSS v3.1 and v4.0 Scores Differ

Two sources provide different scores/versions for the same CVE.

**Analysis:** Keep version, vector, source, and score type; analyze metric differences. Never average or pick the lower score to relax deadlines.

### Scenario N — Medium Severity Yet Actively Exploited

A scanner-rated Medium misconfiguration is being abused to alter customer data.

**Analysis:** Active exploitation evidence demands incident/containment; priority can be P0 even if the scanner didn't say Critical.

### Scenario O — False Positive from JSON Reflection

ZAP sees a test string reflected inside JSON with proper content type and no executable HTML/JS context in the tested environment.

**Analysis:** Verify rendering context and consumers; do not close FP merely because "JSON". Once confirmed unexploitable under the model, mark FP with evidence.

### Scenario P — CVE Affects Disabled Feature Only

An advisory requires a specific feature that is disabled in the current deployment.

**Analysis:** Verify feature flags, library behavior, and all entrypoints. May lower priority or mark not applicable with evidence; monitor if the feature is enabled later.

### Scenario Q — Scanner Reports 0 Findings on Critical Module

CodeQL database failed to extract the auth module; the team wants to use the clean report to shrink backlog.

**Analysis:** This is a coverage failure, not remediation success. Fix extraction and rescan.

### Scenario R — Unverified Finding with Huge Potential Impact

A source-to-sink path hints at secret leakage in CI/CD, with no runtime test yet.

**Analysis:** Set **high verification priority**, inspect logs/secrets, and contain per policy; never actively exfiltrate secrets to prove it.

### Scenario S — Risk Acceptance Without Expiration

An export bug was "temporarily" accepted with no owner or review date.

**Analysis:** Not a sound governance exception. Require owner, rationale, control evidence, expiry, and re-evaluation triggers.

### Scenario T — Authenticated API Missing Tenant Guard

Authenticated users can read data if they know an ID; scanner lowered severity because login is required.

**Analysis:** PR:L or auth requirements do not make BOLA harmless. Assess user population, ID predictability, and cross-tenant data; prioritize on real impact.

## 31. Integrating Prioritization into CI/CD

A pipeline must not "compute P0 from CVSS and fail the build" while ignoring applicability and scan integrity. Split gates cleanly:

```mermaid
flowchart TD
    A["PR / build"] --> B["SAST: Semgrep, CodeQL"]
    B --> C["Scan integrity: rules/source/execution OK?"]
    C -- "No" --> X["ANALYSIS_INCOMPLETE"]
    C -- "Yes" --> D["Findings + CVE/SCA/advisory data"]
    D --> E["Triage: confirm + applicability + context"]
    E --> F{"Active exploit/critical threat?"}
    F -- "Yes" --> G["Incident / urgent mitigation"]
    F -- "No" --> H["Priority policy + owner + due"]
    G --> I["Fix + regression + deploy"]
    H --> I
    I --> J["Controlled DAST ZAP/API tests"]
    J --> K["Verify asset/revision + close"]
```

### 31.1. Different Gates

| Gate | Goal | Illustrative failure |
| --- | --- | --- |
| **Scan integrity** | Scan exact scope/rules to completion | Semgrep 0 files, CodeQL extraction misses module |
| **Finding confirmation** | Evidence of weakness/applicability exists | Route absent, false positive |
| **Priority policy** | Which risks block/mitigate per deadline | Applicable KEV on critical public asset |
| **Regression security** | Does the fix block the faulty path? | Buyer still reads other tenant's object |
| **Deployment verification** | Exact build/deploy revision retested | ZAP hit old image |

Not every new finding needs to auto-block PRs; however, **scanner failures** must never turn into `0 findings` reports. Confirmed findings or approved mitigations must trace back to issues and owners.

### 31.2. Should Builds Fail on a CVSS Threshold?

A CVSS threshold can be a **preliminary signal**, especially for feed-scored CVEs. Yet it is **insufficient** when:

- The dependency is never deployed.
- Source findings have no CVSS.
- Active exploitation hits a lower-scored flaw.
- A high score impacts a non-sensitive component with verified controls.
- SCA reports contain false positives or missing data.
- Vendor and NVD CVSS differ in version/vector.
- Production build differs from scanned artifact.

If an organization sets thresholds, pair them with **applicability checks, exception policies, and manual triage** for high-impact cases; never write "CVSS <7 automatically passes".

## 32. Proposed Internal YAML Workflow for Prioritization

```yaml
# Design description; NOT runnable YAML for ZAP/GitHub Actions.
vulnerability_prioritization:
  preconditions:
    scan_integrity: required
    source_revision_matches_release: required
    deployment_inventory: required
    business_owner_known: required

  technical_inputs:
    cwe: optional
    cve: optional
    cvss:
      version_and_vector: required_if_score_claimed
      base_threat_environmental: distinguish
      score_source: required
    scanner:
      tool_version_and_rule_id: required
      severity_and_confidence: keep_raw

  contextual_inputs:
    applicability: verified_or_unknown
    exposure: required
    business_criticality: required
    data_classification: required
    object_and_tenant_scope: required_if_relevant
    exploitation_observed: required
    kev_and_epss: evaluate_for_cves_when_available
    compensating_controls: evidence_required

  decisions:
    actual_exploitation: incident_response
    unknown_applicability: verify_with_deadline
    confirmed_high_risk: prioritize_per_policy
    not_applicable: close_with_evidence
    false_positive: close_with_evidence
    partial_scan: analysis_incomplete

  ownership:
    remediation_owner: required
    due_date: required_for_open_findings
    risk_acceptance:
      approver: required
      justification: required
      expiry_and_review_trigger: required

  closure:
    source_regression: required
    runtime_retest_if_relevant: required
    deployment_revision_verified: required
    evidence_redacted: true
```

These fields are **internal requirements**. They only enforce anything when mapped into ticket workflows, data ingestion, and CI checks backed by real data. Never treat a descriptive config file as automatically making risk decisions accurate.

## 33. Measuring Prioritization Outcomes

An effective dashboard should include at least:

| Metric | Purpose | Pitfall |
| --- | --- | --- |
| Open confirmed findings by P0–P3 | Track backlog by risk | Accurate only with thorough triage |
| Time to triage | Verification speed | Never pressure rushing FP closures |
| Time to mitigation | Exposure-reduction speed | Must verify control is active |
| Time to remediation | Root-cause fix speed | Never count undeployed patches as fixed |
| Overdue by owner | Spot unhandled accountability | SLAs must align with policy |
| Applicable KEV count | Prioritize actively exploited CVEs | Must verify installed version/feature |
| EPSS distribution/date | Daily exploit likelihood signal | Never equate percentile with probability |
| Vulnerable Internet assets | Blast radius and exposure | Inventory must stay current |
| Coverage gaps | Areas missed by scanners | 0 alerts with no scan is dangerous |
| FP/NA with rationale | Triage quality | Never assume rising FP is good by default |
| Retest passed on deployed version | Confirm remediation | Tests must match route/role/image |
| Expiring risk acceptances | Prevent permanent exceptions | Require owners and review dates |

### 33.1. Do Not Optimize "Fewer Findings" by Skipping Checks

A team can shrink finding counts on a dashboard by:

- Turning off rules.
- Dropping modules from scans.
- Showing only high severity.
- Treating broken SARIF reads as empty lists.
- Failing to authenticate in ZAP.
- Closing FPs without evidence.

Dashboards **must show scan health and coverage** alongside finding counts. **Zero alone is not proof** that risk was reduced.

## 34. Practice Exercise: Ordering Four Findings

Suppose an ordering system has:

- Public API `orders-api`.
- VPN-only admin page that can edit user roles.
- Worker generating PDFs/emails.
- An older Java library in the lockfile, uncertain whether used by the production image.

### 34.1. Information

| Finding | Technical | Context | Unknowns |
| --- | --- | --- | --- |
| F1 | SCA CVE with Base CVSS Critical | Package detected in lockfile | Present in runtime image and reachable? |
| F2 | BOLA on `GET /orders/{id}`, no CVE | Verified in staging with two users, public API | Production impact scale |
| F3 | Semgrep warning on admin role update | Controller has `@PreAuthorize` | Any guard in service/gateway? |
| F4 | ZAP Low for `theme` cookie lacking HttpOnly | Cookie only selects UI theme, read by JS | Confused with session cookie? |

### 34.2. Learner Questions

1. Which finding needs high **verification priority** immediately, and why?
2. Can F1 be ranked P0 solely because of CVSS Critical?
3. Can F2 require P1 despite having no CVSS?
4. Across which layers should F3 be verified?
5. What makes F4 an FP regarding login session risk?
6. What additional info distinguishes F1 as "applicable", "not applicable", or "unknown"?
7. If production shows evidence F2 was exploited, how must the workflow change?
8. How do you reduce duplicate tickets without hiding entrypoints?
9. What regression tests does a PR fixing F2 need?
10. In the final report, how do you describe unverified F1 without false optimism?

### 34.3. Suggested Answers

1. F2 already has BOLA evidence and needs prompt fixing; F1 needs rapid applicability verification; F3 needs real guard verification; F4 needs cookie-purpose distinction.
2. No. CVSS Critical does not prove the component runs and is reachable.
3. Yes. Cross-tenant data exposure and public access can make risk high.
4. Filter chain, method annotations, service permissions, tenant guards, principal tests.
5. `theme` carries no credentials, JS must read it, and separate session cookies carry proper flags; document finding scope.
6. Runtime SBOM, dependency graph, feature usage, advisory conditions, network paths, and built image.
7. Trigger incident/containment per process without waiting for CVSS.
8. Group by root cause while preserving child findings/test coverage.
9. Negative/positive authorization with buyers A/B, accurate data states, verify deployment revision.
10. `NEEDS_ASSESSMENT` + owner + verify-by + missing evidence; do not auto-close or default to P3.

## 35. Checklist for Using CVSS and Application Context

### Source Verification

- [ ] Exact tool, rule/query, scan ID, commit, and deployment.
- [ ] Scanner covered expected source/operations without hidden coverage gaps.
- [ ] Finding classified as confirmed, FP, NA, inconclusive, or duplicate with evidence.
- [ ] CWE and CVE included only if genuinely applicable; no invented IDs.
- [ ] Any CVSS score records **version, score type, vector, source, and timestamp**.
- [ ] Never treat scanner severity/confidence as automatic CVSS.
- [ ] Never treat `0 findings` as safe if analysis was incomplete.

### Contextual Evaluation

- [ ] Is the package/code/feature present in the actual deployed build?
- [ ] For which principals is the entrypoint reachable?
- [ ] Checked both direct and indirect paths (queues, services, admin, tenants)?
- [ ] Identified sensitive data/operations and blast radius.
- [ ] Distinguished CVSS technical impact from business consequences.
- [ ] Captured **dated** KEV/EPSS info when the finding is a relevant CVE.
- [ ] Never equated EPSS percentile with probability.
- [ ] Verified compensating controls rather than accepting bare claims.
- [ ] Kept unknowns as unknown instead of defaulting to low risk.
- [ ] Checked for active exploitation signs and need for incident response.

### Decision and Handling

- [ ] Assigned P0–P3 priority per **internal policy**, not solely a CVSS threshold.
- [ ] Separated verification priority from remediation priority.
- [ ] Priority overrides justified by context and evidence.
- [ ] Clear owner, SLA/due date, mitigation, and remediation plan.
- [ ] Risk acceptances include approver, rationale, expiration date, and re-evaluation triggers.
- [ ] Root-cause grouping preserves child findings.
- [ ] Never lowered recorded risk because of fix difficulty.
- [ ] Authorized SAST/integration/DAST regressions run on the **deployed artifact**.
- [ ] Summary reports display findings **alongside scan integrity/coverage**.
- [ ] Never declared "zero vulnerabilities" simply because reports show few findings.

### Key Takeaways

- **CVSS is not priority.** It aids comparing technical characteristics; action decisions require **applicability, exposure, business impact, threat signals, and controls**.
- **CVSS v3.1 and v4.0 are not arbitrarily interchangeable.** Always retain version, vector, score type, and source.
- **EPSS forecasts CVE exploitation likelihood**, **KEV flags confirmed real-world exploitation**; neither replaces verifying your deployment.
- **SAST Semgrep/CodeQL** identify code paths and weaknesses; **DAST ZAP/tests** verify select runtime behaviors. Their ratings and confidence are not CVSS Base.
- **Unverified findings** may require urgent verification when potential impact is large; never quietly rank them low for lack of data.
- **Priority is an accountable decision:** it requires an owner, deadline, mitigation, evidence, retesting, and periodic review.
- **A strong plan prioritizes reducing real risk, not merely shrinking alert counts.**
