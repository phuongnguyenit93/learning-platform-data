# Reviewing Security Hotspots with Context and Evidence

A Java application has code using `java.util.Random`. SonarQube may flag the location involving random number generation for **security review**. Yet that exact same API has two completely different contexts: shuffling display colors in a demo UI does not necessarily pose a security risk; generating a password-reset code or session token can make the token predictable. **Same line of code, different security decision because purpose, source, and sink differ.**

That is why a **Security Hotspot** should not be handled with two mechanical reflexes: "a hotspot means a vulnerability" or "just mark Safe to clear all alerts". A hotspot is a **sensitive execution point requiring human review**, and the conclusion must rest on **context, evidence, and verification conditions**. Good reviewing turns a tool suggestion into a decision that is explainable, reproducible, accountable, and continuously monitored as code or configs change.

The lesson **"Reviewing Security Hotspots with Context and Evidence"** belongs to the **SAST with SonarQube** chapter of module **DEVSECOPS_SAST_DAST**. Content focuses on reading, verifying, and managing Security Hotspots in **SonarQube Server / compatible SonarQube deployments**, while coordinating with **Semgrep, CodeQL, OWASP ZAP (DAST)**, and CI/CD quality gates. Screen names, statuses, permissions, rule sets, and metrics may vary by **version, edition, Server/Cloud environment, and configuration**; all operational instructions must be checked against the running system.

**After this lesson, you can:**

1. Distinguish **Security Hotspot, Vulnerability, Bug, Code Smell**, and verified risk levels.
2. Explain why a hotspot can be **safe in one context** yet dangerous in another.
3. Build a review workflow covering **code purpose, input/source, sink, actor, reachability, data, and controls**.
4. Collect sufficient evidence to conclude **Safe, needs fix, needs more evidence, or temporary risk acceptance** without exposing secrets.
5. Analyze Java/Spring examples for **randomness, hashing, CORS, TLS, redirects/URLs, logging, and output handling**.
6. Read rule descriptions, **Why is this an issue? / How to assess? / How to fix?** when provided by the UI/rule version.
7. Handle false positives, duplicates, suppressions, review permissions, and rule/quality profile changes.
8. Distinguish **hotspot reviewed percentage** from **actual security** and security ratings.
9. Integrate reviews into PRs, releases, and re-evaluation schedules with owners, SLAs, and quality gates.
10. Leverage Semgrep/CodeQL to verify source-to-sink flows and ZAP/API/browser tests to verify runtime behavior when authorized.

> **Safety boundary:** Only analyze authorized source code, applications, and environments. Insecure code examples are **lab illustrations/fixtures only**, never deploy to production. All DAST verification must use staging with synthetic data, test accounts, and authorized scope; never send destructive payloads, never extract real cookies or tokens, and never copy sensitive evidence onto public issues.

## 1. How does a Security Hotspot differ from a Vulnerability?

SonarQube uses distinct concepts for **different triage purposes**. How the tool labels a finding does not replace the security team's final decision.

| Concept | Nature | What must be done? |
|---|---|---|
| **Security Hotspot** | A **security-sensitive** code point needing evaluation for unsafe usage | Review **context and evidence**, conclude, and document rationale |
| **Vulnerability** | The tool identifies an issue belonging to a security vulnerability class | Verify source/sink/conditions and remediate per risk policy |
| **Bug** | Quality issue that may cause incorrect behavior | Triage bug and impact |
| **Code Smell** | Sign of reduced maintainability/design quality | Balance refactoring against quality standards |
| **Confirmed vulnerability** | Team proved violation of a security invariant | Fix or handle via risk process with regression tests |
| **False positive** | Alert does not describe a vulnerability within verified scope | Document evidence and re-review if conditions change |

**Key takeaway:** "Security Hotspot" says **inspection is needed**, not automatically that code has a vulnerability. Conversely, marking **Safe** without basis can hide real risks, especially when the finding sits in token generation, TLS handling, or auth policies.

### Example of the same API, two decisions

```java
import java.util.Random;

// Case A: shuffling UI decorative positions.
// Output is not used to grant permissions or protect data.
int bannerIndex = new Random().nextInt(5);
```

```java
import java.util.Random;

// LAB ONLY - wrong example: never use a general PRNG as a reset code.
int resetCode = new Random().nextInt(1_000_000);
```

Both use `Random`, yet in Case B the output involves **authentication/account recovery**. Evidence must establish where output goes, whether others can observe/predict it, and whether rate limits, TTL, one-time-use, and proper token generation exist. Never decide solely from class name.

### Why should hotspots not be treated as "default false positives"?

A hotspot is not automatically a **false alarm** just because current usage is safe. Its purpose is to **request review**. Concluding "Safe after review" can be the exact intended outcome of a hotspot designed to ask a question. That differs from a rule malfunctioning or matching wrong files/syntax.

## 2. Lifecycle of a hotspot in SonarQube

Conceptually, SonarQube reads source, applies rules from the **Quality Profile**, surfaces hotspots, displays descriptions, and lets reviewers record decisions per the running version's workflow.

```mermaid
flowchart TD
    A["Commit/branch analyzed"] --> B["Scanner + SonarQube rules"]
    B --> C["New/re-detected Security Hotspot"]
    C --> D["Reviewer reads rule and code location"]
    D --> E["Verify actor, data, reachability, controls"]
    E --> F{"Enough evidence to conclude?"}
    F -->|Not yet| G["Needs evidence / assigned review"]
    G --> E
    F -->|Safe per contract| H["Mark Safe + rationale"]
    F -->|Real risk/missing controls| I["Remediate / track / risk review"]
    I --> J["Fix + test + rescan"]
    J --> K["Verified & documented"]
    H --> L["Re-review when context changes"]
    K --> L
```

On certain SonarQube versions, you may see review statuses such as **To review, Acknowledged, Fixed, Safe**, or equivalent labels/displays. **Do not apply these labels as an immutable state machine across all editions.** Look at the UI workflow and actual account permissions, especially across different SonarQube Server versions or SonarQube Cloud.

### Four distinct entities

- **Rule:** defines the code pattern/security-sensitive API requiring review.
- **Occurrence:** a specific code location flagged by the rule in a branch/analysis.
- **Review decision:** human conclusion for an occurrence in a given context.
- **Security risk record:** the organization's vulnerability/risk record, potentially tracked outside SonarQube.

One rule can generate multiple occurrences. Two occurrences may share one root cause; or one occurrence may involve multiple dataflows/actors. **Do not equate every hotspot 1:1 with one vulnerability or one remediation ticket.**

## 3. What does SonarQube know, and what must humans supply?

SAST analyzes source code without necessarily running the application. Some key context is modeled via call/dataflow analysis, while other facts can only be proved by understanding **business logic and deployment environments**.

| Question | How SonarQube helps | What reviewers must verify |
|---|---|---|
| Where is the code? | File, line, rule message | Right commit/branch/module/artifact? |
| Is the API sensitive? | Rule describes API/setting | What does the output protect? |
| Where does input come from? | Some rules/models provide dataflow | User input, trusted config, or secret? |
| Is there a path to sink? | May provide call/dataflow evidence per rule | Reachability, wrappers, library behavior |
| Are there controls? | May recognize API/annotation patterns | Actual AuthZ, allowlists, CSPRNG, CSP, TLS settings |
| Is real data leaked? | Source may hint at logs/HTTP responses | Runtime context and authorization paths |
| Is it safe when deployed? | Some configs are scanned | Feature flags, profiles, gateways, infra, secrets |
| Does it need fixing? | Rule guidance and remediation advice | Conclusion against security invariants |
| Did the fix hold? | Scanner may stop flagging it | Regression tests and post-fix artifacts |

**Never read "the tool saw one line" as "the tool understands the whole threat model".** SonarQube is one part of AppSec operations, not the risk-acceptance authority.

## 4. Start reviewing with a security invariant

Instead of asking "how do I close this hotspot?", start with **what security rule must hold true**.

| Hotspot type | Security invariant to maintain | Verification example |
|---|---|---|
| Randomness/tokens | Never generate security tokens from predictable sources | Confirm tokens use CSPRNG, adequate entropy, and lifecycle controls |
| Hash/crypto | Algorithm/method fits its purpose | Distinguish non-security checksums from password storage |
| TLS trust | Clients properly verify certificates and hostnames | No trust-all/hostname bypass in production artifacts |
| CORS | Only intended origins can read credentialed browser responses | Explicit allowed origins, credential policy, and separate auth |
| Redirect/URL | Target URL cannot be chosen by clients outside allowed scope | Validate scheme/origin or use server-controlled routes |
| Logging | Never log secrets/PII outside policy | Check sources/structured loggers/sanitization |
| SQL/data access | User values never become query syntax | Parameter binding, identifier allowlists |
| HTML/DOM output | Untrusted text never becomes markup/script | Contextual encoding/safe DOM APIs |
| Auth/session | Resources and permissions bind to the right actor/object | ALLOW/DENY controls with fixtures |
| Deserialization/XML | Input never opens out-of-policy access/behavior | Parser options, type allowlists, isolation |

A specific SonarQube rule might classify one of these as a **Vulnerability** instead of a **Security Hotspot**, or lack a rule for a row in the table. The table describes **how to think when reviewing sensitive code**, not promising every row is a specific hotspot rule across all SonarQube versions.

### Useful invariant statement templates

> "When the API receives input from user A, responses must never let user B read A's object when B lacks permission, even if the ID exists."

> "Password-reset tokens must be unpredictable, time-limited, single-use, and absent from logs."

> "TLS clients must verify the certificate chain and hostname for production; lab configs must never leak into production artifacts."

Concrete invariants help reviewers pick **the right tests** instead of opening the scanner just to chase green indicators.

## 5. A reproducible 12-step review workflow

Whether a hotspot involves crypto, CORS, or logging, a solid record walks through these steps:

1. **Exact snapshot:** record project, branch, commit SHA, build/deploy profile, SonarQube analysis ID, and rule ID if available.
2. **Read rule description:** understand why the API is considered sensitive, self-check questions, safe usage, and detector limits.
3. **Read surrounding code:** function/class, callers/callees, overloads, annotations, templates, configs, and dependencies.
4. **Identify the asset:** secret, user record, token, session, database, file path, URL, or public data?
5. **Mark trust boundaries:** does input come from user/partner control or server-held configuration constants?
6. **Identify actor and reachability:** public/authenticated route, role, tenant, feature flag, build profile.
7. **Identify sink/output:** where data acts as **command, credential, URL, HTML, SQL, log, or policy**.
8. **Locate controls:** strong randomness, bound parameters, context-appropriate sanitizers, origin allowlists, authZ, TTL, TLS chain validation.
9. **Design ALLOW/DENY or safe/unsafe control pairs:** tests proving valid input works and invalid actions fail.
10. **Capture safe evidence:** minimal secret-free snippets, test IDs, expected/observed, artifact/version.
11. **Make a reasoned decision:** Safe if proven; needs fix if risky; needs more evidence if insufficient; risk acceptance under dedicated authority.
12. **Track and re-evaluate:** fix PRs, regressions, re-review whenever libraries/routes/roles/profiles change.

### Do not substitute one step for another

- Rule description is **not** runtime proof.
- A `403` response **does not** prove authZ if the request carried an invalid token or nonexistent object.
- A TLS test passing on a development profile **does not** prove production SSL context.
- A finding vanishing in the next scan **is not** proof of a fix if rules/profiles/scope changed.
- Clicking **Safe** **does not** replace organizational policy risk acceptance for an active risk.

## 6. Collecting evidence: informative enough without leaking data

A conclusion reading only "checked, OK" cannot support QA, incident response, or review six months later. Conversely, attaching raw HAR files containing tokens or real user screenshots creates new risks.

### Hotspot review record template

```yaml
hotspot_review_id: SONAR-HS-ORDERS-017
project: orders-api
branch: main
source_commit: "approved-source-commit"
sonarqube_analysis_ref: "approved-analysis-reference"
rule_ref: "rule-id-from-active-quality-profile"
code_location_ref: "restricted-source-location"
category: CRYPTO_RANDOMNESS
security_invariant: "Reset tokens must be unpredictable"
context:
  purpose: "Password reset token creation"
  actor: "Unauthenticated account owner"
  data_class: "AUTHENTICATION_TOKEN"
  source: "Server-side token generator"
  sink: "Password reset verification"
  reachability: "Password reset workflow"
controls:
  entropy: "REVIEW_REQUIRED"
  expiry: "REVIEW_REQUIRED"
  one_time_use: "REVIEW_REQUIRED"
evidence:
  unit_test_ref: "SEC-TEST-017"
  code_review_ref: "RESTRICTED-REVIEW-017"
  runtime_test_ref: null
review:
  conclusion: NEEDS_VERIFICATION
  rationale: "Token-generation implementation must be inspected"
  owner: appsec-reviewer
  reviewed_at: "YYYY-MM-DD"
  recheck_trigger: "Authentication implementation changed"
```

**This is synthetic data**, not a real system finding. Fields like `REVIEW_REQUIRED`, `NEEDS_VERIFICATION`, `YYYY-MM-DD` require reviewers to populate real evidence. Never paste tokens, full reset URLs, user emails, cookies, or secret-bearing source snippets into general YAML records.

### Minimum evidence by conclusion

| Conclusion | Required evidence |
|---|---|
| **Safe after review** | Purpose + proof invariant is upheld + controls + exact artifact |
| **Needs fix** | Verified input/sink/condition path and impact, owner + task |
| **Needs verification** | Unknowns, follow-up test/owner/deadline, do not force Safe |
| **Mitigated** | Compensating controls, whether root cause remains, scope and expiry |
| **Risk accepted** | Separate approval, risk summary, scope, compensating controls, expiry |
| **Fixed verified** | Change, regression tests, post-fix scan/coverage and artifact |

### Store evidence in the right place

- **PR comment:** brief summary, category, rationale, restricted link if needed.
- **Issue tracker:** owner, risk, action, target date, redacted test outcome.
- **Restricted evidence store:** source details, lines/traces, vetted logs.
- **CI artifact:** only items compliant with retention and access controls.
- **SonarQube hotspot review:** rationale and status matching actual instance capability/permissions.

**Do not treat "uploaded evidence" as proof of review quality.** Evidence must directly address the invariant and decision.

## 7. Concluding Safe: what must be proven?

**Safe** is not the default choice when a reviewer merely fails to spot a bug. It demands evidence that **using the sensitive API creates no weakness of the warned type within the examined context**.

### Decision rules

- **Non-security purpose:** randomness only shuffles UI colors and never feeds tokens/permissions → potentially Safe once call sites and output usage are verified.
- **Right-layer safeguards:** query values bind via prepared statements without forming SQL syntax → potentially safe against SQLi on that path.
- **Unreachable:** test-only code never packaged into production → potentially low current risk, yet confirm build profiles/artifacts and set re-review triggers; never blindly mark all test code Safe.
- **Bug exists or evidence lacking:** do not mark Safe; open a task to verify or fix.
- **Vulnerability remains behind WAF/CSP/ACL:** normally **mitigated**, not root-cause fixed. Retaining it requires a risk owner.

### Weak Safe conclusions

> "This team has always done it this way."

> "Nobody has exploited it yet, so it must be safe."

> "The code sits on a private network."

> "Sonar reported no extra vulnerabilities."

> "This security hotspot has low severity."

These lack trust boundaries, sources/sinks, and verification. They may inform context but never stand alone as a conclusion.

### Example well-grounded Safe conclusion

> "`java.util.Random` is used solely to shuffle the display order of five demo icons. Inspected all call sites in module `ui-demo` on commit X and confirmed the value never feeds tokens, session IDs, challenges, keys, or authorization checks. Test `UI-RANDOM-03` verifies only display order changes. Concluded Safe for the randomness rule in this code path; re-evaluate if usage changes."

This is an example **reasoning structure**, not a real review outcome.

## 8. Concluding needs fix: fix root cause, not just "clear hotspots"

If a hotspot has security impact and code violates the invariant, **remediation** must fix the flawed mechanism. Examples:

| Contextual flaw | Root-cause fix | Should not suffice |
|---|---|---|
| Reset token from predictable PRNG | CSPRNG + adequate entropy, TTL, one-time-use, rate limit | Adding a "secure" comment |
| Password stored via general hash | Standard password KDF with proper salt/cost | Switching MD5 to single-pass SHA-256 |
| TLS trust-all in production | Proper trust store and hostname verification | Silencing log warnings |
| Permissive CORS with credentials | Exact origin allowlist + dedicated auth/CSRF | Relying on CORS instead of server auth |
| Open redirect from query | Relative routes or scheme/origin allowlist | URL-encoding input alone |
| Logging secrets | Strip sensitive data, restrict access/retention, rotate if leaked | Masking a few chars in UI |
| SQL string concatenation | Parameter binding/identifier allowlist | Quote blacklisting |
| Raw HTML/DOM from input | Contextual encoding/safe DOM, rich-HTML sanitizer | CSP alone |
| Cross-tenant BOLA | Server-side object authorization before side effects | Hiding frontend buttons |

**Do not assume every example above is always emitted by SonarQube as a Security Hotspot.** Hotspot/Vulnerability classification, rule names, and coverage vary across Quality Profiles/versions. The table aims to show reviewers **root causes and fixes**.

## 9. Case A — Random number generation: UI shuffle or reset token?

### Scenario A1: randomness protecting no asset

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;

class BannerOrder {
    List<String> shuffleForDisplay(List<String> banners) {
        List<String> copy = new ArrayList<>(banners);
        Collections.shuffle(copy, new Random());
        return copy;
    }
}
```

If banner order is **purely aesthetic**, uninvolved in challenges, allocations, or security policies, a regular PRNG may fit. Reviewers must still verify **no security consumer exists downstream**. If output decides user rewards or permissions, the context changes.

### Scenario A2: randomness protecting accounts

```java
import java.util.Random;

// LAB ONLY: anti-pattern, never deploy into real authentication systems.
class PredictableResetCode {
    String nextCode() {
        int code = new Random().nextInt(1_000_000);
        return String.format("%06d", code);
    }
}
```

This code uses a general PRNG to generate a code with a narrow output space for account resets. Used as an authentication secret, it faces prediction or brute-force risk depending on workflow. Also evaluate rate limits, attempt limits, expiry, and token design.

### Stronger random token generation

```java
import java.security.SecureRandom;
import java.util.Base64;

final class ResetTokenGenerator {
    private static final SecureRandom SECURE_RANDOM = new SecureRandom();

    static String create() {
        byte[] randomBytes = new byte[32];
        SECURE_RANDOM.nextBytes(randomBytes);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(randomBytes);
    }
}
```

This is **one component** of a solution, not a complete password-reset system. Real products also need secure token storage (e.g., hashing high-entropy tokens), TTL, one-time-use, rate limiting, account binding, and audit/anti-enumeration. Never log or paste tokens into test reports.

### Review evidence template

| Question | UI case | Reset-token case |
|---|---|---|
| Used for security control? | No, if solely reordering banners | Yes |
| Would attacker gain from predicting output? | No protected asset | Could hijack accounts |
| Needs CSPRNG? | Usually not | Yes |
| What else to inspect beyond API? | Call sites and consumers | Token lifecycle, expiry, attempts, storage |
| Conclusion | Potentially **Safe** after verification | **Fix/triage** if weak PRNG used |

### Avoid "fixes" that create new flaws

Do not merely swap `Random` for `SecureRandom` and mark fixed if tokens remain **6 digits** without rate limits or expiration. CSPRNG improves unpredictability of the random source, yet **secret length and lifecycle** still govern risk.

## 10. Case B — Hashing: non-security checksum vs passwords

A hash algorithm may serve **non-authentication** goals or **credential protection**. Review must distinguish them.

### Non-security deduplication key case

```java
// Example using hash as internal grouping tag for public data.
// Must not be used as signature, integrity proof, password, or auth token.
String previewKey = Integer.toHexString(publicText.hashCode());
```

If `previewKey` merely groups display text snippets without protecting access or integrity, cryptographic security requirements may not apply to that path. However, `hashCode()` has collisions and instability across types; misusing it can cause **business bugs** even without a crypto flaw.

### Password storage case

```java
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;

// LAB ONLY: wrong for password storage; avoid in real products.
byte[] passwordDigest = MessageDigest.getInstance("MD5")
    .digest(password.getBytes(StandardCharsets.UTF_8));
```

MD5 is a general-purpose hash unsuitable for password storage. Yet **switching to a single SHA-256 pass is still insufficient**: low-entropy passwords need salted, cost-tunable password hashing/KDFs such as Argon2id, scrypt, bcrypt, or PBKDF2 configured per policy and approved libraries.

### Review questions

- Is input a password, token, public data, cache key, or integrity proof?
- What does the hash output **prove** and who can supply colliding inputs?
- Are salt, KDF/cost, and rotation/upgrade paths present if passwords?
- Are FIPS/compliance or industry standards in scope?
- Do collision/security assumptions exist in downstream code?
- Does legacy compatibility create a transition window needing compensating controls/deadlines?

Never mark Safe just because "MD5 is fast" or "alerts disappeared after renaming the helper". Prove the intended purpose.

## 11. Case C — Spring CORS: origins, credentials, and auth

CORS is a policy for **browsers** controlling cross-origin response reading. It **is not a server authorization system** and does not stop non-browser clients from sending requests.

### Configuration needing review

```java
import org.springframework.web.cors.CorsConfiguration;
import java.util.List;

// LAB ONLY: overly broad policy for many products.
// Evaluate against API exposure and actual authentication.
CorsConfiguration config = new CorsConfiguration();
config.setAllowedOrigins(List.of("*"));
config.setAllowedMethods(List.of("GET", "POST"));
```

A wildcard origin **is not automatically a critical flaw** if the API serves public data without credentials and intends cross-origin reads from anywhere. Yet with user data or cookies/sessions, examine **CORS origin matching, credentialed requests, and CSRF/authorization** closely. Frameworks may reject invalid combinations like wildcard origin with credentials; misconfiguration errors do not automatically yield credentialed responses.

### Example policy for authorized web clients

```java
import org.springframework.web.cors.CorsConfiguration;
import java.util.List;

CorsConfiguration config = new CorsConfiguration();
config.setAllowedOrigins(List.of("https://app.example.test"));
config.setAllowedMethods(List.of("GET", "POST"));
config.setAllowedHeaders(List.of("Content-Type", "Authorization"));
config.setAllowCredentials(true);
```

The domain `app.example.test` is an **illustrative address**, not a real host to scan. The snippet only constructs a `CorsConfiguration`; the app must bind it to filters/routers while enforcing proper **authentication, authorization, and CSRF controls**.

### Safe control tests on authorized staging

| Case | Request origin | Actor | Expected per contract |
|---|---|---|---|
| `CORS-01` | Allowed web origin | Authenticated | Response carries required CORS headers |
| `CORS-02` | Unlisted origin | Valid session | Browser not granted cross-origin read permission |
| `CORS-03` | Allowed origin | Unauthorized for object | Server still returns DENY per authZ |
| `CORS-04` | Valid preflight | Allowed headers | Policy and methods/headers consistent |
| `CORS-05` | Spoofed/unexpected origin | Unauthenticated | Never rely on CORS instead of auth |

**Important:** A `curl` response does not prove browsers enforce CORS identically. Use browser integration tests or inspect headers against a defined oracle; never treat "the server received the request" as proof of cross-origin data exposure.

### When to conclude Safe?

For instance, a public metadata API intentionally supporting all origins, carrying no auth credentials, and not replacing server-side controls. Conclusions must cite **asset, public data, auth model, and open-origin intent**. If APIs handle personal data, verify on the exact artifact before approving.

## 12. Case D — TLS trust and hostname verification

APIs bypassing certificate or hostname checks increase **man-in-the-middle** risk, especially when clients call sensitive services. Regardless of how SonarQube categorizes it, this code warrants careful review.

### Anti-pattern detected in source

```java
import javax.net.ssl.HostnameVerifier;
import javax.net.ssl.SSLSession;

// LAB ONLY: never use in production applications.
HostnameVerifier insecureVerifier = new HostnameVerifier() {
    @Override
    public boolean verify(String host, SSLSession session) {
        return true; // Bypasses TLS server hostname verification.
    }
};
```

**Do not treat "used only in test environments" as immediately safe.** Confirm:

- Is this code compiled/packaged in the production artifact?
- Can any environment variable or flag accidentally enable it?
- Does the test profile call sensitive services or use real credentials?
- Can any log/endpoint let external callers reach the client path using this verifier?
- Are valid test trust stores/certificates available instead?

### Primary remediation path

- Enforce **certificate chain verification and hostname verification** per approved TLS stack/framework.
- For internal CAs, configure proper trust stores/certificates, never trust-all.
- Provision test certificates and mock servers for labs.
- Verify production configs cannot enable unsafe verifiers.
- Add integration tests connecting to a server with an invalid certificate/hostname **in the lab** and assert the client rejects it.

### Evidence sufficient to close the hotspot

Source snapshot, where the TLS client is constructed, trust store config, artifact/feature flags, and tests proving the verifier is never bypassed in production. Never rely on "the service is internal-only" to waive all TLS verification.

## 13. Case E — Redirects and user-supplied URLs

Redirects can be legitimate post-login behavior, yet user-controlled target URLs lacking validation can cause **open redirect/phishing**. If the server fetches the URL via HTTP, the threat model shifts to **SSRF**, requiring network controls too.

### Code needing review

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

// LAB ONLY: example of unvalidated redirect target.
@GetMapping("/continue")
String continueTo(@RequestParam String next) {
    return "redirect:" + next;
}
```

Reviewers must determine:

- Does `next` come from client input, server config, or trusted state?
- Is there a scheme/origin allowlist or only relative routes permitted?
- Does redirect occur after login, logout, OAuth callback, or payment flows?
- Can the URL contain fragments, userinfo, backslashes, protocol-relative forms, or ambiguous encoding?
- Do multiple decode/normalize layers enable bypasses?
- Can a fixed safe redirect replace the dynamic URL?

### Safer design direction

```java
// Principle example: map only an approved enum value
// to server-controlled routes, never raw client URLs.
String redirectFor(String destination) {
    return switch (destination) {
        case "orders" -> "redirect:/orders";
        case "profile" -> "redirect:/profile";
        default -> "redirect:/home";
    };
}
```

The snippet demonstrates **server-controlled fixed routes**, not complete OAuth redirect or SSRF handling. If valid external redirects are needed, validate scheme, origin, path, and config using a tested standard URL parser, not naive prefix matching.

### Redirect differs from SSRF

| Request initiator | Risk | Primary control |
|---|---|---|
| Browser following `Location` | Open redirect/phishing, occasional token leak | Server-controlled route/redirect allowlist |
| Server fetching URL | SSRF to internal services/metadata endpoints | Network egress, DNS/IP validation, allowlists, and redirects |
| JavaScript navigating browser | Phishing/unsafe schemes/DOM URL context | URL policy and safe assignment |

**HTML escaping or URL encoding does not replace scheme/origin checks.** Marking Safe requires verifying the exact URL sink type.

## 14. Case F — Logging sensitive data

Loggers may record request metadata for operations, yet logging access tokens, passwords, cookies, or unauthorized PII creates a **leak path** into log pipelines/observability.

### Anti-pattern example

```java
// LAB ONLY: never log real Authorization headers.
String authorization = request.getHeader("Authorization");
logger.info("Auth header: {}", authorization);
```

**Risk:** Tokens may land in centralized logs, backups, error-alert chats, or dashboards readable by wider roles than the service. Inspect log levels, middleware, redaction, retention, and user roles.

### Remediation approach

```java
// Log safer metadata instead of raw credentials.
// requestId should be generated/controlled per logging policy.
logger.info("Request accepted. requestId={}", requestId);
```

Do not assume every `requestId` is harmless if copied from user input carrying unexpected payloads; logging still needs sanitization/formatting per policy.

### Review evidence

- Inspected exact data class of logged variables.
- Tests verify canary tokens **never appear** in inspectable logs.
- Appropriate retention, access controls, and log scrubbing policies exist.
- If a real secret was previously logged, evaluate **rotation/revocation and incident handling**; deleting the log line in code does not revoke an already-exposed secret.
- Never attach raw logs/tokens into SonarQube comments.

### When can a logging hotspot be Safe?

A logger recording only processed statistics with no secrets/PII or sensitive identifiers, with verified code paths and logging schemas, may be safe under that policy. Tie conclusions to the **actual data class**, not just a "debug" label.

## 15. Case G — HTML/DOM, templates, and input contexts

Users may submit text containing `<em>` or quotes in search/comments. That alone is not XSS; risk arises when data enters a **syntax-executing parser** instead of rendering as plain text.

### Spring Thymeleaf: text escaping and raw output

```html
<!-- Example: ordinary user text -->
<p th:text="${comment}">Comment preview</p>

<!-- Needs review if comment comes from untrusted data -->
<div th:utext="${commentHtml}"></div>
```

In Thymeleaf, `th:text` is used for text output with HTML-context escaping; `th:utext` can emit **unescaped** HTML. For rich HTML, apply an appropriate sanitizer/allowlist before raw output, plus regression tests for allowed elements/attributes.

### JavaScript DOM text and HTML parsing sinks

```javascript
// Text-only field: renders as data, does not parse HTML.
document.querySelector("#notice").textContent = apiResult.message;

// REVIEW: parses data as HTML if message is untrusted.
document.querySelector("#notice").innerHTML = apiResult.message;
```

SAST tools may flag `innerHTML`, yet reviewers must verify **whether source is attacker-controlled**, context, and sanitization. A trusted static template constant differs from a user-controlled response message.

### Harmless test marker on authorized staging

```text
<em data-security-probe="hs-review-001">TEST_ONLY_MARKER</em>
```

For a text-only field, expected:

- Marker appears verbatim as text.
- No new `em[data-security-probe="hs-review-001"]` element in DOM.
- Request hit the exact route/actor; not merely a login error or 404.
- No side effects or cross-user data leaks occur.

**Accurate conclusion:** An unexpected rendered element violates contract as **HTML injection**. Testing a harmless marker alone does not prove full JavaScript execution/XSS; deeper testing must follow approved programs.

## 16. Case H — SQL and dynamic queries: separating data from syntax

A SQL query may be built dynamically to add valid filters/sorts. Security risk lies not in **whether a query varies**, but whether untrusted input becomes **SQL syntax** or unallowlisted identifiers.

### Insecure example — for lab source inspection only

```java
// LAB ONLY: never deploy raw queries with HTTP input like this.
String sql = "SELECT id FROM orders WHERE name = '" + userName + "'";
return jdbcTemplate.queryForList(sql);
```

### Safer example for data values

```java
return jdbcTemplate.queryForList(
    "SELECT id FROM orders WHERE name = ?",
    userName
);
```

The `?` placeholder represents a **bound value**. If dynamic sort columns are needed, never concatenate raw `sortField` from requests directly into queries; map client values to **server-approved identifiers**.

### Questions reviewers must answer

- Does `userName` come from `@RequestParam`, body, event, or server constant?
- Does the final helper use prepared statements or pass strings to `Statement.execute`?
- Is there a custom "SQL escape" step with hard-to-audit overloads?
- Does the ORM framework bind parameters in this query?
- Are query identifiers/sort directions user-selected and allowlisted?
- Does any code path/feature flag swap prepared queries for raw queries?
- Do tests distinguish valid ALLOW behavior and text inputs containing quotes stored intact?

**Do not equate all SQLi with Security Hotspots**: SonarQube may classify specific rules as **Vulnerabilities** or run taint analysis depending on deployment. When reviewing, apply **root-cause and evidence analysis** regardless of finding category.

## 17. SonarQube operational workflow: from dashboard to decision

Reviewers must inspect both **flagged code locations** and **application state**. A general workflow independent of version-specific button names:

1. Open project and **branch/PR** matching the target commit.
2. Navigate to the **Security Hotspots** section in analysis results.
3. Filter by **to review** status, review priority, rule, module, or new code if available.
4. Open a hotspot to inspect **rule description, location, code context**, and assessment guidance.
5. Inspect **related call paths** in IDE/repo at the exact commit, not just the 5 lines SonarQube displays.
6. Write down the **security invariant** for that sink type.
7. Confirm actor, data class, trust boundary, env/config, and controls.
8. If needed, run safe unit/API/browser tests on authorized builds.
9. Assign reviewer/owner, record conclusion, and **link restricted evidence**.
10. Use the **review status provided by that version's UI** to persist the accurate decision.
11. Open a remediation ticket or external risk-acceptance workflow if risk is found.
12. Re-check reports/quality gates after new analysis finishes; never update status based solely on UI cache.

### Why check branch/PR?

A hotspot on `main` may already be fixed on a feature branch not yet merged. Conversely, a PR may expose a new reachable path to an old API in an untouched file. If a reviewer opens the wrong branch and marks Safe, **evidence no longer matches the evaluated snapshot**.

### Review permissions

Do not assume every developer can change review statuses, assign issues, or edit quality gates. SonarQube enforces project/global/security roles per version/edition; organizations must designate authorized approvers, especially when marking **Safe** on authentication or cryptography code.

### Never replace an audit record with an empty comment

Clicking a status without rationale may satisfy **a UI state requirement**, yet fails verification standards. Record rule, snapshot, context, expected/actual, reviewer, date, test refs, and reopen triggers.

## 18. Understanding review statuses and differences between "Safe", "Fixed", and "Acknowledged"

Some SonarQube versions show statuses like `To review`, `Acknowledged`, `Fixed`, `Safe`. Exact names, transition rules, and audit features vary; inspect **your running version's UI/documentation** before automating.

| Business meaning | Labels you may see | When appropriate | What must NOT be misunderstood |
|---|---|---|---|
| Insufficiently evaluated | To review / pending | Newly detected or unreviewed | Not a "confirmed vulnerability" |
| Risk seen, fix unfinished | Acknowledged / needs action | Has rationale, owner, and plan | Does not mean Safe |
| Code fixed | Fixed / resolved | Patch applied, rescanned, and tests verified | Disappearing due to exclude is not a fix |
| Safe in examined context | Safe | Evidence explains why invariant holds | Not a blanket waiver for future changes |
| Insufficient basis to conclude | Needs verification (internal workflow) | Needs extra tests, deadline, and owner | Never force Safe to boost metrics |
| Temporarily risk-accepted | Accepted risk (risk management system) | Approver, scope, expiry, compensating controls | Do not assign the same meaning as Safe |

### A note on "Acknowledged"

If production code uses weak TLS config unfixed, a reviewer may record acknowledging **an existing problem**. Opening or acknowledging a hotspot **does not mean the risk was accepted by an authorized party**. Teams must follow remediation SLAs or separate exception workflows.

### When a resolved hotspot disappears

At least four possibilities exist:

- Code was genuinely fixed, query/rule still runs, and regressions PASS.
- File path changed or moved out of scope.
- Quality Profile/rule was disabled.
- Build/scanner failed to send sufficient source/covariates for analysis.

Only the first gives good grounds to declare **Fixed Verified**. Never treat alert disappearance as standalone proof.

## 19. Distinguishing False Positive, Safe Hotspot, and Accepted Risk

Three labels are often swapped interchangeably despite distinct natures.

### "Safe" Hotspot

The rule accurately flagged a sensitive API. Review determined **purpose and controls make usage appropriate**, e.g., randomness solely shuffling non-security display items.

### False Positive

The alert describes an inaccurate or inapplicable vulnerability path. For instance, a detector infers data reaches a sink while the path actually parameterizes via a verified overload. For Security Hotspots, "Safe" is often a **legitimate review goal**, not "a broken rule"; use FP only when semantically and procedurally accurate.

### Accepted Risk

The vulnerability/risk **is real**, yet the organization temporarily retains it with compensating controls, owner, approval, and expiry. Never mark Safe to **hide an accepted risk**.

### Classification scenarios

| Scenario | Right handling |
|---|---|
| `Random` for UI shuffle, no security impact | Safe with rationale and scope |
| `Random` generating reset tokens on public endpoint | Remediate; not Safe |
| TLS trust-all sits in test helper yet packaged into prod | Check deployment/reachability, do not conclude Safe from filename |
| Legacy crypto unfixed due to compatibility | Remediation + valid risk acceptance, not FP |
| Rule flags raw HTML yet input is trusted constant | Potentially Safe/FP after verification per rule semantics |
| SonarQube shows 0 hotspots because rule disabled | SCAN/RULE COVERAGE GAP, not "proof of safety" |
| Previously marked `Safe`, now input can be user-controlled | Re-review, possibly reopen and fix |

**Rule:** Every decision must reflect security invariants and review records, never picking labels to make dashboards look nicer.

## 20. Quality Profile determines which hotspots are found

**Quality Profile** is the rule set and configuration applied per language/project. Whether a Security Hotspot rule is enabled directly shapes what appears in SonarQube.

### Distinguishing concepts

| Concept | Function | Impact |
|---|---|---|
| Quality Profile | Selects active rules per language | Disabled rule → no new findings from that rule |
| Analysis scope | Files and modules scanned/analyzed | Missing source → hotspots never appear |
| Security Hotspot review workflow | Evaluates each occurrence | Moves items from "unreviewed" to a decision |
| Quality Gate | Conditions to pass quality status | May require hotspot review metrics on new code |
| New Code Definition | Defines what counts as "new" code per policy | Affects scope of new-code metrics/PR checks |
| Project/branch analysis | Snapshots and branches recorded by server | Must tie findings to exact commit/artifact |

**Quality Profile and Quality Gate are not one.** Profile governs **what gets checked**; gate governs **which conditions must hold**. A Quality Gate demanding 100% hotspots reviewed while the profile misses critical code can create a false "green".

### Profile checklist

- Does the profile include rules for running languages/frameworks?
- Were critical hotspot rules disabled due to "too much noise"?
- Are separate profiles maintained for Java/Kotlin, JS/TS, config languages?
- When upgrading SonarQube/rule engines, did rule lists/semantics change?
- Is there a custom review policy when toggling a rule group?
- Who approves suppressions/path exclusions in analysis properties?
- Are new projects/branches/PRs scanned with the right profile?
- Do positive/negative fixtures ensure rule behavior across versions?

### Never reduce hotspot counts by disabling rules

If review backlogs grow large, group by risk, run controlled batch triage, train reviewers, and tune detectors when true false positives occur. **Disabling rules or dropping folders to hit KPIs** erodes detection without improving product security.

## 21. Quality Gate: "Security Hotspots Reviewed" differs from "Security Rating"

Some SonarQube versions provide metrics/conditions such as **Security Hotspots Reviewed (%)** and **Security Rating** or related criteria. Exact names, defaults, overall vs new-code application, and configurability **depend on version/edition/instance**; do not assume all SonarQube instances display identically.

### Why separate them?

- **Security Hotspots Reviewed:** focuses on **decision completion** for hotspots in the metric denominator.
- **Security Rating / Vulnerabilities:** measures security issues SonarQube classifies as vulnerabilities per version config/metrology.
- **Code coverage:** test/line/condition percentages as measured by the system.
- **Quality Gate PASS:** configured conditions are currently met; not a "vulnerability-free" certificate.

A project can achieve **100% hotspots reviewed** because reviewers assessed every hotspot, yet still hold **vulnerabilities** or hotspots acknowledged as needing fixes. Conversely, **0 hotspots** can result from disabled rules or unscanned code.

### Review policy on new code

A Quality Gate can require **reviewing all new-code hotspots**, preventing uninspected sensitive risks from entering main. However:

1. Metrics must rest on a **valid new-code definition**.
2. Project must use accurate rules/analysis scope/branch.
3. Decisions need **owners and evidence**.
4. Reviewers must not mark Safe baselessly just to turn PRs green.
5. Confirmed vulnerabilities still need dedicated gate/security policies.
6. Legacy backlogs need triage/SLAs rather than being ignored outside new code.
7. A "reviewed" hotspot does not equal "fixed".

### Conceptual explanation formula

\[
\text{Review Coverage} =
\frac{\text{Reviewed hotspots within metric scope}}
{\text{Total hotspots within metric scope}}
\times 100\%
\]

This is a **conceptual formula**, not describing every version's exact SonarQube metric math. Check your instance's rules when the denominator is 0, when rules/branches change, or how `Acknowledged` counts.

### Never measure an AppSec program with one percentage

Report alongside:

- New/unreviewed hotspot count, age, and owners.
- Breakdown of **Safe / needs action / insufficient evidence** per policy.
- Confirmed vulnerabilities, exposure, and SLAs.
- Evidenced false positives and suppressions.
- Per-language/module/rule coverage and scan health.
- DAST/API test outcomes on critical security invariants.
- Fixed-verified / reopened finding counts after changes.

## 22. New code, PRs, and handling hotspot backlogs

An organization newly enabling SonarQube may see many hotspots on legacy code. **Blocking every PR for all historical hotspots** can halt merging. **Ignoring all of them for "velocity"** leaves the backlog permanent.

### Two governance loops

| Loop | Goal | Conditions |
|---|---|---|
| PR/new-code | Keep unreviewed new sensitive code out of main | Quality reviews + healthy scanner + branch gates |
| Periodic full analysis | Detect/evaluate old code and new rules | Inventory, owners, backlog triage |
| Pre-release | Assess deployed product risk | Confirmed criticals, waiver expiries, scan freshness |
| Post-fix | Prove fix/regression on exact artifact | Equivalent test and scan scope |

### When must an "old" hotspot be re-reviewed?

- PR changes caller/source while sink sits on an untouched line.
- Route/public exposure or feature flags change.
- Framework/security policy or trusted proxies change.
- Token/logging/storage usage shifts purpose.
- Rule engine/Quality Profile upgrades and changes semantics.
- An incident or DAST test reveals new impact.
- Generated code/templates change, creating new source/sink paths.

**An unchanged line does not mean unchanged context.** A hotspot marked Safe on commit X may no longer be Safe on commit Y if dataflows or access rules changed.

### Review backlog with owners and deadlines

Every unreviewed hotspot needs an assigned reviewer, risk priority by data class/exposure, due date, and open questions. When review confirms real risk, open a remediation ticket rather than leaving items forever in "reviewed yet unaddressed".

## 23. Integrating SonarScanner into pipelines is more than running one command

Pipelines can submit analyses to SonarQube Server via **SonarScanner CLI**, Maven/Gradle/.NET scanners, or other integrations. Proper setup depends on **language, build tool, and version**. SonarQube analyzes source, yet some languages need bytecode/build metadata or explicit source paths.

### Two sides of scan health to verify

**Build/source health:**

- Exact commit/project key, branch, source roots, languages/modules.
- For Java, compiled classes and source/binaries mapping per scanner/plugin.
- For JS/TS, paths/TypeScript configs and justified generated/dist/vendor exclusions.
- Scanner, server, plugin, and rule versions compatible.
- Errors never masked by pipeline wrappers.
- Test files separated from production source and coverage reports.

**Quality/security review health:**

- Quality Profile actually includes relevant hotspot rules.
- Quality Gate applies to the right branch/new-code scope.
- SonarQube server **completed analysis processing** before CI reads the gate.
- Reviewers hold proper permissions and keep review records.
- Open findings, suppressions, and exclusions have documented rationales.
- Risk evidence never leaks via logs/reports.

### Orchestration diagram

```mermaid
flowchart LR
    A["Checkout exact commit"] --> B["Build/test/scan setup"]
    B --> C["SonarScanner submits analysis"]
    C --> D["SonarQube Server processes"]
    D --> E["Quality Profiles + findings"]
    E --> F["Hotspot human review"]
    E --> G["Quality Gate metrics"]
    F --> H["Evidence + remediation issue"]
    G --> I{"CI policy/branch gate"}
    H --> I
    I -->|PASS| J["Merge/promote per policy"]
    I -->|FAIL/REVIEW| K["Fix, verify, or authorized approval"]
```

**A SonarScanner job exiting 0 does not mean SonarQube Quality Gate PASSED.** Analysis may run asynchronously. CI must wait for or query the exact gate status via your organization's supported integration, never inferring from "upload succeeded".

## 24. Sample SonarQube pipeline for Java/Spring: reference skeleton only

Assume the lab repo uses Maven with a compatible SonarScanner for Maven targeting SonarQube Server. Example:

```bash
# Use only in authorized repositories.
# SONAR_HOST_URL, SONAR_TOKEN come from secure CI secrets/config.
# SonarScanner for Maven plugin must be available and compatible.
./mvnw -B verify sonar:sonar \
  -Dsonar.projectKey=orders-lab \
  -Dsonar.qualitygate.wait=true
```

**Important before copy-pasting:**

- `SONAR_TOKEN` and `SONAR_HOST_URL` are common env var names in several scanners/integrations; verify your exact scanner version **reads** them.
- `sonar.qualitygate.wait=true` waits for the gate in supporting scanner integrations; may require timeouts, permissions, and server readiness. Do not assume uniform behavior across all scanners/runtimes.
- `mvnw` is the project-provided Maven wrapper; Windows uses different invocation. For Gradle projects, use Gradle integration instead of Maven commands.
- `orders-lab` is merely a synthetic project key, not a real project.
- Maven/plugin versions, security profiles, and edition-specific features (like PR/branch analysis) must match your active SonarQube deployment.
- Never place tokens directly in command arguments, committed configs, or logs.
- `verify` may run integration tests with side effects depending on project; ensure build/test setups are vetted with safe fixtures.
- Never scan untrusted branches with unnecessary privileged credentials.

### Illustrative CI structure

```yaml
name: sonarqube-hotspot-review-example

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  analyze:
    runs-on: ubuntu-latest
    timeout-minutes: 50
    env:
      SONAR_HOST_URL: ${{ vars.SONAR_HOST_URL }}
      SONAR_TOKEN: ${{ secrets.SONAR_TOKEN }}
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Setup Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Maven build and Sonar analysis
        run: |
          chmod +x ./mvnw
          ./mvnw -B verify sonar:sonar \
            -Dsonar.projectKey=orders-lab \
            -Dsonar.qualitygate.wait=true
```

**This is an illustrative skeleton, not a production-ready workflow.** Pin actions to reviewed commit hashes/digests, pin the Sonar Maven plugin version, govern secrets/permissions, verify scanner/server compatibility, and check feature availability. Quality Gate conditions **do not inspect the rationale inside each hotspot**, unless the org deploys dedicated workflow/review gates.

### Why never automate "mark all hotspots Safe"?

Bulk-marking Safe to satisfy review metrics **lacks contextual evidence**. It turns quality controls into rubber-stamping. If automating, automate **ticket creation, owner assignment, and status/count checks**, never auto-judging safety from rule IDs.

## 25. Coordinating SonarQube, Semgrep, CodeQL, and ZAP without double-counting

Each tool observes a slice of reality. When SonarQube flags a Security Hotspot, other sources can **supply supporting evidence**, yet not every hotspot demands running all three.

| Problem | SonarQube | Semgrep | CodeQL | ZAP / API tests |
|---|---|---|---|---|
| API generating reset token via PRNG | Prompts review of sensitive API | Custom rules for token flows | Can add dataflow if query/model fits | API behavior, token lifecycle tests |
| Hash in password storage | Flags code needing review | Suitable pattern/taint rule | Query/model for crypto misuse when present | Cannot infer hash algorithm from HTTP response |
| TLS trust-all | Source/config hotspot/vulnerability per rule | Pattern for unsafe verifier | Dataflow/API misuse query per suite | Lab TLS test, staging config |
| CORS wildcard | Config review | Framework config patterns | Suitable queries where available | Browser/preflight/response header checks |
| Open redirect | Source rule/review | Unsafe URL return rule | Source-to-sink flow when modeled | Staging test against allowlist |
| SQLi | May be vulnerability per rule | Source/sink review | Source-to-sink codeflow | Safe synthetic DB/endpoint assertions |
| Raw DOM HTML | Unsafe sink patterns | Rule for `innerHTML` | JS/TS dataflow query | Browser DOM marker assertion |
| BOLA/tenant bypass | Partial hints from code patterns | Custom policy rules | Custom models/queries if feasible | API ALLOW/DENY tests with actor/object fixtures |

**A specific rule may be absent from your current product/edition/query pack.** The table guides **designing complementary checks**, not promising every tool catches every case.

### Deduplicate accurately by root cause

A raw SQL path flagged by SonarQube and CodeQL at the same helper can form **one canonical finding** with two pieces of evidence. Conversely, the same helper called from a public route and an admin route represents two **attack paths with different impacts**; never collapse away actor/reachability distinctions.

### Never use tool count as a security metric

Running four tools without valid test accounts or real source/sink coverage still yields noisy alerts and false negatives. Quality lies in **coverage, context, and remediation**.

## 26. How far can DAST verify a hotspot?

DAST observes the **running** application, typically blind to internal source code details. Choose the right questions and respect boundaries:

### CORS case

Passive ZAP or browser/API tests check response headers and CORS behavior with allowlisted vs external origins. Confirm requests reach the **real endpoint, right deployment, and right role/session**.

### TLS case

A test client can prove connections to a test server with an invalid cert/hostname fail. ZAP only sees proxied/in-scope traffic; it does not automatically inspect every internal TLS client calling outbound services.

### DOM output case

Browser tests verify whether markers render as **text** or unexpected elements/attributes; executable payloads are unneeded to prove HTML parsing on a plain-text sink.

### Reset token case

ZAP generally cannot judge token entropy/CSPRNG quality. Conclusions require source review and unit/integration lifecycle tests rather than an HTTP alert.

### Authorization case

Generic ZAP does not know each object's business invariants. Use API tests where **buyer A creates fixture object → buyer A ALLOW → buyer B DENY**, asserting status/body/side effects. A 401 from unauthenticated requests means **test setup incomplete**, not BOLA safety.

### Safe staging rules

- Obtain approval for hosts/paths/roles and test windows.
- Never use production accounts or real payments/emails/webhooks.
- Run active scans only with owner approval, rate budgets, kill switches, and reset plans.
- Never follow redirects to out-of-scope hosts.
- Never collect or publish raw tokens/HARs/cookies.
- When sessions expire or apps return 429/503, mark **SCAN_INCOMPLETE** instead of raising load.

**Conclusion:** DAST helps verify behavior for certain hotspots, yet never replaces **source/context review**.

## 27. Governance: who reviews, who accepts risk, who verifies fixed?

An effective hotspot review program needs **accountability and audit trails**. Someone skilled at reviewing code may not hold authority to accept risk for multi-tenant assets.

### Role assignment

| Role | Responsibility |
|---|---|
| Developer | Explain code/callflow intent, write fixes and unit tests |
| Code owner | Review source/quality profile/scan config changes |
| AppSec reviewer | Verify invariants, conclude hotspots and false positives |
| QA / Test engineer | Design regressions and API/browser controls |
| Platform/DevOps | CI, source/scope, secrets, scan health, staging |
| Service owner | Prioritize, accept tickets and remediation deadlines |
| Authorized risk approver | Approve time-boxed exceptions per policy |
| Auditor/compliance when needed | Inspect evidence lineage and progress |

**One person may wear multiple hats in small teams**, yet hotspot review authority and **risk acceptance** authority remain distinct decisions governed by organizational policy.

### Checkpoints before closing a review

- Review ties to exact commit/rule/line.
- Context complete: purpose, source/sink, actor, trust boundary.
- Expected/observed or sufficient code evidence supports conclusion.
- Owner and review date recorded.
- Status matches running SonarQube version semantics.
- If risk exists, remediation ticket or authorized waiver exists.
- Re-review triggers set for contract/role/route/profile changes.
- No secrets stored in comments/reports.

### Backlog size alone does not reflect risk

100 "To review" hotspots in a demo UI are not automatically riskier than 1 internet-exposed reset-token hotspot. Prioritize by **asset value, exposure, attacker control, data class, exploitability, and age/SLA**, not raw counts.

## 28. Missing scan results: distinguish "no hotspots" from "could not scan"

Signs of weak scan integrity:

| Symptom | Possible cause | Check needed |
|---|---|---|
| 0 hotspots after editing Quality Profile | Hotspot rules disabled | Diff rule/profile versions |
| PR lacks analysis despite running build | PR/branch setup or edition limitation | Project/branch analysis config |
| Java source unanalyzed | Missing binaries/classpath or excluded module | Build/scanner diagnostics |
| TSX components yield no results | Source root/exclusions/language issues | File inventory and rule activation |
| `sonar.sources` changed to frontend only | Backend dropped from scope | Expected-module coverage check |
| Quality Gate PASS despite vulnerabilities | Gate ignores corresponding type/metric | Review gate conditions and backlog |
| Scanner upload succeeded yet UI stale | Async analysis still processing | Server processing status |
| Hotspot "vanished" after refactor | Rule mapping or file rename | Trace codeflow/artifact, do not auto-mark Fixed |
| Rule ID changed after upgrade | Rule/model migration | Deduplicate and audit mapping |
| CI job timed out yet stayed green | Wrapper/continue-on-error flaw | Fail-closed integrity gate |
| DAST never reached protected routes | Expired test token/wrong fixture | Auth health, ALLOW baseline |
| Review comment leaked token | Unsanitized evidence | Remove/block, assess rotation |

### Three conclusions to distinguish

- **PASS_WITHIN_SCOPE:** scan and review completed per policy within declared scope.
- **SCAN_FAILED / SCAN_INCOMPLETE:** insufficient evidence because tool/build/target/query/rules failed to run properly.
- **NEEDS_VERIFICATION:** scan found items, humans lack context to conclude yet.

**SCAN_INCOMPLETE** is not a false positive and must never be flipped to Safe.

## 29. Integrated case study: reviewing 6 hotspots on an orders service

**Hypothetical context:** An `orders-api` service uses Spring Boot, Spring Security, a React frontend, REST APIs, and buyer/support/admin roles. SonarQube analyzes a release candidate and surfaces six code points for review.

### Six simulated cases

| Case | Code pattern | Detection context | Preliminary conclusion |
|---|---|---|---|
| `HS-01` | `Random` for banner order | Demo UI only, no auth/secrets | Potentially Safe after reviewing call sites |
| `HS-02` | `Random` for reset code | Account recovery flow | Needs fix/full lifecycle review |
| `HS-03` | `setAllowedOrigins("*")` | Credential-free `/public/catalog` API | Potentially Safe if public contract verified |
| `HS-04` | Trust-all hostname verifier | HTTP client shared across staging & prod payments | High risk, needs fix and profile tests |
| `HS-05` | Logging `Authorization` header | Deployed debug interceptor | Needs fix, assess secret exposure |
| `HS-06` | `innerHTML = response.message` | SPA error toast post-login | Check source/DOM context |

### First review pass

**HS-01:** Reviewer inspects all `BannerOrder` call sites on commit X, confirms impact is UI shuffle only, cites test `UI-SHUFFLE-01`, and records scoped Safe.

**HS-02:** Reviewer refuses Safe even though the scanner only raised a hotspot. Opens a task to switch to `SecureRandom` with adequate entropy, one-time-use, TTL, rate limits, token storage, and tests. Marks fixed verified only once verified in deployed artifacts.

**HS-03:** Inspects data contract: `/public/catalog` serves public data only, no cookie auth, intentionally open CORS. Tests preflight/responses with allowed/external origins and checks server-side policy. Potentially Safe if strictly aligned with contract; re-review if endpoint ever adds user-specific data.

**HS-04:** Trust-all TLS code lives in a shared component used by staging/production. A class name like `DevHttpClient` does not prove prod skips it. Inspect dependency injection, artifact flags, trust store configs, and tests rejecting invalid certificates/hostnames. Prioritize remediation over Safe.

**HS-05:** Because raw headers can carry bearer tokens, strip from logs. If real tokens were ever logged, assess incident scope, access, retention, and rotation; never attach raw logs as public evidence.

**HS-06:** Test with a harmless HTML marker on authorized staging under the right account/journey to check if DOM creates unexpected elements. If external APIs/users influence error messages, switch to `textContent`/safe UI output. Never treat an enabled CSP as proving the root cause fixed.

### Hypothetical outcomes and recording format

```yaml
case_study: SONAR-HOTSPOT-REVIEW-LAB
source_commit: "approved-lab-commit"
sonar_instance: "approved-version"
findings:
  - id: HS-01
    review: SAFE_CANDIDATE
    evidence: "UI-only call sites + synthetic test"
  - id: HS-02
    review: REMEDIATION_REQUIRED
    evidence: "Reset-code generator + lifecycle review"
  - id: HS-03
    review: SAFE_PENDING_CONTRACT_CHECK
    evidence: "Public catalog API contract"
  - id: HS-04
    review: REMEDIATION_REQUIRED
    evidence: "Shared TLS client production reachability"
  - id: HS-05
    review: REMEDIATION_AND_INCIDENT_ASSESSMENT
    evidence: "Sensitive logging path"
  - id: HS-06
    review: NEEDS_DOM_VERIFICATION
    evidence: "SPA error-toast output sink"
published_report: SANITIZED_SUMMARY_ONLY
status: EXERCISE_NOT_EXECUTED
```

YAML labels are **internal exercise statuses**, not SonarQube UI statuses. **Never** represent this case study as a real finding or a successful scan.

## 30. Hands-on exercise: writing an evidence-backed hotspot review ticket

### Task 1 — Pick a case and state the security invariant

Select `HS-02` (reset token) or `HS-06` (DOM error toast). Write precisely what must hold:

- `HS-02`: token is unpredictable, has sufficient entropy, and is single-use within its expiry window.
- `HS-06`: API messages must render as **text**, never becoming HTML/DOM structure when the contract is plain text.

### Task 2 — Trace input/source and sink

| Field | Question |
|---|---|
| Source | HTTP query, API response, random generator, or trusted constant? |
| Sink | Reset verification, DOM parser, logger, or SQL execution? |
| Actor | Anonymous, logged-in buyer, support/admin? |
| Data class | Authentication secret, public text, PII? |
| Trust boundary | Does data cross from client/untrusted to server/parser? |
| Reachability | Does the route/feature/profile run in the tested artifact? |
| Control | CSPRNG, TTL, textContent, sanitizer, authZ? |

### Task 3 — Provide two paired control tests

**HS-02:** Unit test verifying token generator uses CSPRNG with designed format/entropy; integration test verifying TTL/one-time-use/rate limits on synthetic data without printing real tokens.

**HS-06:** Browser test confirming valid ALLOW messages render and harmless markers display as literal text without creating a new `em` element. Failure control: unauthenticated sessions or unreachable routes must report **SCAN_INCOMPLETE**, never secure.

### Task 4 — Record the review decision

Use the template:

```yaml
review_id: SONAR-LAB-HS-001
rule_id: "from-real-SonarQube-analysis"
project: "orders-api-lab"
source_commit: "approved-test-commit"
purpose: "describe what code is intended to do"
security_invariant: "define expected protection"
actor_and_data: "test actor and data class"
source: "where untrusted or sensitive data originates"
sink: "where data is interpreted or consumed"
controls_verified: []
test_cases:
  - "ALLOW-01"
  - "NEGATIVE-01"
observed: "NOT_RUN"
decision: "NEEDS_VERIFICATION"
reason: "No evidence collected yet"
owner: "reviewer-to-be-assigned"
evidence_ref: "restricted-location"
recheck_trigger: "relevant feature/config/role change"
```

This template **has no value as a completed review** while `NOT_RUN` or `NEEDS_VERIFICATION` remains. Populate with actual observations rather than copying rule descriptions.

### Task 5 — Propose CI gates and audits

Design two goals:

1. **PR:** new hotspots reviewed by authorized personnel, valid analysis/scope, no unaddressed confirmed high risks violating policy.
2. **Backlog:** old hotspots carry owners, due dates, classifications, and debt-reduction plans; risk acceptance never folded into Safe.

Document how to catch **scan failures/rule disabling** and prevent bulk-marking Safe merely to hit 100%.

### Task 6 — Write reporting tests

Distinguish at least four scenarios:

- New unreviewed hotspot → REVIEW_REQUIRED.
- Hotspot marked Safe with scoped evidence → REVIEWED, monitor re-review triggers.
- Finding with confirmed risk, unfixed → REMEDIATION_REQUIRED / release policy.
- Zero hotspots because scanner skipped module → SCAN_INCOMPLETE, never PASS.

## 31. Self-check questions

1. **Is a Security Hotspot always a vulnerability?** No; it is a point requiring contextual review.
2. **Does a hotspot marked Safe mean the rule misfired?** No; usage may be safe and that is an intended outcome of review.
3. **Why do `Random` for banners and reset tokens differ?** One protects no asset, the other protects account access.
4. **Does swapping `Random` for `SecureRandom` alone solve all reset-token security?** No; entropy/TTL/one-time-use/rate limits also matter.
5. **Are fast hashes like MD5 suitable for password storage?** No; use a salted/cost-tunable password KDF.
6. **Is wildcard CORS always a critical vulnerability?** Not by default; check data class, credentials, and contract.
7. **Does CORS replace server-side authorization?** No.
8. **Can a hostname verifier always returning true be deemed safe just because the class name includes Test?** No; check deployment/profiles.
9. **Is an HTML-encoded raw redirect URL safe?** Insufficient; validate route/scheme/origin.
10. **Can bearer tokens go into SonarQube review comments to prove logging risks?** No; use redacted evidence and restricted references.
11. **Does a response containing an `<em>` marker prove XSS?** No; inspect DOM parser/elements and context; harmless tests only prove specific boundaries.
12. **Does "100% reviewed" mean "100% fixed"?** No; review coverage and remediation differ.
13. **How does Quality Profile differ from Quality Gate?** Profile selects rules; gate evaluates result conditions.
14. **Do disabled rules and 0 hotspots prove safety?** No; that can be a coverage gap.
15. **Does a hotspot marked Safe at commit X stay Safe at commit Y?** Not if callers/roles/features/configs changed.
16. **Does Acknowledged mean risk accepted?** No; risk acceptance needs dedicated approvers, scope, and expiry.
17. **Can a finding vanishing after file exclusion be called fixed?** No.
18. **Can ZAP evaluate all secret-generation logic from HTTP responses?** No; source/tests matter.
19. **Does a BOLA test returning 401 due to missing login prove permissions work?** No; auth setup is incomplete.
20. **What must reviewers record beyond "OK"?** Purpose, invariant, trust boundary, controls, expected/actual, version, and evidence.
21. **Do Semgrep and CodeQL reporting the same SQLi always need two separate tickets?** Not necessarily; deduplicate by root cause while preserving entry paths.
22. **Can changing SonarQube edition/rulepacks alter results?** Yes; track provenance and feature limits.
23. **If a PR has an unreviewed hotspot and a dev is in a rush, can they click Safe to merge?** No; follow policy review/approval workflows.
24. **Is an empty scan from a failed SonarScanner treated as Safe?** No; SCAN_FAILED.
25. **Does an active risk waiver mean the root cause is fixed?** No; it is only temporary risk acceptance.
26. **When is a finding closed as fixed?** When root cause is fixed and verified on updated artifacts with properly scoped scans/tests.
27. **Does a CSP blocking script execution replace fixing raw HTML sinks?** No; normally defense in depth only.
28. **How can hotspots-reviewed rates be gamed?** Baseless Safe marking, disabling rules, dropping scope, or altering new-code definitions.
29. **Why run ALLOW tests before DENY tests?** To verify valid endpoints/actors/objects and confirm checks hit real functionality.
30. **What is the ultimate goal of hotspot review?** Evidence-backed, accountable decisions, not shrinking alert counts.

## 32. Review completion and CI/CD integration checklist

- [ ] Verified exact SonarQube instance, version/edition, project, branch, and commit.
- [ ] Read rule and checked whether finding is a Security Hotspot or Vulnerability.
- [ ] Documented clear security invariant for every hotspot needing review.
- [ ] Inspected code context, callers, wrappers, configs, and runtime artifacts when needed.
- [ ] Identified true API purpose, not just method/class names.
- [ ] Identified source/sink, data class, actor, tenant, trust boundary, and reachability.
- [ ] Verified controls fit flaw class: CSPRNG, KDF, TLS, CORS, SQL bind, URL policy, or text encoding.
- [ ] Ran ALLOW and DENY/unsafe-safe pairs when testing.
- [ ] Never used production data/real secrets in test cases or reports.
- [ ] If using ZAP/DAST, scanned authorized staging only with proper auth and side-effect limits.
- [ ] Distinguished Safe hotspots from false positives and risk acceptance.
- [ ] Safe records rationale, evidence, owner, scope, and re-review triggers.
- [ ] Findings with real risk have remediation tasks, risk ratings, and deadlines.
- [ ] Waivers/accepted risks have approver, compensating controls, scope, and expiry date.
- [ ] Never used Acknowledged or Safe to hide unapproved risks.
- [ ] Fixed items include code changes, regression tests, rescans, and matching artifacts.
- [ ] Never closed issues solely because alerts disappeared after rule/profile/scope changes.
- [ ] Quality Profile activates appropriate rules per language/framework.
- [ ] Quality Gate enforces new-code reviews and security policies per version/instance.
- [ ] Understands "100% hotspots reviewed" does not mean "zero vulnerabilities".
- [ ] Assigned owners and SLAs for legacy hotspot backlogs, not just PR new code.
- [ ] Monitors tool failures, source/bytecode coverage, analysis processing, and scan freshness.
- [ ] SonarScanner never runs with excess privileges/secrets; untrusted PR code never gets strong tokens.
- [ ] Report comments/issue trackers/SARIF/HAR redact sensitive data and enforce permissions.
- [ ] Semgrep/CodeQL supplement source-to-sink/rules without replacing contextual review.
- [ ] ZAP/API/browser tests verify authorized runtime behavior without claiming total coverage.
- [ ] Reports classify **Safe / needs verification / remediation / fixed verified / risk accepted**.
- [ ] Every conclusion records reviewer, timestamp, version, and evidence reference.
- [ ] Re-review triggers exist when roles/feature flags/frameworks/rulepacks/deploy contexts change.
- [ ] This content has not yet undergone STEP 6 academic Content QA and does not replace approved internal policies.

**Conclusion:** **SonarQube Security Hotspots are an invitation for accountable review**, neither a verdict of "exploitable bug" nor an automatic ticket to click "Safe". A trustworthy review progresses from **code purpose and security invariants → data sources/sinks, actors, and reachability → active effective controls → safety evidence → decisions with owners and expiries**. Hotspot-reviewed percentages, Quality Profiles, and Quality Gates hold meaning only when the scanner genuinely covers the codebase and statuses are recorded honestly. Paired with **Semgrep, CodeQL, ZAP, and API/browser testing**, DevSecOps teams can separate real risk from review prompts, fix root causes, manage false alarms, and maintain clean CI/CD audit trails.
