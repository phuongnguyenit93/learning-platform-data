# Distinguishing Application Code Flaws from Vulnerable Dependencies or Exposed Secrets

## 1. Why Must Security Findings Be Classified Accurately?

In a Java/Spring Boot project, a single security check can surface three very different alerts:

1. A `Repository` method concatenates HTTP request data into an SQL query.
2. A library inside the Maven/Gradle dependency tree matches a vulnerability in an advisory database.
3. An integration API key was committed to `application.yml`, Git history, or CI logs.

All three demand investigation, yet their **root causes, evidence, and remediations differ**. Fixing the SQL statement does not patch a library; upgrading a library does not revoke an exposed key; removing a key from the latest commit does not invalidate a key already sitting in Git history.

This lesson belongs to the **SAST Java and Spring** chapter of the `DEVSECOPS_SAST_DAST` module. Its objective is knowing when to use **SAST** to catch flaws in how code is written or used, **SCA (Software Composition Analysis)** to inspect dependencies, and **secret scanning** to catch exposed credentials; then verifying findings, handling false positives, and integrating appropriate checks into CI/CD. **DAST**, such as OWASP ZAP, adds behavioral evidence from the running application when authorized endpoints and test scope exist.

### After This Lesson, You Will Be Able To

- Identify whether an alert stems from **application code**, a **dependency version**, or an **exposed secret value**.
- Explain why Semgrep/CodeQL, SCA tools, and secret scanners cover different detection scopes.
- Read Maven/Gradle dependency trees, distinguish direct from transitive dependencies, and match advisories against resolved versions.
- Verify secret alerts without spreading sensitive values inside reports or discussions.
- Propose targeted fixes and re-verification steps for each root cause, including when multiple risk types overlap.
- Design pipelines and quality gates capable of tracking **coverage, impact, and false positives**.

## 2. Three Detection Layers: SAST, SCA, and Secret Scanning

| Category | What Is Analyzed? | Core Question | Typical Evidence | Initial Action |
| --- | --- | --- | --- | --- |
| **SAST – application code flaws** | Source code, data flows, API usage, configs, or rule-matched patterns | Can code process untrusted data dangerously? | File/line, `source → sink` path, rule ID/CWE | Fix logic, use safe APIs, add validation/authz and regression tests |
| **SCA – vulnerable dependencies** | Declared or resolved software components in builds alongside versions and advisories | Which library version does the app use, and does it fall inside an affected range? | Package identifier, resolved version, dependency path, advisory/CVE | Verify applicability, upgrade/remove/replace dependency, run compatibility tests |
| **Secret scanning – exposed secrets** | Source content, configs, commit/history, and/or authorized artifacts/logs | Has a credential-granting value appeared where it should not? | Occurrence location, secret type, exposure scope; **never share raw values** | Revoke/rotate credential, assess exposure blast radius, clean sources, prevent recurrence |

Categories can overlap. Some SAST rulesets detect hardcoded secrets or deprecated library APIs; some security platforms unify SCA and secret scanning in one dashboard. **Classify by root cause and remediation, not merely by the tool that raised the alert.**

### 2.1. Four Inferences to Avoid

- **Clean SAST does not prove clean dependencies.** Code analyzers may be unaware of packaged transitive library versions.
- **SCA reporting a CVE does not automatically prove the CVE is exploitable in the app.** Check affected versions, whether the component loads/runs, and exploitation prerequisites.
- **Secret scanners spotting a token-like string do not prove it is a live credential.** It might be a dummy fixture, though treat it discreetly until classified.
- **DAST does not replace all three.** HTTP testing observes only reachable execution paths; it may spot code-flaw symptoms, yet cannot inventory all components and must never test live exposed credentials.

## 3. Application Code Flaws: Root Cause Lies in Logic and API Usage

### 3.1. Java/Spring Example: SQL Injection Through Controller → Service → Repository

Consider an endpoint searching student enrollments by email. The snippet below is **intentionally flawed** to illustrate SAST data-flow reasoning; never ship to real apps.

```java
@RestController
@RequestMapping("/api/enrollments")
class EnrollmentController {
    private final EnrollmentService service;

    EnrollmentController(EnrollmentService service) {
        this.service = service;
    }

    @GetMapping("/search")
    List<Enrollment> search(@RequestParam String email) {
        return service.searchByEmail(email); // source: HTTP query parameter
    }
}

@Service
class EnrollmentService {
    private final EnrollmentRepository repository;

    EnrollmentService(EnrollmentRepository repository) {
        this.repository = repository;
    }

    List<Enrollment> searchByEmail(String email) {
        return repository.search(email.trim());
    }
}

@Repository
class EnrollmentRepository {
    @PersistenceContext
    private EntityManager entityManager;

    @SuppressWarnings("unchecked")
    List<Enrollment> search(String email) {
        String sql = "SELECT * FROM enrollments WHERE email = '"
                   + email + "'";
        return entityManager.createNativeQuery(sql, Enrollment.class)
                            .getResultList(); // sink: dynamic SQL
    }
}
```

Data path:

```text
HTTP ?email=...                        [untrusted source]
  → EnrollmentController.search(email)
  → EnrollmentService.searchByEmail(email)
  → email.trim()                       [transformation, does not stop SQL injection]
  → EnrollmentRepository.search(email)
  → "SELECT ..." + email               [string concatenated into SQL structure]
  → EntityManager.createNativeQuery    [sink]
```

**Why is this an application code flaw?** The `Repository` method injects untrusted data into SQL syntax via string concatenation. Changing JPA, Hibernate, or driver versions **does not fix this dangerous design**. The proper fix is query value binding alongside access permissions and data limits.

### 3.2. Fixing with Parameter Binding

```java
@Repository
class EnrollmentRepository {
    @PersistenceContext
    private EntityManager entityManager;

    @SuppressWarnings("unchecked")
    List<Enrollment> search(String email) {
        return entityManager.createNativeQuery(
                    "SELECT * FROM enrollments WHERE email = ?1",
                    Enrollment.class)
                .setParameter(1, email)
                .getResultList();
    }
}
```

`email` passes as a **value**, not SQL syntax. Dynamic structural choices such as sort columns require server-controlled allowlists; column names cannot simply be bound like ordinary values.

Fixing SQL injection **does not prove authorization is fixed**. An endpoint returning another user's grades despite safely bound queries can still suffer from **BOLA/IDOR**. Verify the authenticated user holds permission for the course or record; SAST flags suspicious code paths, while multi-role API tests confirm business logic.

### 3.3. How to Verify a SAST Finding

| Question | What to Read | Significance |
| --- | --- | --- |
| What is the rule alerting on? | Rule ID, CWE, message, code location | Understand issue type; severity tags alone are inconclusive |
| Where does data originate? | `@RequestParam`, `@RequestBody`, queues, file imports, headers | Confirm whether source is externally controllable |
| Where does it travel? | Controller, Service, mappers, helpers, Repository | Check propagation and transformations |
| How is it used? | Query builders, shells, filesystems, HTTP clients | Pinpoint exact sink and how data impacts it |
| Are proper defenses present? | Parameter binding, allowlists, permission checks, safe APIs | Prevent false positives when context-right controls exist |
| Is the code branch active? | Build, bean config, routes, roles, deployed version | Gauge exposure; do not equate code presence with reachability |

Semgrep uses pattern rules or taint analysis; CodeQL runs language/suite-specific data-flow/taint tracking queries. Interprocedural tracking across wrappers and framework APIs depends on **rules/queries, versions, and analysis mode**. Some alerts only indicate a risky API call without proving an exploitable data flow.

Example exploratory SAST command on an authorized repo:

```bash
semgrep scan --config auto --json --output semgrep-java-results.json .
```

In organizational CI, vet rule sources, pin versions, and use reproducible configs. For CodeQL, align language, commit, query suite, and build mode for Maven/Gradle projects; if the database omits required modules, never treat empty findings as safe.

## 4. Vulnerable Dependencies: Used Components and Resolved Versions

### 4.1. Direct and Transitive Dependencies

Spring apps typically declare dependencies in `pom.xml` (Maven) or `build.gradle(.kts)` (Gradle). Many libraries are pulled in **indirectly** by framework starters or third-party dependencies.

Maven example:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
```

The Spring Boot parent/BOM or dependency management determines versions of transitively resolved libraries. Thus, **you cannot inspect only the declaration snippet above and know every version inside the deployment package**.

**Completely hypothetical** dependency tree example for learning how to read graphs:

```text
learning-api
└── example-client:4.0               (direct dependency)
    └── example-parser:1.3            (transitive dependency)
        └── example-utility:2.1

Simulated advisory: TRAINING-ADV-001 affects example-parser < 1.5
```

Package names, versions, and advisories above are **illustrative dummy data**, representing no real CVE or product. SCA can identify `example-parser:1.3` inside the affected range even though the team never declared it directly. Remediation examines the dependency path and options: upgrading `example-client`, pinning a compatible safe version, removing unused dependencies, or swapping components.

### 4.2. Capturing the Exact Build Dependency Graph

With Maven:

```bash
# Run inside the Maven module under inspection.
mvn dependency:tree
```

With Gradle (using the project wrapper where available):

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Configuration names vary by plugin and module; choose the **classpath matching the actual deployment artifact**. These commands inventory dependency trees—they **do not scan for CVEs**. SCA tools such as OWASP Dependency-Check, OSV-Scanner, SCM dependency alerts, or equivalents pair resolved packages/versions against advisory feeds. Package-identification accuracy varies across tools and ecosystems.

In multi-module Maven builds, inspect every `pom.xml` and BOM/dependency management; in Gradle, inspect version catalogs, lockfiles if present, resolution strategies, and `runtimeClasspath`/`testRuntimeClasspath`. Shaded JARs, Spring Boot fat JARs/container images, and repackaged libraries complicate version matching.

### 4.3. What Role Does SBOM Play?

An **SBOM (Software Bill of Materials)** inventories software components and relationships at a point in time, commonly in CycloneDX or SPDX formats. SBOMs help answer "which services contain which library" when new advisories break. However:

- Accurate SBOMs must come from **resolved builds and dependency graphs**; raw declared manifests can diverge from packaged code.
- SBOMs **do not prove vulnerabilities are exploitable** and do not replace SCA/advisory matching.
- Never treat a misidentified JAR or test-only dependency as a confirmed runtime exploit; verify actual runtime scope.
- Store SBOMs alongside commit/version/artifact metadata for lookup during new advisories.

### 4.4. How to Triage an SCA Alert

| Step | Question | Evidence |
| --- | --- | --- |
| Identify package | Which group/artifact or PURL is flagged? Could it be misidentified? | Coordinates, ecosystem, metadata source |
| Actual version | What is the **resolved** version in the build and runtime package? | Dependency graph, BOM, lockfile, artifact |
| Does advisory apply? | Affected version range, platform, module, config, and bug conditions? | Upstream/maintainer advisory, CVE or advisory ID, fix info |
| Dependency path | Which component pulls it in? Runtime or test-only? | Dependency path and build scope |
| Reachability | Does the app invoke the affected feature with untrusted data? | Code paths, runtime configs, usage analysis, or tests |
| Remediation plan | Is there a safe compatible upgrade or temporary mitigation? | Dependency change, build/tests, owner, due date |

CVSS scores aid prioritization yet **never replace application-context analysis**. A vulnerable component called with Internet input typically ranks above components absent at runtime; still, high-impact flaws require handling per organizational policy even before an exploit path is proved.

**SCA does not fix application code bugs.** When SAST spots concatenated SQL, upgrading libraries does not rewrite broken logic. Conversely, if a library has an internal bug despite safe caller usage, editing your Controller/Repository will not patch the library flaw.

## 5. Exposed Secrets: Credential-Granting Values in the Wrong Place

### 5.1. Common Secret Types in Spring

- Database passwords, service account passwords, or signing keys.
- API keys for payment, email, storage, LMS, or external providers.
- Access tokens, refresh tokens, session identifiers, or machine credentials.
- Private keys, SSH keys, encryption keys, OAuth/OIDC client secrets.
- Credentials inside `application.properties`, `application.yml`, `.env`, test/fixture files, Java code, Dockerfiles, build args, logs, and artifacts.

Often, **simply possessing the value grants access**, so triage must avoid pasting raw secrets into tickets, chats, or reports. Secret scanners detect via string patterns, entropy, provider formats, or configured validity checks—each having distinct limits and side effects.

### 5.2. Spring Configuration: Insecure vs. Improved

**Intentionally wrong example** (placeholder only, invalid):

```yaml
# src/main/resources/application.yml
integrations:
  grading:
    api-key: "<hardcoded-real-key-would-be-here>"
```

Committing, reviewing, building, shipping artifacts, or logging this exposes the secret. Better configuration **references secrets provisioned by the deployment environment**:

```yaml
integrations:
  grading:
    api-key: ${GRADING_API_KEY}
```

In Spring Boot, `${GRADING_API_KEY}` resolves the matching environment variable. Real values should come from a secret manager or controlled deployment injector with least privilege, rotation schedules, and log avoidance. Using environment variables **alone does not guarantee total safety** if pipelines echo variables, runners are overly privileged, or configs leak secrets to clients.

Java example injecting configuration:

```java
@Component
class GradingClientConfig {
    private final String apiKey;

    GradingClientConfig(
        @Value("${integrations.grading.api-key}") String apiKey) {
        this.apiKey = apiKey;
    }

    String apiKeyForClient() {
        return apiKey;
    }
}
```

This snippet illustrates fetching configured values; **never** return API keys from endpoints, log `apiKey`, or let it enter `toString()`, exception messages, or HTTP responses. In production, use configuration APIs and client/secret patterns fitting your architecture.

### 5.3. Dummy Passwords, Public Keys, and Real Secrets

A long string might be a **test fixture**, part of a public key, a public ID, or dummy data. Not every string matching a "token" regex is a credential. Conversely, custom-formatted credentials can slip past scanners.

When verifying:

1. Inspect **origin, file type, commit, and context** where the alert fired, redacting the value in reads and discussions.
2. Check credential type and permission scope with the credential owner or secret service via approved confidential channels.
3. Never test tokens against third-party services, and never probe credentials outside your team's authority "to see if they're live."
4. If evidence shows a real secret leaked, **prioritize revocation/rotation** and audit-log inspection without waiting for full source triage.
5. When confirmed to be a benign fixture/example, document rationale and exception scope; still avoid patterns overly mimicking real keys.

### 5.4. Workflow for Handling Exposed Secrets

| Order | Action | Why It Matters |
| --- | --- | --- |
| 1 | Identify owner, secret type, service, and granted privileges | Gauges impact and where to revoke |
| 2 | **Revoke/disable or rotate the credential** per incident procedure | Cuts off reuse of the leaked value |
| 3 | Issue a new credential securely; update services and verify health | Restores operations without causing a second leak |
| 4 | Assess exposure scope: commits, branches, forks, build logs, artifacts, caches, container images, backups, and readers | Identifies where cleanup, monitoring, or notifications apply |
| 5 | Remove the value from source and artifacts per approved process; consider Git history cleanup where appropriate | Limits further spread while preserving required forensic evidence |
| 6 | Audit access logs for unauthorized use; add detection and prevent recurrence | Deleting a file alone never closes a credential incident |

**Note:** Rewriting Git history does not revoke credentials, cannot guarantee purging every clone/fork, and disrupts collaboration. Perform it only under defined procedures with repository owners. Never publish, copy, or test live secrets during investigations.

## 6. Which Category Does a Finding Belong To? Decision Flow

First identify the **subject of the finding**: dangerous code/logic, a dependency version matching an advisory, or a credential-bearing string.

```mermaid
flowchart TD
    A["Receive security finding"] --> B{"What is the primary evidence?"}
    B -->|"Code flow / API / policy"| C["SAST: inspect source, sink, and controls"]
    B -->|"Package name, version, advisory"| D["SCA: check dependency graph and applicability"]
    B -->|"Credential value / private key"| E["Secret scan: handle confidentially, verify and revoke if real"]
    C --> F{"Are other issue types present too?"}
    D --> F
    E --> F
    F -->|"Yes"| G["Split findings by root cause and remediation"]
    F -->|"No"| H["Record evidence, owner, priority, and retest"]
    G --> H
```

### 6.1. Commonly Confused Cases

| Scenario | Primary Category | Possible Additional Category | Explanation |
| --- | --- | --- | --- |
| `EntityManager.createNativeQuery(sql)` receives concatenated request input | **SAST** | DAST/API test | Application query-construction flaw |
| `log4j-core` matches an advisory for the packaged artifact version | **SCA** | SAST/DAST if checking usage paths | Root cause is library version; inspect app conditions |
| `@Value("${...}")` loads key properly from secret manager | Not a flaw by itself | Secret scan still checks sources/artifacts | Property placeholder name is not a secret value |
| Real API key committed to `application.yml` | **Secret scanning / incident** | SAST if rule detects hardcoded secrets | Must revoke/rotate, not merely edit code |
| App passes dangerous input to a library API, and that library also has an independent CVE | **SAST and SCA: two root causes** | Behavioral tests | May require both fixing caller code and upgrading the library |
| Scanner alerts on sample `"REPLACE_WITH_TOKEN"` | **Secret scanning (needs triage)** | Not necessarily a flaw | Likely benign placeholder; verify context and decide |
| Spring Security config allows unauthenticated access to sensitive endpoints | **SAST/config security** | DAST checking runtime permissions | Not an advisory or exposed secret |
| Unused library remains in metadata or test scope | **SCA (verify applicability)** | Build/runtime inspection | Determine whether shipped in runtime |

The dividing line is **what must change to eliminate the root cause**. If Java logic must change, it is likely a code flaw. If a component/version must change due to an advisory, it is SCA. If an exposed credential must be revoked, it is secret exposure. One code change may contribute to multiple fixes, yet **never merge independent risks and close only one ticket**.

## 7. Verification and Prioritization: Do Not Conclude from Severity Labels

### 7.1. Minimum Evidence Matrix

| Category | What Must Be Verified | Insufficient to Conclude | Retest Evidence |
| --- | --- | --- | --- |
| **Application code flaw** | Source–sink path or broken logic, control status, permissions, and code path | Spotting a suspect call or HIGH label alone | Root-cause code fix; static rules and matching unit/integration tests |
| **Vulnerable dependency** | Resolved component/version, advisory and affected range, dependency path, deployed artifact | Package name or CVSS label alone | Dependency upgraded/removed/replaced; build, tests, and SCA rerun on artifact |
| **Exposed secret** | Whether value is a real credential, its privileges, exposure scope, and validity | Regex match or deleting the string in a new commit | Old secret revoked/rotated, sources cleaned, zero remaining hits in scan scope |

### 7.2. Weighing Priority

Assess each finding by **reachability, required privileges, data sensitivity, business impact, patch availability, signs of exploitation, and detectability**. For instance:

- Confirmed SQL injection on a public API handling personal data warrants very high priority.
- High-impact advisories in libraries actively loaded at runtime require prompt updates, especially with realistic exploitation conditions.
- Production-privileged API keys committed publicly must be treated as a **credential incident**, even if a secret scanner rates confidence low.
- Clearly invalid sample credentials in test guides can be triaged as false positives or cleaned up to reduce noise.

CVSS and tool severities are **inputs**, not final rulings. In particular, never downgrade a live leaked secret solely for lack of observed abuse.

### 7.3. Clear Triage Statuses

| Status | When to Use | Requirements |
| --- | --- | --- |
| `confirmed` | Root cause or risk verified | Redacted evidence and assigned owner |
| `needs_investigation` | Missing source/sink, dependency, or credential facts | Open questions and deadline |
| `false_positive` | Rule matched wrong context or invalid target | Technical rationale, verifier, version reference |
| `not_applicable` | Real advisory whose conditions do not apply to verified build/runtime paths | Build/runtime scope evidence and review schedule |
| `risk_accepted` | Real risk formally accepted per policy | Approval, expiration, compensating controls, owner |
| `fixed_and_verified` | Root cause remediated and retested | Commit, build/release, SAST/SCA/secret rescans, and tests |

Never use `false_positive` to hide an unpatched CVE lacking time to fix, or a real secret that was later rotated. Findings can be **downgraded** or marked **not applicable**, provided records state accurate grounds.

## 8. Combined Inspection Workflow with Semgrep, CodeQL, SCA, and Secret Scanning

### 8.1. Analysis Sequence in a Spring Repository

1. **Identify target code:** repo, branch/commit, Maven/Gradle modules, runtime, and deployment artifact.
2. **Run SAST:** Semgrep/CodeQL with Java/Spring rules/queries; cover Controllers/Services/Repositories and relevant build modes.
3. **Resolve dependency graph:** list direct/transitive dependencies, BOMs, and runtime scope; generate an SBOM if supported.
4. **Run SCA:** match resolved versions against trusted advisory feeds; check CVEs, fixes, dependency paths, and applicability.
5. **Run secret scanning:** across authorized code, commit diffs/history, and artifacts/logs; **mask** values across all outputs.
6. **Triage each category separately:** identify root cause, owner, and remediation. One incident may span Backend, Platform, and Security.
7. **Add tests:** unit/integration tests for code logic; build/compatibility tests for dependency upgrades; confirm old credentials are revoked per procedure.
8. **Controlled runtime verification:** DAST/API tests on staging for reachable app behaviors; never test leaked secrets against third-party systems.
9. **Re-scan and archive evidence:** tie results to commit/release and document coverage gaps.

### 8.2. Outputs Worth Collecting

| Tool / Check Type | Useful Output | Watch-outs |
| --- | --- | --- |
| **Semgrep** | Rule ID, location, message, metadata, trace if rule supports | Rule source/config; cross-file analysis limits |
| **CodeQL** | Query ID, data-flow path, file/line, query pack/database | Did build/extractor capture all target modules and languages? |
| **SCA** | Package, resolved version, advisory, fixed version, dependency path | Skew from BOMs, shaded JARs, test scopes, or advisory feeds |
| **Secret scanner** | Credential type, location, commit/source, triage status | Mask values; keep secrets out of stdout/artifacts |
| **ZAP/API test** | Redacted requests/responses, roles, routes, actual behavior | Target staging and scope; test safely without real customer data |

Every tool need not scan every file type. For example, CodeQL models Java source semantics while SCA checks dependency CVEs. Turning on extra SAST rules does not replace component inventory.

## 9. Integrating Checks into CI/CD

### 9.1. Timing Checks by Impact

| Stage | Checks | Goal |
| --- | --- | --- |
| **Pull request** | SAST on changed code, dependency manifest/lockfile checks, secret scanning on new diffs/commits | Fast feedback; stop new code bugs and credentials entering the repo |
| **Main build** | Full-module SAST; SCA on resolved dependencies and artifacts; SBOM generation; policy-scoped secret scan | Tie coverage to the exact commit/build |
| **Scheduled or on new advisories** | Re-run SCA/SBOM matching on active artifacts; review new secret alerts and rules | Catch newly disclosed flaws even when code has not changed |
| **Pre-release staging** | Authorized ZAP/API tests across approved routes and roles; security regressions | Verify runtime behavior, policies, and fixes |
| **Post-remediation** | Re-run matching check type and tests; verify credential revocation status | Confirm closure on real evidence |

### 9.2. Conceptual Pipeline Flow

```text
PR / commit
  ├─ Semgrep/CodeQL (source + full module build) → app code flaws
  ├─ Dependency resolution → SBOM → SCA          → dependency advisories
  ├─ Secret scanner (appropriate diff/history)   → exposed credentials
  └─ Unit/integration security tests
                  ↓
          Triage / policy gate
                  ↓
             Build artifact
                  ↓
          Staging DAST / API tests
                  ↓
          Release and periodic scans
```

Listing Maven dependencies and scanning code are **separate steps** and do not constitute a complete pipeline:

```bash
# Run only inside your team's approved repository.
mvn dependency:tree
semgrep scan --config auto --json --output semgrep-report.json .
```

Next, your organization's SCA tool must evaluate resolved dependencies/artifacts against advisories; secret scanners must mask values, restrict report access, and scan commits per policy. Choose exact CLI flags/versions/installations matching your environment instead of blindly copying commands. With CodeQL, ensure build modes/modules and query suites cover real targets.

**Never commit reports containing secrets.** Security tool artifacts can expose internal code and sensitive context; treat access controls, retention, and redaction as core pipeline configuration.

### 9.3. Quality Gates by Root Cause

| Finding Type | Example Appropriate Gate Condition | What to Avoid |
| --- | --- | --- |
| **SAST** | New high-impact flaws with verified source–sink/logic paths and no valid exception | Blocking every PR over thousands of untriaged syntax alerts |
| **SCA** | Genuinely affected runtime dependencies meeting severity/exploitability/SLA policies | Equating every test-dependency CVE with production exposure |
| **Secret** | Real secret in PR/commit or forbidden release channel | Relying on regex alone, then pasting the raw value into a ticket to ask |

Gate rules must mirror organizational policy: clear high-risk new alerts block immediately; legacy debt tracks owners, due dates, and mitigations. **For real leaked secrets**, revocation must proceed even after later commits scan clean.

### 9.4. Tracking Coverage

- **SAST coverage:** which repos/languages/modules/builds/entry points were analyzed and which rules/query suites ran.
- **SCA coverage:** which builds generated resolved dependency graphs/SBOMs, versions, runtime scopes, and unidentified components.
- **Secret coverage:** which commits/branches/histories/artifacts were scanned per policy, and how many alerts were confidentially verified.
- **Triage quality:** counts of confirmed, false positive, not applicable, turnaround time, and retest rate.
- **Release traceability:** linking finding → fix commit → build/release → retest result.

A report claiming "0 vulnerabilities" without running SCA on resolved dependencies or scanning only head commits while skipping secret history is a **coverage gap**, not clean security.

## 10. Case Study: Three Alerts in the Same Spring Service

Suppose `grading-api` is preparing for staging deployment. This uses **hypothetical lab data**; package names, advisories, and sample values are fictional.

| ID | Finding | Initial Evidence | Category |
| --- | --- | --- | --- |
| `F-01` | Controller accepts `studentId`, Service passes it to Repository, which concatenates it into native SQL | Line `"... WHERE student_id = '" + studentId` | **SAST** |
| `F-02` | SBOM lists `example-parser:1.3` in runtime; training advisory `TRAINING-ADV-001` flags versions `< 1.5` | Package + version + dependency path | **SCA** |
| `F-03` | A real integration access key was detected in an earlier commit | Commit location, credential type, confidentially verified with owner | **Secret exposure** |

### 10.1. Handling F-01

Trace source–sink, switch the query to parameter binding, and if the route reads student records, verify record/course-level authorization. Add regression tests with special-character valid inputs plus A/B authorization tests. Re-scan SAST and check on authorized staging. **Upgrading dependencies will not fix broken SQL code.**

### 10.2. Handling F-02

Inspect the dependency tree to confirm `example-parser:1.3` resolves and ships in runtime. Read the training advisory, find which dependency pulls it in, and evaluate compatibility for upgrading to an unaffected version. Rebuild, run unit/integration tests, re-run SCA on the new artifact, and refresh the SBOM. If test-only or misidentified, record evidenced **not applicable/false positive**. **Do not demand Controller edits when the bug lies in the library version.**

### 10.3. Handling F-03

Notify via the organization's incident channel, revoke/rotate the key, update the deployment secret, audit access logs, and check clones/forks that pulled the commit. Purge the value from source per procedure and configure secret scanning to block recurrence. **Never test the key to prove it works; never paste it into reports or sample code.**

### 10.4. Why Can Multiple Findings Appear for One Feature?

Suppose application code feeds untrusted uploads to `example-parser`. If code calls an unsafe API, SAST flags **the call**. If that library version holds an independent CVE, SCA flags **the component**. If the same handler also logs a token, secret scanning or data-flow review flags **credential leakage**. Separate root causes and fixes; never add finding counts together as if there were three identical exploit paths.

## 11. Auditable Finding Record Template

Retain enough detail for others to re-verify while **never copying secret values**:

```yaml
finding_id: "F-02"
asset: "grading-api"
environment: "staging"
commit: "example-commit-id"
category: "sca"                # sast | sca | secret
source_tool: "chosen-sca-tool"
affected_component:
  package: "example-parser"
  resolved_version: "1.3"
  advisory: "TRAINING-ADV-001" # Illustrative ID, fictional
  dependency_path: "grading-api -> example-client -> example-parser"
analysis:
  runtime_present: true
  applicability: "under-investigation"
  evidence_sanitized: true
  risk_priority: "to-be-triaged"
remediation:
  action: "Evaluate safe compatible update"
  owner: "backend-team"
  retest_status: "pending"
```

For SAST findings, replace `affected_component` with `file`, `rule_id`, `source`, `sink`, conditions, and fix. For secret findings, record **credential type, redacted ID/location, owner, and revoke/rotate status**, keeping raw values out of YAML. The example advisory and dependency IDs apply solely to this exercise.

## 12. Self-Check Exercises

**Question 1.** A Semgrep rule reports a string from `@RequestParam` reaching `EntityManager.createNativeQuery(...)`. The dependency tree shows zero CVEs. How do you proceed?

**Guidance:** Verify the data path and query construction, checking for parameter binding or context-right sanitizers. If concatenated into SQL, fix the code and add regression tests. Clean SCA results do not alter application code flaws.

**Question 2.** A scanner flags a CVE on a transitive JAR in Spring Boot, yet the related Controller already uses parameter binding. Can you close the finding right away?

**Guidance:** No. Parameter binding addresses a code flaw, not library vulnerabilities inside advisories. Cross-check resolved version, advisory, artifact, and flaw conditions; then upgrade, mitigate, or document evidenced not-applicable.

**Question 3.** A real token was once committed to a merged branch. In a newer commit, code switches to an environment variable and secret scanning goes clean. Is the finding completely resolved?

**Guidance:** No. Revoke/rotate the old token, audit commit history and distributed copies, inspect access logs, and block recurrence. "Current HEAD scans clean" does not invalidate exposed secrets.

**Question 4.** A `"<EXAMPLE_API_KEY>"` string inside test docs gets flagged by a scanner. What should you do?

**Guidance:** Verify safe context, confirm it is not a real credential, document false-positive rationale, or tweak the fixture to stop noise. Never expose real values during verification.

**Question 5.** ZAP DAST finds zero flaws on staging APIs. Does that permit skipping SCA or secret scans?

**Guidance:** No. ZAP observes behavior on reachable endpoints; it neither inventories dependencies/CVEs nor inspects commit history for leaked credentials.

## 13. Pre-Closure Checklist for an Alert

- [ ] Identified **root-cause category**: code flaw, dependency, or secret; if multiple exist, split remediation tasks.
- [ ] Recorded owner, repository, commit, build/release, and relevant environment.
- [ ] For **SAST**, documented code path/flaw conditions, verified controls, and regression tests.
- [ ] For **SCA**, recorded package identifier, resolved version, dependency path, trusted advisory, and runtime scope.
- [ ] For **secrets**, redacted values in reports; confirmed revoke/rotate status and exposure assessment for real credentials.
- [ ] Avoided concluding solely from severity/CVSS or finding counts.
- [ ] False positives/not-applicable verdicts have technical rationale and verifier; accepted risks carry approval and review deadline.
- [ ] Retested fixes with the **matching tool category** plus build/behavioral tests where needed.
- [ ] Verified CodeQL/Semgrep covered all modules/languages; SCA used resolved dependencies; secret scans covered policy-defined commits/artifacts.
- [ ] Stored reports, SBOMs, and scanner logs with restricted access and no usable credentials.
- [ ] Quality gates define clear rules for new findings, legacy findings, exceptions, and re-checking when new advisories emerge.

**Key takeaway:** To handle alerts accurately, first ask **"what is actually wrong?"** If the app handles untrusted data unsafely, fix **code**. If a used component runs an affected version, fix the **dependency**. If a credential-granting value surfaced outside secure storage, treat it as a **credential incident**, even after cleaning the code. Combining SAST, SCA, secret scanning, scoped behavioral tests, and CI/CD lets DevSecOps teams turn tool signals into verifiable, auditable action.
