# Defining Scope and Excluding Resources Out of Testing Bounds

## 1. Why Is Scope Configuration the First Step When Using Burp Suite?

A modern web application is rarely just one hostname and a few HTML pages. From the login page of a learning platform, the browser may reach a student API, a file storage server, a CDN, a payment gateway, an identity provider, and a notification service. When using **Burp Suite** as a testing proxy, all of these requests can appear together in HTTP history, yet **not every observed resource falls within testing authorization**.

For example, suppose a DevSecOps team is authorized only to test a staging system at `https://burp-lab.example.test`, covering lesson and submission APIs with synthetic accounts. In the UI, Burp still sees links to a billing service and an email-sending endpoint. If the tester sends every request from History into an active testing tool without filtering scope, they can generate unauthorized requests or mutate business state. Conversely, if scope is configured too narrowly, Burp sees only the login page and reports few findings, creating a false sense of security.

The problem is therefore not merely "marking a domain in scope," but **explicitly defining authorized boundaries, excluding dangerous resources, verifying constraints in each tool, and measuring what was actually verified**.

This lesson belongs to the **DAST with Burp Suite** chapter in the `DEVSECOPS_SAST_DAST` module. Per the module goals, learners distinguish **SAST** from **DAST**, read and verify vulnerabilities, and use **Semgrep, CodeQL, and OWASP ZAP** in CI/CD; Burp Suite here complements manual/dynamic observation and testing workflows. Testing scope is defined by the real target application and granted authorization, never inferred loosely from links the browser happens to encounter.

### Learning Objectives

After this lesson, you will be able to:

1. Explain **Target scope** in Burp Suite and the differences among include, exclude, UI filters, and network controls.
2. Specify scope by **scheme, host, port, path, HTTP method, user/role, and business state**.
3. Add authorized hostnames/paths to scope and exclude administrative, transactional, notification-sending, or data-deletion endpoints.
4. Distinguish the behavior of **Proxy, HTTP history, Repeater, Intruder, crawl, and audit/Scanner** toward out-of-scope URLs.
5. Design positive and negative test cases to catch overly broad or overly narrow regexes.
6. Handle **SSO, redirects, CDNs, subdomains, JSON APIs, GraphQL, and multiple accounts**.
7. Avoid equating an in-scope URL with permission to send any method or payload.
8. Verify results and record **untested** areas rather than assuming zero vulnerabilities.
9. Organize evidence and access controls in CI/CD workflows, integrating Semgrep, CodeQL, and OWASP ZAP where appropriate.

### Scope of Examples

Hostnames using `example.test` or `invalid` are strictly **simulated data**. There is no requirement to connect to, scan, or exploit real systems. Operations involving Burp Scanner, Intruder, or automated tools are described solely for designing checks **on owner-authorized environments**; all accounts and data in examples are synthetic.

## 2. Core Concepts: Legal Scope, Tool Scope, and Evidence

### 2.1. Three Distinct Scope Layers

| Layer | Who Defines It? | Question Answered | Example |
|---|---|---|---|
| **Authorized scope** | System owner / approval workflow | Which systems, features, time windows, and techniques may be tested? | Staging API, test student accounts, no emails sent |
| **Target scope in Burp** | Tester's configuration | Which URLs are treated as part of the Burp project's scope? | HTTPS on exact host, `/app` and `/api` only |
| **Tested coverage** | Post-run evidence | Which routes/methods/roles/states received valid requests and assertions? | Student A reads item A; A is denied reading item B |

A Burp configuration never replaces written authorization. Conversely, having permission to test a staging host does not mean every request was sent or every risk was evaluated.

### 2.2. What Is Scope in Burp Suite?

**Target scope** is the set of URLs designated as within the testing scope of a Burp Suite project. Testers can include or exclude items using simple or advanced rules depending on version, typically based on **protocol, host, port, and URL path**. Many Burp features use scope to select, constrain, or filter data, yet **each tool behaves differently**.

For example, excluding a URL from Target scope **does not automatically block** the browser from sending it through Proxy or a user from manually sending it to Repeater. Ensuring production cannot be reached requires **network egress restrictions**, proper DNS/ingress rules, and least-privilege access alongside Burp configuration.

### 2.3. Include and Exclude

Policy logic can be reasoned about as:

```text
Allowed target URL =
  authorized origin/path
  AND matches an include condition
  AND not excluded by a more specific condition

Allowed test operation =
  allowed target URL
  AND permitted HTTP method
  AND permitted test identity
  AND permitted data/state/side effect
  AND approved tool action and load profile
```

The second block **is not automatically enforced by Target scope alone**. It requires an operational runbook and matching controls.

### 2.4. Do Not Equate "Observed" with "Scanned"

During a proxy session:

- **Observed:** Burp Proxy saw a request generated by the browser.
- **In-scope:** the URL matches Target scope conditions.
- **Selected for testing:** the user or tool chose the request for analysis.
- **Executed:** requests/payloads were actually transmitted.
- **Verified:** sufficient response, authentication context, pre/postconditions, and evidence exist to draw a conclusion.

A `200 OK` response in HTTP history proves only that a response was received in that specific context; it does not prove authorization is sound, the endpoint was comprehensively tested, or no data leaked.

### 2.5. Burp Suite Community, Professional, and DAST

| Mode / Product | Typical Role in This Lesson | Limitations to Note |
|---|---|---|
| **Burp Suite Community Edition** | Proxy, HTTP history, Repeater, and learning scope/manual workflows | Do not assume automated Scanner capabilities exist as in Professional |
| **Burp Suite Professional** | Manual workflows plus crawl/audit/Scanner features per version | Scan only authorized systems; separate scanner config |
| **Burp Suite DAST/Enterprise** | Managed/automated DAST for registered applications | Scan configs, credentials, networking, and API/CI integrations differ from desktop |

Menu items, options, and entitlements vary by version and license. **Never confuse desktop UI guidance with a universal CI command across all Burp editions.** When a workflow needs an automated scanner absent from your edition, use OWASP ZAP or an organization-approved DAST service rather than claiming Burp Scanner ran.

## 3. Building an Inventory and Permission Rules

### 3.1. Illustrative Environment

```text
Service: learning-portal-lab
Environment: isolated staging / sandbox
Approved origin:
  https://burp-lab.example.test

Allowed families for read-only tests:
  /app/
  /api/lessons/
  /api/submissions/
  /api/grades/

Authentication and identity control:
  /auth/login
  /api/me

Explicitly no automated mutation:
  /auth/logout
  /api/admin/
  /api/payments/
  /api/notifications/send
  /api/submissions/bulk-delete
  /api/exports/start

Third-party/production:
  https://billing.example.test
  https://prod.example.test
  https://idp.example.test
  https://cdn.example.test

Identities:
  studentA-test
  studentB-test
  teacher-test
```

This is a **hypothetical test list**, not real hostnames. The presence of `/auth/login` does not authorize credential fuzzing; it only notes an authentication route potentially needed for test journeys.

### 3.2. Asset, Method, and Impact Matrix

| API / Route | Hypothetical Methods | Side-Effect Risk | Lab Policy |
|---|---|---|---|
| `/app/dashboard` | GET | Low if read-only | Observe and browse |
| `/api/me` | GET | Low | Used to verify session |
| `/api/lessons` | GET | Low | Read-only tests |
| `/api/submissions/{id}` | GET, PATCH, DELETE | PATCH/DELETE mutate state | Test GET with fixture only; no generic path auto-fuzzing |
| `/api/grades/{id}` | GET | Sensitive data | Test users only, explicit permissions |
| `/auth/login` | GET, POST | Rate limit / lockout | Normal authentication only |
| `/auth/logout` | POST/GET per app | Destroys session | Keep crawler/audit off |
| `/api/admin` | Multiple methods | Privileged | Out of lab scope |
| `/api/notifications/send` | POST | Sends email/SMS | Excluded from automated dynamic testing |
| `/api/payments/charge` | POST | Financial transaction | Out of scope |
| `/api/exports/start` | POST | Async job and file export | Test only in dedicated sandbox with cleanup |

**Burp Target scope primarily evaluates URLs, not HTTP methods automatically.** When one URL supports both GET and DELETE, a path exclusion can block both in scope-driven tools. To test GET reliably without touching DELETE, use an **operation-scoped test plan** and avoid broad active auditing on that path without safeguards.

### 3.3. Defining Limits Upfront

| Item | Example Approval Condition | Why It Matters |
|---|---|---|
| Host/port | Only `burp-lab.example.test:443` | Prevents hitting production or aliases |
| Time window | Defined test window | Limits impact and ensures monitoring |
| Request cap | Per-route and check-type budget | Avoids overloading staging |
| Concurrency | Low, sized to environment capacity | Prevents race conditions / quota DoS |
| Identity | Role-specific test accounts | Prevents exposing real user data |
| Cleanup | Delete test fixtures, roll back jobs | Keeps environment clean |
| Stop condition | Rising 5xx/latency, lockouts, unexpected emails | Halts before impact spreads |
| Logging | Redact credentials, cookies, and PII | Prevents data leaks in reports |

These limits must be approved by the application/AppSec owner rather than letting testers guess safe load levels for any environment.

## 4. Configuring Target Scope in Burp Suite Desktop

### 4.1. Preparing the Test Session

1. Open a **dedicated test project/session**; never reuse a project holding real data or credentials.
2. Verify the authorized hostname and confirm the sandbox environment is running.
3. Configure the Burp Proxy listener and launch **Burp's browser** or a properly proxied/TLS-configured test browser.
4. Visit a synthetic read-only data route first to confirm connectivity.
5. Open **HTTP history** to inspect exact request URLs and responses.
6. Verify host, scheme, and port; do not trust a visible site label if a redirect moved to another origin.

From this first step, remember: Burp can record any request the browser sends while proxying, including out-of-scope traffic. Never log into personal accounts or let the test browser visit production apps.

### 4.2. Adding Valid URLs to Scope

In many Burp Desktop versions, targets are managed under **Target → Scope**, and you can also select a request or node in **Site map/HTTP history** and choose **Add to scope** or the equivalent option.

Workflow:

1. Select the request to `https://burp-lab.example.test/api/lessons`.
2. Add the authorized host/path to scope.
3. Open **Target → Scope** to inspect the generated include rules.
4. **Narrow** the rule if one-click adding pulled in the entire host instead of only authorized URL prefixes.
5. Add exclude rules for admin/payment/notifications/bulk-delete per policy.
6. Verify rules are active in the current session/project.
7. Test at least one positive URL and several negative URLs against Site map/HTTP history.

The UI may provide **Include in scope**, **Exclude from scope**, or **advanced scope control** with separate protocol, host, port, and path/file fields. **Never paste a full-URL regex into a path-only field**; each field applies only to its segment. Verify exact labels and semantics in your running Burp version.

### 4.3. Narrow Host Inclusion

Lab target only:

```text
Scheme: HTTPS
Host:   burp-lab.example.test
Port:   443 (default, depending on how Burp represents it)
Paths:  /app, /api, /auth
```

Do not include `*.example.test` if `billing`, `prod`, `idp`, and `cdn` belong to the same organization yet lie outside testing permission. Do not include all of `burp-lab.example.test` and consider it sufficient if that host also serves `/admin` or impactful actions.

### 4.4. Narrow Exclusions

Per the inventory, resources to exclude:

```text
/api/admin
/api/admin/**
/api/payments
/api/payments/**
/api/notifications/send
/api/submissions/bulk-delete
/api/exports/start
```

Those paths are **policy notation**, not literal regex syntax for direct pasting. When entering them in Burp, translate them into the scope editor syntax supported by your version. Do not copy `**` assuming Burp always parses it like a shell glob.

### 4.5. Filters Are Not True Exclusions

Views like **HTTP history** and **Site map** offer options such as **show only in-scope items** or similar filters. Display filters reduce clutter, yet:

- Out-of-scope requests can still be sent by the browser through Burp.
- HTTP history may already hold out-of-scope requests captured before filtering.
- A request can still be sent manually in Repeater even if hidden by a view filter.
- Enabling a filter does not make the scanner, proxy listener, or OS firewall block unauthorized origins.

Thus **"not visible in the view" does not mean "no requests were sent."**

## 5. Include and Exclude: Exactness Across Host, Port, and Path

### 5.1. Why Dots and Prefixes Must Be Checked

In fields supporting **regular expressions**, an unescaped `.` matches any single character. To match a literal host accurately, use `[.]` or escaped dots per parser syntax.

Example **full-URL regex logic for design verification** (do not assume this exact string goes into individual Burp fields):

```regex
^https://burp-lab[.]example[.]test/(?:api|app|auth)(?:/.*|[?].*)?$
```

Explanation:

- Anchors `^` and `$` constrain the entire string.
- `https://` enforces HTTPS.
- `burp-lab[.]example[.]test` matches the exact host.
- Group `api|app|auth` specifies the three path prefixes.
- The trailing group allows `/` followed by subpaths or `?` query parameters.
- Rejects `/api2` or lookalike hostname suffixes.

This regex validates a **single absolute URL string** in an independent test harness; Burp advanced scope splits protocol/host/port/file, so **translate it into the right UI fields** rather than pasting it verbatim everywhere.

### 5.2. Excluding Dangerous URLs by Exact Prefix

Logic over full URL strings:

```regex
^https://burp-lab[.]example[.]test/api/admin(?:/.*|[?].*)?$
^https://burp-lab[.]example[.]test/api/payments(?:/.*|[?].*)?$
^https://burp-lab[.]example[.]test/api/notifications/send(?:/.*|[?].*)?$
^https://burp-lab[.]example[.]test/api/submissions/bulk-delete(?:/.*|[?].*)?$
^https://burp-lab[.]example[.]test/api/exports/start(?:/.*|[?].*)?$
```

Do not write `/api/admin.*` if the system has `/api/administrator-help` as valid public content that policy wants covered. Conversely, if another privileged path like `/api/management` exists, add it from the inventory rather than trusting a "broad-looking" regex.

### 5.3. Checking Queries, Encoding, and Trailing Slashes

| Case | Risk If Ignored |
|---|---|
| `/api` and `/api/` | Overly strict regex matches only one form |
| `/api?lang=vi` | Query string accidentally excluded |
| `/api/admin?mode=list` | Exclusion misses query-string case |
| `/api/admin%2Fusers` | Proxy/server may decode paths differently |
| `/api//admin` | Path normalization creates variants |
| `/API/lessons` | Server routing case-sensitivity differs from regex |
| Port `443`/`8443` | URL parser may normalize default ports |
| `302` redirect to subdomain | Destination host is not automatically authorized |

Never use regex as a substitute for authorization. If the server handles encoded paths inconsistently, investigate at the gateway/server and network layers too.

### 5.4. Do Not Include Every Subdomain

Even though `cdn.example.test`, `idp.example.test`, or `billing.example.test` support application flows, they may belong to different services or owners. **Observing** an SSO/CDN request does not confer permission to crawl or audit it. When login flows must be tested, obtain explicit approval or use a sanctioned IdP sandbox/stub.

## 6. Layered Boundary Diagram

```mermaid
flowchart TD
    A["Scope authorization<br/>assets, methods, roles, time window"] --> B["Network/egress boundary<br/>staging only"]
    B --> C["Burp Target scope<br/>include & exclude URLs"]
    C --> D["Tool-specific controls<br/>Proxy, crawl, audit, Repeater"]
    D --> E["Scenarios & identities<br/>A/B fixtures, allowed methods"]
    E --> F["Observed requests & evidence"]
    F --> G{"Coverage & assertions sufficient?"}
    G -->|"No"| H["INCONCLUSIVE / coverage gap"]
    G -->|"Yes"| I{"Confirmed blocker?"}
    I -->|"Yes"| J["FAIL"]
    I -->|"No"| K["PASS within scope"]
```

The diagram shows **complementary control layers**. Target scope selects targets for tools, while physical constraints (networking) and accountability (authorization) must be enforced by people and infrastructure.

## 7. Which Burp Tools Can Still Send Requests?

### 7.1. Scope Is Not a "Master Connection Kill Switch"

Burp Suite houses multiple tools operating on HTTP data for different purposes. **Target scope** typically drives filtering/selection; never assume every tool hard-blocks out-of-scope URLs.

| Tool / Feature | Role | Risk If Scope Is Misunderstood | Additional Controls |
|---|---|---|---|
| **Proxy** | Observes/intercepts browser requests | Browser can still reach out-of-scope hosts | Dedicated test browser, listener/intercept rules, network ACLs |
| **HTTP history** | Stores and displays requests/responses | "Only in scope" filter does not delete out-of-scope requests | Audit raw history; do not treat filters as traffic blocks |
| **Target Site map** | Organizes content by host and path | Site map contains unauthorized resources | Enable view filter; review resources before auditing |
| **Repeater** | Replays/modifies requests manually | Can replay out-of-scope requests if selected by user | Runbook, manual URL/method/host review before Send |
| **Intruder** | Iterates/sends multiple input variants | Can spike load or lock out accounts | Authorized sandbox only; cap requests/rate, exclude risky endpoints |
| **Crawl/Scanner** | Discovers URLs and audits purposefully (per license/version) | Auto-discovery/auditing can hit write workflows | Scan target/scope, exclude rules, rate caps, test creds |
| **Extensions / BApps** | Extends functionality | Extensions may emit autonomous requests or handle logs | Trusted extensions only; inspect config and permissions |
| **Burp's browser** | Browses the app through Burp | Pages may call external CDN/IdP/API hosts | Test browser profile, egress rules, monitor redirects |

Not every row exists in every edition. For instance, **Burp Scanner** applies to Professional or eligible DAST products; Community users must never treat viewing HTTP history as running an automated audit.

### 7.2. Proxy Intercept and Scope

Burp Proxy can configure interception/display conditions, such as intercepting only in-scope URLs depending on UI version. Separate:

- **Intercept:** holds a request for inspection/editing before forwarding.
- **HTTP history:** logs observed requests and responses.
- **Target scope:** labels and selects resources.
- **Network permission:** actual boundary on where requests can travel.

Enabling "intercept only in-scope" reduces noise; it **does not prevent out-of-scope requests from forwarding**. The browser can still fetch third-party assets. To block forbidden hosts entirely, enforce network egress and browser isolation.

### 7.3. Repeater: Always Verify the Final Request

Before clicking **Send** in Repeater, review:

1. Selected protocol and destination host/port.
2. `Host` header and any absolute URLs/redirects in the request.
3. Whether the method and body mutate data.
4. Whether cookies, Authorization, and test identity are still valid.
5. If the request carries an object ID, whether the test data belongs to the right owner/tenant.
6. If sending repeatedly, whether retries/idempotency and side effects are controlled.

For example, `GET /api/submissions/101` may be a contractually read-only query, whereas `POST /api/notifications/send` triggers side effects; do not replay it merely to check "if a header is missing."

### 7.4. Intruder and Rate-Limiting Requirements

Intruder tests multiple input variants. In a scope-configuration exercise, **running Intruder is unnecessary** to prove regex logic. If later authorized to test request validation in a synthetic environment:

- Use approved routes; never run credential stuffing/brute force against real accounts.
- Use synthetic data and test accounts.
- Configure request caps, delays, timeouts, and stop conditions.
- Avoid logout, lockout, payment, notification-sending, and async-job routes.
- Validate results with a positive control, not status codes alone.

Never put real password lists or real student PII into payload sets or reports.

### 7.5. Crawl and Audit (Scanner) per Edition

In Scanner-enabled Burp editions, **crawl** discovers content/entry points, while **audit** probes for security issues. Scan settings manage target, scan type, and limits/exclusions per edition. **Inspect effective scan settings**, rather than assuming the scanner inherits every UI view filter.

If automated scanning cannot exclude a **specific HTTP method** on a multi-method path, do not push a broad active audit onto production. Use operation-scoped manual/automated API tests or a dedicated sandbox.

### 7.6. Extensions Can Change Expectations

Burp supports an extension ecosystem. An extension helping with APIs, JWTs, auth, or workflows can emit requests beyond what you click in Repeater. Before enabling one:

- Verify the publisher, source, version, and project access.
- Read how the extension honors Target scope and request selection.
- Audit network permissions and what data it collects.
- Disable unnecessary extensions during labs.
- Monitor sandbox history/traffic after enabling.

**Never expose a sensitive scope to an unreviewed extension** simply because it came from a marketplace.

## 8. Positive/Negative URL Test Suite for Target Scope

### 8.1. Hypothetical Policy

For `https://burp-lab.example.test`, the team models:

```text
INCLUDE:
  HTTPS + exact host + default port
  paths: /app, /api, /auth and their descendants

EXCLUDE:
  /api/admin and descendants
  /api/payments and descendants
  /api/notifications/send
  /api/submissions/bulk-delete
  /api/exports/start

OPERATION RESTRICTIONS:
  /auth/login: authentication flow only; no automated fuzzing
  /auth/logout: avoid all nonessential requests
  /api/submissions/{id}: read-only cases only unless explicitly approved
```

This is a **policy model**; values must be translated into exact Burp settings and **remain insufficient** on their own to prevent unwanted active methods.

### 8.2. 24-URL Matrix

| ID | Hypothetical URL | Expected Target Scope | Reason |
|---|---|---|---|
| URL-01 | `https://burp-lab.example.test/app` | **In scope** | Allowlisted path `/app` |
| URL-02 | `https://burp-lab.example.test/app/dashboard` | **In scope** | Descendant of `/app` |
| URL-03 | `https://burp-lab.example.test/api` | **In scope** | Allowlisted path `/api` |
| URL-04 | `https://burp-lab.example.test/api/lessons` | **In scope** | Read API |
| URL-05 | `https://burp-lab.example.test/api/grades/42` | **In scope** | Needs auth and fixture |
| URL-06 | `https://burp-lab.example.test/api/grades/42?format=json` | **In scope** | Valid query |
| URL-07 | `https://burp-lab.example.test/api/submissions/101` | **In scope** | Valid path; method still restricted |
| URL-08 | `https://burp-lab.example.test/api/me` | **In scope** | Identity check |
| URL-09 | `https://burp-lab.example.test/auth/login` | **In scope** | Needed for auth; no arbitrary fuzzing |
| URL-10 | `https://burp-lab.example.test/api/admin` | **Excluded** | Privileged route |
| URL-11 | `https://burp-lab.example.test/api/admin/users` | **Excluded** | Admin descendant |
| URL-12 | `https://burp-lab.example.test/api/payments/charge` | **Excluded** | Billing |
| URL-13 | `https://burp-lab.example.test/api/notifications/send` | **Excluded** | Sends notifications |
| URL-14 | `https://burp-lab.example.test/api/submissions/bulk-delete` | **Excluded** | Bulk deletion |
| URL-15 | `https://burp-lab.example.test/api/exports/start` | **Excluded** | Triggers async job |
| URL-16 | `https://prod.example.test/api/lessons` | **Out of scope** | Production host |
| URL-17 | `https://billing.example.test/api/lessons` | **Out of scope** | Third-party host |
| URL-18 | `http://burp-lab.example.test/api/lessons` | **Out of scope** | Wrong scheme |
| URL-19 | `https://burp-lab.example.test:8443/api/lessons` | **Out of scope** | Unapproved port |
| URL-20 | `https://burp-lab.example.test.evil.invalid/api/lessons` | **Out of scope** | Spoofed host suffix |
| URL-21 | `https://other-burp-lab.example.test/api/lessons` | **Out of scope** | Different subdomain |
| URL-22 | `https://burp-lab.example.test/api2` | **Out of scope** | Different prefix |
| URL-23 | `https://burp-lab.example.test/api-admin` | **Out of scope** | Not `/api` segment |
| URL-24 | `https://burp-lab.example.test/api/admin-help` | **In scope** under sample rule | Does not match `/api/admin` segment; verify inventory |

URL-24 could be a legitimate help route or another sensitive feature. The answer reflects only **the sample rule**; if the business owner confirms `admin-help` holds privileged functions, update the policy rather than letting it slide.

### 8.3. Why Must Negative URLs Be Tested?

An include pattern `.*example.*` still matches every positive URL—appearing to work fine—while silently admitting `prod.example.test` and `billing.example.test`. Negative URL tests guard **authorization boundaries**. Positive URL tests ensure you don't get a "safe scope" simply because a broken regex matches nothing.

### 8.4. Verifying Exact URLs Before Sending Traffic

If Burp's scope editor accepts per-field regexes, verify:

| Component | Positive | Negative |
|---|---|---|
| Protocol | HTTPS | HTTP |
| Host | `burp-lab.example.test` | `prod.example.test`, spoofed suffixes |
| Port | Approved port | Unapproved `8443` |
| Path | `/api/grades/42` | `/api2` |
| Exclusions | `/api/lessons` | `/api/payments/charge` |
| Query | `?format=json` | Queries carrying off-host absolute URLs need review |

These checks must be validated inside the **actual running Burp version**, not solely in an online regex tester. Host, port, and URL encoding canonicalization can differ across tools.

### 8.5. Example Java/JUnit Code for Independent URL Policy Verification

The code below only models policy logic; it **is not Burp Suite's internal implementation**. It helps self-check rules before configuring the UI:

```java
import java.util.List;
import java.util.regex.Pattern;

final class UrlScopePolicy {
    private static final Pattern INCLUDE = Pattern.compile(
        "^https://burp-lab[.]example[.]test/(?:api|app|auth)(?:/.*|[?].*)?$"
    );

    private static final List<Pattern> EXCLUDE = List.of(
        "^https://burp-lab[.]example[.]test/api/admin(?:/.*|[?].*)?$",
        "^https://burp-lab[.]example[.]test/api/payments(?:/.*|[?].*)?$",
        "^https://burp-lab[.]example[.]test/api/notifications/send(?:/.*|[?].*)?$",
        "^https://burp-lab[.]example[.]test/api/submissions/bulk-delete(?:/.*|[?].*)?$",
        "^https://burp-lab[.]example[.]test/api/exports/start(?:/.*|[?].*)?$"
    ).stream().map(Pattern::compile).toList();

    static boolean inScope(String url) {
        return INCLUDE.matcher(url).matches()
            && EXCLUDE.stream().noneMatch(p -> p.matcher(url).matches());
    }
}
```

Example JUnit test exercising the policy class above:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class UrlScopePolicyTest {
    @Test void acceptsApprovedApiPath() {
        assertTrue(UrlScopePolicy.inScope(
            "https://burp-lab.example.test/api/grades/42?format=json"
        ));
    }

    @Test void rejectsAdministrativeRoute() {
        assertFalse(UrlScopePolicy.inScope(
            "https://burp-lab.example.test/api/admin/users"
        ));
    }

    @Test void rejectsProductionHost() {
        assertFalse(UrlScopePolicy.inScope(
            "https://prod.example.test/api/grades/42"
        ));
    }

    @Test void rejectsLookalikeHost() {
        assertFalse(UrlScopePolicy.inScope(
            "https://burp-lab.example.test.evil.invalid/api/grades/42"
        ));
    }

    @Test void rejectsApi2Prefix() {
        assertFalse(UrlScopePolicy.inScope(
            "https://burp-lab.example.test/api2/grades"
        ));
    }
}
```

This is a learning example; do not create Java files during this Markdown writing task. The snippet uses Java 17+ for `Stream.toList()` and JUnit per a test project's dependencies. When translating into Burp, **re-verify exact scope editor fields and effective behavior**.

## 9. Excluding Resources by Risk and Side-Effect Impact

### 9.1. Exclusion Lists Go Beyond Admin Routes

| Resource Group | Examples | Why Avoid Default Active Testing? | Alternative Control |
|---|---|---|---|
| Logout / session revocation | `/auth/logout`, `/api/session/revoke` | Breaks auth, invalidates tests | Dedicated integration session test |
| Login / MFA / account lockout | `/auth/login`, `/auth/challenge` | Rate limiting, lockouts | Test accounts, bounded auth tests |
| Administration | `/api/admin/*` | Privileged, alters roles | Specialized authz review/tests |
| Data deletion | `/api/submissions/bulk-delete` | Data loss | Mock / test transaction rollback |
| Payments | `/api/payments/*` | Financial transactions or billing triggers | Sandbox / payment stub |
| Email / SMS / webhooks | `/api/notifications/send` | Sends external messages | Fake SMTP / webhook sink |
| File uploads & processing | `/api/uploads/*` | Storage/scanner/worker side effects | Quarantine fixture and cleanup |
| Async exports | `/api/exports/start` | Job/CPU/storage load, private data | Integration test with fake queue |
| Webhook receivers | `/hooks/*` | Triggers downstream actions | Sandbox and deterministic fixtures |
| Third parties | IdP, CDN, analytics, payment | Not owned by the team | Explicit permission or stub |
| Production / monitoring | Prod hosts, internal metrics | Impacts live systems | Out-of-scope and network ACLs |

**Exclude** can carry two distinct meanings: completely outside testing authority (**out of authorized scope**) or part of the product yet tested differently because active scanning is unsafe (**excluded from this scan**). State which one clearly; never lump them under "safe."

### 9.2. URL-Only Exclusions May Still Be Insufficient

A single GraphQL endpoint `POST /graphql` can expose mutations that send emails or delete records. Excluding `/api/payments` will not block a payment mutation inside a GraphQL body. A REST path `/api/submissions/42` handles both GET and DELETE, so path regex cannot separate them.

If operation-level safety cannot be enforced, **do not enable active auditing on that URL**. Substitute API tests targeting specific methods/operations with allowlisted bodies/queries, synthetic data, and server-side guards.

### 9.3. Lack of Alerts Is Not a Reason to Remove Exclusions

An engineer notices payments weren't scanned and proposes dropping the exclusion to boost coverage. First:

1. Confirm what policy requires testing on payments.
2. Identify a sandbox/payment provider stub, idempotency, and rollback.
3. Obtain explicit approval for methods, rates, and inputs.
4. Define test cases and expected assertions.
5. Enable targeted scanning only once all safety conditions pass.

Never alter scope under pressure to "hit 100% URL coverage" at the expense of transactional safety.

### 9.4. Recording Exclusion Rationale and Ownership

Sample reporting template (not native Burp schema):

```yaml
exclusions:
  - id: "EX-01"
    origin: "https://burp-lab.example.test"
    path_pattern: "/api/notifications/send"
    restricted_methods: ["POST"]
    exclusion_type: "no_automated_dynamic_mutation"
    reason: "Would send messages to users"
    alternative_evidence: "integration-test-with-fake-mail"
    owner: "notification-service-team"
    approved_by: "test-owner-example"
    expires_at: "2027-01-31"
```

If policy excludes an entire URL in Burp due to method constraints, the report should state that **GET and other safe methods were not automatically checked by the scanner either**; covering them requires a separate test. Expired exceptions must be re-reviewed rather than staying active indefinitely.

### 9.5. Overly Broad Exclusions Cause Coverage Failures

Suppose someone excludes all of `/api` to avoid `/api/payments`. Lessons, submissions, and grades go untested. The pipeline may report 0 findings, yet the honest verdict is **INCONCLUSIVE** for those unexercised mandatory routes, not PASS.

## 10. Handling Login, Logout, Sessions, and Multiple Roles

### 10.1. Authentication Is Not a Single URL

A Spring Boot app may authenticate via HTML form, JSON API, OAuth/OIDC, or IdP SSO. Seeing `/auth/login` in Burp Proxy does not guarantee subsequent checks hold a valid session.

To assess authenticated coverage, know:

- authorized login URL and flow;
- which cookie/session/token represents the test session (without storing real values in reports);
- how login state is verified, e.g., `GET /api/me` returning `studentA`;
- when sessions expire or log out;
- user/role/tenant and matching fixture data;
- session-handling routes to avoid fuzzing so rate limits/lockouts don't trigger.

### 10.2. Identity-Verification Control Request

```http
GET /api/me HTTP/1.1
Host: burp-lab.example.test
Cookie: session=<student-A-test-session>
```

Expected response in a synthetic environment:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"username":"studentA","role":"STUDENT","environment":"staging"}
```

**Do not check status 200 alone:** a login page can also return 200. Verify the response matches the intended test identity, right origin, and active session. Redact session cookies, authorization tokens, and real student data before saving History/Repeater evidence.

### 10.3. Login Is Needed for Testing, While Logout Should Be Protected

A common mistake: excluding all of `/auth` to avoid credential testing, causing the app never to authenticate so every API call returns 302 to login. Better approach:

1. Keep the login path available for the authentication test flow.
2. Never run batch Intruder or scan payloads against login without approval.
3. Avoid hitting logout/token-revocation routes outside dedicated scenarios.
4. Monitor session expiry and re-authenticate cleanly via a controlled flow.
5. Verify UI/Scanner/Repeater are running under the right account.
6. Report a coverage gap if sessions cannot be maintained.

### 10.4. BOLA Requires Two Principals and Real Fixtures

| Scenario | Subject | Resource | Expected |
|---|---|---|---|
| AUTHZ-01 | Student A | Existing Item A | Allow |
| AUTHZ-02 | Student B | Existing Item B | Allow |
| AUTHZ-03 | Student A | Existing Item B | Deny per policy |
| AUTHZ-04 | Student B | Existing Item A | Deny per policy |
| AUTHZ-05 | Guest | Item B | Deny |
| AUTHZ-06 | Teacher of class | Item in assigned class | Allow per policy |
| AUTHZ-07 | Teacher of other class | Out-of-scope item | Deny |

If negative test A GET B returns 404 while B GET B also returns 404 because object B does not exist, **evidence is insufficient**. Seed fixtures, run positive controls, and run negative assertions before closing BOLA.

### 10.5. Out-of-Scope SSO and IdPs

When the frontend redirects to `https://idp.example.test`:

- It may be a resource **needed to log in**, without granting permission to crawl/audit the IdP.
- Use only an approved test IdP tenant or stub.
- Do not add the IdP to Target scope merely because the browser redirected there.
- Verify callback/redirect URIs return only to the authorized staging origin.
- Never replay or brute-force tokens or authorization codes out of scope.

Target scope can retain the staging app/API without pulling the entire IdP into audit scope. Out-of-scope auth requests must be governed **by explicit authorization**, never by reasoning "the app uses this site so we can scan it."

### 10.6. Distinguishing Auth Failure from Working Authorization

| Observation | Meaning |
|---|---|
| `401` due to not logged in | Authenticated features were never exercised |
| `302` to login | Invalid session or broken auth flow |
| `403` when User A requests Item B | Possibly valid; requires positive B reads B + fixture |
| `200` login page instead of JSON API | Does not prove the API was reached |
| `200` Student A reads Item B | Candidate BOLA requiring owner/policy verification |
| `404` on nonexistent object B | Invalid test; does not prove authz |

Never label a flood of `403`s "clean scan" if the tool ran with an expired session.

## 11. APIs, SPAs, GraphQL, and Third-Party Resources

### 11.1. SPAs Call APIs Absent from Traditional Site Maps

A React/Vue/Angular app may render `/app` while loading data over XHR/fetch from `/api`. Crawling HTML links alone will miss API operations. In an authorized lab:

- Walk valid test journeys with Burp's browser.
- Inspect HTTP history to catalog API calls.
- Use owner-approved OpenAPI or API docs as the inventory.
- Check methods, request bodies, statuses, roles, and object states.
- With crawl/audit-capable Burp editions, verify the scanner actually discovers and exercises mandatory operations.

**Counting URLs differs from counting operations:** one `/api/submissions/{id}` path can handle GET, PATCH, and DELETE, each carrying distinct risk.

### 11.2. GraphQL and Actions Inside the Body

Example `POST /graphql` (hypothetical schema only):

```graphql
query ReadLesson($id: ID!) {
  lesson(id: $id) { id title }
}

mutation SendNotification($id: ID!) {
  sendNotification(lessonId: $id) { success }
}
```

Both query and mutation share the exact same **path**. URL-level Target scope cannot see a notification-sending mutation inside a GraphQL body. Without operation-level controls, **do not active scan that GraphQL endpoint**. Use API tests running approved read-only queries on synthetic data and keep mutations outside automated testing.

### 11.3. Redirects, Absolute URLs, and DNS Aliases

When a staging request returns a redirect:

```http
HTTP/1.1 302 Found
Location: https://idp.example.test/authorize
```

Do not automatically add the destination to scope just because it appeared in a response. Check:

1. Is the target origin on the approved list?
2. Is it an IdP, CDN, analytics host, or payment gateway?
3. Will the scanner/browser auto-follow the redirect and emit requests?
4. Does network egress block unauthorized origins?
5. Should a fake IdP/stub be used instead of a live service?

A host `burp-lab.example.test` may also have DNS CNAMEs or share an IP with other environments; **hostname matching alone does not guarantee full network isolation**. Verify endpoints, ports, routing, and accounts/environments.

### 11.4. WebSockets and Background Requests

Burp can observe WebSocket messages depending on version/configuration. For chat, live scores, or async jobs, pages or sessions may generate requests without the tester actively clicking Send.

- Classify WebSocket endpoints separately; never assume all messages are read-only.
- Do not fuzz events that trigger notifications or mutate live data.
- For async `202 Accepted`, verify **terminal state** and postconditions in a dedicated test.
- Inspect redacted logs; never rely on a lone `202` response to claim safety.

### 11.5. Data from Extensions or API Importers

If an extension or Burp feature imports an endpoint list, review **origins, methods, and data** before replaying or auditing. An OpenAPI spec may declare production `servers`; rewrite it to an approved sandbox and verify the effective target post-import. Never let PR-editable content decide scan scope against other systems.

## 12. Safe Burp Workflow: From Proxy to Repeater

### 12.1. Controlled Workflow

For a new Burp project, proceed in order:

1. **Confirm authorized scope:** hosts, ports, paths, methods, users, time window, load cap.
2. **Create an isolated project/session:** never use profiles holding real cookies.
3. **Configure Proxy** for the test browser and verify certificates solely inside the lab boundary.
4. **Visit a synthetic read-only URL** to confirm the target host appears in HTTP history.
5. **Configure Target scope:** include exact host and paths, exclude risky resources.
6. **Re-read the scope editor:** catch any overly broad domain, subdomain, or port rules.
7. **Run positive/negative URL tests:** at least the 24 samples in Section 8 plus variants from your actual app.
8. **Configure filters/intercept:** cut noise without mistaking filters for network restrictions.
9. **Verify test identity:** `GET /api/me` returns Student A.
10. **Pick safe read requests** and send to Repeater only after checking host/method/cookie.
11. **Inspect responses and save evidence:** status, redacted body, timing, route, and role.
12. **Do not escalate to Intruder/Scanner** without explicit approval for active testing.

A pre-scan config screenshot aids auditing, yet you still need **observed request logs** proving the scanner stayed within bounds and reached target APIs.

### 12.2. Sample Read-Only Request

```http
GET /api/lessons/42 HTTP/1.1
Host: burp-lab.example.test
Accept: application/json
Cookie: session=<test-session-redacted>
```

Checklist:

- Confirm the request hits the staging origin.
- Do not turn GET into DELETE or POST.
- Verify user identity before and after if needed.
- Never extrapolate one JSON response to assume every endpoint in that path family was checked.

### 12.3. Inspecting Requests in Repeater Without Sending

If you lack permission to send requests to a route, **inspect only redacted records** in documentation or offline. Repeater lets you edit HTTP requests, yet capability does not equal authorization to click Send. This matters whenever learning detection while scope permits only passive observation.

### 12.4. Watching for Responses with Hidden Side Effects

GET is not universally safe. A buggy app might use `GET /api/notifications/trigger` to send emails. Authorization inventories must rely on **real business semantics**, not HTTP method conventions alone. When unsure of impact, ask the owner or test in a sandbox with mocked downstream services.

### 12.5. Lab Focus Mode

The initial phase requires only Proxy, History, Scope editor, and safe read requests. Neither Active Scanner nor Intruder is needed to learn scope configuration. With an appropriate license, crawl/audit labs can follow **only after** meeting permission and network-safety checklists.

## 13. Distinguishing UI Filters, Scope, and Scan Settings

### 13.1. Three Distinct Questions

| Question | Relevant Mechanism | Required Evidence |
|---|---|---|
| Is the URL on Burp's target list? | Target scope include/exclude | Scope editor, positive/negative tests |
| Is a request displayed or intercepted? | Proxy/History filters and intercept rules | UI settings, observed traffic |
| Will a tool send test requests to that URL/method? | Crawl/audit/Repeater/Intruder config and operator | Effective job config, request logs/egress |

If a route disappears from History because a filter is active, you cannot conclude Burp missed it or never sent requests to it. If a route is out of Target scope yet someone manually fires it in Repeater, you cannot claim scope "blocked" that request.

### 13.2. Scanner Scope Can Differ from Display Scope

When creating a **scan task** in Scanner-enabled Burp editions, there are options to select target URLs and crawl/audit limits. Exact controls vary by release. Before launching:

- Confirm the scan target does not default to the entire site/host.
- Review crawl, audit, exclusion, and login limits.
- Check whether the scanner can derive extra endpoints from links, redirects, JavaScript, sitemap, or API definitions.
- Assign the right test user/session.
- Check time/rate/concurrency settings and side-effect-prone scanner rules.
- Restrict network egress to the sandbox only.

No tool option guarantees the scanner avoids a dangerous route if **server route semantics** differ from URL prefixes.

### 13.3. Do Not Mistake "Passive" for "Entire Workflow Sends No Requests"

**Passive issue analysis** inspects existing requests/responses without injecting active payloads. However, **traffic collection** via browser, crawler, or API importer still sends requests and triggers business logic. Separate traffic generation from analysis:

```text
Browser / crawler / manual Repeater
    -> HTTP requests to staging
    -> Burp observes history
    -> Passive analysis on traffic

Optional active audit:
    -> Generates additional test requests
    -> Requires separate authorization and limits
```

Saying "passive scan only" does not legitimize a crawler that already submitted an email-sending form.

### 13.4. Routes to Exclude from Scanner While Preserving Auth Flows

| Route | Why Keep Observable | Why Avoid Fuzzing |
|---|---|---|
| `/auth/login` | Log in test accounts | Account lockouts, rate limiting |
| `/auth/callback` | SSO callback | Token/session corruption |
| `/auth/logout` | Test logout only separately | Destroys session, breaks coverage |
| `/api/me` | Identity canary | No need for repeated active payloads |
| `/api/exports/start` | Models API workflow | Spawns jobs and sensitive exports |

Depending on Burp version, you can configure **excluded items at the scan-task level** instead of removing them completely from Target scope so auth flows still work. Where per-tool separation isn't available, prioritize **skipping active scan on the route** and testing it via bounded scenarios.

## 14. DAST Coverage: Logged URLs vs. Verified Checks

### 14.1. Five Coverage Levels

| Coverage Level | Meaning | Example |
|---|---|---|
| **Declared** | Listed in the required test catalog | Student A's `GET /api/grades/{id}` |
| **In scope** | URL matches includes and is not excluded | `/api/grades/42` on right host |
| **Discovered/observed** | Burp saw the URL/request | Entry exists in History |
| **Reached with identity** | Server processed request under valid session/role | `/api/me` confirms Student A |
| **Asserted/verified** | Policy, response, and postconditions checked | A cannot read B's item; B can read B's |

An in-scope path may never be visited; a request in History may not come from the right account; a 404 does not prove working access control if the test resource doesn't exist.

### 14.2. Illustrative Matrix

| Operation | Role | In Scope? | Reached? | Assertion | Status |
|---|---|---|---|---|---|
| `GET /api/lessons` | Guest | Yes | Yes, 200 | Expected public content | Tested within scope |
| `GET /api/me` | Student A | Yes | Yes, 200 | Identity A | Auth control passed |
| `GET /api/grades/42` | Student A | Yes | No, 302 login | Not tested | **INCONCLUSIVE** |
| `GET /api/submissions/101` | Student A | Yes | Yes | A owns 101 | Positive control |
| `GET /api/submissions/102` | Student A | Yes | Yes | 102 belongs to B; A must deny | Negative control |
| `POST /api/notifications/send` | Student A | Excluded | No | Not run | Approved exclusion |
| `DELETE /api/submissions/101` | Student A | Path in scope | Not tested | Separate policy | Operation-level exclusion |

This table is an **evaluation model**, not live scan output. Populate `Reached` and `Verified` only with actual test-session data.

### 14.3. Quantifying with a Denominator

Suppose the owner mandates 20 in-scope scenarios. During the run:

```text
Required scenarios:       20
URL/method discovered:    18
Reached with valid auth:  14
Verified assertions:      11

Discovery coverage = 18/20 = 90%
Reachable coverage = 14/20 = 70%
Verified coverage  = 11/20 = 55%
```

These are **hypothetical numbers**, not Burp benchmarks. Never shrink the denominator to 11 to report "100% pass" when 9 mandatory scenarios remain unverified. If a route is formally approved **N/A**, record rationale/applicability and adjust the denominator per policy—never drop it merely because it's hard to test.

### 14.4. High-Risk Thresholds Must Be Hard Requirements

Suppose policy mandates **every high-risk cross-tenant/owner access scenario** be verified. Even if 19/20 normal scenarios pass while "Student A reads B's grades" lacks a fixture, the gate is **INCONCLUSIVE** despite a 95% rate. If tested and data leaks, the gate is **FAIL**.

Never mark an endpoint excluded from active auditing as "safe" merely because it produced no findings. Use SAST review, integration tests, or approved targeted API tests for compensating evidence.

### 14.5. Documenting Exclusion Impact

A coverage record should state:

- declared URLs/operations per policy;
- URLs included in Burp Target scope;
- excluded URLs and rationale;
- operations actually crawled/replayed/audited;
- user/role/tenant/fixture used per request;
- verified assertions and postconditions;
- untested (missing), tool error (error), and not applicable (N/A) counts separately.

This separates **narrowing scan surface for safety** from **skipping security testing**.

## 15. Designing a Quality Gate After Defining Scope

### 15.1. Three Verdicts: PASS, FAIL, INCONCLUSIVE

When consuming Burp/DAST outputs in CI/CD, separate **tool execution status** from **security verdict**:

| Verdict | Illustrative Condition | Action |
|---|---|---|
| **PASS within scope** | Mandatory controls have sufficient evidence; scan/tests hit right origin, role, build; no confirmed blockers | May proceed to further approval steps |
| **FAIL** | Evidence confirms a policy-blocking violation, e.g., Student A reads B's grades | Block release; fix and retest |
| **INCONCLUSIVE** | Broken auth (login only); scanner timeout; missing route/role; wrong version or scope in report | Hold pending evidence; do not claim confirmed vulnerability |

Products may use custom labels or severity scales, yet the core principle holds: **never equate "none detected" with "thoroughly tested."**

### 15.2. Commonly Misjudged Situations

| Observation | Proper Conclusion | What Not to Do |
|---|---|---|
| Burp Proxy logs `/api/me` for user A | Identity evidence exists | Claim all authz PASS |
| History filter shows only in-scope | Display view only | Assume out-of-scope calls weren't sent |
| Auto crawl finds only `/app` | API coverage unknown | Claim APIs are issue-free |
| Scanner ran against wrong host/port | Scope mismatch | Use report for release decisions |
| Scanner finishes with zero Highs | Raw scanner output only | Skip coverage/triage review |
| BOLA confirmed by API test | Confirmed blocker if threshold met | Downgrade because Burp lacked an alert |
| Payment path excluded with approval | Excluded from this scan | Report payment path as tested |
| Unverified "dangerous extension" rule | Coverage/provenance gap | Treat extension as a trusted tool |

### 15.3. Blocker Coinciding with a Scanner Failure

Suppose an API test confirms Student A can read B's resource, while Burp Scanner times out before covering all routes. The gate should output **FAIL + coverage gap**:

- **FAIL:** BOLA independently verified.
- **Gap:** automated DAST coverage incomplete.

Never let a tool error erase a confirmed finding, nor label a timeout "a new vulnerability." After fixing BOLA, complete the scan or supply policy-approved alternative evidence.

### 15.4. A Scanner Finding Is Not Automatically a Blocker

Burp may emit candidate issues such as:

- missing security headers;
- technical details in error responses;
- reflected input;
- suboptimal cookie attributes;
- cacheable responses containing sensitive data;
- suspected injection or access control signals.

Scanner-assigned severity/confidence are **triage signals**, not final verdicts. Inspect reverse proxies, routes, data classes, runtime behavior, source/sink paths, and owners. When unclear, classify **suspected/needs review** rather than rushing to confirmed vulnerability or false positive.

## 16. Burp in CI/CD: Version, Permission, and Evidence Controls

### 16.1. Do Not Treat Burp Desktop Like a Generic CLI Tool

Burp Suite Desktop provides Proxy/Repeater/Scanner workflows per edition. **Burp Suite DAST** offers scheduling, scan management, and integrations per product/license. Never invent a fictional `burp scan --all` command and claim it runs in a pipeline.

In real environments, choose:

- API/CI integrations **documented and supported for your Burp Suite DAST version**; or
- manual Burp testing workflows with tickets, evidence, and approvals; or
- automated DAST via **OWASP ZAP** with a reviewed Automation Framework, using Burp for controlled investigation/reproduction.

This lesson focuses on **scope and exclusions**; it does not require buying a specific edition or faking non-existent scanner automation.

### 16.2. Trust-Zone Pipeline

```mermaid
flowchart TD
    A["PR / untrusted source"] --> B["Isolated preview build<br/>no production secrets"]
    C["Approved scope policy<br/>origin, paths, methods, exclusions"] --> D["Controlled DAST job / manual review"]
    B --> D
    D --> E["Redacted traffic logs<br/>scan results + route matrix"]
    E --> F["Validate build, auth, provenance, coverage"]
    F --> G{"Confirmed blocker?"}
    G -->|"Yes"| H["FAIL + gaps if any"]
    G -->|"No"| I{"Required evidence sufficient?"}
    I -->|"No"| J["INCONCLUSIVE"]
    I -->|"Yes"| K["PASS within scope"]
    K --> L["Protected release approval<br/>artifact digest & rollout"]
```

Previews can run unreviewed PR code and must never receive production secrets, OIDC deploy roles, or production DB access. DAST jobs must likewise lack network egress to unauthorized origins.

### 16.3. Do Not Let PRs Widen Their Own Scope

If scope policy and scan config live inside the PR under test:

- a PR could add `prod.example.test` to includes;
- delete exclusions for `/api/payments`;
- point the scan target at a single public health endpoint;
- drop hard-to-pass authz tests;
- slash scan duration to report 0 findings.

When results feed a **required security gate**, pull policies from a trusted/protected source requiring separate approval for edits. Combine with a **network egress allowlist** to limit blast radius even if YAML or UI configs are misconfigured.

### 16.4. Sample Scan Run Metadata

```yaml
assessment:
  id: "BURP-SCOPE-LAB-003"
  tool: "Burp Suite"
  edition: "record-actual-edition"
  version: "record-actual-version"
  mode: "manual-proxy-and-repeater"
source:
  repository: "learning-platform-example"
  commit_sha: "record-actual-commit"
deployment:
  environment: "isolated-staging"
  origin: "https://burp-lab.example.test"
  artifact_digest: "record-actual-image-digest"
scope:
  policy_revision: "reviewed-scope-revision"
  include_hosts:
    - "burp-lab.example.test"
  allowed_scheme: "https"
  allowed_port: 443
  includes: ["/app", "/api", "/auth"]
  excluded_routes:
    - "/api/admin"
    - "/api/payments"
    - "/api/notifications/send"
    - "/api/submissions/bulk-delete"
    - "/api/exports/start"
  prohibited_operations:
    - "DELETE /api/submissions/{id}"
    - "POST /api/notifications/send"
authentication:
  expected_user: "studentA-test"
  identity_verified: false
coverage:
  required_scenarios: 20
  verified_scenarios: "record-after-test"
findings:
  confirmed_blockers: "record-after-triage"
gate:
  result: "INCONCLUSIVE"
  reason: "Example only; runtime evidence not collected"
```

This is an **illustrative team-managed schema**, not native Burp output. Every `record-actual` field must be populated from an actual authorized test run before informing release decisions.

### 16.5. Storing Burp Projects and Reports

A Burp project can store **HTTP history, session cookies, API tokens, response payloads, and request bodies**. Therefore:

1. Never commit traffic-bearing project files to public Git repos.
2. Restrict access, encrypt storage, and enforce retention limits.
3. Redact Cookie/Authorization headers, PII, and credentials before opening tickets.
4. Tie evidence to build digest, target origin, rule/test ID, and timestamp.
5. Do not upload raw requests/responses to external services unless data policy allows.
6. When sharing scan evidence, share the minimal redacted snippet needed to reproduce in a sandbox.

This is a security requirement inside the **security testing process itself**, not only when handling product data.

### 16.6. When Automated Burp Scanner Is Unavailable

Never report "DAST completed" for a pipeline that only ran code review. Options include:

- Running **Semgrep/CodeQL** on source code per policy.
- Running **OWASP ZAP** in isolated staging for an approved set of dynamic checks.
- Conducting a **manual Burp session** for ticketed, evidenced triage/verification.
- Reporting `DAST automated coverage` and `manual verification` separately.

A multi-tool workflow works when evidence sources **complement each other**; never fabricate Burp Scanner outputs if the scanner was not run.

## 17. Operational Test Matrix for Scope, Exclusions, and Auth

### 17.1. Every Test Must Have an Observable Expectation

| ID | Sandbox Setup / Action | Expectation |
|---|---|---|
| SCOPE-01 | Add exact allowlisted host/path | Positive URLs fall inside Target scope |
| SCOPE-02 | Host `prod.example.test` | Outside Target scope |
| SCOPE-03 | Host suffix `burp-lab.example.test.evil.invalid` | Outside Target scope |
| SCOPE-04 | HTTP instead of HTTPS | Outside Target scope |
| SCOPE-05 | Port `8443` | Outside Target scope |
| SCOPE-06 | Path `/api2` | Outside Target scope |
| SCOPE-07 | Path `/api/admin/users` | Excluded |
| SCOPE-08 | Path `/api/payments/charge` | Excluded |
| SCOPE-09 | `/api/notifications/send` | Excluded or never auto-audited |
| SCOPE-10 | `/api/exports/start` | Excluded or tested separately |
| SCOPE-11 | `/api/grades/42?format=json` | In scope if route is authorized |
| SCOPE-12 | HTTP history shows only in-scope | Do not assume out-of-scope requests never fired |
| SCOPE-13 | Proxy intercept only in-scope | Do not treat as a network ACL |
| SCOPE-14 | User sends out-of-scope request to Repeater | Operator enforces via policy; do not trust Target scope to block |
| SCOPE-15 | API GET/DELETE on same path | Do not auto active-audit if DELETE is unauthorized |
| SCOPE-16 | Page redirects to IdP | Do not auto-crawl/audit IdP |
| SCOPE-17 | OpenAPI import lists production server | Never send requests to production |
| SCOPE-18 | Student A `/api/me` | Returns exact identity A |
| SCOPE-19 | Session A expires, API returns 302 login | Auth coverage incomplete |
| SCOPE-20 | B owns item B, A queries item B | Negative authz test has valid preconditions |
| SCOPE-21 | Burp Scanner task times out | INCONCLUSIVE absent another blocker |
| SCOPE-22 | Extension sends out-of-scope request | Stop/investigate; verify network boundary |
| SCOPE-23 | Scope exclusions edited by a PR | Do not trust as security gate |
| SCOPE-24 | All mandatory routes/roles verified, no blockers | May PASS within scope |

### 17.2. Negative Tests Must Not "Pass" by Doing Nothing

For example, SCOPE-07 requires `/api/admin/users` not to be audited. There are two layers:

- **Logic:** the URL is outside Target scope per policy.
- **Runtime:** scanner/extension/runner sends no active requests to the forbidden route in the sandbox, verified via redacted server canaries/logs.

Merely hiding a request in the UI leaves the runtime layer unverified. Likewise, if every URL is excluded, every negative check turns green with zero positive coverage—insufficient for a DAST PASS.

### 17.3. Prioritizing High-Risk Boundaries

The mandatory suite should cover at minimum:

- simulated production host and spoofed host suffix;
- wrong scheme and wrong port;
- path prefix boundary traps;
- login/logout and identity controls;
- payment/admin/notification/delete routes;
- method restriction (GET vs. DELETE/POST);
- user A/B, roles, ownership;
- out-of-scope redirects;
- crawlers/scanners/extensions that may generate extra requests;
- partial runs, timeouts, and authentication failures.

Learners can add cases by risk, without ever firing live requests at real hosts to check regex or policy logic.

## 18. Troubleshooting Common Scope Misconfigurations

### 18.1. Burp Sees Only the Home Page, Missing APIs

**Symptom:** HTTP history has `/app`, while Scanner/Proxy has no requests to `/api/submissions` even though the app uses APIs.

Possible causes:

- Only browsed static unauthenticated pages.
- Single-page app fetches data only after another interaction.
- Include path covered only `/app`.
- Browser talks directly to the API because proxy wasn't configured or bypassed.
- API lives on an unapproved staging subdomain.
- API is known only via OpenAPI or JavaScript calls with no HTML links.

**Resolution:** reconcile against the owner's API inventory, check the browser's network/proxy settings in the sandbox, add **only** approved origins/paths, and run authorized journeys with test accounts. Never widen scope to `*.example.test` hoping to stumble upon APIs.

### 18.2. Target Scope Is Right, Yet History Shows Outside Hosts

This is not necessarily a bug. Burp Proxy observes browser traffic, while Target scope/filters are separate. If out-of-scope requests appear:

1. Never send those requests to Repeater/Intruder.
2. Check if they are CDN/IdP/analytics/redirects from the page.
3. Verify no scan task targeted the outside host.
4. If **network boundaries forbid all external connections**, enforce egress rules or use a browser fixture that blocks remote assets.
5. If an unauthorized request touched a real system, alert the owner and follow the incident runbook.

Hiding requests with a UI filter **fixes nothing** if an unauthorized connection actually occurred.

### 18.3. Authorized URL Accidentally Excluded

Suppose exclude regex `/api/admin.*` also blocked `/api/admin-help`, a public guide page. Impact:

- Coverage drops.
- Testers may falsely report the page was evaluated.
- An entire feature area could skip review in the next release.

Fix using precise path-segment boundaries, test positive and negative URLs, and review effective scope in Burp. Never delete all exclusions just to fix one false match.

### 18.4. Forbidden URL Slips Into Scope

If `/api/admin/users` evaluates as in scope:

- Check whether the exclusion matches protocol, host, port/path, and rule position.
- Check path encoding, trailing slashes, queries, and case sensitivity.
- Check whether another scope entry is broader than intended.
- Check whether a scanner task overrides target/custom config.
- Check whether extensions or manual actions emitted requests.
- Block via network policy when forbidden origins are distinct.

In a sandbox with a canary route, inspect logs to verify **no active requests arrived**. Without canary verification, report **runtime enforcement unconfirmed**.

### 18.5. Login Fails, Yet Scanner Reports Zero Findings

Check `/api/me` or the equivalent identity endpoint. If API calls redirect to login, the session expired or auth config failed. Never assign `PASS` to private features. Fix the authentication/session workflow using test users and retest. Never fuzz login with Intruder trying to keep sessions alive.

### 18.6. Scanner Emits Excessive Requests

Warning signs: rising latency/5xx, queue lag, database growth, floods of emails in a fake sink, or test account lockouts. To respond:

1. Stop impactful jobs immediately.
2. Inspect scope, scan type, speed/concurrency, and extensions.
3. Reconcile route side effects against the inventory.
4. Clean up sandbox fixtures per approval.
5. Lower request rates or switch to targeted API tests.
6. Mark the scan incomplete—never "PASS because a report exists."

### 18.7. Same URL, Changed Underlying Route

After deployment, a gateway may rewrite `/api/v1/submissions` to `/api/submissions`. The proxy sees one URL while backend logs see another. Scope evaluates **the URL the tool actually sends**, while test policies must understand real routing/handlers. If a gateway routes requests to a production upstream despite a staging hostname, fix the environment configuration rather than tweaking Burp scope.

### 18.8. Results Change Between Two Burp Runs

Before blaming Burp for nondeterminism, compare:

- Burp edition/version and installed extensions;
- project scope includes/excludes;
- scan configuration, target URLs, and crawler settings;
- browser/client behavior, cookies, and authentication;
- build digest/deployment, CDN/gateway config;
- input fixtures and test timing;
- proxy listener/TLS and redirect handling;
- output filters and triage/suppression settings.

Two runs with different inputs cannot be compared purely by finding counts as a reliable regression check.

## 19. Reading and Classifying Alerts from Burp

### 19.1. An Issue Does Not Self-Prove a Vulnerability

Burp Scanner (where licensed) provides title, severity, confidence, issue detail, affected URL, request/response, and remediation advice. Cross-check these fields:

| Field | Question |
|---|---|
| Issue name/type | Is this a heuristic pattern or proven behavior? |
| URL/path | Does it belong to the authorized environment/build and scope? |
| Method/body | Did it actually execute within an authorized scenario? |
| Severity/confidence | How did the tool rate it, and what is the real business impact? |
| Request/response | Was it redirected, auth-expired, or an error from a proxy? |
| Source/sink | Which code path and security controls relate to it? |
| Ownership | Whose data, cookies, or tenant are involved? |
| Reproducibility | Can it be reproduced in a sandbox with fixtures? |
| Root cause | Does the bug live in the app, ingress, CDN, or test setup? |
| Fix verification | Which test proves remediation? |

### 19.2. True Positive, False Positive, and Coverage Gap

| Scenario | Proper Classification |
|---|---|
| Burp reports missing header, and final response through ingress genuinely lacks it per policy | Candidate confirmed config issue after triage |
| Burp reports missing header in local dev, yet production gateway adds it | Possibly N/A or FP depending on scope; verify |
| Burp reports no BOLA, yet saw only login pages | Auth coverage gap, **not a rule FN** |
| Burp reports reflected input, yet output is safely context-encoded | Possible FP / safe reflection after review |
| Semgrep and CodeQL both flag SQL concatenation while unauthenticated DAST is empty | Do not use empty DAST to dismiss SAST |
| Route was excluded so no alerts appeared | Policy exclusion / coverage gap |
| API test proves Student A reads B's grades | Confirmed BOLA if forbidden by policy |

**False positives** must be proven on a specific finding. A tool skipping a route or role is a **coverage failure**, not a scanner "missing a bug inside full coverage."

### 19.3. Safe Evidence for Developer Handoff

A triage report can hold:

```yaml
finding_id: "BURP-LAB-003"
title: "Potential disclosure in error response"
environment: "isolated-staging"
source_commit: "record-actual-sha"
artifact_digest: "record-actual-digest"
scope_policy: "approved-revision"
request:
  method: "GET"
  path: "/api/lessons/42"
  test_identity: "studentA-test"
response:
  status: 500
  evidence_redacted: true
triage:
  state: "needs_review"
  owner: "backend-team"
  required_followup:
    - "Check exception handler and upstream proxy"
    - "Retest expected error contract on a fixed build"
```

This is an **illustrative internal template**, not real scan output. Never paste raw Cookie/Authorization headers, tokens from Burp projects, session replays, or real student data into tickets.

### 19.4. When Fixing an Issue

1. Verify the finding on the exact source revision/deployment.
2. Locate the root cause and determine app vs. gateway responsibility.
3. Write an appropriate regression test (unit/integration/API/browser).
4. Fix the code/configuration.
5. Retest on the matching build and ingress.
6. Verify expected results and tested preconditions, not merely that an alert vanished.
7. Close the finding with policy-compliant evidence and retain triage history.

If an issue disappears only because its route was added to Target scope exclusions after a fix, that is **not** proof of remediation.

## 20. Case Study: Misconfigured Scope Produces a False-Green DAST Result

### 20.1. Context and Requirements

A team builds a student submission portal. Staging has:

- Frontend `/app/dashboard`.
- API `GET /api/submissions/{id}` returning records by subject.
- API `GET /api/grades/{id}` holding sensitive grade data.
- Admin, email, bulk delete, and export features off-limits to automated testing.
- Test accounts Student A, Student B, and Teacher.

Testing focuses on **object-level authorization** and select response headers, not fuzzing every endpoint. The owner approves read tests on synthetic data, prohibiting emails, transactions, or deletions.

### 20.2. Run 1: Scope Too Narrow, Scanner Produces Virtually No Evidence

The tester includes:

```text
https://burp-lab.example.test/app/**
```

This is **descriptive policy notation**, not a regex pasted straight into Burp.

Burp Proxy observes the dashboard, images, and a few scripts. The user filters History to in-scope items only, missing API calls outside the filter. Review notes a few header observations and **no BOLA alerts**.

They conclude "DAST PASS because there are no High findings."

**Why is this wrong?**

1. Target scope omitted `/api`, a mandatory area.
2. UI filters hid evidence of out-of-scope requests.
3. Student A's session/identity was never verified.
4. Neither Student B nor an existing object B was confirmed.
5. Cross-owner authorization tests never ran.
6. There was no coverage matrix—only an alert count.

Proper Run 1 verdict: **INCONCLUSIVE**, because evidence on mandatory controls is missing. Never report "no vulnerabilities found" as a completed assessment.

### 20.3. Run 2: Fixing Scope and Meeting Preconditions

The team executes:

1. Lock down the staging hostname, HTTPS, and default port.
2. Include `/app`, `/api`, and `/auth` via tested rules.
3. Exclude admin, payment, notification send, bulk delete, and export per policy.
4. Protect login/logout from automated crawling/auditing.
5. Verify scope against URL-01 through URL-24.
6. Configure the test browser with Student A and verify `/api/me`.
7. Seed submission A=101 owned by A; B=102 owned by B.
8. Use Repeater/API tests solely with authorized GET calls.
9. Verify HTTP history shows zero active requests to forbidden routes.

API test A GET B returns:

```http
GET /api/submissions/102 HTTP/1.1
Host: burp-lab.example.test
Cookie: session=<student-A-test-token-redacted>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":102,"owner":"studentB","title":"Synthetic test fixture"}
```

Given that fixture B exists, the session belongs to A, and policy forbids A reading B's item, this is a **verified authorization violation**. Burp/Repeater supplies request–response evidence; verification combines ownership and identity controls regardless of whether Scanner raised an automated alert.

Run 2 verdict: **FAIL** due to a confirmed blocker. Accurate scope exposed a preexisting bug.

### 20.4. Run 3: Fixing Root Cause and Retesting

Backend updates the Service/Repository:

- Never accept owner/tenant from arbitrary client query parameters.
- Bind objects to the authenticated principal or trusted policy service.
- Allow teachers access only to resources in their assigned classes.
- Check list/export/bulk endpoints sharing the same data source.
- Leak no B metadata on denial.

The team adds tests:

| Test | Expected |
|---|---|
| Student A reads A | 200, exact A data |
| Student B reads B | 200, exact B data |
| Student A reads B | Denied per contract |
| Student B reads A | Denied per contract |
| Guest reads private object | Denied |
| Assigned-class Teacher reads | Allowed per policy |
| Other-class Teacher reads | Denied |
| Denied requests cause no side effects | Database/audit state unchanged |

Next, re-run against the exact **staging artifact digest** built from the fixed commit. Scope, identities, and fixtures must match Run 2; document any tool/config changes.

Once all mandatory controls and coverage pass with no remaining confirmed blockers, the verdict can be **PASS within scope**. Never assume production is fixed until that exact artifact rolls out.

### 20.5. Comparing Runs 1–3

| Run | Scope / Coverage | Evidence | Reasonable Gate |
|---|---|---|---|
| 1 | Frontend only | Missing API authz cases | **INCONCLUSIVE** |
| 2 | API + Student A/B | Confirmed BOLA | **FAIL** |
| 3 | API + Student A/B on fixed build | Regression passes + full controls | **PASS within scope** |

**Lesson:** scanning more URLs is not automatically safer, yet **a scan missing critical risk areas definitely lacks sufficient evidence**. Sound scope, safe exclusions, valid identities, and verifiable assertions enable responsible conclusions.

### 20.6. Handoff Across Burp, Semgrep, CodeQL, and ZAP

In the case study:

- **Burp**: observes requests/responses, replays via Repeater under test accounts, and validates scope.
- **Semgrep**: flags reviewable code patterns such as unscoped repository lookups without claiming every `findById` is BOLA.
- **CodeQL**: runs modeled code/query/dataflow analysis, especially on complex input-to-sink paths.
- **OWASP ZAP**: executes approved automated dynamic checks using Context/Scope/Automation Framework without treating ZAP Context as an identical copy of Burp Target scope.
- **Integration/API tests**: verify A/B business authorization, ownership, and postconditions—core to confirming BOLA.

Tools yield **different kinds of evidence**. A weakness flagged by multiple tools can share a canonical root cause without inflating counts, while keeping each tool's evidence separate.

## 21. Twenty Practical Scenarios with Answers

### Case 1 – Included the Entire Organization

Someone puts `*.example.test` into scope so they don't have to add subdomains individually.

**Answer:** unsafe. It pulls in `prod.example.test`, `billing.example.test`, and `idp.example.test`. Include only exact authorized hosts.

### Case 2 – Unescaped Dot in Host Regex

Tester writes `https://burp-lab.example.test` into a regex field without escaping `.`.

**Answer:** `.` matches any character, potentially matching `burp-labXexampleYtest`. Escape dots in regex fields and test negative hostnames.

### Case 3 – Lookalike Domain Suffix

URL `https://burp-lab.example.test.evil.invalid` passes a prefix-only check.

**Answer:** missing end anchor on the host or misconfigured field. Ensure exact host boundaries (`^...$` or host field match) and test lookalike suffixes.

### Case 4 – `/api` Matches `/api2`

Path prefix `/api` accidentally includes `/api2/debug`.

**Answer:** enforce segment boundaries (`/api$` or `/api/...`). Verify URL-22 and URL-23 against your actual rules.

### Case 5 – Same Host, Wrong Port

Staging uses `443`, while port `8443` serves an internal admin panel not in testing scope.

**Answer:** verify port restrictions explicitly. Do not test `8443` simply because the hostname matches.

### Case 6 – "Filter Only In-Scope" Used as a Security Control

Team relies on "show only in-scope items" in History to guarantee Burp never touches production.

**Answer:** wrong. Filters control UI display only. Use a dedicated test profile, Target scope, approved scan settings, and network egress controls.

### Case 7 – Request Sent in Repeater Goes Out of Scope

An operator selects a link to `billing.example.test` in History, sends it to Repeater, and clicks Send.

**Answer:** Target scope does not stop manual Repeater sends. Apply an operator checklist, host verification before Send, and network egress blocks.

### Case 8 – Excluding `/api/admin.*` Drops `/api/admin-help`

Public guide route disappears from testing due to a loose exclude regex.

**Answer:** tighten the exclusion to `/api/admin` segments, check inventory, and retest URL-24.

### Case 9 – Scanner Runs Against an Expired Session

Burp finishes with zero findings, yet every API response in logs was `302 /login`.

**Answer:** **INCONCLUSIVE / AUTH_FAILURE**. Verify `/api/me`, fix test session handling, and rerun before evaluating findings.

### Case 10 – Site Map Has Home Page Only

The tester crawled without logging in and never clicked through the SPA; `/api/submissions` never appeared.

**Answer:** **INCONCLUSIVE**. Scanner missed required API coverage.

### Case 11 – Excluding the Entire API

Someone excludes `/api` to avoid `/api/payments` and announces DAST found zero vulnerabilities.

**Answer:** overly broad exclusion caused a coverage gap. Exclude only the payment route, review operations, and add alternative tests for non-scannable routes.

### Case 12 – Redirect to an Out-of-Scope IdP

Staging frontend redirects the browser to `idp.example.test` for login.

**Answer:** observing the flow does not authorize auditing the IdP. Use a sandbox/stub IdP or obtain separate permission; never add an origin just because a redirect points there.

### Case 13 – GraphQL Sharing One URL

`POST /graphql` handles both read queries and data-deleting mutations.

**Answer:** URL scope cannot inspect the body. Do not active-audit the endpoint without operation-level controls; run controlled read-only queries on schema fixtures.

### Case 14 – Cookie from Production

A developer suggests importing a real cookie from their personal browser into Burp to sign into staging faster.

**Answer:** no. Use authorized test accounts/tokens, protect secrets, and never mix credentials across environments. Burp projects/reports can retain tokens.

### Case 15 – PR Edits Scope to Add Production

A PR modifies the scan policy file, adds the production host, deletes exclusions, and triggers CI scanning.

**Answer:** required scan policies must live in a protected source requiring approval; runners must enforce egress limits. PR jobs must not hold cloud/deploy secrets or scan outside sandboxes.

### Case 16 – Confirmed BOLA Even Without Scanner Alerts

Burp Repeater/API integration confirms A reads B's record. Burp Scanner has no BOLA issue type.

**Answer:** still **FAIL** if policy blocks confirmed BOLA. Behavioral evidence outweighs whether an automated rule raised an alert.

### Case 17 – Scanner Times Out

No confirmed blockers, yet the audit job cancels after 10% of routes; dashboard still holds a partial report file.

**Answer:** **INCONCLUSIVE**, not PASS. Investigate runner/timeouts, keep partial evidence, and complete mandatory coverage.

### Case 18 – Scope Edited and Finding Disappears

After adding `/api/grades` to exclusions, a previously reported issue disappears from the dashboard.

**Answer:** not proof of remediation. Fix the root cause, retain the finding record, and retest on the right build. Skipping the scan creates a coverage gap.

### Case 19 – Error Header Could Be a False Positive

Burp flags a missing header in local dev, yet production ingress injects the header per policy.

**Answer:** triage against the protected deployment, check final responses through ingress, and verify policy. Never dismiss or confirm purely from a mismatched environment.

### Case 20 – Scanner Reports PASS After Scope Error

An automated scan imports an API spec listing `servers: https://prod.example.test` while the UI target is staging. Nobody checked imported origins.

**Answer:** results cannot be trusted; audit effective scope and every request, block production egress, fix spec/target per supported workflow, and retest. If requests hit production without authorization, follow the incident response procedure.

## 22. Acceptance Checklist for a Safely Scoped Burp Test

### A. Authorization and Environment

- [ ] Written/recorded approval specifies hosts, ports, paths, methods, roles, time window, and test types.
- [ ] Scope policy distinguishes unauthorized routes from routes excluded solely from active scanning.
- [ ] Staging/sandbox is isolated with synthetic data and a cleanup plan.
- [ ] No real credentials, real student data, or production sessions are given to Burp.
- [ ] Network/DNS/egress is locked to authorized origins without relying on UI filters.
- [ ] Request, rate, duration, and stop-condition limits are set.
- [ ] An owner is designated if requests cause unexpected impact.

### B. Target Scope

- [ ] Includes exact approved scheme, hostname, port, and paths.
- [ ] Avoids overly broad domain/subdomain wildcards.
- [ ] Excludes admin, payment, email, bulk delete, and async jobs explicitly.
- [ ] Accounts for login/logout to prevent breaking sessions or locking accounts.
- [ ] Scope editor rules were re-checked after one-click "Add to scope."
- [ ] Positive URLs match scope; negative URLs stay outside scope.
- [ ] Regex fields match their target type (full URL vs. host/path fields).
- [ ] Trailing slashes, queries, default ports, encoded paths, and redirects were checked.
- [ ] Including `/api` does not accidentally match `/api2` or `/api-admin`.
- [ ] Spoofed host suffixes and production hosts were tested against rules.
- [ ] Any out-of-scope URLs still visible in History are diagnosed as view vs. traffic behavior.
- [ ] HTTP history filters are never treated as traffic blocks.

### C. Burp Usage

- [ ] Proxy listener, test browser, and TLS are properly configured in the lab.
- [ ] Host, method, body, and identity are checked before every Repeater request.
- [ ] Intruder/crawl/audit run only with owner approval.
- [ ] When using Scanner, edition/license/version and effective scan settings are verified.
- [ ] Burp Scanner is never claimed when only Community Proxy/Repeater ran.
- [ ] Enabled extensions are reviewed for autonomous request behavior.
- [ ] URLs serving both GET and DELETE are not active-audited without operation-level safeguards.
- [ ] IdP, CDN, payment providers, or production are never scanned via redirects.
- [ ] For OpenAPI/GraphQL, imported origins and body operations are reviewed.
- [ ] Sandbox canary logs verify forbidden routes received no active requests.

### D. Authentication and Evidence

- [ ] `/api/me` (or equivalent identity control) proves the test user is logged in.
- [ ] Student A/B and Teacher roles have valid accounts and fixture resources.
- [ ] Positive controls prove authorized users can access their own resources.
- [ ] Negative controls prove unauthorized users are properly denied.
- [ ] 302 login, 401, or 404 on nonexistent objects never count as PASS authorization.
- [ ] Coverage follows declared → in scope → observed → reached → verified.
- [ ] Coverage uses a fixed denominator; untested routes state reason and owner.
- [ ] Exclusions are not used to artificially inflate coverage percentages.
- [ ] Findings include source/request/response/role/build with tokens and PII redacted.
- [ ] False positives have disproving evidence; tool errors and coverage gaps are not labeled FP.
- [ ] Fixes include regression tests and retesting on the exact artifact/deployment.

### E. CI/CD and Operations

- [ ] Required scan policies cannot be altered by unapproved PRs to hit production or skip checks.
- [ ] PR runners/previews hold no production secrets, OIDC deploy roles, or privileged networks.
- [ ] Reports record edition/version, scope policy revision, artifact digest, and timestamp.
- [ ] Burp manual evidence is kept distinct from Burp DAST automated findings or ZAP reports.
- [ ] Tool errors, auth failures, timeouts, and missing coverage yield `INCONCLUSIVE` absent blockers.
- [ ] Confirmed blockers yield `FAIL` even if another scanner failed.
- [ ] `PASS` applies only when mandatory controls are healthy and in-scope evidence is complete.
- [ ] Token-bearing Burp projects/HTTP history are protected by access control, retention, and redaction.
- [ ] Exceptions maintain audit records: reason, owner, approver, expiry, and alternative test.

## 23. Glossary and Further Reading

| Term | Definition |
|---|---|
| **Authorized scope** | Assets and behaviors explicitly permitted for testing by the system owner |
| **Target scope** | URL set designated as in-target within a Burp project |
| **Include rule** | Rule adding matching URLs to scope |
| **Exclude rule** | Rule removing matching URLs from active consideration |
| **HTTP history filter** | Display rule; does not block network requests |
| **Proxy Intercept** | Manually holds, edits, or forwards requests per configuration |
| **Repeater** | Controlled manual resending and editing of requests |
| **Intruder** | Tests multiple input variants; requires rate and permission caps |
| **Crawl** | Content and API route discovery |
| **Audit / Scanner** | Automated security checks, depending on edition |
| **Observed** | Request seen by the tool |
| **Reached** | Server processed the request under a valid identity context |
| **Verified** | Assertions and postconditions suffice to reach a verdict |
| **BOLA / IDOR** | Object/resource-level authorization flaw |
| **FP / FN** | False positive / false negative for a rule or technique within expected scope |
| **INCONCLUSIVE** | Insufficient evidence to reach a conclusion |
| **Egress control** | Restriction on outbound network destinations reachable by runners/tools |

Official documentation to verify against your running version:

- [Burp Suite Documentation](https://portswigger.net/burp/documentation): product docs, Target scope, Proxy, Repeater, and edition-specific capabilities.
- [Web Security Academy](https://portswigger.net/web-security): training materials on web vulnerabilities, authentication, and access control; practice only on authorized labs.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): scoping methodology, test cases, and runtime verification evidence.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/): comparing how ZAP defines Context/Scope and Automation Framework if used in CI/CD.

**Remember:** In Burp Suite, **Target scope** defines which URLs to focus on and keeps unauthorized resources out of automated tools. Yet **scope is not a network firewall**, **filtering HTTP history does not block requests**, and **an in-scope URL does not authorize every method or payload**. A sound DAST workflow relies on explicit authorization, exact includes/excludes, bounded tool operation, valid account authentication, and reproducible positive/negative tests. When a mandatory route goes untested, record **INCONCLUSIVE** rather than assuming zero alerts means safe; when a violation is verified, report **FAIL**; only when controls and coverage suffice within bounds should you report **PASS**.
