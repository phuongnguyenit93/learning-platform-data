# Preventing Token and Password Leakage in Configurations, Logs, and Reports

A system can enforce HTTPS, MFA, and solid auth libraries yet still suffer account takeover if **passwords, session cookies, access tokens, or API keys are written to logs, URLs, or test reports**. Leakage happens well beyond the login screen: reverse proxies log query strings; Java apps dump request headers in debug mode; CI prints environment variables; or ZAP/HAR captures containing live cookies get attached to widely readable tickets.

This lesson belongs to the **Authentication and Sessions** chapter of the **DEVSECOPS_SAST_DAST** module. It focuses on protecting credentials across configs, source code, observability systems, and **Semgrep, CodeQL, and OWASP ZAP** artifacts, then verifying those safeguards in **CI/CD**. Static analysis (SAST) finds sensitive data flows into loggers, URL builders, or responses; dynamic testing (DAST) verifies HTTP behavior and report exports in staging. Together they reinforce—but never replace—secret management and incident response processes.

**After this lesson, you will be able to:**

- Distinguish authentication secrets, identity data, and shareable metadata.
- Trace secret *sources* and *sinks* across code, configs, logs, traces, reports, and CI artifacts.
- Configure Spring apps to avoid hardcoded credentials, prevent logging secret-bearing requests, and configure cookies/tokens soundly.
- Interpret and validate Semgrep/CodeQL alerts; separate true findings, heuristic warnings, and scanner blind spots.
- Test using synthetic canaries in authorized environments, sanitize ZAP/HAR/SARIF outputs, and build quality gates plus secret-revocation playbooks.

> **Principle:** Never use live tokens, passwords, or real accounts as fixtures to test for leakage. Upon discovering a real exposed credential, restrict further spread and immediately initiate revocation/rotation—never copy the secret to “test” it elsewhere.

## 1. Which Secrets Enable Account or Privilege Takeover?

| Type | Example | Exposure Impact | Minimum Control |
|---|---|---|---|
| Password | Password submitted in login form | Account takeover, cross-service reuse | Never log; never store plaintext; dedicated server-side password hashing |
| Access token | Bearer JWT or opaque token | Calls APIs within token scope | Never put in URLs/logs; least privilege, bounded lifetime |
| Refresh token | Credential minting new access tokens | Long-lived persistent access | Strong protection; rotation/revocation per design |
| Session cookie | Server session cookie or session token | Hijacks active session | Appropriate `Secure`, `HttpOnly`, `SameSite`; bounded lifetime |
| API key / client secret | Partner or service-to-service credential | Data breach, billing abuse, impersonation | Secret manager, least scope, rotation |
| Private / signing key | Token signing key, TLS/mTLS key | Identity forgery or traffic compromise | Centralized key management, strict ACLs |
| Recovery / reset token | One-time password reset token | Credential takeover | Single-use, short TTL, avoid URL logging |
| Anti-CSRF token / nonce | Anti-forgery request token | Weakens defenses under certain threat models | Never distribute outside intended scope |
| User ID, email, tenant ID | Identifiers / metadata | Privacy leakage or enumeration | Minimization, authorization, retention limits |

**Not every string containing “token” is a secret**, yet not every secret is named `password`. An internal header, custom cookie, or field named `integrationCredential` can still grant access. Keyword-based secret scanning is only one detection layer.

**JWTs are not encrypted by default:** standard JWTs carry Base64URL-encoded headers and payloads anyone can decode. Base64 and URL encoding change representation, not confidentiality. For bearer credentials, holding the full string may suffice to replay it until expiry unless additional bindings apply.

**Expired tokens can still hold sensitive data**, though incident triage distinguishes whether the secret remains active or revoked, its scope, copyability, and who accessed the leak location.

## 2. Mapping the Leak Path: Source → Sink → Audience

Here, a **source** is where code receives or creates secret data; a **sink** is where the secret gets written outside its intended boundary.

```mermaid
flowchart LR
    A["Secret manager / CI vault"] --> B["Application / runner"]
    C["Login body / Authorization / Cookie"] --> B
    B --> D{"Intended use"}
    D -->|Required| E["Auth middleware / API client"]
    D -->|Unintended| F["Logger / trace / exception"]
    D -->|Unintended| G["URL / redirect / Referer"]
    D -->|Unintended| H["ZAP / HAR / SARIF / CI artifact"]
    F --> I["Log store / ticket / dashboard"]
    G --> I
    H --> I
```

**Explicitly map trust boundaries:** client–server, app–logging backend, CI runner–artifact storage, scanner–report server, security team–third parties, staging–production, and process memory–persistent storage.

Common leak chain:

1. Runner pulls `DAST_TEST_TOKEN` from vault.
2. A debug step prints `Authorization` headers or environment variables.
3. CI retains logs and uploads ZAP/HAR artifacts with broader read access than the token owner.
4. Snippets get pasted into tickets or team chat.
5. Token stays active after the job finishes.

Here, **a secret manager solves only issuance**, not downstream copies in logs, HARs, or tickets. Protect the full lifecycle: minimal provisioning, no logging, tight ACLs, short TTLs, pre-export inspection, and fast revocation.

### Building a source/sink inventory

| Source | Risky Sink | Verification Method |
|---|---|---|
| `LoginRequest.password` | Controller logs, DTO `toString()`, exceptions | Review code and check logs with synthetic canary |
| `request.getHeader("Authorization")` | Logging filters, APM, outbound URLs | Audit loggers and inspect test traces |
| `Cookie` / `Set-Cookie` | Reverse proxy access logs, ZAP history | Inspect log formats and exported reports |
| Secret manager responses | Startup config dumps, exceptions | Check startup logging and read permissions |
| Refresh tokens from auth server | Browser traces, HARs, CI uploads | Inspect exported artifacts |
| Hardcoded keys in source | Semgrep JSON, CodeQL SARIF snippets, tickets | Never copy literal values into reports |
| Credentials in DB URLs | JDBC/HTTP client debug logs | Inspect init commands and library configs |

## 3. Secure Configuration: Never Commit Credentials

**Never embed real passwords, API keys, or private keys** in source code, test fixtures, Spring YAML, Dockerfiles, Helm charts, or repo samples. Use secret managers, environment secret injection, or workload identity/short-lived credentials wherever supported.

Avoid:

```yaml
spring:
  datasource:
    username: app
    password: "HardcodedPasswordForDemo" # Do not use in projects
thirdparty:
  api-key: "example-static-key"          # Do not use in projects
```

Spring Boot config using placeholders:

```yaml
spring:
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
thirdparty:
  api-key: ${THIRDPARTY_API_KEY}
```

Placeholders resolve at deployment from controlled secret integrations. **Moving a secret into environment variables does not automatically make it safe**: debug dumps, process diagnostics/heap dumps, or operators with runtime access can still read it. Never supply real credential fallbacks like `${DB_PASSWORD:hardcoded-password}`. Missing mandatory secrets should fail startup cleanly or disable the feature per design.

| Delivery Channel | Benefit | Residual Risk |
|---|---|---|
| Vault / secret manager | Per-service ACLs and audit trails | App/runner must not log values; control caching and rotation |
| Workload identity / OIDC | Eliminates long-lived static keys | Enforce strict audience, scope, trust policy, short lifetime |
| CI encrypted secrets | Injected at job runtime | Untrusted fork/PR code, command echo, wide artifact access |
| Kubernetes Secret | Mounted via env or volume | Base64 **is not encryption**; enforce RBAC, encryption-at-rest, pod access limits |
| Mounted secret files | Avoids literals in CLI arguments | File permissions, backups, lifecycle, policy-driven deletion |
| Environment variables | Simple integration | Not a vault; debug/diagnostics can leak them |

### Frequently overlooked places

- `application-local.yml` or `.env.example` containing once-live credentials.
- Demo Docker Compose files and CI workflows holding `postgres://user:password@host/db`.
- Committed test snapshots, HAR fixtures, DevTools screenshots, and test logs.
- Keys present in earlier commits; **deleting at HEAD does not erase Git history or forks**.
- Helm/Kubernetes manifests placing credentials into CLI args or annotations readable by manifest viewers.
- Debug endpoints, Spring Actuator, crash dumps, backups, and support bundles exposing config properties.

**If a real secret ever entered Git history, evaluate revocation/rotation immediately**, even after replacing it with a placeholder at HEAD. History rewrites may be needed yet never substitute for rotation.

## 4. Tokens and Cookies: Protecting Transit and Storage

### Never put bearer tokens in URLs

```http
GET /api/profile?access_token=TEST_ONLY_TOKEN_PLACEHOLDER HTTP/1.1
Host: staging.example.test
```

This pattern is dangerous by design: URLs get recorded in access logs, browser history, bookmarks, proxies, tracing, screenshots, and `Referer` headers per browser policy. Moving a token from query string to URL fragment does not automatically secure it either: JavaScript and browser state can still leak it.

For APIs, use protocol-supported channels like **`Authorization: Bearer ...`** over HTTPS or protected session cookies per your architecture:

```http
GET /api/profile HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_TEST_TOKEN
```

Headers and cookies remain credentials and **must not be logged**. Switching from query params to headers while enabling “log all headers” fixes nothing.

**Password reset links:** Reset links often place a one-time token in a URL. Where unavoidable, enforce short TTLs and single use, configure strict `Referrer-Policy`, exclude unnecessary third-party scripts/resources on token-handling pages, suppress full-URL logging in proxies/apps, and prevent improper caching of sensitive responses. Evaluate the entire redirect chain, not just the backend endpoint.

### Cookie attributes do not mask logs

- `Secure` instructs browsers to send cookies over HTTPS when supported; it does not stop servers from logging headers.
- `HttpOnly` blocks normal JS from reading `document.cookie`, yet browsers still transmit cookies and proxies can record them.
- `SameSite=Strict/Lax/None` must align with flows and anti-CSRF; `SameSite=None` requires `Secure` in modern browsers.
- `Path`, `Domain`, expiry, session rotation, and logout invalidation must match app flows.
- A cookie captured inside a HAR or trace remains a live secret despite `HttpOnly`.

In SPAs, storing long-lived access/refresh tokens in `localStorage` increases blast radius if XSS compromises JavaScript in the origin. Consider a **BFF/server-side session** with protected cookies and CSRF defenses rather than holding long-lived secrets in browser storage.

## 5. Java/Spring Logging: Never Dump Requests and Credentials

Unsafe examples:

```java
// Never use in real applications.
log.info("login username={} password={}", username, password);
log.debug("Auth header={}", request.getHeader("Authorization"));
log.warn("login failed; body={}", requestBody);
log.info("user details={}", credentialsObject);
```

Even `log.debug` can expose secrets when DEBUG is enabled during incident response. Object serialization and `toString()` methods can dump passwords even when `password` isn't passed directly. Other sinks include request logging filters, exception messages, MDC/trace baggage, HTTP client wire logs, and ORM driver debug output.

### Log only allowlisted fields

A Spring Boot 3+ filter illustrating safe logging of method, status, and a **server-generated** ID—excluding URLs/raw queries, headers, cookies, and bodies:

```java
import java.io.IOException;
import java.util.UUID;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class SafeRequestSummaryFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(SafeRequestSummaryFilter.class);

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws ServletException, IOException {
        String requestId = UUID.randomUUID().toString();
        try {
            chain.doFilter(request, response);
        } finally {
            log.info("http_request method={} status={} request_id={}",
                request.getMethod(), response.getStatus(), requestId);
        }
    }
}
```

**Limitations:** This covers only this single filter; it does not turn off logging in reverse proxies, APMs, HTTP clients, or other filters. Route templates like `/api/orders/{id}` aid monitoring, whereas logging raw `request.getRequestURI()` risks leaking path tokens or sensitive IDs. User identifiers and IPs should also be minimized per privacy policy.

### Structured authentication events

```json
{
  "event": "authentication_failed",
  "outcome": "denied",
  "reason_code": "INVALID_CREDENTIALS",
  "request_id": "test-generated-request-id",
  "service": "auth-api"
}
```

This event contains zero raw passwords, password hashes, bearer tokens, refresh tokens, session IDs, or full HTTP messages. Event IDs must be freshly generated; never reuse the last characters of a token as a “request ID” without explicit cryptographic design and risk sign-off.

**Structured logging mitigates formatting/log injection** yet does not scrub secrets automatically: putting a token inside a JSON field still leaks it. Error messages must also avoid reflecting raw user input containing newlines, headers, or sensitive URLs.

## 6. Logging and Observability Layers Easily Overlooked

| Layer | Potential Exposure | Control to Verify |
|---|---|---|
| Reverse proxy / web server | URL + query, client headers, identity | Safe log format, exclude secret headers, restrict read ACLs |
| API gateway / WAF | Request bodies/headers, policy traces | Redaction, sampling, RBAC, retention |
| Java app / Spring filters | Passwords, tokens, DTOs, exceptions | Field allowlists; never dump full objects/requests |
| HTTP clients | Outbound `Authorization`, inbound `Set-Cookie`, keyed URLs | Disable or sanitize wire logging |
| JDBC / ORM | Connection strings, query values, DSNs | Exclude credentials/PII from SQL debug logs |
| APM / distributed traces | Span attributes, baggage, exceptions, queries | Scrubbing, sampling, never tag secrets |
| Containers | `stdout`/`stderr`, debug env vars | Restrict log viewers; never print env |
| CI runners | `set -x`, CLI arguments, test output | Never echo credentials; minimal token scopes |
| Crash / heap dumps | In-memory tokens | Restrict dump generation/access, encrypt, cap retention |
| Browser DevTools | HARs, screenshots, cookies, storage | Test accounts only; protect exported files |

These are **checkpoints to audit**, not claims that every tool logs all fields by default. Inspect actual configs and running versions.

**Masking alone is insufficient.** Many CI providers mask registered static secrets in text logs, yet miss dynamically generated runtime tokens, encoded/chunked values, transforms, or screenshots/HARs. Plugins may also ship secrets externally before log masking executes. Never print live tokens to “test masking strength.”

**Log levels are configuration state:** `INFO` today does not prevent someone flipping `DEBUG` tomorrow. Review and test debug/error branches handling credentials, not only happy paths.

## 7. ZAP Reports, HARs, and SARIF Are Sensitive Data Too

### DAST / OWASP ZAP

Because ZAP inspects HTTP traffic, it **can observe**:

- `Authorization`, `Cookie`, `Set-Cookie`, and custom auth headers.
- Login bodies, test OTPs, and access/refresh token responses.
- Password-reset URLs, callback queries, and API-keyed URLs.
- Response bodies holding private data.
- Browser traces, screenshots, HARs, and request histories.

Even a passive scan report may embed observed request URLs/evidence; **passive** describes analysis mode, not that history was scrubbed. Never assume every ZAP version or plugin auto-redacts all secrets.

Sound workflow:

1. Create **staging test-only** accounts with least privilege and easy revocation; never feed production secrets to scanners.
2. Configure ZAP contexts, authentication, users, and approved scope; isolate sessions per role.
3. Scan only permitted hosts/APIs; never active-scan out-of-scope IdPs or partners.
4. Export finding metadata, method + **route template**, CWE, severity, and reviewed evidence instead of raw full HTTP exchanges.
5. Before sharing, inspect **paths, queries, headers, cookies, bodies, evidence, and screenshots**; redact per schema and context.
6. If raw HARs are needed for investigation, keep them in restricted, encrypted, short-retention storage—never attach to public tickets.
7. Afterward, revoke test tokens/sessions per policy, especially before wider artifact distribution.

### SAST / Semgrep / CodeQL

Semgrep JSON, CodeQL SARIF, or CI code-scanning dashboards may expose:

- File paths, line numbers, and code snippets showing hardcoded API keys.
- Source/sink flows containing variable names and sensitive literals.
- Error messages or internal metadata.
- Accidentally committed fixtures and test credentials.

**SARIF is a reporting format, not a secret scrubber.** If secret scanning finds an API key, report credential type, rule ID, location, verification status, and a restricted reference—**never copy the raw key** into issues or chats.

Minimal report example:

```json
{
  "finding_id": "AUTH-LOG-001",
  "category": "credential-exposure",
  "location": "AuthLoggingFilter.java:42",
  "entry_point": "POST /api/login",
  "sensitive_field": "Authorization header",
  "evidence": "[REDACTED]",
  "environment": "staging",
  "status": "NEEDS_VERIFICATION"
}
```

If raw evidence must be retained, store a **controlled reference** rather than inline secrets. Broadly shared reports must carry only approved metadata.

## 8. Proper Data Redaction: Avoiding False Safety

**Order of preference:** (1) avoid collecting → (2) log only allowlisted fields → (3) redact within strictly required fields → (4) verify outputs → (5) store with strict ACLs/retention.

Pseudo-logic example:

```text
raw_exchange = temporary request/response inside isolated test workspace
safe_report = {
  finding_id: verifiedRuleId,
  method: approvedMethod,
  route_template: sanitizedRoute,
  status_code: responseStatus,
  severity: severity,
  evidence_reference: restrictedEvidenceId
}
verify_no_credentials(safe_report)
publish_only(safe_report)
```

| Technique | What It Helps | Do Not Infer |
|---|---|---|
| Allowlist fields | Prevents recording secrets upfront | Every value in allowed fields is harmless |
| Schema-based header/body redaction | Strips secrets from known locations | Covers custom headers, encoded tokens, or path secrets |
| UI masking | Hides values in a screen view | Underlying storage/exports lack the raw value |
| Tokenization | Swaps values for IDs via controlled vault | Replacement IDs are always unlinkable |
| One-way hashing | Useful for integrity checks under clear threat models | Low-entropy passwords/tokens remain safe if leaked |
| Base64 / URL encoding | Changes representation | Constitutes secret encryption |
| Encryption at rest | Protects against certain storage thefts | Authorized readers never see the secret |
| Short retention | Shrinks exposure window for copies | Already copied credentials stop working |

Replacing `Bearer ` with `Bearer [REDACTED]` is rarely enough: tokens hide in cookies, URL queries, paths, JSON bodies, XML, custom headers, and formatted evidence blocks. Nor should overly greedy redaction regexes strip all context and blind scanners; validate redaction rules against fixtures containing both must-redact and must-keep cases.

**Special note on IDs:** Route templates leak less than full URLs. Still, both paths and queries can carry emails, tokens, or private IDs; sanitize both. Aggregate counts by route and event rather than copying raw URLs unnecessarily.

## 9. Semgrep: Finding Where Loggers Receive Credentials

A Java Semgrep rule can use **variable-name heuristics** to surface review candidates:

```yaml
rules:
  - id: java-credential-logging-review
    languages: [java]
    severity: WARNING
    message: Variable with credential-like name passed to logger.
    metadata:
      category: security
      cwe: "CWE-532"
    patterns:
      - pattern: $LOG.$METHOD(..., $VALUE)
      - metavariable-regex:
          metavariable: $VALUE
          regex: "(?i).*(password|passwd|token|secret|api[_-]?key).*"
```

Saved as `rules/credential-logging.yml`, run:

```bash
semgrep scan --config rules/credential-logging.yml \
  --json --output semgrep-credential-results.json .
```

**Rule limitations:**

- Flags **candidates**, not proof that the data is an actual credential.
- Catches `log.info("{}", accessToken)` while missing `log.info("{}", credentials.toString())`, wrappers, request loggers, exceptions, or variables simply named `value`.
- May alert on `maskedToken` or `tokenCount` even when values are safe; inspect implementation.
- Diverse logger methods/call shapes need matching patterns; verify rules on your exact Semgrep version.
- Name regexes do not replace inter-procedural taint flow; source-to-sink rules must model request headers, config providers, helpers, and logger sinks.

Test fixture:

```java
class CredentialLogExample {
    private static final org.slf4j.Logger log =
        org.slf4j.LoggerFactory.getLogger(CredentialLogExample.class);

    void bad(String accessToken) {
        // ruleid: java-credential-logging-review
        log.info("token={}", accessToken);
    }

    void good() {
        // ok: java-credential-logging-review
        log.info("authentication result=denied");
    }

    void needsReview(String maskedToken) {
        // May match heuristic; inspect whether value is genuinely redacted.
        log.info("masked={}", maskedToken);
    }
}
```

**Secret scanning differs from SAST:** secret scanners catch hardcoded literals/keys committed to repos or artifacts; taint rules trace runtime secrets to sinks; code review catches unmodeled logic/wrappers. A clean secret scan **does not prove** `Authorization` isn't logged at runtime.

## 10. CodeQL: Tracing Sensitive Data Paths to Logs and Telemetry

CodeQL traces Java/Spring dataflows when queries and models support the APIs. Document APIs before writing queries or model-as-data extensions:

```text
SOURCE:
  request.getHeader("Authorization")
  request.getCookies()
  LoginRequest.password
  tokenProvider.getAccessToken()
  secretProvider.readSecret()

PROPAGATION:
  helper return value
  DTO field / builder / format string / exception message

SINK:
  Logger.info/debug/error(...)
  AuditEvent.rawPayload
  TelemetrySpan.setAttribute(...)
  URL/query builder
  HTTP response/redirect leaking credential outside contract
```

This is a **conceptual specification**, not runnable QL code. Exact Query/DataFlow syntax, API signatures, and model extensions vary by language and version. When triaging alerts:

1. Is the source truly a raw credential? A variable holding only auth type is not a secret.
2. Does the flow traverse wrappers/DTOs in the actual deployed artifact?
3. Does the logger write the secret value or just an event ID/status?
4. Can that log branch activate in debug/error/incident mode?
5. Did the CodeQL database cover controllers, filters, and logging helpers?
6. Do external proxies/APMs still log requests/responses outside the codebase?

**False positive:** rule mistakes a value already swapped for an event ID. **False negative:** unmodeled logger wrapper/library method, or source inside bodies/sessions outside observed queries. Never rely on a single scanner or alert count alone.

## 11. Controlled Testing with Synthetic Canaries

To prove no credentials copy into logs or reports, inject a **test-only string** holding zero real login privileges, such as `TEST_ONLY_CREDENTIAL_CANARY_001`:

1. Feed the canary into an authorized mock/staging auth flow.
2. Trigger success, failure, exception, and debug paths safely.
3. Inspect accessible app logs, reverse proxy/APM logs, CI job outputs, and exported ZAP/HAR artifacts.
4. Confirm the canary is absent from published reports; log finding metadata without printing raw sensitive lines.
5. Test other channels: `Authorization`, `Cookie`, body fields, query tokens, redirects, and session refresh.

Illustrative JUnit 5 + Spring Boot Test:

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;

@ExtendWith(OutputCaptureExtension.class)
class AuthenticationLoggingTest {
    private static final String CANARY =
        "TEST_ONLY_CREDENTIAL_CANARY_001";

    @Test
    void doesNotPrintCredentials(CapturedOutput output) {
        TestAuthService service = new TestAuthService();
        service.rejectTestCredential(CANARY);
        assertThat(output.getAll()).doesNotContain(CANARY);
    }

    static class TestAuthService {
        void rejectTestCredential(String ignored) {
            org.slf4j.LoggerFactory.getLogger(getClass())
                .info("authentication result=denied");
        }
    }
}
```

**Limitations:** This sample tests only a test double; real apps need integration tests against genuine services/filters, proxies, and artifact exporters. If an assertion fails, test frameworks may print the canary in failure output—**never use a real secret**. A clean canary test proves only the tested paths, not every plugin, branch, or runtime component.

### DAST and log verification matrix

| ID | Scenario | Expectation |
|---|---|---|
| `AUTH-SEC-01` | Failed login with test password | Logs record only outcome/error code; zero password/body |
| `AUTH-SEC-02` | API call with test bearer token | Zero raw `Authorization` in URLs, responses, or exported reports |
| `AUTH-SEC-03` | Server issues session cookie | Proper cookie flags; session value never logged |
| `AUTH-SEC-04` | Logout / refresh rotation | Old tokens revoked per app design |
| `AUTH-SEC-05` | Reset/login callback | Tokens never leak to access logs/referrers beyond design |
| `AUTH-SEC-06` | Export sanitized ZAP/HAR | Zero cookies, bearers, OTPs, or tokens in evidence |
| `AUTH-SEC-07` | 4xx/5xx API error with dummy token | Exceptions/logs/error responses never expose canary |
| `AUTH-SEC-08` | Controlled staging debug mode | No token dumps; or debug mode prohibited by policy |

**DAST cannot inspect every backend log automatically.** When the scanner lacks access to logs/traces, record `NOT_VERIFIED` for that channel instead of declaring it safe. Restrict log access strictly to authorized personnel and automation.

## 12. CI/CD: Prevention, Verification, and Safe Report Publishing

```mermaid
flowchart LR
    A["Commit / PR"] --> B["Secret scan + Semgrep/CodeQL"]
    B --> C["Review logging code/config"]
    C --> D["Build & canary regression tests"]
    D --> E["Deploy staging + test accounts"]
    E --> F["Scoped ZAP / API tests"]
    F --> G["Sanitize + scan output artifacts"]
    G --> H{"Quality gate passes?"}
    H -->|No| I["Fix or handle exposed secret"]
    I --> B
    H -->|Yes| J["Publish minimal report with RBAC/retention"]
```

### Before merge

- Run secret scanning on new commits and repos per policy; separate fixtures from live secrets without printing raw discovered values.
- Run SAST for raw token/password logging, secret-bearing URL queries, and risky exception/DTO serialization.
- Audit `logging.level`, HTTP client wire logs, gateway log formats, tracing, and reverse proxies.
- Never paste live secrets into PR comments, chatbots, or public tickets for triage.

### During build and test

- Use least-privileged staging accounts and short-lived secrets; never inject production secrets into runners executing untrusted code.
- Avoid `set -x`, `printenv`, debug dumps, and credentials in CLI arguments.
- Prefer workload identity/secret mounts where supported; CLI args can be read via process diagnostics.
- Never treat CI log masking as complete safety; verify with harmless canaries.
- If a scanner errors or drops reports, record `SCAN_FAILED`/`REPORT_UNVERIFIED` rather than “0 issues.”

### After running ZAP

- Export only finding metadata, route templates, CWEs, severities, owners, and redacted evidence—never dump raw HTTP history unconditionally.
- Store mandatory investigation HARs/traces in access-controlled, encrypted, short-retention storage.
- Re-scan artifacts post-sanitization; scanner outputs, screenshots, and browser traces often retain data JSON reports omit.
- Revoke test tokens afterward when risk warrants; keep per-role sessions isolated.

| Outcome | Recommended Action |
|---|---|
| Real credential in commit or artifact | Block publish; trigger incident response and rotation |
| New code logs raw `Authorization`/password | Require fix before merge per policy |
| Semgrep flags `maskedToken` while output is truly non-sensitive | Review, document evidence, apply narrow rule/suppression |
| Canary appears in sanitized report | Fail gate, locate sink, remediate |
| Logs/reports unverified due to job failure | Report invalid; make no security claims |
| Valid SAST finding not reproduced by DAST | Keep triaging code/runtime paths; don't close for lack of DAST alert |
| Leak source fixed + rotated if needed + tests pass | Mark remediated after verifying deployed artifact |

## 13. Incident Response Playbook When Credentials Leak

If a live password, token, signing key, or session cookie reached logs or reports:

1. **Contain further spread:** lock down artifact/ticket permissions, halt jobs exporting more copies if permitted, stop forwarding copies.
2. **Assess scope:** credential type, privileges, environment, remaining lifetime, all storage locations, and who had access. Never copy raw secrets into incident notes.
3. **Revoke/rotate:** revoke sessions or access/refresh tokens; rotate passwords/API keys; rotate signing secrets per system plan (rotating signing keys impacts users, so coordinate with ops).
4. **Audit for abuse:** inspect authorized audit logs and access telemetry; preserve evidence per policy.
5. **Purge copies:** Git history, CI logs, dashboards, HARs/SARIF, issues, chat/email, backups. Deleting copies never replaces revocation.
6. **Fix root cause:** logger code, config, proxy/APM, CI scripts, exporters, or report permissions.
7. **Regression test:** verify with a synthetic canary that the leak path stays closed, covering error and debug branches.
8. **Track and notify:** follow incident response procedures, recording owners and completion dates.

Expired tokens or deleted artifacts **do not prove an incident is closed**. If code still logs new tokens or an unmonitored copy persists, recurrence remains likely.

## 14. Practical Exercise: Spring Login System and ZAP Reporting

**Context:** A Spring API exposes `POST /api/login`, `GET /api/profile`, an HTTP request logging filter, and a CI pipeline running Semgrep/CodeQL and ZAP. Staging provides isolated test accounts; production credentials are strictly prohibited.

### Task 1 — Locate sources and sinks

Build a table covering `LoginRequest.password`, `Authorization`, session cookies, `DB_PASSWORD`, and OAuth refresh tokens. Map sinks: app filters, proxy access logs, APM, SARIF snippets, ZAP history, and CI artifacts. Back every claim with evidence or mark `NEEDS_VERIFICATION`.

### Task 2 — Fix config and code

Remove hardcoded secrets from Spring YAML. Convert loggers to allowlist method, status, and server-generated request IDs. Audit DTO `toString()` and exception handlers. Review cookie flags, redirects, cache policies, HTTP wire loggers, and query tokens. Fix the root paths rather than logging raw requests and masking a single field.

### Task 3 — SAST verification

Apply the heuristic Semgrep rule and classify true/false positives via code review. For CodeQL, specify `getHeader("Authorization")` or `password` sources, logger/telemetry/URL sinks, and wrappers needing models. Write at least two positive and two negative fixtures, including an actually masked variable.

### Task 4 — Staging and report check

Run `TEST_ONLY_CREDENTIAL_CANARY_001` through controlled success/failure login paths. Inspect accessible logs/test output and ZAP/HAR exports without printing raw headers/bodies into issues. Confirm broadly shared reports hold only sanitized metadata while any necessary raw evidence lives in restricted, retention-bounded storage.

### Task 5 — Incident simulation

Suppose a HAR was accidentally uploaded to a widely visible ticket. Draft a runbook covering access lockdown, identifying credential types **without re-quoting values**, revocation, abuse checks, copy cleanup, exporter fixes, and retesting. Never treat “edited the ticket” as full remediation.

### Self-check questions

1. **Does HTTPS prevent backend password logging?** No. It protects transit, not what loggers write.
2. **Is moving tokens from URLs to `Authorization` sufficient?** No. Headers can still be logged or captured in HARs.
3. **Are Base64-encoded Kubernetes Secrets encrypted?** No. Base64 is encoding.
4. **Can ZAP passive scans generate reports containing cookies?** Yes, depending on traffic and export settings.
5. **If Semgrep flags `maskedToken`, is it definitely a bug?** No. Inspect the implementation and actual values.
6. **Can we SHA-256 hash every secret and log freely?** No. Deterministic hashes remain linkable, and low-entropy secrets can be guessed. Evaluate the threat model.
7. **After removing a password from the latest commit, is rotation still needed?** Yes, if the real value was exposed or readable in history/clones.
8. **Does zero canary in app logs prove everything is safe?** No. Proxies, APMs, ZAP history, and CI artifacts need separate checks.
9. **Can enabling DEBUG in staging raise exposure risk?** Yes. Previously dormant log statements may begin dumping credentials.
10. **If a leaked token already expired, can we close the raw-token logging finding?** No, if the logging sink remains and will expose fresh tokens.

## 15. Checklist Before Sharing Test Results

- [ ] Source and configs contain zero real credentials; secrets provisioned with proper scope and lifecycle.
- [ ] Passwords never logged; tokens kept out of URLs/queries wherever avoidable.
- [ ] `Authorization`, `Cookie`, `Set-Cookie`, and custom auth headers never dumped by apps, proxies, or APMs.
- [ ] Logging uses allowlists rather than printing full requests/responses/DTOs or environments.
- [ ] Debug, exception, async, and startup paths verified with harmless canaries.
- [ ] Cookie/session/refresh rotation, logout, and CSRF protections evaluated against architecture.
- [ ] Secret scanning and SAST cleanly scoped; FPs backed by evidence rather than blanket suppressions.
- [ ] ZAP/HAR/SARIF/JSON outputs, screenshots, and traces inspected and sanitized before publishing.
- [ ] DAST accounts are test-only, least-privileged, with zero production secrets.
- [ ] Mandatory raw artifacts isolated with RBAC and encryption/retention.
- [ ] CI distinguishes scanner failures, unverified reports, true findings, and time-bound exceptions.
- [ ] Revoke/rotate playbooks, copy sweeps, and post-incident regression tests in place.
- [ ] Conclusions linked to exact artifacts, commits, environments, scope, and unverified gaps.

**Conclusion:** Protecting tokens and passwords does not end at a secret manager. Credentials must stay protected at **every point they traverse**, especially loggers, proxies, traces, CI outputs, and SAST/DAST artifacts that frequently outlive the credentials themselves. **Semgrep/CodeQL** locate leak paths in code, **ZAP** observes HTTP behavior, and canary tests plus report controls supply CI/CD proof. Prioritizing **non-collection**, tight ACLs, pre-share scrubbing, and rapid revocation forms the bedrock against session and account takeover.
