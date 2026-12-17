# Preparing a Test Project and Selecting an Appropriate Semgrep Ruleset

## 1. Why Prepare a Test Project Before Choosing a Ruleset?

In a DevSecOps workflow, running a `semgrep scan` command and receiving dozens of alerts is not enough to prove the quality of a SAST check. A ruleset might not support the service's primary language, only look for style issues, miss critical code paths, or produce so many false alerts that the development team gets used to ignoring them. Conversely, a result of **0 findings** can stem from the tool failing to scan the source directory, misconfigured rules, or a failed scan.

The solution is to build a **controlled test project** containing a few intentionally unsafe cases and a few safe cases on the same topic; then select an appropriate ruleset and prove it detects exactly what it was designed to detect. This is how you evaluate **detection capability, accuracy, coverage scope, and operational cost** before putting rules into CI/CD.

This lesson belongs to the **SAST with Semgrep** chapter of the `DEVSECOPS_SAST_DAST` module. The module's goal is to distinguish static security analysis **SAST** from dynamic testing **DAST**, know how to select techniques for finding vulnerabilities in source code and running applications, practice reading/verifying alerts, handle false positives, and integrate **Semgrep, CodeQL, and OWASP ZAP** into the development lifecycle.

The examples use **Java/Spring Boot** from a hypothetical learning platform; data, class names, accounts, and endpoints are all meant for a test environment. The lesson also shows how to expand rule selection when a repository contains JavaScript/TypeScript, YAML, Dockerfiles, or other languages.

### Learning Outcomes

After this lesson, learners can:

1. Define the objective, scope, environment, and verification scenario set for a SAST test project.
2. Prepare **positive (containing the pattern to detect)** and **negative (must not be flagged by the rule)** code samples without exploiting real systems.
3. Install and verify the Semgrep version per an approved toolchain; distinguish Registry configurations from local rulesets.
4. Select rules by language, framework, vulnerability class, data source, sink, exposure level, and product policy.
5. Read Semgrep output and verify findings via code review and appropriate tests; separate false positives and false negatives from coverage gaps.
6. Test a custom Semgrep rule using `ruleid` and `ok` markers, understanding the limits of pattern matching and taint analysis.
7. Design a baseline, quality gate thresholds, runner permissions, and transparent CI/CD reporting.
8. Know when to add CodeQL for complex flow analysis or ZAP to confirm HTTP behavior.

## 2. What Semgrep Is, What It Detects, and What It Cannot Prove Alone

**Semgrep** is a static code analysis tool that uses rules to find syntactic and structural patterns—and in certain modes, potentially risky dataflow paths. A rule typically specifies the applicable language(s), matching pattern or analysis mode, message, and finding severity.

| Tool/Method | Best suited for | Does not prove on its own |
| --- | --- | --- |
| **Semgrep SAST** | Risky code/config patterns; fast PR review; internal rules; some taint flows depending on engine/rule | That the production code path is actually reachable and every authz/business condition fails |
| **CodeQL SAST** | Code analysis queries and cross-function/cross-class dataflows within modeled scope/queries | Proxies, network behavior, runtime profiles, business context outside the model |
| **OWASP ZAP DAST** | HTTP responses, sessions, headers, and certain flaws on a running application | That every endpoint/role/state was exercised or every sink in source was checked |
| **Unit/integration tests** | Business behavior, HTTP statuses, and postconditions using intentional fixtures | All possible inputs and production configurations |
| **Code review** | Policy, trust boundaries, impact, false positives | Replacing repeatable CI checks completely |

Semgrep **sees source code** without needing to send payloads that manipulate real data. However, code may be refactored, rules may not support custom frameworks, and configurations differ between test and production environments. Therefore, a **finding is a signal for triage**, while concluding a vulnerability exists depends on the code path, untrusted data, existing controls, scope, and evidence.

### 2.1. SAST Is Not Comprehensive SCA or Secret Scanning

- **SAST** looks for suspicious code behaviors/patterns, such as SQL string concatenation or unsafe API calls.
- **SCA** matches dependency versions against advisories/CVEs; Semgrep SAST alone does not replace an SBOM or dependency-graph analysis.
- **Secret scanning** looks for exposed authentication material in code, history, or artifacts; rules may detect secret-like strings, but cannot prove whether a credential is still active or revoked.
- **IaC/container scanning** evaluates misconfigurations and images/dependencies with appropriate tools/rules; never assume Java Semgrep rules will read and inspect every Dockerfile, Kubernetes manifest, or cloud IAM policy.

In `DEVSECOPS_SAST_DAST`, choosing the right tool is part of the lesson: **do not force a Semgrep rule to take on risks that only runtime tests or SCA can adequately observe**.

### 2.2. Engineering Goals and Learning Goals Differ

In a learning project, you can intentionally craft a code pattern for Semgrep to detect. However, intentionally insecure code must never become a public application; test fixtures run only in isolated environments. When applying a real ruleset to a product, measure **accuracy and coverage on the actual codebase**, not just on an example engineered to trigger the rule.

## 3. Designing a Safe and Reproducible Test Lab

### 3.1. Suggested Test Scope

Suppose the training repository is named `learning-security-lab`, consisting of a small Spring Boot API:

- An endpoint to search submissions by title to illustrate SQL queries.
- An endpoint to read a submission by ID to distinguish code-pattern flaws from authorization-logic flaws.
- An endpoint returning HTML content to discuss output encoding.
- Configuration files for a hypothetical development profile and a staging profile.
- A Semgrep rule test suite and small Java fixtures containing no real credentials.

This is an **illustrative structure for the lesson**, not an instruction to create files outside the current task scope:

```text
learning-security-lab/
├── README.md
├── pom.xml
├── src/
│   ├── main/java/example/learning/
│   │   ├── SubmissionController.java
│   │   ├── SubmissionService.java
│   │   └── SubmissionRepository.java
│   ├── main/resources/
│   │   ├── application.yml
│   │   └── application-staging.yml
│   └── test/java/example/learning/
│       └── SubmissionSecurityTest.java
├── rules/
│   ├── java-jdbc-string-concat-review.yml
│   └── java-jdbc-string-concat-review.java
├── reports/                  # Test run outputs; do not commit secrets
└── .semgrepignore             # Only when needed and reviewed
```

Not every Semgrep project needs Maven or Spring. For a Node.js project, pick JS/TS fixtures and rules covering JavaScript sinks; for IaC, use YAML/Terraform files with corresponding configurations. **The test project must mirror the technology surface you need to protect**.

### 3.2. Isolation Conditions

| Component | Lab choice | Must not do |
| --- | --- | --- |
| Repository | Test repo or dedicated learning branch | Add intentionally vulnerable code to production deploy branches |
| Data | **Synthetic** students, submissions, and tokens | Use real accounts or PII |
| Database | H2/PostgreSQL test instance with fixtures | Connect to a production DB |
| Runner | Local VM/container or CI runner with no secrets | Give cloud deploy tokens to PR code |
| Network | Offline or restricted access for approved tools/rules | Expose an intentionally vulnerable app to the Internet |
| Output | Sanitized local reports | Paste raw code/tokens into public issues |
| Tools | Explicit Semgrep version and trusted rule source | Run unknown scripts or auto-downloaded configs from PRs |

The lab's purpose is to measure **scanning capability and triage**, not to perform exploitation. Tests can use strings with single quotes or harmless HTML to check semantics without needing harmful payloads.

### 3.3. Lab Preflight

Before running a scanner on an authorized repository:

1. Identify the project owner, test scope, and branch/commit to scan.
2. Record the **actual languages**, JDK/build tool versions, Spring Boot version, and built modules.
3. Verify no sensitive data/secrets enter public outputs; if found, handle per incident policy.
4. Choose an organization-approved toolchain and a Semgrep CLI build compatible with the OS/runner.
5. Retain the CLI version, ruleset source, rule IDs, and timestamp in reports.
6. Ensure test fixtures are not deployed; if stored in the repo, segregate them clearly under `src/test`.
7. Define success criteria: which rules must match, which patterns must stay silent, and false-positive limits.
8. Agree on status labels: `scan completed`, `finding confirmed`, `coverage incomplete`, `not applicable`.

## 4. Choosing a Minimal Java/Spring Simulation

### 4.1. Dependencies Actually Needed

To illustrate Controller–Service–Repository and JDBC queries:

- Group-approved Java/JDK (for example, Java 21 in a compatible lab).
- Spring Boot Web for `@RestController`.
- Spring JDBC for `JdbcTemplate`.
- Test framework (JUnit 5, Spring Boot Test, and Spring Security Test if checking authorization).
- Local test database or testcontainer **if running integration tests**.

Running **Semgrep on source files** alone does not require starting a database or web server. However, proving that an alert actually affects runtime behavior requires integration tests or an appropriate DAST environment.

Do not pick dependency versions merely to match a vulnerability demo found online. Use project-approved Java/Spring versions and build isolated fixtures; do not run a lab on libraries containing CVEs reachable from production.

### 4.2. Synthetic Data Model

| Record | Owner | Title | Purpose |
| --- | --- | --- | --- |
| 101 | studentA | Algebra | Normal positive search |
| 102 | studentB | O'Reilly Notes | Test single quote handled as data |
| 103 | studentB | Geometry | Test proper owner/tenant scope |

No real student data is present. IDs are simulated data, not IDs accessible in any live system.

### 4.3. Data Path to Review

```mermaid
flowchart LR
    A["HTTP request<br/>keyword, authenticated actor"] --> B["Controller<br/>bind input"]
    B --> C["Service<br/>authorization + validation"]
    C --> D["Repository/JdbcTemplate<br/>SQL query sink"]
    D --> E["Test database<br/>student fixture"]
    D --> F["Response DTO<br/>public contract"]
    G["Semgrep static scan"] -.-> B
    G -.-> C
    G -.-> D
    H["API/integration test"] -.-> A
    I["CodeQL flow review"] -.-> D
```

Semgrep focuses on structural indicators across **Controller, Service, and Repository**, while integration tests verify authorization, parameter binding, and returned values. Placing the scanner accurately on the dataflow map prevents learners from confusing **pattern detection** with **exploit proof**.

## 5. Flaw Pattern 1: Java JDBC SQL String Concatenation

### 5.1. Intentionally Insecure Snippet

The following example is **for learning the pattern only**, never for deployment:

```java
@Repository
class SubmissionSearchRepository {
    private final JdbcTemplate jdbc;
    private final RowMapper<SubmissionView> mapper;

    SubmissionSearchRepository(
            JdbcTemplate jdbc,
            RowMapper<SubmissionView> mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    // VULNERABLE DEMO: keyword from request is concatenated into SQL.
    List<SubmissionView> searchUnsafe(String owner, String keyword) {
        String sql = "SELECT id, title, owner_username " +
            "FROM submissions WHERE owner_username = ? " +
            "AND title LIKE '%" + keyword + "%'";
        return jdbc.query(sql, mapper, owner);
    }
}
```

The `owner` parameter is bound, yet `keyword` is still inserted into **SQL structure** via string concatenation. A suitable Semgrep rule can spot this construct. Actual risk still depends on whether callers pass untrusted data into `keyword` and whether the path is reachable at runtime. During triage, trace source→sink rather than relying on the method name `searchUnsafe`.

You do not need dangerous exploit inputs to see why string concatenation is wrong. SQL containing special syntax is interpreted differently by the parser than a **bound value**. This is a data/structure boundary issue, not just about "weird" characters.

### 5.2. Fixing with Parameter Binding

```java
@Repository
class SubmissionSearchRepository {
    private final JdbcTemplate jdbc;
    private final RowMapper<SubmissionView> mapper;

    // Constructor omitted in example.
    List<SubmissionView> searchSafe(String owner, String keyword) {
        String sql = """
            SELECT id, title, owner_username
            FROM submissions
            WHERE owner_username = ?
              AND title LIKE ?
            """;
        return jdbc.query(
            sql,
            mapper,
            owner,
            "%" + keyword + "%"
        );
    }
}
```

For **literal** string search requirements, wildcard characters `%` and `_` must be escaped according to the SQL dialect and application search rules; binding a placeholder only solves input being parsed as **SQL syntax**, and does not automatically define fuzzy-search semantics. `owner` must also come from the authenticated principal, never accepted arbitrarily from a query parameter for authorization.

### 5.3. Test That Verifies Both Security and Functionality

```java
@Test
void quotedTitleIsTreatedAsData() {
    // Test fixture: record 102 belongs to studentB.
    List<SubmissionView> forB =
        repository.searchSafe("studentB", "O'Reilly Notes");
    List<SubmissionView> forA =
        repository.searchSafe("studentA", "O'Reilly Notes");

    assertThat(forB).extracting(SubmissionView::id)
        .containsExactly(102L);
    assertThat(forA).isEmpty();
}
```

**This is an illustrative integration test**, requiring a real database fixture, imports, and setup. If the vulnerable version throws an exception on a single quote, testing the flawed version may demonstrate the issue; on the fixed version, it must return the exact right data. Tests do not replace reviewing the input path through the Controller or checking user authorization.

### 5.4. Ruleset Objective for the Example

A simple pattern rule can catch **string concatenation inside an SQL argument**. However, other styles—such as building queries in helpers, via `StringBuilder`, or ORM native queries—may require different rules or taint analysis. That is why, before adopting a pack application-wide, you must identify the **code paths, languages, and sinks actually present**.

## 6. Flaw Pattern 2: Object Authorization Cannot Be Checked by a Single Pattern

### 6.1. Read-by-ID Endpoint

```java
@GetMapping("/api/submissions/{id}")
SubmissionView get(@PathVariable Long id, Authentication auth) {
    return service.getSubmission(id, auth.getName());
}

// Service example lacking sufficient permission constraints:
SubmissionView getSubmission(Long id, String actor) {
    return repository.findById(id)
        .map(SubmissionView::from)
        .orElseThrow(() ->
            new ResponseStatusException(HttpStatus.NOT_FOUND));
}
```

A coarse rule matching `findById` can warn "review authorization." **You cannot conclude this is always BOLA**: some resources are public, some services enforce policy earlier, or decorators apply authorization checks. Conversely, a service using `findByIdAndTenantId` can still be flawed if the tenant ID comes directly from the client.

### 6.2. Tests Semgrep Cannot Replace on Its Own

| Scenario | Fixture | Expected |
| --- | --- | --- |
| Student A views A's submission | A owns submission A, object exists | Allow |
| Student A views B's submission | B owns submission B, object exists | Deny; do not leak B's data |
| Student B views B's submission | B owns submission B | Allow |
| Guest views submission B | Unauthenticated | Deny per authn policy |
| Teacher in the right class | Valid teacher–course–submission relationship | Per approved policy |
| Teacher in another class/tenant | No valid relationship | Deny |

For **BOLA/IDOR**, API/integration tests across two accounts and accurate data ownership are stronger evidence than a generic pattern matcher. Semgrep can help locate places needing review; CodeQL/custom analysis can trace data; ZAP can record HTTP behavior within an authenticated scope. **Choosing an appropriate ruleset does not mean trying to automate all authorization with one rule**.

## 7. Flaw Pattern 3: HTML Output and Diagnostic Information

### 7.1. HTML Response Example with User Input

```java
@GetMapping(value = "/hello", produces = MediaType.TEXT_HTML_VALUE)
String hello(@RequestParam String displayName) {
    // UNSAFE DEMO when data can contain HTML.
    return "<h1>Hello, " + displayName + "</h1>";
}
```

If untrusted data enters an HTML text context, it requires **context-appropriate output encoding** or a template engine with properly configured escaping. A pattern rule can look for string concatenation into HTML responses, yet banning all string concatenation is not a universal fix. Rich text, URLs, attributes, and JavaScript contexts each require different handling.

Cross-check on the browser side with a harmless fixture `<strong>Student</strong>`: if the screen is supposed to render plain text, it must not create a `strong` HTML element. Semgrep only gives a source/sink signal; browser/DAST tests verify how the DOM renders at runtime.

### 7.2. Exposed Stack Trace / Exception Details Example

```java
@ExceptionHandler(Exception.class)
ResponseEntity<Map<String, String>> unsafe(Exception ex) {
    return ResponseEntity.status(500).body(Map.of(
        "exception", ex.getClass().getName(),
        "message", ex.getMessage()
    ));
}
```

You can create a review rule for `ex.getMessage()` sent into an HTTP response. Yet `getMessage()` may also be legitimately used in protected internal logs or on normalized business exceptions. **Do not mark every `getMessage()` as a confirmed vulnerability**; inspect the sink and trust boundary.

### 7.3. Why Have Multiple Fixtures?

A useful ruleset for a Java/Spring project may need checks for SQL injection, XSS, diagnostic exposure, and certain security configurations. However:

- An **SQL injection rule** will not catch IDOR just because it sits in the same Controller.
- An **XSS rule** usually cannot measure CSP/headers added by a reverse proxy.
- An **exception rule** may miss handlers from other libraries or an API gateway.
- A **hardcoded secret rule** does not prove a credential is live or exploitable.

Therefore, build a **risk → evidence → technique matrix** first, and select packs accordingly rather than starting from popular pack names.

## 8. Preparing Semgrep CLI and Verifying the Tool

### 8.1. Choosing an Execution Method by Environment

Common options:

| Execution method | When appropriate | What to verify |
| --- | --- | --- |
| CLI installed in a dedicated Python/tool environment | Local lab, fast rule testing | Python/OS versions, isolated environment |
| `pipx` or approved package manager | Developer workstations | Package source, version, updates |
| Approved Semgrep container/image | CI with fixed environments | Image digest, no mounted secrets/host socket |
| Org-managed GitHub Action/integration | PR scanning, centralized reporting | Permissions, config source, version, policy gate |
| Semgrep platform/managed service | Centralized policy or dashboards | Authorization to send code/metadata, privacy, plan/license features |

You do not have to use the exact same method everywhere. What matters more is **knowing the actual engine version, rule version, and scope**. A freshly installed CLI on a laptop and an older image in CI can yield different results.

### 8.2. Example Local Lab Installation

If the environment has `pipx` and policy permits fetching packages:

```bash
pipx install semgrep
semgrep --version
semgrep scan --help
```

For organizational pipelines, **pin a specific approved tool version**, verify the distribution source, and set a regular update cadence. Unpinned commands here are only to show initial lab setup steps, **not a production supply-chain configuration**.

If using a container:

```text
1. Select a Semgrep image from an organization-approved registry.
2. Pin the image by digest rather than a mutable tag.
3. Mount only the target source directory with minimal permissions needed.
4. Never mount SSH keys, kubeconfig, Docker socket, or cloud secrets.
5. Run as an unprivileged user where runtime supports it.
6. Set CPU/RAM/network/timeout limits and record the scanner version.
```

Never put a `docker run --privileged` command in a PR scan pipeline just for Semgrep to read source. Across Windows, macOS, and Linux, installation/operation steps differ; follow the installation guide for the **Semgrep version your organization uses**, rather than copying commands from an old version.

### 8.3. Tool and Scan-Path Preflight

```bash
semgrep --version
semgrep scan --help
```

Before moving into CI, verify:

- The CLI runs cleanly and reports its version.
- The planned ruleset loads/parses; rule IDs match policy.
- The target directory contains `.java` files recognized by the scanner.
- No exclude/include configuration omits `src/main/java`.
- Output paths do not overwrite application files or contain secrets.
- External rule sources are permitted, cached, and properly versioned.
- If the runner is offline, use a **local pre-staged ruleset**; do not rely on the online Registry.

### 8.4. First Local Test Scan

With a reviewed ruleset file inside the lab repository:

```bash
semgrep scan --config rules/ src/main/java
```

This command illustrates a project with matching paths. If no local ruleset exists yet, prepare it first; do not assume `rules/` is automatically a complete pack. The steps here **are not executed against user repositories during lesson authoring**, but serve as instructions for learners to try in an authorized lab.

## 9. Ruleset Sources: Registry, Auto Config, and Custom Rules

### 9.1. Three Main Approaches

| Config source | Example | Pros | Risks / limitations |
| --- | --- | --- | --- |
| **Semgrep Registry/curated pack** | `p/default` or approved pack | Fast start, ready-made rules | Packs change over time; don't fit every framework |
| **Auto config** | `--config auto` when supported by CLI | Suggests rules per project | Selection/coverage can shift; must trace version provenance |
| **Local YAML rules** | `--config rules/` | Full content control, easy fixtures | Easy to miss variants or create FPs if rules are naive |
| **Combining multiple configs** | Multiple `--config` flags per CLI version | Covers multiple categories | Overlapping duplicate rules, harder triage, slower |

Common exploratory command syntax:

```bash
# Registry baseline currently supported by Semgrep.
semgrep scan --config p/default .

# Auto-select config for repository (when connected/appropriate).
semgrep scan --config auto .

# Evaluate internal ruleset from a local directory.
semgrep scan --config rules/ .
```

**Note:** Registry aliases, pack contents, and network/permission availability can vary by version, plan tier, or organizational policy. Never treat `p/default` as a frozen list of audited rules across all time. When enforcing a quality gate, record the **rule IDs, ruleset version/hash, and engine version** actually used.

### 9.2. What Makes a Ruleset Trustworthy?

A **trustworthy** ruleset has at least:

1. **Clear provenance:** author, repository, managing organization.
2. **Pinned version for reproducibility:** approved commit, release tag, or digest.
3. **Supported languages and stack:** Java vs. JavaScript, Spring MVC vs. Spring WebFlux, actual SQL library.
4. **Useful metadata:** stable rule ID, message, severity, category/CWE where applicable.
5. **Positive/negative tests:** detects target patterns without over-alerting on valid code.
6. **Change review:** new rules, removed rules, severity changes, and suppressions follow policy.
7. **Safe CI permissions:** unreviewed PRs cannot alter mandatory ruleset sources to turn the pipeline green.

If a ruleset comes from an external URL or service, also verify what **source/metadata transmission** the organization allows and check supply-chain update controls. Never download and run arbitrary configs/plugins with runner secrets exposed.

### 9.3. Is Semgrep's Severity the Final Risk Level?

No. A rule carrying `WARNING` or `ERROR` reflects concern per **the rule's definition**. Remediation decisions must examine:

- Are source and sink actually connected?
- Is there appropriate validation, sanitization, parameterization, or authorization?
- Is the code path reachable in the artifact/environment?
- Is the data sensitive, Internet-facing, or cross-tenant?
- Are patches or compensating controls in place?
- Is the finding confirmed or merely a review candidate?

A finding warning of **possible SQL injection** in dead code may be prioritized differently from a verified BOLA on a production API, regardless of scanner labels. Conversely, never downgrade a real secret just because a rule marks it low.

## 10. Selecting a Ruleset by Risk, Language, and Framework

### 10.1. Asset and Language Inventory Before Picking Packs

First identify:

| Code source | Actually running software | Rule families to evaluate |
| --- | --- | --- |
| `src/main/java` | Spring MVC/Service/JDBC/JPA | Injection, output, unsafe APIs, sensitive data flows |
| `src/main/resources/*.yml` | Spring config profiles | Debug/error exposure, management endpoint exposure, secrets/config |
| `web/src/**/*.ts` or `.tsx` | React/Vue/Angular frontend | DOM sinks, unsafe HTML rendering, client-side auth misuse |
| `scripts/*.sh` | Build/deploy shell | Command construction, unsafe shell flags, secret exposure |
| Dockerfile | Container build | Privileges, base images, exposed services, risky config |
| Kubernetes/Terraform | Infrastructure and IAM | Dangerous exposure/permissions, network/storage config |
| Dependency manifests | Package versions | Requires SCA/SBOM outside SAST to evaluate CVEs |

Do not run `p/java` on `.ts` files and conclude the frontend was scanned safely. For polyglot repositories, select **appropriate shared rulesets and per-language/module packs**, then measure overlap and coverage.

### 10.2. Risk Matrix for the Learning Platform

| Risk | Affected asset | Check priority | What SAST can do | What must be added |
| --- | --- | --- | --- | --- |
| SQL injection | Grade, submission data | High if HTTP input reaches DB sink | Find SQL string concatenation, source→sink taint | Repository tests and CodeQL for complex flows |
| BOLA/IDOR | Student profiles, submissions | High | Flag data access lacking scoping cues; code review | A/B API tests within and across tenants |
| Unsafe HTML/XSS | Learning content pages | High depending on exposure | Find HTML/DOM sinks, missing output encoding | Browser tests and ZAP |
| Hardcoded secrets | Cloud/DB/tokens | High if real credentials | Find literals with credential shapes | Secret scanning, verification, and revoke/rotate |
| Verbose errors | Config, internal paths | Depends on exposed details | Find exceptions returned in responses, config flags | HTTP error response tests and proxy checks |
| Path traversal | Uploads/downloads/exports | High if paths come from client | Find path joins from input and file sinks | Sandboxed file tests, symlink/path resolution |
| SSRF | URL fetches, webhooks, imports | High depending on network | Find URL inputs reaching HTTP client sinks | Egress/allowlist policy, integration tests |
| Unsafe deserialization | Serialized inputs | High depending on types/features | Find dangerous deserialization APIs | Review format/type allowlist and runtime scope |
| Weak crypto | Passwords/tokens/signatures | High if keys/algorithms insecure | Find suspicious APIs and constants | Policy review, key handling, and integration tests |
| CI workflow secrets | Registry/cloud deployment | High on untrusted PRs | Find risky workflow patterns/config | Review effective token/IAM/runner permissions |

**Not every row in this table has public Semgrep packs of equal quality.** Rulesets must be chosen from real rules with matching IDs, languages, and rule tests. For business-logic BOLA or off-source cloud IAM, never promise a SAST scan will "definitely catch it."

### 10.3. Candidate Rule Scoring Rubric

To compare packs/rules transparently during a pilot, score them clearly:

| Criterion | How to evaluate | Illustrative sample weight |
| --- | --- | ---: |
| Alignment with risk/threat model | Directly addresses critical assets and trust boundaries | 30% |
| Target detection capability | Passes positive fixtures, catches common variants | 25% |
| Alert quality | Low false positives on negatives and real code | 20% |
| Operability | Runtime speed, stability, resources, CI policy fit | 10% |
| Explainability/fixability | Message identifies source/sink, guidance, and clear owner | 10% |
| Governance/provenance | Versioning, review, license, and trusted source | 5% |

These are **illustrative weights**, not an official Semgrep formula. Never use a total score to justify a rule that **misses a high-risk path** if the organization set a hard requirement for that flaw class.

### 10.4. Rules for Selecting the First Set

1. Start with flaw classes that **fit the tech stack and carry high impact**.
2. Pick few enough rules that you can read every finding during the pilot.
3. Run rules against **positive and negative fixtures** before scanning the real codebase.
4. Measure false positives per rule and per real framework/API.
5. Create a baseline for legacy debt; isolate new/untriaged findings.
6. Promote to blocking gates only rules with quality evidence and clear policies.
7. Expand rules at the pace of triage/remediation capacity rather than turning on hundreds of rules at once.

A practical choice for the Java lab is trying **one JDBC query concatenation rule** first; once pattern limits are clear, expand to vetted taint/injection rules and relevant Spring config rules.

## 11. Piloting Rulesets: Comparing Against Identical Fixtures and Scope

### 11.1. Designing Three Evaluation Runs

| Run | Config | Goal | What to record |
| --- | --- | --- | --- |
| **A — Baseline** | Approved Registry pack | Observe initial Java/Spring coverage | Rule IDs, findings, runtime, version |
| **B — Focused** | Curated injection/config rule list | Cut noise aligned with risk | TP candidates, FP, FN fixtures |
| **C — Custom** | Local rule for internal APIs/libraries | Catch a specific anti-pattern | Rule tests, false positives, owner |

Run all three against **the exact same commit/fixtures** and toolchain. If each run changes commits, file sets, or engines, comparing rules becomes unreliable. Record config source, files scanned, and skipped items—not just alert counts.

### 11.2. Illustrative Comparison Matrix

Suppose the lab has four scenarios:

| Scenario | Learner-defined oracle | Pack A | Focused B | Custom C |
| --- | --- | --- | --- | --- |
| Direct JDBC SQL string concatenation | Must flag | Alert | Alert | Alert |
| Parameterized JDBC query | Must not flag as SQLi | None | None | None |
| BOLA missing owner check | Needs business test; scanner may only flag for review | None | None | Review candidate |
| Exception message returned in response | Needs disclosure review | Alert | Alert | None |

This table is **simulated to demonstrate comparison methodology**; it does not assert specific packs always emit those exact outputs. Learners must actually run against fixtures to record observed values. If a custom `findById` rule flags both safe and unsafe code, precision is low and it should not gate PRs.

### 11.3. Pilot Exit Criteria

You do not need "100% detection of every web vulnerability" to deliver value. A pilot succeeds when:

- At least one priority risk class is detected by rules on defined fixtures.
- Appropriate negative fixtures do not trigger false alerts that would block CI.
- The scanner runs reliably without skipping selected source modules.
- Outputs include rule ID, path, line, message, and commit.
- The team has a workflow for triage, fixing, false-positive review, and adding regressions.
- Risks outside rule capabilities are explicitly handed off to CodeQL/API/DAST or manual review.

## 12. Writing a Simple Custom Semgrep Rule for JDBC

### 12.1. Minimal Rule

Example `rules/java-jdbc-string-concat-review.yml`:

```yaml
rules:
  - id: java-jdbc-direct-string-concat-review
    languages: [java]
    severity: WARNING
    message: >-
      Review JDBC query/update whose SQL argument is built with
      direct string concatenation. Bind untrusted values as parameters.
    metadata:
      category: security
      technology: [java, spring, jdbc]
      confidence: LOW
    pattern-either:
      - pattern: $JDBC.query($LEFT + $RIGHT, ...)
      - pattern: $JDBC.update($LEFT + $RIGHT, ...)
```

This rule searches for **direct string concatenation** in the first argument of `query`/`update` calls matching Java syntax; it is strictly a **review hint** rule, unable to tell whether `$LEFT`/`$RIGHT` come from untrusted sources. `severity: WARNING` and `confidence: LOW` reflect that limitation rather than assessing final risk of every match. Re-test AST/pattern syntax with **the Semgrep version in use** before placing the rule into policy.

Never use this rule to "certify the absence of SQL injection." It can miss:

- Queries concatenated into a local variable before calling `jdbc.query(sql, ...)`.
- SQL built via `StringBuilder`, `String.format`, or helper methods.
- Other JDBC APIs, `Statement.executeQuery`, or ORM native queries.
- Data flowing across multiple methods or classes.
- SQL constructed in XML, stored procedures, or generated code.

Conversely, it may false-positive on **concatenating two constant strings** or fixed query shapes containing no external input. That is where taint analysis or code review is needed.

### 12.2. Positive/Negative Fixtures for the Rule

Example `rules/java-jdbc-string-concat-review.java`:

```java
class JdbcRuleFixtures {
    void candidate(
            JdbcTemplate jdbc,
            RowMapper<Object> mapper,
            String title) {
        // ruleid: java-jdbc-direct-string-concat-review
        jdbc.query(
            "SELECT * FROM submissions WHERE title = '" +
                title + "'",
            mapper
        );
    }

    void boundValue(
            JdbcTemplate jdbc,
            RowMapper<Object> mapper,
            String title) {
        // ok: java-jdbc-direct-string-concat-review
        jdbc.query(
            "SELECT * FROM submissions WHERE title = ?",
            mapper,
            title
        );
    }
}
```

This Java snippet is a **fixture for parser/rule matching**, not a standalone runnable Java program: imports, constructors, and DB setup are omitted. In Semgrep rule testing, the `ruleid` marker denotes an expected **finding** on the associated line, whereas `ok` denotes an expected **non-finding**. Marker placement and fixture format must follow the guide of the Semgrep version used for testing.

### 12.3. Running Rule Tests and Scans

```bash
# Check fixtures annotated with ruleid/ok inside rules/.
semgrep test --config rules/

# Run rules on lab code and save report.
semgrep scan --config rules/ \
  --json --output reports/semgrep-jdbc.json \
  src/main/java
```

These commands assume `reports/` exists and the CLI supports those flags. If `semgrep test` misses fixtures due to file naming or location, adjust the layout per your CLI version and verify tests were actually discovered—**never treat a test runner reporting "0 tests" as PASS**.

### 12.4. Why Can Rule Tests Pass Yet Still Have False Negatives?

If fixtures include only one concatenation style, both positive and negative tests may PASS while missing SQL constructed through helpers. When evaluating a rule, add **variant fixtures**, for example:

| Variant | Simple rule expectation | Meaning |
| --- | --- | --- |
| Direct concatenation inside `jdbc.query` | Should match | Intentional positive case |
| Assigning SQL to a variable then calling `query(sql)` | Easily missed | Negative coverage gap of the rule |
| Parameter binding `?` | Must not match | Safe coding practice |
| Concatenating fixed constants | May match erroneously | False-positive candidate |
| Data passing through helper/overload | May be missed | Needs dataflow/custom review |
| Native SQL in repository annotation | Doesn't match JDBC call shape | Different rule needed |

These are **design boundaries** of the rule, not user mistakes. A rule with an accurately scoped message earns more reviewer trust than one promising to "find all SQLi."

## 13. Semgrep Taint Analysis: When Sources, Sinks, and Sanitizers Matter

### 13.1. Core Idea

Pattern rules only ask "does code have shape X?". Taint rules ask "can data from an **untrusted source** flow to a **dangerous sink** without going through appropriate handling?". A model includes:

- **Source:** e.g., `request.getParameter(...)`, request body/headers, or file input, within the modeled framework scope.
- **Propagation:** variable assignments, return values, passing through functions.
- **Sink:** e.g., SQL execution, shell processes, unsafe HTML rendering.
- **Sanitizer/validation:** methods that neutralize or constrain risk *for that specific context*—calling any function named `sanitize` does not make it safe.

### 13.2. Flow Diagram

```mermaid
flowchart LR
    A["Source: HTTP keyword"] --> B["Controller: @RequestParam"]
    B --> C["Service: composeSearch"]
    C --> D{"Protected in context?"}
    D -->|"Concatenates input into SQL syntax"| E["Sink: JDBC query<br/>review SQL injection"]
    D -->|"Value bound via ?"| F["Parameterized query<br/>input stays data"]
    G["Semgrep taint rule"] -.-> A
    G -.-> E
    H["Integration test"] -.-> F
```

### 13.3. Taint Rule Skeleton for Study

```yaml
rules:
  - id: java-http-param-to-jdbc-review-demo
    languages: [java]
    severity: WARNING
    mode: taint
    message: >-
      Review whether HTTP parameter data reaches a JDBC SQL
      execution API as query text.
    pattern-sources:
      - pattern: $REQ.getParameter(...)
    pattern-sinks:
      - pattern: $JDBC.query($SQL, ...)
```

**Important warning:** this skeleton is insufficient as a production SQLi gate. It does not model all Spring `@RequestParam` / `@RequestBody` inputs, service helpers, query builders, JDBC overloads, or **safe parameter-binding positions**. Treating all inputs touching `jdbc.query` as sinks can cause false positives on parameterized queries. Consult the taint documentation of your **specific engine/version**, write representative positive/negative fixtures, and constrain real sinks before treating it as a production rule.

Never write generic sanitizers like "input after `trim()` is clean"; stripping whitespace does not make SQL safe. For SQL injection, **parameter binding** is the critical boundary. For HTML, output encoding must match the **context**; for file paths, canonicalization/sandbox checks; for SSRF, allowlist/egress controls.

### 13.4. Intraprocedural, Interprocedural, and Interfile Limits

Support for **intraprocedural, interprocedural, or interfile** taint tracking, as well as framework modeling, varies by Semgrep mode, engine, and license. Never guarantee that a given CLI/ruleset tracks every Controller→Service→Repository path. For complex flows:

1. Check capabilities of your deployed Semgrep version.
2. Test fixtures crossing one or more functions and modules.
3. Inspect the actual path/trace emitted by the scanner.
4. Supplement with CodeQL queries or integration tests if Semgrep lacks coverage.
5. Record a coverage gap instead of claiming `0 findings` means safe code.

## 14. Verifying a Ruleset: Good Rules Need Positives, Negatives, and Variants

### 14.1. Rule Test Matrix

| ID | Input fixture | Target rule expectation | Check |
| --- | --- | --- | --- |
| RULE-01 | JDBC query concatenating `keyword` variable | **Match** | Rule catches basic anti-pattern |
| RULE-02 | JDBC query with placeholder + bound args | **No match** | Does not block parameterized code |
| RULE-03 | String concatenation of constants only | Should stay silent once refined | Evaluate FP before gating |
| RULE-04 | Query built in a helper | Document potential miss | Evaluate coverage |
| RULE-05 | SQL via `Statement.executeQuery` | Requires matching rule to expect match | Do not infer coverage from JDBC rule |
| RULE-06 | `findById` with Service authorization | Do not auto-mark confirmed BOLA | Rule review and behavioral test |
| RULE-07 | Missing authz; Student A reads B's resource | **API test FAILS** | BOLA does not depend on Semgrep pattern |
| RULE-08 | Exception message logged internally, masked | Do not auto-mark confirmed disclosure | Inspect sink |
| RULE-09 | Controller returns raw exception in JSON | Must detect/review | Information disclosure |
| RULE-10 | Scanned wrong project/module lacking Java files | **Scan coverage incomplete** | Never call it no findings |
| RULE-11 | Rule YAML parse error | **Tool/config error** | Never treat empty results as PASS |
| RULE-12 | Mandatory rule modified/deleted by PR | **Policy integrity violation/gap** | Use protected ruleset |

### 14.2. What Is a Rule True Positive?

A rule can **accurately match a pattern** while the vulnerability finding itself is **not applicable**. For example:

- The rule flags string concatenation in SQL, yet both sides are constants.
- The rule flags `getMessage()`, yet it appears only in tests or internal logs.
- The rule flags `findById`, yet proper authorization runs in the Service layer.

In rule evaluation, distinguish a **syntactically accurate pattern match** from a **verified security finding**. If a rule is designed purely as a "review hint," a match may be a true positive of the *pattern detector* without being a confirmed vulnerability.

### 14.3. Rule Tuning Workflow

1. Record the finding and match location on the exact commit.
2. Inspect AST/language structure, source, and sink.
3. Define positives that must match and negatives that must not.
4. Add fixtures for discovered false positives or false negatives.
5. Narrowly adjust the rule/pattern rather than suppressing the whole repo.
6. Re-run `semgrep test` and scan against the same baseline.
7. Review diffs in finding IDs, runtime, and coverage.
8. Require peer review before moving a rule into a blocking quality gate.

If editing a rule makes a finding vanish, verify whether the real code **was fixed** or only the detector changed. Never cite a drop in finding counts as proof that a security patch took effect.

## 15. Reading Semgrep Output and Triaging Findings

### 15.1. Information to Extract from a Finding

When Semgrep matches a rule, structured reports typically provide fields for **rule ID, code location, message, and severity**, plus metadata, fingerprints, or traces depending on format/version. Never rely on a single field. A triage-ready finding should capture:

| Triage field | Meaning |
| --- | --- |
| `finding_id` or fingerprint | Track a finding across scans without resetting history |
| `rule_id`, ruleset source/version | Know precisely which logic triggered the alert |
| `path`, `start_line`, `end_line` | Locate where to inspect code |
| `commit_sha`, `scan_id` | Tie to the exact scanned code revision |
| `language`, `framework` | Map the rule against real APIs |
| `scanner_severity` | Rule signal, not the final risk tier |
| `source`, `sink`, `data_flow` if present | Help assess exploit preconditions |
| `reachability`, `authorization_context` | Does the code run under untrusted privileges? |
| `classification` | Confirmed, suspected, FP, N/A, or needs investigation |
| `remediation_owner`, `due_date` | Assigned fixer and SLA deadline |
| `verification` | Unit/integration/DAST or code review confirming fix |

Output saying only "SQL injection!" without route/source/commit can be a **starting point**, but is insufficient to close or block a release under high-risk policy.

### 15.2. Example JSON Report After a Scan

Command for a test environment with a prepared reports directory:

```bash
semgrep scan \
  --config rules/java-jdbc-string-concat-review.yml \
  --json \
  --output reports/semgrep-result.json \
  src/main/java
```

**Never copy entire raw reports into public chats/tickets.** Code snippets can accidentally contain access tokens, private URLs, or sensitive data. Triage systems should extract needed fields and apply redaction when storing or sharing.

Example of a **team-designed normalized record**, not asserting exact native Semgrep schema:

```yaml
finding_id: "SG-LAB-001"
tool: "Semgrep"
tool_version: "record-actual-cli-version"
rule_id: "java-jdbc-direct-string-concat-review"
ruleset_revision: "reviewed-rule-revision"
source:
  project: "learning-security-lab"
  commit: "fixture-commit-under-test"
  path: "src/main/java/example/learning/SubmissionSearchRepository.java"
  method: "searchUnsafe"
classification:
  scanner_severity: "WARNING"
  confidence: "candidate_review"
  security_status: "needs_investigation"
analysis:
  potential_source: "HTTP keyword"
  potential_sink: "JdbcTemplate.query"
  runtime_reachability: "not_yet_verified"
owner: "lab-backend-reviewer"
next_step: "Verify source-to-sink; compare bound-query regression test"
evidence_ref: "redacted-lab-report"
```

Do not set `security_status: confirmed` automatically on every rule match. Triage is **verifying actual risk**, not just reformatting alerts.

### 15.3. 8-Step Triage Process

1. **Check scan health:** did the command finish, which config, how many files, any parse/scope errors?
2. **Check scope:** does the file belong to `src/main`/runtime artifacts or only test fixtures/docs?
3. **Read surrounding code:** which variables come from clients; are helpers, sanitizers, or policies applied?
4. **Trace source→sink:** verify untrusted data can actually reach the sensitive API.
5. **Inspect controls:** parameter binding, authorization, allowlists, safe APIs, output encoding.
6. **Assess runtime impact:** actor, route, tenant, network, data, and postconditions.
7. **Classify:** `confirmed`, `suspected`, `false_positive`, `not_applicable`, `duplicate`, or `coverage_gap`.
8. **Act:** fix/test, improve the rule, add another scanner/test, or file an authorized, time-bound exception.

### 15.4. Distinguishing Finding Status from Tool Status

| Observation | Reasonable status | Must not conclude |
| --- | --- | --- |
| Rule matches concatenation, source unverified | `suspected` | "Definitely SQLi" |
| Taint flow from HTTP input to SQL string execution verified by test | `confirmed` with evidence | Just suppress to keep CI green |
| Rule matches two constants with no external input, verified by reviewer | `false_positive` for risk claim | "Scanner is useless everywhere" |
| Semgrep skips a Java module due to exclude | `coverage_gap` | "Module has no vulnerabilities" |
| Rule config parse error | `tool_error` | "0 findings" |
| ZAP hits 302 login and never reaches API | `DAST auth coverage gap` | "Semgrep FP because ZAP got 0 alerts" |
| Dependency has runtime CVE | Needs SCA/advisory assessment | "SAST already handled CVEs" |

## 16. Measuring Rule Quality with Positives, Negatives, Precision, and Recall

### 16.1. Sample Set with Independent Ground Truth

To evaluate a candidate rule, prepare fixtures with **ground truth defined upfront by reviewers**, never using scanner output as ground truth:

- 10 cases exhibiting risky behavior/patterns that must be detected within rule scope.
- 10 safe cases that must not be flagged.
- Variants split across coding styles, APIs, frameworks, and locations.
- A holdout subset kept unseen while the rule author tunes, to avoid overfitting.

Hypothetical evaluation outcome:

| Actual state of fixture | Rule alerts | Rule silent | Total |
| --- | ---: | ---: | ---: |
| Has target risk pattern | TP = 8 | FN = 2 | 10 |
| Lacks risk pattern | FP = 3 | TN = 7 | 10 |
| **Total** | **11** | **9** | **20** |

**These are simulated figures, not a benchmark of any real Semgrep ruleset.**

### 16.2. Formulas

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

\[
\mathrm{FalsePositiveRate}=\frac{FP}{FP+TN}
\]

With the hypothetical data:

```text
Precision = 8 / (8 + 3) = 72.7%
Recall    = 8 / (8 + 2) = 80.0%
FPR       = 3 / (3 + 7) = 30.0%
```

**Precision** answers: among alerts raised by the rule, how many match ground truth? **Recall** answers: among target cases present, how many did the rule catch? **False-positive rate** answers: how many safe samples were flagged erroneously?

You cannot calculate recall from a repository scan when **total true vulnerabilities are unknown**. Triaging only alerts emitted by the tool leaves FNs unobserved. Fixtures, manual sampling, code review, or other techniques are required to estimate coverage.

### 16.3. Measuring on Real Codebases Differs from Fixtures

A rule with 95% precision on 20 small samples can still false-alert hundreds of times on a repository using a custom API. When piloting on real code, track:

| Metric | Use | Pitfall |
| --- | --- | --- |
| Findings/rule/module | Spot noisy rules | More findings ≠ more vulnerabilities |
| Confirmed finding rate | Estimate triage yield | Skewed by which samples were reviewed |
| FPs in review cohort | Improve rule specificity | Don't erase history when suppressing |
| FNs on known positive fixtures | Measure missed patterns | Fixtures don't cover every code path |
| Scan duration and resources | Fit rules within CI budget | Shrinking scope speeds runs but loses coverage |
| Source coverage | Files/modules/languages scanned | "0 alerts" from un-scanned code stays 0 |
| Finding overlap | Link Semgrep/CodeQL sharing root cause | Don't merge two independent root causes |
| Triage time per alert | Team usefulness | Don't value fewer alerts over real risk |

### 16.4. Do Not Optimize by Silencing Rules

A flawed workflow:

1. Run a new pack and see 200 findings.
2. Mark all of them `ignore` so CI turns green.
3. Announce "0 security issues after remediation."

No patches or verification happened. The right workflow:

- Group by **asset, risk, source, and sink**.
- Verify a representative cohort.
- Separate confirmed findings from review patterns and FPs.
- Tune rules with negative fixtures to cut noise.
- Assign owners/plans/expiries to valid suppressions.
- Track legacy debt, prioritize new defects, and never reset deadlines.

The goal is not **the fewest alerts**, but **sufficiently trustworthy signal to reduce risk**.

## 17. Controlling Scan Scope and Resource Limits

### 17.1. Do Not Scan the Wrong Directories

A Java repository may contain:

- `src/main/java`: production application code.
- `src/test/java`: unit/integration tests; may contain intentionally vulnerable fixtures.
- `target`/`build`: compiled outputs, generated files.
- `node_modules`, `vendor`, or copied dependency sources.
- `docs` and tutorial snippets not executed at runtime.
- Other server modules, frontends, or infrastructure configs.

Do not assign every file the same risk level and owner. In a lab, scan **production candidate source** and **rule test fixtures** separately, then aggregate with annotations. A rule catching an intentionally vulnerable test fixture should not trigger a production incident.

### 17.2. Explicit Scope Example

```bash
# Evaluate only Java code running in the lab application.
semgrep scan --config rules/ src/main/java

# Test rules against fixtures organized under rules/.
semgrep test --config rules/
```

Separate commands distinguish **assessing production-candidate code** from **assessing detector quality**. If a real scan must inspect YAML configs, adjust scope/config deliberately and report clearly:

```text
included:
  - src/main/java
  - src/main/resources/application*.yml
excluded_by_approved_policy:
  - target
  - build
  - node_modules
  - generated-test-fixtures
```

This is a **scope description**, not directly copy-pasteable `.semgrepignore` syntax. Precedence across CLI arguments, project ignores, VCS ignores, and configs can vary by Semgrep version. Verify **actual file counts and path coverage**, rather than just reading an ignore file.

### 17.3. When May Files Be Excluded?

| File type | May exclude if... | Must revisit if... |
| --- | --- | --- |
| Generated code | Not directly edited, generator source is checked | Runtime artifact contains risky generated paths |
| Third-party vendored code | Managed via dependency/provenance controls | Modified locally or executes high-risk paths |
| Unit test fixtures | Serves tests only with separate detector tests | Tests get built/packaged into production |
| Migration scripts | Outside web-app rule scope with dedicated checks | Scripts run on real DBs or touch sensitive data |
| Examples/docs | Not executed in deployment | CI runs examples or publishes public demos |
| Build output | Source was scanned with artifact integrity checks | Generated SQL/templates change after source scan |

Excluding files does not mean "zero risk exists." It is a **scoping decision** that must appear in coverage reports.

### 17.4. Managing Stability and Performance

- Set timeouts/quotas on CI runners handling untrusted code.
- Cap binary files and oversized inputs per scanner limits.
- Never disable an important rule class just because scan time grew; optimize scope per policy and split quick vs. complete scans.
- In monorepos, scan changed modules for fast feedback and run periodic/full scans to catch drift or cross-module flaws.
- Segregate caches by **trust tier**; never carry PR artifacts into jobs with deploy permissions.
- Track CLI/ruleset upgrades since parsers and finding counts can shift.
- If the scanner exits with errors or times out, report **scan incomplete**—never fold it into "0 findings."

### 17.5. Discrepancies Between Local and CI Results

When a developer says "no alert on my machine" while CI flags it:

1. Compare commit SHAs and scanned file paths.
2. Compare CLI/engine versions, ruleset revisions, and config sources.
3. Check includes/excludes, generated files, symlinks, and working directory.
4. Check which modules were built/checked out in CI.
5. Check whether the output is a real finding, parser warning, or tool error.
6. For new rules, run fixture tests in both environments.

Do not call a scanner "flaky" simply because two environments scanned different inputs.

## 18. Safely Integrating Experimental Rulesets into CI/CD

### 18.1. Separating PR Checks from Privileged Jobs

A PR from a fork or unapproved branch can alter `pom.xml`, test code, shell scripts, and scanner configs. Even though **Semgrep SAST typically needs no build**, jobs must still treat source and reports as untrusted input:

- Use isolated/ephemeral runners with no production secrets.
- Grant minimal tokens/permissions; never expose deploy OIDC in PR jobs.
- Never mount the host Docker socket or cloud credentials.
- Mandatory rulesets must come from a **trusted source**; never let PRs delete required rules.
- Parse SARIF/JSON outputs strictly as data; never execute PR-supplied code.
- If running integration tests, treat `pom.xml`/Gradle plugins as **executable code**.
- Release jobs run only from approved sources and commits per branch policy.

A scan with 0 alerts using a ruleset replaced with an empty file by the PR **does not pass the quality gate**.

### 18.2. Minimal Learning Workflow

```yaml
name: semgrep-lab-review
on:
  pull_request:

permissions:
  contents: read

jobs:
  semgrep-lab:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      # In real systems, provision Semgrep via an approved image/toolchain
      # with pinned version/digest. This example assumes the runner
      # already has Semgrep CLI in PATH.
      - name: Check Semgrep CLI
        run: semgrep --version
      - name: Test local rules
        run: semgrep test --config rules/
      - name: Scan Java source
        run: semgrep scan --config rules/ --error src/main/java
```

**This is a lab example, not a complete production policy.** Because `rules/` resides in the PR checkout, a PR author can modify rule tests and rule configs, so its outcome must not serve as the sole mandatory security gate. For real release pipelines:

1. Fetch mandatory rulesets from a **protected/pinned** source outside PR edit rights, or an approved tool image.
2. Test rulesets separately and verify rule IDs/versions.
3. Run the scanner in a LOW-TRUST job with no secrets.
4. Separate **tool errors** from **finding thresholds** per CLI version; `--error` can return non-zero on findings.
5. Use an aggregator tracking provenance and coverage to decide `PASS`, `FAIL`, or `INCONCLUSIVE`.
6. Enforce required checks outside PR control where supported by the platform.
7. Run trusted release steps with credentials/approvals only after merge/review.

### 18.3. Designing a Three-Outcome Policy Gate

| Condition | Semgrep scan status | Finding status | Sample security gate verdict |
| --- | --- | --- | --- |
| CLI completed, ruleset valid, coverage adequate, no blockers | Completed | No confirmed blockers | **PASS within scope** |
| CLI completed, confirmed P1 SQLi finding | Completed | Confirmed blocker | **FAIL** |
| CLI parser error | Tool error | Unknown | **INCONCLUSIVE** |
| CLI scanned wrong directory | Completed | 0 findings | **INCONCLUSIVE** |
| Mandatory rule deleted by PR | Policy mismatch | 0 findings | **INCONCLUSIVE** or pipeline policy violation |
| Finding has FP evidence, all other checks pass | Completed | Reviewed FP | Can **PASS** |
| Untriaged finding; policy requires pre-release review | Completed | Suspected | **INCONCLUSIVE**/temporary block per policy |
| Semgrep silent, yet API test confirms BOLA | Completed | Confirmed violation from other source | **FAIL** |

Organizations may choose different labels, provided they **preserve the rationale**. If a tool aborts, **never wrap it with `|| true` and mark it safe**. If a scan blocks on findings, retain the report for triage. If a report is missing, never infer from another step's exit code 0 that full policy passed.

### 18.4. Baselines and New Defects

When introducing a ruleset to a repository with existing alerts:

1. Run a baseline scan on a fixed protected branch/commit, recording ruleset/scope/report hashes.
2. Triage high-risk findings first, assigning owners and deadlines.
3. Store stable fingerprints/canonical IDs to avoid creating duplicate tickets when line numbers shift.
4. Apply distinct policies to **new findings** in PRs vs. **existing debt**.
5. Never let PR authors remove findings from the baseline by editing reports.
6. When fixing a finding, add a regression test and retest on the exact build.
7. As backlog shrinks, expand rule quality/coverage in controlled increments.

**Never reset SLAs on old findings just because a pack or Semgrep version changed.** When a new rule spots a pre-existing vulnerable path, assess risk by actual impact and triage policy, not tool age.

## 19. When to Escalate from Semgrep to CodeQL, ZAP, or Behavioral Testing?

### 19.1. Method Matrix

| What must be proven | Semgrep | CodeQL | ZAP/API test | How to combine |
| --- | --- | --- | --- | --- |
| Direct JDBC SQL concatenation | Fast pattern rule | Dataflow if query/model matches | Runtime behavior on test DB | Rule + repository regression |
| Input across multiple Java layers | Taint if engine/model supports | Suitable for complex flows | Verify exposed endpoint | SAST to locate, API test to confirm |
| BOLA/IDOR by owner/tenant | Hints where to review | Custom queries/logic review can assist | A/B accounts and state tests essential | Policy + integration tests as core |
| XSS from DOM sinks | Java/JS source/sink rules | Language-appropriate queries | Browser/ZAP observes DOM/responses | Output encoding + context tests |
| Public exception/stack trace | Can spot handlers/configs | Can trace code paths | Observes final HTTP responses | Config scan + gateway retest |
| Source maps/headers added by CDN | Little info in Java source | Does not see runtime edge | HTTP/browser tests work better | Check edge config and responses |
| Real credential in artifact | Secret/config signals | Cannot confirm credential is active | Never run destructive DAST to test secrets | Secret scanning + rotate/incident |
| Dependency CVE | SAST may spot risky API calls | Can help inspect reachability via queries | Does not prove affected version | SCA/SBOM and artifact review |
| CI secret exposure | Workflow review rules | Source security review | Never use ZAP instead of IAM review | Runner identity/network/trust policy |

### 19.2. Multiple Tools Can Flag One Finding

For instance, Semgrep flags SQL concatenation, CodeQL traces `@RequestParam → Service → JDBC query`, and an integration test confirms anomalous semantics with a fixture. You do not need three separate tickets. Create **one canonical finding for the root cause**, linking all evidence sources:

```yaml
finding_id: "LAB-INJECTION-001"
root_cause: "Untrusted title appended into SQL query text"
evidence_sources:
  - "Semgrep rule java-jdbc-direct-string-concat-review"
  - "CodeQL flow review, if configured and verified"
  - "Repository integration regression test"
remediation: "Use prepared parameter binding and enforce owner scope"
closure:
  fixed_build: "commit-after-fix"
  semgrep_retest: "completed_in_scope"
  integration_test: "passed"
  human_verifier: "lab-reviewer"
```

This template is illustrative and **does not claim CodeQL ran or any real finding was verified**. If CodeQL is not configured, do not fill in passing results. If a second API has an independent root cause, track its fix and tests separately.

### 19.3. How to Run ZAP After Choosing SAST Rules?

Against the lab Spring app deployed to isolated staging:

- Use test accounts, never real tokens or data.
- Scan only authorized hosts/routes; cap active scan impact.
- Import OpenAPI specs or configure contexts as needed rather than only spidering the home page.
- Verify authentication first with an identity control request.
- For BOLA, test with two actors and two resources owned by different users.
- For injection findings, prefer integration tests on a test database and code review; avoid destructive payloads against production.
- Record `scanner completed`, `route covered`, and `finding verified` separately.

**A clean ZAP report does not refute a Semgrep finding** if ZAP never reached the endpoint, failed to authenticate, or did not exercise the relevant scenario.

## 20. Workshop: Selecting a Ruleset Through Three Verification Rounds

### 20.1. Hypothetical Context

The backend team is tasked with securing the learning platform's submission API. The repository contains:

- Java/Spring Boot `Controller → Service → JdbcTemplate`.
- An endpoint searching submissions by title.
- An endpoint reading a submission by ID.
- A handler returning JSON errors.
- Several `application*.yml` files.
- A separate frontend outside the lab repository's scope.

**Lab policy:** prioritize detecting injection indicators and information exposure, using A/B tests to verify authorization. Do not expect one Semgrep rule to find every vulnerability class.

### 20.2. Step 1 – Lock Down the Inventory

Fill in this table **before scanning**:

| Component | Language | Surface / input | Sink | Verification method |
| --- | --- | --- | --- | --- |
| SubmissionController | Java | HTTP keyword, ID, authenticated actor | Service call | Code review and MockMvc |
| SubmissionSearchRepository | Java | Keyword via Service | SQL execution | Semgrep + repository tests |
| SubmissionService | Java | Actor/object ID | Data access | A/B authorization tests |
| ApiExceptionHandler | Java | Exception | HTTP JSON response | Semgrep review + error contract |
| application.yml | YAML | Runtime config | Spring Boot behavior | Config review + staging response |

This is a sample inventory. In real projects, add packages, owners, modules, deploy paths, and runtime artifacts rather than filenames alone.

### 20.3. Step 2 – Define Rule Expectations

Prepare at least:

1. **Positive case A:** direct string concatenation in a JDBC query.
2. **Negative case B:** the same query using bound `?` values and input containing single quotes.
3. **Variant case C:** query assembled in a helper, to evaluate rule limits.
4. **Review case D:** `findById` where the Service enforces ownership, to test authorization heuristic rules.
5. **Review case E:** exception message placed inside an HTTP response.

Before running, record `expected_match` and rationale per rule. For C and D, intentionally mark `not_covered_by_this_rule` rather than distorting rules to match every coding pattern.

### 20.4. Step 3 – Run Three Evaluation Checks

**Check A: verify local rules**

```bash
semgrep --version
semgrep test --config rules/
```

**Check B: scan Java source**

```bash
semgrep scan \
  --config rules/java-jdbc-string-concat-review.yml \
  --json \
  --output reports/pilot.json \
  src/main/java
```

**Check C: evaluate an approved pack**

```bash
semgrep scan --config p/default src/main/java
```

These commands assume tools/rules/reports are staged and Registry access is permitted. **Do not send proprietary code to external services** if organizational policy forbids it; use local offline rules in that case. Record scanner version, config ID/hash, commit, and file coverage across all three runs.

### 20.5. Step 4 – Compare Findings Properly

Fill in the table:

| Case | Expected outcome | Local rule observed | Pack observed | Classification and next action |
| --- | --- | --- | --- | --- |
| Concatenated JDBC | Match | Learner fills in | Learner fills in | Verify source→sink |
| Bound-param JDBC | No match | Learner fills in | Learner fills in | If matched: inspect FP |
| Query via helper | Inspect coverage | Learner fills in | Learner fills in | Consider taint/CodeQL |
| `findById` with authz | Don't auto-confirm BOLA | Learner fills in | Learner fills in | A/B tests |
| Exception in JSON | Review | Learner fills in | Learner fills in | Response test |

**Never pre-fill "yes" for a Registry pack** without running it, because packs and versions evolve. The exercise goal is **evidence-based evaluation from observed output**.

### 20.6. Step 5 – Fix Code and Retest

For SQL concatenation:

1. Replace with placeholder queries, properly binding `owner` and `keyword`.
2. Keep positive tests so titles containing single quotes still work.
3. Keep negative tests so user A cannot read B's results without permission.
4. Re-run Semgrep and repository integration tests on the fixed commit.
5. If the finding vanishes while tests still fail, do not close the finding.
6. If the rule still flags a constant-only query, record an FP candidate and refine the rule.

### 20.7. Step 6 – Decide Whether to Promote the Rule to CI

An **evaluation record** should include:

```yaml
pilot_id: "SEMGREP-LAB-001"
language: "java"
framework: "spring-boot"
project: "learning-security-lab"
source_commit: "fixture-commit-under-test"
scanner:
  tool: "Semgrep"
  cli_version: "record-actual-version"
rulesets:
  - id: "java-jdbc-direct-string-concat-review"
    source: "reviewed-local-rules"
    status: "tested-on-fixtures"
scope:
  included: ["src/main/java"]
  excluded_with_reason: ["build-output", "intentionally-unsafe-test-fixtures"]
evaluation:
  positive_fixtures_verified: "record-actual"
  negative_fixtures_verified: "record-actual"
  false_positive_examples: "record-actual"
  known_coverage_gaps: ["query-built-in-helper"]
decision:
  blocking_gate_ready: false
  rationale: "Low-confidence review rule; refine before blocking"
  owner: "lab-devsecops-team"
next_steps:
  - "Review Registry taint rule with approved provenance"
  - "Add CodeQL/DB integration verification for complex flows"
```

This template **does not claim** the rule actually ran. `record-actual` placeholders are filled by the learner after scanning. Because the demo rule is purely heuristic, keeping `blocking_gate_ready: false` is appropriate until solid precision/scope evidence exists.

## 21. Case Study: Why a Ruleset with More Findings Is Not Necessarily Better

### 21.1. Three Candidates

A team has three hypothetical choices:

- **Pack A:** broad Java rules generating varied style, security, and configuration alerts.
- **Pack B:** focused rules targeting injection, output encoding, and Spring/JDBC API branches.
- **Pack C:** a very narrow internal rule flagging every `findById` for authorization review.

On the same commit of a sample project, hypothetical observed counts are:

| Candidate | Total findings | Post-verification review | Notes |
| --- | ---: | --- | --- |
| Pack A | 35 | 4 confirmed risk candidates, many review-only | Broad coverage, high triage overhead |
| Pack B | 9 | 4 confirmed risk candidates, 2 false positives, 3 needing investigation | Better aligned with risk priority in pilot |
| Pack C | 26 | Most `findById` calls enforce authz in Service | Suitable for review-only only |

**All figures are hypothetical examples, not real results from actual Semgrep packs.**

### 21.2. Evidence-Driven Decision

Do not pick Pack B solely because 9 is smaller than 35. Check:

1. Do the four risk findings cover the same sources/sinks and runtime scope?
2. Did Pack B miss an important flaw class that Pack A caught?
3. Does Pack A include valuable YAML or CI config rules outside the pilot's focus?
4. Do duplicate alerts share the same root cause?
5. Are the FP rate and triage time acceptable for the team?
6. Are ruleset versioning, owners, and tests available for maintenance?
7. As code evolves, will the ruleset continue covering all modules?

A sound decision may be **using Pack B as a blocking layer once quality criteria are met**, cherry-picking valuable rules from Pack A for extra review, and keeping Pack C informational. That is **deliberate selection**, not "fewer rules is always better."

### 21.3. Remaining Critical Limitation

If the read-by-ID API skips owner checks, both Pack A and Pack B may stay silent. When API tests verify Student A can read B's data, that remains a **real BOLA finding**. Never downgrade risk simply because SAST missed it. Multi-layer tooling **compensates for each tool's blind spots**.

## 22. Self-Assessment Exercises and Guiding Answers

### Exercise 1 – Choosing a Ruleset for a Polyglot Repository

A repository has a Java/Spring API, a React frontend, and Kubernetes YAML files. The team enables only a Java ruleset and announces "the entire system passed SAST."

**Answer:** Insufficient. Inventory languages/file types, enable matching rules for JS/TS and IaC, and supplement with runtime/network testing. Report coverage per module rather than a blanket `PASS` lacking a denominator.

### Exercise 2 – JDBC Rule False Alert

A rule matching `$JDBC.query($A + $B, ...)` triggers when a developer concatenates two fixed string literals. Is this confirmed SQL injection?

**Answer:** Not yet. It may be a true positive for the **concatenation pattern**, yet a false positive for an **injection conclusion** because there is no untrusted source. Perform code review/fixtures and refine specificity or use an appropriate taint rule.

### Exercise 3 – SQLi Not Inside the `query` Call

Code builds SQL using `StringBuilder` in the Service and passes `sql` down to the repository. A simple rule does not alert.

**Answer:** This is a **known coverage limitation of the pattern rule**. Add a fixture, locate an appropriate dataflow/taint rule, or use CodeQL alongside integration tests. Call it FN only if the rule **was expected** to detect that shape within its run scope.

### Exercise 4 – Semgrep and CodeQL Overlap

Semgrep flags SQL concatenation; CodeQL also finds the HTTP input flow reaching the same sink. Do we need two remediation tickets?

**Answer:** Usually one **canonical finding** for the root cause with multiple evidence sources and one fix plan suffices, followed by retesting both rules and code behavior. If two independent sinks or services exist, split tasks accordingly.

### Exercise 5 – Empty Scan Output

The pipeline emits an empty `semgrep.json`, while the exit status signals an error because rule YAML failed to parse.

**Answer:** **Scan incomplete/tool error**—not PASS and not proof of 0 findings. Fix syntax/config and re-run on the exact commit before any release decision.

### Exercise 6 – PR Edits Ruleset to Silence Alerts

A PR alters the SQL injection rule to scan only `src/test` and exclude `src/main/java`. The Semgrep job finishes with 0 alerts.

**Answer:** The gate is **untrustworthy**: required config/scope was altered by unapproved source. Pull policies/rulesets from protected sources and validate coverage against the required inventory.

### Exercise 7 – Student A Cannot Read B's Submission

Test `A GET B` returns `404`, yet B cannot read B's own submission either because fixtures were never seeded.

**Answer:** Authorization safety is unproven. This is a **test precondition/coverage gap**. Seed object B, verify ownership, add a positive control `B GET B`, and then test `A GET B`.

### Exercise 8 – Claiming 100% Recall from Zero Alerts

On real source, Semgrep emits zero findings. The team declares 100% recall.

**Answer:** Unfounded because **total real risky cases are unknown**. Positive fixtures, manual sampling, or ground-truth datasets are required to estimate FN/recall, alongside checking scan health and file coverage.

### Exercise 9 – Raising Rule Severity

A heuristic `findById` rule produces noisy alerts. The team raises its severity to `ERROR` to "scan more strictly."

**Answer:** Severity does not improve rule accuracy. Verify authorization context, add negative fixtures, and keep the rule informational/review-only until trustworthy; gate on confirmed risk and policy.

### Exercise 10 – Semgrep Silent on XSS, Yet Browser Fails

The Java API returns JSON; the frontend passes untrusted content to `innerHTML`. The scan ran only on `src/main/java`.

**Answer:** The frontend was outside scan scope; it does not prove Java rules "checked XSS system-wide." Scan JS/TS with appropriate rules and verify browser DOM/output encoding.

### Exercise 11 – Scanning an Older Commit

Semgrep ran on commit A, while the release build is commit B which modified the Service. The gate marks `PASS` because report A had no P1s.

**Answer:** **INCONCLUSIVE** for B if policy requires exact-build evidence. Re-scan commit B or use approved evidence mechanisms, recording commit/ruleset/provenance.

### Exercise 12 – DAST Misses SQLi

Semgrep matches concatenated SQL on an authenticated route. ZAP finds nothing while scanning only the public home page.

**Answer:** DAST **coverage gap**; do not infer a Semgrep false positive. Check source/sink, route auth, and run integration tests on a synthetic database. Triage as FP only with evidence that the risky flow does not exist or is properly guarded.

## 23. Semgrep Lab Completion Checklist

- [ ] Identified the exact repository/branch/commit and authorized test permissions.
- [ ] Test project uses synthetic data, with no connections to production DBs or credentials.
- [ ] All intentionally unsafe code exists strictly inside lab/fixtures, never deployed publicly.
- [ ] Inventoried actual languages, frameworks, modules, and source directories.
- [ ] Created a risk matrix: source, sink, impact, exposed routes, and complementary techniques.
- [ ] Recorded Semgrep CLI version, installation method, and approved image/toolchain source.
- [ ] Registry/local rulesets have IDs, versions/revisions, clear provenance, and proper review.
- [ ] Never treated `--config auto` or `p/default` as immutable rulesets over time.
- [ ] Tested a local rule with both positive and negative fixtures.
- [ ] `semgrep test` genuinely discovers test cases rather than false-passing on zero fixtures.
- [ ] SQL concatenation rule catches positive cases and stays silent on parameterized queries as expected.
- [ ] Documented patterns missed by the rule, such as helpers/`StringBuilder` or other APIs.
- [ ] Never used a simple `findById` rule to declare BOLA across every Service.
- [ ] Included integration tests with A/B subjects when evaluating object permissions.
- [ ] Included repository tests for SQL parameter binding with valid inputs containing single quotes.
- [ ] Rules analyze the product's actual languages, file types, and frameworks/APIs.
- [ ] Scan scope cleanly separates runtime code from test fixtures, generated outputs, and vendor code with rationale.
- [ ] Checked counts of scanned files/modules and execution status—not finding counts alone.
- [ ] Concluded TP/FP/FN/coverage gaps at the **exact level the rule is expected to detect**.
- [ ] Calculated precision/recall only on ground-truth sets, never inferred from a 0-alert report.
- [ ] Defined FP review/suppression with owner, rationale, narrow scope, and review deadline.
- [ ] Planned complementary CodeQL/DAST/API tests for logic or runtime paths beyond Semgrep.
- [ ] Did not confuse SAST with SCA, secret rotation, IAM review, or runtime authorization checks.
- [ ] Sanitized scanner output; prevented leaking secrets or snippets containing PII.
- [ ] CI runners handling PR code lack cloud/deploy secrets, OIDC permissions, and sensitive host sockets.
- [ ] Mandatory scanner rules cannot be deleted/edited by PRs to turn the pipeline green.
- [ ] CI reports `execution health`, `coverage`, `finding triage`, and `gate decision` separately.
- [ ] Tool errors, timeouts, rule parse errors, or wrong-build scans never get marked `PASS`.
- [ ] After fixing findings, added regression tests and retested against protected code/deployments.
- [ ] Rulesets have maintainers, update/rollback plans, and re-verification mechanisms on change.
- [ ] Final reports state **verified scope and remaining limitations**, never claiming "zero vulnerabilities" merely because Semgrep is clean.

**Remember:** Selecting the right Semgrep ruleset begins with **understanding the project's languages, frameworks, data, and execution paths**, then building **positive/negative fixtures** to measure what rules actually catch. A ruleset with more alerts is not automatically better than a focused one; a ruleset with zero alerts does not prove safety when scans fail or lack coverage. Use Semgrep to find target patterns and source–sink pairs, verify with code review and regression tests, add CodeQL for complex flows, and use ZAP/API tests when runtime observation is needed. Only when rule sources, versions, scope, and triage outcomes are traceable does SAST become a meaningful CI/CD gate rather than a rubber-stamp green checkmark.
