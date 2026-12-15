# Alert: Rising Signature Failures

> **Chapter:** Observability  
> **Scope:** Observing and alerting on access token signature verification in authentication, authorization, and OAuth 2.0/OIDC systems.

## Learning Objectives

After this lesson, you will be able to:

1. Identify precisely which events count as JWT signature verification failures and distinguish them from other token errors.
2. Design metrics, logs, and dashboards to detect abnormal increases in signature failure rates.
3. Write Prometheus alerts combining both failure ratio and absolute error count, with noise-suppression conditions.
4. Analyze root causes ranging from token forgery attacks to issuer/JWKS misconfiguration, key rotation, and integration bugs.
5. Build an incident response workflow that preserves cryptographic checks and never leaks tokens or sensitive data.

## 1. What Does an Alert on Rising Signature Failures Indicate?

A JWS-formatted JWT has a header, payload, and signature. The resource server verifies the signature using a configured trusted public key or verification key. A valid signature detects tampering with the payload/header and confirms the token was signed by the holder of the corresponding key.

A **signature failure** occurs when the cryptographic signature verification step fails: the signature is invalid for the signed data and the verification key being used. For example:

- An attacker modifies `sub`, `scope`, or `tenant_id` in the payload and replays an old token.
- A client sends a self-crafted JWT or one signed with an untrusted private key.
- The resource server uses the wrong public key due to misconfiguration or faulty JWKS distribution.
- Tokens are signed with a new key while the JWKS cache still holds the old key set.
- Intermediaries alter the token, or the signing and verification systems disagree on algorithm/key.

An alert on “rising signature failures” indicates that the count or ratio of failed signature verifications has crossed the observation threshold. It is a **signal requiring investigation**, not sufficient proof of an active attack. Key rotation, misconfigured deployments, or buggy clients can produce the exact same symptom.

### Distinguishing Signature Failures from Other Authentication Errors

Do not lump every rejected token into signature failure metrics. Each step has distinct causes:

| Error Group | Example | Count as Signature Failure? |
| --- | --- | --- |
| Invalid signature | Modified payload/header, signature does not match key | Yes |
| Key not found | `kid` missing from trusted JWKS | Do not count automatically; record as unknown key |
| JWKS fetch failure | Timeout, DNS/TLS, or HTTP error fetching keys | No; this is a key dependency failure |
| Issuer mismatch | `iss` does not match configured issuer | No; this is a claim validation failure |
| Audience mismatch | `aud` is not intended for the API | No |
| Expired/not-yet-valid token | Invalid `exp` or `nbf` | No |
| Malformed token | Missing segments, unparseable JSON/JOSE | No |
| Missing scope/permission | Valid token lacking sufficient permissions | No; usually an authorization failure |

For example, a token with the right `iss` whose signature fails against the trusted public key is a signature failure. A token with a valid signature but wrong `iss` is an issuer validation failure. Both cases need separate metrics and runbooks.

If a JWT library throws a generic exception, do not classify every `JwtException` as a signature failure. Classify by the failing stage or specific decoder cause; if unclassifiable, record `verification_error` to avoid skewing counts.

### Processing Pipeline to Observe

~~~mermaid
flowchart TD
    A["Request with Bearer token"] --> B["Parse JOSE header"]
    B -->|Malformed| M["Token format failure"]
    B --> C["Find key in trusted JWKS set"]
    C -->|Missing kid| K["Unknown signing key"]
    C -->|JWKS error| J["JWKS dependency failure"]
    C -->|Key found| D["Verify signature"]
    D -->|Mismatch| S["Signature failure"]
    D -->|Valid| E["Check iss, aud, exp, nbf"]
    E -->|Invalid claim| V["Claim validation failure"]
    E -->|Valid| F["Check scope and permissions"]
    F -->|Insufficient| P["Authorization failure"]
    F -->|Allowed| G["Execute business logic"]
~~~

This diagram shows independent observation groups. Exact internal ordering may vary by library and configuration; what matters is that metrics accurately reflect the stage that actually failed.

## 2. Designing Metrics for Signature Verification

Metrics must answer four questions:

- How many signature verification attempts occurred?
- How many succeeded and how many failed?
- In which service or for which issuer is the failure rate rising?
- Does the change coincide with JWKS errors, a new deployment, or impact on legitimate requests?

A counter can be defined as:

~~~text
token_signature_verifications_total{
  service="orders-api",
  environment="production",
  issuer_id="corporate-idp",
  outcome="failure"
} 27
~~~

Suggested labels:

| Label | Purpose | Rule |
| --- | --- | --- |
| `service` | Resource server verifying the token | Use canonical service name |
| `environment` | Runtime environment | E.g., `production`, `staging` |
| `issuer_id` | Issuer ID from approved configuration | Use stable ID; never raw URL from token |
| `outcome` | `success` or `failure` | Small, fixed value set |
| `reason` | Normalized cause group | E.g., `invalid_signature`; add only if root-cause breakdown is needed |

Increment the counter once per actual signature verification attempt. Do not increment this counter when a token is malformed, no key is found, or `iss`/`aud` validation fails. You may maintain a separate `token_verification_failures_total{stage,reason}` counter covering the entire pipeline.

**Avoid unbounded cardinality.** Never use `sub`, `jti`, tokens, arbitrary tenant IDs, IP addresses, full request URLs, or client-supplied `iss` values as metric labels. Those values can generate millions of time series, exhausting Prometheus memory and slowing alert queries. When investigation is required, record filtered metadata in access-controlled logs.

`kid` should also be recorded in sampled logs/debug events when needed rather than becoming a default metric label. In systems with a tightly managed, small key ID set, a dedicated metric may be considered, but monitor cardinality before deploying.

### Supporting Metrics

| Metric | Meaning |
| --- | --- |
| `token_signature_verifications_total` | Signature verification attempts split by success/failure |
| `token_verification_failures_total` | Verification failures by stage and normalized reason |
| `jwks_fetch_total` | JWKS fetch successes/failures |
| `jwks_fetch_duration_seconds` | JWKS retrieval latency |
| `jwks_cache_entries` | Current cached key count, if exposed by library |
| `http_server_requests_total` | API traffic volume and status codes |
| `authentication_requests_total` | Total requests entering authentication, for comparison with signature verifications |

Exact metrics depend on library instrumentation capabilities. Document names and semantics clearly in an internal telemetry contract so dashboards remain comparable across services.

## 3. Computing Failure Rates and Setting Alert Thresholds

Absolute failure counts and failure ratios answer two different questions:

- **Absolute error count** catches major bursts even when high traffic keeps the percentage small.
- **Failure ratio** detects degradation in verification quality relative to total verifications, even as traffic fluctuates.

Basic formula:

~~~text
failure ratio = signature verification failures / all signature verification attempts
~~~

The ratio must use the same counter set, the same `service`/`environment`/`issuer` grouping, and the same time window. Do not divide by total HTTP requests if many endpoints do not use bearer tokens; that denominator skews the ratio.

### PromQL Examples

Assume `token_signature_verifications_total` increments for both `success` and `failure` outcomes:

~~~promql
sum by (service, environment, issuer_id) (
  rate(token_signature_verifications_total{outcome="failure"}[5m])
)
/
clamp_min(
  sum by (service, environment, issuer_id) (
    rate(token_signature_verifications_total[5m])
  ),
  1e-9
)
~~~

This query gives the signature failure ratio by service, environment, and issuer over a 5-minute window. `clamp_min` avoids division by zero; it does not replace a minimum-traffic condition.

To check absolute failure count in the same window:

~~~promql
sum by (service, environment, issuer_id) (
  increase(token_signature_verifications_total{outcome="failure"}[5m])
)
~~~

Both conditions can be combined to prevent paging over a handful of stray invalid tokens during very low traffic.

### Example Prometheus Alert Rules

The thresholds below are **illustrative starting values for tuning**. Each system must measure baselines, traffic, sensitivity, and user impact before applying rules to production.

~~~yaml
groups:
  - name: token-signature-alerts
    rules:
      - alert: JwtSignatureFailureRatioHigh
        expr: |
          (
            sum by (service, environment, issuer_id) (
              rate(token_signature_verifications_total{outcome="failure"}[5m])
            )
            /
            clamp_min(
              sum by (service, environment, issuer_id) (
                rate(token_signature_verifications_total[5m])
              ),
              1e-9
            )
          ) > 0.02
          and on (service, environment, issuer_id)
          sum by (service, environment, issuer_id) (
            increase(token_signature_verifications_total[5m])
          ) > 100
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "JWT signature failure ratio increased"
          description: "Signature verification failure ratio exceeded 2% for at least 5 minutes."

      - alert: JwtSignatureFailureBurst
        expr: |
          sum by (service, environment, issuer_id) (
            increase(token_signature_verifications_total{outcome="failure"}[5m])
          ) >= 20
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "JWT signature failures occurring in bursts"
          description: "At least 20 signature verification failures occurred within a 5-minute window."
~~~

The first rule fires when the ratio exceeds 2% with more than 100 verifications in 5 minutes. The second catches bursts of at least 20 failures in 5 minutes. These are complementary signals; do not treat these numbers as universal defaults for every system.

When tuning:

1. Collect baselines across peak/off-peak hours, services, and issuers over a representative period.
2. Choose thresholds based on normal error rates, tolerance, and the impact of a failed authentication.
3. Use `for` to filter brief spikes, without making the window so long that spreading attacks or outages are missed.
4. Assign distinct severities for early warnings versus widespread login/API impact.
5. Test rules with simulated data: low traffic, high traffic, brief bursts, sustained errors, and counter resets after restarts.

For low-traffic services, the “more than 100 verifications” condition may prevent the ratio alert from ever firing. In that case, rely on an absolute error count threshold or evaluate over a longer window. For high-traffic services, even a small percentage can represent a large absolute error impact.

### Dynamic Baselines and Change-Based Alerting

Static thresholds are easy to operate but may poorly fit cyclic traffic. Large systems can supplement them with comparisons against the same hour on previous days or anomaly detection models. Whatever method you choose, maintain a minimum volume floor to avoid alerting on statistical noise at low traffic.

Never create separate alerts per `sub`, tenant, or arbitrary client ID. Group by configured service, environment, and issuer ID. If a single issuer breaks across all resource servers, alerts can be correlated in dashboards or incident management tools.

## 4. Structured Verification Failure Logging

Metrics reveal trends; logs help investigate individual failures. A log event should include minimum fields such as:

~~~json
{
  "timestamp": "2026-11-23T10:15:30Z",
  "level": "WARN",
  "event": "token_signature_verification_failed",
  "service": "orders-api",
  "environment": "production",
  "issuer_id": "corporate-idp",
  "failure_class": "invalid_signature",
  "key_id_present": true,
  "request_id": "req-7f31",
  "route": "/api/orders/{orderId}",
  "http_status": 401
}
~~~

This log is illustrative; real fields must follow your system's log schema. You may include application version, deployment zone, cache state, or JWKS fetch status when needed to determine blast radius.

**Never log**:

- `Authorization` headers or Bearer token strings.
- Full JWTs, refresh tokens, session cookies, or secrets.
- Full payloads/claims containing personal data, tenants, or internal details.
- Private keys, secret JWK material, or credentials for the JWKS endpoint.

When correlating logs, use random system-generated request IDs/trace IDs. Never use token `jti` or `sub` as a default correlation ID. IP addresses may be needed for security investigations, but must be handled under data policies, access controls, retention limits, and applicable regulations.

During large bursts, logging every single failure can overload pipelines and inflate costs. You can apply controlled sampling or enable full logging briefly once an incident is confirmed; counters must continue counting every failure so alerts do not depend on sampling. Never sample away critical events such as key or issuer configuration changes.

## 5. Dashboards for Scoping Incidents

A useful dashboard should display trends alongside dependency signals:

| Panel | Question to Answer |
| --- | --- |
| Signature attempts | Is verification volume rising or dropping abnormally? |
| Signature failure count | What is the absolute number of failures? |
| Signature failure ratio | How does the error rate behave relative to traffic changes? |
| Failure class breakdown | Are failures truly invalid signature, unknown key, or JWKS unavailable? |
| Per service / issuer | Is only one service/issuer affected or the whole system? |
| JWKS fetch errors/latency | Can resource servers retrieve new keys? |
| 401/403 rate | Are verification errors increasing rejected requests? |
| Login/API success rate | Are legitimate users being impacted? |
| Deployment / key rotation markers | Do errors coincide with deployments or key rotations? |

Place alerts, deployments, configuration changes, and key rotation events on the same timeline. This helps distinguish malicious traffic spikes from errors triggered by changing a JWKS URI or public key.

Dashboards must never display raw tokens. Filters should be limited to environment, service, issuer ID, and normalized failure class.

## 6. Root-Cause Analysis When the Alert Fires

Start with scope, timing, and error category. Do not assume every signature failure is an attack.

### 6.1. Check Blast Radius

- Identify which service, environment, and issuer ID triggered the alert.
- Compare verification volume, failure ratio, 401 rate, and successful request rate.
- Check whether errors appear simultaneously across multiple instances, zones, or services sharing the same issuer.
- Correlate onset time with deployments, configuration changes, network changes, cache/JWKS updates, and key rotation schedules.
- Inspect logs by request ID and failure class; never pull tokens out of logs to decode manually.

If only one instance fails after a rollout, check local configuration or cache state. If multiple services sharing an issuer fail simultaneously, inspect key changes, the JWKS endpoint, or the issuer provider.

### 6.2. Inspect JWKS and Key Rotation

A common scenario:

1. The authorization server begins signing with a new key.
2. Resource servers still hold the old JWKS in cache or fail to fetch the updated JWKS.
3. New tokens carry valid signatures under the new key, yet resource servers lack the corresponding public key.
4. If the library classifies this as an unknown key, `unknown_key` increases; if the wrong key is selected and verification fails, `invalid_signature` may rise.

Verify:

- Is the JWKS endpoint reachable with valid TLS and returning the correct key set?
- Was the new key published before signing began?
- Are cache TTL, `refresh-on-unknown-kid`, and retry mechanisms configured properly?
- Do all instances receive the same configuration and key set?
- Is the old key retained during an overlap period long enough for still-valid tokens?

Never flush the entire cache or force a refresh on every unknown `kid` without bounds. Doing so can create a request storm against the issuer. Enforce rate-limited refreshes, sensible caching, and backoff.

### 6.3. Check Configuration and Library Changes

Changes that can elevate signature failures:

- Resource server pointing to the wrong JWKS URI or using a public key from another environment.
- Issuer A and Issuer B assigned swapped key sets.
- Mismatched signing/verification algorithms or altered allowed-algorithm configuration.
- Proxies, gateways, or middleware modifying tokens before they reach the decoder.
- Library upgrades altering key selection, JOSE header parsing, or JWK handling.

Inspect deployed configuration and artifact versions; compare a healthy instance with a failing one. Never relax signature verification as a quick fix.

### 6.4. Indicators Potentially Linked to Attacks

Signals warranting deeper investigation:

- Sudden surge in invalid signatures not aligned with deployments or key rotations.
- Multiple clients or network sources sending structurally similar tokens with invalid signatures.
- Attempts to tamper with payload claims such as `scope`, `role`, or `tenant`.
- Elevated invalid-token attempts targeting sensitive endpoints or a specific API.
- Failures accompanied by probing, credential stuffing, or endpoint abuse.

Signature failures alone do not identify the attacker. Correlate with rate limits, WAFs, audit logs, and network telemetry under controlled access permissions. Never label a specific user an attacker solely because of a failed token.

### 6.5. Do Not Confuse Clock Skew with Signature Errors

Clock skew normally causes tokens to be rejected due to `exp`, `nbf`, or time policies; it does not directly invalidate cryptographic signatures if bytes and keys are unchanged. If signature failure alerts fire, do not adjust clock skew as a first response. Check the exact failure class and separate timestamp validation metrics.

## 7. Incident Response Workflow

A concise runbook keeps operational responses consistent:

1. **Confirm the alert:** check raw metrics, time window, failure count, ratio, and minimum-traffic conditions.
2. **Assess impact:** determine whether legitimate requests are being rejected, affected services/issuers, and impact on logins and critical APIs.
3. **Classify root cause:** invalid signature, unknown key, JWKS unavailable, misconfiguration, or suspicious activity.
4. **Correlate changes:** inspect deployments, key rotations, JWKS, issuer configs, gateways, and library versions.
5. **Controlled mitigation:** restore verified configuration/keys or fix JWKS/caching; apply rate limits to abusive sources when justified.
6. **Verify recovery:** monitor failure ratio, success rate, 401s, JWKS fetches, and legitimate traffic over at least one representative traffic cycle.
7. **Postmortem documentation:** root cause, impact duration, detection method, remediation actions, and alert/runbook improvements.

### Actions Never to Use as "Firefighting"

- Bypassing signature verification or accepting unsigned tokens.
- Accepting any issuer or fetching JWKS from arbitrary token-supplied URLs.
- Downgrading to weaker algorithms just to make tokens pass the decoder.
- Disabling authentication across an entire API without an approved compensating control.
- Logging full tokens or pasting tokens into chat/tickets for debugging.

If private signing key compromise is suspected, treat it as a key-compromise incident: coordinate with the authorization server owner to stop signing with the affected key, publish replacement keys, remove the compromised key from trusted sets per plan, assess issued tokens/sessions, and execute appropriate revocations. Remove a key only after assessing impact on valid tokens and completing transition steps; hasty removal can log out all users.

## 8. Scenario Example: Failures Rising After Key Rotation

**Context:** Orders API normally has a failure ratio under 0.1%. After 10:00, the `invalid-signature` metric jumps to 8%, accompanied by rising 401s. Failures occur across all production instances and only for issuer `corporate-idp`.

**Investigation:**

- Dashboards show `unknown-key` spiked right before `invalid-signature`.
- The JWKS endpoint is reachable, but caches on several instances have not refreshed.
- The authorization server began signing with a new key ID earlier than scheduled.
- Some instances had not received the updated JWKS config or refreshes were throttled by cache policy.

**Remediation:**

1. Verify the new public key via a trusted configuration channel.
2. Publish/synchronize JWKS and confirm all instances can fetch the new key.
3. Trigger rate-limited refreshes, avoiding simultaneous cache flushes that cause load spikes.
4. Keep the old key active during an overlap window matching access token TTL and issuer policy.
5. Confirm both newly signed tokens and valid older tokens signed by the previous key are handled per plan.
6. Monitor signature failures, `unknown-key`, JWKS fetches, and valid request rates returning to baseline.

**Lesson:** Key rotation schedules must be coordinated between issuers and resource servers; publish new keys before signing with them, maintain overlap, monitor caches, and test rollouts.

## 9. Testing Metrics and Alerts

Do not validate PromQL expressions merely by reading them. Create simulated fixtures or instrumentation tests to verify metrics and alerts reflect exact semantics.

| Test Case | Simulated Condition | Expected Result |
| --- | --- | --- |
| OBS-SIG-01 | Valid token, valid signature | `success` counter increments |
| OBS-SIG-02 | Payload altered after signing | `invalid_signature` counter increments |
| OBS-SIG-03 | Wrong issuer claim with valid signature | Claim validation increments; signature failure does not increment |
| OBS-SIG-04 | `kid` missing in JWKS | `unknown-key` increments separately |
| OBS-SIG-05 | JWKS endpoint times out | JWKS dependency failure increments |
| OBS-SIG-06 | Expired token | Timestamp validation failure increments |
| OBS-SIG-07 | Signature failure burst above threshold | Burst alert fires |
| OBS-SIG-08 | Failure ratio above threshold with sufficient traffic | Ratio alert fires |
| OBS-SIG-09 | Stray errors during very low traffic | Ratio alert does not fire due to insufficient traffic |
| OBS-SIG-10 | Counter reset after restart | `rate`/`increase` handle reset accurately |
| OBS-SIG-11 | Log sampling enabled | Counters still record every attempt; logs contain no tokens |
| OBS-SIG-12 | Arbitrary issuer/subject values injected | No unbounded metric label cardinality created |

Also test alert resolution after failure rates return to normal. Verify alert notifications include service, environment, issuer ID, failure ratio, error count, dashboard link, and runbook link—without attaching tokens or sensitive claims.

## 10. Practice Exercise

**Scenario:** Over 5 minutes, Orders API records 300 signature verifications; 45 fail. During the same period, 10 tokens have the wrong `iss` and 8 tokens are expired. The JWKS endpoint remains healthy.

1. Compute the signature failure ratio if those 45 events are signature verification failures.
2. Why should the 10 issuer mismatches and 8 expired tokens not be added to the signature failure numerator?
3. Propose two additional metrics to separate key issues from claim validation errors.
4. If failures began immediately after key rotation, which facts would you check first?
5. Name three safe log fields that aid investigation and three pieces of data that must never be logged.

**Suggested Answers:**

1. `45 / 300 = 15%`.
2. They failed during claim/timestamp checks after the signature had already been verified; folding them in corrupts alert semantics.
3. Track `unknown-key`/JWKS fetch failures and issuer/timestamp validation failures separately.
4. Check JWKS publication timing, new key ID, per-instance caching/refreshing, overlap between old and new keys, and when the issuer began signing with the new key.
5. Logs may include `service`, configured `issuer_id`, `failure_class`, and `request_id`; never log `Authorization` headers, JWTs/refresh tokens, or secrets/private keys.

## Key Takeaways

- Signature failures are cryptographic signature verification errors; keep them separate from issuer, audience, expiration, format, unknown key, and permission errors.
- Track both absolute error counts and error ratios, always using signature verification attempts in the same scope as the denominator.
- Use low-cardinality metric labels; never put tokens, subjects, arbitrary tenants, or client-controlled claims into labels.
- Combine metrics, structured logs, dashboards, deployment markers, and JWKS telemetry to find root causes.
- Key rotations require overlap and JWKS/cache synchronization; never relax signature verification to silence an alert.
- Runbooks must confirm impact, classify failures, remediate under control, and verify recovery.

### References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
