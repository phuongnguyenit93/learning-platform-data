# Token Revocation in IAM: Revoking Tokens and Terminating Access Rights

**Token revocation** is the process of rendering a token no longer acceptable for use per policy, prior to or at the end of its lifecycle. It is a critical mechanism in **Identity and Access Management (IAM)**: after a user leaves the company, has their account locked, loses a device, changes roles, or suffers a credential leak, the system must stop associated tokens from continuing to grant unintended access.

A point to keep in mind from the start: **revoking a refresh token does not automatically invalidate all already-issued access tokens**, and **deleting a session at the Identity Provider (IdP) does not automatically close every local application session**. A token may be checked online by resource servers, or it may be a self-contained JWT verified offline until expiration. Thus, token revocation is an **end-to-end architectural problem**, not a single API call.

For example, employee Lan transfers from Finance to Analytics. Lan is no longer permitted to approve invoices, yet still holds an access token issued before the role change. If the ERP merely reads the `invoice-approver` role from the old JWT without checking current policy, Lan could keep approving invoices until the token expires. IAM must choose and test suitable mechanisms to **reduce residual access windows** down to an acceptable risk level.

This lesson belongs to the **Tokens and Credentials** chapter within the **Joiner–Mover–Leaver (JML)** identity lifecycle module, alongside **IdP, SSO, OAuth 2.0/OIDC, SCIM, RBAC/ABAC, service/machine identities, auditing, and account reconciliation**.

## 1. What Is a Token? Distinguishing Tokens, Credentials, and Sessions

| Artifact | Purpose | Consequences When Revocation Is Needed |
| --- | --- | --- |
| **Access token** | Lets client call API/resource server per audience, scope, and expiry | Must make the API reject privileges no longer valid |
| **Refresh token** | Lets client request new access tokens from authorization server | Must block new token issuance; evaluate issued access tokens |
| **ID token (OIDC)** | Tells client about the authentication event and signed-in user | Never use as a bearer token to call APIs |
| **Authorization code** | Short-lived value exchanged for tokens in authorization flow | Typically single-use; not equivalent to a session |
| **Session cookie** | Carries session ID or session state of app/browser | Logout and invalidation depend on RP design |
| **API key / client secret** | Credential authenticating an application or client | Revoking credential differs from revoking issued access tokens |
| **Certificate / private key** | Identity proof for mTLS or client authentication | Cert revocation/rotation may not invalidate all tokens |
| **Workload assertion** | Proof from a workload issuer exchanged for a token | Must govern trust bindings and derived tokens |

**A time-bounded token** does not mean **an instantaneously revocable token**. A validly signed access token can still pass signature checks after the issuer locks an account, unless the resource server performs additional validity checks.

## 2. Triggers for Token Revocation

Triggers must be defined by risk, data sources, and SLAs:

1. **User logout:** ends sessions or token-minting rights within the feature's published scope.
2. **Logout all / lost device:** revokes sessions or refresh tokens tied to devices.
3. **Password reset / MFA reset:** handles sessions/tokens per policy, especially on suspected compromise.
4. **Account disable/lock:** prevents logins or continued token grants violating policy.
5. **Mover:** revokes in-token permissions or updates authorization when a user changes departments.
6. **Leaver:** terminates access across relevant applications, APIs, and SSO paths.
7. **Access review/recertification:** reviewer decides to Revoke an entitlement.
8. **Credential leak:** client secret, API key, refresh token, or certificate exposed.
9. **Incident response:** token theft, anomalous token issuance, or unusual API activity detected.
10. **Service/workload retirement:** decommissioning technical identities, federation trusts, or partner contracts.
11. **Risk-based events:** device posture shifts, suspicious behavior, or authentication assurance falling below policy.

**Not every trigger requires invalidating all tokens.** For instance, logging out one device differs from closing all sessions; a role change may call for runtime authorization denials rather than forcing logout across every app.

## 3. Involved System Layers

```mermaid
flowchart LR
    U[User / workload] --> C[Client / Browser]
    C --> AS[Authorization Server / IdP]
    AS -->|Issue| AT[Access Token]
    AS -->|Issue| RT[Refresh Token]
    C -->|Present AT| RS[Resource Server / API]
    RS --> PDP[RBAC / ABAC / current policy]
    HR[HRIS / JML Event] --> IAM[IAM / IGA]
    IAM --> AS
    IAM --> APP[SCIM / Connector / App]
    APP --> PDP
    IAM --> EVT[Revocation event / session policy]
    EVT --> AS
    EVT --> RS
    RS --> AUD[Audit and time-to-deny]
    AS --> AUD
```

The **Authorization Server (AS)** issues and governs tokens, while the **Resource Server (RS)** decides whether to accept a token when an API is invoked. The two systems may operate independently, cache data differently, or lack a direct revocation notification channel.

For revocation to take effect, identify the **authoritative state source**, where the **enforcement points** sit, the token types involved, and **how revocation signals reach the resource server**.

## 4. Self-Contained Access Tokens vs. Reference Tokens

| Architecture | Common Verification Method | Benefits | Revocation Challenges |
| --- | --- | --- | --- |
| **Self-contained JWT** | API verifies signature, issuer, audience, time, claims | No AS call needed per request | Can remain valid until `exp` |
| **Opaque/reference token** | API calls introspection or checks gateway state | Centralized state updates possible | Relies on network/cache/AS availability |
| **Server-side session ID** | API/app looks up session record in store | Centralized invalidation possible | Requires multi-region store/cache sync |
| **Sender-constrained token** | Token bound to mTLS/DPoP key | Reduces value of copied tokens | Does not replace subject lifecycle revocation |

**Opaque tokens do not inherently come with introspection**; only when both the authorization server and resource server support that lookup contract. **JWTs can also be revoked early** if the system adds denylists, versioning, or online status checks. Token format is just one architectural piece.

## 5. OAuth 2.0 Token Revocation Endpoint

**RFC 7009** describes a token revocation endpoint clients can call to ask an authorization server to invalidate tokens when supported by the provider.

Illustrative request:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication-placeholder>

token=<url-encoded-test-token>&token_type_hint=refresh_token
```

This is a **protocol illustration**, not a real endpoint. Client authentication and paths depend on authorization server configuration; never use real tokens in docs or logs.

Key notes:

- `token` carries the token to revoke; `token_type_hint` helps the server optimize lookup yet **must not be treated as a sole security verification source**.
- The endpoint may allow revoking refresh tokens and/or access tokens depending on support; **do not assume access token revocation behaves identically across all systems**.
- Per RFC 7009, a successful response is typically **HTTP 200** even if the token is already invalid or unknown to the server, preventing clients from probing token existence.
- Unsupported token types may yield `unsupported_token_type` per specification.
- To block leaked tokens, clients must protect the TLS channel, authenticate where required, and guard against CSRF/abuse per integration design.
- After calling revoke, **verify actual impact on unexpired tokens at resource servers**, rather than concluding from HTTP 200 alone.

**Revoking a refresh token** generally stops that refresh token from minting new tokens; effects on the refresh-token family or sibling access tokens must be verified against the authorization server's policy and implementation.

## 6. Introspection: Checking If a Token Remains Active

**RFC 7662** describes token introspection: an authorized party sends a token to the authorization server to retrieve metadata, including its `active` state.

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <authorized-resource-server-placeholder>

token=<url-encoded-test-token>
```

Illustrative response when the token is no longer active:

```json
{
  "active": false
}
```

**Introspection differs from revocation**: one asks to **change state**, the other **queries current state**. APIs must trust responses only from the right authorization server and authenticate introspection callers.

When resource servers cache introspection results to cut latency, stale state can still be used post-revocation. Set TTL/cache invalidation aligned with risk; never claim introspection guarantees instantaneous denial.

## 7. Revoking Self-Contained JWTs: Architectural Strategies

| Strategy | Mechanism | Pros | Cons |
| --- | --- | --- | --- |
| **Short access token TTL** | Tokens naturally expire quickly | Simple, no global revoke store needed | Leaves access window until expiry |
| **Revoked-token denylist** | RS checks revoked `jti`/hash/token ID | Blocks specific tokens before `exp` | Must sync and protect state store |
| **Session/grant version** | Token carries version; RS compares current state | Revokes token groups by session | Adds lookup or cache invalidation |
| **Account/role status check** | RS verifies user active and current entitlements | Mover/Leaver loses access early | Adds dependency/latency |
| **Event-driven invalidation** | AS/IAM pushes revoke events to RS/gateway | Low latency if well implemented | Events can lag, drop, or arrive out of order |
| **Token exchange/gateway** | API gateway checks status before granting access | Centralized policy enforcement | Gateway can become a bottleneck/dependency |
| **Sender-constrained token** | Token bound to client key | Curbs replay of stolen tokens | Does not replace revoking subject rights |

A system can combine **short TTL + refresh token rotation + account state checks**. Online verification levels should reflect **risk assessment and availability SLOs**, particularly during authorization server outages.

**Never use a `jti` denylist while skipping signature, issuer, audience, and expiry checks**: revocation lists are supplemental controls, not replacements for token validation.

## 8. Designing Revocation Timing and “Time to Deny”

**Time to deny** is the duration from when an **effective revocation decision** occurs until the resource server **actually rejects** the disallowed action.

```text
T0: HR/IAM confirms Leaver
T1: AS locks refresh/session or updates status
T2: Event/connector reaches application and API
T3: Introspection/role cache updates
T4: API probed with old token -> DENY

Time to deny = T4 - T0
```

A 15-minute JWT access token expiration does not guarantee every resource denies within 15 minutes: account for clock skew, long-running requests, caches, session states, and alternative API paths. Conversely, resource servers doing status checks can deny earlier than `exp`.

Metrics to separate:

- **Decision latency:** time to make/emit the revocation decision.
- **Issuer update latency:** AS updates state and stops new tokens.
- **Propagation latency:** events/connectors/caches update.
- **Enforcement latency:** API stops returning Permit.
- **Verification latency:** testing produces confirmed Deny evidence.

Never announce “revocation complete” just because an IAM ticket closed, especially for privileged accounts and Leavers.

## 9. Refresh Token Revocation and Rotation

Refresh tokens typically outlive access tokens and therefore require stronger protection.

Test scenarios:

1. Valid refresh tokens exchange for new access tokens per policy.
2. Revoked refresh tokens **cannot obtain new tokens**.
3. When rotation is enabled, old refresh tokens cannot be reused against policy.
4. If **refresh token reuse** is detected, the system executes its designed response, potentially invalidating the token family/session.
5. Single-device logout does not unintentionally revoke sessions on other devices if the feature only promises single-session logout.
6. Logout-all processes all in-scope refresh tokens/sessions.
7. Leaver accounts or disabled clients stop receiving new tokens.
8. Compromised clients cannot use old client secrets to resurrect grants.

**Refresh token rotation and token family invalidation depend on provider and configuration.** Never assume every authorization server automatically revokes all child access tokens when a refresh token is revoked.

## 10. Logout, OIDC, and Application Sessions

Token revocation relates to logout yet **is not synonymous with logout**.

| Component | Post-Logout Verification |
| --- | --- |
| **IdP SSO session** | Did the central session end as requested? |
| **RP/local application session** | Can ERP/CRM cookies still call APIs? |
| **Refresh token** | Can it still request new access tokens? |
| **Access token** | Are unexpired old tokens still accepted by RSs? |
| **Device sessions** | Single device logout vs. all devices? |
| **Federated RP** | Did it receive and process OIDC/SAML logout events? |

OIDC defines mechanisms such as **RP-Initiated Logout, Front-Channel Logout, and Back-Channel Logout** if supported by RP/OP; never assume every SSO-integrated app syncs logout state instantaneously.

**IdP logout might not kill sessions in previously logged-in applications.** For Leavers, verify **new logins**, **refreshes**, **existing RP sessions**, and **existing access tokens** at APIs.

## 11. Token Revocation in Joiner

During **Joiner**, accounts may be provisioned ahead of start dates. Blocking login or privileged tokens prior to start is an eligibility control, whereas revocation handles blocking tokens already issued.

Tests may include:

- Not yet eligible/JML inactive: AS refuses tokens outside policy.
- Identity proofing or MFA below threshold: no privileged sessions granted.
- Approved birthright roles: access tokens and APIs match exact privileges.
- Mistaken account creation or onboarding cancellation: block refreshes, access tokens, and target app rights.
- Prevent cross-user tokens or sessions when identity correlation fails.
- New accounts enforce RBAC/ABAC across right tenant, resource, and effective dates.

**Provisioning an account does not mean token issuance or API calling rights are valid yet.** Issuance and authorization policies must verify current identity status.

## 12. Token Revocation in Mover

**Mover** changes job duties and desired entitlement sets. Token revocation must coordinate with **deprovisioning old roles/groups and runtime authorization**.

For example, Lan holds `finance-approver` and transfers to `analytics-reader`:

1. HRIS emits a Mover event with effective timestamp.
2. IAM recomputes desired entitlements, removing Finance and granting Analytics per policy.
3. IdP/SCIM/connectors update target groups/roles.
4. Refresh tokens/sessions may be invalidated or forced to refresh claims based on risk.
5. RS must **reject `invoice.approve` with the old access token** within the defined SLA.
6. Clients fetching new tokens receive only current Analytics privileges.
7. IAM reads back ERP roles/ACLs and records time to deny.

**Revoking tokens does not replace revoking entitlements**: if Lan logs back in and still holds Finance roles directly in the ERP, the issue isn't fixed. Conversely, removing roles while ignoring stale JWT claims can preserve approval power until token expiry.

## 13. Token Revocation in Leaver

When employment or a contract hits **Leaver**, access blocking must trigger on the event, **not wait for periodic access review cycles**.

```mermaid
flowchart TD
    A[HR / Contract: Leaver] --> B[IAM computes revoke and disable]
    B --> C[IdP / AS: deny new login and refresh]
    B --> D[Apps: local session, role, ACL cleanup]
    B --> E[RS: current lifecycle authorization]
    C --> F[Test new authentication / token issuance]
    D --> G[Test existing RP session]
    E --> H[Test existing access token]
    F --> I[Audit and discrepancy remediation]
    G --> I
    H --> I
```

Verification matrix:

| Access Path | Expected Result |
| --- | --- |
| New login at IdP | Denied per Leaver status |
| Issued refresh tokens | Cannot mint new tokens |
| Unexpired access tokens | API blocks per revocation mechanism and SLA |
| Existing ERP/CRM sessions | Cannot execute revoked actions |
| App-local users/roles | Deprovisioned or denied at runtime |
| Secondary privileged accounts | No longer usable |
| Partner accounts/API clients | Revoked separately once relationship basis ends |
| Offline/mobile clients | Upon reconnecting, cannot perform out-of-policy actions |
| Non-SSO credentials | Audited/revoked where relevant |
| Auditing | Records deny evidence and residual rights needing remediation |

**SCIM `active=false` is not an OAuth token revocation command**, nor does it guarantee all RP sessions and API keys terminate. Leaver workflows must link layers without conflating them.

## 14. Account Lockout, Passwords, and MFA

A common design bug assumes **password reset** invalidates all old sessions. Actual behavior depends on provider, session type, and token type:

- Password reset stops new logins using the old password.
- Refresh tokens or RP sessions may or may not be affected depending on exact policy.
- Self-contained JWT access tokens may remain valid unless resource servers check revocation.
- MFA resets may require sensitive sessions to step up/re-authenticate.
- Account locks should block new token issuance and risky actions, yet must be tested directly.

On suspected session hijacking, follow an **incident runbook** to block relevant access paths, inspect multiple devices, and detect token replay. Never treat “password changed” as sufficient evidence to close an incident.

## 15. Revocation for Service and Machine Identities

Non-human identities do not always have browser sessions. They may use **OAuth client credentials**, managed identities, API keys, certificates, or workload identity federation.

| Scenario | What to Revoke | What to Verify |
| --- | --- | --- |
| CI/CD runner retired | OAuth client, trust, roles, secrets | No new tokens issued; API stops Permitting |
| Client secret leaked | Secret at AS, related grants | Rotation/revocation and old tokens per policy |
| Workload federation changes repo | Old issuer/subject/audience trust | Old assertions cannot exchange for tokens |
| Service account stopped | Account, groups, roles, ACLs, keys | Effective access eliminated |
| mTLS certificate leaked | Certificate trust/revocation per platform | Handshake/token issuance blocked appropriately |
| Managed identity switches project | Old principal bindings/role scopes | Cannot access old project resources |
| Partner contract ends | Client/API keys and tenant permissions | Cross-tenant/API denials |

**Revoking a client secret usually blocks client auth for new tokens without killing all issued access tokens.** With workload federation, removing trust bindings is vital, yet previously issued access tokens still require separate lifecycle control.

If an engineer who could fetch secrets undergoes Mover/Leaver, revoke **their personal access to vault/CI-CD**, while the valid workload keeps running under a new owner. Never delete a production service identity just because its creator left.

## 16. RBAC/ABAC and Current Authorization

Even when a token is cryptographically valid, resource privileges must still be evaluated against policy. Example:

```text
PERMIT api_action IF
    token.signature_valid
    AND token.issuer == expected_issuer
    AND token.audience CONTAINS expected_api
    AND token.time_constraints_valid
    AND subject.lifecycle_status == "active"
    AND NOT session_or_token_revoked(token, subject)
    AND action IN current_allowed_actions(subject, resource)
    AND request.tenant == resource.tenant
ELSE DENY
```

This is **pseudocode**, not runnable production policy. Systems may choose online account/session status checks, event invalidation, or TTLs per risk model. Some JWT data may go stale; define which claims are trusted and for how long.

**Authorization is more than holding a token.** Verify audience, scope, role, tenant, resource ownership, ABAC context, and SoD where applicable. A token with a stale `admin` claim must never authorize admin actions post-Mover.

## 17. How Must APIs and Resource Servers Handle Revocation?

A secure RS should explicitly define:

1. **Token validation:** signature/format, issuer, audience, `exp`, `nbf`, and associated constraints.
2. **Revocation signals:** introspection, denylist, session generation, status checks, or published TTLs.
3. **Authorization:** RBAC/ABAC/SoD for exact action-resource pairs.
4. **Cache policies:** lifetime and invalidation of token status/role caches.
5. **Failure modes:** fail-open vs. fail-closed behavior when AS/introspection is unreachable, based on data and risk.
6. **Clock skew:** small, controlled tolerance rather than extending tokens indefinitely.
7. **Multi-region:** distributing revocation state across all serving regions.
8. **Long-running access:** how streaming/WebSockets/jobs react when rights are withdrawn mid-session.
9. **Auditing:** log redacted token references and correlation IDs, never bearer token values.

Specifically, **do not enforce revocation solely at the API gateway if direct backend paths bypass the gateway**. Enforcement must align with actual trust boundaries.

## 18. Failure Modes and Consistency During Revocation

Revocation operates across distributed systems and must account for:

| Failure | Risk | Control |
| --- | --- | --- |
| Revoke event arrives late | API continues Permitting | TTL, current-state checks, SLAs |
| Duplicate events | Corrupted state updates | Idempotent handlers |
| Out-of-order events | Old grant overwrites revoke | Generations/versions and fencing |
| Unexpired introspection cache | Revoked token stays active in cache | Appropriate TTL/invalidations |
| AS outage | RS cannot verify fresh state | Risk-based failure policy |
| Clock skew | Expired tokens accepted longer | Time sync and bounded tolerance |
| Multi-region replication lag | One region still Permits | Sync and cross-region tests |
| RP lacks logout support | Old cookies remain usable | Local session revocation or API guards |
| Connector retries stale grant | Role re-granted | Desired state and reconciliation |
| Role granted directly at target | IdP revocation insufficient | Local entitlement readbacks |

**Atomic transactions rarely span HRIS, IdP, authorization server, SCIM connectors, and every app.** Monitor discrepancies until actions at resource servers are genuinely denied.

## 19. Token Theft, Replay, and Sender Constraints

Stolen bearer tokens can be used by others while valid. Revocation limits damage, yet incident detection and early invalidation remain critical.

Coordinated controls:

- **TLS** and keeping tokens out of query strings or logs.
- **Refresh token rotation** and reacting to detected reuse.
- **mTLS-bound access tokens** or **DPoP** where appropriate to reduce copied-token value.
- Monitoring token usage anomalies and valid client/device contexts.
- **Narrow scopes/audiences** and risk-aligned token lifetimes.
- Checking current authorization at APIs.
- Revoking tokens/sessions and root credentials on signs of exposure.
- Restricting log access and never storing plaintext bearer credentials.

**Sender constraints do not replace revocation**: if an attacker steals the bound key too or compromises the workload, tokens and identities must still be blocked from exercising privileges.

## 20. Example Revocation Workflow on Refresh Token Exposure

```mermaid
flowchart TD
    A[Detect token reuse / leak] --> B[Triage incident and subject]
    B --> C[Revoke refresh token / family per policy]
    C --> D[Block new issuance and review client credential]
    D --> E[Revoke or restrict existing access tokens at RS]
    E --> F[Check RP sessions and other devices]
    F --> G[Reconcile rights and token usage logs]
    G --> H[Test API deny and token refresh failure]
    H --> I{Out-of-policy Permit remains?}
    I -->|Yes| J[Escalation / remediation / tighten scopes]
    I -->|No| K[Close incident with evidence]
```

In real compromises, do not revoke only the single discovered token; identify the **leak source**, sibling tokens/credentials in that session, past actions taken, and any modified privileges. Never equate “revocation endpoint returned 200” with “attacker blocked.”

## 21. End-to-End Token Revocation Testing

| Test Case | Setup | Desired Outcome |
| --- | --- | --- |
| Refresh token revoke | Obtain test refresh token, revoke, try refreshing | AS refuses new tokens with revoked token |
| Supported access token revoke | Revoke test access token | RS rejects within published timeframe |
| Self-contained JWT without online revoke | Revoke grant/session | Measure TTL/current-policy effect; do not claim instant deny |
| Single-device logout | Two sessions for same user | Target session dies; remaining scope matches spec |
| Logout all | Multiple browsers/devices | All in-scope sessions handled |
| Leaver | Disable account while token unexpired | No login/refresh; API denies within SLA |
| Mover | Remove Finance role | Finance API denies even if old token holds role |
| Wrong audience | Token for API A calls API B | RS rejects |
| Wrong issuer/signature | Invalid token | RS rejects |
| Expired token | Advance test clock | RS rejects past deadline plus allowed skew |
| Refresh token reuse | Reuse rotated refresh token | Detected and handled per policy |
| Client secret leaked | Revoke secret at AS | Old secret cannot obtain new tokens |
| Workload federation retired | Remove trust binding | Old assertions cannot exchange for tokens |
| Introspection cache | Revoke while cache active | Measure lag, meet SLA, verify invalidation |
| Multi-region | Revoked token hits multiple regions | No region Permits out-of-policy past SLA |
| API bypass | Call backend directly bypassing gateway | Backend still enforces |
| Out-of-order events | Old grant arrives after revoke | Privileges do not revive |

**Use test identities, test resources, and tokens dedicated to authorized environments.** Never harvest real users' access tokens or disrupt production for ad-hoc testing.

## 22. Time-to-Deny Testing Pseudocode

```text
test "Leaver access token no longer authorizes protected action":
    user = create_test_user(role="invoice-approver")
    access_token = login_and_get_access_token(user)
    invoice = create_test_invoice()

    assert api.approve(invoice, access_token) == PERMIT

    event_time = iam.mark_leaver(user)
    iam.wait_for_event_processing(timeout=policy.event_timeout)

    result = poll_protected_api_with_old_token(
        action="invoice.approve",
        timeout=policy.revocation_sla
    )

    assert result.final_decision == DENY
    assert result.first_deny_time - event_time <= policy.revocation_sla
    assert authorization_server.refresh(user.old_refresh_token) == DENY

    audit.record_without_raw_token(
        user_id=user.id,
        event="LEAVER",
        observed_first_deny=result.first_deny_time
    )
```

This is **pseudocode**, not runnable against a specific IAM/AS product. Real tests must separate **Leaver effective time**, **event processing**, **token grant**, and **API permissions**. Never poll unboundedly; never use real privileges or real data.

If the architecture does not guarantee instant access token revocation, test criteria must explicitly declare the **acceptable TTL/risk window** rather than writing assertions contradicting platform capabilities.

## 23. Reconciliation and Residual Access Governance

Reconciliation compares **desired identity/entitlements** against **observed access**:

```text
desired = allowed_identity_state + approved_entitlements + valid_sessions
observed = AS grants + RP sessions + RS permissions + token paths

discrepancies = observed_access_outside_desired_state
```

This is a logical model, not a mechanical formula. Specifically, a token may be cryptographically valid while the API still Denies via ABAC, or a session may linger without sensitive entitlements.

Track separately:

- Tokens/sessions requested for revocation.
- Issuer/AS processing status.
- Whether RP sessions terminated.
- Roles, groups, ACLs at target applications.
- Post-revocation API Permit/Deny results.
- How long tokens remained accepted.
- Owners, SLAs, exceptions, and incomplete remediations.

A **revocation task completed** is insufficient to conclude **access denied everywhere**. Reports should state the verified API/app scope and remaining gaps.

## 24. Auditing and Observing Token Revocation

Useful audit records should contain:

| Field | Purpose |
| --- | --- |
| `correlationId` | Links HR/IAM, AS, and API |
| `subjectId` / `clientId` | Human/workload identity |
| `issuer` / `audience` | Token scope |
| `tokenReference` | Redacted hash/ID, never raw token |
| `revocationReason` | Logout, Leaver, compromise, Mover |
| `decisionTime` | When policy took effect |
| `issuerUpdateTime` | When AS updated status |
| `resourceDenyTime` | First API rejection |
| `policyVersion` | Applied rule version |
| `owner` / `status` | Remediation tracker |

Never log access tokens, refresh tokens, client secrets, cookies, private keys, or recovery codes. Token metadata, IP addresses, and device details must also be protected according to sensitivity and retention policies.

Prioritize alerts for: refresh token reuse, token issuance requests post-Leaver, access tokens calling APIs post-revocation, disabled clients minting tokens, wrong-audience token attempts, and revocations missing SLAs.

## 25. Operational Metrics

| Metric | Interpretation |
| --- | --- |
| **Revocation request success** | Share of requests accepted by AS |
| **Refresh reuse detection** | Frequency of out-of-policy reuse detected |
| **Time to deny** | Latency until API actually denies |
| **Revocation SLA breach** | Tokens/rights exceeding allowed revocation window |
| **Residual active token window** | Window tokens remain usable post-decision |
| **Leaver API access attempts** | Token usage attempts after relationship termination |
| **Mover stale entitlement attempts** | Access attempts using old roles after duty change |
| **RP session revocation coverage** | Apps handling session termination |
| **Multi-region consistency lag** | Revocation propagation delay across regions |
| **Orphan client grants** | OAuth clients or workload grants lacking owners |
| **Verified revocation rate** | Share backed by target deny evidence |
| **Token metadata exposure** | Incidents or logging policy violations |

High revocation endpoint success rates **do not prove APIs reject old tokens**. Measure **negative authorization outcomes** directly and break down by entitlement risk level.

## 26. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Treating refresh token revoke as revoking all access tokens | Access continues until expiry | Design and verify access token enforcement |
| Treating SCIM disable as token revocation | RPs/APIs keep working | Test each layer individually |
| Logging out of IdP while forgetting RP sessions | Users retain app access | RP logout/session invalidation |
| Checking JWT signatures only | Ignores JML or current privileges | Context authorization, TTL/status |
| Caching introspection too long | RS keeps trusting stale state | SLA-aligned TTL and invalidation |
| Revoking in one region only | Other regions still Permit | Synchronization/cross-region tests |
| Sending ID tokens to APIs | Wrong audience/token purpose | APIs enforce access token profiles |
| Logging raw tokens | Leaks bearer credentials | Redaction and token references |
| Rotating client secrets and assuming done | Old tokens stay usable | Inspect access tokens and resources |
| Checking only HTTP 200 from revocation | Unproven runtime denial | Negative API tests |
| Ignoring out-of-order events | Grants/roles resurrect | Versioning, fencing, reconciliation |
| Neglecting workload trust | Clients mint new tokens despite deleted secrets | Revoke federation subjects/bindings |

## 27. Implementation Checklist

- [ ] Identified exact token types, issuers, clients, and audiences.
- [ ] Mapped AS, IdP, RP, gateways, and resource servers.
- [ ] Distinguished access tokens, refresh tokens, ID tokens, sessions, and client credentials.
- [ ] Clear triggers for logout, Mover, Leaver, compromise, and workload retirement.
- [ ] Policies selecting revoke scope: token, device, session, grant, or whole account.
- [ ] Checked RFC 7009/introspection support or equivalents.
- [ ] Access token TTLs/caches tuned to risk and availability.
- [ ] RS validates signature, issuer, audience, time, and authorization.
- [ ] Revocation state sync mechanism in place if early denial is required.
- [ ] Defined behavior when AS/introspection is unavailable.
- [ ] SSO logout and RP session invalidation practically tested.
- [ ] Mover denies old privileges within SLA; not just IdP role changes.
- [ ] Leaver blocks login, refreshes, RP sessions, and relevant API paths.
- [ ] Service identities and federation trusts handled separately.
- [ ] Multi-region, caches, retries, and event ordering tested.
- [ ] Zero tokens or secrets stored in audits/logs.
- [ ] Measuring time to deny and verified revocation rate.
- [ ] Exceptions carry owner, deadline, risk mitigation, and readback.
- [ ] Negative authorization tests in place for sensitive resources.

## 28. Self-Check Questions

**Scenario A:** Refresh token is revoked, yet an unexpired JWT access token still calls the API. Is the issuer definitely broken? **No.** That may be expected behavior for self-contained JWT architectures. Evaluate TTL, revocation signals, and time-to-deny requirements.

**Scenario B:** A Leaver user is disabled at the IdP, yet an ERP session still approves invoices. Which control is missing? **RP session/authorization enforcement and revocation verification at the ERP.**

**Scenario C:** Introspection returns `active=false`, yet the API still accepts the token due to caching. What needs fixing? **Cache TTL/invalidation and latency testing to meet SLA.**

**Scenario D:** An access token has a valid signature yet carries another API's audience. Should it Permit? **No.** Resource servers must verify matching audience and permissions.

**Scenario E:** A CI job retires, yet its federated trust subject remains intact. What can happen? **The workload can keep requesting new tokens** if trust conditions still match; revoke trust and privileges.

**Scenario F:** Revoke endpoint returns HTTP 200 for an unknown token. Is that necessarily abnormal? **No.** RFC 7009 permits returning success when a token is already invalid or nonexistent.

**Scenario G:** A permission is removed post-Mover, yet the token keeps the old role. Is rotating the refresh token enough? **No.** API authorization must reflect current privileges within the allowed window.

**Scenario H:** Password changed after an incident, yet old access tokens remain usable. Can the incident close on password reset alone? **Not yet.** Evaluate session/token states and verify Deny at resource servers.

## Key Takeaway

**Token revocation** is more than calling an endpoint or deleting an IdP session: it is **ensuring token paths no longer allow revoked privileges**. Distinguish **refresh tokens, access tokens, ID tokens, credentials, and RP sessions**; understand the differences among **self-contained JWTs, token introspection, TTLs, denylists, and runtime authorization**; and measure **time to deny** rather than merely recording connector success. Across **Joiner–Mover–Leaver**, token revocation must coordinate **IdP/SSO, OAuth/OIDC, SCIM, RBAC/ABAC, service/machine identities, access reviews, auditing, and reconciliation** to stop residual access—especially following **Mover, Leaver, and credential exposure incidents**.
