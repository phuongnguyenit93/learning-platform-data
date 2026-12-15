# Error timing

## 1. What is error timing?

**Error timing** is the duration a system takes to process a request that results in an error or rejection. In authentication, that duration can reveal information omitted from the response body: whether an account exists, whether a password is correct, whether MFA is enabled, whether a recovery code is valid, or whether a token passed a specific verification step.

For example, a login endpoint returns the same message "Invalid sign-in credentials" for both a non-existent email and an incorrect password. However, for a non-existent email, the server responds in 15 ms because no record is found; for an existing email, the server spends 250 ms verifying the password hash before rejecting. By measuring repeatedly, an attacker can separate the two cases by latency and compile a list of valid accounts.

This is a **timing side channel**: secret data is not returned directly, yet its influence on execution time is observable externally. Side channels can arise from network latency, CPU work, caches, database lookups, cryptographic operations, or the order of dependency calls.

Within the SECURITY_AUTHENTICATION_FUNDAMENTALS module, error timing sits at the intersection of authentication, privacy, and abuse prevention. Systems must prevent response times from acting as an oracle that leaks account state or authentication secrets while keeping latency reasonable for legitimate users.

## 2. Timing side channels in authentication

An endpoint can return identical status codes and messages while taking different amounts of time:

| Execution branch | Work that may occur | Information that may be inferred |
| --- | --- | --- |
| Username does not exist | Fast lookup then return error. | Account does not exist. |
| Username exists, wrong password | Read password verifier and run password hash verification. | Account exists. |
| Correct password, MFA incomplete | Check factors or create a challenge. | Account has MFA or a specific factor. |
| Recovery code not found | Look up a verifier set then return error. | Code set or account may not exist. |
| Recovery code found but already used | Read state then reject. | Code was once valid or has been consumed. |
| Token has wrong issuer/audience | Stop during claim checks. | Token type or issuer/resource configuration. |
| Token has valid signature but is expired | Complete verification then check timestamps. | Token is validly signed but no longer valid. |
| User is locked | Check account state then reject. | Lock state or risk flag. |

An attacker does not need exact millisecond precision from a single request. They can send many requests, compute medians or latency distributions, compare cohorts, and filter out network noise.

### 2.1. Identical error messages are not enough

Generic error messages are a necessary control to limit account enumeration via response content. However, if execution paths differ significantly in timing, status, response size, headers, or redirect count, attackers can still classify outcomes.

Example:

- Non-existent email returns HTTP 401 immediately.
- Existing email with wrong password returns HTTP 401 after Argon2id verification.
- Locked account returns HTTP 423 immediately.

Those three responses expose three distinct states even if every body says "Sign-in failed." Always evaluate the entire observable response, not just the message string.

## 3. Sensitive data that timing can expose

Timing side channels can reveal:

- Whether an account or email exists.
- Whether an account is active, disabled, locked, or pending enrollment.
- Whether a user has enrolled MFA, passkeys, or recovery channels.
- Whether a password is partially correct or passed an intermediate check.
- Whether a recovery code belongs to a valid set, was used, or was revoked.
- Whether a token carries a valid signature, an existing key ID, or a trusted issuer.
- Whether an API key or client credential exists in the secret store.
- Whether a resource exists in a tenant or is accessible.
- Whether an email or phone number is registered in the system.

Not every timing difference is an exploitable vulnerability. Assess data sensitivity, repeatability, network noise, request rate limits, and whether the leaked signal materially aids follow-on attacks.

## 4. Threat model and exploitation conditions

An attacker typically requires:

1. A remotely callable endpoint such as login, password reset, MFA, or recovery.
2. The ability to send multiple requests with controlled inputs.
3. Sufficiently stable measurement of request-to-response round-trip time.
4. A secret variable that alters execution paths, such as account existence.
5. Enough samples to distinguish the signal from network noise.

Factors that make attacks easier:

- Public endpoints lacking rate limits.
- One branch executing hundreds of milliseconds faster than another.
- Password hashing running only when the username exists.
- Database/cache hits and misses correlating cleanly with account state.
- Status codes or response sizes differing across branches.
- Synchronous email/SMS sending or external calls happening only for existing accounts.

Factors that make attacks harder:

- Sensitive branches performing equivalent work.
- Rate limits keyed by account hint, source, and tenant.
- Response bodies/statuses leaking no state.
- Timing variance lacking stable correlation with secrets.
- MFA/passkeys and abuse controls limiting the value of a single guess.

Never rely on network noise as a security control. Networks can be quiet, attackers can sit close to servers, or they can gather enough samples to average noise away.

## 5. Balancing login execution branches

A common defense is performing comparable computational work for both non-existent usernames and existing usernames with wrong passwords.

For instance, when no account is found, the server still executes password hash verification against a dummy verifier configured with the same algorithm and cost as real verifiers. The dummy verification result is always rejected.

Conceptual flow:

~~~mermaid
flowchart TD
    A["Receive username and password"] --> B["Normalize identifier"]
    B --> C["Look up account"]
    C --> D{"Account found?"}
    D -->|Yes| E["Load real password verifier"]
    D -->|No| F["Use dummy verifier"]
    E --> G["Run password verification"]
    F --> G
    G --> H{"Account exists and password matches?"}
    H -->|No| I["Generic authentication failure"]
    H -->|Yes| J["Check account state and MFA policy"]
~~~

The dummy verifier must be pre-generated using the same password hashing scheme and cost parameters. Do not generate a fresh expensive dummy hash per request if doing so skews latency or adds unnecessary load.

### 5.1. Password verification pseudocode example

~~~ts
async function authenticate(accountName, suppliedPassword) {
  const normalized = normalizeAccountName(accountName);
  const account = await accounts.findByNormalizedName(normalized);

  const verifier = account?.passwordVerifier ?? DUMMY_PASSWORD_VERIFIER;
  const passwordMatches = await passwordHasher.verify(
    verifier,
    suppliedPassword
  );

  if (!account || !passwordMatches || account.status !== "active") {
    return genericLoginFailure();
  }

  return continueWithMfaOrSession(account);
}
~~~

This is pseudocode. `DUMMY_PASSWORD_VERIFIER` must be a valid pre-computed verifier matching the real algorithm and cost. The verification function must parse verifier formats safely. Never use a fast hash or dummy string that makes the non-existent account branch finish much faster.

This balancing does not make every request take identical time. Database caches, account states, MFA, and network conditions still introduce differences. The goal is eliminating the clearest signal tied directly to account existence.

### 5.2. Check account state after password verification

If an account is disabled or locked, avoid returning an error early before password verification if doing so leaks status. Systems can perform equivalent verifier work before returning a generic failure.

However, locked accounts must not trigger all the same side effects as active accounts. Running dummy or equivalent verification only equalizes observable work; policy must still deny sessions and withhold tokens.

## 6. Constant-time comparison

When comparing fixed-length secret values, standard comparison algorithms often exit at the first differing byte. Execution time can therefore depend on how many leading bytes match.

**Constant-time comparison** is designed so comparison duration does not depend on where secret bytes differ, within implementation bounds. It is useful for:

- HMAC tags.
- Normalized MACs or authenticator responses.
- Fixed-length secret verifiers.
- Certain cryptographic proof comparisons.

Node.js example:

~~~ts
import { timingSafeEqual } from "node:crypto";

function equalMac(expected: Buffer, supplied: Buffer): boolean {
  if (expected.length !== supplied.length) {
    return false;
  }
  return timingSafeEqual(expected, supplied);
}
~~~

`timingSafeEqual` requires buffers of identical length. Validate format and length before calling it; do not write custom secret-comparison loops in application code when trusted cryptographic libraries provide an appropriate primitive.

Constant-time comparison protects only that specific comparison. It does not make an entire endpoint constant-time, nor does it mask database lookups, parsing, cache behavior, network latency, or branching logic before and after the check.

### 6.1. Do not force constant-time on all data

There is no need to make every comparison in the system constant-time. Focus where timing depends on secret data and is measurable by an attacker. Targeted use of the right primitives reduces complexity and avoids false security assurances.

## 7. Timing in MFA and OTPs

OTPs typically have a small value space. If a system returns different outcomes or timings for:

- Non-existent challenge.
- Expired challenge.
- Wrong OTP.
- Valid OTP already consumed.
- Valid OTP awaiting next step.

an attacker can infer challenge or factor state.

Mitigations:

1. Use generic responses for unverified failure cases before authentication succeeds.
2. Bind OTPs to challenge, purpose, principal, and expiration.
3. Limit attempt counts per challenge and per account.
4. Consume valid OTPs atomically.
5. Avoid clear observable differences between missing challenges and existing challenges with wrong OTPs.
6. Prevent unbounded challenge creation that grants attackers extra guesses.
7. Never log OTPs or TOTP secrets.

For TOTP, verification may check a small window of allowed time steps. Avoid returning differing responses depending on whether a code matched the previous, current, or next step if that discloses timing or state. Keep allowed drift windows narrow and block replay.

## 8. Timing in password reset and account recovery

Reset/recovery endpoints are commonly probed for emails, phone numbers, or account states.

For example, a reset request for a non-existent email returns immediately, while a request for an existing email generates a token, writes to the database, and sends an email, taking longer. Attackers can distinguish users who hold accounts.

Controls:

- Use generic messages such as "If this address matches an account, we will send instructions via the registered channel."
- Offload background work via queues after recording valid requests so HTTP responses do not wait on email delivery.
- Balance key lookup and validation steps across existing and non-existent branches.
- Apply rate limits even to non-existent account hints.
- Never disclose factor counts, remaining recovery codes, or account state.
- Do not create reset tokens or side effects for non-existent accounts.
- Use random, short-lived, purpose-bound, one-time tokens.

Moving email delivery to a queue reduces major HTTP timing disparities, though it does not guarantee safety on its own. Queue enqueues, database lookups, and response sizes can still leak; evaluate the entire path.

## 9. Timing in federation and OAuth/OIDC

Federation can leak information through redirects, callback errors, or token endpoints:

- Unknown users may be rejected faster than valid users who trigger MFA.
- Non-existent client IDs may fail differently than disabled clients.
- Invalid authorization codes may abort before validating real codes.
- Revoked refresh tokens may follow a different branch than expired tokens.
- User consent or account linking can alter timing and responses.

Mitigations:

- Use generic protocol errors when details must not be disclosed to callers.
- Never surface account, issuer, or factor details in public URLs or error pages.
- Prevent redirect URIs or callback responses from becoming account-state oracles.
- Rate limit authorization, token, device code, and recovery endpoints.
- Protect state, nonce, PKCE, and correlation so callbacks cannot be swapped.
- Record detailed reasons in internal audits rather than returning full details to browsers.

Do not arbitrarily alter standard OAuth/OIDC responses solely to equalize timing. Preserve protocol semantics while minimizing sensitive exposure and protecting endpoints from enumeration.

## 10. Timing in API key, HMAC, and token validation

For API key or HMAC authentication, secret comparisons should use an appropriate constant-time primitive. Prior to that check, servers can still leak timing via key ID lookups or key status checks.

For instance, a non-existent key ID returns immediately while an existing key ID with a wrong secret computes an HMAC, letting attackers probe valid key IDs. If key IDs are non-secret, exposing existence may be acceptable; if key IDs or client states are sensitive, balance branches and rate limit.

For token validation:

- Accept only allowlisted algorithms.
- Verify signatures before trusting claims.
- Load keys/issuers from trusted configuration; never fetch arbitrary URLs from tokens.
- Return generic errors to callers on invalid tokens.
- Avoid letting verification timing expose internal keys or user states beyond operational needs.
- Never skip signature checks to speed up responses.

Avoid adding large artificial delays to all invalid tokens. Use standard verifiers, safe key caching, and rate limiting to control load.

## 11. Response shaping: body, status, headers, and redirects

Timing analysis must accompany inspection of other response attributes:

| Attribute | Questions to check |
| --- | --- |
| HTTP status | Do existing and non-existent accounts return different statuses? |
| Response body | Do messages, error codes, or JSON fields leak state? |
| Content length | Does one branch include extra fields or payloads? |
| Headers | Do headers like `Retry-After`, challenges, or redirects differ? |
| Redirects | Does `Location` reveal account state, issuer, or factors? |
| Cookies | Do error branches accidentally set differing session/pre-auth cookies? |
| Timing | Do latency distributions distinguish secret states? |

Every response does not need byte-for-byte identity. Some variation is required by protocols or UX. Define which data is allowed to be public, which requires authentication, and whether differences create useful attacker oracles.

## 12. Timing equalization and random delays

Some systems add delays or response-time buckets to mask observable differences. Apply caution:

- **Equalized work:** make sensitive branches perform comparable computational work. This is typically the most direct measure.
- **Minimum response time:** ensure responses never return before a minimum threshold. Can mask small gaps but increases latency and can still be averaged out.
- **Random jitter:** add random variance to obscure measurements. Attackers can send more samples to average noise away.
- **Asynchronous processing:** decouple slow side effects like email sending from the HTTP response path. Queues and pre-enqueue lookups still require protection.

Never rely on random delays as a primary control. If branch A consistently takes 20 ms and branch B takes 300 ms, adding 0–30 ms of jitter does not hide the gap. Adding large fixed delays to every request ties up connections and invites denial of service.

Prioritize removing secret-correlated work differences first, then re-measure response distributions. Use delays or bucketing only with a clear threat model, latency budget, and impact assessment.

## 13. Databases, caches, and other timing sources

Even with balanced password verification, databases and caches can introduce disparities:

- Existing accounts have hot records in cache; non-existent accounts cause database misses.
- One branch executes more table queries or joins.
- Cache hits and cache misses exhibit different latencies.
- Lock contention occurs when updating failed-login counters.
- Synchronous email/SMS sending runs only for existing accounts.
- One branch calls a risk engine or MFA provider while another does not.

Mitigations:

- Avoid unnecessary synchronous side effects on the response path.
- Consider uniform query shapes for sensitive lookups.
- Limit observable signals derived from cache keys and responses.
- Use queues/outboxes for background tasks with side effects.
- Instrument per-stage latency in test environments to locate gaps.
- Do not cache sensitive data longer than needed merely to equalize timing.

Eliminating all performance variance is neither possible nor necessary. Focus on eliminating clear, secret-correlated gaps exploitable remotely.

## 14. Measuring and testing timing side channels

A single measurement proves nothing. Collect multiple samples under equivalent conditions:

1. Build representative inputs for existing/non-existent accounts, wrong passwords, disabled accounts, and varying factors.
2. Send requests from a consistent network location and client setup.
3. Interleave input cohorts to minimize drift from changing system load over time.
4. Capture end-to-end latency and, where possible, per-stage latency in test environments.
5. Compare medians, percentiles, variances, and distributions—not just means.
6. Inspect HTTP status, body size, headers, and redirects alongside timing.
7. Repeat under normal load and near-capacity load.
8. Determine whether differences are stable, significant, and capable of classifying secret states.

Statistical methods such as the Mann–Whitney U test or distribution tests can detect differences between cohorts. However, statistical significance alone does not prove practical exploitability; weigh sample budgets under rate limits, latency noise, and data sensitivity.

Never run load or enumeration tests against real accounts without authorization. Use synthetic data and staging environments for accurate benchmarking.

### 14.1. Sample test matrix

| Cohort | Input | Expectation |
| --- | --- | --- |
| A | Non-existent username | Generic failure; work comparable to wrong-password branch. |
| B | Existing username, wrong password | Generic failure; no large, stable timing gap. |
| C | Disabled account, wrong password | Disabled status not exposed prior to authentication. |
| D | Active account, right password, MFA required | Transitions to MFA per policy; no full session issued before factor completes. |
| E | Recovery for non-existent account | Response does not leak account existence. |
| F | Recovery for existing account | Equivalent message/status; email queued asynchronously. |
| G | Non-existent API key ID | No sensitive oracle created; quotas enforced. |
| H | Existing API key ID, wrong secret | Constant-time secret comparison; generic response. |

## 15. Logging, privacy, and auditing

Logs aid investigation but can introduce new leaks:

- Never log passwords, OTPs, recovery codes, API keys, bearer tokens, authorization codes, or session cookies.
- Never log password hashes or verifiers usable for offline password cracking.
- Avoid logging full emails/usernames in telemetry when HMAC/pseudonymous identifiers suffice.
- Do not place details like "user exists but locked" in logs readable by unauthorized users or clients.
- Record internal error categories, request IDs, tenants, and timestamps under proper access control.
- Restrict log access and enforce purpose-bound retention.

Internal audits can record exact reasons to support security operations. Public responses should contain only what users need. Maintain a strict boundary between internal logs and client messages.

## 16. Example: password reset hiding registered emails

A forgot-password page accepts an email and always displays:

"If this address matches an account, we will send instructions through the registered channel."

To reduce timing side channels:

1. Normalize the email per login rules.
2. Perform a controlled lookup and apply quotas even when no account is found.
3. If the account exists and is eligible, create a random reset request/token, store its verifier, and write an event to an outbox.
4. A worker delivers the email asynchronously to the registered channel.
5. The HTTP request returns an identical status/body without waiting on the email provider.
6. If the account does not exist, create no reset token; emit metrics containing no raw email.
7. Re-measure latency across both cohorts to verify lookup/outbox paths do not create an exploitable gap.

Decoupling email delivery from the HTTP response eliminates large provider-driven gaps, but database, queue, and cache timings still require inspection. Generic messages never replace rate limiting and abuse monitoring.

## 17. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Same message, but account-miss branch returns much faster | Attackers enumerate accounts via timing. | Use dummy password verifiers and balance sensitive work. |
| Password hash runs only if account exists | Timing directly exposes valid usernames. | Run dummy verifier with identical scheme/cost. |
| HMAC comparison stops at first differing byte | Timing can leak matching prefixes. | Use constant-time primitives for equal-length values. |
| Adding random delay and assuming safety | Attackers collect samples to average out noise. | Eliminate work differences; treat jitter as secondary. |
| Synchronous reset email sending | Latency leaks account existence and ties to mail provider. | Use outbox/queue and generic response. |
| Distinct errors for locked/disabled accounts | Exposes account state. | Generic pre-auth response; detailed internal audit. |
| Ignoring status/headers/content length | Enumeration persists via response metadata. | Inspect the full observable response. |
| Misapplying constant-time to an entire endpoint | False sense of security; other branches still vary. | Apply primitives at exact secrets and measure full flow. |
| Adding overly large fixed delays | Increases latency and enables DoS. | Use equalized work and latency budgets. |
| No rate limit on enumeration endpoints | Attackers gather enough samples to classify. | Enforce quotas by principal hint, source, tenant, and globally. |
| Not re-testing after changes | New side channels emerge via cache/DB/dependencies. | Run test matrix and distribution checks periodically. |
| Logging secrets or verifiers during debugging | Creates fresh credential leakage. | Redaction, pseudonymous identifiers, and log access control. |

## 18. Checklist for reducing error timing leaks

Before shipping authentication endpoints to production, verify:

1. Do non-existent usernames and wrong passwords produce equivalent public responses?
2. Does the non-existent account branch run dummy password verification with the same algorithm/cost?
3. Are locked/disabled account states hidden prior to identity verification?
4. Do MAC/HMAC/secret comparisons use appropriate constant-time primitives?
5. Are lengths and formats validated prior to constant-time comparison?
6. Do MFA, OTP, password reset, and recovery avoid timing oracles on challenge/account state?
7. Do OAuth/federation callbacks avoid leaking user, factor, and token states via timing/redirects?
8. Have response status, body, content length, headers, cookies, and redirects been inspected?
9. Are email/SMS and slow side effects decoupled from the request path where appropriate?
10. Are rate limits and abuse monitoring in place to cap attacker sample collection?
11. Have latency distributions been benchmarked across input cohorts using synthetic data in an authorized environment?
12. Have cache hits/misses, database lookups, lock contention, and dependency latencies been evaluated?
13. Are random jitter or minimum delays treated strictly as secondary layers rather than sole defenses?
14. Are logs free of passwords, OTPs, recovery codes, tokens, cookies, and verifiers?
15. Are endpoints re-tested after changes to password hashing cost, caches, databases, MFA, or providers?

**Conclusion:** Error timing can form a timing side channel that leaks account existence, credential status, or verification progress even when response messages match. Balance work across sensitive branches, use dummy password verifiers, apply constant-time comparisons to appropriate secrets, shape responses consistently, enforce rate limits, and test latency distributions. Random delays alone are insufficient because attackers can average multiple samples, and large artificial delays hurt availability. Measure the entire flow and eliminate unnecessary secret-correlated timing differences that compromise privacy.
