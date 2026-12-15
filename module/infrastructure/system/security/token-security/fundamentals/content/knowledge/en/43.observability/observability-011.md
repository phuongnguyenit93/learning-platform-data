# Alert: Token Theft Indicators

Token theft rarely manifests as an obvious authentication error. An attacker can call APIs using a stolen valid access token because its signature, expiration, and issuer remain intact. Systems must observe how tokens are used, detect abnormal signals, correlate events between the Authorization Server and Resource Servers, and alert according to risk severity.

This lesson belongs to the **Observability** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its goal is to build telemetry capable of detecting token theft and replay—especially for JWTs, opaque access tokens, and refresh tokens in OAuth 2.0/OIDC—while protecting secrets and user data across logs, metrics, and traces.

## 1. Why Detect Token Theft?

Bearer access tokens allow whoever possesses the token to use it within its granted scope. If a token leaks via logs, browser storage, a compromised device, a proxy, or malware, an attacker can replay the token to APIs until it expires, is revoked, or is blocked by an additional binding mechanism.

Common scenarios include:

- An attacker extracts an access token from a device or browser memory and calls APIs from a different network.
- A refresh token is stolen and used to obtain new access tokens.
- A single token is replayed concurrently from multiple locations or devices.
- A revoked token continues to be accepted by a Resource Server due to caching or slow state synchronization.
- A client/service that normally calls a narrow set of APIs suddenly accesses unusual endpoints or data scopes.

**No single indicator alone always proves a token was stolen.** IP address changes can happen due to mobile networks, VPNs, NAT, or roaming; user-agents change after browser updates; a user may work from multiple devices. Systems should combine multiple signals, behavioral baselines, action sensitivity, and additional verification before locking accounts or terminating sessions.

## 2. Distinguishing Events, Indicators, and Conclusions

| Concept | Meaning | Example |
| --- | --- | --- |
| Security event | An event that occurred and was recorded | Access token used at `orders-api` |
| Indicator | A signal potentially linked to an attack | Same token appears from two distant geographic regions within a short window |
| Correlation | Combining multiple events by principal/token/client/time | Refresh token reuse paired with new access token used from an unfamiliar ASN |
| Alert | Notification requiring human or automated action | Suspected compromise of a refresh token family |
| Incident | An event investigated and confirmed per procedure | Credential exposed and used without authorization |

Alerts should express confidence level: **suspected**, **high risk**, or **confirmed**. Do not label an anomaly “token stolen” without evidence. Accurate naming helps operations teams avoid overreacting to legitimate behavioral shifts.

## 3. Indicators of Token Theft and Replay

### 3.1. Single Token Used from Incompatible Locations

If the same token fingerprint appears in two distant geographic regions within a physically implausible travel window, it is a notable signal. For example, a token used in Vietnam and minutes later used in another country.

To reduce false positives:

- Compare time, distance, ASN, and network type rather than relying solely on country codes.
- Account for corporate VPNs, Secure Web Gateways, mobile carrier NAT, and centralized proxies.
- Check whether the same token is used concurrently versus sequentially after a network transition.
- Combine with device context, client ID, DPoP/mTLS binding, and the action performed.

### 3.2. Concurrent Usage or Sudden Spikes

A token typically exhibits a relatively steady usage cadence. Abnormal signs include:

- Concurrent request count surging sharply above the principal's or client's baseline.
- A token appearing across multiple distinct devices or user-agents within a short window.
- API call rates jumping abruptly, especially on export, download, or sensitive data endpoints.
- The same token being used across multiple tenants or resource groups outside normal patterns.

Traffic bursts can stem from retries, batch jobs, or client bugs. Cross-check request IDs, retry patterns, client identity, and deployment schedules before drawing conclusions.

### 3.3. Refresh Token Reuse After Rotation

With refresh token rotation, the Authorization Server issues a new refresh token and invalidates the old one after each successful use. If an old token is resent after rotation, it is a strong indicator that the token may have been copied or that the client has a storage/synchronization bug.

When reuse is detected:

1. Record the refresh token family, client ID, subject, timestamp, and verification result.
2. Evaluate rotation policy and grace periods (if supported) to distinguish legitimate retries from replay.
3. Apply Authorization Server policy, typically revoking the affected token family and requiring re-authentication.
4. Emit a high-priority alert if reuse coincides with an unusual IP/ASN/device or usage of a newly minted access token.

Never log raw refresh tokens. Reuse detection must rely on token family state or an HMAC-protected fingerprint, never on storing bearer credentials in plaintext.

### 3.4. Token Continues Working After Revocation

An access token successfully used after its revocation timestamp can indicate:

- A Resource Server has not checked revocation status or received the update.
- Introspection or authorization caching is held too long.
- Clock skew exists between components.
- A stolen token is being used before revocation takes effect.
- An API or gateway is bypassing shared verification middleware.

This is both a security signal and an architectural defect signal. Compare revocation timestamp, propagation delay, cache TTL, and verification logs across each Resource Server.

### 3.5. Anomalies in Scope, Audience, or Token Type

Requests rejected for wrong audience, wrong token type, invalid scope, or untrusted issuer can signal client misconfiguration, token confusion, or probing. If a client that normally uses only `orders:read` repeatedly attempts administrative scopes or sends ID tokens/refresh tokens to a Resource Server, alert based on frequency and origin.

Token validation failures do not automatically prove token theft. However, combined with probing across multiple endpoints, tenants, or subjects, risk increases.

### 3.6. Proof-of-Possession Mismatches

With DPoP or certificate-bound access tokens, APIs can verify the proof or certificate bound to the token. Notable events include:

- mTLS certificate thumbprint does not match the confirmation claim in the token.
- DPoP proof is signed by a different key than the one bound to the access token.
- DPoP proof is replayed, has an invalid nonce, or mismatches HTTP method/URI per policy.
- A single token is presented from multiple distinct keys within a short interval.

These errors can be caused by client bugs or clock/nonce synchronization issues. Nevertheless, if repeated across sources or paired with suspicious activity, raise a high-priority alert.

## 4. Designing Token Security Events

Accurate correlation requires components to emit events with a consistent schema. An event may contain:

| Field | Purpose | Notes |
| --- | --- | --- |
| `event_time` | Event timestamp in UTC | Synchronize clocks across services |
| `event_name` | Event type | E.g., `token.accepted`, `token.rejected`, `refresh.reuse_detected` |
| `service.name` | Emitting service | Stable service name |
| `issuer_id` | Verified issuer | Use configured identifier; avoid trusting arbitrary issuers from invalid tokens |
| `subject_ref` | Subject reference | Pseudonymize if direct user ID is not required |
| `client_id` | OAuth client or service client | Never log client secret |
| `token_fingerprint` | Links usages of the same token | HMAC fingerprint; never log raw token |
| `jti` | JWT identifier if present | Log only if issuer guarantees no sensitive data; enforce access controls |
| `audience` | Intended resource server | Normalized value |
| `scope_set` | Granted/requested permissions | Log only needed scopes; avoid sensitive claims |
| `auth_result` | Verification result | `accepted`, `rejected`, `revoked`, `introspection_error` |
| `reason_code` | Standardized reason | `expired`, `bad_audience`, `revoked`, `proof_mismatch` |
| `source_ip` / `asn` | Origin context | Protect as sensitive data; consider retention and masking |
| `device_ref` | Device reference | Avoid raw identifying device fingerprints if unnecessary |
| `request_id` | Links request between gateway and service | Never use token as request ID |
| `tenant_ref` | Authorized tenant | Log only policy-verified tenant |

Example event with secrets stripped:

~~~json
{
  "event_time": "2026-11-23T10:15:30Z",
  "event_name": "token.accepted",
  "service.name": "orders-api",
  "issuer_id": "primary-oidc",
  "subject_ref": "sub-hmac:4f8a...",
  "client_id": "web-client",
  "token_fingerprint": "hmac-v3:91bd...",
  "audience": ["orders-api"],
  "scope_set": ["orders:read"],
  "auth_result": "accepted",
  "source_ip": "203.0.113.24",
  "asn": 64500,
  "device_ref": "device-hmac:18c2...",
  "request_id": "req-7a92",
  "tenant_ref": "tenant-42"
}
~~~

IP addresses and ASNs in this example are illustrative data. In production, establish the trusted client IP at ingress/proxy and trust forwarding headers only when written by managed proxies. Never treat client-supplied `X-Forwarded-For` headers as proof of source IP.

## 5. Protecting Logs, Metrics, and Traces

**Never log raw access tokens, refresh tokens, ID tokens, authorization codes, client secrets, private keys, or full `Authorization` headers.** Tokens are typically bearer credentials; logs can be replicated across many systems, retained for long periods, and accessed by many readers.

To correlate events without storing tokens:

- Use HMAC-SHA-256 with a telemetry-dedicated key to generate a fingerprint stable within the needed correlation scope.
- Record `key_version` or a version prefix to support HMAC key rotation.
- Do not use plain SHA-256 by default if you want to avoid producing cross-system linkable fingerprints; HMAC restricts who can compute fingerprints.
- Enforce log access controls, encrypt data at rest, set retention aligned with investigative needs, and audit access.
- Mask or pseudonymize subjects, IPs, device identifiers, and tenant identifiers when raw values are unnecessary.

Metrics should use low-cardinality labels such as service, outcome, reason code, grant type, or normalized audience. Never put token fingerprints, user IDs, IPs, `jti`, request IDs, or device IDs into metric labels because unbounded cardinality can overload the metrics system.

Traces can emit span events like `token.validation` or `authorization.decision`, but never attach bearer tokens to span attributes, baggage, or exception messages. Trace IDs connect components within a single request; token fingerprints belong only in access-controlled security events when correlation is genuinely needed.

## 6. Establishing Baselines and Risk Scoring

Baselines describe normal behavior for a subject, client, or service over time. You can track:

- Successful requests per minute/hour and per API group.
- Typical ASNs/regions, accounting for VPNs and mobile networks.
- Typical device or user-agent counts.
- Refresh token frequency and usage timing.
- Scope of audiences, scopes, tenants, and business actions.
- Authentication error, authorization denial, and proof-of-possession failure rates.

Do not build a baseline from just the first few requests. Observe over a sufficiently long period, exclude deployment or incident windows, and update under controls so attackers cannot easily poison the baseline.

A simple risk-scoring model can accumulate points across indicators:

| Indicator | Illustrative Score | Rationale |
| --- | ---: | --- |
| Same token fingerprint in two regions impossible to travel between quickly | +40 | Strong replay signal |
| Old refresh token reused after rotation | +50 | Likely token family compromise |
| Proof-of-possession or certificate binding mismatch | +40 | Credential presented without bound key |
| New ASN/device compared to baseline | +10 | Weak signal, prone to false positives |
| Abnormal spike in API call rate | +15 | Possible automation or replay |
| Token used after revocation | +40 | Possible replay or propagation failure |

Scores are illustrative examples and must be calibrated against real data. A system might define tiers:

- **Low:** record and continue monitoring.
- **Medium:** increase monitoring, require additional verification or step-up authentication.
- **High:** revoke token family/session per policy, block risky requests, and open an incident.
- **Critical:** multiple compromise signals or unauthorized access to sensitive data; trigger full incident response.

Strong indicators such as refresh token reuse or binding mismatches can trigger protective actions immediately under policy without waiting for a cumulative score. Separate alerting thresholds from automated revocation thresholds to avoid false positives locking out large numbers of users.

## 7. Practical Alerting Rules

Rules should define explicit time windows, thresholds, target groupings, and exclusion conditions. For example:

| Alert | Suggested Condition | Priority |
| --- | --- | --- |
| `TOKEN_REPLAY_GEO` | Same fingerprint accepted from two distant regions in a short window with implausible travel speed and outside known corporate VPN egress | High |
| `REFRESH_TOKEN_REUSE` | Rotated/revoked refresh token reappears | High/Critical |
| `TOKEN_BINDING_MISMATCH` | DPoP key or certificate thumbprint does not match token binding | High |
| `REVOKED_TOKEN_ACCEPTED` | Resource Server accepts token after confirmed revocation time | High |
| `TOKEN_USAGE_SPIKE` | Request rate or distinct endpoint count deviates sharply from baseline | Medium |
| `UNUSUAL_SCOPE_PROBING` | Client repeatedly probes scopes/endpoints outside its granted profile | Medium |
| `AUTH_FAILURE_BURST` | Multiple token validation failures from one client/IP/ASN within a short window | Medium |

Illustrative correlation pseudocode:

~~~text
WINDOW = 5 minutes

for each token_fingerprint:
    events = accepted_requests(token_fingerprint, WINDOW)
    if distinct_trusted_regions(events) >= 2
       and geo_distance(events) is implausible_for_elapsed_time
       and not known_corporate_egress(events):
        emit_alert("TOKEN_REPLAY_GEO", severity="high")

for each refresh_token_family:
    if event == "refresh.reuse_detected":
        emit_alert("REFRESH_TOKEN_REUSE", severity="high")
        apply_refresh_family_policy(refresh_token_family)
~~~

This logic describes correlation semantics rather than a runnable query for a specific SIEM. When implementing, use event time rather than ingest time to handle late-arriving logs; normalize timezones; handle duplicates; deduplicate/suppress alert storms; and preserve evidence for investigation.

## 8. Token Security Observability Dashboards

Dashboards should help operations answer three questions: how are tokens being used, are there signs of abuse, and are verification/revocation controls working properly?

Useful panel groups:

1. **Token validation:** accepted/rejected counts by service, issuer, and reason code.
2. **Token lifecycle:** access token issuance, refresh success/failure, rotation, revocation, and reuse detections.
3. **Anomalies:** multi-region token fingerprints, new devices, new ASNs, request spikes, proof mismatches.
4. **Authorization:** scope denials, tenant mismatches, denied access to sensitive resources.
5. **Control health:** introspection latency/errors, JWKS refreshes, clock skew, revocation propagation delay, certificate/DPoP validation failures.
6. **Response:** alerts by severity, time to detect, time to revoke, and open incidents.

Example metrics:

~~~text
token_validation_total{service="orders-api",result="rejected",reason="expired"}
refresh_token_reuse_total{client_type="public"}
token_revocation_propagation_seconds{service="orders-api"}
token_binding_failure_total{method="mtls"}
token_introspection_duration_seconds{result="success"}
~~~

These metrics use only bounded-value labels. Never add tokens, subjects, IP addresses, or tenant IDs as labels. Restrict dashboard access because even pseudonymized metadata can expose access habits and relationships between accounts.

## 9. Response Workflow Upon Suspected Token Theft

When an alert fires, the response workflow must include verification and risk-proportional containment:

1. **Verify the signal:** inspect source events, request IDs, token fingerprint, subject/client references, timestamps, ASNs, devices, and exclusion rules.
2. **Assess blast radius:** identify affected tokens, token families, clients, subjects, tenants, APIs, and accessed data.
3. **Contain:** revoke the token or refresh token family per policy; block compromised requests or clients; require re-authentication/step-up where appropriate.
4. **Verify propagation:** confirm Resource Servers, gateways, and caches received the revocation state; verify no node still accepts the token.
5. **Preserve evidence:** retain security events, audit records, correlation IDs, and action timestamps; never copy raw tokens into tickets.
6. **Recover:** rotate exposed credentials or secrets, inspect affected devices/clients, and restore access after verifying safety.
7. **Learn from the incident:** identify where the token leaked, exposure duration, observability gaps, and improve policies/alerts.

Not every anomaly requires locking an account. For weak signals, increase monitoring or prompt step-up authentication. For refresh token reuse, high-confidence proof mismatches, or unauthorized sensitive data access, containment must act faster per agreed policy.

## 10. Testing Alerts Before Production Rollout

Alert rules must be tested with event fixtures or in an integration environment to confirm both detection and non-detection cases:

| Scenario | Expected Result |
| --- | --- |
| Same token used from two incompatible regions within minutes | Geo replay alert fires |
| User switches from Wi-Fi to mobile network nearby with no other signals | Do not fire high alert solely on IP change |
| Old refresh token reused after rotation | Refresh reuse alert fires and token family policy executes |
| Two legitimate retries within defined grace period | Do not label as compromise if policy confirms valid retry |
| DPoP key or mTLS certificate mismatches token binding | Binding mismatch alert fires |
| Revoked token still accepted by API due to expired cache policy | Revocation propagation/control failure alert fires |
| Client bursts due to registered batch job | Rule recognizes legitimate workload or lowers severity |
| Repeated scope probing from unfamiliar client | Unusual scope probing alert fires |
| Log pipeline receives `Authorization` header | Filter redacts before storage |
| Metric contains token fingerprint or user ID | Check must fail; labels must never hold high-cardinality data |

Run rules in observe-only mode before enabling automated broad lockouts or revocations. Measure precision, recall, false positives, detection latency, and user impact. After tuning, roll out incrementally by client/service group while keeping a rollback mechanism ready.

## 11. Implementation Checklist

- [ ] Resource Servers and Authorization Server emit consistent security events.
- [ ] Events include timestamp, service, subject/client reference, outcome, and reason code.
- [ ] HMAC token fingerprints are available for correlation only when genuinely required.
- [ ] Never log raw access tokens, refresh tokens, ID tokens, or `Authorization` headers.
- [ ] Metric labels have low cardinality; no tokens/users/IPs/request IDs.
- [ ] Refresh token reuse rules and token family handling policies are in place.
- [ ] Rules detect the same token across incompatible locations/devices.
- [ ] Rules cover DPoP/mTLS binding mismatches if proof-of-possession is used.
- [ ] Revocation propagation, introspection, and cache behavior are monitored.
- [ ] Baselines exist per client/service/subject and account for VPNs, NAT, and mobile networks.
- [ ] Alerts specify confidence level, severity, evidence, and owning responder.
- [ ] Playbooks cover verification, containment, revocation, propagation checks, and recovery.
- [ ] Tested against false positives, duplicate events, late logs, and alert storms.
- [ ] Retention, access controls, and auditing exist for observability data.

## 12. Composite Scenario

A user signs in from a laptop and receives an access token. Within minutes, the same token fingerprint is accepted at `orders-api` from a corporate office network in Vietnam and from an unfamiliar ASN in a distant region. Simultaneously, invoice export requests surge. The system also detects an old refresh token from the same token family being replayed after rotation.

A differing IP alone should not trigger a conclusion. Yet three signals combined—the same token across two incompatible regions, an invoice-export spike, and refresh token reuse—represent high risk. The system should fire an alert, inspect correlated events, revoke the token family per policy, verify revocation propagated to Resource Servers, and investigate what data was accessed.

**Key point:** observability cannot by itself prevent tokens from being stolen. It enables systems to detect abnormal usage signals, shorten time to detect, supply evidence, and trigger appropriate responses. Detection quality depends on safe events, reliable correlation, sound baselines, and tested response procedures.

## 13. Reference Standards

- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth 2.0 security recommendations, including refresh token protection and rotation reuse detection.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): binding proofs to client keys and proof replay detection.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens and mTLS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): token status metadata for Resource Servers.
- [OpenTelemetry Specification](https://opentelemetry.io/docs/specs/): telemetry model for metrics, traces, and logs.
