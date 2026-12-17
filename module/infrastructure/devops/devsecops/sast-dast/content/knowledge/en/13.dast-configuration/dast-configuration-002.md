# Setting Root Targets, Contexts, and Include/Exclude Rules

A DAST scanner can run to completion, produce an HTML/SARIF report, and return **0 alerts**, yet actually scan only `/login`, skip authenticated APIs, or wander into out-of-scope services. Conversely, an overly broad include expression can cause an active scan to touch production, payment systems, or real user accounts. Therefore, **accurate test scoping is a prerequisite before interpreting any security result**.

This lesson belongs to the **DAST Configuration** chapter of the **DEVSECOPS_SAST_DAST** module. Learners will distinguish **root target / base URL**, OWASP ZAP **Context**, **in-scope URLs**, and **include/exclude rules**; learn to build an expected route inventory, write tightly anchored matching expressions, verify which URLs were actually crawled/scanned, restrict side-effecting requests, and integrate checks into CI/CD. The content connects with Semgrep, CodeQL, and false-positive verification because a DAST result is only meaningful within the **tested set of URLs, HTTP methods, identities, and application states**.

> **Safety boundary:** Only test systems owned by your team or explicitly authorized in writing, within the approved time window and request budget. Domains like `staging.example.test`, `prod.example.test`, and example accounts are **synthetic**. Never run active scans against production, third-party services, or endpoints capable of deleting data, transferring funds, or sending real notifications simply because the tool can reach them.

## 1. Six Commonly Confused Concepts

| Term | Operational definition | Do NOT infer |
|---|---|---|
| **Root target / base URL** | Initial address and reference root used to launch discovery or scan configuration, e.g., `https://staging.example.test/app/` | Every API under that host was scanned |
| **Seed URL** | Starting URL where a spider/crawler begins or imports a request set | The seed automatically covers all hidden routes |
| **Context (ZAP)** | Group of application URLs and shared configuration: include/exclude regexes, authentication, session, users, and relevant policies | Every URL in Context was actively scanned |
| **In scope** | Set of URLs treated as part of the working/scanning scope per ZAP selection and configuration | In scope means any HTTP method and payload may be sent |
| **Discovered / crawled URLs** | URLs found via links, JavaScript, API import, or observed proxy traffic | URLs received full security testing |
| **Actively tested URLs** | URLs/entrypoints that actually received active probes per scan policy and auth state | All parameter variants, roles, methods, and business cases were tested |

**A root target is not complete security scope.** A `seed` URL can lead a spider to many links; Context constrains the URLs to which configuration applies; and individual spider, passive/active scan, and API test jobs determine what actually executes.

### 1.1. Relationship diagram

```mermaid
flowchart TD
    A["Approved test authorization\nhost, port, route, method, window"] --> B["Target / seed URLs"]
    A --> C["Context include/exclude\nand scan scope"]
    B --> D["Spider / AJAX spider\nAPI import / traffic seed"]
    C --> D
    D --> E["Discovered URLs"]
    E --> F{"In scope and\nallowed by policy?"}
    F -->|"No"| G["No active scan\nrecord reason"]
    F -->|"Yes"| H["Auth/session verification\nand scan policy"]
    H --> I["Passive scan / active scan\nor API tests"]
    I --> J["Evidence: URL + method\nrole + result + coverage"]
```

This diagram does not imply that the proxy, passive scan, and active scan share the exact same exclusion set. **Each job can have its own filters.** For example, a login request needs to be observed to maintain a session, yet may be unsuitable for active parameter fuzzing.

### 1.2. Why a “successful” tool run is not enough

Suppose:

```text
Release under evaluation:
  Web:       https://staging.example.test/app/
  API:       https://staging.example.test/api/v1/

ZAP:
  Seed URL:  https://staging.example.test/app/
  Spider found: /app/, /app/login, /app/help
  Active scan on: /app/help
  Report: 0 high alerts
```

The report only reflects the paths the tool actually checked. If `/api/v1/orders`, `/api/v1/admin/reports`, and authenticated workflows never appear in the tested list, **you cannot conclude the APIs are safe**. This is a **coverage gap**, not a false negative in the sense of a rule inspecting the right path and missing a flaw.

## 2. Precondition: Authorized Scope and Test Contract

Before configuring ZAP, establish a tool-independent **scope contract**. The contract answers: *where are we allowed to act, by what methods, under which identities, with what limits, and when must we stop?*

### 2.1. Minimum required details

1. **Authorizing party:** application organization/owner and test approver.
2. **Environment:** dedicated staging or preview, exact URLs, backend address if needed, commit/build, ports, and approved window.
3. **Origin list:** scheme + hostname + port; multiple hosts require explicit confirmation.
4. **Roots and entrypoints:** web, API, management, GraphQL, WebSocket, login, callbacks.
5. **Identities:** anonymous, standard user, test admin, tenant A/B; credentials in a secret store.
6. **Test types:** passive scan, spider, authenticated API checks, bounded active scan, OAST if approved.
7. **Exclusions:** URLs and methods capable of dangerous side effects, calling external services, sending real email/SMS, or moving money.
8. **Budgets:** request caps, concurrency, timeouts, rate limits, runtime limits, and stop triggers.
9. **Evidence:** secret-redacted requests/responses, route inventory, auth status, scan logs, and triage results.
10. **Rollback/cleanup:** how fixtures are cleaned and who to contact if unexpected side effects occur.

**Never replace an approved contract with assumptions like “same domain means in scope.”** One hostname can host multiple applications or third-party admin interfaces. Likewise, URLs outside the approved domain—such as an SSO IdP or payment gateway—do not become active scan targets merely because the app redirects there.

### 2.2. Example matrix

| Origin/path | Access allowed? | Discovery allowed? | Active scan allowed? | Reason |
|---|---|---|---|---|
| `https://staging.example.test/app/**` | Yes | Yes | Yes, with safe policy | Web UI of test build |
| `https://staging.example.test/api/v1/orders/**` | Yes | Yes | Yes, per role and synthetic data | Business API requiring verification |
| `https://staging.example.test/login` | Yes | Yes | Restricted; used for auth flow | Avoid flooding invalid credentials |
| `https://staging.example.test/api/v1/admin/reset-fixtures` | Yes, owner only | May be seen | **No active scan** | Deletes fixtures; requires dedicated controlled test |
| `https://prod.example.test/**` | No | No | **No** | Out-of-scope production |
| `https://idp.external.test/**` | No | Only necessary navigation for approved login flow | **No** | Third-party IdP, requires separate agreement |
| `https://staging.example.test/actuator/**` | Requires specific approval | Scope-dependent | Risk-dependent | Management endpoints may be sensitive |
| `https://cdn.external.test/**` | No | Assets loaded during UI browsing | **No** | Out-of-scope external resource |

“Discovery allowed” in this table is an **operational guideline**, not a guarantee that the crawler will automatically locate every endpoint.

## 3. Dissecting URLs Before Writing a Single Regex Character

An HTTP(S) URL consists of:

```text
https://staging.example.test:443/api/v1/orders/ord-a-101?view=full
└──┬─┘ └───────────┬──────────┘└┬┘└─────────┬─────────┘└───┬────┘
 scheme           host          port         path            query
```

An **origin** typically comprises scheme, host, and port. A **fragment** such as `#settings` is handled client-side and is not sent in HTTP requests to the server; however, SPAs may use fragments for browser routing, so crawlers must understand navigation beyond raw HTTP paths.

Key distinctions:

| URL pair | Same scope? | Notes |
|---|---|---|
| `https://staging.example.test` and `http://staging.example.test` | Not by default | Different scheme; HTTP may just redirect to HTTPS |
| `https://staging.example.test` and `https://staging.example.test:8443` | Not by default | Different port; could be another service |
| `staging.example.test` and `api.staging.example.test` | No | Different hostname; include separately if authorized |
| `/api/v1` and `/api/v10` | No | Never use an unanchored prefix regex matching `/api/v1` |
| `/app` and `/app2` | No | Must enforce path segment boundaries |
| `/api/v1/orders` and `/api/v1/orders?limit=10` | Same route, different query | Check whether matcher evaluates full URL string or path only |
| `/api/v1/orders/1` and `/api/v1/orders/2` | Possibly same route template | Does not mean multi-owner authorization was tested |
| `/login` and `/api/v1/login` | No | May be two distinct authentication mechanisms |

### 3.1. Redirects do not expand testing authority

A request to `/app` may redirect to `/login` or `https://idp.external.test/authorize`. A redirect is **navigation data**, not implicit permission to actively attack the destination URL. Configure crawlers, active scanners, and authentication scripts to probe only within approved scope; disallow “follow redirects infinitely” rules into third-party hosts.

### 3.2. Query and path parameters complicate coverage

Examples:

```text
GET /api/v1/orders?id=ord-a-101
GET /api/v1/orders?id=ord-b-201
POST /api/v1/orders
DELETE /api/v1/orders/ord-a-101
```

These operations are not equivalent. DAST observing only `GET` with `id=ord-a-101` does not prove:

- `DELETE` is properly protected.
- Tenant A is blocked from reading tenant B's ID.
- JSON bodies are properly validated.
- Other query fields were mutated/tested.
- The endpoint has no side effects under unusual inputs.

Therefore, **URL coverage** must be separated from **method, parameter, identity, and business-path coverage**.

## 4. Root Targets: Starting Narrow Without Dropping APIs

### 4.1. Choosing seed URLs

A Spring Boot + React application might expose:

```text
https://staging.example.test/app/            # SPA entry
https://staging.example.test/api/v1/          # REST API
https://staging.example.test/login            # Form login
https://staging.example.test/openapi.json     # API definition (if provided)
```

If you only seed `/app/`, an HTML spider may miss REST endpoints invoked via JavaScript, especially post-login or unlinked routes. **Do not fix this by opening the entire host or subnet**; instead, add *seeds* or **import an approved OpenAPI/API definition** and verify required paths reside in Context.

### 4.2. Distinguishing tool start URLs from real application URLs

In ZAP, you can inspect the site tree and context membership against actual URLs observed by the proxy. Some jobs issue requests straight from seeds, some use URLs already in the site tree, and some import an API spec to build requests even if the HTML spider saw nothing. Hence:

- **Root URL:** starting point / source for the crawler.
- **Include regex:** constrains the URL set considered part of the Context.
- **Crawl coverage:** proves the crawler located URLs.
- **Active scan target:** URLs actually probed, which may differ from crawl coverage.

**There is no guarantee that “the root URL is the parent of every required URL”** in microservice/SPA architectures. Multiple seeds, contexts, or jobs may be required.

### 4.3. Standardizing root and build identifiers

Before scanning, record:

```yaml
targetEvidence:
  buildId: "preview-427"
  commit: "abc1234"
  rootUrl: "https://staging.example.test/app/"
  expectedOrigins:
    - "https://staging.example.test"
  expectedApiRoots:
    - "/api/v1"
  environmentIdentity: "staging"
  ownerApproval: "reference-to-approved-test-plan"
```

This is an **evidence record template**, not native ZAP configuration. Cross-check build/commit against the live app via appropriate internal mechanisms; a hostname can point to a stale build or multiple differing replicas.

## 5. ZAP Contexts: Boundaries and Session Configuration

In ZAP, a **Context** groups related URLs alongside settings such as:

- **Include in Context** regexes.
- **Exclude from Context** regexes.
- **Authentication** method and logged-in/logged-out verification steps.
- **Session management**, test users, authorization settings, and related policies.
- URL groups targeted for discovery and scanning in specific tasks.

**Context is not identical to “every request the tool observed in the proxy.”** ZAP can see out-of-Context resources in the site tree or browser, but presence in proxy history does not grant permission for active scanning.

### 5.1. One Context per clearly bounded application

Suppose you want to scan a portal and API on the same origin:

```text
Context name: qa-portal-staging
Included areas:
  https://staging.example.test/app
  https://staging.example.test/app/**
  https://staging.example.test/api/v1
  https://staging.example.test/api/v1/**
  https://staging.example.test/login
Excluded from automated attacks:
  operations with destructive side effects
Authentication:
  user qa-viewer-alpha, session cookie
Verification:
  protected /app/whoami
```

The block above is a **plain-text scope design**, not executable regexes. Concrete expressions follow in the next section.

### 5.2. Never mix dev, staging, and production in one Context

Putting both `https://staging.example.test/` and `https://prod.example.test/` into one Context for “convenience” means selecting the wrong Context in a scan job could impact production. Separate **Contexts, configuration profiles, credentials, and pipelines** by environment; add a hard origin allowlist in CI to guard against misconfigured environment variables.

### 5.3. Contexts for multiple identities

A Context can hold **multiple test users** for authorization checks, but keep each user's session and results distinct. For example:

| Test user | Role / tenant | Purpose |
|---|---|---|
| `qa-anonymous` | Unauthenticated | Verify public pages and blocking of protected APIs |
| `qa-viewer-alpha` | Viewer / Alpha | Valid requests for tenant Alpha |
| `qa-viewer-beta` | Viewer / Beta | Verify tenant isolation |
| `qa-admin` | Test Admin | Verify authorized administrative routes |

For BOLA/IDOR testing, crawling only as admin can miss viewer authorization bugs. Conversely, anonymous scanning may repeatedly hit the login page. Run an **authentication smoke test** plus positive/negative tests per role, and never reuse another user's cookie jar.

## 6. Writing Accurate Include Regexes

ZAP typically evaluates **regular expressions against the full URL** to determine Context membership (not merely the path substring); exact matching modes, URL normalization, and regex storage details must be checked for your ZAP version. When designing patterns, anchor scheme, host, port, route boundaries, and query strings explicitly.

### 6.1. Regex for a fixed scope

Suppose authorization covers:

- HTTPS origin `staging.example.test` (default HTTPS port or `:443`).
- `/app` and subpaths.
- `/api/v1` and subpaths.
- `/login` for authentication within the Context.

Illustrative regex:

```regex
^https://staging\.example\.test(?::443)?/(?:app(?:/.*)?|api/v1(?:/.*)?|login)(?:\?.*)?$
```

Component breakdown:

| Component | Effect |
|---|---|
| `^https://` | Matches HTTPS only and anchors at URL start |
| `staging\.example\.test` | Escapes dots as literal dots, not regex wildcards |
| `(?::443)?` | Allows explicit `:443` or omitted default port |
| `/(?: ... )` | Groups permitted application paths |
| `app(?:/.*)?` | Matches `/app` or `/app/...`, **not** `/app2` |
| `api/v1(?:/.*)?` | Matches `/api/v1` or subpaths, **not** `/api/v10` |
| `login` | Permits exact `/login` path for session handling |
| `(?:\?.*)?$` | Permits query strings in scope; does not open other hosts |
| `$` | Requires URL termination after permitted segments |

**Note:** URI normalization, encoded paths/queries, uppercase hostnames, default ports, and Java regex engine behavior can affect matching. This regex is an example to test against the canonical URLs ZAP actually processes, **not a server-side security control**. Never rely on a regex alone to handle every URL encoding trick or proxy rewrite.

### 6.2. Testing regexes before saving into Context

| URL | Expected match? | Reason |
|---|---|---|
| `https://staging.example.test/app` | Yes | Exact app path |
| `https://staging.example.test/app/dashboard` | Yes | App subpath |
| `https://staging.example.test/app2` | No | Fails segment boundary |
| `https://staging.example.test/api/v1/orders` | Yes | API v1 |
| `https://staging.example.test/api/v10/orders` | No | Different route version |
| `https://staging.example.test/api/v1/orders?id=42` | Yes | Valid query |
| `https://staging.example.test/login` | Yes | Login URL |
| `https://staging.example.test/logout` | No | Not included in example; decide explicitly if auth flow needs it |
| `https://staging.example.test:443/app` | Yes | Explicit port 443 |
| `https://staging.example.test:8443/app` | No | Port outside contract |
| `http://staging.example.test/app` | No | Not HTTPS |
| `https://prod.example.test/app` | No | Out-of-scope production |
| `https://staging.example.test.evil.test/app` | No | Lookalike, completely different host |
| `https://api.staging.example.test/v1/orders` | No | Different subdomain, requires separate approval |

**Practical verification:** in a regex tester or ZAP UI, test every URL in both columns. Do not test only URLs that **must be allowed**; always include **negative fixtures** with lookalike disallowed URLs.

### 6.3. Common dangerous regexes

| Loose pattern | Problem | Principle-based fix |
|---|---|---|
| `.*example.*` | Can match attacker/rogue domains containing “example” | Specify exact scheme/host, escape dots, anchor ends |
| `https://staging.example.test.*` | Unescaped dots act as wildcards; host suffix can be appended | Escape hostname, constrain port and path |
| `.*/api/v1.*` | Matches `/api/v10` and other hosts | Bind domain + segment boundary |
| `https?://.*` | Matches every HTTP/HTTPS host | Never use as an active scan Context |
| `/app/.*` | If engine matches full URL, may fail unexpectedly | Match full URL with scheme/host |
| `^https://staging\.example\.test/.*$` | Can include management/destructive URLs on the same host | Use narrow includes and intentional exclusions |
| `^https://staging\.example\.test/app$` | Drops all subpaths `/app/...` | Explicitly allow child segments |

### 6.4. Regexes do not distinguish HTTP methods

Context include/exclude rules typically inspect the **URL**, without distinguishing `GET`, `POST`, and `DELETE` by default. If `/api/v1/orders/{id}` allows GET but has a dangerous DELETE, a URL regex alone **cannot** forbid DELETE specifically.

For safety, combine: **method/operation-aware scan policies, user permission limits, a destructive-operation list, synthetic data, and controlled test scripts**. When you cannot verify a tool excludes a specific method reliably, **exclude the entire URL from active scanning** and test GET/DELETE separately via a bounded test harness.

## 7. Writing Exclusions: Protecting Systems Without Hiding Risk

Include defines the **eligible set**. Exclude defines **URLs omitted from a given processing layer**. It is vital to distinguish:

- **Exclude from Context:** URL is outside Context; may disrupt authentication/session and configuration application.
- **Exclude from discovery/spider:** prevents the crawler from following specific links/URLs.
- **Exclude from active scanner:** blocks active probes against the excluded URL while still allowing passive observation of normal traffic.
- **Global exclusions / proxy exclusions:** broader impact depending on ZAP version and feature; understand before using.

**These mechanisms are not equivalent.** Do not strip `/login` out of Context when the authentication flow depends on it simply to stop the active scanner from fuzzing passwords; instead, constrain the **active scan job** and test login via a dedicated workflow.

### 7.1. Precise exclusions for side-effecting paths

Suppose the test app has a fixture-reset endpoint:

```text
POST /api/v1/admin/reset-fixtures
```

If policy prohibits active scanning that URL, an illustrative regex is:

```regex
^https://staging\.example\.test(?::443)?/api/v1/admin/reset-fixtures(?:\?.*)?$
```

This excludes that exact URL and query variants **without dropping all of `/api/v1/admin/**`**. In practice, place the pattern in the **appropriate active-scan exclusion mechanism**, not necessarily Context exclusion; test fixture reset behavior via a dedicated approved test.

If the reset path has suffixes like `/reset-fixtures/now`, the pattern above will not cover them; inspect actual routes, path variables, and aliases. Never “widen” to `/api/v1/admin/.*` if the goal is to exclude a single action.

### 7.2. Endpoints that commonly need separate protection

- Account or data deletion (`DELETE`, full resets).
- Bulk email/SMS/push notifications.
- Payments, refunds, transfers, or real transactions.
- Resource-heavy jobs, large exports, or reports sent to live systems.
- Permission administration, secret rotation, environment config updates.
- Logout or login where scanners could cause loops, lockouts, or broken sessions.
- Callbacks to third-party services, unapproved webhook/SSO integrations.
- File uploads or endpoints creating objects that cannot be safely cleaned up.

**Not every POST is forbidden**, yet POST/PUT/PATCH/DELETE and poorly designed GETs can trigger side effects. A method-only blacklist is insufficient; review each operation's behavior.

### 7.3. Overly broad exclusions cause coverage gaps

Example:

```text
Exclude: ^https://staging\.example\.test/api/.*
```

If the team is testing APIs, this pattern can cause the crawler or active scanner to **skip nearly the entire scope**. A “0 findings” report then becomes a configuration artifact. Whenever modifying an exclude rule, verify:

1. Which required URLs are **no longer** in the tested set?
2. Does any rule overlap or match more broadly than intended?
3. Do newly added routes or API spec paths fall inside an exclusion?
4. Does every exception have an owner, rationale, and review date?
5. Is there a safe alternative test for the excluded path?

### 7.4. Never use exclusions to blindly silence false positives

An endpoint returning `500` under active scan might be a validation bug or a genuine app defect. Removing the endpoint from scope simply **destroys evidence**. First triage the finding, tune the scan rule/threshold if needed, build a reproduction test, and verify whether dangerous side effects occur. Exclude only for an approved **operational or authorization** reason; still log the coverage gap and an alternative test plan.

## 8. Configuration Order and Precedence Across Scopes

A simple mental model:

```text
Authorized URL universe        (U): URLs permitted to interact with
Context included URLs          (I): URLs matching include regex
Context excluded URLs          (X): URLs excluded from Context
Context membership             (C): I − X
Discovered URLs                (D): URLs known via spider/API import/traffic
Allowed active targets         (T): (C ∩ D ∩ U) − active-excluded
Actually tested URL/method     (A): Operations that actually received probes
```

This is a **control model**, not a guarantee of every tool's internal algorithm. Some scan jobs accept explicit URLs directly or support overrides; thus, **do not rely solely on config math**—verify actual logs and requests.

In a well-run test suite:

- `A` must never exceed `U` (testing authorization).
- Every required endpoint must have evidence in `D` or be legitimately imported/seeded.
- Required operations must show execution evidence or a documented `NOT_RUN` status.
- High-risk endpoints excluded from active scanning must have **alternative tests** or approved exceptions rather than vanishing from reports.

### 8.1. Critical warning: one URL can be reached through multiple mechanisms

For instance, tools may:

- Spider `/api/v1/orders`.
- Import OpenAPI and generate `GET /api/v1/orders` and `POST /api/v1/orders`.
- Record real browser traffic in the proxy under an admin session.
- Generate parameter variants in the active scanner.
- Invoke an operation directly from a test script.

Review every **job/traffic source** to ensure it honors Context, scope, exclusions, and auth. If an API import or active scan job takes an explicit out-of-scope target, Context settings elsewhere may **not protect you**; enforce a pipeline allowlist and inspect request traces.

## 9. Configuring via the ZAP UI: A Controlled Workflow

Menu names may vary by ZAP version/add-ons; the sequence below describes **what to verify**, not a rigid click path for every release.

### Step 1 — Prepare staging and seeds

- Confirm the right build, HTTPS, and DNS/hosts pointing strictly to the authorized environment.
- Seed web, API, and required login routes.
- Start with passive observation or light navigation requests to verify system responsiveness.

### Step 2 — Create a dedicated Context

Name it clearly after the environment, e.g., `qa-portal-staging`. Avoid reusing a default Context spanning multiple systems unless membership is known. Bind only origins/URLs authorized in the scope contract.

### Step 3 — Enter include regexes and test both directions

Enter one or more tight patterns for `/app`, `/api/v1`, `/login`. Validate against the positive/negative URL table in Section 6; specifically test `prod`, lookalike subdomains, out-of-scope ports, and `/api/v10`.

### Step 4 — Enter exclusions at the proper layer

Separate *not part of the application* from *not permitted for active scanning*. Fixture-reset paths should be excluded **at the side-effecting job**; the login page may need to remain in Context so authentication functions.

### Step 5 — Configure authentication/session/verification

If the app uses form login, configure the login URL, username/password fields, CSRF handling, session cookies, and verification endpoint `/app/whoami`. Use a dedicated test user. **Login must be verified with a protected request**, not merely a `302` status or cookie presence.

### Step 6 — Run bounded discovery

Run spider/AJAX spider/API import appropriate to the app type. Compare the **actual discovered URL list** against the route inventory. For SPAs, HTML spiders can miss JavaScript-generated or post-login routes; adjust tooling rather than opening scope to the entire Internet.

### Step 7 — Verify scope before active scanning

Before launching an active scan, export/inspect the planned target list and test requests for scope compliance. Fail the pipeline automatically if production URLs, third-party IdPs, unauthorized ports, or unexcluded destructive operations appear.

### Step 8 — Run active scan within budget

Apply an appropriate rule policy and rate, authorized user/roles, concurrency/timeout caps, and halt on unexpected side effects. Run against rollback-capable data and an isolated environment.

### Step 9 — Inspect artifacts and logs

Reports must show tested URLs/methods/roles, alerts, errors, skipped endpoints, reasons, and limitations. Save JSON/HTML/SARIF reports if supported, alongside build and config metadata. **An artifact existing on disk does not prove the entire scope ran.**

### Step 10 — Clean up the environment

Revoke test credentials, clear fixtures, inspect background jobs/email queues, clean up callbacks/OAST if used, and report any unexpected impacts to the owner.

## 10. ZAP Automation Framework: Reproducible Configuration

Configuration-as-code enables pull request reviews of include/exclude changes and reduces UI misclicks. **However, syntax and supported fields depend on the ZAP/add-on version**; consult templates or Automation Framework docs for your pinned version and validate with a non-attacking dry run first.

Illustrative YAML **approximating the Automation Framework structure**, to be adapted and validated on your actual ZAP version:

```yaml
env:
  contexts:
    - name: qa-portal-staging
      urls:
        - https://staging.example.test/
      includePaths:
        - '^https://staging\.example\.test(?::443)?/(?:app(?:/.*)?|api/v1(?:/.*)?|login)(?:\?.*)?$'
      excludePaths:
        - '^https://staging\.example\.test(?::443)?/api/v1/admin/reset-fixtures(?:\?.*)?$'

  parameters:
    failOnError: true
    progressToStdout: true

jobs:
  - type: spider
    parameters:
      context: qa-portal-staging
      maxDuration: 2
  - type: passiveScan-wait
    parameters:
      maxDuration: 2
```

**Warnings regarding the scope of this example:**

- It lacks credentials, authentication verification, an active scan job, API import, or a report job. **Do not use this config to claim DAST completion.**
- Context-level `excludePaths` is **not ideal for every side-effecting endpoint**; real projects should use dedicated active-scan exclusions when passive observation of the route is still desired.
- `maxDuration`, job types, keys, and default behaviors must be verified against the **ZAP Automation Framework version in use**.
- Pipeline code needs an **independent origin allowlist gate**; a misconfigured ZAP context must never gain access to production.
- The sketch uses **synthetic** URLs; replace with approved hostnames and obtain policy approval before enabling active scanning.

### 10.1. Do not start with a site-wide active scan

A layered setup workflow:

1. **Config validation** and matcher unit tests.
2. **Passive discovery** / request-limited spider.
3. **Authentication verification** for test users.
4. **Active target review** (especially destructive endpoints).
5. **Active scan** per approved policy.
6. **Coverage + finding review** and cleanup.

Splitting these into CI jobs or stages makes it easy to stop on bad regexes instead of debugging scope issues via active-scan errors.

### 10.2. Keep secrets out of configuration

Never commit:

```yaml
users:
  - username: real-user@example.com
    password: "plaintext-real-password"
```

Instead, reference secrets/environment variables via secure pipeline and ZAP mechanisms, and never print sensitive values in debug logs or reports. Test usernames (non-real accounts) may appear in metadata, but credentials/tokens/cookies must stay out of artifacts.

## 11. API Imports, Crawlers, and SPAs

### 11.1. A spider is not an API contract

React/Vue/Angular apps typically invoke APIs via JavaScript. An HTML spider may find only `/app`, a few static assets, and the login page. If the team knows `/api/v1/orders` exists but it is absent from the site tree, **do not equate missing coverage with zero findings**: this is a discovery issue.

How to supplement:

- Import **OpenAPI** or valid API definitions when available.
- Run a browser/AJAX spider through authorized flows.
- Feed sample requests from integration/client tests as supported by ZAP.
- Run dedicated API tests for multi-step, tenant, and role behaviors.

### 11.2. OpenAPI specs can list unauthorized servers

An OpenAPI document may declare:

```yaml
servers:
  - url: https://prod.example.test
  - url: https://staging.example.test
```

Never auto-import and let the tool pick `prod`. Before running, **inspect the spec's `servers` URLs** and configure the approved target server. If overriding the server target on import, verify your ZAP add-on supports it and log the final target URL; do not blindly trust the path to the spec.

### 11.3. Multiple base paths or API versions

A monorepo with `/api/v1`, `/api/v2`, `/graphql`, and `/ws` has distinct entrypoints. Adding `/api/v1/**` to include regexes does not cover v2, GraphQL, or WebSocket.

Specifically:

- **GraphQL:** multiple operations share `POST /graphql`; one URL in coverage does not equal operation coverage.
- **WebSocket:** starts with an HTTP(S) handshake, then switches to framed messages over an upgraded protocol. Requires protocol-appropriate tooling/tests rather than relying on HTTP spider coverage.
- **API versions:** `/api/v1` and `/api/v2` may follow different policies and need separate scopes or rules.
- **Mobile/backend APIs:** absent from web app navigation yet still part of the release.
- **Management endpoints:** may live on separate ports or hosts; require explicit test authorization.

### 11.4. URL rewriting and reverse proxies

If the external URL is `/app/api/v1/orders` while the Spring app receives `/api/v1/orders` after rewriting, the Context regex must match **the URL ZAP actually sees**, not the internal controller path. Compare:

```text
Client → https://staging.example.test/app/api/v1/orders
Proxy  → http://orders-service:8080/api/v1/orders
```

Only the authorized external URL is the DAST target in this example. Internal `orders-service:8080` may not be directly reachable or permitted from the runner; never target internal backend names found in infrastructure configs.

## 12. Authentication and Context: Protecting Scan State

### 12.1. Login belongs in the flow but may not belong in active fuzzing

For Spring Security form login:

```text
GET  /login          → form page + CSRF token
POST /login          → processes username/password
GET  /app/whoami     → confirms authenticated principal
POST /logout         → terminates session
```

These URLs belong to the Context so the tool can maintain sessions. Yet **active scanning login POST with numerous password variants** can trigger lockouts/rate limits and invalidate the entire run. Therefore, separate **auth operations** from **attack surface operations** when configuring scanner jobs.

Broadly removing `/login` from Context can break form authentication. Design and test each layer instead of using one exclude regex for everything.

### 12.2. Verifying logged-in state

A valid `GET /app/whoami` request should confirm the test identity (e.g., `qa-viewer-alpha`) on a **protected endpoint**. Before login or after session timeout, that endpoint must not return the same test principal.

**Do NOT use:**

- HTTP `200` on the login page (post-redirect).
- A “Welcome” string that also appears in the anonymous UI.
- Presence of a `JSESSIONID` cookie prior to authentication.
- A `302` from POST login without inspecting `Location`.
- A `403` on an admin endpoint as a standard user as proof that login broke.

In scope reporting, an endpoint **not executed due to auth failure** must be marked `AUTH_NOT_VERIFIED` or `NOT_RUN`, never counted as successfully scanned.

### 12.3. Role/tenant is a separate coverage dimension

Example:

| URL + operation | Anonymous | Viewer Alpha | Viewer Beta | Test Admin |
|---|---|---|---|---|
| `GET /app/whoami` | Denied | Allowed | Allowed | Allowed |
| `GET /api/v1/orders/ord-a-101` | Denied | Allowed | Denied if cross-tenant | Per policy |
| `POST /api/v1/orders` | Denied | Per role | Per role | Per policy |
| `GET /api/v1/admin/reports` | Denied | Denied | Denied | Allowed |

A DAST scan running solely as admin can miss viewer object-level authorization flaws, since admins are often permitted broader access. Testing BOLA/IDOR requires **two objects/tenants with synthetic data** and separate requests per identity. Standard ZAP crawling/active scanning does not replace full business authorization tests.

## 13. Verifying Regex and URL Scope via Pre-CI Tests

**Every scope rule change should have positive and negative fixtures**: URLs that *must* match and URLs that *must never* match.

### 13.1. A reviewable test table

```yaml
scopeUnitTests:
  mustInclude:
    - https://staging.example.test/app
    - https://staging.example.test/app/orders
    - https://staging.example.test/api/v1/orders
    - https://staging.example.test/api/v1/orders?id=42
    - https://staging.example.test/login
  mustNotInclude:
    - https://prod.example.test/app
    - https://staging.example.test.evil.test/app
    - http://staging.example.test/app
    - https://staging.example.test:8443/app
    - https://staging.example.test/app2
    - https://staging.example.test/api/v10/orders
    - https://idp.external.test/login
  mustNotActiveScan:
    - https://staging.example.test/api/v1/admin/reset-fixtures
```

This is an **illustrative fixture file** describing test expectations, not ZAP Automation Framework syntax. CI can evaluate regexes using the same engine or via the ZAP API/plan and compare against expected outcomes. On mismatch, **abort active scanning**.

### 13.2. Verify against real ZAP, not just an external regex tester

Online regex testers may use different engines (ECMAScript, PCRE), whereas ZAP runs on Java. Therefore:

1. Test patterns in a compatible regex tool or directly via your ZAP mechanism.
2. Send sample requests into the site tree/context to verify membership.
3. Confirm include/exclude precedence matches your ZAP version.
4. Observe actual outgoing requests in a non-attacking dry run.
5. Enable active scanning only after the target list and out-of-scope blocking are verified.

**Never use a regex tester alone to “prove” an active scanner honored URL scope**; that is only one layer of config validation.

### 13.3. URL canonicalization and encoding

URLs may contain encoded slashes, encoded query keys, `;` path parameters, duplicate slashes, or proxy-normalized forms. Matching against raw strings can diverge from server routing.

Safeguards:

- Run matcher tests against canonical URLs as recorded by ZAP.
- Test URLs with trailing slashes and valid query parameters.
- For redirects, inspect the final host after redirection and do not expand authority outside scope.
- Do not assume a regex match on one URL variant guarantees the server routes to the same handler.
- Maintain CI/network-level origin allowlists independent of regexes wherever possible.

## 14. Measuring “Scoped Properly” with Evidence

### 14.1. Four sets to report

Define:

- **E — Expected operations:** tuples `(HTTP method, normalized path/template, role/tenant, environment)` required by the scope contract.
- **D — Discovered operations:** operations known via crawler/import/traffic, not necessarily actively scanned.
- **A — Actively tested operations:** operations with evidence of probes/rules sent per policy.
- **X — Exclusions/exceptions:** operations with documented exclusion reasons and alternative testing methods.

Target-based metrics:

```text
Discovery coverage = |E ∩ D| / |E|
Active test coverage = |E_required_active ∩ A| / |E_required_active|

Missing discovery = E − D
Missing active tests = E_required_active − A
Out-of-scope activity = A − AuthorizedOperations
```

In practice, **mapping route templates** like `/orders/{id}` to concrete URLs like `/orders/123` requires normalization rules and API contract data. Actively scanning one concrete GET does not cover every tenant/ID.

### 14.2. Never treat total URL count as sufficient proof

Example:

```text
Expected routes:
  40 API operations, including 8 admin operations
Discovered:
  34 operations
Actively tested:
  25 operations
Missing:
  6 not discovered, 15 not actively tested
ZAP Report:
  0 High alerts
```

Reasonable conclusion: **0 high alerts in the tested subset**, while 6 operations were undiscovered and 15 lack active test evidence (assuming valid normalization). You cannot claim the API is “fully scanned.” These numbers are examples, not real tool output.

### 14.3. Sample coverage table

| Component | Expected operations | Discovered | Tested | Justified exclusions | Notes |
|---|---:|---:|---:|---:|---|
| Public site | 12 | 12 | 10 | 2 | Active scan restricted on login POST |
| Orders API | 18 | 15 | 11 | 2 | Needs OpenAPI import and role checks |
| Admin API | 8 | 5 | 3 | 2 | Admin fixtures missing for 3 operations |
| Webhook jobs | 4 | 4 | 1 | 3 | Tested via sandbox/mock only |
| **Illustrative total** | **42** | **36** | **25** | **9** | Do not infer 100% coverage |

In real reports, clarify whether an excluded operation remains in the expected active set or moved to another test type; do not add/subtract overlapping counts just to look clean. One operation can be both “discovered” and “excluded from active scan.”

### 14.4. Coverage gaps vs. false positives

- **Coverage gap:** an admin endpoint has no requests in logs because Context omitted `/api/v1/admin/**`.
- **False positive:** an endpoint was probed, but the scanner misinterpreted a valid response as a security defect.
- **False negative:** the scanner tested the right scope/rule yet missed a verified vulnerability.
- **Inconclusive:** requests ran, but missing auth, expired tokens, or runtime conditions prevent evaluation.

This classification matters: **do not tune false-positive rules when the real issue is Context accidentally excluding an endpoint**, and do not treat 0 findings as proof of safety while coverage gaps remain unresolved.

## 15. How SAST Informs DAST Configuration

SAST does not replace DAST, but it helps build the entrypoint inventory and spot critical routes missed by crawlers.

### 15.1. Reading Java/Spring routes

Example:

```java
@RestController
@RequestMapping("/api/v1/orders")
class OrderController {

    @GetMapping("/{id}")
    OrderDto read(@PathVariable String id) { /* ... */ }

    @PostMapping
    OrderDto create(@RequestBody CreateOrderRequest request) { /* ... */ }

    @DeleteMapping("/{id}")
    void delete(@PathVariable String id) { /* ... */ }
}
```

Source code reveals at least three operations to classify. However:

- `@RequestMapping` may inherit from controller interfaces or generators.
- Path prefixes may be added by config/proxies/servlet contexts.
- Authorization in `SecurityFilterChain` or service methods may alter access rules.
- Endpoints may be disabled by active profiles.
- Generated routes/API versions may appear only after build.

Therefore, use **Semgrep/CodeQL/code review** to generate a *candidate inventory*, then cross-check against OpenAPI, runtime config, and request logs.

### 15.2. Where Semgrep and CodeQL fit

| Tool | Contribution | Limitations |
|---|---|---|
| **Semgrep** | Patterns for `@GetMapping`, `@PostMapping`, risky URLs, Spring Security configs, or code rules | Structural patterns may not resolve every dynamic/framework route |
| **CodeQL** | AST/dataflow/call-graph queries locating entrypoints, sources/sinks, callers | Does not inherently know runtime proxy/route config or queues |
| **OpenAPI/API spec** | Documents expected operations/paths/methods/parameters | Spec can be stale or list production servers |
| **ZAP spider/API import** | Captures real requests/responses and explores within sessions | Misses routes when lacking auth, JS interaction, or data |
| **Integration tests** | Proves an operation/role/tenant can be invoked and checks outcomes | Incomplete coverage if fixtures are missing |

Do not write a simplistic parser scanning only `@GetMapping` and treat it as a final route inventory. Verify against the running application, especially with gateways, functional routes, generated controllers, or multiple Spring Security filter chains.

### 15.3. Relationship between findings and scope

When SAST flags a defect in `OrderController.delete` while ZAP reports no alert, first ask:

1. Is the DELETE operation in the expected set?
2. Is it in Context and imported/seeded?
3. Was it intentionally excluded from active scanning due to side effects?
4. Is there an authorized replacement integration test?
5. Did ZAP have a session/role with sufficient privileges and valid synthetic data?
6. Has the SAST finding been code-reviewed and confirmed as a real risk hypothesis?

A DAST job that skipped DELETE for operational safety **cannot refute** a SAST alert on DELETE. Record the rationale and test independently in a sandbox.

## 16. Diagnosing Six Common Configuration Mistakes

### Scenario A — Spider only sees the login page

**Symptom:** ZAP reports 0 high alerts; site tree shows `/login` and static assets; protected APIs are missing.

**Possible causes:** Context lacks `/api/v1`, authentication failed, missing CSRF, scanner ran anonymously, APIs unlinked in UI.

**Resolution:** verify login via protected `/app/whoami`, import API spec or add seeds, fix include regexes, and check per-operation coverage. Do not raise active scan strength before fixing scope.

### Scenario B — Include accidentally opens production

**Symptom:** pattern `https://.*example.*` matches `https://prod.example.test`.

**Cause:** broad domain wildcard, missing anchors, no CI origin allowlist.

**Resolution:** halt the job; use explicit authorized environment hostnames, add negative tests for production URLs, and add independent origin blocking. Never “let it keep running because it's only spidering” if scope was breached; log and report the incident per procedure.

### Scenario C — Exclude wipes out the entire API

**Symptom:** Context includes `/api/v1/**` but excludes `/api/.*`; zero API findings.

**Cause:** exclusion broader than intended; rule drops all APIs from Context.

**Resolution:** narrow exclusions to genuinely dangerous endpoints and pick the right exclusion layer; test both expected positives and negatives, re-run discovery, and inspect reports.

### Scenario D — Login succeeds yet API returns 403

**Symptom:** `/app/whoami` confirms `qa-viewer-alpha`; admin API returns 403.

**Analysis:** this may be **correct authorization enforcement**, not a Context/login bug. Separate authentication checks (`whoami`) from authorization checks (admin denied), and use a valid test admin identity where authorized.

### Scenario E — Same URL, different methods

**Symptom:** GET `/api/v1/orders/{id}` received requests; DELETE was never checked, yet dashboard reads “route scanned.”

**Cause:** coverage counted by URL rather than method/role.

**Resolution:** build an operation manifest, track GET/DELETE evidence separately, and if DELETE is destructive, use isolated fixture tests instead of direct active scanning.

### Scenario F — API import targets the wrong server

**Symptom:** OpenAPI `servers` includes production; after import, job sends requests to `prod.example.test`.

**Cause:** failing to validate/override origin against scope contract, over-trusting spec server URLs.

**Resolution:** stop the job, enforce origin limits in the pipeline, select the approved staging server, and inspect the final request list pre-scan. Never treat an OpenAPI spec as a grant of new testing authority.

## 17. Enforcing the Scope Contract in CI/CD

A safe pipeline enforces a **gate before active scanning**, not just after reading findings.

```mermaid
flowchart TD
    A["PR / commit"] --> B["Load approved\nscope contract"]
    B --> C["Test include/exclude regex\npositive + negative URLs"]
    C --> D{"Test URLs and origins\nmatch allowlist?"}
    D -->|"No"| X["BLOCKED_SCOPE\nNo active requests sent"]
    D -->|"Yes"| E["Deploy staging + verify build"]
    E --> F["Auth smoke tests\nif protected routes exist"]
    F --> G["Spider / API import\nwithin budget"]
    G --> H["Compare D vs E\nroute/method/role"]
    H --> I["Review active targets\nand destructive exclusions"]
    I --> J{"Scope valid?"}
    J -->|"No"| X
    J -->|"Yes"| K["Bounded active scan\nand separate API tests"]
    K --> L["Store evidence, alerts,\ncoverage, NOT_RUN"]
    L --> M["Security gate + cleanup"]
```

### 17.1. Two-axis quality gate

**Axis 1 — Scope integrity:**

- Zero active requests outside authorized origins.
- Roots/contexts/includes/excludes pinned and unit-tested.
- Required APIs/routes discovered or missing reasons documented.
- Valid authentication state for protected URLs.
- Destructive operations excluded from active scan or routed to sandbox tests.
- Build, user, scan policy, duration, and budget metadata recorded.

**Axis 2 — Security findings:**

- New alerts triaged by severity and evidence.
- False positives backed by technical rationale/rule tuning, not “fixed” via reckless exclusions.
- Findings correlated with SAST when code/source/sink location is needed.
- `INCONCLUSIVE`/`NOT_RUN` cases never converted to `PASS`.
- Regression tests added for fixed defects and critical business paths.

**If scope fails, never use alert counts to claim security.** The pipeline can report “scan execution succeeded, but security assessment inconclusive due to missing coverage” instead of green.

### 17.2. Sample scope report

```yaml
assessment:
  service: orders-portal
  environment: staging
  buildId: preview-427
  commit: abc1234
  scopeContract: approval-qa-427
  targetRoot: https://staging.example.test/app/
  allowedOrigins:
    - https://staging.example.test
  contextName: qa-portal-staging

coverage:
  expectedOperations: 42
  discoveredOperations: 36
  activelyTestedOperations: 25
  missingDiscovery: 6
  missingActive: 17
  authVerifiedForProtectedRoutes: true
  outOfScopeActiveRequests: 0
  excludedOperations:
    - operation: POST /api/v1/admin/reset-fixtures
      reason: destructive; sandbox integration test instead
      owner: qa-team

scan:
  tool: ZAP
  mode: limited-active-plus-api-tests
  rulePack: pinned-and-reviewed
  highAlerts: 0
  scannerErrors: 0

decision:
  scopeVerified: false
  securityFindingStatus: INCONCLUSIVE
  reason: Required operations missing from active verification
```

**This is illustrative data**, not an actual run output. Note that `missingActive: 17` computes `42 − 25` without subtracting approved exceptions; final metrics must clearly define **which set genuinely requires active testing**. Never push synthetic numbers to dashboards as real evidence.

### 17.3. Reporting exclusions and alternative testing

For example, `POST /api/v1/admin/reset-fixtures` is not actively fuzzed, but has a dedicated integration test against a test database. Reports should specify:

```text
Operation: POST /api/v1/admin/reset-fixtures
DAST active scan: NOT_RUN (destructive)
Alternative: isolated integration test with fixture rollback
Authorization tests: allowed admin, denied viewer
Evidence: sanitized test report
Owner: QA/security
Review before: next change to endpoint or deployment policy
```

This preserves transparency: **not scanning** does not equal **already tested**, and alternative tests must state clearly what scope they prove.

## 18. Practice Exercises

### Exercise 1 — Which root URL is enough?

An app has an SPA at `https://staging.example.test/app/` and a REST API at `https://staging.example.test/api/v1/`. The HTML spider only finds `/app/help`; the API is not publicly linked.

**Task:** select seeds, Context, and supplementary discovery. List three pieces of evidence needed before concluding the API was scanned.

**Hint:** add API roots/operations via an approved spec or test requests, include `/api/v1` properly, and verify requests in the site tree and active/operation test logs. Seeding `/app/` alone is insufficient.

### Exercise 2 — Testing regex matching

Given pattern:

```regex
^https://staging\.example\.test(?::443)?/api/v1(?:/.*)?(?:\?.*)?$
```

Determine outcomes for:

```text
https://staging.example.test/api/v1/orders
https://staging.example.test/api/v10/orders
https://staging.example.test:443/api/v1
http://staging.example.test/api/v1
https://staging.example.test.evil.test/api/v1
https://staging.example.test/api/v1/orders?id=3
```

**Expected answers:** 1, 3, 6 match; 2 (v10), 4 (http), and 5 (different host) do not match.

### Exercise 3 — Conflicting include/exclude

Context includes `^https://staging\.example\.test/api/v1/.*$`, excludes `^https://staging\.example\.test/api/.*$`. ZAP reports 0 alerts after the scan.

**Question:** Can the API be considered vulnerability-free? Where do you fix it?

**Hint:** No. The broad exclude likely dropped the entire API from Context. Narrow the rule, test real positive URLs, verify per-operation discovery and active testing, then re-scan.

### Exercise 4 — Excluding a dangerous operation

Endpoint `POST /api/v1/payments/settle` transfers funds in an environment integrated with a live system. `GET /api/v1/payments/settle` only returns a help page.

**Task:** design a way to stop the active scanner from sending POST while still performing valid security testing on the settle flow.

**Hint:** Do not rely on URL regexes to separate GET/POST when the matcher only evaluates URLs. Exclude the endpoint from the active job or test it in a dedicated sandbox with payment mocks and operation-level tests, bounded permissions/fixtures; log the exception and owner.

### Exercise 5 — ZAP login fails

ZAP sends `POST /login` and receives `403`. Browsers log in fine; the form contains a hidden CSRF token.

**Task:** outline a workflow to verify auth context before enabling active scan.

**Hint:** GET the login page, extract the dynamic token, POST credentials with the same cookie jar, verify protected `/app/whoami`, test the logged-out indicator, and inspect ZAP user/session config. Never disable app CSRF just because the scanner failed to log in.

### Exercise 6 — OpenAPI lists two servers

An API spec lists `prod.example.test` and `staging.example.test`. The runner has network access to both.

**Task:** propose controls to prevent active scans from accidentally hitting production.

**Hint:** enforce an origin allowlist independent of the spec and ZAP Context, validate the selected server, run negative tests on production URLs, abort active jobs on unauthorized origins, and use a dedicated staging environment.

### Exercise 7 — Calculating per-operation coverage

An API has 25 required operations. ZAP discovers 20; among those, 14 are actively scanned and 3 have approved alternative tests.

**Question:** Can we report 100% coverage because 14 + 3 = 17? Which metrics should be distinguished?

**Hint:** No. Report discovery 20/25, active test 14/25 (or over the active-required subset), 3 alternative-tested operations with separate evidence, and list remaining untested/undiscovered operations per approved criteria. Do not add overlapping sets or hide the 5 undiscovered operations.

### Exercise 8 — Same URL, two tenants

Viewer Alpha can read `/api/v1/orders/ord-a-101`; Viewer Beta must be denied when calling the same URL. ZAP scanned the URL as admin and reported no alerts.

**Task:** explain why the admin result is insufficient and propose a test matrix.

**Hint:** URL coverage differs from role/tenant coverage. You need Alpha/Beta accounts and synthetic data, positive/negative tests for the same operation, checking both responses and side effects. Do not treat an admin GET as proof BOLA was tested.

## 19. Pre-Active-Scan Checklist

- [ ] Explicit test authorization covers host/port/path/method, environment, and window.
- [ ] Confirmed root target, seed URLs, build/commit, and staging origin.
- [ ] Separate Context per app/environment; never mix staging and production.
- [ ] Include regex anchors scheme, hostname, port, and route boundaries.
- [ ] Negative URL fixtures cover production, external IdPs, other ports, lookalike subdomains, and similar paths.
- [ ] Exclusions distinguish Context, spider, and active scanner; global excludes are not abused.
- [ ] Destructive/state-changing endpoints identified with owners and alternative tests.
- [ ] Login/logout not blindly removed from Context if needed by auth flows.
- [ ] ZAP verifies logged-in state via a protected resource, not just cookies or status 200.
- [ ] Users and cookies/sessions separated by role/tenant, including anonymous and standard-user tests.
- [ ] OpenAPI/API import or extra seeds provided for hidden REST/GraphQL/SPA routes.
- [ ] Verified API spec server URLs do not point to production/unauthorized hosts.
- [ ] Reconciled expected routes/HTTP methods/roles against discovered and actively tested sets.
- [ ] Scan policy caps concurrency, request budget, timeouts, and defines stop conditions.
- [ ] CI enforces an independent origin allowlist, halting if scope regexes or targets are wrong.
- [ ] Stored logs/reports are redacted, free of secrets, cookies, bearer tokens, or real user data.
- [ ] Excluded or `NOT_RUN` endpoints remain visible in reports rather than vanishing from coverage.
- [ ] Alerts triaged into confirmed findings, false positives, inconclusive, and coverage gaps.
- [ ] 0 findings interpreted strictly within the actually tested URL/method/role set.
- [ ] Fixtures/queues/jobs cleaned up and unintended impacts recorded post-scan.

**Conclusion:** The **root target** starts DAST discovery; **Context** defines the URL group and authentication/session policy; **include/exclude rules** enforce boundaries at each layer; and **scan logs and test evidence** prove which operations were truly verified. Overly broad regexes risk exceeding authorized bounds, while overly narrow ones create a false sense of security. Sound engineering requires a *scope contract*, positively/negatively tested matchers, route and operation inventories, auth smoke tests, safe scan policies, and CI/CD quality gates evaluating **coverage independently of finding counts**. Combining SAST via Semgrep/CodeQL to locate entrypoints with DAST via ZAP to observe runtime behavior yields verifiable, reproducible security outcomes.

## References

- [OWASP ZAP — Contexts](https://www.zaproxy.org/docs/desktop/start/features/contexts/) — Context concepts and application boundaries.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — automated Context and job configuration; verify templates against your version.
- [OWASP ZAP — Authentication](https://www.zaproxy.org/docs/desktop/start/features/authentication/) — authentication, sessions, and logged-in state verification.
- [OWASP ZAP — Active Scan](https://www.zaproxy.org/docs/desktop/start/features/scan/) — understanding active scanner impact and scan policies.
- [OWASP ZAP — OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) — importing API definitions and checking target URLs.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — scoping, authentication testing, and coverage evaluation.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — API authorization and operation/object-level risks.
- [Semgrep Documentation](https://semgrep.dev/docs/) and [CodeQL Documentation](https://codeql.github.com/docs/) — source analysis, entrypoints, and weaknesses needing dynamic verification.
