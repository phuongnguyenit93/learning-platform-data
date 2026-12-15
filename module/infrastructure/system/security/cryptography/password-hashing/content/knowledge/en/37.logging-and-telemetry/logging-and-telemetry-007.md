# Anomalous Login Alerts: Detecting and Responding to Suspicious Behavior

## 1. Objective of Anomalous Login Alerts

Password hashing protects **stored password verifiers** against offline guessing. Argon2id, bcrypt, scrypt, and PBKDF2 with unique salts and appropriate work factors raise the cost of testing each candidate password. Yet KDFs do not stop every attack against the login endpoint:

- **Brute force:** trying many passwords against a single account.
- **Password spraying:** trying a handful of common passwords across many accounts.
- **Credential stuffing:** replaying username/password pairs leaked from other services.
- **Distributed guessing:** spreading requests across many IPs, devices, or networks to evade simple limits.
- **Account takeover:** successful login from an unfamiliar context followed by changing the password, MFA, or recovery channel.
- **MFA fatigue:** triggering repeated authentication prompts until the user gets tired and approves by mistake.

**Anomalous login alerting** collects authentication events, analyzes behavioral patterns over time, and notifies operations when signals warrant investigation or response. The goal is not alerting on every typo; it is spotting **meaningful patterns** early enough to reduce account-takeover risk without disrupting legitimate users.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, logs and telemetry help protect login flows, hash upgrades, and KDF error handling. Yet logs can also become a password leak channel if they record request bodies, tokens, or verifiers. A well-built alerting system must:

1. Observe authentication behavior at sufficient granularity to spot attacks.
2. **Never log plaintext passwords, full password hashes, salts, peppers, or secret tokens.**
3. Separate **wrong passwords** from **KDF, database, or infrastructure failures**.
4. Integrate with rate limiting, MFA/step-up, session revocation, and response workflows.
5. Account for false positives, privacy, retention, and operational sustainability.

> **Principle:** Log **events and outcomes**, never the **secrets used to produce those outcomes**. Effective alerts combine multiple signals and context rather than concluding compromise from a single IP or a single failed attempt.

## 2. Distinguishing Logs, Metrics, Traces, and Alerts

| Type | Question Answered | Login Examples |
| --- | --- | --- |
| **Log / event** | What happened during a single execution? | Login failure, KDF verify match, MFA denied |
| **Metric** | How often does a behavior happen, and what is the trend? | Failed logins/minute, success rate, KDF p95 |
| **Trace** | Which components did the request traverse, and where did time go? | Gateway → auth API → DB lookup → KDF → session service |
| **Alert** | When do humans or automated systems need to respond? | Unusual password-spraying spike over 10 minutes |
| **Audit record** | Who/which workload made a sensitive change? | Password reset, MFA enrollment, session revocation |

No single type replaces all others:

- Aggregate metrics lack the detail to investigate a specific account.
- Per-request logs can create excessive cardinality and personal data volume.
- Trace sampling can drop rare yet important requests.
- Alerts are not a complete audit trail.

Events such as **password resets, MFA changes, credential updates, and session revocations** require durable audit records, appropriate retention, and safeguards against dropping critical events when the telemetry pipeline is overloaded.

## 3. Event Model from Request to Session

~~~mermaid
flowchart TD
    A["HTTPS login request"] --> B["Gateway: size check + rate limit"]
    B --> C["Auth API: resolve identifier"]
    C --> D["Credential lookup"]
    D --> E["Validate verifier format/cost"]
    E --> F["Argon2id/bcrypt/scrypt/PBKDF2 verify"]
    F --> G{"Password matches?"}
    G -->|"No"| H["auth.failure event"]
    G -->|"Yes"| I["Account state + MFA/risk checks"]
    I --> J{"Allowed?"}
    J -->|"No"| K["auth.challenge/reject event"]
    J -->|"Yes"| L["Session issuance"]
    L --> M["auth.success event"]
    H --> N["Metrics + detection rules"]
    K --> N
    M --> N
    E -. "Malformed/cost error" .-> O["credential.integrity event"]
    F -. "KDF/DB unavailable" .-> P["auth.dependency_error event"]
    O --> N
    P --> N
~~~

A request may be rejected **before the KDF runs** due to rate limits, oversized inputs, or account policies. Never log all such rejections as "wrong password": the password was never verified.

| Event Outcome | Meaning |
| --- | --- |
| `invalid_credentials` | Verifier was valid yet password did not match, or supplied proof was insufficient per policy |
| `rate_limited` | Request blocked prior to running the KDF |
| `input_rejected` | Request failed structure, size, or encoding checks |
| `account_not_allowed` | Account state or policy disallows issuing a session |
| `mfa_required` / `mfa_failed` | Password may have matched, yet additional authentication remains incomplete |
| `credential_integrity_error` | Corrupted verifier, or format/cost outside allowlist |
| `kdf_unavailable` | KDF could not complete reliably |
| `dependency_unavailable` | DB, session store, or risk engine failed |
| `authenticated` | Mandatory steps completed and the app accepted authentication |

**Never merge KDF errors into `invalid_password`** in internal telemetry. When the library cannot verify, the system must fail closed; that failure demands an operational alert, not counting toward normal user typos.

## 4. Suspicious Login Signals to Track

A single signal rarely suffices for certainty. Combine **frequency, account spread, source distribution, timing, device context, and authentication outcomes**.

| Behavioral Pattern | Observable Signals | Possible Meaning |
| --- | --- | --- |
| **Single-account brute force** | Many failures on the same account in a short window | Repeated password guessing |
| **Password spraying** | One source tries a few passwords across many accounts | Evading per-account limits |
| **Credential stuffing** | Many failed or successful logins across distributed accounts | Replaying leaked credential pairs |
| **Distributed guessing** | One account probed across many IPs/ASNs/devices | Spreading sources to dodge IP rate limits |
| **Success after failures** | Failure burst followed by success on the same account or source cluster | Password guessed or valid credentials eventually tried |
| **New device/context** | Successful login from a rarely seen device or context | User traveling or account takeover |
| **Unusual ASN/network** | Sudden traffic from unfamiliar hosting/proxy/VPN networks | Evaluate with other signals; legitimate VPNs are common |
| **Impossible travel / velocity** | Inferred location changes faster than model allows | Shared/stolen credentials; geolocation carries error |
| **MFA fatigue** | Repeated denied/expired challenges followed by an approval | User harassed into approving a prompt |
| **Password reset then login** | Reset, MFA change, or recovery update followed by login from new context | Possible takeover or legitimate recovery |
| **Dormant account wakes up** | Long-inactive account suddenly logs in and edits sensitive info | Warrants risk checks based on account tier |
| **Session anomaly** | Refresh-token replay, multiple new devices, shifting session context | Possible stolen token or device |
| **Auth service degradation** | KDF exceptions, OOMs, DB timeouts, rising latency across many accounts | Operational outage or DoS, not necessarily credential attack |

### Password KDF-Related Signals

Full verifiers are unnecessary for detecting anomalies. Track **scheme family and cost buckets as aggregate metrics**, alongside:

- p50/p95/p99 verify duration by scheme/cost bucket.
- `needs_rehash` rate and logins running **verify old + hash new**.
- Counts of malformed verifiers, out-of-allowlist costs, and unsupported schemes.
- Concurrent KDF operations, queue wait, CPU/RAM, and OOMs.
- Ratio of verify mismatches vs. dependency/KDF errors.

If KDF errors rise simultaneously across many accounts, investigate **dependencies, DB, deployments, or overload** before assuming mass user typos.

## 5. Minimal, Safe Event Schema

A login event may record:

~~~json
{
  "event_name": "auth.login.failure",
  "event_version": 1,
  "occurred_at": "2026-11-29T10:30:00Z",
  "request_id": "req_7c2f1a",
  "service": "identity-api",
  "environment": "production",
  "outcome": "invalid_credentials",
  "account_ref": "hmac:v3:8d3b...",
  "source_ref": "hmac:v2:5ac1...",
  "source_network_class": "residential",
  "device_trust": "unknown",
  "mfa_state": "not_reached",
  "risk_signals": ["failure_burst"],
  "latency_ms": 184
}
~~~

This is an **illustrative schema**, not a mandatory standard. `account_ref` and `source_ref` are pseudonymous references, not password hashes. When event correlation is needed, generate them using an appropriate mechanism with separate key management.

| Field | Meaning | Notes |
| --- | --- | --- |
| `event_name` | Versioned event type | Use a consistent catalog |
| `occurred_at` | UTC timestamp | Synchronize node clocks |
| `request_id` / `trace_id` | Correlation | Contains no email or token |
| `service` / `environment` | Event origin | Separate dev/staging/prod |
| `outcome` | Authentication outcome | Distinguish mismatch / rate limit / KDF error |
| `account_ref` | Pseudonymous identifier | HMAC with a telemetry-dedicated key |
| `source_ref` | Pseudonymous network source | IP is sensitive data; bound retention |
| `device_trust` | Device trust tier | Avoid excessive fingerprinting |
| `mfa_state` | MFA status | Never record seeds, OTPs, or recovery codes |
| `risk_signals` | Detected signals | Finite vocabulary, no free-form secrets |
| `latency_ms` | Processing time | Prefer metrics if event-level detail is unnecessary |
| `correlation_group` | Investigation cluster / alert ID | Use random IDs |

Not every field belongs in every event. **Data minimization** means logging only what a specific purpose requires, never dumping full requests "in case it helps later."

## 6. Data That Must Never Enter Logs or Telemetry

The following must not appear in routine logs, metric labels, trace attributes, crash reports, or alert payloads:

| Never Log | Why |
| --- | --- |
| **Plaintext password** | Direct login secret; logs persist long and replicate widely |
| **Normalized password / UTF-8 bytes** | Still a usable password for signing in |
| **Full encoded password verifier** | Can be used for offline guessing; exposes salt/cost/tag |
| **Derived key or password digest** | Can serve as a verifier or aid attacks |
| **Pepper, HMAC key, KMS secret** | System secrets; compromises extra protection layers |
| **Raw reset token** | Bearer secret allowing password replacement |
| **Session/access/refresh token** | Can grant direct account access |
| **MFA seed, OTP, recovery code** | Can bypass secondary authentication factors |
| **`Authorization`/`Cookie` headers** | Typically carry tokens/sessions |
| **Full request/response body** | May hold passwords, tokens, or personal data |
| **Unvetted raw exceptions** | Messages/stacks/parameters may hold secrets or query data |

### Should Emails or Usernames Be Logged?

Not by default. Emails and usernames can be personal data and enable account enumeration. When correlation across events is needed:

- Use a **pseudonymous identifier** produced by HMAC with a telemetry-dedicated key.
- Only authorized investigative roles should be able to map references back to accounts, when genuinely necessary.
- Define retention limits and key rotation schedules; account for broken correlation across key rotations.
- Never use unkeyed `SHA-256(email)` as a pseudonym if identifiers are guessable; attackers can build reverse lookup tables.

**Pseudonymization is not absolute anonymization.** If records can still be linked back to an individual via keys or auxiliary data, handle them under personal-data policies.

## 7. Pseudonymizing Accounts and Source IPs

One way to construct correlation references is HMAC:

~~~python
import hashlib
import hmac


def telemetry_ref(key: bytes, namespace: str, value: str) -> str:
    message = (namespace + ":" + value).encode("utf-8")
    digest = hmac.new(key, message, hashlib.sha256).hexdigest()
    return digest[:32]


# Fetch key from secret manager/KMS; never hardcode in source.
# Use a key dedicated to telemetry; never reuse the password pepper.
# Never log the input value or the key.
account_ref = telemetry_ref(
    telemetry_key, "account", internal_account_id
)
source_ref = telemetry_ref(
    telemetry_key, "source", normalized_client_ip
)
~~~

This snippet only illustrates the concept; production requires **key rotation, namespacing, tenant scoping, encoding, IP normalization, and access control**. Never reuse the password KDF pepper or session-signing keys for this purpose.

Keeping a key too long allows long-term activity linkage; rotating it too frequently breaks detection of slow multi-day patterns. Pick a **rotation window aligned with investigation goals and retention**, store keys in a secret manager, and isolate access permissions.

### IPs and Devices

- IPs shift and are shared across NAT, proxies, and mobile carriers; never equate one IP with one person.
- Geolocation is approximate; VPNs, roaming, and carrier NAT create false positives.
- Device fingerprints can be privacy-invasive and volatile; prefer device signals managed by trusted applications.
- If raw IPs are stored for investigations, enforce clear purpose, access control, retention, and auditing.

## 8. Metrics for Login and Password KDFs

| Conceptual Metric | Recommended Safe Labels | Usage |
| --- | --- | --- |
| `auth_login_attempts_total` | `outcome`, `service`, `environment` | Overall processed logins |
| `auth_login_failures_total` | `failure_class`, `service` | Separates mismatch from rate limits and infra errors |
| `auth_login_success_total` | `service`, `environment`, `auth_method` | Success trends |
| `auth_rate_limited_total` | `limiter_scope`, `service` | Tracks pre-KDF blocking |
| `auth_mfa_challenges_total` | `outcome`, `factor_type` | Tracks challenges and MFA fatigue |
| `password_kdf_duration_seconds` | `scheme_family`, `operation` | Hash/verify latency histogram |
| `password_kdf_errors_total` | `error_class`, `scheme_family` | Detects dependency/integrity failures |
| `password_rehash_total` | `source_scheme`, `target_scheme`, `result` | Upgrade progress |
| `password_rehash_needed` | `scheme_family`, `cost_bucket` | Aggregate count of records needing upgrade |
| `auth_active_kdf_operations` | `service`, `pool` | In-flight KDF count |
| `auth_dependency_errors_total` | `dependency`, `error_class` | DB/session/secret manager health |
| `auth_session_revocations_total` | `reason`, `result` | Tracks session revocations |

### Cardinality: Never Put Account IDs into Metric Labels

Never create metric labels from emails, user IDs, IPs, or device IDs. Doing so causes **extreme cardinality**, bloating metric backend memory, slowing queries, and turning metrics storage into a store of personal data.

Use **finite-set labels** such as `outcome=success|failure|rate_limited`, `scheme_family=argon2id|bcrypt|scrypt|pbkdf2`, or `error_class=malformed|unavailable|resource_limit`. Per-account and per-source detail belongs in a controlled event store, not metric labels.

## 9. Building Baselines Before Setting Alerts

A rule like "alert after 5 failures" may fit a small app yet flood a large service with noise—or miss distributed bots completely. Understand normal behavior first:

- Hourly and daily login success/failure ratios.
- Patterns by tenant, region, account tier, and authentication method.
- Differences across peak hours, marketing campaigns, or releases.
- Traffic from mobile networks, enterprise NAT, VPNs, and legitimate providers.
- Typical count of real user accounts signing in from a single network source.
- Baseline rates of password resets, MFA challenges, and new-device logins.
- Normal KDF/DB error rates under steady operations.

| Baseline Approach | Strengths | Risks |
| --- | --- | --- |
| **Static thresholds** | Easy to understand, test, and audit | Can go stale as traffic shifts |
| **Baseline-relative thresholds** | Spots deviations from historical norms | Baselines can be poisoned |
| **Multi-signal risk scoring** | Distinguishes nuanced context | Hard to explain if models are opaque |
| **Composite rules** | Catches known patterns, easy to review | Needs owners and scheduled reviews |

Baselines should exclude or tag incident periods so prolonged attacks do not become the "new normal." Threshold changes require versioning, sign-off, and rollback capability.

## 10. Password-Spraying Alerts

**Password spraying** tries one or a few common passwords across many accounts rather than hammering hundreds of guesses on one account. Rules watching only per-user failures miss it.

Signals:

- One source or source cluster probes **many distinct `account_ref` values** in a short window.
- Failure counts per individual account remain low.
- Multi-account error rates rise above baseline.
- Occasional successes may appear amid the failures.

Illustrative pseudo-rule:

~~~sql
-- PSEUDOSQL: adapt to actual schema, SIEM, and windowing.
SELECT
    source_ref,
    COUNT(*) AS attempts,
    COUNT(DISTINCT account_ref) AS distinct_accounts,
    SUM(CASE WHEN outcome = 'invalid_credentials' THEN 1 ELSE 0 END)
        AS failures
FROM auth_events
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '10 minutes'
GROUP BY source_ref
HAVING COUNT(DISTINCT account_ref) >= 20
   AND SUM(CASE WHEN outcome = 'invalid_credentials' THEN 1 ELSE 0 END) >= 20;
~~~

Numbers like **20 accounts / 10 minutes** illustrate the logic, not universal thresholds. Tune for user population, NAT, proxies, and baselines. With pseudonymized IPs alone, attacks spread across many sources will evade single-source rules; multi-dimensional analysis is required.

## 11. Single-Account Brute-Force Alerts

This pattern shows repeated failures targeting the same account reference:

~~~sql
-- PSEUDOSQL: detect failure bursts on a single account.
SELECT
    account_ref,
    COUNT(*) AS failed_attempts,
    COUNT(DISTINCT source_ref) AS distinct_sources
FROM auth_events
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '5 minutes'
  AND outcome = 'invalid_credentials'
GROUP BY account_ref
HAVING COUNT(*) >= 10;
~~~

Combine with:

- Did attempts arrive from many sources or a single network?
- Did a successful login occur right after the failure burst?
- Does the account hold high privileges or sensitive data?
- Do failures share device context or vary widely?
- Did a password reset or MFA change follow shortly after?

**Never permanently lock out accounts solely because a failure threshold tripped.** Attackers can intentionally trigger lockouts against victims. Favor progressive delays, challenges, step-up, or source-and-account limits paired with safe recovery mechanisms.

## 12. Credential-Stuffing and Distributed-Attack Alerts

Credential stuffing often spans many IPs, devices, and regions. No single IP may cross a threshold on its own.

Useful signals:

1. Simultaneous spike in failed login rates across many accounts.
2. Subset of accounts showing successful logins from unfamiliar sources or devices.
3. Many accounts exhibiting similar request patterns or automation signals.
4. Logins succeeding after failure chains, or arriving from sources with many failures on other accounts.
5. Downstream increases in password resets or MFA challenges.

~~~text
Window = 15 minutes

IF global_failed_login_rate > baseline_p99
AND distinct_account_refs > threshold
AND success_from_unfamiliar_context > baseline
THEN raise "possible_credential_stuffing"
AND attach source clusters, affected account refs, timeline
~~~

Multi-dimensional rules avoid relying on a single IP. For botnets, signals may include **source network class, ASN, device trust, request cadence, and threat intelligence**. Those fields require trustworthy sources, clear purpose, and false-positive controls.

## 13. "Success After Failures" Alerts

A successful login following several errors may simply be a user recalling their password. Yet when paired with a **new source, new device, unfamiliar ASN, or unusual MFA behavior**, risk rises.

~~~text
For each account_ref:
  count failures in previous 30 minutes
  detect a successful login
  compare source_ref/device_trust with recent baseline

Raise risk if:
  failed_count >= configured_threshold
  AND successful_login = true
  AND context_is_unfamiliar = true
~~~

Alerts should carry the pseudonymous account reference, timestamps for the failure burst and login success, distinct source count, unfamiliar/known context at a safe granularity, MFA state, and session issuance outcome. Never include passwords, verifiers, cookies, or tokens.

**Alerts are investigative leads**, not a dumping ground for full request payloads.

## 14. Limits of Impossible Travel, ASNs, and Geolocation

An account signing in from two distant countries within minutes can suggest credential sharing or theft. Yet IP geolocation is inherently imprecise:

- VPNs can place an IP in another country.
- Mobile carriers may route traffic through different regions.
- Corporate proxies or egress NAT concentrate traffic.
- Geolocation databases may be stale or inaccurate.
- Users may carry multiple devices or roam internationally.

Therefore:

- Treat **impossible travel as a risk signal**, never standalone proof.
- Account for location data precision and source quality.
- Prefer MFA/step-up or device verification over immediate account lockouts.
- Never retain fine-grained location history longer than investigative needs require.
- Let users confirm "this was me" through verified channels, never via untrusted links inside alerts.

## 15. MFA Fatigue and Post-Login Credential Changes

Attackers holding a valid password or temporary session may spam MFA prompts hoping the user approves one. Compromised accounts may also have their recovery info altered.

| Event | Signal |
| --- | --- |
| `auth.mfa.challenge.created` | Burst of challenges in a short window |
| `auth.mfa.challenge.denied` | Repeated user denials |
| `auth.mfa.challenge.expired` | Repeated expired challenges |
| `auth.mfa.challenge.approved` | Approval following an anomalous burst |
| `credential.password.changed` | Password recently changed |
| `credential.reset.completed` | Reset completed |
| `auth.factor.enrolled` | New MFA factor added |
| `auth.recovery_channel.changed` | Recovery email/phone changed |
| `auth.session.created` | New session issued |

A **high-risk sequence** looks like: password login from unfamiliar context → burst of MFA challenges → approval → recovery channel change or new factor → session creation. Enforce step-up verification, security notifications, waiting periods, or secondary verification for sensitive changes.

Never log OTPs, seeds, recovery codes, or raw factor secrets. Record only **factor type, outcome, and event ID**.

## 16. Alerts for KDF Errors, Malformed Verifiers, and Overload

Anomalous login alerts must also distinguish **credential attacks** from **password-processing failures**.

| Signal | Initial Interpretation |
| --- | --- |
| `invalid_credentials` rising, KDF latency steady | Possible guessing/stuffing or user mistakes |
| `rate_limited` rising | Traffic exceeding quotas; bot activity or overly tight rules |
| `credential_integrity_error` rising | Corrupted verifiers, migration bug, tampering, or unsupported format |
| `kdf_unavailable` rising across many accounts | Native library, host, memory, or dependency failure |
| `db_unavailable` rising | Database, network, or connection-pool issue |
| KDF p99 rising while attempt rate stays normal | Cost/config change, CPU contention, or degraded infrastructure |
| Sudden spike in `password_rehash` | New writer rollout, migration, or `needs-rehash` bug |
| `session_store_error` rising | Auth may have passed, yet sessions cannot be safely issued/revoked |

### Never Solve KDF Errors by Failing Open

If Argon2id, bcrypt, scrypt, or PBKDF2 cannot verify reliably, **never issue a session**. Never fall back to raw SHA-256, never skip MFA, and never report a dependency timeout as a nonexistent account.

System-wide outages warrant service-level alerts and 503 responses with backoff; single-verifier corruption warrants a generic public response to prevent account enumeration alongside a secret-scrubbed internal alert.

## 17. Risk Scoring: Combining Multiple Signals

An illustrative model:

| Signal | Illustrative Score |
| --- | ---: |
| Failure burst on a single account | +2 |
| Single source probing many accounts | +3 |
| Successful login from unfamiliar device trust | +2 |
| Success immediately after failure burst | +2 |
| Repeatedly denied MFA challenges | +2 |
| Reset/factor change right after unfamiliar login | +4 |
| Source flagged by reliable threat intelligence | +3 |
| Recently verified device with strong MFA | -2 |

These weights illustrate **composition logic**, not a validated production model. Tiers can be structured as:

- **Low:** record metrics, no intervention.
- **Medium:** require step-up or an extra challenge.
- **High:** throttle requests, verify out-of-band via registered channels, hold sensitive changes, or revoke sessions when supported by evidence.
- **Critical:** trigger incident response and coordinate security/on-call teams.

### Never Auto-Block Solely on a High Score

Risk engines can misclassify VPNs, NAT, roaming, new devices, or delayed events. Responses should match confidence:

- Throttle **request sources** before the KDF when abuse patterns are clear.
- Require **MFA/step-up** when the password may be valid yet context looks unfamiliar.
- Place a **hold on sensitive changes** until verification completes.
- Revoke **specific sessions** when replay/compromise is evidenced and recovery paths exist.
- Apply account lockouts cautiously so alerts do not become a DoS weapon.

## 18. Setting Alert Thresholds: Examples Requiring Calibration

| Rule | Example Window | Example Threshold | Initial Response |
| --- | --- | --- | --- |
| Repeated failures on one account | 5 minutes | 10 attempts | Medium; step-up/progressive delay |
| Single source probing many accounts | 10 minutes | 20 accounts | High; source throttle/investigate |
| Single account from many sources | 15 minutes | 5 sources | Medium/High per baseline |
| Service-wide failure surge | 5 minutes | Above p99 baseline with adequate volume | High; check stuffing/DoS |
| Success after burst from unfamiliar context | 30 minutes | 1 qualifying sequence | High; step-up/session review |
| Consecutive denied MFA challenges | 10 minutes | 5 challenges | Medium/High; MFA fatigue check |
| KDF/dependency errors | 5 minutes | Exceeds error budget | Service alert; fail closed |

**These are not universal safe defaults.** Before enabling automated enforcement:

1. Run rules in **monitor-only** mode.
2. Measure alert volume and false positives across hours, days, and tenants.
3. Evaluate impacts on NAT, VPNs, mobile carriers, and enterprise networks.
4. Tune thresholds against baselines, account risk levels, and responder capacity.
5. Assign an owner, version, change record, and review date.
6. Maintain a kill switch/rollback for any rule causing broad false blocks.

Never lock accounts indefinitely based on a single static failure threshold.

## 19. Distinguishing Rate Limiting from Alerting

| Mechanism | Purpose | Timing |
| --- | --- | --- |
| **Rate limiting** | Protect resources and slow down abuse | On the request path, typically before the KDF |
| **Alerting** | Detect patterns, provide context, trigger investigation | After events/metrics are processed |
| **Account risk policy** | Decide step-up, challenges, holds, or revocations | Prior to session issuance or sensitive actions |
| **Incident response** | Investigate, contain, remediate, and recover | When risk or impact crosses thresholds |

Do not wait for a SIEM alert before rate limiting when traffic is overloading the system. Conversely, never assume a 429 proves a password was wrong or an account was compromised.

Rate limiters require multiple dimensions:

- IP/source network from trusted proxies.
- Pseudonymous account identifier, including nonexistent accounts.
- Source–account pairs.
- Tenant/global quotas.
- Device/session risk where legally and technically supported.

Never trust client-supplied `X-Forwarded-For` unless the gateway validates the proxy chain; otherwise attackers can spoof IP labels to evade quotas.

## 20. Telemetry Pipeline: Safe Collection, Transport, and Storage

~~~mermaid
flowchart LR
    A["Auth service"] --> B["Structured event builder"]
    B --> C["Redaction + schema validation"]
    C --> D["Durable event transport"]
    D --> E["Log/metrics platform"]
    E --> F["Correlation + detection rules"]
    F --> G["Alert routing / on-call"]
    G --> H["Incident case + response"]
    B -. "Secrets prohibited" .-> X["No password/token/hash in event"]
~~~

Controls required:

1. Build structured events rather than concatenating free-form log strings.
2. **Redact at the source** before events leave the process; never wait for dashboards to hide passwords.
3. Validate schemas and bound field lengths; block log injection via usernames or user-agents.
4. Use authenticated, TLS-encrypted transport with scoped publish/consume permissions.
5. Configure retention, access control, encryption, and retry/backpressure on queues and collectors.
6. Route alerts to severity-appropriate recipient groups without broadcasting sensitive context to broad email/chat channels.
7. When the pipeline degrades, preserve critical security events via durable outboxes or safe fallbacks; avoid stalling logins indefinitely because a logging vendor is temporarily down.

### Never Blindly Sample Security Events

General traces may be sampled to control costs, yet dropping login failures or reset events can blind detection to low-and-slow attacks. Instead:

- Retain **security audit events** under a zero-sampling or strictly controlled sampling policy.
- Sample performance traces separately while preserving correlation IDs linking to security events.
- During large bursts, rely on aggregate metrics/counters alongside a controlled representative sample of events.
- Ensure log floods do not silently drop real events without raising a pipeline-saturation alert.

## 21. Correlation IDs, Traces, and OpenTelemetry

A login request can cross gateways, auth APIs, credential repositories, KDF workers, and session services. Correlation aids debugging latency and errors across layers.

Safe to propagate:

- Random request/trace ID without embedded emails or tokens.
- Service name, deployment version, environment.
- Generic operation names: `credential.lookup`, `password.verify`, `session.issue`.
- Outcome class and duration.
- Sanitized error category.

Never attach to span attributes:

- Passwords, password bytes, full verifiers.
- Cookies, `Authorization` headers, reset tokens.
- Raw request bodies.
- Emails/usernames without an explicit authorized purpose.
- SQL bind parameters containing credentials.

### Auto-Instrumentation Can Capture Too Much

Tracing agents can automatically record HTTP headers/bodies, SQL statements, or database parameters. **Verify the live configuration**, especially after upgrading agents or frameworks. Redaction must execute prior to exporting to collectors.

If SQL statements are logged, check whether the driver includes parameter values. Never assume "only query templates are logged" when another middleware layer captures bind parameters.

## 22. Alert Payloads and On-Call Routing

An actionable alert must tell responders **what happened, severity, scope, evidence, and next steps** without putting secrets into notifications.

~~~json
{
  "alert_id": "alrt_91a4",
  "rule_id": "AUTH-SPRAY-03",
  "severity": "high",
  "title": "Possible password spraying",
  "window": "10m",
  "source_cluster_ref": "srcgrp:v2:51af...",
  "distinct_account_count": 34,
  "failed_attempt_count": 61,
  "successful_attempt_count": 2,
  "first_seen": "2026-11-29T10:20:00Z",
  "last_seen": "2026-11-29T10:29:00Z",
  "recommended_actions": [
    "Review source cluster",
    "Check successful logins and MFA outcomes",
    "Apply approved throttling if confirmed"
  ]
}
~~~

Never attach passwords, hashes, tokens, full email lists, or raw IPs when the alert channel is not authorized to handle them. Link instead to an **access-controlled investigation platform** where authorized responders can inspect needed details.

| Severity | Examples | Routing |
| --- | --- | --- |
| **Low / informational** | A few failures on a single account | Dashboard/metrics; no paging |
| **Medium** | Per-account burst or unfamiliar device | Security queue; handled on-shift |
| **High** | Spraying/stuffing with successful logins or MFA fatigue | On-call security/identity; rapid response |
| **Critical** | Multiple takeovers or unauthorized credential-store access | Incident commander, security, platform, and impacted teams |

Assign severity based on **impact and signal confidence**, not raw failure counts alone. A system-wide DB outage is an availability incident, not necessarily credential compromise.

## 23. Responding When an Alert Fires

Basic playbook:

1. **Validate the signal:** which rule fired, is data complete, and is the pipeline lagged or failing?
2. **Scope the incident:** one account, many accounts, one source cluster, or service-wide? Were there successes, MFA events, resets, or session creations?
3. **Classify:** brute force, spraying, stuffing, MFA fatigue, takeover, or infrastructure outage?
4. **Protect resources:** apply source/cluster throttling as appropriate and safeguard KDF capacity.
5. **Protect accounts:** require step-up/MFA, verify out-of-band via registered channels, hold sensitive edits, or revoke sessions supported by evidence.
6. **Reconstruct timeline:** review login failures/successes, device/source context, resets, factor edits, and session creations/replays.
7. **Remediate:** force password changes if credentials were exposed, reset compromised MFA factors, revoke tokens/sessions, and guide affected users.
8. **Document and improve:** record root cause, false positives, rule tuning, control gaps, and closure evidence.

Never permanently lock accounts from an unfamiliar IP alone; never force everyone to change passwords solely due to a global failure spike without confirmed credential exposure; never reset MFA factors without verifying ownership; and never email reset links to an address changed during a suspicious session without additional verification.

### When Should Sessions Be Revoked?

If evidence shows session/token replay, account takeover, or unauthorized credential modification, revoke affected sessions/refresh tokens within scope. An isolated "new device" alert usually calls for step-up rather than immediately revoking every session.

## 24. Privacy, Retention, and Telemetry Access Rights

Login logs reveal user habits, approximate locations, devices, active hours, and links between accounts. This may constitute **personal or sensitive data under organizational policy**.

| Control | Question |
| --- | --- |
| **Purpose** | Is the data collected for anti-brute-force, incident response, or analytics? |
| **Minimization** | Are full IPs, full user-agents, or precise locations genuinely needed? |
| **Access control** | Who can read account/source references and raw events? |
| **Retention** | How long is each event type kept, with explicit expiration? |
| **Key management** | Where are HMAC pseudonym keys stored, who uses them, and how do they rotate? |
| **Data residency** | Which regions or vendors process logs and alerts? |
| **Export/sharing** | Are alerts forwarded to email, chat, or external vendors? |
| **Subject access/deletion** | How are logs/audits handled under legal/policy data requests? |

No single retention period fits every system. Choose durations based on **purpose, threat model, legal obligations, and investigative needs**, then enforce verifiable deletion or anonymization.

Log viewers should not automatically get read access to the credential database, nor do DBAs necessarily need access to all user telemetry. Separating roles, auditing access, and restricting exports minimize blast radius.

## 25. Testing Alert Rules Before Enabling Enforcement

| Test Category | Simulated Data | Expected Result |
| --- | --- | --- |
| **Brute force** | Many failures on one account | Per-account rule triggers |
| **Password spraying** | One source, many accounts, few attempts each | Distinct-accounts rule triggers |
| **Distributed stuffing** | Many sources, many accounts, some successes | Multi-dimensional rule detects cluster |
| **Success after failures** | Failures then success from new context | Risk increases / step-up triggers |
| **NAT false positive** | Many legitimate users behind one IP | Does not lock out all accounts |
| **VPN/mobile roaming** | Legitimate IP geolocation shift | Impossible travel does not auto-lock |
| **MFA fatigue** | Repeated denied/expired challenges then approval | Alert and policy fire appropriately |
| **Account reset** | Reset, factor change, new login | Event correlation builds timeline |
| **KDF outage** | Mock library/DB unavailable | Service alert fires; not counted as password failures |
| **Malformed verifier** | Invalid cost/prefix | Integrity alert fires; no fallback |
| **Rate limit** | Request blocked before KDF | `rate_limited`, never logged as `invalid_credentials` |
| **Log redaction** | Synthetic marker in password/token/headers | Marker absent from logs, traces, and alerts |
| **Pipeline outage** | Collector/queue unavailable | Critical security events not silently lost |
| **Clock skew** | Node clock drift | Detection neither misorders events nor misfires |
| **Rule volume** | Replay normal peak-hour traffic | Alert volume stays within on-call capacity |

### Running in Monitor-Only Mode

Before enabling automated locks or blocks:

1. Run rules against test data or in **shadow/monitor-only** mode.
2. Compare outputs against known incidents and normal user behavior.
3. Measure false positives and false negatives using authorized samples.
4. Review with identity, security, and on-call teams.
5. Enable scoped enforcement only with rollback and auditing.

**Never test detection rules using real leaked third-party credentials**; generate synthetic fixtures and mock events.

## 26. Python Illustration: Aggregating Failure Events by Account and Source

This example uses pseudonymized events with zero emails, passwords, or tokens. The code illustrates **windowed aggregation logic**; production systems need streaming/window stores, clock handling, tenant scoping, baselines, and bounded memory.

~~~python
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True)
class AuthEvent:
    occurred_at: datetime
    outcome: str
    account_ref: str | None
    source_ref: str | None


def detect_simple_bursts(
    events: list[AuthEvent],
    now: datetime,
    window: timedelta = timedelta(minutes=5),
    account_failure_threshold: int = 10,
    source_account_threshold: int = 20,
) -> dict:
    cutoff = now - window
    by_account = defaultdict(int)
    by_source_accounts = defaultdict(set)
    by_source_failures = defaultdict(int)

    for event in events:
        if event.occurred_at.tzinfo is None:
            continue
        if not cutoff <= event.occurred_at <= now:
            continue
        if event.outcome != "invalid_credentials":
            continue

        if event.account_ref:
            by_account[event.account_ref] += 1
        if event.source_ref and event.account_ref:
            by_source_accounts[event.source_ref].add(event.account_ref)
            by_source_failures[event.source_ref] += 1

    account_alerts = [
        {"account_ref": ref, "failures": count}
        for ref, count in by_account.items()
        if count >= account_failure_threshold
    ]
    source_alerts = [
        {
            "source_ref": ref,
            "distinct_accounts": len(accounts),
            "failures": by_source_failures[ref],
        }
        for ref, accounts in by_source_accounts.items()
        if len(accounts) >= source_account_threshold
    ]

    return {
        "account_bursts": account_alerts,
        "source_sprays": source_alerts,
    }


now = datetime.now(timezone.utc)
sample = [
    AuthEvent(
        occurred_at=now - timedelta(seconds=15),
        outcome="invalid_credentials",
        account_ref="hmac:v3:account-a",
        source_ref="hmac:v2:source-1",
    ),
    AuthEvent(
        occurred_at=now - timedelta(seconds=20),
        outcome="rate_limited",
        account_ref="hmac:v3:account-b",
        source_ref="hmac:v2:source-1",
    ),
]

result = detect_simple_bursts(sample, now)
assert result["account_bursts"] == []
assert result["source_sprays"] == []
~~~

### Limitations of the Example

- Events must arrive **post-redaction**; the function does not verify that inputs lack secrets.
- The snippet omits late-arriving events, duplicates, clock skew, distributed state, and baselines.
- Thresholds are illustrative only, not production values.
- Counts only `invalid_credentials`; rate-limited and KDF errors remain separate.
- References are assumed to be HMAC-pseudonymized at event creation.
- Does not auto-lock accounts or revoke sessions; rules only **emit signals** for risk policies or responders to act on.

## 27. What Operational Questions Should Dashboards Answer?

| Dashboard | Questions |
| --- | --- |
| **Login health** | How are success/failure/429/5xx rates trending? |
| **Attack patterns** | Are there per-account, source-cluster, or multi-tenant bursts? |
| **MFA risk** | Are denied/expired/approved challenges showing anomalous patterns? |
| **KDF health** | How are latency by scheme/cost, OOMs, queues, and concurrency behaving? |
| **Credential migration** | How many records remain legacy, `needs-rehash`, or hitting CAS conflicts? |
| **Session security** | What do session creations, revocations, replays, and refresh anomalies look like? |
| **Telemetry pipeline** | What are event lag, dropped events, collector errors, and queue depth? |
| **Alert quality** | What are alert volume, acknowledgement time, false positives, and incident conversion? |

Never display passwords, hashes, reset tokens, or session tokens; never put emails or user IDs into high-cardinality metric labels; restrict drill-downs to detailed events and audit all access.

## 28. Common Mistakes

**"Logging only wrong-password attempts is enough."** Wrong. Password spraying and credential stuffing spread across accounts and IPs; multi-dimensional correlation is required.

**"An unfamiliar IP guarantees an attacker."** Wrong. VPNs, roaming, NAT, and mobile networks create legitimate new contexts.

**"Logging full request bodies makes investigations easier."** Wrong. Bodies may contain plaintext passwords, tokens, and personal data.

**"Password hashes aren't plaintext so they can go into alerts."** Wrong. Exposed verifiers can be attacked offline.

**"SHA-256(email) anonymizes the account."** Not guaranteed. Emails are easily guessable; use keyed HMAC with a dedicated telemetry key when pseudonymization is needed.

**"Every account/IP can be a metric label."** Wrong. Cardinality and personal-data exposure can escalate rapidly.

**"Trace sampling doesn't affect security."** Wrong. Sampling can drop rare critical events; security audits require their own policy.

**"A KDF error means the user typed the wrong password."** Wrong. Library bugs, malformed verifiers, OOMs, and DB outages are operational or integrity failures.

**"Increasing PBKDF2 iterations stops credential stuffing."** Insufficient. If the attacker already holds the right password, they do not need to crack the hash; MFA, rate limits, and risk controls are required.

**"One static failure threshold fits every tenant."** Wrong. Baselines, NAT patterns, active hours, and scale differ.

**"High-severity alerts must auto-lock accounts."** Not by default. That can DoS victims; use risk-proportional step-up, throttling, and evidence.

**"A single impossible-travel hit proves account takeover."** Wrong. Geolocation is imprecise and VPN/roaming are common.

**"Once an event enters the collector, it is guaranteed to be saved."** Wrong. Queues and collectors can fail, drop, retry, or overload; monitor delivery.

**"Alert chat messages can include full emails/IPs/tokens for convenience."** Wrong. Alert channels reach broad audiences with varying retention; send minimal metadata only.

**"If the collector goes down, just drop security events."** No. Maintain appropriate durable/outbox/fallback paths and alert on pipeline health.

## 29. Anomalous Login Alert Implementation Checklist

- [ ] Versioned event schemas exist for login success/failure, rate limits, MFA, resets, KDF errors, and sessions.
- [ ] Password mismatch is separated from input rejected, rate limited, malformed verifier, and dependency unavailable.
- [ ] Plaintext/normalized passwords, password bytes, full verifiers, derived keys, peppers, OTPs, and tokens are never logged.
- [ ] Full HTTP bodies, `Authorization`/`Cookie` headers, and SQL bind values are never recorded.
- [ ] Structured logging, source redaction, and field-length validation block log injection.
- [ ] Accounts/sources are pseudonymized with a dedicated HMAC key when correlation is needed, with managed rotation and retention.
- [ ] Account/IP/device IDs are excluded from high-cardinality metric labels.
- [ ] Login success/failure, KDF latency/errors, rehashes, concurrency, rate limits, MFA, and session revocations are monitored.
- [ ] Baselines are built by tenant, time, network, and auth method, with incident windows marked.
- [ ] Rules exist for brute force, spraying, stuffing, distributed guessing, and success-after-failures.
- [ ] Password resets, MFA changes, recovery channels, and session creations are correlated.
- [ ] IP/ASN/geolocation/device serve as bounded signals, never standalone proof.
- [ ] Thresholds are calibrated via monitor-only mode, false-positive reviews, and assigned owners/versions.
- [ ] Pre-KDF rate limiting pairs with alerting; resource protection never waits for the SIEM.
- [ ] KDF concurrency is bounded; KDF/DB outages are separated from attack traffic.
- [ ] Severities, routing, on-call owners, playbooks, and rollbacks exist for enforcement.
- [ ] Indefinite automatic lockouts based solely on failure counts are prohibited.
- [ ] Step-up/MFA, session revocation, credential resets, and user recovery procedures are in place.
- [ ] Event pipeline lag/drops/queue depth are monitored; security audit events are never arbitrarily sampled.
- [ ] Auto-instrumentation/APM/tracing do not capture bodies, tokens, or SQL parameters.
- [ ] Retention, access control, auditing, and deletion workflows cover logs and telemetry.
- [ ] Tests cover NAT/VPN/mobile roaming, distributed attacks, clock skew, and collector outages.
- [ ] Alert payloads contain only pseudonymous references and minimal metadata.

## 30. Self-Check Questions

1. **What does password hashing protect against if a database leaks?** It raises the cost of offline password guessing against stored verifiers.
2. **Why doesn't Argon2id stop password spraying?** Spraying attacks the online login endpoint across many accounts; KDFs do not replace rate limits and MFA.
3. **How does password spraying differ from single-account brute force?** Spraying tries a few passwords across many accounts; brute force tries many candidates against one account.
4. **Why separate `invalid_credentials` from `kdf_unavailable`?** One is a verification outcome; the other is an infrastructure/implementation error needing an operational alert.
5. **Why not log full PHC strings?** They contain verifiers that can be attacked offline.
6. **Why is `SHA-256(email)` a poor pseudonym?** Identifiers are guessable and reversible; keyed HMAC with a dedicated key is better suited for correlation.
7. **Is one IP generating many failed logins proof of an attack?** No; NAT, VPNs, schools, and corporate networks share IPs.
8. **What should spraying rules observe besides total failure counts?** Distinct accounts, sources, time windows, and successful outcomes.
9. **Why monitor success after a failure burst?** It may indicate guessed credentials, especially alongside unfamiliar context.
10. **What causes false positives in impossible travel?** VPNs, roaming, mobile carriers, proxies, and inaccurate geolocation data.
11. **Why omit raw emails/IPs from general alerts?** Alerts may be broadcast widely and retained long-term; use references and minimal metadata.
12. **Should metric labels hold user IDs?** Not by default; high cardinality and personal-data leakage risks arise.
13. **If a rate limiter blocks a request before the KDF, was the password wrong?** No; the password was never verified.
14. **Why do security events need a separate trace-sampling policy?** Sampling can drop rare critical events or break the audit trail.
15. **When is step-up preferable to locking an account?** When context is unfamiliar or risk rises without clear proof of takeover; step-up adds verification while avoiding victim DoS.
16. **If KDF errors spike across all accounts, what should you inspect first?** Libraries/native backends, memory/CPU, deployments, databases, and dependency health.
17. **Does increasing PBKDF2 iterations stop attackers who already know the password?** No; with the right password, attackers do not need to crack the hash.
18. **Should high-severity alerts automatically revoke all sessions?** Not by default; actions must follow evidence, scope, and playbooks.
19. **Why must event pipelines track dropped events?** If collectors or queues drop events, the system goes blind to attacks while the auth service keeps running.
20. **What belongs in a good alert?** Rule/severity, time window, scope, pseudonymous references, aggregate evidence, and next steps—with zero authentication secrets.

**Takeaway:** **Anomalous login alerting** relies on structured events, metrics, baselines, and correlation to detect brute force, password spraying, credential stuffing, MFA fatigue, and account takeover. Systems must separate **password mismatches** from **KDF/DB failures**, pairing pre-KDF rate limits with step-up/MFA and session responses. **Never write plaintext passwords, full password verifiers, peppers, or tokens** into logs, metrics, traces, or alerts. Pseudonymization, data minimization, retention, telemetry access controls, and false-positive testing matter just as much as detection rules. Strong KDFs protect stored hashes; proper observability and response protect **live authentication flows**.
