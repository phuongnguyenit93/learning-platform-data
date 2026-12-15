# Pre-Production Review Checklist

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, this lesson belongs to the **Hands-on Practice** chapter. It details how to organize a security review cycle before promoting an application, API, or infrastructure into production. The review checklist helps teams verify that assets, exposures, identities, data, configurations, dependencies, testing, monitoring, and recovery capabilities have been evaluated; every conclusion requires an owner and evidence so approvers can make a Go or No-Go decision.

## 1. Objectives of a Production Security Review

A production security review is a structured gate prior to releasing or making major changes to a user-facing system. Its goal is to uncover remaining risks, verify that critical controls function properly, and ensure teams can detect, contain, and recover if an incident occurs.

Reviewing is not merely ticking checklist boxes. For every requirement, the team must determine:

- Which assets and components are in scope?
- Which risks or security requirements apply?
- Which controls are designed and implemented?
- What evidence proves the controls operate effectively?
- Who is accountable if a check fails?
- Which conditions allow release or require a halt?

Reviews should occur for initial releases, architectural shifts, new endpoints, new sensitive data, vendor integrations, identity changes, or environment expansions. Review depth should be commensurate with risk and change scope.

## 2. Preparing Scope and Release Package

Before starting, gather sufficient materials so reviewers know what is shipping and what changes:

- Service name, business owner, technical owner, and environment.
- Release/version, commit, artifact digest, and deployment target.
- Architecture diagrams, data flows, trust boundaries, and dependencies.
- Lists of domains, APIs, listeners, public IPs, cloud resources, and integrations.
- Data classification, tenants, storage regions, and retention requirements.
- Threat model, risk register, open findings, and active exceptions.
- API contracts, IAM policies, network policies, IaC, and runtime configurations.
- Unit, integration, security test, scan, and retest results.
- Runbooks, monitoring dashboards, alerts, backups, and rollback plans.

Clearly bound the release scope. If a service or asset sits outside the release yet may be affected, record it as a dependency and identify a confirming owner. Never review a release solely from source code when built artifacts and deployment configs may diverge from source.

## 3. Checklist Evaluation Principles

Every checklist item should receive one of the following statuses:

| Status | Meaning | Handling |
|---|---|---|
| PASS | Requirement met with appropriate evidence | Record evidence source, verifier, and timestamp |
| FAIL | Control missing or unresolved risk exists | Create finding with owner, priority, and due date |
| NOT APPLICABLE | Requirement does not apply to this scope | Record rationale and confirmer |
| NOT VERIFIED | Insufficient access or evidence to conclude | Do not treat as PASS; require follow-up verification |
| EXCEPTION | Active approved exception exists | Record risk owner, residual risk, compensating controls, and expiry |

Never mark items "done" based solely on plans. A configuration declared in IaC does not prove runtime correctness; a clean scan does not prove every access path was tested.

## 4. Checklist 1 — Assets, Scope, and Attack Surface

- [ ] Inventory lists services, APIs, domains, hostnames, IPs, cloud accounts, clusters, and related resources.
- [ ] Every asset carries an owner, environment, criticality, and lifecycle status.
- [ ] In-scope and out-of-scope items are defined, including shared and third-party assets.
- [ ] Public endpoints, listeners, ingresses, load balancers, and management paths are mapped.
- [ ] DNS, IPv4, IPv6, NAT, proxies, CDN origins, and secondary routes are reviewed.
- [ ] North-south, east-west, ingress, and egress flows have defined purposes and owners.
- [ ] Legacy endpoints, debug routes, test interfaces, and orphaned resources are addressed.
- [ ] Critical attack paths are identified alongside break points and corresponding controls.

**Suggested evidence:** asset inventory, architecture diagrams, API gateway routes, cloud resource exports, network flow logs, DNS records, and endpoint check results.

## 5. Checklist 2 — Identity and Access Control

- [ ] Authentication is enabled on protected endpoints and functions.
- [ ] Tokens/sessions validate signatures, issuers, audiences, expirations, and scopes per design.
- [ ] Authorization is enforced server-side by principal, resource, tenant, and action.
- [ ] Service accounts and workload identities hold least privilege.
- [ ] No wildcard permissions or broad administrative privileges exist beyond approved needs.
- [ ] Default accounts, unowned accounts, and unused credentials are removed or handled.
- [ ] MFA or strengthened authentication protects appropriate administrative actions.
- [ ] Issuance, rotation, revocation, and session/token invalidation workflows are tested.
- [ ] Employee, contractor, and vendor access is scoped by role and expiration.
- [ ] Break-glass access enforces conditions, audits, and post-use reviews.

**Suggested evidence:** IAM policies, role bindings, identity configs, access reviews, role/tenant test matrices, and audit logs.

## 6. Checklist 3 — APIs, Applications, and Input Handling

- [ ] API contracts match actual release routes and behavior.
- [ ] Request fields have clear origins; client-controlled fields are treated as untrusted.
- [ ] Validation checks types, lengths, formats, value ranges, and size limits.
- [ ] Privileged fields cannot be bound directly from request bodies.
- [ ] Injection is prevented via parameterized queries, context-appropriate encoding, and safe parsers.
- [ ] Object-level and function-level authorization are enforced.
- [ ] Uploads, downloads, URL fetching, redirects, and outbound requests have proper limits.
- [ ] Rate limits, timeouts, concurrency, and idempotency are configured as needed.
- [ ] Debug modes, stack traces, test endpoints, and internal info are not exposed.
- [ ] Response DTOs return only fields necessary for the principal and purpose.
- [ ] Error mapping leaks no secrets, SQL details, stack traces, or others' data.
- [ ] CORS, cookies, CSRF, caching, and security headers are reviewed.

**Suggested evidence:** OpenAPI/schemas, code reviews, API security tests, redacted response captures, error tests, and authorization test results.

## 7. Checklist 4 — Data and Privacy

- [ ] Data inventory classifies public, internal, confidential, and personal data.
- [ ] Data flows show sources, destinations, purposes, owners, and trust boundaries.
- [ ] Only data necessary for functionality is collected.
- [ ] Read/write/delete/export privileges are restricted by role and tenant.
- [ ] Encryption in transit and at rest is applied appropriately.
- [ ] Encryption keys have owners, access controls, rotation, and revocation procedures.
- [ ] Backups, snapshots, replicas, exports, and caches comply with data protection policies.
- [ ] Retention, deletion, legal holds, and contractual requirements are defined.
- [ ] Logs exclude passwords, tokens, private keys, and excessive sensitive data.
- [ ] Test data is synthetic or masked where appropriate.
- [ ] Cross-tenant isolation and response minimization are tested.

**Suggested evidence:** data classifications, flow diagrams, storage policies, KMS configs, retention policies, access tests, and log reviews.

## 8. Checklist 5 — Network, Cloud, and Configuration

- [ ] Network zones and trust boundaries reflect asset sensitivity.
- [ ] Ingress defaults to deny, opening only required sources and ports.
- [ ] Egress is restricted by service and purpose.
- [ ] Databases, caches, brokers, and control planes are not directly exposed to the Internet.
- [ ] Management plane is isolated and accessed via strongly authenticated channels.
- [ ] Security groups, firewalls, routes, peering, and network policies are reviewed.
- [ ] IPv4 and IPv6 maintain equivalent policies as required.
- [ ] Public storage, public IPs, and unnecessary endpoints are removed.
- [ ] Versioned security baselines are reconciled against effective configurations.
- [ ] Drift between IaC and runtime is detected with handling workflows.
- [ ] Metadata services, secret endpoints, and cloud control planes are protected.
- [ ] Console and management API access is audited.

**Suggested evidence:** IaC plans, cloud configuration snapshots, security group reviews, flow logs, policy evaluations, and drift reports.

## 9. Checklist 6 — Secrets, Dependencies, and Supply Chain

- [ ] Secrets reside in a secret manager or approved mechanism.
- [ ] Repositories, images, artifacts, logs, and client bundles contain no secrets.
- [ ] Build/deploy credentials are separated from runtime identities with least privilege.
- [ ] Dependencies use managed versions, trusted sources, and update workflows.
- [ ] SBOMs or component inventories are available per policy.
- [ ] Vulnerability scans and license reviews are completed per policy.
- [ ] Artifacts carry appropriate provenance, digests, and integrity controls.
- [ ] CI/CD pipelines are protected against unauthorized modification.
- [ ] Third-party integrations have owners, scopes, credentials, and review dates.
- [ ] Procedures exist to revoke vendor access and handle compromised dependencies.

**Suggested evidence:** secret scans, SBOMs, dependency scans, artifact attestations, pipeline permissions, and vendor access reviews.

## 10. Checklist 7 — Testing and Findings

- [ ] Test scope specifies assets, environments, tenants, methods, and out-of-scope boundaries.
- [ ] Key test cases cover authentication, authorization, validation, and data exposure.
- [ ] Negative tests confirm unauthorized requests are denied.
- [ ] Tests avoid unplanned side effects or unauthorized use of real data.
- [ ] Scans/tests enforce load limits, time windows, and stop conditions.
- [ ] Findings include evidence, severity, risk context, owners, and remediation plans.
- [ ] Severe findings are resolved or covered by valid risk acceptances.
- [ ] Retests confirm fixes work on actual deployed artifacts and instances.
- [ ] "Not verified" items and testing limitations are clearly documented.
- [ ] No findings exceed release policy thresholds without approved decisions.

**Suggested evidence:** test reports, scanner outputs, finding registers, pull requests, deployment records, and retest evidence.

## 11. Checklist 8 — Logging, Monitoring, and Incident Response

- [ ] Audit logs capture logins, permission changes, config changes, and sensitive actions.
- [ ] Logs include synchronized timestamps, asset identities, and correlation IDs.
- [ ] Alerts define owners, severity, escalation paths, and handling instructions.
- [ ] Telemetry covers edge, workloads, identities, data access, and cloud control planes.
- [ ] Missing agents, log forwarding drops, or lost audit sources are detected.
- [ ] Dashboards display health, error rates, latency, traffic, and key security signals.
- [ ] Runbooks detail verification, containment, contacts, and escalation.
- [ ] Procedures exist to disable exposed surfaces and revoke credentials.
- [ ] Incident evidence is preserved and log access is restricted.
- [ ] Drills or tabletop exercises have been run for relevant scenarios.

**Suggested evidence:** alert tests, dashboards, redacted log samples, incident runbooks, and drill results.

## 12. Checklist 9 — Availability, Backup, and Recovery

- [ ] Health checks, timeouts, retries, and circuit breakers match dependencies.
- [ ] Rate limiting and resource quotas mitigate resource exhaustion risks.
- [ ] Backups run with defined owners, retention, and encryption.
- [ ] Restore tests confirm data recovers within defined targets.
- [ ] RTO/RPO align with service criticality.
- [ ] Queues, dead-letter handling, and retries prevent unintended duplicate processing.
- [ ] Release rollback plan and trigger criteria exist.
- [ ] Recovery does not reintroduce weak configs or revoked secrets.
- [ ] Third-party dependencies and degraded operating modes are evaluated.

**Suggested evidence:** backup jobs, restore reports, resilience tests, RTO/RPO approvals, and rollback rehearsals.

## 13. Checklist 10 — Production Deployment and Changes

- [ ] Release artifacts are identified by version/digest and build source.
- [ ] Code, IaC, manifest, and configuration diffs are reviewed.
- [ ] Approvals adhering to separation of duties are recorded.
- [ ] Secrets and environment configs are injected from secure managed sources.
- [ ] Data migrations have plans, compatibility checks, and rollback/forward-fix paths.
- [ ] Canary, blue/green, or rollout strategies fit the risk level.
- [ ] Smoke tests and security verifications run post-deployment.
- [ ] On-call staff, dashboards, and communication channels are staffed during release windows.
- [ ] Emergency changes undergo post-deployment audits and reviews.
- [ ] Inventory, owners, runbooks, and threat models are updated post-change.

## 14. Classifying Findings and Go/No-Go Criteria

Not every `FAIL` carries equal severity. Classify by impact, exploitability, exposure, asset criticality, and compensating controls. A reference release rule:

| Outcome | Recommended Decision |
|---|---|
| Critical or actively exploited without effective containment | No-Go; remediate or isolate prior to release |
| High affecting critical assets or public access paths | No-Go unless authorized exception with verified compensating controls exists |
| Medium with bounded scope | May release if owner, deadline, and mitigation are recorded per policy |
| Low/informational | Log to backlog with owner; track on schedule |
| Not verified on critical controls | No-Go until evidence or approved risk assessment is supplied |
| Approved exception | Accepted strictly within approved scope, conditions, and expiration |

Thresholds must follow organizational release policies. Never use total `PASS` counts to mask a single severe flaw. One finding can suffice for No-Go if it opens paths to sensitive data or privileged access.

## 15. Review and Sign-Off Workflow

```mermaid
flowchart TD
    A[Prepare release scope and evidence] --> B[Review domain checklists]
    B --> C[Classify PASS / FAIL / NOT VERIFIED / EXCEPTION]
    C --> D{Blockers above threshold?}
    D -->|Yes| E[No-Go, assign owners and remediation]
    E --> F[Retest and update evidence]
    F --> B
    D -->|No| G[Risk owner and release approver review]
    G --> H{Go approved?}
    H -->|No| E
    H -->|Yes| I[Deploy with monitoring]
    I --> J[Post-deploy verification]
    J --> K[Close review and archive records]
```

Typical roles include:

- **Service owner:** confirms service purpose, scope, dependencies, and readiness.
- **Engineering/platform:** provides configs, test evidence, and remediates findings.
- **Security:** assesses controls, threats, residual risks, and exceptions.
- **SRE/operations:** confirms monitoring, availability, rollback, and on-call readiness.
- **Data/privacy/compliance:** confirms data handling, retention, and regulatory/contractual duties.
- **Risk owner/release approver:** decides risk acceptance and Go/No-Go per authority.

Sign-off must capture release ID, scope, checklist version, open findings, exceptions, approvers, and timestamps. Implementers should not self-approve every risk introduced by their own changes.

## 16. Practical Example: Pre-Production Review for a SaaS API

A team prepares to release a profile management API for a multi-tenant SaaS platform. The API uses a public gateway, profile service, shared database, object storage, and notification webhooks.

**Scope:** release `profile-api-v3`, designated production region, two new endpoints, schema migration, and webhook integration. Test tenants are used in staging; production smoke tests use only approved accounts and data.

**Review findings:** the service account holds read rights across the entire bucket; response DTOs expose `internalNotes`; webhook retries can dispatch duplicate notifications; IAM change alerts lack an on-call owner.

**Remediation:** scope bucket access by prefix and workload identity, strip `internalNotes` from public responses, add webhook idempotency keys, configure alert routing, and retest. Reviewers require evidence from effective policies, redacted response captures, retry tests, and alert tests.

**Decision:** mark `PASS` only after retests prove changes on the deployed artifact and environment. If IAM alerts still lack recipients or bucket permissions remain broad, evaluate against release policy and potentially hold at No-Go.

Example review record:

```yaml
release: profile-api-v3
environment: production
review_status: pending_signoff
checks:
  asset_scope: PASS
  authentication_authorization: PASS
  response_data_minimization: PASS
  storage_least_privilege: PASS
  webhook_idempotency: PASS
  iam_change_alerting: NOT_VERIFIED
open_findings:
  - id: SEC-241
    priority: high
    owner: platform-operations
    action: confirm-alert-routing-and-oncall
decision: NO_GO_PENDING_VERIFICATION
```

This is an illustrative example. Statuses must reflect real evidence and release policy thresholds—never copy `PASS` statuses from templates.

## 17. Post-Release Actions

Production review does not end at deployment. After release:

1. Run smoke tests and verify endpoints, authorization, responses, and data flows.
2. Monitor error rates, latency, traffic, alerts, and audit events during hypercare.
3. Confirm no unplanned public exposures, privileges, or resources appeared.
4. Verify migrations, backups, queues, and webhooks function properly.
5. Track open findings, exceptions, and remediation deadlines.
6. Update inventory, threat models, runbooks, owners, and the evidence repository.
7. Feed post-release incidents or discrepancies back to improve checklists.

## 18. Comprehensive Pre-Production Checklist

- [ ] Scope, release, artifact, and owners defined.
- [ ] Inventory and attack surface updated.
- [ ] Identities, authentication, authorization, and secrets reviewed.
- [ ] APIs, input validation, responses, and error handling tested.
- [ ] Data flows, privacy, encryption, retention, and backups reviewed.
- [ ] Network, cloud, baseline configs, and drift checked.
- [ ] Dependencies, SBOMs, pipelines, and third-party integrations reviewed.
- [ ] Security tests and retests have clear evidence, owners, and results.
- [ ] Logging, alerts, incident response, and on-call readiness confirmed.
- [ ] Availability, restores, rollbacks, and recovery verified.
- [ ] Findings and exceptions fall within policy thresholds with proper approvals.
- [ ] Go/No-Go, sign-off, and post-deploy verification recorded.

## Conclusion

A pre-production review checklist connects security controls to verifiable evidence and release accountability. Effective reviews span assets, identities, APIs, data, networks, cloud, dependencies, testing, monitoring, and recovery; clearly separating `PASS`, `FAIL`, `NOT VERIFIED`, and `EXCEPTION`. Go/No-Go decisions must rest on residual risk and formal approval authority, followed by continued verification post-deployment.
