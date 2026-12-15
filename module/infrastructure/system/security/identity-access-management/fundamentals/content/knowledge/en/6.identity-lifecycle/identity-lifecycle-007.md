# Identity deactivation

## Goals and context

**Identity deactivation** is stopping an identity from using access capabilities within a defined scope, following an authoritative decision and starting from an effective time. In an IAM system, this operation can affect accounts, permissions, sessions, tokens, keys, and linked applications.

For example, employee Mai's contract ends at 17:00. Locking login at the IdP at that exact time is a necessary step. However, if Mai can still use an internal portal session or an already-issued personal access token, the goal of stopping access is incomplete.

This lesson belongs to the **Identity lifecycle** chapter, helping learners:

- Distinguish deactivation from temporary lockout, entitlement removal, account deletion, and data erasure.
- Determine the scope requiring deactivation across human user identities and workload identities.
- Design workflows with effective timestamps, stale-event resistance, and sync-failure resilience.
- Evaluate effectiveness using evidence from target systems, sessions, and access paths.
- Connect deactivation to SSO, OAuth/OIDC, SCIM, privilege management, and auditing.

States, data, and pseudocode in this lesson are design examples. API details and behaviors must be verified against each provider.

## 1. What gets deactivated?

### 1.1. Distinguish lifecycle operations

| Operation | Primary purpose | What cannot be inferred |
| --- | --- | --- |
| Deactivation | Stop access capability within decision scope | Data was deleted or all applications finished processing |
| Suspension | Temporarily pause per a condition or decision | When time ends, all old permissions should automatically restore |
| Lockout | Block or delay authentication, usually via login protection mechanisms | All sessions, tokens, or other access paths were revoked |
| Entitlement revocation | Remove a specific role, group, or permission | Entire identity is no longer allowed to operate |
| Deprovisioning | Execute process to revoke provisioned accounts and permissions | Every step must be physical deletion |
| Deletion | Delete accounts or data within defined scope | All credentials and data copies ceased to be usable |

State names across products may differ. Integration profiles must describe actual behavior rather than merely mapping "disabled" in one system to "inactive" in another.

NIST SP 800-63A-4 distinguishes the subscriber account lifecycle, suspending or terminating accounts, and handling post-termination information per retention policies. This supports separating stopping access from immediate data erasure. [NIST — Subscriber Accounts](https://pages.nist.gov/800-63-4/sp800-63a/accounts/).

### 1.2. One person may have multiple accounts

Mai may hold:

- A regular work account.
- A separate administrative account.
- A local account in an application.
- A guest identity in a partner tenant.
- Personal credentials to access Git or APIs.
- Administrative permissions over a service account.

Map from a stable internal identifier to related accounts and relationships. Searching solely by email can miss aliases, admin accounts, or changed emails.

One work relationship ending also does not automatically mean every relationship of the same person ends. For instance, someone may hold both an employee relationship and a guest account sponsored for other work. Policy must specify which relationship, tenant, and resources the decision applies to.

### 1.3. Administrative status differs from enforcement effectiveness

Deactivation can be viewed across three layers:

| Layer | Question |
| --- | --- |
| Decision | Who requested stopping access, on what basis, and at what time? |
| Enforcement | Which systems blocked login, stopped issuing tokens, and revoked permissions? |
| Verification | What evidence proves access paths were blocked as requested? |

An approved ticket proves a decision exists. It does not prove applications are denying access.

Similarly, a connector reporting a request was sent does not prove the receiving side applied it or invalidated old sessions.

## 2. When is deactivation needed and who holds authority?

### 2.1. Triggers

| Scenario | Typical decision source | What to determine |
| --- | --- | --- |
| Contract end or resignation | Designated HR source | Effective time and relationship scope |
| Contractor account expiration | Policy alongside sponsor | Whether a valid extension exists |
| Account compromise or credential exposure | Incident response workflow | Scope needing immediate block and recovery path |
| Account no longer needed | System owner or access review program | Relationship to duties and resources |
| Workload decommissioned | Service owner and change management | Remaining machine accounts, keys, and dependencies |
| User requests account closure | Protected intake workflow | Verify right subject and data needing processing |

These are illustrative role assignments. The organization must identify authoritative sources for each attribute and decision type.

A freeform email or an unauthenticated webhook event is insufficient to disable someone else's account. Connectors must verify source, authority, and identity mapping.

### 2.2. Effective timestamp

Distinguish:

- When the decision is recorded.
- When the request takes effect.
- When the identity is blocked centrally.
- When each target system applied it.
- When sufficient verification evidence exists.

If contract termination is scheduled ahead of time, the system can prepare a plan and execute at the approved time. If credentials are exposed, the workflow may require emergency blocking.

Processing deadlines and acceptable lag must be determined by the organization based on risk, access type, and enforcement capability. Do not cite a milestone like "24 hours" as a universal rule for all cases without basis.

Timestamps must include timezone or unified normalization. "17:00 on contract end date" without a timezone can cause premature or delayed deactivation.

### 2.3. Job transfer cases

If Mai only transfers from project A to project B, the goal may be removing project A permissions and granting approved new ones. Deactivating the entire identity may be inappropriate.

Conversely, keeping the account active is not a reason to keep all old permissions. Permission lifecycles must track work relationship lifecycles to prevent privilege accumulation.

## 3. What must the revocation scope cover?

A deactivation plan should list enforcement points:

| Component | Actions to design and verify |
| --- | --- |
| Directory and IdP | Block new authentication, stop issuing login results per policy |
| Internal applications | Disable local accounts and alternative login paths |
| Sessions | End or invalidate relevant sessions |
| OAuth grants and refresh tokens | Prevent issuing further tokens based on revoked permissions |
| Access tokens | Block usage per system's inspection and revocation mechanisms |
| Personal credentials | Handle PATs, API keys, SSH keys, certificates, or separate passwords |
| Roles and groups | Remove permissions in decision scope, including direct and inherited |
| Privileged systems | Block new privilege activation, handle active privileged sessions and rights |
| Resource ownership | Transfer or revoke resource administration rights per plan |
| SaaS and guest accounts | Enforce at each tenant, application, and related identity |

Inventory must not rely solely on applications listed on the SSO portal. A service may accept API keys or local accounts without going through the IdP.

Authenticators such as passkeys or security keys must also be considered within identity scope. Accepting authenticators for a deactivated account can be stopped without immediately collecting physical hardware at the exact same moment. For compromised credentials, apply corresponding remediation measures.

## 4. Sessions and tokens are commonly missed

### 4.1. Why locking the IdP is insufficient

After successful SSO, applications often maintain their own sessions. Subsequent requests may rely solely on the application cookie without querying the IdP again.

Thus, the IdP rejecting new logins does not make existing application sessions vanish. Notification, status check, or session management mechanisms are required at relying parties (RPs).

Logging out of a browser on one device also does not automatically block sessions on other devices, API tokens, or personal credentials.

### 4.2. OIDC Back-Channel Logout

OpenID Connect Back-Channel Logout lets an OpenID Provider send a logout request directly to an RP. The RP validates the Logout Token and identifies and invalidates matching sessions; internal session termination depends on the RP implementation. [OpenID Connect — Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html).

Integration profiles must determine:

- Do the IdP and RP support, configure, and reach each other?
- Which sessions does the logout request apply to?
- Does the RP validate issuer, signature, audience, and Logout Token conditions?
- When the RP is temporarily unavailable, what is the retry and verification mechanism?

This is a logout mechanism, not a full account lifecycle management protocol.

The specification further distinguishes revoking refresh tokens tied to offline access within standard logout contexts. Therefore, deactivation needs a dedicated token revocation policy; do not assume one logout revokes all offline access. [OpenID Connect — Back-Channel Logout Actions](https://openid.net/specs/openid-connect-backchannel-1_0.html#LogoutActions).

### 4.3. Access tokens and refresh tokens

Refresh tokens can be used to request new tokens. Issued access tokens may still be accepted by APIs if APIs check only signature, audience, and expiration without knowing updated state.

RFC 7009 defines token revocation. Revocation relationships among tokens, grants, and linked tokens depend on server behavior and supported token types. HTTP 200 is also returned when the submitted token is already invalid. [RFC 7009 — OAuth 2.0 Token Revocation](https://datatracker.ietf.org/doc/html/rfc7009).

Therefore, a success response for one token is not proof that all identity tokens across all clients and resource servers have been handled.

A plan must address all three:

1. Stop issuing or renewing tokens for revoked permissions.
2. Handle existing tokens at usage points.
3. Verify non-OAuth credentials leave no residual access path.

### 4.4. Token status checks and data freshness

RFC 7662 provides introspection for resource servers to query the authorization server on token status. The specification notes that caching results can create a window where a token was revoked yet the resource relies on stale state. [RFC 7662 — Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html).

A design may use introspection, identity state checks, revocation data, or security versions depending on architecture. Document explicitly:

- How state data is updated.
- How long caches remain valid and how they are refreshed on deactivation.
- Risk-based behavior when the state source is unavailable.
- Cases where stopping access is guaranteed only after token expiration.

For instance, a JWT with 20 minutes left and an API performing only offline validation creates a corresponding residual access window unless other controls exist. Short-lived tokens bound the window, yet do not create instant revocation by themselves.

Do not rotate shared signing keys just to handle one user when better mechanisms exist; rotating shared keys can disrupt all subjects and services using that key.

## 5. SCIM and account state in target applications

### 5.1. Understand `active=false` accurately

SCIM defines `active` as a user's administrative status. Exact meaning is defined by the service provider; a common example is `false` indicating suspension. [RFC 7643 — User Resource Schema](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1.1).

Never assume this attribute at every provider simultaneously:

- Invalidates active sessions.
- Revokes all API keys.
- Removes all groups.
- Deletes data.
- Blocks all local authentication paths.

Those behaviors must be confirmed in the integration contract and verified in practice.

### 5.2. Example update request

If the target system supports SCIM PATCH, an illustrative request like this can be used:

```http
PATCH /scim/v2/Users/u-1042 HTTP/1.1
Host: app.example.test
Content-Type: application/scim+json
Authorization: Bearer <connector-credential>

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
```

This is a sample for reading comprehension, not a runnable command. Endpoints, target accounts, and authentication methods must match actual integration.

RFC 7644 specifies PATCH as optional and provides service provider capability discovery. When versioning is supported, conditional version checks can reduce concurrent overwrite risk. [RFC 7644 — Modifying with PATCH](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.5.2).

### 5.3. Verify after updating

The connector can read the account back and record `active=false`. That is evidence of the account attribute at the target system.

To conclude access has stopped, also examine system behavior: new logins, old sessions, PATs, and access paths defined in the plan.

If the account is not found, verify correct mapping and whether another account exists. A "not found" response because the connector pointed at the wrong tenant does not prove the person no longer holds permissions.

## 6. Trackable and fault-tolerant deactivation workflow

### 6.1. Plan-driven execution

```mermaid
flowchart TD
    A[Decision from authoritative source] --> B[Identify right identity and scope]
    B --> C[Create plan with effective time]
    C --> D[Effective time reached]
    D --> E[Block access centrally]
    E --> F[Dispatch revocation jobs to systems]
    F --> G[Apps, sessions, tokens, permissions, and credentials]
    G --> H[Verify each enforcement point]
    H --> I{Sufficient evidence in scope?}
    I -->|Yes| J[Record completion]
    I -->|No| K[Track remainder and handle exceptions]
    K --> G
```

Tasks can run in parallel. For high risk, prioritize effective blocking points rather than waiting for auxiliary tasks to finish before stopping access.

For example, do not delay locking Mai's login access merely because a directory ownership transfer task failed. Ownership handover continues to be tracked and resolved separately.

### 6.2. Separate desired state and observed state

An illustrative record:

```json
{
  "identity_id": "person-1042",
  "scope": "corporate-workforce",
  "decision_id": "decision-82c1",
  "decision_revision": 18,
  "desired_access_state": "DISABLED",
  "effective_at": "2026-11-30T10:00:00Z",
  "central_access_state": "DISABLED",
  "workflow_state": "PARTIALLY_VERIFIED",
  "targets": [
    {
      "target_id": "hr-portal",
      "account_state": "DISABLED_CONFIRMED",
      "session_state": "REVOKED_CONFIRMED"
    },
    {
      "target_id": "project-saas",
      "account_state": "RETRY_PENDING",
      "session_state": "NOT_VERIFIED"
    }
  ]
}
```

Timestamps and IDs are examples only. Central state `DISABLED` must not mask that the SaaS app is still awaiting processing.

Overall status names should reflect actual evidence. If an authorized exception is accepted, reporting must clearly state the exception and compensating controls rather than calling it unconditional completion.

### 6.3. Accountable roles

| Role | Illustrative responsibility |
| --- | --- |
| Decision source owner | Confirm relationship, basis, and timing |
| IAM team | Orchestrate, map identities, and enforce centrally |
| Application owner | Ensure disablement behavior, sessions, and local access paths |
| Connector operations team | Monitor sync, retries, and reconciliation |
| Security team | Handle emergency blocks, investigations, and residual risk |
| Data or service owner | Transfer resources and related responsibilities |

For unfinished tasks, assign an owner, deadline, and priority. Dropping messages into a dead-letter queue without alerting does not resolve remaining access.

## 7. Preventing stale events, duplicates, and state overwrites

### 7.1. Two common ordering errors

**Stale event reactivation:** an "active" record from an earlier sync arrives after a termination decision and flips the account back to active.

**Late stale deactivation job:** someone was approved to return, yet an old deactivation command still executes and re-locks the account.

To avoid both errors, track current desired state and decision revision. Message receipt timestamps alone cannot determine which decision is newer.

When multiple sources exist, do not compare revision numbers generated by different sources directly. Authority rules and aggregation mechanisms are needed to yield a consistent lifecycle decision per scope.

### 7.2. Idempotency and transactional outbox

**Idempotency** ensures processing the same decision repeatedly causes no unintended side effects. For example, resending "ensure account is disabled" differs from a "toggle current state" operation.

**Transactional outbox** writes internal changes alongside tasks to be emitted in one durable transaction. This prevents cases where an account was marked DISABLED yet revocation jobs were never sent because a process crashed.

Pseudocode for central execution:

```text
execute_deactivation(decision_reference):
    begin_database_transaction()

    decision = load_approved_decision(decision_reference)
    identity = load_identity_for_update(decision.identity_id)

    require(decision.scope matches identity_scope)
    require(decision.is_authorized)

    current = resolve_current_lifecycle_decision(identity, decision.scope)

    if decision.revision != current.revision:
        record_superseded_work(decision)
        commit_database_transaction()
        return

    if now < decision.effective_at:
        ensure_scheduled_execution(decision)
        commit_database_transaction()
        return

    if decision_already_applied(decision.id):
        commit_database_transaction()
        return

    require(current.desired_state == DISABLED)

    identity.access_state = DISABLED
    identity.access_epoch = identity.access_epoch + 1
    identity.applied_revision = current.revision

    mark_local_sessions_invalid(identity, current.scope)

    for target in current.required_targets:
        insert_outbox_work_once(
            identity_id = identity.id,
            decision_revision = current.revision,
            target = target,
            desired_state = DISABLED
        )

    append_audit_record(identity, decision)
    mark_decision_applied(decision.id)

    commit_database_transaction()
```

External APIs are processed by workers after commit. Never hold a database transaction open while waiting on SaaS responses.

`access_epoch` is an illustrative internal mechanism, not a standard claim mandated by OAuth or SCIM.

### 7.3. Connectors still need race-condition control

Before executing work, connectors check the current decision. If the target system supports versioning or conditional updates, leverage them to prevent old commands from overwriting newer state.

Checking at the source before calling an API does not eliminate all races: state can change in between. Depending on target capabilities, combine work serialization per identity and target, version checks, and desired-state reconciliation.

If the target API lacks such support, document the limit and verify after the operation. Never describe a distributed workflow as an atomic transaction when no such guarantee exists.

### 7.4. Reconcile instead of trusting events alone

**Reconciliation** is periodically or on-demand comparing desired state with observed state.

Reconciliation can catch:

- Dropped messages.
- An application admin manually re-enabling an account.
- An application spawning a new local account.
- JIT provisioning recreating an account on federated login.
- Credentials missed during initial revocation.

JIT paths must also check current identity state. An old assertion or provisioning rule must never be allowed to restore a deactivated user.

## 8. Enforcement at applications and APIs

An application checking permissions only at login can continue accepting a deactivated user. Identify where state must be re-evaluated across request and session lifecycles.

Illustrative logic:

```text
authorize_request(request):
    credential = validate_request_credential(request)
    subject = resolve_subject_in_expected_tenant(credential)

    security_state = read_security_state_with_required_freshness(subject)

    if security_state.disallows_current_access:
        deny_request()

    if credential_has_security_epoch(credential):
        require(credential.security_epoch == security_state.current_epoch)

    require(session_is_acceptable_if_present(request, security_state))
    require(current_permissions_allow(
        subject,
        request.action,
        request.resource
    ))

    allow_request()
```

This design is effective only when the application obtains sufficiently fresh state and checks properly at enforcement points. Putting an epoch inside a JWT without the API comparing it to current state still lets stale tokens pass.

Do not merely check `is_active` in the UI or hide buttons. The backend must block corresponding actions.

In ABAC, work relationship status can act as a blocking condition. In RBAC, removing groups or roles must still reach replicas and caches. A deactivated account with stale permissions in a token must not keep permissions simply because the token carries that role.

Long-running operations, persistent connections, or jobs submitted prior to deactivation need dedicated policies. For instance, an open WebSocket connection or a queued data export might not pass through the same checkpoint as new requests.

## 9. Privileged identities and workloads

### 9.1. Privileges require separate inventory

Mai holds a regular account and an admin account. If the system deactivates only the regular account, remaining admin permissions pose greater risk.

Plans must cover separate admin accounts, privilege activation rights, active privileged sessions, and vault secret access rights.

If Mai knew shared credentials or retrieved reusable secrets, blocking personal accounts does not invalidate those secrets. Credential rotation, permission updates, and impact assessment across consuming systems may be needed.

Rotation requires dependency planning to avoid inadvertently disrupting critical systems. During incidents, priority and cutoff scope are determined by response procedures.

### 9.2. Owner leaving differs from workload stopping

Suppose Mai created a service account running nightly reports. Two decisions must be separated:

1. Can Mai still administer or use the workload's credentials?
2. Is the workload still permitted to run the reporting job?

If the workload still needs to operate, transfer ownership, revoke Mai's personal access, and handle potentially exposed credentials. Workloads should never depend long-term on a departed individual's personal account or refresh tokens.

If the workload itself is deactivated, stop issuing new credentials and handle remaining credentials, workload identity bindings, permissions, and sessions per its architecture.

### 9.3. Short-lived credentials and issuance authority

A workload may use short-lived tokens or certificates. Stopping new issuance does not automatically cancel already-issued credentials.

Identify where old credentials remain accepted, the remaining validity window, and enforcement options if blocking faster than expiration is required.

At the same time, block issuance paths: remaining impersonation rights on a service account or token exchange permissions could let someone mint new credentials even after an old key was deleted.

## 10. Data, ownership, and restoration

### 10.1. Stopping access is not data handover

Mai's account may own documents, schedules, code repositories, or pending approvals. Those resources need a designated successor and proper controls.

Handover must never be done by giving Mai's password or session to someone else. Use ownership transfer mechanisms, admin grants, or authorized data access while maintaining accurate subject attribution.

Deactivation also cannot recall data copies downloaded earlier via a single account flag. Data, device, or incident risks must be handled with matching mechanisms.

### 10.2. Retention and privacy

After stopping access, the organization may still need to retain parts of records for operations, auditing, or work handling per applicable policy.

Distinguish:

- Identifying data for reconciliation.
- Evidence of decisions and enforcement.
- Work data previously managed by the account.
- No-longer-used credentials and secrets.
- Data requiring deletion once purpose or retention expires.

Never use "for auditing" as an excuse to keep all data and secrets indefinitely. Retention periods and access permissions must be defined per data class.

### 10.3. Restoration must be a separate decision

If deactivation was applied in error or a user is approved to return, the system needs an authorized reactivation flow.

That flow should verify:

- Confirming the right person and current relationship.
- Checking the reactivation basis.
- Which credentials must be re-registered or replaced.
- Which permissions are granted under current role.
- Which applications require syncing.
- Whether old sessions and tokens remain accepted.

Do not default to restoring all old groups, privileges, and tokens from a snapshot. In particular, exposed credentials do not become safe simply because an account is re-enabled.

In the security epoch example, reactivation must maintain rules preventing revoked credentials or sessions from reviving.

Reused emails or usernames must also never cause a new subject to inherit the prior subject's history and permissions. Distinguish stable identifiers from mutable contact labels.

## 11. Verification and measuring effectiveness

### 11.1. Evidence needed per objective

| Objective | Illustrative evidence |
| --- | --- |
| No new logins | Test results or enforcement logs at IdP and applications |
| No old session use | Revocation outcome alongside scoped session rejection behavior |
| No new tokens issued | Grant, refresh token, and credential issuance path state |
| No remaining tokens or keys usable | Checks at resource servers and connected systems |
| No residual privileges | Role, membership, entitlement, and privileged session status |
| No automatic reactivation | Reconciliation and checks of provisioning, JIT, and sync flows |
| Handover complete | Confirmation of new owner and appropriate permissions |

Verification checks must be designed without exposing secrets or improperly using real users' credentials. Verification can rely on trustworthy governance telemetry and tests using approved test accounts.

### 11.2. Meaningful time measurement

Let:

- `T_effective`: when the decision takes effect.
- `T_block_i`: when target system i actually blocked access paths in scope.
- `L_i = T_block_i - T_effective`: enforcement lag at target i.

Central latency does not substitute for the worst-case latency across mandatory systems. If a system lacks evidence, never omit it from reports to make metrics look better.

Hypothetical example, starting from 17:00:

| System or access path | Verified blocked timestamp |
| --- | --- |
| IdP | 17:00:05 |
| Internal portal and sessions | 17:00:20 |
| Git and PATs | 17:01:00 |
| Project SaaS | Unverified |

Accurate reporting states three items are verified and one remains unverified. One cannot conclude the entire process completed in one minute.

For aggregate metrics, track latency distributions, overdue cases, missed credentials, connector errors, and detections of accounts reopened outside workflow.

### 11.3. When target systems lack full support

Some applications do not support instant session or token revocation. Document this limitation alongside risk level and approved compensating controls.

For example, blocking at a gateway, cutting appropriate network paths, or using other administrative mechanisms within permitted scope may be needed. Verify each measure's effectiveness; not every resource traverses the same gateway.

While incomplete, status must continue reflecting unfinished portions or accepted exceptions. A connector lacking a feature does not make the security objective vanish.

## 12. Design test scenarios

The scenarios below are suggestions for an illustrative implementation; they are not test results from a running system.

| Scenario | Expected outcome |
| --- | --- |
| Account disabled while browser retains app cookie | Subsequent requests handled per revoked-session policy |
| Refresh token sent after effective time | No further access granted within revoked scope |
| Unexpired JWT and caching API | Residual access window meets defined policy |
| SCIM confirms `active=false` while PAT still works | Do not mark complete; handle PAT path |
| One SaaS times out | Succeeded steps preserved, failed step retried and alerted |
| Same decision sent multiple times | No duplicate side effects or state flipping |
| Stale HR event arrives after access-stop decision | Account does not auto-reactivate |
| Stale deactivation job arrives after valid reactivation | Current state is not overwritten |
| JIT login attempts to recreate account | Current state checked and blocked per decision |
| User holds separate admin account | Inventoried and handled within right scope |
| Workload owner resigns | Personal permissions revoked; workload credentials and ownership handled per plan |
| One person holds multiple valid relationships | Decision scoped accurately, avoiding out-of-scope disruption |
| Post-incident reactivation | Permissions re-evaluated; revoked credentials and sessions do not auto-recover |

Identity deactivation can be evaluated by one concrete question: after the effective timestamp, which access paths of the subject have stopped, which remain pending, and where is the evidence? Answers must span accounts, permissions, sessions, and credentials rather than merely a single directory flag.
