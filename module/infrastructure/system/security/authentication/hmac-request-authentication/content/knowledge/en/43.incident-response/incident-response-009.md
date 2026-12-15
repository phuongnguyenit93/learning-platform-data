# Incident notification in HMAC HTTP request authentication systems

## 1. Why is incident notification part of HMAC security?

The **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module designs HTTP request authentication using **HMAC with shared secrets** and a **canonical request** binding method, URI, headers, or body per signing contract. To protect live endpoints, verifiers also check **timestamps and nonces against replay**, key states during rotation, how gateways/proxies forward requests, and the separation between **authentication** and **authorization**.

In the **Incident response** chapter, the **Incident notification** lesson answers: when one or more of those components fail, **who must the organization notify, when, with what content, over which channels, and on what evidence** so recipients act properly without leaking further secrets?

An HMAC incident may involve:

- A partner secret suspected or confirmed exposed; risk of forged signatures.
- Nonce/replay protection storage failing; legitimate requests rejected, or worse, replays potentially accepted.
- Canonicalization errors after a proxy/gateway update: validly signed requests suddenly hit mass 401s.
- Failed key rotation: clients switched to new keys yet some replicas haven't updated, or revoked keys remain accepted.
- Surges in MAC mismatches, rejected timestamps, or duplicate nonces; unclear whether caused by client bugs, bots, or attacks.
- A route skipping the expected HMAC filter, or authorization allowing operations despite insufficient client permissions.

These scenarios differ in **data risk, customer impact, and corrective actions**, so you cannot send the same "HMAC is broken" message to every audience.

**Learning outcome:** learners will build notification workflows scaled to severity and evidence confidence, define responsible roles, use safe notification templates, support partners through key rotation, track updates/recovery, and test communications via tabletop exercises.

> Notification is **one activity within incident response**—it never replaces isolation, credential revocation, replay blocking, verifier fixes, or permission checks. The goal is not sending as many messages as possible, but sending **accurate verified information sufficient for recipients to decide**, over appropriate channels.

## 2. Distinguishing events, alerts, incidents, and notifications

| Concept | Meaning | Example in HMAC |
|---|---|---|
| **Security event** | An observable system outcome | `signature_invalid` increases on a route |
| **Alert** | Monitoring rule indicating an event warrants review | Post-deploy 401 rate exceeds baseline |
| **Incident** | Event with significant impact or risk requiring coordinated response | Partner cohort fails signed API calls or suspected secret leak |
| **Internal notification** | Coordination updates for responders | On-call reports hypotheses under investigation and blast radius |
| **Affected-party notification** | Scoped notice to impacted partners/users | Instruct partner to stop using old key and switch to new key |
| **Public status update** | Broad communication on service health | Elevated rejections observed for some signed requests |
| **Regulatory/contractual notification** | Notification under legal/contractual obligations | Only once applicable facts and thresholds are determined |

**Never infer "secret leaked" from a `401` graph.** 401 requests can stem from unknown key IDs, wrong signatures, expired timestamps, or proxy-rewritten canonical URIs. Conversely, a filter-bypass incident might generate few 401s; investigate via route audits, controlled logs, and reproduction tests.

### 2.1. Three levels of information confidence

In every notice, distinguish:

1. **Observed:** facts verified by logs/metrics/traces or testing. Example: "Since 09:12 UTC, rejection rate on route `payments.create` increased."
2. **Under investigation:** unconfirmed hypotheses. Example: "We are investigating canonical path changes at the gateway."
3. **Confirmed:** conclusions backed by suitable evidence and approved by the incident commander/security team. Example: "Gateway update changed percent-encoding incompatibly with the V2 contract."

Never state **"no data was affected"** solely because the system is returning 401s. Concluding no unauthorized access or side effects occurred requires checking evidence bounds, audits, transaction logs, downstream systems, and the relevant time window.

## 3. Classifying incidents before choosing recipients

Define severity by **actual and potential impact**, not simply HTTP status codes. The table below is an **illustrative framework**; organizations may use SEV0–SEV3 or P0–P3 naming.

| Incident category | Example | Investigation priority | Core notification focus |
|---|---|---|---|
| **Suspected shared secret leak** | Secret appears in logs or uncontrolled locations | Very high; verify and isolate immediately | Credential scope, revocation status, secure rotation channel |
| **Authentication bypass** | Protected route reaches handler without HMAC | Very high; block entry path first | Unauthorized access risk, route/tenant scope, side-effect checks |
| **Ineffective replay protection** | Non-atomic nonce claim or bypassed store | Very high if requests can repeat | Transaction scope and duplicate/idempotency checks |
| **Delayed key revocation** | Replicas still accept revoked keys | High; especially if secret exposure risked | Effective timestamps, key versions, per-replica status |
| **Widespread auth failures** | Proxy update causes many valid HMACs to get 401 | High on availability; security level depends on cause | Service paths, error rates, safe workarounds |
| **Key/nonce store unavailable** | Verifier fails closed, requests receive 503 | High on availability | Service disruption, auth checks intact, uncertain ETA |
| **MAC invalid/timestamp failure spike** | Alerts on several routes | Investigate before concluding | Observed facts, confidence, recent changes |
| **Broken authorization post-HMAC** | Valid key accesses unowned resources | High if privilege escalated | Potentially affected resources/tenants, access audit investigation |

When an incident combines **secret exposure risk** with **service disruption**, notifications must explain both axes clearly. For example, emergency key revocation can intentionally increase 401s; that is an effect of mitigation, not a client-caused root error.

### 3.1. Quantifying impact accurately

Specify at confirmed data level:

- Which services and routes are affected: use **route IDs/templates**, never raw URLs containing sensitive data.
- Timeframes: **first observed**, **earliest possible start**, and **end time** are three distinct timestamps.
- Rejected request rates/counts, latency, and impacted partner counts **only when backed by reliable data**.
- Possibility of unauthorized requests or side effects, stated as "under investigation", "no evidence found", or "confirmed".
- Safe immediate actions recipients should take and **what they must not do**.

For instance, "roughly 14% of `payments.create` requests received 401 over 5 minutes per ingress metrics" is clearer than "many customers failing", provided dashboard and measurement boundaries are verified.

## 4. Who must be notified and via which channels?

| Audience | Objective | Suitable channel | Level of detail |
|---|---|---|---|
| On-call SRE/platform/security | Respond and contain impact immediately | Pager, protected incident channel, tickets | Controlled technical detail, runbooks, internal evidence links |
| Incident commander (IC) | Coordinate severity, decisions, and cadence | Bridge/call, incident timeline | Situation, hypotheses, decisions, risks |
| Security operations/credential owner | Assess compromise, revoke, forensics | Access-restricted security channel | Verified key metadata, secret scope, and actions |
| Product/support/customer success | Respond consistently, support customers | Internal briefing + approved FAQ | Symptoms, impact, verified workarounds |
| Affected partners/API clients | Fix integrations and credentials | Authenticated portal, identity-verified tickets, verified work email | Relevant client/routes, rotation/test steps, support |
| General users/community | Awareness of outage and progress | Approved status page/public channel | High-level impact, no secrets or exploit details |
| Legal, compliance, risk management | Evaluate contractual/legal duties | Private security channel, case management | Evidence, affected data, role-scoped detail |

**Never post credentials, private diagnostic bundles, or affected tenant lists on a public status page.** Partner notices must be permission-scoped: partner A must never learn partner B's key IDs, tenant IDs, or transactions.

### 4.1. Never depend solely on the affected channel

If the incident is that the HMAC API cannot authenticate requests, **do not notify solely through that broken API**. Maintain out-of-band channels: independently authenticated portals, verified hotlines, verified work emails, and audited support systems.

If an HMAC secret is suspected compromised, **never use that secret as the sole factor verifying who requests key rotation**. Verify ownership via an independent channel/identity (mTLS/SSO/portal MFA or approved verification workflow) so attackers cannot abuse the incident to hijack accounts.

## 5. RACI: who writes, who approves, who sends?

Common roles:

- **Incident commander:** confirms severity, scope, and cadence; decides escalation.
- **Technical lead/on-call:** verifies symptoms, investigates verifier/gateway/key/nonce, supplies facts.
- **Security lead:** approves statements about compromise, exploitation, revocation, and anti-leak guidance.
- **Communications lead/support:** drafts, reviews recipients, publishes via authorized channels.
- **Credential owner/partner manager:** conducts out-of-band outreach and coordinates new key issuance.
- **Legal/privacy/compliance:** evaluates notification deadlines and wording when obligations apply.
- **Scribe/evidence custodian:** records timeline, issued notices, recipient lists, approvals, and corrections.

| Task | Primary owner | Collaborators |
|---|---|---|
| Detection and incident ID creation | On-call / security monitoring | IC |
| Initial scope verification | Technical lead | Security, platform |
| Confirm suspected/confirmed compromise | Security lead | IC, credential owner |
| Finalize client impact/recommendations | IC + technical lead | Security, support |
| Approve public/partner notices | Communications lead per policy | IC, security, legal as needed |
| Revoke and reissue credentials | Authorized credential owner | Security, partner owner |
| Periodic progress updates | Communications lead | IC, technical lead |
| Closing/resolved notice | IC | Testing owner, support |
| RCA/post-incident review | Technical lead + IC | Security, relevant teams |

Every organization should designate **backups** if an owner is unreachable. Never let individuals unilaterally publish causes or security evidence unapproved; conversely, never let review bottlenecks delay urgent internal alerts.

## 6. Triggers and timing for notifications

Not every alert warrants a public notice. Illustrative decision tree:

~~~mermaid
flowchart TD
    A[HMAC incident alert / report] --> B[On-call verifies and creates incident ID]
    B --> C{Significant impact/risk?}
    C -- Unclear --> D[Time-boxed investigation; internal updates]
    C -- Yes --> E[IC declares incident and severity]
    E --> F[Contain; prioritize mitigation]
    F --> G{Partners/users need to act?}
    G -- Yes --> H[Draft scoped notice; verify recipients]
    G -- No --> I[Status update if availability impacted]
    H --> J[Security/IC/Legal review per policy]
    I --> J
    J --> K[Publish via authorized channels]
    K --> L[Update cadence and track acknowledgements]
    L --> M{Recovered and verified?}
    M -- No --> L
    M -- Yes --> N[Resolved notice + postmortem follow-up]
~~~

Send the **initial notice** as soon as minimal verified facts exist for recipients to act; do not wait for root cause to tell people the system is impacted. Never present a hypothesis as confirmed fact.

### 6.1. Illustrative update cadence

An organization might set internal targets such as:

| Milestone | Illustrative cadence | Content |
|---|---|---|
| Detection/triage | Immediately on verified alert | Create incident ID, page IC/on-call |
| First notice | Per severity and playbook, e.g., within 15–30 min | What is known, unknown, who is impacted, actions |
| Ongoing update | Every 30 or 60 min if severity warrants | Changes since last update, mitigation, next update |
| Material change | Do not wait for schedule | Key revocation, changed workaround, expanded scope |
| Resolved | After probes and controls verify | Recovery time, remaining status |
| Follow-up/RCA | Per committed/contractual deadline | Root cause, verified impact, prevention |

**These intervals are runbook design examples**, not universal legal mandates. Exact deadlines depend on SLOs, severity, contracts, regulators, and applicable policies; confirm legal notification duties with counsel.

If you promise "next update at 10:30 UTC", publish an update even if only confirming "no new findings yet". Never promise an ETA without technical basis.

## 7. Minimum fields of a notification

A notice should follow a consistent structure:

| Field | Example | Safety rule |
|---|---|---|
| Incident ID | `INC-HMAC-2026-011` | System-generated internal ID, no secret keys/tenants |
| Severity / stage | `SEV2 / INVESTIGATING` | Never label "confirmed breach" before verification |
| Timestamps | `2026-11-28T09:12:00Z` | UTC/ISO-8601; distinguish observed vs. estimated |
| Affected service/route | `Signed API / payments.create` | Use route templates, avoid raw queries with PII |
| Symptom | "Portion of valid requests returning 401" | Observed facts only |
| Scope | "Total affected clients still being determined" | Do not guess or publish tenant lists |
| Security assessment | "Investigating potential unintended access" | State evidence level |
| Mitigation | "Paused gateway rollout; checking route mapping" | Never advise bypassing HMAC |
| Required action | "Keep signing normally; contact support portal" | Concrete and safe |
| Next update | `2026-11-28T10:30:00Z` | Achievable commitment, UTC |
| Contact/support | Official published channel | Never ask for secrets over email/chat |
| Owner/approval | Role and internal case reference | Never publish sensitive identities/evidence |

**External** notices must exclude internal-only fields (e.g., forensic queries, exploit tests, secret-store locations). A company can derive two views from one data source: a full **internal incident record** and a filtered **approved external notice**.

### 7.1. Illustrative structured incident record

~~~json
{
  "schema_version": "incident-notice-v1",
  "incident_id": "INC-HMAC-2026-011",
  "stage": "INVESTIGATING",
  "severity": "SEV2",
  "observed_at_utc": "2026-11-28T09:12:00Z",
  "notice_issued_at_utc": "2026-11-28T09:30:00Z",
  "affected_service": "signed-api",
  "affected_route_id": "payments.create",
  "symptom": "Increased authentication failures for some requests",
  "security_impact": "UNDER_INVESTIGATION",
  "mitigation_status": "IN_PROGRESS",
  "client_action": "NO_CREDENTIAL_CHANGE_REQUESTED",
  "next_update_at_utc": "2026-11-28T10:00:00Z"
}
~~~

This is an **illustrative record with fake data**. Never put full requests, secrets, MACs, nonces, raw canonical strings, bodies, or user IPs into notification events. For partner-level investigation, keep verified details in an access-controlled case system; never turn partner names/request IDs into high-cardinality metric labels.

## 8. Internal initial detection notification template

Use this template in appropriately access-controlled incident channels:

~~~text
[INC-HMAC-2026-011] SEV2 — INVESTIGATING

Observed: 2026-11-28 09:12 UTC
Detected by: HMAC auth failure rate alert
Affected: signed-api / route payments.create

CONFIRMED:
- Following a gateway change, 401 request rate rose above baseline.
- Business handlers were not invoked for sampled 401 requests.

UNDER INVESTIGATION:
- Possible canonical public path/query divergence through gateway.
- No conclusion yet on data impact or exploitation.

IMMEDIATE ACTION:
- Pause gateway rollout per approved change control.
- Check golden vectors, signed targets, key/nonce store health.
- Do not disable HMAC verification or widen timestamp windows to cure 401s.

OWNER: Incident Commander / Auth Platform / Security
NEXT UPDATE: 2026-11-28 09:45 UTC
EVIDENCE: link to access-controlled incident record
~~~

With real data, write "handlers were not invoked" only if traces/side-effect audits confirm it and state the sampling scope; never declare the whole system safe from a handful of probes.

### 8.1. What should the technical handoff add?

Beyond the short internal notice, the evidence record can capture:

- Gateway/reverse proxy configuration history before/after deployment.
- `401/403/503` rates by route and finite reason enums; freshness/signature/replay checked separately.
- Golden vector test results inspecting canonical bytes and public/internal URI/header/body differences.
- Key store, secret manager, cache policy, key rotation, and invalidation status.
- Nonce store status, atomic claims, TTLs, and rejected replay counts.
- Evidence of whether handlers/DBs/downstream events produced side effects.
- Time range and scope of accessible logs/traces; who holds read access.

**Never paste secrets, raw signatures, transaction payloads, nonces, or Authorization headers into incident chat.** When testing is needed, use fake secrets and isolated fixtures. Sensitive evidence belongs in a dedicated, encrypted, access-limited store with defined retention.

## 9. Customer/partner HMAC disruption notice template

A good customer notice never instructs partners to "fix" errors by dropping signature checks.

~~~text
Subject: Signed API Authentication Incident Update — INC-HMAC-2026-011

We are investigating an issue where some requests sent to the Signed API
have failed authentication since approximately 09:12 UTC on November 28, 2026.

Observed impact:
- A portion of requests to the payment creation function may receive HTTP 401.
- We are verifying the scope of affected integrations.

Actions underway:
- Reviewing gateway routing changes and compatibility with the
  HMAC signing contract.
- Keeping authentication and anti-replay controls intact during remediation.

Recommended actions:
- Continue signing requests according to the current contract.
- Do not send shared secrets, full signatures, or sensitive payloads via support.
- For integration assistance, use the official support portal.

We do not yet have a full conclusion on root cause.
Next update expected at 10:00 UTC.
~~~

This template is **hypothetical**. When only a subset of partners is impacted, send **scoped** notices via authenticated channels without naming other partners. Any workaround must be vetted by engineering and security; for example, bounded retries with **fresh timestamp/nonce and new signature** suit transient failures, while write requests must carry an **idempotency key** to prevent duplicate transactions.

### 9.1. Advice that must never be given

- "Temporarily send requests without `X-Signature`."
- "Ignore 401 errors and treat the transaction as succeeded."
- "Widen the timestamp window to 24 hours until resolved" without replay assessment.
- "Disable nonce checks/Redis to boost success rates."
- "Send your shared secret/full HMAC signature to support so we can debug."
- "Use another partner's key or an endpoint without HMAC."

Such advice can turn an availability incident into a **severe security incident**.

## 10. Notification templates for suspected or confirmed secret exposure

When secret exposure is suspected, notification must pair with **containment actions**. Do not wait for full RCA before considering revocation of high-risk keys, though exact urgency and revocation follow playbooks and evidence.

### 10.1. Initial notice to credential owner (via verified channel)

~~~text
Subject: Urgent Coordination Needed Regarding Signed API Credential
Incident ID: INC-HMAC-2026-012
Status: INVESTIGATING POTENTIAL CREDENTIAL EXPOSURE

We detected an indicator requiring a security review of a credential
used for your Signed API integration.
Scope and extent of impact are currently being verified.

Interim actions:
1. Do not share shared secrets, full HMAC signatures, or request records
   containing sensitive data over email or chat.
2. Access the credential management portal through the official login path
   or contact your registered security point of contact.
3. Prepare to update your client to use a new key per instructions
   delivered in the authenticated channel.

We will separately confirm key status, transition plan, and when the
old key stops being accepted after verifying recipient authority.

Next update: [UTC time per runbook].
~~~

**This is a template, not a sent notice or proof an actual key leaked.** Never claim "abuse occurred" if a secret only appeared in a test log. If strong compromise indicators exist, the security lead may require immediate revocation and notify of expected disruption.

### 10.2. Key revocation/rotation confirmation notice

A private notice after recipient verification must state:

- Which key/credential is affected **by safe reference** inside the authenticated portal; never email secrets.
- **Status**: is the old key already revoked, scheduled for revocation, or only paused for issuance? Include UTC effective time.
- How to issue/retrieve the new key via access-controlled secret manager/portal and verify client cutover.
- Signing contract still applies: method, public URI, signed headers/body, timestamp, nonce, signature profile, and key ID.
- If an overlap window exists, state **exact duration and allowed scope**; never promise overlap for confirmed compromised secrets if contrary to risk policy.
- Require scrubbing the old key from configs, CI/CD secrets, logs, and controlled backups, and disabling it on all replicas.
- Where to report 401s from revoked keys and confirm apps are using the new key.

Example accurate status statement: **"The old credential was disabled at the authentication service at 10:22 UTC; from that time, requests signed with this key are rejected per policy."** Use this wording only after confirming replicas/caches have actually enforced revocation.

### 10.3. Early notification triggers and escalation

If a secret could enable request forgery, **escalate to security/IC immediately**, evaluate pausing credentials, blocking affected routes/tenants, or restricting scope. Prioritize notifying affected partners whenever they must rotate secrets/deploy fixes to halt ongoing risk.

If personal or financial data may have been unauthorizedly accessed, engage privacy/legal to determine notification duties under **applicable laws, contracts, and jurisdictions**. Never apply one generic statutory deadline across every market.

## 11. Notification templates for nonce store outages or suspected replays

Two superficially similar scenarios have **different impacts**:

| Scenario | Observation | What must be communicated |
|---|---|---|
| **Nonce store unavailable, verifier fails closed** | Validly signed requests get 503 or verification failures | "Temporary authentication disruption"; do not claim replays were accepted |
| **Replay control bypassed/non-atomic** | Evidence requests with matching MAC and duplicate nonce succeeded | "Investigating potential duplicate processing"; verify transactions and side effects |

A public availability notice can state:

~~~text
Some requests requiring HMAC authentication are currently not being processed
because the anti-replay component is unavailable.
The system is rejecting requests that cannot be verified safely.

We are restoring verification capacity and checking impact on
interrupted transactions.

Do not disable timestamps/nonces or alter client signing rules.
For write operations, use the API contract's idempotency mechanism
when retrying after service recovery.
~~~

If nonce replays were actually accepted, **never use the template above to conceal the risk**. Security/IC must audit events, idempotency records, DB writes, published messages, account/tenant scopes, and potential transaction duplication before stating impact conclusions.

### 11.1. Retry guidance must state conditions

- Never resend **verbatim** a request whose nonce was already accepted; that is normally a replay.
- If retrying is necessary, clients compute a **fresh timestamp and nonce** and re-sign the canonical request per contract.
- For write endpoints, use a **dedicated business idempotency key**; anti-replay nonces do not replace idempotency.
- If a response was lost after execution, query business status/reconciliation per API—never assume 503 means zero side effects.
- Bound retries/backoff per policy so recovering systems aren't overloaded.

Provide such guidance to partners only when matching retry/idempotency contracts exist; never advise blind retries for payments or non-idempotent operations.

## 12. Updates for investigation, mitigation, recovery, and RCA

Incident notifications typically follow **communication stages**:

~~~text
INVESTIGATING
   → IDENTIFIED (once cause is confirmed)
   → MITIGATING / MONITORING
   → RESOLVED
   → POST_INCIDENT_FOLLOW_UP
~~~

Not every incident passes through every stage; for instance, recovery may precede root-cause confirmation. **RESOLVED** must explicitly state what was restored and never automatically mean "zero remaining security risk".

### 12.1. Mitigating update template

~~~text
[INC-HMAC-2026-011] Update 2 — MITIGATING
Time: 2026-11-28 10:05 UTC

Confirmed:
- A public path handling change at the gateway caused a subset of
  valid HMAC requests to fail matching the canonical contract.
- Primary symptom is 401 authentication errors on payments.create.

Completed:
- Halted rollout and restored verified gateway mappings.
- Verified golden vectors and proxied requests across replicas.

In progress:
- Monitoring 401 rates, checking side effects, and nonce store health.

Partner action:
- Continue signing under the current contract; no secret rotation needed.

Next update: 2026-11-28 10:35 UTC.
~~~

All causes and timestamps in the template are **hypothetical**. In real incidents, "Confirmed" requires supporting evidence and approval.

### 12.2. When can it be marked recovered?

At minimum, ensure:

1. Golden vectors authenticate HMAC successfully over the **live path** (ingress → gateway → service) with signed method/path/query/headers/body.
2. Requests with altered signed fields, revoked keys, invalid timestamps, and replayed nonces remain rejected with zero side effects.
3. Key store/nonce store are stable; no fail-open behavior or policy-violating stale caches remain.
4. HTTP 401/503 return to reasonable baseline levels across the fleet, not just one instance.
5. Critical routes/regions/replicas and partner cohorts are verified with no missed fallback paths.
6. If compromise was suspected, containment/rotation/revocation and impact assessments have separate conclusions, or it is stated that the security investigation continues.

Send the **resolved notice** only once appropriate recovery checks pass. If root cause remains unclear, state "service restored; root cause investigation continues" rather than claiming full resolution.

### 12.3. Resolution notice template

~~~text
Subject: Signed API — Request Authentication Restored
Incident: INC-HMAC-2026-011
Verified recovery: 2026-11-28 10:40 UTC

Authentication error rates on affected routes have returned to
normal baselines across gateway and service checks.

We confirmed mandatory controls remain active:
signature verification, timestamp/nonce replay rejection,
key lifecycle enforcement, and authorization.

No shared secret change is required for this incident
[include this line only once verified by the security lead].

We continue reviewing scope and will provide a post-incident
report through official support channels if needed.
~~~

Verify every assertion against real evidence. Never claim "no loss/no data exposure" solely because 401s dropped. Release RCA after confirming cause, timeline, blast radius, key decisions, and preventive actions.

## 13. Secure notification channels: email, portal, status page, and webhooks

### 13.1. Permissions and recipient verification

**External partner notices** must go to recipients authorized to manage credentials/integrations. Pull addresses and channels from an authenticated registry/portal, never trusting addresses supplied in unauthenticated HMAC requests.

Never attach new secrets, private keys, full MACs, sensitive canonical requests, or transaction log dumps. Even with encrypted email, deliver secrets via a **dedicated credential distribution channel**.

**Public notices** share only what users need to understand status and actions; never publish real key IDs, account/tenant lists, bypass reproduction steps, or exploitable details during containment.

### 13.2. If using webhooks to send notifications

A webhook is an API and requires protection too:

~~~text
incident event (sanitized)
    → approval gate
    → durable outbox
    → verified recipient mapping
    → HTTPS + sender authentication
    → receiver verifies signature/timestamp/nonce
    → idempotent processing + audit
~~~

Key considerations:

- If webhooks are signed with the **very shared secret suspected compromised**, do not rely on that webhook signature alone; use an independent key/channel or pause delivery per playbook.
- Enforce TLS, endpoint restrictions, secret management, key rotation, and signed payloads per webhook contract.
- Webhook timestamps/nonces prevent replay, yet **delivery retries** need event IDs/idempotency semantics so receivers handle duplicate events safely.
- Queues/outboxes prevent lost events during sender outages; retry with backoff and caps without putting secrets into dead-letter logs.
- Never let arbitrary user-supplied webhook URLs dictate where incident data goes; validate/allowlist endpoints and block SSRF.
- Log attempts, delivery outcomes, acknowledgements, and failures; **successful delivery does not mean the recipient read it**.

Any incident system delivering via webhook must maintain a fallback channel if webhooks or their HMAC verification break.

## 14. Data models and Java 17 code for controlled notifications

This example shows how to **separate internal facts from externally sendable payloads**, not build a full pager/email/webhook platform. All fields use enums or server-owned data; unvalidated request IDs/key IDs/secrets never appear.

~~~java
import java.time.Instant;

enum IncidentStage {
    INVESTIGATING, IDENTIFIED, MITIGATING, MONITORING, RESOLVED
}

enum IncidentSeverity {
    SEV1, SEV2, SEV3
}

enum HmacIncidentCategory {
    SUSPECTED_CREDENTIAL_COMPROMISE,
    AUTHENTICATION_FAILURE_SPIKE,
    REPLAY_CONTROL_UNAVAILABLE,
    REPLAY_CONTROL_BYPASS_SUSPECTED,
    KEY_REVOCATION_INCONSISTENT,
    GATEWAY_CANONICAL_MISMATCH
}

enum ExternalImpact {
    UNDER_INVESTIGATION,
    AUTHENTICATION_ERRORS,
    SERVICE_UNAVAILABLE,
    SECURITY_IMPACT_CONFIRMED
}

public record PublicHmacIncidentNotice(
        String incidentId,
        IncidentStage stage,
        IncidentSeverity severity,
        ExternalImpact impact,
        String serviceRouteId,
        Instant observedAt,
        Instant nextUpdateAt) {
    // Contains only fields permitted on external channels.
}
~~~

A builder permitting only **system-defined** route IDs; never put `X-Key-Id`, client IDs, or raw URIs into notices:

~~~java
import java.time.Instant;
import java.util.Set;

public final class PublicNoticeFactory {
    private static final Set<String> ALLOWED_ROUTES = Set.of(
            "payments.create", "payments.read", "signed-api.general");

    public PublicHmacIncidentNotice create(
            String incidentId, IncidentStage stage,
            IncidentSeverity severity, ExternalImpact impact,
            String approvedRouteId, Instant observedAt,
            Instant nextUpdateAt) {

        if (!ALLOWED_ROUTES.contains(approvedRouteId)) {
            throw new IllegalArgumentException("Route is not public-safe");
        }
        if (incidentId == null
                || !incidentId.matches("INC-HMAC-[0-9]{4}-[0-9]{3,6}")) {
            throw new IllegalArgumentException("Invalid incident ID");
        }
        if (observedAt == null || nextUpdateAt == null
                || nextUpdateAt.isBefore(observedAt)) {
            throw new IllegalArgumentException("Invalid notice timestamps");
        }
        return new PublicHmacIncidentNotice(
                incidentId, stage, severity, impact,
                approvedRouteId, observedAt, nextUpdateAt);
    }
}
~~~

**Important limitation:** a data-safe structure **does not auto-approve content or verify truth**. Publishing notices still requires review workflows, audience scoping, and send permissions. Never let public APIs select `SECURITY_IMPACT_CONFIRMED` or mark `RESOLVED` via an incoming enum; IC/security and evidence determine those states.

### 14.1. Approve before publishing, never blast straight from alerts

~~~text
Alert -> Incident created
      -> Evidence attached (private)
      -> Draft notice (safe schema)
      -> IC/Security/Legal approval per policy
      -> Audience selection from verified registry
      -> Outbox event + versioned notice ID
      -> Delivery + acknowledgement tracking
      -> Scheduled update / correction if facts change
~~~

Automation can prepare **drafts** or remind approvers, but should never auto-declare a confirmed breach or auto-tell partners to rotate keys from a single 401 counter. Conversely, urgent internal alerts can fire automatically at approved thresholds to page on-call responders.

### 14.2. A test ensuring payloads exclude unapproved data

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class PublicNoticeFactoryTest {
    @Test
    void acceptsOnlyApprovedRouteIds() {
        PublicNoticeFactory factory = new PublicNoticeFactory();
        Instant observed = Instant.parse("2026-11-28T09:12:00Z");
        Instant update = Instant.parse("2026-11-28T10:00:00Z");

        var safeNotice = factory.create(
                "INC-HMAC-2026-011",
                IncidentStage.INVESTIGATING,
                IncidentSeverity.SEV2,
                ExternalImpact.AUTHENTICATION_ERRORS,
                "payments.create", observed, update);

        assertEquals("payments.create", safeNotice.serviceRouteId());

        assertThrows(IllegalArgumentException.class,
                () -> factory.create(
                        "INC-HMAC-2026-011",
                        IncidentStage.INVESTIGATING,
                        IncidentSeverity.SEV2,
                        ExternalImpact.AUTHENTICATION_ERRORS,
                        "/api/payments?secret=do-not-disclose",
                        observed, update));
    }
}
~~~

This test checks only **one allowlist rule**; it does not replace auditing full JSON serializers, email templates, webhook logs, and telemetry. In production, also test redaction, review workflows, recipient scoping, and personal data across all channels.

## 15. Rehearsing incident notification with tabletop exercises

Organizations should practice before a real compromise happens. An exercise can use this scenario:

~~~text
T+00  Monitoring detects elevated HMAC 401s on the signed API.
T+05  On-call finds gateway recently changed path normalization.
T+10  Another team reports partner A's secret appeared in a
      test-environment log with unclear access permissions.
T+15  Security does not yet know if the logged secret is a production key.
T+20  Nonce store goes down in one region; system returns 503s.
T+25  A partner asks: "Should we disable signatures to retry?"
T+30  IC decides a private credential notice is needed alongside
      a public availability status update.
T+45  Affected key is revoked after scope verification.
T+60  Gateway is rolled back and tested with golden vectors via proxy.
T+90  Recovery checks complete and outcome update is issued.
~~~

The scenario is **completely hypothetical**. Each milestone forces participants to decide:

- Separating **two incident tracks** if a gateway bug and a suspected secret leak have distinct root causes.
- When to notify internally, partner A, the status page, and legal.
- Who verifies whether the logged key is a production secret? Who is authorized to revoke?
- How to instruct partner A to obtain a new key **without using the suspected compromised channel/secret**?
- How to maintain 503 fail-closed during nonce store errors without dropping anti-replay.
- Wording of "under investigation" vs. "confirmed" in each update.
- How to verify an old replayed request creates no side effects and a transaction retry uses idempotency properly.
- Timeliness, recipient accuracy, approval trails, and steps to correct notices if conclusions change.

### 15.1. Exercise grading criteria

| Check | PASS when |
|---|---|
| Incident declared | Incident ID, severity, and responsible owner exist |
| Audience scoping | Partners receive only their own data; zero secrets |
| Channel resilience | Out-of-band channels exist when HMAC API or webhooks fail |
| Fact quality | Suspected/confirmed distinguished and evidenced |
| Notification cadence | Initial notice and updates sent per runbook even before cause is clear |
| Secure mitigation | HMAC/nonce kept enabled; no permissions opened or secrets emailed |
| Key rotation | Recipient verification, revoke policy, new-key tests, and audits present |
| Replay handling | Atomic nonces, fail closed, retries use proper idempotency |
| Recovery verification | Tested via gateway/replicas, authorization, and zero side effects |
| Post-incident record | Archived notice versions, approvals, deliveries, timeline, and follow-ups |

## 16. Common mistakes in HMAC incident notification

**Calling every 401 an attack.** 401s can result from SDK query/header signing bugs, client clock skew, or gateway rewrites. Say "elevated authentication failures" until compromise is evidenced.

**Waiting for root cause before notifying of disruption.** Partners remain unaware of an ongoing incident and may retry aggressively. Send a first notice with minimal facts, stating investigation is underway.

**Claiming no data exposed without verification.** Absence of unauthorized-access metrics does not prove zero compromise; audits and actual impact reviews are required.

**Sharing raw canonical requests and full MACs to debug.** Can leak sensitive paths/queries, nonces, and customer data; shared secrets must never appear in notices.

**Notifying key rotation over channels authenticated by the suspected secret.** Attackers can hijack re-issuance. Require out-of-band verification or independent identity channels.

**Posting internal details on public status pages.** Key ID lists, non-public internal routes, bypass reproduction details, and forensic logs increase exploitation risk during containment.

**Advising disabling authentication to keep uptime.** Disabling HMAC/nonces or widening timestamp windows recklessly can turn an outage into a compromise.

**Sending the exact same notice to all partners.** Can expose other partners' tenants/keys; scope recipients and content by authorization.

**Omitting UTC timestamps.** Saying "at 10 o'clock" without a timezone causes partners to rotate at the wrong time; distinguish observed, mitigation effective, and fully recovered.

**Failing to correct inaccurate notices.** If conclusions shift, issue a versioned/timestamped correction clarifying what changed rather than silently overwriting history.

**Marking resolved just because 401 dashboards dropped.** Verify routes/proxies, key lifecycles, replays, permissions, and side effects; security investigations may continue after availability recovers.

**Measuring delivery success instead of awareness.** An email/webhook HTTP 200 does not guarantee recipients read it or rotated keys. When action is mandatory, track acknowledgements through authenticated channels.

## 17. Operational checklist: before, during, and after incidents

### 17.1. Before an incident

- [ ] Roster of owners, on-call, Security, IC, support, legal, and backups exists.
- [ ] Verified partner contact registry grouped by route/service and permission scope exists.
- [ ] Templates prepared for internal, partner, public, key compromise, mitigation, and resolved notices.
- [ ] Approved rules for severity, notification triggers, cadence, and escalation exist.
- [ ] Dedicated evidence store, access controls, and retention policy in place.
- [ ] Out-of-band channels independent of the affected HMAC API/webhooks ready.
- [ ] Golden vectors and tests for gateway, nonce replay, key revocation, and authorization ready.
- [ ] Tabletop exercises and credential-recipient verification procedures established.

### 17.2. During an active incident

- [ ] Created incident ID, UTC timestamps, severity, owner, and timeline.
- [ ] Separated observed facts, hypotheses, and confirmed impact; no guessed customer counts.
- [ ] Prioritized containment: revoked/restricted access per policy while staying fail-closed.
- [ ] Scoped recipients and authorized channels; avoided disclosing other partners' info.
- [ ] Excluded secrets, full signatures, nonces, and sensitive raw bodies/URIs.
- [ ] Stated required actions and **prohibited actions** (never disable HMAC/nonces).
- [ ] Obtained appropriate IC/security/legal approvals before external/public notices.
- [ ] Updated at announced cadences; corrected notices when new evidence emerged.
- [ ] Logged notice versions, approvers, recipients, deliveries/acknowledgements.
- [ ] For compromised credentials: verified identity out-of-band, issued new keys, confirmed revocation across all replicas.

### 17.3. Post-recovery

- [ ] Tested HMAC method/URI/header/body and timestamp/nonce through live proxies.
- [ ] Verified key rotation/revocation with no stale caches accepting old keys.
- [ ] Verified rejected requests caused no business side effects; reconciled transactions if replay risked.
- [ ] Checked authorization, tenant/resource boundaries, and route filter coverage.
- [ ] Issued resolved notice with verified conclusions only; disclosed open investigations.
- [ ] Published RCA/follow-ups per scope and applicable obligations.
- [ ] Confirmed mandatory partner actions were acknowledged, not merely emailed.
- [ ] Updated runbooks, templates, backup channels, and scheduled refresher drills.

## 18. Summary

**HMAC incident notification** must balance three goals: **timeliness**, **accuracy**, and **not creating additional risk**. A 401 spike does not prove secret compromise; a 503 nonce-store outage does not mean replays succeeded; and "service restored" does not prove all data risks are eliminated.

Good procedures define **who is accountable**, **who is authorized to receive**, **what has been proven**, **safe actions to take**, and **when the next update arrives**. With HMAC, strictly preserve boundaries across **keys/secrets**, **canonical signature verification**, **anti-replay timestamps/nonces**, **key rotation/revocation**, **proxy trust**, and **authorization**. Notifications are truly helpful only when guiding recipients to right actions without asking them to send secrets, drop HMAC, or disable anti-replay to restore service.
