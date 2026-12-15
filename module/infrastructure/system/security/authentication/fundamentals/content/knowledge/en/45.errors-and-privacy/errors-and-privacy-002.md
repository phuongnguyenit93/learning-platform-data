# Account enumeration — Preventing account existence probing

> **Chapter:** Error and privacy  
> **Topic:** Account enumeration

**Account enumeration** is the technique of determining whether an account exists in a system by observing application responses. An attacker can test usernames, emails, phone numbers, employee IDs, or other identifiers across features such as login, registration, forgot password, MFA, recovery, invitations, and APIs. If the system responds differently depending on account state, the attacker can infer valid identities even without knowing a password.

Account enumeration generally requires no code-execution exploit. Even a minor difference in error messages, HTTP status, redirects, response size, processing time, CAPTCHA behavior, rate limits, or MFA flows can form an oracle. A harvested list of valid accounts can then fuel credential stuffing, password spraying, targeted phishing, spam, social engineering, or personal data inference.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, connecting authentication, passwords, MFA, recovery, SSO, error handling, and privacy. The focus is on identifying oracles that disclose account state, designing indistinguishable responses, curbing abuse without enabling false user lockouts, and testing every flow capable of exposing identity existence.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Explain account enumeration and distinguish it from credential stuffing, password spraying, and brute force.
2. Identify oracles across message content, status codes, redirects, timing, response size, rate limits, and UI behavior.
3. Analyze at-risk endpoints including login, registration, password reset, MFA, recovery, invitation, and account linking.
4. Design uniform responses for existing and non-existent identities while preserving helpful UX.
5. Mitigate timing and side-channel leakage using asynchronous processing, equivalent code paths, and sensible limits.
6. Apply multi-dimensional rate limiting, abuse detection, and timely CAPTCHA/risk challenges.
7. Avoid turning account lockouts or recovery into DoS vectors or unauthorized identity verification tools.
8. Balance privacy, accessibility, support operations, and intentional discoverability needs.
9. Build a test plan to measure account-state distinguishability across all interfaces and APIs.

## 2. What is account enumeration?

An application may expose several workflows that need to know whether an identifier exists. For instance, users enter an email to sign in, register, reset a password, or send an invitation. If the outcome differs between existing and non-existent accounts, the system inadvertently provides a membership check against its user directory.

Examples:

| Request | Vulnerable response |
| --- | --- |
| Sign in with non-existent email | "Account does not exist" |
| Sign in with existing email and wrong password | "Incorrect password" |
| Forgot password for non-existent email | "User not found" |
| Forgot password for existing email | "Reset email sent" |
| Register with already-used email | "Email is already registered" |
| Register with new email | "Registration successful" |

Attackers do not need to succeed at logging in. Simply sending probe requests and classifying responses allows them to harvest a list of accounts.

### 2.1. What can enumeration reveal?

- Whether an email or username is registered with the service;
- Whether a phone number is associated with an account;
- Whether an employee belongs to an organization or tenant;
- Whether an account has MFA enabled;
- Whether an account is active, suspended, locked, or unverified;
- Which IdP/SSO provider a user is linked to;
- Whether a specific recovery channel or authenticator exists;
- Whether an account belongs to a privileged group or holds a sensitive role.

Not every piece of information above must be hidden in every product. However, disclosure must be intentional, properly authorized, and governed by clear policy.

## 3. Distinguishing enumeration from login attacks

| Technique | Goal | Key difference |
| --- | --- | --- |
| **Account enumeration** | Find existing accounts/identifiers | Exploits differences in responses |
| **Credential stuffing** | Test username/password pairs leaked elsewhere | Reuses existing credentials, typically across many accounts |
| **Password spraying** | Test a few common passwords across many accounts | Reduces lockout risk from trying too many passwords on one account |
| **Brute force** | Guess passwords or verification codes | Concentrates on trying many secret values |
| **Password reset abuse** | Misuse recovery functionality | Can cause spam, account takeover, or disruption |
| **Identity discovery** | Find identities via directory or sharing features | Can be legitimate behavior if intentionally public by product design |
| **User tracking** | Link activity to a user | May use identifiers, cookies, or fingerprints rather than auth endpoints |

Enumeration is often a reconnaissance step that makes subsequent attacks far more effective. A verified list of valid emails lets attackers focus phishing or credential stuffing on real accounts.

## 4. Threat model and privacy impact

### 4.1. Who can the attacker be?

- Unauthenticated internet users without an account;
- Registered users probing other accounts;
- Botnets or automated scripts;
- Attackers holding emails/phone numbers from public sources;
- Competitors trying to identify employees, customers, or members of an organization;
- Insiders authorized to call an API but not authorized to view the directory.

### 4.2. Attacker goals

- Harvest a list of valid accounts;
- Identify administrative accounts or target employees;
- Learn whether a person uses a sensitive service;
- Identify which accounts lack MFA or have weak recovery methods;
- Prepare credential stuffing or phishing campaigns;
- Trigger spam or account lockouts;
- Correlate identities across multiple services.

### 4.3. Impact

Account existence itself can be personal data. Disclosing that an email holds an account at a healthcare, financial, educational, or specialized organization can reveal sensitive relationships. On enterprise platforms, account lists also help attackers map org charts and select high-privilege targets.

## 5. Channels that create account enumeration

Enumeration can occur outside the login screen. The entire account lifecycle must be reviewed.

| Channel | Leakage example |
| --- | --- |
| Login | "Unknown user" vs. "Wrong password" |
| Registration | "Email already registered" |
| Password reset | Only existing accounts receive a success message |
| MFA enrollment | Explicitly reports whether the account already has an authenticator |
| MFA challenge | Different responses depending on whether MFA is enabled |
| Account recovery | "No recovery phone" or "Email does not match" |
| Invitation | Reveals whether an email already belongs to the tenant |
| SSO discovery | Exposes which IdP or tenant a domain uses |
| Account linking | Reveals an identity is already linked to another user |
| Username availability | API returns true/false for each username |
| Profile lookup | Searching by email or phone reveals the account |
| API/GraphQL | Resolver returns object/null or distinct error codes |
| Support workflow | Helpdesk confirms account existence before verifying the caller |

### 5.1. The UI is not the entire surface

A web page may display a generic message while the underlying API still returns distinguishing error codes. GraphQL might return `data: null` in one case and an error with an extension code in another. A mobile app might render a generic message while the raw JSON response still contains an `account_exists` field.

### 5.2. Side channels outside the response body

Differences can appear in:
- HTTP status;
- Headers;
- Redirect URLs;
- Response length;
- Response time;
- Size or count of emails/SMS sent;
- Whether CAPTCHA or a challenge is triggered;
- Rate limit counters;
- Connection close/reset behavior;
- Audits or telemetry accessible to the user.

## 6. Designing uniform responses

The goal is to make account state difficult for an attacker to distinguish from external responses while still handling requests accurately on the server.

### 6.1. Login

A generic message might be:

> Unable to sign in with the provided credentials. Please check your information or use the account recovery process.

Do not specify on the same public endpoint whether the email does not exist, the password is wrong, the account is locked, or it is unverified. For existing accounts that are locked, the system must still enforce internal policy and notify via a verified channel.

### 6.2. Password reset

A response might be:

> If an account matches the provided information, we will send instructions to the registered contact channel.

The message should be identical whether the account exists or not. Do not claim an email was sent if the system has not performed the action; phrase it as "if a matching account exists, instructions will be sent."

### 6.3. Registration

If an email is already registered, you can return a generic acknowledgment stating that the request was received and instructions will be sent to that address if action is required. Legitimate users receive a private notice in their inbox. Do not directly return "email already exists" on a public endpoint if privacy policy requires protecting account existence.

### 6.4. Do not produce misleading messages

Uniform responses do not mean lying about transaction status. If a request is rate limited, hits a system error, or is malformed, return the corresponding error without leaking account state. Messages should accurately reflect what the system actually did.

## 7. Enumeration-resistant login flow

A login flow can verify the account internally while emitting equivalent external responses.

~~~mermaid
flowchart TD
    A["Receive username and password"] --> B["Normalize identifier"]
    B --> C["Apply rate limits and abuse checks"]
    C --> D["Look up account or dummy verifier"]
    D --> E["Run password verification"]
    E --> F{"Valid auth and account eligible?"}
    F -->|"Yes"| G["Create session per policy"]
    F -->|"No"| H["Do not create session"]
    G --> I["Success response"]
    H --> J["Generic error response"]
~~~

### 7.1. Dummy password verifier

If the account does not exist, the system can run password hash verification against a dummy verifier with equivalent parameters. This reduces the timing difference between "no account" and "wrong password."

The dummy verifier must be pre-generated with the same algorithm/cost parameters and must not be tied to any real account. Do not take an immediate early-return branch for non-existent users while real accounts run an expensive KDF.

### 7.2. Handling account state

An account may exist yet be disabled, locked, pending verification, or suspended. After credential verification, the server applies internal state and policy. Externally, avoid revealing specific state to unauthorized callers; support guidance can be sent over a verified channel.

### 7.3. Do not skip password protections

Anti-enumeration does not replace password hashing, breached-password screening, rate limiting, MFA, or bot defense. Never weaken password verification just to lower response latency.

## 8. Timing side channels

Even when content and status match, processing time can differ enough to classify accounts.

Examples:
- Non-existent account returns immediately;
- Existing account runs Argon2/bcrypt;
- Account with MFA runs an extra query;
- Locked account returns before verifying the password;
- Account with a linked IdP makes an external service call.

### 8.1. Ways to reduce timing leakage

- Use a dummy verifier for non-existent accounts;
- Keep execution paths comparable across states;
- Avoid extra queries that only run for a subset of accounts when possible;
- Use queues/background processing for email/SMS delivery;
- Normalize database and cache operations;
- Measure latency distributions across many trials, not just a single request;
- Enforce rate limits to restrict large sample collection.

### 8.2. Do not rely on fixed sleeps

Adding a fixed delay slows down the entire system and still fails to eliminate statistical differences. Attackers can collect multiple samples or spot distinct timing distributions. Focus on comparable code paths, asynchronous processing, and reducing observable signals.

### 8.3. Timing does not need to be strictly identical

The practical objective is to prevent reliable differentiation within the threat model, not to guarantee identical execution time down to the microsecond for every request. Balance privacy, latency, resources, and DoS resistance.

## 9. HTTP status, headers, and response shape

Responses should maintain consistent semantics across different account states.

### 9.1. Status codes

If a login endpoint returns 404 for a non-existent user and 401 for a wrong password, the status code itself becomes an oracle. Consider using the same status for invalid credential cases while keeping distinct statuses for account-state-independent errors like malformed requests or rate limits.

### 9.2. Response body

Avoid fields such as:
- `account_exists`;
- `user_found`;
- `mfa_enabled`;
- `recovery_method_count`;
- `account_status`;
- `registered_email`;
- `next_step` appearing only when the account exists.

Keep the response schema structurally identical, delivering specific actions through a verified channel.

### 9.3. Headers and redirects

Inspect:
- `Location` header;
- `Retry-After`;
- `WWW-Authenticate`;
- `Set-Cookie`;
- `Cache-Control`;
- Custom headers from gateways;
- Redirects to an IdP or recovery route.

Do not let redirects or headers disclose whether an account uses SSO, has MFA, or is locked when the caller is not authorized to know.

### 9.4. Caching

Login and recovery responses must not be publicly cached. Set appropriate `Cache-Control` headers and prevent shared caches from mixing responses across accounts or requests. Cache keys must not leak identifiers or serve one user's response to another request.

## 10. Password reset and recovery without disclosing accounts

Password reset is a common enumeration endpoint because the system should only send a link when an account exists.

### 10.1. Safe workflow

1. Receive identifier and normalize according to account rules.
2. Apply rate limiting and abuse detection.
3. Immediately return a generic response per contract.
4. If the account exists and is eligible, create a server-side recovery transaction.
5. Send email/SMS via a queue without blocking the public response on the provider.
6. Issue a token with a short TTL, purpose binding, one-time consumption, and subject binding.
7. When the token is redeemed, check current account state and apply recovery policy.
8. Notify the registered channel per policy.
9. Write an audit record without storing the token or OTP.

### 10.2. Do not generate tokens for non-existent accounts

There is no need to generate a valid recovery token for a non-existent account. However, the external response must remain the same. You may enqueue a no-op task or follow the same contract without issuing an exploitable token.

### 10.3. Do not disclose recovery channels

Avoid returning "SMS sent to number ending in 42" before the user is sufficiently verified. If hints are needed, display them only after a policy-approved verification step and mask data aggressively.

## 11. Registration and account linking

### 11.1. Registration

An endpoint checking whether an email is taken can act as a direct oracle. Options include:
- Return a generic response and send instructions via email;
- Verify email ownership before completing account creation;
- Allow legitimate users to proceed via a secure sign-in/recovery flow;
- Avoid public username availability endpoints unless there is an explicit product need.

If a product maintains a public directory, explicitly define which fields are public and who can search, rather than leaking existence accidentally through registration errors.

### 11.2. Account linking

When linking an IdP or social identity, do not reveal that an email/identity is already linked to another account before verifying control over both identities. Never auto-merge accounts solely because emails match.

### 11.3. Invitations

A message like "this email already belongs to the tenant" can disclose organizational relationships. Return a generic acknowledgment that the invitation was processed, and send guidance to authorized parties via a verified channel. Admins with tenant management privileges can view membership status inside an authorized admin UI.

## 12. MFA enrollment and challenges

MFA endpoints can reveal whether an account has MFA enabled, which authenticator types it uses, or how many factors are registered.

### 12.1. Do not disclose factors before verification

Never return a full list like "SMS, TOTP, passkey" to anyone who only supplies an email. Show a generic prompt or masked hint only after the password/primary factor is verified and policy permits.

### 12.2. MFA challenges

If one account lacks MFA while another has it enabled, responses must not expose that status to unauthenticated attackers. Use a uniform flow structure and issue real challenges only after primary authentication succeeds.

### 12.3. Enrollment and recovery

Adding or removing authenticators requires re-authentication and notification. Recovery factors must not serve as discovery endpoints. State-changing operations must be bound to the account, purpose, session, and TTL.

## 13. SSO discovery and identity providers

Some systems select an IdP based on email domain or tenant. If a public endpoint reveals "this domain uses Okta/Entra/Google" or "account does not exist in this organization," attackers can map organizational infrastructure.

### 13.1. Domain discovery

Expose IdP discovery only if required by product design. Restrict it via verified domains, tenant invitations, or controlled flows. Do not return internal tenant or IdP lists for arbitrary email queries.

### 13.2. OIDC/SAML errors

Do not expose account existence through custom errors prior to completing protocol checks. Still enforce all required protocol validations: issuer, audience, redirect URI, state, nonce, signature, and replay protection. Uniform responses never mean skipping validation.

### 13.3. Intentional tenant discovery

Some SaaS platforms allow users to find their organization. Provide an explicit organization slug or public domain intentionally published by the organization. Keep this discoverability feature separate from login endpoints and never disclose individual membership.

## 14. APIs, GraphQL, and mobile clients

Enumeration is typically easier to automate over APIs than web UIs.

### 14.1. API contracts

- Use a consistent response schema for non-public account states;
- Never return boolean fields revealing account existence;
- Map internal error codes to appropriate public responses;
- Never let exception messages or stack traces leak data;
- Enforce rate limiting at both gateway and service layers;
- Audit legacy API versions as well.

### 14.2. GraphQL

Resolvers can return null, different error paths, or distinct extension codes. Check:
- Data shape;
- Error codes/messages;
- Resolver timing;
- Batch queries;
- Aliases and nested fields;
- Introspection or search resolvers;
- DataLoader/cache keys.

### 14.3. Mobile apps

Never rely on the client app hiding error messages. Attackers can call the API directly or inspect responses. Audit JSON payloads, statuses, deep links, push notifications, analytics events, and offline errors. Never implement account-existence logic solely on the client.

## 15. Rate limiting and abuse detection

Rate limiting reduces an attacker's ability to collect enough samples to enumerate and prevents spam. Limiting solely by IP is insufficient because attackers distribute traffic across sources or legitimate users share NATs.

### 15.1. Multi-dimensional limits

Combine:
- IP/network/ASN;
- Normalized or keyed-hashed account identifier;
- Device/session/browser signals;
- Client application/API key;
- Tenant/organization;
- Endpoint and purpose;
- Total requests over time;
- Error rate and ratio of distinct accounts probed.

Avoid using raw emails/phone numbers in broad metrics when unnecessary; use keyed HMACs to group identifiers while reducing data exposure, with managed keys and retention.

### 15.2. Avoid creating lockout DoS

If every failed attempt locks an account, an attacker can deliberately lock out victims by submitting bad passwords. Prefer multi-signal throttling, progressive delays, risk challenges, and protecting password verification capacity. If account locking is used, provide a safe recovery path and avoid exposing lock state to unauthenticated callers.

### 15.3. CAPTCHA and challenges

CAPTCHA can raise the cost of automation, but it is neither a privacy control nor an authentication factor. Trigger it based on risk/abuse signals, provide accessible alternatives, and avoid enabling it exclusively for existing accounts in a way that creates an oracle.

## 16. Timing, resource usage, and other side channels

Beyond execution time, attackers can compare:
- CPU cost of the password KDF;
- Number of database queries;
- Response size;
- When emails/SMS messages arrive;
- Whether cookies/sessions are created;
- Number of redirects;
- Rate limit headers;
- Error correlation IDs;
- Avatar/profile sizes or metadata;
- Presence of MFA setup endpoints.

Not every path needs identical resource cost. Identify externally observable signals and assess whether they are stable enough to infer account state.

## 17. Privacy and intentional discoverability

Not every product needs to hide account existence completely. Enterprise directories, social networks, or collaboration tools may require user lookup. The key is distinguishing:
- Intentionally public information;
- Information visible only to authenticated users or tenant admins;
- Internal account states that must remain hidden;
- Sensitive data such as recovery channels, MFA state, or suspension reasons.

### 17.1. Discoverability policy

Define:
- Who is allowed to search;
- Whether lookup uses email, username, phone, or directory ID;
- Whether results display name/avatar/organization;
- Whether opt-out or privacy settings exist;
- Bulk search limits;
- How search data is stored and audited.

### 17.2. Do not let generic responses break UX

If legitimate users need help accessing their accounts, provide safe guidance via verified email, an active session, or a support flow. Public responses can remain generic while tailored assistance is delivered after appropriate verification.

## 18. Logging, monitoring, and incident response

Systems must detect enumeration without creating another store of sensitive data.

### 18.1. Events to log

- Endpoint and purpose;
- Public outcome;
- Internal decision reason code;
- Identifier reference or keyed pseudonym;
- IP/network and device risk per policy;
- Attempt counts and endpoint distribution;
- Correlation ID;
- Rate limit/CAPTCHA decision;
- Timestamp and policy version.

Never log passwords, OTPs, recovery codes, access tokens, or session cookies.

### 18.2. Enumeration indicators

- Many distinct identifiers probed from a single source;
- One identifier probed across many IPs;
- High request rates on password reset or registration;
- Patterned sequences of usernames;
- Requests spread across multiple tenants;
- Repeated probes consistent with timing comparisons;
- Unusual ratios of existing vs. non-existent accounts.

### 18.3. Response actions

- Throttle suspicious sources or clients;
- Escalate risk challenges;
- Protect targeted endpoints;
- Assess what account data may have been harvested;
- Notify users if phishing or credential stuffing risks exist;
- Monitor subsequent login attempts;
- Adjust response contracts and regression tests.

Never bulk-lock accounts automatically simply because they were probed; that helps attackers trigger a DoS.

## 19. Enumeration-resistant login pseudocode

~~~text
login(identifier, password, request_context):
    normalized = normalize_identifier(identifier)
    enforce_multidimensional_rate_limits(
        identifier = keyed_hash(normalized),
        source = request_context.network,
        client = request_context.client
    )

    account = lookup_account(normalized)

    if account exists:
        verifier = account.password_verifier
    else:
        verifier = configured_dummy_password_verifier

    password_ok = verify_password(password, verifier)

    if account does not exist:
        authentication_ok = false
    else:
        authentication_ok = password_ok
            and account_is_eligible_for_authentication(account)

    if authentication_ok:
        session = create_session_with_current_policy(account)
        record_internal_success(account, request_context)
        return generic_success_contract(session)

    record_internal_failure(
        account_reference_if_known = account.reference,
        request_context = request_context
    )
    return generic_invalid_credentials_response()
~~~

This pseudocode illustrates logic only. Production implementations must handle timing, password KDF capacity, account lock policy, MFA, breached passwords, session rotation, auditing, error mapping, and race conditions. Never expose account existence via responses, headers, or observable side effects.

## 20. Account-hiding password reset pseudocode

~~~text
request_password_reset(identifier, request_context):
    normalized = normalize_identifier(identifier)
    enforce_reset_rate_limits(
        identifier = keyed_hash(normalized),
        source = request_context.network
    )

    account = lookup_account(normalized)

    if account exists and account_is_recoverable(account):
        enqueue_recovery_message(
            account_reference = account.reference,
            purpose = PASSWORD_RESET,
            ttl = configured_short_ttl
        )
        record_internal_reset_request(account.reference)
    else:
        record_internal_nonmatching_request(
            identifier_reference = keyed_hash(normalized)
        )

    return same_public_response_for_all_account_states()
~~~

Do not generate usable recovery tokens for non-existent accounts. Queue consumers must verify account state and purpose before sending. Links/tokens must bind to the subject, TTL, and one-time consumption; never place secrets in logs or URL analytics.

## 21. Testing for account enumeration

Test in staging using test accounts in various states. Use identical request contexts and repeat sufficiently to compare response distributions.

| Area | Scenario | Expected result |
| --- | --- | --- |
| Login | Existing email + wrong password vs. non-existent email | Public response does not distinguish account state |
| Login state | Active, locked, suspended, pending verification accounts | Internal state not disclosed prior to authentication |
| Timing | Compare latency of known vs. unknown identifiers | No stable, easily exploitable difference |
| Status | Compare HTTP status codes | Uniform semantics for credential failures |
| Body | Compare JSON schema, message, and length | No `account_exists`/`status` fields |
| Headers | Compare redirects, cookies, retry headers | No account state leakage |
| Reset | Existing vs. non-existent account | Identical public response |
| Reset channel | Email/phone recovery | Channel not revealed prior to verification |
| Registration | Registered vs. unregistered email | Existence not directly exposed if policy requires hiding |
| MFA | MFA enabled vs. disabled account | Not exposed prior to primary authentication |
| MFA factors | Account with passkey/TOTP/SMS | Factor list not returned to unauthenticated callers |
| Recovery | Account without recovery factors | Private details not returned |
| Invitation | Email in tenant vs. not in tenant | Public response does not leak membership |
| Account linking | Identity already linked to another account | Owner not disclosed before verification |
| SSO discovery | Email domain with IdP/tenant | Disclosed only per discoverability policy |
| GraphQL | Null/error/extension codes | No resolver oracle |
| Mobile API | JSON/deep link/push metadata | No state leaked via client protocol |
| Rate limit | Probing many identifiers from one IP | Multi-dimensional throttling applied |
| Distributed sources | Same identifier from many IPs | Detection does not rely solely on IP |
| Lockout DoS | Attacker attempts to lock victim account | Not easily locked by unauthenticated requests |
| CAPTCHA | Known vs. unknown account | Challenge does not behave as an enumeration oracle |
| Cache | Requests across identifiers/tenants | Responses never reused across wrong scope |
| Logging | Debug/trace enabled | Passwords, OTPs, and tokens not logged |
| Accessibility | CAPTCHA/challenge accessibility | Legitimate users have an accessible path |

### 21.1. Statistical timing analysis

Do not declare timing safe from just a few requests. Collect many samples under identical conditions, compare medians and distributions, control for network noise, and test across account-state groups. The goal is detecting stable, exploitable differences, not demanding mathematically identical timings for every request.

### 21.2. Security invariants

- Public responses do not disclose account existence outside the discoverability policy;
- Statuses, headers, bodies, and redirects do not form unintended oracles;
- Reset/recovery never issues tokens for ineligible identifiers;
- Rate limits cannot easily be abused to lock victim accounts;
- MFA/recovery details are revealed only after appropriate verification;
- APIs, GraphQL, and mobile clients enforce the same privacy policy;
- Logs and telemetry never store authentication secrets.

## 22. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "User not found" vs. "Wrong password" | Direct account probing | Generic authentication failure |
| Reset returns "email not found" | Harvesting accounts via recovery | Generic reset response and queue |
| Dummy branch returns early | Timing oracle | Dummy verifier and equivalent execution path |
| Different HTTP status codes | Scripts classify accounts | Consistent status semantics |
| JSON includes `account_exists` | API oracle despite hidden UI | Remove field and normalize schema |
| MFA state leaked before login | Attackers target weak-MFA accounts | Disclose only after verification |
| Instant lockout on failure | Attacker-triggered DoS | Throttling and risk-based controls |
| IP-only rate limiting | Distributed enumeration | Multi-dimensional identifier/client/network limits |
| CAPTCHA shown only for real accounts | Challenge becomes an oracle | Trigger based on risk, not existence |
| Synchronous email sending | Timing leaks account state | Queue delivery and uniform response |
| GraphQL returns distinct error codes | Enumeration via API | Normalize resolver/error contract |
| Overly detailed SSO discovery | Leaks organization's tenants/IdPs | Intentional domain discovery |
| Helpdesk confirms email before proofing | Social engineering | Caller verification and scoped support |
| Shared cache serves responses | Cross-user response leakage | Proper cache control and scoped keys |
| Logging raw identifiers/secrets | Creates sensitive data store | Pseudonymization and secret redaction |

## 23. Production checklist

1. **Threat model:** Is account existence sensitive for these users/tenants?
2. **Endpoint inventory:** Are login, registration, reset, MFA, recovery, invitation, linking, and discovery all inventoried?
3. **Response contract:** Are body, status, headers, and redirects consistent with privacy policy?
4. **Timing:** Do known/unknown accounts follow comparable paths with a dummy verifier where appropriate?
5. **Async work:** Are email/SMS and side effects queued without creating a timing oracle?
6. **MFA:** Is factor state hidden prior to verification?
7. **Recovery:** Does recovery avoid disclosing channels or issuing tokens with wrong subject/purpose?
8. **Registration:** Is account existence protected from unintended availability API leakage?
9. **Federation:** Is SSO/IdP discovery scoped by tenant/domain policy?
10. **API coverage:** Do REST, GraphQL, mobile, and legacy APIs share the same contract?
11. **Rate limits:** Are limits enforced across identifier, source, client, tenant, and endpoint?
12. **DoS resistance:** Are victim accounts protected against lockouts from unauthenticated requests?
13. **CAPTCHA:** Is it triggered solely by risk and backed by an accessible path?
14. **Monitoring:** Is enumeration detected without bulk-locking accounts?
15. **Logging:** Are passwords, OTPs, tokens, cookies, and recovery secrets excluded?
16. **Privacy:** Are identifiers, IPs, and events minimized, access-controlled, and retention-bounded?
17. **Discoverability:** Does any public directory have a clear purpose, permissions, opt-out, and rate limits?
18. **Testing:** Does the regression suite compare status/body/headers/timing across all account states?

## 24. Scenario exercise

A learning platform exposes the following endpoints:
- Login returns 404 if the email does not exist and 401 if the password is wrong;
- Password reset returns "Account not found" when the email is unregistered;
- Registration returns 409 if the email already exists;
- The MFA endpoint returns the list of enabled authenticator types;
- A GraphQL resolver returns `null` if no user exists, but returns error code `ACCOUNT_SUSPENDED` if the account is locked;
- Rate limiting is solely IP-based and automatically locks accounts after five failed logins.

An attacker uses a list of emails from public sources to probe instructor accounts and launch targeted phishing.

**Tasks:**

1. Identify at least **eight oracles** or leakage paths for account state in this system.
2. Design uniform response contracts for login, reset, registration, and MFA.
3. Propose a dummy verifier and a method to test for timing side channels.
4. Design multi-dimensional rate limiting without enabling lockout DoS.
5. Determine which data may be public in a directory and which must be protected.
6. Write tests covering REST, GraphQL, and mobile APIs.
7. Propose telemetry to detect enumeration without logging passwords/OTPs or exposing extra personal data.

**Reference solution hints:** Normalize responses/status/body/headers; process resets asynchronously with generic responses; hide MFA/recovery state until primary authentication; apply a dummy KDF; rate limit by identifier and client/network; avoid locking accounts solely on unauthenticated attempts; monitor patterns probing many identifiers.

## 25. Key takeaways

- **Account enumeration** is inferring account existence from differences in responses or side channels.
- Enumeration can occur across login, registration, reset, MFA, recovery, invitations, account linking, SSO discovery, and APIs.
- Generic errors must be applied consistently across body, status, headers, redirects, and response shapes.
- Dummy password verifiers and comparable execution paths reduce timing leakage; fixed delays are not a complete solution.
- Password resets should return uniform responses and handle email/SMS asynchronously.
- MFA and recovery details must be disclosed only after appropriate verification.
- Rate limiting must be multi-dimensional and avoid lockouts easily abused for DoS.
- Discoverability can be a legitimate feature, but must be intentionally designed, explicitly public, and bounded.
- Logging and monitoring must support enumeration detection without storing passwords, OTPs, tokens, or recovery secrets.

Account enumeration is well controlled when the system **avoids turning internal account-state differences into public signals**, while still giving legitimate users clear paths for sign-in, recovery, and support.
