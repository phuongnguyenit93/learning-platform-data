# Access Time

## 1. What Is Access Time in Authentication Context?

In authentication systems, **access time** must be interpreted precisely according to the event the system wants to measure: when the user actually completed authentication, when the session was created, when a token was issued, or when the user was last active. These timestamps are related, yet they cannot replace one another.

An active session does not mean the user just authenticated. A newly refreshed access token also does not mean the user just entered a password or completed MFA. If a system relies on the wrong timestamp when deciding a sensitive operation, an attacker can exploit an old session or a freshly minted token to bypass recent-authentication requirements.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, authentication time is a core component of authentication context alongside principal, authentication method, assurance level, authenticator, issuer, and session. Applications need to know when a user authenticated, by which method, at what assurance level, and whether that evidence remains fresh enough for the current action.

After this lesson, learners will be able to:

- Distinguish authentication time, token issue time, session creation time, and last activity.
- Understand time claims in OIDC/JWT such as `auth_time`, `iat`, `exp`, and `nbf`.
- Apply `max_age`, `prompt=login`, and re-authentication requirements.
- Design step-up authentication for sensitive operations.
- Evaluate MFA freshness and assurance level, not just elapsed time.
- Manage session age, idle timeout, absolute timeout, and refresh tokens.
- Handle clock skew, federation, account recovery, and stale-session scenarios.
- Test recent-authentication policies and transaction binding.

## 2. Timestamps That Must Not Be Conflated

An application may observe multiple different timestamps within a single session:

| Timestamp | Meaning | What It Does Not Prove |
| --- | --- | --- |
| **Authentication time** | When the user completed an authentication event per recorded context | Does not by itself confirm the user is still active or used MFA without matching context |
| **Token issued-at (`iat`)** | When the token was issued | Does not prove the user just authenticated; the token may have been minted from a refresh token |
| **Token expiry (`exp`)** | When the token ceases to be valid | Not the time the user authenticated |
| **Not-before (`nbf`)** | Earliest time the token is accepted | Does not reflect login time |
| **Session created-at** | When the application or IdP session was created | May differ from authentication time if initialized from an older SSO session |
| **Last activity** | When the application recorded the most recent activity | Activity could be background requests, not authentication |
| **MFA verified-at** | When an additional factor or verification step completed | Not necessarily equal to password or primary authentication time |
| **Credential enrolled-at** | When a credential was registered | Does not prove that credential was used in the current login |

Example: a user logs in with a passkey at 09:00. The application creates a session at 09:00 and an access token at 09:01. The token is refreshed at 13:00, and the user makes a request at 14:00. Without a new authentication event, authentication time remains 09:00 even though token `iat` is 13:00 and last activity is 14:00.

### 2.1. Authentication Time

Authentication time is when authentication occurred according to the event recorded by a trusted issuer or the application. In OIDC, the `auth_time` claim in an ID token represents the time when the end-user authentication occurred, formatted as a NumericDate.

If the user already holds an SSO session at the IdP, accessing a new application may not require re-entering credentials. The IdP can issue an authentication result based on the earlier login. In that case, the time the user enters the application and the time the user actually authenticated at the IdP can differ.

Applications must use authentication time from a trusted issuer and strictly per protocol semantics. Never use browser- or client-submitted timestamps as authentication evidence.

### 2.2. Token Issue Time

The `iat` claim typically indicates when a token was issued. This timestamp serves to check token age, detect tokens with anomalous timestamps, and enforce token policies.

Refresh tokens can be used to obtain new access tokens without requiring the user to re-authenticate. Hence, a fresh `iat` only proves a new token was created; it does not prove a password, passkey, or MFA was just performed.

### 2.3. Last Activity

Last activity is usually recorded by the application upon receiving requests or selected interactions. A web page may send periodic heartbeats, updating last activity even when the user is not genuinely interacting. If heartbeats are used to extend sessions indefinitely, an attacker can keep a stolen session alive long-term.

Clearly define which actions count as meaningful activity, how updates occur, and maximum session limits. Last activity can drive idle timeouts, but it never replaces authentication freshness.

## 3. Authentication Freshness: How Recent Is Recent Enough?

**Authentication freshness** measures how recently an authentication event occurred relative to when the system makes a decision. A policy may require that the user authenticated within a specific window before viewing sensitive data or performing a sensitive action.

This can be modeled as:

~~~text
authentication_age = current_server_time - authentication_time
fresh = authentication_age <= allowed_max_age
~~~

This formula is a conceptual model only. Implementations must account for time units, clock skew, future timestamps, missing data, and issuer trust.

Examples:

- Viewing a normal profile page may accept an earlier authenticated session as long as it remains valid.
- Changing a recovery email or phone number may require recent re-authentication.
- Adding a new passkey may require step-up using an existing credential.
- Approving a high-value transaction may require strong authentication bound to the transaction.
- Modifying MFA methods or disabling MFA must require stronger authentication than viewing standard information.

No single freshness threshold fits all operations. Thresholds must reflect risk, account value, session hijacking likelihood, and the impact of unauthorized execution.

### 3.1. Freshness Does Not Equal Assurance

A recent authentication could have used a weak method. A strong authentication could have occurred long ago. Therefore, policy must examine at least two dimensions:

1. **Freshness:** How long ago did the authentication occur?
2. **Assurance/context:** Which method was used, was MFA performed, was user verification performed, and what assurance level did the issuer assert?

For example, a user who just authenticated with a weak single password may still fail a policy for approving wire transfers. Conversely, strong MFA performed hours earlier may no longer be fresh enough to modify recovery details.

### 3.2. Do Not Infer Freshness from Request Activity

A request arriving at the server does not refresh authentication time. If a session was initialized from an older SSO session, subsequent requests only show the session is in use. Updating authentication time requires an actual authentication event and trusted evidence of that event.

## 4. OIDC: `auth_time`, `max_age`, and `prompt`

OpenID Connect provides mechanisms for clients to request recent authentication and inspect authentication timestamps.

### 4.1. The `auth_time` Claim

When an ID token includes `auth_time`, its value indicates when end-user authentication occurred according to the OpenID Provider. The value is a NumericDate, typically seconds since the Unix epoch.

Simplified ID token example:

~~~json
{
  "iss": "https://id.example.test",
  "sub": "user-4821",
  "aud": "portal-web",
  "iat": 1795323000,
  "exp": 1795326600,
  "auth_time": 1795321200,
  "acr": "urn:example:loa:2"
}
~~~

These values only illustrate structure. The client must verify the signature, issuer, audience, expiration, nonce, and other OIDC conditions before trusting claims. Never read a JWT payload and treat it as verified data.

### 4.2. The `max_age` Parameter

A client can send `max_age` in the authorization request to instruct the OP to ensure the user's authentication is no older than the specified interval. If the authentication time exceeds the limit or the OP cannot comply, the OP must re-interact with the user per OIDC rules.

Conceptual request example:

~~~http
GET /authorize?
  response_type=code&
  client_id=portal-web&
  redirect_uri=https%3A%2F%2Fportal.example.test%2Fcallback&
  scope=openid%20profile&
  max_age=300&
  state=random-state&
  nonce=random-nonce&
  code_challenge=pkce-challenge&
  code_challenge_method=S256
~~~

`max_age=300` requests recent authentication within 300 seconds. This is an illustrative example; the client must process the response and claims per OIDC and enforce its own action policy.

When `max_age` is requested, the client must inspect `auth_time` in the ID token per OIDC. If the required claim is missing or its value fails the freshness policy, never silently treat an old session as fresh.

### 4.3. `prompt=login`

Setting `prompt=login` instructs the OP to display an authentication experience to the user rather than silently relying on an existing SSO session. However, `prompt=login` does not by itself guarantee a specific method or assurance level.

If policy requires MFA, a passkey, or a specific ACR level, the client must request and verify the corresponding context. Having the user re-enter a password also does not prove MFA was completed.

### 4.4. Differences Between `max_age` and `prompt=login`

| Mechanism | Meaning | When to Use |
| --- | --- | --- |
| **`max_age`** | Caps the maximum acceptable age of authentication | When time-based freshness is required |
| **`prompt=login`** | Instructs the OP to re-interact to authenticate | When forcing the user through a login step |
| **`acr_values` / ACR request** | Requests a specific context or assurance level supported by the OP's profile | When a specific authentication method/level is needed |
| **`nonce`** | Binds the ID token to the authentication request | Protects OIDC transactions against token injection or replay |

`max_age=0` is equivalent to requesting `prompt=login` under OIDC. When `max_age` is greater than 0, the OP may reuse an existing session if the prior authentication is fresh enough to satisfy the requirement. The client must still inspect `auth_time` and context.

## 5. ACR, AMR, and MFA Freshness

Authentication time only answers "when." To know "how" and "at what level," systems can use authentication context.

- **ACR (Authentication Context Class Reference):** indicates the authentication context class the OP asserts was satisfied.
- **AMR (Authentication Methods References):** describes the authentication methods used, if the issuer includes this claim.
- **`auth_time`:** authentication timestamp.
- **`acr_values`:** parameter the client can use to request one or more contexts per OP capabilities.

ACR and AMR values must be interpreted under the contract with the issuer. No arbitrary ACR string carries universal meaning across all providers. Organizations must define clear mappings—for instance, which levels satisfy password-only, MFA, phishing-resistant MFA, or user verification under policy.

### 5.1. Was MFA Just Completed or Only Enrolled Historically?

A user may have a session created after MFA hours ago. If an application merely checks an "MFA enabled" flag in the profile, that does not prove MFA was performed in the latest authentication event.

Distinguish between:

- The user has MFA enrolled.
- The account requires MFA.
- MFA was performed during a specific authentication event.
- MFA was performed recently within the policy-mandated window.
- MFA met the required phishing-resistance level or authenticator type.

If an operation requires fresh MFA, there must be a trusted authentication context or event demonstrating MFA occurred along with its timestamp. Never set a client-side `mfa=true` claim and send it to the backend.

### 5.2. Step-Up Authentication

Step-up authentication requires the user to provide additional or repeated authentication when the current action carries higher risk than the current session satisfies.

Example:

1. The user holds a standard logged-in session.
2. The user selects adding a recovery method or transferring funds.
3. The server evaluates `auth_time`, ACR/AMR, and policy.
4. If the context is too stale or assurance is insufficient, the server requests step-up.
5. The IdP performs additional authentication.
6. The client receives the result and the server verifies the new context.
7. The server binds the step-up result to the pending action before allowing execution.

Step-up should not be just an unbound password re-entry prompt. You must know which factor was used, which transaction was confirmed, and whether the result can be reused for other actions.

## 6. Re-Authentication and Session Renewal

**Re-authentication** performs a new authentication event to verify the user currently controls the credential or satisfies policy. **Session renewal** extends or re-issues a session/token based on existing state.

These two operations differ:

| Operation | Requires User to Re-Authenticate? | Refreshes Authentication Time? |
| --- | --- | --- |
| Refresh access token via refresh token | Usually no | No, unless a new authentication event is verified |
| Extend cookie/session on activity | Not necessarily | No |
| User re-enters password | Yes | Possibly, if recorded as an authentication event |
| New passkey assertion | Yes | Yes, per issuer/application context |
| Successful MFA step-up | Additional authentication step | Must record step-up timestamp and assurance |
| Reopening a tab with an active session | No | No |
| Background/heartbeat API call | No | No |

Do not update `auth_time` when merely refreshing a token. If a refresh token mints a new access token and the server sets `auth_time` to the new `iat`, the system misjudges freshness and may permit sensitive actions based on an old authentication.

### 6.1. Sliding Expiration and Absolute Expiration

Sessions can enforce two limits:

- **Idle timeout:** the session expires after a period without qualifying activity.
- **Absolute timeout:** the session expires after a maximum total duration since creation or a policy-defined point, regardless of continuous activity.

Sliding expiration extends the expiry upon activity; without an absolute timeout, a stolen session can be kept alive indefinitely by automated requests. Absolute timeout caps total session lifetime, but it does not replace re-authentication based on authentication time.

Track session age and authentication age separately. A session created yesterday from yesterday's authentication may still be active today, while a sensitive operation may require an authentication age of only a few minutes.

## 7. Applying Freshness by Risk and Action

Do not force users to re-authenticate on every request; that adds friction and can encourage unsafe workarounds. Instead, classify operations and assign proportionate policies.

| Action | Possible Context Requirement | Example Controls |
| --- | --- | --- |
| View general content | Valid session | Session/token and authorization checks |
| View sensitive personal data | Relatively recent authentication | `max_age` or freshness check |
| Change recovery email/phone | Recent authentication and appropriate assurance | Re-auth + verify new channel + notify old channel |
| Add/remove passkey or MFA | Fresh authentication and step-up | Existing passkey/MFA, transaction binding |
| Create API key or client credential | Step-up and appropriate admin permissions | Strong re-auth, audit, display secret once |
| Transfer funds / approve transaction | Strong, fresh, transaction-bound context | Step-up, content confirmation, replay protection |
| Modify admin privileges | Fresh authentication and high assurance | Phishing-resistant MFA, dual control when needed |
| Delete account | Fresh authentication and intent confirmation | Step-up, appropriate delay/recovery policy |

These examples are not fixed thresholds. Organizations must define durations, ACR/AMR, and authenticator types based on their threat model, applicable laws, asset value, and IdP capabilities.

### 7.1. Risk-Based Re-Authentication

Beyond elapsed time, systems can consider risk signals:

- Login from an anomalous device or location.
- Sudden network change or proxy/risk indicators.
- Recently recovered session or recently changed credentials.
- Unusual transaction behavior.
- Account recently changed password, email, or MFA method.
- Suspected token/session exposure.

Risk signals should not be treated as independent identity evidence. They help decide whether to require step-up, restrict actions, or route to review. Avoid automatic denial based solely on IP or estimated location without proper evaluation and remediation paths.

## 8. Binding Step-Up to Sensitive Operations

A fresh authentication does not necessarily confirm user intent for a specific transaction. For example, an attacker might trick a victim into completing MFA for a different request and then use the resulting fresh context to execute an unintended action.

For sensitive transactions, bind step-up to the transaction:

- Generate a server-side transaction ID.
- Record the resource, action, and critical parameters.
- Clearly display the details requiring confirmation to the user.
- Bind the step-up request to the specific transaction or audience/purpose per design.
- Verify the callback/assertion belongs to that exact transaction.
- Consume the challenge/transaction once.
- Verify the transaction has not expired or been modified.
- Execute side effects only after both authentication and authorization succeed.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant I as Identity Provider
    participant D as Database
    U->>A: Request sensitive operation
    A->>D: Create transaction ID + details + pending state
    A->>I: Request re-auth/step-up with appropriate context
    I->>U: Re-authenticate / MFA
    U->>I: Complete authentication
    I-->>A: New assertion/token context
    A->>A: Verify issuer, transaction, auth_time, ACR/AMR
    A->>D: Consume transaction atomically
    A->>D: Execute confirmed action
    A-->>U: Result
~~~

Do not allow the client to submit a new transaction amount or destination after step-up while reusing the old step-up context to confirm it. The server must retain the transaction record and match against the confirmed parameters.

## 9. SSO and Authentication Time

In SSO, a user can authenticate at an IdP once and access multiple relying parties. Each application maintains its own session, yet all may trace back to the same authentication event at the IdP.

Example:

- User authenticates at the IdP at 08:00.
- Application A receives an ID token and creates a session at 08:01.
- Application B is accessed at 11:00 and the IdP reuses the SSO session.
- Application B receives a new response, yet `auth_time` may still be 08:00.
- The `iat` of the ID token issued for B may be 11:00.

If Application B requires authentication within the last 5 minutes, checking only `iat=11:00` is incorrect. B must request an appropriate `max_age` and inspect `auth_time` per OIDC.

### 9.1. Federation and Timestamp Trust

When receiving authentication context from an external IdP, the RP must trust the issuer and understand claim semantics per the federation contract. Determine:

- Which issuer generated the timestamp?
- Which authentication event does it represent?
- Is it when the password/MFA/passkey was exercised, or merely when the SSO session started?
- How synchronized and accurate is the issuer's clock?
- How are ACR/AMR mapped to internal policy?
- If the claim is missing or the issuer does not support `max_age`, how does the application respond?

Do not automatically assign high freshness to a token just because it comes from a federated IdP. Trusting the issuer is necessary, but verifying claims, audience, signature, and policy remains essential.

## 10. Account Recovery and Credential Changes Affecting Freshness

Account recovery can alter an account's authentication state and trust level. Completing recovery does not automatically equal strong MFA.

For example, a user resets a password via an email link. The system may allow setting a new password, but must evaluate separately:

- Was the email verified recently or is it merely an old address?
- What evidence shows the requester is the account owner?
- Does recovery require additional credentials or review?
- Were old sessions/tokens revoked?
- Was a notification sent to previous contact channels?
- Should there be a waiting period or restriction on sensitive actions post-recovery?
- What assurance level and timestamp does the new authentication context carry?

After recovery, revoke at-risk sessions/refresh tokens per policy, log audit events, and consider requiring login with the newly established credential. Do not set `auth_time` to the password reset timestamp if the reset flow did not actually verify the user to the authentication standard required by the application.

### 10.1. Credential Enrollment Does Not Refresh Authentication

Adding a passkey, phone number, or MFA method is a credential lifecycle change. That operation must be protected by a sufficiently fresh authentication context, yet the act of registering a credential does not prove the current login used the new credential.

Record enrollment time and authentication time separately. If policy requires subsequent authentication using the newly registered passkey, perform and explicitly verify a fresh assertion.

## 11. Clocks, Timezones, and Timestamps

Freshness depends on time arithmetic; clock errors can deny legitimate users or accept overly stale authentications.

### 11.1. Use Server-Side Time

- Use server clocks synchronized to trusted time sources.
- Normalize internal timestamps to UTC.
- Respect protocol claim units; OIDC `NumericDate` typically uses seconds since Unix epoch.
- Never use local time from a browser or mobile device for decisions.
- Reject timestamps too far in the future as well as negative/anomalous values.
- Define clock skew tolerance by policy; never widen it arbitrarily.
- Monitor drift across AS, RP, RS, and cluster nodes.

### 11.2. Clock Skew

If the IdP and RP clocks drift apart, a valid authentication time might appear to be in the future or older than reality. A small bounded skew tolerance can be permitted by policy, but it must be capped and monitored.

Never allow timestamps far in the future to count as "just authenticated." If `auth_time` falls outside reasonable bounds, require re-authentication or deny per policy and record an audit event.

### 11.3. Missing or Untrusted Timestamps

If policy requires freshness yet the issuer omits `auth_time` or does not guarantee its semantics, the client must not infer it from `iat` or response receipt time. It can request re-authentication via a supported flow, rely on another agreed context source, or deny the sensitive operation until sufficiently trustworthy evidence is obtained.

## 12. Storing Authentication Context Application-Side

Applications can store authentication context alongside the session to evaluate freshness and assurance. Conceptual model example:

~~~json
{
  "principal_id": "user-4821",
  "issuer": "https://id.example.test",
  "authenticated_at": "2026-11-22T08:00:00Z",
  "session_created_at": "2026-11-22T08:01:00Z",
  "last_activity_at": "2026-11-22T11:00:00Z",
  "acr": "urn:example:loa:2",
  "amr": ["passkey", "user-verification"],
  "mfa_verified_at": "2026-11-22T08:00:00Z",
  "authentication_event_id": "evt-7a21"
}
~~~

This is a conceptual schema example, not a mandatory standard. Requirements:

- Bind context to a specific principal, issuer, session, and authentication event.
- Record only claims verified from a trusted issuer or internal event.
- Distinguish `auth_time` from `mfa_verified_at` when the two events differ.
- Retain provenance and policy mappings for ACR/AMR.
- Prevent clients from modifying these fields.
- Protect context at rest and in transit between services.
- Enforce update rules on re-authentication, step-up, recovery, credential changes, and session rotation.

If a backend receives context from a gateway or upstream service, authenticate the channel and protect the integrity of forwarded data. Never trust browser-sent headers such as `X-Auth-Time` or `X-MFA-Verified`.

## 13. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Using `iat` instead of `auth_time` | Token refresh makes old authentication look fresh | Use trusted `auth_time` for freshness |
| Using last activity instead of authentication time | Heartbeats or background requests falsely refresh auth | Manage activity and auth events separately |
| Treating active session as recently authenticated | Stale sessions can perform sensitive actions | Freshness checks and step-up |
| Checking only whether MFA is enrolled | User did not actually perform MFA in current login | Check ACR/AMR or verified MFA event |
| Trusting client-supplied claims | Client forges `auth_time`/ACR | Trust only verified tokens/assertions or internal context |
| Skipping issuer/audience verification | Time claims accepted from wrong source or wrong client | Verify signature, `iss`, `aud`, `exp`, and token purpose |
| Ignoring clock skew | False rejections or acceptance of anomalous timestamps | UTC, synchronized clocks, bounded tolerance |
| Unbound step-up re-authentication | Fresh context reused for a different action | Transaction binding and consume-once semantics |
| Refresh token updating `auth_time` | Token refresh bypasses freshness policy | Preserve original authentication event timestamp |
| Relying solely on idle timeout | Background requests keep sessions alive too long | Combine absolute timeout and re-authentication |
| Mishandling recovery | Weak recovery creates false strong authentication context | Evaluate recovery separately, revoke, and require step-up |
| Undefined ACR/AMR mappings | Issuers use differing values misinterpreted by the app | Reviewed federation contracts and mappings |

## 14. Testing Authentication Freshness

A test suite should verify both timestamps and context:

1. Perform a fresh login and confirm `auth_time` is recorded from a trusted issuer.
2. Refresh the access token; verify `iat` updates while `auth_time` remains unchanged.
3. Create an older SSO session, open a new application; verify a fresh `iat` is not treated as fresh authentication.
4. Send `max_age` smaller than authentication age; verify the OP requires re-authentication or the client rejects the response.
5. Send `prompt=login`; verify interactive flow per policy and inspect returned context.
6. Request ACR/MFA context; verify the issuer satisfies the level or the client handles unsupported requests properly.
7. Send missing, overly old, future, or wrong-unit `auth_time`; verify failure per policy.
8. Spoof `auth_time` in client-controlled headers; verify the server ignores it.
9. Complete step-up for transaction A then alter parameters to transaction B; verify rejection.
10. Reuse a callback or transaction ID; verify challenges/transactions are consumed once.
11. Test clock skew between IdP and RP.
12. Test idle timeout and absolute timeout independently.
13. Refresh tokens after recovery; verify old sessions are handled per policy.
14. Test MFA enrolled on the account yet not exercised in the current login.
15. Test a stolen session continuing to send heartbeats; verify absolute timeout/re-auth still takes effect.

Never use production tokens, cookies, or account data in test fixtures. Test logs should contain only event IDs and redacted reason codes.

## 15. Review Checklist

| Question | Sign of Good Design |
| --- | --- |
| Is authentication time clearly defined? | Clear source, semantics, and units |
| Are `iat`, `auth_time`, and last activity distinguished? | Never used interchangeably |
| Is freshness applied per operation? | Each operation has risk-justified thresholds |
| Is assurance checked separately? | ACR/AMR or auth events have clear mappings |
| Was MFA actually performed recently? | Verified timestamp/event exists, not just an enrollment flag |
| Are OIDC `max_age`/`prompt` used properly? | `auth_time` and responses validated per protocol |
| Are issuer and tokens verified? | Signature, `iss`, `aud`, `exp`, `nonce`, and token purpose |
| Does step-up have transaction binding? | Challenge bound to action/resource/parameters and consumed once |
| Do sessions enforce idle and absolute timeouts? | Both limits managed independently |
| Do refresh tokens avoid falsely updating `auth_time`? | No; refresh only issues new tokens |
| Does recovery assign an appropriate context? | Recovery and authentication assurance evaluated separately |
| Are clocks properly managed? | UTC, synchronized, bounded skew tolerance |
| Is context protected? | Server-side, integrity-protected, principal/session bound |
| Are negative cases tested? | Stale/future timestamps, replay, wrong issuer, and transaction substitution |
| Is auditing in place? | Safely logs authentication event ID, policy outcome, and reason code |

### Self-Check Scenarios

**Scenario 1:** A new ID token has an `iat` from 10 seconds ago, yet `auth_time` is from 8 hours ago. Did the user just authenticate?

**Answer:** No. A new token was issued, but the recorded authentication event occurred 8 hours ago. Refreshing or minting a new token does not refresh `auth_time`.

**Scenario 2:** The session is active and `last_activity` just updated. Is that sufficient to let the user change their recovery phone number?

**Answer:** Not necessarily. This is a sensitive action; authentication freshness and assurance must be checked against policy, potentially requiring re-authentication/step-up.

**Scenario 3:** An account has MFA enrolled, yet the current login used only a password. Can the context be treated as MFA?

**Answer:** No. Enrolling MFA differs from exercising MFA during the authentication event. Verify the actual MFA context or evidence.

**Scenario 4:** The client sent `max_age=300`, yet the ID token omits `auth_time`. Should the client assume the OP satisfied the requirement?

**Answer:** No. The client must handle the missing claim per OIDC and policy; do not infer it from `iat` or token receipt time.

**Scenario 5:** A user just completed step-up for a 100,000 VND transaction, and the client then changes the amount to 10,000,000 VND while reusing the step-up result. Is this acceptable?

**Answer:** No. Step-up must be bound to the transaction and confirmed parameters. Changing the contents requires a new transaction/confirmation per policy.

## 16. Key Takeaways

**Access time is not the same as authentication time.** Authentication time tells you when the recorded authentication occurred; `iat` tells you when a token was issued; last activity tells you when the application last saw activity; session creation time tells you when the session began. Refresh tokens or heartbeats do not create a new authentication event.

Secure designs evaluate freshness and assurance together. Use OIDC `auth_time`/`max_age` appropriately, verify issuers and tokens, require step-up for sensitive actions, bind step-up to transactions, manage idle/absolute timeouts independently, and handle clocks and recovery carefully. Grant access only when the authentication context genuinely meets the requirements of the current action.
