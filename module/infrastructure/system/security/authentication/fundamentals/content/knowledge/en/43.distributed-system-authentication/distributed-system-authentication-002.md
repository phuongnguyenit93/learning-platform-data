# Clock Skew

> **Chapter:** Authentication in Distributed Systems  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Understanding clock discrepancies across machines and their impact on tokens, certificates, MFA, sessions, request signing, replay protection, and auditing in distributed systems.

## 1. What is Clock Skew?

**Clock skew** is the difference in time observed by different systems. Two machines may both use UTC yet still have clocks that differ by milliseconds, seconds, or longer. The discrepancy can stem from hardware inaccuracy, synchronization settings, networking, VM suspend/resume events, time source errors, or manual clock adjustments.

For example, an Authorization Server issues a JWT at 10:00:00 valid until 10:05:00. A Resource Server running 40 seconds behind the Authorization Server may continue accepting the token longer than intended. Conversely, if the Resource Server runs 40 seconds ahead, it may reject the token before its expiration time according to the issuer's clock.

In distributed systems, time is frequently used to decide whether a credential is still valid. A small discrepancy can cause intermittent login failures across nodes; a large or attacker-controlled discrepancy can widen replay windows, extend the validity of expired credentials, or break revocation processes.

### Learning Outcomes

After this lesson, learners can:

- Distinguish wall clocks, monotonic clocks, offset, drift, and uncertainty.
- Explain why nodes in a system do not share an exact simultaneous point in time.
- Understand the impact of clock skew on JWTs, OIDC, certificates, TOTP, Kerberos, and request signing.
- Choose reasonable tolerances without overly expanding credential acceptance windows.
- Design monitored time synchronization with trusted sources.
- Distinguish time used for authentication from time used to measure durations.
- Test clock skew, clock rollbacks, suspend/resume, and time source failures.

## 2. Wall Clocks, Monotonic Clocks, and Types of Discrepancy

Not every type of clock is suitable for every purpose.

| Concept | Meaning | Used For |
|---|---|---|
| Wall clock / realtime clock | Calendar time represented by the OS, typically referenced to UTC | JWT `exp`/`iat`, certificate validity, TOTP, audit timestamps |
| Monotonic clock | A counter that only moves forward within the defined clock scope | Timeouts, elapsed durations, retry delays, latency measurement |
| Offset | Difference in time between two clocks at a point of observation | Assessing whether a machine runs fast/slow |
| Drift | Rate at which discrepancy grows over time because a clock does not run at the reference rate | Predicting skew in the absence of synchronization |
| Jitter | Variation in offset or delay measurements | Assessing synchronization quality |
| Uncertainty | Margin of uncertainty in time estimation | Deciding tolerances and trustworthiness |
| Clock step | Abrupt change to the wall clock | Can cause timestamps to jump forward or backward |
| Clock slew | Adjusting clock speed over a period of time | Gradual synchronization, avoiding time jumps |

### Wall Clocks Can Jump

Wall clocks can be adjusted by time synchronization services, administrators, hypervisors, or OS configuration. Therefore, subtracting two wall clock readings should not be used to measure timeouts or elapsed execution time if the application needs stable durations.

### Monotonic Clocks Do Not Replace UTC

Monotonic clocks are suitable for measuring time intervals within the same execution environment, but they are not calendar timestamps that can be compared directly across multiple machines. Monotonic values from two hosts do not share an epoch and should not be sent as token issuance times.

Practical rules:

- Use UTC wall clocks for issuance times, expirations, and audits.
- Use monotonic clocks for timeouts, elapsed time, and backoff.
- Do not use timezones or local time as the basis for credential checks.
- Do not assume monotonic clocks across all platforms handle suspend/sleep identically; verify OS and runtime semantics.

## 3. Why Do Clocks Drift Apart Across Nodes?

Common causes include:

- Hardware oscillators have tolerances and vary with temperature and device age.
- Long machine boot times or loss of connectivity to time sources.
- Unavailable, misconfigured, or unstable network paths to NTP servers.
- VMs being paused, snapshotted, migrated, or resumed.
- Containers relying on the host clock; host synchronization errors affect multiple containers.
- Machines configured with multiple conflicting time sources.
- Manual clock adjustments by administrators or erroneous automated sync.
- Network latency and asymmetric routing reducing offset measurement accuracy.
- Leap seconds or differing leap smear mechanisms across providers.

Nodes in a cluster can still be out of sync even if all display the same timezone. A timezone only changes how time is formatted; it does not fix clock offset.

## 4. NTP, PTP, and Trusted Time Sources

### NTP

Network Time Protocol (NTP) synchronizes clocks over a network by exchanging timestamps with time servers. NTP estimates offset and round-trip delay, then adjusts the clock according to the client's algorithm.

Common concepts:

- **Stratum:** logical distance to a reference source; a lower stratum number does not automatically prove a source is more accurate or trustworthy.
- **Offset:** estimated amount by which the local clock is fast/slow relative to a peer.
- **Delay:** measured round-trip delay of the exchange.
- **Jitter:** variability across measurements.
- **Reachability:** ability to reach the peer across poll intervals.

Do not simply configure an arbitrary NTP server on the Internet and assume time is accurate. Select organization-managed time sources, configure multiple independent sources when appropriate, and monitor synchronization status.

### NTS and Protecting Time Sources

Standard NTP does not inherently authenticate every time source. Attackers may attempt to skew responses, spoof sources, or deny synchronization. Network Time Security (NTS) adds authentication and protection to NTP exchanges based on TLS and packet authentication mechanisms.

Where supported by the platform, consider NTS or equivalent protections. Otherwise, restrict NTP sources via network policies, firewalls, and trusted peer configurations; monitor anomalous changes and prevent internal time servers from being arbitrarily accessed or modified.

### PTP

Precision Time Protocol (PTP, IEEE 1588) can provide higher-precision synchronization in environments with compatible hardware and networking support, such as industrial systems or data centers requiring high accuracy. PTP requires grandmaster, boundary clock/transparent clock design and compatible infrastructure; it is not the default choice for every web application.

### Time Sources Are Part of the Trust Boundary

If a system relies on time to accept tokens or certificates, the time source directly affects security decisions. Manage permissions to change NTP/PTP configurations, authenticate sources where possible, segment networks, monitor offsets, and maintain a response procedure if a time source is suspected of compromise.

## 5. How Does Clock Skew Affect JWTs?

JWTs may contain time claims:

- `iat` (Issued At): when the token was issued.
- `nbf` (Not Before): the token must not be accepted before this time.
- `exp` (Expiration Time): the token must not be accepted at or after this expiration time.

Under JWT semantics, the resource server compares the current time against `nbf` and `exp`. Some libraries support **clock tolerance/leeway** to absorb small discrepancies between issuer and verifier.

### Example

An issuer issues a token:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "iat": 1795341600,
  "nbf": 1795341600,
  "exp": 1795341900
}
~~~

If the resource server runs 45 seconds ahead of the issuer, it may consider the token not yet at `nbf` right after issuance. If the server runs behind, it may accept the token past `exp` relative to the issuer's actual time.

### Choosing Leeway

- Synchronize clocks first; use leeway only to absorb small residual discrepancies.
- Choose tolerance based on measured offset metrics and risk level.
- Do not use large leeway to mask broken NTP or unsynchronized hosts.
- Apply consistently to `nbf` and `exp`; consider checking `iat` in the application profile.
- Do not extend token lifetimes just because nodes have bad clocks.
- Track token rejections due to time and compare across nodes.

Leeway is part of the credential acceptance window. Allowing a 2-minute skew means a token may be accepted earlier or later by the corresponding margin as defined by the library. Read the exact semantics of the library in use.

### JWT Verification Must Still Be Complete

Reasonable clocks do not replace signature verification. Resource servers must still check algorithm, key, issuer, audience, expiration, and permissions. Never decode a token and trust `exp` or `sub` without verifying the signature.

## 6. Clock Skew in OAuth 2.0 and OpenID Connect

OAuth/OIDC uses multiple timestamps and nonces/states with different lifecycles:

- Authorization codes have short lifetimes and are typically single-use.
- Access tokens have expiration times.
- ID tokens contain `iat` and `exp`, and sometimes `auth_time`.
- Refresh tokens have separate lifetime/rotation policies.
- OIDC `nonce` and OAuth `state` bind requests to callbacks, and do not replace time or replay checks.

### Potential Errors

- The backend rejects an ID token because `iat` appears to be in the future.
- A resource server rejects an access token early due to a fast clock.
- A node accepts an expired token because its clock runs slow.
- An authorization code expires at the token endpoint while the client thinks it is still valid.
- Valid callbacks fail intermittently when handling nodes have differing clock skew.

### Design

- Synchronize time across browser-facing backends, callback handlers, authorization servers, and resource servers.
- Validate tokens server-side using vetted OIDC/OAuth libraries.
- Use short code/token lifetimes per the threat model, ensuring clock infrastructure can support them.
- Do not reuse an authorization code if code exchange fails; handle retries per protocol.
- Store `state`/`nonce` per session and verify against the exact request rather than relying solely on timestamps.
- Log reason codes and node IDs to distinguish clock errors from token errors.

## 7. Clock Skew and Digital Certificates

X.509 certificates have a validity period:

- `notBefore`: when the certificate becomes valid.
- `notAfter`: when the certificate expires.

TLS clients/servers check current time against this range. If a client runs fast, a newly issued certificate may be deemed not yet valid. If a client runs slow, an expired certificate may still be accepted due to the wrong clock.

### Example

A CA issues a certificate with `notBefore` at 12:00 UTC. A node whose clock is 90 seconds fast may reject the new certificate when a handshake occurs immediately after issuance.

### Mitigations

- Synchronize time across hosts, container nodes, and TLS termination devices.
- Monitor certificate expiry and alert before expiration.
- When deploying new certificates, consider a reasonable overlap window between old and new certificates.
- Do not set `notBefore` unnecessarily far in the past just to compensate for clock skew without a clear PKI reason.
- Do not bypass validity checks to fix clock errors.
- Verify chain, hostname, EKU, key usage, and revocation status per policy.

Certificate overlap handles lifecycle transitions, whereas clock tolerance handles time discrepancies; the two controls do not replace each other.

## 8. Clock Skew in TOTP and MFA

Time-based One-Time Passwords (TOTP, RFC 6238) compute codes from a secret and a time counter that divides time into fixed steps, commonly 30 seconds in typical configurations. The authenticator and server must have sufficiently close clocks to generate the same code within the accepted window.

### Why Does Skew Cause Failures?

If a phone runs ahead or behind by multiple steps, the code the user sees may not match the step the server is checking. Users may enter the exact code displayed in their app and still fail to log in.

### Acceptance Window

The server may check the current step and a few adjacent steps to absorb minor skew. A wider window improves usability, but lengthens the period during which a code remains acceptable.

Secure design:

- Synchronize server time with trusted sources.
- Keep the TOTP window small per the threat model and tested configuration.
- Limit attempts and rate-limit per account/device/risk.
- Disallow reusing an already-accepted code within the same step if policy requires replay protection.
- Monitor TOTP failures by node, region, and device type.
- Provide instructions to enable automatic time correction on authenticators rather than widening the window indefinitely.

### TOTP and HOTP

HOTP uses an incrementing counter instead of time. Clock skew does not directly affect HOTP as it does TOTP, though server and authenticator must keep counters synchronized; an overly wide look-ahead window can also increase code-guessing risk.

## 9. Clock Skew in Kerberos and Timestamp-Based Authentication Protocols

Kerberos uses timestamps inside authenticators to prevent replay. Clients and KDCs/services require sufficiently close clocks. Many implementations configure a maximum clock skew; some environments default to a few minutes, though exact values depend on implementation and policy.

If skew exceeds the threshold, requests may be rejected with a clock skew error. Widening the threshold too much gives attackers more time to replay stolen authenticators, depending on caching and replay detection mechanisms.

Mitigations:

- Synchronize clients, KDCs, and services.
- Keep maximum skew aligned with environment standards/policies.
- Never disable the replay cache to work around clock skew errors.
- Check NTP status and clock health on VMs and domain controllers.
- Log node, principal, and timestamp; do not log ticket secrets.

Request signing protocols such as AWS-style signed requests or HTTP Message Signatures can also use timestamps to bound freshness. Follow each protocol's profile rather than assuming a single universal acceptance window for all systems.

## 10. Timestamps and Replay Protection

Timestamps are often used to limit how long a signed request remains valid. However, a timestamp alone does not guarantee a request can only be used once.

### Request Signing Example

A client signs the method, path, body digest, and timestamp. The server accepts the request if the timestamp falls within the allowed window. If an attacker captures the signed request and replays it within that window, the signature remains valid unless additional anti-replay controls exist.

### Defense Layers

- Timestamps or creation times with a narrow freshness window.
- Nonces or unique request IDs.
- A replay cache storing used nonces throughout the acceptance window.
- Idempotency keys for business actions that may be retried.
- Binding the signature to the method, path, body, and critical headers.
- Restricting the receiving audience/service.
- Authenticating the sender using an appropriate key/certificate.

The nonce store must handle atomicity and race conditions. If two nodes receive the same nonce for the first time nearly simultaneously, an inconsistent cache might let both requests pass. For sensitive actions, an atomic mechanism to store/claim nonces across nodes is required.

### Do Not Confuse Idempotency With Authentication

An idempotency key prevents duplicate business processing when a client retries. It does not prove who the caller is and does not replace signatures, tokens, or authorization. An attacker could generate their own idempotency key if the API does not authenticate requests.

## 11. Clock Skew in Session and Token Lifecycles

Sessions can be managed via server-side timestamps or self-contained tokens.

### Server-Side Sessions

Session stores typically record `created_at`, `last_seen_at`, `expires_at`, or idle expiration timestamps. If multiple app nodes have skewed clocks, one node may consider a session expired while another still accepts it.

Mitigations:

- Synchronize clocks across all nodes.
- Use a single consistent time source at the session store when appropriate.
- For timeout durations, use monotonic clocks in-process to measure elapsed time.
- For shared session state, clearly define timestamps and clock authority.
- Avoid endlessly extending `last_seen_at` on background requests.

### JWTs and Refresh Tokens

JWT access tokens are typically self-contained with expiration timestamps. Refresh tokens are usually managed in a database or authorization server with rotation/revocation state. If nodes have different clocks, access tokens may be accepted inconsistently; if refresh tokens are validated against timestamps, similar issues arise.

Do not add leeway independently at every tier. If the gateway, resource server, and cache each add tolerance, the combined acceptance window can become larger than intended. Document a unified clock policy and test end-to-end.

## 12. Timezones, Daylight Saving, and Leap Seconds

### Timezones Are Not Clock Synchronization

UTC+7 and UTC represent the same instant with different offsets. Changing a timezone does not make a clock more accurate. Use UTC/Unix time for protocol timestamps; convert to local timezone only for display.

### Daylight Saving Time

Daylight saving causes local time to jump forward or backward in certain regions. If an application stores or compares local time instead of UTC instants, duplicate or nonexistent timestamps can occur. Never use local time to check `exp`, certificate validity, or TOTP.

### Leap Seconds and Leap Smear

Leap seconds may be handled differently across operating systems, time services, and cloud providers. Some providers use leap smear to spread the adjustment over a window; two systems using different approaches can diverge temporarily.

Do not manually add/subtract one second in authentication logic. Use platform time services and standard time libraries, and understand host leap-handling policies. When deploying across multiple clouds/regions, confirm compatible handling.

## 13. Clock Rollback and Time Manipulation

Clock rollback occurs when the wall clock is moved backward. A clock jump forward occurs when the clock leaps ahead abruptly. Both can affect authentication:

- A backward clock can make expired tokens or certificates appear valid.
- A forward clock can cause valid tokens, sessions, or certificates to be rejected.
- TOTP can generate past or future steps.
- Timestamp-based nonce/replay caches may retain or evict records at the wrong times.
- Audit logs may contain out-of-order events.
- Job schedulers may run jobs repeatedly or skip them.

### Defenses

- Detect wall clock jumps exceeding thresholds and raise alerts.
- Use monotonic clocks for timeouts and retries.
- Do not allow applications to alter the system clock.
- Restrict administrative privileges on time services.
- Use NTS or protected time sources where supported.
- When clocks are untrustworthy, reject protected actions or transition to a controlled degraded state.
- Do not automatically widen token leeway, certificate checks, or TOTP windows upon seeing spikes in errors.

A large clock rollback should be treated as an operational event and potentially a security signal. Investigate the source of the change before restoring service.

## 14. Time in Audits and Event Ordering

Timestamps aid searching and correlating events, though they are not always sufficient to determine exact ordering across nodes. Two events may be recorded with the same timestamp or out of order due to clock offset and network delay.

Audits should record where appropriate:

- UTC timestamp.
- Node/region/service ID.
- Unique event ID.
- Correlation/trace ID.
- Principal, actor, action, and outcome.
- Authentication method/context.
- Time source or sync status when useful for investigation.

Do not log access tokens, session cookies, passwords, OTPs, or private keys in audits. When causal ordering is needed, use event sequences, database commit order, message offsets, or trace relationships rather than comparing wall clocks alone.

## 15. Designing Evidence-Based Clock Tolerance

Tolerance is the margin of discrepancy a system accepts. There is no single safe number across all protocols.

### How to Choose

1. Measure actual offset, jitter, and uncertainty across nodes/regions.
2. Identify clock sources and their trust levels.
3. Identify which credential is being checked and the impact of accepting it early/late.
4. Determine replay windows, lifetimes, and latency requirements.
5. Select the smallest tolerance that satisfies normal operations.
6. Set alerts when offset approaches tolerance.
7. Test with fast clocks, slow clocks, forward jumps, backward jumps, and time source outages.
8. Review after infrastructure or library changes.

### Indicative Guidance, Not Default Values

| Mechanism | Considerations |
|---|---|
| JWT `exp`/`nbf` | Small leeway relative to token lifetime; clarify which claims the library applies it to |
| TOTP | Allow only a limited number of adjacent steps; prioritize fixing device clocks |
| Kerberos | Follow realm/implementation maximum skew and keep replay cache active |
| Signed requests | Align with protocol freshness window, nonces, and idempotency |
| Certificates | Synchronize hosts; enforce `notBefore`/expiry per PKI without skipping validation |
| Session timeout | Use monotonic clocks for durations; follow clock authority for shared timestamps |

Do not set large tolerances just to hide sync errors. If a node drifts beyond limits, fix the time service or remove the node from protected traffic.

## 16. Monitoring and Operations

Metrics to monitor:

- Each host's offset relative to its time source.
- Root dispersion/uncertainty or equivalent metrics provided by the time daemon.
- NTP/PTP source reachability and synchronization status.
- Clock step/slew events and time service configuration changes.
- Count of JWT rejections due to `nbf`/`exp`/`iat`.
- TOTP failure rate by region/device.
- TLS handshake failures due to certificate validity.
- Kerberos clock skew errors.
- Request signature rejections due to timestamp/freshness.
- Time discrepancy between issuers and resource servers.

### Failure Analysis

When multiple requests fail with time errors:

1. Compare UTC time and offsets across involved nodes.
2. Identify which node issued the credential and which node verified it.
3. Check time sources, reachability, NTP logs, and clock steps.
4. Compare credential timestamps against verification time per node.
5. Inspect leeway/windows configured in each service.
6. Remove excessively drifted nodes from traffic if necessary.
7. Restore synchronization, verify with test requests, and monitor error rates.

Do not ask users to reset passwords or re-enroll MFA before determining whether failures stem from credentials or clocks.

## 17. Testing Clock Skew

Test in isolated environments or test harnesses capable of simulating clocks. Never alter production clocks to test.

| Case | Expected Result |
|---|---|
| Issuer and verifier synchronized | Valid tokens are accepted |
| Verifier fast within tolerance | Tokens are handled per defined leeway |
| Verifier slow within tolerance | Token expiry is handled per defined leeway |
| Offset exceeds tolerance | Credential is rejected with metric/reason code |
| Token before `nbf` | Rejected |
| Token past `exp` | Rejected per clock policy |
| `iat` far in the future | Rejected if profile validates issued-at plausibility |
| Certificate before `notBefore` | TLS validation rejects |
| Certificate past `notAfter` | TLS validation rejects |
| TOTP off by one step | Outcome follows configured small window |
| TOTP off by many steps | Rejected with prompt to fix device clock |
| TOTP code reused | Replay protection rejects if policy requires |
| Kerberos authenticator skew exceeds limit | KDC/service rejects; replay cache remains active |
| Signed request stale timestamp | Rejected |
| Signed request reused nonce | Rejected or handled idempotently per policy |
| Wall clock jumps backward | Timeouts do not reverse; alerts are emitted |
| Wall clock jumps forward | Credentials/sessions are not unintentionally extended |
| VM suspend then resume | Resynchronizes and handles sessions/tokens per policy |
| NTP source unavailable | Alert; node follows degraded policy without widening tolerance |
| Two NTP sources disagree | Outlier detected without silently picking the wrong source |
| Differing leap smear | Observed discrepancy remains within designed bounds |
| Multiple nodes receive same nonce | Only one request claims it if nonce must be single-use |
| Audit events from skewed nodes | Node/event IDs present to investigate causal order |

### Exercises

1. An issuer issues a JWT with a 5-minute lifetime and a verifier runs 30 seconds fast. Explain when the token may be rejected early.
2. A verifier runs 60 seconds slow. Analyze the risk when a token has expired per the issuer yet the verifier still accepts it.
3. Design a small TOTP window and explain the trade-off between usability and replay exposure.
4. Simulate two nodes simultaneously receiving a signed request with the same nonce; explain why the replay cache must be atomic.
5. Propose a dashboard showing offsets, synchronization status, and authentication failures by region.

## 18. Clock Design Checklist for Authentication

- [ ] Distinguish wall clocks and monotonic clocks.
- [ ] Use UTC for protocol timestamps; never use local timezones to verify credentials.
- [ ] Every authentication/resource server node has a managed time source.
- [ ] NTP/PTP is configured and monitored; time sources have trust controls.
- [ ] Multiple independent sources or outlier detection mechanisms exist where appropriate.
- [ ] Use NTS or equivalent protections when supported by the platform.
- [ ] Measure offset, jitter, and uncertainty rather than just looking at displayed time.
- [ ] JWT checks `exp`/`nbf` and time claims per profile.
- [ ] Leeway is small, consistent, and grounded in measured metrics.
- [ ] Certificate validity is never bypassed to fix clock issues.
- [ ] TOTP windows are bounded with rate limiting and replay protection.
- [ ] Kerberos maximum skew and replay caches follow policy.
- [ ] Signed requests have appropriate freshness, nonces, and idempotency.
- [ ] Session durations use monotonic clocks when measuring elapsed time.
- [ ] Clock rollbacks/jumps trigger alerts and never automatically widen tolerance.
- [ ] Async jobs and cache expiries have documented time semantics.
- [ ] Audits log UTC, node IDs, and event/correlation IDs; do not rely solely on timestamps for ordering.
- [ ] Test fast/slow clocks, steps, suspend/resume, source outages, and leap handling.
- [ ] Maintain procedures to drain excessively drifted nodes from traffic and restore sync.

## Key Takeaways

Clock skew is time discrepancy between components and can cause tokens, certificates, TOTP, Kerberos, sessions, or signed requests to be wrongly rejected or accepted for too long. Use UTC wall clocks for credential timestamps; use monotonic clocks for durations. Synchronize with managed time sources, monitor offsets, and never treat timezones as a fix.

Clock tolerances must be small, consistent, and evidence-based. JWTs still need signature verification; TOTP and signed requests still need replay limits; certificate validity must never be skipped. When time is untrustworthy, investigate and restore the time service rather than widening credential acceptance windows.
