# Rate Limiting Token Issuance and Secure Event Logging

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** Token Issuance. This article applies to JWT systems in general, independent of programming language, platform, or framework.

## 1. Why Do Token Issuance Endpoints Need Protection?

Token issuance or renewal endpoints are sensitive points in authentication and authorization systems. A successful request can mint a new credential; continuous failed requests can consume CPU, query identity providers, policy engines, key stores, or state stores. Without proper rate limiting and monitoring, these endpoints can be abused to:

- brute-force passwords, OTP codes, client secrets, or refresh tokens;
- mint large volumes of JWTs to overload the issuer and resource servers;
- abuse refresh tokens to sustain access or probe session state;
- exploit token endpoints as amplification points toward downstream dependencies;
- create numerous anomalous sessions or tokens to mask account takeover;
- cause denial of service by falsely locking accounts or exhausting other users' quotas.

Two controls complement each other:

1. **Rate limiting / abuse control:** bounding request velocity and volume by identity, client, access source, grant, and resource.
2. **Security event logging / monitoring:** recording structured events to detect anomalies, investigate incidents, audit, and tune policies.

Rate limits prevent or slow abuse; logs explain what happened. Both must be risk-driven, not just adding an IP counter and dumping full requests into a file.

## 2. Identifying Flows That Need Rate Limiting

Not every endpoint in a token system carries the same cost or risk. Classify flows:

| Flow | Primary Risk | Controls Needed |
| --- | --- | --- |
| Login / password grant in legacy systems | Password guessing, credential stuffing | Failure velocity, access source, account, client, MFA |
| Client authentication | Probing client ID/secret or workload abuse | Client identity, credentials, source, and dedicated quota |
| Authorization code / code exchange | Code replay, code guessing, callback abuse | Client, single-use code, redirect URI, PKCE, and transaction state |
| Refresh token | Token probing, reuse, continuous access token minting | Token family/grant, client binding, rotation, reuse detection |
| Token exchange / delegation | Privilege expansion or abnormal exchange chains | Actor, subject, audience, grant, and delegation depth |
| Client credentials | Bulk token minting by workloads | Service identity, audience, scope, and workload quota |
| Single-use tokens | Guessing verification/reset codes or replay | Subject, purpose, transaction, and used-state tracking |
| JWKS/metadata and helper endpoints | Request floods increasing dependency load | Caching, load caps, and public endpoint protection |

Rate limits must be enforced at appropriate layers: gateway/edge, authorization server, authentication service, and state store. A gateway limit does not replace controls inside the issuer, as requests may arrive via internal paths or hit the service directly.

## 3. Selecting Appropriate Limiting Dimensions

A counter keyed solely by IP address is rarely enough. Legitimate users share IPs behind NATs, corporate networks, or ISPs; attackers distribute requests across many IPs. Combine multiple dimensions and select keys based on verified data.

| Limiting Dimension | When to Use | Notes |
| --- | --- | --- |
| IP / network prefix | Pre-authentication, mitigating floods and scanning | Trust only IPs determined by trusted proxies/gateways; NAT can cause false positives |
| Account / subject | Login, MFA, refresh, and user-level operations | Use only normalized identifiers; never let client-asserted subjects dictate quotas |
| Client ID | Client credentials, authorization code, token exchange | Client ID must belong to an authenticated or registered client |
| Credential / key fingerprint | Detecting a probed or abused credential | Never log or key with raw secrets; use controlled fingerprints/HMACs |
| Session / grant / refresh family | Refresh, token exchange, and user sessions | Must bind to verified grant state |
| Tenant / organization | Capping aggregate consumption and preventing noisy-neighbor exhaustion | Verify membership; do not trust request tenant blindly |
| Device / risk context | When reliable device signals exist | Do not use weak fingerprints as sole identity |
| Endpoint / operation class | Separating cheap requests from expensive operations | Separate quotas for password verification, signing, introspection, and refresh |

### 3.1. Combining Quotas Rather Than Picking a Single Key

A single request may need to satisfy simultaneously:

- overall endpoint quota;
- per-client quota;
- per-account/subject or grant quota;
- per-IP/network quota;
- per-tenant quota;
- dedicated quota for expensive operations.

For instance, a valid client must not exceed its own aggregate quota even if sending from multiple IPs; one flooding IP must not permanently lock out every account behind a NAT. Combined policies need distinct thresholds and behaviors per dimension.

### 3.2. Do Not Trust Identifiers Before Authentication

At a login endpoint, `account_id` or `username` in a request is not yet a verified identity. Normalized values can serve as one anti-brute-force dimension, but enforce length limits, canonicalization, and defenses against attackers generating countless distinct keys. Once authenticated, apply quotas by stable subject ID.

For client credentials, enforce per-client-ID quotas only after client authentication or once the ID is validated in a controlled registry. Never let arbitrary client IDs inflate quotas or lock out other clients.

## 4. Choosing a Rate-Limiting Algorithm

Different algorithms trade off accuracy, complexity, and burst tolerance.

| Algorithm | How It Works | Advantages | Limitations |
| --- | --- | --- | --- |
| Fixed window | Counts requests in fixed time intervals | Simple, easy to implement | Allows double bursts at window boundaries |
| Sliding log | Stores timestamp of each request in a sliding window | Exact per-request enforcement | High memory and storage overhead |
| Sliding window counter | Combines current and previous windows | Approximates sliding window efficiently | Accuracy depends on estimation |
| Token bucket | Tokens replenish at steady rate; each request consumes tokens | Allows bounded bursts while capping long-term rate | Requires managing bucket state and timestamps |
| Leaky bucket / queue | Processes requests at a steady outflow rate | Smooths load spikes | Can add latency and requires queue management |

Token bucket is often a practical choice for endpoints needing small bursts while capping average throughput. For example, a bucket with capacity 10 refilling at 1 token/second allows up to 10 requests immediately when full, then an average of 1 request/second. This is purely illustrative; real values must be measured and tuned to service capacity.

### 4.1. Setting Limits by Cost and Risk

Do not apply the same quota to every operation:

- Password verification can be CPU-intensive due to password hashing.
- MFA verification may call external services or dispatch notifications.
- Token signing may use HSM/KMS and face throughput limits.
- Refresh tokens may require state reads/writes, rotation, and reuse detection.
- Token exchange may invoke multiple systems and evaluate policies.

Cost units can be used: a login request consumes more units than a metadata read; or separate quotas can be assigned per operation. Rate limits must reflect consumed resources, not just HTTP request counts.

## 5. Setting Thresholds and Responses When Limits Are Exceeded

Thresholds should be derived from legitimate traffic baselines, infrastructure capacity, processing cost, and threat models. No single standard number fits every issuer.

A policy should define:

- burst limit;
- refill rate or time window;
- quotas by client, subject, IP, tenant, and operation;
- tightening rules when risk signals appear;
- cooldown duration and recovery conditions;
- controlled exceptions for critical workloads;
- response format, logging, and alerting.

When limits are exceeded, endpoints typically return HTTP `429 Too Many Requests`, optionally with `Retry-After` indicating when the client should retry. Responses must not leak sensitive details such as whether an account exists, internal lock states, or exact anti-fraud thresholds.

Example response:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json
Cache-Control: no-store

{
  "error": "temporarily_limited",
  "error_description": "Please retry later."
}
~~~

The 30-second value is illustrative. Actual values can be seconds or an HTTP-date in a supported format. Never return arbitrarily long or short `Retry-After` values; keep them aligned with cooldown mechanisms.

### 5.1. Avoid Enabling Account Lockout DoS

If merely sending many requests for a username locks an account, an attacker can deliberately lock legitimate users out. Consider:

- limiting across multiple dimensions, not account alone;
- using progressive delays or risk-based MFA/challenges;
- avoiding hard account locks solely from unverified-source request counts;
- keeping external error messages generic to avoid confirming account existence;
- providing recovery and support paths for legitimate users;
- detecting credential spraying (many accounts probed from one source) and distributed brute force (one account probed from many sources).

Rate limiting should hinder brute-force attacks without becoming a denial-of-service weapon against victims.

## 6. Implementing Rate Limits in Distributed Systems

If an issuer runs multiple instances, per-instance in-memory counters can be bypassed by distributing requests. For example, if each node allows 10 requests/minute across 5 nodes, a client could achieve 50 requests/minute without shared coordination.

Options:

- shared state store with atomic increment/check operations;
- gateway enforcing centralized quota distribution;
- partitioning quotas per client/tenant and granting bounded leases to each node;
- approximate counter algorithms when slight inaccuracy is acceptable;
- combining local limiters for immediate protection and global limiters for aggregate quotas.

### 6.1. Atomicity and Clocks

Counter updates must avoid race conditions. Two concurrent requests must not both read 1 remaining unit and both be accepted. Token buckets must update token counts and timestamps via atomic operations or appropriate transactional scripts.

In distributed environments:

- use a consistent time source or timestamps provided by the state store;
- handle clock drift and counter resets;
- set TTLs on counter keys to prevent unbounded growth;
- protect the rate-limit store from request floods and unauthorized access;
- handle cache eviction, failover, and network partitions per policy;
- avoid a single global key creating hot-key bottlenecks under heavy load.

### 6.2. Fail-Open or Fail-Closed?

If the rate-limit store becomes unreachable, the system needs an endpoint-specific policy:

| Endpoint / Risk | Typical Appropriate Handling |
| --- | --- |
| Public, low-cost endpoint | Bounded local fallback with alerting may be used |
| Password/MFA verification | Prioritize protecting auth resources; avoid dropping all limits |
| High-privilege token issuance | Consider temporary rejection or strict caps when quotas cannot be checked |
| Refresh token / reuse detection | Never skip mandatory security checks solely for availability |
| Cached public metadata | Can be served from cache per policy |

No single fail-open/fail-closed choice fits every scenario. Decisions must weigh the harm of bypassing limits, outage duration, fallback capability, and availability requirements. When using local fallbacks, bound per-node allowances so multiple nodes do not sum to an unexpectedly high aggregate quota.

## 7. Progressive Throttling and Anomaly Detection

Rate limiting can adapt to risk levels instead of relying solely on static thresholds:

- increase delays after repeated authentication failures;
- require MFA or additional challenges when anomaly signals appear;
- lower quotas for clients with high error rates or behavior deviating from baseline;
- restrict refreshes when reuse or abnormal devices/locations are detected;
- temporarily suspend client credentials showing signs of compromise;
- heighten monitoring when rapid requests hit many accounts or many audiences.

Signals can include failure counts, velocity, IP/network distribution, client, verified devices, refresh ratios, grant creation counts, audience/scope breadth, and revocation events. Signals must be interpreted in context; for example, many users sharing an office IP is not automatically an attack.

Never let a risk model automatically mass-lock accounts without thresholds, audits, and recovery mechanisms. High-impact actions require clear policies and potentially review/investigation.

## 8. Secure Event Logging in Token Workflows

Security logs should show who/what requested a token, what decision was made, why it was denied, and in what context a token was issued. Not every request needs full data logged; categorize events.

| Event | When to Record |
| --- | --- |
| Token issuance attempt | A new token request is received |
| Token issuance success | Issuer signed and returned a token |
| Token issuance denied | Authentication, client, grant, policy, or rate limit rejected |
| Authentication failure | Authentication evidence was invalid |
| Rate limit exceeded | Quota exceeded on an identified dimension |
| Refresh success / denied | Refresh was accepted or rejected |
| Refresh token reuse detected | A rotated token was used again |
| Grant/session revoked | Grant or session was revoked |
| Scope/audience denied | Over-privileged request or disallowed resource |
| Signing/key error | KMS/HSM or signing key encountered an error |
| Suspicious issuance pattern | Anomalous issuance pattern detected |
| Configuration/policy change | Quota, issuer, scope, or issuance policy modified |

Distinguish:

- **Audit log:** evidence of critical actions and decisions, requiring integrity and traceability.
- **Security telemetry:** metrics and signals for anomaly detection, typically aggregated over time.
- **Application/debug log:** aids operational troubleshooting; should not replace audit logs for security decisions.

## 9. Designing Security Event Structure

Logs should be structured events that are easy to filter and correlate across components. Example:

~~~json
{
  "event_type": "token_issuance_denied",
  "event_time": "2026-11-16T12:30:00Z",
  "issuer": "https://auth.example.net",
  "client_id": "dashboard",
  "subject_ref": "pseudonymous-subject-id",
  "audience": "https://api.example.net/orders",
  "grant_type": "authorization_code",
  "requested_scope": ["orders:read", "orders:refund"],
  "granted_scope": [],
  "decision": "deny",
  "reason_code": "rate_limit_exceeded",
  "limiting_dimension": "client",
  "retry_after_seconds": 30,
  "correlation_id": "req-8f71c2",
  "source_network": "203.0.113.0/24"
}
~~~

This is an illustrative internal schema, not a mandatory format. Fields may vary per privacy policies and logging systems.

Design principles:

- use stable, documented event names and reason codes;
- record timestamps in UTC with appropriate precision;
- log correlation/request IDs to link events across gateway, issuer, and dependencies;
- record client, issuer, audience, grant, and outcome at necessary detail;
- log requested and granted scopes for audit while avoiding unnecessary sensitive content;
- separate internal denial reasons from generic error messages returned to clients;
- record the rate-limiting dimension without leaking secret thresholds or anti-fraud rules.

### 9.1. Logging Both Successes and Failures

Do not log only failures. Success events help spot abnormal issuance behavior, such as one client minting many new tokens or one subject obtaining tokens for numerous audiences in a short window.

However, logging every request in full detail can generate huge log volumes. Combine:

- full audit logging for successful issuances, revocations, policy changes, and privileged events;
- full logging for significant denial decisions;
- aggregated metrics for normal traffic;
- controlled sampling for debug/telemetry without dropping mandatory audit events.

Never sample critical events such as refresh reuse, signing key compromise, or policy changes when full retention is required.

## 10. Never Log Raw Tokens, Secrets, or Authentication Credentials

A serious mistake is logging raw requests/responses at token endpoints. Access tokens, refresh tokens, authorization codes, client secrets, passwords, OTPs, private keys, or proofs can be replayed if exposed.

Do not write the following into standard logs:

- raw JWTs or bearer authorization strings;
- refresh tokens and token exchange inputs;
- passwords, OTPs, recovery codes;
- client secrets, API keys, private keys, or HMAC secrets;
- authorization codes, PKCE verifiers;
- full payloads containing personal data or sensitive business details;
- headers/cookies containing session credentials.

Replace them with:

- pseudonymized subject identifiers or permitted internal IDs;
- credential fingerprints/HMACs if correlation is truly necessary, using a separately managed HMAC key;
- `jti` or token reference when needed for audit and permitted by policy;
- reason codes instead of raw exceptions containing sensitive data;
- scopes/audiences at the granularity needed for privilege analysis.

If storing token fingerprints, never use weak hashes or values susceptible to offline guessing when tokens have low entropy; use HMAC with a protected secret key and restricted access. Never log tokens "to make debugging easier."

### 10.1. Preventing Log Injection and Leakage

Data such as username, client name, user-agent, or error descriptions can contain newlines, delimiters, or control characters. Before logging:

- serialize in a structured format rather than concatenating strings;
- escape control characters;
- enforce field length limits;
- strip or redact unnecessary details;
- never put raw exceptions/stack traces containing secrets into events;
- never let client data control event type, severity, or audit identity.

## 11. Protecting Log Stores and Retention Periods

Security logs hold high investigative value yet are also targets that may contain sensitive data. Protect confidentiality, integrity, and availability:

- enforce role-based read/write permissions; the issuance service should only write, never modify/delete emitted audit records;
- transmit logs over authenticated and encrypted channels;
- use storage with edit/delete controls, append-only logs, or tamper-evident mechanisms where appropriate;
- synchronize system clocks to correlate event sequences;
- back up logs and test restoration capability;
- set retention per purpose, legal, privacy, and investigative requirements;
- delete or aggregate data once retention expires;
- monitor for log pipeline stalls, lag, or dropped events.

Do not retain logs indefinitely merely because they might be useful someday. Identifiers and network addresses must be protected, access-restricted, and retained only as long as necessary.

### 11.1. Ensuring Events Are Not Lost During Issuance

Situations can occur where the issuer signs a token successfully but the audit system fails to record the event, or the audit succeeds while returning the token fails. Define assurance guarantees:

- For audit-mandatory events, consider a transactional outbox or durable queue to avoid dropping events between steps.
- If mandatory audits cannot be written, policy may require halting issuance or entering a controlled degraded state.
- Do not let a logging outage bring down the entire system for non-mandatory telemetry; buffer and alert instead.
- Tag events with request/correlation IDs and issuance outcomes to avoid recording two success events for one token on retries.
- Never store raw tokens inside outboxes or message queues.

Handling depends on compliance requirements and risk level. Explicitly decide which events are mandatory, which can be deferred, and how to recover when the pipeline returns.

## 12. Metrics, Alerting, and Response

Logs are useful only when paired with detection and action. Track aggregated metrics:

| Metric | Meaning |
| --- | --- |
| Token issuance requests / success / denied | Traffic volume and decision ratios |
| Rate limit hits by dimension | Quota dimensions frequently exceeded |
| Authentication failure rate | Signals of brute force or credential stuffing |
| Refresh requests / reuse detected | Abnormal refresh behavior |
| Tokens per client / subject / audience | Detecting clients or subjects minting abnormal token volumes |
| Scope/audience denial rate | Detecting over-privileged requests or misconfigurations |
| Signing latency / KMS errors | Key health and signing capacity |
| Rate-limit store latency/errors | Ability to enforce limits |
| Audit pipeline lag/drop | Risk of losing investigative data |
| 429 rate and Retry-After | Impact of throttling on clients |

Avoid using subject IDs, token IDs, or IPs as high-cardinality labels in real-time metrics. Use logs/events for detailed lookup and aggregate metrics by client class, endpoint, region, or reason code.

### 12.1. Example Alert Signals

- Sudden spike in authentication failure rate for a client or network.
- A client issuing tokens faster than baseline or across too many audiences.
- Repeated refresh token reuse or reuse across multiple subjects.
- Many accounts probed from a single source.
- One account probed from many distributed sources.
- Abnormal jump in 429 rates after a configuration change.
- KMS/HSM errors or elevated signing latency.
- Dropped, delayed, or inaccessible audit events.

Alerts must have thresholds, sustained durations, severity levels, and assigned owners. Do not alert on every isolated 429; detect trends and impact.

### 12.2. Incident Response Process

When abuse is detected:

1. Identify affected endpoints, clients, subjects/grants, and quota dimensions.
2. Distinguish legitimate client bugs, misconfigurations, and malicious attacks.
3. Tighten protective limits or apply progressive throttling per policy.
4. If credentials/grants are compromised, revoke or disable them at the appropriate scope; do not rely solely on raising rate limits.
5. Preserve audit events and related logs; investigate whether issued tokens were used unauthorizedly.
6. Restore access for legitimate users affected by false positives.
7. Tune policies, update baselines, and document remediation outcomes.

Never mass-lock accounts or clients solely based on a shared IP. Actions must be scoped, time-bounded, and reversible.

## 13. Reference Workflow for Token Issuance Endpoints

~~~mermaid
flowchart TD
    A["Receive token request"] --> B["Check aggregate / IP / endpoint quotas"]
    B --> C{"Limit exceeded?"}
    C -- "Yes" --> L["Log rate_limit_exceeded"]
    L --> R["Return 429 / Retry-After"]
    C -- "No" --> D["Authenticate client and evidence"]
    D --> E["Apply subject / client / grant quotas"]
    E --> F{"Permitted to proceed?"}
    F -- "No" --> G["Log authentication/policy denial"]
    G --> H["Return generic protocol error"]
    F -- "Yes" --> I["Evaluate grant, scope, audience, and risk"]
    I --> J{"Policy permits issuance?"}
    J -- "No" --> G
    J -- "Yes" --> K["Sign token and log issuance event"]
    K --> M["Return token via secure channel"]
~~~

Actual flows may log attempts before authentication, then log outcomes. Events must share a correlation ID to reconstruct a single transaction. Subject quotas should apply only after the subject is verified; earlier IP/client quotas can shield services prior to authentication.

## 14. Implementation Checklist

**Rate limiting:**

- [ ] Endpoints classified by cost and risk level.
- [ ] Appropriate aggregate, client, subject/grant, IP, and tenant limits configured.
- [ ] Unverified identifiers are not used to dictate privileged quotas.
- [ ] Algorithm chosen to fit burst, throughput, and accuracy needs.
- [ ] Distributed counters use atomic updates and TTLs.
- [ ] Clear 429/Retry-After responses without leaking sensitive information.
- [ ] Controls in place for account lockout DoS and false positives.
- [ ] Endpoint-specific fail-open/fail-closed policies defined.
- [ ] Progressive throttling and recovery mechanisms implemented.
- [ ] Tested under concurrency, multiple nodes, cache failures, and retries.

**Security event logging:**

- [ ] Stable event schema and reason codes defined.
- [ ] Attempt, success, denial, refresh, reuse, revoke, and key/policy events logged appropriately.
- [ ] Correlation IDs and UTC timestamps included.
- [ ] Never log JWTs, refresh tokens, passwords, OTPs, client secrets, or private keys.
- [ ] Pseudonymization, redaction, and field size limits applied.
- [ ] Log injection prevented.
- [ ] Log store enforces access control, integrity, backups, and retention.
- [ ] Alerts configured for log pipeline failures or dropped events.
- [ ] Dashboards/alerts cover issuance, 429s, auth failures, refresh reuse, and signing errors.
- [ ] Investigation, revocation, and false-positive recovery processes documented.

## 15. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, grants, and OAuth error responses.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting authorization servers, refresh tokens, and OAuth flows.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): definition of HTTP 429 Too Many Requests.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP semantics, including the Retry-After header.
- [OWASP Automated Threats to Web Applications](https://owasp.org/www-project-automated-threats-to-web-applications/): classifying and controlling automated application abuse.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): secure log design, data not to log, and log protection.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): secure log management, storage, and analysis.

**Remember:** Rate limiting must be applied across multiple dimensions aligned with the cost and risk of each flow; security events must suffice for traceability without exposing credentials or sensitive data. Rate limits protect issuance capacity, while audits, metrics, and alerts help detect, investigate, and mitigate abuse.