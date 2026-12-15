# What Is Detection? Foundations of Detection Engineering and Security Assurance

## 1. The Problem: Does "Zero Alerts" Mean the System Is Secure?

Suppose an Invoice SaaS platform has implemented MFA, tenant-based authorization, data encryption, and security testing. During a shift, the SOC dashboard produces zero alerts. Management asks: "Can we conclude there was no attack activity in the past 24 hours?"

**You cannot draw that conclusion solely from an alert count of 0.** There are at least three possibilities: (1) there was no malicious behavior within the monitored scope; (2) behavior occurred but fell outside the deployed detection hypotheses; (3) behavior occurred, yet telemetry was not generated, collected, processed, or matched by detection logic. A dead log source or a disabled rule can also produce a false "green" dashboard.

**Detection in cybersecurity** is the activity of using signals and evidence from a system to **identify behaviors, states, or event sequences that may be related to a threat or a violation of a security requirement**, thereby producing an assessment result that can be verified, prioritized, and routed to the appropriate investigation/response process.

**Detection engineering** is the process of engineering that capability: designing hypotheses, identifying data to collect, building logic, testing, deploying, monitoring quality, improving, and retiring detections that are no longer appropriate. What needs to be assured is not merely that **a rule exists**, but that **detection capability is effective within the declared scope**.

In the `SECURITY_SECURITY_ASSURANCE` module, the objective is to evaluate with evidence that the system meets security objectives—from risks, requirements, and controls to testing, auditing, finding remediation, and continuous security assurance. Detection serves as a **detective control**, while also providing operational evidence to recognize when preventive controls may have been bypassed, configurations changed, or threat model assumptions invalidated.

> Good detection does not mean "the more alerts, the better"; it helps responsible personnel receive the right important signals, fast enough, with sufficient context and sufficient evidence to make decisions.

### Running Example

This lesson uses a hypothetical Invoice SaaS with a Java/Spring Boot API, PostgreSQL, cloud IAM, Kubernetes, export workers, object storage, and a SIEM/SOC. Events, rules, paths, IDs, and test results in the examples are **illustrative or synthetic data**, not actual production results.

## 2. The Nature of Detection: Hypotheses, Observations, and Decisions

Detection can be conceptually modeled as:

\[
\text{Detection result}
= f(\text{observations},\ \text{context},\ \text{logic},\ \text{time window},\ \text{data quality})
\]

Where:

- **Observations:** events, metrics, state changes, network flows, and other data.
- **Context:** asset, role, user, tenant, environment, business operation, and authorized behavior.
- **Logic:** conditions, correlations, thresholds, state machines, or statistical models.
- **Time window:** the interval during which an event occurs, is received, or is evaluated.
- **Data quality:** completeness, provenance, freshness, identity mapping, and sensor health.

### A Detection Does Not Directly See "Intent"

The system sees "user A was denied access to invoice B" or "a new service role was granted storage read permissions." It **does not directly see** whether that actor is an attacker or legitimate automation/operations. Detection logic makes a **conditional judgment**: this behavior is unusual enough or sufficiently violates policy to require handling.

### Detection Can Fail in Two Directions

**False positive:** alerting on activity that does not actually meet the defined risk condition.

**False negative:** activity that meets the detection definition fails to produce the expected signal/alert.

A finding can also be **inconclusive** if data is missing or context is insufficient. Do not force every case into the two labels "attack" and "benign."

### Results Are Inputs to Action, Not Final Conclusions by Themselves

An alert may lead to triage, a case, an incident, or a documented no-action decision. Detection does not replace the investigator, SOC actions, or the authority that accepts residual risk.

## 3. From Raw Data to Security Incident: Distinguishing the Terms

| Term | Operational Definition | Invoice SaaS Example |
| --- | --- | --- |
| **Telemetry** | Data streams generated/collected by the system to observe activity. | HTTP logs, audit events, auth decisions, cloud trail. |
| **Event** | A single occurrence with timestamp, source, subject/object, and attributes. | `invoice.read.denied` at time T by principal A. |
| **Signal** | A meaningful sign supporting a risk hypothesis. | A has multiple denied cross-tenant reads within a window. |
| **Indicator** | A specific trace/characteristic, optionally with context. | Repeated new admin grants outside a change window. |
| **Detection analytic/rule** | Logic mapping data and conditions to an outcome. | Join role-grant audit and approved changes within 10 minutes. |
| **Detection hit/match** | An event or group of events satisfying a rule. | A threshold match or policy violation. |
| **Alert** | A notification/work item generated from a match per routing policy. | High-priority access anomaly sent to the SOC queue. |
| **Finding** | An evidence-backed assessment of a security issue or property. | Control telemetry is inactive on a worker. |
| **Case** | An investigation record aggregating alerts, evidence, and actions. | Case on credential misuse containing multiple observations. |
| **Security incident** | An event/situation classified under the incident process. | Verified compromised account and data exposure. |
| **Response** | Containment, investigation, remediation, and recovery under authority. | Revoke token, lock session, and assess exposure. |

### Do Not Equate Events with Alerts

A service may generate millions of events per day, yet only a fraction match a detection. One alert may aggregate many events or many signals. Conversely, a single missing event can prevent an entire correlation rule from ever matching.

### An Incident Is Not Automatically Created Just Because Severity Is "Critical"

A rule's severity may reflect assumed risk; incident classification requires **evidence, scope, impact, and process**. A benign canary matching a rule may trigger a Critical alert without being a real attack.

## 4. How Do Detection, Prevention, Monitoring, and Response Differ?

| Category | Question | Example | Limitation |
| --- | --- | --- | --- |
| **Preventive control** | Stop unauthorized behavior before impact? | Server-side tenant authorization, IAM deny. | Can be bypassed or misconfigured. |
| **Detective control** | Identify suspicious activity/violations needing investigation? | Alert when IAM permissions change outside change control. | May occur after impact or miss cases. |
| **Monitoring/observability** | How is the system operating? | API latency, logs, metrics, traces. | Does not inherently carry a security hypothesis. |
| **Responsive control** | Contain, investigate, and handle the event? | Revoke credential, isolate workload. | Must be permitted by authority and safety conditions. |
| **Corrective/recovery control** | Fix root cause and restore trusted state? | Fix authz, rebuild host, restore backup. | Does not replace proving the incident was detected. |

### Security Logging Does Not Equal Detection

"We turned on audit logs" is a collection step; it does not create evaluation logic by itself. You need **source health, parsers, correlation, detection rules, alert routing, and action**.

### A SIEM Does Not Automatically Guarantee Detection

A log management and analytics platform can support detection, but installing a SIEM without data mapping, rules, and tests does not prove a security objective is met. Detections can also reside directly at the EDR, gateway, application, or cloud control plane rather than necessarily passing through a central SIEM.

### Do Not Use Detection to Compensate for Every Prevention Gap

An API that lets user A read tenant B's Confidential invoice is an **authorization defect** that must be fixed. Alerting on these reads serves as defense-in-depth and supports investigation; it **does not replace the requirement to block access**.

## 5. What Business Problems Does Detection Engineering Solve?

Detection should protect **critical assets and business capabilities**, rather than chasing flashy rule names.

| Business Asset | Threat/Action to Detect | Reason for Priority |
| --- | --- | --- |
| **Invoice records** | Cross-tenant denied access bursts, unusual bulk reads/exports. | Confidentiality and tenant isolation. |
| **Payment approval** | Out-of-policy state transitions/admin overrides. | Transaction integrity and fraud risk. |
| **Identity/session** | Suspicious privilege grants, revoked token use, session anomalies. | Account takeover and authorization. |
| **Storage exports** | Unexpected public policy, high-volume retrieval, expired link misuse. | Data disclosure. |
| **Cloud/Kubernetes** | Privileged role grants, newly exposed routes, policy disables. | Control-plane compromise, blast radius. |
| **Build pipeline** | Unauthorized signing/deploy identity use, unapproved artifacts. | Supply-chain integrity. |
| **Security telemetry** | Audit collector stopped, silent source, parser failures. | Loss of ability to prove detection operates. |
| **Recovery** | Backup policy changed, key access modified, restore failures. | Availability and resilience. |

### Not Every Signal Must Trigger an Immediate Alert

An approved change may only require an audit record; a highly sensitive IAM change outside a maintenance window may need a high-priority alert; a weak statistical anomaly may belong only in threat hunting. **Priority and action** must align with attacker capability, exposure, impact, and confidence.

## 6. Detection Scope: "Detect What, Where, and When?"

Every detection claim should describe at least:

- **Threat/behavior:** which adversary or violating behavior is considered?
- **Asset/data:** which service, endpoint, tenant, identity, resource, or host is protected?
- **Viewpoint:** external, authenticated low-privilege, privileged insider, compromised workload?
- **Environment:** production, staging, DR, cloud account, cluster, region, API version.
- **Observation path:** application events, identity logs, cloud audit, EDR, network telemetry.
- **Time:** window, source delay, ingestion lag, data retention, and as-of period.
- **Decision:** alert/not-alert, severity, dedup, routing, thresholds, and exceptions.
- **Evidence:** source, identity, version, test result, limitations.

### An Overly Broad Claim

"The SOC detects all unauthorized access attempts." This claim is nearly impossible to prove with a single rule or a finite set of tests.

### A Verifiable Claim

"For Invoice API endpoints in release R and tenants A/B in an equivalently configured test environment, when a user generates multiple denied access attempts to synthetic cross-tenant invoices within window W, the pipeline collects all events and generates an alert containing actor/tenant/resource category within the approved maximum latency."

The second claim specifies **data, logic, actor, expected behavior, time window, and scope** for testing.

## 7. Distinguishing Detection Coverage from Attack Coverage

A detection may observe the `authorization.denied` event; however, if an endpoint omits authorization entirely and **allows** cross-tenant data reads, there may be no denied events at all. The rule works correctly, yet the threat is missed because it is a **different class of behavior**.

### Coverage Levels

| Level | Question |
| --- | --- |
| **Asset coverage** | Which hosts/services/tenants emit telemetry? |
| **Data coverage** | Which fields/event types are generated, collected, and parsed completely? |
| **Technique coverage** | Which behaviors/threat hypotheses have associated analytics? |
| **Path coverage** | Are API versions, alternative routes, async workers, and control-plane actions visible? |
| **Test coverage** | Which scenarios are verified with fixtures and expected outcomes? |
| **Response coverage** | Do alerts have owners, runbooks, and triage outcomes? |
| **Time coverage** | What is operational status across shifts, after deploys, during source outages, or during maintenance? |

### Do Not Use Rule Count as the Denominator

"We have 500 rules" does not tell you whether they cover payment fraud, BOLA, or cloud admin grants on critical assets. One high-quality analytic on the right telemetry path can contribute more than 50 overlapping rules.

## 8. Threat-Informed Detection: Starting from a Hypothesis

A detection use case needs a link from **threat model/security requirement** to observable conditions.

### Structure of a Hypothesis

1. **Threat actor capability:** legitimate user or attacker with a leaked token?
2. **Objective:** read cross-tenant invoices or create an unauthorized export?
3. **Behavior sequence:** what types of API actions or policy changes could occur?
4. **Observable consequence:** which events/statuses reflect the behavior, and at which layer?
5. **Required telemetry:** fields, tenant/actor mapping, source, and parser.
6. **Detection logic:** thresholds, correlation, context, legitimate exclusions.
7. **Expected alert:** entity, severity, evidence, and routing.
8. **Known blind spots:** authorization bypass without deny logs, async paths, data loss.

### Two Easily Confused Hypotheses

**H-01:** "An actor attempts to read multiple invoices belonging to another tenant and is denied by the server." This may require detection on access-denied bursts.

**H-02:** "A BOLA flaw allows an actor to read another tenant's invoices." This may require a **cross-tenant access invariant check**, query/audit correlation, or runtime security tests; observing denies alone is insufficient.

### Using Frameworks Like ATT&CK in Their Proper Role

A behavior/technique taxonomy can help teams select hypotheses and communicate coverage. However, **tagging a rule with a tactic/technique does not prove the rule detects that technique**. You need data sources, valid tests, and clear version/scope.

## 9. From Hypothesis to Data Contract

A detection cannot operate reliably if minimal data does not exist or is interpreted inconsistently.

### Commonly Required Fields

| Field | Role | Common Pitfalls |
| --- | --- | --- |
| **event_type** | Identifies the action/security decision. | Event name changes while parser/rule stays unchanged. |
| **event_time** | Timestamp when action occurred at source. | Wrong host clock, inconsistent timezone/precision. |
| **ingest_time** | Timestamp when collector received event. | Confusing ingest lag with attacker timeline. |
| **source/service** | Where the event originated. | Missing region/instance/route attribution. |
| **actor_id** | Principal performing the action. | Using mutable email or untrusted user-supplied field. |
| **actor_type/role** | User/service/admin and privileges. | Taking role from client-supplied request. |
| **tenant_id** | Tenancy boundary. | Inconsistent mapping across API/worker/DB or missing. |
| **resource_type/id** | Protected object acted upon. | Dumping unnecessary sensitive IDs/data. |
| **action** | Read/update/export/grant/delete. | Duplicate event names with differing semantics. |
| **decision/outcome** | Allow/deny/failure and high-level reason. | Interpreting HTTP 200 as authorization ALLOW. |
| **correlation_id** | Links API→queue→worker→storage. | Each hop generates unjoinable IDs. |
| **auth_context** | Session assurance, token/client class. | Logging raw tokens instead of metadata. |
| **deployment_id** | Code and policy version/region/ring. | Alert lacks visibility into legacy routes. |
| **schema_version** | Controls parser/rule compatibility. | Silent field rename. |

### Do Not Put Raw Secrets/PII into Events Just for Context

Detection typically needs **actor reference, data class, outcome, and correlation** rather than invoice contents, passwords, tokens, or raw request bodies. Use pseudonymous IDs/approved references with appropriate access controls.

### Schema Evolution Is a Security Event

If a team renames `principal_id` to `actor_id` while the parser still reads the old field, the analytic may continue running "successfully" yet detect nothing. You need **contract tests, version migration, missing-field metrics, and canary detections**.

## 10. Detection Pipeline: From Source Systems to Responders

~~~mermaid
flowchart LR
    A["Applications / IAM / hosts / cloud audit"] --> B["Event generation"]
    B --> C["Collection / transport"]
    C --> D["Parsing, normalization, enrichment"]
    D --> E["Time-window correlation / detection analytics"]
    E --> F["Dedup, risk scoring and alert routing"]
    F --> G["SOC triage / case management"]
    G --> H["Containment / remediation / recovery"]
    I["Asset inventory, threat model and policy"] --> D
    I --> E
    J["Source health and synthetic canaries"] --> C
    J --> E
    H --> K["Lessons learned and tuning"]
    K --> E
~~~

### Potential Data Loss Points

- Source fails to log the event or logs the wrong security decision.
- Agent/collector is disabled, lacks permissions, or does not receive new versions.
- Queue/transport drops, duplicates, reorders, or delays events.
- Parser drops fields or maps user/tenant incorrectly.
- Enrichment source is stale; identity resolution mismatches.
- Detection rule is disabled, or filter/suppression is overly broad.
- Alert routing fails or queue is overloaded with no owner.
- Case/response lacks linked evidence and clear action.

### Why Is This an Assurance Problem?

A snapshot showing "rule enabled" checks only one point in the pipeline. To conclude detection capability is operating, you need **end-to-end evidence**: generating a valid canary at the source → collector/normalization → rule match → alert → SOC receipt within the expected window.

## 11. Data Sources That Support Detection

| Data Source | Observable Behavior | Typical Limitations |
| --- | --- | --- |
| **Application security audit** | Authorization decisions, sensitive business transitions. | Missing events in legacy/async code paths, unstandardized. |
| **Identity/IdP** | Login, MFA, account recovery, token/session events. | Does not see resource-level authorization inside the app. |
| **Cloud control-plane audit** | IAM grants, instance/storage/network policy changes. | Does not see full in-guest process behavior. |
| **Host/EDR** | Process, local privilege, binary/service changes. | Agent coverage, tamper/compatibility, sparse metadata. |
| **Network flow/DNS** | Destinations, connection patterns, egress changes. | Encrypted payload/identity semantics may be missing. |
| **API gateway/WAF** | HTTP routes, ingress auth, denials, request metadata. | Direct origin/backend routes bypassing the gateway. |
| **Database audit** | DB principal/query category/privilege activity. | App-level actor/tenant mapping may be missing. |
| **Storage audit** | Object reads/writes, policy changes, link access. | May be delayed or lack business principal attribution. |
| **Container/Kubernetes audit** | Pod/security policy changes, exec/role actions. | Managed control-plane logging scope varies by provider. |
| **CI/CD/Supply chain** | Runner/signing/deploy identity and artifact changes. | Does not cover post-deploy runtime misuse. |
| **Business transaction logs** | Approval workflow, export volume, refund anomaly. | Must not contain excessive PII; requires semantics. |

### There Is No Single "Best" Log Source for Every Threat

A cloud IAM role grant usually appears in cloud audit; a cross-tenant invoice read requires application authorization/data access evidence; a suspicious process requires endpoint telemetry. **Source selection must follow observable behavior**, not whichever SIEM table has the most records.

## 12. Data Quality and "Detector Health"

A detection can be treated as a control with multiple dependencies: sensors, collection, parsing, analytics, routing, and analyst workflows. You must check the **health of each link**.

### Metrics to Monitor

1. **Expected source coverage:** how many eligible hosts/services/tenants have the source.
2. **Event generation rate:** by asset class, business volume, and time of day.
3. **Field presence:** event_type, actor, decision, tenant, and correlation conforming to schema.
4. **Timestamp quality:** offset, event-time vs. ingest-time, late arrivals.
5. **Transport reliability:** drop/retry/backpressure/dead-letter events.
6. **Parser health:** parse failures, unknown schema versions, mapping errors.
7. **Enrichment freshness:** whether asset/identity/tenant registries are current and consistent.
8. **Rule execution:** enabled, version, schedule, latency, failed queries.
9. **Match/alert generation:** canary hits and routing paths.
10. **SOC delivery:** tickets/queues receiving correct priority, owner, and acknowledgement.

### "0 Events" Has Multiple Meanings

It could mean the service is idle, has no traffic, the collector lost permissions, a filter blocked everything, the parser dropped records, or retention/query settings are wrong. **Absence of data is not inherently absence of threat**.

### Source Health Canaries

A benign test action with a unique synthetic marker/correlation ID, generated on a schedule or after deployment, verifies that the event reaches analytics and triggers an alert under the right conditions. If the canary does not arrive, mark it **INCONCLUSIVE/UNKNOWN**—do not automatically put the rule in the PASS list.

## 13. Detection Types and Suitable Use Cases

No single detection technique applies to every class of behavior.

| Type | Principle | Example | Limitation |
| --- | --- | --- | --- |
| **Signature/indicator matching** | Match event against a known characteristic. | Revoked credential identifier still appears in allowed use. | Easily misses non-matching behavior; indicators go stale. |
| **Policy/invariant detection** | Observe violation of a security/business requirement. | A non-admin is granted the platform-admin role. | Must define trusted policy and exception semantics. |
| **Threshold** | Count/sum events within a window. | N denied cross-tenant reads/10 minutes. | Legitimate bulk workflows cause noise; slow behaviors may be missed. |
| **Correlation** | Join multiple sources/steps by entity/time. | New IAM grant near the time an object store policy is opened. | Join quality, timestamps, and late events heavily affect results. |
| **Sequence/state-machine** | Detect invalid sequences or state transitions. | Refund `PAID` without passing through permitted approval. | Missing intermediate events cause false conclusions. |
| **Anomaly/outlier** | Compare against statistical/behavioral baseline. | Export volume spikes unusually for a tenant tier. | "Unusual" does not automatically mean "bad"; baseline drift, seasonality. |
| **Behavioral/graph** | Actor–host–resource–action relationship patterns. | A new identity creates a role and reads secrets across many assets. | Complexity, entity resolution, and explainability. |
| **Risk-based correlation** | Combine asset criticality, behavior, context, and confidence. | Same action prioritized differently on signing host vs. test pod. | Risk weights require calibration and governance. |
| **Hunting hypothesis** | Analyst proactively searches for evidence lacking stable production alerts. | Review unusual support access during a period. | Coverage/latency may not meet real-time detection needs. |

### Policy-Based Detection Is Sometimes More Reliable Than Anomaly Detection

For example, "every platform administrator grant must go through an approved change" can be checked by **reconciling audit events against an approval register**, without needing machine learning models. When policy is clear, data is complete, and mapping is sound, this detection is easy to explain and retest.

### An Anomaly Is Not Automatically an Incident

A tenant exporting many invoices at month-end may be completely legitimate. Instead of alerting on raw numbers, incorporate **business calendar, tenant size, actor role, operation class, and approved bulk jobs**; at the same time, avoid suppressing all bad behavior just because an activity repeats.

## 14. Thresholds, Time Windows, and Detector Correctness

A threshold-based analytic requires a **counting unit, grouping key, window, time update semantics, and late-arriving data handling**.

### Choices That Change Meaning

- **Group by actor:** one account sending unusual requests.
- **Group by tenant:** multiple accounts within the same tenant coordinating.
- **Group by source IP/device:** multiple accounts from the same source, though NAT/proxy can mislead.
- **Group by resource:** one invoice accessed by multiple actors.
- **Event-time window:** based on when the behavior actually occurred.
- **Processing-time window:** based on when the analytic saw the event.
- **Tumbling/sliding/session windows:** can produce different hit counts and latencies.
- **Threshold + minimum diversity:** high deny count plus high distinct resource count.
- **Dedup/suppression:** avoid hundreds of alerts for the same campaign.

### Illustrative Example

Rule: "Alert when the same actor has at least 8 denied reads across at least 5 invoice IDs within 10 minutes." This is only an **educational threshold**; it must be calibrated using legitimate data, expected workload, and risk tier—not treated as an industry default.

### Event-Time vs. Ingest-Time

Suppose a collector loses network connectivity for 15 minutes and then delivers 20 events at once. If a rule processes by ingest-time and treats them all as occurring within one minute, it may cause a false alert burst or break sequence ordering. Define **allowed lateness, backfill/replay handling, ordering, event dedup**, and platform-specific watermarking.

### False Negatives from Join Key Errors

If `actor_id` differs between the API gateway and the app (email at the edge, subject ID in the app), correlation may split one actor into multiple entities. A **normalized_actor_id** field must be produced via governed mapping while preserving source provenance for auditability.

## 15. Entity Resolution: Identity, Tenant, Host, and Resource

A rule joining events from multiple places must know what "the same entity" means.

| Entity | Desired Stable Reference | Mis-mapping Risk |
| --- | --- | --- |
| **Human principal** | Verified subject/issuer + tenant binding. | Two IdPs sharing the same email are wrongly merged. |
| **Service identity** | Workload principal, trust domain, role/session. | Identical role names across two cloud accounts. |
| **Host** | Instance/node/resource ID + validity interval. | IP/hostname reused after rebuild. |
| **Pod/container** | Pod UID/container ID + cluster/namespace. | Pod name reused upon restart. |
| **Business resource** | Object type, stable ID, tenant/owner mapping. | Untrusted client-supplied tenant ID. |
| **Session** | Session reference/fingerprint, not raw token. | Failing to distinguish reused/rotated sessions. |
| **Cloud action** | Account, region, principal, API action, resource. | Using display name instead of immutable role/resource ID. |

### Privacy and Correlation Can Be Achieved Together

There is no need to log full emails, full IPs, or invoice contents in every event. Use **pseudonymous stable references** within a governed scope, restricting re-identification capability and access by data classification.

### Do Not Label Activity Malicious Based on Stale Enrichment

A user changed roles, yet the enrichment cache still labels them Admin. A role-based rule may assign the wrong severity. Use **event-time authorization context** when available, enrichment temporal validity, and "context missing/stale" flags.

## 16. Detection Engineering Lifecycle

~~~mermaid
flowchart TD
    A["Threat/security requirement + risk context"] --> B["Detection hypothesis and use-case design"]
    B --> C["Data source and field-contract assessment"]
    C --> D["Rule / analytic implementation"]
    D --> E["Benign fixtures, negative and regression tests"]
    E --> F["Review, approve and version detection"]
    F --> G["Deploy to selected environment / tenants"]
    G --> H["Observe canary, health, alert and triage outcomes"]
    H --> I{"Effective and useful?"}
    I -- "Yes" --> J["Operate and continuously reassess"]
    I -- "False alerts / blind spots" --> K["Tune logic, data, enrichment or routing"]
    I -- "No longer relevant" --> L["Retire with documented decision"]
    K --> D
    J --> B
    L --> M["Archive provenance and historical evidence"]
~~~

### Each Phase Needs Deliverables

| Phase | Output |
| --- | --- |
| **Threat selection** | Protected asset, risk, attacker viewpoint, hypothesis. |
| **Data readiness** | Source owner, schema contract, expected completeness/freshness. |
| **Design** | Logic, time-window, entity key, severity/routing, limitations. |
| **Implementation** | Versioned query/rule, parser/enrichment dependencies. |
| **Validation** | Positive/negative fixtures, test IDs, expected and observed alerts. |
| **Deployment** | Approved change, environment/tenant scope, rule version and enabled state. |
| **Operation** | Source health, alert quality, triage feedback, missed-event analysis. |
| **Improvement** | Retuning, additional data, rule split/merge, updated runbook. |
| **Retirement** | Justification, owner, replacement/coverage mapping, and rollback plan. |

### "Done" Is Not "Rule Merged"

A rule sitting in Git that is not enabled in production, or enabled while the parser lacks data, **has not achieved operating effectiveness**. The lifecycle must reach **observed canary/alert delivery and SOC acknowledgement** under the right release and scope.

## 17. Detection Use Case Specification: What Must Be Described?

A use case can be recorded in a Detection Catalog:

| Attribute | Meaning |
| --- | --- |
| **Use-case ID/name** | Unique identifier, unambiguous purpose. |
| **Security objective/threat** | Risk to make visible, requirement, and business impact. |
| **Assumptions** | Is authz enforced? Is log source sufficient? Is actor ID trusted? |
| **Scope** | Environment, cluster, tenants, APIs, versions, population. |
| **Data contract** | Event types, required fields, schema versions, retention. |
| **Analytic logic** | Predicate, correlation keys, windows, thresholds. |
| **Expected outcome** | When to alert; when not to alert. |
| **Priority/risk semantics** | Asset criticality, actor capability, impact, confidence. |
| **Known blind spots** | Missing API paths, late events, lack of DB/worker logs. |
| **False-positive sources** | Approved bulk jobs, maintenance, synthetic load tests. |
| **Owner/reviewer** | Engineer, data owner, SOC, service owner, risk authority. |
| **Test plan** | Synthetic fixtures, negative tests, canary, source failure tests. |
| **Runbook** | Triage questions, initial containment authorization, escalation. |
| **Evidence** | Code/version, source health, rule matches, alert/case trace. |
| **Change/expiry** | Ruleset version, exceptions, review cadence, reassessment triggers. |

### A Good Use Case Must Include **Non-Alert** Conditions

If only positive conditions exist, the rule will easily produce false positives. For example: an authorized test account generating three denied events **below threshold** should not generate a High alert; an approved migration job with sufficient context may be logged for audit without creating an incident alert; an unknown source must not **silently PASS**.

## 18. Layered Detector Model on the Same Event

Suppose a user from tenant A repeatedly attempts to read invoice B:

1. **Preventive:** server-side object authorization denies the request.
2. **Source event:** app emits `invoice.read.authorization_denied` with actor/tenant/object type and correlation ID.
3. **Threshold detector:** multiple denies within W minutes produce a signal.
4. **Context enrichment:** actor role, asset sensitivity, whether legitimate workflow retry.
5. **Routing:** alert sent to an owned queue, with minimal evidence refs.
6. **Triage:** inspect account activity, sessions, API version, and potential misconfiguration.
7. **Response:** may lock session or request owner review when evidence and authority suffice.
8. **Security assurance:** prove from test canary to alert, while also assessing false negatives.

### A Detection Should Be Tested at Least at Two Levels

**Logic test:** given event fixtures, does the rule match when conditions hold and not match when conditions do not hold?

**End-to-end test:** does the application emit the right event on the actual endpoint, does the collector receive it, does the parser normalize it, does the rule execute, and does the alert arrive within SLA?

Testing logic only on a hand-crafted CSV provides no evidence that **production sources** emit events matching that CSV.

## 19. Java/Spring Boot Example: Generating Structured Security Events

Good events must originate from a **server-trusted security decision**—not by taking `tenantId` from an HTTP header and treating it as a verified identity.

### Event-Emitting DTO and Interface

~~~java
package example.invoice.assurance;

import java.time.Instant;
import java.util.UUID;

public record AuthorizationAuditEvent(
    String schemaVersion,
    String eventType,
    Instant eventTime,
    String service,
    String verifiedActorId,
    String verifiedTenantId,
    String resourceType,
    String resourceReference,
    String action,
    String decision,
    String reasonCategory,
    UUID correlationId,
    String deploymentId
) {}

public interface SecurityAuditPublisher {
    void publish(AuthorizationAuditEvent event);
}
~~~

### Where Events Are Emitted in the Service

~~~java
package example.invoice.assurance;

import java.time.Clock;
import java.util.UUID;

public final class InvoiceAuthorizationService {
    private final InvoiceRepository invoices;
    private final SecurityAuditPublisher events;
    private final Clock clock;
    private final String deploymentId;

    public InvoiceAuthorizationService(
            InvoiceRepository invoices,
            SecurityAuditPublisher events,
            Clock clock,
            String deploymentId) {
        this.invoices = invoices;
        this.events = events;
        this.clock = clock;
        this.deploymentId = deploymentId;
    }

    public boolean canRead(
            VerifiedPrincipal principal,
            UUID invoiceId,
            UUID correlationId) {
        boolean permitted = principal != null
            && principal.mayReadInvoices()
            && invoices.belongsToTenant(
                invoiceId, principal.verifiedTenantId());

        // References are approved synthetic/opaque IDs, not raw PII.
        events.publish(new AuthorizationAuditEvent(
            "1.0",
            "invoice.read.authorization_decision",
            clock.instant(),
            "invoice-api",
            principal == null ? "anonymous" : principal.auditSubject(),
            principal == null ? "none" : principal.verifiedTenantId(),
            "invoice",
            invoiceId.toString(),
            "READ",
            permitted ? "ALLOW" : "DENY",
            permitted ? "POLICY_ALLOWED" : "NOT_AUTHORIZED",
            correlationId,
            deploymentId
        ));
        return permitted;
    }
}
~~~

`InvoiceRepository`, `VerifiedPrincipal`, and `SecurityAuditPublisher` are **conceptual interfaces/types that must be implemented, validated, and tested** in a real application. The snippet illustrates the event contract rather than providing a complete authorization framework; the entrypoint must reject the request when `canRead` returns false. In practice, errors/timeouts in event publishing must follow a **safe failure policy**, avoiding fail-open paths or unmanaged transaction loss caused by logging failures.

### Limitations to Consider

- `belongsToTenant` must handle missing objects, tenant spoofing, and DB errors safely; the simple example does not handle all error paths.
- Never use raw request bodies or `Authorization` headers as the actor; the principal must be verified.
- When logging fails, define **audit-loss handling and compensating queues/retries** rather than silently assuming the event exists.
- On high-volume paths, synchronous logging can increase latency; choose delivery design according to threat/SLO and durability requirements.
- API-layer authorization does not replace checks in workers, caches, or downloads if those paths have separate access.
- Do not log full invoice contents or credentials.

## 20. Illustrative JSON Event and Data-Quality Contract

~~~json
{
  "schema_version": "1.0",
  "event_type": "invoice.read.authorization_decision",
  "event_time": "2026-11-28T03:00:00Z",
  "source": {
    "service": "invoice-api",
    "environment": "sandbox",
    "region": "region-example",
    "deployment_id": "invoice-api-R-example",
    "instance_id": "api-pod-example"
  },
  "actor": {
    "subject_ref": "synthetic-user-a",
    "identity_class": "tenant_user",
    "tenant_ref": "synthetic-tenant-a",
    "role": "Viewer"
  },
  "resource": {
    "type": "invoice",
    "reference": "synthetic-invoice-b",
    "tenant_ref": "synthetic-tenant-b",
    "classification": "CONFIDENTIAL"
  },
  "action": "READ",
  "decision": "DENY",
  "reason_category": "CROSS_TENANT_POLICY",
  "correlation_id": "example-correlation-001",
  "request_path_class": "invoice-detail",
  "contains_secret_values": false
}
~~~

### Do Not Let Events Become Unsourced Assertions

In real code, `resource.tenant_ref` must come from an authoritative lookup/security decision, not from an untrusted request payload. If the app **does not know the resource tenant** when denying a nonexistent object, record unknown/none instead of guessing cross-tenant. The sample event above assumes corresponding authoritative synthetic data.

### Schema Tests to Check

**Required fields, enum semantics, source identity, timestamp precision, cardinality, version changes, masking, and correlation**. If an event lacks an actor, a per-actor detector must report a data-quality gap rather than grouping all requests into `unknown` and firing a noisy combined alert.

## 21. Detection Logic Example with SQL-Style Analytics

The pattern below describes a **windowed query over normalized data**, not an arbitrary production query. It assumes the `security_events` table contains fields from the schema, with `:window_end` and thresholds provided by policy.

~~~sql
-- Illustrative PostgreSQL-style logic over synthetic events.
-- A scheduled runner must manage windows, late events, dedup,
-- tenant/actor identity validity and alert delivery separately.
SELECT
    actor_id,
    actor_tenant_id,
    COUNT(*) AS denied_count,
    COUNT(DISTINCT resource_ref) AS distinct_invoices,
    MIN(event_time) AS first_seen,
    MAX(event_time) AS last_seen
FROM security_events
WHERE event_type = 'invoice.read.authorization_decision'
  AND decision = 'DENY'
  AND resource_type = 'invoice'
  AND environment = 'production'
  AND data_quality = 'VALID'
  AND event_time > (:window_end - INTERVAL '10 minutes')
  AND event_time <= :window_end
GROUP BY actor_id, actor_tenant_id
HAVING COUNT(*) >= 8
   AND COUNT(DISTINCT resource_ref) >= 5;
~~~

### What the Query Does **Not** Do

- Does not prove all events arrived completely or that `actor_id` is uncorrupted.
- Does not detect BOLA when access is **wrongly allowed against policy**, because it filters only DENY.
- Does not handle **dedup/late-event handling**, enrichment, alert routing, or exception management.
- Does not distinguish an authorized tester checking a sandbox from a real attacker without context.
- Does not prove that 8/5/10 minutes are appropriate thresholds; baseline, cost, and retesting are required.

### Necessary Upgrades

You can add verified actor role, tenant/resource classification, trusted maintenance context, and correlation with authentication changes. However, the more joins you add, the more critical **data completeness and semantics** become; document these assumptions in the use-case spec.

## 22. Detection-as-Code Example: A Rule Specification

Detection-as-code means versioning logic, metadata, tests, and deployment procedures as a reviewed artifact. The YAML example below is an **illustrative organizational format**, **not official syntax for a SIEM or immediately runnable Sigma**.

~~~yaml
schema_version: "1.0"
kind: "detection_analytic_example"
detection_id: "DET-INVOICE-DENIED-BURST-001"
title: "Repeated denied invoice reads by an actor"
status: "ILLUSTRATIVE_NOT_DEPLOYED"
scope:
  service: "invoice-api"
  environment: "production"
  data_sources:
    - "application-security-audit"
  schema_versions:
    - "1.0"
security_context:
  objective: "Detect suspicious resource access attempts"
  threat_hypothesis: >
    A principal may repeatedly attempt to access invoice
    resources outside its approved scope.
  related_requirement: "REQ-TENANT-OBJECT-AUTHZ"
required_fields:
  - "event_type"
  - "event_time"
  - "actor_id"
  - "actor_tenant_id"
  - "resource_ref"
  - "decision"
logic:
  filter:
    event_type: "invoice.read.authorization_decision"
    decision: "DENY"
  group_by:
    - "actor_id"
    - "actor_tenant_id"
  window: "10m"
  minimum_events: 8
  minimum_distinct_resource_refs: 5
  note: "Thresholds are examples, not production defaults"
outputs:
  severity: "CONTEXT_DEPENDENT"
  route_to: "SOC-application-queue"
  include_raw_credentials: false
validation:
  required_tests:
    - "DE-T01"
    - "DE-T02"
    - "DE-T06"
    - "DE-T16"
  require_end_to_end_canary: true
  on_missing_source: "UNKNOWN_NOT_PASS"
owners:
  engineer: "Detection Engineering"
  data: "Invoice Application Team"
  triage: "SOC"
reassessment_triggers:
  - "new-api-version"
  - "audit-schema-change"
  - "tenant-identity-mapping-change"
  - "parser-change"
  - "high-noise-or-missed-detection"
~~~

### Correct Logic Is Insufficient Without Deployment Evidence

A rule in Git may PASS offline tests yet not be enabled in the right tenant/region, or production may be running an older version. You need **commit/rule digest, deployment scope, enabled state, observed run, source health, and canary-to-alert evidence**.

## 23. Precision, Recall, Specificity, and False-Alarm Economics

To quantify a detector, you first need a **ground-truth set** of verified scenarios. Definitions:

| | Behavior Truly Belongs to Positive Class | Behavior Truly Belongs to Negative Class |
| --- | --- | --- |
| **Detector reports positive** | True Positive (TP) | False Positive (FP) |
| **Detector reports negative** | False Negative (FN) | True Negative (TN) |

Commonly used formulas:

\[
\operatorname{Precision}=\frac{TP}{TP+FP},\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}
\]

\[
\operatorname{FPR}=\frac{FP}{FP+TN},\qquad
\operatorname{Specificity}=\frac{TN}{TN+FP}
\]

For example, in a **defined labeled test set**, assuming TP = 60, FP = 20, FN = 10, TN = 910:

- Precision = 60/80 = **75%**.
- Recall = 60/70 ≈ **85.7%**.
- False Positive Rate = 20/930 ≈ **2.15%**.

These are **not** metrics of a real production system and cannot be inferred directly from production alert counts. Ground truth in practice is hard to establish: missed cases do not automatically appear in the backlog.

### The Base-Rate Problem

When malicious behaviors are rare, even a detector with a low FPR can generate many false alerts relative to true alerts. If the SOC optimizes purely for "maximum sensitivity," analysts get flooded and handling time for critical alerts rises.

### Do Not Rely on a Single Metric

High precision achieved by alerting only on an ultra-rare behavior may miss most of the threat population (low recall). High recall achieved by alerting on every request causes precision to collapse. Consider **criticality, miss cost, analyst capacity, response action**, and confidence in ground truth.

### Avoid Inferring Recall = 100% Because There Were No Incidents

Having no confirmed misses does not prove FN = 0. To evaluate relative recall, use **controlled test cases, authorized adversary simulation, historical labeled datasets, or independent review**, and document sampling bias.

## 24. Tuning, Exclusions, and Bounded Suppression

Tuning helps reduce noise, yet every change to thresholds, filters, or suppressions can increase false negatives.

### Three Cases That Must Be Separated

1. **False-positive disposition:** evidence proves the observation is benign under the rule's definition.
2. **Approved exception:** behavior warrants alerting, but risk is accepted within an authorized time/scope.
3. **Suppression/tuning:** modifying the analytic or routing to reduce hits; must prove it does not hide critical threats.

### Valid Example

A migration batch account is authorized to read many invoices during a maintenance window. It can be classified via **trusted change ID, owner, exact service identity, window, and expected resource class**, rather than suppressing all `invoice.export` events from every user.

### Dangerous Suppressions

- Ignoring all alerts from the "internal IP range" even though attackers can operate inside the internal network.
- Whitelisting an entire cloud account or overly broad role because of one maintenance job.
- Suppressing by mutable/reusable username.
- Disabling a rule indefinitely after a few false positives without owner/expiry.
- Changing thresholds just to make the pipeline pass without assessing missed attacks.

### Sound Tuning Process

**Collect labeled feedback → identify root cause (bad event/data, rule semantics, legitimate workflow) → propose narrow change → regression test positive/negative sets → review/approve → deploy version → monitor canary/noise/misses → rollback if needed.**

Record rationale and **rule diff**—not merely "reduced alerts by 90%," because that number could also result from a disabled source.

## 25. Detection Testing: Unit, Integration, and End-to-End

A rule needs multiple testing layers to avoid false conclusions:

| Test Level | Input | What It Proves | What It Does Not Prove |
| --- | --- | --- | --- |
| **Schema/contract** | Synthetic structured events. | Fields, enums, parsing, and validation contract. | Production sources actually generate enough events. |
| **Unit analytic** | Labeled event fixtures. | Threshold/filter/correlation logic under assumptions. | Collector/transport/SIEM delivery. |
| **Regression** | Prior positive/negative fixture suite. | Rule changes do not break known cases. | Absence of blind spots outside fixtures. |
| **Integration** | Source→parser→analytic in test pipeline. | Specific components integrate properly. | Production routes/identities/regions match test. |
| **End-to-end canary** | Authorized synthetic action at business source. | Event generated, ingested, matched, alert routed in scope. | All attack variants are detected. |
| **Adversarial validation** | Controlled threat emulation in sandbox, under RoE. | Selected behavior/hypothesis is visible under realistic conditions. | Detection of all techniques or other environments. |
| **Failure-mode** | Collector loss, delay, malformed event, parser change. | Alert/evidence-health behavior when dependencies fail. | System self-recovers in every outage. |
| **Operational drill** | SOC receives a defined test alert. | Triage/runbook/ownership/SLA observed. | Production containment always succeeds. |

### Positive and Negative Tests Are Equally Important

Creating a fixture with 8 denied events shows the rule matches as expected, but you must also test 7 events, 8 events on only 2 objects, different actors, different tenants, outside-window events, duplicates, and missing-field events to prove the rule is not overly broad.

### Canaries Must Be Harmless

Use **synthetic principals/resources, a sandbox, or a bounded authorized production environment**, with a distinct canary marker and downstream observation. Do not generate real credential misuse, bulk exfiltration, or availability disruption just to "test detection." Riskier tests require separate authorization, safe methods, and incident contacts per RoE.

## 26. Detection Test Fixtures Must Have Ground Truth

A fixture suite should store **security hypothesis, expected output, and reason**, rather than just a few unlabeled events.

| Fixture | Content | Expected |
| --- | --- | --- |
| **F-01** | One actor has 8 denied reads across 5 resource IDs within 10 minutes. | MATCH with the illustrative rule. |
| **F-02** | Same actor has only 7 denied reads across 5 resources. | Does not match threshold. |
| **F-03** | 8 denies across only 2 distinct resources. | Does not match diversity condition. |
| **F-04** | 8 denies split across two actors, 4 each. | Does not match per-actor rule. |
| **F-05** | Events from two tenants must not merge on actor/tenant key. | Independent grouping. |
| **F-06** | Identical events replayed with same event IDs. | No inflated count if dedup contract specifies. |
| **F-07** | Some events arrive late, but event_time is still within window. | Handled per documented lateness policy. |
| **F-08** | Missing actor_id in an event. | Quarantine/data-quality signal, not silently counted. |
| **F-09** | Source stops sending events. | Source-health UNKNOWN/FAIL, not "detector PASS." |
| **F-10** | Benign approved migration creates a pattern matching the rule. | Alert/classification matches narrow, time-bound exception. |
| **F-11** | One allowed cross-tenant read violating policy in synthetic data. | Requires complementary detection/test; denied-only rule is insufficient. |
| **F-12** | New parser/schema version changes a field. | Contract validation detects drift before silent production failure. |

### Be Careful When Defining Duplicates

Two legitimate HTTP requests may share actor/resource/action/close timestamps yet **not be duplicates**. Idempotency/dedup must rely on **trusted event identifiers/source semantics**, not overly broad fuzzy keys that discard real signals.

### Test Corpora Must Be Versioned

Tie fixtures and expected results to rule version, schema version, and evaluation engine. When a rule is tuned, re-run prior cases to see **which cases changed outcome and why**.

## 27. False Negative Analysis: Missing Rule or Missing Signal?

False negatives are not always caused by a badly written rule:

1. **Source absence:** legacy endpoint does not emit events.
2. **Collection gap:** collector lacks permission to read a cloud account.
3. **Transport loss:** queue drops under backpressure, retries expire.
4. **Parsing mismatch:** event changes schema, new field dropped.
5. **Wrong identity join:** actor IDs diverge across API/IdP/worker.
6. **Late arrival:** event arrives outside the evaluation window.
7. **Threshold issue:** behavior stays below threshold or distributes across entities.
8. **Suppression bug:** overly broad exception/suppression.
9. **Rule disable/version drift:** production does not run the same rule that was tested.
10. **Alert routing failure:** analytic matches, but alert never reaches the SOC.
11. **Unmodeled threat behavior:** attacker uses a success path that emits no deny event.
12. **Tampering:** compromised actor modifies/disables sensors or deletes logs before shipping.

### Layer Classification

| Layer | Additional Test |
| --- | --- |
| Source | App/business behavior test + event generation assertion. |
| Collection | Expected source inventory, canary, agent permissions. |
| Parser | Schema conformance tests, invalid-field alerts. |
| Analytic | Labeled fixtures, positive/negative threshold tests. |
| Context | Identity/asset enrichment validity, temporal mappings. |
| Routing | Alert delivery test, queue/ticket health. |
| Response | SOC drill, owner acknowledgement, escalation. |

### Do Not "Fix the Rule" When the Root Cause Is in the Data

Increasing threshold sensitivity will not help if the service produces no logs. Conversely, dumping every field into logs will not fix an analytic with wrong semantics and can expose sensitive data. Locate the **failing layer** first.

## 28. Source Health and Pipeline Blindness

A mature detection program must detect **loss of detection capability** as a security control failure.

### Essential Health Signals

- Expected heartbeat and valid event volume by active source population.
- Parser error rate and missing required fields.
- Ingestion lag, queue backlog, dropped/duplicate data.
- Rule execution schedule/last success and query errors.
- Deployed rule version, enabled status, and last known canary pass.
- Destination queue/ticket/notification health.
- Time synchronization and identity mapping freshness.
- Telemetry retention/access constraints.

### When There Are Zero Events, Ask Two Questions

**Was the source expected to emit events during that period?** If yes, inspect source generation/transport. **If there was no activity**, an independent source-health canary/heartbeat can verify connectivity without automatically proving every event type works.

### Fail-Open/Closed in Detection Operations

A detection pipeline usually should not block every business transaction merely because the SIEM has a transient outage—except for purposefully designed security-critical audit semantics. However, losing audit on a privileged operation may require **rejecting, durable queuing, degrading, manual approval, or escalation** depending on threat/risk/SLO.

Do not use "log failure never blocks anything" as a permanent default; equally, do not automatically kill production on any collector error. Define a **safe failure contract** for each control.

### Source Health Also Needs Independence

A compromised host agent can spoof healthy status. For critical assets, use relatively independent sources such as cloud audit, gateway logging, app events, and receiver-side liveness/canaries; explicitly state trustworthiness assumptions.

## 29. Detection Latency and Time Bounds

Users may expect "near real-time" detection, but actual latency has several components:

\[
L_{\text{end-to-end}} =
L_{\text{generate}}+
L_{\text{collect}}+
L_{\text{transport}}+
L_{\text{parse}}+
L_{\text{evaluate}}+
L_{\text{route}}
\]

This is a simplified additive model; in parallel and batch architectures, measure observed end-to-end latency rather than merely summing configuration numbers.

### Timestamps That Must Be Distinguished

- **Event time:** action occurs at the source.
- **Collection time:** agent receives the event.
- **Ingestion time:** pipeline receives it.
- **Rule evaluation time:** analytic runs/matches.
- **Alert delivery time:** SOC queue receives it.
- **Acknowledgement/triage time:** analyst opens and assesses it.
- **Containment time:** exposure-reducing action takes effect.

### What Does MTTD Mean?

Organizations use *Mean Time to Detect* with different definitions (from initial compromise, first observable behavior, or first event). Every metric must record **start/end event definitions, cohort, timestamp confidence, sample, and censored/unknown cases**. Do not compare MTTD across two systems if they measure from different starting points.

### Lateness and Clock Drift

A host with clock skew can produce negative calculated latency or misordered event sequences. Ensure NTP/time source health, event-time/receive-time provenance, and a late-arriving event policy.

## 30. Alert Enrichment and Triage: Detection Must Lead to Decisions

An alert may be logically valid yet unhelpful if the SOC does not know which asset or behavior matters.

### Minimum Context for an Alert

| Field | Value |
| --- | --- |
| **Detection ID/version** | Identifies which rule matched and which test/routing version applied. |
| **Security hypothesis** | Why investigation is needed, related requirement. |
| **Time interval** | First/last seen, event vs. ingest timestamps. |
| **Actor/asset references** | Trusted principal, host, tenant/resource category. |
| **Observed behavior** | Event count, distinct objects, sequence, decision. |
| **Risk signals** | Business asset criticality, privileged actor, data class. |
| **Confidence/quality** | Missing fields, stale enrichment, source-health status. |
| **Evidence references** | Traceable to raw redacted events and provenance. |
| **Suggested triage** | Verify identity, approved change, asset state, customer impact. |
| **Owner/escalation** | SOC queue, service contact, incident criteria. |

### Two Questions of Triage

**Is the detection match accurate given the data and logic?** Then: **is the behavior actually suspicious or a policy violation in business context?** An accurate rule match can result in a benign disposition; an alert not matching expectations can indicate a detection defect.

### Avoid Over-Automation in Response

Automatically locking accounts, isolating hosts, or revoking IAM roles can cause outages or destroy forensic evidence. Require **authorization, confidence threshold, false-positive cost analysis, rollback, safe stop, and SOC ownership** before automating containment.

## 31. How Do Detection and Incident Response Connect?

A detection should have a **runbook**, not just a rule name and severity level.

### Runbook for Denied Cross-Tenant Burst

1. **Verify alert:** rule/version, event quality, unique actor/tenant, and test marker.
2. **Assess legitimacy:** approved test/migration, unusual client retry, support case.
3. **Scope behavior:** API routes/versions, number of distinct resources, session and identity changes.
4. **Check preventive effectiveness:** were all requests DENIED, or were there policy-violating ALLOWs?
5. **Check data exposure:** synthetic examples, authorized query/audit with data minimization; avoid bulk customer data.
6. **Review associated signals:** auth anomalies, role grants, export jobs, storage access, cloud changes.
7. **Classify:** benign, false positive, suspicious, confirmed incident, or insufficient evidence.
8. **Escalate:** account/service owner, SOC lead, privacy/incident team as needed.
9. **Contain and recover:** within authority; rotate/revoke, patch policy, preserve evidence.
10. **Feed back:** update detection logic, security requirement, source coverage, test corpus.

### Detection Quality Depends on Response Outcomes

A detector with high precision whose alerts route to an unmonitored queue has **low operating effectiveness for response objectives**. Assessment must cover **delivery, owner, acknowledgement, triage correctness, and escalation**.

### Detection Does Not Grant Unlimited Investigation Access

The SOC must adhere to data minimization, role-based access, and incident legal/privacy requirements. An alert does not automatically authorize accessing arbitrary mailboxes, tenants, or customer data.

## 32. Detection-as-Code and Change Governance

A detection should be managed like security-impacting software:

- Rule source/version, reviewers, change approval.
- Dependency schema/parser/source contracts and data owners.
- Positive/negative test fixtures, canary results, regression history.
- Deployment target and feature rollout scope.
- Suppression/exception/threshold metadata.
- Alert route/runbook and responsible SOC team.
- Kill-switch/rollback and incident handling if a detector causes overload.
- Audit trail for enable/disable, query/logic edits, and privileged users.
- Reassessment triggers when threats, APIs, platforms, or business models change.

### Different Types of Changes

**Rule logic updates** require analytic tests. **Event schema changes** require producer/consumer contract tests. **Routing changes** require alert-delivery tests. **New environment/tenant enablement** requires source inventory and canaries. **Suppression changes** require testing for false-negative side effects.

### Green CI Does Not Equal Production Detection PASS

Rule YAML may pass lint and offline fixtures while the runtime engine exhibits syntax/runtime differences or the query is disabled. Operating conclusions must rest on **deployed rule identity + successful execution + end-to-end canary + SOC delivery**.

## 33. Detection Review: Design Effectiveness and Operating Effectiveness

Security assurance commonly distinguishes two layers:

**Design effectiveness:** does the hypothesis match the threat? Is the rule placed at the right observation point? Can the data sources produce the needed evidence? Are thresholds and exceptions reasonable? Have false negatives been considered?

**Operating effectiveness:** are events actually generated and collected properly? Do rules run across the expected population? Do canaries match and alerts reach the SOC within the window? Do analysts receive and investigate them? Are source outages detected?

| Evidence | What It Supports | What It Does Not Support |
| --- | --- | --- |
| Threat/use-case document | Rationale and design scope. | That production is running. |
| Rule source in Git | Intended logic/version. | That the rule is enabled/effective. |
| Offline unit tests | Logic on fixtures. | Production event generation. |
| Collection coverage report | Sources registered/reporting. | That all required events are delivered. |
| Runtime rule execution status | Analytic executes without error. | Correct output on threats lacking data. |
| End-to-end benign canary | One test path is detected and routed. | That all variants/regions pass. |
| Incident case | Ability to investigate one scenario. | Zero missed incidents. |
| Independent evidence challenge | Confidence/contradictions can be checked. | Absolute guarantee over all future events. |

### Detection Capability Is Scoped and Time-Bounded

"Use case DET-X is effective in release R, telemetry population P, evaluation window T" is a testable claim. Never write "the detector will always catch every attacker" or "the SOC is completely secure" from a single test.

## 34. Claim–Argument–Evidence (CAE) for Detection

### Sample Claim

> "For Invoice API services, API versions, and tenant cohorts in population P of release R, use case DET-INVOICE-DENIED-BURST-001 has valid telemetry sources, analytics running per policy, detects synthetic denied-access sequences meeting threshold, and routes alerts to the SOC within the approved SLA window; exceptions and blind spots are documented separately."

### Argument to Prove

1. **Risk relevance:** threat hypothesis has a clear business/security objective and attacker capability.
2. **Complete applicable scope:** right sources, API versions, environments, asset population.
3. **Data quality:** field contract, timestamps, actor/tenant mapping, and collectors meet requirements.
4. **Logic correctness:** unit positive/negative fixtures and threshold behavior are accurate.
5. **Runtime deployment:** rule version, enabled state, schedule, parser/mapping align.
6. **End-to-end effectiveness:** canary action generates event, matches, alerts, SOC receives.
7. **Operations:** runbook, on-call ownership, triage, and escalation work.
8. **Risk transparency:** false negatives, untested paths, exceptions, data gaps are disclosed.
9. **Reassessment:** change/incident/schema/source health triggers lead to retesting.

### CAE Evidence Matrix

| Assertion | Appropriate Evidence | Counter-Evidence / Limitation |
| --- | --- | --- |
| Use case fits threat. | Approved threat model, requirement, and asset risk. | Other attack paths outside chosen observables. |
| Source is complete. | Independent service inventory, source health, valid event volume. | Unregistered API v1 may be missed. |
| Schema is accurate. | Contract tests, parser output, missing-field metrics. | Wrong event semantics despite valid fields. |
| Logic is correct. | Positive/negative fixtures, replay, reviewed rule diff. | Fixtures may not represent real traffic. |
| Deployed in right scope. | Runtime version/tenant/region mapping and execution status. | A rule enabled in staging does not apply to production. |
| Canary is detected. | Source event ID → normalized event → match → alert/ticket ID. | Only one tested behavior/window. |
| SOC takes action. | Receipt/acknowledgement, runbook exercise, case decision. | Real incident complexity may differ from tests. |
| Source outage is detected. | Collector failure canary, health alert, unknown status. | Sensor compromise could spoof healthy status. |
| Risk is governed. | Finding/exception owners, expiry, remediation retest. | Accepted risk is not a control PASS. |

### Contradictory Evidence

If CI shows the rule enabled yet the production collector receives no events from API v1, the claim "all Invoice APIs covered" is refuted or only achieves PARTIAL. If a canary generates an event yet the alert queue never receives it, **logic match PASSes while end-to-end detection FAILs**; do not average the two into an overall PASS.

## 35. Security, Privacy, and Trustworthiness of Detection Data

Detection systems often hold sensitive data: user IDs, hostnames, access paths, account roles, customer metadata, internal architecture, and unremediated findings.

### Protecting the Event/Data Pipeline

1. **Data minimization:** log only fields supporting hypotheses, investigation, and policy.
2. **Sensitive fields:** mask/encrypt/restrict PII, credentials, secrets, and invoice data.
3. **Least-privilege ingestion:** agents have rights only to ship appropriate data, not read arbitrary tenant tables.
4. **Collection integrity:** trusted source identities, transport protection, audit trail.
5. **Storage access:** SOC analysts granted access by role/purpose; no public dashboards containing raw telemetry.
6. **Retention:** sufficient for incident/regulatory purposes, with deletion/hold policy.
7. **Cross-border/vendor:** assess where providers/SIEMs store or process event data.
8. **Tamper resistance:** host/app compromise can alter/delete logs; use remote/immutable evidence where appropriate.
9. **Availability:** pipeline failures have backlog/retry and source health signals.
10. **Audit-of-audit:** who modified rules, read data, or disabled alerts?

### More Logs Are Not Always Better

Logging raw `Authorization` headers, tokens, passwords, payment details, or full invoice contents just to "have evidence" can create a secondary data breach. **Having sufficient context does not mean collecting all data**.

### Integrity Hashes Are Not Enough

Log hashes prove bytes have not changed since collection relative to a stored reference, but they do not prove the collection source was uncompromised or that events were not dropped before shipping. Critical claims may require **independent controls, event canaries, remote append-only logging, and provenance**.

## 36. Source Health Monitoring Is Its Own Detection Use Case

For example, use case `DET-TELEMETRY-GAP-001` is designed to detect when a critical source stops producing valid events.

### Hypothesis

"Across production active hosts/services, loss of a security audit source exceeding SLA renders the organization unable to detect/investigate certain threats, even without direct attacker behavior."

### Required Conditions

- Independent list of expected active assets.
- Source-to-asset mapping and required event classes.
- Expected heartbeat/canary or traffic-aware minimum volume.
- Ingestion health and last-seen time.
- Maintenance/approved shutdown/decommission info.
- Account/collector permissions, parser errors, clock quality.

### Outcomes

**HEALTHY:** required canary and source metadata met within the valid window.

**DEGRADED:** source exists, but event classes are missing, lag is high, or parser errors spike.

**UNKNOWN:** asset population unknown or health evidence missing.

**FAILED:** control does not meet defined freshness/completeness thresholds within scope.

### Do Not Alert on Legitimately Decommissioned Sources

A properly decommissioned host no longer needs to send heartbeats; a zero-traffic service can still be healthy if its canary/telemetry contract holds. Incorporate **asset lifecycle and maintenance context** to reduce noise without hiding real source outages.

## 37. Java/JUnit: Testing Detection Logic Without Triggering Real Attacks

The example below uses only **synthetic authorization events**. Its goal is to verify actor+tenant matching, deny count, distinct resources, and time window. It is a **unit-level detector**, excluding transport event dedup, late arrivals, source integrity, or SOC routing.

~~~java
package example.assurance.detection;

import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

public final class DeniedReadDetector {
    public record AuditEvent(
        String eventId,
        String actorId,
        String tenantId,
        String resourceRef,
        String decision,
        Instant occurredAt) {}

    public boolean matches(
            List<AuditEvent> events,
            String verifiedActor,
            String verifiedTenant,
            Instant endTime) {
        Instant start = endTime.minus(Duration.ofMinutes(10));

        // Illustrative dedup by a trusted unique event ID.
        Set<String> seenIds = new java.util.HashSet<>();
        List<AuditEvent> valid = events.stream()
            .filter(e -> e != null)
            .filter(e -> e.eventId() != null && !e.eventId().isBlank())
            .filter(e -> e.resourceRef() != null
                && !e.resourceRef().isBlank())
            .filter(e -> e.occurredAt() != null)
            .filter(e -> verifiedActor.equals(e.actorId()))
            .filter(e -> verifiedTenant.equals(e.tenantId()))
            .filter(e -> "DENY".equals(e.decision()))
            .filter(e -> e.occurredAt().isAfter(start))
            .filter(e -> !e.occurredAt().isAfter(endTime))
            .filter(e -> seenIds.add(e.eventId()))
            .toList();

        long uniqueResources = valid.stream()
            .map(AuditEvent::resourceRef)
            .filter(ref -> ref != null && !ref.isBlank())
            .collect(Collectors.toSet())
            .size();

        return valid.size() >= 8 && uniqueResources >= 5;
    }
}
~~~

This example uses Java **16+ records and Java 16+ `Stream.toList()`** (support depends on the specific JDK version), so it is not directly compatible with Java 8/11. Calling `seenIds.add` inside a stream has a side effect: it works in this sequential example, but in production implementations you should **design dedup as an explicit, deterministic step** and avoid stateful stream predicates in parallel pipelines. `eventId` is assumed trusted/unique per the source contract; null/schema integrity validation must happen before the analytic.

### Illustrative JUnit Test Cases

~~~java
package example.assurance.detection;

import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class DeniedReadDetectorTest {
    private final DeniedReadDetector detector = new DeniedReadDetector();
    private final Instant now = Instant.parse("2026-11-28T03:00:00Z");

    private List<DeniedReadDetector.AuditEvent> fixture(int count) {
        var events = new ArrayList<DeniedReadDetector.AuditEvent>();
        for (int i = 0; i < count; i++) {
            events.add(new DeniedReadDetector.AuditEvent(
                "synthetic-event-" + i, "actor-a", "tenant-a",
                "invoice-" + (i % 5), "DENY", now.minusSeconds(60)));
        }
        return events;
    }

    @Test
    void alertsOnEightDeniesAcrossFiveResources() {
        assertTrue(detector.matches(fixture(8), "actor-a", "tenant-a", now));
    }

    @Test
    void doesNotAlertOnOnlySevenDenies() {
        assertFalse(detector.matches(fixture(7), "actor-a", "tenant-a", now));
    }

    @Test
    void doesNotMixActorOrTenant() {
        var events = fixture(8);
        assertFalse(detector.matches(events, "actor-b", "tenant-a", now));
        assertFalse(detector.matches(events, "actor-a", "tenant-b", now));
    }

    @Test
    void duplicateEventIdsDoNotRaiseCount() {
        var events = fixture(7);
        events.add(events.get(0));
        assertFalse(detector.matches(events, "actor-a", "tenant-a", now));
    }
}
~~~

### Limitations to Document

A passing unit test for logic does not guarantee that **the app emits the event, the parser preserves eventId, the source clock is accurate, deployment is enabled, or the SOC receives the alert**. It is an essential layer of evidence, yet insufficient alone. Specifically, this detector does not filter `event_type` because the example assumes the input contains only authorization-decision events; on a multi-type stream, add a filter backed by a trusted schema.

## 38. Matrix of 40 Detection Engineering Test Scenarios

This matrix helps reviewers design **positive, negative, failure-mode, source-health, and operational tests**; all must be executed using authorized test data/benign canaries without staging real attacks or disrupting production systems.

| Test ID | Scenario | Expected Outcome/Evidence |
| --- | --- | --- |
| **DE-T01** | Synthetic 8 denied reads across 5 resource IDs within 10 minutes, single actor. | Analytic MATCHes accurately. |
| **DE-T02** | Same actor performs only 7 denied reads. | Does not trigger threshold alert. |
| **DE-T03** | 8 denies across only 2 distinct resources. | Does not MATCH diversity requirement. |
| **DE-T04** | Denies split evenly between two actors, each below threshold. | Does not wrongly merge actor identities. |
| **DE-T05** | Events from two tenants sharing the same display name. | Trusted actor+tenant mapping prevents merging. |
| **DE-T06** | Duplicated transport event with the same trusted eventId. | Not double-counted under dedup contract. |
| **DE-T07** | Events arrive late, yet event_time belongs to window. | Late-data policy applied; no silent loss. |
| **DE-T08** | Host clock skewed, ingest_time differs from event_time. | Clock/source quality warning and documented handling. |
| **DE-T09** | Missing actor_id in input. | Quarantine/data-quality gap, not all grouped into unknown. |
| **DE-T10** | Parser changes enum `DENIED` to `DENY` outside contract. | Schema/normalization test FAILs before silently dropping events. |
| **DE-T11** | App route v1 fails to emit auth decision event. | End-to-end canary/source completeness FAILs. |
| **DE-T12** | App route v2 emits event, v1 lacks it. | Reported PARTIAL by route/version, not global PASS. |
| **DE-T13** | Synthetic invalid invoice ID causes 404 without authz decision. | Do not infer BOLA test PASS from 404. |
| **DE-T14** | Authorized cross-tenant test checks case where wrong-tenant resource exists. | Prevention negative test and auth event correlate properly. |
| **DE-T15** | A BOLA path returns ALLOW violating tenant policy. | Detected by complementary invariant monitoring/test; denied-only rule blind spot. |
| **DE-T16** | Approved source canary traverses collection→SIEM→alert queue. | End-to-end MATCH/receipt within SLA. |
| **DE-T17** | Collector stops receiving source in sandbox. | Telemetry-gap detector reports UNKNOWN/FAIL. |
| **DE-T18** | Collector has heartbeat, yet event-type canary does not arrive. | Semantic coverage gap detected. |
| **DE-T19** | New event schema version not understood by parser. | Parser failure metric/alert and no false PASS. |
| **DE-T20** | Identity enrichment stale after role revocation. | Context freshness flagged; risk scoring not unfounded. |
| **DE-T21** | Cloud role grant within approved change window. | Audit event and routing match context, no false incident. |
| **DE-T22** | Privileged role grant outside approved window on synthetic test account. | High-priority signal per policy and owner. |
| **DE-T23** | Month-end export spike from approved tenant workflow. | Tuning/triage reduces false positives with rationale. |
| **DE-T24** | Suspicious export volume via a different API version excluded from initial rule. | Coverage gap and targeted detector tests. |
| **DE-T25** | Storage public policy drift has cloud event yet no alert. | Cloud-policy use case FAIL/INCONCLUSIVE per source evidence. |
| **DE-T26** | Overly broad audit suppression for internal source IP. | Regression test catches missed expected alert. |
| **DE-T27** | Rule updated in Git, yet production still runs old version. | Deployment provenance/version drift detected. |
| **DE-T28** | Rule engine reports success, yet matched fixture is absent. | Logic/data integration FAIL, not blindly healthy. |
| **DE-T29** | Alert matches, yet notification queue fails to receive it. | Delivery/operational end-to-end FAIL. |
| **DE-T30** | Alert arrives at a queue with no assigned owner. | Case routing/ownership control FAIL. |
| **DE-T31** | SOC receives benign canary and executes triage runbook. | Acknowledgement, classification, timeline evidence. |
| **DE-T32** | Synthetic alert classified as real incident due to missing test marker. | Test governance/labeling defect remediated. |
| **DE-T33** | Detection rule disabled by unauthorized account. | Change audit and control-tamper detection. |
| **DE-T34** | Out-of-band threshold change suddenly drops alerts. | Detection-as-code drift/source-health investigation. |
| **DE-T35** | Raw security event contains bearer token. | Privacy/redaction control FAIL, incident escalation per policy. |
| **DE-T36** | EDR reports healthy while independent cloud/app event contradicts it. | Evidence conflict challenged and investigated. |
| **DE-T37** | Incident response revokes credential, yet old token still accepted. | Response effectiveness retest FAILs despite accurate alert. |
| **DE-T38** | A source is legitimately decommissioned. | Expected population/canary updated with audit, avoiding useless noise. |
| **DE-T39** | Backfill/replay of historical events generates duplicate alerts. | Dedup/time-window/reprocessing policy verified. |
| **DE-T40** | Security requirement changes due to new API/export functionality. | Triggers review/threat mapping/test corpus and detector redeployment. |

### How to Record Results

Each case needs `test_id`, linked requirement/threat, source/actor/test fixture, event time, input schema, rule version, expected analytic outcome, observed match/alert/case outcome, collector health, environment/region/tenant scope, evidence refs, limitations, and status.

### Do Not Equate "40 Tests PASS = System Is Secure"

A critical data leakage vector might not be modeled in the tests; a v1 route lacking logs can render denied-burst detection useless there. Reports must cover **critical threat hypotheses, untested paths, source coverage, and risk**, not just count tests executed.

## 39. Case Study: Detection for Multi-Tenant Invoice SaaS

### 39.1. Context

Invoice SaaS uses Java/Spring APIs (v1/v2), async export workers, managed databases, object storage, an IdP, cloud IAM, Kubernetes, and centralized security monitoring. The organization wants early detection of behaviors likely to lead to **cross-tenant data exposure, unauthorized privilege grants, and loss of security telemetry**.

### 39.2. Security Requirements

| ID | Security Invariant | Detection Hypothesis |
| --- | --- | --- |
| **INV-AUTHZ-01** | Users cannot read invoices of other tenants. | Repeated denied reads; complementary check for abnormal allowed cross-tenant reads. |
| **INV-ROLE-02** | Privileged role grants require approved authority. | New admin grants outside approved changes. |
| **INV-EXPORT-03** | Bulk exports stay within authorized scope. | Unusual export patterns and mismatched actor/job/tenant context. |
| **INV-STORAGE-04** | Storage does not become public against policy. | Resource-policy changes violating approved baseline. |
| **INV-AUDIT-05** | Security-critical events ship with right schema and SLA. | Source silent/lag/parse failures. |
| **INV-RESPONSE-06** | Material alerts have owners and responses within SLA. | Alert delivery/triage control health. |

### 39.3. Sources and Trust Boundaries

~~~mermaid
flowchart LR
    U["Synthetic tenant users A/B"] --> API["Invoice API v1 / v2"]
    API --> DB[("Invoice DB")]
    API --> Q[("Export queue")]
    Q --> W["Export worker"]
    W --> S[("Object storage")]
    IDP["IdP audit"] --> C["Security data pipeline"]
    CLOUD["Cloud IAM/storage audit"] --> C
    API --> C
    W --> C
    S --> C
    C --> N["Normalized events + source health"]
    N --> R["Detection analytics"]
    R --> SOC["SOC queue and case management"]
    SOC --> FIX["Response / remediation"]
~~~

Not every arrow carries the same guarantees: events may arrive late, lack tenant context, or fragment across services. Correlation quality must be measured.

### 39.4. Ten Hypothetical Observations

| Observation | Illustrative Test Result | Proper Interpretation |
| --- | --- | --- |
| **OBS-01** | API v2 generates full deny event when A tries synthetic B object. | Source v2 works along the tested path. |
| **OBS-02** | Rule generates alert for 8 denies across 5 invoices in window. | Threshold analytic PASSes for fixture. |
| **OBS-03** | API v1 exhibits same deny behavior but generates no audit event. | Source/route coverage gap. |
| **OBS-04** | Worker export creates job but lacks verified actor ID. | Async correlation context incomplete. |
| **OBS-05** | IAM admin grant event exists, yet enrichment maps wrong cloud account. | Identity/context correctness gap. |
| **OBS-06** | Storage public policy drift event reaches pipeline after 25 minutes. | Latency gap if SLA is under 25 minutes. |
| **OBS-07** | App log schema changes; parser drops `decision` field. | Silent false-negative potential. |
| **OBS-08** | Analyst queue receives alert, yet owner is unclear. | Operational response gap. |
| **OBS-09** | Approved bulk migration triggers many context-free alerts. | False-positive/tuning need, not broad auto-suppression. |
| **OBS-10** | Synthetic source outage drops canary, yet dashboard stays healthy. | Source health/evidence assurance failure. |

### 39.5. Triaging OBS-03: Accurate Rule, Flawed Threat Coverage

Rule `DET-INVOICE-DENIED-BURST-001` may run flawlessly on events from API v2. However, **API v1 emits no events**, so you cannot claim the rule covers the entire Invoice API. Remediation requires fixing **event generation/route inventory**, implementing the logging contract for v1 or proving v1 routes are decommissioned, and then running an end-to-end canary.

### 39.6. Triaging OBS-07: Data Keeps Flowing While Detector Goes Blind

The collector still receives logs and event volume looks normal. Yet after a schema change, the parser no longer maps `decision`; queries filtering `decision='DENY'` match nothing. An "ingestion healthy" metric can remain green while the rule becomes useless. You need **contract tests, missing-field alerts, replay of validated fixtures, and deployment/version readback**.

### 39.7. Triaging OBS-09: Noise May Be a Data-Tuning Issue

An approved migration job uses a service identity to bulk-export synthetic data. Because the rule lacks approved change context, false positives rise. The fix may be **correlating signed/approved change metadata, role/workload identity, and time window**—not whitelisting all internal exports. After tuning, retest unauthorized cases outside the approved window.

### 39.8. Separating Technical and Operational Outcomes

| Domain | Illustrative Outcome | Required Next Step |
| --- | --- | --- |
| Analytic correctness | PASS on positive/negative fixtures. | Maintain regression tests. |
| API source coverage | PARTIAL because v1 lacks events. | Implement/verify source or retire v1. |
| Worker correlation | PARTIAL due to missing actor. | End-to-end identity contract. |
| Cloud enrichment | FAIL per hypothetical observation. | Fix mapping and replay tests. |
| Ingestion latency | Violated if SLA under 25 minutes. | Diagnose queue/collection timing. |
| Parser correctness | FAIL after schema change. | Contract validation and rule retest. |
| SOC routing | FAIL owner requirement. | Update routing/on-call and drill. |
| Noise control | NEEDS_TUNING. | Narrow approved-context enrichment. |
| Source health | FAIL for outage canary. | Independent heartbeat/health alert. |

### 39.9. Remediation Plan

1. Reconcile API v1/v2/worker/storage identities and event-producing paths.
2. Define and version the data contract for authorization decisions.
3. Fix event fields/trusted actor mapping; verify event output contains no PII/secrets.
4. Add parser compatibility tests and missing-field health monitors.
5. Deploy analytics/routing under approved rule versions.
6. Run synthetic positive, negative, late-data, dedup, and wrong-tenant tests.
7. Run source-to-SOC benign canary with observed latency and evidence refs.
8. Triage false positives via approved migration metadata with scoped exceptions.
9. Ensure SOC queue ownership/runbook and emergency escalation.
10. Record residual blind spots, change triggers, and revisit the scoped claim.

### 39.10. Bounded Case Study Conclusion

"The threshold rule is verified on synthetic API v2 data, yet the detection program **lacks sufficient operating evidence for the entire Invoice SaaS** due to API v1/worker data gaps, parser drift, routing, and source-health failures. Remediation and retesting are required against the stated requirements and population; it cannot yet be concluded that all cross-tenant behaviors are detected."

This is strictly an **educational case study**, not a real incident or product assessment.

## 40. Detection Assurance Record Template: Tracking from Claim to Retest

A rule source file alone is not an assurance record. You need a record linking requirement, source, runtime version, coverage, verification, and ownership. The YAML example below is **not a live SIEM configuration**; it merely describes an unexecuted hypothetical assessment.

~~~yaml
schema_version: "1.0"
record_type: "security_detection_assurance"
record_id: "ASSUR-DET-INVOICE-001"
service_name: "SECURITY_SECURITY_ASSURANCE"
chapter: "Detection engineering"
topic: "What Is Detection"
assurance_status: "ILLUSTRATIVE_NOT_EVALUATED"
security_claim: >
  For approved Invoice API services in population P,
  an authorized synthetic denied-access burst triggers a
  correctly routed alert within the agreed latency window.
requirements:
  - "INV-AUTHZ-01"
  - "INV-AUDIT-05"
  - "INV-RESPONSE-06"
threat_hypotheses:
  - "H-DENIED-CROSS-TENANT-READS"
scope:
  application: "invoice-saas"
  environments:
    - "production"
  api_versions:
    - "v1"
    - "v2"
  workload_types:
    - "invoice-api"
  expected_population_source: "approved-service-inventory"
data_contract:
  event_type: "invoice.read.authorization_decision"
  version: "1.0"
  required_fields:
    - "event_time"
    - "actor_id"
    - "actor_tenant_id"
    - "resource_ref"
    - "decision"
    - "event_id"
  raw_secrets_allowed: false
detection:
  id: "DET-INVOICE-DENIED-BURST-001"
  version: "PENDING_DEPLOYED_RULE_READBACK"
  threshold_policy: "EXAMPLE_THRESHOLD_NOT_APPROVED"
  routing: "SOC-application-queue"
  runbook_ref: "PENDING"
verification:
  offline_tests:
    - "DE-T01"
    - "DE-T02"
    - "DE-T03"
    - "DE-T06"
  end_to_end_tests:
    - "DE-T11"
    - "DE-T16"
    - "DE-T29"
  source_health_test:
    - "DE-T17"
  tested_at: "NOT_TESTED"
  detection_latency: "NOT_MEASURED"
  observed_alert_id: "NONE"
  evidence_refs: []
  status: "UNKNOWN"
limitations:
  - "No valid production source population evidence"
  - "No end-to-end canary completed"
owners:
  use_case: "Detection Engineering"
  data: "Invoice Application Team"
  response: "SOC"
  risk: "Invoice Business Risk Owner"
exceptions: []
reassessment_triggers:
  - "new-api-version-or-tenant-tier"
  - "security-audit-schema-update"
  - "collector-or-parser-change"
  - "deployed-rule-version-change"
  - "material-incident-or-missed-detection"
~~~

### Intentional `UNKNOWN` Status

The record describes the **methodology**, without claiming tests were executed. `observed_alert_id: NONE` does not mean the rule failed or that threats do not exist—it only means the example lacks observed alert evidence. Moving to PASS requires populating provenance-backed evidence, asset population, version, source health, and end-to-end results.

### A Good Record Must Surface Contradictions

If rule tests PASS while the alert queue lacks an owner, do not erase the unit test PASS; at the same time, do not grant a global PASS. Record **analytic PASS / operational routing FAIL / overall PARTIAL** to preserve truth at each layer.

## 41. KPIs/KRIs/KCIs for Detection Engineering

A mature program measures **coverage, data quality, threat-catching ability, noise cost, and response effectiveness**. Do not use "many rules" or "few alerts" as the sole KPI.

| Metric ID | Definition or Method | Limitation |
| --- | --- | --- |
| **DE-M01 Critical hypothesis coverage** | Required high-risk behaviors with appropriate detections/tests / independently identified hypotheses. | Rule mapping on paper does not prove operating effectiveness. |
| **DE-M02 Required telemetry source coverage** | Eligible assets producing required source/contract / independent eligible population. | Scanner-known assets are an insufficient denominator. |
| **DE-M03 Valid event schema rate** | In-scope events with valid required fields/enums / valid received scope population. | Received events alone do not reveal dropped events. |
| **DE-M04 Source-health conformance** | Required sources with heartbeat/benign canary meeting SLA / required sources. | Heartbeat does not prove every event type works. |
| **DE-M05 Detection deployment alignment** | Deployed analytics matching approved rule version/scope / required targets. | Can be disabled even with the right version. |
| **DE-M06 Unit test pass rate** | Passing positive/negative fixture cases / eligible rule fixtures. | Does not replace end-to-end tests. |
| **DE-M07 End-to-end detection coverage** | Approved canary paths producing accurate alerts/routing / required material paths. | Canaries do not prove other attack variants. |
| **DE-M08 Time to detection** | Observed event-to-alert latency by use case/cohort/percentile. | Event time, clocks, and delayed arrivals must be trustworthy. |
| **DE-M09 Alert precision estimate** | TP/(TP+FP) in labeled representative reviewed sample. | Sampling bias and unknown dispositions. |
| **DE-M10 Recall estimate** | TP/(TP+FN) in ground-truth test population. | Cannot be inferred from production alerts alone. |
| **DE-M11 False positive burden** | False alerts / analyst-shift or per 1k meaningful events, by cohort. | Business activity volume varies. |
| **DE-M12 Analyst triage time** | Alert received→reviewed disposition by priority. | Separate automated benign closes from human investigation. |
| **DE-M13 High-impact missed detections** | Verified material scenarios failing to alert within SLA. | Unobserved unknown population is not 0. |
| **DE-M14 Data ingestion freshness** | Events within allowed event→ingest delay / required expected observations. | Silent sources can skew the ratio. |
| **DE-M15 Alert delivery reliability** | Analytic matches generating received tickets/notifications / matches requiring routing. | SOC acknowledgement is a separate metric. |
| **DE-M16 Rule tuning regression rate** | Approved changes causing unexpected missed/noisy cases on test corpus. | Corpus must be diverse and versioned. |
| **DE-M17 Suppression governance** | Active suppressions with rationale/owner/scope/expiry / all active suppressions. | Suppression does not equal control PASS. |
| **DE-M18 Source outage detection latency** | Time from source health breaching threshold→health alert/triage. | Missing events may stem from approved idle states. |
| **DE-M19 Response runbook coverage** | Material detections with tested runbook/owner / detections requiring response. | An existing runbook does not guarantee analyst execution. |
| **DE-M20 Evidence traceability** | Material claims with requirement→rule→test→alert→decision/provenance / claims requiring proof. | Links can go stale after deployments. |

### Hypothetical Quantitative Example

Out of 80 critical endpoints from an independent inventory, only 70 emit valid security audit events per contract and 60 have passed canary-to-alert tests. You can state **source coverage = 70/80 = 87.5%** and **end-to-end tested coverage = 60/80 = 75%**, provided denominators and conditions are defined that way. You **cannot** write "the system is 75% secure."

### Stratify by Criticality

A detection gap on a signing server or cross-tenant export may outweigh ten passing low-criticality detections. Statistics must separate **tier, threat, data classification, user impact, and source confidence**.

### Do Not Hide Unknowns Below the Denominator

If a cloud account lacks collector permissions, you cannot exclude it from the denominator to inflate compliance. Report **known eligible scope, unknown assets, and completeness limitations** separately; reconcile independently before finalizing coverage.

## 42. Ownership and RACI: Who Is Responsible for Detection?

Detection engineering cannot be assigned solely to one SOC analyst or one SIEM admin. Use cases typically depend on product, identity, platform, data, and incident response.

| Role | Responsibility |
| --- | --- |
| **Business/service owner** | Protected assets, business workflows, data classification, and acceptable risk. |
| **Threat/security architect** | Threat model, security objectives, hypotheses, coverage prioritization. |
| **Application/data owner** | Trusted event generation, semantics, privacy, and schema versioning. |
| **Telemetry/platform owner** | Collection, transport, normalization, retention, source/collector health. |
| **Detection engineer** | Analytic logic, tests, tuning, deployment, change control. |
| **SIEM/EDR administrator** | Runtime rule execution, access, integrations, scheduling, resource limits. |
| **SOC analyst/lead** | Triage, case ownership, escalation, feedback on alert quality. |
| **Incident responder** | Investigation, containment/recovery, preservation, and post-incident feedback. |
| **Security assurance assessor** | Challenge scope/evidence, verify control effectiveness, qualified conclusions. |
| **Risk owner** | Accept residual risk/exceptions under proper authority and expiry. |
| **Privacy/legal owner** | Review sensitive telemetry, retention/disclosure where applicable. |

### Illustrative RACI

**R** Responsible; **A** Accountable; **C** Consulted; **I** Informed.

| Activity | App/Data | Detection Eng | SOC | Assurance | Risk owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Design event schema and source | **A/R** | C | C | I | I |
| Detection hypothesis and analytic | C | **A/R** | C | C | I |
| Maintain collectors/parsers/source health | R | **A/R** | C | C | I |
| Canary/positive/negative tests | R | **A/R** | R | C | I |
| Alert triage/runbook and escalation | C | C | **A/R** | I | I |
| Independent CAE/evidence review | C | C | C | **A/R** | I |
| Risk acceptance/exception | C | C | C | C | **A/R** |

This RACI must be tailored to how the organization assigns platform responsibilities; high-impact controls warrant **independent review** when evidence carries self-report bias.

### Every Alert Must Have an Owner

If a new detection has no responder outside business hours, claiming "24/7 effective alerting" lacks basis. Maintain on-call rosters, routing failover, queues, and tests across critical time windows.

## 43. Risk Exceptions, Known Blind Spots, and Risk Acceptance Decisions

An organization may lack sufficient telemetry to detect a threat on a legacy API or a managed provider that does not expose needed logs. That is an **assurance gap** that must be governed transparently.

### What an Exception Record Must Capture

1. Detection use case/requirement/threat and affected assets/environments.
2. **Missing capability:** absent events, absent analytics, disabled rule, or broken alert routing?
3. Evidence of current state, data/source health, and applicable period.
4. Attacker capability, exposure, data criticality, and potential impact.
5. Existing preventive/other detective/responsive controls and **evidence of effectiveness**.
6. Interim mitigation: restricted access, extra audit, manual review, temporary monitoring.
7. Remediation owner, deadline, milestones, and approving **risk authority**.
8. Expiry, reassessment triggers, incident/new route/schema change.
9. Required test/response evidence to close the exception.
10. Regulatory/contractual obligations reviewed where applicable.

### Do Not Treat "Accepted" as "Detected"

A blind spot accepted by a risk owner does not turn the detector into a PASS. Report **technical coverage gap** and **accepted residual risk** as two separate pieces of information.

### Example

A legacy export worker lacks an actor ID in logs and cannot be upgraded within the period. You may apply restricted API access, lower export volume thresholds, storage audit correlation, and manual oversight as interim controls. However, you must document the **remaining blind spot** and test those compensating controls—never claim full detection.

### When Must an Exception Reopen Immediately?

When an incident occurs, threat intelligence reveals a new abuse path, an API version becomes public, source health degrades, the tenant model changes, or interim controls stop being enforced. Do not wait until the expiration date if threat or exposure changes.

## 44. Continuous Detection Engineering and Reassessment Triggers

Detection logic is built on **assumptions about the system**. When applications or attacker behavior change, those assumptions can go stale even if the rule code remains untouched.

### Key Triggers

- New API endpoint/version, mobile/partner flow, async worker, or export functionality.
- Changes to identity provider, roles, tenant mapping, session lifecycle, or privileged grant policy.
- Changes to security event schema/parser normalization or ingestion field mapping.
- New cloud account/cluster/region/tenant tiers, autoscaling, or decommissioning.
- Upgrades to EDR sensor/agent, cloud audit policy, SIEM backend, or network collector.
- Feature flags toggling legacy routes and approved maintenance exceptions.
- Changes to rule thresholds, time windows, suppressions, severity, or SOC routing.
- Detection miss, confirmed incident, red-team exercise, or new threat knowledge.
- Alert overload, false-positive drift, breached analyst response SLAs.
- Source outage, clock drift, latency spikes, or stale enrichment mappings.
- Artifact/pipeline version diverging from the approved detection-as-code release.
- Privacy/data retention constraint changes stopping collection of certain fields.

### Continuous Cycle

~~~mermaid
flowchart TD
    A["Approved threats, requirements and detection catalog"] --> B["Material system / threat / data change"]
    B --> C["Review hypothesis, coverage and data contract"]
    C --> D["Update sources, rules, enrichment and runbook"]
    D --> E["Execute labeled positive, negative, failure tests"]
    E --> F["Approved deployment and runtime version check"]
    F --> G["Benign source-to-SOC canary"]
    G --> H{"Detection objective met?"}
    H -- "Yes, within scope" --> I["Versioned assurance evidence"]
    H -- "No / inconclusive" --> J["Finding, owner, risk decision and remediation"]
    J --> C
    I --> K["Monitor alert quality, source health, incidents"]
    K --> B
~~~

### Risk-Based Revalidation

Not every rule needs a full-scale exercise daily. Critical identity/cloud control detections may need **frequent canaries and immediate retesting upon change**, whereas analytics for lower-criticality behaviors can follow a different cadence. Set freshness intervals by **threat criticality, rate of change, source stability, and incident tolerance**.

### Retiring a Detection Requires Evidence

When decommissioning API v1, you may retire the v1-specific rule **if** you have route inventory, runtime reachability proof, data source lifecycle, replacement coverage, and approval. Deleting a rule because "there are no more alerts" is insufficient, since a source outage itself can make it silent.

## 45. Anti-Patterns in Designing and Evaluating Detection

| Anti-Pattern | Consequence | Improvement Direction |
| --- | --- | --- |
| **0 alerts = no attacks** | Misses blind spots, source outages, false negatives. | Coverage, canaries, and unknown reporting. |
| **Having a SIEM = having detection** | Log storage does not create analytics/response. | End-to-end use cases and tests. |
| **Rule enabled = effective** | Parser/data/routing may be broken. | Source-to-SOC canary and rule readback. |
| **Rule match = incident** | Noise and wrong escalations. | Triage evidence, context, classification. |
| **Anomaly = malicious** | Blocks legitimate workflows. | Business context and confidence. |
| **High severity = certain impact** | Overclaiming. | Exposure, assets, actor, observed behavior. |
| **Fewer alerts = successful tuning** | Killing sources or broad suppression also lowers alerts. | Unit/regression/canary/source health. |
| **Many rules = good coverage** | Duplicate rules, critical behaviors missed. | Threat/requirement-to-use-case coverage. |
| **All logs are useful** | Rising data cost and privacy risk. | Event contract/data minimization. |
| **Raw tokens needed for correlation** | Secrets leakage. | Verified pseudonymous references. |
| **Any username field is a trusted actor** | Spoofing or mis-mapping. | Server-verified identity/event provenance. |
| **Event-time = ingest-time** | Wrong windows/latency. | Distinct timestamps and late-data handling. |
| **Dedup by actor/resource/time** | Drops real requests. | Trusted event IDs and semantics. |
| **One test fixture suffices** | Boundary and negative cases omitted. | Versioned positive/negative corpora. |
| **Unit PASS = end-to-end PASS** | Pipeline failures go undetected. | Canary to SOC and receiver readback. |
| **Source heartbeat = complete data** | Missing event classes/parser drops. | Semantic canaries and field health. |
| **No alerts during parser error is benign** | Attacks invisible despite arriving data. | Missing-field/parse error monitoring. |
| **One API version test covers all** | Legacy/worker routes lack events. | Independent route/population mapping. |
| **Identity joins on raw email/IP** | Wrongly merges users, NAT false alerts. | Trusted IDs + temporal context. |
| **Suppress all internal traffic** | Insider/compromised workload blind spot. | Narrow, reviewed, expiring exceptions. |
| **Only fix rule on detection miss** | Fault may lie in source/transport. | Root-cause by pipeline layer. |
| **Count raw alerts as workload** | Dedup/aggregation distorts analyst load. | Cases and analyst-time metrics. |
| **Auto-isolate on weak scores** | Outages or misclassified incidents. | Confidence, approval, safety rollback. |
| **No distinction between FP and unknown** | Data gaps labeled benign. | Evidence-backed dispositions. |
| **Call an accepted exception a PASS** | Risk gets hidden. | Separate technical status/risk decision. |
| **Assume consumers use schema forever** | Event rename silently breaks rules. | Versioned producer/consumer tests. |
| **Compliant dashboard over registered agents** | Denominator omits missing assets. | Independent inventory and source reconciliation. |
| **No owner on night shift** | Alerts hit unmonitored queues. | On-call/routing fallback exercise. |
| **Measure only mean latency** | P95/P99 and source stalls hidden. | Distributions, percentiles, overdue cohorts. |
| **One benign drill proves all threats** | Unsupported generalization. | Scope claims strictly to tested conditions. |

### Seven Statements That Should Make an Assessor Ask Follow-Up Questions

1. "The rule is already enabled, so no test is needed."
2. "No alerts from this host, so there must be no bad behavior."
3. "We reduced alerts by 80% after tuning, meaning detection improved."
4. "A Critical alert definitely means a Critical incident happened."
5. "Just log all requests; if a field is missing, we'll look in the raw body."
6. "A few days of parser errors are fine because the data lake still ingests events."
7. "An API v2 canary PASS proves API v1 is also secure."

These statements lack **source health, scope, logic, business context, or operating evidence**. Reviewers must ask **what is actually observed, under what conditions, and what cannot yet be concluded**.

## 46. Practical Checklist for Evaluating "What Is Detection?"

This checklist helps test/audit a detection use case without replacing professional review. Each material item should carry **PASS, FAIL, PARTIAL, UNKNOWN, or N/A with rationale, evidence ref, owner, and retest trigger**.

1. **Objective:** identifies which data/functionality and which security requirement are protected?
2. **Threat:** states actor capability, objective, behavior, and assumptions?
3. **Scope:** app/API versions, tenants, roles, environments, cloud accounts/regions clear?
4. **Population:** independent source inventory exists, not just scanner-known assets?
5. **Detection purpose:** preventive/monitoring/detective/response roles distinguished?
6. **Hypothesis:** which behaviors must MATCH and which must not?
7. **Data source:** does each required event type have a producer and owner?
8. **Trust of source:** do data fields come from server-verified identities rather than client spoofing?
9. **Schema:** required fields, types, enums, normalization, and version contract complete?
10. **Sensitive data:** no raw credentials, invoices, or out-of-purpose PII collected?
11. **Event semantics:** `DENY` and `ALLOW` decisions properly defined?
12. **Timestamps:** event/ingest/evaluation times and clock quality recorded?
13. **Actor/entity mapping:** issuer, tenant, host, resource, and temporal validity accurate?
14. **Correlation:** keys/windows/thresholds include logic, business context, and limitations?
15. **Duplicates:** policy uses trusted event IDs without hiding legitimate requests?
16. **Late events:** reprocessing/allowed lateness designed and tested?
17. **Source coverage:** in-scope routes, legacy APIs, workers, mobile/partner paths visible?
18. **Source health:** expected heartbeat/semantic canaries and collector permissions verified?
19. **Parser health:** field presence/parse errors monitored and alerted?
20. **Rule version:** deployed analytic identity/digest/enablement/schedule accurate?
21. **Review:** rule logic and critical changes independently reviewed where required?
2. **Unit tests:** positive/negative threshold and grouping cases pass?
23. **Contract tests:** producer/consumer/schema changes do not silently break rules?
24. **End-to-end tests:** synthetic action→normalized event→match→alert verified?
25. **Delivery:** SOC queue/ticket receives right severity, owner, and timing?
26. **Canary governance:** test markers and synthetic data do not trigger unintended real responses?
27. **Response:** runbook/triage/escalation have owners and drill evidence?
28. **Data quality limits:** missing/late/stale/invalid inputs reported as UNKNOWN?
29. **False positives:** benign patterns classified with evidence, not overly broadly suppressed?
30. **False negatives:** known blind spots, unmodeled behaviors, and coverage gaps explicit?
31. **Ground truth:** precision/recall tests use labeled samples and state bias?
32. **Latency:** event-to-alert SLA/percentiles measured using accurate timestamps?
33. **Costs:** analytic query capacity, storage/retention, and SOC workload sustainable?
34. **Risk:** severity/priority reflect asset impact, exposure, confidence—not raw rule labels alone?
35. **Evidence:** source/asset/version/time/provenance, integrity, and privacy protections in place?
36. **Exceptions:** owner/authority/scope/expiry/interim controls documented?
37. **Missing sensor:** source outages detected rather than silently marked PASS?
38. **Changes:** API/schema/IAM/flags/ruleset/detector deployments trigger retesting?
39. **Retirement:** obsolete rules decommissioned with coverage mapping?
40. **Conclusion:** CAE supported within **scope/time** and stated limitations?

### Checklist Results Must Be Meaningful

Scoring 35/40 does not mean a detector is "87.5% effective." A single FAIL in **critical source coverage** can cause the entire use case to fail its objective, even if all documentation items PASS. Present **critical gates** and evidence confidence separately.

## 47. Scenario Exercises and Suggested Solutions

### Exercise A — Zero Alerts for an Entire Week

The SOC reports 0 invoice authorization alerts for 7 days. Nobody checked pipeline health.

**Suggestion:** Do not assume zero attacks. Check eligible API/tenant population, event volume, schema contract, parser, rule version, canary, and alert routing. Record UNKNOWN for claims lacking evidence.

### Exercise B — Logs Exist, Yet No Detection

The app logs millions of HTTP requests, yet lacks actor/tenant/security decisions and analytics.

**Suggestion:** Logging is telemetry, not a detective control. Establish an approved event contract, threat hypothesis, source field enrichment, analytic, tests, and runbook; avoid collecting raw request bodies.

### Exercise C — Threshold Rule Causes Too Many Alerts

At month-end, legitimate tenants export many invoices; a request-count rule fires 500 alerts.

**Suggestion:** Tune using business calendar/approved jobs, tenant tier, role, and resource. Regression-test malicious/unapproved fixtures; do not whitelist all exports or disable the pipeline.

### Exercise D — Joining Actors by Email

Two identities from two IdPs share the same email and are merged by the rule into one principal, inflating failed access counts.

**Suggestion:** Use verified subject+issuer+tenant binding and temporal mapping, contract tests, and classify join-induced false positives rather than arbitrarily raising thresholds.

### Exercise E — Duplicate Events from Queue Retries

The collector retries an event, and the rule counts each copy as a separate denied request.

**Suggestion:** Use trusted unique event IDs, replay/dedup semantics, and cross-source correlation; keep distinct real events accurate without overly broad deduplication.

### Exercise F — Incident Missed on API v1

API v2 emits `authorization.denied`, while API v1 writes no audit logs. The detector watches only denied events.

**Suggestion:** This is a **source/path coverage failure**. Add instrumentation or decommission v1 with evidence and retest end-to-end; passing rule unit tests does not fix the gap.

### Exercise G — API Returns ALLOW Against Policy

An object authorization bug lets A read a synthetic B invoice. The detector filters only DENY.

**Suggestion:** The rule was not designed for this event. Apply a prevention fix, complementary invariant/allowed-access anomaly detection, and cross-tenant tests; do not claim the old detector catches BOLA.

### Exercise H — Parser Changes Enum Without Notice

The producer changes `DENY` to `DENIED`. The SIEM still ingests events, yet the rule returns 0 matches.

**Suggestion:** Data contract drift; implement producer/consumer versioned tests, missing-field/invalid-enum alerts, replay verification, and rule deployment checks.

### Exercise I — Late-Arriving Events

A network outage causes events to arrive in a burst 20 minutes late. A 10-minute processing-time detector triggers a burst alert.

**Suggestion:** Distinguish event-time/ingest-time, late arrivals, window semantics, and replay/dedup. Design watermarks/lateness per platform and test the scenario.

### Exercise J — High Precision Yet Bypassed

The rule alerts accurately on 20 denied requests, yet an attacker can cause impact with a single policy-violating allowed privileged action.

**Suggestion:** Precision on one detection does not measure coverage of other threats. Use threat modeling to add invariant/privileged-action use cases and test assumptions.

### Exercise K — False Positives Suppressed Across All Internal IPs

The SOC suppresses all alerts from private subnets due to high alert volume.

**Suggestion:** Creates a blind spot for compromised internal workloads. Replace with scoped, approved identity/job/time exceptions, improve data quality, and regression-test synthetic malicious internal cases.

### Exercise L — SOC Queue Receives Alerts with Nobody Watching

The analytic fires alerts accurately, yet the on-call roster has no night-shift coverage.

**Suggestion:** Analytic PASSes while operating response FAILs. Fix routing/ownership, failover/escalation, drill across relevant shifts, and measure acknowledgement.

### Exercise M — False Green Source Health

The host EDR heartbeat is healthy, yet privilege-change events never reach the SIEM.

**Suggestion:** Heartbeats only validate connectivity. Use benign semantic canaries and source-to-SOC evidence; inspect agent policy, parser, transport, and source permissions.

### Exercise N — User Log Contains Bearer Token

To aid investigation, a developer logs the raw `Authorization` header in the event.

**Suggestion:** This can constitute a secondary security/privacy incident. Redact/minimize, assess token exposure, rotate/revoke if real, fix schema and retention/access, and stop copying tokens into tickets.

### Exercise O — SIEM Query PASSes While Runtime Version Is Stale

CI tests pass for rule version 3; production runs version 2 and is not yet enabled for a new cloud account.

**Suggestion:** Deployment drift; require runtime version/enablement/target-population readback, per-account canaries, and source-health evidence.

### Exercise P — Unknown Ground Truth for Calculating Recall

The team takes all reviewed alerts and treats the percentage of true positives as recall.

**Suggestion:** That approximates precision, not recall. Recall requires true positive cases including those missed by the detector within a defined population; use labeled tests/independent reviews and state bias.

### Exercise Q — Legitimate Suppression Has Expired

A maintenance-window exception remains active three months after migration finished.

**Suggestion:** Expiry/reopen, review with change owner, remove/narrow suppression, retest similar threats, and review historical missed detections if needed.

### Exercise R — Alert Has Accurate Data Yet Wrong Severity

A privileged signing host emits a suspicious event with the same severity as a test worker; enrichment lacks asset criticality.

**Suggestion:** Add trusted asset inventory/risk context and severity governance. Do not elevate severity on all events blindly, to avoid false-alarm costs.

### Exercise S — User Revoked Yet Old Session Still Calls API

Detection catches an anomaly and the SOC revokes the credential, yet an API cache still accepts the old token beyond policy limits.

**Suggestion:** Detection and response began, yet **containment effectiveness failed**. Check token/session revocation semantics, timed negative tests, identity caches, and residual risk.

### Exercise T — Should a Rule Be Retired?

A legacy endpoint is declared removed with zero alerts remaining, and an engineer wants to delete the old use case.

**Suggestion:** Verify deployed route reachability, clients, async paths, source lifecycle, replacement coverage, and risk-owner approval; zero alerts do not prove the endpoint is gone.

## 48. Conclusion

**Detection** is the capability to identify **security-meaningful behaviors, states, or event sequences** using telemetry, context, and analytic logic. **Detection engineering** turns that capability into a detective control that can be designed, versioned, tested, deployed, measured, operated, and improved.

In **SECURITY_SECURITY_ASSURANCE**, the focus is not simply "a rule exists" or "the dashboard shows alerts." Evidence-backed conclusions must connect:

**Security objective/threat → detection hypothesis → telemetry contract/source population → analytic logic → deployed rule → positive/negative tests → end-to-end canary → alert/triage/response outcome → versioned evidence → reassessment.**

Detection differs from prevention, monitoring, and incident response; a rule match does not automatically prove an incident, and zero alerts do not automatically prove zero attacks. Distinguish **TP/FP/FN/TN**, evaluate precision/recall within ground-truthed populations, and account for **late events, parser drift, entity mapping errors, suppression gaps, silent sources, and unmodeled behaviors**.

A mature detection program requires **asset/threat coverage, data-quality/source-health monitoring, canaries and failure-mode tests, alert owners, runbooks, privacy protection, evidence provenance, ownership, time-bound exceptions, and retest triggers when apps or threats change**. If unit rules PASS while an API version lacks logs or the SOC fails to receive alerts, the assurance claim must be **PARTIAL/FAIL/UNKNOWN by layer**, never rolled up into a blanket system PASS.

**The ultimate goal is to build an explainable, provable detection capability—catching what matters, within the right scope, fast enough to inform decisions and remediation—while remaining honest about what is not yet observed.**
