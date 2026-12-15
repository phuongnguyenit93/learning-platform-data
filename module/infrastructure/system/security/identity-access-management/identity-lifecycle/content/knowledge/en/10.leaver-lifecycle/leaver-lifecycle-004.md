# Session Revocation in the Leaver Lifecycle

**Session revocation** is the process of terminating or invalidating an active authenticated state that allows a subject to continue accessing a system. In **Identity and Access Management (IAM)**, it is a critical part of the **Leaver** stage in the **Joiner–Mover–Leaver (JML)** model. When an employee departs, a contractor's contract expires, or partner access is terminated, disabling the account does not necessarily stop already-established sessions from working immediately.

For example, an employee logs into a customer portal in the morning, HR records their departure in the afternoon, and the IdP locks the account. If the application continues accepting the old session cookie without checking access status, the employee can keep viewing data. Therefore, Leaver must address **IdP sessions, application sessions, valid tokens, and permission enforcement at target resources**, and then verify that access is blocked.

## 1. What Is a Session, and Why Is Account Locking Insufficient?

A **session** represents an authenticated login or interaction state between a subject and a system. Sessions may be tracked via cookies carrying a session ID, server-side session data, or tokens accepted by an application for a period of time. These related components do not share the same revocation mechanism.

| Component | Purpose | What to check during Leaver |
| --- | --- | --- |
| **IdP account** | Login identity managed by the Identity Provider | Lock account to prevent new authentications |
| **IdP SSO session** | Enables federated login across applications | Terminate IdP session; determine scope of impact |
| **Application session** | Maintains user state in CRM, ERP, portals | Invalidate session at target application, including sessions created before IdP lock |
| **Access token** | Provides API/resource access proof for a time window | Check token type, lifetime, introspection, or revocation mechanism |
| **Refresh token** | Obtains new access tokens without full re-login | Revoke or invalidate to prevent further token issuance |
| **Long-lived credentials** | Passwords, API keys, client secrets, private keys | Revoke/rotate separately if direct auth paths remain |
| **Entitlements** | Roles, groups, ACLs, direct permissions | Revoke per policy; do not rely solely on logout |

**Browser logout does not mean all server-side sessions are revoked.** Clearing a cookie on one device affects only the session on that device; other browsers, other devices, and sessions in federated applications may remain active.

In particular, **SSO does not mean a single logout at the IdP guarantees logging out every application**. Single logout support, front-channel/back-channel mechanisms, and target application behavior depend on the protocol and actual integration.

## 2. Session Types and Revocation Capabilities

### 2.1 Server-Side Stateful Sessions

The application stores sessions in a session store while the browser holds a session ID. The system can invalidate sessions by deleting or marking server-side records expired, then rejecting requests presenting the old session ID.

Pseudocode example:

```text
onLeaver(personId):
    accounts = findLinkedAccounts(personId)
    for account in accounts:
        disableAccount(account)
        invalidateServerSideSessions(account)
    recordRevocationResults(personId)
```

This is a logical model. In real implementations, determine which session IDs belong to which account, whether distributed session stores are synchronized, and whether any apps maintain separate session stores.

### 2.2 Self-Contained Access Tokens

An API may verify the signature, `iss`, `aud`, and `exp` of a JWT without calling the IdP on each request. In that case, **locking the account or revoking refresh tokens does not necessarily invalidate already-issued access tokens immediately**. Tokens may continue to be accepted until expiration unless the system adds state checks, revocation lists, or authorization versioning.

Commonly considered measures include short-lived access tokens, API-side status checks, distributed revocation lists, and denial policies keyed by `subjectId` or `sessionId`. Each approach carries latency, availability, and operational trade-offs.

### 2.3 Centrally Introspectable Tokens

For tokens checked by APIs via introspection or status lookup at the authorization server, revocation can take effect sooner. However, **introspection caching** or synchronization lag can still create a valid access window. Measure actual revocation propagation time instead of assuming immediacy.

### 2.4 Application Sessions Established via SSO

After logging in via the IdP, applications often create their own internal session. Revoking the SSO session at the IdP can block new logins, but **does not necessarily clear the application's internal session**. A Leaver system needs an inventory of relevant applications, the logout/revocation capabilities each supports, and a verification plan when an app provides no revocation API.

## 3. Session Revocation Workflow for Leaver

```mermaid
flowchart TD
    A[HR or authoritative source emits Leaver event] --> B[Confirm identity, accounts, and effective timestamp]
    B --> C[Block new authentication at IdP and related accounts]
    C --> D[Revoke IdP sessions, app sessions, and refresh tokens]
    D --> E[Revoke related roles, entitlements, and credentials]
    E --> F[Check access tokens and residual validity window]
    F --> G[Reconcile, run controlled access checks]
    G --> H{All in-scope access blocked?}
    H -->|No| I[Remediate, compensating controls, and monitor]
    I --> G
    H -->|Yes| J[Store evidence and confirm completion]
```

### Step 1 — Verify Event Source and Identity

Leaver requires an **effective termination timestamp**, durable identifier, and scope of the ended relationship. Do not rely solely on email or full name, as a person may hold multiple accounts, privileged accounts, devices, or partner affiliations.

Standard departure events can be scheduled by contract date; urgent terminations require priority handling per security and HR policy. Access blocking should not be delayed merely because a single target application connector fails.

### Step 2 — Prevent New Sessions and Logins

Disable the account or login capability in the IdP and relevant local applications. Trigger session-revocation APIs or features supported by providers, including multi-device sessions and refresh tokens where applicable.

Avoid assuming that **changing a password automatically revokes all sessions**. The effect of password changes varies by platform; rely on it only as a verified system-specific behavior.

### Step 3 — Revoke Permissions and Parallel Access Paths

Invalidating sessions is one layer of control; **RBAC/ABAC**, groups, local permissions, API keys, and secondary accounts must still be checked independently. For applications supporting **SCIM**, organizations can synchronize user or group status, though SCIM does not automatically guarantee revocation of all app sessions/tokens.

Distinguish personal accounts from **service/workload identities**. Do not indiscriminately disable a shared business workload just because its creator left; instead, transfer ownership, remove the departing person's personal access, rotate impacted credentials, and review service permissions.

### Step 4 — Verify State and Residual Window

Read back account, session, and permission states across target systems. Verify both revocation API results and actual behavior: previously valid requests from the departing user must be denied once effective per policy.

If the system uses access tokens that cannot be revoked immediately, record the **maximum possible remaining lifetime**, risk-reduction measures, and re-check time. Depending on architecture, access can be blocked directly at an API gateway or policy enforcement point to shrink the residual access window.

### Step 5 — Audit Logging and Error Handling

Audit logs should minimally include identity ID, source event, effective timestamp, target account/application, revocation action, readback result, actual time access was blocked, and remaining exceptions. Do not log session cookies, bearer tokens, secrets, or private keys.

If a revocation API fails, perform controlled retries, alert owners, and apply compensating controls commensurate with risk. **A "request sent successfully" status must not be treated as proof that the session is invalidated.**

## 4. Example: Employee Leaves While CRM Session Persists

Suppose Minh's contract ends at 17:00. Minh logged into CRM at 13:00 via SSO, and the app created an internal session cookie valid until 21:00.

| Time | Event | Meaning |
| --- | --- | --- |
| 13:00 | Minh logs into IdP and CRM | IdP and CRM may create two independent sessions |
| 17:00 | HR emits Leaver event | IAM begins account locking and access revocation |
| 17:01 | IdP disables account and SSO session | Blocks re-login via IdP; insufficient to conclude CRM is blocked |
| 17:02 | IAM calls CRM session invalidation function | Must verify the app applied the change |
| Post-revocation | Test CRM access with old session in a controlled environment | If denied: evidence exists; if still allowed: remediation needed |

These timestamps are illustrative examples only, **not default SLAs**. If CRM does not support per-user session revocation, the organization needs alternatives such as per-request status checks, disabling the local account with behavioral verification, shortening session TTL, or blocking access at a gateway if feasible.

The decisive point is not whether CRM displays "logged out," but whether **the old session can still perform actions on resources**.

## 5. Relationship with IdP, SSO, SCIM, RBAC, and ABAC

| Component | Role in Leaver | Limitations to remember |
| --- | --- | --- |
| HRIS / authoritative source | Supplies event and termination timestamp | Source event does not automatically revoke sessions |
| IdP | Locks login identity, manages IdP-scoped sessions and tokens | Does not inherently control all application sessions |
| SSO | Establishes federated login; some protocols support federated logout | Does not guarantee single logout is enforced by every app |
| SCIM / connectors | Synchronizes users/groups and account status | Not a universal session-token revocation mechanism |
| RBAC / ABAC | Blocks actions no longer valid per status and permissions | Must enforce where resources are processed, needing fresh attributes |
| IGA / audit | Orchestrates, tracks exceptions, and proves revocation | Cannot replace actual confirmation from target systems |

A resource protection policy can evaluate relationship state at request time:

```text
ALLOW access IF
    subject.lifecycle_status == "active"
    AND subject.account_status == "enabled"
    AND requested_action IN effective_permissions(subject, resource)
    AND session.is_valid == true
ELSE DENY
```

This is pseudocode, not product syntax. The `active` status must come from trusted, sufficiently fresh data; long-lived status caches can allow access to continue after a Leaver takes effect.

## 6. Designing to Reduce Residual Access Time

Several measures can be combined depending on risk:

1. **Appropriate TTLs:** shorten session and access token lifetimes for sensitive data, balancing user experience and authentication load.
2. **Active revocation:** support revoking sessions by user, device, or application where platforms permit.
3. **Enforcement-point status checks:** APIs verify active account/entitlement state instead of trusting long-lived issued claims alone.
4. **Refresh token revocation:** prevent minting new access tokens after a Leaver event occurs.
5. **Monitored event synchronization:** alert on delayed events, failing connectors, and unconfirmed target apps.
6. **Orphan account reconciliation:** detect accounts and sessions no longer linked to a valid identity or relationship.
7. **Multi-device inspection:** ensure sessions across different devices for the same account are all handled.

These measures have implementation trade-offs. For instance, short-lived tokens **reduce** the residual-access window but do not prove immediate invalidation; a distributed revocation list may lag due to caches or network issues.

## 7. Acceptance Criteria and Tracking Metrics

| Code | Criterion | Required evidence |
| --- | --- | --- |
| L1 | Right subject and related accounts identified | Canonical ID, account and application inventory |
| L2 | New authentication blocked at Leaver cutoff | Readback of IdP and application state |
| L3 | IdP sessions revoked | Session revocation result and re-check |
| L4 | Application sessions handled | Readback or denied-access verification |
| L5 | Related refresh tokens/credentials handled | Revocation or replacement status, validity window |
| L6 | Roles/entitlements revoked | Group, ACL, local permission, and privileged account reconciliation |
| L7 | Non-revocable tokens assessed | Remaining lifetime and mitigating controls |
| L8 | Exceptions and audits closed properly | Owner, remediation deadline, verification evidence |

Useful operational metrics include **time from Leaver effective time to actual access denial**, percentage of apps supporting session revocation, count of sessions active past SLA, count of missed local accounts, and overdue exceptions. Results should be segmented by IdP, application, session type, and risk tier.

## 8. Self-Check Scenarios

**Scenario A:** An employee is disabled in the IdP, yet an old CRM cookie still works. Is Leaver complete? **No.** CRM sessions must be addressed and access denial verified.

**Scenario B:** The app revoked the refresh token, but the JWT access token has 15 minutes left before expiry. Can we say access stopped immediately? **No.** Evaluate API token validation mechanisms and additional revocation/blocking controls if available.

**Scenario C:** The user clicked logout in one browser, while a mobile session remains active. Is that enough? **No.** Leaver workflows must handle all related sessions and confirm revocation scope.

**Scenario D:** SCIM reports `active=false`, yet the app still honors an old session cookie. Can we trust the provisioning report to close the request? **No.** Evidence from the application or policy enforcement point is required.

**Scenario E:** A critical service uses credentials managed by a departing employee. Should we shut down the service immediately by deleting all shared accounts? **Analyze business dependencies first.** Cut personal access, establish a new owner, rotate affected credentials, and ensure workload identities are managed independently.

## Key Takeaways

**Session revocation** is an essential component of the **Leaver lifecycle** to block individuals whose relationship has ended from continuing to use old login states. **Account locking, IdP/SSO session termination, app session invalidation, refresh token revocation, access token handling, and RBAC/ABAC entitlement revocation** must be clearly distinguished. Success must be proven at target systems with auditing and exception management; that is how IAM reduces residual access across the **Joiner–Mover–Leaver** lifecycle.
