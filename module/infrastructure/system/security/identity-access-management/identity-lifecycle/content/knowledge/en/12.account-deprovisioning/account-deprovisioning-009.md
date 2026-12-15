# Deprovisioning Failures in IAM: Detecting, Containing, and Remediating Residual Access

> **Chapter:** Account deprovisioning  
> **Lesson:** Deprovisioning failures  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Context:** Identity lifecycle management under the **Joiner–Mover–Leaver (JML)** model, connecting IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access.

## 1. The Problem: Revocation Commands Sent Yet Access Remains

During an offboarding cycle, HR confirms employee Binh's contract ends at 18:00. The IAM system receives the **Leaver** event, disables the account at the Identity Provider (IdP), and instructs applications to revoke permissions. The operations console displays "processed," yet the next morning Binh can still access a SaaS application using an active login session.

This situation occurs when organizations confuse three milestones:

1. **Deprovisioning request created:** the system knows access must stop.
2. **Deprovisioning command sent/received:** a connector, API, or ticket returned a technical status.
3. **Actual access blocked and verified:** no out-of-policy access paths remain at relevant targets.

Only the third milestone constitutes suitable evidence to conclude a permission revocation objective is complete. Depending on the platform, there may remain unexpired sessions or tokens, directly granted permissions, local accounts, API keys, certificates, or applications unmanaged by connectors.

**Deprovisioning failure** is a situation where the system fails to bring identities, accounts, permissions, or credentials to the **approved target state** on time, or cannot verify that state. "Failure" encompasses both explicit errors and **unconfirmed/incomplete** states—not solely HTTP error responses.

### 1.1. Lesson Objectives

After this lesson, learners will be able to:

- Distinguish failures in event detection, command delivery, execution, session/token revocation, and reconciliation.
- Identify residual access after Leaver or Mover across IdP, SaaS, APIs, cloud, and service accounts.
- Build a workflow prioritizing **blocking dangerous access**, then recovering and reconciling.
- Design safe retries, idempotency, dead-letter queues, escalation, and per-target states.
- Understand practical limits of SSO, SCIM, RBAC/ABAC, PAM/JIT, and auditing.
- Record evidence that deprovisioning is **verified**, not merely "sent."

## 2. What Actually Needs to Be Deprovisioned?

Not every system requires permanent account deletion. The target state may be **disabled**, **suspended**, **removed from role/group**, **revoked credential**, or **deleted**, depending on retention policies and business dependencies.

| Object | Typical Target State Needed | Gap If Missed |
|---|---|---|
| Identity in IdP/directory | Block new logins or disable at effective date | Still able to obtain new sessions/tokens via IdP |
| Account in SaaS / internal app | Disable or cancel login capability appropriately | Local login may function outside SSO |
| Groups, roles, entitlements | Remove permissions no longer valid | Data access or privileges persist |
| Tokens, sessions, refresh tokens | Revoke/expire per platform mechanism | Access persists in old session |
| API keys, SSH keys, certificates | Revoke or replace within proper scope | Machine-to-machine path independent of user password |
| PAM/JIT and privileged sessions | Terminate active rights and verify at target | Admin access remains past end time |
| Direct grants, local accounts | Revoke and reconcile separately | Central connector misses manually granted permissions |
| Workload / service identity | Revoke only if workload ends or rights unneeded | Bots/integrations may keep using old credentials |
| Resource / data ownership | Hand over per rules; do not keep personal access just to preserve data | Records unhandled while departed person's access stays open |

An **employee Leaver** does not default to a Leaver for every application that person managed. Transfer ownership of workloads still serving business needs, then revoke the employee's personal permissions. If a workload is also retired, execute a separate Leaver for its service principal and credentials.

### 2.1. "Successful Revocation" Is Defined per Target

Policy example for a SaaS account:

~~~text
Target: finance-saas
Identity: employee-4012
Desired state:
  account.loginEnabled = false
  privilegedRoles = []
  directGrants = []
  refreshTokens = revoked_if_supported
  interactiveSessions = invalidated_or_expired_per_policy
  auditVerification = confirmed
~~~

This is an illustrative model, not a configuration supported verbatim in every SaaS. Components lacking APIs for direct query or revocation must explicitly record **verification limits**, compensating measures, and accountable owners for monitoring, rather than writing "all blocked" without basis.

## 3. Root Cause Categories of Deprovisioning Failures

Looking along the chain JML → IAM → provisioning connector → target application, failures can arise at multiple layers.

| Layer | Failure Mode | Example | Consequence |
|---|---|---|---|
| **Event source** | Leaver omitted, late, or wrong person | HRIS missing contract end date | No revocation workflow runs |
| **Identity correlation** | Fails to map exact target account | User changed email while mapping used old email | Wrong account locked or missed |
| **Policy** | Incomplete target/entitlement list | App added outside IAM catalog | An access path is omitted |
| **Queue / workflow** | Stuck events, duplicate processing, out-of-order delivery | Old Mover arrives after Leaver | Permissions may be re-granted |
| **Connector auth** | Connection token/key expired or lost privileges | SCIM token revoked | Cannot send commands to SaaS |
| **Connectivity / API** | Timeout, network error, rate limiting, HTTP 5xx | SaaS under maintenance or returns 429 | Slow revocation / uncertain whether command applied |
| **Target system behavior** | Command accepted yet applied asynchronously | SCIM returns success, user still active | Target state not yet reached |
| **Out-of-scope permissions** | Local roles, direct grants, nested groups | Admin directly granted high privileges | Group source removed yet access remains |
| **Sessions & credentials** | Unexpired tokens, independent sessions, separate API keys | User still holds API access token | Account disabled yet old access path persists |
| **Audit / reconciliation** | No readback or misleading status reporting | Job marks COMPLETE right after HTTP 200 | Failures are hidden |
| **Human / process** | Manual tickets forgotten, unclear owner | Legacy app lacks verifier | Risk lingers unaddressed |

### 3.1. Three Particularly Hard-to-Detect Failure Types

**Silent failure:** connector replies "success," yet the application fails to enforce entitlements accurately or applies them late. Read back state and, where appropriate, test effective access.

**Partial failure:** 9 out of 10 systems revoke successfully while one remains active. Never roll the entire job up as success merely because the percentage is high.

**Reprovisioning after revoke:** an old job or dynamic policy re-runs and adds the user back into groups after revocation. This risk must be controlled via event versioning and current identity status.

## 4. Workflow State: Sending a Request Differs from Completion

Deprovisioning state should reflect **each application and permission type**, not merely a global `completed=true` flag.

~~~mermaid
flowchart TD
    A[Leaver / Mover effective] --> B[Verify identity and target state]
    B --> C[Create per-target revoke plan]
    C --> D[Execute command and record correlation ID]
    D --> E{Response / target state?}
    E -- Transient error --> F[Bounded retry with backoff]
    F --> D
    E -- Unknown --> G[Readback and investigate uncertainty]
    E -- Permanent error --> H[Escalate to owner / responders]
    E -- Accepted success --> I[Read back account, permissions, tokens if supported]
    G --> I
    I --> J{Target state reached?}
    J -- No --> H
    J -- Yes --> K[VERIFIED per target]
    H --> L[Containment, ticket, PARTIAL status]
    L --> M[Remediate, reconcile, post-check]
    M --> I
    K --> N{All mandatory targets VERIFIED?}
    N -- No --> L
    N -- Yes --> O[Close event and store evidence]
~~~

### 4.1. Reference State Set

| State | Meaning |
|---|---|
| `REQUESTED` | Request/event received and effective time determined |
| `VALIDATED` | Identity, source, targets, and policy verified |
| `DISPATCHED` | Command sent; target state not yet concluded |
| `APPLYING` | Connector/target currently processing |
| `PENDING_VERIFICATION` | Technical response received, actual permissions not yet verified |
| `PARTIAL` | At least one target has not reached desired state |
| `RETRY_SCHEDULED` | Error judged retryable, awaiting re-execution |
| `ESCALATED` | Non-self-healing error or exceeded risk/time threshold |
| `VERIFIED` | Target has evidence of compliant state |
| `CLOSED` | All mandatory targets handled per closure criteria and exceptions governed |

This table is purely a business model. Do not let `CLOSED` equate to "got 200 OK." If a mandatory exception remains unrevoked, the final state must reflect authorized risk acceptance, time limits, and a remediation plan—never pretend permissions disappeared.

### 4.2. Example of a Leaver With Multiple Target States

| System | Requirement | Current Status | Conclusion |
|---|---|---|---|
| IdP | Block new logins | Reconciled disabled | `VERIFIED` |
| CRM | Lock account and drop roles | Account disabled, yet local admin role remains | `PARTIAL` |
| VPN | Revoke cert/session | Cannot connect to connector | `ESCALATED` |
| Project SaaS | Remove group | Received 2xx, not yet read back | `PENDING_VERIFICATION` |

The overall event cannot yet be considered complete. With active VPN or admin rights, remediation priority may exceed a routine read-only group; prioritization must follow organizational policy.

## 5. Priority Handling Workflow When Deprovisioning Fails

Do not wait for a connector to self-heal if dangerous access remains open. Exact actions depend on risk and technology, yet typically follow this sequence.

### 5.1. Step 1: Confirm Event and Impact Scope

Verify:

- Stable Identity ID, employee ID, or workload principal ID; do not rely solely on email.
- Leaver vs. Mover, when permissions must expire, and types of permissions to revoke.
- Inventory of apps, groups, direct grants, local accounts, secrets/tokens, and related assets.
- Targets not yet at desired state; privilege risk, sensitive data, production impact.
- Login/access history after revocation milestone, if reliable telemetry exists.

For highly sensitive remaining access, treat this potentially as an **access control incident**, not merely a pending technical ticket.

### 5.2. Step 2: Contain Risky Access Paths

If access must be halted immediately, deploy appropriate measures without relying solely on the broken connector:

- Disable identity in IdP to stop issuing new sessions while reviewing local login paths.
- Revoke direct grants or accounts in the target app's admin UI if authorized.
- Terminate sessions/refresh tokens or restrict endpoints per platform mechanisms.
- Revoke API keys, certificates, SSH keys, or credentials tied to the retiring subject.
- Disable privileged roles, lock PAM sessions, or block appropriate production access paths.
- Restrict API/resource access at policy enforcement points where needed and approved.

**Note:** locking the IdP typically cannot instantaneously revoke every already-issued self-contained access token, every SaaS session, or offline data. Understand each system's limits, apply compensating controls as needed, and record residual risk.

### 5.3. Step 3: Classify Errors Before Retrying

Do not blindly retry every response. Know the error category, whether the prior operation may have executed, and whether re-running is safe.

| Situation | Cautious Interpretation | Handling Approach |
|---|---|---|
| Timeout sending request | Unknown whether target received command | Read back by identity/target; idempotent retry if safe |
| HTTP 429 | Target rate-limiting traffic | Honor retry/quota headers, use backoff and jitter |
| HTTP 5xx | Target transient error or uncertain processing | Bounded retry and verify |
| HTTP 401 | Connector credential invalid | Fix auth/rotation; do not loop retries with bad token |
| HTTP 403 | Connector lacks permissions or policy denies | Investigate scopes/roles and approving owner |
| HTTP 404 | Resource not found for queried ID | Verify mapping/account exists under another ID; do not assume "deleted" |
| HTTP 409 or data error | State conflict or update collision depending on API | Check provider contract, re-read state version |
| HTTP 2xx | API accepted/processed request per contract | Still read back or wait for eventual consistency |
| Job with no response | Workflow/queue lost link or hung | Check correlation ID, retry policy, and app state |

No single standard error-code meaning holds across all connectors. Cross-reference documentation and actual behavior of the target system.

### 5.4. Step 4: Fix Root Cause and Reconcile

Restore connector, fix identity mapping, update policies, handle direct grants / local roles, or run approved tasks at the target. Then:

1. Re-read account status, memberships, roles, API grants, credentials, and session states where supported.
2. Verify sensitive operations are denied within permitted testing boundaries.
3. Record when access was actually blocked; do not substitute "command sent" time for verification time.
4. Close tickets and exceptions only after meeting clear criteria.

### 5.5. Step 5: Post-Incident Review and Prevention

Investigate why the failure was not detected earlier, whether other identities on the same connector were affected, and whether late events could re-grant permissions. Update runbooks, alerts, connector permissions, monitoring, and proactive checks.

## 6. SCIM and Common Deprovisioning Failures

**SCIM** manages User/Group resources in compatible systems and is often used to sync account status or memberships. However, SCIM is not a default mechanism to revoke all tokens, sessions, apps, API keys, or local roles.

### 6.1. Disabling Accounts via SCIM

A SCIM provider supporting the `active` attribute can accept an update request like the example below:

~~~http
PATCH /scim/v2/Users/abc-123 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <redacted-token>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "Replace",
      "path": "active",
      "value": false
    }
  ]
}
~~~

This is an **illustration** following SCIM PATCH structure. Endpoints, IDs, and attribute/operation support must be checked at the provider. Do not treat `active=false` as deleting all data or canceling all active sessions in every product.

### 6.2. Three Verification Layers

1. **Connector layer:** command sent successfully, response and correlation ID logged.
2. **Target object layer:** GET/readback shows account inactive/disabled, roles/groups removed within connector scope.
3. **Effective access layer:** unauthorized access actions blocked per policy; independent paths like local accounts or tokens handled separately.

Some providers sync asynchronously or achieve eventual consistency after a lag. When readback does not match immediately, the workflow should remain `PENDING_VERIFICATION`, retry reads within an appropriate window, and escalate if thresholds are exceeded rather than reporting success prematurely.

### 6.3. User Mapping Errors

If IAM identifies a user by email `binh.old@example.org` while the target system changed to `binh.new@example.org`, a delete command by old name may hit the wrong target or return "not found." Maintain mappings between **canonical identity ID** and **immutable or stable per-target account ID**, along with duplicate-account checks.

Accidentally disabling an active person's account is a separate incident and must not be "quick-fixed" by reopening all related accounts without verifying the exact subject.

### 6.4. Groups and Permissions Outside Connector Scope

SCIM updates group memberships while an application may retain directly assigned admin rights. Some connectors support only User/Group without modifying internal roles or API permissions.

Therefore, build a **target permission map**: which permissions are SCIM-managed, which are managed by local admins or custom APIs, and which are granted via cloud roles, secrets, or PAM tools.

## 7. SSO/IdP Blocked Yet Application Still Accessible

SSO and deprovisioning solve different parts of the problem:

- **IdP/SSO:** authenticates users and controls issuing new login sessions through the federated channel.
- **Target application:** may retain previously created sessions, local permissions, API tokens, or separate login paths.
- **API Authorization:** evaluates permissions on actions/resources at request time, potentially relying on tokens, caches, or policy sources.
- **SCIM/connector:** syncs accounts/groups per capability, not an all-encompassing revoker.

### 7.1. Sessions and Tokens Have Independent Lifetimes

A self-contained JWT access token can continue being trusted by an API until expiration if the API checks only signature/time and lacks a proper revocation mechanism. Refresh tokens can be revoked to block new access tokens, yet **this does not immediately invalidate already-issued access tokens**.

Similarly, a SaaS session cookie may be self-managed by the SaaS. Disabling the account in the IdP does not necessarily delete that session immediately.

Risk-reduction mechanisms may include:

- Short-lived tokens, constrained scopes/audiences, avoiding broad grants.
- Introspection/status checks or session revocation where supported by the platform.
- Revoking refresh tokens and sessions at each critical application.
- Checking account/permission status inside APIs for sensitive actions.
- Re-authentication policies and post-Leaver access alerts.

**Do not assume** every provider offers an instantaneous token-revocation API, and do not claim permissions are gone if remaining bounds cannot be verified.

### 7.2. RBAC, ABAC, and Permission Caching

Upon removing a user from `finance-approver`, you may encounter:

- RBAC role still granted directly inside SaaS.
- Another nested group continuing to supply an equivalent role.
- ABAC attribute like `department=finance` not yet updated in the target system.
- Policy decisions relying on cached attributes or claims issued prior to Mover.
- APIs not checking account status when receiving requests bearing old tokens.

Check **effective permissions**, not just group membership in one directory.

## 8. Deprovisioning Failures Across Joiner–Mover–Leaver

### 8.1. Joiner: Misprovisioning and Revocation Upon Detection

During Joiner, an account may be miscreated or granted sensitive permissions before the start date. Once detected, the organization needs a revocation flow similar to deprovisioning:

- Block erroneous permissions and handle issued sessions/credentials.
- Retain valid permissions if the identity is right and the employee still needs the app.
- Investigate root cause in source data, group mappings, or approvals.
- Reconcile permissions on target systems, not merely fixing provisioning rules.

Do not automatically delete an entire identity when only one entitlement was misgranted.

### 8.2. Mover: Old Permissions Not Revoked

An employee transfers from Finance to Operations, gets new permissions, yet retains `payment.approve` from their old role. This is a **deprovisioning failure for old permissions** even though the user account remains active.

The proper process recomputes expected permissions, revokes old groups/roles/direct grants, resolves Segregation of Duties (SoD) conflicts, reconciles actual permissions, and handles sessions/tokens carrying old claims if needed. Do not treat Mover as complete simply because new permissions were granted.

### 8.3. Leaver: Breaking One Link Can Leave an Access Path Open

For departing employees, the goal is typically blocking usable access channels aligned with the effective time. Leaver can fail when:

- HRIS fails to emit events on time.
- Identity ID does not match the SaaS account.
- Connector runs only nightly while departure already took effect.
- SaaS is offline or provisioning API keys expired.
- User still has local accounts or third-party access.
- API tokens / JIT sessions remain valid.
- An old pipeline "re-syncs" memberships after Leaver blocked them.

**Urgent Leaver** requiring immediate right termination may require containment at IdP and critical targets first, then finishing full-system reconciliation. SLAs must align with risk and organizational needs rather than deriving from a single number for all cases.

## 9. Designing Retries, Idempotency, and Out-of-Order Event Handling

### 9.1. Why Retrying Is Not Simply "Resending"

A `DELETE` or `PATCH` command may have executed at the target while the response was lost. If the system merely counts timeouts and resends unchecked, operations can duplicate, mis-target, or skew audits.

**Idempotency** enables repeating the same transition toward target state without granting extra permissions or causing adverse effects. In practice, check provider capabilities and ensure safety at the workflow layer.

### 9.2. Illustrative Orchestration Algorithm

~~~text
onDeprovisionEvent(event):
    assert verifySource(event)
    identity = resolveImmutableIdentityId(event.subjectId)

    if isStaleEvent(event, identity.currentLifecycleVersion):
        record("IGNORED_STALE_EVENT")
        return

    plan = computeDesiredState(identity, event, policyVersion)

    for each target in plan.targets:
        state = readTargetState(target, identity)

        if satisfiesTargetPolicy(state, plan[target]):
            markTarget(target, "VERIFIED")
            continue

        if requiresImmediateContainment(target, event.risk):
            triggerApprovedContainment(target, identity)

        result = applyIdempotentChange(target, plan[target], event.eventId)

        if result.isAmbiguous or result.isTransientFailure:
            scheduleBoundedRetryWithBackoff(target, event)
            markTarget(target, "PENDING_VERIFICATION")
        else if result.isPermanentFailure:
            markTarget(target, "ESCALATED")
            notifyTargetOwner(target)
        else:
            verify = readTargetState(target, identity)
            markTarget(target,
                "VERIFIED" if satisfiesTargetPolicy(verify, plan[target])
                else "PARTIAL")

    if allRequiredTargetsVerified(plan):
        closeCaseWithAuditEvidence(event)
    else:
        keepCaseOpenAndEscalateAsRequired(event)
~~~

This is **pseudocode**, not production-ready code. Evaluating token/session validity, computing desired state, assessing permission risk, and containment operations require platform-specific policies/adapters.

### 9.3. Technical Safeguards

- **Event ID / correlation ID:** identify identical requests and match commands to responses.
- **Lifecycle version:** ignore old Mover/Joiner events once identity transitions to Leaver per authoritative source.
- **Desired-state reconciliation:** re-run reconciliation to fix drift rather than firing commands once.
- **Exponential backoff with jitter:** avoid retry storms when APIs error or rate-limit.
- **Retry limits:** after a threshold, route to dead-letter queues or investigation tickets instead of failing silently forever.
- **Distinguish transient vs. permanent errors:** connector auth errors need scope/credential fixes, not endless retries.
- **Overdue alerts:** prioritize identities holding sensitive rights and targets lacking evidence.
- **Prevent out-of-policy re-grants:** old grant retries must be blocked after Leaver.

### 9.4. Separate Transport Errors from Business Errors

An API returning 200 may indicate a valid request, yet the account is not disabled due to async processing. An API timing out may have already applied the command. Do not turn either into a final conclusion without readback.

## 10. Case Study: Termination Where CRM Locks Yet VPN Remains Active

### 10.1. Context

Company A has engineer Minh. Minh resigns at 17:00. Minh uses:

- IdP for SSO into business apps.
- CRM with User/Group sync via SCIM.
- VPN issuing separate certificates managed by networking.
- Cloud console with temporary/PAM roles.
- An API key previously issued to run a support script.

The Leaver workflow locks IdP and sends the SCIM request successfully, yet the VPN connector disconnects and the script API key was never inventoried.

### 10.2. Illustrative Timeline

| Timestamp | Event | Observation | Issue |
|---|---|---|---|
| 16:55 | Receive Leaver event, effective 17:00 | Targets scheduled | Valid preparation |
| 17:00 | IdP disable succeeds | Cannot obtain new IdP sessions | Only one layer blocked |
| 17:01 | CRM responds user updated | User/role state not yet read back | Insufficient evidence |
| 17:02 | VPN API times out | Unknown whether certificate revoked | Uncertain state |
| 17:05 | Audit system detects ownerless API key | Key still accepted | Residual access path |
| 17:07 | Security triggers incident handling | Blocks key and runs authorized VPN revocation | Containment |
| 17:15 | Read back CRM and VPN | CRM disabled, VPN certificate revoked | Two targets verified |
| 17:20 | Check key, PAM, and sessions | In-scope Leaver permissions handled | Begin closing event |

Timestamps illustrate the workflow only, not SLAs or revocation guarantees across all platforms.

### 10.3. What Makes This Process Safer?

1. Not concluding Leaver complete when IdP disables.
2. Building target inventory by **effective access**, not just SSO app list.
3. Marking VPN timeout `PENDING_VERIFICATION` rather than silently skipping.
4. Verifying and revoking API key owner/source via dedicated flow.
5. Empowering incident response to apply approved containment.
6. Reading back, storing audit, and closing only targets with evidence.

### 10.4. Post-Incident Review Actions

- Add VPN and API key inventories into Leaver scope.
- Add connector health checks, timeout alerts, and accountable owners.
- Check whether earlier departing employees suffered similar misses.
- Evaluate token lifetimes, session revocation mechanisms, local accounts, and high-privilege roles.
- Add periodic reconciliation against source identity states.
- Review service accounts/secrets managed by Minh for handover or revocation.

## 11. Service Accounts and Non-Human Identities Can Also Fail Deprovisioning

Not only user accounts encounter problems. A retired `etl-prod` job may still retain:

- Cloud service principals.
- Valid keys or certificates.
- Database read permissions.
- SaaS API grants.
- CI/CD or workload federation trust bindings.
- Write permissions to queues and object storage.

Merely deleting a Deployment or pipeline may leave those permissions granted to anyone able to use the associated credentials/trusts.

### 11.1. Workload Leavers Need Distinct Triggers

Human identities usually link to HRIS; workloads need triggers like application catalogs, architecture/deployment changes, owner requests, or service retirement decisions. Workflows must answer:

- Who are the technical owner and business owner?
- Is the service truly retiring or merely changing teams/environments?
- Which credentials are actually used, and are there old copies/versions?
- Do direct grants exist at targets?
- Do other workloads share the same principal/key?

Sharing one service identity across multiple apps makes revocation riskier. Long-term, separate identities by trust boundary, environment, and function so deprovisioning causes no unnecessary disruption.

### 11.2. Service Principal Movers

A bot moving from staging to production may be granted prod roles without removing staging roles or old trusts. That is Mover-induced residual access. Review policies, federation issuer/subject/audience, secrets/certs, and actual access. Never assume SCIM User/Group manages every cloud service principal or API key.

### 11.3. Keeping Services Running When the Owner Resigns

If an engineer owning a service account resigns while the app must keep running, the organization must **transfer ownership and replace personal admin paths**, rather than blindly deleting the application principal. Simultaneously revoke the engineer's personal credentials, admin rights, and personal keys any scripts might depend on. Skipping handover can turn deprovisioning into a system outage cause.

## 12. Periodic Reviews to Catch Missed Deprovisioning

Not every discrepancy appears in error logs. Much residual access arises because **apps lack connectors**, events dropped, or permissions were granted manually.

### 12.1. Reconciliation from Authoritative Sources

A reconciliation program should compare:

1. List of Leaver or Mover identities from trusted business sources.
2. Observed accounts, roles, groups, privileges, keys, and principals from target systems.
3. Permissions **permitted to exist** per policy, owner, and current timestamp.
4. Gaps between actual permissions and expected permissions.
5. Remediation outcomes for gaps, including approved exceptions and expiration dates.

Effective permission sets can be complex due to nested groups, inherited roles, wildcards, deny policies, or dynamic attributes. Never compare role names solely as strings to conclude equivalent permissions.

### 12.2. Detecting Orphan Accounts and Residual Access

Signals can include:

- Target account still `active` while source identity is `terminated`.
- User lost role yet app retains direct grants or privileged sessions.
- Service account lacks a valid owner.
- API key unused for a long time yet still active without a retention decision.
- Group mapping removed yet old permissions remain in SaaS.
- One identity holds multiple accounts in one target, with only one disabled.
- Connector lacks heartbeat, error rate spikes, or deprovisioning queue builds a backlog.
- API access occurs **after** permissions should have been revoked.

Do not use "no recent login activity" as the sole basis to delete an account: quarterly jobs or formally governed backup accounts exist. Owner, purpose, and authoritative decision are required.

### 12.3. Post-Leaver Monitoring Mode

For high-risk systems, monitor signs of logins, token issuance, API requests, or credential usage after Leaver effective time, within telemetry and policy limits. Alerts must verify actual access channels to avoid mistaking late-arriving logs for new access.

## 13. Audit Trail: Minimum Evidence for a Failed Case

A record may need:

- Canonical identity ID; corresponding account and target IDs.
- JML event type, source, state version, and effective time.
- Decision/approval: who requested revocation, who approved, which policy applied.
- Desired state for each target and permission type.
- Command dispatch timestamp, correlation ID, technical outcome, retry count.
- State readback timestamp and minimal verification data.
- Status `VERIFIED`, `PARTIAL`, `ESCALATED`, reason, and owner.
- Containment and time-bound exception if full revocation is not yet feasible.
- Case closure time and post-review trail.

Illustrative JSON example:

~~~json
{
  "caseId": "DEP-2026-0441",
  "identityId": "employee-4012",
  "lifecycleEvent": "LEAVER",
  "effectiveAt": "2026-11-23T17:00:00+07:00",
  "target": "vpn-service",
  "desiredState": {
    "accountEnabled": false,
    "credentialsRevoked": true
  },
  "execution": {
    "operation": "REVOKE_DEVICE_CERTIFICATE",
    "attempts": 2,
    "lastResult": "TIMEOUT"
  },
  "verification": {
    "status": "PENDING",
    "lastCheckedAt": "2026-11-23T17:07:00+07:00"
  },
  "containment": {
    "status": "APPLIED",
    "measure": "NETWORK_ACCESS_RESTRICTED"
  },
  "caseStatus": "ESCALATED",
  "owner": "network-security-team",
  "correlationId": "IAM-LEAVER-9042"
}
~~~

This JSON is an example, not a mandatory schema. The value `APPLIED` in the example is meaningful only when the system holds evidence that containment measures actually took effect. **Never log tokens, passwords, private keys, or unnecessary sensitive content.**

### 13.1. Do Not Equate "Accepted" With "Revoked"

Clearly separate:

- `ACCEPTED`: target received the request.
- `APPLIED`: target indicated the operation ran per API contract.
- `PENDING_VERIFICATION`: no target-state evidence yet.
- `CONFIRMED_REVOKED`: readback or substantiated check shows permissions were revoked.
- `UNVERIFIABLE`: technology does not support direct proof; compensating controls and risk assessment required.

Jumping straight from `ACCEPTED` to `CONFIRMED_REVOKED` without verification data is an audit gap.

## 14. Metrics for Evaluating Deprovisioning Failures

| Metric | Practical Meaning | Cautious Interpretation |
|---|---|---|
| **Time to block** | Time from Leaver effective time until critical access path is blocked | Distinguish temporary containment from final revocation |
| **Time to verify** | Time until target reaches and verifies target state | Do not substitute dispatch time |
| **Deprovisioning success rate** | Percentage of targets/cases reaching required state | Clearly define denominator and missed objects |
| **Residual access count** | Number of out-of-policy residual accounts/permissions | Detect local grants and tokens where possible |
| **Partial failure rate** | Percentage of workflows only partially completed | Do not lump PARTIAL into SUCCESS |
| **Retry backlog / oldest pending** | Slow or stuck queues | Prioritize overdue cases with sensitive privileges |
| **Orphaned account count** | Accounts unmapped to valid identity/owner | Verify before deletion |
| **Post-termination access signals** | Access after effective milestone | Distinguish late logs, valid events, and suspicious behavior |
| **Exceptions past due** | Exceptions unclosed by deadline | Must have owner and resolution time |

SLA/SLO targets should reflect resource type, organizational requirements, and risk impact. Production admin accounts may demand different response than reading public docs; no single number suits every enterprise.

## 15. Critical Mistakes and How to Avoid Them

### "IdP Disabled Means Leaver Is Complete"

False. SaaS may have separate sessions and local logins, apps may keep tokens, and direct grants may remain. Target inventories and readback are required.

### "SCIM Returned 200 OK So No Further Checks Needed"

False. The response confirms a technical step under the API contract; User, Group, role, and session state may differ or update asynchronously.

### "Keep Retrying Continuously Until Errors Disappear"

Unsafe. Bad credentials, wrong IDs, or policy denials do not self-heal; unbounded retries can clog systems, lose trails, or mis-grant permissions if events arrive out of order.

### "HTTP 404 Means the Account Is Definitely Deleted"

Not necessarily. You may have used the wrong account ID, wrong tenant, wrong endpoint, or the user has a second account. Verify mappings and actual resources.

### "Removing the Source Group Is Enough"

Incorrect if the target holds local roles, direct grants, nested groups, or stale token claims. Inspect effective access.

### "Permanently Deleting the Account Is the Best Revocation Method"

Not always. Retention rules, data ownership, audit records, and asset handover may require keeping the account in an inaccessible state. **Disable** and **delete** are two different decisions.

### "If State Cannot Be Read Back, Just Mark VERIFIED"

False. Represent unverified status, consider compensating controls, an accountable owner, and a deadline; never fabricate evidence.

### "Script Author's Leaver Means Deleting All Their Bots"

False. Determine whether the workload still serves the organization. If so, transfer owner and appropriate credentials while revoking personal permissions, avoiding script reliance on a departed person's account.

## 16. Scenario Exercises and Analysis Answers

### Scenario A: Connector Times Out After Sending Revoke Command

IAM calls the disable user API; the request times out. Next time, IAM plans to resend the same command and mark complete.

**Analysis:** Timeout does not prove the command failed to apply. Read back state before or after retry; use idempotent state-setting operations and mark `VERIFIED` only when account/permissions are actually right.

### Scenario B: Old Permissions Persist After Mover

Lan moves from Accounting to Audit. IAM removes `finance-approver` from the IdP, yet Lan can still approve invoices in SaaS.

**Analysis:** Check direct grants, other groups, local roles, caches, tokens/sessions, and SCIM support. Mover remains `PARTIAL` until actual approval permissions are revoked and verified.

### Scenario C: Stale Event Re-Grants Permissions

Binh is a Leaver; a delayed sync job resends a Joiner event containing `sales-admin`. Relying purely on the newly arrived event, the system could add permissions.

**Analysis:** Cross-check lifecycle version, effective date, and current authoritative state. Deprovisioning rules must block stale events from reactivating permissions.

### Scenario D: SaaS Has Only a Console, No Readback API

A legacy system requires manual admin action and offers no API to verify roles.

**Analysis:** Create a ticket with an accountable owner, action/reconciliation evidence per accepted procedure, an independent verifier if risk demands, and explicitly note test limits. Never label automated revocation proven by a non-existent API.

### Scenario E: API Key Not Linked to Departing Identity

A long-lived key created under `integration-prod` is still known by a departing engineer. It is unverified whether other services also use the key.

**Analysis:** Investigate owner, usage locations, and key scope; deploy replacement credentials for valid workloads, revoke the at-risk key under a proper plan to avoid unauthorized outages. Long term, separate keys/identities per workload.

## 17. Checklist for Closing a Deprovisioning Failure Case

Before declaring a JML event finished, answer:

1. **Identity:** are identity ID and target account mappings accurate, avoiding targeting the wrong person?
2. **Source and timing:** are the Leaver/Mover event authoritative, with accurate effective date and state version?
3. **Scope:** have IdP, SaaS, internal apps, cloud, VPN, local accounts, service principals, API keys, and shared permissions been inventoried?
4. **Desired state:** must each target be disabled, downgraded, token/key-revoked, or kept inaccessible for data retention?
5. **Containment:** were privileged rights or dangerous access paths restricted promptly?
6. **Connectors:** were errors classified accurately, credentials/mappings/quotas fixed, and retries executed per system capability?
7. **Event ordering:** does the workflow prevent re-ingesting stale events and re-granting permissions post-Leaver?
8. **SCIM/SSO:** was account provisioning separated from authentication, with sessions/tokens handled?
9. **Residual access:** were direct grants, nested groups, local roles, RBAC/ABAC, sessions, and PAM/JIT examined?
10. **Workloads:** were service accounts / bot custodians handed over or revoked matching business status?
11. **Readback:** is there evidence that actual target permissions comply with policy, or is it still PENDING/PARTIAL?
12. **Audit:** are event ID, approvals, commands, errors, containment measures, owner, and verification time captured?
13. **Escalation:** do open cases have owners, deadlines, alerts, and compensating controls?
14. **Recurrence prevention:** were target inventories, reconciliation, monitoring, and discrepancy procedures improved?

---

**Key takeaway:** Successful deprovisioning is not merely **sending a delete or disable account command**, but bringing identities and access paths to permitted states and then **verifying effectiveness at target systems**. When deprovisioning fails, assess impact, contain dangerous privileges, handle retries/idempotency, and reconcile IdP–SCIM–SSO–applications, including RBAC/ABAC, sessions/tokens, and service accounts. Managing `PARTIAL`/`ESCALATED` states honestly with evidence is the foundation for reducing residual access across the Joiner–Mover–Leaver lifecycle.
