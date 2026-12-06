# Managing Exception Permissions and Version Lifetimes

**Chapter: Ring Deployment**

This lesson belongs to `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Ring Deployment partitions users, tenants, devices, regions, or workloads into release rings. A new version enters a small ring first, is observed, and only then expands to larger rings. This limits impact scope and detects defects before a release reaches the entire system.

In practice, exceptions are sometimes needed: a tenant must receive an emergency fix ahead of the general schedule, a device cannot upgrade yet, a region requires deferral, or a user group needs to remain on an older version during a transition period. Unbounded exceptions without owners undermine the purpose of deployment rings. Leaving old versions alive too long also inflates support costs, security attack surface, and test matrix combinations.

This lesson explains how to grant controlled exception permissions, enforce automatic expiration, manage version lifecycles, and retire support in a verifiable manner.

## 1. Ring Deployment and Why Exceptions Arise

Ring Deployment rolls out the same release to groups with progressively broader exposure. Names and ring counts vary by organization, but a typical model is:

| Ring | Recipient Group | Purpose |
|---|---|---|
| Ring 0 – Internal | Employees, QA teams, or internal environments | Verify smoke tests, integrations, and basic behavior |
| Ring 1 – Pilot | Selected tenants, devices, or users | Validate under near-real-world usage conditions |
| Ring 2 – Early adoption | Larger group representing diverse traffic types | Assess scalability, stability, and per-cohort differences |
| Ring 3 – General availability | Full eligible scope | Complete broad release |

Rings can be defined by user cohort, tenant, region, device model, cluster, or traffic percentage. Every ring must have clear entry criteria, exit criteria, blast radius limits, and an owner.

Exceptions typically arise when general policy cannot address a specific situation:

- A customer needs an urgent security patch before the next deployment ring.
- A tenant must defer because of an active batch run or critical business event.
- A device or client version does not yet meet upgrade prerequisites.
- A region has distinct dependencies or regulatory requirements.
- A test group must stay on the old version for comparison.
- A severe bug requires pausing or removing a cohort from the release.

An exception is a scoped, time-bound decision. It must specify who can create it, who approves it, which target is affected, which conditions are bypassed, and when the permission expires.

## 2. Classifying Exceptions Before Granting Permissions

Do not use a single blanket override permission for every scenario. Classifying exceptions helps select the right approver and controls.

| Exception Type | Example | Required Controls |
|---|---|---|
| Accelerate | Move a tenant onto a patch ahead of the current ring | Compatibility check, tenant owner, expiration, and rollback plan |
| Defer | Delay upgrading a region or tenant | Reason, expiration date, retained version, and resumption plan |
| Pin version | Hold a workload at a specific version | Support time limit, security review, and unpin date |
| Exclude | Temporarily exclude a cohort from a release | Exclusion criteria, scope, coverage impact, and review date |
| Emergency override | Bypass a gate during a critical incident | Authorized role, reason, compensating guardrails, and post-incident review |
| Compatibility exception | Allow an old version to talk to a new API/schema during transition | Contract tests, time limit, and deprecation plan |

Distinguish exceptions that **alter release delivery order** from exceptions that **bypass safety checks**. Moving a tenant into an earlier ring does not mean skipping health checks, migration checks, or security scans. If a gate must be bypassed, specify the exact gate and accepted compensating evidence.

Never grant exceptions to route around a widespread defect. When guardrails fail, the proper response is usually halting or rolling back the release per runbook, not forcing more cohorts forward via overrides.

## 3. Principles for Granting Exception Permissions

Every exception should satisfy these principles:

1. **Least privilege:** grant only the specific action needed, not system-wide rollout admin rights when only one tenant's ring needs changing.
2. **Narrow scope:** restrict to a specific release, tenant, region, device cohort, or workload.
3. **Time-bound:** include start and expiration timestamps; an exception without an expiry must be treated as invalid.
4. **Explicit approval:** identify the requester, approver, and authorized approval role.
5. **Reason and evidence:** document rationale, linked ticket/incident, and supporting evidence.
6. **Guardrails:** specify mandatory checks that still apply, such as health, security, data compatibility, or capacity.
7. **Auditable:** log who created, modified, approved, applied, and revoked it.
8. **Reversible:** provide a path to remove the exception and return the target to standard ring policy.
9. **Owner:** assign an individual or team accountable for closing the exception before expiry.

An exception must modify only the approved slice of policy. An exception letting Tenant A receive a release early must never automatically apply to Tenant B or subsequent releases.

## 4. Exception Request and Approval Workflow

An operational workflow can include these steps:

~~~mermaid
flowchart TD
    A["Exception request"] --> B["Specify type, scope, and reason"]
    B --> C["Assess risk and compatibility"]
    C --> D{"Sufficient evidence and proper authority?"}
    D -->|No| E["Reject or request more info"]
    D -->|Yes| F["Approve with expiry and guardrails"]
    F --> G["Write policy and audit event"]
    G --> H["Apply exception"]
    H --> I["Monitor and remind before expiry"]
    I --> J{"Expired or exit condition met?"}
    J -->|No| I
    J -->|Yes| K["Revoke or renew with approval"]
    K --> L["Verify return to standard ring policy"]
~~~

Minimum fields in a request:

| Field | Example Content |
|---|---|
| Exception ID | Unique identifier for the exception |
| Release ID | Release to which the exception applies |
| Exception type | Accelerate, defer, pin, exclude, or emergency |
| Target scope | Tenant, region, device cohort, or workload |
| Requested action | Change ring, hold version, or bypass a specific gate |
| Reason | Business or technical justification |
| Risk assessment | Impact, blast radius, and dependencies |
| Required guards | Health, security, migration, capacity, or smoke tests |
| Owner | Accountable person/team |
| Approver | Authorized approver |
| Starts at / expires at | Start and end timestamps in UTC |
| Exit plan | Conditions and method to remove the exception |
| Evidence | Ticket, incident, test results, or release record |

If an exception lacks an owner or exit plan, do not auto-apply it. Require additional details or reject per policy.

## 5. Example Time-Bound Exception Record

The example below illustrates a policy record. It is not a standard Kubernetes schema; the release management system must define and validate its own schema.

~~~yaml
apiVersion: delivery.example.io/v1
kind: ReleaseException
metadata:
  name: tenant-a-accelerate-2026-042
spec:
  releaseID: release-2026-042
  type: Accelerate
  target:
    tenant: tenant-a
    region: ap-southeast-1
  requestedRing: ring-2
  reason: "Tenant requires compatibility patch ahead of general rollout"
  owner: team-customer-platform
  approver: release-manager
  startsAt: "2026-11-30T08:00:00Z"
  expiresAt: "2026-12-02T08:00:00Z"
  requiredGuards:
    - security-scan-passed
    - migration-compatible
    - smoke-test-passed
  exit:
    action: return-to-standard-ring-policy
    owner: team-customer-platform
status:
  phase: Approved
  appliedAt: "2026-11-30T08:05:00Z"
~~~

Key fields:

- `releaseID` scopes the exception to one release.
- `target` bounds affected entities.
- `startsAt` and `expiresAt` define the validity window.
- `requiredGuards` preserve mandatory safety checks.
- `owner` and `approver` separate operational and approval accountability.
- `exit.action` states how to return the target to standard policy.

Never trust tenant or region names in access requests without backend authentication and scope checks. Clients must never be able to submit an Exception ID and automatically gain bypass privileges.

## 6. Exception TTL and Safe Expiration

TTL (Time To Live) is the duration an exception is allowed to remain active. Expiration timestamps should be stored in UTC to avoid timezone discrepancies.

Distinguish:

- **Expiry time:** timestamp when exception privileges end.
- **Maximum duration:** longest lifespan permitted for that exception category.
- **Review date:** checkpoint prior to expiry requiring re-evaluation.
- **Renewal:** extending via fresh approval, never automatic indefinite extension.

Examples:

| Exception Type | Reference TTL | Conditions |
|---|---|---|
| Accelerate for one release | Hours to a few days | Applies only to approved release and cohort |
| Defer due to business event | Until event ends, with a hard deadline | Must include rollout resumption date |
| Pin version for compatibility | Aligned with approved migration window | Must include end-of-support date and upgrade plan |
| Emergency override | As short as possible, typically incident window | Post-incident review and immediate revocation once contained |
| Exclude for investigation | Until root cause found or preset deadline | Prevent cohort from being forgotten in rollout |

Durations in the table are policy design suggestions; organizations must set concrete limits matching their risk levels and approval workflows.

### 6.1. What Happens When an Exception Expires?

When `now >= expiresAt`, the system should:

1. Mark the exception Expired or RevocationPending in the state store.
2. Stop honoring bypass permissions for new decisions.
3. Evaluate which ring and version the target is currently on.
4. Transition the target back to standard ring policy or generate a rollout continuation plan.
5. Notify the owner and record an audit event.
6. Confirm the updated policy has propagated and no stale cached decisions remain.
7. Retain exception history for auditing.

Do not delete records upon expiration. Keeping history helps trace why a tenant received an early release or why a device remained on an older version.

If the system cannot verify post-expiry state, revoke new bypass permissions and raise an actionable alert. Never automatically delete workloads or force disruptive upgrades if doing so risks outages; actual remediation must follow the approved exit policy.

### 6.2. Renewing Exceptions

Renewals require:

- A new justification or evidence that the original condition persists.
- Owner confirmation of accountability.
- Risk-appropriate approval.
- A new TTL within policy limits.
- An explicit end date and exit plan.

Never allow an exception to auto-renew simply because nobody acted on it. Reminders can be sent ahead of expiry, such as 24 hours or 3 days depending on TTL, but reminders do not equate to automatic renewal.

## 7. Emergency Revocation and Override Permissions

An exception may require early revocation when:

- The release exhibits a severe bug.
- A new security vulnerability is discovered.
- Compatibility or capacity assumptions no longer hold.
- The approver or owner requests a stop.
- The incident commander closes bypass paths.

Distinguish two operations:

- **Revoke exception:** remove special privileges; target reverts to normal ring policy.
- **Rollback release:** move workloads or traffic back to a stable version.

Revoking an exception does not automatically roll back a release. If a tenant already received a faulty version, execute a separate rollback per runbook. Conversely, rolling back a release does not automatically erase history or exception records; close records accurately.

Emergency overrides must be tightly constrained:

- Only designated roles can execute them.
- Reason and incident ID are mandatory.
- Short expiration with mandatory post-incident review.
- Never bypass baseline safety checks like artifact verification, access controls, or data protection.
- Every action is audited and traceable.

Never build a "force all" button lacking scope, TTL, and auditing. If urgent action is needed across multiple cohorts, record explicit scope and exit conditions.

## 8. Managing Version Lifetimes

Ring Deployment does not just govern who gets a new version first; it must also define how long old versions remain supported.

A version can pass through these states:

| State | Meaning | Action |
|---|---|---|
| Candidate | Prepared for the first ring | Verify artifacts, signatures, compatibility, and smoke tests |
| Ring 0 | Running internally | Monitor errors and verify behavior |
| Pilot | Running in a small cohort | Evaluate compatibility and experience |
| Broad rollout | Expanding across cohorts | Monitor per-ring guardrails |
| Current | Official active version | Receives full support |
| Deprecated | End-of-support announced | Restrict new deployments, encourage upgrades |
| Retired | No longer supported or deployed | Decommission per plan and revoke permissions |
| Archived | Artifacts and metadata kept for audit/rollback within retention | Access via controlled process only |

Distinguish **version retirement** from **artifact deletion**. A retired version may no longer be permitted for new deployments, yet its image digest and manifest must still be retained throughout the retention window for investigations, audits, or controlled rollbacks.

An exception's TTL is not the same as a version's TTL. When an exception expires, bypass privileges end; a version may remain alive within its published support window. Manage these two timelines separately.

## 9. Setting Support Windows and Retirement Deadlines

A version policy should specify:

- Release date.
- Support start date.
- Standard support window.
- Deprecation announcement date.
- Freeze date for new deployments.
- End of security support date.
- Retirement date.
- Artifact and release metadata retention period.
- Minimum version allowed to communicate with current APIs or schemas.

Illustrative policy example:

~~~yaml
versionPolicy:
  service: catalog-api
  version: "3.1"
  releasedAt: "2026-08-01T00:00:00Z"
  deprecatedAt: "2026-11-01T00:00:00Z"
  noNewDeploymentsAfter: "2026-12-01T00:00:00Z"
  supportEndsAt: "2027-02-01T00:00:00Z"
  artifactRetentionUntil: "2027-05-01T00:00:00Z"
  minimumCompatibleApi: "v2"
~~~

Dates in this example only illustrate structure. Real timelines must reflect SLAs, customer commitments, device lifecycles, security requirements, and operational capacity.

Never use release date alone to delete a version. Check whether any workloads, clients, tenants, or consumers still actively use that version.

## 10. Version Compatibility During Transitions

In Ring Deployment, multiple versions coexist. A Ring 0 tenant may run the new version while others remain on older versions. This creates compatibility requirements across:

- API clients and servers.
- Database schemas.
- Event/message schemas.
- Cache keys and serialized state.
- Authentication tokens and sessions.
- Mobile/desktop clients with slow update cycles.
- Workers and schedulers running across different rings.

### 10.1. API Compatibility

Favor additive changes:

1. Add new fields or endpoints that old clients can ignore.
2. Deploy servers capable of parsing both old and new request formats.
3. Gradually move clients or tenants into the new ring.
4. Monitor requests coming from old versions.
5. Remove old fields/endpoints only after zero valid consumers remain and the support window ends.

Do not change the meaning of an existing field while old clients still rely on it. If a breaking change is unavoidable, version the API and publish a clear migration schedule.

### 10.2. Database and Event Compatibility

Use Expand–Migrate–Contract:

- Expand schemas so old and new versions both operate.
- Migrate data via trackable, safely re-runnable processes.
- Switch read/write logic ring by ring.
- Contract only once no old versions depend on legacy structures.

For events, new consumers should read old messages during transition. If a new producer emits a format old consumers cannot parse, never open a ring containing the new producer until consumer compatibility is verified.

### 10.3. Long-Lived Clients

Mobile apps, IoT devices, or client-side agents may not update immediately. Ensure:

- Client versions are logged on requests.
- Active usage share per version is tracked.
- Minimum supported versions are defined.
- API compatibility holds throughout the support window.
- Notification and upgrade mechanisms exist.
- Plans exist for devices unable to upgrade due to hardware constraints.

Do not permit retired versions to retain access if they carry critical security risks. When blocking access is necessary, assess customer impact and provide advance notice or upgrade paths.

## 11. Monitoring Exceptions and Remaining Versions

A Ring Deployment dashboard should show not only which ring a release has reached, but also who holds policy exemptions and which versions are nearing expiration.

Recommended metrics:

| Group | Data | Objective |
|---|---|---|
| Ring progress | Tenants/users/workloads per ring and version | Track rollout progress |
| Exception inventory | Exceptions by type, owner, scope, and expiry | Spot overly long-lived exceptions |
| Expiry health | Exceptions expiring soon, overdue, or unhandled | Remind owners and trigger escalation |
| Version inventory | Workloads/clients per version | Find lingering legacy versions |
| Support deadline | Versions nearing deprecation or end-of-support | Schedule upgrades |
| Security posture | Versions with CVEs or past security support | Prioritize upgrades/revocations |
| Compatibility | Requests/APIs/events by version | Assess readiness to drop old support |
| Rollback readiness | Artifacts, manifests, and stable revisions still available | Confirm recovery capability |

Logs and traces tied to ring decisions should record release ID, version, ring, exception ID (if any), target scope, and policy revision. Avoid putting unnecessary personal data into metric labels; use controlled IDs and store sensitive details in role-restricted audit systems.

Alerts should cover:

- Exceptions nearing expiration without an exit plan.
- Expired exceptions where targets still hold bypass privileges.
- Versions past support deadlines with active workloads.
- Legacy client versions still generating significant request volume.
- Rings stalled past expected timelines.
- Releases carrying exceptions without an approver or owner.
- Rollback-critical artifacts approaching retention expiration.

## 12. Ending Exceptions and Retiring Versions

### 12.1. Closing an Exception

1. Locate all targets covered by the exception scope.
2. Check current ring and version state.
3. Determine closing action: continue rollout, return to standard policy, renew pin with fresh approval, or roll back.
4. Revoke bypass privileges and update exception state.
5. Verify policy engines/gateways/controllers received the updated state.
6. Write audit event, outcome, and accountable actor.
7. Close the ticket or open follow-ups if clients/workloads remain incomplete.

### 12.2. Retiring a Version

1. Publish deprecation notices and deadlines to relevant owners/customers.
2. Inventory workloads, clients, tenants, workers, and consumers still on the version.
3. Verify API, schema, event, and cache compatibility.
4. Schedule upgrades by ring and criticality.
5. Track legacy usage rates and post-upgrade errors.
6. Block new deployments from deprecated versions.
7. Once zero valid consumers remain, block or shut down the version per plan.
8. Retain artifacts and metadata through the retention window.
9. End support and close remaining pin exceptions through an approved process.

Never delete images or release metadata before rollback and retention windows finish. Under urgent security demands, revocation timelines may shorten, but decisions and impact must be documented.

## 13. Practice Lab: Granting Time-Bound Exceptions and Retiring Old Versions

Perform in a lab or staging environment with two versions of a service and a test cohort.

**Step 1 – Create Ring Policy**

- Define Internal, Pilot, Early Adoption, and General rings.
- Specify entry/exit criteria for each ring.
- Attach release ID, image digest, and version.
- Set up per-ring dashboards.

**Step 2 – Create an Exception**

- Submit an Accelerate request for a test tenant.
- Record scope, reason, owner, approver, and required guards.
- Set short `startsAt` and `expiresAt` values for testing.
- Confirm unauthorized users cannot self-create or approve exceptions.

**Step 3 – Apply and Observe**

- Apply the exception to the intended tenant and release.
- Verify the tenant moves into the approved ring.
- Confirm other tenants remain unaffected.
- Record audit events and actual release/version state.

**Step 4 – Test Expiration**

- Use a simulated clock or lab expiry window.
- Confirm the exception transitions to Expired/RevocationPending.
- Verify bypass privileges stop applying.
- Confirm the tenant returns to standard ring policy or follows an explicit continuation plan.
- Verify audit history remains intact.

**Step 5 – Manage Old Version**

- Mark the old version Deprecated.
- Inventory remaining workloads/clients using it.
- Verify API/schema compatibility.
- Upgrade ring by ring.
- Confirm zero valid consumers remain before retirement.

**Step 6 – Verify Rollback**

- Retain stable version artifacts inside the retention window.
- Inject a controlled fault in the new version.
- Test rolling back a cohort.
- Verify exceptions do not accidentally allow another cohort to run a revoked version.
- Record recovery time and final state.

### Recording Sheet

| Item | Evidence to Record |
|---|---|
| Ring policy | Ring names, entry/exit conditions, and owner |
| Exception | ID, type, release, and target scope |
| Authorization | Requester, approver, and granted permissions |
| TTL | StartsAt, expiresAt, review date |
| Guardrails | Health, security, migration, and smoke tests |
| Audit | Create, approve, apply, renew, and revoke |
| Version lifecycle | Current, Deprecated, Retired, or Archived |
| Support window | End-of-support date and retention |
| Compatibility | API, schema, event, cache, and client |
| Rollback | Artifacts, revisions, timing, and outcome |
| Conclusion | Pass / Fail / Inconclusive and remaining work |

## 14. Completion Criteria

Exception and version-lifetime management is considered controlled when operations teams demonstrate:

- Every ring has clear scope, entry/exit criteria, owner, and guardrails.
- Every exception specifies type, release, target, reason, owner, and approver.
- Exception permissions follow least privilege and apply strictly within scope.
- Every exception has an expiry, review date, and exit plan.
- Expiration triggers bypass revocation with verified live-state convergence.
- Renewals require fresh evidence and approval.
- Emergency overrides are short-lived, audited, and reviewed post-incident.
- Versions maintain separate support windows, deprecation deadlines, retirement dates, and artifact retention.
- APIs, databases, events, caches, and clients remain compatible while multiple versions coexist.
- Versions are never retired while valid consumers remain or data risks are unresolved.
- Dashboards and alerts surface overdue exceptions, unsupported versions, and rollback artifacts nearing retention expiry.

Ring Deployment bounds release scope by group; exceptions handle special cases but must carry explicit authority, scope, and expiration. Old versions must be supported through a planned window before deprecation and retirement. Managing these two lifecycles separately with audit evidence gives teams flexibility for exceptions while maintaining control, compatibility, and recoverability.
