# Canary, Rollback, and Policy Migration

API security changes often carry a broader blast radius than typical application deployments. A new policy may allow or deny access differently than before; a JWT claim change may prevent older services from validating tokens; a gateway config change may accidentally block legitimate traffic or expose a sensitive route. If rolled out everywhere at once, a mistake can impact every tenant and every client simultaneously.

Canary deployment rolls changes out to a small slice of traffic or subset of tenants before expanding. Rollback returns the system to a safe operating state when an incident occurs. Policy migration transitions gradually from an old permission/config model to a new one while preserving consistency across gateways, services, workers, and data. All three techniques must be designed together: incremental rollout, measuring the right security signals, and providing a fallback path that does not resurrect revoked permissions.

In API Security, the objective is not merely uptime. Rollouts must ensure authentication, function authorization, object authorization, tenant isolation, token revocation, and auditing remain effective across every running version.

## 1. What Is Canary Deployment?

Canarying rolls out a new version or policy to a narrow scope first, observes the outcome, and expands progressively in stages. A canary scope can be defined by:

- Traffic percentage, such as 1%, 5%, 10%, then increasing gradually.
- An agreed-upon group of pilot tenants.
- A specific group of clients/API keys or service identities.
- A single region/cluster/availability zone.
- A lower-risk group of endpoints or operations.
- A specific policy slice, such as changing read permissions before write permissions.

Canarying differs from all-at-once deployment in that initial blast radius is bounded and explicit criteria govern whether to advance, pause, or roll back. Still, canarying does not automatically guarantee safety: if the canary cohort includes the largest tenant or the most sensitive endpoint, risk remains high. Select a cohort matched to verification goals and capable of isolation.

## 2. Why Do API Security Changes Need Phased Rollouts?

A security change can introduce several classes of failure:

| Change | Rollout risk |
|---|---|
| Adding a required scope to an endpoint | Older clients receive `403` even though prior workflows were valid |
| Changing `tenant_id` or audience claim | Already-issued tokens are rejected by new services |
| Migrating from roles to permissions/ABAC | Mapping errors over-grant permissions or falsely deny access |
| Adding object-level authorization | Queries missing grant relationships falsely block legitimately shared users |
| Updating gateway routes/auth policies | Gateway and backend fall out of sync |
| Revoking API keys or OAuth grants | Active integrations break abruptly |
| Changing cache keys or policy caches | Stale permissions linger in cache or cache misses spike load |
| Changing webhook signatures/key versions | Valid events are rejected or old keys remain accepted too long |
| Adjusting rate limits/cost budgets | Tenants or operations are throttled unexpectedly |

In multi-tenant systems, authorization bugs can leak cross-tenant data or disrupt customer subsets. Controlled rollouts surface discrepancies between intended policies and actual decisions early.

## 3. Distinguishing Application Rollouts from Policy Rollouts

These two change types interact but require separate observation:

- **Application rollout:** changing binaries/containers, routes, schemas, queries, or business logic.
- **Policy rollout:** changing rules, role/permission mappings, tenant conditions, token claim requirements, gateway policies, or authorization data.

One release may modify both, but separate them into compatible steps whenever possible so failure causes stay clear. For example, deploy services capable of reading both old and new claims first; next switch the issuer to emit the new claims; finally drop support for old claims.

Never leave a new policy active only at the gateway while services still enforce the old policy, or vice versa. Define the authoritative decision point for each control and how layers synchronize versions.

## 4. Preparing Before a Canary

Before deploying, produce a reviewable release record:

| Item | Details to define |
|---|---|
| Change ID/version | Release ID, application version, and policy bundle version |
| Security intent | Which permissions are added, removed, or changed; which endpoints/objects are affected |
| Affected callers | Browsers, mobile apps, partners, service accounts, workers, or webhooks |
| Tenant cohort | Internal/test/early-adopter tenants and selection rationale |
| Expected decisions | Representative allow/deny cases before and after the change |
| Compatibility | Whether tokens, clients, database schemas, caches, and message versions are compatible |
| Metrics | Authentication failures, authorization allow/deny counts, latency, errors, tenant impact |
| Stop conditions | Thresholds triggering automatic halt or rollback |
| Rollback plan | Target fallback code/config version and safety constraints |
| Owner/approver | Accountable technical, security, and operational owners |

Explicitly flag sensitive permissions: admin, export, refund, role management, tenant configuration, secret access, and personal data. Changes touching these require smaller cohorts, manual verification, and appropriate approvals.

## 5. Selecting a Controlled Canary Cohort

Do not select a cohort merely by taking a random traffic percentage when requests belong to diverse tenants with different risk profiles. Consider:

- Pilot tenants using synthetic data or consenting to participate.
- Traffic volume and patterns representative of production use cases.
- Excluding high-sensitivity or strict-compliance tenants from early canaries unless approved.
- Determining cohort membership via verified identity/tenant context, never client-supplied headers.
- Preventing one tenant from opting into or forcing another tenant's canary via `X-Canary: true`.
- Excluding irreversible operations during initial stages where appropriate.

Tenant-based canaries fit policy and data migrations well because permissions typically bind to tenants. Traffic-percentage canaries fit performance or binary stability checks. Both can be combined, provided a single request is never evaluated under two conflicting policies within one transaction.

## 6. Phased Progressive Delivery

Illustrative rollout schedule:

| Stage | Illustrative scope | Advancement criteria |
|---|---:|---|
| Internal validation | Test tenants and synthetic traffic | Security regression, contract, and smoke tests pass |
| Canary 1 | 1% or a small tenant group | Zero critical security regressions; metrics within thresholds |
| Canary 2 | 5% | Zero cross-tenant access; allow/deny deltas explained |
| Canary 3 | 10–25% | Latency, errors, quotas, and auditing remain stable |
| Expansion | 50% | Major cohorts and client types verified |
| General availability | 100% | Owner sign-off; alerts and rollback path verified active |

Percentages are illustrative only. Sensitive permission changes may need rollout via a tenant allowlist instead of traffic percentages. Non-permission parser changes may use request percentages. Never advance solely because a timer elapsed; evaluate actual signals and inspect live data.

Hold each stage long enough to observe representative traffic. If an API is called only on a daily batch or month-end schedule, a few minutes of canarying proves nothing about compatibility.

## 7. Measuring Both Availability and Security Correctness

API security canaries must track two signal categories.

### Reliability and performance

- Request rates, success/error rates, and status codes.
- p50/p95/p99 latency.
- Timeouts, retries, circuit breakers, and queue depth.
- CPU, memory, thread/connection pools, and database query latency.
- Gateway/backend `5xx` responses and dependency failures.

### Security decisions and data boundaries

- Authentication successes/failures by issuer/client type.
- Authorization allows/denies by policy version, action, and endpoint.
- Decision deltas between old and new policies.
- Cross-tenant/object authorization denials and canary probes.
- Token revocation propagation lag.
- Requests hitting deprecated or unpublished routes.
- Usage counts of legacy credentials or old claim versions.
- Rate-limit rejections and costs by tenant/operation.
- Missing, delayed, or failed audit events.

Never include bearer tokens, emails, raw object IDs, or personal data in metric labels. Use route templates, policy versions, action classes, and controlled tenant references. For detailed investigation, rely on access-controlled audit logs with appropriate retention.

## 8. Shadow Evaluation Before Switching Policies

When altering authorization policies, run the new policy in *shadow* mode before using it for live enforcement:

1. The old policy remains authoritative for the request.
2. The service additionally evaluates the new policy against the same trusted context.
3. Log old/new outcomes and divergence reasons safely.
4. Never allow shadow results to trigger side effects or alter responses.
5. Triage differences: permissions intentionally revoked, valid new permissions, missing mappings, unmigrated ACL data, or policy bugs.
6. Fix policies/data and retest before switching to enforcement.

Example:

| Caller/action/object | Old policy | New policy | Action required |
|---|---|---|---|
| Alice reads her own invoice | Allow | Allow | No divergence |
| Alice reads shared invoice | Allow | Deny | Check grant/relationship migration |
| Bob reads another tenant's invoice | Allow | Deny | Likely an existing vulnerability; do not keep Allow just to reduce errors |
| Finance user exports report | Allow | Allow | Verify new scopes and quotas |
| Regular user refunds payment | Deny | Allow | Halt rollout, fix permission mapping |

Shadow mode must never log payloads or credentials. Log only policy ID/version, action, decision, reason code, and safe references.

Never use shadow results to "auto-learn" and grant permissions automatically. Divergences must undergo owner/security review to establish intended behavior.

## 9. Policy Migration: From Roles to Permissions or ABAC

A common migration transitions from coarse-grained roles to fine-grained permissions or attribute/relationship-based policies. Previously:

```text
ROLE_FINANCE -> read, export, and refund any invoice
```

Post-migration:

```text
invoices:read    -> read invoices within permitted tenants
invoices:export  -> export permitted invoice sets
payments:refund  -> refund when object and business state permit
```

Never swap old roles for new permissions in a single deploy if membership data, client tokens, and service policies are not yet ready. Transitions require a reviewed mapping:

| Old role | New permissions | Additional conditions |
|---|---|---|
| `FINANCE_VIEWER` | `invoices:read` | Tenant membership and object grants |
| `FINANCE_ANALYST` | `invoices:read`, `reports:read` | Data within permitted tenant only |
| `FINANCE_EXPORTER` | `invoices:read`, `invoices:export` | Export quotas and field masking |
| `PAYMENT_OPERATOR` | `payments:read`, `payments:refund` | Approvals, amount limits, and payment state |
| `TENANT_ADMIN` | `tenant:manage`, `members:manage` | Current tenant only; never auto-grant platform admin |

This table is illustrative. Roles rarely map one-to-one onto permissions because new policies often introduce object/tenant/business conditions. Never translate a role into a broad permission list while dropping those conditions.

## 10. Expand–Migrate–Contract

The expand–migrate–contract pattern maintains code and data compatibility during transitions.

**Expand:** deploy code capable of reading both old and new structures; add new schemas/columns/permission registries without deleting old data. Verify all services and workers handle both formats.

**Migrate:** backfill permissions, memberships, relationships, or claim mappings in retryable batches. Compare record counts, checksums/aggregates, and policy decisions. Quarantine failed records instead of defaulting to granting access.

**Enforce:** switch a cohort to the new policy; monitor allow/deny deltas and security metrics. Expand once owners confirm behavior.

**Contract:** once no clients/services consume the legacy structure, stop issuing old claims/roles, remove compatibility code, and clean up old schemas/permissions per retention rules.

Never drop legacy columns or roles immediately after deploying new code. Old instances, old workers, queued messages, or unexpired tokens may still exist.

## 11. Dual-Read and Dual-Write Require Consistent Rules

During migration, applications may read both old roles and new permissions. How results are combined must be explicitly defined.

For authorization, safe rules generally require:

- The new policy may narrow permissions immediately once confirmed as a security requirement.
- Never `OR` old and new policies if the old policy could grant access revoked by the new policy.
- If temporary compatibility is needed, retain legacy permissions only for approved cohorts and actions with deadlines and audits.
- Never fall back to allowing via the old policy when reading the new policy errors out.
- When policy sources are unavailable or data is indeterminate, sensitive operations must fail closed.

Dual-write helps keep roles and permissions synchronized during migration, but requires transactions/outbox patterns, idempotency, and reconciliation. If two stores cannot commit atomically, define the authoritative source and divergence detection. Never treat two stores simultaneously as final authority without explicit precedence.

## 12. JWT Claims and Token Compatibility

Claim changes are easily overlooked in policy migrations. Suppose an issuer changes from:

```json
{
  "sub": "user-123",
  "roles": ["FINANCE_VIEWER"],
  "tenant": "tenant-A"
}
```

to:

```json
{
  "sub": "user-123",
  "permissions": ["invoices:read"],
  "tenant_id": "tenant-A",
  "policy_version": "2026-11"
}
```

New services may not understand old tokens; old services may ignore new claims. You must:

- Identify which issuers, audiences, and resource servers consume the claims.
- Deploy consumers supporting the new claims before the issuer begins emitting them.
- During transition, define exactly how legacy tokens are handled and which cohorts may still use them.
- Never infer broad permissions when a claim is missing.
- Set a short sunset deadline for compatibility and track metrics by token version.
- Revoke access/refresh tokens when the change stems from a compromise or requires immediate permission removal.
- Never treat JWT claims as always-fresh authorization state; memberships/ACLs can change before a token expires.

If rapid permission revocation is required, use introspection/revocation state, short-lived tokens, or current entitlement lookups at the service depending on risk. Stateless JWTs remain valid until `exp` unless proper revocation/denylist controls exist.

## 13. Synchronizing Policies Across Gateway, Services, and Workers

A policy may be enforced across multiple layers. Define versions and authoritative sources:

| Component | Responsibility during migration |
|---|---|
| Identity provider | Emit versioned claims/scopes; manage signing keys and token lifetimes |
| API Gateway | Coarse route/scope checks, rate limits, and identity propagation |
| Domain service | Final function/object/tenant authorization |
| Policy store/engine | Distribute policy versions, caching, and invalidation |
| Database | Store entitlements/relationships with compatible schemas and constraints |
| Queue/worker | Parse versioned jobs/events, verify workload identity and tenant/object scope |
| Admin portal | Manage grants/roles under the same policy contract with auditing |
| Observability | Record decision versions and detect policy drift |

Never deploy new gateway policies before backends can process the corresponding requests. Never make the gateway the sole enforcer of object permissions. For async jobs, passing the gateway does not confer permanent authorization; workers must re-verify against current execution-time policies or defined authorization snapshots.

## 14. Rollback Must Never Restore Revoked Permissions

Rolling back code or configuration can accidentally revert the system to an older, overly permissive policy. This is critical in API Security.

For example, a new policy discovers a user should no longer hold `payments:refund` and revokes the grant. If rolling back restores an earlier database/policy snapshot wholesale, the refund permission could come back to life.

Design rollbacks around these principles:

- Rolling back a binary does not mean rolling back all security data.
- Never restore revoked grants/revocations merely for compatibility with old code.
- Revocations/tombstones must have durable semantics and take precedence over legacy grants.
- If old code cannot parse the new policy, use a safe compatibility adapter or roll forward; never widen access just to preserve uptime.
- Keep schemas backward-compatible with the previous version throughout the rollback window.
- Verify that revoked tokens/keys remain rejected after rollback.
- If a policy bundle must be rolled back, use only a reviewed version proven not to resurrect prohibited permissions.

One precedence rule can be expressed as:

```text
DENY if a valid revocation/tombstone exists
ELSE evaluate active grants and policies
If policy/identity is indeterminate -> DENY sensitive operations
```

Actual precedence rules depend on the policy model, but revocations must never be overridden by stale grants or caches.

## 15. Application and Policy Rollbacks by Incident Type

| Incident | Appropriate action |
|---|---|
| Latency/`5xx` spike from new binary | Halt rollout; roll back binary if schema and policies remain compatible |
| Unexpected spike in authorization denials | Pause expansion; analyze policy/data mismatch; roll back policy only if old version grants no dangerous permissions |
| Signs of cross-tenant allow | Halt rollout/disable route or action; prioritize containment and policy fix; do not wait for next canary |
| Incompatible new token claims | Pause issuer migration; maintain consumer compatibility; rotate/reissue tokens per plan |
| Slow revocation propagation | Halt rollout; inspect caches, introspection, and workers; never re-enable old grants |
| Gateway/service policy version skew | Pause expansion; synchronize versions or block exposed routes |
| Lost audit events | Halt sensitive changes if traceability is lost; restore durable audit pipeline |
| Partial database migration failure | Pause batches; use checkpoints/reconciliation; never roll back committed revocation data |
| Legacy clients getting `403` | Confirm whether permission was revoked or mapping is missing; never widen permissions blindly to silence errors |

In severe security incidents, prioritize containment and evidence preservation. Rollback is not always the first move; sometimes you must disable an operation, revoke credentials, or block a specific tenant/object while keeping safe functionality online.

## 16. Feature Flags and Kill Switches for Policies

Feature flags control rollouts, yet they also belong to the security control plane. Design them so that:

- Flags reside in a trusted admin system with authentication and auditing.
- Only authorized ops/security roles can modify them.
- Flags bind to specific tenants/operations/cohorts with expirations and owners.
- Default values when flags cannot be read are safe.
- Clients can never pass headers/query parameters to toggle policies or bypass authorization.
- Flag changes record version, actor, timestamp, and reason.
- Alerts fire when sensitive flags change or exceed their expiration.

Kill switches should disable specific risky functions—such as export or refund—while preserving safe reads/health checks if appropriate. Never create a kill switch that "disables all authorization" to recover a service. If the policy engine fails, default decisions for sensitive operations must fail closed.

## 17. Caching, Propagation, and Consistency

Policies may be cached in gateways, services, authorization engines, or workers. When permissions change, stale caches can keep allowing requests after grants have been revoked.

Define:

- Cache keys including principal, tenant, action, object, and policy version.
- Maximum TTL for permission data and target propagation SLA.
- Invalidation triggers when roles, memberships, grants, or tenant state change.
- Handling for dropped or out-of-order invalidation events.
- Whether workers cache permissions longer than synchronous requests.
- How stale token claims may be and when introspection/re-checks are mandatory.

For high-risk operations, do not rely solely on long-lived permission caches. Require live entitlement or revocation checks prior to side effects. When cache/invalidation services are unavailable, decide by risk: public data may have a safe fallback; refunds, admin actions, sensitive data exports, and tenant changes must fail closed.

## 18. Database Migrations for Authorization Data

Entitlement schema changes must avoid dropping or inadvertently widening permissions:

1. Add new tables/columns while keeping old code operational.
2. Backfill in small, checkpointed, idempotent batches.
3. Track source record counts, target record counts, errors, and ambiguous mappings.
4. Reconcile grants/revocations by tenant and subject.
5. Never auto-map incomplete records to admin roles or broad permissions.
6. Run shadow policies against migrated data.
7. Canary enforcement and monitor decision deltas.
8. Switch authoritative source once confirmed.
9. Contract legacy schema only after the rollback window closes and no legacy consumers remain.

If migrations can be re-run, operations must be idempotent. If a batch fails, resume from the checkpoint without creating duplicate grants. For revocations, retain tombstones or audit records long enough that legacy grants cannot be resurrected by re-imports/restores.

## 19. Canary and Policy Migration Across API Versions

When migrating from API v1 to v2, both versions may coexist. Never assume v2 is automatically safer or that v1 is no longer called.

- Each version has an owner, support window, and policy contract.
- Authentication/audiences must scope to exact resources and versions when needed.
- Function/object authorization must be equivalent or intentionally updated.
- Never allow v1 broader permissions than v2 merely because legacy clients omit new claims.
- v1 routes need traffic metrics, client identities, and deprecation dates.
- Canary v2 with selected clients/tenants; compare business and policy outcomes.
- When sunsetting v1, check gateways, direct backends, aliases, and async integrations.

If v1 has a critical vulnerability, it may need immediate blocking rather than maintaining compatibility. Decisions must weigh exposure against emergency client migration plans.

## 20. Automated Stops and Manual Approvals

Canaries can auto-halt when metrics breach thresholds, yet policy changes should not auto-roll back blindly without evaluating security consequences.

Example stop conditions:

- A single confirmed out-of-policy cross-tenant authorization allow.
- Security regression tests begin failing.
- `5xx`/timeout rates breach SLO over an adequate sample window.
- Authorization denials spike unexpectedly outside the target cohort.
- Revocation propagation exceeds SLA.
- Policy versions diverge between gateway and service.
- Audit pipeline drops events or fails to record critical decisions.

For security-critical events, automatically halting rollout or disabling the operation may be appropriate. Policy rollbacks require review to confirm no revoked permissions are re-granted. Require manual approval before expanding admin, refund, secret access, or cross-tenant capabilities.

## 21. Example Release Manifest

An illustrative manifest specifying cohort, policy version, and stop criteria:

```yaml
release:
  id: api-authz-2026-11
  applicationVersion: 4.8.0
  policyVersion: authz-v3
  mode: canary
  cohort:
    type: tenant-allowlist
    tenants:
      - tenant-security-test
      - tenant-internal-qa
  stages:
    - name: canary
      duration: 30m
      maxErrorRate: 0.01
      maxP95LatencyMs: 500
    - name: expansion
      duration: 2h
      approvalRequired: true
  stopConditions:
    crossTenantAllow: 0
    revocationLagSeconds: 60
    auditDeliveryFailures: 0
  rollback:
    applicationVersion: 4.7.3
    policyRollbackRequiresReview: true
    preserveRevocations: true
```

This is an illustrative structure, not a standard Kubernetes or specific delivery tool schema. Fields must be validated and enforced by the pipeline/control plane. Tenant lists must come from approved config, never directly from client requests. Never store tokens, secrets, or personal data in manifests.

## 22. Testing Before and During Rollout

An API security release requires multi-layered verification:

| Stage | Required tests |
|---|---|
| Unit/policy tests | Allow/deny matrix, role-to-permission mappings, tenant/object conditions |
| Contract tests | JWT claims, audiences, scopes, API versions, and error contracts |
| Integration tests | Gateway + service + database + policy engine |
| Cross-tenant tests | Principal A cannot read/write tenant B objects |
| Revocation tests | Revoked grants/tokens/API keys are rejected across caches and workers |
| Compatibility tests | Old/new instances and message/token versions coexist during expand phase |
| Shadow comparison | Old/new policy decision deltas explained |
| Canary tests | Metrics, stop conditions, audits, and rollback paths actually function |
| Recovery tests | Binary rollback does not resurrect legacy grants/revocations |
| Post-deploy verification | Gateway, service, worker, and policy versions synchronized |

Test both allows and denies. A policy migration tested only with "valid users still have access" will miss over-privilege bugs. Include negative tests for same-tenant different-owner users, cross-tenant users, revoked legacy roles, stale tokens, wrong-audience service accounts, and jobs executing after permissions change.

## 23. Operational Checklist

- [ ] Release has a change ID, owner, policy version, security intent, and affected endpoints.
- [ ] Canary cohort is chosen from trusted identities/tenants with bounded scope.
- [ ] Baseline, success criteria, stop conditions, and observation windows match traffic patterns.
- [ ] Availability/performance is monitored alongside authorization decisions and tenant isolation.
- [ ] Shadow evaluation precedes policy migration where suitable; shadow causes no side effects.
- [ ] Role/permission mappings are reviewed; missing data never maps to broad permissions.
- [ ] Expand–migrate–contract maintains code/schema/token compatibility across the rollback window.
- [ ] Dual-read/write has clear authoritative sources, precedence, and reconciliation.
- [ ] JWT claim migrations deploy consumers before issuers with explicit compatibility sunset dates.
- [ ] Gateways, services, workers, and policy stores use defined policy versions.
- [ ] Revocations/tombstones cannot be overwritten by legacy grants, caches, or rollback snapshots.
- [ ] Feature flags/kill switches enforce access control, auditing, expirations, and safe defaults.
- [ ] Policy caches enforce TTLs/invalidation and re-check current permissions for sensitive actions.
- [ ] Binary rollbacks are decoupled from security data rollbacks; revoked access never re-opens.
- [ ] Tests cover cross-tenant access, negative authorization, token/key revocation, and rollbacks.
- [ ] Post-deploy verification confirms routes, claims, policies, audits, and telemetry are synchronized.

## Conclusion

Canarying limits blast radius when deploying new code or policies; shadow evaluation exposes authorization differences before enforcement; expand–migrate–contract preserves compatibility across data and claim transitions; rollback restores operations without resurrecting revoked permissions. For API security, monitor both performance and allow/deny decisions, tenant isolation, revocation, and auditing. Every expansion step must rest on concrete evidence and predefined criteria. When policy versions, identity contexts, caches, and workers are managed consistently, systems can evolve security controls incrementally while preserving access boundaries.
