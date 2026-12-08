# Logging, monitoring, testing, and incident checklist

## 1. Pre- and post-deployment checklist goals

A secure API must remain observable and verifiable throughout its operational lifecycle. Authentication, authorization, validation, rate limiting, SSRF protection, or tenant isolation may be implemented properly in code yet fail when production configurations are wrong, logs lack context, alerts miss anomalies, or operations teams lack a response procedure.

This checklist helps development, platform, security, and operations teams confirm four capabilities prior to release:

1. **Logging:** the system captures events needed for investigation without creating a new data leak vector.
2. **Monitoring:** early detection of failures, abuse, security degradation, and loss of visibility.
3. **Security testing:** evidence that critical controls operate under actual production configs and paths.
4. **Incident response:** accountable responders, runbooks, emergency permissions, and recovery procedures when controls fail.

This checklist does not replace threat modeling, risk acceptance, or Content QA. It acts as a release and operations gate: every critical item requires an owner, evidence, status, and explicit decision. Non-applicable items must document justification; incomplete items must never be self-marked as passed.

## 2. Identify owners, scope, and evidence

Before evaluating, define who is accountable for each section. A checklist item has value only when backed by confirmation and verifiable evidence.

| Role | Primary responsibilities |
|---|---|
| API/service owner | Confirms endpoints, business flows, security requirements, logging fields, and failure behavior. |
| Development lead | Confirms code/configs, test coverage, migrations, and rollback readiness. |
| Platform/SRE | Confirms ingress, runtime, telemetry pipelines, dashboards, alert routing, and capacity. |
| Security owner | Confirms threat coverage, security test findings, detection rules, and incident escalation. |
| Data/privacy owner | Confirms classification, log redaction, access policies, and retention. |
| Incident commander/on-call | Confirms escalation paths, runbooks, contacts, and containment authority. |
| Release manager | Consolidates go/no-go, risk acceptances, and release records. |

Each checklist item should include:

```text
Control / checklist item
Owner
Status: PASS | FAIL | BLOCKED | N/A
Evidence reference
Last verified time
Environment / release version
Exception or risk acceptance (if any)
```

Evidence may be CI job URLs, test reports, dashboards, alert test results, config reviews, runbooks, change tickets, or incident drill records. Never attach access tokens, API keys, private keys, raw customer payloads, or logs containing PII to release tickets.

## 3. Logging: sufficient events for investigation

### 3.1 Standardize events and correlation

- [ ] Application logs, security events, and audit logs are separated by purpose and retention.
- [ ] Key events include UTC timestamps, service name, version, environment, and instance/workload identity.
- [ ] Request IDs and distributed trace/correlation IDs connect gateway, API, workers, and dependencies.
- [ ] Internal request IDs are generated at the trusted edge/service; client-supplied values are kept separate and bounded.
- [ ] Log route templates, HTTP methods, statuses, and durations; avoid raw paths/queries that might contain tokens or PII.
- [ ] Authentication events capture mechanism, result, and normalized reason codes without recording credentials.
- [ ] Authorization events record actor, action, resource type, decision, policy ID, and tenant context in log-safe form.
- [ ] Privileged actions and sensitive data modifications emit audit events with actor, target, outcome, and references.
- [ ] Async jobs/messages preserve needed correlation/event IDs; context is cleaned up to prevent leaking into subsequent tasks.
- [ ] Log schemas/versions are stable with strongly typed fields rather than relying on free-text messages.

Key events typically requiring logging include failed logins, rejected or revoked tokens/API keys, significant authorization denials, cross-tenant attempts, rate-limit decisions, blocked SSRF destinations, role/policy changes, sensitive data access/exports, webhook signature failures, and break-glass actions.

Do not generate stack traces for every rejected request. Choose the proper layer responsible for emitting events to avoid duplicate logs and noise. Critical audit events must not depend on debug log levels or trace sampling.

### 3.2 Secrets, PII, and log injection

- [ ] `Authorization`, `Cookie`, `Set-Cookie`, passwords, OTPs, refresh tokens, API keys, and secret headers are stripped from logs.
- [ ] Private keys, signing secrets, webhook secrets, and presigned URLs with credential queries are never logged.
- [ ] Request/response bodies are not logged by default; any permitted fields require an allowlist and justification.
- [ ] PII/payment data is stripped, masked, or pseudonymized per data classification.
- [ ] Rejected values and raw exception messages are not echoed if they could contain sensitive inputs.
- [ ] Untrusted data is logged through structured loggers, escaping CR/LF/control characters and enforcing length limits.
- [ ] Clients cannot dictate log levels, timestamps, actor IDs, or event names.
- [ ] Log collectors and tracing exporters also enforce redaction rather than relying solely on application loggers.
- [ ] Final log outputs are tested against sentinel token/secret fixtures to confirm prohibited data does not appear.

Conceptual safe JSON event example:

```json
{
  "timestamp": "2026-11-18T10:15:30.000Z",
  "event.name": "api.authorization.denied",
  "service.name": "orders-api",
  "service.version": "2.4.0",
  "environment": "production",
  "request.id": "req_test_123",
  "trace.id": "trace_test_456",
  "http.method": "GET",
  "http.route": "/api/orders/{orderId}",
  "http.status_code": 403,
  "actor.type": "user",
  "actor.id": "usr_pseudonymous_7",
  "tenant.id": "tenant_42",
  "authorization.action": "order.read",
  "authorization.resource_type": "order",
  "authorization.decision": "deny",
  "authorization.policy_id": "order-owner-v2"
}
```

This example uses dummy data only. In production, establish classification for actor/resource IDs and log only fields required for investigation.

### 3.3 Log pipelines and audit integrity

- [ ] Workloads hold append-only permissions on designated log streams and cannot modify/delete audit records.
- [ ] Logs travel over authenticated, encrypted channels; storage is encrypted at rest.
- [ ] RBAC/ABAC restricts who can search, reveal fields, export, and restore archives.
- [ ] Critical audit events have appropriate retention, integrity/tamper-evidence, and legal-hold policies.
- [ ] Searches/exports/restores, retention changes, and break-glass actions on the logging platform are themselves audited.
- [ ] Metrics track dropped events, collector backlogs, ingest latency, pipeline outages, and clock drift.
- [ ] Retention and deletion apply across indexes, replicas, archives, exports, and backups per policy.

When the logging pipeline experiences temporary failures, the system needs an explicit failure policy. For privileged operations requiring mandatory auditing, operations may need to fail closed when durable audit writes fail. For lower-criticality operational telemetry, bounded local buffering and alerts may suffice. Never allow queues/buffers to grow unbounded or silently drop events.

## 4. Monitoring: measuring operational and security signals

Monitoring must answer three questions: Is the API available, are security controls working, and does the system have enough telemetry to notice when they stop working?

### 4.1 Availability, latency, and dependency health

- [ ] Track request rates, success/error rates, and latency by route, method, and status class.
- [ ] Track p50/p95/p99 latencies on critical endpoints, not just averages.
- [ ] Track timeouts, connection pools, thread/worker saturation, CPU, memory, and garbage collection.
- [ ] Track database pools, query latency, lock contention, queue lag, and downstream dependency health.
- [ ] Define SLIs/SLOs or operational thresholds for critical business flows.
- [ ] Health/readiness checks do not disclose dependency details, secrets, or topology to unauthorized callers.
- [ ] Synthetic checks traverse the real ingress/edge to confirm TLS, routing, and authentication work.

### 4.2 Security control signals

| Signal | Metrics/events to track | Indicators to investigate |
|---|---|---|
| Authentication | Success/failure by mechanism, client, issuer, and reason code. | Spikes in invalid signatures, expired/revoked keys, tokens from unknown issuers. |
| Authorization | Allow/deny by route, action, role, and tenant scope. | A principal denied across many objects/tenants or suddenly calling admin actions. |
| Rate limit/abuse | `429`, quota consumption, request size, concurrency, and bursts. | A client/tenant generating traffic off baseline or attempting to bypass quotas. |
| SSRF/egress | Destination rejections, DNS resolution policies, egress denials, and redirect rejections. | Service attempting to connect to private/metadata/reserved IPs or unlisted hosts. |
| Input validation | `400`, `413`, schema mismatches, parser errors, and malformed payloads. | Anomalous payloads, oversized bodies, parser/decompression abuse. |
| Webhook/integration | Signature failures, duplicate events, retries, DLQs, and semantic mismatches. | Rising signature failures, event ID mismatches, or off-contract provider responses. |
| Tenant isolation | Cross-tenant denials, query scope violations, and object access anomalies. | Repeated cross-tenant access attempts or cross-tenant cache responses. |
| File/API export | Upload rejections, scan results, download denials, and export volumes. | File type mismatches, archive expansion, or bulk data downloads. |
| Origin/edge | Direct-origin denials, mTLS failures, Host/SNI mismatches, and firewall drift. | Traffic reaching origin bypassing the edge or secondary listeners accessed. |
| Logging pipeline | Ingest lag, dropped events, collector health, and checkpoint mismatches. | Missing logs while the API remains active or interrupted audit streams. |

Do not alert on every isolated `401` or `403`. Use baselines, rates, cardinality, and correlation to distinguish user typos from brute force, enumeration, or privilege probing. Alerts require owners and follow-up actions; unowned alerts merely create noise.

### 4.3 Dashboards and alert quality

- [ ] Dashboards exist for service overview, route health, dependencies, security signals, and log pipelines.
- [ ] Environments and release versions are separated to spot post-deployment regressions.
- [ ] Alerts specify severity, condition, owner, runbook link, and escalation target.
- [ ] Deduplication/grouping prevents one incident from firing hundreds of identical alerts.
- [ ] Suppression/maintenance windows require approval and expire automatically.
- [ ] Alert testing is performed prior to release with results recorded.
- [ ] Alerts fire when telemetry/agents stop reporting, not solely when APIs return errors.
- [ ] Periodic reviews evaluate false positives/false negatives and tune thresholds against baselines.

## 5. Security testing: pre-release evidence

Security tests must run against production-like builds/configs and verify both responses and side effects. Isolated unit tests or mocks do not prove ingress, gateway, database, cache, and workers enforce policies together.

### 5.1 Layered test coverage

| Test layer | What to verify | Evidence |
|---|---|---|
| Unit/policy | Token claims, roles/scopes, object/tenant/property policies, validators. | Test reports and decision tables. |
| Service/repository | Ownership, tenant queries, transactions, state transitions, and field allowlists. | Test reports, DB assertions. |
| API integration | Security filter chains, routing, error handling, body limits, and persistence. | HTTP integration results. |
| Contract/integration | Partner schemas, webhook signatures, event versions, retries, and idempotency. | Contract tests, mock provider reports. |
| Infrastructure | TLS, firewalls, origin restrictions, mTLS, secret injection, and management endpoints. | Config reviews, connectivity tests. |
| End-to-end | Real flows through CDN/WAF/gateway, services, queues, and downstream sandboxes. | Synthetic journeys and traces. |
| Regression | Fixed findings and past BOLA/BFLA/BOPLA/SSRF cases. | Regression suite results. |

### 5.2 Minimum security test cases

- [ ] Authentication: missing/expired/invalid tokens, wrong issuer/audience, revoked API keys, and invalid mTLS identities.
- [ ] Function authorization: lower-privilege roles cannot invoke admin/support/financial operations.
- [ ] Object authorization: other users cannot read/modify/delete objects; both same-tenant and cross-tenant tested.
- [ ] Property authorization: responses leak no restricted fields; mass assignment cannot alter server-owned fields.
- [ ] Tenant isolation: list, search, bulk, export, cache, file, queue, and background jobs preserve tenant scope.
- [ ] Input validation: boundary values, nested objects, enums, parser depth, unknown fields, and malformed inputs.
- [ ] Resource abuse: body/header/query sizes, batch limits, rate limits, timeouts, concurrency, and decompression.
- [ ] SSRF: URL/redirect allowlists, DNS rebinding test harnesses, private/loopback/link-local/metadata destinations, and egress policies.
- [ ] Files: extension/MIME spoofing, archive expansion, filename traversal, quarantine, and storage key isolation.
- [ ] Webhooks/messages: signatures, replay windows, duplicate delivery, ordering, durable inboxes, and idempotent side effects.
- [ ] Third-party dependencies: TLS validation, wrong schemas, semantic mismatches, oversized/chunked responses, timeouts, and redirects.
- [ ] Origin/edge: direct-origin access, IPv4/IPv6, Host/SNI, forwarded-header spoofing, and management ports.
- [ ] Errors/logging: responses leak no stack traces/secrets; log redaction and correlation operate properly.
- [ ] Recovery: rollbacks, retries, DLQs, key rotations, and incident containment are exercised.

### 5.3 Test evidence and finding closure

- [ ] Every critical test defines expected results and corresponding policies/references.
- [ ] Tests execute against the release candidate or recorded commit hash.
- [ ] Findings specify severity, affected endpoints, preconditions, impact, reproduction, and owner.
- [ ] Request/response evidence is redacted; no credentials or real customer data are included.
- [ ] Critical/high findings are fixed or covered by properly authorized risk acceptances.
- [ ] Retests verify issues are resolved and regression tests are added to CI.
- [ ] Generic code coverage never substitutes for authorization/security coverage.
- [ ] Test failures are never ignored or retried until green without investigating root cause.

## 6. Incident response: readiness before incidents happen

Incident response does not start when the first alert fires. Prior to release, operations teams must know who receives alerts, who holds containment authority, how to preserve evidence, and criteria for recovery.

### 6.1 Roles and escalation

| Role | Responsibilities during incident |
|---|---|
| Incident commander (IC) | Coordinates response, sets objectives, assigns work, sets update cadence, and closes incidents. |
| Technical lead | Investigates technical root causes, selects containment and recovery plans. |
| Security lead | Assesses compromise scope, credential/data exposure, and threat activity. |
| SRE/platform | Executes traffic controls, rollbacks, isolation, scaling, and restores. |
| Service owner | Confirms business impact, data integrity, and domain behavior. |
| Privacy/legal/compliance contact | Assesses notification obligations and preservation duties under applicable regulations. |
| Communications owner | Drafts approved internal/customer updates; avoids speculation before facts are established. |

- [ ] On-call rotations and escalation paths exist for service, platform, security, and data owners.
- [ ] Contacts/rotations are tested periodically and do not depend on a single individual.
- [ ] Emergency permissions exist to disable keys, block routes, isolate workloads, revoke sessions, and pause consumers.
- [ ] Break-glass uses individual identities, TTLs, approvals or post-reviews, and is audited.
- [ ] Backup incident coordination channels exist in case primary systems are impacted.

### 6.2 Severity and incident activation

Define severity based on actual impact, not solely HTTP statuses or alert volume. For example:

| Level | Reference scenario | Action |
|---|---|---|
| SEV-1 | Confirmed widespread unauthorized access to sensitive data, compromised signing key/root identity, cross-tenant writes, or widespread outage of critical APIs. | Engage IC immediately, prioritize containment, engage security/data owners. |
| SEV-2 | One tenant/user cohort significantly impacted, exploitable privilege escalation, severe webhook/payment integrity issue. | Urgent incident team response, bound blast radius, regular updates. |
| SEV-3 | Limited abuse or security flaw with workarounds and no significant data exposure observed. | Service/security owners investigate per internal SLA. |
| SEV-4 | Minor anomaly, test alert, or issue without user impact. | Record, analyze trends, and address via backlog. |

These levels are examples; organizations must define their own impact thresholds, response times, and notification policies. When scope is initially unclear, provisionally classify by potential impact and adjust up/down as evidence arrives.

## 7. Incident playbooks by API security domain

Each playbook requires triggers, containment, evidence, recovery, and owners. The steps below provide a framework for service owners to specialize to their architecture.

### 7.1 Compromised credentials or signing keys

**Trigger:** anomalous tokens/API keys, secrets appearing in logs/repositories, rising invalid signatures, or key usage from unfamiliar sources.

- Identify credential/key ID, issuer/provider, service, and possible exposure window.
- Revoke or disable keys/sessions/tokens in order of risk reduction; prioritize halting further unauthorized access.
- Rotate secrets/certificates via secret manager; never send new secrets in tickets/chats/logs.
- Check token audiences/scopes and services sharing credentials.
- Search audit logs for associated requests, actors, tenants, and actions.
- Verify downstream integrations and webhook consumers have transitioned to new keys.
- Retest that old keys are rejected and new keys operate within proper scope.

### 7.2 BOLA/BOPLA or cross-tenant access

**Trigger:** users reading/modifying out-of-scope objects, responses leaking restricted fields, or tenant scope bypassed.

- Identify affected endpoints, methods, object types, tenants, roles, and fields.
- Temporarily disable routes/actions or apply blocking policies until a safe fix is ready.
- Halt related export/bulk jobs and revoke active signed URLs/capabilities if applicable.
- Preserve redacted requests/responses, audit records, DB state, and correlation IDs.
- Estimate potentially affected objects/tenants/users without accessing extra out-of-scope data simply to "count."
- Fix server-side object/property policies, tenant-scoped queries, and cache behavior.
- Retest same-tenant, cross-tenant, list, export, file, and background paths; verify side effects.

### 7.3 SSRF or anomalous outbound connections

**Trigger:** service connecting to loopback, private/link-local/metadata addresses, out-of-allowlist hosts, or suspicious redirects.

- Identify service, input source, resolved destinations, DNS answers, redirect chains, and egress routes.
- Block egress or disable risky integrations/URL-fetch features; avoid broadly blocking legitimate dependencies without verification.
- Check for workload identity/metadata credential exposure and rotate credentials if potentially accessed.
- Preserve DNS/network/egress logs and request correlation.
- Fix allowlists, redirect policies, DNS pinning/egress proxies, and response handling.
- Retest IPv4/IPv6, DNS rebinding harnesses, redirects, and private destination denials.

### 7.4 Untrusted webhooks or third-party responses

**Trigger:** signature mismatches, event replays, semantic mismatches, provider schema drift, or responses causing wrong state changes.

- Quarantine affected events/responses and pause consumers if propagation risk exists.
- Verify provider/account, signing keys, timestamps, event IDs, schema versions, and request mappings.
- Inspect durable inboxes, idempotency records, outboxes, and downstream side effects.
- Reconcile state with the provider via verified channels/APIs.
- Never delete inbox/deduplication records merely to force reprocessing.
- Perform controlled replays after confirming fixes, using operation IDs and audit trails.

### 7.5 Abuse, brute force, or resource exhaustion

**Trigger:** spikes in `429`/`5xx`, anomalous bodies/queries, queue backlogs, CPU/memory saturation, or traffic bursts.

- Identify affected routes/clients/tenants and the exhausting resource.
- Enforce rate limits, quotas, concurrency caps, or source blocks per policy while preserving paths for essential legitimate traffic.
- Reduce worker concurrency or pause batch/export jobs if necessary.
- Protect databases/downstreams using timeouts, bulkheads, and circuit breakers.
- Verify logging pipelines are not overwhelmed by log storms.
- Restore gradually according to load, verify SLOs, and monitor for recurrence.

### 7.6 Direct-origin exposure or edge bypass

**Trigger:** requests reaching origin from outside the edge, mTLS failures, unfamiliar Host/SNI, or public management listeners.

- Identify IPs/hostnames/listeners and the bypass path.
- Enforce network ACLs/private ingress, mTLS/origin authentication, or close unintended listeners.
- Inspect IPv4/IPv6, legacy load balancers, secondary ports, and management endpoints.
- Review historical logs prior to detection to determine whether direct access occurred.
- Retest from outside the edge and through the edge; confirm WAF/rate limits cannot be bypassed.

## 8. General incident process: detect, contain, investigate, recover

```mermaid
flowchart TD
    A[Alert / Report] --> B[Validate signal and assign IC]
    B --> C[Classify severity and scope]
    C --> D[Contain access or affected flow]
    D --> E[Preserve evidence]
    E --> F[Find root cause and impact]
    F --> G[Fix / rotate / restore]
    G --> H[Verify security and service health]
    H --> I[Communicate and close]
    I --> J[Post-incident review and regression work]
```

In practice, steps may run in parallel: containment must not wait for complete root-cause analysis when unauthorized access is ongoing; evidence must be preserved before logs/instances rotate or terminate. The IC must record decisions, timestamps, owners, and rationales to prevent multiple teams from making conflicting production changes.

### Detect and validate

- Confirm the alert is not test/maintenance noise.
- Collect service, version, route, actor, tenant, request/trace ID, and timestamps.
- Cross-check application, edge, firewall, identity, database, and provider logs.
- Determine whether signals could have been spoofed or lost to sampling.

### Contain

- Revoke affected tokens/keys/sessions or certificates.
- Disable problematic routes, feature flags, integrations, or consumers.
- Block sources/egress/tenants within verified scope.
- Pause jobs, exports, webhook replays, or payment actions as needed.
- Weigh customer and availability impact when selecting containment measures.

### Preserve and investigate

- Retain logs/audit evidence, config versions, deployment artifacts, and relevant snapshots per policy.
- Record hashes/checksums and chain of custody where evidence preservation requires it.
- Never alter/delete original records to "clean up" environments before collecting evidence.
- Establish timeline, entry points, identities, privileges, resources, and side effects.
- Estimate impact scope using authorized data only.

### Recover and verify

- Deploy reviewed fixes or roll back to known-safe artifacts/configs.
- Rotate/revoke credentials and verify old keys are no longer accepted.
- Drain/recover queues and jobs respecting ordering and idempotency; avoid replaying side effects.
- Run smoke/security regression tests before reopening traffic.
- Monitor alerts, SLOs, error rates, and business reconciliation after recovery.

## 9. Communications and post-incident review

- [ ] A single owner manages incident updates and external communication approvals.
- [ ] Internal updates report timestamps, verified impact, active actions, and next update time.
- [ ] Never speculate on root causes, affected counts, or data exposure before evidence exists.
- [ ] Privacy/legal/compliance owners assess notification duties by jurisdiction, contracts, and data types.
- [ ] Customers/partners receive updates via approved procedures; never send secrets or raw evidence.
- [ ] Post-incident reviews cover timeline, root cause, contributing factors, detection gaps, and impact assessment.
- [ ] Action items have owners, due dates, priorities, and completion verification criteria.
- [ ] Add regression tests, alerts/runbooks/config guardrails to prevent recurrence.
- [ ] Review alert quality and response times; identify missing or delayed signals.
- [ ] Avoid using postmortems to blame individuals; focus on improving systems and processes.

## 10. Runbooks and tabletop exercises

Runbooks must be concise, discoverable, and actionable for on-call responders under time pressure.

Each runbook should include:

- Trigger/alert name and firing conditions.
- Suggested severity and people/groups to page.
- Relevant dashboards, log queries, and service maps.
- Pre-reviewed containment commands or actions with preconditions and rollback steps.
- Procedures to revoke/rotate credentials, pause queues, disable routes, or restore.
- Evidence to preserve and data prohibited from tickets.
- Smoke/security tests after containment and recovery.
- Escalation paths if owners are unresponsive or permissions are lacking.
- Last tested date, version, and runbook owner.

Conduct periodic tabletops or game days with relevant scenarios:

1. A partner API key appears in logs.
2. A customer can read another tenant's invoice.
3. Payment webhooks are replayed and create duplicate refunds.
4. SSRF reaches the metadata endpoint from a workload.
5. Direct-origin access bypasses the WAF.
6. The log collector stops receiving security events while the API stays up.
7. A new deployment causes authorization policies to wrongly reject customers.

After exercises, record time to detect, time to contain, missing permissions, missing dashboards, inaccurate runbooks, and follow-up actions. Do not merely test whether participants recite theory; verify they can locate actual tools and execute steps in a safe environment.

## 11. Deployment sequence and canary verification

Logging, monitoring, and incident readiness should be verified before ramping traffic:

1. Confirm release artifacts, configs, secret references, and migrations are reviewed.
2. Confirm log/trace pipelines work, redaction is active, and test audit events reach storage.
3. Confirm dashboards/alerts receive telemetry from the release candidate.
4. Run edge smoke tests covering health, authentication, and a safe business flow.
5. Run security smoke tests covering authorization denials, tenant boundaries, rate limits, and request limits.
6. Canary an approved traffic percentage; watch error rates, latency, security denials, and dependency health.
7. Confirm zero secret leaks, log drops, direct-origin traffic, or unexpected policy changes.
8. Ramp traffic per rollout plan; keep rollback artifacts/configs ready.
9. Post-rollout, run synthetic checks and reconcile business metrics/audit events.

Canaries require explicit rollback thresholds. For instance, spikes in `5xx`, p99 latency, anomalous auth failures, cross-tenant alerts, or dropped audit events may halt rollout. Thresholds must derive from system baselines/SLOs rather than copying generic numbers across APIs.

## 12. Release go/no-go checklist

### Logging readiness

- [ ] Event schemas and correlation fields are verified.
- [ ] Secret/PII redaction is tested on final outputs.
- [ ] Critical audit events are durably stored with access/retention policies.
- [ ] Log pipeline health, backlog, and dropped-event alerts are active.

### Monitoring readiness

- [ ] Dashboards cover availability, latency, dependencies, and security signals.
- [ ] Alerts have owners, severities, runbooks, and escalation routes.
- [ ] Synthetic checks traversing the real edge/ingress pass.
- [ ] Alert tests and telemetry pipeline tests have evidence.

### Testing readiness

- [ ] Release candidate CI/security regression suites pass.
- [ ] Applicable BOLA/BFLA/BOPLA, tenant isolation, SSRF, input/resource limit, and webhook tests pass.
- [ ] Zero unresolved critical/high findings lacking valid risk acceptances remain.
- [ ] Retest evidence and test artifacts link to the exact commit/build.

### Incident readiness

- [ ] On-call, IC, and escalation contacts are confirmed.
- [ ] Runbooks exist for credential leaks, unauthorized access, SSRF, abuse, and dependency failures.
- [ ] Revoke/disable/isolate/pause permissions exist and actions are audited.
- [ ] Rollback/recovery plans and post-recovery verification are defined.
- [ ] Privacy/legal/communications contacts are known if incidents could impact data.

### Release decision

| Status | Criteria |
|---|---|
| **GO** | Mandatory controls PASS, evidence is complete, owners confirm, and no risks exceed acceptance thresholds. |
| **GO WITH APPROVED EXCEPTION** | Exceptions approved by authorized owners with clear scope/impact/mitigations/expiry and closure plan. |
| **NO-GO** | Missing mandatory logging/auditing, no detection for critical risks, critical security test failures, missing on-call/containment, or infeasible rollback. |

Never use `N/A` to mask incomplete work. Exceptions must record rationale, approver, expiration date, compensating controls, and review conditions.

## 13. Sample release evidence record

Use a concise template like the following for each release:

```yaml
release:
  service: orders-api
  version: 2.4.0
  environment: production
  commit: "<commit-sha>"
  deployed_at: "<UTC timestamp>"
checks:
  logging:
    status: PASS
    evidence: "<log-redaction-test-and-audit-event-link>"
    owner: "<team-or-person>"
  monitoring:
    status: PASS
    evidence: "<dashboard-and-alert-test-link>"
    owner: "<team-or-person>"
  security_testing:
    status: PASS
    evidence: "<ci-and-regression-report-link>"
    owner: "<team-or-person>"
  incident_readiness:
    status: PASS
    evidence: "<runbook-and-oncall-confirmation-link>"
    owner: "<team-or-person>"
decision:
  result: GO
  approver: "<release-approver>"
  exceptions: []
```

This is an example record, not a mandatory schema. Never place secrets, tokens, or personal data inside evidence links/metadata. Store release records in change management systems with proper access controls and auditing.

## 14. Anti-patterns in logging, monitoring, and incident operations

| Anti-pattern | Consequence | Remediation |
|---|---|---|
| Logging full requests/responses | Leaks tokens, PII, and payloads; increases cost and breach risk. | Structured allowlists, redaction, and purpose-based logging. |
| Dashboards without alert owners | Anomalies are visible yet nobody responds. | Assign owners, severities, runbooks, and escalations per alert. |
| Alerting on every `401`/`403` | Alert fatigue and missed real signals. | Baselines, thresholds, correlation, and grouping. |
| Sampling critical audit events | Loses evidence of privileged actions. | Dedicated durable audit pipelines independent of trace sampling. |
| Running only unit tests | Misses ingress, filters, caches, databases, and workers. | Integration/end-to-end tests across trust boundaries. |
| Asserting only HTTP status codes | Partial writes or downstream side effects may still occur. | Assert databases, queues, outboxes, and provider sandboxes. |
| Stale incident runbook documents | On-call responders cannot execute real actions. | Owners, review dates, and tabletops/game days. |
| Unprepared containment permissions | Delays response waiting for access during active incidents. | Controlled, audited JIT/break-glass access. |
| Rolling back code only | Configs/schemas/credentials/data migrations remain broken. | Rollback plans across artifacts, configs, schemas, and credentials. |
| Deleting logs/evidence to clean up | Destroys investigation ability and chain of custody. | Preserve evidence before cleanup; follow retention/hold policies. |
| Measuring API availability alone | API shows "green" while authz/logging/SSRF controls fail. | Include security signals and telemetry health in SLOs/dashboards. |

## 15. Periodic post-deployment reviews

The checklist does not end once a release is marked GO. Post-deployment, review:

- [ ] Dashboards and alerts accurately reflect new traffic/versions.
- [ ] Log events are complete and contain no out-of-policy secrets/PII.
- [ ] Security denial/rate-limit/validation metrics stay within expected baselines.
- [ ] No direct-origin access, unexpected egress, or uninventoried workload identities appear.
- [ ] Queue/DLQ/retry counts and webhook deliveries show no anomalous spikes.
- [ ] Audit events for privileged actions and data access are queryable.
- [ ] On-call receives test alerts and knows corresponding runbooks.
- [ ] Risk exceptions are reviewed prior to expiration.
- [ ] Incidents or near-misses produce regression tests and action items.
- [ ] Retention, access reviews, and runbooks are audited on schedule.

Set review cadences based on risk and rate of change: review immediately after major releases, identity/authorization changes, provider/gateway changes, or severe incidents; maintain scheduled reviews for access audits, alert tuning, and tabletop exercises.

## 16. Summary checklist

### Logging

- [ ] Structured events, UTC timestamps, service/version, and request/trace correlation.
- [ ] Authentication, authorization, security, and audit events include appropriate fields.
- [ ] Secret/PII redaction, log injection protection, and body logging policies are tested.
- [ ] Log transport/storage use authentication, encryption, access controls, and proper retention.
- [ ] Audit-of-audit, dropped-event metrics, and pipeline alerts are active.

### Monitoring

- [ ] Availability, latency, saturation, and dependency health are measured.
- [ ] Authn/authz, abuse, SSRF, validation, webhook, tenant, and origin signals are tracked.
- [ ] Dashboards/alerts have owners, severities, runbooks, and escalations.
- [ ] Telemetry pipeline outages and missing data are detected.

### Security testing

- [ ] Appropriate unit, service, API integration, contract, infrastructure, and E2E tests have run.
- [ ] BOLA/BFLA/BOPLA, tenant isolation, SSRF, resource limits, and credential tests exist.
- [ ] Tests verify side effects, data state, log redaction, and failure behavior.
- [ ] Findings are triaged, fixed, or properly risk-accepted; retests pass.

### Incident

- [ ] On-call, IC, severity model, and escalation paths are clear.
- [ ] Playbooks for credentials, data access, SSRF, webhooks, abuse, and origin exposure are ready.
- [ ] Containment, evidence preservation, recovery, and communications have owners.
- [ ] Tabletops/game days and post-incident actions are executed.

### Release

- [ ] Evidence links to the exact commit/build/environment.
- [ ] Mandatory items PASS or hold approved exceptions with clear expirations.
- [ ] Go/no-go is recorded by the release owner.
- [ ] Post-deployment verification and reviews are scheduled.

A deployment is ready only when teams can observe what is happening, detect weakening security controls, prove controls were tested, and act cohesively during incidents. Logging, monitoring, testing, and incident response must share common context—service, route, actor, tenant, request/trace ID, and release version—so operations teams can trace signals from alerts to evidence, containment, and recovery without relying on guesswork.
