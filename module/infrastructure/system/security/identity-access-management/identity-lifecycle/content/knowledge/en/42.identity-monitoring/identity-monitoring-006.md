# Failed Login Spike in Identity Monitoring and IAM Lifecycle Management

A **failed login spike** is a situation where the volume or rate of unsuccessful authentication events rises anomalously compared to the **appropriate baseline for an application, account group, access source, or time period**. It is a critical signal in **Identity monitoring**, as it can relate to password spraying, brute force, credential stuffing, MFA failures, or a post-deployment misconfiguration.

However, **not every spike in failures is an attack**. An application whose service account password was rotated while still sending the old credential can generate thousands of failed logins. An SSO deployment with a misconfigured redirect URI can likewise cause simultaneous failures. Accurate analysis requires **identifying where failures originate, which subjects are affected, distribution patterns, and system changes**, rather than blindly locking every account.

For example, the IAM system observes 1,200 failed logins between 09:00 and 09:05 where the baseline is only a few dozen. If failures spread across hundreds of usernames at low frequency per account, it may be **password spraying**. If all 1,200 come from a deployment job using one service account with error `invalid_client`, the cause may be **unsynchronized secret rotation**. Both create spikes, yet require completely different responses.

This lesson belongs to the **Identity monitoring** chapter, within module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. Its content connects **Joiner–Mover–Leaver (JML)** identity lifecycle governance—from proofing, account creation, and permission provisioning to review, locking, and revocation—with **IdP, SSO, SCIM, RBAC/ABAC, service accounts, sessions/tokens, auditing, and reconciliation** to reduce residual access.

## 1. What Is a Failed Login Spike and How Does It Differ from Related Phenomena?

| Term | Meaning | Illustrative Indicator |
|---|---|---|
| **Failed login spike** | Sharp surge in failure count or rate within a window | 500 errors/5 min vs baseline of 20 |
| **Brute force** | Trying many credential combinations to guess a secret | Many errors concentrated on one account |
| **Password spraying** | Trying common passwords across many identities | Many usernames, few attempts/account |
| **Credential stuffing** | Using credentials obtained from another source | Many user/password pairs, potentially distributed |
| **MFA fatigue** | Sending repeated MFA challenges hoping user accepts | Many denied/expired challenges |
| **Account lockout spike** | Many accounts locked by policy | Lockouts rising after auth failures |
| **SSO/federation failure** | Broken federated authentication flow | Redirect, assertion, or metadata error |
| **Service credential drift** | Workloads continue using old keys/secrets | `invalid_client` after rotation |
| **Availability incident** | Auth infrastructure failures causing errors | Many 5xx/timeout requests |

**A failed login spike is an indicator requiring investigation**, not an automatic conclusion that credentials are compromised. Conversely, a slow, spread-out attack may **produce no sharp spike** if relying strictly on total-count thresholds.

## 2. Log Sources to Collect

A failed login can occur before or after reaching the IdP:

- **IdP/Directory:** username/account ID, authentication result, error type, method, MFA, lockouts.
- **SSO/Relying Party (RP):** SAML/OIDC requests, callback failures, sessions, target app.
- **OAuth authorization server:** `invalid_client`, `invalid_grant`, token issuance and refresh errors.
- **API gateway/resource server:** token validation failures or rejected requests, though not every `401` should be equated with "password login failed."
- **PAM/privileged access:** failures when activating or authenticating privileged accounts.
- **VPN/VDI/device access:** login outcomes from devices, environments, and access points.
- **HRIS/JML:** account lifecycles and Joiner/Mover/Leaver timestamps.
- **SCIM/provisioning:** account, group, and status changes plus connector errors.
- **Secrets manager/CI-CD:** rotations, credential retrievals, and related workload configurations.
- **Network/security telemetry:** IP reputation, proxy, rate-limit, and WAF signals if available.

**A single source rarely reflects the full authentication journey.** For instance, a SaaS app may have local logins bypassing SSO, or an API client may use `client_credentials` with no interactive human.

## 3. Classify Failures Before Counting

Do not lump every error into a single counter. Distinguish at minimum:

| Error Group | Example Reason Codes | What to Infer |
|---|---|---|
| Incorrect credential | `BAD_PASSWORD`, `invalid_credentials` | Typo, spray, or stale secret |
| Ineligible account | `USER_DISABLED`, `ACCOUNT_EXPIRED` | Potentially JML-related or post-Leaver attempt |
| Account locked | `ACCOUNT_LOCKED` | Lockout policy or attack |
| MFA failure | `MFA_DENIED`, `MFA_TIMEOUT` | Potential fatigue or device issue |
| Federation/OIDC | `invalid_request`, redirect mismatch | Likely configuration error |
| OAuth client | `invalid_client` | Secret, certificate, or client auth |
| OAuth grant | `invalid_grant` | Invalid code/refresh token, not necessarily password |
| Policy/conditional access | `DEVICE_NONCOMPLIANT` | Policy denial, not synonymous with brute force |
| Infrastructure | Timeout, 5xx, IdP unavailable | Availability/config incident |
| Rate-limit | Throttle/challenge | Control may be actively working |

Code names are **examples**, not a universal vendor taxonomy. When aggregating, map errors by **auth stage and cause** to curb false alarms.

## 4. Building Proper Baselines

A baseline represents expected activity derived from sufficiently reliable historical data. Never apply the same threshold to an employee portal, an OAuth token endpoint, and administrative accounts.

Analysis dimensions may include:

1. **Application/endpoint**: ERP login, IdP sign-in, VPN, OAuth token.
2. **Account or principal**: specific user, service client, privileged identity.
3. **Source**: IP, ASN, network, minimized device fingerprint.
4. **Tenant and environment**: production, staging, partner tenant.
5. **Outcome type**: bad password, MFA failure, disabled account, IdP outage.
6. **Time**: business hours, shifts, holidays, batch schedules.
7. **Success pattern**: how many successes accompany the failures.
8. **Peer group**: accounts sharing similar functions and auth flows.

For example, a batch job running every 30 minutes can steadily emit errors when a secret expires; a public portal has diurnal traffic swings. Compare against **that specific flow's baseline** instead of summing everything against one global average.

## 5. Methods to Detect a Spike

### Windowed Counts

Simple formula:

\[
F_{w}(t)=\#\{\text{failed auth events in window }[t-w,t]\}
\]

Where `w` is the observation window. Compare `F_w` against an absolute threshold or historical baseline.

### Failure Rate

\[
R_{\mathrm{fail}}=\frac{\text{failed attempts}}{\text{total authentication attempts}}
\]

Rates separate traffic-volume growth from abnormal error surges, yet **small denominators** introduce noise. An account with two logins that both fail has a 100% rate without necessarily indicating a major incident.

### Baseline Deviation

Illustrative approaches include `observed / expected` or normalized scores against historical distributions. Account for **time cycles, outliers, drift, and missing data**. Never assume login data follows a normal distribution.

### Unique Accounts and Unique Sources

```text
failed_count
unique_subjects
unique_source_ips
failures_per_subject
failures_per_source
success_after_failures
reason_code_distribution
```

Two windows each showing 500 failures can be completely different: **one IP probing 500 accounts** vs **one service account failing 500 times** require different investigations.

## 6. Illustrative Threshold Framework

| Condition | Interpretation Direction | Initial Action |
|---|---|---|
| Many failures on one account quickly | Suspected credential guessing or misconfigured client | Check source, account type, logs |
| Many accounts from a single source | Suspected password spray | Correlate username dispersion and rate-limit |
| Many sources probing one account | Distributed attack or user with multiple failing devices | Analyze IP/ASN/device and MFA |
| Failure rate rises alongside IdP 5xx | Infrastructure error | Escalate availability and check service health |
| `invalid_client` after deployment | Secret/client configuration drift | Check changes and rotations |
| MFA denies rise after password successes | MFA fatigue or push loop | Protect user and investigate |
| Leaver account repeatedly probed | Persistence attempt or stale cached credential | Confirm deny and triage source |
| Failures followed by success | Possible successful credential guess | Prioritize investigating the success and session |

**Do not treat these rows as fixed production thresholds.** Organizations must calibrate to risk appetite, baselines, resources, and data source quality.

## 7. Detection and Response Flow Diagram

```mermaid
flowchart TD
    A[IdP, RP, OAuth, VPN, PAM logs] --> B[Normalize reasons and identity IDs]
    B --> C[Window counts + behavioral baselines]
    C --> D[Correlate source, subject, app, JML]
    D --> E{Risk and evidence}
    E -->|Config/availability issue| F[Service owner + ops incident]
    E -->|Suspicious credential attack| G[Security triage + containment]
    E -->|Unclear| H[Investigate with SLA]
    F --> I[Fix config / rotate credential / verify]
    G --> J[Rate-limit, MFA protection, revoke if needed]
    H --> K[Enrichment and verification]
    I --> L[Readback + logs + closure]
    J --> L
    K --> L
```

**Detection, triage, containment, and verified closure are four distinct phases.** An alert disappearing after raising a threshold does not prove the root cause was fixed.

## 8. Password Spraying and Credential Stuffing Patterns

**Password spraying** typically targets many accounts with a limited number of tries per account to evade per-user lockout thresholds. Consequently, detectors counting only **failures per account** will miss it.

Combined indicators:
- Many distinct usernames sharing similar failure reasons.
- Low-rate attempts spread over extended windows.
- One or more network sources with correlated traffic structures.
- Overlapping target apps/endpoints or unusual user-agents.
- Occasional success after a string of failures.
- Multiple accounts locking out in the same period.

**Credential stuffing** may replay leaked credential pairs across distributed sources. Inspect both **unusual successes**, issued tokens/sessions, post-login actions, and MFA outcomes; watching `LOGIN_FAILED` alone misses attackers succeeding on the first try.

Defensive training does not require generating real attack traffic. Use simulated logs and authorized test environments to evaluate detectors.

## 9. MFA Failed Login Spikes

MFA failures signal differently from password failures:

| Phenomenon | Possible Explanation |
|---|---|
| Multiple pushes denied | User did not initiate, push fatigue |
| Multiple prompts timed out | User lost device or client loop |
| Repeated wrong OTP | Clock drift, typo, or phishing |
| Passkey/WebAuthn failures | Origin mismatch, device/cert, or browser issue |
| Rising enrollment failures | Rollout bug or recovery process issue |
| MFA succeeds after many denials | User may have been tricked into approving |

When many pushes hit an account, **mitigate MFA fatigue** and guide users to verify requests before approving. Do not treat an MFA success as proof of valid access if signals indicate the attacker holds the password.

For privileged rights, consider **phishing-resistant methods** and post-success session evaluation. Never expose OTPs/seeds or recovery codes in logs/alerts.

## 10. OAuth Clients and Service Identities

Service/machine identities do not log in like humans. Failed token requests can spike when:

- A client secret rotated yet the app holds the old value.
- A client certificate expired or the trust chain changed.
- Workload federation issuer/subject/audience no longer match.
- A managed identity lost its resource binding.
- The authorization server changed endpoints or policies.
- A CI/CD runner rolled back to an old configuration.
- A secret leaked and outsiders try using it.
- A service principal retired yet old jobs keep running.

**Do not handle a bot's `invalid_client` by pushing MFA to an employee.** Identify `clientId`, `workloadId`, owner, credential reference, deployment, and token endpoint. After fixing, verify the old credential is no longer used outside purpose, roles/ACLs are not over-scoped, and retired principals are not accidentally re-provisioned.

## 11. JML Joiner: Spikes During Onboarding

During **Joiner**, new users can trigger failures from incomplete MFA enrollment, first-time password typos, pre-start-date attempts, or unsynced SaaS accounts.

Distinguish:
1. **Login before start date**: proper policy denial, potentially repeated as users try.
2. **Missing MFA enrollment**: never weaken protections arbitrarily.
3. **Provisioning delay**: target account unready despite IdP account existing.
4. **Identity correlation mismatch**: wrong or duplicate account created.
5. **Role not yet granted**: authorization deny, not authn failure.
6. **High-volume onboarding wave**: expected spike after large hiring cohorts.

Store HR effective dates, provisioning operations, IdP status, and target readback. **Never unlock permissions prior to effective dates just to reduce failed login counts.**

## 12. JML Mover: Spikes After Role Transfers

When users change groups or apps:
- Old groups/roles revoke, causing legitimate rejections on some requests.
- App retains old SSO config or misses new claims.
- Old sessions require re-authentication.
- New permissions have not yet propagated through SCIM connectors.
- Conditional access shifts due to device tier or scope.

If many Movers trigger rising login failures during a reorganization, inspect **mappings and policy versions** before jumping to an attack verdict.

However, **Movers still accessing old permissions is a separate anomaly requiring investigation**. If the ERP API still returns `PERMIT invoice.approve` after someone leaves Finance, login success is not reassuring; monitor authorization at resource servers and clean up **residual entitlements**.

## 13. JML Leaver: Failures May Indicate Working Controls

A Leaver unable to log in is usually the desired outcome. Yet persistent attempts post-departure can indicate:
- Former employee attempting access.
- Devices/apps holding cached auto-login credentials.
- Old jobs using personal accounts.
- Attackers holding leaked credentials.
- Wrong lifecycle data or account correlation.

Coordinated checks:
- IdP denies new logins.
- Refresh tokens do not mint new access tokens against policy.
- RP/local sessions cannot execute revoked operations.
- Secondary/privileged accounts and personal API keys are handled.
- SCIM disable and target entitlement removal read back.
- API negative authorization tests per SLA.

**SCIM `active=false` does not prove all sessions and access tokens are dead.** Post-Leaver, what matters is not merely **new login failures** but **zero remaining out-of-policy runtime access**.

## 14. Account Lockout and Denial-of-Service Risks

Lockout counters password guessing yet can be abused to **lock out legitimate users en masse**. When detectors spot a failed login spike:

1. Check whether lockouts are rising and who is impacted.
2. Separate credential attacks from misconfigured apps using old secrets.
3. Review rate limiting and CAPTCHA/challenges where appropriate.
4. Protect privileged accounts and emergency recovery paths.
5. Avoid automatically locking all identities behind a shared IP.
6. Consider step-up or phishing-resistant authentication.
7. Maintain secure account recovery resistant to social engineering.
8. Measure impact on users and services.

**Do not fix one lockout threshold for every account.** Sensitivity depends on identity type, app, and threat model. Machine accounts serving many jobs require different protections from human accounts.

## 15. Link to Adaptive Authentication

A failed login spike can feed **risk-based/adaptive authentication**, yet should not dictate the entire outcome alone.

Examples:
- Low risk, a few typos: allow retries within bounded protections.
- Attempt from new device with multiple MFA denials: require step-up, alert, or block per policy.
- Locked/Leaver account: deny on lifecycle; never let MFA validate it.
- Shared NAT IP with many users: verify source quality before blocking.
- Service account with `invalid_client`: investigate secret/trust; no human challenge.

**Adaptive authentication does not replace RBAC/ABAC.** Even when step-up succeeds, APIs must still reject unauthorized actions.

## 16. Identity Correlation and Source Confusion

One person may hold:
- Standard and privileged accounts.
- Local SaaS user and IdP identity.
- Related contractor and partner accounts.
- Multiple sessions across devices.

Never match solely on display name or email if IDs can change or recycle. Better keys include **issuer, tenant, source account ID, normalized identity ID, client ID, and event time**.

For failed logins, **the username entered by the requester may not belong to the true owner**. Never blame employees simply because their names appear in failed requests. Distinguish **claimed identifier** from **authenticated subject**; many failures occur before any identity is verified.

## 17. Event Schema and Log Example

A normalized record should contain:

| Field | Meaning |
|---|---|
| `eventId` | Unique ID, deduplication |
| `eventTime`, `ingestedAt` | Event occurrence and log ingestion times |
| `sourceSystem`, `authFlow` | IdP, SSO, OAuth, VPN, local app |
| `claimedAccountRef` | Reference to attempted username |
| `resolvedSubjectId` | Identity ID if reliably mapped |
| `clientId`, `workloadId` | Client or workload if machine |
| `tenantId`, `environment` | Access boundaries |
| `sourceNetworkRef` | Minimized network metadata |
| `deviceRef` | Device metadata if available |
| `failureCategory` | Bad credential, MFA, policy, outage |
| `reasonCode` | Internal detail code |
| `mfaOutcome` | Challenge result if relevant |
| `policyVersion` | Enforced authentication rule |
| `sessionRef`, `requestId` | Redacted correlation |
| `lifecycleState` | Joiner, Mover, Leaver, or Active |
| `riskTier` | Policy-defined priority level |
| `correlationId` | Cross-source log linkage |

Example:

```json
{
  "eventId": "authfail-demo-1042",
  "eventTime": "2026-11-23T03:00:00Z",
  "sourceSystem": "idp-prod",
  "authFlow": "interactive-login",
  "claimedAccountRef": "user-ref-42",
  "resolvedSubjectId": null,
  "tenantId": "tenant-a",
  "failureCategory": "BAD_CREDENTIAL",
  "reasonCode": "INVALID_PASSWORD",
  "sourceNetworkRef": "net-ref-7",
  "requestId": "req-demo-10",
  "riskTier": "UNDETERMINED"
}
```

Data is purely **illustrative**. Never log attempted passwords, OTPs, tokens, cookies, or secrets. `resolvedSubjectId=null` can be right by design when a request has not proved an identity.

## 18. Correlating Login Failures and Successes

**Success immediately following many failures** can be a higher-risk signal than failures alone. Investigation steps:

1. Find failures by actor/claimed account/source/context.
2. Check nearby successes using **authenticated identity IDs**.
3. Check MFA success, device trust, and session issuance.
4. Inspect post-success actions: role changes, secret reads, data exports.
5. Compare sources/user-agents without treating them as identity proof.
6. Check event risk, conditional access, and token grants.
7. Cross-reference known maintenance/onboarding/rotation events.
8. If compromise is substantiated, handle sessions/tokens and credentials.
9. Record evidence and notify owners/incident commanders.

Do not automatically attribute a post-failure success to an attacker; a real user may have succeeded after a typo. Triage requires **source trust and post-login behavioral traces**.

## 19. Illustrative SQL for Detecting Rising Failures

Assume a warehouse stores normalized table `authentication_events`:

```sql
-- Illustrative SQL; window syntax varies by database engine.
SELECT
    source_system,
    tenant_id,
    COUNT(*) AS failed_attempts,
    COUNT(DISTINCT claimed_account_ref) AS distinct_claimed_accounts,
    COUNT(DISTINCT source_network_ref) AS distinct_sources
FROM authentication_events
WHERE outcome = 'FAILURE'
  AND event_time >= :window_start
  AND event_time < :window_end
GROUP BY source_system, tenant_id;
```

Compare results against baselines for the **same application, tenant, time slice, and event category**. Thresholds are configured by risk with adequate historical data rather than arbitrary fixed numbers.

Query detecting sources probing multiple accounts:

```sql
SELECT
    source_system,
    source_network_ref,
    COUNT(*) AS failures,
    COUNT(DISTINCT claimed_account_ref) AS targeted_accounts
FROM authentication_events
WHERE outcome = 'FAILURE'
  AND failure_category = 'BAD_CREDENTIAL'
  AND event_time >= :window_start
  AND event_time < :window_end
GROUP BY source_system, source_network_ref
HAVING COUNT(DISTINCT claimed_account_ref) >= :account_threshold;
```

While useful for alerting, one IP may be a **NAT/proxy shared by many legitimate users**. Inspect devices, clients, timing, reputation, and rate patterns before blocking.

## 20. Distinguishing Attacks from Configuration Errors

| Indicator | Suspected Attack | Suspected Config/Availability |
|---|---|---|
| Many usernames, credential failures | Password spraying/stuffing | Less common |
| One service client, continuous `invalid_client` | Leaked key being probed | Mismatched secret/certificate |
| Spike right after deployment | Potential simultaneous exploit | Mapping/redirect/secret rotation bug |
| Many 5xx/timeouts at IdP | Potential DoS | Service unavailability |
| Many MFA denials on one user | Suspected MFA fatigue | App loop or repeated user clicks |
| Distributed sources probing one user | Distributed guessing | Multiple clients caching old password |
| Success + rapid MFA/role changes | Suspected account takeover | Legitimate changes can occur |
| SSO metadata change ticket at same time | Possible coincidence | Suggests federation misconfiguration |

**Temporal coincidence with a change does not prove the change caused it.** Verify before/after states, failure reasons, affected populations, and execution-system evidence.

## 21. Step-by-Step Triage Playbook

```mermaid
flowchart TD
    A[Alert: Failed login spike] --> B[Verify log coverage, timestamps, duplicates]
    B --> C[Separate app, reason, identity type, source]
    C --> D[Correlate baseline, changes, JML, MFA]
    D --> E{Credible compromise indicators?}
    E -->|Yes| F[Contain per incident runbook]
    E -->|No, system fault| G[Service owner fixes config/outage]
    E -->|Unclear| H[Investigate with owner and SLA]
    F --> I[Revoke sessions/credentials, protect account]
    G --> J[Fix and verify authentication]
    H --> K[Gather additional signals]
    I --> L[Target readback and negative tests]
    J --> L
    K --> L
    L --> M[Audit, lessons learned, tuning]
```

**Step 1 — Confirm a real spike:** check for duplicate deliveries, ingestion replays, or backfills. Separate event time from ingestion time.

**Step 2 — Split error categories:** bad credentials, MFA, policy denials, federation, or infrastructure. Some providers emit `SIGN_IN_FAILURE` across different conditions.

**Step 3 — Correlate sources and targets:** unique accounts, IP/ASN, devices, client IDs, privileged status, tenants, and workload owners.

**Step 4 — Check legitimate changes:** deployments, password/secret rotations, conditional access, federation metadata, onboarding waves, JML.

**Step 5 — Verify permissions and activity:** any new sessions, role grants, token issuances, or data accesses?

**Step 6 — Choose action:** security containment, config fix, stronger challenges, or monitoring. Avoid breaking critical services without evaluating blast radius unless stopping an urgent threat.

**Step 7 — Verify closure:** confirm failure sources normalized, no residual access exists, and evidence is preserved.

## 22. Appropriate Defensive Measures

Combine:
- Rate limiting by **source, account, client, and endpoint**, accounting for shared IPs.
- Password spray defenses analyzing **cross-account campaign patterns**.
- Phishing-resistant MFA, especially for privileged accounts.
- Adaptive authentication based on device/session risk.
- Protecting MFA challenges against spam/fatigue.
- Policy-driven account lockouts factoring in DoS risks.
- Protecting OAuth client credentials and safe rotations.
- Limiting scopes/token lifetimes and handling revoked sessions.
- Alerting on unusual login successes paired with privilege changes.
- Reconciling JML status and entitlements at applications.
- Trusted recovery workflows when users are locked out erroneously.

**Do not apply identical controls to human and non-human accounts.** Locking a service principal used by payment processing can halt transactions; if compromised, apply targeted blocks and deploy a controlled replacement identity.

## 23. Testing Detections with Synthetic Data

A test suite needs **positive, negative, and availability cases**:

| Scenario | Expectation |
|---|---|
| Multiple failures on one account | Recognize account-targeted guessing or config loop |
| One IP probing many accounts | Detector identifies source dispersion |
| Many IPs probing one account | Correlate distributed attempts |
| Failures scale proportionally with valid traffic | Avoid false alerts solely from total request growth |
| All requests fail 5xx after IdP outage | Classify as availability |
| OAuth client uses wrong secret post-rotation | Identify workload/config issue |
| MFA denials rise after prior password success | Triage MFA fatigue |
| Success after multiple failures | Correlate post-login activity |
| Joiner before effective date | Deny per lifecycle, do not unlock early |
| Mover switches SSO group | Check mappings, do not keep old role |
| Leaver keeps trying to log in | Deny login, check old sessions |
| VPN shares an IP | Reduce false positives via device/context |
| Log collector sends duplicates | Deduplicate by event ID |
| Delayed event arrives | Use event time, recognize ingestion lag |
| Retired service account still requests tokens | Alert and revoke at issuer |
| User only gets login Deny yet API still Permits old token | Detect residual access via authorization logs |
| Detection engine loses a source | Alert telemetry gap instead of assuming zero attacks |

Tests should use **test identities and synthetic logs**, never running live password spraying against production or real users.

## 24. Pseudocode for Detecting a Spike

```text
for each (source_system, tenant, auth_flow, failure_category):
    events = events_in_window(window=5_minutes)
    unique_events = deduplicate(events, key=event_id)

    observed = count(unique_events where outcome == FAILURE)
    expected = baseline_for_same_context(
        source_system, tenant, auth_flow, failure_category, time_of_day
    )

    if telemetry_incomplete:
        create_data_quality_alert()
        continue

    if observed_above_risk_threshold(observed, expected):
        alert = create_alert(
            reason="FAILED_LOGIN_SPIKE",
            failed_count=observed,
            distinct_accounts=count_distinct(claimed_account_ref),
            distinct_sources=count_distinct(source_network_ref)
        )
        enrich(alert, JML_status, MFA_outcomes, successful_logins, changes)
        route_to_triage(alert)
```

This is **pseudocode**, not a production implementation. Real systems must handle incomplete logs, zero-data intervals, event duplication, timezones, sampling, high cardinality, and threshold tuning.

## 25. Connection to RBAC/ABAC and Residual Access

**Failed login spikes detect signals at the authentication layer**; they do not prove whether an account holds or lacks authorization.

Examples:
- User fails login repeatedly for bad password: AuthN failure.
- User logs in successfully yet lacks `invoice.approve`: AuthZ Deny.
- Leaver user cannot log in anew yet still holds an RP session: potential AuthZ Permit.
- Service identity cannot mint a new token yet API accepts an old access token: residual access window.
- Account removed from IdP group yet app retains a direct role: provisioning/authorization drift.

Closing the control requires checking **IdP logins, refreshes/tokens, RP sessions, SCIM/target readback, effective RBAC/ABAC permissions, and API negative authorization tests**. Never conclude an account is safe merely because failed logins dropped.

## 26. Audit Evidence and Privacy Protection

A case should store:

| Field | Purpose |
|---|---|
| `caseId`, `alertId` | Links alert and investigation |
| `detectionRuleVersion` | Reconstructs detection criteria |
| `timeWindow`, `baselineReference` | Proves the spike |
| `failureCategories` | Failure reasons |
| `affectedAccountRefs` | Protected subject scope |
| `sourcesSummary` | Policy-compliant IP/ASN/device metadata |
| `JMLEventRefs` | Joiner/Mover/Leaver linkage if any |
| `change/incidentRefs` | Related changes or incidents |
| `triageDecision` | Attack/config/unknown and confidence |
| `containmentActions` | Block, rotate, step-up decisions |
| `verificationEvidence` | Readback, login tests, API Denies |
| `owner`, `deadline`, `closedAt` | Accountability and outcome |

Apply **data minimization, access control, encryption, retention, and log integrity**. Never include raw credentials, access tokens, refresh tokens, cookies, or OTPs in logs/cases. Attempted usernames may not match verified identities, so avoid misattributing individuals in reports.

## 27. Operational Metrics

| Metric | Meaning |
|---|---|
| **Failed login rate** | Failure ratio per app/flow |
| **Spike detection coverage** | Share of systems with corresponding telemetry |
| **Time to detect** | Event-to-alert latency |
| **Time to triage** | Latency until human verification |
| **True-positive rate** | Share of alerts validated useful |
| **False-positive rate** | False alarm level |
| **Unique targeted accounts** | Breadth of probed user population |
| **Successful logins after failures** | Priority group for takeover investigation |
| **MFA failure/deny trend** | MFA fatigue or errors |
| **Lockout impact** | Disrupted legitimate accounts |
| **Service credential drift** | Jobs using stale secrets/trusts |
| **Leaver access anomalies** | Out-of-lifecycle access events |
| **Log ingestion lag** | Evidence source latency |
| **Verified containment rate** | Share of cases with proof of actual blocking |

An environment growing in user traffic may increase total failures without **increasing risk proportionally**. Analyze volume, rates, targets, context, and investigation results together.

## 28. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Counting every 401 as bad password | Mixes API tokens, authn, and authz | Classify by endpoint/reason |
| One threshold for every app | False positives/negatives | Context-specific baselines |
| Measuring failures/account only | Misses multi-user password spraying | Unique account/source correlation |
| Looking at failures only | Misses post-attack successes | Correlate sessions/tokens/roles |
| Treating new IPs as attackers | Locks out VPN users | Device/MFA/change context |
| Ignoring deployments | Secret rotation bug becomes attack alert | Change correlation |
| Confusing claimed username with authenticated subject | Wrongful attribution | Stable identity mapping and confidence |
| Blocking entire NAT sources | Mass disruption | Rate limiting/multi-dimensional analysis |
| Ignoring service accounts | Misses `invalid_client` and secret drift | Machine identity monitoring |
| Treating SCIM status as runtime deny | Leaver sessions retain rights | Target authorization tests |
| Ignoring delayed/duplicate events | Fake spikes or miscounts | Event ID + event time |
| Not monitoring log gaps | Missed detections | Collector health monitoring |
| Logging passwords/tokens | Credential leakage | Redaction and access control |
| Closing cases when alerts fade | Unknown whether threat was stopped | Verified closure |

## 29. Failed Login Spike Monitoring Checklist

- [ ] Inventory IdP, RP, VPN, OAuth, PAM, and app login sources.
- [ ] Normalize failure categories; never merge AuthN and AuthZ.
- [ ] Capture event time, source system, client, and account references.
- [ ] Never use claimed usernames as proof of authenticated identity.
- [ ] Maintain baselines per app, tenant, flow, and operating hours.
- [ ] Track failed counts, fail rates, unique accounts, and unique sources.
- [ ] Include detectors for password spraying and distributed attempts.
- [ ] Correlate login successes, MFA outcomes, and privileged actions.
- [ ] Include JML status, account owners, and partner/workload purposes.
- [ ] Distinguish service credential drift from human password attacks.
- [ ] Monitor lockout impacts and protect MFA from fatigue.
- [ ] Monitor telemetry quality, deduplication, and ingestion lag.
- [ ] Ensure triage has owners, risk severity, SLAs, exceptions, and escalation.
- [ ] Execute containment per incident runbooks without unintended DoS.
- [ ] Perform IdP/target readback and negative API authorization tests where needed.
- [ ] Inspect unexpired tokens/sessions and residual access.
- [ ] Ensure evidence contains no plaintext passwords, tokens, cookies, OTPs, or private keys.
- [ ] Test detectors with synthetic positive/negative/availability scenarios.
- [ ] Ensure metrics reflect effectiveness and false positives, not raw alert counts alone.
- [ ] Close cases only with evidence matching control objectives.

## 30. Self-Check Questions

**Scenario A:** Many usernames are tried once each from the same source within five minutes. What attack pattern might this be? **Password spraying**, though correlation and context are needed before concluding.

**Scenario B:** An OAuth client records 800 `invalid_client` errors immediately after secret rotation. Should hundreds of employees be locked out? **No.** Investigate client credentials, workload, deployment, and owner.

**Scenario C:** Many users behind a shared VPN IP experience login errors. Can the entire IP be blocked immediately? **Not by default.** Assess impact, devices, and source to avoid denial of service.

**Scenario D:** A Leaver cannot log in anew yet an old ERP cookie still approves transactions. Has failed login spike monitoring proved safety? **No.** Sessions and actual authorization must be checked.

**Scenario E:** A string of failed logins is followed by login success and an added admin role. What should be prioritized? **Possible account takeover and privilege escalation**, verifying actor, MFA, policies, and audits.

**Scenario F:** The system receives 1,000 old events during a collector backfill. Is that a real-time spike? **Not necessarily.** Check event time, ingestion time, and duplicate IDs.

**Scenario G:** A backup account has not logged in for months. Can it be deleted as dormant? **Not based on last-used alone**; check owner, recovery duties, and authorized testing.

**Scenario H:** Login failure rate spikes due to an IdP outage. Should it be classified as password brute-force? **No if evidence points to infrastructure failure**; classify accurately and resolve availability.

## Key Takeaways

A **failed login spike** signals an unusual rise in **authentication failure count or rate**, requiring analysis by **application, account, source, failure reason, and context-appropriate baselines**. Effective systems not only detect password spraying, brute force, and credential stuffing, but also distinguish **MFA fatigue, broken secret rotations, SSO misconfigurations, and IdP outages**. In **Joiner–Mover–Leaver**, connect **IdP/SSO, SCIM, RBAC/ABAC, service identities, sessions/tokens, auditing, and reconciliation** to detect out-of-lifecycle access attempts and verify **residual access has genuinely been blocked at target systems**.
