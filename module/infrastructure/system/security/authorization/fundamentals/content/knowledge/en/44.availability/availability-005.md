# Break-glass authorization: Emergency access when the authorization system fails

Suppose an enterprise document management system suffers an outage: the identity provider (IdP) cannot authenticate administrators, or the Policy Decision Point (PDP) fails in a way that prevents operations teams from recovering the failing component itself. In an emergency, a special authorization path may be required to execute **a predefined set of rescue actions**. This mechanism is called **break-glass authorization** or *emergency access*.

Break-glass **does not mean "skip all permission checks when an error occurs."** It is an alternative authorization mechanism **designed, approved, protected, scoped, and audited prior to any incident**, activated only when emergency conditions are met. Writing `catch { return true; }` on PDP timeouts creates a **fail-open** vulnerability, not a safe break-glass mechanism.

This lesson belongs to the **Availability** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Its focus is ensuring service recoverability while upholding the **subject–action–resource–context** authorization model, RBAC, ABAC, object-level and tenant-level permissions, server-side enforcement, policy management, auditing, and testing bypass paths.

## Learning objectives

After this lesson, learners can:

1. Explain why emergency access paths must be prepared in advance and distinguish them from routine admin accounts, `root` privileges, normal fallbacks, and fail-open bugs.
2. Define triggers, eligible subjects, permitted actions, resources, tenants, time bounds, authentication requirements, approvals, and audit obligations for break-glass access.
3. Design emergency privileges following **least privilege**, **time-bound**, **just-in-time**, **separation of duties**, and **explicit deny outside scope**.
4. Propose mechanisms to verify emergency identity and grants when the IdP/PDP is down without turning an infrastructure outage into a universal `Permit`.
5. Enforce, monitor, revoke, drill, and test break-glass mechanisms server-side, including network partitions, token replay, and privilege abuse scenarios.

## 1. Which availability problem does break-glass solve?

Secure systems typically depend on multiple components:

- IdP authenticating subjects, sessions, and assurance levels.
- PDP reading policies and roles/ACLs/ABAC attributes to emit `Permit` or `Deny`.
- PEPs at APIs, gateways, or services enforcing decisions.
- Secret managers, ticketing/approval systems, and audit pipelines supporting operations.

When a dependency fails, **fail closed** blocks unauthorized actions—but can also block operators from executing recovery operations. For instance, SREs need to update PDP connection settings, yet the PDP's own admin console relies on that broken PDP for access decisions. This is a circular dependency between **recoverability** and **access control**.

Break-glass provides an **acceptably independent** availability path for tightly bounded rescue actions, instead of shifting all user traffic into an unauthenticated or unauthorized mode.

| Mode | Authorization decision | Example |
| --- | --- | --- |
| **Normal** | Standard policies, role/ACL/ABAC rules, tenant and session checks | User edits a document belonging to their project |
| **Degraded** | Standby PDP or trusted snapshot if policy permits; otherwise reject undecidable operations | API reads from a PDP replica holding the same valid policy revision |
| **Break-glass** | Dedicated emergency path with strict identity, capabilities, conditions, and time bounds | Operator permitted to restart the PDP cluster within a rescue window |
| **Broken fail-open** | PDP/IdP errors interpreted as default allow | Any user can invoke delete APIs whenever the PDP times out |

**Availability does not mean abandoning confidentiality/integrity.** A system may temporarily refuse normal business requests until the PDP recovers while keeping a **minimal repair path** open for designated personnel.

### 1.1. What must never be called break-glass?

- Granting a long-lived `super_admin` role to bypass justification and time bounds on routine requests.
- Turning off authentication/authorization middleware across the entire API via an uncontrolled feature flag.
- Allowing all users through because the policy engine returned `500` or `Indeterminate`.
- Keeping a shared admin password in a team wiki or code repository.
- Trusting a client-supplied `X-Emergency: true` header.
- Using a tenant A token to read tenant B merely because the system is in incident mode.

These shortcuts may make the service "appear up," yet they grant unauthorized access and destroy forensic accountability.

## 2. Threat model and design principles

A break-glass design must begin with **the assets requiring recovery**, not the desire to "grant full privileges for speed."

Consider a multi-tenant SaaS example:

```text
Subject: operator:oncall_17
Action: control_plane:pdp_restart
Resource: pdp_cluster:region_ap_southeast
Context:
  - incident_id = INC-2026-041
  - emergency_mode = declared
  - max_duration = 20 minutes
  - authentication = emergency credential + hardware factor
  - approval = security/on-call rule satisfied
```

Here, `pdp_restart` exists solely to restore infrastructure. It **does not imply** the operator holds `document:export`, `role_assignment.grant`, or `tenant:owner`. If business data access is ever required for rescue, it needs distinct resource scoping, purpose binding, and separate security controls.

### 2.1. Six core principles

1. **Pre-authorized, not improvised:** emergency privileges, custodians, conditions, and procedures must be approved while the system is healthy.
2. **Narrow scope:** allowlist only specific rescue actions and target resources/tenants; never default to wildcards.
3. **Short-lived:** strict time bounds; old sessions must never auto-renew indefinitely.
4. **Strong identity proof:** users must prove identity through trustworthy channels, with solutions ready when the primary IdP is down.
5. **Independent evidence:** every activation, usage, failure, and termination must be durably recorded and independently monitored.
6. **Explicit termination:** revoke grants, close incidents, rotate credentials, conduct post-incident review, and confirm permissions returned to normal.

### 2.2. Actors and risk surface

| Actor / condition | Threat | Appropriate controls |
| --- | --- | --- |
| Legitimate operator | Using emergency access outside incident duties | Action/resource allowlists, short sessions, post-incident review |
| Compromised operator account | Attacker triggers emergency access | Independent phishing-resistant MFA where available, device/key binding |
| Shared secret holder | Impossible to attribute who acted | Prefer individual identities; accountable checkout and key rotation |
| Tenant admin | Declaring fake emergencies to escape tenant isolation | Never allow tenants to alter platform guardrails or activation rules |
| CI bot / service account | Abusing config-edit privileges to open standby paths | Separate deploy/activate/revoke duties; constrain machine credentials |
| IdP/PDP outage | Unable to evaluate permissions or approvals | Minimal independent rescue path; deny normal business APIs |
| Audit pipeline outage | Losing forensic trails of privileged actions | Local durable spool/transactional logs per design, synced on recovery |
| Network partition | Unreachable central revocation authority | Short TTLs, local trusted verification, explicit revocation-window policy |

## 3. Normal architecture and the break-glass path

```mermaid
flowchart TD
    U[User or Operator] --> PEP[API / Enforcement Point]
    PEP --> NORMAL{Normal path healthy?}
    NORMAL -- Yes --> PDP[PDP / RBAC / ABAC]
    PDP --> DEC{Permit + obligations?}
    DEC -- Yes --> ACTION[Execute permitted action]
    DEC -- No --> REJECT[Block / return error]
    NORMAL -- No --> R{Allowlisted rescue action?}
    R -- No --> REJECT
    R -- Yes --> EG[Independent emergency gate]
    EG --> V{Identity + incident + grant + scope + TTL valid?}
    V -- No --> REJECT
    V -- Yes --> AUDIT[Durable emergency audit / recording]
    AUDIT --> EA[Execute only approved rescue action]
```

This diagram is an **illustrative architectural model**. In practice, the emergency path may be a separate management API or a local recovery console. Crucially, **"PDP unreachable" must never automatically open the emergency gate**: independent incident conditions, identity verification, grants, and scoping still apply.

### 3.1. How independent should the emergency path be?

If the standby path relies on the very same failing IdP, secret manager, or database, it may **fail when needed most**. Yet a completely isolated parallel stack introduces extra secrets and policies to secure.

Map **failure domains** explicitly:

| Disrupted dependency | Pre-prepared solution | What never to do |
| --- | --- | --- |
| Primary PDP unavailable | PEP uses trusted standby PDP or emergency gate for recovery actions | `catch => Permit` |
| Primary IdP unavailable | Pre-provisioned emergency identities with managed independent MFA/keys | Disabling authentication on the console |
| Ticketing/approval system down | Pre-approved offline procedure with captured evidence and post-audit | Trusting a client-supplied `approved=true` field |
| Secret manager unreachable | Recovery credentials protected by custody rules, sealed hardware/material, or standby vault | Copying passwords into a shared wiki |
| Central audit unreachable | Durable local logging at recovery point with session IDs and post-incident sync | Allowing actions now and hoping logs arrive later |
| Network partitioned | Bounded TTLs and verifiers with pre-configured trust anchors | Issuing infinite tokens because revocation cannot be checked |

**Two-person approval** strengthens security, yet may block availability if both approvers depend on the same broken phone/IdP service. Good designs define an **achievable degraded quorum**, backup rosters, independent verification, strict TTLs, and mandatory post-incident audit. Decisions on degraded quorum must be approved by security/legal/risk governance **before** an incident, never improvised mid-crisis.

### 3.2. Separating the emergency control plane from the data plane

A sound architectural choice is scoping **break-glass primarily to control-plane recovery**: checking health, restarting PDPs, restoring policy store connectivity, activating pre-approved policy bundles, or isolating faulty instances.

Emergency permissions to **read customer data**, **export reports**, **grant tenant ownership**, or **delete audits** carry vastly larger blast radii. If ever genuinely required, they need separate grant types, stricter conditions, tight object/tenant scoping, purpose binding, and additional approvals.

## 4. Designing explicit emergency policies

### 4.1. Decision model

Consider an emergency `Permit` only when:

```text
trusted_emergency_identity
AND approved_emergency_entitlement
AND active_incident_or_authorized_drill
AND request.action IN grant.allowed_actions
AND request.resource IN grant.allowed_resources
AND request.tenant IN grant.allowed_tenants (if applicable)
AND now < grant.expires_at
AND required_approval_is_valid
AND required_obligations_can_be_enforced
AND grant_not_revoked_under_consistency_contract
=> EMERGENCY_PERMIT

All other cases => DENY or ERROR; zero side effects.
```

Evaluate `now` using the verifier/server's trusted clock; never trust client-submitted timestamps. Allowed resource/action lists must come from **approved grants**, never client-supplied request arrays trusted blindly.

### 4.2. Structured policy representation

Hypothetical schema example:

```yaml
policy_id: emergency-pdp-recovery
revision: v4
purpose: Restore the authorization control plane
emergency_only: true
eligible_principals:
  - oncall-security
  - oncall-platform
allowed_actions:
  - control_plane:pdp_health_read
  - control_plane:pdp_restart
allowed_resources:
  - pdp_cluster:ap-southeast-prod
maximum_grant_duration_seconds: 1200
require:
  - independently_verified_identity
  - incident_id
  - emergency_grant_signed_by_trusted_issuer
  - valid_approval_or_preapproved_offline_procedure
  - emergency_audit_durable
deny:
  - policy:hard_guardrail_disable
  - tenant:data_export
  - audit:delete
on_expiry: revoke_access_and_require_new_approval
```

This is an **illustrative description**, not universal syntax for OPA, Cedar, XACML, or any cloud platform. Production systems require schema validation, semantic validation, explicit action/resource mappings, and authorized policy revision checks. The `eligible_principals` field alone does not grant access—it is evaluated against identities from trusted sources.

### 4.3. Classifying grants by risk tier

| Tier | Example operations | Recommended restrictions |
| --- | --- | --- |
| **Observation** | Read health/status, inspect loaded revision | Read-only, designated resources, audited |
| **Service recovery** | Restart PDP, switch to pre-approved policy release | Short window, designated operators, incident-bound |
| **Sensitive config change** | Change IdP/PDP endpoints, edit privilege mappings | Stricter approval, diff verification, mandatory post-audit |
| **Tenant/data access** | Inspect customer data for recovery | Only when strictly needed; object/tenant scoping, masking, recording, extra obligations |

There is no reason to create an all-encompassing `emergency_super_admin` role when privileges can be split into granular permissions.

## 5. Activating, using, and closing rescue sessions

Standard flow:

```mermaid
sequenceDiagram
    participant O as Operator
    participant G as Emergency gateway
    participant I as Independent identity verifier
    participant C as Incident / approval record
    participant E as Emergency PEP
    participant A as Durable audit

    O->>G: Request activation, incident ID, action scope
    G->>I: Verify emergency identity and proof
    I-->>G: Verified / rejected
    G->>C: Check incident, approval, duration limits
    C-->>G: Policy conditions
    G->>A: Store activation event
    G-->>O: Short-lived grant with scope, audience, expiry
    O->>E: Rescue request + grant + proof
    E->>E: Verify identity, signature, action/resource, time, revocation
    E->>A: Store action attempt and mandatory metadata
    E->>E: Execute allowlisted action
    E->>A: Store execution outcome
    E-->>O: Success / failure
    O->>G: Close session or system expires automatically
    G->>A: Store termination/revocation
```

### 5.1. At activation time

1. Confirm a recognized **incident or drill** with ID, severity, coordinator, and rationale.
2. Verify the operator's identity via a trusted emergency channel using hardware/phishing-resistant credentials and personal identities where possible.
3. Confirm the operator is on the pre-provisioned roster and eligible for the target actions/resources.
4. Validate approvals or pre-approved offline procedures, enforcing separation of duties where required.
5. Issue a **short-lived grant** with restricted audience/scope bound to the incident and operator identity.
6. Persist the activation event durably and emit independent alerts where available.

Durations like **5–20 minutes** are illustrative only; calibrate them to organizational risk, recovery time, and revocation commitments. Grants must never auto-extend indefinitely on activity; extensions require re-evaluating the incident and authorization conditions.

### 5.2. On every action execution

Having an active grant **does not mean every request in the session is authorized**. The PEP must check:

- Credential and signature/proof are valid; issuer, audience, and key are trusted.
- Grant is unexpired and unrevoked under the designed consistency mechanism.
- Operator's `subjectId` matches the bound credential; no swapping.
- `action` is allowlisted; `resourceId`, region, and tenant are within scope.
- Incident/drill context matches; never accept drill grants in production.
- Obligations such as auditing, recording, masking, and command allowlists can be fulfilled.

A restart grant for a PDP cluster must never allow running arbitrary shells across all servers. Policy-modification grants must remain limited to **approved release manifests/versions** or require a separate sensitive-change approval flow.

### 5.3. After recovery

Close the incident, revoke all active grants, terminate sessions, and clear residual caches/capabilities per policy. Static credentials released under sealed-envelope/checkout workflows must be replaced or rotated accordingly, especially once secrets were exposed to humans.

Sync standby audits to central storage, reconcile intended actions against executed actions, inspect residual configuration or permission changes, and write a post-incident report. Restored service uptime **does not mean** authorization state has been safely restored.

## 6. Server-side enforcement: typed grants and decisions

The TypeScript below illustrates **verification principles**, not a complete emergency token protocol or product library:

```ts
type EmergencyAction =
  | "control_plane:pdp_health_read"
  | "control_plane:pdp_restart";

type EmergencyGrant = {
  id: string;
  subjectId: string;
  incidentId: string;
  issuer: string;
  audience: "emergency-control-plane";
  allowedActions: EmergencyAction[];
  allowedResourceIds: string[];
  issuedAt: Date;
  expiresAt: Date;
  policyRevision: string;
  holderKeyId: string;
};

type EmergencyRequest = {
  action: EmergencyAction;
  resourceId: string; // server maps to authoritative resource
  incidentId: string;
  credential: string; // transmitted only over protected channel
  holderProof: unknown;
};

async function executeEmergencyAction(
  request: EmergencyRequest,
  connection: TrustedConnection
): Promise<ExecutionResult> {
  // Never proceed if emergency verifier fails or is unavailable.
  const verified = await emergencyVerifier.verify({
    credential: request.credential,
    holderProof: request.holderProof,
    connection,
    audience: "emergency-control-plane"
  }); // validates issuer/signature, time, binding, schema
  const grant: EmergencyGrant = verified.grant;

  // Request IDs/resources must always resolve against server metadata.
  const resource = await inventory.requireRecoveryResource(request.resourceId);
  const now = trustedClock.now();
  const incident = await emergencyIncidents.requireTrusted(grant.incidentId);

  if (!incident.isAuthorized || incident.isClosed) throw new Forbidden();
  if (request.incidentId !== grant.incidentId) throw new Forbidden();
  if (grant.expiresAt <= now || grant.issuedAt > now) throw new Forbidden();
  if (!grant.allowedActions.includes(request.action)) throw new Forbidden();
  if (!grant.allowedResourceIds.includes(resource.id)) throw new Forbidden();
  if (grant.subjectId !== verified.subjectId) throw new Forbidden();
  if (!verified.holderBindingSatisfied) throw new Forbidden();
  const revocation = await emergencyRevocation.check(grant.id, now);
  if (revocation === "revoked") throw new Forbidden();
  if (revocation !== "valid") {
    throw new AuthorizationUnavailable();
  }

  // Never execute arbitrary client-supplied commands.
  const operation = emergencyOperations.resolve(
    request.action, resource.type
  );
  if (!operation) throw new Forbidden();

  // Persist durable record before executing side effects.
  await emergencyAudit.appendDurably({
    eventType: "emergency.action_attempted",
    grantId: grant.id,
    actorId: grant.subjectId,
    incidentId: grant.incidentId,
    action: request.action,
    resourceId: resource.id,
    policyRevision: grant.policyRevision
  });

  const result = await operation.execute(resource);
  await emergencyAudit.recordOutcomeDurably({
    grantId: grant.id,
    action: request.action,
    resourceId: resource.id,
    outcome: result.outcome,
    operationId: result.operationId
  });
  return result;
}
```

**Limitations of the pseudocode:**

- `emergencyVerifier.verify` must validate credential provenance, trust anchors, signing keys, audience, proof-of-possession, and token schema—not merely parse JSON and trust claims. Action/resource fields from HTTP must also pass runtime schema validation; TypeScript types do not validate network payloads.
- `holderKeyId` and `holderProof` represent sender/holder binding via hardware keys/signatures, mTLS, or infrastructure-appropriate mechanisms.
- `emergencyIncidents` and `emergencyRevocation` are themselves availability dependencies. If online checks are impossible, rely on a **pre-approved** offline model (e.g., short-lived self-contained grants and a local verifier with a known revocation epoch) while documenting the exact offline validity window. Never skip checks in a `catch` block.
- `appendDurably` runs before side effects; if mandatory evidence cannot be persisted, block the action per policy. For post-execution outcomes, use durable logs, event queues, and reconciliation to avoid losing records on process crashes.
- `operation.execute` never accepts arbitrary shell strings. Configuration edits must constrain editable fields, enforce compare-and-swap/version guards, and record before/after snapshots.
- The snippet omits idempotency, replay protection, concurrency control, compensating actions, and mid-operation expiry; production systems must address these per action type.

### 6.1. Preventing replay and repeated commands

Stolen or duplicated emergency credentials/requests could cause repeated cluster restarts. For side-effecting actions, enforce `grantId`, `requestId`, `operationId`, proof nonces, and idempotency; cap execution counts and validity windows. For **already-executed requests**, never re-execute merely because the client missed the response.

When replay resistance is required, the PEP must verify nonces/signatures or equivalent proofs; a short-lived Bearer token alone can still be replayed inside its validity window if intercepted.

### 6.2. Preventing TOCTOU and unintended privilege persistence

Checking a grant at operation start does not cover grant expiration or incident closure while a long-running job executes. Policies should distinguish:

1. **Operation start:** requires a valid grant at submission time.
2. **Subsequent privileged steps:** may require re-evaluating the grant/session or issuing a **job-specific scoped capability**.
3. **Publishing outputs/reading data:** requires separate authorization if sensitive data or artifacts are produced.

Never spawn a `run_as_admin_forever` background job simply because an operator held a 10-minute rescue grant at launch.

## 7. RBAC, ABAC, and tenant boundaries during emergencies

Break-glass does not abolish RBAC/ABAC; it is a **conditional special authorization rule** with dedicated roles and verification sources.

### 7.1. RBAC: emergency roles must be isolated

Never inherit all `system_admin` permissions by default. Instead define:

```text
emergency_pdp_recovery:
  - control_plane:pdp_health_read
  - control_plane:pdp_restart

emergency_policy_restore:
  - control_plane:read_release_manifest
  - control_plane:activate_approved_policy_release

Must exclude:
  - tenant:all_data_read
  - user:impersonate
  - audit:delete
  - role_assignment:grant_platform_owner
```

Roles cap what actions may be requested. Actors must still prove active incident status, valid time bounds, and grant provenance at execution time.

### 7.2. ABAC: incident context is mandatory

Deciding attributes may include:

| Attribute | Trusted source | Condition |
| --- | --- | --- |
| `incident.status` | Incident record / trusted offline confirmation channel | Actively declared |
| `actor.emergency_eligible` | Pre-provisioned roster, independent IAM | Subject belongs to eligible group |
| `auth.assurance` | Emergency verifier | Meets required verification strength |
| `approval.scope` | Signed/verified approval | Matches action, resource, tenant |
| `grant.expires_at` | Verified credential | Unexpired per trusted clock |
| `resource.environment` | Managed inventory | Matches production/staging/region |
| `policy.revision` | Release manifest / trusted policy source | Approved and sufficiently fresh |

Never infer `incident.status=active` from a client header or UI flag. When a required attribute is missing, treat it as `Indeterminate`/error and **do not execute**, unless a pre-approved offline procedure explicitly substitutes for that attribute.

### 7.3. Tenant isolation and sensitive data

A platform operator responsible for multi-tenant infrastructure does not automatically gain permission to read every tenant's reports. If an emergency grant targets tenant `t_red`, the PEP must bind target tenant, action, and exact resource.

Example:

```text
Grant: tenant=t_red, action=report:read_metadata,
       resource=report:r_17, incident=INC-2026-041

Permitted: reading allowed metadata for diagnostics.
Forbidden: exporting raw customer data,
           reading report:r_18,
           pivoting to tenant=t_blue,
           granting tenant_owner to the operator.
```

Obligations such as masking, watermarking, session recording, and auditing remain in force. If the operator lacks normal data-plane access, establish clear legal/policy authority and approval paths for any emergency substitute; never treat an incident as blanket permission to cross tenant boundaries.

## 8. Auditing, alerting, and guaranteeing evidence

During emergencies, logging matters even more because privileged actions run outside normal operational paths.

### 8.1. Events to record

| Event | Required fields |
| --- | --- |
| `emergency.activation_requested` | Actor, incident, requested action/resource, request channel |
| `emergency.activation_approved` | Approver(s)/system, scope, duration, conditions |
| `emergency.activation_denied` | Reason code, actor/incident reference |
| `emergency.grant_issued` | Grant ID, subject, audience, scope, expiry, policy revision |
| `emergency.action_attempted` | Actor, incident, action/resource, request/operation ID |
| `emergency.action_completed` | Actual outcome, modified resource, timestamp |
| `emergency.action_failed` | Error code, whether side effects occurred |
| `emergency.grant_revoked` | Who revoked, reason, timestamp, scope |
| `emergency.session_ended` | Closure, cleanup, token/credential rotation status |
| `emergency.review_completed` | Post-incident reviewer, conclusions, action items |

Never log plaintext passwords, raw tokens, signing keys, private keys, or customer payloads in audits. When recording console/command sessions, scrub secrets and restrict read access to authorized auditors. Operators who activated break-glass must never be able to alter or delete related audit trails.

### 8.2. Handling "audit unavailable"

A classic dilemma: break-glass is built for infrastructure failures, yet the central audit pipeline may also be down. Options include:

- Writing to a **local durable append-only log** or protected persistent storage at the enforcement point.
- Writing events into a transactional outbox alongside config changes, syncing to SIEM once connectivity returns.
- Routing commands through an independent recovery proxy/recorder isolated from the failing primary path.
- Reconciling runtime logs, change records, before/after revisions, and grant IDs after recovery.

If minimum policy-mandated evidence cannot be guaranteed, **never silently drop audit obligations just to make an operation succeed**. Any decision to lower logging guarantees during rescue must be a pre-approved exception with independent compensating controls and strict bounds.

### 8.3. Emergency alerts

Signals requiring active monitoring:

- Break-glass activated **outside** an active incident or scheduled drill.
- Grants with anomalous scope, excessive duration, or out-of-scope tenants/resources.
- Repeated activation failures or attempts with expired credentials.
- Actions outside the allowlist, such as data exports or audit deletion.
- Operator attempting to reuse a grant across environments/regions.
- Concurrent use of one grant from multiple devices or replayed proofs.
- Grants left active after incident closure or unrotated secrets.
- `action_attempted` events lacking a matching `action_completed` past timeout.

An alert does not guarantee an intrusion occurred; however, given the high privilege level, every use should notify independent security/on-call responders.

## 9. Testing and drilling break-glass

An **untested** rescue path will likely fail during a real crisis—expired credentials, unfamiliar operators, missing offline trust anchors, or broken backup audit spools.

### 9.1. Test matrix

| Scenario | Expected outcome |
| --- | --- |
| IdP/PDP healthy, no incident | Break-glass cannot be used purely for convenience |
| PDP down, valid operator with incident/grant | Only in-scope rescue actions execute |
| PDP down, normal user sends `X-Emergency` header | Rejected; zero bypass paths |
| Wrong audience/issuer or invalid signature | Rejected, zero side effects |
| Expired grant or invalid subject/holder proof | Rejected |
| Operator granted restart on PDP A tries PDP B | Rejected |
| Control-plane grant used to export tenant data | Rejected |
| Incident closed | Grant unusable per revocation contract |
| Revocation service temporarily offline | Never auto-opens; enforces approved offline policy/TTL |
| Same command resent after response timeout | Zero unintended duplicate side effects |
| Central audit down, local spool healthy | Persisted durably locally, completes per policy, reconciled later |
| No mandatory audit channel available | Action blocked unless covered by pre-approved fallback exception |
| New emergency policy adds unapproved action | Rejected by validator/review/PEP |
| Drill run with staging grant | Staging grant unusable in production |
| Operator leaves team or loses device | Eligibility/credentials revoked or rotated per procedure |

### 9.2. Illustrative test cases

```ts
test("PDP failure does not open access for normal business requests", async () => {
  pdp.evaluate.mockRejectedValue(new Error("PDP_UNAVAILABLE"));
  const viewer = fixtures.projectViewer("t_red");

  await expect(api.deleteDocument(viewer, "doc_17"))
    .rejects.toThrow(AuthorizationUnavailable);
  expect(repository.deleteDocument).not.toHaveBeenCalled();
});

test("emergency grant cannot exceed resource scope", async () => {
  const grant = fixtures.emergencyGrant({
    subjectId: "oncall_17",
    allowedActions: ["control_plane:pdp_restart"],
    allowedResourceIds: ["pdp_cluster:region_1"],
    expiresInSeconds: 300
  });
  const result = await emergencyApi.tryExecute(grant, {
    action: "control_plane:pdp_restart",
    resourceId: "pdp_cluster:region_2"
  });

  expect(result.status).toBe(403);
  expect(recoveryControl.restart).not.toHaveBeenCalled();
});

test("expired grant cannot be reused", async () => {
  const grant = fixtures.expiredEmergencyGrant();
  const result = await emergencyApi.tryExecute(grant, {
    action: "control_plane:pdp_restart",
    resourceId: grant.allowedResourceIds[0]
  });

  expect(result.status).toBe(403);
  expect(recoveryControl.restart).not.toHaveBeenCalled();
});
```

These helpers are **educational pseudocode**. Real integration tests must prove the recovery path works when the primary IdP/PDP is cleanly disrupted, while verifying business APIs remain closed and standby auditing produces complete evidence. Never arbitrarily break production services for drills.

### 9.3. Drill cadence and metrics

Frequency depends on system criticality; start with periodic drills and repeat after major changes to IAM, PDP, networking, or recovery configs. Each drill should:

1. Select a failure mode and target environment scope.
2. Verify the operator roster and eligible permissions.
3. Test credentials/keys, approvals, and independent activation.
4. Execute safe or simulated recovery actions without harming production.
5. Measure completion rate, recovery time, denied-action rates, and audit quality.
6. Revoke grants, confirm zero lingering sessions, rotate exposed secrets, and review.

Useful metrics: `emergency_activation_success_rate`, activation time, time to first rescue action, `emergency_unauthorized_attempts_total`, audit write latency, grants lingering post-incident, and out-of-scope actions blocked.

## 10. Scenario exercise: Recovering the PDP while the IdP is unavailable

A SaaS platform hosts tenants `t_red` and `t_blue`. At 02:00 UTC, the organization's IdP and primary PDP go down. SREs must restart `pdp_cluster:region_1` and switch to pre-approved policy release `v23`. They have a pre-prepared break-glass path:

```text
subject: oncall_17
incident: INC-2026-041
allowed_actions:
  - control_plane:pdp_health_read
  - control_plane:pdp_restart
  - control_plane:activate_approved_policy_release
allowed_resources:
  - pdp_cluster:region_1
  - policy_release:v23
expires_at: 02:20 UTC
identity: independent emergency verification
audit: local durable spool + later synchronization
```

During recovery:

1. Operator attempts to restart `pdp_cluster:region_1`.
2. Operator uses the same grant to restart `pdp_cluster:region_2`.
3. A regular user sends `X-Emergency: true` and calls `DELETE /documents/doc_9` while the PDP is down.
4. Operator tries exporting a report from tenant `t_blue` to "verify the system is working."
5. Incident closes at 02:10 UTC, though the grant shows expiry at 02:20 UTC.
6. Central audit fails; a durable local spool works initially, then the spool also loses write capacity.

**Question:** For each case, explain which action is permitted, which conditions must be verified, when to halt, and what evidence must be recorded. Clearly distinguish **control-plane rescue actions** from **tenant data access**.

**Suggested answers:**

| Case | Safe decision |
| --- | --- |
| 1 | May `Permit` if identity, incident, grant, resource, time, revocation, and mandatory audit checks pass. Record attempt/outcome and stay within allowlist. |
| 2 | `Deny` because region 2 is outside `allowed_resources`, even though the operator is on call. |
| 3 | `Deny`/availability error for the business request. Self-asserted headers grant nothing; PDP downtime never authorizes deletions. |
| 4 | `Deny` because `tenant:data_export` is outside emergency scope. Never leverage recovery privileges to access tenant data. |
| 5 | Grant must be revoked/blocked once the incident closes per contract. Enforce state checks and bounded revocation lag; a 02:20 expiry does not guarantee revocation at 02:10. |
| 6 | While the local spool persists durably, policy-compliant actions may proceed with later sync. Once no mandatory evidence channel remains, block actions unless covered by a pre-approved independent exception with compensating evidence. |

## 11. Common implementation pitfalls

| Anti-pattern | Why is it dangerous? | Alternative approach |
| --- | --- | --- |
| `if (pdpDown) return Permit` | Any caller can bypass authorization during outages | Dedicated emergency gate for allowlisted actions only |
| Unaccountable shared admin account | Impossible to identify who acted; secrets leak easily | Individual identities or audited checkout with rotation |
| Non-expiring emergency sessions | Rescue rights become standing privileges | Hard TTL, zero auto-renewal |
| Emergency policy with `action=*`, `resource=*` | Huge blast radius, hard to audit | Split permissions by specific action and resource |
| Treating all tenants as one scope | Risk of cross-tenant data exposure | Explicit tenant scoping and object-level checks |
| Depending on the same failing IdP/PDP | Rescue path fails during real outages | Drilled independent verification path |
| Replayable stolen Bearer tokens | Attackers abuse active rescue windows | Sender constraints/proofs, nonces, TTLs, revocation |
| Auditing only to primary SIEM | Outages erase forensic records | Independent local durable logs/outboxes/recording |
| Ignoring revocations offline | Revoked grants keep granting access | Small validity windows and approved offline policies |
| Letting emergency operators delete audits | Enables covering up privileged abuse | Separate auditor roles, append-only stores, alerts |
| Never drilling | Process fails during actual crises | Failure-domain drills and post-incident reviews |

## 12. Design and review checklist

Before deploying break-glass to production, verify:

- **Failure modes:** exactly which IdP/PDP/secret-manager/audit failures are covered, and is the rescue path genuinely independent?
- **Identity:** who may activate, what proof is required, and how are credentials protected and rotated?
- **Scope:** do action, resource, tenant, environment, and audience enforce explicit minimal allowlists?
- **Trigger:** are incidents/drills, activation conditions, approvals, and offline procedures pre-approved?
- **Expiry/revocation:** are hard TTLs, renewal rules, session termination, network partitions, and revocation tested?
- **Enforcement:** does the server PEP check every action with zero `catch => Permit` branches or trusted client headers?
- **Obligations:** do auditing, masking, recording, approvals, and extra checks stay active during rescue?
- **Tenant isolation:** does the break-glass control plane avoid implicitly granting tenant data read/write rights?
- **Evidence:** are activation, action, outcome, revocation, and review durably recorded and reconcilable by independent auditors?
- **Resilience:** have controlled primary PDP/IdP/audit outages been tested alongside invalid credentials, replays, and out-of-scope requests?
- **Recovery:** is there a plan to restore standard policies/roles/configs, revoke grants, and audit remaining changes?
- **Ownership:** who owns policy updates, emergency keys, drills, and post-incident reviews?

## 13. Key takeaways

**Break-glass authorization** is a **pre-prepared** emergency authorization mechanism protecting recoverability when identity or policy systems fail. It never turns `Deny`, `Indeterminate`, or timeouts into `Permit`. A sound design authenticates the **subject**, restricts **actions and resources/tenants**, checks **incident context**, issues **short-lived grants**, enforces **server-side**, persists **durable audits**, and supports **revocation and post-incident review**. While the rescue path can operate independently of failing components, it never erases security boundaries. The ultimate goal is **restoring service within the minimum required privilege scope, without creating standing or unauditable access**.
