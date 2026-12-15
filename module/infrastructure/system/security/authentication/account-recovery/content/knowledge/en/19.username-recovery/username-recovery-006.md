# Username recovery verification — Verifying username recovery requests

In the **Username Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, verifying a username recovery request means deciding whether the system is permitted to disclose a login identifier to the requester. This result helps users return to the right account without automatically granting sign-in access, changing passwords, removing MFA, or replacing passkeys.

This lesson focuses on evidence, transaction bindings, and disclosure limits. A good design helps account owners recover their username without turning the recovery form into an account enumeration or personal-data harvesting tool.

## 1. What is verified and what permission is granted?

Usernames are usually not treated as secrets with password-level strength. Even so, the relationship between a username, email, phone number, organization, and a specific service can be sensitive information. A username appearing publicly elsewhere does not authorize a recovery endpoint to disclose every such relationship arbitrarily.

Three conclusions must be distinguished:

| Conclusion | Evidence that can support it | What cannot be inferred automatically |
|---|---|---|
| The requester controls a contact channel right now | Returning the right challenge sent to that channel | They are the historical owner of every account that ever used the channel |
| The requester is permitted to receive an account's username | Validly linked channel, disclosure policy, and extra proof if needed | They are eligible to sign in |
| The requester is permitted to change authentication factors | Recovery under separate policies for password, MFA, or passkeys | Allowed merely because they received the username |

A username may be a login alias, distinct from display names and immutable internal IDs. The recovery flow must return the exact identifier type the product uses to sign in, without accidentally returning internal keys, employee IDs, or other profile data.

The central invariant of this lesson is:

~~~text
Successful verification
  -> permission to disclose username within permitted scope

Successful verification
  does not create a session, reset token, or authority to alter authenticators.
~~~

## 2. Choosing verification strength based on disclosure risk

Not every application needs the exact same set of proof. What matters is what data would be exposed and the consequences of that exposure.

| Context | Primary risk | Potentially suitable policy direction |
|---|---|---|
| Public username, low-sensitivity account link | Probing emails for accounts, harvesting identifiers for follow-up attacks | Verify linked channel, bound disclosed data and frequency |
| Organizational account | Exposing employment, tenant, or role relationships | Restrict to right organization, use managed channels or fitting proof |
| Service with sensitive membership | Mere confirmation of account existence causes harm | May require stronger independent proof or controlled support |
| Shared mailbox, potentially reassigned phone number | Code recipient is not the account owner | Do not auto-disclose all accounts; evaluate link and extra proof |
| Signs of contact channel compromise | Attacker controls challenges | Restrict disclosure and route to an independent path |

Policies should be written per action, such as `DISCLOSE_USERNAME`, rather than a generic `verified=true` flag reused across all features.

Signals like familiar IP, matching browser, or geolocation only support risk scoring. They do not replace required evidence. Knowing a real name or date of birth also does not prove authority to receive a username.

If a user lost their password, MFA, or device as well, username lookup can serve as the first step to route to the right account. Subsequent privileges still require their corresponding recovery policies.

## 3. Evidence must bind to an established contact

### 3.1. Existing contacts differ from newly declared contacts

A requester entering an email or phone number to start has not proven that address is the account's recovery channel.

The backend must verify a pre-existing link:

- The channel belongs to the right account and tenant in authoritative data.
- The channel has been verified under the product's workflow.
- The link remains active, neither replaced nor revoked.
- Policy allows using that channel for username disclosure.
- No risk restrictions require additional evidence.

Never let a stranger enter a new address, prove they receive email there, and automatically attach that address to the account they want to look up. That only proves control over the new address.

A previously verified address is also not permanent proof of who controls it. Leaving employees, mailbox handovers, or reassigned phone numbers can render the link meaningless.

NIST specifies that setting up recovery addresses requires an address-verification step in its recovery model. This lesson applies the principle of separating pre-linked addresses from newly declared addresses; this is not a claim that every username recovery flow meets a specific NIST assurance level. [NIST SP 800-63B-4, Issued Recovery Codes](https://pages.nist.gov/800-63-4/sp800-63b/events/#issued-recovery-codes).

### 3.2. Normalizing to find the right link

Use the same address rules across registration, contact changes, and recovery. Never introduce a new normalization rule solely for the forgot-username form.

Specifically for email:

- Do not arbitrarily strip dots or `+tag` parts across all providers.
- Do not merge addresses merely because they look visually similar.
- Explicitly define comparison rules for local-part and domain.
- Retain the actual sending address from the verified link rather than reconstructing it from raw input.
- Bound input size and use a parser aligned with the address formats the product supports.

RFC 5321 distinguishes local-part semantics from domain semantics and requires preserving local-part case sensitivity in SMTP. Thus, lowercasing the entire email cannot be assumed universally valid for all systems. If a product chooses custom comparison rules, they must stay consistent with registered data without causing unintended collisions. [RFC 5321, Section 2.4](https://www.rfc-editor.org/rfc/rfc5321.html#section-2.4).

For phone numbers, normalize using defined formats and regions, yet never treat clean normalization as proof of ownership or continuity.

### 3.3. Usernames are not reliable routing keys

Users who forgot their username may remember only part of the identifier. That partial string may assist internal profile lookup under policy, but must not become a public fuzzy-search endpoint returning candidate lists.

Verification targets should anchor to internal account IDs and contact bindings. Never rely on mutable or reassignable username strings as the root anchor for an entire transaction.

## 4. Binding challenges to purpose and context

A valid code has meaning only within the right challenge. Never build a generic `verifyCode(email, code)` helper whose result authorizes any endpoint.

Challenges must bind at least to:

~~~text
purpose = USERNAME_RECOVERY
tenant_id
attempt_id
server-derived account_id
contact_binding_id and contact_version
challenge_generation
expiration and attempt budget
browser/context binding if required by design
policy_version
~~~

An OTP sent to verify a new address must never serve as proof for recovering an old account's username. A username-recovery code must also never reset passwords, remove MFA, or register passkeys.

### 4.1. State model

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Initialize attempt
    PENDING --> VERIFIED: Valid challenge and policy satisfied
    PENDING --> EXPIRED: Timed out
    PENDING --> LOCKED: Attempt budget exhausted
    PENDING --> CANCELLED: Binding or policy no longer valid
    VERIFIED --> [*]
    EXPIRED --> [*]
    LOCKED --> [*]
    CANCELLED --> [*]
~~~

In the illustrative design, `VERIFIED` only means the attempt successfully exchanged for a scoped disclosure permission. Reading the username uses a separate grant:

~~~text
Disclosure grant:
  ACTIVE -> USED
  ACTIVE -> EXPIRED or REVOKED
~~~

If policy requires extra evidence after confirming the channel, represent an explicit intermediate state such as `CHANNEL_CONFIRMED`. Do not use `VERIFIED` to mean "fully authorized" when required proof is still missing.

### 4.2. Browser binding is not an independent authentication factor

A random cookie or context secret prevents taking a code from attempt A and pasting it into attempt B. It does not by itself prove human identity or defeat all phishing attacks.

If cross-device handoff is needed, design a controlled continuation flow or allow starting over. Never silently drop the binding when a user opens the email in another browser.

Do not rely on IP as the sole hard binding: mobile networks, proxies, or network switches can change IPs. IP can serve as a risk signal, while cryptographic binding must use appropriate context data.

## 5. Initializing without disclosing the account

This lesson uses an example where, within one tenant, there is one eligible target account for a verified contact. Multi-account cases for a single contact are addressed separately in Section 10; do not assume one-to-one applies to all products.

The initiation request accepts a contact address. The public response uses a stable structure:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If the information matches, you will receive verification instructions.",
  "attemptId": "<random reference ID>"
}
~~~

`attemptId` contains no account ID, email, secret tenant, or "found" indicator. Nor is it permission to read the username.

An attempt with an identical public appearance can be created for valid inputs even without an eligible binding. Match determination, delivery eligibility, and rejection reasons stay server-side. There is no need to send emails to non-existent addresses; if choosing to send anyway, weigh spam risks carefully.

Processing and sending should be decoupled appropriately so responses do not wait on the email provider only when an account exists. Do not return an `emailSent` flag or expose polling endpoints leaking delivery status to unauthorized requests.

OWASP recommends consistent public responses and avoiding exploitable timing differences in recovery flows. The username recovery initiation design here applies that control pattern to identifier-disclosure risk. [OWASP Authentication, Authentication and Error Messages](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages), [OWASP Forgot Password, Forgot Password Request](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

Never lock the account or cancel all of the owner's attempts just because a stranger requested a new code. Normal sign-in availability must be shielded from recovery form abuse.

## 6. Verification code design, expiration, and attempt budgets

### 6.1. Manual entry code example

Suppose a product chooses a **random 8-digit code**, preserving leading zeros, valid for 5 minutes, with at most 5 wrong attempts per challenge. These values are policy examples, not universal mandates for username recovery.

With a code uniformly distributed across `10^8` possibilities, one valid code per challenge, and at most `q` distinct guesses:

~~~text
P(correct guess) <= q / 10^8

If q = 5:
P <= 5 x 10^-8 per challenge.
~~~

This represents only online guessing probability under the stated assumptions. It does not account for compromised email, phishing, log leaks, or an attacker spawning many challenges.

Never convert codes to integers in ways that drop leading zeros. Enforce explicit character sets and input rules, bound size before processing, and reject characters outside the published format.

### 6.2. Server-side verifier

For short codes, storing unkeyed SHA-256 still allows brute-forcing the entire code space if the database leaks. One option for short-lived challenges is HMAC using a separately protected server key:

~~~text
verifier = HMAC-SHA-256(
  server_key[key_id],
  encode_with_lengths(
    "username-recovery/v1",
    tenant_id,
    attempt_id,
    contact_binding_id,
    contact_version,
    challenge_generation,
    code
  )
)
~~~

This is an illustrative implementation choice, not a claim of compliance with a specific OTP storage standard. If both the key and database leak, HMAC no longer prevents searching a small code space.

Use structured or length-prefixed field encoding to avoid concatenation ambiguity. Compare verifiers with an appropriate cryptographic library primitive rather than writing a character-by-character early-exit comparison.

Code lifetimes begin per defined issuance rules. Never extend lifetimes indefinitely when mail delivery is slow or clients validate wrongly.

### 6.3. Resends and shared budgets

A simple resend model:

- Each attempt has only one active `challenge_generation`.
- Resends have cooldowns, total count limits, and generate a new code.
- Previous-generation codes become invalid.
- Resending or starting a new attempt never resets the overall account/contact attempt budget.
- Resends operate only within a valid context; strangers must not continuously rotate codes on an active attempt.

Out-of-order late emails need user-facing explanations. Code-sending workers should check generation and deadlines to avoid sending already-superseded codes.

Per-attempt limits alone are insufficient. Add limits per contact/account, tenant, access source, and notification budget. If `N` independent challenges can be probed concurrently, total risk scales with total granted guessing budget.

## 7. Atomic verification and durable failure recording

### 7.1. Data model

| Entity | Key fields | Role |
|---|---|---|
| `account_security` | `account_id`, `tenant_id`, `disclosure_allowed`, `policy_version` | Authoritative policy |
| `contact_binding` | `id`, `account_id`, `tenant_id`, `status`, `verified_at`, `version` | Established binding |
| `username_recovery_attempt` | `id`, `purpose`, `account_id`, `tenant_id`, `contact_binding_id`, `contact_version`, `generation`, `code_verifier`, `state`, `failed_count`, `max_failures`, `expires_at`, `context_binding` | Challenge and budget |
| `username_disclosure_grant` | `id`, `attempt_id`, `account_id`, `tenant_id`, `contact_version`, `token_digest`, `expires_at`, `used_at`, `revoked_at` | Permission to receive username |
| `security_event` | `event_id`, `attempt_ref`, `event_type`, `created_at` | Secret-free audit |

Enforce a unique constraint of one disclosure grant per attempt, properly scoped account/tenant foreign keys, and appropriate check constraints. If grants need `policy_version`, `contact_binding_id`, and separate bindings for later verification, store or reference them explicitly.

### 7.2. Lock ordering

For attempts with real bindings, an example lock order is:

~~~text
account_security -> contact_binding -> attempt -> disclosure_grant
~~~

Contact change, revocation, resend, and grant consumption paths must follow compatible coordination mechanisms. Locking only the attempt allows a concurrent contact change on another row to slip through unchecked.

Attempts without eligible bindings must still go through bounded processing, yield appropriate public responses, and have zero capability to mint grants. Never expose that attempt classification to the client.

### 7.3. Pseudocode for a verification attempt

The example below illustrates business boundaries, not framework-complete production code:

~~~java
VerificationResult verify(VerificationCommand command) {
    inputLimits.check(command);
    recoveryLimiter.check(command.context());

    VerificationResult result = transactions.execute(tx -> {
        LockedRecoveryState state =
                recoveryStore.lockFromTrustedContext(
                        tx, command.attemptId(), command.context());

        if (!state.isPendingAndUsableNow()) {
            return VerificationResult.denied();
        }

        if (!codeVerifier.matches(
                state.challenge(), command.code())) {

            // Record failure and lock challenge when budget is exhausted.
            recoveryStore.recordFailure(tx, state);
            return VerificationResult.denied();
        }

        // Verify tenant, contact version, binding, purpose,
        // disclosure policy, and sufficient evidence combination.
        disclosurePolicy.requireEligible(state);

        int changed = recoveryStore.markVerifiedIfPending(
                tx, state.attemptId(), state.generation());

        requireExactlyOne(changed);

        DisclosureGrant grant =
                disclosureGrants.createForAttempt(tx, state);

        securityEvents.recordVerificationSuccess(tx, state);
        return VerificationResult.granted(grant);
    });

    // transactions.execute returns success only after commit.
    return result;
}
~~~

`lockFromTrustedContext` must re-read authoritative state and never trust arbitrary account IDs or tenant IDs in the request. Tenants are resolved and verified from trusted context/routes, then cross-checked against the attempt.

`isPendingAndUsableNow` must check expiration using current time after lock acquisition, attempt budget, generation, and revocation state. A matching code must not bypass a changed contact.

The wrong-code branch must commit the incremented counter before returning the public error. Throwing an exception that rolls back the whole transaction immediately after `recordFailure` erases the failure count. A separate durable limiter mechanism can be used, provided that boundary is explicitly defined.

Malformed inputs and requests blocked prior to the transaction still count toward appropriate anti-abuse limits; never let malformed requests become free unlimited probes.

Plaintext grant tokens should be sufficiently random, e.g., 32 bytes from a CSPRNG; store only the digest and return the token only after commit. Creating the grant, transitioning `PENDING -> VERIFIED`, and recording the success event must commit together. Never return a token before knowing the commit succeeded.

When two requests with the same code run on two instances, only one may transition state and create a grant. A JVM `synchronized` block or a disabled UI button does not guarantee this cluster-wide.

## 8. From successful verification to username disclosure

### 8.1. Grant only necessary authority

A disclosure grant can carry purpose `DISCLOSE_USERNAME`, short lifetime, and single result-read semantics in the illustrative design. It must be rejected at sign-in, password change, MFA removal, or email change endpoints.

If the same token format serves multiple workflows, every consumer must verify purpose, audience, tenant, and status. Never use a generic `isValidToken` helper that skips specific authorization checks.

A result-reading request must re-verify:

- The token matches a committed grant and has the right purpose.
- The grant is unexpired, unused, and unrevoked.
- Context binding remains valid if required.
- The account and contact remain eligible for disclosure.
- Contact version and policy have not changed in ways invalidating permission.
- The username is fetched for the exact bound account ID and tenant.

Never accept an `accountId` from the request body to decide which account to display after verifying a different grant. That is an authorization flaw even if the OTP checked out cleanly.

### 8.2. Conditional result reading

After locking and verifying account/contact/grant per convention, a decisive update statement might look like:

~~~sql
-- PostgreSQL example, not a complete transaction.
-- :server_* and :locked_* parameters are determined by the backend.
UPDATE username_disclosure_grant
SET used_at = clock_timestamp()
WHERE id = :server_grant_id
  AND token_digest = :server_token_digest
  AND purpose = 'DISCLOSE_USERNAME'
  AND tenant_id = :server_tenant_id
  AND contact_version = :locked_contact_version
  AND used_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > clock_timestamp()
RETURNING account_id;
~~~

Exactly one row must match. Prior to this, the backend checks the current contact, policy version, and binding; checking `contact_version` against an unverified parameter alone is insufficient.

In the same transaction, fetch the current username of the returned `account_id`, scoped strictly to the tenant and confirmed permitted by policy. If the query or final check fails, roll back so a failed disclosure without a valid result is not marked consumed. Return the username only after commit.

The grant must store fields or references needed for these checks, including `purpose`, `contact_binding_id`, policy version, and context binding. The schema in Section 7 is an abbreviated model, not a substitute for full column definitions.

### 8.3. Minimal output

You can return just the login identifier and the product's valid sign-in destination:

~~~json
{
  "username": "nguoidung_minhhoa",
  "nextAction": "SIGN_IN"
}
~~~

Do not return date of birth, admin roles, suspension status, phone numbers, other emails, or tenants the person is not yet authorized to know.

If policy permits only partial hints, masked values still need protection. A pattern like `ng***_2024` can suffice to identify someone in a small set; masking characters is no substitute for verification.

Usernames fetched from the database must also be handled safely on display: context-encode output and never concatenate raw strings into HTML or uncontrolled URLs. Never place results in public URLs to avoid browser history and referrer leaks.

### 8.4. Do not automatically create a sign-in session

After receiving the username, the user proceeds to sign in under current policy. If they forgot their password, start password reset; if they lost MFA or passkeys, use the dedicated flow with matching evidence.

Never treat username recovery's `VERIFIED` status as setting `mfaSatisfied=true`. Never promote a context cookie directly into a full sign-in session. If real authentication later creates a session, manage the session using the system's framework and policies.

## 9. Replay, resend, contact change, and retry

### 9.1. Two concurrent verification requests

Both requests may receive the right code before either commits. Lock acquisition and conditional state transitions must guarantee one attempt mints at most one grant.

A unique constraint on `username_disclosure_grant(attempt_id)` acts as an extra safeguard. If a step fails after marking `VERIFIED`, the transaction must roll back both state and grant.

Never create a grant first, send the response, and only then mark the attempt verified. That gap allows issuing multiple grants.

### 9.2. Resend racing with verification

If resend commits first, the old generation is superseded; the old code must be rejected. If verification commits first, the attempt is closed; resend must not pull it back to `PENDING`.

The resend path must check bindings and coordinate with the verify path. A stranger creating another attempt must not gain authority to invalidate the attempt of a user holding a valid context.

Limiting concurrent attempts must balance guessing prevention against denial of service. Never solve this with a rule where any new request cancels all prior codes for the same email.

### 9.3. Contact changed or revoked

Suppose a challenge was issued when `contact_version=4`, yet the address changed to version 5 before verification:

~~~text
Attempt holds contact_version=4
  -> contact changes and version increments
  -> verify or disclosure reads current version
  -> denies authorization based on stale binding
~~~

Check at both the verify step and the disclosure step. Checking only at code-send time allows a code already sitting in an old inbox to disclose information even after that channel was revoked.

Contact changes, account deletion, and policy changes must coordinate against the same authoritative state. Do not update only a display cache.

### 9.4. Username changed or reassigned

Bind grants to immutable account IDs, not user-entered username strings. When reading results, fetch the current identifier of that exact account.

If the product requires invalidating grants whenever a username changes, add a corresponding version and check it at disclosure. Never use an old username as a lookup key and accidentally route to another account that just claimed that name.

A returned result is accurate only at the time of decision. Do not promise the username will never change after the user reads it.

### 9.5. Response lost after commit

Two boundaries need consideration:

| Failure | Possible state | Appropriate handling |
|---|---|---|
| Verify rolls back | Attempt did not create grant | Can retry if still eligible |
| Verify commits, response with grant token lost | Attempt closed, grant exists | Bound resume flow or restart per contract |
| Disclosure rolls back | Successful read not recorded | Can retry if grant remains valid |
| Disclosure commits, username response lost | Grant already marked used | Do not silently reset `used_at`; use designed continuation mechanism |

If only a grant token digest is stored, the server cannot regenerate the plaintext token from the digest. An idempotency or resume mechanism must be designed upfront, bound to the exact attempt/context, and re-checking current state.

You can opt for strictly one read to simplify security, provided you accept and explain limitations when responses drop. If allowing replay of the same result within a short window, constrain recipient, lifetime, and revocation; it is not an indefinite username-query privilege.

## 10. Multiple accounts, tenants, and shared mailboxes

### 10.1. One email does not always equal one account

Models can include multiple personal accounts, family accounts, distinct roles, or multiple tenants sharing an address.

Never do:

~~~text
Receive email OTP
  -> SELECT all accounts in all tenants with similar email
  -> return all usernames, roles, and organizations.
~~~

Proof must be evaluated per binding permitted by policy. One challenge must never implicitly expand scope after verification.

Design options include:

- Processing strictly within the tenant resolved from appropriate context.
- Returning a policy-permitted username subset within the right scope.
- Requiring extra evidence before disclosing sensitive accounts.
- Routing to separate support when links are ambiguous.

If users must pick an organization, do not show a list of organizations linked to the email before sufficient proof exists. Tenant names themselves can be protected information.

### 10.2. Shared mailboxes and delegates

Someone reading a group mailbox does not automatically have authority to know every account of everyone who ever used it. Similarly, a parent's or delegate's email must tie to explicit delegate permissions in application policy, rather than inferring rights from receiving an OTP.

If shared contacts are a supported model, explicitly define who gets what and which limits apply. Never paper over it by returning a full list and asking the recipient to "pick your account."

### 10.3. SSO accounts and external usernames

The application might not manage usernames used at an IdP. After verification, return only identifiers or guidance the application is authorized and accurately positioned to give.

Never invent local passwords, bypass SSO, or guess usernames at external providers from an email. When redirecting users to an IdP, use trusted destinations and keep tokens/grants out of redirects.

An active SSO session may help identify an account per policy and verified assertions; a cookie from another application is not automatically valid proof for recovery in this tenant.

## 11. Understanding email verification and fallback paths

### 11.1. Receiving email is not login authentication

NIST disallows email as an out-of-band authenticator under its authentication model, while noting exceptions for address confirmation and recovery codes. Therefore, do not interpret sending username-recovery codes via email as creating MFA or certifying AAL2. Conversely, do not conclude email is banned for all confirmation or recovery workflows. [NIST SP 800-63B-4, Out-of-Band Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#out-of-band-authenticators).

The design in this lesson uses challenges to authorize username disclosure per policy, not to mint sessions. If the outcome grants stronger privileges, re-evaluate all evidence and corresponding standards.

Manual codes or bearer links can be relayed through phishing. Attempt binding prevents cross-transaction mixing, yet does not guarantee stopping a fake page asking the user for the code while an attacker waits live.

### 11.2. Users who no longer control registered channels

Never allow changing code-delivery channels based solely on name, date of birth, or a partial username. That alters recovery authority, no longer just recovering an identifier.

Alternatives include:

- Another registered and still-usable authenticator.
- Passkeys capable of identifying accounts without typing a username first, if supported by the product.
- An established independent recovery mechanism.
- Verifiable support suited to the data and account model.

Do not trap users in a loop requiring a username in order to use the very method meant to find the username. If current protocols or UIs lack username-less discovery, design an explicit fallback path.

### 11.3. Manual support

Staff need to know whether they are authorized solely to disclose a username or perform broader recovery operations. Support tools should enforce the same scope policies and write audit logs.

Knowing profile data can help locate accounts internally, but does not grant callers the right to read the username. For accounts never tied to real-world identities, newly presented ID documents also do not prove the presenter is the original owner.

Never ask users to read verification codes to staff over chat to bypass authoritative verification checks. Assisted recovery needs its own process with clear evidence, limits, and ability to refuse when criteria are unmet.

## 12. Preventing response leaks and abuse

### 12.1. Pre-verification leak channels

More than wording can expose accounts:

| Surface | Leak example to avoid |
|---|---|
| HTTP status | Account exists returns 202, absent returns 404 |
| JSON | One branch includes `eligible=true` or `accountCount` |
| Headers, cookies | Only real accounts set a distinguishing cookie or header |
| Redirect | Redirecting to a URL containing the account's username or tenant |
| Timing | Only real cases wait for synchronous mail sending |
| Hints | Showing another masked email or partial username too early |
| Polling | Showing mail delivery status or issued code before authorized |
| Error messages | "Right code, but account is suspended" |

OWASP notes that HTTP status codes and processing times can become differentiators even when generic message wording matches. [OWASP Authentication, Error Codes and URLs](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#error-codes-and-urls).

You do not need to make every syntax error and infrastructure failure identical. Input or transient errors can be returned consistently per contract, provided they reveal no account secret. For code errors, use a generic response such as:

> Unable to verify this request. Check the code or start over following the instructions.

Success responses may differ once sufficient proof exists; that is intentional disclosure within policy. The goal is preventing unauthorized callers from distinguishing accounts via error branches or metadata.

### 12.2. Multi-dimensional rate limiting

Apply appropriate budgets to attempt creation, resends, code entry, grant issuance, and result reads. Layers to coordinate:

- Attempt and generation.
- Normalized contact or target account.
- Access source and context.
- Tenant and notification provider capacity.
- Global budget against distributed attacks.

Limiters must be shared or have equivalent guarantees across multi-instance deployments. Never let resends or new attempts clear backoff.

If using per-contact limiter keys, HMAC keys can avoid logging plaintext emails. Those keys still need protection; they do not make data wholly anonymous.

Never let rate limits or remaining-quota headers reveal account existence. Buckets for unmatched inputs also need matching public behavior. CAPTCHA can add a signal but never replaces OTP binding and single-use state.

### 12.3. Keeping the service available to legitimate users

Do not lock account sign-in just because outsiders send many username recovery requests. You can lock brute-forced challenges, throttle sending sources, and provide controlled restart paths.

Email rate limits must stop harassment without giving strangers power to permanently disable the owner's channel. Monitor abuse-driven budget exhaustion and provide support paths that do not weaken verification rules.

## 13. Delivering codes, audits, and secret handling

### 13.1. Codes must be delivered operationally

A database storing only one-way verifiers cannot reconstruct plaintext codes to send. If using workers/outbox for delivery, design proper secret transfer—such as an encrypted payload with a separately managed key, tight read permissions, and short TTL.

This is delivery-transport data, distinct from ordinary audit events. Never put plaintext codes into multi-consumer events or long-term retention stores. Purge delivery payloads per lifecycle after completion or expiration.

Workers must verify current generation and expiration, manage retries, and tolerate duplicate events. Never let a stale queue retry resurrect a canceled generation.

Notifications should contain only the code or instructions plus minimal context. If the goal is disclosing the username only after in-app verification, never include the username inside the challenge email itself; doing so bypasses the designed disclosure step.

### 13.2. What must never be logged

Never log:

- OTPs, grant tokens, context secrets, or cookies.
- Code/token verifiers in logs or metrics.
- Full emails, phone numbers, or usernames without an established need.
- Secret request/response bodies in proxies, APM, traces, or session replay.

An audit event might look like this; values are illustrative only:

~~~json
{
  "eventId": "evt-username-example-01",
  "eventType": "USERNAME_RECOVERY_VERIFIED",
  "attemptRef": "attempt-internal-42",
  "contactBindingRef": "contact-internal-17",
  "tenantRef": "tenant-internal-03",
  "outcome": "COMMITTED"
}
~~~

Record timestamps and minimal internal reasons for investigation, enforcing access control and retention. Distinguish `VERIFIED` from `USERNAME_DISCLOSED`: proving eligibility does not mean the client actually received the response carrying the username.

Do not log success before commit if uncommitted states cannot be distinguished. When responses drop, audits confirm only that the server executed the recorded step, not that the recipient read the info.

### 13.3. Protecting code-entry and result pages

Use HTTPS, appropriate cache and referrer restrictions, and minimize third-party scripts on pages holding secrets. For example:

~~~http
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

When using cookies, apply protective attributes and CSRF defenses per architecture. An unguessable attempt ID alone does not replace context binding or CSRF defenses.

For links replacing manual codes, never disclose usernames or consume authority merely because an email scanner issues a `GET`. Require an appropriate intentional step. URL tokens can also leak into logs before pages send protective headers; strip them at ingress infrastructure.

## 14. Scenarios and required verification checks

### 14.1. User forgot username, contact changes mid-flow

An has an account in tenant A, still controls his registered email, yet forgot his username.

1. An submits his email in tenant A's flow. The response does not confirm account existence.
2. Backend locates eligible bindings, creates an attempt with `contact_version=6` and context binding.
3. The code is sent to the right channel; verification requests must present the matching attempt and context.
4. On wrong code, failure budget updates durably and the response leaks no account state.
5. On right code and satisfied policy, the transaction transitions the attempt to `VERIFIED` and mints a disclosure grant.
6. Before An reads the result, the contact is revoked or updated to version 7.
7. The result endpoint checks current state and rejects grants tied to the old binding.
8. An follows guidance to restart or contact support appropriately; the old grant is not reopened.

If the contact did not change and all conditions remain valid, An receives the current username of the right account, then signs in normally. No step removes MFA or changes passwords.

If An also has an account in tenant B, tenant A's grant does not permit listing it. Even when both accounts share an address, the verified scope must be respected.

### 14.2. Verification scenarios for implementation

This table states design verification requirements, not test results run against an application.

| Scenario | Outcome that must be proven |
|---|---|
| Contact matches or does not match | Initiation leaks no existence via response or metadata |
| Right code, right context, and satisfied policy | One attempt produces at most one disclosure grant |
| Right code but wrong attempt/context | No grant issued |
| Code from a different purpose | Useless for username recovery |
| Client tampers with account ID or tenant | Does not alter the authorized disclosure target |
| Code with leading zeros | Handled in exact format without stripping or mangling |
| Multiple wrong code entries | Counter persists across requests and limits are enforced |
| Two instances verify the same code | At most one committed grant-issuing outcome |
| Resend races with verification | Generations and states are respected |
| New attempt created or IP changed | Does not reset contact/account attempt budget |
| Contact changes before verification | Proof from old binding is rejected |
| Contact changes after verification, before disclosure | Old grant does not disclose username |
| Username changes or is reassigned | Does not route to another account via old name string |
| Same email across multiple tenants | No automatic listing outside scope |
| Shared mailbox or newly entered contact | Does not treat code recipient as owner of every account |
| Valid grant sent to reset/login endpoint | No privilege granted beyond purpose |
| Commit succeeds but response lost | No grant or re-disclosure violating retry contract |
| Code-sending queue duplicates or delays | Never revives an old-generation code |
| Email scanner opens link | Does not automatically complete disclosure |
| Logs, traces, metrics, and session replay | Free of secrets or unneeded identifiers |
| Verification service or state store unavailable | Never skips verification or falls back to knowledge questions |
| Backup restored before code/grant usage | Safeguards prevent already-used permissions from reviving |

Checks must inspect disclosed data and actual granted privileges, not merely HTTP codes. An error response that still dispatched the username in an email or recorded it in analytics remains an out-of-policy disclosure.

For restores/failovers, single-use and revocation history must be preserved or reliably reconciled. If history is lost, affected attempts/grants must be handled before resuming acceptance; application locks alone cannot repair rolled-back state.

## 15. References and example scope

- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages): anti-enumeration responses and discrepancy channels.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request): recovery request controls and anti-abuse patterns.
- [NIST SP 800-63B-4 — Out-of-Band Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#out-of-band-authenticators): distinguishing email confirmation/recovery from authenticators.
- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): recovery address establishment and policy.
- [RFC 5321, Section 2.4](https://www.rfc-editor.org/rfc/rfc5321.html#section-2.4): email address comparison semantics.

The 8-digit code, 5-minute lifetime, 5-attempt budget, HMAC, grant model, and lock ordering are illustrative choices. When applying them, evaluate against real disclosure risks, account policies, session architecture, and data sources; this lesson does not certify compliance or assurance levels for any specific implementation.
