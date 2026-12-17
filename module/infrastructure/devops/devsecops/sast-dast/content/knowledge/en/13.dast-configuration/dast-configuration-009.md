# Maintaining Required State for Multi-Step Workflows

## 1. Why Must DAST Understand Application State?

A **DAST (Dynamic Application Security Testing)** scanner sends requests and inspects responses to spot potentially unsafe behavior. For a simple endpoint like **GET /products/{id}**, one valid request may suffice to observe initial behavior. Many applications, however, rely on **multi-step workflows**: login → select resource → enter details → review → commit. Each step creates or validates **cookies, tokens, workflow identifiers, draft version numbers, authorization checks, and business state**.

If a scanner replays the final request without reproducing earlier steps, it may receive **400, 401, 403, 404, 409, a login redirect**, or a generic error page. Those responses **do not prove a vulnerability**, and they can cause the scanner to **miss** bugs that surface only when the workflow executes properly.

Within the **DEVSECOPS_SAST_DAST** module, **SAST** via **Semgrep/CodeQL** inspects source code, session controls, trust boundaries, and sensitive operations; **DAST** via **OWASP ZAP** and test clients verifies runtime paths. This lesson belongs to the **DAST Configuration** chapter and explains how to **maintain exact required state** for meaningful testing without stripping or bypassing protections the application ought to enforce.

After completing this lesson, you will be able to:

1. Distinguish **authentication state**, **HTTP session/transport state**, and **workflow business state**.
2. Identify values that must be **created fresh, persisted, extracted, or rotated after each step**: cookies, CSRF tokens, workflow IDs, nonces, state values, ETags/versions, and idempotency keys.
3. Map out a **state machine** and request/response matrix for multi-step flows before scanning.
4. Design a **test harness** maintaining sessions, cookies, dynamic tokens, transition preconditions, and fixtures.
5. Configure ZAP to capture/verify sessions and request sequences without unintentionally triggering side-effecting requests.
6. Separate genuine flow-control bugs from **false positives caused by lost scanner state**, assess coverage, and automate in CI/CD.

**Safety preconditions:** all examples use **isolated lab/staging**, test users, synthetic data, and fake adapters for payments, email, and webhooks. Never run real workflows on production or hit endpoints causing side effects outside approved scope.

## 2. Three State Layers to Separate

| Layer | Question | Examples | Common scanning fallacy |
| --- | --- | --- | --- |
| **Authentication state** | Which identity and auth level does the request carry? | Anonymous, logged-in, MFA pending/complete, expired session | Receiving 200 on the login page and thinking authenticated APIs are being scanned |
| **HTTP session/transport state** | Do requests share a valid client session and tokens? | Session cookie, CSRF token, Authorization header, redirects, refresh token | Reusing an old token across steps, getting 403, and assuming a defect |
| **Workflow business state** | Was the object created, transitioned, or finalized? | Draft ID, steps PROFILE, REVIEW, COMPLETED, draft version | Submitting the confirm step before creating a draft or filling required fields |

These three layers interact yet **do not substitute for one another**:

- Holding a **valid cookie** does not guarantee the user may act on the target **workflowId**.
- Holding a **valid draft ID** does not mean the draft is at the right step, version, or unexpired.
- Holding a **valid CSRF token** does not replace object-level authorization.
- Holding an **MFA-authenticated session** does not automatically satisfy **step-up** policies on sensitive actions.
- Receiving **HTTP 200** does not prove business workflow state transitioned as intended.

### 2.1. Example registration test flow

~~~text
GET  /lab/wizard/info                    (read requirements)
POST /lab/wizard/start                   (create synthetic draft)
POST /lab/wizard/{draftId}/details       (update data)
POST /lab/wizard/{draftId}/review        (move to REVIEW)
GET  /lab/wizard/{draftId}/summary       (view summary)
POST /lab/wizard/{draftId}/commit-mock   (fake adapter only; excluded from crawlers)
~~~

These endpoints represent a **hypothetical contract** for lab practice, not URLs present in this repository. Sending POST to create a draft **mutates lab state**. Run only with permission and a known fixture-reset mechanism.

## 3. Modeling the Flow as a State Machine

Before configuring scanners, define **states and transition rules**. A simple state diagram:

~~~mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> Authenticated: Valid test login
    Authenticated --> Draft: Create synthetic draft
    Draft --> Details: Fill valid data
    Details --> Review: Request review
    Review --> Details: Edit again
    Review --> Completed: Commit via approved fake adapter only
    Draft --> Expired: TTL
    Details --> Expired: TTL
    Review --> Expired: TTL
    Authenticated --> Anonymous: Logout / revoke
    Completed --> [*]
~~~

Not every system uses these exact states. What matters is **modeling the actual system under test**, never forcing a generic diagram and guessing outcomes.

### 3.1. Each transition has its own contract

| Transition | Precondition | Valid input | Outcome / side effect | What to observe |
| --- | --- | --- | --- | --- |
| Start | Authenticated test user | Workflow type, default params | Creates new draft and ID | ID, owner, status, version, token |
| Draft → Details | Draft owned by user, unexpired | Body, token, current version | Updates fixture | New response version, saved data |
| Details → Review | Required fields valid | May need CSRF/step token | Locks or normalizes content | `status=REVIEW` and summary |
| Review → Details | Policy allows editing | Valid transition request | Clears prior confirmation if any | Updated version/step token |
| Review → Completed | Permitted and confirmed | Valid token/idempotency key | **May cause side effects** | Fake/sandbox only; unique evidence |
| Any → Expired | TTL or revocation policy | No request required | Draft no longer editable | Stale requests rejected properly |

**State transitions are part of business security.** If an endpoint allows jumping directly from **Draft** to **Completed** bypassing required review, that may be a workflow flaw. Never conclude a flaw just because a server accepts an unusual request: verify **actual state, permissions, rules, and side effects**.

### 3.2. Invariants to verify

An **invariant** must hold across all steps:

1. Every draft has a server-assigned **owner/tenant**.
2. Callers must hold authorization for that exact **draft ID** and operation.
3. Required data must be validated before entering REVIEW.
4. Updates must honor **version/ETag** checks if optimistic locking is used.
5. **Confirmation or step tokens** remain valid only for their intended purpose and lifecycle.
6. Completed steps must not produce **duplicate side effects** on retry unless explicitly permitted.
7. Expired/revoked sessions or workflows must result in policy-compliant denials.
8. User A's data must never appear inside user B's workflow.

DAST delivers value when verifying **these invariants across valid request chains**; firing an isolated request at the final endpoint rarely suffices.

## 4. Inventorying Values That Change at Each Step

| Value type | Common source | Lifecycle & handling | Credential? |
| --- | --- | --- | --- |
| **Session cookie** | `Set-Cookie` after login | Send per domain/path; invalidated on expiry/logout | Usually sensitive credential |
| **Bearer access token** | Test token endpoint/IdP | Match audience/scope/TTL; store in secret store | Yes |
| **CSRF token** | HTML form, bootstrap API, response/cookie per design | Fetch per session or request; never assume infinite reuse | Potentially sensitive |
| **workflowId/draftId** | Workflow creation response | Keep bound to that draft's steps; never swap IDs to bypass authz | Not inherently secret, may be sensitive |
| **Step token/nonce** | Prior step response | Often single-use, bound to step and session | Usually needs protection |
| **OIDC state/nonce** | Authorization request flow | Binds login to callback against mixups; do not misuse as workflow state | Contextually sensitive |
| **ETag/version/revision** | GET/update response | Sent as update precondition; changes when data updates | Usually not a credential |
| **Idempotency-Key** | Controlled client/harness generation | Fixed across retries of one operation per policy; fresh per new operation | May require restricted handling |
| **Correlation ID** | Test harness/gateway | Correlates logs/reports; keep secrets out | Must not contain secrets |
| **Temporary upload ref** | Fixture upload response | Tied to synthetic file and TTL | May grant temporary access |
| **Cursor/job ID** | Paginated API or background job | Use strictly within valid flow and permissions | Potentially sensitive |

**Not every token named “state” serves the same purpose.** OIDC `state` binds login requests to callbacks; CSRF tokens guard mutations against cross-site forgery; workflow IDs identify drafts; ETags guard concurrent updates. Tools must never swap or reuse these interchangeably.

### 4.1. Labeling variable operations

When designing a test harness, classify each variable:

- **Create:** freshly created by test server/client per workflow, e.g., **draftId** or correlation ID.
- **Extract:** parsed from a valid prior response, e.g., **csrfToken** or **version**.
- **Persist:** retained across multiple steps, e.g., **session cookie**.
- **Refresh/rotate:** updated upon login, transitions, or new cookies.
- **Invalidate:** barred after logout, expiry, commit, or step completion.
- **Scope:** bound to the right user, tenant, draft, operation, and environment.

**Common mistake:** capturing one draftId, cookie, and CSRF token in a HAR file and replaying it repeatedly in CI. Captured values can **expire, be consumed, belong to another account, or have transitioned state**. Scan results then fail to represent a live new workflow.

## 5. Preparing Test Accounts, Sessions, and MFA/SSO

For authenticated apps, workflows start from a **valid identity state**, not merely attaching an `Authorization` header.

| State | How to verify in lab | When it fails |
| --- | --- | --- |
| Anonymous | User-only endpoints reject per policy | Do not report as authenticated scan |
| Logging in / SSO redirect | Browser executes approved flow | Never active-scan out-of-scope IdP hosts |
| MFA pending | MFA-gated endpoints deny access | Do not treat password-only login as full session |
| Authenticated | `/me` or fixture endpoint confirms exact ID/role/tenant | Halt and re-authenticate cleanly |
| Session expired/revoked | Requests rejected without data leaks | Never continue scanning with stale cookies |
| Wrong tenant/role | Response mismatches expected account | Separate reports, investigate session mixup |

**Sessions may rely on cookies, tokens, or framework mechanisms.** In ZAP, configure **Contexts, authentication, session management, Users, and login-state indicators** according to features supported in your version. If MFA cannot be automated, an agreed browser/manual pre-authenticated test session may be used, explicitly noting **MFA flows were not tested by session-replay jobs**.

### 5.1. Do not confuse application sessions with workflow state

After login, one session can span multiple drafts:

~~~text
User A's Session S
  ├── draft D1: state DETAILS, version 2
  ├── draft D2: state REVIEW, version 4
  └── draft D3: state EXPIRED
~~~

All three may share one cookie; sending the valid cookie does not make a request to D3 valid. Conversely, an app might let drafts outlive login sessions; this relationship follows business policy, not field naming assumptions.

### 5.2. Avoid sharing sessions across concurrent jobs

- Never run multiple workers on the **same account/draft** if the app rotates sessions, uses single-use step tokens, or locks drafts.
- Provision **dedicated fixtures and accounts per job**, or serialize execution.
- Attach a scan ID to trace queries and side effects back to each job.
- On session expiry, spin up a fresh workflow per procedure rather than mixing pre- and post-login data across identities.
- Never use production sessions or real user tokens.

## 6. CSRF Tokens, Hidden Fields, and Form Conditions

A traditional form workflow may respond with:

~~~html
<form method="post" action="/lab/wizard/draft-101/details">
  <input type="hidden" name="_csrf" value="TEST_TOKEN_FROM_SERVER">
  <input type="hidden" name="revision" value="2">
  <input type="text" name="nickname" value="Lab User">
  <button type="submit">Continue</button>
</form>
~~~

**This HTML is illustrative, not a real valid token.** To advance the flow, a test client must:

1. **GET the form page** within the active test session.
2. Parse HTML/DOM reliably to extract **_csrf**, **revision**, and required fields.
3. POST to the exact endpoint with the same cookie/session and form values.
4. Inspect the result to see if **revision/token rotated**.
5. On 403, compare against app baselines instead of assuming CSRF broke; the token may have expired or the session mismatched.

Avoid broad regexes across raw HTML when pages contain multiple forms or repeated field names; you may extract a token belonging to another operation. In SPAs/JSON APIs, tokens often live in **meta tags, bootstrap payloads, headers, or framework cookies** rather than hidden inputs.

### 6.1. Never disable controls to make workflows “pass”

Unacceptable shortcuts:

- Turning off CSRF in staging without noting divergence from production.
- Using an admin session to skip review steps.
- Hardcoding a single-run step token.
- Stripping version/ETag checks because scanners hit 409s.
- Using real user accounts to bypass synthetic-data limits.

The real goal is **executing valid flows under test conditions**, then verifying controls hold at every transition.

## 7. Chained Parameters Between Requests

Workflows have **data dependencies**: response A supplies values needed by request B. For example:

~~~mermaid
flowchart LR
    A["POST /start"] -->|draftId, csrf, version=1| B["POST /details"]
    B -->|version=2, status=DETAILS| C["POST /review"]
    C -->|status=REVIEW, new stepToken| D["GET /summary"]
    D --> E["Stop at preview in read-safe scan"]
    E -.->|Only with dedicated fake scope| F["POST /commit-mock"]
~~~

For every arrow, answer:

- **Where is the value extracted?** Header, JSON body, cookie, HTML form, or redirect `Location`?
- **How long is it kept?** Next request only, full session, or until completion?
- **Who is it bound to?** User/tenant/draft/specific tab/browser?
- **What if missing/wrong?** Does the API return 400/401/403/409 or spawn a new draft?
- **Does it change on retry?** Reuse idempotency key or generate fresh?
- **If the prior step fails?** Must the subsequent step abort?

Never store requests as isolated static files; model **data and state dependencies** between them.

### 7.1. Illustrative JSON response

~~~json
{
  "draftId": "draft-lab-101",
  "status": "DRAFT",
  "version": 1,
  "csrfToken": "<test-generated-token>"
}
~~~

As tests advance, **draftId** may stay fixed while **version** increments. Another system might rotate **stepToken** instead of version, requiring the harness to extract the updated field. Never assume every application uses identical extraction logic.

### 7.2. Values can appear in many response locations

| Source | Example | Usage |
| --- | --- | --- |
| JSON body | `draftId`, `version` | Parse per schema; check types and presence |
| Response header | `ETag`, `Location` | Extract required header and pass to next request |
| `Set-Cookie` | Session rotation | Let cookie jar enforce domain/path/scope |
| HTML hidden field | CSRF/step token | Parse exact form and field |
| Redirect URL | Return path, transaction ref | Validate allowed host/path before following redirects |
| WebSocket message | `subscriptionId`, event cursor | Maintain connection state and message types |
| Async job API | `jobId`, status URL | Poll within bounded quota and timeouts |

**`Location` URLs are not automatically safe to follow.** With SSO or webhooks, redirects can target out-of-scope IdP/partner hosts. Test harnesses must verify allowlists at every redirect hop and never leak `Authorization`/cookies to unrelated hosts.

## 8. DAST with OWASP ZAP: Preserving and Reproducing Workflows

ZAP captures **HTTP history**, analyzes requests/responses, and provides **Contexts, session management, authentication, and scripts/add-ons** depending on version. Still, do not assume ZAP natively understands arbitrary **workflow state** or automatically chains dynamic tokens.

### 8.1. Start with a valid proxied workflow

1. Confirm **lab/staging**, host, accounts, scope, and side-effecting operations.
2. Browse with a test browser through ZAP proxy—never a production-logged-in profile.
3. Complete approved login/MFA and verify the identity/role endpoint.
4. Walk through **one fresh workflow fixture** in standard order, stopping before sensitive mutations unless separately scoped.
5. In ZAP **HTTP history**, inspect methods, URLs, cookie scopes, request/response bodies, and returned tokens/versions.
6. Document **parameter structures and dependencies** in your transition map; redact tokens in reports.
7. Tag read-only requests, fixture-creating requests, and requests barred from automatic replay.
8. Build a repeatable sequence targeting **fresh workflow fixtures** rather than replaying captured IDs.

Only once requests succeed in valid states should you probe security properties on that step. A finding triggered after a stale-version **409 Conflict** may hit error-handling code rather than core business logic.

### 8.2. Supporting capabilities and limits

| Capability in ZAP or test harness | Useful for | Does NOT automatically solve |
| --- | --- | --- |
| **HTTP history / Sites tree** | Reviewing sent requests and HTTP statuses | Linking dynamic variables across steps |
| **Context + authentication + Users** | Constraining scope and maintaining login sessions | Modeling `draftId`/version/step tokens |
| **Manual browser exploration** | Recording real UI/SSO/MFA flows | Guaranteeing automated replay |
| **Controlled request editor / resend** | Inspecting single requests/responses in lab | Reused tokens/IDs may be expired or consumed |
| **Scripts / HTTP sender hooks (if supported)** | Injecting validly extracted values into requests | Requires coding/testing and clear scope bounds |
| **Sequence-related add-ons or extensions** | Organizing sequence tests per version/features | Replacing state-machine understanding and side-effect policy |
| **AJAX/browser-based exploration** | Preserving JS/cookies and some UI state | Can trigger side effects and miss unrendered APIs |
| **API client / integration tests** | Explicitly coding step dependencies and assertions | Automatically discovering unknown surfaces |

**ZAP feature and command names vary by version/add-on.** Before relying on scripts, sequence scanners, or authentication hooks in CI, check docs for your exact version, test in a lab, and inspect real logs.

### 8.3. Common error when resending requests

Suppose history contains:

~~~http
POST /lab/wizard/draft-lab-101/review HTTP/1.1
Host: 127.0.0.1:8000
Cookie: lab_session=<redacted>
X-CSRF-Token: <token-from-previous-step>
If-Match: "2"
Content-Type: application/json

{"confirmPreview":true}
~~~

Once the workflow enters **REVIEW**, replaying `If-Match: "2"` returns **409**, or a single-use token gets rejected. That is likely **expected enforcement**. To test protection properly, create a **new draft**, advance it to the target state, and compare against control cases.

### 8.4. Keeping authentication does not waive authorization

If user A creates **draft A** and user B holds a valid session, user B must still be denied access to draft A unless policy permits. Maintaining session B only proves **B is authenticated**, not **B is authorized**. Cross-user/cross-tenant tests require separate fixtures and never real customer data.

## 9. Writing a Test Harness for a Lab Workflow

The snippet below targets a **hypothetical API on `127.0.0.1`** with **test accounts, resettable fixtures, and zero external service calls**. It creates a draft, updates it, transitions to REVIEW, and **stops before commit**. Run only if you own the matching lab server; never swap URLs to out-of-scope APIs.

### 9.1. Hypothetical lab contract

~~~text
POST /lab/wizard/start
  -> 201 {"draftId":"...","version":1,"csrfToken":"...","status":"DRAFT"}

POST /lab/wizard/{id}/details
  Headers: X-CSRF-Token, If-Match
  Body: {"nickname":"Lab User","locale":"vi"}
  -> 200 {"version":2,"csrfToken":"...","status":"DETAILS"}

POST /lab/wizard/{id}/review
  Headers: X-CSRF-Token, If-Match
  Body: {"confirmPreview":true}
  -> 200 {"version":3,"status":"REVIEW"}

GET /lab/wizard/{id}/summary
  -> 200 {"draftId":"...","status":"REVIEW","owner":"lab-user-a"}
~~~

This is **not a standard API schema**. Passing version integers via `If-Match` is a hypothetical convention defined for this lab; real systems may format ETags differently. Adapt harnesses to the target API contract.

### 9.2. Python `requests.Session` example

~~~python
import os
import requests

# Run only with a local lab server and explicit testing authorization.
BASE_URL = "http://127.0.0.1:8000"
TOKEN = os.environ["LAB_USER_A_ACCESS_TOKEN"]

session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/json",
})

def require(response, expected):
    response.raise_for_status()
    if response.status_code != expected:
        raise AssertionError(
            f"Expected {expected}, got {response.status_code}"
        )
    return response.json()

def step_headers(csrf_token, version):
    return {
        "X-CSRF-Token": csrf_token,
        "If-Match": str(version),  # Lab-specific contract
    }

def run_preview_only():
    # Mutates lab fixtures; NEVER use against production.
    started = require(
        session.post(f"{BASE_URL}/lab/wizard/start", timeout=5),
        201,
    )
    draft_id = started["draftId"]
    version = started["version"]
    csrf_token = started["csrfToken"]
    assert started["status"] == "DRAFT"

    updated = require(
        session.post(
            f"{BASE_URL}/lab/wizard/{draft_id}/details",
            headers=step_headers(csrf_token, version),
            json={"nickname": "Lab User", "locale": "vi"},
            timeout=5,
        ),
        200,
    )
    assert updated["status"] == "DETAILS"
    version = updated["version"]
    csrf_token = updated["csrfToken"]  # Never reuse stale token

    reviewed = require(
        session.post(
            f"{BASE_URL}/lab/wizard/{draft_id}/review",
            headers=step_headers(csrf_token, version),
            json={"confirmPreview": True},
            timeout=5,
        ),
        200,
    )
    assert reviewed["status"] == "REVIEW"

    summary = require(
        session.get(
            f"{BASE_URL}/lab/wizard/{draft_id}/summary",
            timeout=5,
        ),
        200,
    )
    assert summary["draftId"] == draft_id
    assert summary["status"] == "REVIEW"
    assert summary["owner"] == "lab-user-a"
    # Intentionally DO NOT call /commit-mock or real endpoints.
    return {"draft_id": draft_id, "status": "REVIEW"}

if __name__ == "__main__":
    result = run_preview_only()
    print("Lab workflow preview OK:", result["status"])
~~~

**Limitations of this example:**

- Code requires `requests` and a lab server implementing those exact endpoints. This is **instructional reference**, not a script verified against a live environment here.
- `requests.Session` handles cookie persistence across calls, yet does not automatically manage **MFA, OIDC/SAML logins, CSRF rotation, draft versions, or step transitions**. Code must handle each explicitly.
- The **test Authorization token** comes from an environment variable issued by the lab; never log it. Real setups use secret stores, short TTLs, and post-test revocation.
- **start/details/review** mutate fixtures and require post-test reset/cleanup. “Preview-only” is not strictly read-only.
- Never use hypothetical variables or paths to **bypass** real policies; ordering and checks must follow the app.
- Add **`try/finally`** or dedicated fixture teardown to reset drafts even when assertions fail.

### 9.3. Why this example helps DAST

A sound harness captures **dynamic values from valid responses** rather than hardcoding draft IDs or CSRF tokens. It asserts **status transitions** and **ownership** before advancing. Proxying such runs through ZAP in a lab captures a **valid baseline sequence** for comparison against scanner-generated traffic.

## 10. Negative Testing for State Machines

Once a **happy path** works, design **negative cases** on separate fixtures:

| Case | Test condition | Expected per contract | Meaning |
| --- | --- | --- | --- |
| N1 | Call REVIEW on a brand-new draft without DETAILS | Rejected without completing workflow | Prevents skipping required steps |
| N2 | Send stale version after an update | Rejects conflicting update | Version/concurrency control |
| N3 | Missing or wrong CSRF token when policy requires | Rejects state mutation | CSRF enforcement |
| N4 | User B acts on User A's draft | Rejected without leaking A's data | Object-level authorization |
| N5 | Use an expired draft | Rejected or prompts recreation | TTL/business state enforcement |
| N6 | Replay an already-committed operation in sandbox | No duplicate side effects per policy | Idempotency/replay protection |
| N7 | Send request with expired session | Rejected/requires re-auth | Authentication continuity |
| N8 | Use another draft's step token | Rejected per binding rules | Token scoping and cross-flow protection |

Expectations represent **intended policies to confirm with the owner**; do not assume every app returns 403 for N3 or 409 for N2. APIs may return 400, 401, 403, 404, 409, 422, or domain-specific errors—inspect **response bodies, persisted state, and side effects**.

### 10.1. Separating security failures from test setup failures

A `403` response could mean:

- Invalid or session-mismatched CSRF token.
- User lacks permission on the draft.
- MFA/step-up incomplete.
- Operation forbidden by business policy.
- Blocked by WAF/gateway rule.
- Expired session.

Record **pre-request state, account, token source, and expected behavior**. Never label a result “CSRF protected” based solely on `403` if the user had actually logged out.

### 10.2. Check side effects after errors/timeouts

An HTTP error or client timeout **does not prove zero side effects occurred**. The backend may have enqueued an email or persisted a draft right before failing to respond. For async flows, inspect **fake queues, fixture databases, correlation-ID logs, and job statuses** within an appropriate window rather than trusting HTTP status alone.

## 11. Single-Use Tokens, Retries, and Idempotency

### 11.1. A replayed request may behave differently from a new one

Sending idempotency key **K1** once succeeds; re-sending **K1** with an **unchanged** payload may cause APIs to return the cached response without re-executing. A brand-new operation needs a fresh key. Reusing a key with a *different* payload may trigger rejection or conflict.

Exact semantics depend on API design; **`Idempotency-Key` has no single universal security behavior across all apps**. Test harnesses must verify the contract, permissions, key TTL, and **user/tenant/operation** scoping.

### 11.2. Safe retries vs. side-effecting replays

| Operation type | Auto-retry? | Notes |
| --- | --- | --- |
| Read fixture resource | Acceptable if idempotent and side-effect free | Respect rate limits and sessions |
| Create new draft | Only if API defines explicit idempotency | Uncontrolled retries create duplicate drafts |
| Update with version/ETag | Inspect result and precondition before retry | Likely returns 409 if first try succeeded |
| Send email | Fake/mail sink only per agreement | Avoid spam or real-world impact |
| Payment/refund | Sandbox/fake only with dedicated key/fixtures | Prevent double-charging; never hit production |
| Delete data | Exclude from crawlers | Dedicated test cases with cleanup/backups |

Never auto-retry arbitrary POSTs on timeout. For mutating calls, retrying can **trigger duplicate side effects**, especially when the first request succeeded before the response dropped.

## 12. State in Browsers, SPAs, and Frameworks

Not all state lives in cookies or JSON payloads. In SPAs or JS-enhanced server apps, workflow state can sit in:

- **URL/path/query:** `stepId`, `returnUrl`, transaction references.
- **Cookies:** sessions, CSRF tokens, or preferences.
- **HTML hidden inputs:** tokens, revisions, navigation markers.
- **localStorage/sessionStorage:** client state and temporary data; keep sensitive tokens out of logs.
- **JavaScript memory/store:** form wizards, router state, state-management libraries.
- **Server-side sessions/stores/caches:** persisted drafts or workflow statuses.
- **Message queues/background jobs:** processing continuing after the HTTP response.

**ZAP HTTP history may miss client-side state until transmitted over the network.** Pure HTTP tests can also miss JS steps required to build valid payloads. Use controlled browser automation when needed while tracking which UI actions mutate state.

### 12.1. Browser state vs. server authority

An app might reveal the **Continue** button only after client-side JS validates fields. Still, the server must enforce step order and input validation. **Hiding UI buttons is not a complete authorization control.** When verifying backend enforcement in a lab, never mistake client-held state for server-validated state.

### 12.2. Multiple tabs and parallel sessions

Two tabs editing the same draft create **races** and stale versions. Some apps isolate `sessionStorage` per tab while sharing cookies. DAST must track **tab, user, draft, timestamp, and version context**; never interleave requests from two tabs into one sequence blindly.

## 13. Multi-Protocol APIs and Asynchronous Flows

### 13.1. REST/JSON

Flows often follow **POST create → GET status → PATCH update → POST confirm**. Use server-issued statuses and IDs, controlling retries and preconditions. Never treat **202 Accepted** as job completion.

### 13.2. GraphQL

One **POST /graphql** endpoint can carry **startDraft**, **updateDraft**, and **reviewDraft** operations in the body. HTTP 200 can contain **errors** alongside partial data. Track each mutation by **operationName/variables and business state**; scanning `/graphql` as a single URL is insufficient.

### 13.3. WebSocket

State spans **handshake/auth, subscribe, subscription IDs, message sequences, and acknowledgments**. An accepted connection does not prove every channel or message is authorized. When testing multi-step flows, separate **connection state** from **business operation state**, avoiding mixing events across two users.

### 13.4. gRPC

Parameters and step markers can travel in **protobuf messages**, gRPC metadata, and streaming RPCs. Track **service/method, message fields, `grpc-status`, and stream preconditions**; HTTP-centric scanners do not automatically track gRPC flows.

### 13.5. Background jobs and callbacks

Example:

~~~text
POST /lab/exports                   -> 202 {"jobId":"job-lab-7"}
GET  /lab/exports/job-lab-7/status  -> {"status":"RUNNING"}
GET  /lab/exports/job-lab-7/status  -> {"status":"READY"}
GET  /lab/exports/job-lab-7/download -> fixture file
~~~

Test clients must **poll with finite caps**, never infinite loops; if a job times out, mark unreached steps **UNTESTED/PARTIAL**. Jobs continuing post-response require planned cleanup.

## 14. Configuring Repeatable Test Suites

### 14.1. Fixtures and resets

| Component | Before run | After run |
| --- | --- | --- |
| Test user/role | Verify exact tenant/role | Logout/revoke per policy |
| Draft/transaction | Create fresh with isolated ID | Delete or reset **via authorized harness**, not crawler |
| Database | Isolated snapshot/fixtures | Compare expected state, reset |
| Email/payment | Fake adapter, mail sink / payment sandbox | Check action counts, clear fixtures |
| Queue/job | Dedicated topic/queue, correlation ID | Drain/stop/cleanup per policy |
| CSRF/step token | Acquired through real flow | Never persist for reuse |
| Report | Redaction/ACL/retention | Archive sanitized artifacts, revoke secrets |

Many suites need a **fresh workflow per negative test** so earlier failures do not pollute subsequent tests. If fixture creation hits quotas or cleanup fails, halt instead of accumulating dirty state.

### 14.2. Controlled state logging

A useful trace record:

~~~text
run_id: lab-scan-2026-example
environment: isolated-staging
actor: lab-user-a
role: USER
workflow_id: draft-lab-101
state_before: DETAILS
operation: POST /lab/wizard/{id}/review
expected_state_after: REVIEW
observed_state_after: REVIEW
response_status: 200
cookie/token_values: REDACTED
csrf_source: previous_step_response
version_source: previous_step_response
scanner: ZAP / test-harness (versions recorded separately)
~~~

IDs and names here are **hypothetical**. Records must omit raw sessions, OTPs, tokens, and real user data; correlate logs across systems using non-credential correlation IDs.

## 15. Interpreting DAST Results When State Drifts

| Observation | Possible explanation | Verification step |
| --- | --- | --- |
| Most endpoints return login HTML | Session expired or missing MFA | Check `/me`, role, and redirects—not just HTTP 200 |
| Review request returns 403 | CSRF, authorization, step-up, or WAF | Check tokens/sessions/roles and source code |
| Update step returns 409 | Stale ETag/version or concurrent edit | Check before/after version and draft ID |
| Final step returns 400 | Missing step/field or single-use token | Check preconditions; do not rush to call false positive |
| Fresh requests show no alerts | Scanner never reached business logic | Audit coverage and state per request |
| User B views A's draft | Possible BOLA or mixed-up sessions | Test with A/B fixtures; verify identity, body, and policy |
| Two fake emails appear after timeout | Retry or side effect occurred pre-error | Check queues/mail sinks and idempotency |
| ZAP history shows requests without dynamic tokens | JS/response generated tokens not captured | Inspect full request chain and client state |

### 15.1. True positive or false positive?

A finding is a **true positive (TP)** when proving the workflow violates a defined security invariant—e.g., **user B completes A's draft** against policy. A finding is a **false positive (FP)** when verified not to reflect a real flaw under actual conditions—e.g., the scanner flags an error response caused by sending a **stale version and receiving a proper 409**.

Until expired tokens, wrong sessions, or unreached code paths are ruled out, keep the verdict **needs verification** rather than closing as FP. If the scanner failed to complete the sequence, classify as **coverage gap / scan failure**, not confirmation of safety.

## 16. Security Tests Specific to Sequencing and State

### 16.1. Step skipping

Verify on **synthetic workflows** that the backend rejects invalid transitions, such as **DRAFT → REVIEW** with incomplete data. Never inspect only whether the UI hides a button; verify server-side guards.

### 16.2. Out-of-order operations

Sending updates after REVIEW/COMPLETED may trigger denial, reopening, or versioning depending on business rules. Confirm rules with the owner first; **accepting an out-of-order request** is not automatically a vulnerability if the contract allows edits.

### 16.3. Cross-user / cross-tenant

Create draft A as user A, log in as user B (and another tenant if applicable), and confirm **zero unauthorized read or write access**. Look beyond status codes—inspect response bodies, fixture DB state, and fake events. Handle session switches cleanly.

### 16.4. Token reuse/replay

Where **single-use step tokens** exist, lab replay tests must establish **valid state and session** before each case, then verify old tokens are rejected per contract. Never replay against live payments or email.

### 16.5. Concurrency and race conditions

Two concurrent updates targeting version 2 should allow one and reject or merge the other per design. Test only in a lab with low concurrency, isolated fixtures, and detailed logs; never flood endpoints to “probe races.”

### 16.6. Expiration and recovery

Verify draft, session, and token TTLs in the lab without shortening production timeouts. Post-expiry, the app may prompt re-login, restore drafts, or start fresh. Document how stale resources behave when accessed.

### 16.7. Authorization after step-up or MFA

Final steps may demand **MFA/step-up** elevation. If the scanner never completes step-up, a denial does not mean the endpoint was fully tested. Never swap in a privileged session to bypass checks and assume standard users share the same behavior.

## 17. From DAST Flows to SAST Inspection

SAST does not drive browsers or cookies, yet clarifies **state transitions and guards in code**:

| What to inspect | How Semgrep/CodeQL helps | What DAST verifies |
| --- | --- | --- |
| Endpoints and step order | Controllers/routers, method calls, workflow services | Whether steps are reachable and conditions enforced |
| Authorization | Missing/inconsistent path guards, repository scoping | Whether user B reads/edits A's fixtures |
| CSRF/session | Middleware/config and token creation/validation | Whether server accepts/rejects per live session |
| State/version validation | Revision checks, transition logic | Whether replays/stale versions are rejected |
| SQL/file/HTTP sinks | Taint source → sink, dangerous APIs | Whether runtime security impact occurs |
| Retries/queues | Adapter calls and task dispatch | Whether unexpected side effects or duplicates occur |
| Custom wrappers | Source, sink, propagator/sanitizer models | Whether wrapper behavior matches contracts |

Java Spring example:

~~~java
@PostMapping("/lab/wizard/{id}/review")
public ResponseEntity<ReviewDto> review(
        @PathVariable String id,
        @RequestHeader("If-Match") String version,
        Authentication authentication) {
    return ResponseEntity.ok(
        workflowService.reviewIfAllowed(
            id, version, authentication.getName()));
}
~~~

Controller code shows **id**, **version**, and **principal** passing into the service. It **does not prove** `workflowService` enforces ownership, valid state, or versions. Reviewers must open the implementation, read tests, and cross-check DAST evidence across users/fixtures. Conversely, clean SAST does not prove stateful logic is secure: general taint rules miss many business-flow flaws.

## 18. Integrating Multi-Step Workflows into CI/CD

### 18.1. Two testing tiers

1. **Fast PR tier:** unit/component/integration tests with fake dependencies verifying transitions, versions, authorization, and SAST scans; no human MFA required per PR.
2. **Scheduled or pre-release staging tier:** authenticated scans within approved scope, end-to-end fixture workflow tests, safe ZAP observation/crawling, checking responses and fake side effects; never production.

~~~mermaid
flowchart TD
    A["PR or scheduled scan"] --> B["Preflight: scope, users, fixtures, fake adapters"]
    B --> C["Create test session and verify identity"]
    C --> D["Create fresh workflow"]
    D --> E["Run request sequence with assertions"]
    E --> F{"State/role valid at every step?"}
    F -->|No| G["FAIL/PARTIAL, preserve evidence"]
    F -->|Yes| H["Approved DAST + SAST correlation"]
    H --> I["Triage TP/FP/coverage"]
    I --> J["Cleanup/revoke and report"]
    G --> J
~~~

### 18.2. Conceptual CI workflow

~~~yaml
# Responsibility blueprint; NOT directly executable ZAP/CI YAML.
workflow_security_test:
  preflight:
    - confirm_isolated_target_and_approved_scope
    - verify_test_identity_tenant_role
    - verify_fake_integrations_and_reset_capability
  preparation:
    - obtain_approved_test_session
    - verify_authenticated_identity
    - create_fresh_workflow_fixture
  execution:
    - run_valid_steps_and_extract_dynamic_values
    - assert_state_and_version_after_each_step
    - run_approved_negative_cases_on_separate_fixtures
    - run_zap_only_within_reviewed_scope
  validation:
    - distinguish_scanner_errors_from_findings
    - verify_no_unplanned_side_effects
    - correlate_semgrep_codeql_and_runtime_evidence
  cleanup:
    - reset_lab_fixtures
    - revoke_test_session
    - publish_redacted_artifacts
~~~

**In real CI**, implement each line with concrete commands/tools, runner permissions, secret managers, network policies, logs, and artifact ACLs. Putting “verify_fake_integrations” in YAML does not isolate payments or webhooks by itself; enforce real preflight checks and kill switches.

### 18.3. Appropriate gates

| Status | Meaning | Decision |
| --- | --- | --- |
| **PASS** | Valid scope, session, state, assertions, and scan health | Proceed per policy |
| **SECURITY_FAIL** | Evidence of permission/state/business violation | Block per policy, triage |
| **TEST_SETUP_FAIL** | Wrong IdP, missing fixtures, missing fake dependencies | Stop; never treat as PASS |
| **AUTH_EXPIRED** | Session expired or role mismatched mid-run | Stop/mark scope untested |
| **WORKFLOW_PARTIAL** | Failed to reach required steps or timed out | Cannot assess entire workflow |
| **SCAN_FAILURE** | Scanner/parser/script/add-on error | Investigate tooling; never report zero findings |
| **NEEDS_TRIAGE** | Heuristic alert lacking impact proof | Verify before classifying TP/FP |

**A green job that never reached the REVIEW step cannot prove REVIEW is free of vulnerabilities.**

## 19. Measuring Coverage for Multi-Step Workflows

Counting endpoint hits misleads: one endpoint often requires multiple **state × role × input** combinations.

| Metric | How to determine |
| --- | --- |
| **Operation coverage** | In-scope methods/endpoints observed or tested |
| **Transition coverage** | Valid/invalid state transitions verified with assertions |
| **Role/tenant coverage** | Actors allowed or denied at each transition |
| **Token lifecycle coverage** | Fresh/expired/rotated/reused tokens per policy |
| **Concurrency coverage** | Concurrent update paths tested on lab fixtures |
| **Failure coverage** | Timeouts, logout, CSRF failure, version conflicts, retries |
| **Side-effect coverage** | Fake payment/mail/queue action counts verified |
| **Scan health** | Did jobs/tools complete, skip, or fail? |

Illustrative example:

~~~text
Workflows in inventory: 3
Scannable in isolated staging: 2
Transitions documented: 14
Transitions exercised with assertions: 9
Roles exercised: lab-user-a, lab-user-b
MFA step-up: not exercised (human-assisted test pending)
Commit stage: excluded from automated scan; fake-only test planned
Conclusion: PARTIAL, not "complete DAST coverage"
~~~

These are **hypothetical numbers** illustrating reporting format, not live stats. Always explain **denominators** and why unexecuted states remained untested.

## 20. Troubleshooting Common Sequence Replay Errors

### 20.1. Login expired

**Symptom:** business endpoints return login HTML; test cookie TTL elapsed. **Fix:** stop, hit the identity endpoint, and rebuild session/workflow per agreement. Never scan the login page and attribute results to business APIs.

### 20.2. Stale token or version

**Symptom:** 403, 409, or “invalid step” errors. **Fix:** check prior response extraction, whether tokens rotated, or if another job mutated the draft. Never disable validation just to keep scans moving.

### 20.3. Cookie tied to wrong host

**Symptom:** browser logs in yet API calls omit cookies. **Fix:** inspect domain/path/SameSite/Secure, redirects, and whether the API expects a separate bearer token. Never manually forward credentials to out-of-scope hosts.

### 20.4. Caching or load balancing

**Symptom:** intermittent state errors. **Fix:** check session stores, distributed caches, TTLs, sticky-session requirements, and correlation IDs. Do not blame security bugs when staging lacks shared dependency configs.

### 20.5. Incomplete async tasks

**Symptom:** 202 Accepted yet record hasn't appeared. **Fix:** poll with caps, inspect job IDs and fake queues. Never replay creation requests before confirming whether the prior job already ran.

### 20.6. Non-independent test sequences

**Symptom:** tests pass individually yet fail as a suite. **Fix:** create fresh drafts, isolate accounts/jobs, clean up explicitly, and never share single-use tokens across cases. Check execution order and leftover side effects.

### 20.7. ZAP script modifies too many requests

**Symptom:** hook injects tokens/IDs into unrelated endpoints. **Fix:** filter strictly by **method, path, role, context, and workflow ID**, unit-test scripts, and log modified request counts. Never spray one CSRF token across all services.

## 21. Triaging a State-Related Finding

Suppose ZAP or a test harness records **200** calling **/review** without **/details**.

1. **Confirm request/response and build:** right lab, method, cookies/role/CSRF?
2. **Inspect prior state:** was the draft truly in DRAFT, or mutated by an earlier run?
3. **Form hypothesis:** “Possible to move DRAFT → REVIEW violating DETAILS requirement.”
4. **Create a fresh draft:** same user and fixtures; never reuse old IDs.
5. **Run control:** happy path DRAFT → DETAILS → REVIEW, checking state and summary.
6. **Run valid negative:** omit DETAILS on the fresh draft per agreement, changing only step order.
7. **Verify impact:** HTTP status, body, and actual fixture DB state; 200 might carry an error payload.
8. **Inspect code:** guards in `workflowService`, authorization, version, validation, and background handlers.
9. **Classify:** confirmed violation, justified FP, needs verification, or scan failure.
10. **Fix and regression:** ensure negative cases fail while happy path completes permitted steps.

If the “bug” occurs only when reusing **yesterday's already-completed draft**, classify it as **state drift** and rebuild fixtures before concluding.

## 22. End-of-Lesson Practice Lab

**Prompt:** a lab API implements a **synthetic appointment booking flow**:

~~~text
POST /lab/appointments/start             -> draftId, version=1, token
POST /lab/appointments/{id}/contact      -> version=2, new token
POST /lab/appointments/{id}/slot         -> version=3, new token
GET  /lab/appointments/{id}/preview      -> preview info
POST /lab/appointments/{id}/confirm-mock -> writes only to fake calendar
~~~

Two test users A and B have separate accounts; no real emails or bookings exist. Fixture creation/updates stay in an isolated environment; `confirm-mock` is **excluded from crawlers** and runs only in dedicated approved cases.

### Tasks

1. Draw the state machine with **DRAFT, CONTACT, SLOT, PREVIEW, CONFIRMED**, and **EXPIRED**, listing preconditions for every transition.
2. List values to propagate: session, token, draftId, version, owner, and idempotency key if used.
3. Proxy a browser/API client through ZAP to capture one **happy path** to **preview**, then build a test harness that **never hardcodes** tokens or draft IDs.
4. Design at least four negative tests: skipping CONTACT, stale version, user B accessing A's draft, expired session.
5. Verify each test uses isolated fixtures and never hits the fake calendar without authorization.
6. Identify one **false positive from state drift** and one confirmable security flaw, listing needed evidence.
7. Link Semgrep/CodeQL to code handling **authorize(), transition(), validateVersion()**; explain why SAST traces alone cannot verify runtime flows.
8. Design a CI gate distinguishing **PASS/SECURITY_FAIL/WORKFLOW_PARTIAL/SCAN_FAILURE**.
9. Write a coverage report listing tested transitions and roles, untested steps, and cleanup procedures.

### Acceptance criteria template

| Criterion | Required evidence |
| --- | --- |
| Safe scope | Lab host, permitted operations, fake adapters, and test accounts |
| Flow map | All states, transitions, preconditions, and side effects |
| Dynamic variables | Sources and lifecycles of tokens/IDs/versions |
| Happy path | Credential-redacted requests/responses and state assertions |
| Negative tests | Skipped step, stale version, wrong user, expired session |
| Valid session | Identity/role checks throughout the run |
| Proper ZAP setup | Scoped scan with request sequence evidence |
| SAST correlation | Code guards/sources/sinks and analysis limits |
| CI & cleanup | Accurate gates, data reset, session revocation |
| Verdict | Clear TP/FP/needs verification/coverage gaps |

## 23. Review Questions and Suggested Answers

**Q1.** Why isn't keeping the right cookie enough for a workflow transition to REVIEW to succeed?

**Q2.** Why shouldn't CI replay a POST request from an old HAR file without creating a new draft?

**Q3.** On seeing HTTP 409, can we conclude “vulnerability” or “CSRF protected”?

**Q4.** A GET returns 202 and a jobId. Can we treat the job as finished and restart the action?

**Q5.** A workflow uses an idempotency key. Can one key be reused across all new operations?

**Q6.** If tests use a pre-issued test-only session, what remains unproven about MFA/SSO flows?

**Q7.** Can ZAP infer every state transition and single-use token automatically from HTTP history alone?

**Q8.** Why does testing user B against A's draft require both valid fixtures and identity verification?

**Q9.** What problems arise if a ZAP script blindly injects a CSRF token into all POSTs?

**Q10.** A scan finds nothing yet executed only 5/12 transitions. How should it be reported?

**Q11.** Why doesn't an HTTP error response prove the backend created zero side effects?

**Q12.** Semgrep/CodeQL locates an `authorize()` guard in a controller. Is that enough to prove the multi-step flow enforces authorization properly?

### Suggested Answers

1. Valid business state, owner/tenant, version, CSRF/step tokens, and transition preconditions are also required per contract.
2. IDs and tokens may be expired, consumed, or on mutated drafts; use fresh fixtures and dynamically extracted values.
3. No. 409 may reflect version conflict/duplicate action; inspect context and control cases.
4. No. 202 usually means accepted for processing; check job status per policy before retrying.
5. No. Keys scope to single operations/lifetimes; retrying one action differs from starting a new one.
6. Using a pre-authenticated session leaves actual MFA/SSO handshakes and flows untested.
7. No. Dependency models, verified scripts/add-ons, or test harnesses are needed depending on ZAP features.
8. If the session belongs to the wrong user or A doesn't own the draft, responses get misread as BOLA or FP.
9. Wrong tokens across sessions/operations mask negative tests or send credentials across contexts; filter strictly by method/path/workflow.
10. Report **PARTIAL**, 5 transitions asserted, 7 untested, reasons, and next actions; never report full pass.
11. Tasks may persist data or enqueue events before failing or timing out; inspect fake adapters and state.
12. Not yet. Inspect implementations, all call paths, real permissions, and verify at runtime with actors/fixtures.

**Key takeaway:** Multi-step DAST must preserve **valid identity → valid session → valid workflow ID → valid token/version → valid transition → post-step evidence**, while tracking expirations, retries, side effects, and authorized scope. ZAP captures and aids traffic inspection; Semgrep/CodeQL analyze guards and data flows; synthetic test harnesses verify business logic. A report with **zero alerts** means something only when required steps **actually executed and passed verification**.
