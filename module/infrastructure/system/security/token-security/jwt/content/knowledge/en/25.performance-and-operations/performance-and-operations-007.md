# Metrics for Signature Errors, Expiration, Audience Mismatch, and Key Not Found

## 1. Why Track JWT Verification Error Categories Separately?

A JSON Web Token (JWT) verification system must observe two dimensions: whether credentials satisfy security policy, and whether the service can reliably perform verification. Counting only total rejected requests makes it hard for operations teams to distinguish a wave of expired tokens from an outdated client, an audience misconfiguration, an unsynchronized signing-key rotation, or unusual key ID probing.

Four signal groups typically carry high operational value:

1. **Signature invalid:** signature fails verification against trusted keys and algorithms.
2. **Expired token:** current time exceeds token expiration per clock policy.
3. **Invalid audience:** token was not issued for the resource server receiving the request.
4. **Key not found:** no key matches the issuer, key ID, and token profile.

These groups can reflect client bugs, configuration changes, key distribution failures, token substitution, or attack activity. None proves an attack in isolation. Correlate rates, trends, origins, JWKS refresh outcomes, deployment state, and related signals.

Example:

~~~text
Normal JWT traffic grows
       |
       +--> Sudden Signature invalid spike
       |       |
       |       +--> Check key rotation, issuer, algorithm,
       |            token tampering, and verifier config
       |
       +--> Gradual Expired rise
       |       |
       |       +--> Check clients holding old tokens, TTL,
       |            clock skew, and refresh flows
       |
       +--> Invalid audience spike on one API
       |       |
       |       +--> Check resource/audience mapping,
       |            token exchange, and routing
       |
       +--> Key not found rising with many unknown kids
               |
               +--> Check unknown-kid storm, JWKS cache,
                    issuer binding, and refresh throttling
~~~

Observability aims to help operators pinpoint what is happening, who is affected, and where to inspect. It must never weaken validation merely to lower error counts.

Core principle:

> **Instrumentation must distinguish invalid credentials from unavailable verifiers or dependencies. When evidence is insufficient to verify a token, the system must still reject per policy.**

This article falls within general JSON Web Token (JWT), OAuth 2.0, and OpenID Connect security. Metrics, dashboards, and runbooks apply across any token verification platform, independent of programming language or framework.

## 2. Distinguishing Token Errors from Operational Errors

An unauthenticated request may be rejected because the token is bad, or because the system could not complete a mandatory verification step. Both share the same security outcome—denying access—but carry different operational meanings.

| Outcome Category | Examples | Interpretation |
| --- | --- | --- |
| Credential invalid | Signature invalid, expired, wrong issuer, wrong audience, wrong token type | Request carries a credential failing the token profile. |
| Key/trust evidence invalid | `kid` missing from trusted JWKS, wrong JWK type, unconfigured issuer | No valid key or trust record exists for verification. |
| Dependency unavailable | JWKS timeout, introspection error, replay store unreachable | Cannot complete a mandatory check. |
| Internal verifier failure | Crypto provider error, unexpected parser exception, missing config | Bug in verification component or operational config. |
| Authorization denied | Token valid, yet missing scope or lacking object permission | Authentication succeeded; authorization policy denied. |

Never lump all cases into a single `invalid_token` counter. For example, a JWKS endpoint timeout does not prove the user's token is bad; it indicates the verifier could not retrieve required key evidence. If a key was already verified and its cache remains within freshness/stale policy, verification can proceed offline. If no trusted key is available, the request must fail and record a key/trust dependency error.

### 2.1. Distinguishing Authentication from Authorization

An access token may pass verification while the request still fails because:

- Insufficient scope.
- Subject does not belong to the tenant.
- User does not own the resource.
- Action is disallowed.
- Account or membership is disabled.

These are not signature failures, expired tokens, or audience mismatches. Track authorization denials separately to avoid misinterpreting token issuer health.

### 2.2. Distinguishing Missing Credentials

Requests lacking an `Authorization` credential differ from requests presenting an invalid JWT. Track a separate metric such as `missing_credential` or `unauthenticated_request` when APIs require monitoring them. Never count missing-token requests as signature invalid.

## 3. Measurement Model: Attempt, Outcome, and Reason

Before naming metrics, establish a stable unit of measurement.

### 3.1. What Is a Validation Attempt?

A validation attempt is one execution of processing a credential at a verification point under a specific token profile and endpoint. One request may generate multiple attempts if both a Gateway and backend verify tokens; therefore, track which verifier emits each metric.

Define:

- Increment once whenever a verifier begins processing a token.
- Record exactly one terminal outcome per attempt.
- If multiple steps fail in an attempt, select one primary reason following pipeline order.
- Count retries or JWKS refreshes separately without inflating validation attempt counts.
- Track request-level outcomes separately if a request carries multiple credentials or spans multiple verifiers.

### 3.2. High-Level Outcomes

Use a finite outcome set:

| Outcome | Meaning |
| --- | --- |
| accepted | Token passed authentication validation. |
| rejected | Token or proof failed policy. |
| unavailable | Mandatory check could not complete due to dependency or verifier failure. |
| skipped | Endpoint does not require a token or carries no credential per contract. |

Never use exception messages or arbitrary strings as outcomes. Fixed values allow dashboards and alerts to remain comparable across releases.

### 3.3. Reason Codes

Reason codes identify the first step that terminated validation:

~~~text
MALFORMED_TOKEN
UNSUPPORTED_ALGORITHM
KEY_NOT_FOUND
JWKS_UNAVAILABLE
SIGNATURE_INVALID
INVALID_ISSUER
INVALID_AUDIENCE
INVALID_TOKEN_TYPE
MISSING_REQUIRED_CLAIM
INVALID_CLAIM
EXPIRED
NOT_YET_VALID
REPLAY_DETECTED
SENDER_BINDING_FAILED
REVOCATION_CHECK_UNAVAILABLE
INTERNAL_VALIDATOR_ERROR
~~~

This is an illustrative taxonomy. Tailor it to your token profile while keeping reason codes finite and explicitly defined.

### 3.4. Validation Order Shapes Classification

Suppose a payload has both the wrong audience and an invalid signature. If the verifier checks signatures first, the primary reason must be `SIGNATURE_INVALID`; audience validation never ran reliably.

Likewise, if a token carries a nonexistent `kid`, the verifier stops at `KEY_NOT_FOUND` before reaching signature, issuer, or audience checks. Metric reasons must reflect the step that actually terminated validation, never inferences from an unverified payload.

## 4. Core Metric Set

Metric names below are platform-neutral examples. Express them via Prometheus, OpenTelemetry Metrics, or other telemetry systems; consistency of semantics, labels, and units is what matters.

### 4.1. Total Validation Attempts

~~~text
jwt_validation_attempts_total{
  profile,
  outcome,
  reason,
  issuer_alias,
  resource_alias
}
~~~

This counter increments once per completed validation attempt. When `outcome` is `accepted`, `reason` can be `none` or `success` per a uniform schema. When `rejected`/`unavailable`, `reason` is one finite value from the taxonomy.

Never place raw issuer URIs, raw audiences, subjects, `jti`, or tokens in labels.

### 4.2. Signature Verification Results

~~~text
jwt_signature_verifications_total{
  profile,
  outcome,
  algorithm
}
~~~

This metric counts only attempts reaching the signature verification step. `outcome` can be `valid` or `invalid`; key-selection and algorithm errors should be measured separately.

`algorithm` should only take allowlisted values or bounded buckets like `allowed_rs256`, `allowed_es256`, `unsupported_algorithm`. Never use arbitrary `alg` strings from tokens as labels, as attackers can generate unbounded values.

### 4.3. Expired Tokens

~~~text
jwt_expired_tokens_total{
  profile,
  issuer_alias,
  resource_alias
}
~~~

Counts attempts rejected because `exp` elapsed per time policy. Never include exact `exp` values or token identities in labels.

Optionally add a histogram:

~~~text
jwt_expiration_lateness_seconds
~~~

This histogram measures how far past expiration a token was at receipt using fixed buckets. It distinguishes just-expired tokens (clock skew/slow client refresh) from tokens hours or days old. Collect only with clear operational need; never record raw timestamps.

### 4.4. Audience Mismatch

~~~text
jwt_invalid_audience_total{
  profile,
  issuer_alias,
  resource_alias
}
~~~

Counts tokens passing earlier checks that fail because the audience is not intended for the current resource. `resource_alias` must come from server configuration, never directly from token-supplied audiences.

### 4.5. Key Not Found

~~~text
jwt_key_lookup_total{
  issuer_alias,
  result,
  source
}
~~~

`result` may be `found`, `not_found`, `ambiguous`, `invalid_key`, or `unavailable`. `source` may be `trusted_cache` or `trusted_jwks`. Values must be normalized and finite.

Aggregate metric:

~~~text
jwt_key_not_found_total{
  issuer_alias,
  profile
}
~~~

Increment only after looking up in the issuer's key set and finding no matching key following allowed refresh procedures. If the JWKS endpoint times out, classify as `JWKS_UNAVAILABLE` rather than `KEY_NOT_FOUND`.

### 4.6. JWKS Refreshes and Caches

~~~text
jwt_jwks_refresh_total{
  issuer_alias,
  outcome
}

jwt_jwks_refresh_duration_seconds

jwt_jwks_cache_events_total{
  issuer_alias,
  result
}
~~~

Useful cache results:

- `hit_fresh`
- `hit_stale_allowed`
- `miss`
- `refresh_success`
- `refresh_failure`
- `refresh_rate_limited`
- `unknown_kid`

Never use `kid` as a default label. When investigating a specific key, use controlled logs/audits with bounded, secret-free values.

### 4.7. Verification Latency

~~~text
jwt_validation_duration_seconds{
  profile,
  stage
}
~~~

`stage` can be `parse`, `key_lookup`, `signature`, `claims`, `sender_proof`, or `total`. Use histograms with suitable buckets to measure p50/p95/p99.

Never use subject, `jti`, token, raw path, or arbitrary `kid` as labels.

## 5. Defining Ratios and Denominators

A dashboard is only meaningful when numerators and denominators are explicitly defined.

### 5.1. Reject Rate

\[
RejectRate =
\frac{RejectedValidationAttempts}{AllValidationAttempts}
\]

This ratio shows the fraction of credentials failing validation. It is not a service error rate; a wave of legitimately expired client tokens raises the reject rate while the verifier behaves properly.

### 5.2. Signature Failure Rate

\[
SignatureFailureRate =
\frac{InvalidSignatureChecks}{CompletedSignatureChecks}
\]

The denominator is executions that actually reached signature verification, not total HTTP requests. Tokens rejected earlier for malformed syntax or missing keys do not enter this denominator.

### 5.3. Expired Rate

\[
ExpiredRate =
\frac{ExpiredTokenAttempts}{ValidationAttemptsWithTimeCheck}
\]

You can also track expired share of rejected attempts to understand failure composition, provided names are clear. Both ratios answer different questions.

### 5.4. Audience Mismatch Rate

\[
AudienceMismatchRate =
\frac{AudienceMismatchAttempts}{AttemptsReachingAudienceValidation}
\]

Do not divide by all requests if many lack tokens or fail earlier checks.

### 5.5. Key Not Found Rate

\[
KeyNotFoundRate =
\frac{KeyLookupNotFound}{KeyLookupAttempts}
\]

Also track JWKS refresh failures and unknown-kid rate limiting. If key-not-found rises alongside JWKS refresh failures, suspect key distribution or network issues. If key-not-found rises with random kids while JWKS is healthy, suspect probing or an unknown-kid storm.

### 5.6. Always Show Volume Alongside Rates

A 100% rate across two requests means something entirely different from 5% across millions of requests. Dashboards and alerts should display:

- Rate.
- Absolute count.
- Total validation volume.
- Same-window historical baseline.
- Breakdown by cardinality-controlled profile/resource/issuer aliases.

## 6. Designing Labels and Controlling Cardinality

Metric labels create time series. High-cardinality labels inflate metric memory, storage costs, and query latency.

### 6.1. Labels Are Safer with Bounded Value Sets

Examples:

| Label | Suitable Values |
| --- | --- |
| profile | `oauth_access_token`, `oidc_id_token`, `dpop_proof` |
| outcome | `accepted`, `rejected`, `unavailable` |
| reason | Finite taxonomy |
| issuer_alias | `idp_primary`, `partner_alpha`, `workforce` |
| resource_alias | `billing_api`, `document_api`, `reporting_api` |
| algorithm | Allowlisted algorithm or unsupported bucket |
| region | Configured region code |
| verifier_version | Finite release/version |
| stage | `parse`, `key_lookup`, `signature`, `claims`, `total` |

`issuer_alias` and `resource_alias` should be internal configured names, never arbitrary URLs taken from tokens.

### 6.2. Avoid High-Cardinality Data in Labels

Avoid:

- Raw JWTs or `Authorization` headers.
- `sub`, user IDs, emails, or account IDs.
- `jti` or token fingerprints.
- Raw `kid` sent by tokens.
- Unverified raw `iss` or `aud`.
- Full IP addresses or `User-Agent` strings.
- URL paths embedding resource IDs.
- Exception messages or stack traces.
- Caller-supplied tenant names lacking a bounded set.

These values can generate millions of time series, leak data, or let attackers trigger cardinality explosions.

### 6.3. Distinguishing Metrics, Logs, and Traces

- **Metrics:** aggregated counts, bounded labels, used for trends, dashboards, and alerts.
- **Logs:** structured detailed events, used to investigate a specific request or key rotation.
- **Traces:** timing and dependencies of one request across components.

Do not cram full context into metric labels. Use correlation IDs to link logs/traces within retention and privacy policies.

### 6.4. Should kid Be Tracked?

`kid` helps when investigating key rotations, yet should not automatically become a metric label when sourced from untrusted tokens. You can:

- Count `unknown_kid` without retaining the raw value.
- Log normalized `kid` in internal logs with length caps and escaping.
- Emit `key_alias` labels only from verified JWKS and a finite key registry.
- Use sampling or dedicated events for anomalies.

Never reflect arbitrary `kid` values into metric labels.

## 7. Measuring and Analyzing Signature Invalid

Signature invalid is one of the highest-value signals because it can stem from tampered tokens, wrong keys, algorithm mismatches, or unsynchronized rotations.

### 7.1. Common Causes

- Token modified after signing.
- Token sent to the wrong issuer/verifier.
- Verifier using the wrong JWKS or key due to faulty cache namespacing.
- Issuer rotated signing key before resource servers loaded the new key.
- Issuer retired an old public key too early while old tokens remained valid.
- Incompatible algorithm or key type.
- Truncated token, encoding error, or malformed signature segment.
- Signer and verifier interpreting serialization differently.
- Token tampering or forged credential probing.

You cannot reliably tell attackers apart from buggy clients from signature invalid alone. Correlate with key lookup, issuer, algorithm, releases, and request origin under privacy policies.

### 7.2. Metrics to Correlate

Track together:

- Signature verification invalid count/rate.
- Unsupported algorithm count.
- Key lookup not found.
- JWKS refresh counts and failures.
- Key cache hits/misses.
- Malformed token counts.
- Signature-stage validation latency.
- Key rotation and emergency revocation events.

If signature invalid spikes while key lookups and JWKS remain healthy, suspect tampering, misdirected client tokens, or issuer signing mismatches. If it spikes right after a key rollout, inspect key selection and overlap.

### 7.3. Never Weaken Signature Checks to Lower Metrics

Never:

- Skip signature verification during JWKS errors.
- Try every key across all issuers.
- Permit algorithms outside the allowlist.
- Accept tokens solely because payloads decode cleanly.
- Retain retired keys indefinitely without policy.

Reducing signature failures is not a goal if achieved by accepting unverified tokens.

## 8. Measuring and Analyzing Expired Tokens

Expired tokens typically reflect credential lifecycles and client synchronization rather than attacks. However, unusual spikes can signal broken refresh flows, stale client token caches, or clock drift.

### 8.1. Bucketing by Expiration Lateness

An expiration-lateness histogram distinguishes:

- Barely expired: likely clock skew or requests arriving right around refresh.
- Expired by a few minutes: slow client refresh or retries.
- Long expired: stale stored tokens, unrefreshed sessions, or broken client caches.

Store only bucket intervals—never exact `exp` values or tokens.

### 8.2. Supplementary Metrics

- Expired token count/rate.
- Tokens nearing expiration at request start, if operationally justified.
- Refresh token endpoint success/failure rates.
- Client refresh retry counts.
- Verifier clock offsets.
- Not-yet-valid token rate.
- Validation time skew per region.

Not every system needs every metric. Pick signals tied to concrete actions.

### 8.3. Common Causes

- Clients failing to replace access tokens after refresh.
- Multiple tabs or processes using stale tokens.
- Refresh tokens expired or revoked.
- Clients retrying requests with stale `Authorization` headers.
- Access token TTL changed without client caches adapting.
- Verifier or issuer clock drift.
- Tokens issued with wrong `exp`.
- Requests queued in proxies long enough to expire before verification.

### 8.4. Measure Clock Skew Rather Than Loosening Leeway Arbitrarily

Small clock skew leeway may be needed for real-world drift. Raising leeway widely to lower expired rates prolongs acceptance of expired tokens.

When expired spikes:

1. Measure clock offsets between issuers and verifiers.
2. Check NTP/time synchronization.
3. Verify issuer-minted `exp` and TTLs using safe test fixtures.
4. Inspect client refresh and token replacement.
5. Adjust clock skew only after security impact review and with clear bounds.

## 9. Measuring and Analyzing Invalid Audience

Audience mismatches usually indicate tokens are hitting a resource server other than the issuer's intended recipient. Causes include routing/config errors or token substitution.

### 9.1. Common Causes

- Clients requesting tokens for the wrong resource.
- API Gateways forwarding Gateway-targeted tokens to backends.
- Services calling downstreams while reusing upstream-audience access tokens.
- Misaligned audience settings between issuers and resource servers.
- Broken multi-tenant or multi-environment mappings.
- Routing or client bugs sending tokens to the wrong API.
- Attackers replaying tokens stolen from another resource server.

### 9.2. Metrics to Correlate

- Audience mismatch count/rate per `resource_alias`.
- Issuer alias.
- Token profile.
- Client application alias if finite and permitted.
- Token exchange success/failure if exchange is used.
- Route template and deployment version.

Never record unverified raw `aud` in metrics. If the actual audience is needed during investigations, log safely after signature verification or map to normalized `mismatch_class` buckets.

### 9.3. Never Drop Audience Checks to Fix Routing Bugs

Never:

- Accept any audience sharing the same hostname.
- Use prefix matching.
- Treat `scope` as `audience`.
- Let backends accept Gateway tokens.
- Accept development audiences in production.

Fix resource indicators, issuer settings, token exchange, or routing contracts.

## 10. Measuring and Analyzing Key Not Found

Key not found occurs when a verifier locates no JWK matching issuer, `kid`, algorithm, and profile. Analyze alongside caching and JWKS refreshes.

### 10.1. Distinguishing Key Not Found from JWKS Unavailable

| Scenario | Primary Reason | Meaning |
| --- | --- | --- |
| `kid` absent from cleanly fetched JWKS | `KEY_NOT_FOUND` | Token uses an unpublished key or wrong key ID. |
| JWKS endpoint times out needing new key | `JWKS_UNAVAILABLE` | Verifier cannot obtain current key evidence. |
| JWKS response malformed | `JWKS_INVALID` | Key source returned untrustworthy data. |
| Multiple matching keys cause ambiguity | `KEY_AMBIGUOUS` | Key selection policy cannot pick uniquely. |
| `kid` found, key type/alg incompatible | `KEY_ALGORITHM_MISMATCH` | Key exists but cannot be used for algorithm/profile. |

Never collapse all of these into `key_not_found_total`; doing so makes operators confuse network outages with unknown-key tokens.

### 10.2. Normal Causes

- Issuer recently rotated keys and JWKS cache has not refreshed.
- Issuer published new key without verifier refresh yet.
- Old tokens still use a key retired too early from JWKS.
- Misconfigured `kid`.
- Verifier pointing to the wrong issuer/JWKS.
- Cache keyed by `kid` alone causing cross-issuer collisions.

### 10.3. Abnormal Causes

- Attackers sending many random `kid` values to force JWKS refreshes.
- Tokens spoofing issuers or key sources.
- Attempts to force verifiers to fetch arbitrary `jku`/`x5u`.
- Tampered JWKS responses or DNS/TLS failures.
- Misconfigured issuer or unauthorized metadata changes.

### 10.4. Metrics to Correlate

- Key lookup results.
- Unknown `kid` rate.
- JWKS refresh attempts/successes/failures.
- Refresh latency.
- Cache hits/misses/stale hits.
- Rate-limited refresh counts.
- JWKS response size and key-count histograms/buckets if needed.
- Issuer metadata validation failures.

### 10.5. Never Refresh JWKS Unboundedly Per Unknown kid

A burst of random kids can create a request storm toward the issuer. Enforce single-flight, short controlled negative caching, rate limiting, and outbound concurrency caps. None of these controls may turn a missing key into a valid key.

## 11. Recommended Operational Dashboards

A useful dashboard lets on-call engineers quickly answer: how many validation attempts occur, what acceptance/rejection ratios look like, which error category is rising, whether verifiers are slow, and whether trust dependencies are healthy.

### 11.1. Traffic and Outcome Overview

Display:

- Validation attempts per second.
- Accepted/rejected/unavailable rates.
- Rejection counts by reason.
- Missing-credential requests if monitored by the endpoint.
- Authorization denials separated from authentication rejections.

### 11.2. Error Category Breakdown

Display separately:

- Signature invalid.
- Expired.
- Invalid audience.
- Key not found.
- Unsupported algorithm.
- Invalid issuer/type/claims.
- JWKS unavailable/invalid.
- Replay detected and sender binding failures if applicable.

Support filtering by `issuer_alias`, `resource_alias`, `profile`, `region`, and release version within cardinality limits.

### 11.3. Key Distribution and JWKS

Display:

- JWKS cache hit ratio.
- Refresh successes/failures.
- Refresh duration.
- Unknown `kid` count.
- Rate-limited refreshes.
- Key lookup not found.
- Metadata/JWKS TLS/DNS/network errors.

During a new signing-key deployment, the dashboard should show verifiers adopting the new key while the old key remains within planned overlap.

### 11.4. Latency and Resource Usage

Display:

- Validation duration p50/p95/p99.
- Signature-stage latency.
- Key-lookup latency.
- JWKS refresh latency.
- Verifier CPU/memory.
- Request queues, worker saturation, and outbound connection pools.
- Parser errors and input-size buckets.

### 11.5. Dashboards Must Pair Volume with Rates

Never plot percentages alone. Show absolute attempt counts and total volume alongside rates to prevent misinterpretation during low traffic.

## 12. Alerting: Alerting on Trends and Impact

Never page on a single invalid token. Invalid credentials happen routinely. Alerts should fire on anomalous spikes, ratios, volume, valid-token impact, and dependency degradation.

### 12.1. Signature Failure Spike

Conditions to consider:

- Signature failure rate rises substantially above baseline.
- Absolute count exceeds a minimum floor.
- Concurrent rise across multiple resource servers.
- Or starts immediately after a signing-key rollout.

Investigate key rotation, issuer, algorithms, JWKS caches, and token tampering.

### 12.2. Expired Token Spike

Alert when expired rates jump suddenly or cluster around a normalized client/resource/region. Correlate refresh endpoint failures and clock offsets to pinpoint root cause.

Isolated expired rises are not always security incidents; they may stem from buggy client releases or TTL config changes.

### 12.3. Audience Mismatch Spike

Alert when mismatches spike on one resource or across unrelated APIs. Inspect routing, token exchange, resource configuration, and potential token substitution.

Never relax audience policies to silence alerts.

### 12.4. Key Not Found and Unknown-kid Storms

Alert when:

- Unknown `kid` rate exceeds baseline.
- JWKS refresh rate jumps abnormally.
- Refreshes are continuously rate-limited.
- JWKS endpoint errors or latency spikes.
- Key not found rises post-rotation.

If unknown `kid` rises while JWKS refreshes succeed and legitimate traffic stays healthy, suspect probing. If refresh failures rise while valid-token acceptance drops, suspect a key distribution outage.

### 12.5. Dependency Unavailable Alerts

Outages of JWKS, introspection, replay stores, or certificate validation can reject valid tokens. Base alerts on dependency failures and synthetic valid-token probes rather than invalid-credential counts alone.

### 12.6. Reducing Alert Noise

- Enforce minimum volume thresholds.
- Use rolling windows and time-of-day/day-of-week baselines.
- Deduplicate alerts sharing a root cause.
- Separate severity levels for credential anomalies vs. service availability.
- Attach runbook links and reason codes.
- Avoid alerting per individual `kid` or subject.
- Prevent retries from generating thousands of identical alerts.

## 13. Example PromQL Ratio Queries

The queries below illustrate calculations for the metric schema above. Label names may require adjustment for actual systems.

### 13.1. Signature Failure Rate over Signature Checks

~~~promql
sum(rate(jwt_signature_verifications_total{outcome="invalid"}[5m]))
/
clamp_min(sum(rate(jwt_signature_verifications_total[5m])), 1)
~~~

### 13.2. Expired Rate over Validation Attempts

~~~promql
sum(rate(jwt_expired_tokens_total[5m]))
/
clamp_min(sum(rate(jwt_validation_attempts_total[5m])), 1)
~~~

### 13.3. Audience Mismatch Rate

When a dedicated counter exists for audience validation attempts:

~~~promql
sum(rate(jwt_invalid_audience_total[5m]))
/
clamp_min(sum(rate(jwt_audience_checks_total[5m])), 1)
~~~

Without `jwt_audience_checks_total`, use validation attempts tagged with the corresponding reason/stage or add a stage metric. Never swap the denominator for total HTTP requests without explicit explanation.

### 13.4. Key Lookup Not Found Rate

~~~promql
sum(rate(jwt_key_lookup_total{result="not_found"}[5m]))
/
clamp_min(sum(rate(jwt_key_lookup_total[5m])), 1)
~~~

### 13.5. JWKS Refresh Failure Rate

~~~promql
sum(rate(jwt_jwks_refresh_total{outcome="failure"}[5m]))
/
clamp_min(sum(rate(jwt_jwks_refresh_total[5m])), 1)
~~~

### 13.6. p95 Validation Latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, profile) (
    rate(jwt_validation_duration_seconds_bucket{stage="total"}[5m])
  )
)
~~~

These queries are only accurate if counters increment strictly once per event, labels are bounded, and denominators match their exact stage.

## 14. SLIs/SLOs for JWT Verification Services

Never use the valid-token ratio as an availability SLO. Clients sending bad tokens raise rejection rates even when the verifier operates flawlessly.

### 14.1. Availability SLI

A useful SLI measures the share of well-formed validation attempts processed cleanly without internal or mandatory-dependency failures.

Example:

\[
VerifierAvailability =
\frac{ValidTokenChecksCompletedSuccessfully}
{ValidTokenChecksExpected}
\]

In practice, it is hard to know whether every incoming request holds a valid token if verification fails to finish. Use synthetic valid-token probes, controlled canary tokens, or `unavailable`/internal-error classifications to estimate availability.

Never count expired tokens or wrong audiences as verifier availability errors.

### 14.2. Latency SLI

Measure the share of validation attempts completing within latency objectives, segmented by profile or resource if needed. Monitor p95/p99 and tail latency from JWKS refreshes or introspection.

### 14.3. Key Distribution SLI

Track time from when an issuer publishes a new key until target verifiers can use it, alongside JWKS refresh success rates. This is critical during key rotations.

### 14.4. Setting Operational SLOs

Illustrative internal targets:

- Most cached-key validations complete under a defined latency threshold.
- JWKS refreshes succeed at a target rate when endpoints are healthy.
- New keys reach verifiers within a target propagation window.
- Zero validation attempts return `ALLOW` when signature or mandatory trust checks fail.

Specific targets must derive from traffic, architecture, threat model, and service commitments. Never copy generic thresholds across disparate systems.

### 14.5. Security Invariants Are Not Tradeable SLOs

Never set an SLO like "rejection rate below 1%" if it incentivizes accepting bad tokens. Security invariants—signature, issuer, audience, and token profile checks—must always hold. SLOs optimize availability and latency while preserving those invariants.

## 15. Logging, Tracing, and Data Protection

Metrics reveal trends; logs and traces assist investigations. Because JWTs carry identities, permissions, and bearer credentials, telemetry must never leak tokens.

### 15.1. Useful Log Fields

Example safe event:

~~~json
{
  "event": "jwt_validation_rejected",
  "reason": "INVALID_AUDIENCE",
  "profile": "oauth_access_token",
  "issuer_alias": "identity_primary",
  "resource_alias": "billing_api",
  "verifier_version": "2026.11.16",
  "region": "region-a",
  "request_id": "req-7f3a",
  "validation_stage": "audience",
  "decision": "REJECT"
}
~~~

This is an illustrative event. Never log raw tokens, `Authorization` headers, refresh tokens, private keys, or full claims.

### 15.2. Never Log Raw JWTs

Bearer JWTs are credentials. Anyone obtaining an unexpired token can replay it. Logs persist longer, replicate to analytics pipelines, and are accessible to wider audiences than token services.

Never log:

- Raw compact JWTs.
- Refresh tokens.
- `Authorization` headers.
- Complete DPoP proofs unnecessarily.
- Private keys or client secrets.
- Full payload claims.

### 15.3. Correlation IDs Instead of Token IDs

Prefer system-generated request IDs/correlation IDs to join logs within a request. Avoid using `jti` or token fingerprints as metric labels.

When investigations require correlating the same token across events, consider keyed HMAC fingerprints with tight scope, short retention, and strict access controls. Plain hashes of tokens remain stable identifiers and should not be spread indiscriminately.

### 15.4. Avoid Logging Unverified Data

Claims before signature verification are caller-controlled inputs. Never log them as trusted identities. If input snippets must be logged to debug parser bugs, bound length, escape safely, strip credentials, and restrict access.

### 15.5. Tracing Without Leaking Tokens

Never attach `Authorization` headers or JWTs to span attributes. You may record:

- validation profile.
- validation stage.
- outcome/reason code.
- configured issuer alias.
- dependency operation and latency.

Avoid placing `sub`, `jti`, raw `kid`, or raw audience in trace attributes without explicit justification and privacy controls.

## 16. Runbook: Signature Invalid Spike

When signature invalid spikes:

1. Verify whether overall validation volume changed.
2. Determine whether errors affect one issuer/resource or many.
3. Check timestamps of verifier deploys, issuer deploys, or signing-key rotations.
4. Correlate signature failures with key lookups, unknown `kid`, and JWKS refreshes.
5. Inspect algorithm allowlists, key types, and issuer-specific JWKS mappings.
6. Confirm whether the issuer signed with a new key and whether its public key was published beforehand.
7. Verify overlap between old and new keys covers remaining lifetime of old tokens.
8. Check for malformed/tampered tokens or probing traffic.
9. Validate verifier behavior using test tokens signed by test keys or synthetic probes.
10. If key compromise is suspected, trigger key incident response and emergency revocation.

Never disable signature verification, accept arbitrary keys, or widen algorithm allowlists simply to restore traffic.

## 17. Runbook: Expired Token Spike

When expired tokens spike:

1. Check expired rate relative to total validations and absolute volume.
2. Inspect expiration lateness buckets.
3. Segment by client release, resource, and region alias.
4. Check refresh endpoint success/failure and retry rates.
5. Check whether clients retain old access tokens after receiving fresh ones.
6. Inspect proxy/queue delays and clock offsets between issuers/verifiers.
7. Check recent changes to TTL or session lifetimes.
8. Verify issued tokens carry `exp` matching policy.
9. Remediate refresh/client lifecycles or time synchronization.
10. Adjust clock skew only with evidence and security impact evaluation.

Never bump token lifetimes or clock skew globally as a knee-jerk workaround.

## 18. Runbook: Invalid Audience Spike

When audience mismatches spike:

1. Identify affected `resource_alias` values.
2. Check recent API routing, Gateway, and service discovery changes.
3. Verify issuer resource mappings and client-requested resource indicators.
4. Check whether downstream calls reuse upstream tokens.
5. Inspect token exchange flows and downstream token audiences.
6. Check multi-tenant or dev/staging/prod environment mappings.
7. Verify sample tokens using cleanly signed test fixtures.
8. Assess potential token substitution or cross-API access attempts.
9. Fix issuer/client/routing configs or token exchange.
10. Keep audience validation strict after remediation.

Never drop audience checks or allow all audiences sharing a hostname.

## 19. Runbook: Key Not Found and Unknown-kid Storms

When key-not-found spikes:

1. Distinguish `KEY_NOT_FOUND` from `JWKS_UNAVAILABLE`, `JWKS_INVALID`, and `KEY_ALGORITHM_MISMATCH`.
2. Identify affected `issuer_alias` and `resource_alias`.
3. Check JWKS refresh success and latency.
4. Check cache hits/misses, stale state, and rate-limited refreshes.
5. Verify whether the issuer published the new `kid` prior to signing with the new key.
6. Verify JWKS maps to the right issuer and TLS/DNS show no anomalies.
7. Check whether unknown `kid` carries many random strings or comes from a concentrated source.
8. Inspect single-flight, negative cache, and outbound rate limits.
9. If a new key is legitimate, update trusted JWKS per procedure and monitor rollout.
10. If key or metadata compromise is suspected, trigger trust/key incident response.

Never fetch `jku`/`x5u` from tokens, never blindly pick the first key, and never borrow keys from another issuer to resolve an unknown `kid`.

## 20. Testing Instrumentation and Metric Correctness

Bad metrics mislead alerts and operational decisions. Test instrumentation as part of the verifier itself.

### 20.1. Verify Each Attempt Is Counted Exactly Once

- Valid token increments `accepted` once.
- Signature invalid increments its reason once.
- Expired increments the expired counter and `rejected` outcome.
- Audience mismatch increments the audience counter after prior checks pass.
- Key not found increments lookup results, not signature invalid.
- JWKS timeout increments `unavailable`/dependency failure.
- Authorization denials do not increment authentication failures.

### 20.2. Verify Retries Do Not Corrupt Denominators

One request may retry JWKS fetches or execute multiple network attempts. Count retries in dedicated dependency/retry metrics. Never count internal retries as new validation attempts for the same evaluation.

If a client resends an HTTP request, that constitutes a new request/validation attempt and is counted separately.

### 20.3. Verify Reason Precedence

Create multi-fault fixtures confirming reason codes reflect the earliest failing step in the validation pipeline. Never report audience mismatch from an unverified payload after signature verification failed.

### 20.4. Verify Cardinality

Send tokens containing:

- Thousands of random `kid` values.
- Arbitrary `iss`/`aud`.
- Random `sub`/`jti`.
- URL paths carrying varying IDs.
- Diverse `User-Agent` headers.

Confirm time-series count does not grow per input value. Metrics must collapse into bounded buckets.

### 20.5. Verify Zero Credential Leakage

Send malformed/failing tokens and inspect logs, traces, error reports, metric exemplars, and dead-letter queues. No raw JWTs, refresh tokens, `Authorization` headers, or private keys may appear.

## 21. Load Testing and Fault Injection

### 21.1. Load Testing with Valid Tokens

Measure:

- Validation throughput.
- p50/p95/p99 latency.
- CPU and memory.
- Cache hit ratio.
- Signature verification cost.
- JWKS refresh behavior with cached keys.

### 21.2. Load Testing with Invalid Tokens

Send controlled mixes of malformed, expired, wrong-audience, invalid-signature, and unknown-kid tokens. Observe:

- Parser CPU/memory.
- Error counter rates.
- JWKS refresh storms.
- Log volume.
- Rate limiting.
- Thread/worker saturation.

Invalid tokens must not DoS the verifier or telemetry backend.

### 21.3. Fault Injection

Induce failures one by one:

- JWKS endpoint times out or returns malformed JSON.
- DNS/TLS lookups fail.
- Clock source drifts or becomes unavailable.
- Introspection endpoint times out.
- Replay store writes fail.
- Caches flush or turn stale.
- Crypto provider/key store fails.

Expected outcomes:

- Zero `ALLOW` decisions without mandatory evidence.
- Metrics separate invalid credentials from unavailable dependencies.
- Alerts fire at appropriate severities.
- No retry storms or cardinality explosions.
- Logs leak no tokens.

## 22. Example Telemetry Configuration Taxonomy

A conceptual configuration defining reason codes and label allowlists:

~~~yaml
jwt_observability:
  outcomes:
    - accepted
    - rejected
    - unavailable

  reasons:
    - malformed_token
    - unsupported_algorithm
    - key_not_found
    - jwks_unavailable
    - jwks_invalid
    - signature_invalid
    - invalid_issuer
    - invalid_audience
    - invalid_token_type
    - missing_required_claim
    - invalid_claim
    - expired
    - not_yet_valid
    - replay_detected
    - sender_binding_failed
    - revocation_check_unavailable
    - internal_validator_error

  bounded_labels:
    - profile
    - outcome
    - reason
    - issuer_alias
    - resource_alias
    - region
    - verifier_version
    - validation_stage

  forbidden_labels:
    - raw_token
    - authorization_header
    - subject
    - jti
    - raw_kid
    - raw_issuer
    - raw_audience
    - exception_message

  counters:
    - jwt_validation_attempts_total
    - jwt_signature_verifications_total
    - jwt_expired_tokens_total
    - jwt_invalid_audience_total
    - jwt_key_lookup_total
    - jwt_jwks_refresh_total

  histograms:
    - jwt_validation_duration_seconds
    - jwt_jwks_refresh_duration_seconds
    - jwt_expiration_lateness_seconds
~~~

This is an illustrative design, not a required schema for any specific telemetry product. Version metric names and reason codes so updates do not silently break existing dashboards or alerts.

## 23. Common Operational Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Lumping all errors into `invalid_token` | Cannot tell bad tokens from dependency outages. | Separate reason taxonomy and outcomes. |
| Counting all HTTP 401s as JWT failures | May include missing credentials or unrelated policies. | Instrument exact validation stages. |
| Omitting denominator definitions | Ratios incomparable across dashboards. | Define per-stage attempts/checks. |
| Showing percentages only | High ratios on tiny traffic mislead responders. | Pair counts, rates, and volume. |
| Using raw `kid`/`iss`/`aud` as labels | Cardinality explosions and data leaks. | Bounded aliases, buckets, and controlled logs. |
| Counting JWKS retries as validation attempts | Distorts error ratios. | Dedicated retry/dependency metrics. |
| Counting key-not-found as signature invalid | Masks key distribution bugs or unknown-kid storms. | Separate key lookup from signature verification. |
| Counting JWKS timeouts as key-not-found | Confuses outages with unpublished keys. | Use `JWKS_UNAVAILABLE` reason code. |
| Widening clock skew when expired rises | Prolongs expired token acceptance. | Investigate clocks and refresh lifecycles first. |
| Dropping audience checks to reduce 401s | Lets tokens be replayed cross-resource. | Fix resource mappings/token exchange. |
| Disabling signature checks on JWKS failures | Accepts unverified tokens. | Use caches solely per trust/freshness policy; reject without keys. |
| Alerting per subject or `kid` | Alert noise, cardinality, data exposure. | Alert on bounded aliases/reasons and volume. |
| Logging raw JWTs for debugging | Logs turn into credential stores. | Log reason codes and correlation IDs. |
| Defining availability SLO on reject rate | Encourages loosening checks to hit SLO. | Keep availability/latency SLOs separate from credential rejections. |

## 24. JWT Observability Design Checklist

Before deploying metrics and alerts to production, verify:

1. **Attempt definition:** where and when is a single validation attempt counted?
2. **Outcome:** are `accepted`, `rejected`, and `unavailable` cleanly separated?
3. **Reason taxonomy:** do signature, expired, audience, key-not-found, and dependency errors have distinct reasons?
4. **Stage precedence:** do reasons reflect the exact terminating validation stage?
5. **Denominators:** do signature/expired/audience/key-lookup rates use matching stage counts?
6. **Volume:** do dashboards show both counts and rates?
7. **Labels:** are labels bounded without arbitrary token-supplied data?
8. **Signature:** are invalid signatures, unsupported algorithms, and key lookups measured separately?
9. **Expiration:** are expired rates, lateness buckets, and clock offsets measured as needed?
10. **Audience:** are mismatches tied to resource aliases rather than raw audiences?
11. **Key lookup:** is key-not-found separated from JWKS unavailable/invalid?
12. **JWKS:** are cache hits/misses, refresh outcomes, latency, and rate limits tracked?
13. **Latency:** are total and per-stage histograms collected?
14. **Alerts:** do alerts combine baselines, volume, impact, and dependency health?
15. **SLI/SLO:** are credential rejections separated from verifier availability?
16. **Privacy:** are logs/traces free of raw JWTs, `Authorization` headers, refresh tokens, and secrets?
17. **Instrumentation tests:** are attempts and retries counted accurately?
18. **Cardinality tests:** do arbitrary `kid`, `iss`, `aud`, `sub`, and URLs avoid unbounded time series?
19. **Runbooks:** does each alert link to safe investigation and remediation steps?
20. **Fail-closed:** do metric, log, or dependency failures leave token verification decisions unweakened?

## 25. Key Takeaways

- Signature invalid, expired, invalid audience, and key not found are four distinct signal groups requiring dedicated metrics and explicit reason codes.
- Separate invalid credentials from unavailable JWKS/introspection/replay dependencies and internal verifier errors.
- Count each validation attempt once; measure JWKS retries and request retries separately.
- Compute rates using the exact validation stage's denominator and display absolute volume alongside rates.
- Key not found differs from JWKS unavailable: one means no matching key exists in the trusted key set, the other means key evidence could not be retrieved.
- Rising expired rates may reflect client refresh bugs, clock skew, TTL changes, or stale tokens; never widen clock leeway automatically.
- Audience mismatches typically stem from resource mapping, Gateway/backend forwarding, or token substitution; never skip audience checks.
- Analyze signature failures alongside key lookups, JWKS refreshes, algorithms, and key rotations; never disable signature verification to improve metrics.
- Keep labels bounded; never put raw tokens, `sub`, `jti`, arbitrary `kid`, or unverified issuers/audiences in metric labels.
- Keep availability/latency SLOs separate from credential rejection rates; security invariants always hold.
- Use reason codes and correlation IDs in logs/traces; never log raw credentials.
- Combine metrics, deployments, key rotations, dependency health, and synthetic valid-token probes across dashboards, alerts, and runbooks.

**Technical references:** RFC 7517 (JSON Web Key); RFC 7519 (JSON Web Token); RFC 8725 (JSON Web Token Best Current Practices); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 7662 (OAuth 2.0 Token Introspection); RFC 8414 (OAuth 2.0 Authorization Server Metadata). These standards specify tokens, keys, profiles, and introspection; metric taxonomies, dashboards, SLIs/SLOs, and runbooks must be tailored to your system's architecture and operational policies.
