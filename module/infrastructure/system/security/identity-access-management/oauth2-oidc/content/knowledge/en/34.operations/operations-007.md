# Monitoring Login, Code Exchange, and Refresh Failures

OAuth 2.0 and OpenID Connect login flows span multiple components: client applications, browsers, authorization servers (AS), OpenID Providers (OP), token endpoints, session stores, and sometimes reverse proxies or identity brokers. A login failure can stem from a wrong redirect URI, `state` mismatch, incorrect PKCE verifier, failed client authentication, expired authorization code, invalid ID token, clock drift, or temporary provider unavailability.

Monitoring only HTTP `400`/`401` rates or dumping entire requests into logs leaves operations unable to distinguish configuration bugs, user cancellations, attacks, and dependency outages. Over-logging can also expose authorization codes, access tokens, refresh tokens, ID tokens, or personal data.

**Effective monitoring correlates the steps of a login transaction, classifies failures by root cause, and measures user impact without collecting sensitive credentials.** For authorization code exchanges and token refreshes, it must also capture indeterminate states caused by timeouts, rotation, and concurrency.

## 1. Flows to Observe

A system should separately observe flows that have distinct objectives and failure modes.

### 1.1. Authorization Code Flow

Core steps:

1. Client initiates the login transaction and generates `state`, PKCE verifier/challenge, and `nonce` if using OIDC.
2. Client redirects the browser to the authorization endpoint.
3. User authenticates and optionally completes consent.
4. OP redirects the browser back to the redirect URI with an authorization code or error response.
5. Client validates `state`, issuer, and callback context.
6. Client sends the code to the token endpoint along with the PKCE verifier and client authentication if required.
7. Client receives the token response and validates the ID token if using OIDC.
8. Client creates the application session and redirects the user to the target page.

A transaction can fail at any step. Measuring only final completion hides whether faults occurred in the browser, callback, token endpoint, or ID token validation.

### 1.2. OIDC Authentication and Session Establishment

OIDC adds an ID token so clients can verify authentication outcomes. Upon receiving the token response, clients verify signature, issuer, audience, timestamps, `nonce`, and profile rules. A valid ID token alone does not guarantee session creation succeeded; cookies, session stores, and login policies can also fail.

Track separately:

- Whether the authorization flow completed or was denied.
- Whether the token exchange succeeded.
- Whether ID token validation passed.
- Whether the local session was created and durably persisted.
- Whether post-login redirection completed.

### 1.3. Refresh Tokens

Token refreshes run in the background and may repeat throughout a session. Key scenarios include:

- Access token expired or nearing expiration.
- Refresh token expired, revoked, or invalidated.
- Refresh token rotation succeeded.
- Old refresh token reused.
- Multiple concurrent requests attempting to refresh the same session.
- Response lost after the server already rotated the token.
- Invalid sender-constrained proof or client authentication.
- Authorization server unavailable.

Never lump refresh failures into login failures. A refresh failure can interrupt an active user session even when no new login occurred.

## 2. Defining Events and Measurement Boundaries

For consistent observability, define standard events at each boundary. Event names can vary by system, provided semantics stay consistent across clients, gateways, and identity services.

| Event | When Recorded | Operational Context Needed |
|---|---|---|
| `auth_transaction_started` | Client starts the flow | Provider, client, flow, environment |
| `authorization_redirect_sent` | Browser redirected to OP | Configured endpoint, response type |
| `authorization_callback_received` | Callback receives response | Presence of code vs. error, state lookup result |
| `authorization_response_rejected` | Invalid `state`, issuer, or callback | Rejection reason category |
| `token_exchange_started` | Client calls token endpoint | Provider, client auth method, attempt |
| `token_exchange_completed` | Token response received | Success/failure, latency, error class |
| `id_token_validation_completed` | ID token verified | Result and check category |
| `application_session_created` | Local session saved | Session creation outcome |
| `refresh_started` | Refresh initiated | Protected token family reference, attempt |
| `refresh_completed` | Refresh succeeded or failed | Latency, rotation outcome, error class |
| `refresh_reuse_detected` | Old token reuse detected | Client, grant reference, severity |
| `session_reauthentication_required` | Session requires re-login | Reason and impact |

A single transaction emits multiple events. Use a random correlation ID to join them within a bounded window and trust scope. Correlation IDs must never contain emails, subjects, session IDs, or tokens. Never use raw `state` as a correlation ID, as `state` serves a protocol security role and can leak via callbacks, browsers, or logs.

### 2.1. Separating Attempts, Transactions, and Sessions

Distinguish three entities:

- **Attempt:** one concrete call, such as a single invocation of the token endpoint.
- **Transaction:** an entire authorization flow from start to final outcome.
- **Session:** an application session created after successful authentication, spanning many requests.

One transaction may involve multiple attempts on safe reads or retries. One session may trigger many refresh transactions. If dashboards count every attempt as a new login, login success rates and affected-user counts become distorted.

Store correlation identifiers separately with appropriate retention and restricted access. Use protected references instead of logging credentials or direct user IDs.

## 3. Core Metrics to Track

Metrics reveal trends and drive alerts, capturing volumes, rates, and latencies.

### 3.1. Login Metrics

- Initiated authorization transactions.
- Callback-received ratio relative to started transactions.
- Rates of successful authorization responses, `access_denied`, and other errors.
- Rates of `state` mismatch or missing `state`.
- Rates of issuer mismatch or missing `iss` when required by profile.
- PKCE verification failure rate.
- Token exchange success rate.
- ID token validation failure rate grouped by cause.
- Application session creation success rate.
- Login completion latency at p50, p95, and p99.
- Rate at which users must restart the flow.

### 3.2. Token Exchange Metrics

- Token endpoint request count by provider, client, and grant type.
- Success and error rates by normalized error code.
- Token endpoint latency.
- Timeouts, connection resets, TLS errors, and HTTP `5xx` counts.
- Rates of `invalid_grant`, `invalid_client`, `invalid_request`, and `invalid_scope`.
- Ratio of callbacks containing codes that fail to complete exchange.
- Transactions ending in indeterminate outcomes after timeouts.
- Average retries per transaction.

Separate `invalid_grant` due to used/expired authorization codes from refresh token errors and other causes whenever telemetry allows safe classification. Do not guess granular causes if a provider returns only a generic error code.

### 3.3. Refresh Metrics

- Refresh attempts and number of sessions performing refreshes.
- Refresh success rate.
- Rates of `invalid_grant` and client authentication errors.
- Successful token rotations.
- Refresh token reuse detections.
- Concurrent refresh requests targeting the same session.
- Timeouts after sending a refresh request.
- Sessions transitioned to reauthentication-required state.
- Latency from refresh start until new tokens are persisted.
- Refresh success rate by access token age and provider.

Rising refresh failures can indicate clock skew, rotation races, token-store desynchronization, expired client credentials, or provider outages. Correlate multiple metrics before concluding.

### 3.4. Dependency and Infrastructure Metrics

Also monitor:

- DNS, TCP connect, and TLS handshake latencies.
- JWKS fetch successes/failures and cache age.
- Unknown `kid` encounters.
- Introspection latency and errors when using opaque tokens.
- Session store read/write errors.
- Backlog depth for logout or session cleanup queues.
- Clock offset across nodes.
- HTTP `429` and `Retry-After` responses from providers.
- Circuit breaker state and blocked request counts.

These metrics separate provider outages from application bugs or unreachable internal infrastructure.

## 4. Standardizing Error Classification

Avoid collapsing all failures under a single `login_failed` label. Categorize by flow stage and root cause.

| Error Category | Examples | Investigation Path |
|---|---|---|
| User decision | `access_denied`, consent declined | UX, consent policy, user choice |
| Callback integrity | `state` mismatch, wrong callback URI, issuer mismatch | Cookies/session, proxy, mix-up defenses |
| PKCE | Verifier mismatch, missing verifier | Transaction store, concurrency, code challenge |
| Client authentication | `invalid_client`, bad assertion, certificate error | Client registration, key/certificate rotation |
| Grant/code | `invalid_grant`, expired or already used code | Callback retries, code replay, clock, token exchange |
| Scope/policy | `invalid_scope`, unauthorized client | Requested scopes, consent, policy, registration |
| Token validation | Signature, issuer, audience, `nonce`, expiry | JWKS, metadata, clock skew, token profile |
| Provider availability | Timeouts, `429`, `5xx` | Network, provider health, retry policy |
| Local session | Session store error, cookie not saved | App infrastructure, cookie attributes, domain |
| Refresh lifecycle | Refresh reuse, rotation race, revoked token | Token family, synchronization, recovery |
| Security detection | Repeated `state` mismatches, unknown issuer, proof replay | Request origin investigation and attack indicators |

Classification should retain the original safe error code where provider contracts allow, mapped onto standardized internal categories. Never classify all `401` responses as `invalid_client` or all `invalid_grant` errors as “user entered wrong password.”

### 4.1. Separating User Decisions from System Faults

A user declining consent is a valid business outcome, not necessarily an outage. Conversely, sudden `state` mismatches or mass PKCE failures point to session/cookie bugs or active attacks.

Dashboards should separate:

- User actively canceled.
- User abandoned the flow.
- Client misconfigured.
- Provider denied by policy.
- System unavailable.
- Security checks actively rejected the request.

This prevents false alerts and stops teams from blaming users for system failures.

## 5. Safe Logging: Sufficient for Investigation, Free of Credentials

Logs must support flow reconstruction without ever recording tokens or secrets. A structured event log can contain:

- UTC timestamp and clock source.
- Random correlation ID and transaction reference.
- Provider/issuer ID from trusted configuration.
- Client ID or internal client name.
- Environment and flow type.
- Event name and stage.
- Outcome and error class.
- HTTP status and safe OAuth error code.
- Latency and attempt number.
- Client authentication method (never the credential itself).
- PKCE method such as `S256` (omit verifier or challenge unless needed).
- Token/authorization endpoint identifier or configured hostname.
- Provider configuration version and key-set reference.
- Session creation outcome or reauthentication requirement.

### 5.1. Never Log the Following

Never log verbatim:

- Authorization codes.
- Access tokens or refresh tokens.
- ID tokens, logout tokens, or subject tokens.
- Client secrets, private keys, or JWT client assertions.
- DPoP proofs if they carry binding details or could be replayed.
- PKCE code verifiers.
- Session cookies, session bearer identifiers, or `state`.
- Passwords, OTPs, or recovery codes.
- Full callback URLs containing `code`, `state`, or personal data.

Never log token endpoint request/response bodies even in debug mode. APM agents, reverse proxies, WAFs, and HTTP client tracing must also enforce redaction; disabling application-level logging alone is insufficient.

### 5.2. Protecting Identifiers in Logs

Emails, subjects, IPs, tenant IDs, and session references can constitute personal or contextually sensitive data. Log them only for clear operational needs with restricted read access and retention limits.

To correlate a subject across events, use an internal account ID or an HMAC-based pseudonymous identifier with a separately managed, rotated key rather than a plain hash. Simply hashing an email or subject does not anonymize it when the input space is guessable. Never place identifiers in metric labels, which creates high cardinality and eases reverse correlation.

## 6. Distributed Tracing of a Login Transaction

Distributed tracing links steps across gateways, client backends, token endpoint adapters, and session services. Traces should create dedicated spans per stage:

- `auth.start`
- `auth.redirect`
- `auth.callback`
- `oauth.token_exchange`
- `oidc.id_token_validation`
- `session.create`
- `oauth.refresh`
- `session.reauthentication`

Each span records provider ID, client ID, flow, attempt, outcome, error class, and latency. Never place tokens, codes, verifiers, cookies, or PII into span attributes.

Browser redirects to the OP cross outside internal trace boundaries. Do not assume trace context survives every redirect intact. Server-side transaction references can rejoin callbacks to traces, provided protocol credentials are never used as trace IDs.

### 6.1. Tracing Missing Callbacks

If a transaction starts without a callback arriving, the user may have closed the browser, the OP may not have redirected, a proxy may have blocked the callback, or the client failed to save cookies. Do not automatically blame the provider for every missing callback.

Monitor open transaction age, completion ratio over time, and client cohorts. Set TTLs on transaction state and record expirations under a dedicated category. Never hold `state` or PKCE verifiers indefinitely.

## 7. Monitoring PKCE, `state`, and Issuer Validation

Authorization flow defenses are valuable telemetry sources.

### 7.1. `state` Mismatches

Causes include:

- Cookies or transaction store entries not saved or read reliably.
- User opening multiple tabs and mismatched callbacks hitting the wrong transaction.
- Expired or already consumed `state`.
- Callback routed to the wrong client or redirect URI.
- Forged or replayed requests.

Log the error category, client, flow, and rate over time without logging raw `state`. If `state` lookup fails, reject the flow; never bypass the check to “rescue” logins.

### 7.2. PKCE Failures

PKCE failures stem from lost verifiers, overwritten transactions, callbacks handled in the wrong session, or mismatched verifiers. They can also signal code interception or anomalous requests.

Track failures by client version, platform, and provider. If errors jump right after a mobile release, inspect transaction persistence and app lifecycle handling. Never log the `code_verifier` while debugging.

### 7.3. Issuer and Audience Mismatches

An issuer mismatch in an authorization response can point to multi-provider misconfiguration or a mix-up attempt. An audience mismatch in a token can indicate a token meant for another API or a client mistakenly submitting an ID token.

Record these as dedicated security rejections. Never automatically retry against another issuer or ignore audience checks to recover a request.

## 8. Monitoring Token Exchange and ID Token Validation

Token exchange is critical because authorization codes are usually single-use. Measure latency and outcomes at the token endpoint without storing codes or token payloads.

Classify ID token checks separately:

- Invalid signature or disallowed algorithm.
- `kid` missing from trusted JWKS.
- Issuer mismatch.
- Audience or authorized party (`azp`) mismatch.
- Expired or not-yet-valid ID token.
- `nonce` mismatch.
- Missing required claims or profile mismatch.
- Clock skew out of bounds.

On an unknown `kid`, verifiers may refresh JWKS from the trusted URI per policy. Monitor refresh counts, outcomes, and JWKS cache age. Never load keys from arbitrary URLs inside token headers.

A sudden spike in validation failures after provider key rotation usually reflects caching or metadata issues. Still, never relax signature, issuer, or audience checks to silence alerts; fix key propagation and trust configuration.

## 9. Monitoring Refresh Token Rotation and Reuse

Refresh flows are prone to race conditions and indeterminate outcomes. Track token lifecycles using protected token family references without logging raw tokens.

Operational states may include:

- `refresh_started`
- `refresh_succeeded`
- `refresh_rejected`
- `refresh_outcome_unknown`
- `refresh_rotated`
- `refresh_reuse_detected`
- `session_reauth_required`

### 9.1. Detecting Refresh Races

When concurrent requests refresh one session, the server may receive the old token nearly simultaneously. Monitor:

- Concurrent active refreshes per session (using protected internal references only).
- Duplicate refresh rate within tight time windows.
- `invalid_grant` rate immediately after a successful refresh.
- Sessions transitioned to reauthentication-required.
- Latency to persist new tokens after receiving the response.

Use client-side single-flight or backend token-family locks so only one refresh runs at a time. Once one succeeds, waiting requests use the persisted new token. Never use session IDs or token family IDs as metric labels.

### 9.2. Reuse Detection and Security Signals

Refresh token reuse can stem from stolen tokens, client races, post-timeout retries, or storage persistence bugs. Never assume an attack immediately without context; correlate timestamps, devices, client versions, networks, transaction references, and rotation state.

However, never silence alerts or disable reuse detection. When compromise indicators appear, revoke the token family, terminate linked sessions, require reauthentication, and investigate the leak path.

### 9.3. Indeterminate Refresh Outcomes

If the token endpoint rotates a token and the response drops, the client holds only the old refresh token. Log `refresh_outcome_unknown` without logging the token. Follow provider-documented recovery if available; otherwise prompt re-login. Never blindly retry the old token, as that triggers reuse detection.

## 10. Dashboards and SLOs

Dashboards should answer three questions: can users log in, how long does it take, and which step fails?

An operational dashboard should cover:

| Group | Charts / Metrics | How to Read |
|---|---|---|
| Login funnel | Started → callback → exchange → validation → session | Pinpoint the step with the steepest drop-off |
| Token endpoint | Success rate, latency, timeouts, `4xx`/`5xx` | Separate provider faults from bad requests |
| PKCE/`state` | Failure rates by client version/platform | Catch regressions and anomalous requests |
| ID token | Validation failures by reason | Catch key, config, and clock issues |
| Refresh | Successes, `invalid_grant`, reuse, unknown outcome | Monitor long-lived session health |
| Dependencies | DNS/TLS/JWKS/session store latency | Identify infrastructure bottlenecks |
| Security | Issuer mismatches, replays, client auth failures | Spot suspicious activity |
| User impact | Login completion, reauthentication rate | Measure real user impact |

### 10.1. Choosing SLIs and SLOs

Example SLIs:

- Ratio of valid initiated authorization transactions that complete within a window.
- Token exchange success rate on valid requests, explicitly excluding user denials and client configuration errors as defined.
- Refresh success rate across eligible refresh attempts.
- p95 duration from login start to established session.
- Rate of sessions forced into unexpected reauthentication.

SLOs require clear denominators. Counting user-canceled `access_denied` outcomes as infrastructure outages skews reliability metrics. Conversely, never exclude systemic faults merely because they surface as `4xx` due to broken client config.

Set targets based on real service tiers, client types, and providers rather than copying arbitrary numbers without baseline data.

### 10.2. Metric Cardinality and Partitioning

Appropriate labels include provider ID, controlled client ID, flow type, environment, platform, and error class. Avoid unbounded labels like emails, `sub`, `state`, codes, session IDs, full IPs, or callback URLs with query strings.

If tenant-level analysis is needed, use a bounded tenant set or privacy-preserving aggregates. Never turn backend metrics into a per-user tracking database.

## 11. Alerting and Investigation Thresholds

Alerts should evaluate rates, minimum traffic floors, trends, and impact. A tiny spike during low traffic is not automatically a major incident.

Conditions warranting alerts:

- Login completion drops sharply against baseline.
- Token endpoint timeouts or `5xx` errors rise for a provider.
- PKCE or `state` failures spike on a specific client version.
- `invalid_client` spikes following secret/certificate rotation.
- Refresh `invalid_grant` rises alongside reuse detections or token store errors.
- Persistent unknown `kid` or failing JWKS refreshes.
- Issuer/audience mismatches rise from a client or source.
- Session creation failures climb despite successful token exchanges.
- Back-channel logout backlogs grow or notifications fail to apply.
- Refresh unknown outcomes climb during network instability.

A useful alert identifies provider, environment, flow stage, error class, rate delta vs. baseline, and impacted transaction count—without including PII or tokens.

### 11.1. Distinguishing Outages from Attacks

A wave of `state` mismatches may stem from misconfigured cookie `SameSite` or domain attributes after a release—or from CSRF and replay attempts. A spike in `invalid_client` may mean expired secrets or credential stuffing. Correlate:

- Start timestamp and affected client/provider scope.
- Client version, browser/platform, and recent deployments.
- Network/TLS/DNS errors.
- Error distribution and request rates.
- Concurrent security events like issuer mismatches, proof replays, or client auth failures.

Never respond by loosening `state`, PKCE, issuer, or audience checks. Mitigate via controlled config rollbacks or credential recovery.

## 12. Incident Investigation Workflow

When users report login failures or dashboards spike, investigate in sequence:

1. Identify timestamp, provider, client, environment, and flow type.
2. Look up transaction references or correlation IDs; never ask users to send tokens, codes, or cookies.
3. Verify whether the transaction started, whether the callback arrived, and whether it carried success or error.
4. Inspect `state` lookup, issuer validation, and PKCE outcomes.
5. Inspect token endpoint latency, HTTP status, and OAuth error codes.
6. If exchange succeeded, inspect ID token validation and session creation.
7. If refresh failed, inspect rotation state, concurrent refreshes, reuse detection, and unknown outcomes.
8. Cross-check DNS, TLS, JWKS, session stores, proxies, and provider status.
9. Quantify affected users/sessions and incident start time.
10. Apply remediation, confirm recovery, and document root cause.

If token or client credential exposure is suspected, prioritize revocation/rotation per procedure, tighten log access, and preserve needed evidence. Never paste tokens into tickets or chats to “debug.”

### 12.1. Example: Login Failures After a New Client Release

After deploying a new client version, callback `state` mismatches spike while the token endpoint remains healthy and other providers are unaffected.

Investigation reveals the release changed cookie domain and `SameSite` settings, preventing browsers from sending the transaction cookie on callback. The system properly rejected callbacks under `state` policy.

Remediation restores or corrects the cookie config, verifies behavior across browsers, and confirms `state` mismatches return to baseline. Never disable `state` validation to restore login rates.

### 12.2. Example: Refresh Failures Under Rotation

A multi-instance backend handles concurrent requests. Several detect an expiring access token simultaneously and submit the same refresh token. One succeeds; the others send the now-old token, receive `invalid_grant`, and trigger provider reuse detection.

Telemetry reveals concurrent refresh attempts sharing the same token family reference within a short window. Operations adds session-level single-flight locking, persists token pairs atomically, and requires reauthentication for already revoked sessions. Never disable reuse detection to hide race bugs.

## 13. Telemetry Access Control, Retention, and Protection

Identity telemetry exposes login habits, organizations, devices, network addresses, and account relationships. Protect it as sensitive data.

- Grant log and trace read access strictly on a need-to-know basis.
- Separate operational telemetry access from credential administration permissions.
- Encrypt data in transit and at rest.
- Set retention limits aligned with operational needs and legal obligations.
- Redact credentials across apps, gateways, proxies, APMs, and error trackers.
- Audit log reads and exports.
- Use aggregated metrics whenever feasible.
- Periodically verify debug modes do not emit tokens.
- Never repurpose identity logs for unauthorized individual behavioral profiling.

Automate deletion or anonymization when retention expires. Retaining logs longer than necessary does not make systems safer; it enlarges exposure if telemetry stores are breached.

## 14. Monitoring Implementation Checklist

Before launching OAuth/OIDC flows in production, confirm:

- Every stage uses standardized event names and outcomes.
- Independent correlation IDs exist without using `state`, codes, or tokens.
- Metrics cover the login funnel, token exchange, ID token validation, and refresh flows.
- Errors distinguish user denials, client bugs, provider errors, and security rejections.
- Logs, traces, APMs, and proxies redact credentials.
- Authorization codes, tokens, PKCE verifiers, cookies, and client secrets are never logged.
- Metric labels exclude subjects, emails, session IDs, and high-cardinality values.
- Dashboards display p50/p95/p99 latency and success rates by provider/client/flow.
- Alerts cover timeouts, `5xx`, `state`/PKCE failures, `invalid_client`, refresh reuse, and JWKS failures.
- SLIs/SLOs specify clear denominators.
- Runbooks exist for code-exchange timeouts and indeterminate refresh outcomes.
- Incident procedures cover token compromise investigation and credential revocation.
- Telemetry enforces retention, RBAC, encryption, and auditing.
- Redaction has been tested with synthetic failure requests confirming sensitive values are masked.

## 15. Principles to Remember

- Observe every stage: authorization, callback, token exchange, ID token validation, and session creation.
- Separate attempts, transactions, and sessions to calculate accurate rates and impact.
- Standardize errors by stage and cause; user denials are not infrastructure outages.
- Timeouts at the token endpoint can leave indeterminate outcomes; monitor refresh rotation distinctly.
- Use random correlation IDs to link logs and traces; never use `state`, codes, or tokens as correlation keys.
- Never log authorization codes, access tokens, refresh tokens, ID tokens, client secrets, PKCE verifiers, or cookies.
- Monitor refresh reuse, concurrent refreshes, JWKS rotation, issuer/audience mismatches, and session store errors.
- Keep metric cardinality bounded; never embed user identifiers in labels.
- Dashboards and SLOs must reflect end-to-end completion and user impact with well-defined denominators.
- Protect telemetry with RBAC, encryption, retention, and audits, and keep runbooks ready for indeterminate states.

A reliable operational setup pinpoints which step failed, how many transactions were affected, and which credentials need protection or revocation—without ever storing the credentials themselves to investigate.
