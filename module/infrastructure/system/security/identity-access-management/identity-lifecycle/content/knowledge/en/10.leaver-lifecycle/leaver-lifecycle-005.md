# Token Revocation in the Leaver Lifecycle

## 1. Why Must Leaver Revoke Tokens?

In **Identity and Access Management (IAM)**, *token revocation* is the process of causing a token to no longer be accepted under policy, potentially prior to its natural expiration. This is a critical step of the **Leaver lifecycle**: when an employee, contractor, or partner leaves the organization, IAM must block remaining valid access paths, including previously issued credentials.

For example, a user logs into a reporting app via **Single Sign-On (SSO)** and receives an access token valid for 30 minutes. Five minutes later, HR confirms the user's departure and the **Identity Provider (IdP)** locks the account. If the reporting API only validates the token's signature and expiration, the old access token can still be accepted until it expires. **Locking an account does not inherently revoke all issued tokens and sessions.**

A complete workflow needs to answer:

1. Which **tokens, sessions, API keys, or credentials** does this identity hold, and in which systems?
2. **Who issued** the token and **who enforces** the decision to accept it?
3. Does the revocation mechanism for each token type take effect **immediately, with latency, or only upon expiration**?
4. Which **HR source, sponsor, or access policy** justifies the revocation decision?
5. After issuing revocation commands, **what evidence** shows that target APIs and apps actually blocked access?

The goal of this step is to reduce **residual access** across the entire **Joiner–Mover–Leaver (JML)** model, not merely change the status of an account record.

## 2. Distinguishing Objects Requiring Revocation

In IAM, identities, accounts, login sessions, tokens, and access permissions have distinct lifecycles:

| Object | Purpose | Action during Leaver |
| --- | --- | --- |
| **Identity** | Digital identity record of the subject | Transition status per active employment relationship |
| **Account** | Account at IdP or application | Disable or revoke per policy |
| **SSO session** | Login session at IdP | Terminate or block re-authentication capability |
| **Application session** | App-specific session, often cookie-backed | Terminate at target application |
| **Access token** | Authorizes API/resource calls within scope and lifetime | Cause resource server to reject invalid tokens |
| **Refresh token** | Used by client to obtain new access tokens | Revoke refresh token or related grant |
| **ID token (OIDC)** | Proves authentication event to a client | Manage client session; do not use as an API access token |
| **Entitlements** | Roles, groups, resource permissions | Revoke or recompute effective permissions |
| **PAT, API key, SSH key** | Product- or integration-specific credentials | Revoke via the issuing system's dedicated mechanism |

Common points of confusion:

- Revoking a **refresh token** can prevent issuing new access tokens, yet already-issued access tokens may still be accepted.
- Terminating an IdP session can block new logins without automatically ending all individual app sessions.
- Removing groups in the IdP does not automatically revoke tokens carrying old permission claims unless the resource server re-evaluates them.
- SCIM reporting an account as disabled is insufficient proof that API keys, PATs, or local app tokens are invalidated.
- Revoking one token does not guarantee other tokens for the same user on other devices and clients are revoked.

## 3. Key Token Types in Leaver

### 3.1. Access Tokens

An access token is typically issued by an **authorization server** to a client for requesting resources from a **resource server**. Tokens may carry or be bound to audience, scope, lifetime, and permissions. Two common forms:

- **Opaque token:** a string that does not self-contain all data for the API to decide locally; the resource server may need to query the authorization server or state store.
- **Self-contained token, often JWT:** the API can verify signature, issuer, audience, expiration, and claims without calling the issuer on every request.

JWT is not an "unrevocable" token format. The issue lies in **how the resource server validates tokens**. If an API checks only signature validity and expiration, changing user status in the IdP does not automatically invalidate old tokens.

### 3.2. Refresh Tokens

A refresh token lets a client obtain new access tokens without requiring the user to log in again every time. Because they can extend access duration, refresh tokens or related grants usually must be revoked during Leaver. Systems may support **refresh token rotation**, token family management, and reuse detection; revocation scope depends on the provider and configuration.

**Do not assume** that revoking a refresh token immediately cancels all related access tokens and app sessions. That behavior must be verified on the platform in use.

### 3.3. ID Tokens

In **OpenID Connect (OIDC)**, an ID token represents an authentication outcome for a client in a login context. **An ID token is not designed to replace an access token when calling APIs.** During Leaver, handle client logout and sessions while ensuring APIs do not accept ID tokens improperly.

### 3.4. Session Cookies, SAML, and Local Tokens

An application may create its own session cookie after authenticating via OIDC or **SAML**. When the IdP locks the user, the app session may remain valid unless status linkage or logout mechanisms exist. SaaS apps and DevOps tools may also issue independent **personal access tokens (PATs)**, CLI tokens, or API keys. These credentials must be inventoried and revoked separately at target systems.

## 4. System Responsibility Model

~~~mermaid
flowchart TD
    HR["HRIS / sponsor source<br/>Authoritative Leaver event"] --> IAM["IAM governance<br/>Reconcile identity and access scope"]
    IAM --> IDP["IdP / Authorization Server<br/>Disable account, revoke grants/sessions"]
    IAM --> APP["Target applications<br/>End sessions, PATs, local tokens"]
    IAM --> PROV["Provisioning / SCIM / API<br/>Revoke accounts, groups, roles"]
    IDP --> RS["Resource Server / API<br/>Decide access token acceptance"]
    APP --> RS
    PROV --> VERIFY["Reconcile actual state"]
    RS --> VERIFY
    VERIFY --> AUD["Evidence / audit / exceptions"]
~~~

**HRIS** defines employment relationship status and effective timestamps; **IAM** makes policy decisions and orchestrates; the **IdP/authorization server** manages accounts and its own tokens, grants, and sessions; the **resource server** enforces rejection of token-bearing requests; and **applications** may hold separate sessions and credentials.

**SCIM (System for Cross-domain Identity Management)** typically synchronizes user and group lifecycles, but **is not a protocol for revoking access tokens or SSO sessions**. Therefore, a successful SCIM response proves only part of the workflow and does not replace evidence from resource servers and target applications.

## 5. Leaver Sources and Revocation Cutoffs

A Leaver event may come from HRIS, contractor governance systems, or authorized emergency workflows. Verify the trusted source, accurately correlate **person, worker, employment, identity, and account**, and record versions or event IDs to avoid misprocessing stale data.

| Case | Impact on tokens |
| --- | --- |
| Scheduled departure | Compute cutoff from approved effective date and timezone |
| Emergency termination | Revoke per authorized emergency decision without waiting for regular batches |
| Project assignment end | Revoke project-scoped permissions/tokens if needed, without necessarily locking the whole identity |
| Role or organization transfer | Re-evaluate tokens carrying old role, claim, or scope values to prevent residual access |
| End of one among multiple contracts | Recompute permissions from all still-valid relationships; revoke only what lost its basis |
| Departure extended or canceled | Update schedule from the latest record; review permissions allowed to remain |

**Calendar end dates** need explicit rules. For instance, if November 30, 2026 is the **last valid working day** in Vietnam time, an illustrative cutoff is **2026-12-01 00:00 +07:00**, i.e., **2026-11-30 17:00 UTC**. If HR uses different semantics, the cutoff differs too. Do not automatically convert calendar dates to 00:00 UTC without defining the rule.

In addition to business timestamps, distinguish **when IAM received the event**, **when revocation commands were sent**, and **when the API actually denied access**. A past-due HR event does not permit backdating technical execution timestamps.

## 6. Inventorying Tokens and Access Paths

Before closing a Leaver case, IAM must list systems where the departing individual holds related accounts, grants, sessions, and credentials.

| Source to inspect | Potential remaining access paths | Appropriate measure |
| --- | --- | --- |
| IdP | Refresh tokens, grants, SSO sessions | Block login, revoke supported grants and sessions |
| OIDC/OAuth apps | Application sessions, access tokens, refresh tokens | Revoke tokens and trigger logout per app capabilities |
| SAML apps | Service Provider sessions, cookies | End SP sessions, coordinate logout if supported |
| SaaS via SCIM | Accounts, groups, roles, internal PATs | Deactivate and separately handle app tokens/ACLs |
| Cloud or DevOps | CLI tokens, PATs, privileged sessions, SSH keys | Revoke principals, keys, credentials, or special permissions |
| Internal APIs | Old JWTs, permission caches, self-issued access tokens | Check revocation status at gateway/resource server |
| Devices, mobile apps | Tokens and sessions stored on devices | Revoke when online, manage TTL/offline limits |
| Service/workload identities | Client credentials, API keys, certificates | Review owner, secrets, and workload-scoped grants |

**Do not treat web logout as proof that PATs or CLI tokens cannot call APIs.** They can operate independently. Likewise, an identity no longer appearing in an IdP group does not prove all direct ACLs and local accounts are removed.

### Scope-Accurate Revocation

In multi-tenant organizations or where someone holds multiple contracts, a user may leave Organization A while retaining an approved relationship with Organization B. IAM must distinguish grants belonging to A vs. B, identify shared accounts, and avoid mistakenly disabling B's valid permissions. Conversely, A-scoped tokens must not continue working just because the person still works at B.

## 7. OAuth 2.0 Revocation Mechanisms

### 7.1. Token Revocation per RFC 7009

OAuth 2.0 describes a mechanism for a client to request an **authorization server** to revoke a token. Depending on implementation, refresh tokens, access tokens, and related grants/tokens may be revoked. The client must perform client authentication as required by the authorization server.

Illustrative request to a hypothetical endpoint:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.invalid
Content-Type: application/x-www-form-urlencoded

token=TOKEN_PLACEHOLDER&token_type_hint=refresh_token
~~~

This is illustrative only—containing no real token or client secret, and omitting required client authentication. **token_type_hint** is a hint about the token type; actual support and revocation scope depend on the provider.

**A successful endpoint response does not prove all tokens/sessions are invalidated.** The protocol may return success even for tokens that were already invalid. Revocation scope and state at consumption points must be verified.

### 7.2. Token Introspection per RFC 7662

Resource servers can query the authorization server about token state via **introspection**, if the ecosystem supports it. Once the authorization server marks a token revoked, APIs can reject it based on the returned status.

However:

- Introspection may use **caching**, introducing latency before the new state is seen.
- The resource server must still check audience, scope, and actual access permissions.
- The system must define behavior when the introspection endpoint is unavailable.
- A result indicating a token is active does not mean the request is authorized for every resource.

## 8. Offline-Validated JWTs and Pre-Expiry Blocking Options

For JWTs with valid signatures and unexpired lifetimes, offline-verifying APIs can continue accepting them even after the IdP disables the account. Several options exist:

1. **Short access token TTLs:** narrow the window during which old tokens remain accepted without active checks.
2. **Denylist by token ID or `jti`:** the resource server/gateway checks whether a specific token has been revoked.
3. **Security epoch or permission version:** the API compares the token's timestamp/version against the revocation cutoff or current permissions.
4. **Session/grant or policy state lookup:** verify via sufficiently fresh state at each request or a centralized control point.
5. **Centralized authentication gateway:** centralize revocation logic, provided all protected traffic flows through the gateway.

For example, an access token has a 15-minute TTL and was issued right before the departure cutoff. Without pre-expiry blocking, the token may be accepted for nearly **15 minutes after the Leaver cutoff** (also subject to clock skew and validation policy). Short TTLs **bound** risk rather than replacing immediate revocation.

Rotating a **shared JWT signing key** solely to revoke one person's token can invalidate huge numbers of legitimate tokens. It is not the default response for individual Leaver cases; key rotation requires its own workflow and impact assessment.

Tokens bound to clients or keys, such as **mTLS** or **DPoP** where supported, reduce replay risk for stolen tokens. However, token binding **does not replace access blocking** once the employment relationship ends.

## 9. Terminating SSO Sessions and Application Sessions

When a user logs in via SSO, an **IdP session**, multiple web app sessions, mobile sessions, and API tokens can coexist. These must be handled according to product capabilities:

| Action | Typical outcome | Still needs verification |
| --- | --- | --- |
| Disable IdP account | Prevents new authentication at IdP | Existing access tokens and app sessions |
| Revoke refresh token/grant | Blocks token refresh within grant scope | Already-issued access tokens |
| IdP logout | Ends SSO session at IdP | Individual application sessions |
| Application logout | Ends session at that application | Sessions at IdP and other applications |
| Back-channel logout / API session | Ends sessions in supporting systems | Non-supporting systems and independent API tokens |
| SCIM deactivation | Updates user status in supporting systems | PATs, cookies, ACLs, and non-auto-revoked tokens |

With **OIDC**, mechanisms such as RP-initiated logout or back-channel logout can help synchronize sessions when properly implemented. With **SAML**, inspect Single Logout support and **Service Provider (SP)** session lifecycles. Never assume all apps automatically terminate sessions when IdP status changes.

### Revocation Timing and Race Conditions

A token refresh request can execute **concurrently** with a revocation operation. Designs must check grant/identity status atomically or consistently so no new token is minted past the cutoff. If a token was already issued right before cutoff, the resource server still needs mechanisms to reject invalid access.

## 10. Coordinating RBAC, ABAC, and Provisioning

Token revocation must accompany re-evaluation of **actual permissions**:

- **RBAC (Role-Based Access Control):** revoke roles or groups lacking a work basis; inspect inherited and app-local roles.
- **ABAC (Attribute-Based Access Control):** update authoritative attributes such as employment status, assignment, organization, and expiration; ensure policy engines/APIs evaluate fresh data.
- **Provisioning/deprovisioning:** update IdP, SCIM, or APIs to disable target accounts and entitlements.
- **Resource server:** enforce authorization per request; never rely solely on stale claims if revocation must take effect before token expiration.

For example, a token carries `role=ProjectReader` issued for Project Atlas. When the user changes projects, the claim does not automatically update to Nova. If the resource server trusts only that claim, removing the Atlas role at the IdP may not block access. IAM must ensure APIs **re-evaluate entitlements or reject stale tokens** per policy.

### Revoking Service Accounts Differently from Departing Humans

A workload owner leaving the organization does not mean the workload itself is unneeded. Transfer ownership, review client credentials/secrets, and revoke any personal PATs or keys used by the workload. If the workload itself is retired, deprovision **that workload identity** and its tokens.

## 11. Verifiable Token Revocation Workflow

~~~mermaid
flowchart TD
    A["HRIS / sponsor confirms Leaver"] --> B["Verify source, identity, effective date"]
    B --> C["Inventory accounts, clients, grants, tokens, sessions, and PATs"]
    C --> D["Compute still-valid vs. revocable access"]
    D --> E["Block new authentication and new token issuance"]
    E --> F["Revoke refresh tokens/grants, end sessions"]
    F --> G["Block old access tokens at resource servers"]
    G --> H["Revoke accounts, roles, ACLs, local tokens"]
    H --> I["Reconcile access and inspect target systems"]
    I --> J{"Sufficient revocation evidence?"}
    J -->|"Yes"| K["Close items, store audit"]
    J -->|"No"| L["PARTIAL / FAILED, retry and handle exceptions"]
    L --> I
~~~

Independent actions **can run in parallel**, especially during urgent access blocking. The diagram represents logical dependencies and verification gates, not a requirement to finish one system before starting another.

**Step 1 – Confirm the event.** Obtain authoritative source data, accurately link person/worker/employment/identity, and confirm cutoff timestamp. Check the latest record to avoid acting on an extended or canceled event.

**Step 2 – Define scope.** Find all accounts, grants, clients, sessions, PATs, keys, and permissions originating from the ended relationship; check any remaining valid employment relationships.

**Step 3 – Prevent new issuance.** Disable authentication and new token/grant issuance per policy, handling refresh tokens and related sessions.

**Step 4 – Revoke existing access.** Trigger rejection of unexpired access tokens at APIs, end app sessions, revoke PATs/API keys, and remove unjustified ACLs, roles, and groups.

**Step 5 – Read back results.** Check accounts, grants, sessions, and effective permissions at enforcement points; handle unmet items with idempotent retries, alerts, and owner assignment.

**Step 6 – Close with evidence.** Mark complete only when all **mandatory** systems meet criteria or open exceptions are explicitly reported—never present partial outcomes as full success.

## 12. Pseudocode for the Leaver Flow

The following illustrates technical responsibilities only, not a real provider API:

~~~text
handleLeaver(event):
    requireTrustedAuthoritativeSource(event)
    requireApprovedOrAuthorizedEmergencyAction(event)
    identity = correlateIdentity(event.workerId, event.employmentId)
    rejectStaleEventVersion(event, identity)

    cutoff = resolveEffectiveCutoff(event)
    remainingAccess = evaluateOtherValidEmploymentAndAssignments(identity, cutoff)
    impacted = findAccessNoLongerAuthorized(identity, remainingAccess)
    case = upsertRevocationCaseIdempotently(event.eventId, event.version)

    blockNewAuthenticationAndTokenGrants(impacted)
    revokeRefreshTokensAndGrants(impacted)
    terminateSupportedIdPSessionsAndAppSessions(impacted)
    enforceAccessTokenRevocationAtResourceServers(impacted)
    revokeLocalPATsKeysAndCredentials(impacted)
    deactivateAccountsAndRemoveObsoleteEntitlements(impacted)

    for target in impacted:
        actual = readBackTargetState(target)
        result = verifyEffectiveAccessIsDenied(target, actual, cutoff)
        case.recordEvidence(target, result)
        if not result.passed:
            case.openException(target, responsibleOwner(target))

    return COMPLETED if case.allRequiredTargetsVerified() else PARTIAL
~~~

A real implementation also needs API authorization, retries, timeouts, rate limits, concurrency control, asynchronous job state persistence, and per-target readback confirmation. **Idempotency** handles duplicate events without unintended side effects; **versioning** prevents stale HR events from overwriting newer decisions.

## 13. Actual Revocation Time and Cache Limits

Even after a grant is revoked, latency can still occur due to:

- **Access token TTL** and allowed verification clock skew.
- **Introspection cache** or API permission caching.
- **Revocation propagation time** across gateways, nodes, or regions.
- **Session cookies** at apps not synchronized immediately with the IdP.
- **Offline credentials** or devices not yet reconnected.
- **Retry delays** when targets fail or respond slowly.

Store timestamps separately:

~~~text
businessCutoffAt       = 2026-12-01T00:00:00+07:00
revokeRequestedAt      = 2026-12-01T00:00:02+07:00
grantRevokedAt         = 2026-12-01T00:00:04+07:00
accessDeniedVerifiedAt = 2026-12-01T00:00:11+07:00
~~~

In this example, the API was verified to deny access **11 seconds** after the cutoff. This result **proves only the tested API scope**, and does not prove all other SaaS apps or APIs are blocked.

For sensitive APIs, define behavior when introspection or revocation-status sources are unavailable. **Fail-open** may continue allowing access without verifying permissions; **fail-closed** limits risk at the cost of availability. Fallback policies must be chosen by risk level and designed upfront.

## 14. Service Accounts, Bots, and Misused User Credentials

In DevOps environments, an employee might create a **personal PAT** for a CI/CD pipeline, store an API key in a secret store, or use a CLI token to run automated tasks. When that employee leaves, such credentials must be reviewed:

| Situation | Risk | Remediation approach |
| --- | --- | --- |
| Personal PAT used for pipeline | Pipeline continues operating under a departed identity | Migrate to an owned workload identity, revoke old PAT |
| API key known to departing person | Former employee may retain a copy of the key | Rotate/revoke key, inspect clients, and restrict scope |
| Workload identity lacks an owner | Nobody accountable for permissions and secrets | Assign new owner/operations team and review permissions |
| Overly broad OAuth client permissions | Machine tokens impact excessive resources | Narrow scopes/roles, enforce per-environment/tenant isolation |
| Bot account with no remaining workload | Residual credentials after service shutdown | Disable workload identity, tokens, and secrets |

Do not immediately delete production bots serving valid tasks just because their owner departed. Workflows must **transfer ownership and revoke personal privileges** while evaluating machine credentials separately. For retired workloads, properly revoke that workload's tokens and permissions.

## 15. Audit Evidence and Completion Criteria

A "revoke request sent" log proves only that a request was sent, not that revocation succeeded. A Leaver record should store:

| Audit data | Purpose |
| --- | --- |
| HR event ID and authoritative source | Traces the basis for initiating revocation |
| Identity/account/client/tenant references | Defines exact scope without logging secrets |
| Business cutoff and processing timestamps | Computes latency |
| In-scope grants/sessions/tokens/PATs to revoke | Prevents missed access paths |
| Policy, version, and approvers where required | Explains the decision |
| Per-target results, readback time, and evidence | Evaluates actual effective permissions |
| Exceptions, retries, owners, remediation deadlines | Avoids hiding unblocked access paths |

Illustrative JSON example:

~~~json
{
  "caseId": "leaver-2026-091",
  "sourceEventId": "hr-event-091",
  "identityId": "iam-id-482",
  "businessCutoffAt": "2026-12-01T00:00:00+07:00",
  "policyVersion": "leaver-revoke-v3",
  "targets": [
    {
      "name": "enterprise-idp",
      "control": "revoke_grants_and_sessions",
      "status": "verified",
      "verifiedAt": "2026-12-01T00:00:09+07:00"
    },
    {
      "name": "analytics-api",
      "control": "deny_revoked_access_token",
      "status": "verified",
      "verifiedAt": "2026-12-01T00:00:11+07:00"
    },
    {
      "name": "external-saas",
      "control": "revoke_local_pat",
      "status": "pending",
      "ownerTeam": "saas-operations"
    }
  ],
  "overallStatus": "PARTIAL"
}
~~~

**PARTIAL** means completion is not yet confirmed because the SaaS app still has a PAT without revocation evidence. Real systems with many clients and tokens require per-item statuses for mandatory items rather than one global flag masking errors.

**Never record raw access tokens, refresh tokens, cookies, client secrets, private keys, or recovery codes** in logs or documentation. When event correlation is needed, use a token ID or policy-compliant reference/hashed identifier, and protect logs themselves from unauthorized access.

## 16. Testing and Monitoring Residual Access

### Layered Testing

| Check | Expected result | What cannot yet be concluded |
| --- | --- | --- |
| New login via IdP | Denied per Leaver status | Old tokens are blocked at APIs |
| Refresh request with revoked grant | Cannot obtain a new access token | Old access tokens are invalidated |
| API call with revoked token on test resource | API denies per policy | All other APIs also deny |
| Application session readback | Session is no longer valid | Sessions on other clients/devices are invalidated |
| SCIM/account/role readback | Target state matches goal | App-specific PATs and keys are also revoked |
| Machine/personal credential inventory | No residual policy-violating credentials owned by Leaver | All unmanaged secrets have been discovered |

Tests must be performed by authorized systems or personnel, preferring **narrowly scoped test tokens and test resources**. Never paste production bearer tokens into shell histories, tickets, reports, or learning materials.

### Operational Metrics

- **Time to effective revocation:** delay from cutoff timestamp until target system confirms access denial.
- **Unrevoked grants:** number of grants/refresh tokens still capable of issuing new credentials post-Leaver.
- **Active sessions after cutoff:** number of sessions still usable outside policy limits.
- **Revocation propagation lag:** synchronization delay for denylists, introspection, epochs, or caches.
- **Orphaned local tokens/PATs:** tokens lacking a valid subject or employment relationship.
- **Targets pending/failed:** systems not yet processed or lacking evidence.
- **Use of revoked token:** signals of token reuse, potentially from retries, caches, or anomalous behavior requiring review.

No single TTL or SLA fits all organizations. Thresholds must reflect resource sensitivity, operational constraints, and the risk profile of each identity type.

## 17. Practical Scenario

**Context:** Binh logs in via SSO to a reporting system and a SCIM-enabled SaaS app. Termination takes effect at **15:00 on November 23, 2026** Vietnam time. IAM receives the event on time, the IdP locks the account, and SCIM sets the SaaS account to inactive.

At **15:03**, one of Binh's old JWTs still calls the reporting API because the token expires at **15:14**; the API checks only signature and `exp`. Additionally, Binh holds a **PAT** independently issued by the SaaS app.

**Issue:** locking the IdP blocks new logins but is insufficient for offline-verified JWTs; SCIM deactivation may not automatically revoke PATs. Hence, Leaver status must remain **unverified/incomplete**.

**Remediation:**

1. Verify the HR event, identity, and scope of access to terminate.
2. Prevent new token issuance and revoke related refresh tokens/grants.
3. Enforce blocking of old JWTs at the resource server via denylist, security epoch, or policy recheck if supported. If relying solely on TTL, document the **residual-access window limit** and risk controls.
4. End IdP and app sessions; revoke the PAT in the SaaS app via its dedicated API/process.
5. Read back accounts, groups, roles, and effective permissions in each system; use authorized tests to confirm API denial.
6. Record request time, per-system completion time, and verification time; assign owners for open items.

**Self-check questions:**

1. **Does revoking a refresh token always invalidate old JWT access tokens?** No; it depends on authorization server and resource server mechanisms.
2. **Is an RFC 7009 success response sufficient evidence?** No; you must confirm revocation scope and verify at consumption points.
3. **Does SCIM `inactive` guarantee SaaS-specific PATs are canceled?** Not by default; inspect how the SaaS app manages PATs.
4. **What if Binh still has a valid contract with another organization?** Recompute permissions, revoke what lost its basis, and retain what is genuinely permitted.
5. **Why does a short TTL not guarantee immediate revocation?** Old tokens can still be accepted until expiration if resource servers do not check fresh status.

## 18. Implementation Checklist

| Question | What to confirm |
| --- | --- |
| Is the Leaver event for the right person and time? | Authoritative source, latest version, and durable ID |
| Have tokens/grants/sessions/PATs been inventoried? | All related systems, clients, devices, and tenants |
| Is new credential issuance blocked? | IdP, grants/refresh tokens, and relevant sessions |
| How are already-issued access tokens blocked? | Introspection, denylist, security epoch, policy recheck, or accepted TTL |
| Are SSO and application sessions handled? | Inspect each application, RP/SP, and related device |
| Are local application tokens handled? | PATs, API keys, SSH keys, CLI tokens outside the IdP |
| Are actual permissions revoked? | Roles, groups, ACLs, shared permissions, RBAC/ABAC controls |
| Are other employment relationships active? | Scope-accurate revocation without disabling valid access |
| Do workloads/service accounts depend on the Leaver? | Transfer owner, rotate secrets as needed, revoke personal credentials |
| Are late, duplicate, or extended events handled? | Idempotency, versioning, accurate schedule updates |
| Are any targets unverified? | PARTIAL/FAILED status, owner, retries, and alerts |
| Is audit evidence secure? | HR timestamps, IAM decisions, target outcomes, no exposed tokens |

## 19. Summary

**Token revocation in the Leaver lifecycle** is the process of blocking the use of issued credentials, preventing new credential issuance, ending sessions, and removing actual access permissions when a work relationship is no longer valid. **HRIS/sponsor sources** supply the basis; **IAM** orchestrates; the **IdP/authorization server** manages accounts, grants, and sessions; **SSO/SCIM** handle their respective parts; and **resource servers and target applications** must actually reject tokens or permissions whose basis has expired.

In the **Joiner–Mover–Leaver** model, distinguishing access tokens, refresh tokens, ID tokens, sessions, and PATs; understanding the limits of offline-verified JWTs, caches, and TTLs; and combining service-account governance, per-organization scoping, and verifiable auditing are essential to reducing **residual access**. Items should only be considered complete when every mandatory control point is verified or remaining open exceptions have documented scope, accountable owners, and remediation deadlines.
