# Partner SSO in the IAM Identity Lifecycle

**Partner SSO** (*Partner Single Sign-On*) is a model that lets employees of partner organizations access a service provider's B2B portal or applications through federated authentication rather than maintaining separate passwords per application. Typically, the partner organization operates the **Identity Provider (IdP)**, while the application-providing organization operates the **Relying Party (RP)** or **Service Provider (SP)**.

In **Identity and Access Management (IAM)**, the goal is not merely convenient login. Partner SSO must restrict access to **the right organization, right individual, right resources, right contract duration**, and support revocation when relationships change. The **Joiner–Mover–Leaver (JML)** model must extend to external identities, coordinating with **IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing** to curb residual access.

## 1. How Does Partner SSO Differ from Internal Employee SSO?

| Criterion | Employee SSO | Partner SSO |
| --- | --- | --- |
| Authoritative relationship source | Usually the enterprise's HRIS | B2B contracts, sponsors, partners, and partner-side events |
| Authentication location | Enterprise IdP | Partner's IdP, broker IdP, or managed B2B accounts |
| App permission owner | Internal departments, application/data owner | Service owner on provider side and contract sponsor |
| Permission sets | Internal employee roles | Partner roles, tenants, projects, contractual data |
| Revocation | Internal Leaver events | Partner reports departure, sponsor withdraws access, contract/project expires |
| Prominent risks | Privilege creep post-Mover | Wrong-tenant trust, missing Leaver notices, residual accounts/sessions |

The biggest difference is that **the service provider does not directly control the partner's full HR lifecycle**. A partner successfully authenticating someone only proves the request came from a partner-managed identity; it **does not by itself prove that person is permitted to access the provider's data**.

For example, Enterprise A lets Enterprise B participate in a distribution project. B's employees log in using B's IdP, yet A must still verify the person is on the *sponsored users* list, the contract remains active, and order-reading permissions match the assigned region.

## 2. Architecture and Roles to Define

- **Partner IdP:** authenticates partner users, enforces MFA, and issues assertions/tokens per trust relationship.
- **B2B App/RP/SP:** receives authentication results, validates protocol, links subjects to accounts, and creates sessions.
- **Sponsor:** person or group inside the service-providing org accountable for the partner's access need.
- **Application/data owner:** approves functions, datasets, and resource scopes the partner may use.
- **IAM/IGA:** manages onboarding, mapping, entitlements, expirations, reviews, and revocation.
- **SCIM/connector:** syncs accounts/groups when supported; not a login protocol.
- **Policy enforcement point:** enforces execution rights at target apps or APIs via RBAC/ABAC.

```mermaid
flowchart LR
    U[Partner employee] --> P[Partner IdP]
    P -->|OIDC / SAML| A[B2B Portal / RP]
    C[Contract + sponsor + IAM/IGA] -->|Target permissions| A
    C -->|SCIM / connector if present| T[Target accounts and groups]
    A --> E[APIs / project resources]
    T --> E
    E --> X[RBAC / ABAC and audit]
```

The diagram separates the **authentication flow** from the partner IdP and the **authorization flow** controlled by the application-owning organization. Some systems use an **identity broker** or intermediate IdP to aggregate multiple partner IdPs; that adds issuer config, claim transformation, and trust boundary management at every hop.

## 3. Choosing an Identity-Linking Model

### Model 1 — Direct federation

The B2B app directly trusts each partner's IdP. Suitable when partner counts are moderate or parties consistently run standard OIDC/SAML. Requires managing configs, signing keys, metadata, and incidents for each IdP.

### Model 2 — Federation via identity broker

The app works with a single broker. The broker establishes relationships with multiple partner IdPs and forwards login outcomes per policy. This reduces per-app integrations, yet increases requirements for protecting the broker, mapping issuers/subjects accurately, and preventing tenant mix-ups.

### Model 3 — Managed B2B accounts

Where a partner lacks a suitable IdP, the provider can create and manage B2B accounts or invite users into its own tenant. This introduces responsibility for managing authenticators, account recovery, and disablement/deletion workflows when contracts end.

**No single model automatically solves permission governance.** Decisions must weigh supported standards, authentication assurance, partner count, provisioning capability, legal mandates, and visibility into user lifecycles.

## 4. Establishing Safe Trust Relationships

Before letting partners log in, both sides must agree on and test:

| Component | What to verify |
| --- | --- |
| **Issuer/entity ID** | Exact trusted IdP for the specific partner and tenant |
| **Audience/client ID** | Token or assertion targets the exact RP/SP |
| **Redirect URI/ACS** | Exact registered response-receiving endpoint |
| **Signing keys/metadata** | Trusted source, permitted algorithms, key rotation workflow |
| **Subject identifier** | Durable identifier scoped to issuer, never relying solely on email |
| **Claim mapping** | Permitted partner ID, tenant, groups, and attributes |
| **MFA/assurance** | Minimum assurance level and how it is represented/verified per protocol |
| **Session/logout** | TTL, reauthentication, and revocation capabilities on IdP and app sides |
| **Lifecycle notification** | Channels for reporting departures, role changes, contract updates |
| **Audit/incident** | Operational contacts, event sharing, and response procedures |

With **OIDC**, apps must verify signatures, `iss`, `aud`, expiry, and applicable protocol constraints; protect `state` and redirects, and use PKCE per client/flow type. With **SAML**, SPs must verify appropriate signatures, issuer, audience, recipient, expiry, request correlation, and replay where applicable.

**Never accept assertions/tokens merely because signatures are valid.** A token signed by IdP B yet intended for app X cannot be accepted by app Y. Disallow wildcard issuer configs, auto-trusting keys extracted from untrusted payloads, or turning off audience checks when integration errors occur.

## 5. Linking Subjects to B2B Accounts Properly

Federation must answer: **which account in the service provider's system corresponds to the partner-issued subject?**

With OIDC, identity usually binds to the `iss` + `sub` pair. Apps also need the **tenant/partner ID** defined in trusted config, rather than relying on a self-declared company name inside a claim. Emails can change, be reused, or be unverified; never use them as the sole key to auto-link existing accounts.

Example linkage record:

```json
{
  "partnerId": "partner-b",
  "issuer": "https://login.partner-b.example",
  "subject": "user-92a8",
  "localAccountId": "b2b-4081",
  "sponsorId": "team-partner-success",
  "contractId": "agreement-204",
  "accessExpiresAt": "2027-01-31T23:59:59Z"
}
```

This is an **illustrative schema**, not a standard OIDC or SCIM format. If one subject maps to multiple accounts, or two subjects collide on email, escalate to **identity correlation**. Auto-merging unverified accounts can lead to accessing another person's data.

## 6. Pre-Provisioning or Just-in-Time?

Two common strategies:

**Pre-provisioning:** IAM creates accounts, assigns tenants/roles, and sets expirations before the user logs in. Can use **SCIM**, connectors, or admin APIs. Advantage: approvals and reconciliation occur before the first session starts; drawback: depends on partner user data and sync pipelines.

**Just-in-Time (JIT) provisioning:** RP creates or links accounts when the first valid login occurs. Convenient, yet requires **gating** by invitation lists, active sponsors/contracts, tenant conditions, and grant policies. Never create accounts and auto-grant permissions for any subject authenticated by a partner IdP.

| Decision | Required control |
| --- | --- |
| Allow new account? | Permitted partner, active contract, valid sponsor |
| Who may be invited? | Eligible list, group, or provider-side approval |
| Initial permissions? | Minimal roles, exact scope/tenant |
| When attributes change? | Update per policy; never auto-escalate via self-asserted claims |
| When no longer needed? | Expiration, review, and actual target deprovisioning |

**SCIM does not equal SSO**, and **SSO does not mean an account was provisioned**. Check each target app's capabilities and retain readback evidence.

## 7. Granting Permissions via RBAC/ABAC and Preventing Cross-Tenant Access

For partners, **RBAC** defines role-based actions (e.g., `partner-order-reader`). **ABAC** restricts scope by partner, contract, project, region, data classification, and time. Both models should work together so one partner never views another partner's resources.

```text
ALLOW read_order IF
    subject.lifecycle_status == "active"
    AND subject.partner_id == resource.partner_id
    AND "partner-order-reader" IN subject.effective_roles
    AND resource.contract_id IN subject.active_contracts
    AND current_time < subject.access_expiry
ELSE DENY
```

This is pseudocode, not a production-ready policy. In real systems, apps must pull `partner_id` and contracts from verified data, never trusting arbitrary client-sent values. Tenant isolation must be enforced at APIs and data layers, not just UI filtering.

MFA at the partner IdP protects authentication, **never substituting for authorization**. Someone logging in cleanly with a passkey must still be denied if lacking a role or requesting out-of-contract data.

## 8. Joiner–Mover–Leaver for Partners

| Stage | Event | Primary responsibility | Completion verification |
| --- | --- | --- | --- |
| **Joiner** | New person assigned to project by partner | Sponsor/owner approves; IAM invites or provisions account | Exact subject, tenant, role, effective date |
| **Mover** | Person shifts projects or contract scope changes | Update roles, scopes, and revoke old permissions | No old project permissions left; new permissions work |
| **Leaver** | Partner employee quits or leaves project | Partner notifies; sponsor/IAM revokes | Account, sessions, tokens, and entitlements invalidated |
| **Contract expiry** | Contract ends even while person stays at partner | Sponsor/IAM locks access by expiry date | Cannot keep accessing expired-contract resources |

### Joiner — never grant access merely for logging in

When a partner adds a new hire in their IdP, that person does not automatically gain access to all B2B apps. The service's sponsor must confirm need, scope, and duration. IAM may grant baseline permissions once approved and after verifying binding between issuer/subject and target account.

### Mover — remove old project permissions

When a partner employee moves from Project A to B, recompute the target permission set. Adding Project B roles while retaining Project A roles creates **residual access**. For systems holding local ACLs, changing IdP groups alone is insufficient; read back actual app entitlements.

### Leaver — do not rely solely on the partner IdP

A departing individual may have their account locked by the partner, yet B2B app sessions created earlier remain valid. The provider must revoke target accounts or roles, handle sessions/refresh tokens where supported, and evaluate remaining access tokens.

**A partner losing access at the provider does not necessarily mean their partner-side identity was deleted.** The two organizations control separate domains; the provider must be able to revoke B2B access independently, especially when partner Leaver notices arrive late.

## 9. Notification and Revocation Mechanisms

Agree on the following in operational agreements:

1. **Which events must be reported:** departure, project exit, unit transfer, suspected account compromise, loss of representation, contract end.
2. **Who reports, who receives:** partner technical contact, internal sponsor, IAM, and app owner.
3. **Timing and SLA:** required effective revocation time, emergency channel, and processing limits; never treat illustrative timings as default SLAs.
4. **Verification source:** events/APIs/SCIM or manual workflows verifying the sender's identity.
5. **Reconciliation:** periodically compare user, account, role, and owner lists against contract status.
6. **Evidence:** request logs, revoke actions, state readback, and access-check results.

Where supported, integrations may use security events or state-change notifications to react faster. Still, **one cannot assume every IdP or SP supports the same event protocol**, so design for dropped, delayed, or duplicate events.

## 10. Sessions, Tokens, and Single Logout Limits

**Single Sign-On** does not guarantee complete **Single Logout**. The partner IdP may end its SSO session while the B2B app keeps its own cookie or an API keeps accepting an old JWT.

Distinguish:

- **Locking IdP account:** typically blocks new authentications via that IdP.
- **Revoking RP sessions:** requires the RP to invalidate internal sessions or check account status.
- **Revoking refresh tokens:** blocks minting additional access tokens per platform capability.
- **Self-contained access tokens:** can remain accepted until expiry if APIs lack supplemental status/revocation checks.
- **Revoking entitlements:** blocks actions per policy even if sessions linger, provided enforcement points check current permissions.

For sensitive partner access, use short-lived tokens, reasonable session TTLs, status/entitlement checks at APIs, and the ability to lock access per partner or contract. **Never report Leaver complete solely because the IdP screen shows "disabled".**

## 11. Example: Logistics Partner

Suppose delivery firm **B** runs an IdP and retailer **A** provides an order-lookup portal. B has employee Nam approved by A to view Central-region deliveries, with a contract expiring at month-end.

| State | Expected condition | Drift to remediate |
| --- | --- | --- |
| Login | Token/assertion from IdP B valid, matching RP A | Wrong issuer or audience |
| Account | Nam's subject linked to exact tenant B | Duplicate email causing misbound account |
| Permissions | Only `delivery-reader` for Central region | Able to read nationwide or another tenant |
| Mover | Nam moves to another project, loses old project access | Old role retained locally |
| Leaver | Nam leaves B, B2B account at A blocked | A's session still views orders |
| Contract expiry | Contract ends, A permissions auto-terminate per policy | Relying solely on B reporting departure |

If Nam switches projects, A must **revoke Central-region permissions** even while Nam retains an account at B. If the A–B contract ends, A must disable B2B permissions per contract even while all of B's staff still log into their own IdP normally.

## 12. Service Accounts and Partner Integrations

Never use a partner employee's SSO account to run multi-month automated API integrations. That creates the wrong dependency between a human lifecycle and a workload.

For **service/workload identities**, use suitable client credentials or workload identity federation tied to **owner, partner, app, environment, audience, scope, and expiry**. When the integration engineer departs, transfer ownership and revoke the individual's access to secrets/CI/CD rather than blindly deleting a contract-serving workload.

When the contract ends, revoke API permissions, keys/secrets, trust policies, and active integration links, while retaining evidence matching data retention and handover obligations.

## 13. Common Incidents and Risks

| Risk | Consequence | Control |
| --- | --- | --- |
| Trusting unlisted issuers | Logins from unapproved sources | Verify exact issuers and partner relationships |
| Skipping audience/signature checks | Tokens misused across apps or forged | Full OIDC/SAML validation |
| Pure email mapping | Misbinding users or tenants | Stable IDs, `issuer`+`subject`, correlation |
| Uncontrolled JIT account creation | Any partner user gains access | Sponsors, allowlists, contracts, and policy gating |
| Group claims auto-granting high roles | External privilege abuse | RBAC/ABAC controlled by resource owner |
| Late partner Leaver notice | Residual accounts/sessions | Expirations, reviews, independent revocation |
| Disabling IdP only | RP sessions and ACLs stay live | Revoke, readback, API checks |
| Uncoordinated signing-key rotation | Login outages or inconsistent trust | Rotation, metadata, and testing |
| Ignoring technical accounts | Residual secrets/APIs post-contract | Owners, scopes, credential lifecycles |

## 14. Auditing and Metrics

Log sponsors, partner IDs, linked identities, trusted issuers, contract effective dates, approved permissions, provisioning/deprovisioning results, revoked sessions, and exceptions. **Never store raw tokens, passwords, OTP codes, or private keys in audit logs**; identity data must be purpose- and access-restricted.

Useful metrics include percentage of partner accounts with sponsors, percentage of access with expiration dates, revocation time post-Leaver/contract-end, orphan account count, cross-tenant privilege count, SCIM latency, residual session count, and entitlement reconciliation success rate. Prioritize remediating drift by sensitivity; cross-tenant data export rights can be far graver than display-attribute bugs.

## 15. Self-Check Questions

**Scenario A:** A partner employee logs in cleanly via IdP B yet has not been approved by A's sponsor. Should a B2B account with a default role be created? **No.** Successful authentication does not replace authorization prerequisites.

**Scenario B:** Two partners have users sharing an email. Can email serve as the sole account-linking key? **No.** Stable issuer/subject, tenant, and identity correlation are required.

**Scenario C:** A partner reports disabling an employee, yet a portal session cookie still works. Is Leaver complete? **No.** Sessions and entitlements at the portal must be handled and verified.

**Scenario D:** A user transfers projects; IdP updates groups yet the app retains the old role. Is that primarily a login error? **Not primarily.** It is residual post-Mover access requiring deprovisioning and reconciliation.

**Scenario E:** A B2B integration API uses an engineer's personal refresh token. Should this continue? **No.** Design a workload identity with an owner and least privilege independent of human identities.

## Key Takeaways

**Partner SSO** bridges identity domains through an **IdP–RP/SP** trust relationship, yet the application-owning organization remains responsible for **account linking, authorization, tenant isolation, contract management, and access revocation**. Strictly verify OIDC/SAML, never confuse **SSO with SCIM provisioning**, enforce **RBAC/ABAC** at resources, and reconcile actual sessions/tokens. Combining **Joiner–Mover–Leaver**, **service identity** governance, and **auditing** cuts orphan accounts, excess privileges, and residual access when partner relationships change.
