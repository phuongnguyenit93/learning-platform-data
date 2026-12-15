# Anomaly Alerting for kid, Issuer, and Error Rates

## 1. Why Monitor Anomalies During JWT Verification?

In JWT-based systems, most legitimate requests pass verification without operational intervention. However, unusual shifts in `kid`, `iss`, invalid signature rates, audience mismatches, or JWKS access errors can signal:

- An unevenly propagated key rotation.
- A misconfigured issuer or trust configuration.
- Clients sending the wrong token type or tokens meant for another API.
- An outage on a JWKS endpoint, key store, or introspection service.
- Attackers testing forged tokens, probing `kid` values, spoofing issuers, or forcing verifiers into continuous key refreshes.
- A compromised signing key or tokens issued outside expected workflows.

Monitoring only total HTTP 401 counts makes it difficult for operators to tell invalid tokens apart from dependency outages, deployment bugs, or attacks. Verification results must be observed by reason code, configured issuer, service, token profile, and region.

**Goal:** detect anomalies early, separate credential errors from infrastructure failures, and surface enough evidence for investigation without logging or exposing raw JWTs.

## 2. Understanding kid and iss Before Creating Alerts

### kid Is a Key-Selection Hint, Not Proof of Trust

`kid` (Key ID) commonly appears in the JOSE header to help verifiers pick the matching JWK from a configured, trusted key set. It does not verify the signature by itself and does not prove a trusted issuer issued the token.

A `kid` may be nonexistent, duplicated across different issuers, or forged by an attacker in a fake token. Therefore:

- Scope key lookups to the issuer/trust configuration, never relying solely on the `kid` string.
- Never use a token's `kid` to query arbitrary URLs or key stores.
- Never fetch JWKS automatically from a location supplied inside a token unless permitted by trust configuration.
- Never generate unbounded metric labels from raw `kid` values; attackers can send endless distinct values and cause cardinality explosions.

In telemetry, track known `kid` values via registered aliases or key versions. For unrecognized `kid` values, bucket them under `unknown` and optionally log bounded fingerprints in security logs when truly needed for investigation.

### iss Is a Claim That Must Be Verified

`iss` asserts the self-declared issuer inside the payload. Prior to verification, this value remains untrusted data.

A system may use `iss` to select a candidate profile from preconfigured issuers, but selection must stay strictly within an allowlist and then verify both signature and issuer against that profile. Never use an unverified `iss` to perform automatic discovery or fetch metadata/JWKS from an arbitrary host.

Distinguish:

- **Unconfigured issuer:** issuer absent from trust configuration.
- **Issuer mismatch:** signature may validate under some key, yet `iss` fails to match the expected issuer.
- **Issuer dependency unavailable:** metadata/JWKS source of a trusted issuer is temporarily unreachable.
- **Issuer configuration changed:** issuer config modified intentionally via governance processes.

These cases carry distinct operational meanings and must not collapse into a single "JWT invalid" alert.

## 3. Building a Verification Outcome Taxonomy for Observability

Metrics and alerts are meaningful only when all verifiers classify errors consistently. A baseline taxonomy:

| Outcome / reason | Meaning | Operational Interpretation |
| --- | --- | --- |
| `VALID` | Token satisfies profile and verifies cleanly | Request may proceed to authorization |
| `TOKEN_MALFORMED` | Invalid compact serialization, Base64url, or JSON | Client bug, truncated token, or malformed probe/attack |
| `ALGORITHM_NOT_ALLOWED` | Algorithm disallowed by policy | Wrong token profile or algorithm probing |
| `KEY_NOT_FOUND` | No matching key after successfully querying trusted source | Wrong `kid`, unsynced key rollout, or forged token |
| `JWKS_UNAVAILABLE` | Key source unreachable with insufficient cache to verify | Dependency outage |
| `SIGNATURE_INVALID` | Signature/MAC invalid under selected key | Tampered token, wrong signing key, or misconfigured issuer |
| `ISSUER_MISMATCH` | Issuer claim mismatches trusted profile | Misrouted token or misconfiguration |
| `UNTRUSTED_ISSUER` | Issuer not configured as trusted | External token or issuer spoofing attempt |
| `AUDIENCE_MISMATCH` | Token not meant for current resource | Wrong API called or token substitution |
| `TOKEN_EXPIRED` | `exp` elapsed per clock policy | Client holding stale token, clock drift, or stale token replay |
| `TOKEN_REVOKED` | Token/session status indicates revocation | Logout, incident response, or reuse detection |
| `REVOCATION_UNAVAILABLE` | Required revocation check could not complete | Dependency failure; cannot assume token active |
| `INTERNAL_FAILURE` | Verifier configuration or runtime error | Implementation bug or crypto component failure |

`INSUFFICIENT_PERMISSION` and `RESOURCE_ACCESS_DENIED` belong to authorization after token validation succeeds. Track them separately to avoid skewing verification error rates.

Requests missing credentials altogether must also be counted separately when endpoints require auth; never mix them into token signature failure rates.

## 4. Essential Baseline Metrics

Metrics should capture verification counts, outcomes, dependencies, and latency. Platform-neutral examples:

~~~text
jwt_verification_total{
    outcome,
    reason_code,
    issuer_alias,
    token_profile,
    service,
    region
}

jwt_jwks_refresh_total{
    result,
    issuer_alias,
    region
}

jwt_unknown_kid_total{
    issuer_alias,
    service,
    region
}

jwt_verification_duration_seconds
jwt_jwks_cache_age_seconds
jwt_jwks_refresh_failure_total
jwt_revocation_lookup_total
jwt_revocation_lookup_duration_seconds
~~~

Labels like `issuer_alias`, `service`, `region`, `token_profile`, `outcome`, and `reason_code` should come from governed vocabularies. Never use raw tokens, subjects, arbitrary `iss`, or caller-supplied `kid` values as labels.

### Separating Counts and Ratios

Looking only at ratios misleads during low traffic. Looking only at absolute counts causes false alarms during peak traffic hours.

Track simultaneously:

- Total credentials sent to the verifier.
- `VALID` count and rate.
- `REJECTED` count and rate by reason code.
- `UNAVAILABLE` or `INTERNAL_FAILURE` counts.
- Requests missing credentials.
- Total endpoint requests to establish denominators and traffic volume.

Example formulas:

~~~text
invalidTokenRate =
    rejectedCredentialCount / credentialAttemptCount

unknownKidRate =
    unknownKidCount / credentialAttemptCount

jwksFailureRate =
    failedJwksRefreshCount / jwksRefreshAttemptCount

verificationAvailability =
    (validCount + rejectedCount) / credentialAttemptCount
~~~

Here `verificationAvailability` measures the verifier's ability to reach a verdict—whether accept or reject—not overall API success rate. `UNAVAILABLE` and internal errors reduce verdict availability; invalid tokens are still processed normally via a `REJECTED` verdict.

Never include authorization denials in the `invalidTokenRate` numerator.

## 5. Detecting kid Anomalies

Useful signals include:

- Sudden surge in tokens with nonexistent `kid`.
- Abnormally fast growth in unique `kid` values.
- Rising unknown `kid` rate for a specific issuer or region.
- Continuous JWKS refreshes triggered by unknown `kid`.
- A revoked `kid` continuing to appear in requests.
- Verifiers rejecting a new `kid` immediately after a key rotation.
- Services holding divergent JWKS caches for the same issuer.

### Distinguishing Normal Rotation from Abnormal Activity

In a planned rotation, the new public JWK is published before the issuer starts signing with the new key. After cutover, verifiers receive tokens bearing the new `kid`; once caches update, verification succeeds cleanly.

If an issuer signs with the new key before JWKS propagates, `KEY_NOT_FOUND` may rise briefly. That signals an unsynchronized rollout. Conversely, huge numbers of distinct random `kid` values—especially paired with refresh storms—suggest load generation or probing.

| Observation | Likely Cause to Investigate |
| --- | --- |
| One new `kid` appears alongside scheduled key change | Rotation or rollout |
| Unknown `kid` rises in one region while others stay normal | Uneven cache/JWKS propagation |
| Many distinct `kid` values, most seen only once | Forged tokens or `kid` probing |
| Unknown `kid` rises alongside JWKS timeouts | Dependency or network outage |
| Revoked `kid` keeps appearing and verifying via old cache | Incomplete revocation propagation |
| Valid `kid` suddenly sees widespread signature failures | Wrong key material, issuer signing error, or tampered tokens |

### Protecting JWKS Refreshes from Request Storms

If every token with an unknown `kid` fetches JWKS, attackers can generate random `kid` values to hammer the key endpoint.

Operational defenses:

- Coalesce concurrent refreshes per issuer with single-flight.
- Rate-limit refreshes per issuer and per verifier.
- Short negative caching for missing `kid` values after a successful refresh.
- Apply timeouts, backoff, and jitter to JWKS fetches.
- Never refresh infinitely just because each request sends a new `kid`.
- Retain valid cached keys per policy during dependency failures; never trust stale caches indefinitely.
- Distinguish `KEY_NOT_FOUND` after a clean refresh from `JWKS_UNAVAILABLE`.

Negative caches must stay brief and bounded so newly published keys are not blocked. During emergency rotations or reliable invalidation events, clear negative caches.

## 6. Detecting Issuer Anomalies

Anomalous patterns include:

- Sudden spikes in issuers outside the allowlist.
- Clients historically using Issuer A suddenly sending tokens claiming Issuer B.
- `iss` claim mismatching the issuer resolved from trust configuration.
- A valid issuer suddenly producing surges in `KEY_NOT_FOUND` or `SIGNATURE_INVALID`.
- Metadata/JWKS endpoint of a trusted issuer becoming unreachable.
- Requests hitting the wrong service with valid-issuer tokens for a different audience.

### Never Auto-Trust New Issuers

When encountering unfamiliar issuers, never add them to the allowlist just to quiet error rates. Verify origin, environment, audience, metadata, JWKS URI, and trust governance before updating configuration.

In particular, never build key-retrieval URLs by directly interpolating unverified `iss`. That turns verifiers into SSRF gadgets contacting attacker-controlled hosts or trusting arbitrary issuers.

### Grouping Issuers for Observability

Metrics should use internal aliases such as `primary-idp`, `partner-idp-a`, and `workforce-idp` rather than arbitrary URLs. Group unrecognized issuers into `unconfigured`; log raw values only in security logs with length bounds, escaping, and appropriate redaction.

This avoids cardinality explosions when attackers supply endless distinct `iss` strings.

## 7. Tracking Verification Error Rates Properly

Error rates must segment by reason code and context. A single aggregate `JWT failures` chart hides whether errors come from bad credentials, key distribution, or dependencies.

### Key Ratios

| Metric/Rate | Numerator | Denominator | Detects |
| --- | --- | --- | --- |
| Malformed rate | `TOKEN_MALFORMED` | Credential attempts | Client bugs, token truncation, or input abuse |
| Signature failure rate | `SIGNATURE_INVALID` | Attempts reaching signature verify | Tampered tokens, wrong keys, or issuer misconfiguration |
| Unknown KID rate | `KEY_NOT_FOUND` | Credential attempts per issuer | Rotation/cache drift or probing |
| Untrusted issuer rate | `UNTRUSTED_ISSUER` | Credential attempts | Unauthorized sources or issuer spoofing |
| Audience mismatch rate | `AUDIENCE_MISMATCH` | Credential attempts | Routing or token-profile errors |
| Expired rate | `TOKEN_EXPIRED` | Credential attempts | Stale tokens, broken client refresh, or clock skew |
| JWKS fetch failure rate | JWKS refresh failures | JWKS refresh attempts | Dependency/network failures |
| Verification unavailable rate | `UNAVAILABLE` | Credential attempts | Verifiers unable to render verdicts |
| Internal failure rate | `INTERNAL_FAILURE` | Credential attempts | Config or runtime defects |

Denominators must stay consistent. For instance, `signatureFailureRate` should use only requests that reached signature verification; never divide by total HTTP requests if many carry no JWT.

### Dimensional Breakdown

During spikes, slice by:

- Receiving service/API.
- Issuer alias and token profile.
- Region, availability zone, or verifier pool.
- Identified client application.
- Key set version and rotation timestamps.
- Application/verifier version and deploy timestamps.
- JWKS refresh/cache outcomes.
- Request type or route, without exposing sensitive data.

Avoid high-cardinality labels such as raw `sub`, raw tokens, arbitrary `kid`, arbitrary issuer URLs, or full URLs with query strings.

## 8. Designing Alert Thresholds and Baselines

No single percentage threshold fits every system. Internal APIs with fixed clients may see near-zero malformed rates; public endpoints receiving arbitrary traffic may normally see higher rejection rates.

Combine three condition types:

1. **Absolute volume:** minimum error floor within the observation window.
2. **Relative rate:** error ratio against total credential attempts.
3. **Baseline deviation:** spike relative to historical behavior for the same service/issuer/region and time window.

Illustrative rule:

~~~text
alert when:
    unknownKidCount_5m >= minimumVolume
and unknownKidRate_5m > configuredRateThreshold
and rate remains elevated for 2 consecutive windows
~~~

For JWKS dependencies:

~~~text
alert when:
    jwksRefreshFailureRate_5m > dependencyFailureThreshold
or jwksCacheAge > maximumAllowedCacheAge
~~~

Thresholds are illustrative logic; calibrate from real data. Low traffic may require absolute counts or longer windows. High traffic can hide substantial suspicious volume behind small percentages.

### Alert Severity Tiers

| Severity | Example Signals | Action |
| --- | --- | --- |
| **Info** | Minor malformed tokens within baseline | Retain metrics/logs, do not page on-call |
| **Warning** | Unknown KID or signature failures rise on one client/service | Inspect rollouts, clients, and key caches |
| **High** | Multiple unknown issuers, widespread unknown KID spikes, or JWKS refresh storms | Immediate security/availability investigation |
| **Critical** | Key compromised, revoked KID still accepted, or regions failing emergency revocation | Trigger incident response and containment |

Never fire a critical page on a single unknown `kid`. Combine signals, impact scope, and key-status evidence.

## 9. Correlating Signals to Isolate Root Causes

A single signal rarely suffices for root-cause conclusions. Correlate verifier outcomes, key distribution, deployments, and dependencies.

| Signal Pattern | Possible Cause | Verification Path |
| --- | --- | --- |
| `KEY_NOT_FOUND` jumps right after rotation, JWKS fetches succeed | Early issuer cutover or stale caches | Compare key set version, `kid` publish time, and signing cutover time |
| `KEY_NOT_FOUND` rises alongside JWKS timeouts | JWKS endpoint, DNS, TLS, or network failure | Check dependency health, cache age, and region |
| Many unique unknown `kid`, refreshes rate-limited | Probing or input abuse | Inspect request origin, volume, and fingerprint distribution |
| `SIGNATURE_INVALID` rises while KID is found | Issuer signing with wrong private key, tampered tokens, or verifier picked wrong key | Check signing deploy, key version, and test tokens |
| `ISSUER_MISMATCH` spikes on one service | Cross-environment tokens or issuer config drift | Inspect routes, client configs, and trust profiles |
| `UNTRUSTED_ISSUER` rises while configured issuers stay healthy | External tokens or probing | Inspect client/source patterns; never auto-add issuers |
| `AUDIENCE_MISMATCH` spikes after gateway route change | Wrong-resource tokens or broken route mapping | Check audience contract and service routing |
| `TOKEN_EXPIRED` rises in one region | Clock drift or stale client caches | Inspect time sync, refresh flows, and clock skew |
| `REVOCATION_UNAVAILABLE` rises while signatures succeed | Revocation store/introspection failure | Check dependency; never skip revocation |
| `INTERNAL_FAILURE` spikes after verifier deploy | Regression or incompatible config | Roll back/disable change per runbook |

Table entries represent investigative hypotheses, not automatic conclusions.

## 10. What Should Operational Dashboards Display?

An effective dashboard lets on-call responders quickly answer:

- How many credentials reach verifiers?
- How are Valid, Rejected, Unavailable, and InternalFailure trends shifting?
- Which reason code spiked fastest?
- Which issuer aliases or services are affected?
- Is there one new `kid` from rotation or bursts of unrecognized `kid` values?
- How old are JWKS caches in each region?
- Are JWKS refreshes succeeding or failing?
- Did the spike align with a deploy, key rotation, or another incident?
- Is any region behaving differently from peers?

Recommended panels:

1. Credential attempts and verification outcomes over time.
2. Reject rates by reason code.
3. Unknown KID counts/rates and unique KID counts per window.
4. JWKS refresh counts, failure rates, and cache age by issuer/region.
5. Issuer allowlist mismatches and audience mismatches by service.
6. Verification latency p50/p95/p99.
7. Dependency availability for JWKS, introspection, and revocation stores.
8. Key rotation timelines, config versions, and deployment markers.

Never display raw JWTs or full claims on dashboards. Apply the same access control and retention policies to dashboards as to security logs.

## 11. Data Safety in Metrics, Logs, and Traces

Telemetry can turn into a credential store if misconfigured to record full headers or payloads.

Never log:

- Raw JWT/JWE or `Authorization` headers.
- Refresh tokens, client assertions, or DPoP proofs.
- Private keys, shared secrets, or decrypted plaintext.
- Full claims, emails, or subjects without approved justification.
- URLs carrying tokens in query strings.
- Unbounded `iss` or `kid` values directly as metric labels.

Fields permitted per policy:

- Request/correlation IDs.
- Standardized outcomes and reason codes.
- Configured issuer aliases.
- Known KIDs or key versions; unknown KIDs may use bounded fingerprints.
- Service, region, token profile, and processing duration.
- JWKS cache age and refresh outcomes.

Treat unverified JOSE header/payload data as untrusted input. When logging snippets for debugging, cap length, escape control characters, prevent log injection, and explicitly tag data as unverified.

Metric labels require finite cardinality. Collapse into an `unknown` bucket or reason code instead of creating time series for every attacker-supplied `kid`/issuer.

## 12. Anomaly Alert Runbook

A runbook should guide orderly investigation without hastily rotating keys or altering trust configs before pinpointing root cause.

### Step 1 — Determine Scope

- Does the alert affect one service, one issuer, or the whole platform?
- Single region or multiple regions?
- One client or many clients?
- When did the spike begin and how long has it lasted?
- Which outcome rose: Rejected, Unavailable, or InternalFailure?

### Step 2 — Triage by Reason Code

- `KEY_NOT_FOUND`: check key rotation, JWKS cache, and unknown KID.
- `SIGNATURE_INVALID`: check signing keys, issuer deployments, and token corruption.
- `UNTRUSTED_ISSUER`/`ISSUER_MISMATCH`: check client/environment routing and trust configs.
- `JWKS_UNAVAILABLE`: check endpoint, DNS, TLS, network, and cache age.
- `TOKEN_EXPIRED`: check clocks, token lifetimes, and client refreshes.
- `INTERNAL_FAILURE`: check deploys, crypto providers, and verifier configs.

### Step 3 — Correlate with Changes

- Was there a recent key rotation or revocation?
- Did issuer metadata, JWKS URI, or trust allowlists change?
- Were gateways, verifiers, or clients deployed?
- Are there DNS, TLS, network, broker, or secret-store incidents?
- Was there a policy rollout or audience change?

### Step 4 — Contain and Isolate

If probing or abuse is evident, apply rate limits/WAF policies and throttle JWKS refreshes per runbook. If key compromise is suspected, follow emergency key revocation and verify every verifier enforces revoked state. Never add unknown issuers or accept strange KIDs just to silence alerts.

### Step 5 — Confirm Recovery

- Error rates return to baseline.
- JWKS caches and key set versions converge per policy.
- Refresh storms cease.
- All regions receive and enforce updated key/policy state.
- Zero verifier `InternalFailure` or dependency outages remain.
- Document incident timeline and root cause without storing credentials.

## 13. Multi-Region Alerting and Divergence Across Verifiers

In multi-region deployments, one issuer may serve multiple gateways and verifiers with independent JWKS caches. Compare regional outcomes:

- `KEY_NOT_FOUND` rising in one region points to cache propagation.
- `SIGNATURE_INVALID` spiking everywhere points to issuer signing or key material errors.
- `JWKS_UNAVAILABLE` in one region points to localized DNS, routing, or TLS failures.
- `TOKEN_EXPIRED` in one region points to clock drift.
- A revoked KID still accepted in one region signals a critical invalidation failure.

Dashboards should display `last_successful_refresh`, cache age, key set version, and revocation application timestamps per region. During emergency revocation, monitor **applied state**, not merely control-plane publish timestamps.

Never allow a region to keep accepting compromised keys solely to preserve availability. Failure policies must adhere to risk tiers and incident runbooks.

## 14. Testing the Alerting System

Test alerts as part of the security system, not merely verifying that dashboard charts render.

| Test Scenario | Expected Signal |
| --- | --- |
| Normal rotation with pre-published key | New KID appears without sustained rejection spikes |
| Issuer signs with new key before JWKS propagates | `KEY_NOT_FOUND` spikes and alerts indicate rollout/cache lag |
| Burst of tokens with random KIDs | Unknown KID rises; JWKS refreshes stay bounded |
| JWKS endpoint timeout | `JWKS_UNAVAILABLE` and dependency alerts fire, not miscounted as signature invalid |
| Token with non-allowlisted issuer | `UNTRUSTED_ISSUER` rises; zero outbound fetches to arbitrary issuers |
| Invalid signature with valid KID | `SIGNATURE_INVALID` rises |
| Wrong audience after route change | `AUDIENCE_MISMATCH` rises on affected service |
| Clock skew in one region | Expiry/not-before anomalies detected in that region |
| Key compromise and emergency revoke | Revoked KID rejected across all verifiers; alert stays open until applied |
| Attacker generates many unique issuers/KIDs | Cardinality stays bounded; labels remain in finite buckets |
| Peak-hour traffic grows while error ratio holds steady | No false alarms purely from rising absolute counts |
| Dependency outage renders verifier unavailable | Dedicated availability alert fires; unmixed with invalid-token rates |

Test alert opening, updating, and auto-closing; confirm on-call responders receive actionable context; confirm suppression rules never mask critical alerts.

## 15. Common Pitfalls When Building Alerts

| Pitfall | Consequence | Mitigation |
| --- | --- | --- |
| Alerting solely on total HTTP 401s | Cannot separate bad tokens from dependency or authorization issues | Track distinct outcomes/reason codes |
| Counting JWKS timeouts as signature failures | Masks outages and misleads responders | Separate `UNAVAILABLE` from `REJECTED` |
| Using raw `kid` or `iss` as metric labels | Unbounded cardinality and potential telemetry DoS | Use aliases/`unknown` buckets and bound dimensions |
| Auto-fetching JWKS from token-supplied issuers | Risks SSRF or trusting arbitrary issuers | Enforce trust-configuration allowlists only |
| Paging critical on every unknown KID | False positives during rotations and testing | Combine volume, rate, baseline, and change windows |
| Tracking ratios only, ignoring counts | Low traffic creates noisy spikes or high traffic hides real volume | Pair count, ratio, and baseline |
| Tracking absolute counts only | Peak traffic triggers alert noise | Normalize against credential attempts |
| Failing to separate configured aliases from unknown issuers | Obscures trust drift and issuer spoofing | Separate configured issuers from `unconfigured` |
| Omitting per-region breakdowns | One stale region is hidden by global averages | Segment dashboards and alerts by region |
| Logging raw tokens for debugging | Telemetry turns into a credential store | Log minimal metadata and redact prior to writing |
| Silencing alerts during rotations | Risks missing key compromises or broken rollouts | Use scoped maintenance windows preserving critical signals |
| Missing runbooks | On-call lacks guidance on checking caches, keys, or dependencies | Link investigation steps and owners to every alert |

## 16. Alert Design Checklist

**Telemetry**

- Standardized outcomes and reason codes across every verifier.
- Separate counts for credential attempts, missing credentials, rejected, unavailable, and internal failures.
- Track `KEY_NOT_FOUND`, `SIGNATURE_INVALID`, `UNTRUSTED_ISSUER`, `ISSUER_MISMATCH`, `AUDIENCE_MISMATCH`, and `TOKEN_EXPIRED`.
- Track JWKS refreshes, cache age, timeouts, and key set versions.
- Slice metrics by service, issuer alias, token profile, and region.

**Safety and Cardinality**

- Never use raw JWTs, subjects, arbitrary issuers, or arbitrary KIDs as metric labels.
- Group unknown issuers/KIDs into finite dimensions.
- Rate-limit and coalesce JWKS refreshes for unknown KIDs.
- Never fetch keys from token-supplied URLs.
- Redact tokens/claims before writing logs, traces, or error reports.
- Escape and length-bound untrusted data in logs.

**Alerts and Operations**

- Combine absolute volume, error ratios, and baseline deviations.
- Set thresholds tailored per service/issuer/region and risk tier.
- Separate credential rejections from dependency outages and internal failures.
- Correlate alerts with key rotations, deployments, and policy changes.
- Maintain runbooks for unknown KID spikes, issuer anomalies, signature failures, and JWKS outages.
- Confirm applied state across all regions after emergency revocations.
- Test alerts against normal rotations, abuse, outages, clock drift, and cardinality attacks.

**Key takeaway:** `kid` and `iss` are untrusted inputs requiring validation against trust configurations; they are not proof of trust. Tracking them alongside reason codes, JWKS refreshes, cache age, and error rates helps distinguish unsynchronized rotations, misconfigurations, dependency outages, and token probing. Use finite-cardinality aliases and dimensions, never log raw JWTs, combine counts/rates/baselines, and maintain clear runbooks so alerts drive accurate remediation.

### Reference Standards

- **RFC 7517 — JSON Web Key (JWK):** JWK attributes, JWKS, and `kid` semantics.
- **RFC 7519 — JSON Web Token (JWT):** `iss` claim and registered claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** validating issuer, audience, algorithms, and trusted key sources.
- **RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens:** validation profile for JWT access tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting tokens and mitigating OAuth risks.
