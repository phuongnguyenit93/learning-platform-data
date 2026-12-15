# Security Hotspots in Static Analysis: Identifying Sensitive Points and Context-Based Review

## 1. Why Are Security Hotspots Important?

A Java/Spring Boot learning platform team runs static analysis prior to merging a pull request. The tool flags code snippets using cryptographic APIs, CORS configuration, random number generation, and user-data logging. All are labeled **security hotspots**. The team lead asks: “There are four hotspots—does that mean the system has four vulnerabilities?”

**Not necessarily.** A cryptographic API call might be used completely properly; a broad CORS configuration might be a well-grounded decision in an application serving only public data; a `Random` call might generate simulation ordering unrelated to security. Yet those exact same constructs, in a different context, can leak credentials, broaden unauthorized access, or let attackers predict tokens.

This is the purpose of a **security hotspot**: **to pinpoint security-sensitive code or configuration locations where a human must inspect the context before reaching a conclusion**.

Security hotspots should neither be handled by blindly rewriting everything nor dismissed with a single click of “Safe” just to clean up a dashboard. A sound review must explain **what the code does, what data passes through, who can influence it, what security assumptions apply, whether the risk is real, and what evidence supports the conclusion**.

In the **Static analysis** chapter of the **SECURITY_SECURITY_ASSURANCE** module, hotspot review is a link in **continuous security assurance**: connecting risk scenarios and security requirements to controls in source code, verification evidence, audits, and finding remediation across development and operations.

### Learning Objectives

After this lesson, you will be able to:

1. Define a security hotspot and distinguish it from a vulnerability finding, code smell, false positive, and risk acceptance.
2. Read a hotspot accurately: rule, location, context, data source, sink, code version, and inspection scope.
3. Perform an evidence-based review process, from understanding functionality to assigning status and actions.
4. Evaluate Java/Spring Boot examples involving cryptography, randomness, CORS, CSRF, logging, redirects, SSRF, and authorization.
5. Document review outcomes sufficiently for auditing and link them to requirements, controls, tests, and builds/releases.
6. Design CI/CD rules and hotspot governance metrics without equating quality to raw alert counts.

## 2. Foundational Concepts

**Static application security testing (SAST)** analyzes source code, bytecode, or related artifacts to find patterns that may affect security without necessarily running the application. Tools organize rules and result types differently: warnings, issues, vulnerabilities, security hotspots, or equivalent labels.

A **security hotspot** indicates that code uses a **security-sensitive operation or configuration**, requiring **manual context-based review**. It **does not by itself assert** that the code contains an exploitable weakness.

| Concept | Meaning | Appropriate action |
|---|---|---|
| **Security hotspot** | Code location requiring reviewer assessment of safety in context | Review code, data flow, requirements, and controls; record conclusion |
| **Vulnerability finding** | Tool or reviewer identifies a substantiated security weakness | Verify, prioritize, fix/mitigate, and retest |
| **Potential vulnerability** | Signs of a vulnerability, though exploitability or applicability is unclear | Triage with evidence; do not state with certainty |
| **False positive** | Alert erroneously asserts or misidentifies a case within inspected scope | Record dismissal rationale and control rules/suppressions |
| **Safe after review** | Sensitive location inspected; usage meets security criteria | Record scope, rationale, reviewer, and evidence |
| **Remediated hotspot** | Sensitive construct changed/removed, verified against criteria | Review diff and retest/rescan matching build |
| **Risk acceptance** | Authorized risk owner permits a known risk under defined conditions | Record approval, scope, controls, expiry, and triggers |
| **Code smell** | Indicator of code maintainability/design, not necessarily a security flaw | Address per software quality and practical impact |

### Note on Status Names

Different tools provide statuses such as “To Review,” “Reviewed,” “Safe,” “Fixed,” “Acknowledged,” or other conventions. **Do not assume a button or status in a tool carries identical security meaning across all products/versions.** Organizations must standardize internal definitions: when something counts as reviewed, when a vulnerability is confirmed, and when a risk decision is valid.

### Hotspots Are Signals, Not Conclusions

A hotspot on `SecureRandom` may be accurate and safe when generating tokens; a hotspot on `java.util.Random` may pose no issue when randomizing display order. Yet if `Random` generates password reset codes, it requires investigation and will likely be confirmed as a vulnerability.

Static rules generally cannot see full business intent, data sensitivity, access policies, runtime configuration, or external control layers. Thus, hotspot review must combine **system context** with **supplemental verification methods**.

## 3. Relationship Between Security Hotspots, Risk, and Security Assurance

The goal of security assurance is not “zero warning icons remaining,” but having sufficient basis to conclude security objectives are met within a defined scope.

An example traceability chain:

**Risk scenario → Security objective → Requirement → Control → Sensitive code → Hotspot review → Evidence → Finding/decision → Monitoring.**

```mermaid
flowchart TD
    A["Risk: attacker guesses password recovery token"] --> B["Objective: token unpredictable within validity window"]
    B --> C["Requirement: generate token with CSPRNG, TTL, and single-use"]
    C --> D["Control: token generator + storage/verification policy"]
    D --> E["Static analysis flags random API"]
    E --> F{"Context-based review"}
    F -->|Safe, sufficient evidence| G["Reviewed safe + claim/evidence"]
    F -->|Weakness found| H["Vulnerability finding"]
    F -->|Insufficient info| I["Needs investigation / owner"]
    H --> J["Fix + regression/security tests"]
    J --> K["Retest + update evidence"]
    I --> F
    G --> L["Monitor code/config changes"]
    K --> L
```

Hotspot reviews produce **design and implementation evidence** for security controls. A valuable conclusion must answer:

- Which code is being examined, at which revision?
- Which business flow does the function belong to, and what assets does it protect?
- What conditions make this code safe or dangerous?
- Which data sources, paths, and control layers were inspected?
- What tests or configurations support the conclusion?
- Who reviewed it; what assumptions and gaps remain?
- When design or threat models change, must the conclusion be revisited?

## 4. Why Tools Detect Hotspots Without Auto-Concluding

Static analyzers typically detect **security-sensitive APIs** or **security-sensitive configurations**. Examples:

- Random number or token generation.
- Encryption, hashing, signing, or key management.
- CORS, CSRF, cookies, and security headers.
- Writing files, fetching URLs, reading content from external sources.
- Deserialization, XML processing, HTML/templates, or command execution.
- Logging, displaying exceptions, and storing sensitive data.
- Authentication, authorization, TLS certificate checks.

The exact same code snippet can behave very differently depending on **data flow, threat model, and runtime configuration**.

### Example of a Snippet That Can Be Safe or Unsafe

```java
Random random = new Random();
int value = random.nextInt(1000000);
```

| Context using `value` | Preliminary assessment |
|---|---|
| Showing a random question in a demo UI | Usually does not require cryptographic unpredictability |
| Generating a password recovery code for real users | Unsuitable if using a non-security generator |
| Generating temporary filenames in a sensitive-data flow | Must assess guessability, collisions, and access rights; may be unsafe |
| Generating a request ID for log correlation | Assess uniqueness, trust boundaries, and guessability requirements; do not automatically treat as a secret |

Conclusions cannot rest solely on the keyword `Random`. Reviewers must inspect **what the value is used for, who can observe it, what asset it protects, and whether secrecy/unpredictability is required**.

### Limitations of Static Analysis

| Limitation | Review implication |
|---|---|
| Lacks full business intent | Needs requirements or feature-owner explanation |
| Insufficiently deep taint/data flow | Must examine callers, callees, and entry sources |
| Reflection and dynamically generated code | Needs review of framework wiring, plugins, serialization, runtime |
| Environment-specific configuration | Dev/staging/prod may differ |
| Authorization in another layer | A code path cannot be judged independently of policy enforcement |
| Shifting threat conditions | “Internal” today could become a public endpoint tomorrow |
| Rule and analyzer updates | Alerts can appear/vanish due to rule versions, not safer code |
| Tests do not cover every branch | Passing tests do not prove no vulnerabilities exist outside test scope |

**No alerts does not mean no vulnerabilities.** Hotspots are one signal in an assurance suite, needing coordination with threat modeling, code review, testing, and operational monitoring.

## 5. Foundational Questions When Reviewing a Hotspot

Before clicking “Safe” or editing code, a reviewer should answer in order:

1. **What did the rule detect?** Which security property is affected, and how are safe vs dangerous cases described?
2. **What code is this?** Relevant repository, module, file, method, commit, branch, and build.
3. **In what context does this location run?** Build-time, test, development, production, scheduled job, or internal tool?
4. **What data is processed?** Public, internal, credentials, personal data, exam grades, user-supplied files.
5. **Is the data source trusted?** User input, HTTP headers, queues, databases, files, third-party APIs, configs, or secret stores.
6. **Who can trigger this code?** Learners, instructors, admins, internal workloads, Internet clients, or compromised accounts.
7. **Is a trust boundary crossed?** Browser → API, API → worker, service → database, tenant A → tenant B.
8. **Where are the controls?** Authorization, validation, sandboxing, TLS, input limits, policies, logging, rate limiting.
9. **Do controls apply to every path?** Exports, batches, caches, async jobs, admin paths, and error paths.
10. **What evidence confirms the conclusion?** Call graph review, configs, tests, runtime traces, CI, audit events.
11. **What are the limitations of the conclusion?** Untested special tenants, plugins, environments, or feature flags.
12. **Who has decision authority?** Code reviewer, security reviewer, service owner, and risk owner depending on risk level.

These questions turn a hotspot into a **methodical review**, avoiding two extremes: superficial guesses or demanding rewrites of every sensitive line without assessing impact.

## 6. Auditable Security Hotspot Review Process

### Step 1 — Record the Hotspot

Collect rule ID, description, file, location, source revision, tool version, scan timestamp, project/branch, and status. If the pipeline analyzed a snapshot different from the target release, record that limitation immediately.

### Step 2 — Identify Assets and Security Requirements

Clarify the relevant endpoint/feature, sensitive data, security objectives, and acceptance criteria. If requirements are missing, the review is an opportunity to flag the gap.

### Step 3 — Trace Data Flows and Execution Paths

From input entry to the sensitive operation, examine callers/callees, exception handling, workers, caches, and conditional branches. Do not look only at the three lines highlighted by the scanner.

### Step 4 — Analyze Risk Conditions

Articulate a concrete scenario: which actor, what input, what privileges, what conditions, and what impact. Link CWE/OWASP where appropriate; distinguish real vulnerabilities from generic indicators.

### Step 5 — Verify Controls and Assumptions

Do code/config/design provide adequate controls? Can controls be bypassed? Do they rely on unverified assumptions like “internal only,” “callers are always trusted,” or “nobody sends weird values”?

### Step 6 — Choose a Decision and Document Rationale

- **Safe within reviewed scope:** sufficient evidence that usage is appropriate.
- **Vulnerability confirmed:** weakness requiring management as a security finding.
- **Needs investigation:** insufficient information; assign owner, deadline, and needed evidence.
- **Risk acceptance/exception:** known risk accepted under proper authority, with conditions/expiry.

Depending on the tool, technical statuses may not map 1:1 to these four labels. Use an issue/risk register to keep decision meanings unambiguous.

### Step 7 — Fix and Verify When Needed

If a vulnerability is found, file a ticket linked to the hotspot, fix the root cause, re-run tests/scans, inspect the release artifact, and verify finding closure. If decided safe, store rationale, tests/configs/ADRs, and re-review triggers.

### Step 8 — Monitor Change Impact

When sources, callers, feature flags, permissions, or exposure change, prior conclusions may no longer hold. Maintain reopen/re-review policies for affected hotspots.

```mermaid
flowchart TD
    A["SAST generates security hotspot"] --> B["Identify rule, version, and code scope"]
    B --> C["Assets, requirements, trust boundaries"]
    C --> D["Review source, call chain, config, and controls"]
    D --> E{"Sufficient evidence?"}
    E -->|No| F["Needs investigation: owner, deadline"]
    F --> D
    E -->|Yes| G{"Does usage have a weakness?"}
    G -->|No| H["Reviewed safe: rationale + evidence"]
    G -->|Yes| I["Vulnerability finding + risk triage"]
    I --> J["Fix / mitigate / accepted exception"]
    J --> K["Retest code, config, and build"]
    K --> L["Close finding or continue tracking"]
    H --> M["Store review, monitor changes"]
    L --> M
```

## 7. Example 1 — Randomness and Security Tokens in Java

### 7.1. Hotspot: Using a Non-Security Generator

Suppose a service sends a verification code for password resets:

```java
// Unsuitable for generating authentication secrets or recovery tokens.
Random random = new Random();
String resetCode = String.format("%06d", random.nextInt(1_000_000));
```

The snippet has a sensitive point: `java.util.Random` is a general statistical/simulation generator, **not a cryptographically secure pseudorandom number generator (CSPRNG)**.

If `resetCode` protects an account, evaluate:

- Can an attacker guess or brute-force the code?
- Does the code have a TTL, attempt limit, and binding to the user/action?
- Is it single-use and invalidated afterward?
- Is the code logged, placed in URLs, sent to analytics, or stored plaintext long-term?
- Is there brute-force risk even with a CSPRNG because the code is only six digits?

With the same `Random` used to pick an illustrative question in a non-security lesson, the verdict may be **safe after review**. For a reset code, manage it as a vulnerability or design defect per criteria.

### 7.2. Better Design Direction

```java
private static final SecureRandom RNG = new SecureRandom();

String resetCode = String.format("%06d", RNG.nextInt(1_000_000));
// Must add TTL, attempt limits, user/action binding,
// single-use enforcement, and secure storage; CSPRNG alone is insufficient.
```

This illustrates **only part of a control**, not a complete password-reset design. A CSPRNG does not eliminate brute-force risk for short codes. For long tokens, generate random bytes with sufficient entropy, encode them into URL-safe strings, and protect the token lifecycle properly.

### 7.3. Evidence and Decisions

| Case | Potentially appropriate decision | Required evidence |
|---|---|---|
| Random used to order recommendation lists | Safe within feature scope | Data flow and requirements do not demand unpredictability |
| Random generates password reset codes | Confirm vulnerability/require fix | Call chain, auth requirements, threat scenario |
| SecureRandom creates tokens without attempt limits | Needs further review of full flow controls | Design doc, rate-limit tests, token-lifecycle tests |
| Token used in tests and excluded from production runtime | Scope-specific safe/no production impact per evidence | Build scope, test config, runtime inventory |

## 8. Example 2 — Cryptographic APIs and Intended Purpose

Cryptography hotspots cannot be resolved solely by algorithm name. You must determine **intended purpose, assets, key management, mode of operation, and context**.

### 8.1. Hashing May Be Valid or Invalid

```java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
byte[] hash = digest.digest(inputBytes);
```

SHA-256 may be suitable for checksums or content identifiers in certain cases, yet **unsuitable for storing user passwords via a single fast hash without proper password hashing mechanisms**.

| Purpose | Review questions |
|---|---|
| File integrity check | Where is the reference digest obtained and verified from? Is tamper resistance needed or only accidental corruption detection? |
| Password storage | Is a dedicated password hashing function with unique salts and appropriate cost parameters used? |
| Message authentication | Is a keyed MAC/signature needed rather than an unkeyed hash? |
| File deduplication | Are collision risks and access rights to hashes/data addressed? |

Do not label every SHA-256 hotspot dangerous. Yet never mark “safe” when teams use an unkeyed digest as an authentication mechanism without a threat model.

### 8.2. Encryption and Key Management

Hotspots can appear when code:

- Selects an encryption algorithm/mode.
- Generates an IV/nonce.
- Creates or loads encryption keys.
- Skips certificate validation.
- Writes custom cryptography instead of evaluated libraries.

Reviewers must ask:

1. Is the problem encryption, integrity, signature, or password hashing?
2. Do the algorithm and mode conform to standards/organizational policy?
3. What are the nonce/IV uniqueness/unpredictability requirements, and are they met?
4. Where do keys come from; how are rotation/revocation and access permissions handled?
5. Is authenticated encryption or integrity protection present when required?
6. Can error paths leak ciphertext, plaintext, keys, or oracle-enabling messages?

A crypto statement can **look right yet belong to a flawed design**—for instance, using AES-GCM while reusing nonces under the same key. Evidence must look beyond a single `Cipher.getInstance(...)` line.

## 9. Example 3 — CORS in Spring Boot

**CORS (Cross-Origin Resource Sharing)** is a browser policy controlling cross-origin response reads in applicable cases. It is **not a replacement for server-side authentication or authorization**.

### 9.1. Configuration Requiring Review

```java
@CrossOrigin(origins = "*")
@RestController
class PublicCourseController {
    // Illustrative endpoint returning public course catalog data.
}
```

A wildcard origin is a security-sensitive configuration. Questions to answer:

- Does the API return only public information, or does it include learner/tenant data?
- Does the browser send cookies or any credentials?
- Are other origins permitted to read responses?
- Does any endpoint on the same controller return sensitive data?
- Is CORS defined consistently across the gateway, Spring MVC, and Spring Security?
- Is allow-credentials configured alongside appropriate, bounded origin logic?

**If the endpoint truly returns only public data and uses no credentials**, broad CORS may be acceptable by design. If the controller also exposes personal information, access must be protected and configuration evaluated more strictly.

### 9.2. Allowlist Design When Needed

```java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(
        List.of("https://app.example.org", "https://admin.example.org")
    );
    config.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
    config.setAllowedHeaders(List.of("Authorization", "Content-Type"));
    config.setAllowCredentials(false); // Example API using bearer tokens; review separately.

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
```

The snippet above only illustrates configuration, omitting full Spring Security filter-chain wiring and application-specific policies. Domains are hypothetical examples. Setting `allowCredentials(false)` **does not prove** the app never uses cookies or tokens on other paths; actual authentication flows must be reviewed.

### 9.3. Evidence

- Data classification and API catalog.
- List of permitted origins and business rationale.
- Production-environment security configuration.
- Integration tests with valid and invalid `Origin` headers.
- Tests proving server-side authorization still denies unauthorized requests even when not sent from a browser.

**CORS does not block every client.** A script or raw HTTP client is not constrained by browser cross-origin read controls like a web page; server-side permissions must stand independently.

## 10. Example 4 — CSRF and Spring Security Configuration

Hotspots frequently appear when code disables CSRF protection:

```java
http.csrf(csrf -> csrf.disable());
```

One cannot immediately conclude this is a vulnerability or safe configuration. **CSRF risk depends on how browsers automatically attach credentials and whether another website can trigger state-changing requests.**

| Context | Review direction |
|---|---|
| Web app using session cookies to authenticate state-changing requests | Appropriate CSRF protection required; disabling can be dangerous |
| API accepting only bearer tokens explicitly attached in `Authorization` and rejecting ambient credentials | May have basis to disable CSRF for a defined endpoint set if threat model confirms |
| Hybrid cookie and bearer API | Must clearly partition protection mechanisms per endpoint/security filter chain |
| Public endpoint performing significant state changes | Assess request abuse, rate limiting, and business authorization, not just CSRF |
| Stateless service using Basic Auth or browser auto-sent cookies | A “stateless” label alone does not prove zero CSRF risk |

### Points to Inspect

1. Do browsers authenticate via cookies/sessions, HTTP Basic, client certificates, or JS-attached tokens?
2. Are any state-changing endpoints called from browsers?
3. How are `SameSite`, CORS, CSRF tokens, and session handling actually configured?
4. Are there filter chains/routes outside the reviewed configuration?
5. Are there fail-open conditions or bypasses via alternate HTTP methods, multipart/form, or GraphQL?

**Concluding “CSRF disabled is safe” is valid only after proving authentication and endpoint scope assumptions.** If switching to cookie-based sessions later, re-review is mandatory.

## 11. Example 5 — Logging and Sensitive Data

### 11.1. Sensitive Code Snippet

```java
log.info("Login request: {}", request);
```

If `request`'s `toString()` method includes passwords, tokens, emails, or personal info, this can expose data via logs. Conversely, if the object contains only non-sensitive metadata, the logging statement may be acceptable after review.

### 11.2. Questions to Answer

- What data appears in the object when rendered in real logs?
- Does Lombok/record/generated `toString()` include secrets?
- Where are logs sent: console, file, SIEM, cloud logging, support dashboards?
- Who has read access, what is retention, and are masking/redaction and log exports controlled?
- Do log levels change by environment or debugging flags?
- Are headers like `Authorization`, session cookies, signed URLs, or reset tokens logged?
- Can logging user input cause log injection, newline forgery, or unsafe formatting?

### 11.3. Improvement Direction

```java
log.info(
    "login_attempt correlationId={} principalRef={} outcome={}",
    correlationId,
    safePrincipalReference,
    "DENIED"
);
```

This illustrates **selective structured logging**, avoiding logging raw requests. `safePrincipalReference` must follow data-minimization policies and not expose accounts unnecessarily. Security audit events may require deeper details, yet must go to access-controlled channels with appropriate integrity and retention.

### 11.4. Appropriate Evidence

Code review and unit tests for redaction; sample logs from integration tests with fake secrets; log exporter config; access permissions and retention; verification that tokens/PII do not appear in scoped log streams.

**Do not review source code alone.** An external filter, proxy, or exception mapper outside the method might automatically log full requests/responses, defeating data-minimization goals.

## 12. Example 6 — External URL Calls and SSRF Risk

A service generating thumbnails or importing documents takes a URL from users and downloads content:

```java
@PostMapping("/api/import")
public ImportResult importFromUrl(@RequestParam String url) {
    return importService.downloadAndProcess(URI.create(url));
}
```

The controller snippet alone is a **hotspot requiring data-flow review**—it does not yet prove Server-Side Request Forgery (SSRF). However, if `downloadAndProcess` lets clients control the target destination unrestricted, the service can be abused to reach internal addresses or metadata services.

### Review Questions

- Is the URL user-entered or drawn from a fixed partner list?
- Which schemes and hosts does the application allow?
- Are DNS resolution, internal/link-local IPs, and redirect chains checked?
- If DNS changes between verification and connection, are anti-bypass controls present?
- Do requests carry credentials, tokens, or internal headers outbound?
- Are download size, timeout, redirects, and content types limited?
- Does the worker processing downloaded files run in a sandbox with least privilege?
- Is there an egress network policy preventing connections outside permitted scope?

### Risk-Reducing Design

A generally sound approach is **allowlisting trusted target hosts** and verifying connections across multiple layers, handling redirects cautiously, not automatically forwarding secrets, bounding timeouts/sizes, and enforcing egress network controls. If the system genuinely must fetch arbitrary URLs, an appropriate threat model and isolated environment are required.

### Evidence

- Data-flow diagram: actor → API → downloader → network.
- Code/config review of validation, DNS/redirects, and HTTP client.
- Actual egress policy and IAM restrictions.
- Negative tests using simulated internal test targets in an authorized environment, never calling real out-of-scope metadata endpoints.
- Test results for error handling and download limits.

**It remains a hotspot until evidence establishes risk conditions.** If inspection confirms an attack path, open a vulnerability finding and remediate rather than merely marking “reviewed.”

## 13. Example 7 — TLS and Certificate Verification

A codebase may construct custom HTTP clients, trust managers, or hostname verifiers. This is sensitive because server identity authentication and anti-spoofing channel protections can be disabled.

### Typical Dangerous Configuration

```java
// Pseudocode illustrating a flaw to look for during review.
hostnameVerifier = (hostname, session) -> true;
```

If this verifier is actually used in production TLS connections, accepting every hostname removes part of server identity verification and raises man-in-the-middle risk. Yet verify the code path and where the config applies rather than assuming every file containing this lambda runs in production.

### What Reviewers Must Determine

- Is this the actual HTTP client path wired by dependency injection?
- Is some code used only in unit tests or local development?
- Could any profile/feature flag accidentally enable it in production?
- Are certificate chain validation and hostname verification properly enforced?
- Are truststores and certificate rotation managed?
- Which requests carry personal data, tokens, secrets, or administrative privileges?

If connecting to a service with an invalid certificate is needed, **never use “trust all” as a long-term solution**. Fix the certificate setup, trust anchor, or integration deployment per policy.

### Evidence

TLS client configuration, environment profiles, live connection tests against untrusted certificates/wrong hostnames, runtime properties, and review of test-only vs production paths.

## 14. Example 8 — Object-Level Authorization and Multi-Tenant Access

While static analysis tools can highlight certain security-sensitive code, **business authorization** flaws often require domain knowledge to confirm.

Example:

```java
@GetMapping("/api/results/{resultId}")
public ResultDto getResult(@PathVariable UUID resultId) {
    return resultService.findById(resultId);
}
```

At the controller, no object-level permission check is visible. One cannot conclude from method name alone: `resultService.findById` might enforce it internally, or might not.

Reviewers must trace:

1. Where does security context/identity originate?
2. How does the backend determine `resultId`'s tenant and the user's permissions?
3. Does the repository scope by tenant?
4. Do export, cache, batch, or job paths use the same service while bypassing policy?
5. Are wrong-tenant requests denied before data is read/returned?
6. Are there tests for learners, teachers, and admins against out-of-tenant objects?

A clearer expression of design intent:

```java
@GetMapping("/api/results/{resultId}")
public ResultDto getResult(
        @PathVariable UUID resultId,
        Authentication authentication) {
    return resultService.findAuthorizedResult(
        authentication, resultId
    );
}
```

The method name `findAuthorizedResult` is only a hint; **it does not by itself prove permission enforcement**. Evidence requires reviewing the actual policy code, negative tests, and checking side effects (no unauthorized exports/jobs/files created).

In security assurance, hotspot reviews can uncover business-logic findings **with no CVE or direct SAST rule**. This is why reviews must never be limited solely to tool alerts.

## 15. Substantiated “Safe” vs Unsubstantiated “Safe”

### 15.1. Example of a Substantiated Safe Conclusion

Hotspot: `Random` in `LessonSuggestionDemo`.

Reviewer confirms:

- The value affects only display ordering of suggestion cards in the tutorial module.
- It is never used as a credential, session, token, key, nonce, or authorization decision.
- The code path runs in a public feature with no sensitive data side effects.
- Tests and code references confirm these bounds at commit `C`.
- The feature owner confirms requirements do not demand unpredictability.

Reasonable conclusion: **Safe within reviewed scope**, with commit, call graph/evidence, reviewer, and trigger if random values are ever used for authentication later.

### 15.2. Example of an Unsubstantiated Conclusion

Hotspot: disabling CSRF in Spring Security.

Note: “The app is a REST API so it doesn't need CSRF.”

Missing facts:

- Does the REST API use cookies/sessions or Basic Auth auto-sent by browsers?
- Are any endpoints called by browsers and state-changing?
- Does `csrf.disable()` apply to the entire filter chain or one API?
- Is there test/architecture evidence confirming no ambient credentials?

Appropriate status is **Needs investigation** or a finding if a weakness is confirmed. A one-line comment must not count as sufficient approval evidence.

### 15.3. Example of Risk Acceptance (Not “Safe”)

A team finds a logger writing sensitive metadata, yet cannot change it immediately due to operational constraints. If an authorized risk owner grants temporary acceptance, the record needs scope, impact, controls (restricted log access, shortened retention, masking), expiry, and a remediation plan. This is **accepted residual risk**, **not “safe.”**

If the tool lacks granular statuses, an issue/risk register must preserve this distinction. Never use “Safe” to mask an unfixed or waived vulnerability.

## 16. Distinguishing Hotspot Review from Other Verification Activities

| Activity | Primary question | Strengths | Limitations |
|---|---|---|---|
| **Security hotspot review** | Is this usage of sensitive code safe in the examined context? | Forces contextual inspection, reduces mechanical rewrites | Depends on system knowledge and evidence |
| **SAST vulnerability analysis** | Does a pattern/data flow indicate potential control violation? | Large-scale analysis, early in SDLC | False positives/negatives and coverage limits |
| **Code review** | Does the diff match logic, requirements, and policy? | Incorporates domain knowledge | Easy to miss issues without checklists/risk focus |
| **Threat modeling** | Who can do what via which attack paths? | Views full architecture and trust boundaries | Does not prove implementation correctness |
| **DAST/API tests** | How does the running app respond when probed? | Verifies real behavior in tested scope | Covers only tested paths |
| **SCA/dependency review** | Which advisories affect dependencies? | Manages component vulnerabilities | Does not understand full business logic |
| **Penetration testing** | Can conditions be chained into attack paths? | Uncovers cross-layer/contextual issues | Point-in-time, costly, and scoped |
| **Audit/assurance review** | Are claims/controls backed by trustworthy evidence and decisions? | Traceable, independent, risk-governed | Depends on evidence quality and freshness |

Combine activities by risk. For example, SAST flags a CORS hotspot; architecture review identifies origins/cookies; integration tests verify responses; audits match approvals against the running release.

## 17. Establishing Ownership and Hotspot Management Workflows

### 17.1. Roles

| Role | Responsibility |
|---|---|
| **Developer/feature owner** | Understands code paths, data flow, requirements; proposes fixes and evidence |
| **Code reviewer/tech lead** | Checks soundness of reasoning, source/diff, and scope |
| **AppSec/security reviewer** | Guides threat scenarios, safety criteria, and risk prioritization |
| **Service owner** | Ensures findings, remediation, and tests are completed in the service |
| **Risk owner** | Decides residual risk/exceptions within authority—not AppSec by default |
| **Platform/DevOps** | Operates analyzers, CI, rule sets, credentials, retention, and reports |
| **Audit/assurance reviewer** | Samples records, evidence quality, and decision validity |

### 17.2. Authorization to Mark “Safe”

Do not allow anyone to click “Safe” on any hotspot without accountability. A policy can specify:

- Reviewers must understand the code and requirements.
- For sensitive areas (cryptography, authentication, authorization, data export), require an additional security-qualified reviewer.
- Code authors can supply evidence, yet high-risk decisions require appropriate independence.
- Reviews lacking evidence do not count as complete.
- If a confirmed vulnerability exceeds risk appetite, route it to triage/remediation and release gate authority.

Review rigor must remain proportional to impact, avoiding unnecessary friction on low-risk hotspots.

## 18. Integrating Security Hotspots into CI/CD Workflows

Hotspot reviews work best **close to when code changes** while retaining traceability to releases.

### 18.1. Pull Request Workflow

1. Analyze the exact commit/branch or pull request.
2. Surface new/unreviewed hotspots and rule metadata.
3. Identify owners, changed source/config types, and impact scope.
4. Reviewers analyze data flows and security requirements.
5. If safe, record rationale/evidence in the tool or linked issue.
6. If vulnerable, open a finding, prioritize, and test the fix.
7. Record decisions prior to merge per policy, linking CI results to the commit.
8. After merge/release, ensure records remain retrievable and re-checked when code/config changes.

### 18.2. Avoiding Misleading Release Gates

Both extremes are problematic:

- **Blocking every hotspot:** pushes teams to rewrite valid code, create unjustified suppressions, or bypass scanners to cut alerts.
- **Not managing hotspots:** alerts pile up and sensitive points are never inspected.

A sound policy typically distinguishes:

- **New hotspots in changed code**, with clear owners and review deadlines.
- **Critical high-risk hotspots**, requiring review before merge/release.
- **Hotspots reviewed safe**, with evidence and re-review triggers.
- **Confirmed vulnerabilities**, managed under the vulnerability/remediation gate.
- **Insufficient information hotspots**, requiring investigation rather than auto-closing.

Quality gates depend on tool and version; do not claim all SAST systems block “unreviewed hotspots” via the same mechanism. Organizations can enforce controls through tool APIs, ticket workflows, or external CI policies.

```mermaid
flowchart TD
    A["PR commit + SAST run"] --> B["Hotspot inventory: new/existing"]
    B --> C{"New hotspot in mandatory review scope?"}
    C -->|No| D["Create backlog + owner per policy"]
    C -->|Yes| E["Reviewer: rule, data flow, threat model"]
    E --> F{"Conclusion"}
    F -->|Safe within scope| G["Save rationale + evidence"]
    F -->|Confirmed vulnerability| H["Fix / mitigate / risk process"]
    F -->|Unknown| I["Needs investigation, owner, deadline"]
    H --> J["Security regression tests + rescan"]
    I --> E
    G --> K["Release gate: evidence and approvals"]
    J --> K
    D --> K
    K --> L["Release artifact + monitoring"]
```

## 19. Baselines, False Positives, and Suppression Rules

In a large project, an initial scan can generate hundreds of hotspots. Forcing immediate review of all at once encourages box-ticking. **Baselines** separate pre-existing alerts from hotspots introduced by new changes without erasing responsibility for legacy risk.

### 19.1. Proper Baselining

- Record snapshot commit, rule set, analyzer version, and total hotspots.
- Categorize by service, security-sensitive category, exposure, and owner.
- Prioritize reviewing authentication, authorization, payment, data export, key, and secret paths.
- Assign backlog milestones with clear risk owners and authority.
- Apply strict rules for new hotspots in changed code.
- Monitor changes that increase risk on old hotspots.

### 19.2. Suppression Differs from a Safe Decision

**Suppressing** can hide or exclude an alert from tool counts within a scope. It is a tool action, **not proof of safety**.

Before suppressing, ensure:

1. Specific reason tied to the rule/case.
2. Minimal scope: file, rule, method, or issue—do not disable entire rulesets unnecessarily.
3. Reviewer/approver and accountability.
4. Evidence supporting false positive or safe usage.
5. Expiry/re-review trigger if context can shift.
6. Verification that suppression does not hide other findings under similar rules.

An ill-fitting rule can be reconfigured at project level, yet decisions must rely on data regarding false positives, coverage, and risk—not solely on shrinking alert counts.

## 20. Review Matrix for Common Hotspot Categories

| Hotspot category | Risk scenario to examine | Evidence to inspect | When escalated review is required |
|---|---|---|---|
| **Random/token** | Predictable token, brute force | Data flow, TTL, token policy, tests | Auth tokens, password resets, signing secrets |
| **Cryptography** | Weak mode, nonce reuse, key exposure | Threat model, crypto config, key lifecycle | Encrypting sensitive data or message authentication |
| **CORS** | Out-of-policy cross-origin reads | API data classification, security filters, browser tests | APIs using cookies/credentials and personal data |
| **CSRF** | Browser triggers unwanted side effects | Auth flow, cookie/session, endpoint tests | Disabling CSRF in apps with ambient credentials |
| **TLS verification** | MITM/impersonation | Truststore, client config, negative TLS tests | Production clients skipping hostname/cert checks |
| **Logging** | PII/secret leak or log injection | Redaction tests, log sink permissions, samples | Logging tokens, passwords, auth headers |
| **SSRF/URL fetch** | Internal network access or exfiltration | URL flow, egress policy, redirect/DNS tests | User-chosen URLs on privileged services |
| **Serialization** | Dangerous behavior from untrusted data | Input origin, allowlist types, parser config | Uncontrolled input deserialization |
| **File handling** | Path traversal, upload abuse, overwriting | Canonical path checks, storage permissions, tests | File creation from user-supplied paths |
| **Command execution** | Running commands under service privileges | Argument/source validation, subprocess environment | Command strings containing external data |
| **Errors** | Stack trace or internal info exposure | Error contracts, response samples, exception mapping | Errors exposing credentials, queries, or topology |
| **Authorization** | Unauthorized cross-tenant/data access | Access matrix, policy implementation, negative tests | Multi-tenant data and admin endpoints |

A general table cannot replace a business-specific threat model. It only helps reviewers **know what information to gather**, never permitting conclusions solely by rule label.

## 21. Standardized Review Records

A review record useful for security assurance should let someone else re-verify the conclusion even if the original reviewer has left the project.

### 21.1. Recommended Metadata

| Field | Content |
|---|---|
| **Hotspot identity** | Tool, rule ID, issue ID, category, tool severity/priority if any |
| **Code scope** | Repo, module, path, method, branch, commit/build, line range |
| **Context** | Feature, endpoint, data type, actor, trust boundary, environment |
| **Security objective** | Risk/requirement/control ID and criteria to satisfy |
| **Sensitive operation** | API/config triggering the hotspot, meaning, and related source/sink |
| **Threat scenario** | How an actor could cause impact if controls fail |
| **Review evidence** | Call graph, code review, configs, tests, ADRs, runtime evidence |
| **Conclusion** | Safe within scope, vulnerability, unknown, or exception |
| **Rationale** | Why evidence is sufficient/insufficient to support the conclusion |
| **Owner/reviewer** | Accountable owner, reviewer, review date |
| **Action** | Remediation, regression test, supplemental evidence, risk review |
| **Limitations/triggers** | Uncovered areas and when review must reopen |
| **Artifact/release linkage** | Commit, CI run, artifact digest, and release if applicable |

### 21.2. YAML Example of a Reviewed Hotspot

```yaml
hotspot_id: "HS-DEMO-014"
tool:
  name: "example-static-analyzer"
  rule: "SECURITY_SENSITIVE_RANDOM_API"
  version: "<analyzer-version>"
scope:
  repository: "learning-platform"
  module: "lesson-suggestion-service"
  source_commit: "<verified-commit>"
  file: "src/main/java/example/LessonSuggestionService.java"
  environment: "production"
context:
  data_classification: "public"
  actors:
    - "authenticated learner"
  sensitive_operation: "Random.nextInt for display ordering"
  output_usage: "Random ordering of non-sensitive recommendations"
  trust_boundary: "API -> public recommendation response"
assessment:
  threat_scenario: "Guessing recommendation order; not used as a security secret"
  decision: "SAFE_WITHIN_REVIEWED_SCOPE"
  rationale: >
    Value is not used for authentication, recovery tokens,
    authorization, cryptographic nonces, or session identity.
  evidence:
    - "code-review://<review-id>"
    - "test-report://<test-id>"
    - "requirement://<requirement-id>"
  limitations:
    - "Must re-review if random value becomes a security token"
owner: "suggestion-service-owner"
reviewer: "authorized-code-reviewer"
reviewed_at: "<review-timestamp>"
release_reference: "<release-or-build-id>"
```

The sample above is **hypothetical data**; URIs and values must be replaced with real evidence. `SAFE_WITHIN_REVIEWED_SCOPE` is an organizational convention to capture rationale, not a mandatory standard status in every tool.

### 21.3. Example of a Hotspot Converted into a Vulnerability

```yaml
hotspot_id: "HS-DEMO-021"
rule: "UNREVIEWED_CSRF_PROTECTION_CHANGE"
security_requirement: "REQ-WEB-SESSION-02"
assessment:
  decision: "VULNERABILITY_CONFIRMED"
  reason: >
    Payment-update endpoint uses session cookies
    yet CSRF protection is disabled in the applicable filter chain.
  evidence:
    - "design://<web-auth-flow>"
    - "test://<csrf-negative-test>"
finding:
  id: "F-WEB-031"
  status: "OPEN"
  owner: "web-platform-team"
  priority: "Per organizational risk assessment"
  remediation:
    - "Configure CSRF protection suitable for session-based requests"
    - "Review all related state-changing endpoints"
    - "Retest in new build and matching production configuration"
review_requirements:
  - "Security reviewer sign-off"
  - "Verified regression tests"
```

Illustrative scenario, not a finding from a live system. If the tool only offers a “Reviewed” label, use tickets to clearly show the **vulnerability remains open and in progress**.

## 22. End-to-End Example: Hotspots in a Multi-Tenant Learning Platform

### 22.1. Context

A Java/Spring Boot platform consists of:

- `identity-service` managing sessions, tokens, and password recovery.
- `learning-api` returning both public content and private learner data.
- `report-service` letting instructors export class gradebooks by class and tenant.
- `document-import-worker` consuming files from a queue and processing asynchronously.
- The system uses a gateway, PostgreSQL, object storage, and centralized logging.

A pull request adds report export features and changes some security configs. SAST generates four hotspots:

| Hotspot | Location | Signal |
|---|---|---|
| HS-01 | `identity-service` | Generates password recovery code with `Random` |
| HS-02 | `learning-api` | `@CrossOrigin(origins="*")` |
| HS-03 | `report-service` | Logs `ExportRequest` at debug level |
| HS-04 | `document-import-worker` | Calls `URI.create(inputUrl)` and fetches document |

### 22.2. Reviewing by Data and Risk

| Hotspot | Questions to verify | Illustrative conclusion |
|---|---|---|
| **HS-01** | Is random code an auth secret and does it have TTL/rate limits? | If used for password resets, fix and test required |
| **HS-02** | Does controller serve only public data? Any cookies/credentials? | Potentially safe if strictly public per reviewed scope; if tenant data, change config |
| **HS-03** | Does `ExportRequest.toString()` include tokens, grades, PII, signed URLs? | Potential vulnerability if sensitive data logged uncontrollably |
| **HS-04** | Who supplies inputUrl? Are redirects, DNS, egress restricted? | Needs investigation until SSRF control evidence exists |

Do not use a blanket “4/4 reviewed” status that obscures differing outcomes: one might be safe, two need fixes, and one needs more information.

### 22.3. Tracing Flows from User to Worker

```mermaid
flowchart LR
    USER["Learner / Teacher"] --> GW["Gateway"]
    GW --> API["Learning / Report API"]
    API --> AUTH["Authorization policy"]
    API --> Q["Import / Export queue"]
    Q --> WORKER["Worker"]
    WORKER --> OUT["Object storage / External URL"]
    API --> LOG["Logging pipeline"]
    WORKER --> LOG
    AUTH --> DATA[("Tenant database")]
```

A reviewer must assess code sensitivity across the **entire data flow**, including queue payloads, background jobs, and outbound connections. For example:

- HS-03 can be dangerous even if `DEBUG` log level is off in production today, since it may be enabled during troubleshooting.
- HS-04 can be dangerous even though the worker exposes no public HTTP endpoint, because a user can submit requests via the API and queue.
- HS-02 may be acceptable on one public controller without implying other private endpoints share the same traits.
- HS-01 poses risk even when reset codes are emailed, because the guess space is small and vulnerable to brute force without controls.

### 22.4. Making Decisions and Planning

A hypothetical plan:

1. **HS-01:** switch to an appropriate generator and add rate limiting, TTL, and single-use enforcement; open a vulnerability finding if confirmed for auth.
2. **HS-02:** separate public/private APIs cleanly; review CORS and auth in each area, record policies and tests.
3. **HS-03:** replace raw object logging with minimal event metadata, test redaction, inspect log sinks/retention.
4. **HS-04:** determine business requirement for URL fetching, allowlist/egress controls, and test URLs/redirects/DNS in an authorized environment.
5. Link decisions, PRs, tests, CI runs, artifacts/releases, and open risks.
6. Block or escalate per policy if a hotspot becomes a vulnerability affecting sensitive data.

### 22.5. Assurance Matrix

| Claim | Required evidence | Passing criteria |
|---|---|---|
| **CLM-HS-01** — Recovery tokens are unpredictable as required | Code review of generator, token flow, TTL/rate-limit tests | Token and anti-guessing requirements verified |
| **CLM-HS-02** — Browser access follows cross-origin policy | CORS config, API catalog, browser/API tests | Only permitted origins and credentials read matching data classes |
| **CLM-HS-03** — Export logs contain no out-of-policy secrets/data | Fake log samples, redaction tests, access policy | Sensitive data absent on checked log paths |
| **CLM-HS-04** — Downloader rejects out-of-policy destinations | Code/config/egress review, URL/redirect negative tests | Connections outside allowlist denied as required |
| **CLM-HS-05** — Reviews have accountability | Tool records, reviewers, linked tickets/evidence | Every mandatory hotspot has a decision or investigation owner/status |

Conclusions apply only to the **evaluated commit, configuration, and environment**. Changes to authentication flows, logging, or network policies may require re-review.

## 23. Negative Tests and Regression Tests

| Test case | Setup | Expected result |
|---|---|---|
| Random used for recovery | Generate token in test environment and inspect implementation | Uses CSPRNG; token flow enforces TTL/rate limit/single-use |
| Public vs private CORS | Send allowed/disallowed origins to respective endpoints | CORS headers match policy; server-side auth still mandatory |
| CSRF with cookie | Send state-changing request without CSRF token when session cookies are used | Denied per policy; no side effects |
| CSRF stateless path | Test bearer-only flow and unauthenticated requests | No auth bypass; CSRF design clearly justified |
| Sensitive logging | Send request with dummy secret/PII | Dummy secret absent from logs/traces |
| TLS hostname mismatch | Use test server with mismatched hostname | Client rejects unless isolated test-only case |
| Untrusted URL | Provide URL outside allowlist | Import rejected; no network call to forbidden target |
| Redirect to internal destination | Use HTTP test server redirecting to simulated internal target | Does not bypass SSRF controls |
| Unauthorized result read | Tenant A user requests tenant B result | Denied; no data returned or side effects |
| Rule/config change | Alter rule set or security config on test branch | Hotspot/review coverage updated, not blindly inheriting safe |
| Old review after code change | Change `Random` purpose from UI to token | Old safe verdict flagged for re-review |
| CI release evidence link | Verify build has right hotspot review and finding status | Release gate reflects policy, never conflating unreviewed with safe |

**Tests must verify the right claim.** For example, confirming restricted CORS headers does not mean the server blocks unauthorized access. For sensitive APIs, tests should inspect HTTP responses, databases, queues, caches, object storage, and audit logs depending on execution paths.

## 24. Evidence Quality and Interpreting Results

| Criterion | Question | Common weak evidence |
|---|---|---|
| **Relevance** | Does the review directly prove hotspot usage under specific risks? | “Code looks fine” |
| **Completeness** | Were callers, environments, permissions, data flows, and alternate paths checked? | Looking only at the highlighted line |
| **Correctness** | Are safety criteria right for the data type/purpose? | Treating SHA-256 as sufficient to hash passwords |
| **Freshness** | Does the record bind to current commit and config? | Review from old version before auth changes |
| **Provenance** | Are reviewer, tests, tool/rule versions clear? | Dashboard screenshot unlinked to build |
| **Repeatability** | Can someone else re-verify the reasoning and tests? | Only a “Safe” label |
| **Independence** | Is review challenge proportionate to risk? | Author self-approves critical encryption code |
| **Traceability** | Linked to requirements, claims, tests, and releases? | Notes buried in unretrievable chat |
| **Integrity/retention** | Does the record keep edit history and audit retention? | Deleted or overwritten CI/report link |
| **Honest uncertainty** | Are assumptions and unchecked areas stated? | Concluding “100% secure” after one test |

Security assurance **does not require turning every hotspot into a long document**. However, a hotspot involving personal-data encryption or multi-tenant authorization needs deeper evidence than a randomizer for a public UI. Review depth should scale with risk and impact.

## 25. Metrics Measuring Hotspot Review Program Quality

| Metric | Value | Limitation |
|---|---|---|
| **New hotspot review coverage** | % of new hotspots reviewed per policy | Review quantity does not show quality |
| **Time to first review** | Spots unowned areas or growing backlogs | Rushed reviews can yield wrong verdicts |
| **Age of unreviewed hotspots** | Tracks backlog on critical code | Must segment by asset criticality |
| **Verified safe rationale rate** | % of safe conclusions having evidence, scope, and reviewer | Must not incentivize marking safe |
| **Hotspot-to-vulnerability conversion** | Count of reviewed hotspots confirmed as weaknesses | High/low rates both need context |
| **Finding remediation verification** | Were vulnerabilities arising from hotspots retested? | Closed ticket ≠ verified |
| **Re-review trigger compliance** | Were safe decisions impacted by changes re-reviewed? | Depends on code/config/change mapping |
| **High-risk category coverage** | Reviews of crypto, auth, data export, TLS, secrets | Needs complete, current risk catalog |
| **Suppression audit exceptions** | Unjustified/unauthorized suppressions? | Must inspect both tool and repository |
| **CI/rule effectiveness** | Did analyzer scan right scope, commit, languages? | Zero alerts may mean missing scan |
| **Evidence retrievability** | Are records retrievable during audits/incidents? | Requires retention and access control |

**Do not optimize for “0 security hotspots” by dropping rules, turning off scans, or bulk-clicking Safe.** A good program improves review quality, confirms real risks quickly, and preserves verifiable decisions.

## 26. Common Mistakes

| Mistake | Why problematic? | Remedy |
|---|---|---|
| Every hotspot is a vulnerability | Wastes time, breaks valid code, creates noise | Review by threat/context |
| Every hotspot is “just informational” | Security bugs get missed | Establish ownership and review policy |
| Marking Safe for a green dashboard | Lacks evidence; hides vulnerabilities | Rationale, reviewer, audit trail |
| Inspecting only the highlighted line | Misses callers, data, and other controls | Trace data flows/trust boundaries |
| Relying on passing tests without checking scope | Negative paths may be missing | Map claim → test → artifact |
| Assuming CORS replaces authorization | Non-browser clients still hit APIs | Enforce permissions server-side |
| Assuming “stateless” means CSRF is harmless | Basic Auth/cookies can act as ambient credentials | Analyze actual authentication |
| Seeing SHA-256 and calling password storage safe | Fast hashes are unsuitable for passwords | Review purpose, use proper password hashing |
| Banning `java.util.Random` everywhere | Not every context requires secrecy | Distinguish functional vs security randomness |
| Reviewing logging only in source | Agents/proxies can log secrets | Review full logging pipeline |
| Disabling rules due to high false positives | Misses genuinely dangerous cases | Tune rules/suppressions with evidence |
| Treating Safe conclusions as permanent | Code/config/exposure change | Re-review triggers, versioning |
| Marking findings “accepted” without authority | Unmanaged risk persists | Risk owner/approval/expiry |
| Measuring solely by alert counts | Loses sight of security outcomes | Measure coverage, evidence, verification |

## 27. Security Hotspot Review Checklist

### Identify Input Data

- [ ] Exact issue ID/rule ID, source commit, module, file, tool/rule version?
- [ ] Understood which security-sensitive operation the rule detected?
- [ ] Identified whether code runs in production, build, test, or demo only?
- [ ] Located related risk/security requirement or noted the gap?

### Analyze Context and Security Conditions

- [ ] Checked input data, source trustworthiness, and data classification?
- [ ] Identified actors, permissions, tenants, trust boundaries, and business impact?
- [ ] Traced callers/callees, async workers, caches, and error paths where relevant?
- [ ] Checked actual policies and configurations per environment?
- [ ] Evaluated conditions making the hotspot safe or dangerous?
- [ ] Assessed compensating controls and bypass possibilities?
- [ ] Documented unverified assumptions?

### Decision and Evidence

- [ ] Is the conclusion clearly safe, vulnerability, unknown, or exception with rationale?
- [ ] If safe, does rationale specify scope, code/version, and evidence?
- [ ] If vulnerability, are finding, owner, priority, remediation, and retest tracked?
- [ ] If unknown, are owner, deadline, and needed evidence listed?
- [ ] If exception, are risk owner, approval, conditions, expiry, and controls recorded?
- [ ] Are tests/scans/reports bound to the exact commit/build/release and retrievable?
- [ ] Do reviewers have competence and independence commensurate with risk?
- [ ] Are re-review triggers set if usage, data classification, auth, or config changes?

A checklist is a supporting tool. **A “reviewed safe” conclusion is credible only when safety conditions are proven within the defined context**, not after skimming a few lines of code.

## 28. Scenario Exercise

A team developing an API for a multi-tenant learning platform faces four hotspots:

```java
// (A) Generating exam invite code
Random generator = new Random();
String examInviteCode = Integer.toString(generator.nextInt(1_000_000));

// (B) Endpoint configuration
@CrossOrigin(origins = "*")
@GetMapping("/api/results/{resultId}")
public ResultDto result(@PathVariable UUID resultId) {
    return resultService.read(resultId);
}

// (C) Logging
log.info("Export request: {}", exportRequest);

// (D) Fetching partner document from URL
return importer.fetch(URI.create(requestedUrl));
```

Additional information:

- The exam invite code lets anyone holding the code enter the exam room; unclear if additional authentication exists.
- The results API requires a JWT; browsers may use cookies or bearer tokens depending on the client.
- `ExportRequest` contains class ID, tenant ID, and potentially learner information.
- `requestedUrl` comes from partner-created configuration; the backend has internal network access.

**Tasks:**

1. For each hotspot, state the security objective, threat scenario, and conditions requiring verification.
2. Distinguish what evidence suffices to judge `Random` in (A) safe vs when a vulnerability must be confirmed.
3. Explain why wildcard CORS in (B) cannot be evaluated independently of authentication and object-level authorization.
4. Design two tests for (C) verifying sensitive data does not appear in logs.
5. Propose SSRF controls and negative tests for (D), noting redirects, DNS, and egress.
6. Complete a `hotspot → risk → control → evidence → decision` matrix for all four cases.
7. Identify which cases should be marked `NEEDS_INVESTIGATION` when data is lacking rather than clicking `SAFE`.
8. Design a PR/release workflow ensuring hotspots are reviewed and vulnerabilities remediated without conflating the two states.

**Evaluation hint:** A strong answer neither assumes four vulnerabilities by default nor dismisses them because “JWT is used,” “internal only,” or “logged at debug.” Each conclusion must tie to data, permissions, execution paths, controls, and evidence. Unverifiable points must explicitly record uncertainty and owners.

## 29. Self-Review Questions

1. How does a security hotspot differ from a vulnerability finding?
2. Why can one hotspot be reviewed safe while the same rule elsewhere represents a critical flaw?
3. When using `Random`, what factors determine whether a CSPRNG is needed?
4. Why is SHA-256 suitable for hashing files yet unsuitable directly for password storage?
5. Does CORS protect an API from all HTTP clients? Why or why not?
6. When might disabling CSRF in Spring Security be appropriate, and what assumptions must be verified?
7. Is a URL retrieved from an internal queue automatically trusted?
8. When a logging hotspot is marked safe, what logging paths outside the source method should be checked?
9. Is a reviewer writing “false positive” without evidence sufficient for an audit?
10. Why might a safe conclusion at commit A no longer hold at commit B?
11. What workflow must a hotspot follow once confirmed as a vulnerability?
12. How do you design a CI gate that neither forces rewriting valid hotspots nor misses critical ones?

## 30. Summary

- **A security hotspot is a sensitive point requiring contextual review, not an automatic vulnerability.**
- Reviews must examine **assets, actors, inputs, data flows, trust boundaries, security requirements, controls, and business impact**.
- “Safe” requires **rationale, scope, commit, reviewer, evidence, and re-review triggers**; “no proof of bug” is insufficient to call something safe.
- If a vulnerability is confirmed, file a finding, prioritize by risk, fix or govern residual risk with authority, and **retest on the right build**.
- Examples of **randomness, cryptography, CORS, CSRF, logging, TLS, SSRF, and authorization** show an API/configuration can be safe in one context yet dangerous in another.
- **Suppressions and green dashboards are not security assurance.** Focus on control effectiveness and auditable evidence.
- Hotspot reviews form part of **continuous security assurance**, complementing threat modeling, code reviews, SAST, DAST, audits, vulnerability management, and change monitoring.

### Reference Guidance

- **SonarSource — Security Hotspots / Security Hotspot Review:** reference model for alerting on sensitive code requiring manual review and decision management; statuses and workflows depend on tool version.
- **OWASP Application Security Verification Standard (ASVS):** suggested requirements and verification criteria for authentication, access control, cryptography, APIs, and logging.
- **OWASP Code Review Guide:** code review methodology emphasizing data flow, threat models, and application security issues.
- **OWASP Cheat Sheet Series:** topic guides on CORS, CSRF, Cryptographic Storage, Password Storage, Logging, SSRF Prevention, and TLS.
- **MITRE Common Weakness Enumeration (CWE):** weakness taxonomy assisting risk interpretation when a hotspot becomes a vulnerability finding.
- **NIST SP 800-218 — Secure Software Development Framework (SSDF):** practices for integrating security reviews, verification, and vulnerability management into the SDLC.
- **NIST SP 800-53 — Security and Privacy Controls for Information Systems and Organizations:** reference controls covering authorization, data handling, auditing, and system protection.

These references provide directional guidance and do not replace organization-specific requirements. In practice, verify rule/tool versions and applicable standards, cross-checking design, test results, and the target environment. **Security hotspots create assurance value only when backed by substantiated reviews and evidence-verified decisions.**
