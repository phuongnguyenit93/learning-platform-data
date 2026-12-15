# Identity Provider Migration in Identity Lifecycle Management (IAM)

> **Chapter:** IAM migration  
> **Topic:** Identity provider migration  
> **Scope:** Identity lifecycle management under the Joiner–Mover–Leaver (JML) model, IdP federation, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and residual access revocation.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the scope of an **Identity Provider (IdP) migration**, distinguishing replacing the authentication/SSO layer from changing the identity source, directory, or IAM/IGA governance system.
2. Inventory applications, protocols, policies, and subjects to migrate; identify SAML, OpenID Connect (OIDC), OAuth, MFA, session, certificate, and provisioning dependencies.
3. Design old–new account linking based on canonical identities and authoritative evidence, avoiding duplicate accounts or account takeover from mistaken email matching.
4. Migrate trusts and application configurations under control, handling differences in issuer, subject, SAML NameID, signing keys, callback URLs, and tokens.
5. Preserve JML, RBAC/ABAC entitlements, non-human accounts, and revocation capabilities when changing IdPs.
6. Prepare shadow/pilot runs, cutover, rollback, monitoring, and acceptance criteria based on **actual access state**.

**Central scenario:** An enterprise migrates from IdP-A to IdP-B while keeping most personnel and applications unchanged. Employees retain their old emails, but applications may receive a **new issuer + subject**, users must re-enroll in MFA, and several applications hold local permissions. How do you switch sign-in while still identifying the right person, maintaining correct permissions, and blocking departed personnel on time?

## 2. What is an IdP and what does IdP migration change?

An **Identity Provider** authenticates principals, enforces sign-in policies, and issues authentication assertions or tokens to applications. In enterprise identity federation, the IdP typically participates in SSO via SAML or OIDC, MFA, conditional access, federation, and session management.

| Component | Primary role | What to distinguish during migration |
|---|---|---|
| **Identity source** | Authoritative source for person status, start/end dates, department, contractors | Replacing the IdP does not automatically change the HRIS source |
| **Directory** | Stores accounts, groups, attributes; may participate in authentication | An IdP migration may keep the same directory or replace it as well |
| **IdP** | Verifies identity, MFA, sign-in policies, issues assertions/tokens | Changes issuer, trusts, login flows, sessions, MFA methods |
| **IAM/IGA** | Creates/links accounts, orchestrates JML, RBAC/ABAC, approvals, and access reviews | Access decisions must maintain continuity across both IdPs |
| **Application / SP / RP** | Trusts the IdP, identifies users, and enforces local permissions | May bind users by subject/NameID or an internal account ID |
| **Provisioning connector** | Creates/updates/deactivates accounts and groups via SCIM/APIs | Signing in via the new IdP does not mean the target account is properly linked |

Common project types:

- Replacing an IdP vendor or consolidating two tenants after a merger.
- Moving applications from standalone authentication to centralized SSO.
- Replacing a federation broker or changing the issuer or trust between the IdP and applications.
- Separating workforce and customer/partner identities into appropriate tiers.
- Replacing the directory backing the IdP while migrating MFA/conditional access policies.
- Moving from legacy protocols to application-supported OIDC/SAML with a plan to retire old dependencies.

**Important:** OAuth 2.0 is primarily an **authorization** framework; an access token is not automatically proof of authentication for building a user session. For OIDC sign-in, an application must validate the ID token and associated claims per the appropriate flow. SAML uses assertions with its own validation rules and conditions. Conflating these tokens is a serious design flaw.

### 2.1. Flow before and after replacing the IdP

~~~mermaid
flowchart LR
    HR["HRIS / contractor source"] --> IAM["IAM / IGA: JML, RBAC, ABAC"]
    IAM --> DIR["Directory / identity registry"]
    DIR --> IDPA["IdP-A: old"]
    DIR --> IDPB["IdP-B: new"]
    IDPA -. "Old trust during transition" .-> APP["SaaS / internal apps"]
    IDPB --> APP
    IAM --> PROV["SCIM / API provisioning"]
    PROV --> APP
    APP --> AUDIT["Audit / entitlement & login reconciliation"]
    IDPA --> AUDIT
    IDPB --> AUDIT
~~~

The diagram illustrates two independent flows:

- **Authentication/federation:** the IdP authenticates and issues SAML assertions or OIDC tokens so the application knows who signed in.
- **Provisioning/lifecycle:** IAM/IGA and connectors determine accounts, roles, groups, and active status in target applications.

If an application supports SSO but not automatic permission revocation, changing the login URL alone does not eliminate stale access or orphan accounts.

## 3. Invariants that must hold throughout the project

Before running tools, security, IAM, infrastructure, and application owners must agree on these conditions:

| Invariant | Acceptance evidence |
|---|---|
| **One subject, one canonical identity** | Old subject and new subject are linked to the same canonical person ID |
| **No mis-matched people** | Ambiguous matches are quarantined; no automatic merging via email/name |
| **No unapproved privilege elevation** | Post-migration roles/entitlements match policy and approved exceptions |
| **Leavers are blocked on time** | Tested across old IdP, new IdP, refresh tokens, sessions, and app accounts |
| **Movers lose invalid permissions** | Residual groups, direct grants, delegated admins, and privileges detected |
| **No loss of MFA or login risk controls** | Plans in place for MFA enrollment/verification, access conditions, and recovery |
| **No loss of investigative traceability** | Every link and change records owner, timestamp, correlation ID, and outcome |
| **Controlled pause and switchback possible** | Rollback rehearsed, confirming impact on sessions and intervening JML |

**Successful sign-in is not the sole criterion.** A user may sign in while landing in someone else's app account, retaining old permissions, or failing to be revoked upon departure.

## 4. Discovery: missing no applications or authentication paths

### 4.1. Application inventory

Each application should document:

- System owner and change approver.
- Protocol: SAML 2.0, OIDC, OAuth, WS-Federation, LDAP/RADIUS, local authentication, social federation, or custom mechanism.
- Endpoints/metadata: SAML entityID, ACS URL, Single Logout URL; OIDC issuer, discovery URL, authorization/token/JWKS endpoints, redirect URIs, logout URIs.
- User identification key: SAML NameID, OIDC `issuer + sub`, email, UPN, immutable ID, or internal user ID.
- Existing account linking method: API pre-link, immutable attribute, JIT provisioning, SCIM `externalId`, manual mapping.
- Permissions: app-local roles, group claims, SCIM groups, direct grants, admin roles, dedicated tokens/credentials.
- MFA, conditional access, device posture, session lifetime, and account recovery requirements.
- Support for dual IdP mode, metadata switching, signing key rotation, and recovery procedures.
- Criticality, maintenance windows, user access paths, and testability.

Example:

| Application | SSO and identification | Provisioning | Key risk |
|---|---|---|---|
| HR portal | SAML, persistent NameID | SCIM user/group | New NameID creates a second user |
| CRM SaaS | OIDC, issuer + sub | SCIM + direct roles | Signs in successfully but keeps old direct grants |
| Git/CI | OIDC, org/tenant claim | API/SCIM | OAuth apps and bot tokens still persist |
| VPN | SAML or RADIUS | Group/policy | Incompatible MFA, sessions, or devices |
| Legacy internal app | LDAP or local login | Periodic script | Does not use new IdP; still needs leaver control |
| PAM / Admin console | SSO + step-up auth | Privileged workflow | MFA policy and break-glass accounts |

Do not infer that **every** application goes through the old IdP. LDAP or local-login apps can continue to provide independent access paths.

### 4.2. Identity and authentication method inventory

Separate these groups: employees, contractors, B2B partner accounts, guests, users with multiple affiliations, administrators, break-glass accounts, service accounts, and workload identities.

Also verify:

1. **MFA policies:** required factors, phishing-resistant methods, missing-device scenarios, recovery, step-up, and unenrolled users.
2. **Self-service workflows:** password reset, name change, self-service groups, lost-device reporting, first-time sign-in.
3. **Connection paths:** browsers, mobile/native apps, VPN, CLI, desktop, APIs, service-to-service, offline apps.
4. **Tokens and sessions:** lifetimes, scopes, caching, logout, refresh token revocation, state sync events.
5. **External federation dependencies:** partner IdPs, social logins, cross-tenant B2B, certificate signing trusts, and domain discovery.
6. **Active resources:** group claims, role claims, registered devices, local permissions, API keys, and delegated permissions.

### 4.3. Baseline capture before modifying trusts

Establish at the baseline checkpoint:

- Counts of active users, groups, and service principals/workload identities.
- Count of IdP-linked apps and login success/failure rates by app and cohort.
- Expected vs. actual permissions, especially privileged roles and direct grants.
- Count of orphan, duplicate, and unverified mappings.
- Latency of JML, SCIM, deprovisioning, and state synchronization.
- MFA enrollment coverage, percentage of apps supporting logout/session revocation, and list of tokens/secrets to migrate.

A baseline distinguishes **pre-existing defects** from drift introduced by the migration.

## 5. Canonical identity and safe account linking

This is often the most critical part: users may keep their email, yet federation identifiers can change.

### 5.1. Keys do not share the same scope

| Identifier | Owner and scope | Migration risk |
|---|---|---|
| **Canonical person ID** | Identity registry/IAM, representing a stable real subject | Must maintain continuity and never be reused |
| **Directory object ID** | Object in a specific directory/tenant | Can change when moving tenants/directories |
| **OIDC issuer + sub** | Subject identifier pair within an issuer | If issuer/sub changes, the app may create a new account |
| **SAML NameID + issuer context** | Subject value in an assertion and trust relationship | New format or value can break linkage |
| **SCIM id** | Resource ID assigned by the service provider | Not automatically equal to the IdP object ID |
| **SCIM externalId** | Client-managed linkage key | Must verify app usage and keep stable |
| **Email/UPN** | Contact address / sign-in name | Can change, be reused, or collide across organizations |
| **Internal application user ID** | Data and permission key inside the application | Should be preserved to avoid losing history |

**OIDC `sub`** is only meaningful within an issuer's scope. Furthermore, providers may issue **public** or **pairwise** subjects depending on client/sector configuration, so the same person across two clients may not share the same `sub`. Never turn `sub` into a canonical person ID across all IdPs.

**SAML NameID** may use persistent, transient, or emailAddress formats depending on the app; a transient NameID is not a durable key for mapping users. For SAML, document the issuer, format, app requirements, and account linking method explicitly.

### 5.2. Verified, auditable mapping

Illustrative example of a person linked across IdP-A and IdP-B:

~~~yaml
canonicalPersonId: person-00672
personType: employee
lifecycleState: active
federatedIdentities:
  - idp: idp-a
    protocol: oidc
    issuer: https://login-old.example.org/
    subject: subject-old-682
  - idp: idp-b
    protocol: oidc
    issuer: https://login-new.example.org/
    subject: subject-new-912
applicationLinks:
  - app: crm
    appUserId: crm-user-421
mappingEvidence:
  reference: verified-hr-person-link
  approvedBy: identity-steward
  version: 6
~~~

This is **simulated data**, not a vendor schema or real deployment endpoints.

Matching workflow:

1. Determine the canonical person ID from the authoritative source for the subject; do not trust self-asserted emails.
2. Build an evidence-backed table of `old issuer/subject ↔ canonical ID ↔ new issuer/subject`.
3. Verify which application account corresponds to the canonical ID; use linking features supported by the application.
4. Route many-to-one, one-to-many, or unverified cases to **quarantine**, halting automatic merging/provisioning.
5. Record the approver, mapping version, effective time, modification reason, and before/after audit trail.
6. Retain old mappings per retention policy for reconciliation and rollback; do not expose this table broadly.

**Link** connects two verified accounts of the same subject. **Merge** combines profiles previously treated as two subjects, which can affect data, approval history, and permissions. Merging requires a dedicated controlled workflow.

### 5.3. Why not auto-link by email?

An old email may be reassigned to a new employee; guests from two organizations may share an address in different contexts; a contractor converting to employee has a different identity lifecycle; new domains can create collisions. If an application auto-links based on unverified email claims, users risk signing into another person's account and data.

Bad example: IdP-B emits an email claim "lan@example.org", and the application looks up an old account with the same email and auto-merges it regardless of issuer or proof. The safe approach is **pre-linking** via authoritative mappings, or using application-supported linking with ownership verification on both sides and proper approval.

## 6. OIDC and OAuth migration: trust, tokens, and sign-in

### 6.1. Values that must match

For each OIDC relying party (RP), verify:

| Component | Meaning | Check when changing IdP |
|---|---|---|
| **Issuer (iss)** | Entity issuing the ID token | Matches the trusted configured issuer exactly |
| **Subject (sub)** | Subject scoped to the issuer | Link accounts via canonical ID; do not blindly rely on email |
| **Audience (aud)** | Client/application intended to receive the token | Tokens issued for other applications must be rejected |
| **Client ID/secret** | Client identifier, secret, or credential | Create/provision securely and rotate |
| **Redirect URI** | Registered callback destination | Matches approved URIs exactly |
| **JWKS/signing keys** | Keys for verifying token signatures | Cache/rotate and validate signatures accurately |
| **Nonce, state, PKCE** | Request/response binding, replay/CSRF/interception protection | Test the corresponding flow; use PKCE where appropriate |
| **Scopes/claims** | Requested info and permissions | Request and consume only necessary claims |
| **Logout/session** | Ending sessions at RP/IdP | Prove sessions and refresh tokens are handled per product capability |

Most RPs can use metadata discovery to fetch endpoints and JWKS. Even so, **never** trust an arbitrary issuer or JWKS URL merely because it arrived in an unverified token. The application must verify issuer, audience, signature, expiration, nonce (where applicable), protocol conditions, and trust policies.

**ID tokens** are for OIDC authentication. **Access tokens** are for calling resource servers within granted scopes. Applications must never treat an access token issued for another API as an ID token or skip signature and audience validation.

### 6.2. Rotating a signing key is not changing issuer/subject

There are at least three independent change types:

- **Key rotation:** keeps issuer and subject unchanged, replacing only the certificate/signing key; requires configuring acceptance of valid keys during the rotation window.
- **Changing issuer/client:** alters trust and audience, potentially requiring app reconfiguration or new client registration.
- **Changing subject:** changes the user key; requires mapping and account linking even when email stays the same.

Testing each change type independently makes root-cause analysis much easier than changing everything at once.

### 6.3. Native/mobile apps and CLIs

Browser apps, mobile apps, and CLIs may use different OAuth flows. Verify whether native apps use authorization code + PKCE, registered redirect URIs, deep links/loopback, and session refresh. An old client that works only with deprecated grants may require an app upgrade before changing IdPs. Do not weaken token validation to mask compatibility errors.

## 7. SAML migration: federation metadata and account binding

For each Service Provider (SP), verify:

- **IdP entityID / issuer:** Does the SP trust the exact new IdP?
- **SAML SSO URL, SLO URL:** Sign-in/sign-out endpoints and supported bindings.
- **X.509 certificate:** Certificate used for signature verification and transition plan; distinguish signing certificates from TLS endpoint certs.
- **SP entityID / audience:** Assertions must target the exact SP.
- **Assertion Consumer Service (ACS):** Recipient/Destination and assertion receiving URLs must be valid.
- **NameID format/value:** Which key does the app use to bind users?
- **Attribute statements/group claims:** Correct schema, claim size limits, and role policies.
- **Response/Assertion signature, Conditions:** `InResponseTo` (for SP-initiated flows), time validity, audience restriction, and replay protection.
- **AuthnContext / session handling:** How the SP requests authentication assurance levels and handles logout.

Fields such as email or groups may be used for display or authorization, but are not automatically durable identifiers. Before cutover, verify whether the SP supports **dual trust**, replacing configuration via new metadata, or only a single IdP at a time. Single-trust scenarios require tighter cutover windows and clearer rollback plans.

### Failure example

The old SP stores users under NameID "A-219". IdP-B emits NameID "B-410" for the same person. The SP creates a brand-new empty profile, while the old profile retains the data and permissions. Turning on SSO without pre-linking masks the bug: the user can sign in, yet loses their data or an admin re-grants wrong permissions.

The solution is to verify SP capabilities: immutable app IDs, linking APIs, controlled custom attributes, vendor-assisted migration, or approved profile migration steps. Do not manually alter IDs in an application database unless supported by the vendor.

## 8. Authentication policies, MFA, and account recovery

### 8.1. MFA does not automatically transfer with accounts

Each IdP stores authenticator enrollments, passkeys/FIDO2, recovery methods, device trust, and risk policies differently. Do not assume you can copy password hashes, private keys, or MFA states to another IdP. In many scenarios, users must re-enroll MFA or passkeys through vendor-supported workflows.

Design must cover:

1. MFA policies by role, risk, application, device, and location.
2. **Proofing/recovery** procedures for users who cannot access old devices or are not yet enrolled.
3. Phishing-resistant methods for administrators and sensitive systems where supported.
4. Step-up authentication for risky actions and session management.
5. Helpdesk reset limits: verify identity via an authoritative channel, audit logs, and apply temporary access restrictions.
6. Controlled, independent break-glass accounts when federation fails, with monitoring and drills.

Do not broadly disable MFA just to hit high login rates on cutover day; any exception must be narrowly scoped, approved, time-bound, and logged.

### 8.2. Sessions, tokens, and logout

Switching IdPs **does not necessarily terminate all existing sessions** at SPs or resource servers. Application cookies, access tokens, refresh tokens, API keys, and third-party sessions have independent lifecycles.

When a user becomes a leaver or a security incident occurs, maintain a per-target plan:

- Disable the account at active sign-in sources.
- Revoke refresh tokens/sessions via mechanisms supported by the IdP and apps.
- Revoke or invalidate related API tokens, personal access tokens, and local credentials.
- Shorten session lifetimes or force reauthentication on sensitive apps according to risk and system capability.
- Use reconciliation and target logs to verify actual termination, since "sending a revoke call" does not prove access was lost.

Some self-contained issued tokens may remain valid until expiration if the resource server lacks an appropriate revocation mechanism; revocation SLAs must reflect this constraint.

## 9. Preserving Joiner–Mover–Leaver when changing IdPs

The authoritative identity source confirms JML; the IdP enforces part of the authentication policy. IAM/IGA systems and applications remain responsible for accounts and permissions.

| Event | Expected state | Cross-IdP checks |
|---|---|---|
| **Joiner** | Verify subject, create/link account, activate on start date, grant least privilege | No duplicate user/app accounts; MFA can be enrolled securely |
| **Mover** | Update department/manager/role; grant new and revoke old permissions; SoD | New groups/claims accurate; old direct grants and delegated roles reviewed |
| **Leaver** | Block sign-in, revoke sessions/tokens, app accounts, and permissions | No sign-in via IdP-A after moving to IdP-B; revoked within SLA |
| **Rejoiner** | Re-verify identity, decide link vs. recreate per policy | No automatic restoration of unjustified old permissions |
| **Contractor/guest expiry** | Driven by authoritative contractor/partner source | Do not rely solely on the employee HRIS |

### 9.1. Joiner and JIT provisioning

Some applications auto-create users on first SSO login (**just-in-time provisioning**). During an IdP migration, this mechanism can create a second profile if the subject/NameID changes.

Verify that existing users are pre-linked before allowing JIT to run; or temporarily block auto-creation when mappings are uncertain. Never allow auto-creation based on unverified email claims.

### 9.2. Mover and claim-based permissions

If an application maps roles from SAML group claims or OIDC claims, changing group names or claim formats can retain wrong old permissions or drop needed access. Standardize **role semantics** per IAM/IGA policy, designate writers, and approve mapping changes. Verify users in nested groups as well as direct grants.

### 9.3. Leaver and residual access

A leaver might still use:

- Previously issued SSO sessions;
- Local logins within applications;
- API tokens, SSH keys, personal access tokens;
- Un-deprovisioned accounts at SPs;
- IdP-A still accepted by an SP during coexistence;
- Guest accounts or delegated permissions in another tenant.

Therefore, **disabling the user in IdP-B is not enough**. Cross-test against IdP-A and secondary access paths during the transition window; retire old trusts only when all dependencies are resolved.

Never treat a user "disappearing from a batch sync" as confirmed leaver status. Rely on trustworthy source data, guardrails for bulk disables, and verification of anomalous changes.

## 10. Provisioning, SCIM, and application account state

### 10.1. Separating SSO from account lifecycle

An application may authenticate via IdP-B while its SP account was created by an old SCIM client or managed manually. Determine:

- Who owns SCIM user/group management?
- Is the SP's **SCIM id** preserved?
- Is **externalId** used consistently across both sides?
- Which local permissions and app APIs bypass SCIM?
- How are deactivation, soft delete, restore, and deleted/locked users handled?
- Can retries, rate limits, and event ordering create duplicate accounts or resurrect permissions?

### 10.2. Safe implementation rules

1. Read and reconcile existing SP accounts before switching the SCIM writer.
2. Maintain the mapping `canonical ID ↔ SCIM id ↔ IdP-A/IdP-B`.
3. Designate one authoritative writer for attributes and entitlements per phase.
4. Dry-run on a small group; verify create/update/disable/group management results.
5. Idempotency: resending an event with the same ID must not create duplicate users or grants.
6. Source **unavailable** status must be distinct from source **confirmed leaver**.
7. Reconcile direct grants and local roles outside SCIM, with assigned owners.
8. After cutover, revoke credentials/permissions of the old SCIM client per plan.

**Example:** After switching IdPs, the CRM app still holds old accounts tied to internal CRM user IDs. The new SCIM connector must **link to those accounts**, rather than creating new ones by email and leaving old ones orphaned. Verify direct roles remain valid before and after linking.

## 11. RBAC, ABAC, conditional access, and SoD

**RBAC** determines permissions by role; **ABAC** uses attributes like department, employmentType, location, or resource attributes. The IdP also applies conditional access to determine whether sign-in is allowed under specific conditions.

These layers do not completely replace one another:

| Control | Typically enforced at | Migration scenario |
|---|---|---|
| Organizational roles/groups | IAM/IGA, directory, applications | A new group name does not guarantee equivalent permissions |
| ABAC policies | Policy engine, apps, IdP, or gateways | Inconsistent claims/attributes lead to wrong decisions |
| MFA/conditional access | IdP | Rules for devices, risk, and admins may differ across products |
| SoD | IGA or access request workflows | Employees must not hold conflicting permissions simultaneously |
| App-local/admin roles | Applications/PAM | After SSO switches, old direct grants or service tokens may remain |

Example: "approve payment" permission is granted via role `FIN_APPROVER` in the app. IdP-A emits group claim `"Finance/Approver"`, while IdP-B emits `"FIN_APPR"`. Changing the group claim without updating the app role mapping can cause authorized users to lose access; keeping a temporary default admin role creates over-privilege risk. The solution is approved role mapping and testing against actual entitlements.

Transition exceptions need an owner, justification, expiration date, scope, and approver. Never let temporary permissions linger indefinitely after go-live.

## 12. Non-human accounts and third-party identities

### 12.1. Service accounts, workload identities, and automation

Not every identity goes through interactive employee SSO. Many workloads use OAuth client credentials, service principals, certificates, federated workload identities, secrets, managed identities, or API keys.

For each service integration:

- List client ID, issuer, audience, scopes/roles, endpoints, and trusted resources.
- Identify the accountable owner and relationship to employees (if any).
- Create new IdP-side credentials/trusts via official mechanisms; store secrets in a vault and restrict permissions.
- Verify workload permissions at the resource server and retain activity trails.
- Schedule rotation/revocation of old credentials, certificates, and tokens after target verification.
- Test owner departure scenarios: transfer ownership without breaking jobs or leaving ownerless service accounts.

Never treat a workload's OAuth access token as "user SSO." A server-to-server application needs its own plan for migrating trust, client authentication, and permissions.

### 12.2. Partners, guests, and B2B federation

Guest/partner identities may authenticate at an external **home IdP** while permissions are enforced inside your enterprise app tenant. Migration requires knowing who is authoritative for guest lifecycle, cross-tenant trusts, email/domain verification, and access expirations. Ensure partners are not merged into internal users due to matching emails, and external access continues to be reviewed/expired on time.

## 13. IdP migration strategies

| Strategy | Implementation approach | Best fit | Risks to manage |
|---|---|---|---|
| **Phased per application** | Switch one app at a time to IdP-B, keeping others on IdP-A | Many apps with different owners | Users encounter two login methods; must control JML across both |
| **Phased per cohort** | Migrate by org unit or user group | Apps supporting cohort-based routing/linking | Misrouted users; shared groups/apps across cohorts |
| **Dual federation** | App supports two trusts concurrently for a limited time | SP/RP explicitly supports and is tested for it | Two accounts/subjects coexist; leaver could use old trust |
| **Federation bridge/broker** | A broker maintains a stable interface for apps while swapping upstream IdP | Reduces changes to hard-to-upgrade apps | Adds broker dependency; still must test claims/subjects and policies |
| **Big-bang cutover** | Switch all trusts in one window | Small systems, low dependencies, thorough rehearsal | Widespread SSO outage, complex rollback |
| **Application rebuild/link** | Create new trust/client and link existing accounts | Forced tenant/issuer change | Bad mappings and inability to retain app user IDs |

No strategy is optimal for all systems. Choose based on multi-IdP app support, subject stability, dependency depth, user volume, SLAs, rollback support, and outage tolerance.

Prioritize **shadow evaluation** of mappings/claims/policies and a **representative pilot** before large-scale production cutover. Shadowing compares expected outcomes and should not become an uncontrolled second writer.

## 14. Phased implementation process

### Phase A — Discover and design

1. Confirm scope across IdPs, directories, HR sources, applications, tenants, guests, admins, and workload identities.
2. Collect trust/protocol contracts, callback lists, claims, certificates, token lifetimes, and group/role mappings.
3. Capture baselines for sign-ins, JML, actual entitlements, orphans/duplicates, MFA enrollment, and recovery info.
4. Design canonical identity mapping, ambiguous account handling workflows, retention/audit, and mapping table access controls.
5. Identify go/no-go approvers, rollback triggers, maintenance windows, and user communication channels.

### Phase B — Build the target environment

1. Configure IdP-B, domains, federation, logging, MFA, policies, break-glass, and least-privilege admin roles.
2. Create client/SP integrations in a test environment; configure valid issuer, audience, redirect URI, ACS, signing keys, and certificates.
3. Migrate sign-in policies, groups/roles/claims; document product capability differences.
4. Link verified accounts; handle JIT/SCIM and block ambiguous auto-merges.
5. Prepare user MFA/recovery enrollment plans and migrate workload credentials.
6. Establish monitoring, tracing, alerts, guardrails, and support channels.

### Phase C — Shadow, dry-run, and pilot

- Compare claim/role/mapping outputs between IdP-A and IdP-B across the same subject set.
- Test at least these cohorts: standard users, admins, renamed users, future joiners, movers, leavers, contractors, guests, users without MFA devices, mobile/VPN users, and service account owners.
- Verify **successful sign-in**, **sign-in denied for the right reason**, and **permission revocation**.
- Test error flows: wrong issuer/audience tokens, expired tokens, invalid signatures, duplicate requests, SAML replay, unlinked subjects, SCIM errors, signer/certificate rotation.
- Log and resolve exceptions before expanding.

### Phase D — Cutover by cohort/application

1. Announce the window; verify config backups, mapping snapshots, emergency accounts, and on-call staff.
2. Lock/migrate writers per plan; confirm HR/JML remains the state-controlling source.
3. Switch metadata/trusts, routing, DNS, or endpoint configs **per application**, verifying signatures and handshakes.
4. Run live tests: login/logout/MFA, account linking, policies, roles, JML, app permissions, devices, and APIs.
5. Replay delta events with idempotency and effective-time ordering; never let old events reopen leaver accounts.
6. Monitor logins, provisioning, permissions, and incidents; decide whether to expand cohorts or pause.

### Phase E — Stabilize and retire

- Reconcile desired/actual access and resolve orphans, duplicates, direct grants, or residual tokens.
- Verify all in-scope apps have removed IdP-A trusts/credentials as appropriate.
- Revoke unneeded IdP-A SCIM connectors, secrets, certificates, OAuth clients, and admin permissions.
- Retain audit evidence and mappings per retention policy.
- Decommission IdP-A only when app owners confirm zero remaining dependencies and the rollback window is closed.

## 15. Designing account linking and JML event processing

A safe flow must verify **source, mapping, version, and current policy** before generating permissions:

~~~text
onIdentityEvent(event):
    requireTrustedAuthoritativeSource(event)
    if alreadyProcessed(event.eventId):
        return NO_OP

    person = resolveCanonicalPersonWithVerifiedEvidence(event)
    if person is ambiguous:
        quarantine(event)
        notifyIdentitySteward()
        return NEED_REVIEW

    if event.version < latestAcceptedVersion(person):
        return STALE_EVENT

    newSubject = resolveVerifiedIdpBSubject(person)
    oldSubject = lookupIdpASubject(person)
    appAccounts = lookupVerifiedAppLinks(person)

    desired = calculateCurrentJmlAndAccessPolicy(
        person, event.effectiveTime, approvedExceptions
    )

    if looksLikeUnexpectedMassDisableOrGrant(desired):
        holdForApproval(event)
        return HOLD

    updateOnlyAuthorizedIdpAndProvisioningWriters(
        person, newSubject, appAccounts, desired
    )
    reconcileSessionsTokensAndAppEntitlements(person, desired)
    audit(event.eventId, oldSubject, newSubject, desired)
~~~

This is **pseudocode**, not a production implementation. Real systems need race-condition protection, event authentication, appropriate transactions/outboxes or queues, partial-failure handling, retry/backoff, versioning, and permission scoping on connector service accounts.

**Do not rely on event arrival order.** For instance, an early mover event arriving late must never overwrite an already effective leaver. For retroactively corrected HR events, enforce the latest expected state according to business rules and audit requirements.

## 16. Cutover, sessions, and rollback plan

### 16.1. Proceed conditions (go/no-go)

Must meet pre-measured conditions:

- Sufficient mapping coverage within scope, with no ambiguous links auto-provisioning access.
- Critical applications tested for SAML/OIDC, MFA, SCIM, JML, app-local roles, and actual access.
- Key users have MFA/recovery plans; admins and break-glass accounts rehearsed.
- Differences in issuer/subject, sessions/tokens, and signing keys resolved or covered by approved mitigations.
- Dashboards, on-call, rollback thresholds, internal comms, test evidence, and owner approvals in place.
- Tested trust/config restoration and handling of intervening JML events.

### 16.2. Incidents that trigger a pause

Pause triggers may be set when:

- Account linking maps to the wrong person or duplicates receive permissions.
- SSO failures spike abnormally on critical applications.
- MFA policy is inadvertently weakened or admins are locked out without an emergency path.
- Departed users can still sign in via IdP-A or IdP-B.
- Access drift, direct grants, or privileged roles surge abnormally.
- Connectors mass-create/delete due to incomplete source data or bad SCIM mappings.

Specific thresholds depend on baseline and organizational risk; do not treat illustrative figures as fixed standards.

### 16.3. Conditional rollback

Reverting application trust configs back to IdP-A is **not enough** if new accounts/roles/sessions were created or JML events occurred post-cutover.

1. Pause relevant writers; preserve logs, snapshots, mapping versions, and event backlogs.
2. Identify joiners/movers/leavers, account links, and entitlements generated since the switchover point.
3. Re-select the authoritative IdP/trust and provisioning writer; determine appropriate session/MFA recovery methods.
4. Apply **current HR state and entitlements** on replay; never restore a leaver's access just because an old snapshot showed them active.
5. Test login via restored trust, revocation/logout, app permissions, groups, local accounts, and workload tokens.
6. Record the incident, root cause, remediation, and decision on whether to retry cutover.

Some changes such as credential revocation, signing key changes, app account deletions, or tenant profile moves may not be fully reversible. Document limits in the runbook and prefer reversible operations during the pilot.

## 17. Auditing, reconciliation, and operational metrics

### 17.1. Cross-system audit trail

Each significant event should trace:

| Audit data | Purpose |
|---|---|
| Correlation ID / event ID | Connects HR source → IAM → IdP → SP/SCIM |
| Canonical person ID | Ties action to the exact subject |
| Old issuer/subject and new issuer/subject | Explains federated identifier transition |
| Application account ID / entitlement | Reconciles exact account and actual permissions |
| Rule/policy version, before/after | Identifies logic and impact |
| Actor/approver and ticket/exception | Traces accountability and reason for change |
| Timestamp, target, outcome/retry | Investigates latency, errors, or ordering issues |

Never log raw access tokens, refresh tokens, private keys, passwords, or unnecessary sensitive HR data. Identity linkage tables need access controls, encryption, retention, and access auditing.

### 17.2. Desired state and actual state

**Desired state:** which subjects should be active and which roles are valid per HR/contractor sources, IAM/IGA policies, and approved exceptions.  
**Actual state:** who can sign in at each IdP, which tokens/sessions remain valid, and which accounts/roles actually exist at SPs and resource servers.

Reconciliation must highlight:

- Migrated users whose SP still trusts IdP-A and allows sign-in.
- IdP-B having a new user while the old app account remains unlinked, causing duplicates.
- Group claims changed, yet app-local roles were not revoked.
- SCIM disable succeeded, yet sessions/API keys remain valid.
- Service accounts or guests lacking an owner or expiry.
- Another IdP or directory remaining an untested access path.

### 17.3. KPIs

| Metric | Interpretation |
|---|---|
| **Verified mapping coverage** | In-scope users with verified mappings / total users |
| **Account duplicate rate** | Identities with unintended multiple accounts / total identities |
| **SSO success/failure rate** | By application, cohort, protocol, browser/device, and error type |
| **MFA enrollment/recovery success** | Completion of authentication factors and self-recovery |
| **Provisioning success/latency** | Rate and latency of user/group create/update/disable |
| **Leaver revocation latency** | From effective time until in-scope access paths are revoked |
| **Entitlement drift** | Actual permissions differing from approved permissions |
| **Orphan account / credential count** | Accounts and credentials lacking a valid owner |
| **Session/token revocation coverage** | Systems supporting and verified for revocation |
| **Unresolved exceptions** | Number of mappings, apps, or entitlements awaiting owner resolution |

A single KPI alone never tells the whole story of success. A 99% SSO rate can still hide a critical app granting access to the wrong person.

## 18. Case study: migrating IdP-A to IdP-B for 1,200 employees

Suppose an enterprise has **1,200 employees**, **90 contractors**, and **40 applications**. IdP-A provides SSO, the HRIS is the source of HR status, IAM/IGA drives JML, and most applications provision via SCIM/APIs.

### Step 1 — Discovery

The team identifies 24 apps using SAML, 12 using OIDC, and 4 legacy apps using LDAP or local login. Two SAML apps link users by persistent NameID, three OIDC apps use `issuer + sub`, and many apps hold direct grants. Several admins use CLI tokens and specialized MFA methods.

The team does not treat the four non-SSO apps as "done" after swapping IdPs: they must continue receiving leaver coordination via separate channels.

### Step 2 — Identity linking

Canonical person IDs are preserved from the identity registry. The mapping table verifies old issuer/subjects and new issuer/subjects. Illustrative breakdown:

- 1,185 employees have automated mappings from verified sources.
- 12 profiles require review due to name changes or inconsistent source data.
- 3 ambiguous profiles are quarantined, not yet linked or allowed auto-creation.

These figures are for the scenario exercise only; they are not real-world benchmarks or targets. Once verified by owners, application accounts are pre-linked per each SP's capability.

### Step 3 — Testing JML and protocols

- **Joiner:** New hires with future start dates have accounts staged but enabled only per policy; MFA enrollment uses a verified secure flow.
- **Mover:** An employee transfers from Accounting to Procurement; new roles are granted upon approval; old Accounting roles and direct grants are reconciled and revoked.
- **Leaver:** An expired contractor is blocked on IdP-B, IdP-A (while still live in coexistence), and related apps/APIs; tokens/sessions are handled per each system's SLA.
- **SSO:** One OIDC app that used `sub` as its user key exhibits duplicates during the pilot. The team pre-links to internal app user IDs before scaling out.
- **MFA:** Some users cannot access their old devices, requiring a security-approved recovery flow.
- **Automation:** A CRM integration bot migrates clients/trusts and rotates credentials, confirming the job runs under least privilege.

### Step 4 — Cutover and acceptance

Each cohort transitions only when sign-in, mapping, entitlements, JML, and audits meet criteria. Post-cutover, the team runs reconciliation for access drift, assigns owners to exceptions, retires IdP-A trusts/connectors per plan, and retains investigative data.

**Lesson learned:** IdP migration means replacing a trust relationship across many applications. Success means preserving **the right subject, the right authentication policy, the right permissions, and the right lifecycle**, not merely swapping a login page.

## 19. Acceptance test suite

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | User keeps email, changes OIDC issuer/sub | Lands in right internal app account; no duplicate created |
| T02 | Two identities share email or email is reused | Does not auto-merge; quarantined for verification |
| T03 | SAML NameID/issuer changes | SP links account accurately without losing history/permissions |
| T04 | OIDC token has wrong issuer/audience or signature | RP rejects |
| T05 | Valid OIDC auth flow with state/nonce/PKCE enforced | Sign-in succeeds, preventing replay/code injection |
| T06 | Expired SAML assertion, wrong recipient/audience, or replay | SP rejects and audits |
| T07 | Certificate/JWKS rotation | Apps continue with valid trust; old keys retired on schedule |
| T08 | User not yet enrolled in MFA on IdP-B | Secure enrollment/recovery exists; no policy-violating bypass |
| T09 | Admin encounters IdP/federation outage | Break-glass works and is monitored |
| T10 | Joiner has a future effective date | Account/SSO/permissions activate at exact time |
| T11 | Mover changes department and group claim | Right new role granted, old permissions revoked, SoD compliant |
| T12 | Leaver during coexistence | Cannot sign in via IdP-A/B; permissions/tokens revoked within SLA |
| T13 | SP has direct grants, local logins, and API keys | Reconciliation detects and resolves residual access |
| T14 | Duplicate/out-of-order SCIM events | No duplicates created or users resurrected |
| T15 | HRIS emits an empty batch due to error | No bulk deprovisioning; alert and verification triggered |
| T16 | Guest/contractor expires | Access expires per authoritative source, not mixed with internal staff |
| T17 | Workload identity switches client/issuer | Token receives right audience/permissions; old credentials handled |
| T18 | Rollback after recent JML events | Current state applied; leavers are not reopened |
| T19 | Devices/mobile/VPN post-cutover | Login/logout/MFA flows work per policy and app support |
| T20 | App lacks dual-trust support | Migrated per runbook; recovery rehearsed and limits documented |

**Acceptance tip:** record results by application, cohort, environment, timestamp, tester, expected/actual results, log ID, owner, and open exceptions. Do not mark "PASS" based on a single test account.

## 20. Pre- and post-go-live handover checklist

### Pre-cutover

- [ ] Complete inventory of apps/trusts, identity sources, linked accounts, groups/roles, and owners.
- [ ] Mappings `canonical ID ↔ old/new subject/NameID` verified; ambiguous cases quarantined.
- [ ] OIDC issuer/audience/redirect/JWKS and SAML entityID/ACS/certificate/NameID tested.
- [ ] Plans in place for MFA, sign-in policies, recovery, admin break-glass, and devices.
- [ ] IAM/IGA, JML, SCIM/API writers, role/group claims, and direct grants reconciled.
- [ ] Service accounts, workload tokens, guest federation, and legacy apps have assigned owners.
- [ ] Trust/mapping snapshots, audits, dashboards, no-go thresholds, and rollback rehearsals ready.
- [ ] Sign-off from business, security, IAM, and critical application owners.

### Post-cutover

- [ ] Both valid sign-ins and unauthorized denials tested across critical applications.
- [ ] Actual accounts, entitlements, and sessions reconciled against desired state.
- [ ] Joiners, Movers, Leavers, and contractors verified across systems.
- [ ] Duplicates, orphans, direct grants, old tokens, and exceptions have owners and deadlines.
- [ ] IdP-A shutdown conditions verified; old trusts/secrets/credentials revoked on schedule.
- [ ] Mappings and audit trails protected and retained per policy; lessons learned documented.

## 21. Common mistakes

**Changing only the login URL:** ignores issuer, subject, and account linking; apps create new users or lose data. Verify the recognition key at every SP/RP.

**Trusting email as the sole identifier:** introduces account takeover risk when emails change or are reused. Use verified mappings and supported linking mechanisms.

**Enabling JIT provisioning before pre-linking:** one person ends up with two app accounts and wrong permissions. Quarantine unmatched cases and restrict auto-creation.

**Migrating MFA by disabling enforcement:** creates a weak-access window. Use protected enrollment/recovery and narrowly approved short-term exceptions if truly needed.

**Deleting IdP-A before checking access paths:** legacy apps, service principals, sessions/tokens, or partner trusts may be missed. Inventory and retire based on verified real-world conditions.

**Treating IdP disable as sufficient for leavers:** sessions, tokens, and app-local accounts may persist. Verify revocation and reconciliation at targets.

**Letting two SCIM writers edit the same account:** causes state flapping and continuous granting/revoking. Define authority and event ordering.

**Blindly rolling back to an old snapshot:** accidentally re-grants validly revoked access. Recover based on current JML state and test all access paths.

## 22. Self-check questions

1. If you change the IdP without changing the HRIS, which source remains authoritative for confirming a leaver?
2. Why is `issuer + sub` more important than email when linking OIDC accounts? When does `sub` also depend on the client?
3. How can a SAML NameID change cause an application to recognize a different user?
4. Why is rotating a signing key not necessarily an account migration, whereas changing issuer/subject usually requires mapping?
5. An application allows SSO sign-in successfully yet still holds an old direct admin role: what must be done?
6. If IdP-A is still accepted by an application during coexistence, what must be tested when an employee departs?
7. Why can you not copy MFA or passkey state to a new IdP by default?
8. If rolling back after a mover and a leaver event, how do you prevent replaying old permissions?
9. How does securing service accounts and OAuth workloads differ from interactive users?
10. Which combination of KPIs together proves the migration succeeded?

**Answer hints:** separate identity sources from IdPs; specify the scope of each key; check actual entitlements alongside authentication; rely on verified mappings, current JML policy, audits, and tested recovery.

## 23. Glossary and reference materials

| Term | Explanation |
|---|---|
| **IdP / SP / RP** | Identity Provider / SAML Service Provider / OIDC Relying Party |
| **SAML** | Identity federation protocol using XML assertions |
| **OIDC** | Identity authentication layer built on OAuth 2.0 |
| **OAuth 2.0** | Resource access authorization framework |
| **Issuer / subject / audience** | Token issuer / subject / intended recipient |
| **JWKS** | JSON Web Key Set used for signature verification |
| **NameID** | Subject identifier value in SAML |
| **ACS / redirect URI** | SAML assertion receiving endpoint / OIDC callback |
| **MFA / FIDO2 / passkey** | Multi-factor authentication / public-key authentication methods |
| **SCIM / JIT** | Provisioning protocol / creating users on first sign-in |
| **JML** | Joiner–Mover–Leaver: joining, transferring, and leaving an organization |
| **RBAC / ABAC / SoD** | Role-Based / Attribute-Based Access Control / Separation of Duties |
| **Coexistence / cutover / rollback** | Parallel operation / official switchover / controlled recovery |

Foundational documentation to consult during implementation:

- **OpenID Connect Core 1.0**, Discovery, and documents covering issuer, subject, ID tokens, signing keys, and client registration.
- **OAuth 2.0 Authorization Framework (RFC 6749)**, **PKCE (RFC 7636)**, and current OAuth security best practices.
- **OASIS SAML 2.0 Core, Bindings, and Metadata**.
- **SCIM Core Schema (RFC 7643)** and **SCIM Protocol (RFC 7644)**.
- **NIST SP 800-63** and official IdP/SP vendor documentation on assurance, MFA, recovery, account linking, federation, SCIM, and session/token revocation.
- Operational docs for each in-use application: dual trust support, pre-linking, subject migration, JIT behavior, signing certificate rotation, and backup/restore.

**Final checkpoint:** After changing IdPs, every person must still be recognized as the same verified subject; authentication policies must be enforced; only valid permissions must remain; Joiner–Mover–Leaver events must continue operating; and every change must have evidence for reconciliation, investigation, and recovery.
