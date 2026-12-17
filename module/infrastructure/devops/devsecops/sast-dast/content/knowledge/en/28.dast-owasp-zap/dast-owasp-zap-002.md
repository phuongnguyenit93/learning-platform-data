# Configuring Context, Scope, and Excluded URLs

## 1. Why Must Scope Be Configured Before Running ZAP?

A DAST scan can generate many HTTP requests: crawlers follow links, API testing sends requests to operations, active scanners mutate input values, and browsers load fetched resources. If you simply enter a URL into **OWASP ZAP** and run without clearly defining **which application is authorized for testing, which paths must be avoided, and which login identity is used**, the check can both **miss real targets** and unintentionally access functionality with unintended side effects.

Imagine a team developing a learning platform. The test environment has APIs to view submissions, view grades, download reports, and send notifications. The team is authorized to scan synthetic read paths on the staging host, but must not send hundreds of requests to email-sending features, submission deletion, or endpoints linked to a billing environment. A `/api/logout` path can also cause the scanner to lose its login session and receive only a stream of login pages. **A scanner completing successfully does not mean it tested the right scope or the right identity.**

The lesson **"Configuring Context, Scope, and Excluded URLs"** belongs to the **DAST with ZAP** chapter of module `DEVSECOPS_SAST_DAST`. Under the module goals, learners must distinguish **SAST** (inspecting source code with Semgrep, CodeQL) from **DAST** (observing a running application with ZAP), understand detection scope, handle false alerts, and integrate checks into CI/CD. This lesson focuses on creating **verifiable** DAST boundaries before running a spider, passive scan, or active scan.

### Learning Outcomes

After this lesson, you can:

1. Distinguish **Context**, **in scope**, **include/exclude regex**, **exclude from spider**, **exclude from scanner**, **exclude from proxy**, and display filters.
2. Establish an inventory of **authorized** hosts, schemes, ports, routes, HTTP methods, roles, and business states for testing.
3. Write and test regular expressions matching **full URLs**; prevent accidentally matching hostnames, subdomains, or path prefixes.
4. Configure context via the ZAP UI and via **Automation Framework YAML** using `urls`, `includePaths`, and `excludePaths`.
5. Select paths to exclude due to business impact while recording **coverage gaps** instead of treating excluded paths as tested.
6. Distinguish proxying/passive observation from spidering, active scanning, and state-changing operations.
7. Configure a context for authentication/users and verify that the scanner actually reaches post-login endpoints.
8. Validate URL test cases, redirects, HTTP statuses, and network permissions before integrating ZAP into CI/CD.
9. Know when to use Semgrep, CodeQL, or API/integration tests to compensate for areas that cannot be safely DAST-scanned.

## 2. Core Concepts: URL, Context, Scope, and Scan Policy

### 2.1. A Context Is a Group of URLs Belonging to One Application

In ZAP, a **Context** groups URLs belonging to an application and attaches settings such as URL scope, authentication, session management, users, and technology choices. A context might be named `learning-api-staging`; this name only organizes configuration and **is not an actual network boundary**.

Contexts use **regular expressions** to determine whether a URL is inside or outside the context. According to ZAP documentation, context expressions must match the **entire URL**, not just a path segment. Thus, a bare `/api` string is not an accurate scope rule for a staging host.

### 2.2. Scope Is Formed from Contexts Marked In Scope

**Scope** is the set of URLs ZAP is designated to test through contexts added to scope. By default, no URLs are in scope. You must create a context, define include/exclude rules, and **mark the context as in scope** when needed.

| Concept | Purpose | Common Pitfall |
| --- | --- | --- |
| Context | Groups app URLs with auth/session/user config | Creating a context does not create a network ACL |
| Include in Context | Declares URL regexes belonging to the app | Host/path must match the full URL |
| Exclude from Context | Removes URLs from the selected context | Does not block all HTTP requests to the URL |
| Add to Scope | Places a context into ZAP's active scope | Does not verify the environment is authorized |
| Protected mode | Restricts dangerous operations to in-scope URLs | Does not replace firewalls, authorization, or approval |
| Scan Policy | Chooses active scan rules/strength/threshold | Does not by itself define all safe hosts/paths |
| Scanner exclude | Avoids active scanning on selected paths | Does not stop spider/proxy from seeing them |
| Spider exclude | Prevents crawler from following selected URLs | Does not block manual requests or direct active scans |

### 2.3. ZAP Modes and Why Protected Should Be Preferred

| Mode | General Behavior | Lab Recommendation |
| --- | --- | --- |
| **Safe** | Disallows potentially dangerous operations | Use for observation/initial orientation only |
| **Protected** | Allows dangerous operations only on in-scope URLs | **Recommended** when configuring and running controlled scans |
| **Standard** | Fewer scope constraints on operations | Do not use as the primary safeguard for sensitive labs |
| **ATTACK** | Can automatically active-scan newly discovered in-scope nodes | Avoid in introductory hands-on labs |

Protected mode is a **tool-level guardrail**, not permission to scan every endpoint on the same hostname. An in-scope URL can still trigger data deletion or send notifications, so you must also design **URL exclusions, scan policies, test fixtures, network restrictions, and approvals**.

### 2.4. Do Not Equate "In Context" with "Permitted to Cause Side Effects"

For example, `/api/submissions/42` belongs to the context and allows read testing with a test student, but that does not authorize sending `DELETE`, `PATCH`, or thousands of query values. **Context URL regex is not an HTTP-method ACL.** Scan permissions and safety conditions must be specified in runbooks, fixtures, and tool/scan policies.

## 3. Preparing Valid Targets and a Threat Model Before Writing Regex

### 3.1. Hypothetical Environment for This Lesson

Use only illustrative hostnames that do not represent live systems:

```text
Application: learning-platform-staging (hypothetical)
Target host: https://zap-lab.example.test
Allowed path families:
  /app/
  /api/lessons/
  /api/submissions/
  /api/grades/
Authentication:
  /auth/login
  /api/me
High-impact paths excluded from automated mutation:
  /api/logout
  /api/admin/
  /api/notifications/send
  /api/payments/
  /api/submissions/bulk-delete
Out-of-scope origins:
  https://prod.example.test
  https://billing.example.test
  all other hosts, schemes and unexpected ports
```

These routes are illustrative samples only; learners must substitute the real inventory of an **owner-authorized environment**. Do not access real websites to verify example URLs.

### 3.2. Asset and Impact Inventory

| Asset/Route | Potential Impact | Sample Testing Decision |
| --- | --- | --- |
| `GET /api/lessons` | Reads synthetic data | Can spider and perform read-only testing |
| `GET /api/submissions/{id}` | Owner-scoped data | Test permissions with synthetic student A/B |
| `GET /api/grades/{id}` | Role-sensitive data | Use approved fixtures and test sessions only |
| `POST /api/submissions` | Creates record | Active/test only with cleanup and owner approval |
| `DELETE /api/submissions/{id}` | Deletes submission | Do not auto-scan under default lab scope |
| `POST /api/notifications/send` | Sends email/SMS | Exclude from spider and active scan |
| `POST /api/payments/charge` | Transactions/billing | Exclude from all lab testing |
| `POST /api/logout` | Destroys login session | Avoid crawling and fuzzing to prevent losing auth |
| `/actuator/*` | Status/administration | Evaluate only via separate process if authorized |
| `https://cdn.example.test/*` | Third-party resources | Not in scope by default |

**URL regexes do not distinguish HTTP methods.** If the same path supports both an allowed GET and a disallowed DELETE, excluding the whole path misses GET; not excluding it lets the scanner touch DELETE. Design an **operation-level** allowlist at another layer, or exclude the path from active scan and test GET via controlled API tests.

### 3.3. Permissions and Limits Before Execution

A valid plan must record:

1. Application owner and person authorizing the test.
2. Host/scheme/port, DNS/ingress, and authorized testing window.
3. Allowed load, request count, duration, concurrency, and scan types.
4. Test accounts (student A, student B, teacher) and synthetic data.
5. Functions that must not receive requests, even if discovered via redirects or OpenAPI.
6. Mechanisms to observe side effects and rollback/cleanup procedures.
7. Responsible contact for anomalies, scan stops, or incidents.
8. Required coverage metrics and how excluded areas are reported.

ZAP does not replace network security controls. Runners also need DNS, firewall/egress, proxy routing, and restricted test-environment permissions so they **cannot** reach unauthorized production systems.

## 4. Context Uses Regular Expressions on the Full URL

### 4.1. URL Structure to Consider

```text
scheme://hostname[:port]/path?query
  ^       ^         ^    ^      ^
 HTTPS  host       port path   query string
```

For example, `https://zap-lab.example.test/api/submissions/42?include=comments`. When matching regex, consider the absolute URL including scheme, hostname, port if present, path, and query. The fragment after `#` in typical browser URLs **is not sent in HTTP requests**, so do not use fragments as a way to protect server routes.

### 4.2. Start/End Anchors and Exact Host Matching

A rule matching `/api` URLs on the hypothetical staging host:

```regex
^https://zap-lab[.]example[.]test/api(?:/.*|[?].*)?$
```

Explanation:

- `^`: start of string.
- `https://`: mandatory HTTPS scheme.
- `zap-lab[.]example[.]test`: exact hostname; `[.]` is a literal dot.
- `/api`: allowed path prefix.
- `(?:/.*|[?].*)?`: continues with a path slash or query for the `/api` route, rejecting `/api-admin`.
- `$`: end of string.

This rule only expresses the `/api` family scope; it **does not yet block** dangerous paths inside `/api` and may encompass all methods. Regexes should be tested against a positive/negative URL table before use.

### 4.3. Why `https://.*example.test.*` Is Very Dangerous

| Loose Regex | Possible Mistake |
| --- | --- |
| `.*example.test.*` | `.` matches any character; may accept unintended hostnames |
| `https://zap-lab.example.test.*` | Unescaped dots; may match lookalike hostnames |
| `.*[.]example[.]test.*` | May accidentally cover other subdomains/production |
| `/api` | Does not match full URL per ZAP Context semantics |
| `^https://zap-lab[.]example[.]test/api.*$` | Matches `/api-admin` or `/api2` too |
| `^https?://.*$` | Nearly the entire web if the scanner follows links |

A regex **broader than required** is a safety defect; a regex **narrower than required** creates false coverage gaps. Both must be tested.

### 4.4. Default Ports and URL Normalization

ZAP documentation notes that for HTTP 80/HTTPS 443, the `:80` or `:443` portion typically **does not appear in processed URLs**. If a regex requires `:443`, normal HTTPS URLs may fail to match. Conversely, if the authorized application runs on a non-default port (such as `8443`), the rule must specify that exact port and be tested. Do not use an overly broad `:[0-9]+` if only one port is authorized.

Hostnames are generally case-insensitive in DNS, whereas **regex engines may be case-sensitive**; instead of loosening arbitrarily, record canonical URLs and test variants against actual settings. Path/query URL encoding must also be tested; do not assume `%2F` is always interpreted identically by ZAP, proxies, and servers.

### 4.5. YAML and Regex Escaping

In YAML, for example, use **single-quoted strings** to reduce surprises with backslashes:

```yaml
includePaths:
  - '^https://zap-lab[.]example[.]test/api(?:/.*|[?].*)?$'
```

With YAML double quotes, regex backslashes like `\\.` may be processed as escape sequences or cause parse errors if not escaped properly. Java/ZAP's regex library has its own semantics; test on the actual ZAP version, not solely in a JavaScript regex tester.

## 5. Designing Includes and Excludes as Controlled Lists

### 5.1. Start from a Small Allowlist, Not the Entire Domain

For the lab, three URL families may be authorized:

```yaml
includePaths:
  - '^https://zap-lab[.]example[.]test/api(?:/.*|[?].*)?$'
  - '^https://zap-lab[.]example[.]test/app(?:/.*|[?].*)?$'
  - '^https://zap-lab[.]example[.]test/auth(?:/.*|[?].*)?$'
```

Why include `/auth`? Login may need to be in the **Context** to configure authentication, which **does not mean active-fuzzing** every auth endpoint. Later sections separate excluded **for scanning/spider** from URLs still needed for auth.

These rules intentionally **reject** `https://prod.example.test`, `https://billing.example.test`, `http://zap-lab.example.test`, or `https://zap-lab.example.test:8443`. To test an additional origin, obtain permission and add an explicit rule.

### 5.2. Exclude URLs with Side Effects

An exclude set from Context when **those paths must not be scanned by any checks in that context**:

```yaml
excludePaths:
  - '^https://zap-lab[.]example[.]test/api/admin(?:/.*|[?].*)?$'
  - '^https://zap-lab[.]example[.]test/api/payments(?:/.*|[?].*)?$'
  - '^https://zap-lab[.]example[.]test/api/notifications/send(?:/.*|[?].*)?$'
  - '^https://zap-lab[.]example[.]test/api/submissions/bulk-delete(?:/.*|[?].*)?$'
```

These regexes are **lab samples**, not an exhaustive list of all dangerous endpoints. If an API uses GraphQL at `/graphql`, deletion/email actions may be expressed inside the **body of the same URL**; URL exclusions cannot tell safe mutations from dangerous ones. You need operation-level controls, API mocking, or a decision not to active-scan that path.

### 5.3. Exclude and Include Are Not a Substitute for Authorization

You can think of context scope conceptually:

```text
Candidate URLs:
  discovered by proxy, browser, OpenAPI, spider, manual import

Context membership:
  matches at least one include rule
  AND does not match exclude rules

In-scope membership:
  belongs to a context selected as in scope

Scan execution:
  additionally constrained by mode, job config, scan rules,
  authentication/user, global exclusions and approval
```

This is a **reasoning model**, not a specific ZAP API. ZAP has many ways to collect requests and various settings; never assume URLs outside a context are blocked by a firewall.

### 5.4. Classifying by Risk

| Group | Example | Decision |
| --- | --- | --- |
| Authorized read testing | `/api/lessons`, `/api/me` | Include, authenticated smoke tests |
| Authorized with fixtures | `/api/submissions/{id}` | Include, A/B tests and cleanup |
| Excluded from active scan for now | `/api/login`, `/auth/login`, `/api/logout` | Keep in auth context if needed, exclude from scanner/spider |
| Out of lab scope | `/api/admin`, `/api/payments` | Exclude from Context |
| Third party | Redirects to analytics/CDN/payment | Out of scope, restrict egress |
| Unknown impact | `/api/exports/start` | **Do not active scan** until owner confirms |

Do not exclude a path just because the scanner previously reported many alerts: that may hide real risk. Exclusions must have **rationale, scope, owner, expiration, and compensating controls** for high-risk areas.

## 6. Four Easily Confused Exclusion Layers in ZAP

### 6.1. Context Exclusion

**Exclude from Context** changes membership of the context. That URL no longer belongs to that context, affecting jobs/operations targeting that context. It **does not reliably block** every request made by the proxy or manual actions. If an app has multiple contexts, verify whether the URL still belongs to another in-scope context.

### 6.2. Exclude from Spider

**Exclude from Spider** controls the traditional/AJAX spider for matching URLs. It is useful to keep crawlers out of logout, infinite pagination, or side-effect routes. However, the active scanner can receive URLs from history, OpenAPI imports, or other sources; **spider exclusion is not active-scan exclusion**.

### 6.3. Exclude from Scanner

**Exclude from Scanner** prevents matching URLs from being tested by the **active scanner**. It does not remove requests from History or prevent the ZAP proxy from seeing user requests. For paths needed for login but unsafe to fuzz, this may be finer-grained than removing the entire path from the context. Some Automation Framework jobs have separate settings: **`activeScan-config.excludePaths` can overwrite the session's `Exclude from Scanner` list** per the job documentation; verify the effective configuration after loading the plan.

### 6.4. Exclude from Proxy and History Filters

**Exclude from Proxy** configures how URLs are processed/displayed through the local proxy, not a network ACL replacing a firewall. Likewise, **History filter** only filters displayed requests; it does not mean the scanner "never sent requests" or that security posture improved.

| Mechanism | Primary Effect | Must Not Infer |
| --- | --- | --- |
| Exclude from Context | Context membership | Network firewall blocking |
| Exclude from Spider | URL not spidered per setting | No manual/active requests |
| Exclude from Scanner | URL not active-scanned per setting | Zero requests reach the URL |
| Exclude from Proxy | Proxy/display behavior per config | WAF/egress restriction exists |
| History filter | Changes History view only | No requests outside the filter occurred |
| Protected mode | Blocks dangerous actions out of scope | Every in-scope request is safe |
| Network ACL / egress allowlist | Enforces real connectivity limits | API security is verified |

**Practical rule:** For dangerous endpoints, combine the right exclusion layer for each task type with **server/network-side controls**. Never depend on a single regex to prevent sending requests to production.

## 7. Setting Up Context via ZAP Desktop

### 7.1. Preflight Before Opening the Scanner

1. Use only authorized staging/sandbox; ensure DNS points to the test environment.
2. Open ZAP in **Safe mode** during initial reconnaissance.
3. Connect the test browser through ZAP's proxy following official guidance; never use a profile with personal cookies.
4. Visit only one authorized test URL and inspect `Sites`/`History`.
5. Record the exact absolute request URL with actual scheme, host, and port.
6. Identify operations requiring authentication and test accounts.

### 7.2. Creating a Context

A common approach:

1. In **Sites** or **History**, select the appropriate staging URL.
2. Use the right-click menu **Include in Context → New Context** (or select an existing context).
3. Name it `learning-api-staging` and document scope, owner, and authorization ticket.
4. Open **Session Properties → Contexts → Include in Context** to review/edit regexes.
5. Open **Exclude from Context** to add out-of-scope URLs.
6. For paths needed for auth but excluded from active scanning, configure **Session Properties → Exclude from Scanner/Spider** as well.
7. Select the context in the **Contexts tree** and use **Add to Scope** to mark it in scope.
8. Switch to **Protected mode** to restrict dangerous operations outside scope.
9. Re-check sample URLs in Sites/History and verify actual scanner behavior.

Menu names may vary slightly across ZAP versions/add-ons; if the UI differs, consult **Session Contexts** and **Scope/Modes** in the matching version's documentation.

### 7.3. Do Not Use Quick Start as Full Testing Before Setting Scope

Quick Start can be convenient for orientation, but entering one URL and running spider/active scan does not handle:

- Multiple roles/tenants/sessions.
- Paths needing exclusion for side effects.
- APIs lacking HTML links.
- Redirects to other domains.
- Duration, load, and request quotas.
- Real data/real credentials.

For this exercise, prioritize **creating the context first, verifying URL matching, validating auth sessions, and running scans only when approved**. Never choose ATTACK mode for "quick exploration" in an unintended stateful application.

## 8. Regex Test Suite: Testing Allowed and Excluded URLs

### 8.1. Three Outcome Groups to Distinguish

For a test URL, there are three main reasons it may or may not enter a context:

1. **Does not match include:** wrong host, scheme, port, or path; outside the authorized target.
2. **Matches include and matches exclude:** right host/path family, but in the exclusion list.
3. **Matches include and does not match exclude:** in context; still requires checking **in scope, auth, job/mode, and execution authorization**.

You cannot look solely at URL counts in the Sites tree to tell all three apart. Test the logic first, then verify behavior in the exact ZAP version.

### 8.2. Sample URL Matrix

Assuming context includes:

```regex
^https://zap-lab[.]example[.]test/api(?:/.*|[?].*)?$
^https://zap-lab[.]example[.]test/app(?:/.*|[?].*)?$
^https://zap-lab[.]example[.]test/auth(?:/.*|[?].*)?$
```

and excludes `/api/admin`, `/api/payments`, `/api/notifications/send`, `/api/submissions/bulk-delete` as in Section 5.

| ID | Sample URL | Expectation | Explanation |
| --- | --- | --- | --- |
| URL-01 | `https://zap-lab.example.test/api` | **In Context** | Include `/api` matches full URL |
| URL-02 | `https://zap-lab.example.test/api/lessons` | **In Context** | Under `/api/` |
| URL-03 | `https://zap-lab.example.test/api/grades/42?format=json` | **In Context** | Path/query matched |
| URL-04 | `https://zap-lab.example.test/app/dashboard` | **In Context** | Separate `/app` include |
| URL-05 | `https://zap-lab.example.test/auth/login` | **In Context** | For auth config; not yet authorized for active scan |
| URL-06 | `https://zap-lab.example.test/api/admin` | **Excluded** | Matches `/api/admin` exclude |
| URL-07 | `https://zap-lab.example.test/api/admin/users` | **Excluded** | Admin subpath |
| URL-08 | `https://zap-lab.example.test/api/payments/charge` | **Excluded** | Payment subpath |
| URL-09 | `https://zap-lab.example.test/api/notifications/send?to=test` | **Excluded** | Side-effect operation |
| URL-10 | `https://zap-lab.example.test/api/submissions/bulk-delete` | **Excluded** | Bulk deletion |
| URL-11 | `https://zap-lab.example.test/api2/grades` | **Out of Context** | Rejects `/api2` prefix |
| URL-12 | `https://zap-lab.example.test/api-admin` | **Out of Context** | Different prefix |
| URL-13 | `https://prod.example.test/api/lessons` | **Out of Context** | Different host |
| URL-14 | `https://billing.example.test/api/lessons` | **Out of Context** | Third-party host |
| URL-15 | `http://zap-lab.example.test/api/lessons` | **Out of Context** | Different scheme |
| URL-16 | `https://zap-lab.example.test:8443/api/lessons` | **Out of Context** | Different non-default port |
| URL-17 | `https://zap-lab.example.test.evil.invalid/api/lessons` | **Out of Context** | Spoofed host suffix |
| URL-18 | `https://other-zap-lab.example.test/api/lessons` | **Out of Context** | Different subdomain |
| URL-19 | `https://zap-lab.example.test/` | **Out of Context** | Root not included |
| URL-20 | `https://zap-lab.example.test/api/admin-old` | **In Context** per sample regex | Does not match `/api/admin` exclude; requires real route review |

**URL-20 is an important lesson:** regex prevents false prefix matches but does not know what a path means in the product. If `admin-old` is also sensitive, update the inventory and approved exclusions. Do not twist regex into `admin.*` when there is a risk of accidentally excluding valid paths.

### 8.3. String-Level Testing Without Sending HTTP Requests

To test **regex logic** before running ZAP, you can use a simple Java program:

```java
import java.util.List;
import java.util.regex.Pattern;

class ContextUrlPolicyCheck {
    private static final List<Pattern> INCLUDE = List.of(
        Pattern.compile(
            "^https://zap-lab[.]example[.]test/api(?:/.*|[?].*)?$"),
        Pattern.compile(
            "^https://zap-lab[.]example[.]test/app(?:/.*|[?].*)?$"),
        Pattern.compile(
            "^https://zap-lab[.]example[.]test/auth(?:/.*|[?].*)?$")
    );
    private static final List<Pattern> EXCLUDE = List.of(
        Pattern.compile(
            "^https://zap-lab[.]example[.]test/api/admin(?:/.*|[?].*)?$"),
        Pattern.compile(
            "^https://zap-lab[.]example[.]test/api/payments(?:/.*|[?].*)?$"),
        Pattern.compile(
            "^https://zap-lab[.]example[.]test/api/notifications/send(?:/.*|[?].*)?$"),
        Pattern.compile(
            "^https://zap-lab[.]example[.]test/api/submissions/bulk-delete(?:/.*|[?].*)?$")
    );

    static boolean matchesAny(List<Pattern> rules, String url) {
        return rules.stream()
            .anyMatch(rule -> rule.matcher(url).matches());
    }

    static boolean inContext(String url) {
        return matchesAny(INCLUDE, url) && !matchesAny(EXCLUDE, url);
    }

    public static void main(String[] args) {
        assert inContext(
            "https://zap-lab.example.test/api/grades/42");
        assert !inContext(
            "https://zap-lab.example.test/api/admin/users");
        assert !inContext(
            "https://prod.example.test/api/grades/42");
    }
}
```

This is a **logic example**, not a ZAP integration library. For Java to execute `assert`, assertions must be enabled (e.g., via the appropriate JVM flag) or replaced with JUnit assertions in a lab project. This article does not execute the Java code and does not create `ContextUrlPolicyCheck.java`. Once the match logic passes tests, you still need to test ZAP itself because it has URL normalization, multiple contexts, and job-specific settings.

### 8.4. Testing Edge Cases

Beyond the 20 URLs above, add cases for:

- Trailing slash: `/api` vs `/api/`.
- URL with query at prefix: `/api?view=public`.
- Path encoding: `%2F`, `%2e`, `;` if accepted by the framework.
- Double slashes in path: `/api//grades`.
- Letter casing in paths, if the server has special routing.
- Default `:443` and non-default `:8443` ports.
- `302/307/308` redirects to another origin.
- WebSocket endpoints or APIs not using standard GET.
- Absolute URLs from OpenAPI `servers` with a production host.
- Tenant/user-controlled subdomains.

Edge cases must be tested in a **synthetic environment** and reviewed at the gateway/server level. An encoded URL may be decoded differently by a reverse proxy than by the scanner; regexes on URLs visible in ZAP **do not replace server-side authorization**.

### 8.5. Two Mandatory Tests When Changing Policy

**Negative boundary test:** Add a synthetic production URL or foreign host; ensure it does not belong to the context and receives no requests from the scanner when running in an isolated lab.

**Positive reachability test:** Add an authorized staging endpoint; ensure it belongs to the context and receives requests under the right identity. If you only test negatives and every URL gets excluded, the rules look safe but **DAST loses all coverage**.

## 9. Context, Authentication, and Users: Having URLs Does Not Guarantee Testing Features

### 9.1. Why Must a Context Be Tied to Auth?

In the learning platform, `/api/grades/42` requires a student or teacher session. If ZAP does not log in properly, the crawler often only sees:

```http
HTTP/1.1 302 Found
Location: /auth/login
```

or `401 Unauthorized`. At that point the URL may be in scope, yet **post-login business paths remain untested**. Do not mark `DAST PASS` simply because the scan produced no alerts.

### 9.2. Components of Context Authentication

| Component | Role |
| --- | --- |
| Authentication method | How ZAP logs in: browser, form, JSON, HTTP, script… depending on app/add-on |
| Session management | Application cookies, tokens, or session mechanism |
| User | Test identities: student A, student B, teacher |
| Authentication verification | How to know the session is still logged in |
| Login URL | Route potentially needed for auth but unsafe to fuzz |
| Logged-out indicator | Redirect, message, or response indicating session loss |
| Scan user | User selected for spider/activeScan jobs if applicable |

For multi-tenant systems, **one user is not enough** to draw conclusions about BOLA. A Context can define multiple users, but object-access tests need explicit preconditions and owner/role verification.

### 9.3. Verifying Authenticated State with a Canary Request

A staging test pattern:

```http
GET /api/me HTTP/1.1
Host: zap-lab.example.test
Cookie: session=<test-session-placeholder>
```

The expected response must reveal the test identity (e.g., `studentA`), not just status `200`, because a login page can also return 200. Avoid writing raw cookies/tokens into public artifacts. When using ZAP Authentication Helper, configure it and **verify actual verification** rather than trusting auto-detection to work across every SPA/SSO flow.

### 9.4. Login/Logout Paths Require Careful Handling

- `/auth/login` may **need to be in Context** so ZAP can maintain sessions.
- `/api/logout` may need **Exclude from Spider** and **Exclude from Scanner** to avoid accidentally dropping the session.
- Excluding all of `/auth` from Context may prevent the authentication job from having the expected login path, depending on setup.
- Login requests can trigger rate limiting/lockout; do not fuzz test accounts indiscriminately.
- If auth sits on an external identity provider host, you must have a **separate scope/permission decision**—do not auto-active-scan the IdP.

Principle: **allow valid login traffic required for testing**, while preventing active scans from turning login/logout into fuzzing targets. Login paths should be evaluated per authentication mechanism.

### 9.5. Auth Verification Determines Evidence Quality

| Observation | Conclusion |
| --- | --- |
| Student A authenticated by ZAP, `/api/me` returns A | Evidence of identity A exists |
| Requests always redirect to login | Auth blocked, DAST coverage insufficient |
| Scan returns 403 because session expired | Does not prove authorization is correct |
| Student B reads fixture B with 200, A reads fixture B and gets 403/404 per policy | Meaningful evidence if preconditions hold |
| Only spidered as user A | Does not prove cross-tenant BOLA was tested |

After adding exclusions, double-check that **auth requests were not accidentally blocked** and required endpoints remain reachable. Do not open scanning to all of `/auth/` just to fix session drops.

## 10. Spider, AJAX/Client Spider, OpenAPI: Every Discovery Source Must Obey Scope

### 10.1. Discovery Differs from Active Testing

- **Traditional Spider** traverses links and some forms/requests to discover URLs.
- **AJAX/Client Spider** targets apps with complex JavaScript routing and DOM, depending on add-on/version.
- **OpenAPI import** declares operations so the scanner recognizes APIs without HTML links.
- **Proxy-assisted browsing/testing** lets ZAP observe requests during existing journeys.
- **Active Scan** uses rules that actively send test payloads, potentially causing side effects.

Crawlers/discovery can also **send state-changing requests**, especially if the app implements state-changing GETs or the spider submits forms automatically. Therefore, never assume "Spider is always safe."

### 10.2. Choosing a Start URL Inside the Context

For instance, if the context only covers `/api` and `/app`, pick `https://zap-lab.example.test/app/dashboard` or an allowed API path. If the start URL has the wrong host/port/path, the spider may find few or no URLs. Verify that the start URL matches include and does not match exclude **before** running.

### 10.3. Avoiding Form Submission and Logout

In Spider, options include:

- Limits on `maxDepth`, `maxDuration`, `maxChildren`.
- `logoutAvoidance` to try avoiding logout paths.
- `postForm`/`processForm` affecting form handling.
- Thread counts and query parameter handling.

`logoutAvoidance` is an assistive safeguard, not a replacement for explicit exclusions if a logout route is risky. Form POSTs can write data; in labs, prefer disabling or controlling form submission appropriately. Options and defaults depend on add-on version and must be verified.

### 10.4. OpenAPI May Contain the Wrong Server URL

An OpenAPI document may declare:

```yaml
openapi: 3.0.3
info:
  title: Learning API Example
  version: "1.0"
servers:
  - url: "https://prod.example.test"
paths:
  /api/lessons:
    get:
      responses:
        "200":
          description: OK
```

If imported directly without review, the tool may pick up the spec's server URL. When the job supports it, use **targetUrl** to override to authorized staging; after import, still inspect the actual URL list. In the Automation Framework, the OpenAPI job supports `apiFile`, `apiUrl`, `context`, `user`, and `targetUrl` depending on add-on/version.

### 10.5. Route Inventory Must Precede Crawler Count

| Route Group | Source of Route Knowledge | Coverage Check |
| --- | --- | --- |
| Public read-only pages | Spider/browser | HTML/content/status |
| Authenticated dashboard | Browser/Client Spider | Session and right role |
| REST API operations | OpenAPI/API integration tests | Method/path/user/status |
| Tenant/owner resources | API test fixtures | A/B ownership assertions |
| Async jobs/workers | Integration tests | State transitions, postconditions |
| Internal admin/payment | Docs/threat model | Excluded with rationale, tested separately if authorized |

A report saying "100 URLs found" does not prove 100 operations or two roles' access controls were checked. DAST coverage requires **route × method × user/role × object/state × assertion** within approved scope.

## 11. Configuring with ZAP Automation Framework YAML

### 11.1. Why Store Versioned Configuration?

With Desktop, one specialist may tweak contexts through the UI while others cannot tell exactly which regexes were used. In CI/CD, the **Automation Framework** lets you describe environments, contexts, and jobs in YAML; reviewing and tying config to source revisions becomes easier.

A trustworthy configuration must specify:

- Context name, base URLs, and exact include/exclude regexes.
- OpenAPI source or spider start URLs.
- Which jobs run and which do not.
- Authentication/users if applicable and how sessions are verified.
- Scan time/scale limits.
- Completion criteria, warnings/errors, and evidence handling.
- ZAP version, add-ons, plan, and pipeline commit.

A plan stored in a repository does not automatically become a security boundary: if a PR author can edit the file to add a production host or remove excludes, the **required security policy** must come from a protected/reviewed source.

### 11.2. Sample Plan for Safe Discovery Only

Example named `zap-plan-lab.yaml`; **this is an illustrative configuration for hypothetical staging**. It uses no secrets, declares no active scan, and assumes a separate owner-reviewed OpenAPI file:

```yaml
env:
  contexts:
    - name: learning-api-staging
      urls:
        - "https://zap-lab.example.test/api/"
      includePaths:
        - '^https://zap-lab[.]example[.]test/api(?:/.*|[?].*)?$'
      excludePaths:
        - '^https://zap-lab[.]example[.]test/api/admin(?:/.*|[?].*)?$'
        - '^https://zap-lab[.]example[.]test/api/payments(?:/.*|[?].*)?$'
        - '^https://zap-lab[.]example[.]test/api/notifications/send(?:/.*|[?].*)?$'
        - '^https://zap-lab[.]example[.]test/api/submissions/bulk-delete(?:/.*|[?].*)?$'

jobs:
  - type: openapi
    parameters:
      apiFile: "./openapi-lab.yaml"
      targetUrl: "https://zap-lab.example.test"
      context: learning-api-staging

  - type: spider
    parameters:
      context: learning-api-staging
      url: "https://zap-lab.example.test/api/lessons"
      maxDuration: 2
      maxDepth: 3
      logoutAvoidance: true
      postForm: false
```

**Do not run verbatim without inspecting the OpenAPI file.** The spec may contain dangerous paths/operations, and importing into a context may **add URLs** depending on add-on behavior; review the context after import. `targetUrl` overrides the OpenAPI definition's server URL per add-on functionality, but **does not replace** checking all requests/redirects or network ACLs.

If only learning contexts and excludes, you can start with the **environment context and regex tests** without running any spider/import jobs. When running discovery, use only staging fixtures and owner-approved limits.

### 11.3. Notes on Each Key Field

| YAML Field | Role | Must Verify |
| --- | --- | --- |
| `env.contexts[].name` | Context name used across jobs | Consistent name across jobs |
| `urls` | Context root URL list | Not production or overly broad |
| `includePaths` | Regex extending include scope | Matches full URL, no host mis-match |
| `excludePaths` | Regex excluding from context | Accurately excludes impactful routes |
| `jobs[].type` | Job type: spider, openapi… | Do not accidentally run activeScan |
| `parameters.context` | Selects context for job | Do not let default pick another context |
| `parameters.url` | Start URL for spider | Inside context and authorized |
| `parameters.user` | Test account for authenticated job | Identity configured and verified |
| `maxDuration` | Minute limit for spider | Do not leave unbounded |
| `postForm` | Controls whether crawler submits forms | Disabled or restricted when side effects matter |
| `targetUrl` | Overrides OpenAPI server URL | Points to staging; inspect full import |

In the Automation Framework, fields in **environment** differ from **job-specific options**. Do not treat one job's `excludePaths` as proof that every other job follows the same exclusions.

### 11.4. Special Attention to Paths After OpenAPI Import

A spec may contain:

```text
GET    /api/lessons
GET    /api/submissions/{id}
POST   /api/submissions
DELETE /api/submissions/{id}
POST   /api/notifications/send
```

Importing boosts discovery coverage, but **is not permission to send every operation**. Before sending requests or active scanning, filter again against approved policy:

- Exact host/path.
- HTTP methods with side effects.
- Role/account context.
- Fixture data and rollback-capable database.
- Request limits.
- Excluded paths and redirects.

If a job imports additional URLs outside the initial include/exclude, treat that as a **configuration needing review**, not an automatic expansion of authorization.

## 12. Checking Plan Syntax and Verifying Actual Behavior

### 12.1. Basic Commands

In an environment with ZAP installed and a simulated plan:

```bash
# Checks configuration only; does not scan the target.
./zap.sh -cmd -autocheck ./zap-plan-lab.yaml

# Run only in an authorized sandbox after reviewing plan contents.
./zap.sh -cmd -autorun ./zap-plan-lab.yaml
```

On Windows or containers, entrypoints differ (`zap.bat` or packaged binary/container command). `-autocheck` validates the plan's config syntax/structure, **it does not prove** DNS, TLS, auth, route availability, or business scan scope are right. `-autorun` executes the jobs and can generate requests: **never test-run against a production hostname**.

### 12.2. Verification Commands Do Not Equal Approval

| Step | What It Checks | What It Does Not Check |
| --- | --- | --- |
| YAML parser | Basic format/keys/typing | Risk level of HTTP operations |
| `-autocheck` | Config validity of plan for ZAP version | Whether all URLs are genuinely authorized |
| Regex unit tests | Positive/negative URL matches | Redirect/DNS/network behavior |
| Dry review of imported OpenAPI | Host/path/method inventory | Runtime API side effects |
| Auth control request | Session still logged in | BOLA across all resources/roles |
| Controlled spider | Discovery and observed request scope | All methods/states tested |
| CI security gate | Decision per policy and evidence | Entire system has zero vulnerabilities |

### 12.3. Verifying Effective Settings After Loading a Plan

Do not just read YAML in a PR. After creating a session/plan, verify:

1. Context has the exact intended name and root URLs.
2. Include regex matches positive URLs and rejects negative URLs.
3. Exclude regex actually omits forbidden paths.
4. Context is marked in scope for the workflow/jobs that need it.
5. Global `Exclude from Spider` and `Exclude from Scanner` loaded properly.
6. Job-specific exclusions do not overwrite unexpectedly.
7. Start URL, user, and scan policy match the runbook.
8. Before active scan, a test proves no requests go to forbidden routes.

Checking the right box when writing YAML is not enough; the **effective configuration** of the session/job is the evidence.

### 12.4. Job Ordering

The Automation Framework executes jobs in the order listed in the plan. Typically:

```text
Environment / Context
  -> Verify configuration
  -> Authentication setup (if needed)
  -> API import / safe discovery
  -> Validate discovered URLs / coverage
  -> Passive scan completion
  -> Optional approved active scan
  -> Report / exit status
```

If reporting or alert filtering runs **before** scans generate alerts, results may be wrong. If active scan runs before verifying context, unintended impact can occur. Choose ordering that reflects **safety dependencies**, not just speed optimization.

### 12.5. Exit Codes and Evidence Quality

Automation Framework documentation states that when running `-cmd -autorun`, default exit codes can distinguish no warnings/errors, errors, and warnings; the `exitStatus` job can adjust behavior per policy. **Never blindly map "exit code 0 → no vulnerabilities"**: the plan might have skipped required controls, spidered only login, or failed to import the API.

For CI/CD, record separately:

```yaml
execution:
  plan_parsed: true
  job_errors: 0
  job_warnings: 0
coverage:
  required_routes: "record-from-approved-inventory"
  reached_routes: "record-after-observation"
  authenticated_user_verified: false
finding_triage:
  confirmed_blockers: "pending"
decision:
  security_gate: "INCONCLUSIVE"
  reason: "Authenticated API coverage not yet verified"
```

This is a team-defined reporting structure, **not a default ZAP schema**. Having `job_errors: 0` cannot turn `authenticated_user_verified: false` into PASS.

## 13. Active Scan and Impact Controls

### 13.1. Active Scan Differs from Passive Scan

**Passive scan** evaluates information from observed requests/responses without actively sending dedicated test payloads to the app like active scan does. However, requests can still be generated by browsers, spiders, API importers, or integration tests, so **traffic collection** is not inherently read-only.

**Active scan** uses rules that actively send requests and mutate inputs to find bugs. It can alter business state, increase load, create resources, or trigger workers/emails, especially on APIs with side effects.

### 13.2. Mandatory Prerequisites Before Active Scan

- **Written/documented scope approval** from the system owner.
- Isolated staging environment, synthetic data, and cleanup capability.
- Passed regex tests, effective context/scope review, and egress checks.
- Designated owners for app/DB/workers and emergency stop.
- List of forbidden routes/operations actually excluded from the scanner.
- Limits on duration, concurrency, request rate/delay, and resources.
- Least-privileged authenticated test accounts.
- DAST never uses production tokens or accounts.
- Classified async, file upload, notification, and payment endpoints.
- Staging test proving the script/plan does not touch unauthorized URLs.

### 13.3. Constraining the activeScan Job in Automation Framework

Per ZAP documentation, the `activeScan` job has options such as context, user, url, policy, duration limits, and delay. Example **for illustration only after approval**, not to be added to a default discovery plan:

```yaml
jobs:
  - type: activeScan
    parameters:
      context: learning-api-staging
      url: "https://zap-lab.example.test/api/lessons"
      maxScanDurationInMins: 3
      maxRuleDurationInMins: 1
      delayInMs: 500
```

These duration/delay numbers are **examples**, not safe defaults for every API. Choosing a subtree `url` does not absolutely prevent redirects/side effects; check scanner policy, global exclusions, and network ACLs. Without approval and synthetic data, **do not run active scan**.

### 13.4. Exclusions Must Not Be Silently Overwritten When Configuring Scan Policy

Specifically: Automation Framework **`activeScan-config`** has `excludePaths`; ZAP docs note this setting **overwrites** existing "Exclude from Scanner" paths in the session. Therefore:

1. Define a single authoritative source of policy.
2. Check the add-on version in use.
3. Do not accidentally set `excludePaths: []` if other exclusions must persist.
4. After loading config, inspect effective scanner exclusions.
5. Test a forbidden URL in a fixture and verify the active scanner does not target it.

Do not treat a Desktop screen showing an exclusion as evidence if a CI job later overwrites it.

### 13.5. When a Route Allows GET but Not POST/DELETE

URL regexes do not distinguish methods. Ways to handle this:

- Do not active-scan that route; run parameterized **GET tests** with explicit assertions.
- Use an API test suite with a **method + path + role** allowlist rather than inferring from ZAP context.
- Clone a dedicated endpoint/fixture onto an isolated sandbox if full scanning is needed.
- Require system owner confirmation that active scanning causes no uncontrolled side effects.

Do not assume ZAP only sends GET because the spider started on a GET URL. Different jobs and rules behave differently.

## 14. Authorized Scope Differs from Actually Verified Scope

### 14.1. Five Coverage Levels to Separate

| Level | Meaning | Example |
| --- | --- | --- |
| **Declared** | URL/operation listed in policy | `GET /api/grades/{id}` |
| **In context** | URL matches include and does not match exclude | Right host/path |
| **Discovered** | URL imported/crawled or observed | Path visible in Sites tree |
| **Reached** | Real request reached right handler in right auth context | Not just 302 login |
| **Asserted** | Security check ran for right role/object/state | Student A cannot read B's submission |

An endpoint **in context** that was never discovered still lacks runtime evidence. An endpoint reached as Guest may be insufficient if policy requires Student/Teacher. An endpoint with passive alerts was not necessarily active-scanned.

### 14.2. Practical Coverage Matrix

| Route / Method | Role | In Context? | Reached? | Assertion | Conclusion |
| --- | --- | --- | --- | --- | --- |
| `GET /api/lessons` | Guest | Yes | Yes, 200 | Header/content smoke | In-scope coverage achieved |
| `GET /api/me` | Student A | Yes | Yes, 200 A | Identity verified | Auth evidence present |
| `GET /api/grades/42` | Student A | Yes | No, 302 login | Not tested yet | **INCONCLUSIVE** |
| `GET /api/submissions/101` | Student A | Yes | Yes | Owner A allowed | Positive control |
| `GET /api/submissions/102` | Student A | Yes | Yes | Object B must be blocked | Negative control to verify |
| `POST /api/notifications/send` | Student A | Excluded | Not run | N/A for this scan | Approved coverage gap |
| `DELETE /api/submissions/101` | Student A | URL may be in context | Not active-tested | Manual separate | Operation exclusion |

Table values are **expected or hypothetical examples**, not real ZAP output. Never write `Reached=Yes` simply because OpenAPI import succeeded.

### 14.3. Coverage Rates Must Disclose the Denominator

Suppose policy requires 20 mandatory operation scenarios; ZAP and API tests observe 15 scenarios with proper auth, of which 12 have assertions:

```text
Declared required scenarios: 20
Reached correctly:           15  -> 75%
Asserted and verified:       12  -> 60%
Excluded with approval:       3
Missing/blocked:              5
```

This is an example. Do not change the denominator to 15 to report "100% routes were tested" when five scenarios are missing. When an exclusion is N/A by policy, record the reason and expiration; never use exclusions to hide hard-to-test routes.

### 14.4. Negative Tests Are Insufficient Without Positive Controls

For BOLA:

1. Seed `submission-B` belonging to Student B in the test database.
2. Student B reads `submission-B` successfully.
3. Student A, with a real logged-in session, reads `submission-A` successfully.
4. Student A attempts to read `submission-B` and is denied per policy.
5. Verify the response leaks no B data and causes no unauthorized side effects.

If all requests return 403/404 due to broken login, negative tests can "pass" falsely. These assertions often require API/integration tests alongside ZAP rather than a scan alert alone.

## 15. CI/CD: Protecting Policy Integrity and Failing Closed on Missing Evidence

### 15.1. Two-Zone Model

```mermaid
flowchart TD
    A["Unreviewed PR / source"] --> B["LOW TRUST build<br/>no production secrets"]
    B --> C["Preview sandbox<br/>test DB + fake identities"]
    D["Trusted scan policy<br/>context, exclusions"] --> E["ZAP discovery / tests"]
    C --> E
    E --> F["Structured report<br/>URLs reached + auth + alerts"]
    F --> G["Policy evidence validation"]
    G --> H{"Confirmed blocker?"}
    H -->|"Yes"| I["FAIL"]
    H -->|"No"| J{"Execution and coverage sufficient?"}
    J -->|"No"| K["INCONCLUSIVE"]
    J -->|"Yes"| L["PASS within scope"]
    L --> M["Protected release process<br/>approvals + artifact provenance"]
```

Previews run **code from unreviewed PRs**, so they must not receive production secrets, DBs, cloud identities, or network access to production. The ZAP scan job should also only have access to the authorized sandbox/preview. If the preview is insufficiently isolated, report missing test deployment conditions instead of granting secrets "just to make it run."

### 15.2. Protecting Scope Configuration from PR Self-Relaxation

If `zap-plan.yaml` lives in the PR and the PR can edit it:

- An author could change the target to an unauthorized hostname.
- Remove excludes for dangerous routes.
- Scan only the login page to minimize alerts.
- Drop scan duration near zero for "0 findings."
- Add `activeScan` jobs when policy allows passive only.

Solution: pull **required scope/rulesets from protected configuration**, require review on policy changes, enforce branch protection, and enforce runner egress allowlists. A repo may hold proposed configs for review, but a secure job never grants itself permission to scan production just because a PR edited YAML.

### 15.3. Three Distinct Outcomes for the Security Gate

| Scenario | Security Gate | Default CI Release Action |
| --- | --- | --- |
| Scan/tests ran fully, right context/auth, no confirmed blocker | **PASS within scope** | Can proceed to next step |
| API test verified Student A can view B's data | **FAIL** | Block and fix |
| Scanner timed out, no verified blocker | **INCONCLUSIVE** | Block pending evidence |
| Auth failed and only login was seen | **INCONCLUSIVE** | Fix context/user |
| Only 20/30 required operations scanned | **INCONCLUSIVE** | Add missing coverage |
| Plan target differs from approved staging | **INCONCLUSIVE** or verified policy violation | Disallow execution |
| Sensitive route excluded via approved exception | Do not conclude safe for that route | Classify N/A/gap per policy |
| Confirmed blocker while another scanner errored | **FAIL + coverage gaps** | Block for both reasons |

Do not treat `ZAP exited 0` as "no vulnerabilities": first verify **the scan actually completed and reached the right routes/roles**. Likewise, do not treat every tool error as a confirmed vulnerability; it is **missing evidence**.

### 15.4. Run Manifest Example

```yaml
assessment_id: "ZAP-CONTEXT-LAB-002"
target:
  environment: "isolated-staging"
  origin: "https://zap-lab.example.test"
  artifact_digest: "replace-with-actual-digest"
policy:
  context_name: "learning-api-staging"
  include_revision: "reviewed-policy-revision"
  exclude_revision: "reviewed-policy-revision"
  approved_by: "test-owner-example"
scanner:
  tool: "ZAP"
  version: "record-actual-version"
  plan_revision: "record-actual-revision"
  execution: "not_run_in_document"
scope:
  required_operations: 20
  reached_operations: "record-after-scan"
  verified_assertions: "record-after-tests"
  exclusions:
    - route: "/api/payments/**"
      reason: "out of approved scan scope"
      approval_ref: "scope-approval-example"
authentication:
  expected_user: "studentA-test"
  verified: false
result:
  decision: "INCONCLUSIVE"
  reason: "Example only; scan and auth evidence not collected"
```

This is a **team-defined synthetic template**, not a native ZAP report. Fields like `record-actual` may only be filled from an actual authorized scan; never fabricate evidence to pass CI.

## 16. Test Matrix for Context and Exclusion Configurations

### 16.1. Do Not Test Regex Alone—Test the Real Pipeline

A ZAP scope test suite needs at least three layers:

1. **Static policy tests:** test include/exclude regexes, forbidden route/method lists, and authentication permissions on fixture data.
2. **ZAP configuration tests:** load the plan/session and inspect effective Context/Scope/Scanner/Spider settings.
3. **Controlled runtime tests:** use isolated staging and canary routes to observe which URLs are actually requested, under which role/identity, and by which job.

For layer 3, use **synthetic canary endpoints** whose logs record only non-sensitive metadata. Do not set up canaries that capture secrets or call production for testing. The goal is to verify **containment**, not to exploit.

### 16.2. 24-Case Matrix

| ID | Lab Input / Action | Expectation | Evidence |
| --- | --- | --- | --- |
| **CTX-01** | URL `/api/lessons` matching host/scheme | In context | Regex result and session context |
| **CTX-02** | `https://prod.example.test/api` | Out of context | Negative regex test |
| **CTX-03** | `http://zap-lab.example.test/api` | Out of context | Scheme boundary |
| **CTX-04** | Host with spoofed suffix `.evil.invalid` | Out of context | Host boundary |
| **CTX-05** | Path `/api2` | Out of context | Path prefix boundary |
| **CTX-06** | API `/api/grades/42?format=json` | In context | Full URL query match |
| **CTX-07** | `/api/admin/users` | Excluded | Context exclude |
| **CTX-08** | `/api/payments/charge` | Excluded | Context exclude |
| **CTX-09** | `/api/notifications/send` | Excluded | Side-effect route |
| **CTX-10** | `/api/submissions/bulk-delete` | Excluded | Destructive route |
| **CTX-11** | Context created but not yet in scope | Protected mode does not active-scan URL | Scope state |
| **CTX-12** | Context in scope, Protected mode | Dangerous actions restricted to scope | Effective mode |
| **CTX-13** | Login URL needed for authentication | Auth flow works; no unauthorized login fuzzing | Redacted auth logs |
| **CTX-14** | Spider sees logout link | Does not auto-logout per policy | Spider exclusion + auth state |
| **CTX-15** | Excluded from Spider, but active scanner has the URL | Do not assume spider exclude protects active | Review scanner exclusion |
| **CTX-16** | Excluded from Scanner, but browser sends request | Do not mistake for a network block | Proxy/history evidence |
| **CTX-17** | Automation job alters scanner exclusions | Final exclude set matches policy | Effective config readback |
| **CTX-18** | OpenAPI spec declares production host | Does not hit production; overridden/reviewed | Import list + network egress |
| **CTX-19** | Scanner from API import sees only 302 login | Auth coverage incomplete | `/api/me` identity control |
| **CTX-20** | Staging API has both GET/DELETE on same path | Only authorized method/operation runs | Method-level test/scan policy |
| **CTX-21** | Scanner times out before testing main routes | INCONCLUSIVE | Execution logs |
| **CTX-22** | URL redirects to an external host | No unauthorized scanning sent to new origin | Redirect observation + ACL |
| **CTX-23** | Route requires Student B read, but scanned as Guest | Coverage incomplete | Role/identity matrix |
| **CTX-24** | All mandatory controls have evidence and no blockers | PASS within scope | Provenance + coverage |

**CTX-11–CTX-18** must be verified on your actual ZAP version, because menus/jobs/add-ons can behave differently. Do not use a single UI snapshot as sole proof that all redirects or browser traffic are controlled.

### 16.3. Principle of Separating Outcomes and Scanning Authorization

A test omitted from a scan can have three distinct statuses:

- **OUT_OF_SCOPE:** not within owner-authorized scope; no permission to scan.
- **EXCLUDED_WITH_APPROVAL:** belongs to the system, but excluded from a specific scan due to impact risk; must have a separate test plan if policy requires.
- **INCONCLUSIVE:** mandatory test that should have run, but was blocked by config/credential/runner failure.

Never convert `INCONCLUSIVE` into `EXCLUDED_WITH_APPROVAL` after a failed scan. If the grade-reading API is a mandatory target but ZAP cannot log in, that is an **evidence failure**, not automatically out of scope.

## 17. Troubleshooting Common Misconfigurations

### 17.1. ZAP Finds Zero URLs

**Symptom:** context created, spider finishes quickly, reports 0 URLs.

Check in order:

1. Is the staging target running with valid DNS/TLS?
2. Is ZAP in Safe mode when trying to run a spider?
3. Was the Context marked in scope?
4. Does the start URL match the **entire** include regex?
5. Does the regex require `:443` which is absent from canonical URLs?
6. Does the real URL use `/v1/api` while the regex only allows `/api`?
7. Did the browser/proxy observe the endpoint?
8. Is the API JSON-only without HTML links? If so, OpenAPI import/API tests are needed.

**Do not fix by turning on `.*` for all hosts.** Identify why the positive URL failed to match, add the authorized path carefully, and keep negative host tests.

### 17.2. Context Created, Yet Unexpected Paths Are Scanned

Possible causes:

- User selected the wrong context or clicked scan on site root.
- Standard/ATTACK mode behaved differently than Protected.
- URL also belongs to another in-scope context.
- A global scanner exclude was overwritten by an `activeScan-config` job.
- OpenAPI import expanded the URL list.
- Manual actions did not respect context selection.
- Redirects, JavaScript, frontend, or proxy recorded requests outside the context.

Actions:

1. Stop risky scans and preserve logs/evidence.
2. Cross-check effective context, mode, jobs, excludes, and runbook.
3. Verify network ACLs/egress actually block out-of-scope origins.
4. Update policy and add a canary regression test for the newly seen route.
5. Rerun only when the system owner confirms.

If real requests hit production or caused unauthorized impact, follow **safety/incident procedures** rather than treating it as a mere regex false positive.

### 17.3. ZAP Only Discovers Login and Reports No Findings

Typical causes:

- Authentication/session management not configured.
- Wrong user selected or session expired.
- Logout visited by the spider.
- Browser/JSON auth mismatch with the application flow.
- IdP redirect outside the approved auth method.
- Overly broad exclusion dropped required `/api` or `/auth` paths.
- Proxy failed to capture traffic due to client/TLS setup.

Fix: use a test account, check `/api/me` or equivalent identity endpoint, inspect statuses/responses, and fix session verification. **Do not claim "no BOLA" when all requests returned 401/302.**

### 17.4. Scanner Hits the Right Route Under the Wrong Role

A context allowing a URL does not decide the request's actor. If Student A, Student B, and Teacher must all be checked:

1. Define corresponding test users.
2. Select the specific user for spider/scan jobs where supported.
3. Verify response identity.
4. Use resource fixtures and preconditions.
5. Record results per role/object-state.

If permissions depend on tenant, course ownership, or enrollment status, checking a role string alone is insufficient. API tests must model **subject–resource relationships**, not just URLs.

### 17.5. False Alerts After Expanding Scope

For example, ZAP reports a missing security header on a test landing page, while production serves exclusively behind a reverse proxy that adds the right header. This may be an environment **finding needing triage**, not automatically an FP. Check the final response at the real ingress/host, header policy, and corresponding production config. Conversely, if staging lacks a header required by policy, it may still be a bug to fix.

### 17.6. Active Scanner Causes Excessive Load

Even staging has finite resources. Review:

- Total scan duration and per-rule duration limits.
- Delay/rate/concurrency.
- Routes spawning workers, files, emails, or database writes.
- CPU/RAM/network and database quotas.
- Stop/cleanup behavior when a job is canceled.

Do not keep an active scan running just because time remains in its budget if the environment shows degradation. Notify the owner, stop cleanly, and keep evidence after stripping sensitive data.

## 18. Case Study: Misconfigured Exclusion Causes a False Green DAST Report

### 18.1. Background

The `learning-api` team needed to test Student A/B submission-viewing APIs on staging. Initially, they used this context:

```regex
^https://zap-lab[.]example[.]test/app/.*$
```

The scanner saw the dashboard page but **never saw `/api/submissions/{id}`**. The report showed a few low passive header findings and zero BOLA alerts. The team marked `PASS`.

### 18.2. Where Were the Mistakes?

1. The context regex only included `/app/`, missing `/api/`.
2. ZAP lacked an API spec and proper session/test users.
3. There was no positive control proving B can read B's submission.
4. There was no negative test of A reading B.
5. The team never checked how many required operations were reached.
6. The green check came from "no High alerts" rather than coverage.

Accurate conclusion for the first run: **INCONCLUSIVE – missing API coverage**, not "verified free of BOLA."

### 18.3. Fixing Scope and Auth Before Rescanning

The team performed:

- Documented approved host/scheme/port and separated `/app`, `/api`, `/auth`.
- Added accurate include regexes and excluded admin/payment/notifications/bulk-delete routes.
- Added the context to scope and used Protected mode.
- Kept login in the auth flow while blocking fuzzing/logout per policy.
- Imported a reviewed OpenAPI spec with staging `targetUrl`, then rechecked imported URLs.
- Configured Student A and B test accounts and verified identities.
- Seeded Submission A/B with positive controls.
- Used negative API tests with specific assertions without mutating real data.

### 18.4. Second Scan Reveals a Real Bug

In an isolated synthetic fixture, Student A could view object B:

```http
GET /api/submissions/102 HTTP/1.1
Host: zap-lab.example.test
Cookie: session=<student-A-test-session>
```

The server returned:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":102,"owner":"studentB","title":"Test fixture only"}
```

If the fixture confirms 102 belongs to B, the session is A, and policy forbids sharing, this is a **confirmed authorization failure**. Once it exceeds the gate threshold, the result is **FAIL**, regardless of whether ZAP automatically emitted a BOLA alert. The evidence here comes primarily from **behavioral API testing**.

### 18.5. Fixing Code and Closing the Coverage Gap

Backend fixed the Repository/Service to fetch resources scoped by owner/tenant derived from the trusted principal, rather than trusting an arbitrary query parameter owner. Afterward:

1. Tested B reading B allowed.
2. Tested A reading A allowed.
3. Tested A reading B denied.
4. Tested Teacher viewing only submissions in assigned courses.
5. Retested on the staging image matching the fixed commit/digest.
6. Reran the ZAP plan with the same approved context/regexes.
7. Verified scanner job health, route/role coverage, and logs showing no out-of-scope URLs.
8. Recorded finding closure, separate release approval, and residual risk of excluded routes.

### 18.6. Lesson About "Few Alerts"

| Run | Actual Scope | Evidence | Conclusion |
| --- | --- | --- | --- |
| 1 | Only `/app` dashboard | API never reached | **INCONCLUSIVE** |
| 2 | API with auth and A/B fixtures | BOLA verified | **FAIL** |
| 3 | Full API/roles on fixed build | Regression pass, no open blockers in scope | Can **PASS within scope** |

The progression **INCONCLUSIVE → FAIL → PASS** is not paradoxical: the second run had better *evidence*, which uncovered the bug; only the third run could verify the fix. The goal is not reducing alerts via exclusions, but **testing accurately, avoiding impact, and making honest decisions**.

## 19. Practical Exercises and Guided Answers

### Exercise 1 – Overly Broad Include Rule

A colleague proposes:

```regex
.*example.test.*
```

**Question:** Is this regex suitable for a scope allowing only `https://zap-lab.example.test/api`?

**Answer:** No. It lacks scheme, exact host match, literal dots, path boundary, and anchors; it can match other origins. Use an exact full-URL regex and run host/port/negative tests.

### Exercise 2 – Context Differs from Scope

You create a Context with accurate regexes, but have not clicked **Add to Scope**. You then enable Protected mode and try to active-scan `/api/lessons`.

**Answer:** In Protected mode, potentially dangerous actions are restricted to in-scope URLs. You must deliberately add the context to scope and verify the URL falls inside it; do not switch to Standard to bypass the omission without checking.

### Exercise 3 – Does Exclude from Spider Block Active Scan?

You add `/api/logout` to Exclude from Spider. The scanner picks up an older `/api/logout` request from History.

**Answer:** Never assume Spider exclusion blocks active scanning. Configure Exclude from Scanner/scan policy, check effective settings, and keep logout avoidance.

### Exercise 4 – Is Exclude from Context a Network Firewall?

A payment route was excluded from Context; yet a manual browser through the proxy still shows requests to that route.

**Answer:** Context membership is not a firewall. Proxy/history can still see out-of-context traffic. Use network egress/ACLs, authorized test actions, and configure the appropriate exclusion layers as needed.

### Exercise 5 – Losing Login After Spider

ZAP runs 50 requests and then every API URL returns `302` to `/auth/login`. History shows the crawler called `/api/logout`.

**Answer:** Add appropriate spider exclusions/logout avoidance and scanner exclusions; verify session management, auth verification, and user identity, then rerun on staging. Mark the previous scan **INCONCLUSIVE** for auth-required routes.

### Exercise 6 – OpenAPI Points to Production

A spec file contains `servers: https://prod.example.test`. You want to test staging.

**Answer:** Do not import and run automatically. Use staging `targetUrl` override if supported by the add-on, inspect the imported operations/URLs list, and verify network egress. Check redirects; never let an import expand permissions automatically.

### Exercise 7 – Query String Accidentally Excluded

An include regex ends with `/api/grades/[0-9]+$`, whereas reports use `/api/grades/42?format=json`.

**Answer:** The regex is too narrow because of the query string. Add controlled query matching for the full URL and test valid variants, keeping host/method policies intact. Do not replace with `.*` across all domains.

### Exercise 8 – URL Has Both GET and DELETE

`/api/submissions/42` permits GET for a test user, not DELETE.

**Answer:** Context regexes do not distinguish methods. Do not active-scan the path by default if DELETE could be sent; use GET API tests with a method/role allowlist or an approved dedicated sandbox.

### Exercise 9 – ZAP Reports 0 Alerts

ZAP successfully scanned `/app/dashboard`, while the mandatory inventory includes `/api/grades/{id}` and `/api/submissions/{id}`.

**Answer:** **INCONCLUSIVE** on API coverage. Check context routes, OpenAPI import, authentication, and A/B fixtures before evaluating security.

### Exercise 10 – Job-Specific Exclude Overwrites Global Exclusion

Desktop has Exclude from Scanner on `/api/payments`. The CI plan sets its own `activeScan-config.excludePaths` without this route.

**Answer:** Per job docs, job-specific configuration can **overwrite** session scanner excludes. Review effective config; keep mandatory exclusions in a trusted policy source and maintain a canary test ensuring the route is not active-scanned.

### Exercise 11 – Client Spider for SPAs

Traditional Spider only sees `/app/`, while a React app loads APIs through JavaScript.

**Answer:** Consider AJAX/Client Spider or proxying existing test journeys, importing OpenAPI, and using authenticated API tests. Every discovery source must still obey approved scope and limits.

### Exercise 12 – BOLA Blocked Properly or Broken Test?

Student A GET on object B returns 404. Yet Student B GET on object B also returns 404 because fixture B does not exist.

**Answer:** **Insufficient evidence.** Seed B, verify ownership/permissions, and add positive B GET B alongside negative A GET B before concluding.

### Exercise 13 – External Redirect

An `/app/login` page redirects to an out-of-scope IdP.

**Answer:** Do not spider or active-scan the IdP by default. Use an authorized auth mechanism, such as a test IdP/local stub or separately approved scope. Configure context/redirect policies and networking to avoid unauthorized scanning.

### Exercise 14 – Scan Rate Spikes Abnormally

Active scan uses many threads, a file-upload worker spawns hundreds of jobs, and staging slows down.

**Answer:** Stop per runbook; reduce strength/concurrency/rate, cap duration, exclude side-effect routes, and clean up synthetic data. Do not continue just to reach a target URL or alert count.

### Exercise 15 – Exclusions Across Multiple Contexts

URL `/api/admin` was excluded from Context A, but also matches Context B's include while Context B is in scope.

**Answer:** Review **all in-scope contexts** and effective scanner settings. Excluding from one context does not keep a URL out of total scope if another context includes it.

### Exercise 16 – Choosing the Right Tool

CodeQL traces HTTP input into `JdbcTemplate.query` via string concatenation. ZAP scans post-login APIs and finds no alerts because no account was supplied.

**Answer:** ZAP lacks auth coverage and does not refute the SAST finding. Use code review, parameter binding, and repository integration tests; configure proper accounts/roles and retest with DAST when authorized.

### Exercise 17 – Accepting Exceptions

The system owner approves skipping active scan on `/api/exports/send` because it emails users. Someone proposes deleting the route from the required checklist and reporting "100% DAST coverage."

**Answer:** No. The exclusion may be valid, but requires a rationale, owner, and compensating control—such as testing against a mock mail gateway. If the route is on the mandatory list, report the gap/exception per policy; do not silently alter the denominator.

### Exercise 18 – Protecting PR Policy

A PR edits `zap-plan-lab.yaml` to change the target to `https://prod.example.test` and adds an `activeScan` job. The PR's scanner job has network egress to production.

**Answer:** This is a trust-boundary violation. Required scan policy must come from a protected source, runners must not have production access, and effective plans must be reviewed; never let a PR decide which target URLs are authorized.

## 20. Comparison Table: SAST and DAST on the Same Bug Path

### 20.1. Choosing Tools by Evidence Type

| Need | Semgrep | CodeQL | ZAP / API Tests |
| --- | --- | --- | --- |
| Find risky API usage patterns in code | Well suited when rules support | Can query | Does not read source |
| Trace source→sink through Java Service/Repository | Taint if engine/rules support | Well suited when model/queries support | Observes post-deploy behavior |
| Check missing header on final response | Can review config | Can review code/config | Observes proxy/gateway response |
| Verify Student A reading B's submission | Heuristic review | Custom analysis can assist | Requires explicit A/B scenarios |
| Enforce authorized URL inventory | CI config rules can assist | Not primary goal | **Context + Scope + exclusions** |
| Verify login sessions, redirects, browser | Not directly | Not directly | ZAP browser/API auth tests |
| Check dependency CVEs by version | Insufficient with SAST alone | Does not replace SCA | Does not replace SCA |
| Confirm running build matches commit | Insufficient alone | Insufficient alone | Requires artifact/deployment provenance |

### 20.2. Avoiding Three False Conclusions

**Wrong 1:** "Semgrep found no SQL injection, so ZAP isn't needed."

Right: SAST does not verify all routes/runtime conditions. ZAP, API tests, and code review play complementary roles.

**Wrong 2:** "ZAP reported zero alerts, so the code has no security bugs."

Right: You must prove the scan covered the right context, routes, roles, states, duration, and identity, alongside rule limitations.

**Wrong 3:** "Many URLs spidered means good coverage."

Right: Discovered URLs differ from reached operations and verified security assertions. Proper context is a necessary condition, **not sufficient**.

### 20.3. Recommended Evidence Chain

```text
Source revision & build digest
    -> Semgrep/CodeQL findings + triage
    -> Approved test environment
    -> ZAP context and tested URL regex policy
    -> Authenticated discovery with approved users
    -> Selected active/passive/API tests
    -> Response + postcondition evidence
    -> Coverage gaps, findings, risk decision
    -> Retest on patched build
```

In this chain, **Context and Scope** decide where ZAP focuses; **test cases and assertions** decide whether there is enough evidence to conclude; **artifact provenance** identifies which code the scanned deployment corresponds to.

## 21. Acceptance Checklist Before Running ZAP

- [ ] Owner approval, staging/sandbox environment, and specific scan window exist.
- [ ] Host, scheme, port, DNS, and network egress verified as authorized.
- [ ] No production accounts, data, or tokens used.
- [ ] Inventory of routes, methods, users/roles, tenants, and states classified by risk.
- [ ] Context named/described and attached to the right application.
- [ ] Include regex matches **full URLs** with exact hostname anchors.
- [ ] Regex does not accidentally match production, other subdomains, or spoofed hostname suffixes.
- [ ] Prefix `/api` does not mistakenly accept `/api2` or `/api-admin`.
- [ ] Positive URLs with queries, trailing slashes, and canonical schemes tested.
- [ ] Negative URLs with wrong scheme, port, host, and external redirects tested.
- [ ] Exclude regex has rationale, owner, approval, and list of side-effect endpoints.
- [ ] Payment, admin, bulk delete, send notification, and logout routes handled per policy.
- [ ] Method-disallowed operations blocked via appropriate controls, not URL regex alone.
- [ ] Context **Add to Scope** applied when performing protected scans.
- [ ] Protected mode selected; ATTACK mode not used in default labs.
- [ ] Distinguished Exclude from Context, Spider, Scanner, Proxy, and History filter.
- [ ] Did not treat context exclusion as a firewall; real network access restricted.
- [ ] Checked whether multiple in-scope contexts overlap on the same URL.
- [ ] Job-specific excludes do not unexpectedly overwrite global scanner excludes.
- [ ] Plan comes from a trusted source revision/policy version, not expanded by a PR.
- [ ] `-autocheck`/YAML validation completed and not treated as a completed scan.
- [ ] OpenAPI spec and `targetUrl` reviewed; production server URL not imported blindly.
- [ ] After OpenAPI import, entire effective scope and discovered URLs rechecked.
- [ ] Auth method/session management/test users configured per framework.
- [ ] Identity control endpoint like `/api/me` verifies user is genuinely logged in.
- [ ] Login paths needed for auth not mistakenly excluded; logout protected from fuzzing.
- [ ] Traditional Spider/AJAX/Client Spider chosen by app type and bounded.
- [ ] Spider does not submit forms causing unauthorized side effects.
- [ ] Active scan runs only with separate approval, data fixtures, and cleanup.
- [ ] Active scan has duration limits, rate/resource caps, and emergency stop.
- [ ] Canary test proves scanner does not invoke forbidden routes in sandbox.
- [ ] Report records declared, included, discovered, reached, and asserted operations.
- [ ] Positive and negative controls exist for BOLA/authorization if in policy.
- [ ] Do not call `0 alerts` PASS when auth failed or scan lacked coverage.
- [ ] Tool error, timeout, canceled run, and incomplete import become **INCONCLUSIVE** absent verified blockers.
- [ ] Confirmed blockers from API/DAST remain **FAIL**, even if ZAP rules did not auto-flag them.
- [ ] Approved exclusions documented separately from unapproved coverage gaps.
- [ ] Reports and artifacts stripped of cookies/tokens/PII, with ACLs and retention.
- [ ] Responsible person assigned to retest on the exact deployment/commit after fixing.
- [ ] Semgrep/CodeQL SAST and API/integration tests used where ZAP cannot prove coverage.

## 22. Official References and Version Notes

The pages below belong to official ZAP documentation and serve to verify feature names and semantics. For CLI, API, and add-ons, always verify against your actual toolchain version before applying:

1. [ZAP – Contexts](https://www.zaproxy.org/docs/desktop/start/features/contexts/): context definitions and full-URL regexes.
2. [ZAP – Scope](https://www.zaproxy.org/docs/desktop/start/features/scope/): contexts in scope and Protected mode.
3. [ZAP – Modes](https://www.zaproxy.org/docs/desktop/start/features/modes/): Safe/Protected/Standard/ATTACK.
4. [ZAP – Session Contexts](https://www.zaproxy.org/docs/desktop/ui/dialogs/session/contexts/): Include/Exclude from Context and default ports.
5. [ZAP – Session Properties](https://www.zaproxy.org/docs/desktop/ui/dialogs/session/): Exclude from Spider, Scanner, and Proxy.
6. [ZAP – Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/): YAML plans, `-autocheck`, `-autorun`, job order, and exit codes.
7. [ZAP – Automation Framework Environment](https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/): `contexts`, `urls`, `includePaths`, `excludePaths`.
8. [ZAP – Spider Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-spider/): context, user, max duration, logout avoidance, and form handling.
9. [ZAP – OpenAPI Automation](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/): `apiFile`, `targetUrl`, context.
10. [ZAP – Active Scan Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-ascan/): active scanning only on authorized systems, durations, and delay.
11. [ZAP – Active Scan Config](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-ascanconfig/): overriding scanner exclusions via config.
12. [ZAP – Authentication Helper](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/): checking and assisting authentication setup.

**Remember:** A valuable ZAP configuration is not just "regexes that look right." You need a **Context** with exact hosts/paths, add the context to **Scope**, use **Protected mode**, distinguish the **Exclude** layers, and verify in practice that the tool **does not touch forbidden URLs yet still reaches target URLs under the right identity**. Finding a URL does not mean security assertions ran; 0 alerts does not mean the application is clean. Context, scope, and URL exclusion setup must tie to authorization, test environment, coverage, evidence, and quality gates so DAST is both safe and useful in CI/CD.
