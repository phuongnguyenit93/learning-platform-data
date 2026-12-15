# Account enumeration: preventing account existence leakage in authentication flows

> **Chapter:** Account security
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — understand how to store and verify passwords securely against offline guessing threats, distinguish password hashing from general-purpose encryption; compare Argon2id, bcrypt, scrypt, PBKDF2; practice salting, cost factor tuning, hash upgrades, and securing login flows.
>
> **Goal:** Identify and prevent **account enumeration** via HTTP responses, content, processing time, registration/password reset flows, MFA, and telemetry. Know how to use generic responses, bounded dummy password verification, rate limiting, and secure recovery workflows; while understanding that password hashing protects the database against offline guessing, whereas account enumeration primarily exploits application behavior during online authentication.

## 1. What is account enumeration?

**Account enumeration** is the act of determining whether an identifier such as an email, username, phone number, or account ID corresponds to an account in the system. Attackers often automate sending many requests to login, registration, forgot password, MFA, or lookup APIs to harvest a list of valid accounts.

For example, an application returns:

- Unregistered email: **“Account not found.”**
- Registered email with wrong password: **“Incorrect password.”**

Simply by observing the response, an attacker can distinguish the two cases without needing to guess the password. The list of valid emails can then be used for phishing, credential stuffing, password spraying, customer support scams, or targeting privileged employees.

Enumeration does not necessarily require a security flaw in the KDF. An application can use Argon2id properly and still leak the account list via **HTTP status, response body, response length, timing, redirects, cookies, email notifications, or public telemetry**.

### Distinguishing risks

| Risk | Attacker's goal | What does password hashing help with? |
| --- | --- | --- |
| **Account enumeration** | Find out which accounts exist. | Cannot prevent it if the application responds differently. |
| **Credential stuffing** | Try username/password pairs leaked from other services. | KDF protects the hash database if stolen; does not prevent password reuse at the login endpoint. |
| **Password spraying** | Try a few common passwords across many accounts. | KDF cost increases offline guessing cost; online requires rate limiting/MFA. |
| **Offline password cracking** | Guess passwords from a copy of password hashes. | Properly configured Argon2id/scrypt/bcrypt/PBKDF2 makes each guess resource-intensive. |
| **Phishing** | Trick users into revealing credentials. | KDF cannot prevent it; requires phishing-resistant MFA and other protections. |
| **User discovery via API** | Look up profiles, orders, invites, resets, or organizations. | KDF is usually unrelated; requires authorization and response policy. |

**Two different layers of defense:** password hashing protects secrets when the hash database is exposed; anti-enumeration protects account information from online observations. A system needs both.

## 2. What can an attacker observe?

It is not only message text. An attacker can send the same request with multiple identifiers and compare the following signals:

| Observation channel | Example of leakage |
| --- | --- |
| **HTTP status** | Existing account returns 401, non-existent account returns 404. |
| **Response body** | One branch says “wrong password”, the other says “email not found”. |
| **Response length/headers** | JSON has different fields, different Content-Length, redirects, or cookies. |
| **Timing** | Existing account runs Argon2id verify, non-existent account returns immediately. |
| **Retry/lockout** | Only real accounts get locked or receive 429 after several attempts. |
| **MFA challenge** | Account with MFA returns “OTP required”, another account returns “does not exist”. |
| **Registration** | “Email is already in use” confirms a real account. |
| **Password reset** | “Email sent” differs from “no account found”. |
| **Recovery/support** | Different error codes, ticket statuses, or processing times. |
| **Side effects** | Observable/predictable cookies, tokens, email/SMS, webhooks, or audit events. |

A system can use the exact same message text and still leak through status codes or timing. Therefore, it is necessary to examine the **entire observable behavior** of the endpoint, not just text strings in the UI.

## 3. Threat model and protection scope

Before choosing mitigations, define:

- **Attacker:** unauthenticated user, bot, normal account user, integration partner, or insider with limited privileges.
- **Data sources known to the attacker:** public email lists, company domains, predictable usernames, leaked data from other services.
- **Callable endpoints:** login, signup, password reset, account recovery, MFA enrollment, invite acceptance, user search, or public APIs.
- **Observation limits:** status/body/timing, quota, CAPTCHA, email/SMS side effects, redirects, and response headers.
- **Target accounts:** regular users, admins, service accounts, employees, VIP customers, or specific tenants.
- **Impact:** targeted phishing, credential stuffing, password spraying, social engineering, recovery flow abuse, or probing employee information.

Not every API needs to hide account existence in every context. For example, an authenticated administrator authorized to manage users may need to view account status. However, **public APIs or pre-authentication flows** should have a clear policy and not accidentally disclose status through errors.

### Design principles

1. **Generic response:** identical external responses for sensitive states.
2. **Comparable work:** avoid having the non-existent branch return instantaneously while the existing-account branch runs an expensive KDF.
3. **Consistent state transitions:** do not expose lockout, MFA, or account status via responses.
4. **Abuse resistance:** rate limiting by IP and normalized identifier, global system quota, KDF concurrency limit.
5. **Out-of-band delivery:** email/SMS are processed asynchronously; do not wait for delivery to decide the public response.
6. **Internal observability:** logs/metrics distinguish internal causes without exposing those details to the caller.
7. **Recovery without disclosure:** legitimate users have a way to recover their accounts, while attackers do not know whether an identifier exists.

## 4. Generic response for login

A login API should not reveal whether a username/email exists.

### Insecure behavior

~~~http
POST /login
Content-Type: application/json

{"email":"alice@example.test","password":"wrong"}
~~~

Account exists:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"INVALID_PASSWORD"}
~~~

Account does not exist:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error":"ACCOUNT_NOT_FOUND"}
~~~

The attacker does not need to measure timing; simply comparing error codes suffices.

### More appropriate behavior

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{"error":"INVALID_CREDENTIALS","message":"Invalid login credentials."}
~~~

Use the same public response for:

- Account does not exist.
- Incorrect password.
- Account is disabled/locked if policy requires hiding status.
- Credential is no longer valid.
- MFA cannot yet be completed, depending on flow design and information the caller is already permitted to know.

**Not every technical error must return 401.** If the DB/KMS/KDF backend is genuinely unavailable, the service may return a generic transient error such as 503. However, do not let a specific account return 503 while another returns 401 just because account state can be inferred from the dependency path. Service errors must be distinguished from mismatches, without disclosing account existence.

If KMS/pepper is only called in the existing-account branch while the dummy branch does not use KMS, a KMS outage can also create a timing/status side channel. When a required service dependency is unavailable, readiness/circuit breakers can be used to apply the same service-unavailable response across the entire affected request group; or an equivalent reviewed dependency path can be designed. Do not let the response depend on whether an identifier has an account.

### Response contract

- Status code, response body schema, and headers must be consistent across **invalid credential** cases.
- Do not return fields such as `account_exists`, `account_status`, `mfa_enabled`, or `password_expired` before the caller is authenticated and authorized to know.
- Do not include internal error codes, SQL errors, hash scheme/cost, or exception details in public responses.
- Do not redirect to different pages based on account state if redirects are observable.
- Do not cache sensitive responses in shared proxies; use an appropriate `Cache-Control`, typically `no-store` for auth responses.
- Localized content must not inadvertently use different phrasing for the same error group.

## 5. Timing side channel: why do non-existent accounts often respond faster?

For an existing account, the backend typically:

1. Normalizes the identifier.
2. Looks up the credential.
3. Reads the scheme, salt, and cost.
4. Runs Argon2id/bcrypt/scrypt/PBKDF2 verify.
5. Checks account state/MFA/session.

For a non-existent account, a naive implementation might return immediately after the DB lookup step. A difference of tens or hundreds of milliseconds can be measured across multiple requests, even with an identical response body.

~~~mermaid
sequenceDiagram
    participant A as Attacker
    participant API
    participant DB
    participant KDF

    A->>API: Login with existing email
    API->>DB: Lookup credential
    DB-->>API: Real hash
    API->>KDF: Verify Argon2id
    KDF-->>API: Mismatch after running KDF
    API-->>A: INVALID_CREDENTIALS

    A->>API: Login with non-existent email
    API->>DB: Lookup credential
    DB-->>API: No record
    Note over API: Naive implementation returns immediately
    API-->>A: INVALID_CREDENTIALS
~~~

Two responses may have identical JSON but different timing. An attacker can repeat requests, take the median/percentile, and filter network noise to infer existence.

### Measuring timing properly

- Use multiple trials in an authorized environment and compare **distributions**, not just a single request.
- Compare p50/p95 and confidence intervals per test group; median reduces outlier impact but does not prove constant-time behavior.
- Test from multiple networks/regions, with and without cache warm-up.
- Test existing accounts with different schemes/costs during migration phases.
- Test disabled/locked accounts, unverified emails, and MFA enrollment cases.
- Measure both response time and headers/body length/redirects; not only KDF duration.

Do not perform enumeration against real user accounts for testing; use **synthetic accounts and fake identifiers** in staging.

## 6. Dummy password verification to balance the non-existent branch

A common mitigation is to pre-generate a **dummy password hash** using the target KDF, and when an account does not exist, still invoke the verifier with the candidate password and that dummy hash. Thus, the “record not found” branch also performs KDF work at a cost roughly equivalent to the selected profile.

~~~text
if account exists and credential is eligible:
    verify(candidate_password, stored_hash)
else:
    verify(candidate_password, fixed_dummy_hash)

return generic_invalid_credentials
~~~

The dummy hash:

- Is generated **once during provisioning/deployment** using the standard password hashing library.
- Has a scheme/variant and cost close to the current common verification profile.
- Uses a random salt generated by the library when creating the hash.
- Must not be randomly regenerated per request, because generating a new hash itself alters cost/latency.
- Does not require storing the corresponding plaintext password; only the pre-generated encoded hash is needed.
- Must never be used to issue a session under any circumstances.
- When KDF policy changes, the dummy profile must be updated and compatibility-tested before rollout.

**A dummy hash is not a user's credential** and should not be inserted into the users table as a fake loginable account.

### Python example with argon2-cffi

The following example illustrates an application using only **one current Argon2id profile**. The dummy PHC is pre-provisioned with a high-entropy random password; that plaintext is not retained. The encoded hash can be configured because it is not a user's password.

~~~python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, e.g. 64 MiB; must be benchmarked.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

# Generated offline/at provisioning with the same policy, not per request.
DUMMY_ARGON2ID_PHC = load_validated_dummy_phc_from_config()


class PasswordVerifierUnavailable(Exception):
    pass


def verify_login_candidate(candidate_password, credential):
    eligible = (
        credential is not None
        and credential.login_allowed
        and credential.scheme == "argon2id"
        and credential.profile == "current"
    )

    # Non-existent account or password-login disallowed
    # still performs a dummy verify under the current profile.
    encoded_hash = (
        credential.encoded_hash
        if eligible
        else DUMMY_ARGON2ID_PHC
    )

    try:
        matched = hasher.verify(encoded_hash, candidate_password)
    except VerifyMismatchError:
        matched = False
    except (InvalidHashError, VerificationError) as exc:
        # Do not turn backend/format errors into password mismatch.
        raise PasswordVerifierUnavailable() from exc

    # Dummy hash must never produce a successful login.
    return bool(eligible and matched)
~~~

This is an **illustrative pattern**; repository/config/error interfaces must be completed for a real application. Key points:

- The dummy hash loader must verify that the scheme is **Argon2id**, parameters are within the allowlist, and it can be verified by the running library version.
- The snippet only illustrates a service with a single current Argon2id profile. If the system still allows legacy credentials, it must dispatch the legacy verifier per allowlist and preserve the exact stored input profile/cost; do not use this example to silently reject legacy accounts. Timing differences between profiles must be evaluated separately.
- If the dummy PHC is malformed or incompatible, readiness/health checks must detect it before serving logins.
- Do not catch all exceptions and return false; KMS/native binding/DB errors differ from a mismatch.
- Locked/disabled accounts can enter the dummy branch per policy so status is not leaked; never issue a session.
- Do not use this example as proof that all branches are constant-time; DB lookups, caches, queues, and networks still introduce timing variance.

### Limitations when the system has multiple legacy algorithms

During migration from bcrypt/PBKDF2/scrypt to Argon2id, **costs across credentials can differ**. An Argon2id dummy hash does not automatically balance against a faster bcrypt hash or PBKDF2 with a different iteration count. Attackers may infer profile or existence from the timing distribution.

Options to consider:

1. **Shorten legacy lifespan:** prioritize rehash-on-login upon successful verification and have a recovery plan for dormant accounts.
2. **Profile-aware workload equalization:** evaluate supported legacy profiles and add bounded work to reduce measurable disparity; must be benchmarked because it increases KDF work per request.
3. **Appropriate dummy profile:** maintain one or more dummy hashes for defined cohorts if needed, but never let the client choose the profile.
4. **Generic response + rate limit + monitoring:** always required, even when using a dummy hash.
5. **Do not claim absolute constant-time:** isolating network, database, queue, cache, and algorithm timing is hard; the goal is to reduce useful signal for attackers within the evaluated threat model.

Do not run every legacy dummy KDF on every request to try to achieve equal timing; the cost can become a DoS vector. Any equalization must be **resource-bounded and load-tested**.

## 7. Disabled, locked, and password-expired accounts

Account status can also leak if the backend handles states differently:

| Actual state | Leaky response | Appropriate public response |
| --- | --- | --- |
| Account does not exist | 404 ACCOUNT_NOT_FOUND | Invalid login credentials. |
| Wrong password | 401 WRONG_PASSWORD | Invalid login credentials. |
| Account disabled | 403 ACCOUNT_DISABLED | Generic response or approved generic guidance. |
| Account locked | 423 ACCOUNT_LOCKED | Generic response, controlled rate limiting. |
| Email not verified | 403 EMAIL_NOT_VERIFIED | Generic response; verification instructions only when appropriately authorized. |
| Password change required | 403 PASSWORD_EXPIRED | Do not reveal before proving possession; use a separate step-up flow. |

These are **public response rules**; they do not mean the backend forgets the actual state. Internally, account status must still be stored and session issuance properly denied.

### Should verification run for disabled accounts?

Depends on the threat model and policy. If a disabled account returns immediately while an active account runs Argon2id, an attacker can classify them. **Dummy KDF** can be executed for blocked states prior to password verification. For accounts with real credentials, some systems still run the real verify and only reject after checking account state, though this can leak via differing costs. Choices must be made and measured.

**Never issue a session solely because the password matched** when the account is locked/disabled, email is unverified per policy, or step-up is required. Anti-enumeration must not weaken authorization.

## 8. Account registration: avoiding “email already exists” messages

Signup often has very explicit responses:

~~~text
Email does not exist -> "Registration successful"
Email already exists -> "Email is already in use"
~~~

This provides a free email-list checking API.

### Generic response

Example:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If this address is eligible, you will receive further instructions."
}
~~~

This response can be used both when a new account is created and when the email already has an account, depending on product design. If the email already exists, the system can send generic login/recovery instructions to the rightful owner, while avoiding email spam or leaking information to the requester.

### Backend handling

- Normalize email/username according to a **consistent identifier rule** before lookup; do not arbitrarily apply email-provider-specific rules such as stripping dots or removing plus-tags unless the system defines them that way.
- Place a unique constraint in the database to prevent two concurrent signup requests from creating two accounts with the same identifier.
- Handle conflicts internally and then return the generic public response.
- Send emails via an **asynchronous outbox/worker**; do not wait for SMTP or provider responses before returning.
- Rate limit signup by IP, normalized identifier, and abuse signals; do not use differing responses to indicate account existence.
- Do not hash a password for a duplicate account and discard it unnecessarily; useless KDF work can cause DoS. If branches differ in timing, address it with response policy and measured workload.
- Do not issue an activation token for an existing account just because an attacker submitted the victim's email.

### Signup race conditions

Two requests with the same email can simultaneously pass the “does not exist” check. The **unique constraint** must be the final arbiter. If one request wins and the other hits a conflict, both public responses remain identical; do not send two invitations or leave a half-built state.

## 9. Forgot password / reset: always respond identically

Password reset is a common enumeration endpoint because users typically submit an email and the system knows clearly whether an account exists.

### Public response

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If the account is eligible, recovery instructions will be sent."
}
~~~

Return the same status/body for:

- Email has no account.
- Email has an account and is eligible for reset.
- Account is disabled or restricted from recovery.
- A request was already sent previously and is in cooldown.

Rate-limited or dependency-error cases may require distinct responses per service policy, but avoid distinct error codes tied to account existence. Do not return the reset token, link, or email delivery status in the response.

### Secure processing flow

1. Validate input structure and length limits.
2. Normalize the identifier according to defined rules.
3. Rate limit by IP and protected identifier (e.g., HMAC of the normalized identifier in the limiter); do not use raw email as a metric label.
4. Create an internal request/event with a unique ID; **do not generate a token for non-existent accounts**.
5. If the account exists and policy permits, generate a random reset token via CSPRNG, and store the **token digest** along with expiry/consumed/revision.
6. Write the notification/outbox record inside the transaction; send asynchronously.
7. Return the generic response without waiting on the email provider.
8. When the token is redeemed, verify expiry, one-time consumption, and account revision in a transaction; replace the password using Argon2id (or current policy) with a fresh salt.
9. Revoke other tokens/sessions per policy and increment credential revision/session epoch.
10. Write an audit event containing no token or password.

**Do not store plaintext reset tokens in the database/logs.** A common choice is a high-entropy token delivered to the user over a verified channel, storing only the digest for comparison. Tokens must be time-limited, single-use, and bound to the right account/action.

### Avoiding side channels via email delivery

Do not send email synchronously and return the response after the provider finishes. Existing accounts may take 200 ms to several seconds, while non-existent accounts return immediately. Instead:

- Write an outbox event and return the response within the designed SLA.
- Worker processes email asynchronously with retry/backoff and deduplication.
- Do not put raw reset tokens in metrics/logs; if a link is needed in email, only the worker has access to the secret for the required duration.
- Do not expose a public API to check whether an email was sent to a specific address.
- Bounce/complaint feedback from the email provider must not be surfaced back to an unauthenticated requester.

## 10. Account recovery, MFA, and security info changes

These flows can reveal even more than login:

- “This account has MFA enabled.”
- “No matching phone number.”
- “Recovery code is invalid because the account does not exist.”
- “You have not registered a passkey.”
- “The new email address belongs to another account.”

| Flow | What to avoid disclosing | Handling approach |
| --- | --- | --- |
| MFA challenge | Whether the account has MFA enabled before sufficient authentication. | Use generic responses/flows; display methods only after an appropriate verification step. |
| Recovery code | Whether the user has registered recovery codes. | Do not disclose status; verify against account context and one-time policy. |
| Passkey/WebAuthn | Whether a credential exists for the email/username. | Use discoverable/conditional UI and responses that do not leak account registry; follow protocol specs. |
| Add/change email | New email is already used by someone else. | Generic response and ownership verification; do not reveal the current account owner. |
| Change phone number | Whether the number has an account. | Do not expose a public lookup API; verify channel and authorization. |
| Invite acceptance | Which tenant/account the email belongs to. | Scoped/expiring invite token, generic response prior to authentication. |

**Once the user is authenticated and authorized**, the application may need to show registered MFA methods or account profile details. That requires authorization, appropriate step-up, and tenant controls. The goal is not to hide everything from the rightful owner, but to avoid disclosing it to callers who have not proven authorization.

### MFA does not replace anti-enumeration

MFA reduces the risk of password-only takeover, but attackers can still use account enumeration to pick victims, target phishing, or trigger OTP spam. Do not send push/SMS on every repeated request; enforce rate limits, anti-fatigue, challenge binding, and send caps.

## 11. Identifier normalization: identifiers must be handled consistently

If login normalizes emails differently from signup or password reset, the system may create two different representations for the same account, or introduce another side channel via “invalid email” errors.

Principles:

- Clearly define canonicalization for each identifier type.
- For email, the domain can be normalized per DNS/IDNA rules; the local-part has its own rules and should not be arbitrarily lowercased or stripped of dots based on provider assumptions.
- For username, explicitly decide case sensitivity, Unicode support, and handling of confusable characters.
- Use the exact same logic across registration, login, recovery, and uniqueness constraints.
- Do not automatically normalize **passwords** using identifier rules; the password input profile must follow the defined and versioned password policy.
- Enforce input size limits before lookup/KDF to prevent oversized requests from causing DoS.
- Do not return differing errors that could confirm an identifier exists merely because it uses a different Unicode form.

### HMAC identifier for rate-limit keys

Limiters can use a derived key instead of raw email:

~~~text
normalized_identifier
  -> HMAC(server_limiter_key, normalized_identifier)
  -> rate_limit_key
~~~

The HMAC key must be protected and versioned; do not use plain `SHA-256(identifier)` if emails/usernames are guessable and an attacker could perform dictionary lookups. This HMAC is only a **pseudonymous limiter key**, not absolute anonymization; retention and access controls are still required.

## 12. Rate limiting and automated enumeration defense

Generic responses reduce signal but do not stop attackers from sending millions of requests. Multi-layered rate limiting is needed:

1. **IP/network:** throttle requests from a single source, accounting for proxies/NAT and IP spoofing via untrusted headers.
2. **Normalized identifier:** limit login/reset attempts for the same identifier even when the account does not exist yet.
3. **Device/session risk:** legitimately collected and bounded risk signals.
4. **Global endpoint budget:** protect DB, KDF, email/SMS providers, and queues.
5. **KDF concurrency:** cap concurrent Argon2id/scrypt verifications, with bounded queues and timeouts.
6. **Step-up/challenge:** trigger only per policy/risk, avoiding disclosure of account-specific state.
7. **Progressive response:** apply 429/cooldown under rules that do not distinguish existing accounts; avoid permanent lockouts that let attackers DoS victims.

### Be careful with account lockout

If only existing accounts have lockout counters and return 423, attackers can enumerate accounts while simultaneously locking out victims. Identifier-based rate limiting can be applied even for non-existent identifiers, combined with IP/global/device risk and progressive delays. Do not build a mechanism where knowing an email lets an attacker lock a victim's account permanently.

**Rate limiting must not depend solely on Redis.** When Redis fails over or loses counters, edge/local fallbacks and KDF budgets are still needed. Degraded mode must remain bounded; never drop all controls just to keep the login endpoint returning 200.

## 13. Do not confuse generic responses with constant-time

A generic response hides only **part** of the information. No single generic message automatically turns the whole system into constant-time.

| Control | Solves | Does not fully solve |
| --- | --- | --- |
| Generic status/body | Prevents direct distinction by response. | Timing, email side effects, rate-limit differences. |
| Dummy KDF verify | Reduces gap between missing account and KDF verify. | DB/cache/network, multiple legacy costs, queue contention. |
| Rate limit | Reduces measurement attempts and abuse. | A clear signal can still leak within a few requests. |
| Async email/outbox | Reduces timing from provider delivery. | Bounce/notification abuse if flow is poorly designed. |
| Uniform lockout/step-up policy | Reduces account status leaks. | Does not replace real authorization/MFA. |
| Constant-time byte comparison | Reduces timing leakage when comparing fixed-length digests. | Does not make the entire login flow constant-time. |

**Do not hand-roll a hash comparison function with a regular byte loop** and treat it as timing-safe. Use the password hashing library's verify API; for raw digests needing byte comparison, use an appropriate constant-time primitive after validating format and length.

**Do not rely on random sleep as a primary defense.** Random delays may hinder short-term measurement, but attackers can collect multiple samples; they also tie up waiting resources and increase DoS risk. Workload equalization, generic responses, rate limits, and observability are the primary layers.

## 14. Internal logs and telemetry: distinguish errors without external leakage

Externally a generic error can be returned, while the backend must still distinguish causes for operations:

~~~text
auth_login_outcome{result="invalid_credentials"}
auth_login_outcome{result="rate_limited"}
auth_login_outcome{result="dependency_error"}
auth_login_outcome{result="mfa_pending"}
auth_login_outcome{result="session_issued"}

auth_enumeration_dummy_verify_total
auth_password_verify_duration_seconds
auth_rate_limit_decision_total
auth_recovery_request_total
auth_recovery_delivery_total
~~~

These metrics are illustrative names only. Labels must be bounded enums and must not contain email, username, IP, session ID, token, password, PHC hash, or exception text. Do not attach `account_exists=true/false` labels to broadly accessible metric systems.

### Safe event log

~~~json
{
  "event": "auth.login.terminal",
  "correlation_id": "opaque-request-id",
  "result": "invalid_credentials",
  "auth_method": "password",
  "kdf_scheme": "argon2id",
  "risk_action": "normal",
  "timestamp": "2026-11-29T10:00:00Z"
}
~~~

This is an illustrative event. If a user reference is needed for investigation, use a controlled internal identifier in a **separate audit store** with ACLs and retention; do not put it in metric labels. Do not log request bodies, normalized passwords, reset tokens, or encoded hashes.

### Distinguishing internal outcomes

- **invalid_credentials:** generic response for non-existent/wrong password per policy.
- **account_policy_denied:** account is disabled/locked without disclosing to the caller.
- **verifier_error:** malformed PHC, unsupported scheme, broken KDF native provider.
- **dependency_error:** DB/KMS/session store unresponsive.
- **rate_limited:** blocked by anti-abuse policy.
- **mfa_stepup_required:** password passed, MFA step remaining.
- **session_issued:** authentication completed and session issued.

Do not merge `verifier_error` into `invalid_credentials`; doing so can cause a library outage to be mistaken for user mistyping, triggering account lockouts and slowing incident response.

## 15. Testing account enumeration in a controlled environment

Test using **synthetic accounts**, not customer or employee email lists. Prepare:

- A group of fake identifiers with test accounts, Argon2id hashes, and active status.
- A group of fake identifiers with no record.
- Optionally add disabled/locked, MFA-enabled, and legacy-credential accounts to check disparities.
- Same request type, same candidate password, same client, and same network path.

### Test matrix

| Case | Expected public response | What to verify |
| --- | --- | --- |
| Existing account, wrong password | Generic invalid credentials. | KDF verify executed and internal result is mismatch. |
| Non-existent account | Same generic invalid credentials. | Dummy KDF or equalization; no obvious early return. |
| Disabled account | Do not expose disabled status prior to auth. | No session issued; response/timing evaluated. |
| Locked account | Do not expose lockout by identifier. | Consistent rate limit/cooldown; prevents attacker locking victim. |
| MFA-enabled account | Do not expose MFA enrollment before allowed step. | No session issued while MFA is incomplete. |
| Signup new email | Generic response. | Account created per policy, async email. |
| Signup existing email | Same signup response. | Unique constraint enforced, no stray invitation sent. |
| Password reset new email | Generic “if eligible” response. | No token created for non-existent user, no delivery timing leak. |
| Password reset existing account | Same response. | Token digest/expiry/one-time; async email worker. |
| Recovery code wrong/non-existent | No distinction of account status. | No code replay, no MFA bypass. |
| Rate limiter blocks | Same policy response for existing/non-existent identifier. | Not only real accounts get throttled. |
| Redis/KMS/DB outage | Generic service error per policy. | Dependency error does not become mismatch or bypass. |
| Identifier Unicode/case variation | Outcome follows canonicalization policy. | Does not create aliases or side channels. |
| Header/body/redirect | No difference by account existence within equivalent error group. | Status, length, headers, cookies, cache behavior. |

### Timing testing

- Run many samples per group and **randomize request order** to reduce load/time-of-day bias.
- Use the same candidate password and client type.
- Measure median, p95, and full distribution; do not look at averages alone.
- Repeat under warm/cold caches, under concurrency, and after failover.
- Test legacy profiles separately; current Argon2id and legacy bcrypt can produce different timings.
- Use statistics to identify practically meaningful differences, but do not claim constant-time merely because two medians are close.

**There is no universal timing threshold** applicable across all networks. The goal is to reduce classifiability within the threat model combined with rate limiting, not to guarantee every response takes an identical number of microseconds.

### Testing side effects

Beyond HTTP, verify:

- Email/SMS is sent only in valid cases, not synchronously leaking timing.
- No reset token appears in responses/logs.
- Cookies/redirects/`Location` do not vary by status.
- CAPTCHA/risk challenges do not inadvertently appear only for existing accounts.
- Metrics/traces do not contain identifiers or passwords.
- Error tracking does not capture exceptions containing PHC strings.

## 16. Practical scenario: password reset API leaks email list

A service returns generic JSON, but when an email has an account it calls SMTP directly before returning the response. Non-existent emails return in 25 ms; existing emails return in 450 ms. An attacker sends the same request repeatedly, takes the median, and builds a list of valid emails.

### How to fix

1. Return the same **202 Accepted** and identical response body for every syntactically valid email.
2. Normalize identifiers under the same policy as signup/login.
3. Rate limit by IP and identifier HMAC; apply a global quota for reset/email provider.
4. Only when the account exists and policy allows, generate a random token and store its digest, expiry, and consumed state.
5. Write the notification event to the outbox inside the transaction; return the response without waiting on SMTP.
6. Worker sends email post-commit; retry with deduplication, never log raw tokens.
7. Do not provide a public endpoint asking “was this email sent?”.
8. Track delivery failures internally without reflecting account state back to the requester.
9. Test with synthetic accounts and non-accounts across response, timing, and side effects.
10. Verify one-time reset token consumption, session revocation, and new Argon2id password hash.

**Do not generate fake tokens and send emails to every address just to equalize timing.** That causes spam, increases provider cost, and can harass real users. Instead, process asynchronously and control responses and queues appropriately.

## 17. Production checklist

1. **Identify pre-authentication endpoints** that can disclose account existence: login, signup, reset, recovery, MFA, invite, and lookup.
2. **Use generic responses** for equivalent invalid-credential states; keep status/body/headers/redirects consistent.
3. **Measure timing side channels**, not just message wording; use synthetic accounts and multiple samples.
4. **Use dummy KDF verification** for non-existent account or blocked-state branches where appropriate, with pre-provisioned hashes and benchmarked cost.
5. **Assess legacy hash heterogeneity**; a dummy Argon2id hash does not automatically balance legacy bcrypt/PBKDF2/scrypt.
6. **Do not call SMTP/SMS synchronously** inside reset/signup requests; use an outbox and asynchronous worker.
7. **Random reset tokens, stored as digests, with expiry and one-time consumption**; update password hash/revision/session epoch atomically per policy.
8. **Multi-layer rate limiting** by IP, normalized identifier, global endpoint, and KDF concurrency; keep bounded fallbacks when Redis fails.
9. **Do not let account lockout become a DoS tool**; cooldown/step-up must not disclose account state.
10. **Do not return MFA enrollment/account status** before the caller proves appropriate authorization.
11. **Consistent identifier canonicalization** across registration/login/reset; do not arbitrarily apply provider-specific email rules.
12. **Separate internal and public outcomes**: mismatch differs from verifier/backend error, while public responses never leak account existence.
13. **Do not log or label metrics with** passwords, emails, usernames, full IPs, PHC hashes, salts/digests, peppers, or reset/session tokens.
14. **Test headers/body/length/redirects/cookies/timing/side effects**, not only status codes.
15. **Test multi-instance/failover** so limiters, dummy hashes, and response policies remain consistent.
16. **Keep password hashing compliant with policy**: Argon2id preferred where suitable, CSPRNG salt, benchmarked cost; never substitute SHA-256 to save time.
17. **Provide secure recovery** for real users and locked/disabled accounts; anti-enumeration must not become permanent lockout.
18. **Review telemetry/audit access and retention**; synthetic secret tests must confirm no data leaks through pipelines.

**Key takeaway:** Account enumeration exploits differences in how an application responds to identifiers with and without an account. It requires **generic responses, reasonably comparable workloads, rate limiting, asynchronous email handling, protected MFA/recovery flows, and privacy-preserving telemetry**. Dummy Argon2id verification is a useful layer, but it does not produce absolute constant-time behavior, especially with multiple legacy schemes/costs. Password hashing defends against offline guessing; anti-enumeration must be designed across the entire online authentication flow.

**References:** [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), [OWASP Registration and Account Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Registration_and_Account_Management_Cheat_Sheet.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Always verify APIs, KDF parameters, and response behavior on your system's exact library and infrastructure versions.
