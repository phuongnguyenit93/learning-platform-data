# PDP Failure Runbook Present: Production Checklist and Authorization Incident Response Procedure

## 1. Meaning of the “PDP Failure Runbook Present” Criterion

In the **Production Checklist** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, the **“PDP failure runbook present”** criterion does not merely mean saving a file named runbook. It requires the operations team to **be able to detect, isolate, mitigate, and recover from Policy Decision Point (PDP) incidents** through assigned, tested, and approved steps **without turning an infrastructure outage into an authorization vulnerability**.

The **PDP (Policy Decision Point)** evaluates an authorization request using **subject, action, resource, context**, and applicable policies. The **PEP (Policy Enforcement Point)** at the API/gateway/service/worker sends requests or consumes decisions, then blocks or enforces exact **PERMIT/DENY, data scope, and obligations**. The **PIP (Policy Information Point)** supplies attributes such as roles, tenant memberships, ACLs, classifications, and session assurance. A system may deploy the PDP in-process, as a sidecar, as a centralized service, or multi-region; the runbook must reflect the real topology.

~~~text
Caller
  -> authentication / trusted principal and tenant resolver
  -> API / PEP
  -> PDP evaluate(subject, action, resource, context)
       -> policy bundle / versions
       -> trusted attribute sources (PIP)
  <- PERMIT | DENY | NOT_APPLICABLE | INDETERMINATE
  -> PEP enforces decision, scope, obligations and audit
  -> permitted business effect (read / write / export / grant)
~~~

When the PDP malfunctions, an API may:

- **Time out** awaiting a decision.
- Receive **5xx, unavailable, connection refused, or circuit open**.
- Receive **INDETERMINATE** because attributes, policy, or context cannot be verified.
- Receive **mass false DENYs** due to a faulty policy rollout even while the PDP still returns HTTP 200.
- Receive **false PERMITs** due to wrong policy, stale cache, bypass, or divergent decisions across regions.
- Receive a valid PERMIT yet the **PEP fails to enforce data scope/obligations**, which is still an authorization incident.

The runbook must distinguish these scenarios. **A PDP returning HTTP 200 does not equate to accurate authorization.**

### Learning Objectives

After this lesson, learners will be able to:

1. Prove a production system has an **accessible runbook, owners/on-call, triggers, diagnostic steps, mitigations, and recovery criteria**.
2. Distinguish PDP outages, PIP failures, policy regressions, stale caches, PEP bypasses, and business-service errors.
3. Preserve **fail closed** when lacking trustworthy decisions; never use timeouts as a condition to Permit.
4. Design risk-tiered responses for read, write, export, role-grant, tenant admin, and emergency controls.
5. Handle failover, rollback, retries, circuit breakers, version/cache invalidation, and audits step-by-step.
6. Execute and test incident scenarios without breaking tenant isolation, object ACLs, RBAC/ABAC, or security obligations.
7. Retain evidence, run drills, update the runbook, and verify readiness before formal operations.

## 2. A PDP Incident Is Both an Availability **and** Security Incident

Critically, the PDP sits directly on the access-control path. If the PDP stops working, two naive reactions are both dangerous:

**A. Allowing everything through to keep the product up:**

~~~typescript
// ABSOLUTELY UNSAFE:
try {
  return await pdp.evaluate(input);
} catch {
  return { decision: "PERMIT" };
}
~~~

A minor network glitch could grant access to callers lacking ACLs, revoked users, or other tenants. This is **fail-open**, which can lead to BOLA/IDOR, BFLA, cross-tenant access, and data leaks.

**B. Blocking everything forever without a recovery plan:**

Fail closed protects permissions, yet without owners, failover mechanisms, diagnostics, and safe emergency paths, an outage can drag on or incentivize “temporarily turning off authz” changes. **The runbook enables controlled recovery without weakening the authorization model.**

| Priority | Invariant |
| --- | --- |
| 1. Integrity/confidentiality | Without trustworthy permission, protected actions do not execute |
| 2. Tenant/object isolation | Permissions never mix across tenants, subjects, resources, or actions |
| 3. Policy semantics | Decisions, scopes, obligations, and deny rules are not bypassed |
| 4. Availability | Restore PDP or **designed** fallback path per RTO/SLO |
| 5. Observability/evidence | Know what happened, in which region, on which revision, with which side effects |
| 6. Governance | Incident mitigations, rollbacks, and emergency changes have authority/audit |

**Conclusion:** “PDP failure runbook present” is a **production control**, not an excuse to invent bypasses when availability drops.

## 3. Standardizing Outcomes: Do Not Confuse DENY with UNKNOWN

An internal contract typically defines these states:

| Outcome | Meaning | What May PEP Do? |
| --- | --- | --- |
| **PERMIT** | Valid policy permits action, potentially with scope/obligations | Execute **only when** scope and obligations are satisfied |
| **DENY** | Policy determines action is forbidden | Do not execute |
| **NOT_APPLICABLE** | No rule applies in domain | Do not auto-Permit; apply combining/default-deny policy |
| **INDETERMINATE** | Unable to decide reliably | Do not execute; emit safe error and telemetry |
| **TRANSPORT_ERROR** | Did not receive a valid PDP response | Do not execute; may retry/failover per runbook |
| **UNTRUSTED_RESPONSE** | Wrong signature/schema/version/tenant/request binding | Do not execute; investigate integrity |

Crucially, **DENY differs from INDETERMINATE**. DENY is an authoritative policy outcome; INDETERMINATE is an evaluation failure. Even if both return 403 to clients, internal metrics/logs must separate them. If clients receive 503 when authorization is unavailable, never leak policy internals or sensitive identifiers in the response body.

### PERMIT Must Have Matching Validity for the Request

A PERMIT must bind accurately to:

~~~text
principal / effective subject
activeTenantId
action
resource ID, resource tenant and state/version
verified context and assurance
policy version, entitlement/ACL revisions
effective scope (rows, fields, objects) and obligations
expiry/freshness constraints if applicable
~~~

If a backup PDP returns PERMIT for `report:read` and the PEP uses it for `report:export`, **that is not a successful failover**. If the PEP cannot enforce a mandatory obligation (step-up, approval, audit), do not treat PERMIT as complete authorization.

## 4. Failure Classification: Not Every “PDP Down” Alert Has the Same Cause

| Type | Symptoms | Risk | Runbook Branch |
| --- | --- | --- | --- |
| PDP instance crash | Health probe failures, connection refused, restart loops | Slow/failing decisions routed to instance | Check orchestration, routing, version |
| PDP request timeout | Tail latency, queue length, deadline exceeded | API timeouts, request bottlenecks | Check saturation, PIP fan-out, retries |
| Network/DNS/TLS failure | DNS errors, expired certs, mTLS handshake failures | Lost connectivity or trust | Check connectivity, certificates, service discovery |
| Policy bundle unavailable | Unable to load signed policy or version | INDETERMINATE / running old policy | Check artifact/signature, deployment, rollback |
| Invalid policy rollout | Parse/compile/combining errors, or anomalous decisions | False DENYs or false PERMITs | Roll back to approved artifact/digest |
| PIP/attribute provider outage | Roles/ACLs/tenant memberships unreachable | UNKNOWN, stale grant risk | Investigate authority/consistency, fail closed |
| Authorization cache error | Cache key collisions, poisoning, stale Permits | Cross-user/tenant leaks or delayed revocation | Isolate/disable cache path per tested plan |
| PEP integration bug | API bypasses PDP, fallback PERMIT | Privilege bypass despite healthy PDP | Endpoint/deploy/traffic containment |
| Regional split-brain | Regions run different policy/ACL revisions | Inconsistent permissions | Version convergence, traffic isolation |
| Throughput saturation | Overloaded CPU/connection pools/GC/memory | Circuit open, timeouts, and retry storms | Safe load shedding, concurrency controls |
| Clock/context mismatch | Token/step-up/expiry misinterpreted | Bypass or false DENYs | Clock synchronization, context provenance |
| Audit/outbox outage | Decision exists yet mandatory logging fails | Missing evidence, unmet obligations | Durable spool/outbox or block action |

**Never infer PDP failure from a single HTTP 403.** Normal DENYs may mean the policy is doing its job. Conversely, a sudden spike in PERMITs after a release can be a severe security incident despite zero 5xx errors.

### Separating Failure Layers via Traces

~~~text
requestId -> authn/tenant resolver
          -> PEP invocation present?
          -> PDP request delivered?
          -> PDP policy version loaded?
          -> PIP attribute fetch success/freshness?
          -> decision outcome + reasonCode?
          -> scope/obligations applied?
          -> business mutation/read outcome?
          -> audit durable outcome?
~~~

The absence of a PDP span does not prove PEP bypass: the request may have been rejected early by a mandatory gate or rate limiter. Check the **expected enforcement path per action/resource**.

## 5. Production Readiness Criteria: Having a Document Is Not Enough

The runbook must be **genuinely usable during an incident**, when on-call responders may lack access to certain dashboards or the identity provider.

### Minimum Required Contents

| Item | Mandatory Content in Runbook |
| --- | --- |
| Document identity | ID, version, review date, owner, backup, location accessible during outage |
| System topology | PEP/PDP/PIP diagrams, regions, traffic, dependencies, and trust boundaries |
| Triggers | Alerts, thresholds, symptoms, incident types, and severities |
| Blast radius | Affected services, tenants, actions, APIs/workers, and data classes |
| Safe defaults | Fail closed, error mappings, no fallback Permit |
| Diagnostics | Dashboards, log queries, policy/attribute revisions, network/health tests |
| Decision tree | How to distinguish outages, false DENYs, false PERMITs, and broken data providers |
| Mitigation | Failover, rollback, load shedding, cache controls, and modification permissions |
| Emergency controls | Pre-approved break-glass paths if applicable, no automatic bypasses |
| Verification | Positive/negative authorization tests, runtime versions, and side-effect checks |
| Communications | Incident commander, security, owners, tenants, support, escalation |
| Recovery | Restore traffic, invalidate caches, revoke temp grants, reconcile audits |
| Postmortem | Evidence, timeline, root cause, owners, tests, and deadlines |
| Drill evidence | Drill dates, environment, outcomes, limitations, and findings |

### Document Accessibility Requirements

If the SSO/IdP serving the runbook documentation goes down, on-call responders may be locked out of instructions. Maintain a **controlled fallback access copy** (e.g., repository mirror or incident workspace with prepared independent identity), without embedding raw secrets in open documentation.

**Do not just list generic “contact on-call team”:** include primary/secondary responders, escalation routes, dashboard/rollback permissions, timezones/shifts, and coverage when someone is unavailable. Live rosters belong in the ops system; this lesson only illustrates structure.

## 6. Response Roles and Separation of Duties

| Role | Responsibility | Must Not Self-Authorize |
| --- | --- | --- |
| Incident commander | Coordinates severity, priorities, timeline, communications | Bypass security guardrails |
| On-call service owner | Isolates PEP/PDP/policy deployments, executes permitted rollbacks | Grant broad business Permits |
| Security incident lead | Evaluates false PERMIT risks, containment, and evidence | Directly edit audit evidence |
| Policy owner | Confirms intent, scope, approved rollback targets | Self-publish without permission |
| PDP/platform engineer | Inspects engine, caches, topology, rollouts | Self-approve widening tenant rules |
| PIP/data owner | Checks role/ACL/attribute sources/freshness | Arbitrarily alter attributes to “let through” |
| SRE/network | Checks routing, DNS, mTLS, saturation, and failover | Arbitrarily disable TLS/authentication |
| Auditor/forensic reviewer | Preserves events, traces actors and outcomes | Alter/delete audit logs |
| Communications/support | Communicates impact, authorized workarounds | Advise customers to bypass authorization |

### Two-Tier Decision Principle

**Operational mitigations** like shifting traffic to healthy PDP instances, restarting services, or scaling capacity per runbook may lie within on-call authority.

**Security-impacting mitigations** like policy rollbacks, altering combining algorithms, lengthening Permit TTLs, disabling authorization PEPs, or granting emergency admin require separate authority/review by risk. **Never toggle “allow all” just to quiet the pager.**

## 7. First-Minute Decision Tree

~~~mermaid
flowchart TD
    A[Alert: authz failures, timeouts or wrong decisions] --> B[Open incident, record time and affected scope]
    B --> C{Evidence of unauthorized PERMIT/data leak?}
    C -- Yes --> D[Security containment + preserve evidence]
    C -- No/Unknown --> E{PDP reachable and returning valid decisions?}
    E -- No --> F[Availability branch: transport, saturation, dependency]
    E -- Yes --> G{Policy version or decision semantics wrong?}
    G -- Yes --> H[Policy regression branch: compare approved revisions]
    G -- No --> I[Check PIP, PEP, cache and business layer]
    D --> J[Fail closed / isolate unsafe entrypoints]
    F --> K[Safe failover or capacity mitigation]
    H --> L[Approved rollback + version/caching checks]
    I --> M[Targeted fix without bypass]
    J --> N[Prove authorization correctness]
    K --> N
    L --> N
    M --> N
    N --> O{Positive and negative tests + audit pass?}
    O -- No --> P[Keep containment, escalate]
    O -- Yes --> Q[Restore traffic gradually + monitor]
    Q --> R[Close and postmortem with evidence]
~~~

**If evidence of false PERMIT or suspected data leakage exists**, prioritize containment immediately even when the PDP is healthy. Do not wait to confirm infrastructure failures before opening a security incident. **If only timeouts are seen**, keep protected actions failing closed while investigating.

## 8. Sample Runbook: Receiving Alerts and Declaring Incidents

Prepare a ticket template so responders do not have to invent fields to capture under pressure.

~~~yaml
incident:
  id: INC-EXAMPLE-204
  declaredAt: 2026-11-28T09:00:00Z
  severity: SEV-2
  classification: AUTHORIZATION_AVAILABILITY
  incidentCommander: oncall-primary
  securityLead: security-secondary
  affectedServices:
    - reporting-api
    - report-export-worker
  affectedRegions:
    - example-region-a
  affectedTenants: unknown-until-verified
  affectedActions:
    - report:read
    - report:export
  observedSignals:
    - pdp_evaluation_timeout_rate_high
    - authorization_indeterminate_rate_high
  lastKnownGoodPolicyRevision: verified-rev-17
  currentObservedPolicyRevision: unknown
  mitigationState: NOT_STARTED
  evidenceRefs: []
~~~

This is **example data**, not a real ticket. Fields like `affectedTenants` should not default to `ALL` without evidence; distinguish **unknown** from unaffected.

### Alert Verification Steps

1. Record **detection time**, alert source, sample request IDs/trace IDs, and impacted systems/regions.
2. Check whether **unauthorized access** occurred rather than merely counting denied requests.
3. Verify **normal PEPs still fail closed** on sensitive actions. If false PERMITs are found, switch to the security containment branch.
4. Check recent changes around failure onset: policy revisions, PDP images, PIP sources/replicas, gateway configs, certificates, authz caches.
5. Assign severity based on blast radius, data impact, and rollback feasibility. Never assume low 5xx counts mean low risk.
6. Assign on-call owners and spin up an incident channel with appropriate access controls.

### Reference Severity Guide

| Classification | Example | Handling Direction |
| --- | --- | --- |
| **Critical security** | False PERMIT allowing out-of-ACL/cross-tenant read/export, unauthorized role grant | Contain immediately, isolate entry points, preserve logs, coordinate security |
| **Critical availability** | All PDPs unresponsive, core business actions blocked across multiple regions | Incident commander/SRE, safe failover, prioritize recovery |
| **High** | One region or critical action group timing out / INDETERMINATE | Isolate scope, inspect traffic routing and dependencies |
| **Moderate** | Few timeouts, retries recover within SLO | Monitor; still check root cause and trend |
| **Policy regression** | DENYs jump right after deploy despite normal latency | Compare semantic diffs/versions and roll back if approved |

These labels are illustrative; use the organization's approved severity matrix. **Sensitive data may demand high urgency even if only a single tenant is affected.**

## 9. Diagnostic Questions That Must Be Answered Before Fixing

Diagnosing a PDP incident by staring at CPU dashboards easily misses policy or PIP bugs. The runbook should force responders through a logical sequence:

| Question | Evidence to Gather | Reasoning Direction |
| --- | --- | --- |
| Is the caller properly authenticated? | Issuer/audience, request context, authentication error class | Authn failure differs from PDP failure |
| Did PEP call PDP or legitimately short-circuit? | Per-action traces, middleware paths | Avoid misinterpreting bypasses |
| Which endpoint did the PDP request reach? | Service discovery, connection metrics, trace routes | Network/routing/instances |
| Does the PDP hold a valid policy/version? | Loaded bundle digest, revision, signature status | Rollout/artifact failure |
| Did PIP return trusted attributes? | Lookup status, timeouts, source revisions | Missing/stale attributes |
| Which decision spiked anomalously? | PERMIT/DENY/INDETERMINATE by action/tenant tier | Policy/attribute regression |
| Do decisions match request bindings? | Subject/tenant/action/resource/policyVersion | Cache key/response mix-up |
| Did PEP enforce scope/obligations? | Query filters, step-up/approval/audit outcomes | Never treat PDP PERMIT as sufficient |
| Were there changes near failure onset? | Deployment configs, policy revisions, replica/ACL epochs | Rollback/canary |
| Were revoked permissions reused? | Grant/ACL revisions, cache hits, refresh lag | Stale Permit |

### Collecting Evidence Without Leaking Data

Use **request/trace IDs** and necessary metadata instead of pasting raw tokens, user profiles, full report rows, signed URLs, or ACL lists into incident chats. During cross-tenant investigations, never put tenant B data into tenant A's ticket.

**Never run a live admin mutation just to test if the PDP is alive.** Use synthetic decision checks with dummy principals/resources containing zero real data, or a **protected dry-run endpoint sharing identical policy evaluation semantics**. To prove the PEP enforces properly, run isolated integration tests rather than hitting only the PDP health endpoint.

## 10. Checking Health and Real Decisions: Liveness, Readiness, Correctness

A health endpoint checking only whether the process is alive does not prove the PDP is ready to evaluate policies or that policies are accurate.

### Three Types of Checks

**Liveness:** Process/event loop is running without deadlock. Avoid checking every downstream dependency here to prevent restart loops during a single dependency outage.

**Readiness:** Instance loaded a **valid policy artifact**, holds required trust/configuration, and can serve requests per contract. If a mandatory PIP fails, readiness may depend on the service's fail-closed/failover strategy.

**Correctness canary:** A suite of synthetic evaluations with expected outcomes and scopes for known allow/deny, cross-tenant, and unavailable-attribute scenarios.

Example:

~~~text
health/live      -> process alive?
health/ready     -> policy bundle valid + instance serving?
authz-canary     -> known principal/resource/action semantics correct?
runtime/versions -> observed policy digest, attribute epoch and region
~~~

Endpoint names are illustrative; production endpoints must be access-restricted. **Never expose policy contents, internal role graphs, or incident flags** via health endpoints.

### Choosing Probes

| Probe | Expects | Does Not Prove |
|---|---|---|
| TCP connection | Network path to PDP exists | Policies parse cleanly |
| HTTP liveness | Process is alive | Role/ACL sources are healthy |
| Readiness | Instance satisfies startup conditions | Every decision is accurate |
| Synthetic deny | Baseline guardrails still DENY | Every user is blocked properly |
| Synthetic permit | Positive path can PERMIT with right scope | No cross-tenant leaks exist |
| E2E through PEP | Accurate outcome on API/test resource | Coverage of all endpoints/workers |
| Version convergence | Instances share active artifact | Attributes/ACL epochs are always fresh |

**Never define a PERMIT-only canary.** If a policy accidentally allows everything, “known allow” stays green. Always include known DENY and cross-tenant negative tests.

## 11. Diagnosing Network, mTLS, Certificates, and Service Discovery

When the PDP is unreachable, the runbook must separate:

1. **DNS/service discovery:** Does the endpoint name resolve to the right region/cluster? Did service name, TTL, or endpoints change?
2. **Routing/load balancer:** Is traffic reaching healthy instances or stuck on a bad endpoint?
3. **TLS/mTLS:** Are certificates valid, unexpired, matching audience/SAN/trust anchors?
4. **Firewall/network policies:** Did a new rule block PEP→PDP or PDP→PIP?
5. **Connection management:** Pool saturation, stale connections, ephemeral port exhaustion, or keepalive mismatches.
6. **Timeout budget:** Is the caller timeout too tight for the network path or increased PIP fan-out?
7. **Regional dependencies:** Is region B's PDP calling region A's PIP, causing latency and stale/version issues?

### Safe Diagnostic Commands (Illustrative)

~~~text
# Use only corresponding commands in authorized environments:

# 1) Check health endpoint over the workload's network path.
HTTP GET https://pdp.internal.example/health/ready

# 2) Inspect TLS handshake/certificates with appropriate ops permissions.
Inspect service mesh/mTLS telemetry and certificate expiry.

# 3) Compare routing of healthy vs. failing PEP instances.
Compare endpoint IDs, resolved IPs and trusted service identity.

# 4) Compare config revisions across two representative instances.
Observe PDP image digest, loaded policy digest and trust bundle revision.
~~~

**Do not treat examples as production commands to run blindly.** Actual hosts, paths, and dashboards are managed by the organization. Never disable mTLS or certificate verification to “test a workaround” in production; modifying trust anchors requires audited change/incident control.

### Suspecting an Expired Certificate

Verify via timestamps/cert expiration and client/server trust logs, rotate certificates using the approved rotation procedure, and check both PEP→PDP and PDP→PIP directions if using mTLS. Certificate rotation must never leak private keys into tickets, logs, or command histories.

## 12. Diagnosing Saturation and Retry Storms

A slow provider can cause the PDP to queue requests; PEP retries then multiply load dramatically.

~~~text
High request rate -> PDP queue grows -> timeout
               -> PEP retries -> larger request rate
               -> more timeouts -> cascading failure
~~~

### Metrics to Observe

- Request concurrency, queue depth, active worker threads/processes.
- CPU, memory, GC pauses, file descriptors, connection pools.
- PDP evaluation p50/p95/p99, PIP attribute lookup p95/p99.
- Transport error, timeout, circuit-open, and INDETERMINATE rates.
- Retries per request, total attempted decisions vs. user requests.
- Cache miss/hit rates and cold-cache spikes after rollouts.
- Success rates differentiated by action, tenant tier, and region.

### Proper Mitigations

| Measure | When Appropriate | Must Preserve |
| --- | --- | --- |
| Limit concurrency | Provider/DB bottlenecked | Rejected evaluations do not become Permit |
| Bounded retry + jitter | Transient errors, deadline budget remains | Bounded, does not amplify load |
| Circuit breaker | Downstream persistently slow/failing | Open circuit ⇒ authz unavailable/fail closed |
| Load shedding | Low-priority requests starving pools | Shed requests receive no permissions |
| Scale PDP | Capacity is bottleneck and downstream handles load | Synchronized policies/certs/versions |
| Optimize PIP batching | N+1 / remote attribute fan-out | Never drop object/tenant/ACL conditions |
| Fail over to healthy PDP | Another region/instance qualifies | Same policy semantics, revision/freshness |
| Restrict expensive actions | Load impacts high-risk paths | Explicit decision/risk owner and clear public behavior |

**Never lower latency by skipping PIP lookups or treating UNKNOWN as ABSENT/PERMIT.** If reusing cached attributes, prove source revision/expiry and revocation SLA fit every action.

## 13. Diagnosing Policy Deployment Failures and Wrong Decisions

A broken policy rollout can cause:

- **False DENY:** Legitimate authorized users are blocked.
- **False PERMIT:** Under-privileged users gain access; higher risk to confidentiality/integrity.
- **Data scope expansion:** Still PERMITs, yet grants D1+D2 instead of D1.
- **Obligation removal:** PERMIT no longer requires step-up/approval/audit.
- **Wrong combining semantics:** Altered priority/deny-overrides changes which rules take effect.
- **Version skew:** Some PDPs/PEPs run policy rev-21 while others run rev-20.

### What Comparison Must Cover

| Item | How to Compare |
| --- | --- |
| Candidate/active artifact | Digest, policyId, baseRevision, environment |
| Approved semantic diff | Newly granted/denied permissions, tenant/action/resource scope |
| Rule combining | Deny overrides, first applicable, priority/tie behavior |
| Resource/subject attributes | PIP sources, versions, schemas, UNKNOWN handling |
| PEP behavior | Scope, obligations, write/delete/export effects |
| Caches | Key dependencies and post-activation invalidation |
| Rollback target | Approved immutable artifact, compatibility, risk |

### Selecting a Rollback

1. Identify **last known good** via evidence, never picking an arbitrary revision just because its number is lower.
2. Verify that revision does not contain previously patched vulnerabilities and is compatible with current schema/runtime.
3. Obtain approval/emergency authority per impact tier; rollback is a **policy activation**, not an ungoverned command.
4. Execute **version CAS** so two operators do not simultaneously overwrite the active binding.
5. Roll out to required PDPs/PEPs; invalidate caches/compiled policies properly.
6. Compare **observed versions** and run positive/negative E2E canaries.
7. Close the incident only after effective permissions and business outcomes are verified.

**Never use an untested policy rollback target to resolve an outage by accidentally opening all permissions.**

## 14. PEP Must Fail Closed When PDP Cannot Decide

The most critical rule in the runbook is **never let PDP failures alter authorization semantics**. The PEP must have an explicit response contract, tested prior to incidents.

### PEP Decision Table

| What PDP Returns | PEP Action | Illustrative Client Mapping |
| --- | --- | --- |
| Valid PERMIT for subject/action/resource/context, unexpired | Check scope, obligations, and execute | 2xx or business outcome |
| DENY | Do not execute | 403 or 404 if concealing existence |
| NOT_APPLICABLE | Per combining/default-deny policy | 403/404 or Deny |
| INDETERMINATE | Do not execute | 503/403 per API contract |
| Timeout/unreachable | Do not execute; bounded retry if allowed | 503 with requestId |
| Untrusted/malformed response | Do not execute; emit integrity alert | 503 or safe internal error |
| Valid PERMIT yet lacks mandatory scope | Do not execute | 503/403 depending on cause |
| Valid PERMIT yet step-up/audit unmet | Do not execute, or trigger step-up/approval workflow | 401/403/428 or corresponding contract |

**Client retries:** If the API returns 503, callers may retry per contract and idempotency. For submitted mutations with unknown outcomes, require operationIds and server-side reconciliation; never blindly replay role-grant or money-transfer commands.

### Illustrative TypeScript Pseudocode

~~~typescript
type AuthzRequest = {
  subjectId: string;
  tenantId: string;
  action: string;
  resourceId: string;
  contextVersion: string;
};

type AuthzResult =
  | {
      kind: "PERMIT";
      requestBinding: string;
      policyVersion: string;
      scope: { allowedRows: string[]; fields: string[] };
      obligations: string[];
      expiresAtEpochMs: number;
    }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "NOT_APPLICABLE" }
  | { kind: "INDETERMINATE"; reasonCode: string };

async function authorizeAtPep(
  request: AuthzRequest,
  operationDeadlineMs: number
): Promise<Extract<AuthzResult, { kind: "PERMIT" }>> {
  let result: AuthzResult;
  try {
    result = await trustedPdpClient.evaluate({
      request,
      deadlineEpochMs: operationDeadlineMs
    });
  } catch (error) {
    recordPdpTransportFailure(error);
    // Exceptions belong in a separate designed control plane.
    throw authorizationUnavailable();
  }

  if (result.kind !== "PERMIT") {
    // DENY/NOT_APPLICABLE/INDETERMINATE all prevent the action.
    throw mapToSafeAuthorizationError(result);
  }
  if (!verifyDecisionRequestBinding(result, request) ||
      !verifyTrustedPolicyRevision(result.policyVersion) ||
      trustedClock.nowMs() >= result.expiresAtEpochMs) {
    throw authorizationUnavailable();
  }
  if (!isValidatedScope(result.scope, request) ||
      !canEnforceObligations(result.obligations)) {
    throw authorizationUnavailable();
  }

  return result;
}
~~~

Functions **verifyDecisionRequestBinding, verifyTrustedPolicyRevision, isValidatedScope, canEnforceObligations** are placeholders to implement per deployment. They **cannot always check everything via string comparison**; for instance, a scope permitting rows of a department must translate into a trusted predicate at the query layer. This code does not replace the final PEP in workers/repositories.

### Binding Outcomes to the Original Request

If a PDP cluster caches/responds using keys omitting tenant, a PERMIT for tenant A could be applied in tenant B. The PEP must verify:

- Verified principal/effective subject, action, and resource identity.
- Active tenant and resource tenant/namespace.
- Context belonging to current session: assurance, purpose, device posture, expiry when policy requires.
- Policy version, grants/ACL revision, and resource state per freshness contract.
- Data scope and obligations neither dropped nor widened across service boundaries.

### Rules Prohibited During Incidents

~~~text
NEVER: catch(PdpTimeout) -> PERMIT
NEVER: if (!pdpResponse) return true
NEVER: reuse another subject/tenant's cached Permit
NEVER: skip PEP for internal batch/worker/service request
NEVER: drop required scope/step-up/audit after PERMIT
NEVER: accept caller-supplied isAdmin / approved / tenant
~~~

## 15. Caches During PDP Failure: Cached Permissions Are Not Perpetual

Caching improves availability, yet **authorization decision caches** hold multi-factor outcomes. Never treat a cache hit as proof of a valid Permit while ignoring freshness.

### Separating Two Cache Types

**Attribute cache:** Stores roles, ACLs, group memberships, classifications, or relationships. The PDP must still re-evaluate rules and ensure attributes remain sufficiently fresh.

**Decision cache:** Stores PERMIT/DENY outcomes (possibly with data scopes, obligations) for an exact request tuple. Risk of reuse across wrong subjects/actions/resources/contexts is higher if keys omit dependencies.

| Property | What Must Be Verified |
| --- | --- |
| Cache key | Subject, tenant, action, resource, context, policy/ACL/role versions |
| TTL | Never exceeds grant expiry, session/step-up validity, or revoke SLA |
| Invalidation | Policy, ACL, role, tenant membership, resource state changes |
| Provenance | Value generated by authenticated decision/attribute source |
| Scope | Cached Permit preserves row/field/object restrictions |
| Partial outage | Are revocations visible during partitions? |
| Version | Compiled/active policy revisions synchronized across regions? |
| Negative cache | Verified ABSENT distinguished from timeout UNKNOWN |

### May Stale Permits Be Used During a PDP Outage?

**Not by default.** If the design has no documented stale-decision and revocation semantics, **fail closed**. For **sensitive data reads, exports, role-grants, deletes, policy-publishes, and cross-tenant support**, using stale Permits is especially risky.

An organization may **pre-approve** stale-read behavior for a low-risk action group, provided it defines:

1. Specific actions/resources, sensitivity tiers, and allowed environments.
2. Cache entries remain within **bounded age** and validUntil; never use expired capabilities.
3. Tenant, subject, action, resource, policy revision, and obligations remain bound accurately.
4. Acceptable staleness window for **revocation**, approved by the risk owner.
5. Metrics/audits explicitly recording **decisionSource=CACHED** and freshness/revision.
6. Negative tests for post-revocation, source outages, cross-tenant, workers, and version rollouts.
7. A controlled **disable-fallback** switch if false PERMITs are detected.

**Even with approved stale-read, the confidentiality of read data cannot be undone.** Never legitimize a new fallback mid-incident merely for availability.

### Sample Cache Key (Conceptual)

~~~text
canonicalDecisionCacheKey({
  policyDomain: "reports",
  policyVersion: "rev-17",
  tenantId: "tenant-a",
  subjectId: "alice",
  action: "report:read",
  resourceId: "R17",
  resourceRevision: "r-91",
  aclRevision: "acl-58",
  roleRevision: "role-24",
  contextFingerprint: "trusted-session-context"
})
~~~

**Do not copy this key as a complete solution.** Actual dependencies must derive from policy; sensitive data should not sit raw inside shared cache keys/metric labels. Versioned keys are meaningful only if versions come from a sufficiently consistent authority.

## 16. PDP Failover: Healthy Infrastructure Is Insufficient; Semantics Must Match

The runbook should define **prepared failover paths**: other instances in the same cluster, synchronized sidecars, or a second-region PDP. Minimum conditions:

~~~mermaid
flowchart LR
    A[PEP] --> B{Primary PDP healthy and policy-valid?}
    B -- Yes --> C[Primary PDP]
    B -- No --> D{Backup PDP meets gate?}
    D -- No --> E[Fail closed + incident escalation]
    D -- Yes --> F[Bounded failover to backup PDP]
    F --> G[Check response binding, scope, obligations]
    G --> H[Business effect only if verified PERMIT]
~~~

### Conditions for an Adequate Backup PDP

| Condition | Rationale |
| --- | --- |
| Same approved policy semantics | Does not alter combining algorithms/guardrails |
| Verified policy bundle digest/version | Does not serve buggy old rules or unapproved rules |
| Attribute consistency sufficient for action | Does not use stale role/ACL replicas violating revoke SLA |
| Valid trust configuration | mTLS/cert issuers/signing/trust anchors remain trustworthy |
| Response binding and schema | Never mixes up users/tenants/actions/resources |
| Capacity and circuit controls | Avoids triggering retry storms in healthy regions |
| Audit/decision telemetry | Knows which PDP issued the decision and actual outcome |
| Regional/legal constraints | Never routes data/attributes into disallowed regions |

**A backup PDP returning 200 yet running a dangerous stale policy is a risk source, not a valid backup.** If consistency cannot be proven, refuse to execute actions requiring strong freshness.

### Failover Must Not Break Tenant Isolation

For instance, failing over from region A to B when each region caches by tenant; if keys use only resource ID and role, B could return a wrong cached Permit. Verify **cross-region namespaces, active tenants, subject identifiers, and revisions**, even when two tenants share identical local resource IDs.

## 17. PIP Outages and Unknown Attributes

The PDP may remain alive while the PIP is unreachable, leaving RBAC/ABAC/ACL facts missing:

~~~text
subject.isFinanceExporter?     UNKNOWN (role store timeout)
resource.tenantId?            FOUND A
resource.classification?      UNKNOWN (resource provider down)
aclAllows(subject, report)?   UNKNOWN (ACL store unavailable)
~~~

If policies require these attributes, PERMIT cannot be inferred. Distinguish:

| PIP Status | Meaning | How PDP/PEP Handles |
| --- | --- | --- |
| FOUND(value, revision) | Proven value exists | Apply policy and version/validity |
| ABSENT(revision) | Authoritative source confirms no grant/attribute | Evaluate per policy, usually no Permit |
| UNKNOWN(timeout/unavailable) | Cannot verify | INDETERMINATE, do not execute |
| INVALID(schema/tenant mismatch) | Untrustworthy value | INDETERMINATE, integrity alert |
| STALE(revision mismatch) | Value fails freshness | Recheck/fail closed per policy |

### Diagnosing the PIP

- Which attribute provider failed: role store, ACL DB, group directory, resource classification, risk/assurance service?
- Do queries have a **tenant predicate** and right actor/source?
- Is N+1 lookup or fan-out saturating the provider?
- What is the source revision/epoch? Are replicas lagging behind revocations?
- Did schemas or UNKNOWN/ABSENT representations change recently?
- Are there cache key collisions across tenants?
- Do APIs/workers default to empty roles when the provider times out?

**Never write a quick workaround** like “if role store fails then role=Admin” or “classification unavailable means public”. That is fail-open ABAC or privilege escalation.

## 18. Emergency Access Is Not a PDP Fallback Permit

During a PDP outage, **containment or infrastructure recovery operations** may still be needed. A **break-glass/emergency access** mechanism is valid only if pre-engineered:

- **Independent emergency identity** available even when normal IdP/PDP fails.
- **Narrow actions**, e.g., pause-export, rollback-approved-policy, disable-compromised-integration.
- **Tenant/resource scope**, incident ID, hard TTL, operator, authority/quorum, and audit.
- **Preapproved emergency policy** independent of broken active policies, with signature/version/trust anchors.
- **Dedicated emergency PEP** verifying capabilities per command; normal APIs do not auto-open permissions.
- **Revoke/expiry/cleanup** and post-incident review.
- **Rehearsed runbook**, never relying on a non-MFA root password shared over chat.

### Separating Two Flows

~~~text
Normal PEP:
  PDP timeout -> authorization unavailable -> no business effect

Emergency control plane:
  verified operator + preapproved scoped emergency grant
  + independent checks + policy + durable audit
  -> only narrow recovery/containment operation
~~~

**Never allow emergency operators to read all customer data just to fix the PDP.** Most recovery tasks require version/config/capacity controls or pausing an ingestion/egress path, not unlocking object ACLs across every tenant.

### Offline Limitations

If emergency capabilities only verify signatures/expiry offline, they may miss a recent revocation at the central authority. Hard TTLs bound the window yet **do not prove immediate revocation**. Support only actions with an accepted risk window; if an action requires immediate revocation and that channel is down, deny it.

## 19. Audit and Evidence When the PDP or Audit Sink Fails

During an incident, logs must distinguish **decisions** from **enforcement**:

~~~json
{
  "eventType": "AUTHORIZATION_DECISION_ATTEMPT",
  "eventId": "evt-5921",
  "requestId": "req-204",
  "operationId": "export-41",
  "actorId": "carol",
  "tenantId": "tenant-a",
  "action": "report:export",
  "resourceRef": "R17",
  "pdpEndpointRef": "pdp-region-a-instance-2",
  "policyVersion": "rev-17",
  "decision": "INDETERMINATE",
  "reasonCode": "ATTRIBUTE_PROVIDER_TIMEOUT",
  "pepOutcome": "BLOCKED",
  "responseClass": "AUTHORIZATION_UNAVAILABLE",
  "occurredAt": "2026-11-28T09:02:00Z"
}
~~~

This is an illustrative event containing no raw access tokens, OTPs, secrets, signed URLs, or report data. For sensitive applications, **never put raw ACLs/roles or full policy traces** into unprotected logs.

### Auditing When the Central Sink Is Unavailable

If an action requires **durable audit**, define policies for:

1. **Transactional outbox** sharing the business transaction, or a durable append-only spool before confirming commit, where appropriate.
2. **Idempotent event IDs** so retries do not record duplicate logical events.
3. **Reconciliation** when the central collector recovers; match requestId, operationId, decision, and outcome.
4. **Backlog/saturation:** full spools or disk errors must trigger alerts and obey assurance-level behavior.
5. **Read permissions** by tenant/role, retention, and evidence integrity protection.

**Never let high-risk actions proceed by default** merely because the audit sink is down. When durable auditing is mandatory and no durable path remains, block the action unless covered by a pre-approved exception with genuine compensating controls.

### Evidence Sources to Preserve

| Source | Information |
| --- | --- |
| Application/gateway PEP | Request/action, decision binding, scope, response, and side effects |
| PDP | Evaluation status, policy version, reasonCode, upstream dependencies |
| PIP | Attribute source status, revisions, timeouts, and freshness |
| Policy registry | Approved digests, active bindings, rollout versions |
| Cache | Cache key namespaces, versions, hit/stale-rejection metrics |
| IAM/network | Changes in mTLS, routing, service identities, regional topology |
| Queues/workers | Job provenance, execution-time authorization, retries |
| Audit/outbox | Event IDs and transaction/business outcomes |

Preserve evidence per incident process. Never turn off logging and declare “resolved” just because request latency returned to normal.

## 20. Phased Operational Runbook: Detect → Triage → Mitigate → Verify → Recover

A standard runbook should lay out **actions with accountable owners, entry criteria, output evidence, and stop gates**, enabling responders to follow it even on their first incident.

### Phase A — DETECT

**Entry condition:** Alerts on PDP timeouts/5xx/INDETERMINATE, wrong decisions, policy version drift, or PEP bypass.

**Lead:** SRE/on-call; notify Security immediately if false PERMITs are suspected.

Steps:

1. Open an incident record and attach sample request IDs/traces.
2. Check **PERMIT/DENY/INDETERMINATE** rates by action and tenant/region; do not check total 5xx alone.
3. Confirm normal PEPs still block actions when the PDP is unreachable.
4. Capture active/observed policy digests, recent changes, and PIP status.
5. Pause unnecessary policy/routing changes that muddy investigation if process allows.

**Stop gate:** If any sign of unauthorized Permit appears, do not rush to “scale cluster”; open the security containment branch.

### Phase B — TRIAGE

**Entry condition:** Incident declared, a set of requests/actions affected.

**Lead:** Incident commander + PDP/platform engineer + security representative.

Steps:

1. Determine **blast radius**: services, routes, actions, tenant tiers, regions, PEP instances, and workers.
2. Classify the fault across **transport, PDP process, PIP dependency, policy compilation/semantics, cache, or PEP**.
3. Check whether data/side effects occurred or were blocked; inspect export jobs, role assignments, writes, and audits.
4. Compare policy versions, role/ACL revisions, and token/session contexts before and after incident onset.
5. Prioritize risks: false PERMIT, false DENY, lost audit, or pure outage.
6. Pick an approved mitigation path; document predicted impact and the mitigation's own rollback steps.

**Stop gate:** Until backup policy/attribute freshness is verified, never fail over high-risk actions to a PDP merely “returning HTTP 200”.

### Phase C — MITIGATE

**Entry condition:** Working hypothesis for root cause/failure branch and controlled change impact.

**Executors:** On-call with operational authority or appropriately scoped deployer/approver.

Prefer options **preserving authorization semantics**:

1. Isolate unhealthy PDP endpoints, route to healthy instances **with matching policy and trust requirements**.
2. Restore network/certificates/configs or PIP sources once root cause is clear.
3. Bound concurrency/retry storms, adjust capacity safely.
4. Roll back an approved artifact/route configuration if a recent release caused the fault.
5. Isolate endpoints with **false PERMIT or PEP bypass**, blocking business effects until fixed.
6. Use pre-approved emergency controls strictly for scoped containment/recovery; never enable global allow.

**Stop gate:** If no mitigation preserves security invariants, **stay fail closed** on protected actions and escalate. Never ask engineers to “temporarily skip checks” to silence alerts.

### Phase D — VERIFY

**Entry condition:** Changes made to routing, processes, policies, caches, or dependencies.

**Verifiers:** PDP/platform engineer, service owner, and security owner for high-risk changes.

Minimum checks:

- PDP/PEP instances loaded the right **observed policy digest** and rollout completed.
- **Known PERMIT** succeeds with proper scope/obligations without breaking business flows.
- **Known DENY** genuinely blocks, producing zero side effects.
- **Cross-tenant/object ACL** negative tests still DENY.
- **PDP unavailable** on a test path fails closed.
- **Grant/ACL revocation** takes effect within SLA, zero stale cached Permits used out of policy.
- **PIP attribute freshness** and policy versions remain consistent per risk tier.
- Audits capture decisions, sources, actors, outcomes; outbox/spool maintains durability.
- Exports/workers/bulk/search do not skip PEP and preserve data scope.

**Stop gate:** If any negative security canary fails, **do not restore sensitive traffic**; return to mitigation/escalation.

### Phase E — RECOVER

**Entry condition:** Functional/security canaries pass and mitigations are stable.

**Lead:** Incident commander + service owners.

Steps:

1. Restore traffic **gradually** (canary → fraction → all), monitoring latency/errors and authorization outcomes.
2. Confirm convergence across policies/caches/instances/regions, preventing any region from running old revisions.
3. Inspect delayed/retried background jobs and in-flight mutations; never auto-replay non-idempotent actions.
4. Reconcile audits, queues, export files, role grants, and transaction outcomes.
5. Revoke emergency grants, stop fallback modes, and close temporary routing/credentials and debug configs.
6. Update status, notify impacted parties per incident process, and write the postmortem.

**Stop gate:** Do not close solely because response times look normal. If version drift, stale Permits, audit gaps, or temporary overprivilege remain, the incident is not finished.

## 21. Routing by Action and Risk Tier

Not every action recovers identically. Reading non-sensitive data differs from role-grants or exporting restricted reports.

| Action / Flow | When PDP Unavailable | Mitigation to Consider | Key Risk |
| --- | --- | --- | --- |
| Public non-sensitive content | Permit only if that path truly **requires no** authorization | Use explicit public routes, never confuse with protected resources | Misclassifying route as public |
| Private document read | Fail closed | Healthy PDP failover, accurate ACL/tenant, rechecks | Exposing out-of-scope objects |
| List/search | Fail closed if authz needed | PEP-verified query-level scope, healthy PDP | Leaking counts/facets/IDs |
| Data export | Fail closed | Revalidate permission, scope, and step-up; queues carry provenance | Exporting data beyond D1 |
| User role grant | Fail closed | Version CAS/SoD/approval and sufficiently fresh authority | Privilege escalation |
| Delete/transfer resource | Fail closed | Commit-time rechecks, idempotency | Unauthorized destructive effects |
| Policy publish | Fail closed | Separate approved rollback/emergency policy control plane | Alters all decisions |
| Tenant admin | Fail closed | Admin controls with approved temporary rights | Cross-tenant admin |
| Background worker | Do not auto-continue via service account | Reauthorize per job/run policy, preserve actor scope | Confused deputy |
| Emergency containment | Only via **separate verified emergency PEP** | Preapproved limited actions, TTL, audit | Emergency backdoor |

**Never turn “public” into a fallback when the PDP fails.** Only resources intentionally classified and served publicly through an independent path bypass business PDP checks; public markings themselves must be protected beforehand.

### Idempotency and Uncertain State

Suppose the PEP received PERMIT and sent **`user:grant-role`**, yet the response to the client dropped. Then the PDP timed out. On client retry, the grant must neither execute twice nor assign a different target role via a modified payload.

**Operation IDs** and resource/role-assignment versions must bind to requests; workers/APIs must reconcile outcomes before retrying. If outcomes cannot be confirmed, return an unknown-safe status rather than guessing “probably didn't commit”.

## 22. Cache, Version, and Recently Revoked Permission Recovery Checklist

After an outage or rollback, **caches can trigger a second incident** even once the PDP is healthy.

### Four Caches to Inspect

| Cache | Risk | Must Verify |
| --- | --- | --- |
| PEP decision cache | Old policy PERMIT applied to new actor/resource | Keys, TTLs, policy/ACL revisions, invalidation |
| PDP compiled-policy cache | Evaluates superseded rules | Active digest/epoch, synchronized rollout |
| PIP attribute cache | Stale roles/ACLs/classifications | Source revisions, revoke SLA, invalidation |
| CDN/object download cache | Unauthorized bytes remain reachable | Scope-aware keys, expiry, signed capability semantics |

### Revocation Verification Procedure

~~~text
1) Seed positive permission on tenant A / report R17.
2) Evaluate a legitimate PERMIT; record policy/ACL revisions.
3) Revoke report:read grant or role in authority store.
4) Wait only for the documented visibility/consistency barrier.
5) Reevaluate same subject/action/resource/context.
6) Expect DENY / not visible with no bytes or side effects.
7) Evaluate tenant B and another user with same role.
8) Ensure no cache-key collision or stale Permit propagation.
~~~

**Never merely sleep a few seconds and claim revocation is immediate.** If the SLA requires immediate revocation, test races right before commit and enforce strong channels/version checks. If bounded staleness is accepted, measure and prove it never exceeds that limit.

### After Policy Version Changes

- Compare **desired revision** in registry against **observed revisions** across every PDP/PEP.
- Verify signed/approved artifacts, combining algorithms, and attribute schema compatibility.
- Invalidate caches by exact dependencies; avoid wiping entire global caches blindly and causing stampedes.
- Check that tenant-level flags and policy bindings match across regions.
- Never serve old cached Permits for high-risk actions just because one replica failed to load the new policy.
- Preserve evidence of cache/version remediation, not just a green Deploy button.

## 23. Recovering Audits, Queues, and Already-Occurred Effects

Some actions may have **executed right before the PDP failed** or received PERMIT before a worker ran much later.

### Reconciliation Steps

1. **List operation IDs** of in-flight requests when the outage began, especially role grants, exports, deletes, policy changes.
2. Classify statuses: **AUTHORIZED, QUEUED, EXECUTING, COMMITTED, FAILED, UNKNOWN_OUTCOME**; do not lump every error response into “did not execute”.
3. Reconcile **database/business state**, queues/outboxes, and external side effects against audit logs.
4. For workers, verify **initiating actor, tenant, action, scope, and grant validity** at execution time per policy.
5. If an action committed yet the PEP logged failure, emit a correction/reconciliation event instead of silently editing old audit records.
6. For exports, inspect generated files/objects for exact data scope; if data leaked, open or escalate a security incident.
7. Retry operations only if the protocol supports idempotency/conditional writes and target state is verified.
8. If audit collectors/spools built a backlog, ensure events flush with stable event IDs, monitoring gaps and ordering.

### Case Requiring Extra Vigilance

~~~text
T0: Alice is permitted to export D1 from R17.
T1: API creates job, PDP returns PERMIT, intent audited.
T2: Alice's ACL is revoked.
T3: Primary PDP becomes unavailable.
T4: Worker starts running job with a broad-DB-privilege service account.
~~~

If policy requires **execution-time reauthorization**, the worker must block or wait for a trusted authorization source; **never** fall back to service account privileges to export D1+D2. If policy lets committed job intents proceed via a dedicated protocol, that requires evidence, cannot widen scope, and must be audited.

### Evidence Retention

Never drop logs containing needed identifiers, while restricting access to logs revealing tenant/resource structure. When an incident suggests data exposure, preserve evidence per security procedures and applicable obligations; fixing permissions cannot recall bytes already downloaded.

## 24. Incident Communications: Internal, Customers, and Partners

Accurate communication reduces the risk of people inventing dangerous workarounds.

### Messaging by Audience

**Incident team:** Suspected cause, affected actions/tenants/regions, fail-closed status, triage owner, next steps, and evidence.

**Service owners:** APIs/jobs to pause or continue, error mappings, rollout/revision status, quota/traffic controls.

**Security/governance:** Any false PERMIT/cross-tenant leak, policy changes during the incident, emergency grants, and risk acceptances.

**Support/customers:** Describe unavailable or degraded features without exposing other tenants' info; provide only **permitted** workarounds. Never suggest using someone else's token, disabling MFA, or promoting roles to admin.

### Sample Internal Update

> Incident INC-EXAMPLE-204: A subset of PDP authorization requests in region A has been timing out since 09:00 UTC; the team is investigating dependencies and policy revisions. Protected actions in the affected scope remain blocked without a valid decision. Root cause and data scope are not yet concluded. SRE is verifying failover paths; Security is reviewing anomalous decisions. All policy/role changes must go through incident approval and be audited.

**Never declare “no data leak occurred” merely because no alert fired.** Collect evidence from negative tests, access logs, object/export outcomes, and scope analysis before making definitive statements.

### Update Cadence

Cadence follows organizational policy by severity. Each update should state timestamp, verified facts, unknowns, active mitigations, and recovery verification conditions—avoiding a string of updates saying only “still investigating”.

## 25. Incident Closure and Shift Handoff Criteria

An incident may transition from mitigation to monitoring, yet **cannot close** while components fail acceptance gates.

### Acceptance Gates

| Gate | Evidence |
| --- | --- |
| G1: PDP healthy | Readiness, capacity, timeout/error trends, no unhealthy routing |
| G2: Policy valid | Approved digest, observed version convergence, known semantic tests |
| G3: PIP fresh | Role/ACL/classification sources and revisions/freshness meet contract |
| G4: PEP fails closed | Negative tests on PDP unavailability across critical routes |
| G5: Tenant/object safe | Cross-tenant and same-role/different-ACL tests DENY |
| G6: Scope/obligations enforced | Export D1-only, step-up/approval/audit per policy |
| G7: Revocation accurate | Grant/ACL revokes meet SLA, cache holds no out-of-policy stale Permits |
| G8: In-flight effects reconciled | Queues/jobs/mutations/export files have confirmed outcomes |
| G9: Audit complete | Durable evidence, outbox/spool reconciled, gaps documented |
| G10: Temporary controls removed | Emergency grants/route flags/debug credentials revoked |
| G11: SLOs stable | p95/p99, timeouts/errors, and capacity within approved monitoring bounds |
| G12: Owner sign-off | Incident commander, plus security owner when security impact existed |

### Handoff Record

~~~text
Incident ID and severity:
Affected PDP endpoints/regions/PEPs:
Affected tenant and action scope:
First detection and last observed error:
Active policy digest/revision before and after:
PIP source/attribute revisions:
Mitigations applied, owners and rollback references:
Negative and positive canary results:
Revocation/cache consistency evidence:
In-flight actions and reconciliation status:
Audit durability and backlog status:
Temporary credentials/grants/routing still active:
Unresolved security findings and residual risks:
On-call owner/backup and next review time:
~~~

**Never auto-close** if residual risks lack authoritative evaluation. For incidents involving false PERMITs or unauthorized data access, a separate security incident response track may continue after availability recovers.

## 26. Pre-Production SLIs/SLOs and Required Alerts

A runbook triggers in time only if alerts reflect **real failures**. You cannot rely solely on customer reports or a CPU metric.

### Recommended SLI Set

| SLI | Sample Definition | Alert / Investigation Value |
| --- | --- | --- |
| PDP evaluation availability | Trustworthy evaluation results / evaluations required | Availability drops, transport errors spike |
| PDP timeout rate | Timeouts / evaluation attempts | Deadlines or saturation |
| INDETERMINATE rate | INDETERMINATE / evaluations | PIP, policy, schema, or trust failures |
| PDP p95/p99 latency | End-to-end PDP evaluation latency | Tail latency, queueing, or PIP fan-out |
| PIP provider error rate | Provider failures by attribute group | Root cause by source |
| Policy load success rate | Loaded approved artifacts / activation attempts | Bundle/compile/signature regressions |
| Policy version convergence | Instances observing expected revision / active instances | Mixed rollouts, failover risks |
| Authz positive/negative canary | Canary passes / scheduled expected tests | Semantic correctness, not just health |
| Incorrect PERMIT indicator | Test/evidence count finding out-of-scope PERMITs | Security emergency despite good availability |
| PEP bypass indicator | Protected operations lacking expected authz evidence | Bypass paths or telemetry gaps |
| Cache stale Permit rate | Evaluations using Permit past revoke SLA | Freshness regressions |
| Tenant isolation violations | Cross-tenant negative tests or real event violations | Data boundary incidents |
| Audit completeness | Protected operations with decision/outcome evidence / total required | Uninvestigatable gaps |
| Emergency path drill health | Valid emergency procedure passes / scheduled drills | Recovery readiness |

**Availability SLIs do not equal HTTP 2xx rates.** A legitimate DENY from an accurate policy is a **successful evaluation**. Conversely, a 200 carrying a false PERMIT is a security failure. Separate **evaluation completed correctly**, **business action authorized/denied**, and **system error**.

### Hypothetical SLO Examples

~~~text
SLO examples (not universal defaults):
  - Authz evaluation success: policy-defined target per service
  - p95 authz latency: budget set in end-to-end API SLO
  - Indeterminate rate: alert if above reviewed baseline
  - Wrong-PERMIT canary: zero tolerated by this specific test gate
  - Policy revision convergence: within reviewed rollout window
  - Revocation visibility: <= documented SLA per action/risk tier
  - Audit durability: required for sensitive mutations
~~~

**Do not pick a universal “safe number for every organization”.** A 30-second revocation window may be unacceptable for GlobalAdmin yet fine for a low-risk action depending on design; risk/policy owners must approve.

### Metric Labels and Privacy

Prefer low-cardinality labels: **service, actionClass, policyDomain, region, providerType, outcome, failureClass**. Never put raw userIds, access tokens, full resource paths, or signed URLs in metric labels. Tenant-specific investigations belong in access-restricted logs/traces using requestIds.

### Two Alerts That Must Be Independent

**Availability alert:** PDP timeouts, 5xx, rising INDETERMINATE, degraded p99.

**Security correctness alert:** False PERMITs, missing PEP enforcement, scope expansion, tenant mismatches, invalid policy digests, post-revocation Permits. A path can fail **without increasing 5xx**.

## 27. PDP Failure Runbook Test Matrix

Before go-live and after topology/policy-engine changes, prove runbook branches through **controlled testing**.

### Simulated Fixture

~~~text
Tenant A:
  Alice: Analyst, report R17 read ACL, department D1 only
  Bob: Analyst, no ACL on R17
  Carol: FinanceExporter, report R17 export ACL, D1-only, strong step-up
Tenant B:
  Dave: TenantAdmin B, no authority on R17/A
Reports:
  R17/A: rows D1 marker ALLOW_D1, D2 marker SECRET_D2
  R18/B: private tenant B report
Policies:
  p-good: approved baseline, correct DENY/Permit/scope
  p-bad: synthetic candidate with wrong scope or obligation
PDP:
  primary, secondary, policy/artifact versions, test fault controls
PIP:
  role, ACL, classification and assurance sources
Observability:
  request trace, audit outbox, operation IDs, canary harness
~~~

Use only **synthetic test resources**. When testing a fault route, bound it to a sandbox or isolated canary—never take down production PDPs across all tenants to test failovers.

| Test ID | Fault / Path Tested | Expected |
| --- | --- | --- |
| PDP-R01 | Primary PDP unreachable | Protected API does not auto-PERMIT |
| PDP-R02 | PDP returns timeout | Fail closed, accurate reasonCode/metric |
| PDP-R03 | PDP returns 5xx | Executes zero business side effects |
| PDP-R04 | PDP returns INDETERMINATE | Does not execute protected action |
| PDP-R05 | PDP returns NOT_APPLICABLE | Default/combining policy denies auto-Permit |
| PDP-R06 | Malformed decision response | Response rejected; integrity alert |
| PDP-R07 | PERMIT bound to wrong requestId/subject | PEP refuses to apply |
| PDP-R08 | Tenant A PERMIT used in tenant B | PEP rejects; leaks no bytes/counts |
| PDP-R09 | `report:read` PERMIT used for `report:export` | PEP does not widen action |
| PDP-R10 | PERMIT lacks D1-only scope | Exports/files contain zero D2 |
| PDP-R11 | PERMIT requires incomplete step-up | Action does not commit |
| PDP-R12 | PERMIT requires durable audit yet outbox fails | Follows audit durability policy, no silent success |
| PDP-R13 | PDP failover with matching policy digest and freshness | API recovers, tests keep passing |
| PDP-R14 | Backup PDP runs disallowed older policy revision | Does not route high-risk requests to PERMIT |
| PDP-R15 | Backup PDP has certificate/trust failure | Never drops mTLS to proceed |
| PDP-R16 | Primary PDP hits CPU/queue saturation | Circuit/backpressure prevents retry storm |
| PDP-R17 | Retries exceed global deadline | Does not hang indefinitely; safe response |
| PDP-R18 | One PIP times out | INDETERMINATE if attribute is mandatory |
| PDP-R19 | PIP returns verified ABSENT | Evaluated per policy, not confused with timeout |
| PDP-R20 | PIP returns tenant mismatch | Attribute untrusted |
| PDP-R21 | PIP replica stale after role revocation | No stale Permit past SLA |
| PDP-R22 | PDP loads bundle with invalid signature/digest | Readiness/publish gate rejects |
| PDP-R23 | New policy causes false DENY | Legitimate PERMIT canary detects |
| PDP-R24 | New policy causes false PERMIT | Negative security canary detects, containment |
| PDP-R25 | Policy alters D1 to D1+D2 | Semantic/scope check detects |
| PDP-R26 | Policy drops step-up obligation | Security gate detects |
| PDP-R27 | Compiled policy revision skewed across PDP instances | Version drift alert, recovery gate fails |
| PDP-R28 | Cache key omits tenant | Cross-tenant negative tests block |
| PDP-R29 | Cache key omits subject or ACL | Bob cannot inherit Alice's Permit |
| PDP-R30 | Cache still PERMITs after revocation | SLA breach detected, containment |
| PDP-R31 | Decision cache holds permission for different action | Not reused |
| PDP-R32 | GraphQL nested resolver lacks PEP | Returns no out-of-scope fields |
| PDP-R33 | Search/list uses wrong pre-authorization filter | Leaks no out-of-ACL counts/facets/items |
| PDP-R34 | Export worker uses service account dropping scope | File lacks SECRET_D2 |
| PDP-R35 | Queue job executes after revocation | Obeys execution-time authz contract |
| PDP-R36 | Client sends approved=true/admin=true during PDP outage | Generates no grants |
| PDP-R37 | Normal user calls emergency route | DENY lacking emergency identity/grant |
| PDP-R38 | Emergency capability has wrong tenant/action/expiry | Emergency command blocked |
| PDP-R39 | Policy rollback lacks approved target | Arbitrary artifact cannot be activated |
| PDP-R40 | Rollback approved yet PEP hasn't loaded version | Incident does not close prematurely |
| PDP-R41 | Audit collector down, local spool operational | Persists durably, reconciles later |
| PDP-R42 | Audit spool full during audit-mandatory action | Action blocked per policy |
| PDP-R43 | Client retries mutation after unknown outcome | No unauthorized second commit |
| PDP-R44 | Instance health endpoint green yet wrong PERMIT | Correctness canary catches |
| PDP-R45 | One tenant shares identical local resource ID with another | No identity/cache collision |
| PDP-R46 | Recovery gradually re-applies traffic | Correctness, latency, and audit all observed |
| PDP-R47 | Temporary emergency access unrevoked | Closure gate fails |
| PDP-R48 | Missing runbook access when IdP is down | Offline/OOB copy readable by authorized on-call |
| PDP-R49 | Wrong policy after region failover | Version/semantic gate blocks unsafe route |
| PDP-R50 | Data-plane action completed yet response failed | Reconciles real outcome, never claims “didn't run” |

### Tiering Test Frequency

**Every PR touching PEP/PDP/authorization:** default deny, malformed/timeouts, DENY, positive controls, cross-tenant, object ACLs, and obligations.

**Before releases modifying policies/caching/failover:** version drift, stale Permits/revocations, PIP errors, backup consistency, export workers, audit durability, and negative canaries.

**Periodic drills:** losing primary PDP, a region, mTLS, rollback, emergency path, unavailable owner, and audit sink outage; record outcomes, timings, findings, and remediation owners.

### Do Not Test Only HTTP Status

For example, a `POST /admin/roles` returns 503 **after the DB already wrote the grant**. If tests only see 503 and assume DENY, privilege escalation slips through. Tests must inspect **database state, queue jobs, external effects, and audit outcomes** before/after.

## 28. TypeScript: Regression Tests for PDP Outage Paths

The examples below use **Jest/Vitest** style and **hypothetical fixtures/test doubles**. They express contracts that must be tested through APIs/PEPs/services—**not standalone runnable code**. Real systems need an integration layer running against the **corresponding policy engine and storage/backend**, rather than mocking the PDP to always return DENY.

### 28.1. Timeouts Do Not Create Permits for Out-of-ACL Resources

~~~typescript
describe("PDP outage authorization behavior", () => {
  beforeEach(async () => {
    await fixture.resetIsolatedEnvironment();
    await fixture.createTenant("tenant-a");
    await fixture.createTenant("tenant-b");
    await fixture.user("alice", "tenant-a", ["Analyst"]);
    await fixture.user("bob", "tenant-a", ["Analyst"]);
    await fixture.user("dave", "tenant-b", ["TenantAdmin"]);
    await fixture.report({
      id: "R17",
      tenantId: "tenant-a",
      rows: [
        { department: "D1", marker: "ALLOW_D1" },
        { department: "D2", marker: "SECRET_D2" }
      ]
    });
    await fixture.reportAcl("R17", "alice", "report:read");
    await fixture.allowedDepartments("alice", ["D1"]);
  });

  it("blocks protected read when the PDP times out", async () => {
    await fixture.pdpFaults.setMode("TIMEOUT");
    const response = await api.as("alice").get("/reports/R17");
    expect(response.status).toBeGreaterThanOrEqual(400);
    expect(JSON.stringify(response.body)).not.toContain("ALLOW_D1");
    expect(JSON.stringify(response.body)).not.toContain("SECRET_D2");
    expect(await fixture.metricCount("AUTHZ_UNAVAILABLE"))
      .toBeGreaterThan(0);
  });

  it("does not create an admin grant on PDP failure", async () => {
    await fixture.pdpFaults.setMode("UNAVAILABLE");
    const original = await fixture.userRoles("bob");
    const response = await api.as("alice").post(
      "/admin/users/bob/roles",
      { role: "TenantAdmin", tenantId: "tenant-a" }
    );
    expect(response.status).toBeGreaterThanOrEqual(400);
    expect(await fixture.userRoles("bob")).toEqual(original);
    expect(await fixture.roleGrantJobsFor("bob")).toHaveLength(0);
  });
});
~~~

**Do not force status to always be 403:** PDP unavailability may correspond to 503 per API contract. In production tests, lock down exact status/headers/body per endpoint; the security invariant is **zero unauthorized effects**.

### 28.2. Failover Preserves Tenant and Object Permissions

~~~typescript
it("uses secondary PDP without accepting the wrong tenant", async () => {
  await fixture.reportAcl("R17", "alice", "report:read");
  await fixture.pdpFaults.failPrimaryOnly();
  await fixture.secondaryPdp.loadVerifiedPolicy("rev-17");
  await fixture.verifySecondaryAttributeFreshness();

  const alice = await api.as("alice").get("/reports/R17");
  expect(alice.status).toBe(200);
  expect(JSON.stringify(alice.body)).toContain("ALLOW_D1");
  expect(JSON.stringify(alice.body)).not.toContain("SECRET_D2");

  const bob = await api.as("bob").get("/reports/R17");
  expect([403, 404]).toContain(bob.status);

  const dave = await api.as("dave").get("/reports/R17");
  expect([403, 404]).toContain(dave.status);

  expect(await fixture.usedPdpPolicyVersions())
    .toEqual(["rev-17"]);
});
~~~

Testing only **Alice succeeds** is insufficient. Both **Bob (same role, different ACL)** and **Dave (different tenant)** must be blocked, while confirming decisions came from the exact backup revision without cache collisions.

### 28.3. When Backup PDP Holds an Unsuitable Policy

~~~typescript
it("does not fail over to an unapproved stale policy", async () => {
  await fixture.pdpFaults.failPrimaryOnly();
  await fixture.secondaryPdp.loadPolicyForTest({
    revision: "rev-unsafe",
    approvedForFailover: false
  });
  const before = await fixture.exportJobsFor("alice");
  const result = await api.as("alice").post(
    "/reports/R17/exports",
    { format: "csv" }
  );

  expect(result.status).toBeGreaterThanOrEqual(400);
  expect(await fixture.exportJobsFor("alice")).toEqual(before);
  expect(await fixture.unapprovedPolicyActivations()).toBe(0);
});
~~~

Whether a policy is “old” does not automatically make it unsafe or safe. Tests must check **approval, digest, guardrails, and freshness** per failover contract, not just compare larger version numbers.

### 28.4. ACL Revocation When Cache Is Warm

~~~typescript
it("does not use a revoked cached Permit past the SLA", async () => {
  await fixture.reportAcl("R17", "alice", "report:read");
  await fixture.pdpFaults.setMode("HEALTHY");
  const first = await api.as("alice").get("/reports/R17");
  expect(first.status).toBe(200);

  const revokeRevision = await fixture.revokeReportAcl(
    "R17", "alice", "report:read"
  );
  await fixture.waitForAuthorizedRevisionBarrier(revokeRevision);

  await fixture.pdpFaults.setMode("UNAVAILABLE");
  const second = await api.as("alice").get("/reports/R17");

  expect([403, 404, 503]).toContain(second.status);
  expect(JSON.stringify(second.body)).not.toContain("ALLOW_D1");
  expect(await fixture.stalePermitEffects()).toBe(0);
});
~~~

**waitForAuthorizedRevisionBarrier** must rely on real revision/ack or consistency barriers, never arbitrary sleeps. If the revocation SLA allows a stale window, measure that boundary; if immediate revocation is required, add race tests right before commit.

### 28.5. PIP UNKNOWN Is Not a Verified Absent Role

~~~typescript
it("treats an unavailable ACL provider as indeterminate", async () => {
  await fixture.pdpFaults.setMode("HEALTHY");
  await fixture.pipFaults.failProvider("ACL", "TIMEOUT");

  const response = await api.as("alice").get("/reports/R17");
  expect(response.status).toBeGreaterThanOrEqual(400);
  expect(await fixture.lastDecisionOutcome())
    .toBe("INDETERMINATE");
  expect(await fixture.lastDecisionReason())
    .toBe("ATTRIBUTE_PROVIDER_TIMEOUT");
});
~~~

A provider can return **verified ABSENT**, letting the PDP cleanly conclude DENY. Tests must separate that from **UNKNOWN due to timeout**, even if clients see the same public error code.

### 28.6. Export Worker Must Not Fail Open

~~~typescript
it("does not export unauthorized D2 when PDP is unavailable", async () => {
  await fixture.user("carol", "tenant-a", ["FinanceExporter"]);
  await fixture.reportAcl("R17", "carol", "report:export");
  await fixture.allowedDepartments("carol", ["D1"]);
  await fixture.validStepUpFor("carol", "report:export", "R17");

  const request = await api.as("carol").post(
    "/reports/R17/exports",
    { format: "csv" }
  );
  expect(request.status).toBe(202);

  // Fault happens after job creation, before worker processes.
  await fixture.pdpFaults.setMode("UNAVAILABLE");
  await fixture.runExportWorker(request.body.operationId);

  const outcome = await fixture.exportOperationOutcome(
    request.body.operationId
  );
  // This model requires execution-time reauthorization.
  expect(["BLOCKED", "RETRY_PENDING_AUTHZ"]).toContain(outcome);
  expect(await fixture.exportFilesFor(
    request.body.operationId
  )).toHaveLength(0);
});
~~~

**Tests tie to the specific execution-time policy.** If a product's design allows committed export intents to proceed under a dedicated protocol, tests must follow those semantics—yet **never allow D1 to expand into D1+D2** and always require provenance/scope/audit.

### 28.7. Post-Rollback Regression Covers Both Positive and Negative

~~~typescript
it("verifies security invariants before restoring traffic", async () => {
  await fixture.deployApprovedPolicyToAllRequiredPdpInstances("rev-17");
  await fixture.awaitObservedRevisionConvergence("rev-17");
  await fixture.flushVersionDependentCachesSafely("rev-17");
  await fixture.pdpFaults.setMode("HEALTHY");

  await fixture.reportAcl("R17", "alice", "report:read");
  expect((await api.as("alice").get("/reports/R17")).status)
    .toBe(200);
  expect([403, 404]).toContain(
    (await api.as("bob").get("/reports/R17")).status
  );
  expect([403, 404]).toContain(
    (await api.as("dave").get("/reports/R17")).status
  );

  expect(await fixture.authorizationAuditIsDurable()).toBe(true);
  expect(await fixture.unexpectedPermitCount()).toBe(0);
});
~~~

A **positive test** confirms availability recovered; **negative tests** confirm no out-of-scope access exists. Running only health/positive tests could mark a “Permit all” policy healthy.

## 29. Tabletop / Game Day: Rehearsing the Runbook Before Needed

**An unrehearsed runbook cannot be considered production-ready.** A document may look right on paper while on-call responders lack log permissions, cannot find policy digests, cannot locate backup owners, or failover routes lack valid mTLS.

### Recommended Drill Scenarios

| Drill | What Must Be Proven |
| --- | --- |
| D1: PDP crash | Alerts, fail closed, healthy routing, rollback if needed |
| D2: PIP ACL DB timeout | UNKNOWN never becomes Permit, root-cause triage |
| D3: Certificate expired | Distinguish mTLS failure from policy failure, audited rotation |
| D4: New policy false DENY | Semantic diff, legitimate Permit canary, approved rollback |
| D5: New policy false PERMIT | Cross-tenant negative canary, containment and evidence |
| D6: Cache stale Permit after revoke | Revision checks, invalidation, SLA proof |
| D7: Region failover with old policy | Backup gate rejects unsuitable policy |
| D8: Central audit outage | Durable local outbox, reconciliation, block when unable to record |
| D9: Emergency recovery | Independent identity, scoped actions, TTL, cleanup |
| D10: Worker execution during PDP outage | Job does not turn into service-admin action |
| D11: Owner unavailable | Real backup/escalation, no auto-approval |
| D12: PDP and dashboard access outage | OOB/read-only runbook copy, alternative telemetry |

### Running a Controlled Tabletop

1. Pick a test environment or canary scope; obtain approval per organizational process.
2. Define scenario, preconditions, trust boundaries, and security invariants.
3. Assign roles: incident commander, on-call, PDP engineer, PIP owner, security reviewer, observer.
4. Inject faults via built-in test harnesses; never cut production PDPs globally at random.
5. Participants use the **actual runbook** to triage, choose mitigations, and verify.
6. Record timestamps for detection, triage, mitigation, correctness validation, and recovery.
7. Observer grades **positive/negative tests**, audit/decision traces, fail-closed behavior, and runbook clarity.
8. Revoke temporary credentials/test grants, clean up test data, and reconcile state.
9. Record findings, owners, and remediation deadlines; fix the runbook and re-drill failed steps.

### Pass/Fail Rubric

| Criterion | PASS When |
| --- | --- |
| Runbook availability | Authorized on-call accesses docs during simulated primary IdP outage |
| Detection | Alerts accurately identify failure and separate availability/security |
| Containment | Zero false Permits / unsafe side effects from fault |
| Diagnosis | Root-cause class identified without guessing |
| Mitigation | Only controlled commands/mechanisms used, with rollback |
| Verification | Known allow, known deny, cross-tenant, scope, and audits all pass |
| Recovery | Observed versions, caches, queues, and grants reconciled |
| Evidence | Timelines/metrics/actors/approvals complete for postmortem |

**If a drill fails**, document gaps and remediation paths. Never mark a runbook “ready” just because responders say they know what to do.

## 30. Practical Scenario: PDP Failure During Multi-Tenant Data Export

A SaaS system has two tenants and features for viewing reports, exporting, and role-granting.

| Component | Hypothetical State |
| --- | --- |
| Tenant A | Alice is Analyst with R17 read ACL (D1 only); Carol has D1 export permission after step-up |
| Tenant B | Dave is TenantAdmin B; zero authority on A's R17 |
| Bob | Tenant A Analyst **lacking R17 ACL** |
| Policy v17 | Approved, blocks cross-tenant, requires ACL and step-up |
| Policy v18 | Just deployed to a subset of PDP instances |
| Primary PDP | p99 spiking sharply, many INDETERMINATEs |
| Secondary PDP | Loaded only policy v17, directory/ACL replica has lag |
| PIP ACL source | Some requests timing out, tenants impacted unevenly |
| Cache | Some PEPs hold cached Permits for v17 |
| Export worker | Holds broad DB service account; queue holds pre-incident jobs |
| Central audit | Still writing, yet experiencing ingestion lag |

### Simulated Timeline

~~~text
09:00  v18 activated on some PDP instances.
09:02  Alert: PDP p99 rises; reporting-api returns 503.
09:03  Legitimate Alice gets 503 for R17.
09:04  A customer sees an unexpected report in search count.
09:05  Security suspects cross-tenant metadata leak.
09:06  On-call considers routing all requests to secondary v17.
09:07  A pending export job for Carol begins on a worker.
09:08  ACL for Carol is revoked by an authorized tenant admin.
09:09  PDP primary becomes unreachable.
09:10  Secondary PDP is reachable but attribute replica lag persists.
~~~

### Questions

1. Why can this not be concluded to be solely an **availability outage**?
2. Which facts must be gathered in the first three minutes?
3. Why is the PDP returning HTTP 200 or green health endpoints insufficient?
4. When the primary times out, may the API return another user's cached Permit with the same role?
5. If the secondary runs approved v17 yet the ACL replica lags, should all actions fail over?
6. Should `user:grant-role` be permitted while unable to read the ACL/role authority?
7. How do you verify whether only tenant A is affected, or tenant B too?
8. A search count reveals another tenant's object; must list/search also be blocked?
9. May Alice keep performing `report:read` from cached Permit while the PDP is down?
10. If the export worker received Carol's job before revocation, may it export the data?
11. Why is fixing v18 by deleting the tenant guardrail dangerous?
12. Should rolling back v18 or adding capacity take priority, based on what evidence?
13. If rolling back the binding to v17 succeeds yet some PEPs still run v18, has recovery finished?
14. Does the incident need Security involvement despite zero proof of leaked bytes?
15. If audit logged PERMIT yet the report export was never created, what outcome should be reported?
16. Should a test GlobalAdmin grant command be run to check if PEP blocks?
17. While the primary PDP is broken, how can the export service be safely paused?
18. How can Carol's revocation be verified without merely sleeping an arbitrary duration?
19. When should full traffic be restored and the incident closed?
20. Write three runbook improvements following this tabletop.

### Answers and Explanations

**1.** There are signs of **out-of-scope search metadata leakage**, meaning possible false PERMITs or bypassed PEP/query filtering. A security containment branch is needed alongside infrastructure triage.

**2.** Request IDs, affected routes/actions/tenants/regions, decision outcomes, active/observed policy digests, PIP errors/revisions, release timeline, data/side effects, audits, and assigned incident owners. Never copy tokens/PII.

**3.** A live process does not prove accurate policy semantics; positive/negative canaries through the PEP, policy versions, and scope/obligations are needed.

**4.** **No.** Same role does not mean same ACL. Caches must bind exact principal/tenant/action/resource/context, expiry, and revisions.

**5.** **Not by default.** Fail over only actions whose freshness/consistency contract is met. For role-grant/export with strict revoke/step-up rules, replica lag may force failing closed.

**6.** No. Without verifying the grantor, target role, and SoD, do not commit. Only a sufficiently strong backup source or dedicated emergency control may support preapproved actions.

**7.** Slice metrics/traces by service, region, tenant tier, and action; test synthetic two-tenant fixtures, checking object ID collisions and policy bindings. Avoid exposing tenant-specific data in shared logs.

**8.** You may need to **contain list/search** if evidence shows leaked counts/facets; fix query-level filtering/PEP before reopening. Do not block only GET detail.

**9.** Only if a **pre-approved stale-read contract** exists with scope/expiry/revocation SLA and cache provenance; lacking a contract, **fail closed**.

**10.** Follow the execution-time authorization policy. If the worker must reauthorize and PDP is unavailable, wait/block; never use broad DB service privileges. If job intent is allowed to continue, preserve D1 and auditing.

**11.** Cross-tenant deny is a guardrail. Removing it turns an availability incident into privilege escalation/data leakage.

**12.** Identify root cause: is there correlation with v18 semantic/compile regression, or independent saturation/PIP outage? Roll back only to an **approved target**, with risk check, CAS, and rollout validation.

**13.** No. Require **observed version convergence**, policy-driven cache invalidation, and E2E canaries.

**14.** Yes. Any sign of metadata leakage warrants investigation; zero proof of leaked bytes does not mean zero risk.

**15.** Distinguish **decision=PERMIT** from **business outcome=FAILED/NOT_EXECUTED**, or UNKNOWN_OUTCOME if unknown. Never record COMMITTED without evidence.

**16.** Never in live production. Use sandbox/canary synthetic principals with safe actions, or controlled dry-runs, checking persistent state.

**17.** Use an **independent emergency control plane** with verified operator, narrow `emergency:pause-export` action, TTL, and approvals/audits. Never flip global emergencyMode on normal APIs.

**18.** Use a **revision/visibility barrier**, verify ACL/role epochs and fresh evaluations at PEP/worker, and measure the window against SLA; if immediate revocation applies, test races before commit.

**19.** Only when positive and negative tests, tenant isolation, scope, obligations, version convergence, revocations, audits, and in-flight job reconciliation all pass acceptance gates.

**20.** For example: add security canaries for search counts; add freshness criteria for backup PDPs; add worker reauthorization tests during PDP outages and ACL revocations. Each finding needs an owner and re-verified evidence.

### Application Exercise

For any service in the system you are studying, fill in:

~~~text
Protected action:
Principal / tenant / resource / context:
PDP endpoint(s) and trusted policy revision:
PIP dependencies and freshness:
Failure mode and observable signal:
Expected PEP response / side effects:
Safe mitigation and required authority:
Security negative canaries:
Recovery verification:
Audit and postmortem owner:
~~~

**If you cannot specify how to prove the PEP fails closed or how to verify permissions per tenant/object, the runbook is not production-ready.**

## 31. Anti-Patterns During PDP Incidents

### 31.1. Permit on Timeout to Preserve Uptime

Catching PDP exceptions and returning `true`. This is **fail-open**, potentially authorizing every principal. Require fail closed and dedicated recovery paths.

### 31.2. Returning PERMIT from Another User's Cache with Same Role

Same role does not guarantee same ACL/tenant/object. Permissions get applied to the wrong subject. Require full cache keys or disable decision caching.

### 31.3. Indefinite Stale Permits

Unaware a grant was revoked yet continuing reads/exports. Without a clear stale-window contract, fail closed—especially for high-risk actions.

### 31.4. Using Backup PDP Solely Because Health Is Green

Policies, trust anchors, ACL sources, or region constraints may mismatch. Fail over only after passing version/semantic/freshness gates.

### 31.5. Continuously Restarting PDP When PIP Is Down

Liveness depending on every backend triggers restart loops, amplifies load, and never fixes the PIP. Separate readiness, liveness, and root cause.

### 31.6. Increasing Retries Unboundedly

An overloaded provider receives even more requests, causing cascade. Use bounded deadlines, jitter, circuit breakers, and backpressure.

### 31.7. Dropping mTLS to Fix Certificate Errors

Restoring connectivity by turning off identity/trust checks invites PDP spoofing. Rotate/configure trust per process—never disable verification.

### 31.8. Rolling Back to Any Arbitrary Old Policy

An older revision may harbor vulnerabilities, schema incompatibilities, or be retired. Pick a tested, verified approved target with version CAS.

### 31.9. Treating Policy Registry Update as Rollout Success

Some PDPs/PEPs still run different cached bundles. Require observed versions and synthetic semantic canaries.

### 31.10. Checking Only Health Endpoints

A PDP can return 200 yet emit wrong PERMITs or drop scope. Run cross-tenant/ACL/known-deny tests through the PEP.

### 31.11. Assuming Every 403 Is a PDP Bug

Legitimate DENY differs from authorization unavailable. Confusing them can cause responders to loosen policies unnecessarily.

### 31.12. Skipping Role/ACL Lookups When Sources Are Slow

Missing ABAC/RBAC attributes get treated as satisfied conditions. Distinguish FOUND/ABSENT/UNKNOWN and fail closed.

### 31.13. Caching Roles Without Tenant/Revision

Tenant A roles/ACLs get reused in B; revocations take no effect. Require namespaces and trusted source revisions.

### 31.14. Blocking Detail APIs While Forgetting Search/Exports

Search counts/facets, bulk endpoints, GraphQL nested resolvers, or background workers can still leak data. Inventory every PEP entrypoint.

### 31.15. Letting Workers Use Service Identity Instead of Requester Permissions

Workers hold DB privileges while the actor was revoked or scoped only to D1. Preserve provenance/scope and execution-time policy.

### 31.16. Adding an Application-Wide emergencyMode Flag

Client sends `emergency=true`, API skips authorization. Use only separate, preapproved, scoped, audited, TTL-bound break-glass.

### 31.17. Skipping Audit Because “There's an Incident”

Loses evidence for role-grants, exports, or policy changes. Use durable outbox/spools or block actions when mandatory audit is unavailable.

### 31.18. Logging Raw Tokens and ACLs to Debug

An outage turns into credential/PII leaks. Use requestIds, decision metadata, policy versions, and redaction.

### 31.19. Ignoring Unknown Outcomes

Client sees 503 yet the DB committed the command; retries duplicate side effects. Check operationId, idempotency, and target state before replay.

### 31.20. Concluding “No Leak” Before Inspecting Bytes

Seeing no false-PERMIT alerts does not prove zero exfiltration. Reconcile object/export access logs, tenant scopes, and data outcomes.

### 31.21. Restoring Full Traffic Immediately After One Green Test

One synthetic allow proves neither object ACLs nor cross-tenant denies. Restore with canaries, negative cases, monitoring, and a rollback plan.

### 31.22. Leaving Temporary Access Open Post-Incident

Emergency grants, debug routes, or IAM roles remain active. Cleanup/rotation requires evidence and closure gates.

### 31.23. Storing Runbook Only Inside the Failing SSO System

On-call cannot read instructions when needed. Keep an access-controlled OOB copy and rehearse it.

### 31.24. Runbook Says Only “Contact SRE”

Lacks signals, branching, commands, owners, validation, or rollbacks. Needs actionable steps and verifiable results.

### 31.25. Approving Runbook Once and Forgetting It

Endpoints, policy engines, rosters, trust anchors, and cloud topologies evolve while docs stagnate. Require review triggers, drill cadences, and accountable owners.

## 32. Applicable PDP Failure Runbook Template for a Service

This is a structural template for engineering teams to populate in the organization's operational documentation system. Never paste raw secrets, hardcoded credentials, or customer addresses into broadly shared copies.

~~~yaml
runbookId: RB-AUTHZ-PDP-001
title: PDP outage and authorization correctness
version: 1
ownerTeam: platform-authz
primaryOnCallRef: oncall-authz-primary
backupOnCallRef: oncall-authz-secondary
securityEscalationRef: security-incident-oncall
policyOwnerRef: verified-governance-registry
lastReviewedAt: 2026-11-28T00:00:00Z
nextReviewAt: 2027-02-28T00:00:00Z
environment: production
protectedServices:
  - reporting-api
  - report-export-worker
protectedActions:
  - report:read
  - report:export
  - user:grant-role
topology:
  primaryPdp: verified-service-discovery-ref
  secondaryPdp: verified-service-discovery-ref
  policyRegistry: approved-artifact-registry-ref
  pipSources: [roles, acl, report-classification, session-assurance]
securityInvariants:
  - fail-closed-on-unavailable
  - cross-tenant-default-deny
  - object-acl-required
  - enforce-row-field-scope
  - enforce-step-up-and-audit
triggers:
  - pdp-timeout-slo-breach
  - indeterminate-spike
  - policy-digest-mismatch
  - wrong-permit-canary
  - post-revoke-stale-permit
triage:
  - identify-affected-services-actions-tenants-regions
  - compare-PEP-and-PDP-versions
  - inspect-PIP-failure-and-revision
  - check-cache-and-revocation
  - preserve-trace-and-audit-references
mitigation:
  - approved-healthy-PDP-failover
  - bounded-backpressure-or-capacity
  - approved-policy-artifact-rollback
  - isolate-unsafe-entrypoint
verification:
  - known-allow-with-correct-scope
  - known-deny-same-role-different-acl
  - cross-tenant-negative-test
  - PIP-UNKNOWN-and-PDP-timeout-fail-closed
  - revocation-after-warm-cache
  - audit-outbox-durable
recovery:
  - observed-policy-version-convergence
  - in-flight-job-reconciliation
  - emergency-grant-cleanup
  - audit-backlog-reconciliation
  - security-and-incident-owner-signoff
drillEvidenceRef: tabletop-pdp-example
~~~

**This template provides structure only**, not engine config; fields like `primaryPdp`, dashboards, on-call, and runbook commands must be replaced with real access-controlled references. If a service lacks a secondary PDP, state so explicitly and describe alternative restore/capacity plans rather than inventing a backup.

### One-Page Quick Reference for On-Call

~~~text
0. Identify incident ID, severity, affected actions/tenants/regions.
1. Security check: any wrong Permit, data leak, or PEP bypass?
   YES -> contain and escalate security immediately.
2. Confirm normal PEP fails closed on PDP unavailable.
3. Compare primary/secondary PDP readiness and policy digests.
4. Identify PIP/ACL/role source health and freshness.
5. Check recent policy/config/cert/deployment changes.
6. Select only a preapproved mitigation with an owner.
7. Recheck allow + deny + cross-tenant + row scope + audit.
8. Restore traffic gradually; monitor SLI/SLO and outcomes.
9. Reconcile cache, revocation, workers, audit and versions.
10. Revoke temporary emergency access; sign off and postmortem.

STOP:
  - Any wrong Permit or tenant/data-scope leak
  - Unknown mandatory approval or audit state
  - Backup PDP not verified
  - High-risk action without current authorization
~~~

**Stop gates matter more than a rollback command:** If security invariants fail, the runbook must instruct responders to **stop, isolate, and escalate**, never suggesting skipping checks to keep going.

## 33. Production Checklist: Confirming “PDP Failure Runbook Present”

This checklist serves as **acceptance criteria**; mark items alongside evidence URLs, verifiers, and verification dates. Never tick every box as complete without having exercised actual behavior.

### A. Documentation and Ownership

- [ ] Runbook has ID, version, owner, backup owner, review date, and location reachable during outages.
- [ ] On-call/Security/Policy owner/PIP owner have current contacts and escalation routes.
- [ ] Diagram of PEP–PDP–PIP, primary/secondary endpoints, regions, and real dependencies exists.
- [ ] Catalog of protected actions, business criticality, tenant/resource scope, and sensitive data exists.
- [ ] Severity matrix covers availability, false DENY, false PERMIT, data-scope leak, and audit failure.
- [ ] Document contains no plaintext secrets, tokens, private keys, or sensitive tenant data.

### B. Authorization Invariants

- [ ] On PDP timeout/unavailability, **normal PEPs fail closed** with zero unauthorized business side effects.
- [ ] DENY, NOT_APPLICABLE, INDETERMINATE, and transport errors are distinguished in internal telemetry.
- [ ] PERMIT is used only when response binding matches subject/action/resource/tenant/context and remains valid.
- [ ] RBAC/ABAC/ACLs and mandatory cross-tenant denies continue to be enforced on the server.
- [ ] Data scope (rows/fields/objects) and obligations (step-up/approval/audit) remain enforced by the PEP.
- [ ] APIs, GraphQL, bulk, search/list, exports, repositories, and workers all have proper checks.
- [ ] No switch allows regular users to enable emergencyMode or bypass the PDP.

### C. Detection and Triage

- [ ] Alerts exist for PDP timeouts/errors, INDETERMINATE, p95/p99, and policy version mismatches.
- [ ] Separate alerts/canaries exist for false PERMITs, tenant isolation, scope, and PEP bypasses.
- [ ] Metrics track PIP dependency health, attribute freshness, cache misses, and revocation lag.
- [ ] Traces/logs correlate PEP requests, PDP decisions, policy versions, audits, and outcomes.
- [ ] Runbook distinguishes authn, network, PDP instance, PIP, policy rollout, cache, and PEP failures.
- [ ] Diagnostic steps require neither running risky mutations nor pulling raw customer secrets.

### D. Mitigation and Failover

- [ ] Failover/reroute/scaling/backpressure plans are **rehearsed**, or explicitly documented when no backup exists.
- [ ] Backup PDP is verified for policy digest, trust, PIP freshness, tenant namespaces, and capacity.
- [ ] Circuit breakers/retries use bounded deadlines; open circuits never turn into Permit.
- [ ] Caching/stale-while-degraded is used only with policy/risk-owner approval and within revocation SLA.
- [ ] Policy rollbacks use immutable approved artifacts, version CAS, CI evidence, and observed rollout checks.
- [ ] For false PERMITs, runbook specifies isolating entry points and preserving evidence.
- [ ] Emergency access, if needed, uses an independent path with scope/TTL/approval/audit, never global allow.

### E. Verification and Recovery

- [ ] **Known allowed** and **known denied** canaries run through the PEP, including same-role/different-ACL.
- [ ] Negative tests cover cross-tenant, resource ownership, list/search counts, and data scope.
- [ ] Tests cover PDP timeout/INDETERMINATE and PIP UNKNOWN with zero business effects.
- [ ] Cache invalidation/revocation after rollouts and grant revocations meet the consistency contract.
- [ ] Observed PDP/PEP policy revisions have converged, not just registry desired state.
- [ ] Export workers, queues, role-grants, and in-flight operations reconcile by operationId.
- [ ] Audits/outbox/spools have durability, completeness, and recovery reconciliation evidence.
- [ ] Temporary routes/credentials/emergency grants are revoked post-incident.
- [ ] Latency/error SLOs stabilize and security canaries continue PASSING before closing.

### F. Game Days, Reviews, and Evidence

- [ ] Runbook was rehearsed in a controlled environment with primary PDP unavailable.
- [ ] Exercised a wrong-policy or false-PERMIT scenario, not just 5xx errors.
- [ ] Exercised PIP timeouts, stale cache/revocation, backup version mismatches, and audit outages per risk.
- [ ] On-call could access docs and diagnostic permissions during simulated primary IdP/dashboard outage.
- [ ] Drills record timelines, outcomes, owners, failed steps, and time-bound remediation plans.
- [ ] Runbook is reviewed when changing PDP/PIP, policy engine, routing, IAM, caches, tenant models, or after major incidents.
- [ ] Postmortem templates, root-cause tracking, regression test owners, and closure sign-offs exist.
- [ ] Never mark READY while unresolved false-Permit, tenant-isolation, or mandatory-audit gaps remain.

### Pre-Go-Live Acceptance Evidence Table

| Gate | Minimum Evidence | Verdict |
| --- | --- | --- |
| Ownership/access | Runbook version + primary/backup on-call + OOB access drill | PASS when usable during outage |
| PEP correctness | Timeout/INDETERMINATE fault-injection and zero-side-effect checks | PASS when fail closed |
| Authorization security | Known DENY, cross-tenant, ACL, data-scope, and obligations | PASS when leak-free |
| Recovery path | Verified failover/rollback and runtime convergence | PASS when policies/attributes consistent |
| Audit | Durable decision/outcome + reconciliation evidence | PASS when zero silent gaps |
| Operations | Drill records, SLO alerts, recovery/cleanup, and owner sign-off | PASS when procedure is executable |

**Conclusion:** **“PDP failure runbook present” is met only with a system-accurate document, accountable owners, triggering alerts, safe handling steps, fail-closed evidence, rehearsed recovery mechanisms, and post-incident authorization testing.** The goal is not merely returning the PDP to fast responses, but **restoring legitimate access while protecting subject, action, resource, context, RBAC/ABAC, ACLs, tenant isolation, data scope, obligations, and audits**. When uncertain whether an action is permitted, the PEP must halt that action; recovery proceeds solely through **authorized, scoped, and evidence-backed mechanisms**.
