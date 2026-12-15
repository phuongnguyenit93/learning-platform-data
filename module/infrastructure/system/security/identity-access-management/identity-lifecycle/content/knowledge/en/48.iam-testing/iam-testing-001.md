# Identity Lifecycle Testing in IAM

## 1. Objectives and Scope

**Identity lifecycle testing** is the practice of verifying that an identity is created, modified in entitlements, and disabled accurately according to the actual status of the person or system that the identity represents. The scope extends beyond account CRUD operations: a change from an HR source (HRIS) can traverse the IAM system, identity provider (IdP), SSO, SCIM, SaaS applications, internal systems, and audit logs. Every integration point can introduce residual access.

The expected outcome of testing is to prove that:

- **Joiner:** new hires receive appropriate accounts and entitlements only after verification, at the correct effective time, and through the proper approval workflow.
- **Mover:** when changing roles, organizational units, or responsibilities, new entitlements are granted according to policy and unneeded legacy entitlements are revoked; privileges do not accumulate across role transitions.
- **Leaver:** upon offboarding or contract termination, authentication capabilities and existing sessions are handled according to risk level, and associated application entitlements and accounts are revoked within the defined SLA.
- **Auditing:** requests, decisions, approvers, execution actions, outcomes, and discrepancies between expected and actual states are fully traceable.

A test **fails** if the IdP shows an account as `disabled` while the target application still accepts an existing session or a local account still retains login capability. Therefore, testing must measure *effective access* (actual access capability), not just a value in a single database.

## 2. Building the State Model and Test Oracle

Before creating test cases, identify the authoritative data source and the state transition matrix. The HRIS is typically the source of truth for employment status; IAM computes entitlements; the IdP and applications enforce them. Do not assume that all systems update instantaneously.

| Source State | Event | Expected State at IAM / IdP / Application | Mandatory Checks |
|---|---|---|---|
| `PRE_HIRE` | Identity verified and start date reached | Account per policy, least-privilege permissions | No early provisioning; valid approval source |
| `ACTIVE` | Joiner completed | Active account, role/attribute-based entitlements | Valid login and access to authorized resources |
| `ACTIVE` | Department transfer | Recompute entitlement set | New entitlements present; old entitlements revoked |
| `SUSPENDED` | Temporary suspension | Block login or restrict per policy | Sessions, tokens, and API keys handled properly |
| `TERMINATED` | Leaver effective | Disable account and revoke entitlements, block re-provisioning | Login impossible, no independent access paths remaining |
| `ARCHIVED` | Retention period expired | Delete/anonymize data per policy | Retain necessary audit records, no active accounts |

State names are **examples**; each system may use different names. The test oracle must translate organizational policy into verifiable rules, such as `effectivePermissions(user) = approvedPermissions(user, time)`, where any permission outside approved exceptions must be empty. Check direct grants, group-inherited permissions, nested groups, RBAC, ABAC conditions, and local application permissions.

Typical test flow diagram:

```mermaid
flowchart LR
    H[HRIS / Event Source] --> I[IAM: Compute Entitlements]
    I --> P[Approval / SoD]
    P --> D[IdP / Directory]
    D --> S[SSO and SCIM]
    S --> A[Target Application]
    A --> R[Readback Effective Permissions]
    R --> C{Matches Policy?}
    C -->|Yes| L[Audit PASS]
    C -->|No| E[Alert, Retry, or Remediation]
```

## 3. Designing Test Data and Environments

Use synthetic data and isolate from production environments. At minimum, include identities across multiple categories: full-time employees, contractors with expiration dates, privileged administrators, transferring employees, rehires, service accounts, and federated identities. Create resources with varying sensitivity levels and roles with overlapping permissions to test both granting and revocation.

Example hypothetical policy:

| Role / Attribute | Allowed | Not Allowed |
|---|---|---|
| `sales`, region `VN` | VN customer CRM | Payroll data and other regions' CRM |
| `finance` | Financial reports within approved scope | Modifying IAM permissions |
| `support`, active contract | Assigned team tickets | Exporting full customer datasets |
| `platform-admin`, valid privilege approval | Logged administrative actions | Privileged access when approval expires |

When using ABAC, create test cases with missing, null, malformed, or stale attributes; **deny by default** is the standard expectation when policy cannot be evaluated, unless an explicit policy exception states otherwise. Set up a controllable test clock to verify start dates, contract end dates, time zones, and changes near time boundaries.

Every test case should specify `eventId`, synthetic identity, pre-state, input event, expected state, list of systems to read back, convergence deadline, and evidence of results. The timelines/SLAs below are **testing examples** only; they must be replaced with the organization's actual requirements.

## 4. Joiner Testing

1. **Pre-provisioning verification:** submit a user creation request with incomplete data, lacking HR verification, or missing approval. Confirm the account does not automatically receive sensitive permissions.
2. **Timely provisioning:** create a Joiner event with `effectiveAt` in the future. Before that timestamp, verify access is denied; after the effective time and synchronization window, verify the account is provisioned properly.
3. **Least-privilege assignment:** verify groups, roles, and attributes match policy. Attempt API calls to both allowed and prohibited resources, rather than merely reading the group list.
4. **Idempotency:** replay the same `eventId` or deliver duplicate webhooks; only one logical identity should exist, without generating duplicate accounts, groups, or invitations.
5. **Partial failure:** simulate IdP account creation succeeding while the application SCIM call returns an error. The system must record an incomplete state, perform controlled retries, and avoid reporting false success.
6. **Identity correlation:** test duplicate emails, name changes, email changes, and reused HR identifiers. Correlation should rely on an appropriate immutable ID rather than relying solely on a mutable email address.

Example: employee `u-101` starts on December 1 and belongs to group `sales-VN`. The test confirms they cannot read CRM before the start date; after the valid event, they can access only the VN dataset and have no `finance` permissions.

## 5. Mover Testing

Movers typically carry the highest risk of **privilege accumulation**. Capture both pre- and post-transition permission sets and verify the permission delta:

```text
before = {crm.read, crm.export, sales.dashboard}
approved_after = {finance.report.read}
actual_after = {finance.report.read}
unexpected = actual_after - approved_after  # must be empty
```

Key scenarios:

- **Lateral role transfer:** `sales` to `finance`; verify CRM permissions are removed and finance permissions are granted after approval. If a transition period is needed, overlapping permissions must have a documented exception, approver, and clear expiration.
- **Privilege escalation and demotion:** an administrative permission is granted temporarily; once the task ends, revoke the permission and block access paths through nested groups.
- **ABAC attribute changes:** update `department`, `region`, `employmentType`; verify tokens/sessions containing stale claims no longer permit out-of-scope access after the defined deadline.
- **Out-of-order events:** send `version=12` followed by `version=11`; ensure stale data does not restore revoked roles or permissions. Reliable versioning or authoritative timestamps are required.
- **Near-concurrent events:** department transfer and suspension occurring within the same window; policy prioritizing suspension status must be applied consistently.
- **Separation of Duties (SoD):** a role change creates conflicting permission combinations such as `payment.create` alongside `payment.approve`; verify policy rejects it or requires an exception approval with audit logging.

Also test reverse transitions: transferring from finance back to sales must not retain finance permissions. Readback must be performed at the target application and via actual access requests.

## 6. Leaver Testing and Thorough Revocation

Leaver requires multi-layered testing because disabling a directory account does not guarantee termination of all sessions or access keys.

| Layer | Test | Pass Criteria |
|---|---|---|
| New login | SSO login after termination time | Denied |
| Existing session | Use cookie/session opened prior to departure | Invalidated or expired within defined SLA |
| Tokens | Use issued access/refresh tokens | Cannot obtain new tokens; existing access tokens handled per design and SLA |
| SCIM application | Query `active`, groups, roles after deprovisioning | Status is locked and effective permissions are gone |
| Local accounts | Attempt login with non-SSO application password | Blocked per policy |
| API keys / PATs / SSH keys | Call API or connect using previously owned credentials | Keys revoked/rotated according to ownership and process |
| Groups, resource sharing | Inspect direct permissions, nested groups, workspaces | No residual access remaining |
| Work ownership | Check jobs, repositories, assets, and account owners | Handed over in a controlled manner without unexpected disruption |

Test **emergency termination** (prioritizing blocking access as early as possible per policy), planned offboarding, contract expiration, and rehires. For rehires, verify the previous identity is linked securely without automatically restoring unapproved historical permissions. If an application does not support SCIM, validate compensating flows via API, ticket, or operational procedure with completion evidence.

Service accounts lack direct HRIS events. Test their lifecycle using **owner, purpose, review date, secret rotation, expiry, and ownership transfer mechanisms**. When an owner leaves the organization, dependent service accounts must be identified and handled without blindly deleting accounts supporting critical systems.

## 7. IdP, SSO, and SCIM Integration Testing

**IdP and SSO:** test account creation/deactivation, claim mapping, membership, MFA rules, and conditional access policies. Verify scenarios where tokens were issued prior to state changes; design tests based on token lifecycles and the IdP's actual revocation mechanisms. Do not assume every JWT becomes invalid immediately when an account is locked, because access tokens may remain valid until expiration if the application only performs offline signature verification.

**SCIM:** test create, update, deactivate (`active=false` when the system uses this field), group membership, pagination/filtering, and error responses. Valuable scenarios include:

- Timeout after the application processed the request successfully, followed by client retry: final state must be accurate with no duplicate records.
- HTTP `429` or `5xx`: retry with backoff, avoid infinite loops; record failure if retry budget is exhausted.
- `404` for an already-deleted account or mismatched mapping: do not silently report deprovisioning success if residual permissions have not been ruled out.
- Multi-object updates in sequence: account deactivated but groups not removed; flag desynchronized state and orchestrate remediation.
- Email or external ID change: must not create a second identity or bind to the wrong person.

**RBAC/ABAC:** reconcile PDP (policy decision point) decisions against enforcement at the PEP (policy enforcement point). Test permissions derived from inherited roles, nested groups, temporary exceptions, and conditions based on time, network, data region, or device type. When policies change, the system must update access decisions within the defined timeframe.

## 8. Asynchronous Testing and Resilience

Identity lifecycles typically operate on events and eventual consistency. For each event, distinguish **event ingestion success** from **application convergence success across all systems**. Tests should measure `observedAt - effectiveAt` per target; timeout rules must be grounded in approved SLAs.

Test IdP connectivity loss, queue congestion, duplicate webhook delivery, inverted event order, consumer restarts, and mid-flight failures. Verify idempotent retries, dead-letter queues, failure alerting, replay capability, and reconciliation. Specifically, an outdated Joiner event must never re-grant permissions after a Leaver has completed.

Integration test pseudocode example:

```python
def test_leaver_revokes_access(iam, app, audit, user_id):
    event = {"eventId": "leave-101", "userId": user_id,
             "type": "LEAVER", "version": 17}
    iam.submit(event)

    # Wait against a configured deadline instead of sleeping a fixed duration.
    eventually(lambda: app.get_user(user_id)["active"] is False,
               timeout_seconds=policy.deprovision_sla_seconds)
    eventually(lambda: app.effective_permissions(user_id) == set(),
               timeout_seconds=policy.deprovision_sla_seconds)
    assert app.try_access(user_id, "sensitive-report").status == 403
    assert audit.contains(event_id="leave-101", outcome="SUCCESS")
```

`eventually`, `policy`, and the clients in the example are test harness abstractions, not built-in standard APIs. For existing login sessions, add tests using real sessions/tokens to verify access capability post-revocation.

## 9. Auditing, Residual Access Detection, and Reconciliation

A complete test case requires evidence from three sources: **intent** (request/policy), **execution** (events and provisioning responses), and **observed state** (actual permissions at the target). Every action should include `correlationId`, actor, subject ID, event ID, timestamp, approval decision, outcome, and target system. Avoid logging secrets, access tokens, or unnecessary personal data.

Periodic reconciliation helps uncover discrepancies that do not surface in happy-path tests:

```text
expected = policy.evaluate(active_hr_records, approved_exceptions)
actual   = discover_effective_access(idp, directories, applications)

orphan_accounts = actual.accounts - expected.accounts
excess_grants   = actual.grants - expected.grants
missing_grants  = expected.grants - actual.grants
```

Check for **orphan** accounts without owners, dormant accounts, direct grants outside RBAC, expired privileged permissions not yet removed, and departed employees holding valid sessions. For discrepancies, verify the system assigns priority levels, remediation owners, tickets/alerts, and post-remediation verification loops. Do not automatically delete all mismatched objects if doing so risks disruption; policy must define appropriate actions.

## 10. Minimum Test Case Matrix

| ID | Scenario | Expected Observation | Priority |
|---|---|---|---|
| J01 | Joiner on effective date | Single account created, scoped permissions | High |
| J02 | Replayed Joiner | No duplicate accounts or entitlements | High |
| J03 | Mid-flow SCIM failure | Pending/failed status, retry and alert | High |
| M01 | Sales → Finance | Finance permissions added, sales permissions removed | Very High |
| M02 | Stale event arrives after newer event | Obsolete permissions not restored | Very High |
| M03 | SoD violation | Rejected or approved exception recorded | High |
| L01 | Standard Leaver | Account disabled, permissions revoked within SLA | Very High |
| L02 | Leaver with open session | Access blocked after allowed deadline | Very High |
| L03 | Leaver with local account/API key | No alternative access paths remaining | Very High |
| L04 | Leaver followed by rehire | Only newly approved permissions restored | High |
| S01 | Service account owner departs | Ownership and credentials handled | High |
| R01 | Reconciliation detects residual access | Alert/ticket created and readback post-remediation | High |

For every case, include at least one **negative assertion**: verifying permissions that *must not exist*. For example, a new hire being able to log in proves only part of Joiner; you must still assert they cannot open out-of-scope resources.

## 11. Completion Criteria and Common Pitfalls

A test suite is considered sufficient for deployment when it covers critical states and transitions, grant/revocation paths across key applications, integration failures, duplicate/out-of-order events, active sessions, and reconciliation. Results must tie to a policy version and measurable SLA thresholds; do not treat `HTTP 200`, queue ingestion, or a `disabled` flag at the IdP as sole proof.

Commonly missed pitfalls include: testing only happy paths, inspecting only IdP groups, overlooking local accounts; skipping refresh tokens and open sessions; forgetting inherited roles/ABAC caches; using email as an immutable identifier; failing to test consecutive role changes; ignoring service accounts and lacking reconciliation. The remedy is combining event-driven tests with **effective permission readback**, testing both allowed and denied access, and continuously monitoring discrepancies in operations.

## 12. Recommended Hands-on Exercise

Assume an organization has an HRIS, an IdP, a SCIM-enabled CRM, and a reporting application supporting only a custom API. Employee `u-202` transfers from Sales to Finance on December 10, then leaves the company on December 20. Build an `expected/actual` matrix for both applications, run the Mover event twice, send an outdated Mover event after the Leaver event, and retry using a CRM session created before offboarding. Record separately when policy applied, when each application converged, and when effective access was actually denied. If residual CRM permissions are detected, generate a reconciliation finding and prove remediation via readback.

The goal is not the count of successful provisioning calls, but the ability to **prove the right person, right permissions, right time, and zero remaining permissions after entitlement conditions end**.
