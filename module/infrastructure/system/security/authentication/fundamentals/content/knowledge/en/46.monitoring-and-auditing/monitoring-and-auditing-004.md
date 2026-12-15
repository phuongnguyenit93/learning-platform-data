# Credential anomaly — Detecting unusual credential usage

An employee account normally logs in from a corporate laptop, uses a passkey, and accesses a fixed set of applications. Within minutes, the system records dozens of failed logins across many accounts from the same network range; immediately afterward, one account logs in successfully from a new device, creates a refresh token, and calls an API with a rarely used scope. Each individual event may look valid, yet the sequence indicates likely credential stuffing or account takeover.

A **credential anomaly** is behavior in using, issuing, or verifying a credential that deviates significantly from the expected baseline and policy of a principal, device, workload, or application. An anomaly can signal an attack, leaked credentials, misconfiguration, faulty automation, or legitimate operational changes. An anomaly is a signal requiring investigation, not automatic proof of compromise.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson teaches learners to build observability and anomaly detection across the entire authentication lifecycle: passwords, MFA, passkeys, certificates, API keys, access/refresh tokens, sessions, and workload identities. Learners learn how to safely collect telemetry, author detection rules and correlations, assess contextual risk, reduce false positives, respond with control, and verify detection effectiveness. The goal is early detection of credential abuse without turning the monitoring system into a new secret store.

## 1. What is a credential anomaly?

A valid credential can still be used in an anomalous manner. Examples:

- A correct password is used from a previously unseen device or region.
- Multiple accounts receive failed logins sharing the same pattern.
- An account succeeds immediately after a password spraying wave.
- A refresh token is used concurrently from two unrelated devices.
- A passkey assertion has an invalid origin/RP ID or appears amid an unusual challenge sequence.
- A long-dormant API key suddenly calls multiple administrative endpoints.
- A workload requests a large volume of short-lived tokens or scopes exceeding its baseline.
- A certificate is used from multiple hosts or after the workload has been decommissioned.

Anomaly detection observes behavior against policy, history, and context. It complements cryptographic verification and authorization:

| Control Layer | Question | Example |
| --- | --- | --- |
| Authentication validation | Is the credential valid at the protocol level? | Valid token signature, matching password verifier, trusted certificate chain |
| Authorization | Is the principal permitted to perform the action? | Scope, role, tenant, and object policies |
| Anomaly detection | Is the usage unusual or suspicious? | Token used from a new ASN, API key calling unfamiliar endpoints |
| Incident response | What action is required when risk is high enough? | Step-up, revoke session, disable credential, open incident |

A request carrying a valid token can still be anomalous. Conversely, a login from a new device can be legitimate when an employee replaces a laptop. Do not use an anomaly score to replace verification of signatures, issuers, audiences, expirations, or access policies.

### 1.1. Distinguishing anomaly, alert, and incident

- **Anomaly:** an observation deviating from baseline or policy.
- **Detection:** logic determining an anomaly is noteworthy enough.
- **Alert:** a contextual notification for a human or response system.
- **Incident:** a confirmed security event or one handled under the incident process.

Not every anomaly requires paging on-call. Alert fatigue reduces the ability to spot critical signals. Group related events, classify severity, and escalate to an incident only based on evidence or policy.

## 2. Threat model and assets to observe

Credential anomalies typically relate to scenarios such as:

- Password reuse, credential stuffing, and password spraying.
- Targeted brute force or enumeration.
- MFA fatigue, OTP guessing, and social engineering.
- Session theft, refresh-token replay, or token substitution.
- Exposed API keys, client secrets, or private keys.
- Out-of-scope usage of certificates/workload identities.
- Account recovery abused to take over accounts.
- Compromised automation, bots, or CI/CD runners.
- Insider misuse or overly broad service principal privileges.

Assets to protect include accounts, credentials, sessions, token families, device bindings, workload principals, secret managers, resources, and audit trails.

### 2.1. Threat model questions

1. Where can attackers obtain credentials: phishing, malware, repositories, logs, backups, endpoints, or vendors?
2. Can attackers use credentials from a different device, network, or country?
3. Does the system distinguish the user, client, workload, and actor performing an action?
4. Can one credential create additional credentials/sessions?
5. How fast does revocation propagate to gateways, APIs, session stores, and downstream services?
6. Do logs carry enough correlation data without containing raw secrets?
7. Who can disable rules, modify thresholds, or delete audits?
8. Could false positives accidentally lock out users, services, or emergency procedures?

### 2.2. Detection must cover both users and workloads

Do not monitor only human user logins. Workload identities and service credentials also exhibit anomalies:

- A service account requests tokens more frequently than baseline.
- A workload reads out-of-scope secret paths.
- A service's certificate appears on an unfamiliar node.
- A CI runner from an untrusted fork or branch tries to fetch production secrets.
- An API client uses a key from a new ASN or region.
- A service starts calling admin endpoints after a deployment change.

Baselines must be separated by principal type and role. Do not compare a batch job against interactive user behavior; do not merge dev, staging, and production into a single baseline.

## 3. Telemetry sources and authentication events

Effective detection requires consistent events from multiple components:

| Source | Useful Events |
| --- | --- |
| Identity provider | Login success/failure, MFA challenge, password reset, account lock, risk decision |
| Authentication service | Password verification, passkey assertion, certificate validation, recovery flow |
| Authorization server | Token issue/refresh/revoke, client authentication, consent, introspection |
| Session service | Session create/rotate/revoke, concurrent sessions, device binding |
| API gateway | Principal, audience, scope, route, status, client/network metadata |
| Secret manager/KMS | Secret read, lease issue/renew/revoke, key operation, policy denial |
| PKI/certificate service | Certificate issue/renew/revoke, serial, SAN, trust bundle update |
| Workload platform | Pod/VM identity, deployment, node, service account, attestation |
| Endpoint/MDM | Device compliance, managed state, security posture |
| SIEM/SOAR | Correlation, alerts, cases, response actions, and analyst dispositions |

### 3.1. Event taxonomy

Standardize event types so multiple sources can be correlated:

- Authentication: attempt, success, failure, challenge, step-up, logout.
- Credential lifecycle: create, enroll, rotate, revoke, recover, disable.
- Token/session: issue, refresh, reuse, revoke, expire, bind/unbind.
- Authorization: allow, deny, privilege change, scope elevation.
- Device/workload: enroll, attest, posture change, deploy, terminate.
- Secret/key/certificate: read, sign, decrypt, issue, renew, revoke.
- Administrative: policy change, exception, break-glass, audit access.

Never collapse all errors into a single `login_failed` event. Wrong password, wrong OTP, expired token, issuer unavailable, and disabled account require distinct reason codes so detection does not confuse operational errors with attacks.

### 3.2. Minimal event schema

An event can carry fields such as:

| Field | Meaning |
| --- | --- |
| `event_id` | Unique ID to prevent duplicate ingestion |
| `event_time` | Time the source generated the event |
| `ingest_time` | Time the monitoring system received it |
| `event_type` / `outcome` | Event type and result |
| `principal_ref` | Pseudonymized account/workload ID |
| `principal_type` | User, service, workload, client, or admin |
| `credential_ref` | ID/fingerprint unusable as a credential |
| `credential_type` | Password, passkey, TOTP, certificate, API key, token |
| `auth_method` | Actual method used |
| `client_id` / `audience` / `scope` | Client and resource context |
| `session_ref` / `token_family_ref` | Reference to session or refresh token family |
| `device_ref` / `posture` | Recognized device and compliance state |
| `source_ip` / `network_context` | Controlled IP and network metadata |
| `geo` / `ASN` | Inferred location/carrier, carries uncertainty |
| `request_id` / `trace_id` | Cross-service request correlation |
| `policy_version` / `risk_result` | Policy and decision at that time |
| `reason_code` | Standardized reason code containing no secrets |

Do not include passwords, OTPs, recovery codes, raw tokens, session cookies, private keys, or Authorization headers in events. For IPs, device fingerprints, and locations, collect only for a legitimate purpose with bounded retention and access controls.

## 4. Normalizing data before detection

Systems may use different timezones, IP formats, user IDs, and event names. Before running rules:

- Synchronize source clocks; preserve both `event_time` and `ingest_time` to detect delays.
- Normalize to UTC and specify timestamp precision.
- Normalize principal references without accidentally merging accounts across tenants.
- Use credential IDs/fingerprints instead of raw values.
- Normalize IPv4/IPv6, proxy chains, and trusted forwarding headers.
- Distinguish client IP, edge proxy, gateway, and egress NAT.
- Standardize country/ASN with data source and confidence.
- Tag environment, tenant, application, and principal type.
- Deduplicate by event ID or ingestion idempotency key.
- Handle out-of-order events and late arrivals.

### 4.1. Identity resolution

A user may have multiple accounts, email aliases, an employee ID, and a federated subject. A workload may change pods while retaining its service identity. Maintain an identity mapping with clear history and tenant boundaries.

Do not rely solely on email as the principal key: emails can change, be reused, or fail to be unique across tenants. Use a stable subject/reference from the identity provider and maintain versioned mappings to investigate historical behavior.

### 4.2. Network context is not identity

IP, ASN, geolocation, and user-agent are secondary signals. VPNs, mobile carriers, corporate proxies, NAT, travel, and cloud egress can all change IPs. Do not treat a new IP as proof of compromise, and never use IP alone as an authentication factor.

## 5. Categories of credential anomalies

### 5.1. Password attack patterns

| Pattern | Indicators | Detection Idea |
| --- | --- | --- |
| Brute force | Many passwords tried against one account | Count failures by principal and time window |
| Password spraying | A few passwords tried across many accounts | Count distinct principals by source and failure pattern |
| Credential stuffing | Many username/password pairs tried, often distributed | Correlate failure bursts, bot/network reputation, and account diversity |
| Account enumeration | Attempts to verify account existence via response/timing | Compare response classes and frequencies by identifier hash |
| Targeted guessing | Focused on high-privilege accounts | Risk by role, failure velocity, and source novelty |
| Distributed low-and-slow | Many sources, few requests per source | Correlate by credential/account cohort, device/network clusters |

Do not count solely by IP. Attackers can distribute sources; many legitimate users may share an IP. Combine principal, source, device, ASN, client, failure reason, and time.

### 5.2. MFA and passkey anomalies

- Multiple MFA pushes denied or timed out followed by an approval.
- Consecutive invalid OTPs or trying the same code across multiple accounts.
- MFA method added/removed immediately after a login from a new device.
- Recovery code used from a network/device outside baseline.
- Passkey enrollment occurring immediately after recovery or unusual step-up.
- Invalid WebAuthn origin, RP ID, challenge, or credential mapping.
- A passkey credential exhibiting unusual counter behavior relative to its authenticator type.

Do not interpret WebAuthn sign counters mechanically: some synced passkeys/authenticators do not increment counters like traditional roaming devices. Use the counter as a supplementary signal and prioritize mandatory protocol checks.

### 5.3. Token and session anomalies

- Refresh token reuse after rotation or from two incompatible clients/devices.
- Tokens carrying audiences, scopes, or clients outside baseline.
- One session spawning many child sessions or continuously shifting device bindings.
- Tokens used past the logout/revocation propagation window.
- Access tokens appearing from a new ASN/region alongside sensitive actions.
- A token family refreshing at an unusual frequency.
- Session activity continuing after password/MFA factor reset.

Bearer access tokens can legitimately be used repeatedly within their normal lifetime. Do not alert merely because the same token is sent on multiple requests; examine token type, sender-constraining, device, session, endpoint, and reuse policy. With refresh token rotation, reusing an old token can be a strong signal if the issuer defines tokens as single-use.

### 5.4. API key, certificate, and workload credential anomalies

- Long-inactive API key suddenly calling sensitive APIs.
- A key used from multiple unrelated regions or principals.
- Certificate serial/SAN appearing from a host inconsistent with workload mapping.
- Workload requesting tokens with scopes/audiences not normally required by policy.
- Secret manager receiving a burst of reads from one principal.
- Dynamic secret leases created/renewed at excessive frequency.
- CI identity from an unfamiliar branch/repository requesting production credentials.
- Service account remaining active after its workload was terminated.

### 5.5. Recovery and administrative anomalies

- Recovery flow starting right after a password spray.
- Recovery email/phone changed followed by new session creation.
- Many recovery attempts targeting the same account or contact.
- Admin adding factors, disabling MFA, or creating API keys outside change windows.
- Break-glass account used without a corresponding incident/ticket.
- Policies or audit settings modified right before credential misuse spikes.

## 6. Baselines: defining normal behavior

Baselines describe how a principal or peer group typically uses credentials. They can be built by:

- Principal: account, service, or workload.
- Role/persona: employee, admin, partner, batch job, CI runner.
- Application/client: browser, mobile app, API client.
- Environment: dev, staging, production.
- Time: working hours, batch schedules, deployment windows.
- Network/device: managed device, ASN, VPN, service subnet.
- Resource: audience, route, scope, secret path.
- Authentication method: password, passkey, certificate, workload assertion.

### 6.1. Cold start and peer groups

New accounts lack history. Not every first-time behavior should be flagged as anomalous. Use peer-group baselines (role, tenant, department, workload class) and assign lower risk weights until sufficient data accumulates.

For newly deployed services, use deployment metadata to update baselines in a controlled manner. Do not automatically treat all post-deployment changes as legitimate; attackers can exploit pipelines or change windows.

### 6.2. Baseline poisoning

If a system blindly learns from all behavior without filtering incidents, an attacker can gradually shift the baseline. You must:

- Exclude events belonging to confirmed incidents.
- Separate training data from enforcement data.
- Review major baseline shifts.
- Version baselines and record reasons for updates.
- Never allow a principal to self-approve exceptions for itself.

## 7. Detection rules and correlation

Start with rules that are explainable, reproducible, and testable. Only add statistical models or machine learning once data quality and feedback loops are established.

### 7.1. Velocity and cardinality

Example metrics:

- Failures on one principal within a time window.
- Distinct principals tried from one source.
- Distinct sources trying the same account.
- Credential type changes within one session.
- Tokens issued to a workload.
- Secret paths read by a principal.

Use distinct counts to detect spraying and credential stuffing. Total request counts can be noisy due to retries or users mistyping passwords repeatedly.

### 7.2. Event-sequence correlation

A noteworthy sequence might be:

1. Multiple login failures across multiple accounts.
2. One account in the cohort has a login success.
3. That account adds an MFA factor or changes recovery contact.
4. A new refresh token/session is created.
5. The principal accesses sensitive resources or escalates scopes.

A detection looking only at step 2 will miss the full picture. Correlation needs time windows, principal mappings, and causal references to link events.

~~~mermaid
flowchart TD
    A[Password failures across accounts] --> B{A success follows?}
    B -- No --> C[Track spraying / stuffing]
    B -- Yes --> D[Correlate device and network novelty]
    D --> E{MFA or recovery changed?}
    E -- Yes --> F[High-risk account takeover signal]
    E -- No --> G[Check token/session behavior]
    G --> H{Sensitive action or privilege change?}
    H -- Yes --> I[Step-up / contain / investigate]
    H -- No --> J[Monitor with bounded risk]
~~~

### 7.3. Password spraying rule example

Illustrative rule:

~~~sql
SELECT
  source_ip,
  COUNT(*) AS failures,
  COUNT(DISTINCT principal_ref) AS principals
FROM auth_events
WHERE event_time >= CURRENT_TIMESTAMP - INTERVAL '10 minutes'
  AND event_type = 'authentication.failure'
  AND reason_code = 'invalid_password'
GROUP BY source_ip
HAVING COUNT(DISTINCT principal_ref) >= 12
   AND COUNT(*) >= 20;
~~~

Numbers in this example are illustrative only, not universal thresholds. Tune for traffic, NAT, tenant, application type, and baseline. Production rules should exclude known health checks/retries, though every exclusion must have an owner, expiry, and audit trail.

### 7.4. Distributed spraying

When attackers use many IPs, group by other signals:

- Account cohort and timing.
- User-agent/client fingerprints with appropriate reliability.
- ASN, hosting provider, or proxy category.
- Password failure reason patterns.
- Request cadence and automation indicators.
- Device/automation signals from bot defense.

Do not build invasive fingerprints or collect unnecessary sensitive attributes. Hashing identifiers aids correlation but does not turn personal data into absolute anonymity.

### 7.5. Successful login after failure burst

A successful login after several failures can simply be a user finally entering the right password. It becomes far more suspicious when combined with:

- Multiple accounts simultaneously targeted.
- New or poor-reputation source/device.
- Repeated MFA denials prior to approval.
- High-privilege account.
- Recently changed recovery factor.
- Token issued with new scopes/audiences.

Detections should attach risk context to the principal/session rather than locking the account in every case.

## 8. Risk scoring and adaptive decisions

Risk scores aggregate multiple signals. Scores must be explainable, versioned, and calibrated—never a mysterious number making opaque decisions.

### 8.1. Signal groups

| Group | Example Signals | Meaning |
| --- | --- | --- |
| Credential | Failure velocity, token reuse, key rotation anomaly | Credential may be guessed or stolen |
| Device | New device, unmanaged, degraded posture | Client context changed |
| Network | New ASN, hosting/VPN, source reputation | Access origin differs from baseline |
| Behavior | New route/scope/resource, action velocity | Post-authentication behavior unusual |
| Identity | Privileged role, dormant account, recent recovery change | High potential impact |
| Protocol | Issuer/audience/origin mismatch, invalid signature | Potential protocol error or attack |
| Environment | Deployment/change window, service version | Operational context |

### 8.2. Example risk model

A simple model can sum weighted normalized signals:

\[
R = w_c C + w_d D + w_n N + w_b B + w_i I
\]

Where \(C\) is the credential signal, \(D\) is device, \(N\) is network, \(B\) is behavior, and \(I\) is identity impact; weights \(w\) are calibrated via data and policy. This is a conceptual framework, not a standard formula. Avoid double-counting multiple signals stemming from the same root cause.

### 8.3. Risk tiers and actions

| Tier | Example Determination | Action |
| --- | --- | --- |
| Informational | New device, but passkey and device posture are strong | Record, update baseline under control |
| Low | Isolated login failures | Light rate limiting, continue monitoring |
| Medium | Many failures and new source | Step-up MFA, additional challenge, throttle |
| High | Success after spraying, recovery change, and token anomaly | Revoke session/token family, require reauthentication, open case |
| Critical | Private key/API key abuse or confirmed admin takeover | Disable credential/workload, isolate, incident response |

Actions must match confidence and impact. Do not lock every account over a new IP; do not automatically revoke production certificates across workloads when telemetry is faulty.

### 8.4. Step-up instead of blanket blocks

For medium risk, require stronger authentication:

- Reauthenticate using a passkey or an independent factor.
- Verify device binding or managed device posture.
- Require approval for sensitive operations.
- Restrict scopes or temporarily block high-risk actions.
- Prompt the user to inspect and revoke unfamiliar sessions.

Step-up must be protected against MFA fatigue and phishing. If an attacker already controls the session or device, adding another OTP may not suffice.

## 9. Detection by credential type

### 9.1. Passwords

- Track failure velocity by principal, source, and cohort.
- Detect one source trying many accounts with a small password set.
- Detect one account targeted from many sources.
- Correlate successes with failure bursts and post-login actions.
- Track password resets/changes and immediate subsequent logins.
- Never store attempted passwords or plaintext passwords in telemetry.

### 9.2. MFA/TOTP/push

- Count challenges sent, approved, denied, timed out, and retried.
- Detect push bombing: multiple unapproved prompts preceding an approval.
- Detect OTP guessing and reuse within time steps per server policy.
- Correlate MFA factor enrollment/removal with device/network/session.
- Alert on recovery code usage, without logging the code.

### 9.3. Passkeys/WebAuthn

- Record credential references, RP ID/origin validation results, and user verification results.
- Detect challenge mismatches, wrong origins, wrong RP ID hashes, and unusual credential mappings.
- Track enrollment/removal and authenticator changes.
- Use the sign counter as an auxiliary signal consistent with the authenticator model.
- Do not log raw authenticator data, client data containing sensitive info, or private keys.

### 9.4. Tokens and sessions

- Record token family references, client, audience, scope, issued time, and refresh outcomes.
- Detect refresh token reuse according to authorization server semantics.
- Track session rotation, concurrent usage, and device binding changes.
- Correlate token usage after logout/password reset/credential revocation.
- Never log raw tokens, compact JWT strings, or cookies.

### 9.5. API keys and client secrets

- Associate key IDs with owners, clients, environments, scopes, and expirations.
- Track keys from new sources/ASNs/devices and new routes.
- Detect bursts, unusual volumes, and access outside historical patterns.
- Track key rotations, key overlaps, and old keys still in use.
- Never use raw keys as log fields or alert labels.

### 9.6. Certificates and workload identities

- Track issuers, serials/fingerprints, SANs/SPIFFE IDs, workloads, nodes, and expirations.
- Detect certificates appearing from mismatched workloads.
- Monitor issuance bursts, renewal failures, and attestation failures.
- Correlate workload deployments, service accounts, and secret reads.
- Alert when a terminated workload's credential continues to be used past the revocation SLA.

## 10. False positives and signal reliability

A poorly tuned detection system can lock out traveling users, break newly deployed services, or block partners behind changing NATs. Evaluate each signal's quality:

- **Novelty:** new to the principal, or merely new to the log pipeline?
- **Reliability:** is device identity cryptographically verified, or just derived from user-agent?
- **Coverage:** are telemetry sources complete, or is one region dropping events?
- **Specificity:** does the signal distinguish an attack from legitimate retries?
- **Impact:** if wrong, how many users/services could the action disrupt?

### 10.1. Contextual allowlists

Exceptions can be created for service accounts, health checks, or deployment pipelines, provided they:

- Assign an owner and rationale.
- Constrain principal, source, route, and duration.
- Have automatic expiration.
- Emit audit logs when created/modified.
- Undergo periodic review.
- Never allowlist entire ASNs or broad IP ranges just to silence alerts.

### 10.2. Analyst feedback

Record dispositions: true positive, false positive, benign expected change, duplicate, insufficient evidence. Use feedback to tune rules without blindly auto-learning every analyst disposition without review. Record the rule version and baseline at alert time for reproducibility.

## 11. Correlation and incident timelines

A single alert rarely suffices to understand an event. Construct timelines across principals, sessions, credential families, devices, and request traces.

Example:

| Time | Event | Meaning |
| --- | --- | --- |
| 09:01 | 28 invalid-password events across 19 accounts from one source cluster | Possible password spraying |
| 09:03 | Login success for a finance-privileged account | Credential may have been guessed or reused |
| 09:04 | MFA push denied multiple times then approved | Signs of fatigue or user confusion |
| 09:06 | New refresh token family created | New session established |
| 09:08 | Recovery contact updated | Potential persistence attempt |
| 09:10 | API calls export endpoint outside baseline | Suspicious post-login behavior |

Investigators need to inspect:

- Which credential was used and how it was verified.
- Which tokens/sessions were created from the login.
- The reliability of device, network, and location context.
- Subsequent factor/recovery/role changes.
- Which resources were accessed or what data may be affected.
- Whether revocation has propagated to gateways/downstream services.

## 12. Monitoring pipeline and detection architecture

~~~mermaid
flowchart LR
    S[IdP / API / Session / PKI / Workload events] --> C[Collector]
    C --> N[Normalize and redact]
    N --> Q[Event stream / SIEM]
    Q --> B[Baseline and correlation]
    B --> R[Rules / risk engine]
    R --> A[Alert and case management]
    A --> H[Human or SOAR response]
    H --> X[Step-up / revoke / contain]
    X --> F[Feedback and tuning]
    F --> B
~~~

### 12.1. Collectors and ingestion

- Use authenticated and encrypted transport.
- Identify event sources and protect against spoofing.
- Deduplicate events on source retries.
- Retain both event time and ingest time.
- Monitor event loss, lag, and schema versions.
- Separate security event pipelines from uncontrolled debug logs.

### 12.2. Normalization and redaction

Redact secrets before events enter shared streams. If a source accidentally logs an Authorization header, the collector must strip or mask it before indexing, alerting, and exporting. Do not wait for an analyst to notice before fixing it.

### 12.3. Detection and alerting

- Rules have ID, version, owner, severity, window, and rationale.
- Alerts carry principal references, time ranges, evidence references, and recommended actions.
- Group related events into a single case.
- Deduplicate repeated alerts.
- Rate-limit alerts with controlled suppression windows.
- Do not suppress an alert merely because it fires frequently; it might be an ongoing attack.

### 12.4. SOAR and automation

Automation can enforce step-up, revoke sessions, or disable credentials, but requires guardrails:

- Check confidence and blast radius.
- Provide dry-run modes for new rules.
- Require approval for broad or irreversible actions.
- Actions must be idempotent and audited.
- Provide rollback/recovery paths.
- Never allow untrusted alert payloads to drive dangerous commands or queries.
- Never auto-lock emergency admin accounts on a single weak signal.

## 13. Privacy and protecting telemetry

Credential monitoring can contain personal data: IPs, devices, locations, user-agents, account references, work schedules, and access behavior. Excessive collection creates privacy risks and increases blast radius if the SIEM is compromised.

Principles:

- Purpose limitation: collect data only to protect accounts/workloads.
- Data minimization: prefer stable references, reason codes, and aggregates over full payloads.
- Pseudonymization: hash/HMAC identifiers with managed keys; remember data can still be linkable.
- Retention: set durations aligned with purpose, investigation, and legal requirements; delete/aggregate upon expiry.
- Access control: separate roles for analysts, administrators, auditors, and exports.
- Encryption: protect data in transit and at rest.
- Auditing: record who accesses or exports security telemetry.
- Segregation: do not use authentication telemetry to surveil employees outside disclosed purposes.

Never log raw passwords, OTPs, recovery codes, bearer tokens, refresh tokens, session cookies, private keys, or secret manager responses. IPs/geolocation are not absolute truth; store confidence and avoid using them as sole evidence.

## 14. Java: event schema and risk evaluation

The Java example illustrates creating a redacted event and evaluating several signals. Production systems should use standardized schemas/versions, clock injection, immutable events, and a tested policy engine.

~~~java
public record CredentialEvent(
    String eventId,
    Instant eventTime,
    String eventType,
    String outcome,
    String principalRef,
    String principalType,
    String credentialRef,
    String credentialType,
    String clientId,
    String audience,
    Set<String> scopes,
    String sessionRef,
    String deviceRef,
    String sourceNetworkRef,
    String reasonCode,
    String requestId
) {}

public record RiskSignal(
    String name,
    int score,
    String evidenceRef
) {}

public record RiskDecision(
    int score,
    String level,
    List<RiskSignal> signals
) {}
~~~

The event schema has no `rawCredential` or `authorizationHeader` field. `credentialRef` must be a safe ID/fingerprint, not a value usable for authentication.

### 14.1. Illustrative rule evaluation

~~~java
RiskDecision evaluate(LoginContext context, AuthHistory history) {
    List<RiskSignal> signals = new ArrayList<>();

    if (history.failedAttemptsForPrincipal(context.principalRef(), Duration.ofMinutes(10)) >= 8) {
        signals.add(new RiskSignal(
            "principal_failure_velocity", 25, history.failureEvidenceRef()
        ));
    }

    if (history.distinctPrincipalsFromNetwork(context.sourceNetworkRef(),
            Duration.ofMinutes(10)) >= 12) {
        signals.add(new RiskSignal(
            "network_password_spray_pattern", 35, history.networkEvidenceRef()
        ));
    }

    if (context.isNewDevice() && !context.deviceIsManaged()) {
        signals.add(new RiskSignal(
            "new_unmanaged_device", 20, context.deviceEvidenceRef()
        ));
    }

    if (history.hasRecentRecoveryChange(context.principalRef(),
            Duration.ofHours(24))) {
        signals.add(new RiskSignal(
            "recent_recovery_change", 30, history.recoveryEvidenceRef()
        ));
    }

    int score = signals.stream().mapToInt(RiskSignal::score).sum();
    String level = score >= 70 ? "HIGH"
        : score >= 40 ? "MEDIUM"
        : score >= 15 ? "LOW"
        : "INFO";

    return new RiskDecision(Math.min(score, 100), level, List.copyOf(signals));
}
~~~

Thresholds are illustrative only. Production needs:

- Avoiding double-counting correlated signals.
- Separating principal type, tenant, application, and role.
- Accounting for source data quality/confidence.
- Suppression, cooldowns, and alert rate limits.
- Versioning rules/weights and storing evidence references.
- Never using a standalone score for broad account lockouts.
- Protecting the history store and auditing all automated responses.

### 14.2. Illustrative response policy

~~~java
void applyDecision(RiskDecision decision, AuthenticationContext auth) {
    switch (decision.level()) {
        case "HIGH" -> {
            sessionService.revokeRelatedSessions(auth.principalRef());
            stepUpService.requireFreshStrongAuthentication(auth.principalRef());
            incidentService.openCase(decision, auth.safeEvidence());
        }
        case "MEDIUM" -> {
            stepUpService.requireAdditionalVerification(auth.principalRef());
            rateLimiter.tightenForPrincipal(auth.principalRef());
        }
        case "LOW" -> monitoring.recordForCorrelation(decision, auth.safeEvidence());
        default -> monitoring.recordBaselineObservation(decision, auth.safeEvidence());
    }
}
~~~

This is pseudocode, not a recommended policy to apply verbatim. Session revocation must scope exact sessions/token families; step-up must avoid MFA fatigue; all actions must be idempotent, audited, and offer legitimate user recovery paths.

## 15. Illustrative queries and dashboards

KQL-style query example to find sources attempting many accounts:

~~~text
AuthEvents
| where TimeGenerated > ago(10m)
| where EventType == "authentication.failure"
| where ReasonCode == "invalid_password"
| summarize
    FailureCount = count(),
    PrincipalCount = dcount(PrincipalRef)
  by SourceNetworkRef, bin(TimeGenerated, 5m)
| where FailureCount >= 20 and PrincipalCount >= 12
| order by FailureCount desc
~~~

Example query finding successful logins following a failure burst per principal:

~~~text
let Failures =
    AuthEvents
    | where TimeGenerated > ago(30m)
    | where EventType == "authentication.failure"
    | summarize FailureCount = count()
      by PrincipalRef, SourceNetworkRef;
AuthEvents
| where TimeGenerated > ago(30m)
| where EventType == "authentication.success"
| join kind=leftouter Failures on PrincipalRef
| where FailureCount >= 5
| project TimeGenerated, PrincipalRef, SourceNetworkRef,
          DeviceRef, ClientId, FailureCount, RequestId
~~~

Queries must be tailored to your actual schema, event-time semantics, and engine. Joining solely on principal can yield false positives if failures came from a legitimate user; add source/device/time correlation and verify event ordering.

Dashboards should include:

- Authentication successes/failures by principal type, client, tenant, and method.
- Password spray/stuffing candidates by source cluster and account cohort.
- MFA deny/timeout/approve sequences.
- New devices/networks and risk distributions.
- Token refresh/reuse, session create/revoke, and audience/scope novelty.
- API key/certificate/workload issuance and usage anomalies.
- Recovery/factor changes preceding sensitive actions.
- Detection latency, event loss, false positive rate, and analyst dispositions.
- Automated response counts, rollbacks, and support impact.

Do not use raw emails, IPs, or tokens as high-cardinality labels unnecessarily. Dashboards should expose personal info only to authorized groups.

## 16. Anomaly response playbooks

### 16.1. Password spraying or credential stuffing

1. Identify the account cohort, source cluster, application, and time window.
2. Rate limit or challenge suspicious traffic; avoid locking legitimate accounts en masse.
3. Check login successes following failure bursts and subsequent actions.
4. For accounts showing signs of takeover, revoke sessions/token families and require strong authentication.
5. Check password resets, MFA enrollments, recovery contacts, and API access.
6. Coordinate with bot defense, IdP, and support to reduce impact.

### 16.2. MFA fatigue

1. Count push denies/timeouts and identify targeted accounts.
2. Contact the user via a trusted channel if a suspicious login succeeded.
3. Revoke new sessions and require reauthentication with a phishing-resistant method.
4. Review factor enrollments and recovery changes.
5. Tune policies to prevent repeated push prompts and provide a mechanism to report unfamiliar prompts.

### 16.3. Refresh token reuse or session anomalies

1. Verify refresh token rotation semantics and potential races from legitimate clients.
2. Inspect token family, client/device, source network, and event ordering.
3. If reuse is confirmed, revoke the related token family/sessions.
4. Force user/workload reauthentication and audit accessed resources.
5. Inspect client storage, malware, logs, and token propagation.

### 16.4. Workload/API key anomalies

1. Identify key ID/principal, scope, audience, source workload, and secret paths.
2. Compare against deployment/change events and baselines.
3. Temporarily restrict scopes/rates or isolate workloads based on risk.
4. Rotate/revoke keys or certificates if evidence of compromise exists.
5. Inspect secret manager audits, KMS operations, and downstream APIs.
6. Redeploy workloads from trusted images and verify identities.

## 17. Measuring detection quality

A detection system must be measured like an operational product:

| Metric | Meaning |
| --- | --- |
| Precision | Ratio of investigated alerts confirmed as suspicious |
| Recall/coverage | Ratio of attack simulations or known incidents detected |
| False positive rate | Ratio of benign events mislabeled |
| Detection latency | Time from first event to alert |
| Response latency | Time from alert to containment |
| Event completeness | Percentage of required events ingested |
| Rule health | Rules executing cleanly without schema errors or stale data |
| Analyst workload | Case volume and handling time by severity |
| Containment effectiveness | Extent to which credentials/sessions are blocked post-action |

Precision/recall must be defined over labeled datasets and clear time windows. An alert closed as a false positive does not automatically mean the rule is useless; evidence may have been missing or the analyst lacked sufficient context.

### 17.1. Detection testing

- Replay anonymized event fixtures to validate rules.
- Generate synthetic events for brute force, spraying, refresh reuse, and workload anomalies.
- Test negative cases such as crowded NATs, deployments, travel, VPNs, and client retries.
- Chaos-test event delays, duplicates, out-of-order events, and source outages.
- Verify redaction using fake secret canaries, never real credentials.
- Measure detection latency and alert deduplication.
- Review thresholds and exclusions after every incident or major release.

## 18. Common design mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Counting failures only by IP | Misses distributed attacks, locks NAT users | Correlate principal, source cluster, device, and time |
| Treating every login from a new country as compromise | False positives from VPNs/travel | Use location as a confidence-weighted signal |
| Logging raw passwords/tokens/OTPs | SIEM becomes a credential store | Redact at source/collector and test |
| Not separating users and workloads | Skewed baselines, noisy alerts | Separate principal types and baselines |
| Alerting on every token use | Alert fatigue | Monitor semantics, audience, sender binding, and behavior |
| Using opaque scores | Analysts cannot explain decisions | Evidence, weights, versions, and reason codes |
| Auto-locking accounts on weak signals | Broad disruption, attackers can DoS users | Step-up, rate limits, and confidence thresholds |
| Baselines learning from incidents | Attackers poison baselines | Exclude incidents, review drift, version baselines |
| Not monitoring event loss | Detections miss activity silently | Completeness/lag monitoring |
| Exclusions without expiry | Attackers hide in allowlists | Owner, scope, TTL, and review |
| Overly broad SIEM access | Exposes behavior and personal data | RBAC, encryption, auditing, and retention |
| SOAR commands built from alert payloads | Injection or out-of-scope actions | Schema validation, allowlisted actions, approval |
| Not correlating factor/recovery changes | Misses post-takeover persistence | Link auth, recovery, session, and privilege events |
| Revoking only at the IdP | Tokens/sessions remain active downstream | End-to-end revocation propagation |
| Not checking client retries | False positive token reuse | Model concurrency and idempotent client behavior |

## 19. Credential anomaly test matrix

| Scenario | Expected Result |
| --- | --- |
| User mistypes password a few times | Not automatically treated as account takeover |
| One source tries a few passwords across many accounts | Spraying rule detects by distinct principals and window |
| Many sources try the same account | Correlation detects distributed guessing |
| Login success after failure burst and MFA denials | Risk rises, alert generated with evidence |
| Multiple MFA pushes denied then approved | Fatigue pattern detected |
| Consecutive invalid OTPs on one account | Rate limit/challenge and audit |
| Passkey origin or RP ID mismatch | Authentication validator rejects; anomaly event recorded |
| Passkey enrollment after unusual recovery | Correlates factor change with recovery/login |
| WebAuthn counter does not increment on synced authenticator | Compromise not concluded from counter alone |
| Old refresh token reused under rotation policy | Token family revoked and case opened |
| Two concurrent legitimate refresh requests | Not labeled compromise when concurrency is policy-supported |
| Access token has wrong audience | Authentication/resource validation rejects, not just anomaly alert |
| Dormant API key suddenly calls admin endpoint | Risk rises and alerts |
| Certificate used from a different workload | Identity/policy denies and anomaly is recorded |
| Workload requests out-of-baseline scope | Policy denies or triggers step-up/approval per rule |
| Secret manager read burst | Alert by principal/path and workload context |
| CI from fork requests production credentials | Federation policy denies and audits |
| Terminated workload still uses credentials | Revocation SLA alert and containment |
| User legitimately changes devices | Risk adjusted via device enrollment/step-up, avoids lockout |
| VPN changes IP | Compromise not concluded from IP alone |
| Late or out-of-order events | Correlation uses `event_time` and `ingest_time`, avoids mismatching |
| Duplicate event | Ingestion deduplicates by event ID |
| Log contains secret canary | Redaction test catches it before SIEM ingestion |
| Rule disabled or threshold altered | Administrative audit and alert |
| SOAR revokes same incident multiple times | Idempotent action, no duplicate side effects |
| Analyst marks false positive | Feedback recorded, rule tuning reviewed/versioned |
| Sudden baseline drift | Change review catches it, no blind auto-learning |

### Hands-on scenario

A company has 8,000 accounts. Within 12 minutes, telemetry records 1,600 password failures across 900 accounts from multiple cloud IPs. Three accounts have login successes; one of those accounts then receives 14 MFA pushes, 12 denials, and 2 timeouts before approving. Over the next 5 minutes, that account creates a new refresh token, adds a recovery email, and calls a data export API. Concurrently, a legitimate service account shows a secret read burst due to a new deployment.

**Requirement:** triage, investigate, and respond without disrupting the entire company.

**Analysis approach:**

1. Classify the password failures as candidate distributed spraying/stuffing; correlate by account cohort, IP/ASN, client, and cadence rather than individual IP alone.
2. Prioritize the three accounts with login successes; the account with MFA denials/timeouts before approval and recovery changes is high risk.
3. Revoke sessions/token families of the suspected compromised account, enforce phishing-resistant reauthentication, and audit export activity.
4. Temporarily restrict export endpoints or require step-up/approval for at-risk accounts; do not lock all 8,000 accounts.
5. Inspect recovery email, factor enrollments, and new sessions; recover the account via trusted channels if compromise is confirmed.
6. For the service account, verify deployment ID, workload identity, secret paths, and change approval. If legitimate deployment, update baseline with an owner; otherwise, restrict/revoke credentials and isolate the workload.
7. Preserve the audit timeline without exporting raw tokens/OTPs into cases.
8. Tune detections for distributed sources, MFA fatigue, post-login recovery changes, and service deployment context; measure false positives and latency afterward.

## 20. Self-check questions

1. **What is a credential anomaly?** Behavior in issuing, verifying, or using a credential that deviates significantly from baseline/policy and requires evaluation.
2. **Does an anomaly equate to compromise?** No. It is a signal; context, evidence, and response policies are required.
3. **Why is counting failures only by IP insufficient?** Attackers can distribute across IPs, while many legitimate users can share NAT/VPNs.
4. **Should credential telemetry contain raw tokens or OTPs?** No. Use safe references/fingerprints and reason codes.
5. **How does password spraying differ from brute force?** Spraying tries a few passwords across many accounts; brute force typically concentrates many attempts on one account or credential.
6. **Why does a login success after a failure burst need correlation?** A user might simply type correctly after errors; risk increases when paired with source/device novelty, MFA anomalies, or sensitive actions.
7. **Is refresh token reuse always an attack?** No. Rotation semantics, concurrency, retries, and client behavior must be considered.
8. **What should a risk score decide?** It supports selecting step-up, rate limiting, revocation, or investigation based on severity and confidence; it does not replace protocol validation.
9. **Can baselines be poisoned?** Yes. Exclude incidents, version baselines, and review drift.
10. **How must monitoring protect privacy?** Purpose limitation, data minimization, pseudonymization, retention, RBAC, encryption, and auditing.

**Key Takeaway:** Detect credential anomalies by combining structured telemetry from IdPs, MFA, passkeys, tokens/sessions, APIs, PKI, secret managers, and workload platforms. Normalize principals, credential references, timestamps, and context; build baselines by role/environment; correlate event sequences instead of trusting single signals. Risk scores must be explainable, responses proportional to confidence and impact, and telemetry protected from storing raw secrets or unnecessary personal data.
