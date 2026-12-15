# User enumeration defense: Preventing Account Enumeration

## 1. Why must account existence also be protected?

User enumeration is inferring whether an identifier belongs to an account in a system through observable behavior. That identifier may be an email, phone number, username, or employee ID. An enumerator does not need the password yet; simply distinguishing “account exists” from “account does not exist” yields valuable intelligence.

For example, an admin portal returns two messages:

- Entering an unregistered email: “User not found”.
- Entering a registered email with a wrong password: “Incorrect password”.

Those two messages turn login into an account lookup tool. The resulting list supports password spraying, credential stuffing, targeted phishing, or exposing someone's relationship to a sensitive service. In multi-tenant systems, differences can also reveal which organization a person belongs to.

Defense aims to limit distinguishing account states via public interfaces while still helping legitimate users sign in and recover access. This protects identity metadata; it complements strong passwords, MFA, and access controls.

Distinguish three questions:

| Question | Example | Condition to answer |
|---|---|---|
| Does the identifier exist? | Is this email registered? | Not disclosed publicly by default |
| Is the requester authenticated? | Did this person prove rights to use the account? | Verify authentication evidence |
| What may an authenticated user do? | May they view the employee directory? | Check permissions and data scope |

Hiding account existence does not replace authorization. Conversely, logging in successfully does not automatically permit enumerating all other accounts.

## 2. Identifying who is observing and what they can see

Before choosing error messages, define the information boundary. For a public login endpoint, assume callers inspect the entire HTTP response, not merely text rendered in the browser. They can measure response latencies and repeat requests within system limits.

Signals to inspect include:

| Observable surface | Information-leak example | Remediation direction |
|---|---|---|
| App messages and error codes | `USER_NOT_FOUND` vs. `BAD_PASSWORD` | Use the same public error contract |
| HTTP status | Unknown email returns 404, real email returns 401 | Keep consistent across equivalent outcomes |
| URLs and redirects | One branch goes to login, another to account-disabled page | Audit the entire redirect chain |
| Headers, cookies, and body shape | Only real accounts get a marker cookie or `userId` field | Remove existence-dependent differences |
| Timing | Missing user returns immediately; real user runs hash check | Minimize processing-path differences |
| Retries and rate limits | Only real accounts get throttled after a few tries | Apply policies equally to non-existent identifiers |
| UI and secondary channels | Only registered emails show an avatar or masked phone | Gate info behind an appropriate verification boundary |

For example, two responses both show “Login failed”, yet their actual bodies differ:

```json
{"message":"Login failed","reason":"NO_SUCH_USER"}
```

```json
{"message":"Login failed","reason":"PASSWORD_MISMATCH"}
```

Having the frontend ignore `reason` does not protect the data. API callers can still read that field.

OWASP recommends generic authentication responses alongside reviewing processing, HTTP status, and URL differences, because identical messages can still leak account state. See [Authentication Cheat Sheet — Authentication Responses](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-responses).

## 3. Designing the login response contract

An illustrative contract for unsuccessful logins:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{
  "code": "AUTHENTICATION_FAILED",
  "message": "Unable to sign in with the provided credentials."
}
```

In this design, the following cases collapse to the same public contract:

- Identifier does not exist.
- Identifier exists, password is wrong.
- Account is not allowed to sign in via this method.
- Account is disabled or restricted under policy.

This is an application login endpoint example, not a rule forcing every protocol or endpoint to return 401. When using a standard authentication protocol, follow the protocol contract and library error handling.

Nor do you need to lump input syntax errors with authentication errors. Malformed JSON or a missing required field can return 400 if the outcome depends solely on request structure rather than account existence. Likewise, infrastructure errors must follow system error contracts; never turn a database failure into successful authentication.

Users still need actionable guidance:

> Unable to sign in with the provided credentials. Please check your details or use account recovery.

Support functions behind the scenes need dedicated verification workflows. If support agents publicly reply “This email is in our system” whenever asked, the API's protective boundary is broken via the support channel.

### 3.1. Do not lose internal operational visibility

Applications still need to distinguish real causes for investigation and user support. The control point is who may read that data.

```text
Response to unauthenticated caller:
    AUTHENTICATION_FAILED

Internal event, accessible only to authorized personnel:
    reason = UNKNOWN_IDENTIFIER
    or PASSWORD_MISMATCH
    or ACCOUNT_DISABLED
```

Never expose internal reasons via debug headers, GraphQL extensions, mobile API error payloads, or framework default error pages. Request correlation IDs may be returned if they do not encode account state and do not open event-lookup tools to unauthorized callers.

### 3.2. Place MFA steps behind appropriate evidence

If entering an existing email immediately displays “Enter MFA code sent to ...1234”, the UI leaks information before the caller proves any right to use the account.

With password-then-MFA login, only advance to the MFA step after the first factor is verified. Intermediate state only permits taking the next step, is short-lived, and must not count as a full login session.

This does not mean every authentication method must have the same number of screens. Passwordless, passkeys, and federated flows have their own boundaries. Evaluate at which moment the caller has provided sufficient proof to receive further info, instead of treating email existence as proof.

## 4. Reducing leaks through processing time

An implementation prone to timing differences:

```text
account = findAccount(identifier)

if account does not exist:
    return authenticationFailed()

if verifyPassword(password, account.hash) fails:
    return authenticationFailed()
```

The non-existent branch only queries the database. The existing branch runs a computationally expensive password check. Even with identical messages, timing can yield a statistical signal.

### 4.1. Use dummy hash verification when no matching credential exists

One design prepares a valid dummy password hash matching the active verifier configuration. When no matching password credential exists, run a verification against the dummy hash anyway.

```text
function login(request):
    input = validateBoundedInput(request)
    identifier = normalizeAccordingToIdentityPolicy(input.identifier)

    if admissionControlRejects(request, identifier):
        return publicRateLimitedResponse()

    account = repository.findByIdentifier(identifier)
    credential = passwordCredentialOf(account)

    selectedHash = credential exists
        ? credential.hash
        : precomputedDummyHash

    passwordMatches = passwordVerifier.matches(input.password, selectedHash)

    canContinue =
        account exists
        AND credential exists
        AND passwordMatches
        AND account is permitted to use this method

    if NOT canContinue:
        recordInternalFailureWithoutSecrets(account, identifier)
        return publicAuthenticationFailedResponse()

    return beginNextAuthenticationStep(account)
```

This pseudocode shows processing order, not a production-ready authentication library. Real implementations also need session management, anti-automation, credential updates, and error handling.

Important conditions:

- The dummy hash must be valid for the verifier, precomputed, and kept in memory or appropriate config. Do not compute a new hash on every request.
- The dummy hash must never attach to a login-capable account. Passing a dummy hash check must never suffice to grant access.
- Never replace the password verifier with custom string comparison.
- Account for cost parameters across real and dummy hashes. If legacy hash generations coexist, one dummy hash cannot equalize timing across every group.
- Never skip admission control. Deliberately running expensive checks for unknown emails can amplify denial of service if load is unbounded.

The `account exists` and `credential exists` checks must remain inside the continuation decision. That is a correctness requirement, not just a timing detail.

### 4.2. Do not promise “constant-time” for entire HTTP requests

Constant-time comparison functions and uniform web response times are different scopes. Requests are also shaped by database queries, caches, schedulers, network I/O, logs, queues, and external services.

A realistic goal is eliminating systematic state-dependent differences and measuring effectiveness under representative conditions. Never claim an endpoint is strictly constant-time merely because it uses a dummy hash.

Commonly overlooked differences include:

- Querying group or permission tables before failing only for existing accounts.
- Calling a KMS or pepper service only for real credentials.
- Exiting early for SSO-only accounts while running password hashing for local accounts.
- Synchronously emitting external events only on locked-account branches.
- Caching “account exists” separately, creating two latency populations.
- Waiting on synchronous disk audit writes in only one branch.

Do not mechanically invent fake business work for every branch. Strip unnecessary work from the public response path, preserve required security controls, and measure whether what remains emits a distinguishing signal.

### 4.3. Why sleep or random jitter alone falls short

Random delay adds noise, yet observers can repeat measurements. If one branch always executes extra costly work, the two distributions can still diverge.

Fixed delays can fail to mask high-load variances and increase open connections. In async flows, blocking sleeps in the wrong place can exhaust worker or thread pools.

If a product needs a response-time floor, size it alongside resource budgets and concurrent request counts. Delays are a conditional design component; they never fix inconsistent error contracts or early-exit branches.

## 5. Protecting the full account lifecycle

Fixing only the login page is not enough if registration, email resends, or password recovery still disclose account existence.

### 5.1. Forgot password

An appropriate public response:

> If the details match an eligible account, recovery instructions will be sent to the registered channel.

This response may carry `202 Accepted` when the application accepts the request into processing. Acceptance neither confirms an account exists nor guarantees email delivery succeeded.

OWASP advises keeping recovery messages and response times consistent, enforcing anti-abuse controls, and using random, expiring, single-use tokens. Never lock or alter an account merely because a password reset was requested. See [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

An illustrative architecture decoupling mail delivery from the response path:

```text
Public request
    |
    v
Validate format and load limits
    |
    v
Accept bounded recovery job
    |
    +----> Generic response to caller
    |
    v
Background worker: look up account and recovery policy
    |
    +----> Eligible account exists: generate token and send to registered channel
    |
    +----> Absent or ineligible: finish job
```

In this pattern, background processing receives a controlled job for both cases. If the API only enqueues when an email exists, enqueueing itself and its errors can recreate a timing or status leak.

Queues do not solve everything on their own. Enforce queue capacity, retention, read permissions, and processing cost. If the queue rejects the job, do not claim acceptance. Infrastructure error contracts must also be checked so they do not depend on account lookup results.

Additionally:

- Send instructions only to registered, policy-verified addresses—never to an arbitrary destination supplied in the request.
- Never return reset links, tokens, or mail-routing metadata to the public client.
- Avoid returning `deliveryStatus` or a polling endpoint indicating “recipient found”.
- Cap emails sent to the same recipient to prevent using the endpoint for harassment.
- Protect sensitive data inside background jobs with appropriate retention limits.

Out-of-band messages can inform the mailbox owner about their own account. That is an intentional disclosure to someone proving channel control, not permission to disclose that info to the public requester.

### 5.2. Registration

A public endpoint returning “Email already in use” leaks accounts even when login is hardened.

For products treating service membership as private info, a flow can:

1. Accept the email and return a generic response.
2. Send appropriate instructions to the mailbox per anti-abuse policy.
3. Verify mailbox control.
4. Only then permit creating a new account or guide accessing the existing account.

This is a product design choice, not mandatory for every website. A forum with public usernames and profiles may permit checking display-name availability. In that case, document that public names are intentionally queryable, without implying login emails may be exposed too.

Never turn anti-enumeration into an account takeover bug: if an email already belongs to an account, a new registration request must not overwrite its password, attach a login method, or link identities to it.

### 5.3. Resending verification emails, magic links, and OTPs

Evaluate these endpoints together. Responses like “User not registered”, “Email already verified”, or “Account does not support OTP” classify accounts for unauthenticated callers.

Before adequate evidence exists, use a generic response and avoid exposing phone numbers, email addresses, or enrolled MFA methods.

For magic links or login OTPs, sending the code and verifying the code are two distinct phases. Accepting a send request does not create a login session. Transition to the authenticated state only after verifying the valid code or link.

### 5.4. SSO flows and tenant discovery

Screens that take an email and auto-select an Identity Provider can leak which tenant an address belongs to or whether it uses local vs. SSO accounts. Distinguish:

- Routing based on corporate domains intentionally published per policy.
- Routing based on individual membership records not approved for public disclosure.

If public discovery is required, define exactly what information is public and cap responses strictly to that. Never attach tenant lists, internal user IDs, roles, or MFA statuses just to help the frontend pick screens.

For accounts belonging to multiple organizations, listing organizations should generally happen after appropriate verification. These decisions must align with member invitation flows and tenant directory visibility rules.

## 6. Consistent identifiers and anti-abuse controls

### 6.1. Normalize per identity policy

The same identifier can be written multiple ways. If login normalizes differently from password recovery or the rate limiter, the system may treat one person as multiple keys.

Define rules in one place and apply them consistently across:

- Registration, login, and credential lookup.
- Recovery, verification-email resends, and identifier changes.
- Rate-limit key calculation and security event logging.

Never blindly apply every rule to every identifier type. For instance, do not strip dots, drop `+` subaddresses, or lowercase entire emails unless identity policy permits it. One mail provider's convention is not a universal rule for all addresses.

Similarly, if usernames are case-sensitive by design, rate limiters must match that rule. Mismatched normalization can both bypass limits and cause identity ambiguity.

### 6.2. Multi-dimensional request limiting

Per-IP keys affect many people behind NAT and miss distributed sources. Per-account keys let strangers disrupt a specific victim's account.

Designs typically combine dimensions: source, entered identifier, tenant, endpoint, risk, and total system capacity. Each dimension serves a distinct goal:

| Limiting dimension | Purpose | Consideration |
|---|---|---|
| Source or connection group | Curb volume from one source | NAT, proxies, and distributed sources |
| Entered identifier | Curb attempts targeting one person | Avoid hard locks causing outages |
| Tenant or organization | Protect per-tenant budgets | Avoid unfairly throttling large orgs |
| System-wide | Keep auth resources within capacity | Needs prioritization and degraded modes |
| Email or SMS channel | Curb harassment and cost | Actual send counters should stay separate from public responses |

Identifier-based policies must work even when no user ID is found. If counters are created only after finding an account, limit states become an existence oracle.

An internal key can be derived via HMAC over tenant and canonicalized identifier using a protected secret key. This keeps raw emails out of rate-limit store key names. Still, HMAC values remain linkable data; do not treat them as anonymous or put them into unbounded metric labels.

Caller-supplied non-existent identifiers can be arbitrarily numerous. Counter stores need TTLs, capacity caps, and load management. Never let anti-enumeration create unbounded storage growth.

### 6.3. Rate-limit notices and account lockouts

If identical attempt histories return `ACCOUNT_LOCKED` only for real accounts, lock notices become an enumeration signal.

Separate request rate limiting, response throttling, and internal account lock state. A public `429` response can be valid when both the decision and response format do not depend on whether the identifier exists under comparison conditions.

Avoid long automatic locks triggered solely by unauthenticated traffic to an email. Balance password-guessing defense against legitimate user denial of service. Account unlocks and support require corresponding verification evidence.

CAPTCHA or bot challenges can reduce automation, yet trigger conditions themselves must be checked. If CAPTCHA only appears for existing accounts, it leaks the very state error messages tried to hide.

## 7. Logs, metrics, and user support

Operational data should separate system errors from suspicious activity while minimizing sensitive data.

An illustrative event:

```json
{
  "event": "authentication_failure",
  "requestId": "example-request-id",
  "identifierKey": "opaque-internal-key",
  "internalReason": "PASSWORD_MISMATCH",
  "publicOutcome": "AUTHENTICATION_FAILED"
}
```

`identifierKey` is only an illustrative name for a protected internal key. It is not a login token and must not appear in responses.

Never log passwords, OTPs, reset tokens, full session cookies, or magic-link contents. If storing emails is needed for operations, enforce explicit purpose, access control, retention, and masking. Using a hash or HMAC does not automatically waive these requirements.

Indicators to monitor:

- Many distinct identifiers probed from one source or behavior cluster.
- Many recovery requests with very few completions.
- Spikes in non-existent accounts compared to baseline.
- Latency distribution shifts after a deployment.
- Email, SMS, or hash-verification costs nearing capacity limits.

Never use email, phone, or high-cardinality identifier keys as metric labels. Use aggregate figures on dashboards; access event records under granted permissions when investigating.

Support workflows also need tiers. Staff can explain login and recovery procedures before verification. Details like whether an account exists, why it is locked, or which organization it belongs to may only be shared per disclosure policy and appropriate verification.

## 8. Verifying with representative scenarios

Verification must run in authorized environments against controlled accounts. Use team-managed test accounts, dummy identifiers, and explicit load bounds; never probe real user lists to evaluate a design.

### 8.1. Functional verification matrix

| Case | Public outcome to inspect | Internal behavior to confirm |
|---|---|---|
| Non-existent email, valid input | Same login-failure contract | No session or account created |
| Local account, wrong password | Same login-failure contract | Credential verified properly |
| Disabled account | Status not disclosed in public error | Login not permitted |
| SSO-only account at password endpoint | Credential type not leaked beyond policy | No local login path created |
| MFA-enabled account, wrong password | MFA details not shown | No MFA-completed state created |
| Recovery request to real vs. fake email | Same appropriate acceptance contract | Only sent to eligible channels |
| Exceeding limits with identical history | Inspect messages, headers, and challenges | Counters apply to non-existent identifiers too |
| Valid password and required factors | Transitions state as designed | Legitimate login remains intact |

Tests should not demand that successful logins look identical to failed logins. The goal is that callers lacking valid evidence cannot infer existence across compared failure branches.

Test direct APIs as well as web and mobile apps. Do not rely on screenshots alone: inspect status codes, bodies, headers, cookies, redirects, and secondary requests issued by the frontend.

### 8.2. Timing evaluation

One measurement cannot support a conclusion. Build two or more test groups with equivalent inputs: reasonable equal lengths, identical request types, identical rate-limit states, and identical environments.

Illustrative procedure:

1. Use designated test accounts and non-existent identifiers.
2. Warm up connections and the system under controlled conditions.
3. Interleave request order across groups to reduce time-drift effects.
4. Collect latency distributions, not just a single mean.
5. Inspect medians, percentiles, and distribution overlap across groups.
6. Correlate internal traces to locate steps creating divergence.
7. Re-measure after fixes under representative permitted load.

Measured numbers only carry meaning within that environment. No fixed millisecond threshold guarantees safety for every service. Finding no difference in one run does not prove zero leak channels remain.

Also evaluate solution cost: CPU or memory spent on password verification, wait times, queue depth, and impact on legitimate users.

## 9. Applied scenario: internal admin portal

An admin portal lets users log in with email and password. Developers already display “Unable to sign in”, yet three issues remain:

- Non-existent emails return before hash checking.
- The forgot-password endpoint returns `EMAIL_NOT_FOUND`.
- Only real accounts receive a CAPTCHA after repeated failures.

Inspecting only the login screen would miss the latter two flaws. Remediation must cover the whole chain:

1. Establish that the list of users permitted on the admin portal is non-public.
2. Standardize the login error contract and remove internal reasons from responses.
3. Perform real credential or dummy hash checks behind admission control.
4. Move recovery handling to the background with generic responses and mail-send controls.
5. Design limits and challenges to cover non-existent identifiers as well.
6. Verify with team-managed accounts including disabled and SSO-only ones.
7. Monitor performance and legitimate-user friction post-release.

If policy permits publishing an organization's SSO domains, the team may keep that domain info. That decision does not grant permission to disclose individual members or their admin roles.

Desired outcome has two sides: failures do not leak information beyond policy, while holders of valid evidence can still log in or recover access per workflow.

## 10. Common design mistakes

| Practice | Why it falls short | What to add |
|---|---|---|
| Changing only UI message text | API still differs in error codes, headers, or redirects | Audit the full HTTP contract |
| Using only a dummy hash | Registration or recovery still discloses accounts | Evaluate the full lifecycle |
| Adding only a sleep delay | Path differences remain and risk resource exhaustion | Fix branches, re-measure, and bound load |
| Limiting only by IP | Hard to separate NAT from distributed sources | Combine appropriate dimensions |
| Hard-locking accounts on heavy probing | Strangers can disrupt victim accounts | Balance risk controls and usable recovery |
| Returning MFA details right after email | Caller has not proved rights to the account | Gate info behind proper verification |
| Exposing reasons via debug endpoints | Reopens enumeration beside the main endpoint | Restrict access to operational data |
| Treating email hashes as anonymous | Can be linked or matched against candidate lists | Protect keys, access, and retention |

## 11. Self-check questions

1. Why can identical messages with different HTTP statuses still leak account existence?
2. Which difference does a dummy hash solve in password checking, and what can it not guarantee?
3. Why must admission control precede raising verification cost for non-existent identifiers?
4. If a forgot-password endpoint returns 202 yet only enqueues when a user is found, what leak channels may remain?
5. Why are user-ID-only counters insufficient for controlling non-existent identifiers?
6. When can disclosing that a username is already taken be a valid product decision?
7. In a multi-tenant app, how must publishing SSO domains be separated from disclosing member lists?
8. How do you retain enough internal failure reasons for operations without exposing them to unauthorized callers?

A sound design defines what identity info may be disclosed at each step, keeps public responses consistent within that boundary, curbs automation, and verifies both behavior and operational cost.
