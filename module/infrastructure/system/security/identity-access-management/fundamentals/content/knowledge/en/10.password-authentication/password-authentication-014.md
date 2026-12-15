# Secure Sign-In Error Messages

## 1. Error Messages Are Part of the Authentication Mechanism

In an IAM system, a failed sign-in message both guides the user and gives information to someone attempting an attack. A phrase like "Email exists but password is wrong" helps an adversary confirm which identities exist in the system without ever signing in successfully.

The goal is providing enough information for users to continue without revealing account status or authentication data to someone lacking appropriate proof. This applies across web UIs, APIs, mobile apps, and SSO flows integrated into the platform.

After this lesson, learners will be able to design generic error messages, separate public info from internal causes, spot leakage channels via HTTP and timing, and handle errors in password flows combined with MFA.

Suppose the platform has three cases:

```text
A. No account exists with the entered identifier.
B. An account exists, yet the candidate password is wrong.
C. An account exists, yet the account is disabled.
```

At the public password sign-in step, all three can receive the same message:

> Unable to sign in with the provided credentials. Please check and try again or use account recovery.

There is no need to say "wrong password" when the actual cause might differ. At the same time, generic messages do not mean all infrastructure errors get recorded as wrong passwords; operations still need to distinguish causes via controlled internal data.

OWASP describes using generic responses for incorrect credentials, non-existent accounts, or locked/disabled accounts to reduce account-enumeration risk. See [OWASP Authentication Cheat Sheet — Authentication Responses](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-responses).

## 2. What Can an Adversary Learn from a Failure?

### 2.1. Probing Account Existence

Account enumeration is determining which identifiers are accepted by a system as accounts. This list can feed password spraying, credential stuffing, phishing, or discovering members of an organization.

For example, if two addresses receive two different replies:

```text
an@example.test → Incorrect password.
vy@example.test → User not found.
```

The adversary learns which address is worth continuing to target. Exposed data can be even more sensitive than mere existence: a healthcare service, an internal portal, or an admin group can reveal a person's affiliation with an organization.

### 2.2. Probing Account Status or Authentication Method

Messages like "This account uses SSO," "You haven't enabled MFA yet," or "Admin account is locked" can disclose architecture or security posture. Entering a username alone is not proof entitling someone to receive that information.

Some enterprise systems intentionally route by domain to send users to an IdP. That is a product choice with a defined disclosure scope, not proof that every individual account's status can be made public. Public organization metadata must be separated from individual user data.

### 2.3. Leakage Channels Are Not Only Wording

| Observable Component | Leakage Example |
| --- | --- |
| HTML/JSON body | `reason: USER_NOT_FOUND` even when displayed message is generic |
| HTTP status code | Non-existent identifier returns one code, wrong password returns another |
| Headers and cookies | Only existing accounts receive a specific cookie or header |
| Redirect URL | `/login?error=locked` differs from `/login?error=bad-password` |
| Response size | One branch includes extra custom instructions or profile data |
| Timing | Non-existent account returns immediately, existing account runs KDF |
| Outbound traffic | One branch calls email/SMS synchronously before responding |

Changing one sentence in the UI does not remove info sitting in JSON or redirects. Policy must cover the entire response contract at the same authentication stage.

## 3. Classifying Information Before Choosing How to Respond

Not every detailed message is dangerous. "Please enter your password" describes missing request input, without asserting an account exists. Conversely, "This user is locked until 10:30" reveals server-side state.

| Error Category | What Does the Caller Already Know? | Appropriate Response |
| --- | --- | --- |
| Missing required field, malformed JSON | Content they just sent | May specify missing field or unaccepted format |
| Credential rejected at public step | Has not proven control of account | Use generic authentication-failure outcome |
| Too many requests from calling source | The caller's own traffic | May advise waiting; avoid exposing account counter state |
| Validly established MFA transaction | Completed prior step, not yet signed in | Guide exact step within transaction scope |
| Authentication service temporarily unavailable | Cannot conclude credential is right or wrong | Report generic outage and log operational cause separately |
| Signed-in user lacks resource permission | Has verified identity/session | Handle authorization per resource policy |

The validation layer must not become a disguised account lookup. For instance, "Identifier is not in a supported format" can be checked prior to lookup; "This address is not yet verified" relies on profile data and needs disclosure review.

Do not apply new-password strength policy to old-password checking. A legacy password may no longer satisfy enrollment rules yet still needs verifying per migration plan. Reporting "password must contain a special character" at login misleads users and prevents sign-in.

## 4. Designing HTTP Contracts and Public Messages

### 4.1. One Stable Code for the Rejected-Credential Group

For a custom-designed login endpoint, choose one stable public result for causes that unauthenticated callers must not distinguish. The machine-readable code can be `AUTHENTICATION_FAILED`, with wording localized by locale.

The example below illustrates a custom API using `400` to represent rejected credentials. This is the example's contract choice, not an OAuth error schema or a requirement that every login API use this same code.

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "code": "AUTHENTICATION_FAILED",
  "message": "Unable to sign in with the provided credentials.",
  "requestId": "6d1adc67-9c38-4c3d-8abc-13ef02f24c45"
}
```

`requestId` is server-generated for support lookup and contains no username, account ID, rejection reason, or token. Every request in this failure group has the exact same structure, regardless of whether an account exists.

Never include internal data under keys like `debug`, `details`, `accountExists`, or `exceptionClass`. The frontend not displaying those keys does not stop callers from reading the response with network tools.

### 4.2. Using Protocol Semantics Properly

If an endpoint uses `401`, RFC 9110 requires the response to include `WWW-Authenticate` with a challenge applicable to the resource. Never randomly add a `Bearer` challenge just to satisfy headers when the endpoint actually accepts another mechanism. `403` expresses the server refusing to fulfill the request; it is not the default way to signal that an account exists yet is locked.

See [RFC 9110, sections 15.5.2 and 15.5.4](https://www.rfc-editor.org/rfc/rfc9110.html#name-401-unauthorized). With OAuth/OIDC or framework-managed login mechanisms, preserve the protocol's contract and configure error mapping at supported boundaries.

Consistency is required among sensitive causes within the same step. There is no need to force malformed requests, failed credentials, rate limits, and system-wide overload into a single code. Nevertheless, classification must not observably depend on account existence.

### 4.3. Headers, URLs, and Caching

Avoid putting identifiers, passwords, or internal reasons into error URL query strings. URLs can persist in history, access logs, and analytics systems. If using redirects after form submission, sensitive rejection branches should go to the same public destination without appending `userExists=true`.

Responses containing authentication state or sensitive data need suitable cache policies, such as `Cache-Control: no-store`. If the UI needs an anonymous cookie or CSRF token, issuing them must not inadvertently become a marker appearing only for real accounts.

## 5. Reducing Timing Differences in Password Verification

### 5.1. Common Early-Return Branch

The pseudocode below creates an obvious discrepancy:

```text
account = findAccount(identifier)
if account does not exist:
    return generic error

if verifyPassword(password, account.verifier) == false:
    return generic error
```

The non-existent account branch does not run the password KDF. Meanwhile, the existing-account branch must compute Argon2id, bcrypt, or PBKDF2. An adversary can send many samples and analyze timing distributions, despite network jitter on single measurements.

### 5.2. Dummy Verifiers and Equivalent Processing Paths

A common technique is preparing a valid dummy verifier before serving requests. It is generated with the chosen hashing configuration, tied to no real account, and never permitted to create a session.

```text
check request size and rate limits
account = findAccount(tenant, identifier)
verifier = account has valid local verifier
           ? account.verifier
           : precomputedDummyVerifier

passwordMatches = passwordEncoder.matches(candidatePassword, verifier)

if account does not exist
   OR account has no local password mechanism
   OR passwordMatches == false
   OR account is not permitted to sign in:
    record appropriate internal outcome
    return AUTHENTICATION_FAILED

continue evaluating MFA step or creating session per policy
```

The dummy verifier is precomputed, not freshly hashed on every request. Even if a candidate password happens to match the dummy verifier, account existence and login-mechanism checks remain mandatory, so it never counts as successful authentication.

Do not check lock status and return early before the KDF if that creates a discrepancy needing concealment. Exact ordering may be determined by the framework; understand and configure built-in mechanisms rather than adding a handler layer that only rewrites text after leakage already occurred.

### 5.3. Limits of the Technique

Dummy verifiers reduce one large discrepancy, without proving the entire endpoint runs in constant time. Database caches, tenant queries, legacy hashes with varying parameters, and external calls can still create differences.

Suppose new accounts use Argon2id while legacy accounts use bcrypt. A single dummy profile may not match the timing of both groups. Evaluate the set of supported profiles, upgrade plan, and risk level rather than claiming all signals are hidden simply because both branches call `matches`.

Never arbitrarily add a fixed `sleep` or jitter and consider the problem solved. Random delays can be averaged out across multiple measurements, while holding workers/threads sleeping increases serving cost. Rate limiting and capping concurrent KDF work remain essential.

## 6. Java Example: Separating Internal Causes from Public Data

The snippet below targets Java 17 or newer and illustrates a narrow mapper. It does not perform sign-in and does not decide whether an identity is authenticated.

```java
import java.util.Objects;
import java.util.UUID;

public final class PublicLoginErrors {
    public enum InternalDenial {
        UNKNOWN_ACCOUNT,
        PASSWORD_MISMATCH,
        ACCOUNT_LOCKED,
        ACCOUNT_DISABLED,
        LOCAL_PASSWORD_NOT_AVAILABLE
    }

    public record ErrorBody(String code, String message, String requestId) {}

    public record ErrorResponse(int status, ErrorBody body) {}

    private PublicLoginErrors() {}

    public static ErrorResponse credentialsRejected(
            InternalDenial reason, UUID serverRequestId) {
        Objects.requireNonNull(reason);
        Objects.requireNonNull(serverRequestId);

        // reason is used only in internal audit branches, never serialized to client.
        return new ErrorResponse(
                400,
                new ErrorBody(
                        "AUTHENTICATION_FAILED",
                        "Unable to sign in with the provided credentials.",
                        serverRequestId.toString()));
    }
}
```

Every `InternalDenial` value maps to the same status, code, and message. `requestId` differs per request without encoding the cause. The controller serializes only `ErrorBody` with the chosen status, instead of serializing objects holding exceptions or full accounts.

The audit layer receives `reason` via a separate interface with appropriate access rights. Never put the internal enum in the response and rely on the frontend to hide it. Never use `exception.getMessage()` as a public message: exception contents can expose usernames, SQL statements, file paths, or provider details.

This mapper applies only to the defined credential-rejection group. CSRF errors, service timeouts, token signature errors, and challenge delivery failures must pass through their corresponding handling contracts; mapping must never accidentally produce success or skip mandatory steps.

When using Spring Security, `DaoAuthenticationProvider` combines user loading services with `PasswordEncoder` in the authentication flow. Changing handlers or enabling detailed error responses must be reviewed alongside provider behavior, not just UI code. See [Spring Security — DaoAuthenticationProvider](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/dao-authentication-provider.html).

## 7. Messages Change According to Verified Proof and Authentication Stage

What information may be disclosed depends on server-verified state, not a self-asserted client parameter like `passwordVerified=true`.

```mermaid
flowchart TD
    A[Receive identifier and password] --> B[Check input and rate limits]
    B --> C[Perform credential verification step]
    C --> D{First step accepted?}
    D -- No --> E[Generic authentication failure message]
    D -- Yes --> F{Additional required proof?}
    F -- Yes --> G[Narrowly scoped temporary auth transaction]
    G --> H[Verify MFA or additional step]
    H --> I{Eligible to sign in?}
    I -- No --> J[Guide within transaction scope]
    I -- Yes --> K[Create session and grant access per policy]
    F -- No --> K
```

### 7.1. On the Public Password Screen

Before account control is verified, do not display lists of enrolled factors, full phone numbers, lock states, or internal unit names. "Forgot password" and "Contact support" links can show for all users, not only when lookup finds an account.

An input-based hint like "Check keyboard layout or Caps Lock" can be helpful. Avoid feedback like "Password is close" or "Only one character wrong," as that leaks information about the secret.

### 7.2. Once an MFA Step Is Validly Established

After the server accepts the first step, the system can guide the user to enter a code or use the selected authenticator. The temporary transaction must bind to the exact account, client, authentication step, lifetime, and anti-replay state per design.

Message example:

> Unable to verify code. Please check and try again or use a registered recovery method.

There is no need to distinguish wrong code, expired code, or already-used code if doing so does not aid a useful user decision. Never return TOTP seeds, expected codes, or exact remaining attempt counts in responses.

Reaching the MFA screen is not a completed sign-in. Never issue business-privileged access tokens, assign roles, or call sensitive APIs based solely on the temporary transaction. SMS delivery failures are also never a reason to automatically skip the second factor.

### 7.3. When Credential Change Is Needed or Account Restrictions Exist

If policy requires a password change after appropriate verification succeeds, create a flow scoped solely to performing that change. Do not turn knowing a username into permission to read "password expired" status.

For suspended accounts or accounts needing support, the system can provide detailed guidance via an authorized session, a verified channel, or an authorized support process. Never assume knowing the right password suffices to read full HR, fraud, or privilege-action reasons.

### 7.4. After Obtaining a Valid Identity and Session

A signed-in user calling an API while lacking an RBAC role or failing an ABAC policy encounters an authorization error. "You do not have permission to perform this action" can be reported per resource policy, rather than saying wrong password.

Even at this stage, there is no need to disclose internal policy names, privileged role lists, or the existence of resources the caller is unauthorized to know. Detail scales with real permissions and needs, not merely because the request carries a token string.

## 8. Coordinating with Rate Limiting and Anti-Lockout Protections

Generic messages reduce information per attempt, yet do not stop adversaries from sending millions of requests. They must coordinate with rate limiting, password-spraying detection, and KDF resource controls.

NIST requires mechanisms limiting failed authentication attempts per applicable authenticator regulations. See [NIST SP 800-63B-4 — Rate Limiting](https://pages.nist.gov/800-63-4/sp800-63b.html#throttle). Specific thresholds and actions must be designed around the authentication mechanism and system requirements.

### 8.1. Do Not Turn Quotas into a User-Enumeration Tool

Suppose only real usernames receive `429`, while non-existent usernames always receive credential errors. An adversary can repeat requests until distinguishing the two groups. Standardizing the phrase "Sign-in failed" does not hide that signal.

A design must consider limits both by source and by submitted identifier, including identifiers for which no account was found. Rate-limit keys can rely on a normalized representation following system rules; counter stores need TTLs and capacity caps so random inputs cannot exhaust memory.

Never return an account's total attempt count or exact lock timestamp based solely on username. If `Retry-After` or wait guidance is provided, how it triggers must match public limit types without exposing underlying account state.

### 8.2. Avoiding Assisting Denial-of-Service Attacks

The message "Account locked because you entered wrong credentials five times" both confirms existence and tells adversaries how to block the owner from signing in. Throttling policies must weigh legitimate-user lockout risk, not only attempts from one IP.

Source limits, identifier limits, risk-based challenges, and aggregate resource limits can be combined. Never use a single signal to infer that every user behind the same NAT is the same adversary.

Do not disable traffic controls merely to make responses uniform. A sensible order is usually checking requests and rate limits before resource-heavy work, then ensuring branches of the same class do not leak sensitive state via response contracts.

## 9. Writing Helpful and Accessible Messages

A secure message still needs to tell the user what to do next. Overly terse phrases like "Error" fail to help them distinguish checking their input from waiting for service recovery.

| Public Scenario | Example Message |
| --- | --- |
| Identifier missing | "Please enter your username or email." |
| Password missing | "Please enter your password." |
| Credential rejected | "Unable to sign in with the provided credentials. Please check and try again or recover your account." |
| Traffic limited | "Too many requests. Please wait before trying again." |
| Service unavailable | "Sign-in service is temporarily unavailable. Please try again later." |
| MFA incomplete | "Unable to verify. Please try again or use a registered recovery method." |

Example phrases must map to accurate server conditions—never use "service unavailable" exclusively for real accounts. For users with an established session, more specific guidance can be given within what they are permitted to know.

### Displaying in the UI

Place messages noticeably, using text rather than only an icon or red color. When updating errors without reloading the page, ensure assistive technologies receive the change. W3C describes using live regions or `role="alert"` for dynamic error announcements in [WCAG Technique ARIA19](https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA19).

Do not attach a generic credential error solely to the password field in a way that asserts the username is right. A single shared message for the sign-in form can be displayed, while missing-field errors bind to their respective fields.

Allow users to use password managers, paste passwords, and check input per UI design. Never record password contents into analytics, keyboard events, or browser session-replay tools. Error messages must also never echo back the just-entered password.

### Translation and User Support

Keep machine-readable codes stable, e.g. `AUTHENTICATION_FAILED`, and localize messages at the appropriate layer. Translations must never inadvertently reveal "account exists" when the source uses generic wording.

Never insert unsanitized user-entered usernames into error HTML. If preserving the entered identifier for convenient correction, represent it as context-appropriately escaped data, never using `innerHTML` with request-concatenated strings.

A request ID can be displayed as a support code. Support staff use that code to look up internal events per permissions; callers must never use a request ID as a bearer token to read profiles or detailed authentication outcomes.

## 10. Keeping Real Causes in Controlled Internal Channels

Operations need to distinguish non-existent accounts, wrong passwords, malformed credentials, locked accounts, database timeouts, and unresponsive IdPs. Collapsing all causes into "wrong password" inside observability systems makes incident and attack detection harder.

An illustrative internal event:

```text
event_type=AUTHENTICATION_DENIED
stage=PASSWORD
internal_reason=PASSWORD_MISMATCH
request_id=6d1adc67-9c38-4c3d-8abc-13ef02f24c45
tenant_id=tenant-7
account_id=u-104
```

If an account is not found, never fabricate a fake account ID that could be mistaken for real data. Depending on investigative needs, identifier references can be stored pseudonymized or protected per policy. An unkeyed SHA-256 of an email can still be dictionary-probed against email lists, so never implicitly treat it as anonymous data.

Never log candidate passwords, password hashes, MFA codes, reset tokens, session cookies, access tokens, or Authorization headers. Log scrubbing must cover reverse proxies, applications, APM, and support tools—not just controller loggers. OWASP covers security-event logging and secret exclusion in the [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Source details such as IP, device, and account identifiers also need appropriate access limits and retention periods. Internal logs must not become a public lookup API or a dashboard every employee can view.

Client-supplied fields must be sanitized against log injection. Use structured logging, bound lengths, and never trust an unconstrained `requestId` containing newlines or other data. Correlation IDs may be accepted under a controlled contract, yet using server-generated IDs as the primary support key is easier to manage.

For system-wide outages, return temporary-unavailability messages and alert operations with the real cause. Hashing errors on an individual record must also be handled without returning stack traces or turning that account into an easily spotted public branch.

## 11. Maintaining Policy Consistency Across IAM Entry Points

### Account Recovery and Registration

If login uses generic phrasing yet "Forgot Password" returns "This email is not registered," adversaries still have an equivalent probing path. Review the entire journey: sign-in, registration, reset, verification-email resend, and invite checks.

A recovery message could be "If the information matches, instructions will be sent to the registered channel." Never disclose phone numbers or recovery addresses merely because the caller entered a valid username. Email sending should be designed so response timing and provider errors do not leak lookup results.

### SSO and Identity Linking

At OIDC/SSO boundaries, user messages should stay separated from diagnostic codes and IdP technical errors. Never show access tokens, authorization codes, assertion contents, or signature-verification details on error pages.

If there is an error page after callback, handling must still honor transaction checks such as `state` and applicable protocol constraints. Never "handle errors gracefully" by skipping checks and creating a session with unverified info.

Systems may need to return protocol-mandated error codes to registered clients. The security goal is not attaching extra sensitive account status beyond recipient requirements and authority, rather than rewriting every standard error into arbitrary JSON.

### Permissions, Privileges, and Workload Identity

Public login errors need not state "This is a root account," "Missing SUPER_ADMIN role," or PAM permission lists. That info does not help an unauthenticated user safely fix the password-entry step.

Messages for workload identities or API clients must follow their exact credential mechanisms. Use stable machine-readable error codes, yet never expose client secrets, private certificates, signing keys, or identity-lookup details. Do not copy human password UX verbatim onto all machine authentication mechanisms.

## 12. Scenarios to Evaluate the Design

Evaluation should compare branches having the same level of proof. Successful sign-in can differ from failure; the problem is failure causes unknown to the caller having distinct signatures.

| Scenario | What to Confirm in Implementation |
| --- | --- |
| Non-existent username vs. existing username with wrong password | Same code, structure, message, and public response type |
| Locked or disabled account | Does not leak status via redirects, cookies, or error details |
| Request missing password | Clear validation without needing to look up account state |
| Non-existent account vs. account with verifier | No obvious early-return gap from skipping KDF |
| Different legacy hash profiles | Understand timing differences and upgrade plan |
| Many attempts with non-existent identifiers | Quotas and counter store capacity remain bounded |
| Rate limit triggered | Does not become a signal reserved only for real accounts |
| Password step succeeds yet MFA incomplete | Only temporary transaction exists, no business permissions |
| IdP or database errors | Response leaks no details; internal observability distinguishes outage |
| Different translations or mobile clients | None return extra sensitive cause codes |
| Logs and telemetry capturing requests | Credentials and tokens excluded from recorded data |

For response timing, a single measurement does not suffice to draw conclusions. When testing on an authorized system, examine many samples, cache states, concurrent load, and latency distributions. Never declare "constant-time" merely because two calls had close durations.

Applied exercise: an application displays the same phrase "Sign-in failed," yet returns `404` when the username does not exist, `403` when locked, and `400` on wrong password. The non-existent branch also returns faster by skipping the password KDF.

Propose an alternative response contract for the password step, dummy verifier placement, MFA-step messaging rules, and data written to audit logs. The plan must specify how users receive helpful guidance while unauthenticated callers cannot probe account status through those clear differences.
