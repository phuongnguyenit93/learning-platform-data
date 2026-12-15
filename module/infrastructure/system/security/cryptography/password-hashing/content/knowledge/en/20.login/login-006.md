# Non-Leaking Error Messages

When a login attempt fails, an application needs to tell the user that **authentication could not be completed**. However, messages like "This email does not exist," "Incorrect password for this account," "Account is locked," or "MFA is enabled on this account" leak extra information to someone who has not yet proven ownership. Adversaries can exploit those differences for **account enumeration**, building target lists, or mapping a victim's security configuration.

**Non-leaking error messages** are a design pattern where external responses disclose only what is needed for users to proceed safely, while **detailed causes are classified and monitored server-side**. The goal is not hiding every outage or forcing users to guess blindly, but **preventing the login screen from becoming an account and security-state lookup oracle**.

This lesson belongs to the **Login** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The topic connects with storing and verifying passwords via **Argon2id, bcrypt, scrypt, or PBKDF2**, using unique salts, tuning cost, upgrading hashes, and securing login flows. A strong password hash slows **offline** guessing far better than a fast hash, yet it **does not prevent information leaks** from the login API or UI. One-way password verification also differs fundamentally from encrypting passwords so they can be decrypted back to plaintext.

> **Core principle:** prior to sufficient authentication, **"account not found" and "incorrect password" should produce equivalent public responses**, without letting headers, status codes, processing times, recovery behaviors, or MFA branches unintentionally expose noticeable differences. Truly **different classes of failures** such as server unavailability may warrant different messages, yet must still avoid revealing secrets or account-specific states.

## 1. What do attackers want to learn from login errors?

Suppose someone holds a list of employee emails for an organization. They try logging into each email with a wrong password. If the system responds:

```text
email_a@example.test -> "User not found"
email_b@example.test -> "Incorrect password"
email_c@example.test -> "Account temporarily locked"
```

then without knowing a single real password, the attacker can deduce which emails correspond to accounts and which are locked. That intelligence feeds target selection for **credential stuffing**, phishing, account-recovery harassment, or further attacks.

| Leaked detail | Why is it valuable to an attacker? | Example leak source |
| --- | --- | --- |
| **Whether an account exists** | Validates target username/email lists | "Email not found" vs. "Wrong password" |
| **Disabled/locked status** | Reveals operational state and policies | Distinct response for locked accounts |
| **Whether MFA is enabled** | Exposes part of the auth configuration | Showing MFA prompt before verifying password |
| **Password right, other check wrong** | Reveals validity of one factor prematurely | "Password correct but insufficient permissions" on public branch |
| **Hash algorithm or version** | Hints at legacy systems or weak configs | Returning `Invalid bcrypt salt`, `Argon2 decode failed` |
| **Backend health/details** | Aids infrastructure fingerprinting or tampering | Stack traces, DB table names, KMS endpoints, library versions |

Severity depends on context. A public social service with user profiles might already expose some identifiers publicly, yet that **still does not mean** the login endpoint should leak password status, MFA enrollment, or lock states.

## 2. How should failed login messages be phrased?

For **initial credential verification failures**, use a generic response such as:

> **"Invalid login credentials. Please check your details or use account recovery."**

This wording does not confirm whether the email exists, whether the password matched, or whether the account is locked. Copy can be tailored concisely for real users and UIs, provided it **never varies based on account existence or sensitive check outcomes**.

| Public messages to avoid pre-authentication | Better alternatives |
| --- | --- |
| "Email is not registered." | "Invalid login credentials." |
| "Email valid, wrong password." | "Invalid login credentials." |
| "Password matched, but account is locked." | Response confirming neither password nor status; safe support guidance |
| "This account must sign in with Google." | Guidance on login methods that does not create unauthorized account lookup |
| "No MFA is enabled for this email." | Never disclose MFA state before required authentication factors succeed |
| "Wrong password attempt 4, 1 left before locking email X." | Optional generic warning about attempt limits; never expose per-account counters |

**Being user-friendly does not require exposing internal failure causes.** Applications can offer "Forgot password?", "Try another sign-in method," or "Contact support" links to **everyone**, rather than displaying them conditionally when a username exists.

### When is more specific information appropriate?

Once the user proves ownership through an appropriate authentication step, the system can present information needed to **complete the next step**. For example, after the password verifies and the login enters a **limited pre-session state**, the UI can prompt for an MFA code.

Even then, specific disclosures about lock states, permissions, or security-check reasons must align with policy and threat model. **Knowing a password does not always prove full identity**: passwords can be stolen, requiring MFA or additional recovery steps.

## 3. A generic message is not enough if the API leaks via other channels

Attackers do not read only UI **text**. They inspect HTTP responses and application behavior:

| Observation channel | How leaks occur even with identical text |
| --- | --- |
| **HTTP status** | Missing account returns `404`, wrong password returns `401` |
| **Response body** | Both branches share text, yet differ in `errorCode`, `reason`, or `userExists` |
| **Response length/format** | One branch returns short JSON while the other includes metadata or recovery URLs only for real accounts |
| **HTTP headers** | `X-Account-State`, `Retry-After`, `Location`, `WWW-Authenticate`, or `Set-Cookie` differ by account existence |
| **Redirects** | One branch redirects to an "account disabled" page while the other stays on the form |
| **Response timing** | Missing username skips password KDF; existing username runs Argon2id/PBKDF2 |
| **Side requests** | Calling MFA APIs, loading avatars, org logos, or device metadata only when username exists |
| **Rate limit/lockout** | Counters or lock states returned only for real accounts |
| **Email/SMS** | "Forgot password" responds differently depending on account existence |

Therefore, **test actual responses at the HTTP layer**, not just UI component copy.

### Example standardized response for invalid credentials

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{
  "code": "AUTHENTICATION_FAILED",
  "message": "Invalid login credentials."
}
```

In this example, **both non-existent usernames and wrong passwords** use the same `401` and identical response structure. A server-generated random `request_id` may vary per request for support tracing, **provided it never encodes account status**. Never return internal details like `reason: "USER_NOT_FOUND"` or `hash_type: "legacy_pbkdf2"` to clients.

`401` is just a common choice for login APIs. Form-based web apps may use other status/redirect semantics if protocol requires, **provided obscured failure cases remain consistent**. Do not assume "returning `200` for every error" is automatically safe: it can break HTTP semantics, monitoring, and client logic without fixing timing channels.

## 4. Internal error classification vs. external responses

A well-designed system **distinguishes causes internally for operations**, while **minimizing public disclosure** before authentication.

| Internal outcome | Suggested public response | Server-side handling |
| --- | --- | --- |
| Username/email not found | Generic credential error | Record failure under data-protection rules |
| Username exists, wrong password | Generic credential error | Increment anti-brute-force signals per policy |
| Account locked or disabled pre-auth | Do not confirm account status without authorization | Enforce lock policy; show only safe recovery guidance |
| Corrupted hash or unsupported format | Never expose algorithm/hash details | **Fail closed**; log technical incident, consider recovery/reset |
| Pepper/KMS or verifier unavailable | Service disruption message if infra outage | Monitor, alert, never skip verification |
| Password matched, MFA incomplete | Transition to **controlled additional auth step** | Issue temporary limited auth state only, never full session |
| Invalid MFA code | Appropriate error within established temporary MFA session | Rate-limit MFA codes, never leak factor secrets |
| Too many requests / limit exceeded | Slow down or try later message | Throttle using signals that do not leak accounts |
| Malformed syntax or oversized payload | Public input validation error | Reject before KDF to avoid wasted allocations |

**Do not force every single error to emit the exact same sentence.** Backend unavailability differs from wrong credentials. If the DB or KMS goes down, returning **`503 Service Unavailable`** with "Service temporarily unavailable" is appropriate; if rate-limited, **`429 Too Many Requests`** works. Just ensure those distinctions **cannot become an account-existence oracle**, such as firing `429` exclusively on real account records while leaving non-existent identifiers unguarded.

The guiding rule is **distinguishing by legitimate public failure category, never by hidden account secrets**. Meanwhile, every KDF/parse/secret error must **deny access**—never fall back to weak algorithms or default to `success`.

## 5. Timing leaks: account enumeration

A classic design flaw:

```python
# PSEUDOCODE: example with execution-path timing leak risk.
def login_naive(identifier, candidate):
    user = users.find_by_identifier(identifier)
    if user is None:
        return auth_failure()  # Skips KDF completely.

    if not verify_password(candidate, user.password_hash):
        return auth_failure()  # Runs CPU/RAM-intensive KDF.

    return finish_login(user)
```

Both branches return the **exact same text**, yet their execution paths diverge:

- For non-existent accounts, the server runs only a DB lookup and fails.
- For existing accounts, the server may execute Argon2id needing tens of MiB of RAM, high-cost bcrypt, or hundreds of thousands of PBKDF2 rounds.

Timing differences are not observable in every environment; networks, CPU schedulers, caches, and queues add noise. Still, if an attacker can repeat enough requests to extract statistical signal, that creates an **account enumeration channel**.

### Dummy hash: narrowing the gap, not magic

One option is keeping a **valid precomputed dummy KDF record** to run verification for missing usernames:

```text
Lookup user by normalized identifier
             |
             +-- User exists -> verify candidate against real password record
             |
             +-- Missing     -> verify candidate against dummy password record
             |
             v
Allow login only if real user + valid verify + all other policy checks pass
```

A dummy hash is the **hash of a random placeholder password never used by any real account**, prepared ahead of time rather than regenerated per request. The goal is making both paths execute comparable KDF work; **never let a dummy verification match grant a session for a missing identifier**.

**Key limitations:**

1. If the DB holds both **legacy bcrypt** and **new Argon2id**, records carry differing costs. A single dummy hash cannot match every account's latency.
2. KDFs consume CPU/RAM; running an expensive dummy hash for arbitrary random usernames enables **DoS** if rate limiting and concurrent verification caps are absent.
3. DB lookup speeds, cache hits/misses, MFA branches, JSON formatting, and auxiliary calls can still diverge.
4. "Roughly comparable" timing must be **measured on real infrastructure**, never advertised as making the whole HTTP request constant-time.

Not every system needs a dummy hash; weigh account enumeration risk, plausible attack scale, and operational capacity. Yet **generic responses + anti-abuse + timing review** are essential controls.

## 6. Constant-time comparison does not solve the whole problem

In password hash verification, stopping at the first differing byte can make timing depend on content:

```python
# ANTI-PATTERN if used to compare sensitive authentication values.
def byte_equal_early_exit(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if x != y:
            return False
    return True
```

When manually comparing PBKDF2 or scrypt **derived keys**, use an appropriate primitive like `hmac.compare_digest()` on type- and length-checked output bytes. For Argon2id and bcrypt, use the **library's verifier API** (such as `PasswordHasher.verify()` or `bcrypt.checkpw()`), rather than re-hashing and comparing strings.

```python
import hmac

def compare_fixed_length_keys(candidate: bytes, stored: bytes) -> bool:
    if len(candidate) != 32 or len(stored) != 32:
        return False
    return hmac.compare_digest(candidate, stored)
```

Near-constant-time comparison mainly reduces **byte-content leakage**, not whole-endpoint constant time. Everything else still varies: username existence, hash parsing, legacy algorithms, costs, account states, and subsequent auth steps.

**Do not automatically claim** an attacker can recover a password character-by-character solely because a hash comparison exits early: KDF outputs derive from the candidate password, not arbitrary bytes directly controlled by an attacker. Still, always use proper comparison primitives to prevent leaks across protocols like MACs or tokens where inputs are controlled differently.

## 7. Error messages must match each authentication stage

"Non-leaking" does not mean emitting one identical string for the entire journey. Systems need **clear authentication states**, never granting full access after completing only one step.

```mermaid
flowchart TD
    A["Receive login request"] --> B{"Valid request / within limits?"}
    B -->|No| C["Input or limit error without leaking account"]
    B -->|Yes| D["Find record and run KDF verify"]
    D -->|Invalid| E["Generic credential error"]
    D -->|Valid| F{"MFA / extra checks required?"}
    F -->|Yes| G["Create temporary auth state, no full session"]
    G --> H["Verify additional factor"]
    H -->|Wrong| I["MFA error within allowed flow, attempt-limited"]
    H -->|Right| J["Decide session / access issuance"]
    F -->|No| J
```

### Before the correct password is known

Avoid revealing account existence, lock states, forced login methods, or MFA enrollment. Display generic guidance such as "Check your details or use account recovery" uniformly to all users.

### After the password has been verified

In many applications, the flow transitions to MFA using a **temporary authentication state bounded in time and scope**. Never issue a full-privilege session token first and ask for MFA afterward; that is an **authentication bypass vulnerability**, not merely a wording issue.

### After full authentication

The application can show specific information appropriate to the granted permissions, such as prompts to update auth methods or change passwords. Even then, never display password hashes, salts, peppers, secret keys, or internal KDF details to regular users.

Notifying an owner about a locked account helps legitimate users, yet **timing and delivery channel** must be designed so it cannot become a public lookup tool. For sensitive incidents, communicating through a verified channel or controlled support workflow is safer.

## 8. Forgot-password and account recovery can also leak

An application may fix its login screen yet still leak account existence at `/forgot-password`:

```text
POST /forgot-password { email: "person@example.test" }

No account   -> "Email is not registered."
Account exists -> "Reset link sent."
```

A better response:

> "If the provided information matches an eligible account, we will send recovery instructions via the registered channel."

Use this phrasing consistently **whether the account exists or not**. Meanwhile, the server only dispatches real emails/SMS when a qualifying account exists and policy allows; never email arbitrary addresses just to "look identical."

**Additional risks to address:**

- Timing diverges if the system sends emails **synchronously** for real accounts while doing nothing for missing ones. Use queues and measured responses without promising identical wall-clock times.
- Reset endpoints can be abused for **email bombing/harassment**. Apply rate limits, deduplication, and monitoring.
- Reset tokens must have **sufficient entropy, bounded lifetime, single-use enforcement**, purpose binding, and never appear in logs or untrusted URL referrers.
- Divergent responses in "change password," "invite user," "verify email," or signup APIs can also reveal account existence. Audit the **entire lifecycle**, not a single page.

**No obfuscation is perfect if the product publicly lists users or announces "email already taken" on signup.** When anti-enumeration is required, design signup, verification, and recovery coherently rather than patching login copy alone.

## 9. Rate limiting, account lockout, and limit messages

Failed logins require **online guessing** defenses. Yet throttling mechanisms themselves can create unwanted signals if they operate only on real usernames.

| Design | Risk | Improvement |
| --- | --- | --- |
| After 5 wrong tries on real email, return "Account locked"; missing emails always return generic error | Leaks account existence and lock status | Separate internal tracking; limits and public responses must not form an oracle |
| Rate limit solely by IP | Distributed botnets/proxies easily evade | Combine multiple signals, anomaly detection, and resource budgets |
| Rate limit solely by real usernames | Outsiders probe to detect accounts; targeted lockouts | Key by normalized identifier and client signals without conditioning on successful lookup |
| Crank KDF cost extremely high instead of rate limiting | Server exhausts itself and invites DoS | Tune KDF, cap concurrency, rate limit, and bound queues |
| Show remaining wrong attempts pre-authentication | Discloses account state | Generic warnings or show specifics only after adequate authentication |

Regarding HTTP status codes, `429 Too Many Requests` and `Retry-After` headers are useful when rate limiting. However, **conditions triggering 429 must never distinguish "account exists" from "no account"**. Policies keyed on client, network, or normalized identifier help mitigate this. Never promise every request always shares one status code: what matters is that status **never depends on the secret being protected**.

Login throttling must account for **attackers intentionally locking victims out**. Mitigations include backoff, risk-based controls, additional verification, and safe support channels; never treat a burst of wrong passwords as reason to publicize account status.

## 10. Strong KDFs can still have weak error handling

Password KDFs play a specific role in defense:

| Algorithm | Role in storing/verifying passwords | Details errors must never reveal |
| --- | --- | --- |
| **Argon2id** | Memory-hard password hashing; configurable memory `m`, passes `t`, lanes `p` | Account's historical `m/t/p`, corrupt PHC string, parse error details |
| **bcrypt** | Salted, costed password hashing; many implementations cap at **72 bytes** | Prefix/cost and "invalid salt" details tied to an account |
| **scrypt** | Password KDF with `N/r/p` and memory cost | Failing parameters, distinguishing legacy accounts in responses |
| **PBKDF2** | Iterated HMAC/PRF KDF with iteration count and unique salt | Account iteration count, PRF used, record format errors |

A good KDF always pairs with a **unique random salt** generated by a CSPRNG/library. During verification, the application must reuse the record's **stored salt and parameters**, never generating a new salt and comparing two random hashes.

**Crucially:** when a record is malformed, libraries raise distinct exceptions like `InvalidHashError` or `VerificationError` in Argon2id, invalid-salt errors in bcrypt, or resource errors in PBKDF2/scrypt. **Never forward raw exceptions to clients.** Internally distinguish wrong passwords, corrupted records, and infrastructure failures for safe handling; externally disclose only the failure category useful to the user.

Never skip **cost validation** in the name of reducing timing variance: attackers must not supply arbitrary `memory_cost`, `iterations`, or `dkLen` forcing huge RAM/CPU allocations. Stored hashes must also pass schema and cost bounds before the KDF runs.

### KDFs and encryption solve different problems

AES encryption lets a keyholder **decrypt** data; password hashing **verifies** without retaining recoverable plaintext. Never handle login errors by decrypting a stored password to compare strings, and never expose plaintext or decrypted values in error messages.

If **pepper** is part of the hash design, manage it as a server-side secret; public errors must never expose peppers, sensitive key IDs, specific KMS faults, or which secret version an account uses. Broken keys or missing pepper versions must **fail closed** and trigger investigation—never skip verification to let users sign in.

## 11. Application-level login error handling pattern

The following snippet is **Python-style pseudocode** illustrating how to separate internal decisions from public messages. It is not runnable as-is: `users`, `verifier`, `rate_limits`, `audit`, and `auth_flow` represent system components that must be designed, built, and tested independently.

```python
GENERIC_AUTH_ERROR = {
    "code": "AUTHENTICATION_FAILED",
    "message": "Invalid login credentials.",
}


def login(identifier, candidate_password, request_context):
    # Validate against PUBLIC schema, bound request size.
    if not valid_request_shape(identifier, candidate_password):
        return public_input_error()  # Independent of account existence.

    normalized = normalize_identifier(identifier)

    # Rate-limit policy must not become an account oracle.
    if rate_limits.blocked(normalized, request_context):
        audit.record("LOGIN_THROTTLED", request_context)
        return public_retry_later()

    try:
        user = users.find(normalized)

        # Precomputed, load-bounded valid dummy record.
        selected_hash = (
            user.password_hash if user is not None
            else auth_config.dummy_password_hash
        )

        password_ok = verifier.verify(selected_hash, candidate_password)

    except InvalidStoredHash:
        # Corrupted data: reject, record internal incident without raw hash.
        audit.record("AUTH_RECORD_INVALID", request_context)
        return public_auth_error(GENERIC_AUTH_ERROR)
    except AuthBackendUnavailable:
        # Never treat backend outages as wrong password or success.
        audit.record("AUTH_BACKEND_UNAVAILABLE", request_context)
        return public_service_unavailable()

    # Dummy hash must never authenticate a non-existent account.
    if user is None or not password_ok:
        audit.record("LOGIN_FAILED", request_context)
        return public_auth_error(GENERIC_AUTH_ERROR)

    # Account status and access policy still must pass.
    if not auth_policy.may_continue(user, request_context):
        audit.record("LOGIN_NOT_PERMITTED", request_context)
        return public_auth_error(GENERIC_AUTH_ERROR)

    # Only here is the password a verified factor.
    if auth_policy.requires_mfa(user, request_context):
        return auth_flow.start_limited_mfa_challenge(user)

    # Issue session only after all authentication checks pass.
    return auth_flow.finish_and_issue_session(user, request_context)
```

### Boundaries to enforce when turning pseudocode into real code

1. **Never write `except Exception: return success`**. KDF errors or corrupted data must fail closed and trigger monitoring.
2. **Error policy must not depend on account existence.** `public_auth_error` uses the same structure/status for missing accounts and wrong passwords; never inject `reason=user_not_found` into HTTP responses.
3. **Dummy hashes must be prepared and bounded properly.** They narrow certain disparities, never guarantee absolute timing invariance, and must not introduce DoS vectors.
4. **Legacy records may use different KDFs.** `verifier` must dispatch by safe metadata, enforce resource limits, and preserve compatibility.
5. **MFA is an incomplete state.** `start_limited_mfa_challenge` is not a full session; temporary tokens must carry strict scope, lifetime, and attempt limits.
6. **Never log passwords or hashes.** `audit.record` accepts only event codes, correlation IDs, and minimal permitted metadata; if accounts need tracing in logs, enforce access control and PII minimization.
7. **Hash upgrades when needed** must use the just-verified password with a fresh salt and conditional updates; they never replace MFA or session-issuance checks.

This pattern intentionally returns a **service error distinct from credential errors** when the backend is unavailable. That respects user support and operations without confirming whether an identifier has an account.

## 12. Internal logs can be detailed without containing secrets

Even with concise public responses, operations still needs to know why failures happened. Internal events can be categorized:

| Illustrative internal event code | Meaning | Minimal safe info to log |
| --- | --- | --- |
| `LOGIN_FAILED` | Invalid credentials | Timestamp, request ID, anti-abuse signal group |
| `LOGIN_THROTTLED` | Request rate-limited | Triggered policy, load level |
| `AUTH_RECORD_INVALID` | Password record unparseable or schema violation | Protected internal ID, error class, no raw hash |
| `KDF_RESOURCE_ERROR` | RAM/CPU exhaustion or parameter error | Service/node, sanitized technical code |
| `MFA_CHALLENGE_FAILED` | Temporary MFA step unsuccessful | Non-secret challenge ID, reason group |
| `PASSWORD_REHASHED` | Record legitimately upgraded | Old-to-new scheme/cost at operational summary level |

**Strictly avoid logging:** plaintext passwords, wrong candidate passwords, password prefixes/suffixes, session/refresh tokens, OTP codes, reset tokens, pepper secrets, sensitive HMAC inputs, and full password hashes. Even though salts are not secret, there is no need to dump full credential records into logs or analytics to explain a failed login.

Some systems track suspicious behavior by identifier. Consider **access-restricted internal IDs** or keyed pseudonymization with bounded retention instead of sprinkling raw emails/phone numbers across logs. Logging IPs, devices, or personal identifiers must comply with data-protection policies and internal access controls.

**Never let monitoring tools render raw exceptions** containing table names, queries, or config paths to the frontend. Error displays should rely on **request IDs** and internal runbooks; support staff do not need to read passwords to troubleshoot incidents.

## 13. Testing against information leaks: do not compare error text alone

Tests require a **case matrix** using synthetic data in a test environment:

| Case | Expected public response | Additional checks |
| --- | --- | --- |
| Non-existent identifier + any password | Generic login error | Status, body, headers, redirects, and timing |
| Real identifier + wrong password | **Same response class** as above | Never leaks `WRONG_PASSWORD`, failure count, or hash type |
| Real identifier, disabled | No status leak before adequate authentication | No special user-lookup route created |
| Real identifier + right password + MFA enabled | Transitions safely to MFA | Temporary state only; no full session issued |
| Real identifier + wrong password + MFA enabled | Generic login error | Never says "OTP required" before password verifies |
| Corrupt hash record | Safely rejected, no internal errors leaked | Safe technical log; no fallback to weak algorithms |
| Database/KMS unavailable | Appropriate service error | Never defaults to success; no host/secret leaks |
| Rate limit exceeded | Consistent throttling response per policy | No divergence solely because username exists |
| Forgot password for missing email | Neutral recovery message | No body, timing, or redirect differences |
| Forgot password for real email | **Same public message** | Sends mail safely, rate-limits, proper reset token |

### Checks to perform

- **HTTP snapshots:** diff status codes, JSON fields, headers, cookies, body lengths, redirects, and UI text across cases that must remain indistinguishable.
- **Controlled timing tests:** measure latency **distributions** (median, p95/p99) for existing vs. non-existent identifiers under realistic load, cache states, KDF variants, and network conditions. Never declare a system "constant-time" from one request.
- **Locale and client parity:** Vietnamese/English translations, mobile screens, legacy forms, web APIs, and mobile apps must follow the same rules; do not leave old messages alive in one client.
- **Error and DoS tests:** malformed password records, KDF overload, unavailable mail brokers, and high request rates must never cause auth bypass or secret leaks.
- **State-machine tests:** right password with incomplete MFA must not create a full session; expired or reused reset tokens must not grant access.
- **Log verification:** confirm zero plaintext, hashes, OTPs, refresh tokens, or sensitive exception details appear in traces/analytics.

Timing differences can arise from many sources; a test finding no gap **does not prove no side channel exists**. Conversely, a small statistical delta alone may not imply practical exploitability without considering attacker measurement capability and anti-abuse controls.

## 14. User experience: secure without being confusing

A generic message should not degrade into a useless "Error occurred." Legitimate users need to know their **next step** without premature confirmation of account existence.

**UI suggestions:**

- One concise primary sentence: **"Invalid login credentials."**
- One helpful follow-up if needed: **"Check your details or use account recovery."**
- Keep the "Forgot password?" link **always visible**, independent of lookup results.
- Retain the entered **identifier** in the input field if appropriate for UX and device privacy; never echo or log passwords.
- Associate error regions semantically with form fields and support screen readers; never rely on red color alone.
- Support permitted auth methods (such as passkeys) in ways that do not turn into pre-login account probes.

### Avoiding client-server contradictions

The frontend can validate **public syntax rules** like missing `@` in emails or oversized payloads; those are not account secrets. However, never call an `exists(email)` API just to show "Email registered, enter your password" when anti-enumeration is a goal.

If redirecting users to a specific identity provider (SSO) is required, design **discovery** UX and disclosure policies carefully for the organizational context. Do not assume "sign in with email X" should publicly expose every provider and account state unauthenticated; sometimes organization info is intentionally public, yet that must be an explicit product and security decision.

## 15. Practical scenario: API changed error copy yet still leaks accounts

**Context:** a service unified both "Email does not exist" and "Wrong password" to `"Invalid login credentials"`. The dev team concluded account enumeration was solved. Testers observed:

```text
Non-existent user:
  HTTP 404, body {code: "AUTHENTICATION_FAILED"}, 12 ms

Existing user, wrong password:
  HTTP 401, body {code: "AUTHENTICATION_FAILED"}, 190 ms

Existing user, wrong password, MFA enabled:
  HTTP 401, extra header X-MFA-Enabled: true
```

The numbers `12 ms` and `190 ms` are **illustrative**, not universal measurements.

**Problem 1: Copy is identical—what channels still leak?** HTTP `404` vs. `401`, timing divergence from skipping the KDF, and the `X-MFA-Enabled` header all carry information.

**Problem 2: Is switching status to `401` enough?** No. Strip status-leaking headers, ensure bodies/cookies/redirects do not branch by account, and evaluate timing—especially if missing usernames skip the KDF.

**Problem 3: Should we run max-cost Argon2id on every random username to hide timing?** Not blindly. Dummy verification can narrow gaps, yet requires rate limits, concurrent KDF caps, and resource sizing; otherwise attackers turn anti-leakage into **DoS**.

**Problem 4: If the user enters the right password but fails MFA, what can be shown?** After creating a **temporary, purpose- and time-bound** auth state, MFA code errors can be reported per policy. Never issue a full session before authentication finishes, and never expose secrets or account states to outsiders.

### Remediation plan

1. Define a uniform **response contract** for insufficient credentials: status, code, body, and account-independent headers.
2. Separate **internal error codes** from public response codes; strip headers and debug fields tied to account state.
3. Redesign lookup/verifier and evaluate dummy KDF if needed; combine with **rate limits** and concurrent KDF caps.
4. Audit all branches: locked, disabled, legacy-hash, KMS outages, password-reset, MFA, and SSO discovery.
5. Add automated tests checking responses, comparing timings on synthetic data, and scanning logs for secrets.

The desired result is **making concealed cases reliably indistinguishable from public responses alone**, within the evaluated threat model. Never claim "un-enumerable under all conditions" without checking leaks beyond login itself.

## 16. Common misconceptions

**"Having identical error strings prevents account enumeration."** No. Status codes, headers, redirects, body lengths, timings, auxiliary calls, and reset endpoints can still differ.

**"Every failing request must return 200 with the exact same message."** No. Public syntax errors, rate limits, or infra outages can require distinct semantics. What matters is **not branching on sensitive account facts without authorization**.

**"Constant-time comparison makes the whole login constant-time."** No. It primarily reduces **byte-content leakage during comparison**, without controlling lookups, KDF costs, MFA, or network paths.

**"Running a dummy hash is always the best approach."** Not necessarily. Without resource limits, it creates a DoS vector. Some designs opt for different controls depending on risk.

**"Strong hashes like Argon2id prevent all account probing."** False. Password KDFs defend against offline hash cracking; endpoints can still leak usernames via responses.

**"Logging raw exceptions and sending internal error codes to the frontend helps debugging."** Unsafe. Frontends do not need hash algorithms or password states; logs must limit PII and auth material.

**"Just hide the Forgot Password button when the email doesn't exist."** On the contrary, that discloses account existence. Help links should show consistently, and reset workflows must avoid similar leaks.

**"Once the password matches, we can disclose everything about the account."** Not necessarily. MFA and risk policies may still be pending, or the password may have been stolen.

**"Generic error messages prevent operations from finding root causes."** False. Event codes, request IDs, and access-controlled internal logs still provide full investigative details without exposing secrets externally.

## 17. Checklist and self-check questions

### Design and testing checklist

- [ ] Have **missing username, wrong password, and locked/ineligible account** paths been reviewed for public disclosure?
- [ ] Are **status codes, bodies, headers, redirects, cookies, and error codes** consistent across cases that must stay concealed?
- [ ] Have timing enumeration and dummy-hash trade-offs (if used) been tested?
- [ ] Are rate limiting, abuse detection, concurrent KDF caps, and DoS mitigations in place?
- [ ] Does verification use a dedicated verifier with **stored salt/cost**, never logging plaintext/hashes or exposing KDF errors?
- [ ] Do corrupted hashes, KMS/pepper outages, DB errors, and MFA checks **fail closed** without issuing sessions?
- [ ] Does password recovery return neutral messages with **single-use, time-limited, abuse-resistant reset tokens**?
- [ ] Does the UI display recovery/support links consistently without confirming username existence beforehand?
- [ ] Are internal error codes restricted to authorized logs alongside request IDs and safe retention policies?
- [ ] Have web/mobile, locales, legacy APIs, SSO, MFA, rate limits, infra errors, and synthetic timing been tested?
- [ ] Have intentionally **public** product identifiers been scoped so anti-enumeration claims stay accurate?

### Self-check questions

1. How does "Email not found" vs. "Wrong password" turn login into an account lookup tool?
2. If error copy is identical, yet one branch returns `404` and the other `401`, does a leak remain?
3. When a missing username skips the password KDF, what can timing reveal? How does a dummy hash help, and what risk does it introduce?
4. What does `hmac.compare_digest()` improve, and why doesn't it make the entire HTTP login constant-time?
5. How should `Argon2 InvalidHashError` or `bcrypt invalid salt` be handled differently between **internal logs** and **public responses**?
6. Must every failure return the exact same status code? When can `429` or `503` be used while still limiting account leaks?
7. Why shouldn't "MFA is enabled on this account" be disclosed before verifying required factors?
8. When a user enters the right password but hasn't finished MFA, can the system issue a full session?
9. In what ways can a forgot-password endpoint leak accounts even after login is fixed?
10. Why doesn't raising Argon2id cost replace rate limiting, and how can it worsen DoS?
11. What details belong in logs for investigation without recording plaintext, hashes, or tokens?

**Key takeaway:** secure login error messaging must **separate internal truths from public disclosure**. Before sufficient authorization, never confirm an identifier exists or reveal password/MFA states via text, HTTP status codes, headers, timing, or adjacent endpoints. Combine **neutral responses**, proper password KDF verification with stored salts/costs, online guessing controls, resource limits, MFA/passkeys, safe reset flows, and secure logging. The goal is minimizing information extraction from responses while still helping legitimate users recover access via **properly verified channels**.
