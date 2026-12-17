# Distinguishing SAST, DAST, SCA, Secret Scanning, and Penetration Testing

In DevSecOps, no single tool can detect all vulnerabilities. **SAST** reads code and data flows, **DAST** tests the running application, **SCA** audits libraries and dependencies, **secret scanning** finds exposed credentials, and **penetration testing (pentest)** evaluates exploitability through targeted scenarios. These methods complement each other because they observe different parts of the system.

After this lesson, you can:
- Explain the inputs, strengths, and limitations of the five methods.
- Choose a check for a specific risk rather than relying solely on tool names.
- Read and verify a finding, handle false positives, and determine remediation priority.
- Place checks in the appropriate CI/CD stages, for example using Semgrep, CodeQL, and OWASP ZAP.

## 1. Five Methods Answer Five Different Questions

| Method | Primary question | Target/inputs | Example findings | Typical limitations |
| --- | --- | --- | --- | --- |
| **SAST** (Static Application Security Testing) | Does the code contain insecure processing flows or coding patterns? | Source code, syntax trees, data flows; sometimes compiled code | String concatenation in SQL queries, unsafe input handling, dangerous APIs | Can flag unexploitable code paths; hard to determine live deployment state |
| **DAST** (Dynamic Application Security Testing) | How does the running application react to test inputs and actions? | URLs, APIs, HTTP requests/responses, login sessions, running environment | Reproducible SQL injection, XSS, insecure HTTP config, authentication bugs | Sees only visited paths/endpoints; struggles to pinpoint root code lines |
| **SCA** (Software Composition Analysis) | Do third-party libraries and components in use carry known risks? | Manifests, lockfiles, package lists, SBOMs; sometimes artifacts/images | Library versions with CVEs, vulnerable transitive dependencies, end-of-life packages | Having a CVE does not mean the app is exploitable; relies on security advisory databases |
| **Secret scanning** | Have passwords, tokens, API keys, private keys, or auth strings been placed somewhere inappropriate? | Code, config files, commits and Git history, logs or artifacts if integrated | Real tokens in repositories, private keys in config files | Can trigger on sample data; does not prove whether a token is active or already abused |
| **Pentest** | Within an authorized scope, what weaknesses can an attacker exploit and chain to achieve a goal? | Systems, test accounts, business flows, configs, outputs from other tools | Multi-step privilege escalation, cross-user data leaks, chained exploitation | Constrained by time, scope, skill, and access points; cannot guarantee "zero vulnerabilities left" |

**Key distinction:** SAST and DAST inspect *code or behavior*, SCA assesses *risk from dependencies*, secret scanning hunts *sensitive authentication material*, while pentesting is *goal-oriented testing* that may leverage results from all four above. "Pentest" does not mean running an automated scanner.

### SAST: Looking Inside the Code

SAST can analyze code before the application runs. Simple rules identify insecure patterns; deeper analysis can trace data from a **source** (user input), through transformations, to a **sink** (dangerous sites like SQL query execution or OS commands). Semgrep is commonly used to check code patterns and custom rules; CodeQL enables querying relationships and data flows inside an analysis database.

SAST's strength is early feedback right on development branches, typically linking alerts to exact lines of code. However, results still depend on the tool's analysis power, rules, language, and framework. A SAST alert is a **hypothesis with code evidence**, not automatic proof of exploitability in a live environment.

### DAST: Looking from Outside the Application

DAST sends requests to a running application and observes responses. For example, the tool detects input reflected into HTML, abnormal reactions when special characters are supplied in parameters, or missing security headers. OWASP ZAP can crawl endpoints, perform passive analysis, and run configurable active scans.

DAST relies heavily on **coverage**: URL/API lists, test data, login sessions, user roles, and the ability to traverse business flows. If DAST never reaches a feature, it cannot conclude that feature is safe. Active scanning can mutate data or generate load, so it must run against authorized environments and scopes using suitable test accounts/data.

### SCA: Looking at the Software Supply Chain

An application may have carefully written internal code yet still rely on libraries with published vulnerabilities. SCA inventories **direct and transitive dependencies**, cross-references versions against advisories/CVEs, and assists with upgrades or replacements. An SBOM (Software Bill of Materials) documents components included in a build.

Prioritizing an SCA finding requires examining the version *actually packaged and used*, reachability to the vulnerable code, configuration, exposure, and patch availability. A CVE appearing in a report does not prove an exploit path exists. Conversely, a library having no published CVE does not prove it is safe.

### Secret Scanning: Looking for Authentication Material

Secret scanning searches for credential-like strings, private keys, and tokens in code or commit history. Some scanners use format patterns; some can validate tokens via appropriate provider mechanisms. Results must be handled carefully to avoid re-exposing secret values in logs, tickets, or reports.

If a **real** secret is found in a repository or accessible location, standard remediation is to **revoke/rotate the credential**, update systems to use the new key, and audit for unauthorized usage; deleting a code line or amending a single commit does not invalidate the old key. Store keys in a secret manager or CI/CD secret store, scoping permissions and lifetimes. Never paste real token values into triage reports.

### Pentest: Looking at Attack Paths and Business Impact

Pentesters form hypotheses, test step by step, and can chain multiple weaknesses: starting from a low-privilege account, finding a way to access another account's data or invoke APIs out of intended sequence. Most scanners struggle to grasp business rules like "buyers cannot refund someone else's order," whereas pentesting tests those rules across multiple roles and data states.

Pentests require **clear scope, objectives, timeline, impact boundaries, and testing authorization**. A pentest is a point-in-time assessment and does not replace regular automated checks after every code change.

## 2. Same Application: What Does Each Check See?

Suppose an order management service provides `GET /api/orders/{id}` with the following illustrative Python snippet:

```python
# Intentionally insecure example: do not use in production.
def get_order(conn, order_id, current_user_id):
    sql = f"SELECT id, owner_id, total FROM orders WHERE id = {order_id}"
    return conn.execute(sql).fetchone()
```

The snippet has **two independent issues**:
1. `order_id` is interpolated directly into SQL, creating **SQL injection** risk when data originates from a request.
2. The query does not restrict `owner_id` to the logged-in user, creating **Broken Object Level Authorization (BOLA/IDOR)** risk: users can view orders they do not own.

Perspective from each method:

| Method | Possible findings in this scenario | Additional checks required |
| --- | --- | --- |
| SAST (Semgrep/CodeQL) | Input flow entering SQL built by string interpolation; matching rules may suggest missing permission checks | Does `order_id` truly originate from a request? Are there validation/sanitization and authorization checks in another layer? |
| DAST (ZAP, API testing) | Sending requests to the running API may show SQL injection symptoms; testing two accounts can expose authorization flaws if scenarios and data are properly designed | Were endpoints discovered and authenticated with the right roles? Do responses prove unauthorized access? |
| SCA | Does not directly detect the two flaws in the sample code; may separately report CVEs in database/web framework libraries | Is the library in the deployed build, is the version affected, and is the vulnerable path reachable? |
| Secret scanning | Not meant to detect SQL injection or BOLA; may separately flag an API key committed to config | Is the string a real credential or mock data? If real, how should it be revoked/rotated? |
| Pentest | Uses accounts A and B to access each other's orders, investigating how authorization flaws chain with other business steps | Is the result reproducible, within authorized scope, and what is the impact? |

An application fix can combine **parameterized queries** with **data ownership constraints** directly in the query:

```python
# Example using sqlite3: ? is the driver's placeholder.
def get_order(conn, order_id: int, current_user_id: int):
    return conn.execute(
        "SELECT id, owner_id, total "
        "FROM orders WHERE id = ? AND owner_id = ?",
        (order_id, current_user_id),
    ).fetchone()
```

After fixing, perform regression tests with two accounts having distinct data: A fetches A's order successfully, A cannot fetch B's order, B cannot fetch A's order; also test invalid inputs for `order_id`. If the application has admin or order-sharing privileges, model the access policy explicitly rather than assuming all roles use the same query.

**Lesson learned:** A flaw flagged by SAST can be verified by DAST or manual testing, yet fixing SQL injection does not automatically resolve authorization flaws. SCA and secret scanning must still run because they protect different risk surfaces.

## 3. Choosing Techniques by Risk Type

| Need or risk | Primary check | Supplement when needed |
| --- | --- | --- |
| Code changes handling requests, SQL queries, templates, data decoding | SAST in pull requests | DAST on corresponding endpoints; unit/integration tests for security behavior |
| Suspected XSS, cookie/header config, HTTP handling bugs on live build | DAST with suitable crawl and authenticated sessions | SAST to trace to the source and fix precisely |
| Updating libraries, frameworks, transitive dependencies, or cutting releases | SCA on build manifests/lockfiles/SBOMs | Test library usage paths; scan artifacts/containers if deployment images are in scope |
| Possible committed tokens, passwords, private keys | Secret scanning on changes and relevant history | Verify safely, revoke/rotate, audit permissions and access logs |
| Users might access another account's resources or bypass approval steps | Purpose-built authorization and business-logic tests; pentest high-risk flows | Multi-role DAST/API tests; SAST to locate permission checks |
| Preparing to expose a critical system to the Internet or changing login/payment architecture | Combine SAST + DAST + SCA + secret scanning; scoped pentest | Threat modeling, integration testing, and remediation verification |

Do not treat this table as a "pick only one tool" rule. When the goal is reducing risk across a web application, multiple sources of evidence usually must be **combined**.

## 4. Combining Into a DevSecOps Cycle

```mermaid
flowchart LR
    A["Coding / commit"] --> B["Secret scan + fast SAST"]
    B --> C["Pull request: deep SAST + SCA"]
    C --> D["Build, test, and publish artifact"]
    D --> E["Staging: authenticated DAST"]
    E --> F["Evaluate and handle findings"]
    F --> G["Controlled release"]
    G --> H["Monitor, scheduled scans, risk-based pentest"]
    H -. "New vulnerability info" .-> C
```

A practical division of labor:

1. **On developer machines/commits:** fast checks for secret strings and select SAST rules to block simple mistakes before pushing code. Configure to avoid logging intact tokens.
2. **At pull request creation:** run SAST with language/framework-appropriate rules; run SCA on dependency manifests and lockfiles. Surface results right in the review view, linking code locations and upgrade paths.
3. **At build:** audit exact dependencies of the build artifact; generate an SBOM if required by process. Image, infrastructure-config, and artifact checks can be added, though those are distinct check surfaces requiring clear definition.
4. **On staging:** deploy the app and run DAST with explicit URLs, test accounts, permissions, data, and load limits. Start with passive/baseline scans; use active scans only in authorized environments and scopes.
5. **Before high-risk releases and periodically:** pentest sensitive flows such as login, authorization, payments, and data import/export; verify patches by retesting.
6. **Post-release:** monitor new advisories for packages in use, rescan on schedule, and assign new findings to remediation owners.

### Reference Command Examples

SAST with **Semgrep**: scan repository using automatic ruleset and export JSON report:

```bash
semgrep scan --config auto --json --output semgrep.json .
```

SAST with **CodeQL CLI** on a Python project: create code database then run query pack:

```bash
codeql database create ./codeql-db --language=python --source-root=.
codeql database analyze ./codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql.sarif
```

DAST with **OWASP ZAP** (assuming execution in an environment with ZAP scripts installed): run baseline scan against an authorized staging address:

```bash
zap-baseline.py -t https://staging.example.test -J zap-report.json
```

The commands above are **starting templates** that must be adapted to tool versions, installation method, rule policy, permissions, and pipeline artifact locations. With CodeQL, the environment needs the CLI and matching query pack; with ZAP, `staging.example.test` is only an example, not a target to scan. ZAP baseline emphasizes discovery and passive checks; verifying flaws requiring active payloads demands appropriate test scenarios and explicit scan authorization.

**Do not equate exit codes with risk levels.** Initially collect reports and triage; once a stable baseline exists, block merges/releases on verified new findings or ones meeting team-defined blocking criteria. A high-CVSS CVE not on a deployed execution path may be handled differently from an easily exploitable Internet-facing authorization flaw.

## 5. Reading a Finding and Handling False Positives

A useful report typically includes: tool and version/rule, code location or endpoint, input factors, evidence description, severity, impact conditions, CVE/CWE ID if applicable, and remediation advice. **Tool-assigned severity does not replace system-specific impact assessment.**

A triage workflow applicable to all five methods:

1. **Identify exact subject:** which repository, branch, artifact version, environment, endpoint, library, or credential is referenced.
2. **Inspect evidence:** does SAST show a plausible source-to-sink path; does DAST have a reproducible HTTP request/response; does SCA match the real version and dependency path; does secret scanning match format and context; does pentest have clear reproduction steps and results?
3. **Evaluate impact likelihood:** is the code reachable; is the endpoint exposed; is authentication/high privilege needed; is the vulnerable component invoked; what data and functions are affected?
4. **Classify:** `confirmed`, `false positive`, `needs investigation`, or `accepted risk` (time-bound with an owner). Other statuses may fit internal trackers, provided semantics stay consistent.
5. **Remediate and regression test:** fix the root cause, add tests for the discovered scenario, rescan with relevant tools; confirm the old finding is gone and valid functionality still works.
6. **Log the decision:** who verified, what evidence, prioritization/exclusion rationale, fix commit link, and review date. Every exception should have an owner and expiration date.

### Distinguishing False Positives from False Negatives

- **False positive:** tool flags an issue, yet inspection shows no corresponding vulnerability in the evaluated context. For example, SAST warns a variable enters SQL on a branch using only controlled constant strings, or a secret scanner mistakes documentation sample strings. Before excluding, prove real data cannot enter the dangerous branch.
- **False negative:** a vulnerability exists, yet the tool misses it. For example, DAST scans without login credentials and misses admin features; SAST misses dynamic framework function invocations; SCA misses dependencies copied manually outside manifests.

Never disable an entire rule because of one false positive. Adjust configuration, add a **narrow, documented** rule exception, and re-check when code changes. For secret scanning, verification must avoid testing a real token against external unauthorized services.

### Prioritization Examples

| Finding | Needs verification | Practical decision |
| --- | --- | --- |
| SAST reports SQL injection on Internet-facing API | Data path from request to query; whether parameterization or permission checks exist elsewhere | If confirmed: fix query, test malformed inputs, and add regression tests |
| DAST reports missing security header | Which header, on which route, whether reverse proxy adds it at another layer | Verify via live responses and assess impact before configuring |
| SCA reports CVE in transitive dependency | Is that version in the artifact, is a patch available, is the affected function called | Prioritize by exposure and impact; record rationale if deferred |
| Secret scanner flags token in Git history | Is the string a real credential, was it ever published or shared, is it still valid | If real: revoke/rotate immediately per process, never repost the secret value in tickets |
| Pentest shows Account A reading B's data | Accounts, permissions, reproduction steps, permitted test data, post-fix result | Fix server-side access control and re-run multi-role scenario |

## 6. Measuring Effectiveness by Risk Reduction

Counting total alerts can be misleading: enabling extra rules often increases counts even though the system has not grown less secure. More practical metrics include:

- **Coverage:** percentage of repositories/branches/builds running SAST, SCA, and secret scanning; percentage of endpoints and roles actually tested by DAST.
- **Handling time:** time from detection to verification, and from verification to remediation, especially for confirmed critical bugs.
- **Result quality:** percentage of verified alerts, false positive rate, number of findings recurring after fixes.
- **Backlog risk:** count of open critical findings, open age, and overdue exceptions; segmented by exploitable environments.
- **Preventive effectiveness:** number of bugs covered by regression tests and bugs caught pre-deployment versus post-release.

Do not treat zero vulnerability count as definitive proof of safety. Conclusions must remain tied to the **scope, timing, configuration, data, and coverage** of each check.

## 7. Self-Check Scenarios

**Scenario A:** The repository has zero SQL injection alerts per SAST, yet an endpoint in staging responds abnormally to payloads. Can DAST results be ignored?

**No.** SAST may miss due to missing rules, complex data flows, or bugs in live components/configuration. Reproduce the response, check impact, cross-check the deployed version, and trace back to code/configuration.

**Scenario B:** SCA detects a dependency with a critical CVE, yet DAST shows no signs of exploitation. Can you conclude the CVE has no impact?

**Not yet.** DAST may not have reached the vulnerable route. Confirm version, exploitation conditions, usage level, and exposure; prioritize updates or mitigations based on real risk.

**Scenario C:** After deleting an API key from a config file and creating a new commit, secret scanning no longer alerts on the latest revision. Is the work done?

**Not yet.** The credential may still remain in repository history, clones, artifacts, or logs. Revoke/rotate the key, update consumers, and audit for suspicious access per operational procedures.

**Scenario D:** The team wants to be certain staff can only view orders belonging to their group. Is running automated DAST alone enough?

**No.** Design multi-identity scenarios and cross-group data, test server-side authorization, and potentially pentest sensitive flows. DAST performs well when configured with appropriate roles and scenarios.

## Takeaway

- **SAST** answers "what dangerous patterns or flows exist in code?"; **DAST** answers "what exploitable symptoms does the running system exhibit?".
- **SCA** manages risks from libraries/dependencies; **secret scanning** finds exposed credentials and typically triggers key revocation.
- **Pentesting** tests attack objectives and business flows within authorized scope, combining tools with human tester reasoning.
- Select checks by **target risk, observable subject, and deployment phase**; run repeatable scans in CI/CD while maintaining manual verification and regression testing for critical findings.
