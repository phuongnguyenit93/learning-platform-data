# Configuring Sessions, Macros, and Multi-Step Journeys When Needed

## Lesson Objectives

A request sent successfully from **Burp Repeater** is not guaranteed to keep succeeding a few minutes later. The application may rotate session cookies, require a fresh CSRF token, expire the login session, or permit an operation only after the user has completed prior workflow steps. In these situations, repeating an isolated HTTP request **no longer reflects a realistic journey**: the tool may receive a 302 to the login page, a 403 from CSRF, a 409 from invalid workflow state, or a 404 because the test ID does not exist. If the tester fails to recognize these causes, DAST coverage shrinks and conclusions become unreliable.

This lesson belongs to the **DAST with Burp Suite** chapter of the **DEVSECOPS_SAST_DAST** module. Per module objectives, learners distinguish static security analysis (SAST) from dynamic testing (DAST), read and verify findings, and combine **Semgrep, CodeQL, and OWASP ZAP** with CI/CD. The focus here is **maintaining valid sessions, using session handling rules and macros when appropriate, safely reproducing multi-step journeys, and verifying outcomes**.

The lesson follows Burp Suite Desktop documentation, especially **Settings → Sessions** (for the UI versions in use). You must distinguish **Burp Suite Community Edition, Professional, Burp Suite DAST**, **crawl-driven Scanner** mode, **recorded login sequences**, and **session handling macros**: they are not directly interchangeable mechanisms. Verify exact UI labels, features, and entitlements on the edition licensed by your organization.

After this lesson, you will be able to:

- Distinguish **authentication, sessions, CSRF tokens, authorization, object ownership, and business workflow state**.
- Explain the **cookie jar, session handling rules, macros**, and the two axes of **scope + actions**.
- Record and test a macro from Proxy history, deriving dynamic tokens/parameters from prior responses.
- Configure rules to verify session validity, recover sessions, and refresh cookies/tokens when needed.
- Build safe **multi-step journeys** using synthetic fixtures while tracking dynamic IDs and state transitions.
- Know when to use a **pre-request macro**, a **post-request macro**, a **recorded login sequence**, or a test harness rather than forcing a macro.
- Avoid confusing **Scanner's built-in crawl session handling** with session rules applied to Repeater/Intruder.
- Build a **role/tenant/step matrix**, check expected vs. observed outcomes, and protect sensitive data.
- Spot **session expiry, CSRF failures, state mismatches, wrong principals, redirects, and coverage gaps**, and report honestly in CI/CD.

## 1. Why Do Sessions and Multi-Step Journeys Make DAST Difficult?

Many DAST tools work by sending a request, mutating parameters, and observing the response. That suits **standalone endpoints**, but falls short for flows with pre- and postconditions. For example:

~~~text
GET  /login                        → obtain initial cookie + login CSRF token
POST /login                        → log in as USER-QA
GET  /app/drafts/new               → obtain action-specific CSRF token
POST /api/v1/drafts                → create synthetic test draft
GET  /app/drafts/{id}              → retrieve draft ID/nonce/state
POST /api/v1/drafts/{id}/preview   → preview result
GET  /api/v1/drafts/{id}/status    → verify post-operation state
~~~

All endpoints and hosts in this lesson are **fictional**, intended solely for authorized staging or lab environments. There are no payments, real emails, data deletions, or production privilege changes.

Replaying **POST /preview** alone in Repeater can fail for reasons unrelated to vulnerabilities:

| Symptom | Likely Cause | What to Verify |
|---|---|---|
| 302 to `/login` | Session expired | Current cookie/identity |
| 401 | Missing valid session/token | Login flow and Authorization header |
| 403 | Bad CSRF token or principal lacks rights | Token binding, scope, user |
| 404 | Draft ID missing or not owned | Fixture/ownership and route |
| 409 | Draft not yet in previewable state | Prerequisite step incomplete |
| 422 | Body missing required field | Request schema and business validation |
| 200 but login HTML | Redirect was followed, not API result | Final URL, Content-Type, body |

**Key takeaway:** a 403 can be **correct protection** in a negative authorization test, yet a **setup failure** when the baseline expects success. Always define **expected outcomes** before interpreting observed responses.

~~~mermaid
flowchart TD
    A["Burp request to test"] --> B{"Valid session?"}
    B -->|No| C["Login/restore session within scope"]
    C --> D{"Valid CSRF/nonce?"}
    B -->|Yes| D
    D -->|No| E["Extract fresh token from prior response"]
    E --> F{"Valid business state?"}
    D -->|Yes| F
    F -->|No| G["Seed/reset/reproduce prerequisite steps"]
    G --> H["Send targeted request"]
    F -->|Yes| H
    H --> I["Compare response + side effects vs. expected"]
    I --> J["Record evidence and clean up"]
~~~

## 2. Six Concepts to Keep Separate

| Concept | Example | Function | Does Not Replace |
|---|---|---|---|
| **Authentication** | Logging in as USER-QA | Identifies the principal | Per-object authorization |
| **Session** | Cookie `SID` or bearer token | Maintains authenticated state | CSRF protection and business state |
| **Session management** | Replacing an expired session cookie | Supplies requests with valid session state | Unauthorized cross-object access checks |
| **CSRF token / nonce** | Token bound to form/action/session | Prevents unauthorized cross-site requests or replays depending on design | Object access control |
| **Authorization** | USER-A allowed to view draft-A | Enforces role, permission, tenant, and object rules | Plain authentication |
| **Business workflow state** | `draft → previewed → approved` | Permits operations only in valid states | Valid cookies or tokens |

A **successful login macro** restores the session yet cannot make an invalid **draft ID** valid; a **valid CSRF token** does not grant access to someone else's draft. Fixing a precondition by switching to an ADMIN account can ruin your ability to test USER-level issues.

### Distinguishing Token Types

- **Session cookie:** sent by the browser per domain/path/security attributes, typically representing session state.
- **Bearer access token:** used by APIs for authentication; typically carries expiry, audience, and scopes.
- **CSRF token:** typically tied to a form or session and may rotate per action.
- **Idempotency key:** helps deduplicate retries on certain operations; **not** an authorization token.
- **One-time nonce:** consumed after one use, causing replays to fail naturally.
- **Draft/order ID:** a resource identifier, not proof of ownership.

Never lump all of these into one generic variable named **token** and swap them interchangeably in Burp.

## 3. Burp Components Relevant to This Problem

| Component | Role | Caution When Using |
|---|---|---|
| **Proxy / HTTP history** | Captures valid journeys from a proxied browser | May contain credentials, cookies, and sensitive data |
| **Repeater** | Manually resends/compares requests and inspects responses | Can use stale cookies/tokens if rules are scoped wrong |
| **Intruder** | Substitutes inputs at selected positions | Needs a request budget; avoid firing numerous side-effecting ops |
| **Cookie jar** | Stores observed cookies and supplies them to session actions | Cookies may belong to another user or wrong path |
| **Session handling rules** | Scope criteria + pre/post-request actions | Not all Scanner modes apply rules |
| **Macros** | HTTP request sequences reproducing login/tokens/state | Repeated runs can spawn new state or side effects |
| **Sessions tracer** | Traces which rules/actions ran | Adds overhead; do not leave on permanently |
| **Scanner (per edition)** | Automated crawl/audit | Authenticated crawling uses its own session management |
| **Recorded login sequence** | Records browser actions for Scanner login | Distinct from macros and requires browser-powered scans |
| **Organizer/test notes** | Manual evidence/decision notes where edition supports | Does not replace real tests or provenance |

**Edition note:** Burp Suite Community Edition provides core manual testing tools, whereas **automated Burp Scanner** features vary by edition; Burp Suite Professional and Burp Suite DAST provide scanning capabilities per product tier. Never promise a Scanner or automation feature runs on every Burp edition.

### Two Authentication Mechanisms Not to Confuse

1. **Session handling rule + macro:** useful with **Repeater, Intruder**, or tools respecting that rule scope—e.g., fetching a fresh cookie/CSRF before sending a request.
2. **Application login / recorded login sequence for Scanner:** powers **authenticated crawling**, managing login state while Scanner explores and audits. It is not merely "an old macro renamed."

Per PortSwigger's **Sessions** documentation, **Scanner manages sessions itself during crawling and crawl-driven auditing**, and in that mode **ignores most session handling rules**, with documented exceptions for rules containing only **Set a specific cookie or parameter value** and/or **Invoke a Burp extension**. Remember this whenever a macro works in Repeater yet Scanner still gets logged out.

Source: [PortSwigger — Sessions settings](https://portswigger.net/burp/documentation/desktop/settings/sessions).

## 4. Scope and Safety Must Be Set Before Recording a Macro

A macro does not passively remember an HTTP sequence: **Test macro actually resends those requests**. If you accidentally record an **order placement, account deletion, email send, or money transfer**, every macro test creates a new transaction.

### Lab Scope Contract

~~~yaml
# Internal policy description, NOT a native Burp configuration file.
test_scope:
  environment: "isolated-staging"
  allowed_host: "https://staging.example.test"
  allowed_paths:
    - "/login"
    - "/app/drafts/*"
    - "/api/v1/drafts/*"
    - "/api/v1/me"
  principals: ["user-qa-a", "user-qa-b"]
  fixture_namespace: "qa-run-042"
  active_testing: "requires-explicit-approval"
  prohibited_actions:
    - "real-payment"
    - "external-email"
    - "destructive-delete"
    - "production-account-change"
  limits:
    requests_per_second: "owner-approved-value"
    concurrency: 1
    stop_on_out_of_scope_redirect: true
    stop_on_unexpected_side_effect: true
  cleanup_owner: "staging-service-owner"
~~~

All paths, accounts, and values are **synthetic**. Do not treat this YAML as a Burp project file; operators must configure **Target scope**, tool rate caps, network egress controls, and independent system policies.

### Safety Preflight

1. Confirm **owner/testing approval**, host, base paths, accounts, window, request types, and banned operations.
2. Isolate **staging + synthetic fixtures** from production.
3. Check redirects, SSO/IdP, subdomains, and callback URLs that might leave scope.
4. Set rate/concurrency limits, stop conditions, and recovery procedures.
5. Flag steps that create records, trigger notifications, or consume one-time tokens.
6. Use **least-privilege** test users per flow and never share sessions across roles.
7. Protect Burp projects/history since they can retain tokens and user data.
8. Never weaken TLS, auth, CSRF, or bot protections on live systems just to make scanning easier.

## 5. End-to-End Case Study: Draft Preview in Staging

Consider a hypothetical app featuring draft composition **with no external sending or payments**:

~~~mermaid
flowchart LR
    A["Anonymous"] --> B["POST /login"]
    B --> C["Authenticated USER-QA"]
    C --> D["GET /app/drafts/new"]
    D --> E["POST /api/v1/drafts"]
    E --> F["Draft CREATED + draftId"]
    F --> G["GET /app/drafts/{id}"]
    G --> H["Token/nonce for preview"]
    H --> I["POST /api/v1/drafts/{id}/preview"]
    I --> J["Draft PREVIEWED"]
    J --> K["GET /api/v1/drafts/{id}/status"]
~~~

**Lab assumption:** all content, users, draft IDs, and responses are simulated; **preview sends no emails, places no orders, alters no roles, and creates no real transactions**. When applying this to a real service, verify implementation details and get owner sign-off before automating repetitions.

### Input Matrix

| Step | Request | Precondition | Expected Result |
|---|---|---|---|
| 1 | `GET /login` | Anonymous | Login page/form with login CSRF token |
| 2 | `POST /login` | Form token + test credentials | `SID` cookie for USER-QA |
| 3 | `GET /api/v1/me` | Valid session | 200 + identity USER-QA |
| 4 | `GET /app/drafts/new` | USER-QA | Fresh form/action token |
| 5 | `POST /api/v1/drafts` | Session + token + valid body | 201, returns `draftId` |
| 6 | `GET /app/drafts/{id}` | `draftId` owned by USER-QA | 200, returns preview nonce/token |
| 7 | `POST /api/v1/drafts/{id}/preview` | `CREATED` state and valid nonce | 200, state `PREVIEWED` |
| 8 | `GET /api/v1/drafts/{id}/status` | Right owner | 200, state `PREVIEWED` |

### Why Not Record All 8 Steps as One Macro and Loop Infinitely?

- **POST /login** may issue a new session that invalidates the prior one.
- **POST /drafts** creates a new record every time, generating junk data and load.
- The preview nonce may be **single-use**.
- `draftId` can change on each run.
- If the flow fails, blind auto-retries obscure the actual error.
- If a session rule matches too broad a URL scope, a macro can **trigger nested macros** or mix in another user's data.

When designing, separate **"maintaining session," "fetching tokens,"** and **"recreating business state"** into distinct responsibilities; use macros solely for steps safe and necessary to replay.

## 6. Reading an HTTP Sequence and Identifying What Must Change Each Run

The following examples are **illustrative HTTP messages with all secrets redacted**, not real traffic. Angle-bracket fields are **test harness placeholders**, not automatic Burp interpolation syntax.

### 6.1. Fetching the Login Form

~~~http
GET /login HTTP/1.1
Host: staging.example.test
Accept: text/html
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
Set-Cookie: pre_sid=<REDACTED_PRE_SESSION>; Secure; HttpOnly; SameSite=Lax

<form action="/login" method="post">
  <input name="username">
  <input name="password" type="password">
  <input name="csrf" value="QA_LOGIN_TOKEN_SAMPLE">
</form>
~~~

**QA_LOGIN_TOKEN_SAMPLE** is a *dummy* value showing structure; in live sessions, tokens usually change per session/request. Never paste a static token into a rule and claim the macro refreshes CSRF automatically.

### 6.2. Submitting Fixture Credentials

~~~http
POST /login HTTP/1.1
Host: staging.example.test
Cookie: pre_sid=<REDACTED_PRE_SESSION>
Content-Type: application/x-www-form-urlencoded

username=<QA_USER>&password=<TEST_PASSWORD>&csrf=<FRESH_LOGIN_CSRF>
~~~

~~~http
HTTP/1.1 302 Found
Location: /app
Set-Cookie: sid=<REDACTED_AUTH_SESSION>; Secure; HttpOnly; SameSite=Lax
~~~

A 302 response **does not prove login succeeded**: redirecting to an error page or an IdP may yield no valid app session. After login, send a read-only identity request like **GET /api/v1/me** and assert **principal USER-QA**.

### 6.3. Fetching the Action Token

~~~http
GET /app/drafts/new HTTP/1.1
Host: staging.example.test
Cookie: sid=<REDACTED_AUTH_SESSION>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<form id="draft-form" action="/api/v1/drafts" method="post">
  <input type="hidden" name="csrf" value="QA_DRAFT_CSRF_SAMPLE">
</form>
~~~

### 6.4. Creating the Test Draft

~~~http
POST /api/v1/drafts HTTP/1.1
Host: staging.example.test
Cookie: sid=<REDACTED_AUTH_SESSION>
Content-Type: application/x-www-form-urlencoded

title=QA-DRAFT-ONLY&csrf=<FRESH_DRAFT_CSRF>
~~~

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/v1/drafts/draft-qa-0042

{"id":"draft-qa-0042","owner":"user-qa-a","state":"CREATED"}
~~~

Here **two new values** emerge: the draft ID in the response body/`Location` and a session cookie that may stay or rotate. If a macro hardcodes **draft-qa-0042** across runs, later runs may receive 404/409 or—worse—mutate a fixture from another run.

### 6.5. Sending Preview in the Valid State

~~~http
POST /api/v1/drafts/draft-qa-0042/preview HTTP/1.1
Host: staging.example.test
Cookie: sid=<REDACTED_AUTH_SESSION>
X-CSRF-Token: <FRESH_PREVIEW_NONCE>
Content-Type: application/json

{"format":"html"}
~~~

A successful response **is meaningful only** when the draft belongs to the right owner, started in `CREATED`, used a valid nonce, and produced no out-of-policy side effects.

### Volatility Table

| Value | Where Obtained? | Reusable? | Verification |
|---|---|---|---|
| **sid** | `Set-Cookie` on login/refresh | Until expiry/rotation | Cookie scope + principal |
| **login CSRF** | Login HTML form/endpoint | Per app-defined lifecycle | Matches pre-session/form |
| **draft CSRF** | GET new-draft form | Potentially single-use | Matches action/session |
| **draftId** | POST create draft / seeded fixture | Per record lifetime | Owner, tenant, state |
| **preview nonce** | Draft detail page/endpoint | Often short-lived / one-time | Bound to right draft/operation |
| **test password** | Lab secret manager/vault | Never put in macro exports/reports | Test identity only |

## 7. Cookie Jar: Syncs Cookies, Not Permissions

Per PortSwigger, Burp maintains a **session handling cookie jar** shared across tools. Cookies can be updated from **Proxy** and selected sources such as Repeater, Intruder, or other tools. The cookie jar honors **domain and path scope**, yet it cannot tell whether **this is USER-A or USER-B**, nor does it automatically manage bearer tokens, CSRF headers, or object IDs. Source: [Sessions settings](https://portswigger.net/burp/documentation/desktop/settings/sessions).

### When the Cookie Jar Helps

Suppose:

1. The browser logs in as USER-QA and receives **Set-Cookie: sid=...**.
2. Burp Proxy observes the response and stores the cookie in the jar when configured.
3. Repeater sends a request to the same site, and a session handling rule injects the cookie from the jar.
4. The backend receives the fresh session instead of a stale cookie from the captured sample.

This solves only **cookie freshness**. Other dynamic values—CSRF tokens, anti-replay nonces, draft IDs, and authorization—require separate handling.

### Risk of Sharing One Jar

~~~text
Session A: USER-A → sid=AAAA (tenant-A)
Session B: USER-B → sid=BBBB (tenant-B)

Rule "add all cookies from jar" + running two roles concurrently
  → USER-A request may carry USER-B's sid
  → false authorization test conclusions
~~~

To test BOLA/IDOR or vertical privilege escalation, **isolate projects/sessions/cookie contexts per principal** rather than enabling one rule across all hosts and users. Whenever roles switch, verify effective identity **on the server**, not just the Cookie header.

### Technical Checks to Keep in Mind

- **HttpOnly** blocks browser JavaScript access, **not Burp inspecting HTTP traffic** at an authorized proxy.
- **Secure** requires proper HTTPS transport; never disable HTTPS just to test.
- **SameSite** is a browser cookie attribute; it **does not replace server-side CSRF and authorization checks**.
- The cookie jar does not automatically sync tokens stored in **localStorage**, custom headers, or JSON bodies.
- A fresh login can invalidate another session's token, breaking parallel tests.

## 8. Session Handling Rules: Scope + Actions

In Burp Suite Desktop, go to **Settings → Sessions → Session handling rules** and click **Add** or **Edit**. Per PortSwigger docs (updated 02/12/2026), the editor has two main tabs:

- **Details:** rule description and ordered **Rule actions**.
- **Scope:** tools, URLs, and **parameters** the rule applies to.

Every outgoing request matching scope triggers configured actions in sequence. An action can halt evaluation of subsequent actions/rules, so **execution order** is part of the test design.

Source: [Session handling rule editor](https://portswigger.net/burp/documentation/desktop/settings/sessions/session-handling-rules).

### Example Rule Scoped Strictly to Repeater in Staging

~~~yaml
# DESIGN PSEUDOCODE; not an export or native Burp settings format.
session_rule:
  name: "QA Repeater: keep USER-A authenticated"
  scope:
    tools: ["Repeater"]
    urls:
      host: "staging.example.test"
      path_prefix: "/api/v1/drafts/"
    parameters: "only when relevant"
  actions:
    - "Add scoped cookies from cookie jar"
    - "Check whether session is valid using read-only identity request"
    - "If invalid, use approved login macro and update scoped cookies"
  failure_policy:
    - "Do not issue target request if identity remains wrong"
    - "Report INCOMPLETE_AUTH"
~~~

The snippet above is a **conceptual blueprint**; Burp does not parse this YAML. Configure it via the GUI and test with concrete requests and responses.

### Available Rule Actions

| Rule Action | Purpose | Pitfalls |
|---|---|---|
| **Add cookies from cookie jar** | Adds/updates matching cookies | Mixing in another principal's session |
| **Set a specific cookie or parameter** | Sets a scoped literal value | Hardcoded token eventually expires |
| **Check whether current session is valid** | Checks state and decides whether to recover | Weak indicator fakes successful login |
| **Prompt for in-browser session recovery** | Prompts tester to re-login in browser | Unsuitable for fully automated CI jobs |
| **Run a macro** | Sends prerequisite request sequence | Can cause side effects or infinite loops |
| **Run a post-request macro** | Runs follow-up requests after targeted request | Can alter which response the calling tool receives |
| **Invoke a Burp extension** | Calls a registered extension handler | Requires auditing extension code and permissions |
| **Set a specific header value** | Refreshes a specified header | Risk of leaking bearer tokens |
| **Replace matching part of the request** | Substitutes string/regex in the request | Can overwrite unintended regions |

**Never select "All URLs"** just to save setup clicks. Overly broad scope can cause Burp to leak cookies/Authorization headers out of scope or break negative auth/CSRF tests you are trying to observe.

## 9. Scoping Properly Across Multiple Tools

Burp session rules filter by **Tool scope, URL scope, and Parameter scope**. A disciplined configuration:

1. **Tool:** start with Repeater only for manual testing; add Intruder later only if authorized.
2. **URL:** exact approved staging host and paths.
3. **Parameter:** only requests carrying the **csrf** or **nonce** parameter needing refresh.
4. **Action:** bind a target-specific macro; never reuse one login macro across all hosts.
5. **Frequency:** check sessions reasonably rather than re-logging in on every request unnecessarily.
6. **Order:** cookies first, verify session, refresh token, then send targeted request.
7. **Verification:** inspect **Sessions tracer** and cross-check HTTP History/Repeater.

### How a Rule Can Break a Security Test

Suppose you are testing **session fixation** or invalid-cookie handling while a session rule automatically **replaces every Cookie header with a valid one**: your intentionally malformed input gets silently overwritten. For Intruder, PortSwigger notes an exception when actively fuzzing a parameter/cookie targeted by a session action: the action may be skipped on that payload to avoid interference. Therefore **always inspect the final transmitted request**, never assuming a rule always replaces or always preserves a field.

When testing **unauthenticated or invalid-session behavior**, use a **separate request/session/tool scope with auto-refresh disabled**. A "no-cookie" test where Burp silently injects a valid cookie yields meaningless results.

## 10. Recording a Macro from Proxy History

A **macro** is a sequence of **one or more HTTP requests** saved by Burp to replay on demand. A macro can:

- Check session validity using a read-only page.
- Re-authenticate to obtain a fresh session.
- Fetch a fresh CSRF token from a form.
- Recreate prerequisites for a multi-step journey.
- Execute steps **after the targeted request** via a post-request macro.

Per PortSwigger documentation, **Settings → Sessions → Macros → Add** opens the Macro Recorder; select requests from **Proxy history**, order them, and configure each item. Recording new requests in Burp's browser while Proxy intercept is active can stop the recorder from seeing traffic; turn intercept off in the recorder before recording. Source: [Macro editor](https://portswigger.net/burp/documentation/desktop/settings/sessions/macros).

### Recording a Safe Login Macro

1. Create a least-privilege **test USER-A** account in staging.
2. Disable active session rules that might alter traffic during recording; keep scope tight.
3. Open Burp's browser through Proxy and **clear old session data appropriately** before recording.
4. Send **GET /login**; observe the pre-session cookie and form token.
5. Send **POST /login** with test credentials and the fresh CSRF token.
6. Send **GET /api/v1/me** to verify identity USER-A.
7. In **Macros → Add**, pick the exact recorded requests from History in sequence.
8. Inspect each macro item: cookies, parameters, token dependencies, and bodies.
9. Confirm there are no logout, delete, payment, or out-of-scope requests.
10. Click **Test macro** and verify identity, fresh cookies, and zero unexpected side effects.

**Never store real passwords inside macros or project files.** In labs, use restricted test accounts, short-lived tokens, and proper secret stores. When credentials are needed, enforce policies so exported Burp projects never leak secrets.

## 11. Configure Macro Item: Deriving Dynamic Parameters Instead of Hardcoding

A macro can use **preset parameter values** or **derive from prior response**. For CSRF tokens inside HTML forms, Burp can match **parameter names** to **form actions/URLs**. When tokens sit inside JavaScript/JSON or custom formats, configure **Custom parameter locations in response** with exact extraction rules.

### Form-Bound Token

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<form action="/api/v1/drafts" method="post">
  <input type="hidden" name="csrf" value="FRESH_QA_CSRF_0042">
</form>
~~~

Macro sends:

~~~http
POST /api/v1/drafts HTTP/1.1
Host: staging.example.test
Content-Type: application/x-www-form-urlencoded
Cookie: sid=<REDACTED>

title=QA-DRAFT&csrf=<VALUE_DERIVED_FROM_PREVIOUS_RESPONSE>
~~~

The **<VALUE_DERIVED_FROM_PREVIOUS_RESPONSE>** block is an illustrative placeholder; **Burp does not parse angle-bracket syntax**. Configure **Configure item → Parameter handling → Derive from prior response**, then run **Test macro** to verify the final request uses the fresh live token.

### When the Parser Misses a Token

- The HTML form `action` URL differs from the request URL due to a base path.
- The token lives inside a JSON response or JavaScript outside normal HTML forms/links.
- The frontend fetches the token via XHR/fetch and holds it in DOM/localStorage.
- A token is valid only for **one specific user/session/action**.
- URL encoding alters token characters (e.g., `+` or `%`).

Burp provides **Custom parameter locations** to pinpoint the exact token offset in the prior response and target parameter in the next request. Never write an overly greedy regex that could extract the wrong field or accidentally grab **USER-B's** token for USER-A's request.

### Pitfall: Using Regex to "Guess" Tokens

If a real token must come from a response, **never generate random strings pretending they are valid CSRF tokens**; the backend can bind tokens to session, action, and expiry. Use reliable extraction or a test harness that calls the proper token-issuing endpoint.

## 12. Test Macro: Inspect Every Request, Response, and Extracted Value

PortSwigger includes **Test macro** in the Macro Editor to execute the chain and display:

- Transmitted HTTP requests and responses.
- Cookies updated at each step.
- Parameters Burp attempted to extract from prior responses.

A **macro running without a UI error dialog** is not proof enough; assert each step:

| Step | What to Verify | Example Failure Signal |
|---|---|---|
| `GET /login` | 200 + expected HTML form | 200 error/maintenance page |
| `POST /login` | 302/200 per contract + `Set-Cookie` | 302 to login-error |
| `GET /api/v1/me` | JSON principal = USER-A | 200 login HTML; principal = USER-B |
| `GET /app/drafts/new` | Fresh form CSRF | Empty token or stale cached token |
| `POST /drafts` (if tested separately) | 201 + new `draftId`, owned by USER-A | 409/401 or uncleaned draft accumulation |

### Consecutive Two-Run Verification

Strong check:

1. Run the macro once and log **session/token state** using redacted metadata.
2. Run it again after consuming a token or resetting the lab session.
3. Verify Burp does not reuse the stale token.
4. Verify side effects stay within the approved budget.
5. If a one-time nonce breaks the macro, adjust **the fixture setup flow** rather than bypassing anti-replay controls.

**Test macro sends real requests**, not static linting. Never test a macro containing destructive steps on production "just to be sure."

## 13. Checking Session Validity Before Re-Logging In

A rule with **Check whether current session is valid** can instruct Burp to:

1. Send the **current request** or a **read-only verification macro**.
2. Inspect **response headers, body, or redirect URL**.
3. Match a **literal/regex pattern** to decide whether the session is valid.
4. If invalid, **run a macro** or **prompt for in-browser session recovery**.
5. If the macro issued new cookies, update the **pending request** from the cookie jar or extract parameters.

PortSwigger docs warn: if the rule inspects the **current request** itself and it succeeds, Burp **cannot perform further actions on that already-sent request**. Thus, for **state-changing POSTs**, it is safer to configure an **idempotent, read-only verification request** rather than sending the POST itself as the validity probe.

Source: [Session handling rule editor — Check session is valid](https://portswigger.net/burp/documentation/desktop/settings/sessions/session-handling-rules).

### Designing a Validity Probe

~~~http
GET /api/v1/me HTTP/1.1
Host: staging.example.test
Cookie: sid=<REDACTED>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"principal":"user-qa-a","tenant":"tenant-qa-a","authenticated":true}
~~~

**/api/v1/me is a hypothetical endpoint**. If the app lacks it, pick an equivalent read-only route or ask the owner to provision a test canary endpoint in the lab; never assume every application exposes `/api/v1/me`.

A regex matching just the word **Welcome** is too loose if the login page also displays Welcome. Match an indicator exclusive to **post-login responses for the exact principal**, such as a structured identity object or test-environment header.

### Verifying the Right Principal

~~~text
Validation expected: principal == "user-qa-a"
Observed response : principal == "user-qa-b"
Naive verdict     : HTTP 200 → valid
Correct verdict   : WRONG_PRINCIPAL, stop request
~~~

Built-in Burp validity rules check response patterns; verifying **exact multi-field identity and policy** may require a reviewed extension or test harness assertions. Never claim one regex guarantees full authorization correctness.

## 14. Choosing Session Recovery: Macro vs. In-Browser Recovery

| Situation | Appropriate Mechanism | What to Verify |
|---|---|---|
| Session cookie only needs syncing from browser traffic | Cookie jar + scoped rule | Right user, domain/path, and expiry |
| Simple login form, safe to replay | Login macro where tool/mode supports | Login CSRF, cookie rotation, identity |
| SSO with browser redirects / WebAuthn / TOTP | **Recorded login** for Scanner or in-browser recovery | Edition, browser support, user, MFA policy |
| CSRF token changes per form | Token-fetch macro + parameter derivation | Right form/action/session |
| CSRF token appears only in XHR/JS | Custom extraction or reviewed script/test harness | Do not grab the wrong token |
| API tokens issued by CI via OAuth2 | Authorized credential bootstrap / test harness | Issuer/audience/scopes/expiry |
| Flow gated by CAPTCHA | Never bypass protections on live systems | Owner-approved mock/test flow or manual testing |

**Never build a macro that hammers passwords repeatedly** if the identity service enforces rate limits, lockouts, or bot defenses. Use staging accounts, low login budgets, and owner-agreed recovery mechanisms.

### Recovery Rules Need Stop Conditions

If a login macro fails:

~~~text
Session invalid → login macro attempt 1 → identity still invalid
     ↓
Stop / needs-information

NEVER:
  loop the login macro endlessly
  switch to ADMIN credentials to bypass checks
  disable CSRF/MFA/TLS on production
~~~

Failure to log in **is not** proof a private endpoint is secure. Record **INCOMPLETE_AUTHENTICATION** and list untested scope.

## 15. CSRF Token Retrieval Rules: Bound to Exact URL and Action

Suppose an app issues **csrf** on `GET /app/drafts/new` and requires it on **POST /api/v1/drafts**. Safe flow:

~~~mermaid
sequenceDiagram
    participant R as Burp Repeater
    participant SH as Session handling rule
    participant M as Token-fetch macro
    participant A as Authorized staging API
    R->>SH: POST /api/v1/drafts (pending request)
    SH->>M: Run macro (matching scope)
    M->>A: GET /app/drafts/new
    A-->>M: HTML + fresh csrf
    M-->>SH: Extract csrf
    SH->>A: POST /api/v1/drafts + fresh csrf
    A-->>R: Response per business contract
~~~

**This sequence is a target design diagram.** You must configure exact macro extraction, session rules, and cookie jar scoping for Burp to execute it; never assume Burp automatically parses variables out of JSON/JS or handles every custom flow.

### Conceptual Configuration

1. **Macro M-TOKEN:** single request **GET /app/drafts/new**, extracting **csrf** from the form.
2. **Rule R-TOKEN:** scoped strictly to **Repeater** and **POST /api/v1/drafts** carrying parameter `csrf`; action **Run a macro**, updating the parameter from the macro response.
3. **Rule R-SESSION:** attaches the right role's cookies and verifies identity via `GET /api/v1/me`.
4. Ensure **R-TOKEN does not match M-TOKEN's own GET request**, preventing recursion.
5. Verify the final Repeater request carries the **current session's csrf**, not the token captured during recording.
6. Test when an old token expires or is consumed to confirm dynamic refresh.

### On URL Mismatch

Burp provides **Tolerate URL mismatch when matching parameters** in session rules, useful when a token is **URL-agnostic** and issued from one endpoint for many targets. Enable it only with evidence that **the token is genuinely URL-agnostic**. If CSRF tokens are action-bound, enabling this carelessly can cause the scanner to submit invalid tokens everywhere.

### When the Token Lives in JSON

~~~json
{
  "action": "preview",
  "csrfToken": "QA-PREVIEW-NONCE-EXAMPLE",
  "expiresInSeconds": 60
}
~~~

If an API returns the token inside JSON, Burp **will not necessarily infer it automatically** like a hidden HTML form field. You may need **custom parameter locations**, an extension, or a harness to extract the exact field, encode it properly, and place it into the **X-CSRF-Token** header. Never write a regex matching an arbitrary random-looking string anywhere in the response and assume it grabbed the right token.

## 16. Prerequisite Macros: Bringing a Resource into a Valid State

To test **POST /api/v1/drafts/{id}/preview**, a prerequisite may be **creating a draft**. Replaying yesterday's draft ID yields 404/409. A sequence can prepare it:

~~~text
PREREQUISITE MACRO
  A. Verify USER-A session
  B. GET create form → draft CSRF
  C. POST create synthetic draft → draft ID
  D. GET draft detail → preview nonce

TARGETED REQUEST
  E. POST /api/v1/drafts/{id}/preview
     ID and nonce derived from A-D

ASSERTIONS
  F. Response matches right principal/state
  G. No unexpected side effects
~~~

### When a Prerequisite Macro Is Appropriate

- Every request is **owner-approved for repeated execution**.
- Each run uses a **scoped namespace and cleanup** for created records.
- Caps exist on created drafts, rate, concurrency, and stop conditions.
- **IDs, nonces, and cookies** are derived from live responses—never hardcoded from past runs.
- **USER-A stays USER-A** across login/refresh steps.
- It is clear which targeted request runs **after** the macro.
- The macro does not alter state when you are testing **state-tampering behavior** on another endpoint.

Creating a new draft before every preview can work **at small scale with cleanup**, yet fails for a 1,000-request Intruder run. For high complexity, seeding state via an **API integration test harness** and using Burp for targeted checks is easier to govern.

## 17. Post-Request Macros: Inspecting Downstream Outcomes

Some systems do not reflect outcomes in the immediate response, showing them only on a subsequent page or status endpoint. PortSwigger supports **Run a post-request macro**: Burp sends the **targeted request first**, then runs the macro. Values from the targeted response can feed the first macro request, and you can choose which response returns to the calling tool.

Source: [Session handling rule editor — Run a post-request macro](https://portswigger.net/burp/documentation/desktop/settings/sessions/session-handling-rules).

### Example

~~~text
TARGET:
  POST /api/v1/drafts/{id}/preview
  → 202 Accepted, asynchronous preview job ID

POST-REQUEST MACRO:
  GET /api/v1/preview-jobs/{jobId}
  → 200 {"status":"COMPLETED","draftId":"..."}

PURPOSE:
  Verify real outcome after the targeted request was accepted
~~~

**This is an illustrative extra API**, not part of a fixed lab spec. Real usage requires modeling `jobId` properly and bounding polling. A **202** response shows only acceptance, not job completion.

### Two Ways Responses Return

When configuring a post-request macro, you can choose whether the calling tool receives:

- The response from the **targeted request**.
- The **final response from the post-request macro**.

This matters when reading alerts: if Repeater/Intruder displays the final step's response, you might mistake the **job status response** for the tested endpoint's direct response. Document **which observation point** is shown and retain the full raw sequence for triage.

### Never Turn Post-Request Macros into Uncontrolled Mutations

Never use them to auto-click **confirm, submit, transfer, or delete** on live environments. If testing a multi-step flow requires moving forward to inspect impact, **mock downstream dependencies** and use a resettable dataset. Post-request macros emit extra requests **beyond the request count a newcomer expects in Repeater**.

## 18. When to Use a Test Harness Instead of a Macro

Macros work well for **stable HTTP sequences**. More complex workflows require stronger control:

| Condition | Is a Macro Enough? | Better Choice |
|---|---|---|
| Reading one form to extract CSRF | Usually yes | Macro + parameter derivation |
| Simple login cookie | Often yes | Macro or recorded login for Scanner |
| Creating a test record with a simple dynamic ID | Yes, if dependencies cooperate | Macro + fixture cleanup |
| Multi-step JSON arrays / complex branching | Limited | Reviewed API test harness/script |
| Polling async jobs with backoff and timeouts | Limited | Test harness with bounded polling |
| Complex browser MFA/SSO flows | Do not force HTTP macros | Recorded login / browser auth |
| Workflows with real financial transactions | No | Lab/mocks/manual authorization |
| Concurrent multi-principal/multi-tenant checks | High risk of mixing sessions/IDs | Session isolation + assertion harness |

**Never install an "unvetted extension" merely to bypass macro limits.** Extensions run inside the tool process and see requests, responses, cookies, and credentials; audit source code, version, permissions, and outbound connections first.

## 19. How Recorded Login Sequences Differ from Session Macros

For **authenticated scanning**, Burp Scanner provides **application logins**. Per PortSwigger docs updated 02/12/2026:

- **Login credentials:** username/password for simple, single-step login forms.
- **Recorded login sequence:** step-by-step instructions letting Scanner drive a browser through **SSO, multi-screen logins, extra steps, and TOTP/WebAuthn** where supported.
- When both are configured on a scan, **recorded login takes precedence**, ignoring simple credentials.
- **Recorded login** supports a **status check** to confirm login remains active; Burp Suite DAST also offers a **pre-scan authentication check**.
- Recorded logins apply only to **browser-powered scans**; mechanisms like CAPTCHA remain restricted. If the browser/sequence fails, the scan may continue yet **authenticated coverage fails**.

Sources: [Recorded login sequences](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-sequences) and [Best practice for recorded login sequences](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-best-practice).

### Comparison Table

| Criterion | Session Macro | Recorded Login Sequence |
|---|---|---|
| Purpose | Replay HTTP sequence when a session rule triggers | Teach **Burp Scanner** how to log into the web app |
| Recording source | Proxy history / Macro Editor | Login Recorder and edition-supported features |
| Requirement | Clean HTTP requests/parameters | Browser-powered login flow |
| Fetching per-request CSRF | Well suited when response extraction fits | Not its primary purpose |
| Multi-page SSO | Often fragile or unsuitable | Designed for complex login flows |
| Used by default in Scanner crawling? | **No**; see exceptions in Section 20 | Scanner uses application login config |
| Repeater/Intruder testing | Applies via scoped session handling rules | Does not automatically apply to Repeater |

### Recorded Login Best Practices

1. Provision a valid least-privilege test account; never use production credentials.
2. Record login from the initial screen through **an in-scope logged-in confirmation page**.
3. Avoid recording logouts or unrelated post-login navigation.
4. Choose a **status-check indicator exclusive to logged-in state**; check the principal.
5. For TOTP/WebAuthn, verify edition/version support and proper setup; never bypass MFA.
6. Run the **preflight/scan authentication check** before claiming the private surface was scanned.
7. Check event logs if login fails; Scanner may silently continue scanning anonymous pages only.

**Never call an anonymous scan authenticated merely because a recorded login script was uploaded.** Prove Scanner actually logged in and hit private routes.

## 20. Critical Pitfall: Scanner Does Not Apply All Session Rules While Crawling

This is a frequent source of confusion in Burp DAST:

> **Session handling rules** govern tools configured in their scope, yet **Burp Scanner manages sessions itself during crawling and crawl-driven auditing**. Most session handling rules **do not apply in this mode**, except specific documented action types.

Example:

~~~text
Repeater:
  R-SESSION rule → login macro → fresh cookie → 200 OK
  => Works properly in Repeater.

Scanner crawl-driven:
  Application login unconfigured or recorded login failed.
  Private requests → 302 login / 401.
  => Cannot claim "Repeater's macro logged Scanner in."
~~~

### How to Handle It

- For **Repeater/Intruder**, verify session rule tool scope and the tracer.
- For **Scanner authenticated crawling**, configure **application logins / recorded logins**, status checks, and event logs.
- For **audit selected items** (without crawling), Burp docs also distinguish that it does not run application logins like crawl-driven scans. Never assume a recorded login refreshes sessions in every scan mode.
- To test USER-A vs. USER-B permissions, run **each principal in isolation** and verify identities.
- Record exact **mode/edition/tool** in test evidence rather than writing "Burp Suite scan."

Sources: [Sessions settings — session rules in Burp's tools](https://portswigger.net/burp/documentation/desktop/settings/sessions) and [Configuring application logins](https://portswigger.net/burp/documentation/desktop/running-scans/configuring-app-logins).

## 21. Isolating Sessions by User/Role/Tenant for Authorization Testing

If you aim to prove **USER-A cannot access USER-B's draft**, a macro that always refreshes **USER-A's** session will ruin requests meant to run as **USER-B**. An "over-helpful" session rule can silently invalidate a negative test.

### Fixture Matrix

~~~yaml
# Illustrative internal spec, NOT a Burp config format.
fixtures:
  environment: "isolated-staging"
  dataset: "qa-run-042"
  user_a:
    principal: "user-qa-a"
    tenant: "tenant-qa-a"
    draft: "draft-a-0042"
  user_b:
    principal: "user-qa-b"
    tenant: "tenant-qa-b"
    draft: "draft-b-0042"
  admin:
    principal: "admin-qa"
    scope: "review-only"
  cleanup: "reset all synthetic drafts after run"
  credentials: "secret-store-only"
~~~

### Expected Outcomes Matrix

| Authenticated Principal | Target Object | Expectation | Extra Check |
|---|---|---|---|
| USER-A | draft-A | Allowed to view/preview if state valid | Right owner/tenant and no surprise side effects |
| USER-A | draft-B | Denied per policy | No B data leaked in body, headers, or metadata |
| USER-B | draft-B | Allowed | Response actually contains B's data |
| USER-B | draft-A | Denied | No unauthorized state changes |
| Anonymous | draft-A | Denied | No A data returned even across redirects |
| ADMIN-QA | draft-A | Only explicitly granted actions | Do not assume confirm/delete is permitted |

Denial status may be **403 or 404** per API design. An authorization check must verify **body, object ID, side effects, and principal**, not status code alone.

### Single-Case Execution Sequence

1. Verify USER-A, capture session A and draft-A.
2. Save A's authorized baseline on draft-A (redacted request/response).
3. Switch to an **isolated USER-B session**; verify `/me` returns B.
4. Send **draft-A's ID** with B's credentials and **B's matching CSRF/nonce** per contract.
5. Verify expected denial, zero leaked fields, and zero state mutation.
6. Switch back to isolated USER-A and confirm draft-A remains untouched.

**Never send A's CSRF token paired with B's cookie and claim "authorization blocked it"**: the request likely failed early on CSRF mismatch without reaching object ownership checks. Negative authorization tests must use **syntactically and CSRF-valid requests for the acting principal**.

## 22. Modeling Multi-Step Journeys as Finite-State Machines

One way to cut DAST confusion is treating business flows as a **finite-state machine** rather than isolated URLs.

~~~mermaid
stateDiagram-v2
    [*] --> NONE
    NONE --> CREATED: POST create (authorized)
    CREATED --> PREVIEWED: POST preview (nonce valid)
    PREVIEWED --> APPROVED: Mock approval (outside default scan)
    CREATED --> EXPIRED: Fixture TTL
    PREVIEWED --> EXPIRED: Fixture TTL
    EXPIRED --> [*]
~~~

**APPROVED is an illustrative domain-model state**, not an action permitted for automated scanning. If approval has real impact, keep it **outside default macro/active-test scope**.

### Transition Matrix

| Operation | Prior State | Token / Role | Next State | Expectation |
|---|---|---|---|---|
| `POST create` | NONE | USER-A + draft CSRF | CREATED | 201 + `draftId` |
| `GET detail` | CREATED | Owner USER-A | CREATED | 200 + nonce |
| `POST preview` | CREATED | Owner + nonce | PREVIEWED | 200/202 per contract |
| Repeat `POST preview` | PREVIEWED | Owner + consumed nonce | Unchanged | 409/403 per policy |
| `POST preview` | CREATED | USER-B targeting draft-A | CREATED | Denied, no side effects |
| `GET detail` | EXPIRED | Owner | EXPIRED | 404/410 per policy |

A macro can bring a fixture into state `CREATED` before testing preview. Yet to verify **"cannot preview twice,"** never let a macro **create a brand-new draft** between the two calls—that destroys the "same draft, same nonce" condition.

### Negative Tests Also Require Valid State

To test an **invalid nonce**:

1. Draft is in state `CREATED`.
2. USER-A session is valid.
3. Draft ID belongs to the right owner.
4. Only the nonce is deliberately invalid.

If CSRF, session, and draft ID are all broken at once, a 403/404 cannot tell you which guard fired.

## 23. Repeater: Investigating Multi-Step Requests Before Scaling Up

**Repeater** is ideal for inspecting and comparing a controlled request. Steps:

1. Use Proxy/browser or a test harness to establish **the right fixture state**.
2. Send the targeted request from **Proxy history** to Repeater.
3. Record the **original request**, identifying dynamic tokens, cookies, and IDs.
4. Enable session rules **strictly for Repeater and the required host/path**.
5. Send once; verify **Burp updated the final request** as the rule intended.
6. Verify **principal and state** before analyzing the response.
7. Change one controlled factor without simultaneously altering session, CSRF, and object.
8. Compare expected vs. observed and clean up created records.

### Example Comparison Table

| Variable | Baseline A | Negative Test B | Deliberate Change? |
|---|---|---|---|
| Principal | USER-A | USER-B | **Yes** |
| Draft ID | draft-A | draft-A | No |
| Session cookie | A's cookie | B's cookie | Required for principal |
| CSRF token | A's valid token | B's valid token | Required for session |
| Business state | CREATED | CREATED | No |
| Method/path | `POST /preview` | `POST /preview` | No |

This is an **authorization test**, not a CSRF test; the token must match session B to avoid false assurance.

## 24. Intruder: Request Budgets Must Count Macro Requests

An Intruder job may send **N targeted requests**. If a session rule executes a **macro of M requests before each target**, total traffic multiplies:

\[
R_{\text{estimated}} = N \times (1 + M) + R_{\text{preflight/validation}}
\]

This is a **minimum baseline estimate**, excluding redirects, retries, post-request macros, extra session refreshes, or extension traffic. Never treat this formula as a hard ceiling.

### Example

With 40 candidate values and a 3-request prerequisite macro per run:

- Targeted requests: **40**.
- Macro prerequisites: **40 × 3 = 120**.
- Minimum total: **160 requests**, excluding logins, redirects, or retries.

If the macro runs **POST create draft** before each target, the job creates **40 drafts** instead of one, impacting staging data, capacity, and cleanup.

### Preconditions Before Running Intruder

- Use a **small dataset, low rate, and one isolated session**; never fuzz out of scope.
- Include **macro overhead** in request and rate budgets.
- Never run concurrent USER-A/USER-B batches sharing one cookie jar.
- Confirm you are not fuzzing a **session cookie/CSRF field** that a rule silently overwrites.
- Stop on 429/5xx, latency spikes, login loops, or unexpected state.
- Count created records and clean up afterward.

**Do not use this lesson for password brute-forcing or attacking external services.** Intruder examples here apply solely to **small, harmless input sets** on authorized test systems.

## 25. Sessions Tracer: Finding Which Rule Modified a Request

Under **Settings → Sessions**, the **Sessions tracer** shows requests processed by session handling, the sequence of rules/actions run, and how the request changed at each step.

When Repeater sends a request:

~~~text
Original request:
  POST /api/v1/drafts/{id}/preview
  Cookie: sid=OLD
  X-CSRF-Token: OLD

Tracer (illustrative trace):
  Rule R-SESSION → cookie jar: SID refreshed
  Rule R-TOKEN   → macro GET detail: nonce obtained
  Set parameter/header: nonce replaced

Final request:
  Cookie: sid=NEW (USER-A)
  X-CSRF-Token: CURRENT_NONCE
~~~

This is an **illustrative trace diagram**, not a literal Burp export. Cross-check tracer changes directly against the **final HTTP request and identity response**.

### Two Problems Tracer Quickly Exposes

1. **Rule didn't fire:** tool scope, URL scope, or parameter scope didn't match.
2. **Wrong rule fired:** refreshed USER-B's session on a USER-A request, ran pre/post macros out of order, or overwrote an unintended header.

**Sessions tracer carries processing and storage overhead**; PortSwigger recommends enabling it only while troubleshooting. Never leave tracer outputs with raw tokens in CI artifacts or widely shared screenshots.

Source: [PortSwigger — Sessions settings, Sessions tracer](https://portswigger.net/burp/documentation/desktop/settings/sessions).

## 26. Multi-Step Failure Troubleshooting Table

| Symptom | Likely Cause | Verification Step | Operational Status |
|---|---|---|---|
| Test macro returns 302 to login | Wrong creds/CSRF, SSO loop, cookie not stored | Inspect redirect chain and `/me` | AUTH_FAILURE |
| Test macro gets 200 login HTML | Redirect was followed | Check final URL and Content-Type | INVALID_BASELINE |
| Repeater works, Scanner crawl gets 401 | Scanner's separate login unconfigured | Check application login / status check | INCOMPLETE_AUTH |
| Session rule never triggers | Tool/URL/parameter scope mismatch | Sessions tracer | RULE_SCOPE_MISMATCH |
| Rule runs yet Cookie stays stale | Jar missing cookie or path/domain mismatch | Cookie jar + `Set-Cookie` responses | COOKIE_JAR_MISMATCH |
| CSRF always rejected | Parameter derivation failed to pull fresh token | Test macro and live request | TOKEN_EXTRACTION_FAILURE |
| Valid token still gets 403 | Authz policy or CSRF binding | Identity, permissions, token context | NEEDS_INFORMATION |
| Draft ID stays literal `{id}` | Dynamic ID not substituted | Compare create response → target path | INVALID_FIXTURE |
| Preview returns 409 | Draft state isn't `CREATED` or nonce consumed | Read-only `GET status` probe | WORKFLOW_STATE_MISMATCH |
| Target returns 429 | Macro/Intruder exceeded rate budget | Count total requests and stop | STOP_RATE_LIMIT |
| Target returns 5xx | Bug, backend down, or overload | Redacted health/correlation logs | TARGET_ERROR |
| USER-A request shows B's data | Wrong session or authz flaw | Verify principal then triage ownership | SECURITY_REVIEW |
| Macro spawns numerous drafts | Prerequisite loop ran unexpectedly | Count records and macro executions | UNEXPECTED_SIDE_EFFECT |
| Scanner completes on public pages only | Recorded login failed to replay / no session | Crawl event logs and private route coverage | INCOMPLETE_COVERAGE |
| Finding vanishes after rule edit | Scanner scope/session changed | Diff config/version/target requests | NOT_VERIFIED_FIXED |

### Time-Saving Debug Order

1. **Right host, path, method?** Stop if out of scope.
2. **Right principal?** Verify identity before inspecting tokens.
3. **Is the session cookie/token unexpired?**
4. **Does the CSRF/nonce match both principal and action?**
5. **Are the fixture ID and state still valid?**
6. **Which session rules ran?** Open tracer and check scope and actions.
7. **Did macros emit extra requests?** Count prerequisites and post-requests.
8. **Is the response the right data type?** Never trust status 200 alone.
9. **Any unexpected side effects or out-of-scope calls?** Stop and notify owner.
10. **Triage security findings** only after confirming the request reached valid test conditions.

## 27. Measuring Coverage by Session and Workflow, Not Just URL Counts

An application may have 20 URLs, yet each URL requires multiple roles and states. A metric like **"crawled URLs = 20"** does not prove business workflows were tested.

### Suggested Coverage Units

| Layer | Unit | Example |
|---|---|---|
| **Route** | URL + method | `POST /drafts/{id}/preview` |
| **Authentication** | Route + principal | USER-A, USER-B, anonymous |
| **State** | Route + state/fixture | `CREATED`, `PREVIEWED`, `EXPIRED` |
| **Valid baseline** | Route + principal + state expecting success | USER-A previews `CREATED` draft |
| **Negative control** | Scenario expected to deny | USER-B accesses draft-A |
| **Security-tested** | Authorized security check + evidence | Scoped CSRF, BOLA, or replay check |

### Sample Summary Block

~~~text
Required workflow cases           : 12
Recorded in proxy                : 12
Valid-session requests           : 10
Correct-principal requests       : 9
Valid-state baselines            : 8
Security-tested cases            : 6
Incomplete:
  - 2 sessions expired while testing
  - 1 test sent under wrong principal
  - 1 draft fixture expired before target request
  - 2 remaining cases not yet security-tested
~~~

\[
\text{Valid-state baseline coverage} = 8/12 \approx 66.7\%
\]

\[
\text{Security-tested coverage} = 6/12 = 50\%
\]

These are **internal scenario-matrix metrics**, not native Burp statistics. A run with **0 alerts at 50% security-tested coverage** cannot certify the workflow as secure.

## 28. Protecting Credentials, Cookies, Macros, and Burp Projects

Burp history and session data can store:

- Cookies and Authorization headers.
- Test identity usernames and passwords.
- CSRF tokens, nonces, and reset links.
- Resource IDs and internal routes.
- JSON/HTML responses holding PII or source snippets.
- Hardcoded credentials inside macro items if recorded carelessly.

### Rules

1. **Never use production accounts**, nor ADMIN accounts unless required.
2. **Classify and restrict access** to Burp project/session files as sensitive artifacts.
3. Never export or share raw history containing **Cookie, Authorization, Set-Cookie, passwords, or reset tokens**.
4. For reports, **redact before saving**, keeping raw investigative artifacts only in restricted storage if policy allows.
5. For extensions, audit publisher/source, traffic-read rights, and outbound connections.
6. Never treat a macro holding stale tokens as the "source of truth" across runs.
7. Maintain **separate principals and browser profiles/sessions** for BOLA tests.
8. Cap login retries/rates to protect IdPs from repeated authentication storms.
9. Disable/limit Sessions tracer after debugging and enforce retention.
10. Afterward, revoke expired test credentials and clean up synthetic records.

**Never disable certificate validation or MFA/CSRF on live systems** to simplify automation. If automation needs support, use owner-approved staging with test identities and mocked downstream services.

## 29. From Burp Desktop to CI/CD: Never Promise Manual Macros Auto-Run in Pipelines

A session macro in **Burp Desktop** is tied to the project and desktop tool behavior. It **does not imply** a CI workflow using Burp Suite DAST or Burp Scanner automatically applies Repeater macros. Automated authenticated crawling requires **application logins / recorded login sequences** matching your edition. For complex business state, an **API test harness** can seed state and feed traffic into a controlled DAST step.

### Recommended Architecture

~~~mermaid
flowchart TD
    A["Build + deploy isolated staging"] --> B["Seed synthetic fixtures"]
    B --> C["Identity/role/session preflight"]
    C --> D{"Right principal and state?"}
    D -->|No| E["BLOCK: INCOMPLETE_AUTH/STATE"]
    D -->|Yes| F["Burp DAST/approved scanner profile"]
    F --> G["Check authenticated route + state coverage"]
    G --> H{"Required tests completed?"}
    H -->|No| E
    H -->|Yes| I["Triage alerts + compare policy"]
    I --> J["Redacted evidence + cleanup + gate"]
~~~

### Skeleton GitHub Actions Workflow Example

~~~yaml
# CONCEPTUAL SKELETON — not runnable without scripts, licensed Burp DAST
# integration, secrets, fixture setup, and scope guards.
name: workflow-dast-staging

on:
  workflow_dispatch:
  schedule:
    - cron: "31 2 * * 5"

permissions:
  contents: read

jobs:
  workflow-dast:
    runs-on: ubuntu-latest
    timeout-minutes: 45
    steps:
      - uses: actions/checkout@v4
      - name: Check scope and prepare synthetic fixture
        run: ./ci/security/prepare-workflow-fixtures.sh
      - name: Verify identity, cookies and business state
        run: ./ci/security/verify-session-and-state.sh
      - name: Run approved DAST profile
        run: ./ci/security/run-approved-dast.sh
      - name: Evaluate coverage, findings and cleanup
        if: always()
        run: ./ci/security/evaluate-and-cleanup.sh
~~~

These scripts **are not supplied** here and there is no universal native command across all Burp editions; implement using **the official integration/API/runner licensed by your organization** rather than assuming `burp scan` exists everywhere. In real CI, pin actions and runner images to reviewed versions/digests, grant least privilege, and **never expose secrets to untrusted PRs**.

**`if: always()` does not guarantee cleanup after runner crashes, cancellations, or timeouts.** Enforce data TTLs, independent reset jobs, or server-side verified cleanup.

## 30. Gates Require Two Halves: Valid Scan and Security Verdict

| Outcome | Reality | Proper Decision |
|---|---|---|
| Mandatory surface tested, zero findings | `COMPLETE_NO_FINDINGS` | PASS **within policy scope** |
| Mandatory surface tested, finding present | `COMPLETE_WITH_FINDINGS` | Triage / risk gate |
| Login sequence failed; scanner crawled anonymous only | `INCOMPLETE_AUTH` | Cannot certify private surface |
| Session macro failed; stale tokens | `INCOMPLETE_SESSION` | Fix flow and rerun |
| Wrong fixture ID; targeted requests 404 | `INCOMPLETE_WORKFLOW` | Fix/seed fixtures |
| Wrong principal due to mixed cookie jar | `INVALID_AUTHZ_TEST` | Void authz verdict; isolate sessions |
| Scanner/runner timed out | `TIMED_OUT` | Never treat 0 alerts as safe |
| Out-of-scope request or unexpected side effect | `STOPPED_FOR_SAFETY` | Halt, notify owner, investigate before retry |
| Deep scan not required by PR policy | `NOT_SCHEDULED_BY_POLICY` | Do not display as completed |

### Illustrative Evidence Summary

~~~yaml
# Team-designed schema, NOT a native Burp JSON/report format.
dast_run:
  run_id: "qa-workflow-042"
  source_revision: "example-commit-042"
  deployment_digest: "example-image-042"
  tool: "Burp Suite Professional / approved DAST edition"
  tool_version: "pinned-version"
  scanner_mode: "manual-repeater-with-session-rules"
  target: "https://staging.example.test"
  ruleset_reference: "restricted://burp/qa-session-config"
  fixtures:
    dataset: "qa-run-042"
    expected_principals: ["user-qa-a", "user-qa-b"]
    verified_principals: ["user-qa-a"]
  workflow:
    required_cases: 12
    valid_state_cases: 8
    security_tested_cases: 6
  session_checks:
    user_a: "PASS"
    user_b: "INCOMPLETE_AUTH"
  findings:
    observed: 1
    triaged: 0
  safety:
    unexpected_side_effects: false
    out_of_scope_requests: false
  gate:
    decision: "BLOCK"
    reason: "Required USER-B/session and workflow cases incomplete"
    owner: "appsec-dast"
    next_action: "Repair USER-B flow and rerun on same deployment"
~~~

**This is a hypothetical manifest**, not a built-in Burp Suite feature or format. Real reports must clearly distinguish **manual Repeater testing** from **Scanner audits**—never label a run "scanner completed" when only Repeater ran.

### Never Discard Findings from Completed Parts Because Another Part Failed

If USER-A uncovered a real issue while USER-B's login broke, report **both USER-A's finding** and **INCOMPLETE_AUTH for USER-B**. Never drop findings due to an incomplete job, and never declare USER-B clean.

## 31. Exercise 1 — Macro to Refresh a CSRF Token

### Prompt

A lab app serves a form:

~~~http
GET /app/profile/edit HTTP/1.1
Host: staging.example.test
Cookie: sid=<QA_USER_A_SESSION>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<form method="post" action="/api/v1/profile">
  <input name="displayName" value="QA User A">
  <input type="hidden" name="csrf" value="CSRF_QA_042">
</form>
~~~

Updating requires a fresh token from the form:

~~~http
POST /api/v1/profile HTTP/1.1
Host: staging.example.test
Content-Type: application/x-www-form-urlencoded
Cookie: sid=<QA_USER_A_SESSION>

displayName=QA+User+A&csrf=<FRESH_CSRF>
~~~

### Questions

1. Which request(s) should the **macro** record to fetch CSRF if you only need a fresh token before the targeted POST?
2. Where should macro parameter **csrf** be derived from?
3. To which tool and path should the session handling rule's scope be restricted?
4. If Repeater gets 403 when sending a token from an old session, is that proof authorization works?
5. When scaling the macro to 100 Intruder requests, how must extra load be calculated?
6. When testing **missing CSRF token** behavior, how must the session rule be adjusted?

### Reference Answers

**1.** Record the read-only **GET /app/profile/edit** to obtain the form/token; do not include the update POST inside the macro, because the POST is the **targeted request** and updates profile state. Even in a lab, mutating calls require fixtures and resets.

**2.** Configure **derive from prior response** for form field **csrf**, or custom extraction at the exact location. The token must belong to the **current session / USER-A**.

**3.** Initially restrict to **Repeater** + staging host + **POST /api/v1/profile** carrying `csrf`, not all URLs or tools. Only consider Intruder after proving it works properly.

**4.** No. A 403 may stem purely from **CSRF mismatch**, never touching authorization. Authorization checks require a valid CSRF token for the acting principal.

**5.** If a 1-request GET macro runs before every request, at minimum **100 macro GETs + 100 targeted POSTs** execute, excluding session probes or redirects. Because POST mutates the profile, ensure harmless inputs and cleanup.

**6.** Disable or exclude the **auto-insert CSRF rule** for the intentionally tokenless request. Leaving the rule silently injecting tokens invalidates the negative CSRF test.

## 32. Exercise 2 — Misdiagnosing State in a Multi-Step Journey

### Prompt

A tester executes:

~~~text
1. Login USER-A                   -> 200 identity USER-A
2. POST /api/v1/drafts            -> 201 {"id":"draft-17","state":"CREATED"}
3. GET /api/v1/drafts/draft-17    -> 200, previewNonce="N1"
4. POST /drafts/draft-17/preview  -> 200, state="PREVIEWED"
5. POST /drafts/draft-17/preview  -> 409
~~~

The tester concludes: **"The endpoint has a session management bug because the second call returned 409."**

### Questions

1. Could the 409 in step 5 be valid expected behavior?
2. Which variables must stay constant to test **replay protection** properly?
3. How would a prerequisite macro creating a new draft before step 5 break the test?
4. If the goal is merely measuring session expiry, do you need to replay POST preview?
5. When should you log a security finding vs. expected business denial?

### Reference Answers

**1.** Yes. If policy permits previewing only from state **CREATED**, a second attempt in **PREVIEWED** is validly rejected.

**2.** Keep the same **draft ID, USER-A, valid session**, business state, and nonce per the scenario under test; never change two variables at once and attribute a single cause.

**3.** It might create **draft-18** in state `CREATED`, so the second request is no longer a replay against the same draft, rendering the test invalid.

**4.** No. Use an owner-approved **read-only identity GET** before and after the timeout window to check sessions and cookie rotation without side effects.

**5.** Log a finding only with **evidence violating security/business policy**—such as a replay causing prohibited side effects—never from a bare 409 status.

## 33. Exercise 3 — Session Rules Failing to Log Scanner In as Expected

### Prompt

A tester configures:

~~~text
Desktop:
  - Session rule for Repeater:
      Check session valid → if invalid, run login macro.
  - Repeater private API: 200 JSON authenticated.

Scanner:
  - Crawl-driven scan with no application login.
  - Private API requests: 302 to /login or 401.
  - Public endpoints: scanned.
  - Result dashboard: "0 high-risk findings".
~~~

### Questions

1. Why did Repeater succeed while Scanner failed to authenticate?
2. What should be configured so Scanner performs an authenticated crawl?
3. If the app uses multi-step SSO, should you pick simple username/password or recorded login?
4. What proves Scanner **actually logged in**, beyond merely having a script?
5. What should the gate output if private routes are mandatory?

### Reference Answers

**1.** Because **session handling rules during crawl-driven Scanner runs** are not applied like in Repeater, aside from specific documented exceptions. Scanner manages sessions via its own crawl logic.

**2.** Configure **application logins** for Scanner, verifying principal/scope and status checks, and confirm edition/version support.

**3.** **Recorded login sequence** handles complex browser logins/SSO within supported limits, recorded via Login Recorder and verified via replay; simple credentials fit simple forms, though PortSwigger recommends recorded logins whenever possible.

**4.** Concrete evidence of **identity responses**, authenticated route coverage, login/status-check event logs, or passing pre-scan checks—not merely seeing the login URL in History.

**5.** **INCOMPLETE_AUTH / INCOMPLETE_COVERAGE**; never declare private APIs secure when Scanner touched only public pages.

## 34. Exercise 4 — Calculating Request Budgets and Spotting Wrong Principals

### Prompt

A team has a maximum budget of **250 HTTP requests** against staging in one test session. They configure Intruder with **50 targeted requests** and a **3-request pre-request macro**; additionally, every 10 targeted requests, Burp runs one **identity verification request**.

Mid-run, a JSON response shows:

~~~json
{
  "principal": "user-qa-b",
  "tenant": "tenant-qa-b",
  "status": "authenticated"
}
~~~

Meanwhile the test case is labeled **USER-A**.

### Questions

1. Estimate the minimum request count under these parameters.
2. Is staying under the 250 budget guaranteed?
3. Are USER-A's results valid when principal B appears?
4. Why is adding more rules without verifying session isolation dangerous?
5. What is the proper next step?

### Reference Answers

**1.** **50** targeted requests + **50 × 3 = 150** macro requests + **5** verification requests (one per 10 targets) = **205 requests** under this hypothetical model.

**2.** **Not guaranteed**, because redirects, login retries, post-request macros, proxy interactions, and auxiliary calls can add requests. Enforce live caps and halt before exceeding budget.

**3.** No. Expected principal USER-A vs. observed USER-B means **INVALID_AUTHZ_TEST/WRONG_PRINCIPAL**; discard results for USER-A conclusions.

**4.** Shared cookie jars or mis-scoped rules can silently overwrite session A with B before every request, masking authorization bugs and making results irreproducible.

**5.** Halt the batch, inspect **Sessions tracer**, cookie jar, rule scope, account session isolation, and identity checks; fix configuration, reset fixtures, and re-run within budget.

## 35. Common Pitfalls When Configuring Sessions and Macros

| Pitfall | Consequence | Fix |
|---|---|---|
| Treating session cookies as all of authentication | Misses bearer/localStorage/CSRF | Map actual token types and lifecycles |
| Scoping a session rule to **All URLs** | Leaks cookies/headers out of scope | Restrict host/path/tool/parameter |
| Sharing one cookie jar across USER-A and USER-B | Wrong principal in BOLA tests | Isolate sessions and verify identity |
| Recording real passwords into macros | Leaks credentials via projects/history | Test accounts, secret stores, access control |
| Including DELETE/checkout in a macro | Unintended side effects on test/retry | Remove or mock in lab |
| Skipping Test macro after edits | Broken token/ID extraction | Run Test macro and check every step |
| Hardcoding a captured CSRF token | Token expires or mismatches session | Derive from prior response |
| Using a loose regex to grab any string as CSRF | Extracts wrong token | Use custom parameter location and verify |
| Checking only HTTP 200 | Could be HTML login page | Check Content-Type/body/identity |
| Checking only 302 on login | Could be redirect to login-error | Use `GET /me` or validation probe |
| Using current **POST** to check session validity | Risks firing operation prematurely/twice | Use read-only GET validity macro |
| Testing CSRF while a rule auto-injects valid tokens | Turns negative test into positive | Disable/narrow rule scope during test |
| Testing authz with another user's CSRF token | Fails on CSRF before reaching authz | Use valid CSRF for the acting principal |
| Macro creates a new record during replay tests | Breaks identical business state | Keep fixture/state fixed |
| Using post-request macro without noting returned response | Confuses final status with target response | Log response origin and raw chain |
| Running Scanner crawl without application login | Anonymous coverage only | Recorded login + auth preflight |
| Assuming Repeater macros drive Scanner crawling | Private paths go unscanned | Understand Scanner exceptions and modes |
| Assuming an uploaded recorded login means auth worked | Script may fail on replay | Check identity/status and event logs |
| Running 50 Intruder requests without counting macro load | Exceeds budget, spawns junk records | Budget total traffic and clean up |
| Leaving Sessions tracer permanently enabled | Overhead and sensitive logs | Enable only for debug; cap retention |
| Auto-retrying POST after lost response | Duplicate side effects | Check state/idempotency first |
| Equating zero DAST findings with secure app | Coverage may be incomplete | Report valid-state/security-tested coverage |
| Treating a CodeQL path as a runtime trace | Confuses evidence types | Pair source evidence with observed HTTP |
| Exporting raw Burp projects in CI | Exposes tokens/cookies/PII | Redact, enforce RBAC, and set retention |

## 36. Checklist Before Trusting Multi-Step Test Results

**Scope and Data**

- [ ] Authorized for hosts, paths, roles, methods, and time window.
- [ ] Isolated staging with synthetic fixtures; no real user data.
- [ ] Request/RPS/concurrency budgets and emergency stop triggers defined.
- [ ] Steps classified into read-only, state-creating, confirm, and destructive.
- [ ] Correct test users selected; sessions isolated per role/tenant.
- [ ] Seed/reset/cleanup, retry limits, and side-effect checks in place.

**Sessions and Macros**

- [ ] Exact session mechanism known (cookie, header, browser storage, or hybrid).
- [ ] Cookie jar properly scoped; users never mixed.
- [ ] Session handling rules explicitly scoped by **tool + URL + parameter**.
- [ ] Action order and session validity probes sound; avoid using POST to check sessions.
- [ ] Macros include exact HTTP requests from Proxy history in sequence.
- [ ] Dynamic tokens/nonces derived from prior responses, never hardcoded.
- [ ] **Test macro** executed and every request/response, parameter, and cookie verified.
- [ ] No login recursion, infinite loops, or unintended state creation.
- [ ] For post-request macros, clear which response the tool displays.
- [ ] Sessions tracer used for debugging and turned off afterward.

**Identity and State**

- [ ] Validity indicator proves exact principal/tenant, not HTTP 200 alone.
- [ ] CSRF token valid for the acting session and operation.
- [ ] Draft/object IDs belong to current fixtures, never stale or production IDs.
- [ ] Business state prior to targeted request matches contract.
- [ ] Negative authorization tests not rejected early by bad CSRF/schema.
- [ ] One-time tokens/nonces and replay rules tested independently.
- [ ] Wrong principal, expired session, and unexpected side effects halt the batch.

**Scanner and CI/CD**

- [ ] Edition and mode identified: Repeater/Intruder vs. crawl-driven Scanner.
- [ ] Session macros never assumed to apply automatically to Scanner crawling.
- [ ] Authenticated Scanner uses application login / recorded login and status checks.
- [ ] Evidence proves private routes were accessed as the intended user.
- [ ] "0 findings" when auth, fixtures, or workflows failed never marked PASS.
- [ ] Tool/version, source revision, deploy digest, run ID, and role/state coverage recorded.
- [ ] Reports/HTTP traffic redacted and stored under RBAC/retention policies.
- [ ] CI runners/test scripts hold no privileged secrets on untrusted PRs.
- [ ] Owners assigned for findings, blockers, exceptions, and retest plans.

## Key Takeaways

**Session configuration in Burp Suite is valuable only insofar as it preserves the exact security and business state of the request under test.** Session handling rules combine **scope + actions** to update cookies/parameters, check validity, and invoke macros; **macros** replay request chains to refresh tokens or prepare state; **post-request macros** help observe downstream effects. Yet **a valid session does not prove authorization**, **a valid CSRF token does not prove object ownership**, and **a journey running once does not guarantee safe automation**. Crucially, **Burp Scanner manages sessions differently during crawling**—configure **application login / recorded login sequences** rather than assuming Repeater macros carry over. Always use **authorized staging, synthetic fixtures, isolated principals, request budgets, and expected–observed assertions**, reporting **INCOMPLETE_AUTH/WORKFLOW/COVERAGE** whenever preconditions fail. Pair **Semgrep/CodeQL** for source reasoning with **Burp/ZAP** for runtime observation, and verify fixes on the exact revision/deployment before passing CI/CD gates.

## References

Consult the official PortSwigger pages below to verify **version, edition, and current behavior**:

- [Sessions settings](https://portswigger.net/burp/documentation/desktop/settings/sessions): cookie jar, macros, session rules, tracer, and Scanner exceptions.
- [Session handling rule editor](https://portswigger.net/burp/documentation/desktop/settings/sessions/session-handling-rules): Scope, Actions, check validity, and post-request macros.
- [Macro editor](https://portswigger.net/burp/documentation/desktop/settings/sessions/macros): recording, configuring items, deriving from prior responses, and Test macro.
- [Authenticated scanning](https://portswigger.net/burp/documentation/scanner/authenticated-scanning): application logins and Scanner.
- [Recorded login sequences](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-sequences): multi-step logins, SSO, and browser support.
- [Best practice for recording login sequences](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-best-practice): scope, status checker, MFA, and limits.
- [Configuring application logins](https://portswigger.net/burp/documentation/desktop/running-scans/configuring-app-logins): login mechanics for crawl-driven scans and modes.

**All hostnames, accounts, cookies, IDs, requests/responses, and figures in this lesson are synthetic examples.** Never apply them directly to systems outside approved scope; never alter privileges, send emails, process financial transactions, or mutate production data to test macros.
