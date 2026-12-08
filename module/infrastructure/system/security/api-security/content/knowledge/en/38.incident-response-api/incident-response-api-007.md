# Post-Incident Review and Control Updates

After an API security incident is contained and service is restored, the organization must examine the entire sequence of events to understand what happened, why defenses did not prevent or detect it sooner, which data and customers were affected, and which controls must change to reduce recurrence. This activity is commonly called a post-incident review or postmortem.

A post-incident review is not merely writing an incident report or assigning blame. The goal is to turn evidence and lessons from a specific incident into verifiable improvements in API design, configuration, operational procedures, testing, and monitoring. A valuable review must produce action items with owners, due dates, priorities, and completion verification criteria.

In API security, reviews must cover endpoints, principals, objects, tenants, business flows, gateways, dependencies, message consumers, and internal access paths. A request may pass authentication yet exploit an object-level authorization flaw; a webhook with a valid signature may still be replayed; a restored service with an unrevoked old secret still leaves exposure behind.

## 1. Objectives of a Post-Incident Review

A strong review answers:

- What happened, over what timeframe, and across which components?
- What conditions did the attacker or root fault exploit?
- Which endpoints, accounts, tokens, tenants, resources, and business flows were affected?
- Which data was viewed, modified, deleted, exported, or sent to third parties?
- Which controls worked properly, and which were missing, misconfigured, or unmonitored?
- Why did detection, triage, containment, and recovery take as long as they did?
- What changes will prevent, detect faster, limit impact of, or accelerate recovery from recurrence?
- How will we prove those changes work and introduce no regressions?

Reviews should focus on improving systems and processes. Avoid blaming an individual merely for being the last person to touch a system; analyze design, permissions, documentation, tooling, workload pressures, and conditions that made the action possible.

### 1.1. Distinguishing Post-Incident Activities

| Activity | Goal | Output |
|---|---|---|
| Incident response | Detect, triage, contain, and handle active incident | Incident contained, evidence preserved |
| Recovery | Restore service and verify safe operating state | Service running again with required controls |
| Post-incident review | Analyze timeline, root causes, impact, and lessons | Review report, control gaps, and action items |
| Remediation | Implement agreed technical/operational changes | Updated code, policies, configs, runbooks, or training |
| Validation/assurance | Verify remediation effectiveness | Test evidence, metrics, audits, or sign-off |

Closing an incident does not mean all action items are finished. An incident can close once immediate risk is controlled; longer-term remediations still require owners and separate tracking.

## 2. When Should an Organization Conduct a Review?

Conduct a formal review for incidents with significant impact or control lessons, such as:

- Unauthorized access to another tenant's data or actions.
- Exposed, misused, or unrevoked (past deadline) tokens, API keys, signing keys, or secrets.
- Authentication/authorization bypasses, BOLA/IDOR, or privilege escalation.
- SSRF, injection, unsafe deserialization, or endpoint abuse causing system impact.
- Large-scale rate abuse, credential stuffing, scraping, or resource exhaustion.
- Forged, replayed, or wrong-tenant-context webhooks/events.
- Misconfigured API gateways, WAFs, identity providers, or authorization services causing exposure or outages.
- Logging, alerting, or incident workflows failing to detect or respond as designed.
- Recurrent incidents despite prior remediations being marked complete.

Lighter reviews can apply to minor incidents or near misses. Near misses are also instructive: a malicious request blocked only by a temporary rule reveals that a formal control is missing.

## 3. Preserving Evidence Before Analysis

A review is reliable only when grounded in evidence with clear provenance and timestamps. Follow incident response workflows, privacy policies, and legal requirements when collecting evidence.

Relevant API evidence sources may include:

- Gateway, WAF, load balancer, and reverse proxy access/security logs.
- Application logs, authentication events, authorization decisions, and audit records.
- Identity provider logs, token issuance/revocation events, and MFA events.
- Database audit/query logs, transaction histories, change records, and backup metadata.
- Cloud control-plane events, IAM changes, secret manager audits, and key rotation histories.
- Distributed traces, metrics, alert histories, and deployment/configuration timelines.
- Message broker logs, queue/DLQ records, webhook delivery histories, and consumer offsets.
- Client, partner, or provider reports; support tickets and incident communications.
- Git commits, CI/CD pipelines, release artifacts, and infrastructure-as-code histories.

### 3.1. Recording Provenance and Integrity

For each evidence item, record at minimum:

- Evidence ID and brief description.
- Source system, account/project/region, and collector.
- Collection timestamp, timezone, and covered data time range.
- Export, query, or snapshot method; tool version where meaningful.
- Hash/checksum or appropriate integrity mechanism.
- Storage location, access permissions, and retention.
- Known limitations such as log sampling, clock drift, or missing data.

Never alter original evidence for convenience during analysis. Create a separate working copy, log transformations, and maintain links to the source. If personal data or secrets must be redacted, protect originals under approved procedures and share only processed copies with those not needing full access.

### 3.2. Time Synchronization and Correlation

Systems may log timestamps in different timezones or under skewed clocks. Normalize timelines to UTC while keeping original timestamps and offsets if needed. Record clock skew, log ingestion delays, and detection time versus actual event occurrence.

Correlation IDs and trace IDs connect requests across gateways, APIs, and downstreams, yet do not prove identity independently. Correlate against authenticated principals, token/session references, broker identities, and audit events. Never trust client-supplied request IDs unless the system validates or replaces them with internal IDs.

### 3.3. Protecting Sensitive Evidence

Evidence may contain tokens, API keys, cookies, PII, payment payloads, or tenant data. Never paste raw secrets into reports, chats, or ordinary tickets. Use references, fingerprints, or redacted copies. Only authorized groups should access full evidence; audit exports and shares.

## 4. Building a Verifiable Timeline

Timelines should distinguish when attacker activity occurred, when controls recorded it, when humans received alerts, and when actions were taken.

| Milestone | Meaning | Example |
|---|---|---|
| `T0` | First confirmed activity | Token used from abnormal client |
| `T1` | First recorded by control | Gateway logs show unusual access pattern |
| `T2` | Detection/alert | SIEM fires alert or customer reports |
| `T3` | Triage begins | On-call confirms severity and scope |
| `T4` | Containment | API key revoked, route blocked, or traffic stopped |
| `T5` | Eradication | Persistence removed, policy fixed, or patch deployed |
| `T6` | Recovery | Service resumes after validation |
| `T7` | Review/remediation | Action items agreed and assigned to owners |

Never present speculative milestones as fact. Tag entries as `confirmed`, `estimated`, or `unknown`, citing supporting evidence IDs. If logs only prove first detection rather than first exploitation, state that limitation explicitly.

### 4.1. Measuring Response Times

Useful metrics include:

- **Time to detect (TTD):** duration from first confirmed or estimated activity to detection by system or operator.
- **Time to acknowledge:** from alert to an accountable responder acknowledging.
- **Time to contain (TTC):** from detection to blocking the exploit path or immediate impact.
- **Time to recover:** from containment to safe, verified service restoration.
- **Time to revoke:** time from decision until tokens/credentials actually cease working across relevant systems.

Define measurements consistently. If exact start time is unknown, do not invent falsely precise TTD figures; state an estimated range and confidence level.

## 5. Analyzing API Impact Scope

Scope is not limited to the exploited endpoint. Trace all identities, resources, tenants, and dependencies the endpoint could affect.

### 5.1. Technical Scope

- Host, route template, method, API version, and gateway/ingress path.
- Service, pod/instance, region, and deployment version.
- Authentication mechanism, issuer, audience, client ID, and token type.
- Scopes, roles, policy versions, and authorization decisions.
- Databases, caches, object storage, search indexes, and message topics.
- Dependencies/upstreams, webhook targets, and network egress.
- Related secrets, certificates, signing keys, or API keys.
- Feature flags, configuration changes, and infrastructure policies.

### 5.2. Data and Tenant Scope

Determine which data may have been read, modified, deleted, exported, or sent externally. For multi-tenant systems, identify source tenants, affected tenants, and whether cross-tenant access occurred.

Never conclude "no exfiltration" simply because no data download log exists. Logs may be missing, response bodies unlogged, or attackers may have used another endpoint. Distinguish:

- Confirmed access.
- Potential access based on permissions/paths.
- Evidence data was read or transmitted externally.
- No evidence found in available telemetry.

These are distinct conclusion levels. Document missing data and how it affects assessment confidence.

### 5.3. Business Impact

Assess impact on:

- Confidentiality, integrity, and availability of data/APIs.
- Financial transactions, order states, or approval workflows.
- Customer login, authorization, or integration availability.
- SLAs, operations, partners, and downstream services.
- Contractual or regulatory notification, investigation, or reporting duties.

Never make legal conclusions or notification commitments based solely on technical assumptions. Route findings to privacy/legal/compliance per organizational procedure.

## 6. Analyzing Root Causes and Contributing Factors

Root causes should not stop at labels like "developer forgot authorization" or "user clicked phishing link." Explain the chain of technical and organizational conditions that allowed the incident to happen and persist.

A thorough analysis can separate:

- **Trigger:** immediate event initiating the incident, e.g., attacker sending requests with another tenant's object ID.
- **Vulnerability/control gap:** condition permitting the behavior, e.g., endpoint checked scope without checking owner/tenant.
- **Contributing factors:** factors increasing likelihood or impact, e.g., sequential IDs, overly broad service account privileges, missing rate limits.
- **Detection gap:** why activity was not detected sooner, e.g., audit logs omitted resource tenant or alerts ignored allow/deny patterns.
- **Response gap:** why containment was slow, e.g., no bulk token revocation workflow or unclear gateway policy owner.
- **Recovery gap:** why recovery was unsafe, e.g., old secret remained active on one consumer.

### 6.1. Using an Evidence-Backed "Why" Chain

BOLA incident example:

1. Why could a user read another tenant's orders? The endpoint loaded orders by `orderId` without tenant filtering or object authorization.
2. Why did the endpoint lack object authorization? The controller checked only the `orders:read` scope; the service called a global repository method.
3. Why did code review miss it? The review checklist required authentication and function permissions, omitting cross-tenant checks.
4. Why did tests lack cross-tenant cases? Test fixtures created only one tenant and all resources belonged to the same actor.
5. Why did post-release controls miss it? Audits omitted tenant context and monitoring did not alert on cross-tenant access.

The conclusion does not stop at "missing permission check." Systemic factors—policy checklists, repository APIs, test fixtures, audit schemas, and detections—all contributed, and each may require separate remediation.

### 6.2. Avoid Concluding Beyond the Evidence

Do not infer attacker motives unless telemetry proves them. Do not blame a deployment merely due to temporal proximity; correlate commits, config diffs, request traces, and reproductions. When multiple hypotheses exist, document each with supporting/refuting evidence and remaining verification steps.

## 7. Evaluating Controls Across the Security Lifecycle

Classifying controls by purpose reveals gaps instead of merely patching the exploited endpoint.

| Control Group | Review Questions | API Security Examples |
|---|---|---|
| Prevent | What should have stopped the behavior? | Authentication, object/function authorization, tenant isolation, schema validation, SSRF egress policies |
| Detect | What should have spotted it? | Audit events, anomaly detection, rate-limit alerts, secret-usage monitoring |
| Contain | How to limit impact rapidly? | Token/key revocation, route disabling, tenant isolation, egress blocking |
| Eradicate | How to eliminate the root cause? | Code patches, IAM/policy fixes, persistence removal, secret rotation |
| Recover | How to return to a trusted state? | Service restoration, data validation, canary route re-enabling |
| Learn | How to reduce recurrence? | Regression tests, runbooks, threat models, and training |

For each control, evaluate:

- Does it exist in design and in production?
- Does it cover all relevant endpoints, versions, tenants, and services?
- Was it configured properly and enabled in the affected environment?
- Does it work as expected under concurrency, failures, and bypass paths?
- Is telemetry present to prove it executed?
- Does it have an owner, tests, and maintenance processes?

A control written in documentation yet undeployed or unmonitored cannot be considered an effective control.

## 8. Turning Lessons into Concrete Control Updates

Action items must describe reviewable, verifiable changes. "Strengthen API security" or "improve monitoring" is too vague to track.

An action item should specify:

- Related finding or control gap.
- Specific change and scope of application.
- Accountable owner and reviewer/approver if needed.
- Priority/severity and rationale.
- Due date or milestone.
- Dependencies and rollout risks.
- Tests, metrics, or evidence required for verification.
- Rollback plan or handling if remediation causes regressions.
- Status and links to PRs, changes, or tickets.

### 8.1. Example Mapping from Findings to Controls

| Finding | Control Update | Verification Method |
|---|---|---|
| BOLA on `GET /orders/{id}` | Scoped repository queries and service-layer object authorization | Integration tests confirm Tenant A cannot read Tenant B orders |
| Token leaked in logs | Redaction at appenders/APM/gateway and secret scanning | Sentinel secrets never appear in any log sink |
| Old API key still active post-rotation | Credential inventory, overlap windows, revocation verification | Tests confirm old keys are rejected at all instances/consumers |
| SSRF via callback URL | Destination allowlists, DNS/IP validation, egress restrictions | Tests confirm loopback/private/link-local/redirects are blocked |
| Webhook replay | Timestamp/nonce/event dedup and idempotent consumers | Replaying the same event causes no second side effect |
| Export endpoint abuse | Tenant/client quotas, concurrency caps, and alerts | Load/security tests verify limits and alerts fire |
| Validation bypass | Schema/property tests and fail-closed parsing | Fuzz regression corpus fails to bypass validator |
| Missing detection on mass permission denials | Structured audits, metrics, and threshold alerts | Synthetic events trigger alerts within target SLA |
| Break-glass grant does not auto-expire | Mandatory TTL, revocation propagation, and audits | Expiry/revocation tested across all API instances |

### 8.2. Prioritizing Remediation by Risk

Classify as:

- **Immediate containment:** required immediately to stop exploitation or revoke credentials.
- **Short-term corrective:** fix high-risk code, config, or control gaps quickly.
- **Systemic improvement:** upgrade platforms, shared libraries, policy-as-code, testing, or monitoring.
- **Long-term resilience:** architectural changes reducing blast radius and improving recoverability.

Prioritize by exploitability, affected data/assets, reachability, exposure, recurrence likelihood, and duration the gap existed—not merely by ease of implementation or stakeholder seniority.

## 9. Updating Controls Across Each API Layer

After an incident, audit related layers rather than fixing only the line of code where the bug appeared.

### 9.1. Authentication and Credential Lifecycle

- Review issuers, audiences, token types, expiries, signing algorithms, and key rotation.
- Revoke potentially exposed sessions, refresh tokens, API keys, or certificates.
- Verify token revocation/denylist propagation and caching.
- Scope credentials by client, environment, tenant, and permissions.
- Add tests for replay, token confusion, expired tokens, and key rotation.

### 9.2. Function, Object, and Property Authorization

- Check permissions by endpoint + method + action.
- Enforce object-level authorization and tenant-scoped repository access.
- Restrict readable/writable fields; prevent mass assignment and overexposure.
- Verify state transitions before side effects.
- Test cross-user, cross-tenant, role boundaries, and negative permissions.

### 9.3. Input Validation, Output Filtering, and SSRF

- Standardize parsers, schema versions, and body/depth/array limits.
- Reject ambiguous inputs or malformed encodings.
- Enforce output DTO allowlists and non-leaking error responses.
- Validate URL schemes, hostnames, resolved IPs, redirects, and egress policies.
- Add fuzzing/property-based regression tests for payloads and parser differentials.

### 9.4. Abuse, Quotas, and Dependency Resilience

- Tune rate limits by principal, tenant, route, and operation cost.
- Add concurrency/bulkhead limits, timeout budgets, and bounded retry policies.
- Review circuit breakers and ensure fallbacks never fail open on authorization.
- Monitor outbound quotas and dependency failures.
- Verify limits apply consistently across gateways, services, and multiple instances.

### 9.5. Webhooks, Async Messages, and Gateways

- Bind producer identities, signatures, audiences, and tenant context.
- Prevent replay via timestamps, nonces, deduplication, and idempotency.
- Verify gateway and backend routes, methods, versions, and policies match.
- Never trust client-supplied identity headers; authenticate service-to-service traffic.
- Preserve tenant context across retries, DLQs, redrives, and event chains.

### 9.6. Logging, Alerting, and Incident Readiness

- Log structured decisions with routes, principal references, tenant references, and policy versions.
- Never log tokens, API keys, secrets, or sensitive payloads.
- Add alerts for anomalous behavior and control failures.
- Define owners, severities, escalation paths, and on-call contacts.
- Rehearse revoking credentials, disabling endpoints, isolating tenants, and restoring services.

## 10. Managing Action Items and Avoiding Paperwork Remediations

Track action items as engineering work with acceptance criteria, not just lines in a document.

### 10.1. Action Item Template

```yaml
id: SEC-API-142
finding: BOLA on order detail endpoint
control: object_level_authorization
change: scope order lookup by authenticated tenant and enforce owner policy
owner: orders-platform-team
reviewer: api-security
priority: P1
due_date: 2026-12-05
verification:
  - integration test denies cross-tenant read and update
  - audit records policy decision without exposing foreign resource data
  - gateway and direct-service paths use the same authorization rule
rollback: revert behind a feature flag while keeping endpoint deny-by-default
status: OPEN
```

This is a structural example. Never place secrets or customer data in tickets/action items. Owners and due dates must be confirmed by the accountable team.

### 10.2. Definition of Done

Never mark a remediation complete solely because a PR merged or a config deployed. Depending on the control, require:

- Code/config reviewed and deployed to the proper environments.
- Negative and positive tests proving the policy works.
- Tests covering both gateway and direct backend paths if present.
- Metrics, logs, and alerts updated and verified.
- Rollback and operational runbooks updated.
- Operational owner confirms maintainability.
- No unrevoked old secrets/credentials or temporary privileges remain.
- Explicit risk acceptance recorded if any portion remains undone.

If partially complete, keep the action in `PARTIAL` or `BLOCKED` status with residual risk noted. Never close findings by renaming them or moving them to a backlog without authorized risk-acceptance sign-off.

## 11. Verifying Remediations and Regression Testing

Each control update needs proof it resolves the finding without breaking legitimate functionality.

Verification methods include:

- Unit/integration tests for authorization, validation, and business rules.
- Negative security tests with under-privileged tokens, foreign tenants, and invalid resources.
- Fuzzing/property-based tests and regression corpora.
- Contract tests for gateways, webhooks, and message schemas.
- Configuration/IaC policy tests and drift detection.
- Synthetic monitoring or controlled drills confirming alerts fire.
- Log/audit reviews proving decisions are recorded.
- Canary rollouts, observation windows, and rollback criteria.
- Independent security reviews or penetration tests when risk warrants.

### 11.1. Testing Bypass Paths

If authorization was fixed at the gateway, verify whether backends can be reached directly or via another ingress. If one controller was patched, check whether other API versions, nested endpoints, exports, GraphQL resolvers, or workers share the same service/policy.

If secrets were rotated, verify all consumers, background workers, deployments, and regions. If rate limits were added, test across multiple instances, IPv6/proxy paths, and key spoofing. If webhook verification was updated, test retries and DLQ redrives.

### 11.2. Post-Deployment Observation

Monitor error rates, latency, deny rates, quota rejections, dependency failures, support tickets, and customer behavior over an adequate window. A control may be security-correct yet block legitimate traffic; maintain controlled rollback/adjustment options without disabling protections just to silence alerts.

## 12. Updating Threat Models and Operational Documentation

An incident may reveal that prior threat models missed an actor, trust boundary, or data path. Update:

- Data flows and trust boundaries across clients, gateways, services, databases, and dependencies.
- Threat scenarios, abuse cases, and attacker capabilities.
- Asset inventories, secret inventories, and service ownership.
- Endpoint inventories, permission matrices, and tenant boundaries.
- Security requirements, API contracts, and schemas.
- Detection, containment, revocation, recovery, and escalation runbooks.
- Dashboards, alert thresholds, and SLO/security indicators.
- Code review, release, and architecture review checklists.

Do not merely append a paragraph to a runbook. Tie updates to owners, versions, and review cycles so documentation does not quickly go stale.

## 13. Evaluating Post-Remediation Effectiveness

Over time, measure whether new controls actually reduced risk:

- Recurrence counts for the same pattern or root cause.
- Percentage of endpoints covered by authorization and tenant isolation tests.
- Token/key revocation and consumer propagation times.
- True-positive alert rates, false-positive rates, and acknowledgement times.
- Containment/recovery durations in subsequent drills or incidents.
- Overdue action item counts and active risk acceptances.
- Frequency of control bypasses or emergency exceptions.

Never treat raw log volume or test counts alone as success metrics. Metrics must reflect control effectiveness and be interpreted alongside traffic, coverage, and exposure.

### 13.1. Monitoring for Control Drift

Controls degrade over time due to new endpoints, new API versions, new services, copy-pasted policies, or manual config edits. Establish periodic checks:

- Route inventory vs. actual gateway and backend endpoints.
- Endpoints enforcing authentication, function, and object authorization.
- Secret inventory vs. credentials actively used by workloads.
- Expiry/rotation policies and still-active credentials.
- Log/alert coverage on sensitive routes.
- Rate limits, timeouts, and egress policies across environments.
- Active break-glass grants and temporary permissions.

Control updates remain durable only when paired with owners and drift detection.

## 14. Structure of a Post-Incident Review Report

A report can follow this structure:

1. **Executive summary:** what occurred, severity, impact, and current state.
2. **Scope:** involved services, endpoints, tenants, data, and customers.
3. **Timeline:** confirmed/estimated milestones, evidence references, and confidence levels.
4. **Attack/Failure narrative:** sequence of requests, identities, policies, and dependencies.
5. **Impact assessment:** confidentiality, integrity, availability, and business impact.
6. **Root cause:** triggers, vulnerabilities/control gaps, and contributing factors.
7. **Detection/response analysis:** what worked well and what was slow or missing.
8. **Control assessment:** prevent, detect, contain, eradicate, and recover.
9. **Remediation plan:** actions, owners, priorities, due dates, and verification.
10. **Residual risk:** unaddressed gaps, risk owners, and acceptance deadlines.
11. **Appendix:** evidence index, queries/methods, glossary, and change links.

### 14.1. Concise Review Template

```markdown
# Post-incident review: <incident-id>

## Summary
- Severity:
- Status:
- Incident commander:
- Review owner:

## Scope and impact
- Services/endpoints:
- Principals/tenants:
- Data and business flows:
- Confirmed impact:
- Unknowns and confidence:

## Timeline
| UTC time | Event | Evidence ID | Confidence |
|---|---|---|---|

## Root cause and contributing factors
- Trigger:
- Vulnerability/control gap:
- Contributing factors:
- Detection gap:
- Response/recovery gap:

## Control assessment
| Control | Expected behavior | Observed behavior | Gap |
|---|---|---|---|

## Actions
| ID | Change | Owner | Priority | Due date | Verification | Status |
|---|---|---|---|---|---|---|

## Residual risk and follow-up
- Risk owner:
- Acceptance/expiry:
- Next review date:
```

## 15. Example Matrix: From API Incident to Control Update

| Incident Pattern | Review Questions | Typical Control Update |
|---|---|---|
| BOLA/cross-tenant read | Which endpoint lacked object checks? Did queries include a tenant predicate? | Shared authorization service, scoped repositories, cross-tenant tests |
| Token theft/replay | Where did tokens originate, and what were audience/scope/TTL? | Phishing-resistant MFA, short-lived tokens, revocation propagation, replay detection |
| API key exposure | Did secrets appear in logs, code, CI, or clients? | Secret scanning, vaulting, automated rotation, log redaction |
| SSRF | Which URLs were caller-controlled? How were redirects/DNS/egress handled? | Destination allowlists, DNS/IP validation, egress firewalls, safe HTTP clients |
| Rate abuse | Were quotas scoped accurately by principal/tenant? | Distributed limiters, concurrency budgets, abuse alerts |
| Webhook replay | What did signatures cover? Were dedup keys tenant-scoped? | Signed envelopes, timestamps/nonces, idempotent consumers |
| Gateway policy drift | Did gateway and backend match the same routes/methods/versions? | Route inventories, policy-as-code, drift tests |
| Error enumeration | Did 403/404, bodies, headers, or timing distinguish resources? | Concealment policies, scoped lookups, response regression tests |
| Dependency outage | Did timeouts/retries/fallbacks amplify load or fail open? | Timeout budgets, circuit breakers, bounded retries, safe fallbacks |
| Break-glass misuse | Who requested/approved, and what were scope and TTL? | Dual control, JIT grants, immutable audits, automatic revocation |

## 16. Post-Incident Review and Control Update Checklist

- [ ] Clear review owner and scope assigned.
- [ ] Evidence preserved with provenance, timestamps, and integrity.
- [ ] Timeline distinguishes confirmed, estimated, and unknown milestones.
- [ ] Correlation cross-checked with identity/audits rather than trace IDs alone.
- [ ] Scope covers endpoints, methods, versions, principals, tenants, resources, and dependencies.
- [ ] Impact assessment distinguishes confirmed access, potential access, and confirmed exfiltration.
- [ ] Root cause explains the chain of conditions rather than stopping at individual error or trigger.
- [ ] Controls evaluated across prevent, detect, contain, eradicate, recover, and learn.
- [ ] Findings converted into concrete actions with owners, priorities, and due dates.
- [ ] Each action specifies verification criteria and required evidence.
- [ ] Regression tests cover related endpoints, tenants, versions, and bypass paths.
- [ ] Temporary secrets, tokens, and permissions revoked or rotated where needed.
- [ ] Runbooks, threat models, API contracts, and monitoring updated.
- [ ] Residual risks have risk owners, approvals, and expiry/review dates.
- [ ] Post-deploy observation confirms controls work without regressions.
- [ ] Mechanisms exist to detect control drift and track overdue actions.

## 17. Design Principles

Post-incident reviews turn specific incidents into lasting API security improvements. Start from provenance-backed evidence, build a confidence-tagged timeline, define principal/tenant/resource/dependency scope, and analyze triggers, control gaps, and contributing factors. Evaluate prevention, detection, containment, eradication, and recovery separately so no failed or improvable layers are missed.

Convert every finding into a concrete control update with an owner, priority, deadline, and verification method. Check both gateway and backend paths, all API versions, workers, and related dependencies; update tests, alerts, runbooks, and threat models. Never close remediations just because code merged: require proof that controls are deployed, effective, and maintained. **A post-incident review is complete when lessons have become verifiable changes and remaining risks have accountable owners.**
