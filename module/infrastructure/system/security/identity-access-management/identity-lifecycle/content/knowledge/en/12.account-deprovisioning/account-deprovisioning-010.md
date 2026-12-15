# Deprovisioning Verification in the IAM Identity Lifecycle

**Deprovisioning verification** is the process of collecting and evaluating evidence that accounts, access permissions, sessions, and credentials slated for revocation have **actually lost validity across the relevant target systems**. This process runs after or in parallel with disable, group-removal, token-revocation, certificate-revocation, and account-closure commands. The goal is to answer one concrete question: **after the mandatory revocation timestamp, does the subject retain any path to perform prohibited actions?**

This lesson belongs to the **Account deprovisioning** chapter of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. In **Joiner–Mover–Leaver (JML)** identity lifecycle management, Joiner must be granted access on time, Mover must remove invalidated permissions upon role changes, and Leaver must terminate access paths per policy. Verification ties together identity/HRIS sources, **IdP**, **SSO**, **SCIM**, **RBAC/ABAC**, service accounts, auditing, and the goal of reducing **residual access**.

**Introductory scenario:** An resigns at 17:00. The IAM system sent a command to lock the IdP account, and a SaaS app returned HTTP 200 for the update request. However, An might still hold an application session logged in since morning, document view access shared directly, a previously created API key, and a local account unlinked from SSO. Reporting "lock command sent" does not prove all these paths stopped working. Outcomes must be verified at each policy enforcement point.

## 1. Distinguishing Execution from Deprovisioning Verification

| State or Action | Claim That Can Be Drawn | What Cannot Yet Be Concluded |
| --- | --- | --- |
| HRIS emits Leaver/Mover event | HR source announced an effective change. | IdP or SaaS actually removed permissions. |
| IAM enqueues command | A revocation job was created and queued for processing. | Connector reached the target system. |
| Connector receives HTTP 200/204 | Endpoint responded successfully per API contract. | All effective permissions, sessions, and tokens are gone. |
| IdP marks account disabled | IdP applied new account state per policy. | All SSO sessions and local SaaS sessions ended. |
| SCIM User set to active=false | User attribute at target system changed if readback confirms. | App definitely blocks all API keys, sessions, or other accounts. |
| Group/role removed | One permission-granting source was eliminated. | No direct grants, ACLs, nested groups, or inherited rights remain. |
| Access test denied | One specific access path/action type is no longer permitted at test time. | All other access paths were also revoked. |
| Full mandatory scope reconciled | Defined criteria each have appropriate evidence. | Previously copied offline data vanished by itself. |

A sound process cleanly separates **requested**, **applied**, **verified**, and **closed**. Reading back a configuration flag and performing controlled access probing are complementary forms of evidence, not complete substitutes for one another.

### Why Is This a Critical Security Issue?

- **Residual access:** departing or transferring personnel can still access legacy data.
- **Privilege creep:** permissions accumulate across multiple Mover events because workflows only add without proving old permissions were lost.
- **Audit risk:** systems report "completed" without per-application and per-entitlement evidence.
- **Gaps from eventual consistency:** commands succeed at the source while target apps sync slowly or fail.
- **Independent access paths:** local accounts, personal access tokens, SSH keys, API keys, and secrets are not under direct IdP control.

**Definition of done must be scoped:** an organization may tolerate different latencies for general document reading versus payment approval. Yet each tier must have a clear **effective milestone, SLA, evidence, and violation-handling process**.

## 2. Identifying Objects Requiring Verification

Before running checks, IAM must build an **access-path inventory** for the subject and grant sources. You cannot verify a system you do not know exists or an unrecorded entitlement.

| Layer to Verify | Example | Meaningful Evidence |
| --- | --- | --- |
| **Identity source** | HRIS, contractor records, sponsor. | Current status, effective timestamp, trusted event ID/revision. |
| **Central login account** | IdP, AD/LDAP, directory. | Account disabled per policy; groups/roles removed; actual state read back. |
| **SSO and app sessions** | IdP sessions, SaaS session cookies, SAML/OIDC logins. | Old sessions blocked or APIs disallow actions past the mandated milestone. |
| **Access tokens and refresh tokens** | OAuth access tokens, refresh tokens, personal access tokens. | Revoked or expired per actual mechanism; resource servers reject old grants. |
| **SCIM/connectors** | SaaS User, Group, membership, active status. | User/Group read back from target system; mapping matches right person. |
| **RBAC and ABAC** | Roles, scopes, departments, tenants, projects, classifications. | Effective access at resources and current policy attributes. |
| **Direct / inherited rights** | Folder ACLs, nested groups, owner-based grants, delegated approvals. | No out-of-policy grant paths remain at enforcement points. |
| **Cloud and technical systems** | Cloud IAM, database roles, VPN, SSH keys, repositories, CI/CD. | Corresponding principals/credentials/permissions revoked per policy. |
| **Service accounts and secrets** | Vault read rights, trust policy edits, service account admin. | Departed person no longer controls workloads; potentially known secrets evaluated for rotation. |
| **Devices and offline data** | Company laptops, synced folders, device certificates, downloaded files. | Access rights revoked and device/data handling procedures confirmed within technical capability. |

**Scope must have an owner:** who is accountable for verifying which system; systems lacking connectors require manual evidence or approved compensating controls. Never mark "no errors" when state could not actually be read.

### Do Not Conflate User Identity With Every Associated Account

One employee may hold an IdP user account, a local account in a legacy app, a separate privileged account, API keys for scripts, test accounts, and service principal admin rights. These identifiers must connect via a **stable subject ID** and valid mappings. Emails or full names can change, collide, or be reused; never use them as the sole basis for deletion or revocation.

## 3. Verification Objectives for Joiner, Mover, and Leaver

| Event | Desired State | What Needs Verification |
| --- | --- | --- |
| **Joiner before effective date** | Account may be pre-staged without invalid business permissions. | Pre-provisioned account cannot access data ahead of effective date. |
| **Mover to new role** | Keep needed baseline rights, drop old-role rights, grant only approved new rights. | All old grant sources outside desired state lose validity; no SoD conflict window. |
| **Leaver** | Block logins and access paths; deprovision accounts/entitlements per policy. | Sessions, tokens, API keys, local accounts, and ACLs no longer grant access; mandatory targets revoked. |
| **Pre-hire cancellation** | Revoke all staged accounts and bootstrap credentials. | No active pre-hire accounts, invitations, or temporary credentials remain usable. |
| **Contractor contract end** | Revoke access per expiration date and sponsor scope. | Project access, shares, VPN, and SaaS accounts gone past valid time. |
| **Workload retirement** | Turn off technical identities and credentials of unneeded workloads. | All roles, trusts, certificates, API keys, and jobs using the identity are handled. |

For Mover, do not delete all permissions since baseline rights remain valid. For Leaver, do not keep login accounts active merely to preserve business data: ownership can be handed over, documents archived per retention, and **the departing person's access rights locked**.

## 4. Verification Process from Event to Conclusion

~~~mermaid
flowchart TD
    A["HRIS / authoritative source: Mover or Leaver"] --> B["Verify event, subject, effectiveAt, revision"]
    B --> C["Compute desired state and access-path inventory"]
    C --> D["Issue revocation commands per target"]
    D --> E["Read back account, group, role, credential states"]
    E --> F["Verify effective access / sessions per risk"]
    F --> G{"Mandatory criteria met?"}
    G -->|Met| H["Store evidence and close VERIFIED"]
    G -->|Mismatch| I["Retry / escalation / compensating controls"]
    G -->|Unobservable| J["BLOCKED: lacks verification capability"]
    I --> E
    J --> K["Owner handles, remediates, and re-verifies"]
    K --> E
~~~

The workflow has nine main steps:

1. **Verify event:** accept changes only from HRIS, sponsors, or delegated sources; read effective milestone, revision, subject type, approvals, and rationale.
2. **Identify subject and targets:** retrieve canonical subject ID; check mappings for each application account, direct rights, nested groups, vaults, devices, and privileged identities.
3. **Compute desired access:** based on current relationship status and RBAC/ABAC, determine which rights must be dropped and which kept under time-bound exceptions.
4. **Create verification plan:** each target/action has a deadline, risk tier, evidence type, accountable party, and PASS criteria.
5. **Execute revoke/deactivate:** call IdP, SCIM, target APIs, PAM, vault, CA, or manual tickets depending on resource type.
6. **Read back configuration:** inspect account/group/ACL/certificate status and mappings at target. Never treat initial request results as sole evidence.
7. **Verify effective access:** for critical paths, prove old sessions or old permissions can no longer execute actions; test within authorized, safe limits.
8. **Reconcile discrepancies:** distinguish still-active permissions, unsynced states, connector failures, alternate grant sources, and unverifiable cases.
9. **Close case based on evidence:** finalize only when mandatory criteria pass or unhandled exceptions are approved and tracked distinctly per policy.

**Principle:** a task returning "success" is a technical execution result; **VERIFIED** is a state and permission verification outcome under a separate contract.

## 5. Deprovisioning States and Transition Conditions

~~~mermaid
flowchart LR
    P["PENDING"] --> R["REVOKE_IN_PROGRESS"]
    R --> A["APPLIED"]
    A --> V["VERIFICATION_IN_PROGRESS"]
    V --> D["VERIFIED"]
    R --> E["RETRYABLE_FAILURE"]
    E --> R
    V --> E
    V --> B["BLOCKED / EXCEPTION"]
    B --> V
    D --> C["CLOSED"]
~~~

| State | Meaning | Must Not Do |
| --- | --- | --- |
| **PENDING** | Event and plan recorded, not yet executed. | Report permissions revoked. |
| **REVOKE_IN_PROGRESS** | Processing requests across one or more targets. | Equate overall status with one successful target. |
| **APPLIED** | Target system received/processed command per API. | Ignore readback or old sessions. |
| **VERIFICATION_IN_PROGRESS** | Checking status and effective access. | Close case with missing evidence. |
| **VERIFIED** | All mandatory verification criteria met. | Assume out-of-inventory scope was also handled. |
| **RETRYABLE_FAILURE** | Transient error: timeout, rate-limit, service unavailable. | Blindly retry in ways that re-create rights or mis-delete. |
| **BLOCKED** | Missing mapping, insufficient connector rights, unresolvable discrepancy, or unobservable. | Mark successful merely because a ticket opened. |
| **EXCEPTION_APPROVED** | Justified discrepancy/delay with deadline and compensating controls. | Treat exception as equivalent to actually revoked access. |
| **CLOSED** | Case finished per closure policy and evidence saved. | Lose evidence or hide open exceptions. |

A system may choose different state names; what is mandatory is distinguishing **command dispatch, verification outcome, unresolved errors, and conditionally accepted exceptions**. Active exceptions must have an owner and review timestamp; never report overall "fully revoked" if a temporary access path remains allowed.

## 6. Two Evidence Groups: Configuration and Access Capability

### 6.1. Configuration Readback

This means **re-reading actual state** from target systems:

- IdP returns account disabled and groups/roles removed.
- SCIM User switched to `active=false` or group no longer lists member.
- Vault holds no ACLs for user; PATs/SSH keys are revoked.
- Database no longer has inappropriate grants or roles.
- Gateway/PKI confirms certificates or credentials are blocked.
- Application records permissions expired or local account disabled.

**Readback must be sufficiently fresh** and tied to the exact account ID. Data read from stale caches or IAM's internal tables cannot prove the target system applied changes if synchronization failed.

### 6.2. Effective-Access Verification

This verifies that **access decisions** at enforcement points actually changed properly:

- New login requests by a Leaver subject are rejected.
- Requests from **old application sessions** can no longer perform protected actions.
- Old access tokens, if cryptographically valid, cannot exercise revoked permissions within required assurance/SLA.
- Mover accounts can no longer read or export data scoped to the old role.
- Direct API paths do not bypass checks merely because UI menus are hidden.

Testing must be **authorized and non-destructive**: use test environments, synthetic resources, read-only probes, or platform permission-inspection tools. Never use real customer data or a departing employee's account to test transaction-creating actions. When direct testing is infeasible, record limitations and add other trusted evidence; never mark PASS "by assumption."

### 6.3. Negative Tests and Positive Controls

A negative test is meaningful only if you know the test method works. For example, an API request returning 404 due to a wrong path does not prove a role was removed. Use a **positive control** on an authorized test principal to confirm the endpoint works, then test with the revoked credential/subject to confirm denial for the right reason. Outcomes must be interpreted by error code, policy decision, and correlated logs, avoiding mistaking network errors for authorization denials.

## 7. Verifying Deprovisioning via SCIM

SCIM 2.0 commonly syncs users and groups between IAM and SaaS applications. For Leaver, a connector may set **active=false**, update groups, or invoke other operations supported by the target system.

Illustrative request example:

~~~http
PATCH /scim/v2/Users/4dc0b44f-8ad3-42d0-aa7f-c3796c67c801 HTTP/1.1
Host: saas.example.org
Authorization: Bearer <connector-token-placeholder>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
~~~

This is an **example request**, not proof of success. Verify the target ID from a trusted mapping, API response, and **read back** the exact User resource after updating.

~~~http
GET /scim/v2/Users/4dc0b44f-8ad3-42d0-aa7f-c3796c67c801 HTTP/1.1
Host: saas.example.org
Authorization: Bearer <connector-token-placeholder>
Accept: application/scim+json
~~~

Items to evaluate:

1. **Exact target user:** do not rely on emails that can change or be reused; check ID and link to canonical subject.
2. **Active attribute:** response reflects accurate status within permitted time.
3. **Groups/roles:** whether memberships and direct grants remain; `active=false` does not always delete groups automatically.
4. **Local logins/sessions/tokens:** whether the app blocks local logins and old sessions; behavior depends on product.
5. **Sync responses:** when SaaS processes asynchronously, verify after application completes.
6. **Non-SCIM grant sources:** API keys, admin-assigned direct roles, or local accounts may fall outside SCIM scope.

**SCIM is not a login session management protocol.** A SCIM PATCH returning HTTP 204 can indicate the change was accepted under the server contract, yet does not suffice to claim **all** SSO sessions, local sessions, API keys, or resource shares were revoked.

## 8. IdP, SSO, Access Tokens, and Refresh Tokens

Disabling an IdP account usually stops **new logins**, yet not all existing sessions immediately lose validity.

| Component | Residual Situation | Handling and Verification |
| --- | --- | --- |
| **IdP session** | User already held an SSO session prior to leaving. | Revoke/invalidate sessions per IdP capability; test new login request and inspect logs. |
| **SaaS local session** | App issues its own cookies, not checking IdP post-login. | Call logout/session termination API if available; test action from old session under control. |
| **OAuth refresh token** | Client can still obtain new access tokens. | Revoke refresh tokens/grants per provider; test refresh rejection. |
| **Self-contained JWT access token** | Signed token stays valid until expiration if resource server checks only signature/lifetime. | Appropriate token TTL; status/authorization version, denylist, introspection, or current permission check when fast revocation is needed. |
| **Opaque access token** | Token still accepted by resource server while introspection has not updated. | Revoke at token service and confirm resource server checks fresh status. |
| **Personal access token / API key** | Credential outside SSO sessions, existing independently. | Revoke each key/grant at target app; verify token rejection or revoked metadata. |
| **SAML assertion** | Assertion already consumed to create a local session. | Cannot treat "assertion expired" as proof the local session ended. |

**OIDC and SAML** exchange authentication results in SSO; **OAuth 2.0** typically issues access tokens to APIs. Logout mechanisms like front-channel/back-channel or session management can help, yet check **what apps actually implemented and handle**. Never promise "instant logout across all apps" without verification paths.

### Notes on JWTs

An unexpired JWT with a valid signature **cannot have its signature invalidated remotely**. If APIs check only issuer, audience, signature, and expiration without checking current permission status, tokens holding old roles may remain usable until expiration. Therefore, sensitive resources require supplemental revocation designs, such as:

- Checking current account/entitlements on the backend for sensitive actions.
- Using short-lived tokens alongside revocable refresh tokens.
- Using token introspection or blocking policies by token/session ID where appropriate.
- Enforcing policy/permission versions and rejecting tokens carrying stale versions by design.
- Measuring the **maximum residual window** and testing at gateways/resource servers.

**Never store real access tokens or refresh tokens in audit evidence.** Use IDs, non-sensitive metadata, and protected logs to prove state.

## 9. RBAC, ABAC, ACLs, and Multi-Path Permissions

A permission can be granted from multiple sources. Therefore, revoking **one source** does not necessarily make the **effective permission** disappear.

For example, an employee has permission to read Sales reports via:

1. Membership in group **Sales-Reader** in IdP.
2. Direct role **Sales-Export** in the application.
3. Document-sharing ACL created by a team lead.
4. Attribute **department=Sales** evaluated by ABAC policy.
5. Session caching old roles.

Upon Mover to Finance, inspect every path no longer valid while preserving baseline employee rights.

~~~text
actual_effective_access = union(
    idp_inherited_roles,
    nested_groups,
    application_direct_grants,
    object_acl_or_relationships,
    abac_decisions,
    active_session_or_token_permissions
)

revocation_verified =
    no_unapproved_path_remains_for(target_action, target_resource)
~~~

These two formulas are a **conceptual model**. In real systems, deny/allow precedence, inheritance policies, conditions, and decision sources can be more complex than simple set union. Evaluate at the **Policy Enforcement Point** of the backend or resource server.

**Do not verify merely by hiding UI menus.** An API can allow access if the backend fails to check tenant, object-level permissions, and policy state. This relates to **Broken Object Level Authorization (BOLA/IDOR)**.

### Separation of Duties (SoD)

When an employee moves from a request-creation role to an approval role, old rights must be removed before new rights are opened if the two roles conflict. Evidence must include old-right revocation time, new-right grant time, policy outcomes, and any handled overlap windows.

A handover exception must have **resource scope, actions, approver, expiration, and an automatic revocation mechanism**, flagged separately. Never record "fully revoked" while an exception still lets the subject perform part of the old actions.

## 10. Service Accounts, Secrets, and Indirect Access

Residual access can stem from a **service account** or workload previously managed by the transferring/departing person. For instance, an engineer may have:

- Read client secrets or private keys from a vault.
- Edited CI/CD pipelines to use production credentials.
- Modified service principal trust policies.
- Granted access to Kubernetes namespaces, cloud roles, or deployable repositories.
- Used previously copied tokens despite vault read rights just being removed.

On Leaver/Mover, verify:

1. The former person's **administrative** rights over service identities were revoked.
2. **Read/edit secret** rights in vaults and repositories were removed.
3. Long-lived credentials they might have known were **evaluated for rotation/revocation** per risk; removing current read rights cannot revoke already-exposed secret copies.
4. Runtime service accounts continue functioning properly if still needed, with new owners and least privilege.
5. Unused service accounts are decommissioned under their own lifecycle: disabled, keys/certificates revoked, roles removed, jobs stopped, and reconciled.

**Do not mistakenly delete a shared service account just because one employee resigns.** Hasty deletion can cause system outages. The right process revokes personal access, transfers ownership, assesses secrets, and deprovisions workload identities only when workloads genuinely cease use.

## 11. Building a Verification Evidence Contract

Each target needs its own **PASS criteria**. A sample record may store:

~~~yaml
verificationCaseId: deprov-2026-0421
subjectId: person-4821
eventType: LEAVER
eventRef: trusted-hris-event-2045
effectiveAt: "2026-11-23T10:00:00Z"
policyVersion: leaver-verification-v3
scope:
  - target: workforce-idp
    accountRef: idp-user-4821
    expected:
      accountEnabled: false
      affectedSessionsAllowed: false
    evidence:
      configReadback: PASSED
      sessionCheck: PASSED
      verifiedAt: "2026-11-23T10:00:12Z"
  - target: finance-saas
    accountRef: scim-user-94
    expected:
      accountActive: false
      oldTokenCanAccess: false
    evidence:
      configReadback: PASSED
      oldTokenCheck: PENDING
      lastCheckedAt: "2026-11-23T10:00:25Z"
ownerTeam: iam-operations
overallStatus: VERIFICATION_IN_PROGRESS
~~~

This is **illustrative YAML**, not the schema of a specific IAM product. The overall status must remain **VERIFICATION_IN_PROGRESS** because token verification in Finance SaaS is not finished. Never transition to VERIFIED merely because `configReadback` passed.

Metadata typically needed:

| Information Group | Purpose |
| --- | --- |
| Subject, event, source, revision | Identifies exact person/event, prevents overwriting with stale events. |
| Effective milestone, applied time, verified time | Measures latency and proves SLA compliance. |
| Target ID, action, resource scope | Distinguishes which permissions were revoked in which systems. |
| Policy version and PASS criteria | Explains why a status was finalized. |
| Evidence type, source, and timestamp | Distinguishes readback, access test, or manual confirmation. |
| Request/correlation ID | Links HRIS, IAM, IdP, SCIM, SaaS, and gateway logs. |
| Errors, retries, owner, exception expiry | Next actions for discrepancies or blockers. |

**Never include passwords, access tokens, refresh tokens, private keys, or secrets in evidence.** Store only reference identifiers and minimal metadata per data protection policies; restrict log access and retention duration.

## 12. Readback, Consistency, and Handling Asynchronous Events

Many applications apply changes under **eventual consistency**: SCIM reports success, yet the authorization engine or app nodes have not synced immediately. Verification needs controlled retry design:

1. Read back state after the command is accepted.
2. On mismatch, determine whether **not yet applied**, **syncing**, or **another grant path exists**.
3. Retry with backoff/jitter within permitted time bounds; honor `Retry-After` when present.
4. If sensitive permissions remain usable past allowed thresholds, apply **compensating controls** such as blocking at gateway/identity layers if designed and approved.
5. Escalate to the application owner when SLA is breached or observability is lacking.
6. Continue storing readback attempts and mark VERIFIED only when criteria are met.

### Preventing State Reversal From Stale Events

Suppose An is already a Leaver, yet an old Mover event is redelivered from a queue. If the consumer fails to check revision and **current HR state**, it may recreate accounts or roles. Processes need:

- Event ID and version/revision from authoritative sources.
- Idempotency key by subject, target, and operation type.
- Comparison against current desired state before any update/retry.
- Blocking states that re-grant permissions conflicting with Leaver or effective timestamps.
- Post-operation readback to detect drift.

**Timeout is not absolute proof of failure.** A revoke command may have applied even though the response was lost. Retries should read state first to prevent reverse operations or unnecessary errors.

## 13. Pseudocode: Orchestrating Deprovisioning Verification

The Java snippet below expresses logical flow, **not production-ready code**. Specific connectors must safely implement behavior matching the capabilities of the IdP, SCIM, application, and session management system:

~~~java
// Pseudocode: event comes from a trusted source, not a self-asserted request.
VerificationReport verifyDeprovisioning(TrustedLifecycleEvent event) {
    policy.assertTrustedEvent(event);

    WorkforceState current = hrRepository.currentState(event.subjectId());
    if (!policy.matchesCurrentLifecycle(event, current)) {
        return VerificationReport.blocked("stale_or_inconsistent_event");
    }

    DesiredAccess desired = accessPolicy.desiredAfterEvent(current, event);
    AccessInventory inventory = identityRegistry.resolveAllKnownTargets(
        event.subjectId()
    );

    VerificationReport report = new VerificationReport(event.id());

    for (AccessTarget target : inventory.targets()) {
        TargetVerificationPlan plan = policy.planFor(target, desired);

        try {
            // Read actual state at target, do not rely solely on prior revoke output.
            AccountState account = connector(target).readAccount(target.accountId());
            Entitlements entitlements = connector(target).readEffectiveAccess(
                target.accountId()
            );
            CredentialState credentialState = connector(target)
                .readCredentialAndSessionState(target.accountId());

            boolean configMatches = plan.matchesExpectedConfiguration(
                account, entitlements, credentialState
            );

            // Read-only/authorized probe; if unsupported, return NOT_OBSERVABLE,
            // do not assume PASS.
            AccessProbeResult probe = accessVerifier.verifyApprovedProbes(
                target, plan
            );

            if (configMatches && plan.acceptsProbeEvidence(probe)) {
                report.markVerified(target.id(), probe.evidenceRef());
            } else {
                report.markUnverified(target.id(), plan.explainMismatch(probe));
            }
        } catch (TransientConnectorFailure ex) {
            report.markRetryable(target.id(), ex.safeCode());
        } catch (MappingOrPolicyFailure ex) {
            report.markBlocked(target.id(), ex.safeCode());
        }
    }

    // All mandatory targets must succeed; missing coverage is not PASS.
    if (report.allMandatoryTargetsVerified()
            && report.hasNoUnapprovedResidualAccess()) {
        report.markVerifiedAt(clock.now());
    }

    auditStore.persistWithoutSecrets(report);
    return report;
}
~~~

Key contracts:

- **Read actual state** at targets, not merely checking IAM job records.
- **Confirm full coverage** of inventory; unreadable targets must report missing evidence.
- **Check effectiveness** as well when permissions may persist via sessions/tokens/caches.
- **Do not confuse environment errors with access denied:** probes must be able to explain results.
- **Do not self-approve exceptions:** only valid policies/approvals authorize exception state, which must not be equated with VERIFIED.
- **Never log secrets**; protect audit evidence.

In real products, tests with old credentials must be authorized by the organization and guaranteed not to expose secrets or perform destructive actions.

## 14. Verification Test Matrix

| Scenario | Verification Observation | Expected Outcome |
| --- | --- | --- |
| IdP disabled Leaver account. | Attempt new login and read back user. | Login denied, account state accurate. |
| SCIM returns 204 yet User remains active. | Re-GET SCIM User after propagation interval. | Do not mark VERIFIED; retry/escalate per SLA. |
| SCIM active=false yet SaaS accepts old session. | Controlled probe using pre-Leaver session. | Deprovisioning criteria unmet; handle session/app. |
| Unexpired JWT carries old roles. | Probe via authorized test mechanism to protected API. | Old rights unusable; if still usable, flag discrepancy. |
| User removed from IdP group yet holds direct grant. | Read effective roles and test action. | Must drop direct grant before closing. |
| Mover joins Finance yet still reads Sales docs via ACL. | Evaluate ACL/resource authorization. | No Sales access remains outside approved exceptions. |
| Departed employee's personal API token still active. | Read token list and verify revoke status. | Token revoked or rejected by API. |
| User lost vault rights yet knows old secret. | Check rotation/revocation of appropriate credentials. | No path remains to use exposed secret per remediation goal. |
| SaaS account lacks readback API. | Review alternate test plan and owner confirmation. | Record limitation clearly; do not auto-PASS. |
| Probe gets 503 because target system is down. | Analyze error code / health check. | Result inconclusive; do not interpret as access denied. |
| Old Mover event arrives after Leaver. | Compare revision and HR current state. | Do not recreate revoked account or roles. |
| Connector times out revoking token. | Read token status before retry. | Do not duplicate erroneous ops; track to readback. |
| One target fails while all others PASS. | Aggregate status across mandatory targets. | Overall remains PARTIAL/BLOCKED, not CLOSED VERIFIED. |
| Account disabled yet previously downloaded offline files remain. | Check corresponding device/data workflows. | Never claim offline data is remotely wiped without evidence. |
| Service still runs via service account formerly managed by ex-employee. | Check owner, admin rights, secrets, and rotation. | Service handed over; ex-employee's rights removed. |

## 15. Practical Example: Leaver With Three Access Paths

**Context:** Huong leaves the company at 17:00 on 23/11. Huong has accounts at the IdP, CRM SaaS, and internal document system; previously also created a personal API token to query CRM.

### 15.1. Plan Before Effective Hour

IAM correlates Huong's subject to a stable ID, confirms the Leaver event from HRIS, identifies linked accounts, groups/roles, tokens, and shared permissions. Each target has an owner, SLA, action, and verification criteria. Known out-of-scope systems must be listed as a **coverage gap** for handling.

### 15.2. Operations at 17:00

1. Disable IdP account, revoke sessions and credentials per implementation capability.
2. SCIM connector sets CRM User inactive, removes invalidated groups/entitlements.
3. Revoke personal API token in CRM and block Huong's other API paths.
4. Document system removes groups, direct ACLs, and transfers ownership of retained documents per policy.
5. Reconcile local sessions of CRM/docs and check related devices/secrets if any.

### 15.3. Verifying Each Outcome

| Target | State After First Check | Next Action |
| --- | --- | --- |
| IdP | Account disabled, new login denied. | Save evidence; assess remaining sessions. |
| CRM SCIM | `active=false` per readback. | Check local sessions and API tokens. |
| CRM API token | Token still shows active status. | Revoke and recheck before closing. |
| Document system | Group removed, yet direct folder ACL remains. | Revoke ACL and recheck read permissions. |

At this moment, the accurate conclusion is **deprovisioning incomplete** despite IdP and SCIM succeeding. Only after the token is revoked, the ACL removed, old sessions blocked per policy, and remaining steps reconciled does the case satisfy VERIFIED.

### 15.4. When an App Cannot Revoke Sessions Immediately

If CRM has sessions that do not support instant revocation, clearly record the **remaining validity window**, risk level, expected expiration time, and compensating controls such as blocking at gateway, network restrictions, or checking current permissions. Never use phrases like "all access instantly disabled" when architecture does not support it. Organizations must pick appropriate SLAs and upgrade systems if the risk window is unacceptable.

## 16. Mover Example: Retaining Needed Rights and Removing Old Rights

**Context:** Nam transfers from Sales to Finance. The goal is not deleting the entire identity or re-registering SSO, but adjusting **effective access**.

~~~text
KEEP    employee.email
KEEP    employee.portal.read
REVOKE  sales.crm.customer.read
REVOKE  sales.crm.export
REVOKE  sales.drive.shared-folder
REVOKE  sales-service-secret.read
GRANT   finance.invoice.approved.read (after approval)
DENY    finance.payment.approve (not part of role)
~~~

Verifications to observe:

- IdP/SCIM no longer holds invalid Sales groups.
- CRM no longer holds direct roles, ACLs, or sessions allowing reading/exporting Sales data.
- Nam no longer has vault/CI/CD rights for the old service; known credentials handled per risk.
- Common access rights still work, avoiding accidental over-revocation.
- Finance receives only approved permissions, with no SoD conflicting pairs.
- If temporarily handing over Sales data, exceptions must have resource scope, expiration, and separate auto-revocation evidence.

**One old permission can arrive via multiple paths.** Removing the Sales role in IdP is insufficient when direct ACLs or entitlement caches still allow access. Check effective permissions per critical resource.

## 17. Auditing, SLAs, and Effectiveness Metrics

Each deprovisioning event should have a timeline:

1. **effectiveAt:** milestone when permissions must end per HR source/policy.
2. **receivedAt:** when IAM received and verified the event.
3. **requestedAt:** when revocation commands were dispatched to targets.
4. **appliedAt:** when target confirmed the operation was applied.
5. **verifiedAt:** when evidence at enforcement points met criteria.
6. **closedAt:** when workflow closed after handling all targets/exceptions per policy.

**Revocation latency** should be measured up to **verifiedAt** per target/permission type, not merely until the connector gets HTTP 200. Metrics and logs should use UTC or explicit timezones to prevent mistaking effective milestones.

| Metric | Interpretation | What to Watch Out For |
| --- | --- | --- |
| **Verification completion rate** | Percentage of cases with complete mandatory evidence. | Do not count "opened" tickets as complete. |
| **Revocation latency by target** | Duration from `effectiveAt` to `verifiedAt`. | Each system has different mechanisms and SLAs. |
| **Residual access count** | Number of old rights still usable or mismatching desired state. | Separate valid exception rights from policy violations. |
| **Unverified target count** | Targets whose state cannot be read, lacking coverage or evidence. | Do not interpret "not detected" as "does not exist." |
| **Retry / connector failure rate** | Rate of sync errors, overdues, and escalations. | Every retry must preserve idempotency. |
| **Orphaned account count** | Accounts lacking valid subject or owner yet still active. | Include local accounts and service accounts. |
| **Stale session/token exposure** | Window where old sessions/tokens remain accepted. | Must measure at resource servers, not just IdP. |
| **Exception aging** | Exceptions still open or past due. | Temporary rights must genuinely auto-revoke, not merely send reminders. |

**SLAs do not guarantee instantaneous revocation.** Especially sensitive resources may require blocking permissions near real-time at enforcement points; for legacy systems, architecture must clearly state limits and risk-reduction options.

### Protecting Audit and Personal Data

Store only enough evidence for auditing, with access controls, retention, and tamper protection. Avoid storing identity-document data, session cookies, OTPs, real tokens, or secrets. When checking token states, use safe IDs/metadata per system contract.

## 18. Common Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Reporting complete immediately when HR sends Leaver. | Target apps have not changed permissions yet. | Track progress per target and VERIFIED criteria. |
| Trusting SCIM HTTP 200/204 as sufficient. | Local sessions or direct grants survive. | Read back User/Group and verify effective access per risk. |
| Disabling only the IdP account. | API keys, SaaS local logins, old sessions still work. | Inventory all access paths and revoke at each target. |
| Deleting roles only, ignoring ACLs. | Access via shared folders/objects remains. | Check effective permissions and grant sources. |
| Ignoring already-issued JWTs. | Old access tokens accepted until expiration. | Design appropriate TTL/revocation/current-policy checks. |
| Probe gets 404/503 and concludes denied. | Route errors or outages mistaken for authorization deny. | Positive control, policy codes, and correlated logs. |
| Not storing canonical ID → target ID mapping. | Deprovisioning the wrong account. | Verify stable identifier linkages. |
| Retrying stale events without checking revision. | Restores account after Leaver. | Compute desired state from current source, prevent replay. |
| Closing case while "unknown" targets remain. | Unknown whether permissions were revoked. | BLOCKED/coverage gap with owner and verification plan. |
| Removing vault access without checking exposed secrets. | Former person still uses copied secrets. | Assess credential rotation/revocation and workload authorization. |
| Deleting running service account when owner leaves. | Service outage. | Transfer owner, revoke personal rights, keep needed workloads. |
| Promising offline data wipes immediately after disable. | Claims exceed technical capability. | Manage devices/data and clearly state offline revocation limits. |

## 19. Deprovisioning Case Closure Checklist

Before moving a case to **CLOSED**, the responsible party must answer with evidence:

1. Is the **event source** valid, with the right subject ID and effective time?
2. Has the **inventory** covered relevant apps, privileges, tokens, local accounts, ACLs, and access paths?
3. Has **desired state** clearly identified permissions to revoke and permissions still valid (especially for Mover)?
4. Have **revocation commands** been executed and states recorded per target system?
5. Does **readback** of accounts, groups, roles, credentials, and ACLs match expected outcomes?
6. Have **sessions/tokens** and API permissions been evaluated for effectiveness per risk/SLA?
7. Have **service accounts, vaults, CI/CD**, and credentials previously controlled by the departed person been reviewed?
8. Do **discrepancies, retry errors, and exceptions** each have an owner, deadline, and distinct status?
9. Does the **audit** include timestamps, correlation IDs, policy versions, and secret-free evidence?
10. Does the **conclusion** state clear scope limits without claiming more than what was genuinely verified?

If any mandatory condition is unmet, the outcome must be **not yet VERIFIED / BLOCKED** or an approved exception status, rather than "closing just to meet KPIs."

## 20. Self-Check Questions

**Question 1.** SCIM connector reports success and User has `active=false`. Can we conclude all access has ended immediately?

**Answer:** No. Read back related entitlements and evaluate local login paths, sessions, tokens, API keys, and ACLs per the target app's capabilities and policy.

**Question 2.** What is the difference between APPLIED and VERIFIED states?

**Answer:** APPLIED indicates the operation was applied by the target per technical contract. VERIFIED requires evidence of configuration and/or effective access at enforcement points matching defined verification criteria.

**Question 3.** Why is using HTTP 503 from an API as deprovisioning evidence wrong?

**Answer:** HTTP 503 reflects service unavailability, not IAM authorization denial. Probes/positive controls or appropriate state evidence are needed to draw conclusions.

**Question 4.** Why might removing a group in the IdP be insufficient to remove document viewing rights?

**Answer:** The user may still hold direct ACLs, nested groups, share links, or cached sessions. Check all grant paths of effective access at the resource.

**Question 5.** A departing employee previously had read access to a service account's secret. Is removing current vault permissions enough?

**Answer:** Not necessarily. If that person ever viewed or copied the secret, evaluate credential rotation/revocation as well as workload-control rights like CI/CD, trust policies, and repositories.

**Question 6.** Why can an exposed JWT access token still be usable after a role is removed?

**Answer:** A self-contained JWT with a valid signature can be accepted by resource servers until expiration if servers do not check revocation or current permissions. Architectures need mechanisms to stop old permissions within required SLAs.

**Question 7.** On Mover, must all of an employee's old accounts and roles be deleted?

**Answer:** No. Compute desired state per the new role, retain valid baseline access, revoke inappropriate old rights, and avoid Segregation of Duties conflicts. Verify both retained and removed portions accurately.

**Question 8.** When a SaaS system does not allow reading back permissions, should it default to PASS because the connector sent the command?

**Answer:** No. Clearly record the lack of observability, apply controlled alternative proof methods or escalate per policy; never convert unverified results into successes.

---

**Key takeaway:** Deprovisioning verification means **proving access has lost validity**, not merely proving a command was sent. A reliable outcome must encompass **right identity, right targets, right timestamps, right entitlements, sessions/tokens, and evidence at enforcement points**. Combining HRIS, IdP/SSO, SCIM, RBAC/ABAC, service accounts, and auditing enables IAM to control residual access across **Joiner–Mover–Leaver**.
