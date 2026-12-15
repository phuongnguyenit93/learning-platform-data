# Login failure

## 1. A failed login is a signal, not a conclusion of an attack

**Login failure** is the outcome of a login attempt that does not complete successfully according to the system's authentication flow. Causes can include rejected credentials, unsatisfied MFA, an unusable account, an invalid SSO flow, or an unavailable technical dependency.

A single mistyped password is usually just a user mistake. Multiple failures following a pattern may indicate credential guessing, a targeted account, or a misconfigured application. A spike in failures across thousands of accounts simultaneously can also stem from an IdP outage.

In IAM logging and auditing, the goal is to capture enough evidence to distinguish these situations, support appropriate responses, and avoid leaking authentication secrets. Logging every error as `BAD_PASSWORD` will distort both investigations and operational metrics.

A login flow can involve multiple steps. It must be defined whether an event describes a factor check, a challenge step, or the final outcome of the entire flow; otherwise, a single action may be counted as multiple nonexistent failures.

## 2. Identifying which stage the failure occurred at

Example of a simple flow:

```mermaid
flowchart LR
    A[Receive login request] --> B[Validate input and attempt limits]
    B --> C[Verify credential or IdP response]
    C --> D[Check MFA and access conditions]
    D --> E[Create application session]
    E --> F[Login complete]
```

Each step has different failure modes:

| Stage | Failure examples | What must not be inferred |
|---|---|---|
| Input intake | Malformed payload, missing required fields | Do not automatically conclude wrong password |
| Attempt rate control | Request throttled before checking credentials | No proof that credentials were checked |
| First factor check | Credential rejected | Does not prove the submitter is the account owner |
| SSO or federation | Client misconfiguration, callback fails verification | Do not lump into user mistyped password |
| MFA | Invalid code, expired challenge, request denied | Full authentication was not completed |
| Access conditions | Account restricted or policy not met | Some factors may have been verified, but no session was opened |
| Session creation | Session store error or session issuance failure | Must not report successful login at the application |

If a user authenticates successfully at the IdP but the application rejects the callback, those are two events belonging to two different components. They need to be correlated, not by altering the IdP event to failure just to make two reports match.

An API rejecting an expired access token is not necessarily a wrong login attempt. Revoked refresh tokens, denied authorizations, and expired sessions should also have distinct event types so they do not pollute interactive authentication failure counters.

## 3. Standardizing outcomes and internal reasons

Maintain stable reason categories instead of using raw exception messages as classification data. The table below is an application example, not a universal standard enum set:

| `reasonCode` | Internal semantics | Illustrative `outcome` |
|---|---|---|
| `INPUT_REJECTED` | Request does not meet input contract | `REJECTED` |
| `CREDENTIAL_REJECTED` | Credential evidence not accepted | `REJECTED` |
| `ACCOUNT_RESTRICTED` | Account state prevents proceeding | `REJECTED` |
| `MFA_REJECTED` | MFA evidence rejected | `REJECTED` |
| `MFA_EXPIRED` | Challenge expired before completion | `EXPIRED` |
| `FLOW_VALIDATION_FAILED` | Could not verify flow or authentication response | `REJECTED` |
| `RATE_LIMITED` | Throttled before or during the attempt | `THROTTLED` |
| `AUTH_DEPENDENCY_UNAVAILABLE` | Required service unavailable | `ERROR` |
| `SESSION_CREATION_FAILED` | Failed to create session after prior steps | `ERROR` |

The system must clearly define when an attempt ends. A user not yet responding to an MFA push is not immediately `MFA_REJECTED`; it may still be pending, expired, or abandoned by the client. Do not assign user intent without evidence.

Internal reasons can be more detailed than public responses. If it is necessary to store that an account does not exist or is suspended to support investigation, restrict read access to that data; do not expose the same information on the login endpoint.

Credential errors and infrastructure errors must be separated when calculating statistics. If an IdP timeout increments the wrong-password counter, users could be locked out due to a system outage rather than their own behavior.

## 4. A self-declared identity is not an authenticated actor

Before a login succeeds, the entered username or email is merely a **claimed identity**: the account the caller claims or wants to authenticate against. An attacker can also enter an administrator's username.

Do not record `actor=admin-17` meaning "the administrator performed the action" just because the request contained that person's email. Record an unauthenticated actor and store a reference to the claimed identity or target account via a protected mechanism.

Some flows have completed the first factor and are checking MFA. At that point, the account to which the challenge is bound may be known, yet the authentication level must still be marked incomplete. Do not equate it with a fully authenticated application session.

For multi-tenant systems, it is necessary to know which namespace the username is resolved in. Two organizations may use the same login name. The tenant context from the request must be resolved and verified by design; do not let the caller attach an arbitrary tenant to audit data treated as trustworthy.

If storing raw identifiers is not needed, a pseudonymized reference can be used for correlation. Conceptual example:

```text
claimedIdentityRef = HMAC(
    protectedLoggingKey,
    tenantNamespace + canonicalIdentityAccordingToProviderRules
)
```

This is not a mechanism to prove an account exists or that the caller owns the account. The key must be protected, key versions managed, and the impact of key rotation on correlation understood. Do not log the key itself or input containing credentials.

Identifier normalization must follow the identity system's rules. Do not arbitrarily strip accents, drop characters, or lowercase all parts of an email if the provider does not define it that way. Incorrect normalization can merge two distinct identities.

## 5. Login failure event schema

A useful event typically needs the following field groups:

| Information group | Examples | Purpose |
|---|---|---|
| Identification and schema | `eventId`, `schemaVersion`, `eventType` | Classify, resend, and control schema evolution |
| Timestamps | `eventTime`, collector ingestion time | Reconstruct timelines and detect latency |
| Flow and attempt | `interactionId`, `attemptId`, `requestId` | Separate one attempt from multiple technical events |
| Identity context | Claimed identity reference, tenant, known auth level | Correlate without misasserting the actor |
| Stage and outcome | `stage`, `outcome`, `reasonCode` | Distinguish credentials, policy, and system errors |
| Execution source | Event-emitting service, client type, involved IdP | Identify the component observing the event |
| Verified network | Source IP per proxy contract, needed network info | Analyze activity patterns with clear limits |
| Response | Throttling applied, challenge, or next support step | Verify controls actually operated |

The JSON example below uses application-custom fields:

```json
{
  "eventId": "event-813",
  "schemaVersion": "1",
  "eventType": "iam.authentication.attempt_failed",
  "eventTime": "2027-01-10T09:00:00Z",
  "producer": "login-service",
  "tenantId": "minh-an",
  "interactionId": "interaction-72",
  "attemptId": "attempt-714",
  "requestId": "request-614",
  "actor": {
    "authenticationState": "UNAUTHENTICATED"
  },
  "claimedIdentity": {
    "reference": "identity-ref-fac3",
    "referenceKeyVersion": "v3"
  },
  "stage": "PRIMARY_CREDENTIAL",
  "outcome": "REJECTED",
  "reasonCode": "CREDENTIAL_REJECTED",
  "source": {
    "ip": "192.0.2.27",
    "provenance": "VALIDATED_PROXY_CONTEXT"
  },
  "responseClass": "GENERIC_AUTHENTICATION_FAILURE",
  "securityPolicyVersion": "login-policy-19"
}
```

The IP address in the example is for documentation purposes. The value `VALIDATED_PROXY_CONTEXT` must only be recorded when the system actually performs the corresponding check, not as a label automatically added to make data look trustworthy.

`attemptId` and `interactionId` are correlation identifiers without login capability. Do not use session cookies, authorization codes, OTPs, or challenge secrets as correlation IDs in logs.

## 6. Public responses must avoid account enumeration

For unauthenticated login flows, the response should not allow callers to easily distinguish "account does not exist", "wrong password", and "account is locked". OWASP recommends generic authentication error messages, while noting that differences in HTTP codes or processing times can also leak information. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).

An illustrative message:

```text
Unable to sign in with the provided information.
Please check again or use a supported recovery process.
Support code: request-614
```

The support code helps authorized staff look up the internal reason. The lookup endpoint must not become a public way to obtain account statuses or sensitive information about others.

The entire response must be checked: body, status codes, redirects, headers, meaningful size differences, and recovery paths. Changing UI text alone while the API returns `USER_NOT_FOUND` still leaks information.

The processing path should be designed not to create noticeable timing differences between cases related to account existence. Specific mitigations depend on the authentication mechanism; a simple fixed delay does not by itself guarantee all observable differences have disappeared.

Infrastructure error responses may need to guide users to retry or check service status. Service outages can be distinguished from rejected credentials while still avoiding disclosing whether a specific username exists. In OAuth/OIDC or other protocols, adhere to the protocol's error contract and limit sensitive data.

Someone who already has a verified session may receive somewhat more detailed support information, but that is a different context from a public endpoint. Permission to view reasons must still be clearly defined.

## 7. Correlating and accurately counting attempts

A single user click to log in may generate events at the gateway, application, and IdP. Adding them all up into three failures would exaggerate behavior on dashboards and could trigger false lockouts.

Distinguish:

- `requestId`: a single request handled at a specific component.
- `attemptId`: a single authentication attempt per the system's contract.
- `interactionId`: the entire interaction, which may contain multiple attempts or challenges.
- `eventId`: a specific event, kept constant when retrying emission of that event.

These identifiers are not necessarily shared automatically across all products. When integrating with an external IdP, mapping with the provider's transaction reference may be needed; do not infer the same person solely from two events being close in time or from the same IP.

Pipeline retries delivering events must preserve the event ID to deduplicate. A new credential attempt must be identified as a new attempt according to server rules, without letting clients arbitrarily reuse old IDs to mask activity.

Clocks across components must be managed appropriately. Keeping both event time and ingestion time helps detect late-arriving events. Do not take a timestamp from the client as the sole trusted time for applying detection windows.

## 8. Recognizing anomalous patterns without jumping to conclusions

| Observed pattern | Possibilities to consider | Additional context |
|---|---|---|
| Multiple rejected credentials on one identity | User forgot password, app using stale credential, or guessing activity | Client, timing, password changes, subsequent successful login |
| Multiple identities targeted within a time window | Password spraying, credential stuffing, or widespread integration error | Request source, reason class, app type, distribution level |
| Multiple MFA rejections or expirations | User unavailable, misconfiguration, or unsolicited requests | Real user interaction present, initiation source, challenge history |
| Multiple tenants experiencing dependency errors simultaneously | Shared IdP, DNS, network, or configuration outage | Health checks, deployment changes, technical error codes |
| Failures followed by success and unusual privilege use | User resolved their own error or account may be compromised | Device, session, authentication method, post-login activity |

One IP with many failures could be an enterprise proxy or NAT serving many people. One account receiving requests from many IPs could also be targeted from distributed sources. Thus, observe across identity, source, tenant, application, stage, and reason.

The illustrative SQL query below counts only credential-group attempts after data has been normalized:

```sql
SELECT tenant_id,
       claimed_identity_ref,
       COUNT(DISTINCT attempt_id) AS rejected_attempts
FROM authentication_events
WHERE event_time >= :window_start
  AND event_time < :window_end
  AND event_type = 'iam.authentication.attempt_failed'
  AND stage = 'PRIMARY_CREDENTIAL'
  AND outcome = 'REJECTED'
  AND reason_code = 'CREDENTIAL_REJECTED'
GROUP BY tenant_id, claimed_identity_ref
HAVING COUNT(DISTINCT attempt_id) >= :review_threshold;
```

This is an analytical example, not a complete detection rule. Thresholds and windows must be tuned to data, account types, and response capability. Missing identity references, pseudonymization key version rotations, and data latency must be handled before using results operationally.

Do not include IdP timeout errors in password-guessing counters simply because every event contains the word `failed`. Nor ignore all failures after a successful login: the success might be legitimate or the exact point requiring further investigation.

## 9. Responding appropriately to the root cause

**Excessive credential attempts.** Apply rate limiting and track accounts/authenticators per design. Combine source, tenant, and system-wide load signals when needed; limiting by IP alone often does not adequately reflect the targeted account.

NIST SP 800-63B-4 covers rate limiting to restrict failed authentication attempts and has requirements tied to authenticator types. Do not lift a threshold number out of context to apply uniformly to every login method. [NIST SP 800-63B-4: Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html).

**Account lockout.** Balance against the risk of outsiders intentionally causing lockouts for legitimate users. Policy must define the observation window, restriction duration, recovery path, and the difference between a disabled credential and a fully suspended account.

**Unsolicited MFA.** Do not encourage users to repeatedly approve pushes just to "get it over with". Guide them to deny requests they did not initiate and follow appropriate procedures when there are signs of exposed credentials or sessions.

**SSO or dependency errors.** Investigate configuration, certificates, metadata, clients, and service health. Do not enable an uncontrolled local login path or bypass callback validation as a quick fix for an integration failure.

**Stale credentials in background apps.** Identify the workload and owner, and handle credentials properly. Do not assume errors from a scheduled job mean a human user is repeatedly mistyping their password.

**Suspected compromise.** Cross-reference post-login activity, sessions, and security changes. Notifications or automated responses must have sufficiently reliable grounds, avoiding sending account details to unauthenticated request initiators.

## 10. Safe logging and maintaining observability

Never log user-entered passwords, OTPs, recovery codes, raw tokens, or entire login request bodies. A mistyped credential is still sensitive information; it might be the user's real password on another system.

Library exceptions can also contain sensitive URLs, headers, or response bodies. Use controlled reason codes and sanitized technical details instead of forwarding raw exceptions to an audit store readable by many people.

Usernames, user agents, or client-supplied messages may contain newlines and control characters. Structured logging, proper serialization, and size limits help prevent forged log lines or resource exhaustion. Log viewers must render output safely.

Source IP must be determined according to a trusted proxy contract. Do not arbitrarily pick the first element in a header that can be spoofed by clients. If the source cannot be determined reliably, preserve appropriate provenance rather than adding a label that is definitely wrong.

During high volumes of failures, the pipeline needs buffering, retries, backpressure, and data-loss monitoring. If reducing detail or aggregating some events per policy, know what reports can still measure; do not treat sampled metrics as exact total attempt counts.

Having no failed login events could mean there is no activity, or it could mean logging was turned off or the collector lost connectivity. Monitoring source health and latency is required to interpret silence.

## 11. Metrics and investigation workflow

Dashboards should separate user errors, policy rejections, throttling, and system errors. An overall failure rate can hide that all errors are coming from one specific client version or one specific IdP.

When calculating rates, define the denominator. For example, rejected credentials divided by credentials actually checked differs from incomplete interactions divided by finished interactions. Pending flows and late-arriving events require separate handling.

An investigation workflow might include:

1. Check data sources, timestamps, and event completeness.
2. Identify the failing stage and rising reason class.
3. Compare by tenant, application, source, and claimed identity within authorized scope.
4. Cross-reference deployment changes, SSO configurations, service incidents, and user feedback.
5. Link subsequent successes and sensitive activities when correlation grounds exist.
6. Choose user support, system fixes, or security response based on evidence.

Operators do not need to know the attempted passwords to perform these steps. Permissions to read detailed logs, query across tenants, or view target accounts must be restricted by job responsibility.

Investigation conclusions should record the rationale and evidence, such as an old integration using rotated credentials or an abused request source. Closing an alert does not mean deleting original history or removing all controls on that account.

## 12. Scenarios to verify

| Scenario | What must be proven |
|---|---|
| Wrong credential for a real account and nonexistent identifier | Public response does not create an easily exploitable distinction |
| Entered username belongs to an administrator | Event does not assert the authenticated administrator performed the action |
| MFA expires after valid first factor | Logs correct stage and state, does not report completed login |
| IdP timeout | System error separated from wrong credential and does not cause false lockout |
| Gateway, application, and IdP log the same flow | Correlation and counters do not multiply attempt counts |
| Event delivery retry | Does not create extra fake attempts |
| Client spoofs IP or tenant header | Not elevated into a verified context |
| Payload contains password, OTP, or newline characters | No secrets leaked, no forged events created |
| Many failures from a multi-user proxy | Analysis does not equate IP with a single identity |
| Failures followed by success and permission changes | Can be linked accurately to support investigation |
| Logging disrupted | Health indicators and metric interpretation limits exist |

Login failure has value when it accurately describes which attempt failed, at which step, for what reason category, and which source observed it. Combining that data with safe public responses, attempt controls, and investigative workflows enables IAM to both support legitimate users and detect authentication abuse vectors.
