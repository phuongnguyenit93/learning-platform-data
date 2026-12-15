# External Identity in the IAM Identity Management Model

## 1. What Is External Identity?

An **external identity** is the identity of a subject that needs to interact with an organization's systems but **does not belong to the internal identity population managed directly through the same HR processes**. That subject may be a vendor employee, collaborator, partner, customer, user from another organization, or a workload from an external system. In many architectures, external users sign in via their own organization's **Identity Provider (IdP)** or a trusted IdP instead of receiving a new internal password.

Example: Company A opens an order management portal for logistics staff from Company B. This person is an employee managed by Company B, yet holds a guest/external identity and scoped permissions inside A's application. A needs to know **who is accessing**, **which organization authenticates them**, **who at A sponsors their access**, **what they may do**, and **when access must be revoked**.

Within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, External Identity is a vital part of **Identity Lifecycle Management**: verifying subjects, provisioning identities/accounts, linking with IdPs and SSO, provisioning via SCIM or APIs, authorizing via RBAC/ABAC, reviewing, and revoking access under the **Joiner–Mover–Leaver (JML)** model. Even when authentication sits outside, the organization owning the resources remains accountable for **access to its own resources**.

After this lesson, readers can distinguish external identities from internal accounts and service accounts, recognize federation/B2B/B2C patterns, design identity profiles and trust boundaries, select suitable provisioning methods, build JML lifecycles, and control residual access when partner or individual relationships change.

## 2. Identifying Types of External Identities

The term "external" may describe **the subject's relationship to the organization**, **where login credentials are managed**, or **trust boundaries**. These three dimensions are related but not equivalent.

| Identity Type | Example | Relationship Verification Source | Common Login Mechanism | Lifecycle Control Points |
| --- | --- | --- | --- | --- |
| **B2B guest/partner** | Carrier employee using enterprise portal | Partner directory, internal sponsor, contract | Federation with partner IdP, guest account | Sponsor, collaboration scope, expiry date, access reviews |
| **Contractor/consultant** | Consultant delivering a project | Vendor management or contracts and internal approvals | Partner IdP or organization-issued account | Project, contract, environment, end date |
| **B2C/customer identity** | Individual customer using commercial app | Customer management system, registration/identity proofing per required assurance | CIAM, social login, OIDC | Personal data ownership, account closure requests, takeover protection |
| **Federated workforce user** | Subsidiary employee signing into parent company services | Home unit HR/directory, inter-org agreements | SAML/OIDC federation | Trusted issuer, department changes, relationship termination |
| **External workload identity** | Partner service calling org APIs | Application catalog, integration contract, service owner | OAuth 2.0 client credentials, workload federation, mTLS per design | Owner, token scope, keys/certificates, integration lifecycle |

**Not every external identity uses an external IdP.** A guest account may be managed locally; a customer may sign in through the enterprise's own CIAM; an internal employee may authenticate via a federated IdP. Therefore, when designing data models, separate `identityType`, `organizationAffiliation`, `authenticationAuthority`, `sponsor`, and `accountType` rather than collapsing everything into an `isExternal` flag.

**External identity also does not mean service account.** An external identity can be **human** or **machine**. Workload identities require their own authentication paths and credential lifecycles; do not force them into assumptions that every subject has a full name, email, or line manager.

## 3. Separating Root Identity, Local Account, and Authentication Info

In federated systems, at least three objects must be distinguished:

1. **Subject at the home organization:** the person or workload managed by the originating entity. The home entity can attest employment status, account status, and authentication outcome.
2. **Recognized identity at the host/resource organization:** an internal record mapping to the external subject, storing a stable ID, partner relationship, sponsor, and access policies for host resources.
3. **Accounts/permissions at target applications:** technical representations and actual rights in portals, document repositories, CRM, APIs, or other services. Multiple app accounts may link to the same host identity.

For example, a partner employee has account `hana@partner.example` in Company B's IdP. Company A's B2B portal creates `guestIdentityId=ext-5834`, links the external IdP account, and assigns the `partner-orders-reader` group. Email is only contact/display metadata and **should not serve as the sole cross-org identity key**: emails can be renamed, change domains, be recycled, or be edited without proper authority.

| Value | Who Is Usually Accountable? | Usable as a Stable Linking Key? |
| --- | --- | --- |
| `identityId` in host system | Host organization's IAM/CIAM/IGA | Yes, internally under non-reuse rules |
| OIDC `iss` + `sub` | Token-issuing IdP | Typically the subject pair within issuer context; respect IdP subject mode |
| IdP Entity ID + persistent SAML NameID | Home organization's federation | Potentially, depending on NameID format and federation agreement |
| Email, display name, phone number | Registration source/IdP/CIAM per policy | Do not use alone for automatic account merging |
| `partnerId`, `contractId`, `sponsorId` | Host organization's partner/contract management | Used to define relationship, scope, and term; does not replace personal key |
| `applicationAccountId` | Target application | Used to reconcile app accounts against canonical identity |

**Note on OIDC:** `sub` is the subject identifier issued by the issuer; some IdPs issue different `sub` values for the same user across clients or sectors (*pairwise subject identifiers*). Never assume two `sub` values across different clients can always be correlated; establish a linking strategy based on agreements and permissible evidence.

## 4. Trust Boundaries: External Authentication, Resource-Owner Authorization

A federation model spans at least two domains of responsibility:

- **Home IdP / identity source:** authenticates users, maintains source accounts, and may supply attributes like name, verified email, or groups. Depending on contracts, the home entity may also send HR/contract change events.
- **Resource organization / host application:** decides which resources may be accessed, under what rights and assurance levels; maintains guest links, sponsors, local permissions, expiration dates, and audit logs.

```mermaid
flowchart LR
    U["Partner user"] -->|"Sign in"| H["Partner Home IdP"]
    H -->|"OIDC or SAML assertion"| F["Federation trust point at Org A"]
    S["Sponsor / contract at Org A"] -->|"Approve relationship, duration"| I["Org A IAM / IGA"]
    F -->|"Link authenticated identity"| I
    I -->|"RBAC/ABAC policies"| R["Org A Apps and APIs"]
    I -->|"SCIM / API provisioning if available"| R
    R -->|"Actual rights, account status"| Q["Reconciliation and auditing"]
    Q -->|"Discrepancies and evidence"| I
```

In this diagram, **the IdP only answers who the person is and how they authenticated within the agreed scope**. A "successfully signed in" message does not automatically grant permission to view all orders. Company A must enforce its own policy: which `partnerId` this guest belongs to, whether they may view that partner's orders, which role was approved, and whether the access window is still valid.

**SSO is single sign-on**, typically via OIDC or SAML; **federation is an identity trust relationship across domains**. Having SSO does not mean provisioning exists, and creating accounts via SCIM does not mean SSO exists. Login policies, account lifecycles, and access rights must be designed as distinct yet coordinated layers.

## 5. Designing an External Identity Profile

An external identity record should express **identity**, **provenance**, **organizational relationship**, and **lifecycle**. The sample below is hypothetical business data, **not a mandatory schema for OIDC, SCIM, or any specific product**.

```json
{
  "identityId": "ext-5834",
  "identityType": "EXTERNAL_HUMAN",
  "displayName": "Hana Nguyen",
  "partnerId": "partner-logistics-b",
  "source": {
    "kind": "FEDERATED_IDP",
    "issuer": "https://login.partner.example/tenant-b",
    "subject": "user-6e8c1"
  },
  "contact": {
    "email": "hana@partner.example",
    "emailVerified": true
  },
  "sponsorship": {
    "sponsorId": "employee-201",
    "contractId": "contract-2026-45",
    "approvedUntil": "2027-03-31T16:59:59Z"
  },
  "lifecycleStatus": "ACTIVE",
  "entitlements": ["partner-orders-reader"],
  "createdAt": "2026-11-23T08:00:00Z"
}
```

Each field group serves a specific purpose:

- `identityId`: stable internal key for tracing, linking target system accounts, and preserving history even across IdP changes.
- `source.issuer` + `source.subject`: anchor for binding to the authenticated subject from a trusted source. Verify issuer and trust conditions before consuming claims.
- `partnerId` and `contractId`: reflect the external org relationship and collaboration scope. These values must come from the host organization's authoritative source.
- `sponsorId`: internal person/unit accountable for approving requests and reviewing access. For B2C customers, a sponsor model may not fit; replace it with CIAM policies, terms of service, and corresponding account controls.
- `approvedUntil` and `lifecycleStatus`: local lifecycle constraints. An active external IdP account **does not mean** rights at the host organization remain valid.
- `entitlements`: desired/approved permissions; must be reconciled against actual permissions in target apps.

Additional fields such as `tenantId`, `userCategory`, `onboardingEvidence`, `accessReviews`, `assuranceLevel`, `lastSeenAt`, `lastReconciledAt`, `sourceVersion`, and account links may be needed, storing only strictly required attributes in compliance with personal data protection rules. Never copy partner IdP passwords into the host identity store.

## 6. Onboarding Workflow: Invite, Verify, Link, and Authorize

Consider an onboarding workflow for a B2B user invited to a partner portal:

1. **Establish need and sponsor.** Org A's sponsor specifies the access justification, partner org, applications, proposed roles, and expiry date. The system verifies the partner/contract is active.
2. **Verify subject commensurate with risk.** Confirm partner status and invitee identity; workflows may use confirmation from a partner admin, trusted domains, or supplemental identity proofing. Merely controlling an email address does not prove employment with a partner.
3. **Create external identity record.** Issue Org A's `identityId`, attach sponsor/partner, record duration, and store a pending state (`INVITED`, `PENDING_VERIFICATION`, or equivalent).
4. **Link with IdP.** Configure federation/trust or authentication via an appropriate IdP. Upon a valid login, bind the issuer's subject details to the approved record; route ambiguities to manual review.
5. **Provision account and rights.** Pre-create accounts via SCIM/API, use *just-in-time (JIT) provisioning* on first login, or run a dedicated app workflow. RBAC/ABAC policies grant the minimum rights needed for the approved purpose.
6. **Post-provisioning verification.** Verify the app account is properly linked, permissions take effect within the approved scope and duration, no excess rights were granted, and record provisioning evidence.

### Pre-Provisioning vs. JIT Provisioning

| Criterion | Pre-Provisioning via SCIM/API | JIT Provisioning at Sign-In |
| --- | --- | --- |
| Account creation time | Before the user signs in, after approval | When the user successfully signs in and meets creation criteria |
| Advantages | Enables pre-staging permissions, controlling start dates, ensuring readiness | Reduces accounts created before actual usage |
| Key considerations | Sync error handling, update/disable flows, and idempotency | Prevent out-of-policy auto-creation; avoid duplicate accounts when email changes |
| On departure | Send disable/delete per app capability, reconcile outcomes | Still must disable guest accounts/old rights; blocking new sessions alone is insufficient |

In both approaches, define **who can initiate** identities and enforce approval gates prior to use. Never let any account authenticated by a generic IdP automatically receive a default role able to view sensitive data.

## 7. Federation and Authentication: What Should Be Trusted?

A federation connection means the host organization accepts identity assertions from a configured trusted source. **Trust must be explicitly bounded**, covering issuer/IdP, receiving client/app, trusted claim types, authentication requirements, lifetimes, and certificate/key management procedures.

### When Using OpenID Connect (OIDC)

The application or authentication component must validate tokens per the appropriate flow, including valid key signatures, issuer `iss`, audience `aud`, expiration `exp`, `iat`/`nbf` checks where applicable, and anti-CSRF/replay protections (`state`, `nonce`, PKCE in appropriate contexts). Public keys and metadata must be fetched only from configured trusted sources; never select an issuer from an unchecked user-supplied string.

The abbreviated claims example below identifies an **authenticated subject**. It does not automatically confirm this person is authorized in Org A's application:

```json
{
  "iss": "https://login.partner.example/tenant-b",
  "sub": "user-6e8c1",
  "aud": "portal-b2b-client",
  "exp": 1795500000,
  "email": "hana@partner.example",
  "email_verified": true
}
```

This is an **illustrative payload only**; valid tokens must be issued, signed, transmitted, and validated per protocol. An `email_verified=true` claim is an issuer-asserted signal, **not sufficient proof to grant access to a specific partner's data**.

### When Using SAML 2.0

The receiving application must verify the assertion/response signature against trusted config, issuer, audience, recipient/destination, validity window, request correlation where applicable, and assertion replay prevention. When using NameID as the linking identifier, understand its format and stability guarantees. IdP signing certificate rotation policies must include validation steps before certificates expire.

### Authentication Assurance Levels

Org A may require MFA or a specific authentication assurance level for sensitive rights. If relying on the partner IdP's MFA, both parties must agree on which authentication signals are recognized and verify those signals in protocol context; never assume "SSO succeeded" always equals "MFA satisfied." *Step-up authentication* or risk-based access controls can be added on the host side.

## 8. Authorization: RBAC and ABAC for External Identities

Authentication answers **which subject is accessing**; authorization answers **whether that subject may perform this action on this resource right now**.

With **RBAC**, the host organization assigns business roles such as `partner-order-reader`, `partner-invoice-editor`, or `guest-support`. Each role encapsulates permissions controlled by the application owner. A role sent by a partner IdP can serve as an evaluation input, but should never map to privileged roles without explicit trust policies and approval.

With **ABAC**, decisions also evaluate subject, resource, and context attributes:

| Component | Example | Recommended Trusted Source |
| --- | --- | --- |
| Subject | `identityType=EXTERNAL_HUMAN`, `partnerId=partner-logistics-b`, `status=ACTIVE` | Org A's identity store and partner governance |
| Resource | `order.partnerId=partner-logistics-b`, `classification=BUSINESS` | Order management service and resource data |
| Action | `read_order` | Org A's application/API policies |
| Context | `contractActive=true`, `approvedUntil` unexpired, MFA satisfied | Contract source, IGA, trusted authentication system |

Pseudocode for a simple policy:

```text
allowReadOrder(user, order, now):
    return user.identityType == EXTERNAL_HUMAN
       and user.lifecycleStatus == ACTIVE
       and user.contractStatus == ACTIVE
       and user.approvedUntil > now
       and user.role includes partner-order-reader
       and user.partnerId == order.partnerId
```

The `user.partnerId == order.partnerId` condition mitigates the risk of Partner B users viewing Partner C orders. Authoritative `partnerId` values used for access decisions must come from Org A's authoritative data store or an approved source; never take them from HTTP parameters, arbitrary user-submitted claims, or unverified data.

Beyond application-level policies, APIs must enforce server-side checks on **every resource and action**. Hiding UI buttons or checking once at login is insufficient.

## 9. Joiner–Mover–Leaver Lifecycle for External Identities

JML for external identities differs from employees in where event triggers originate: relationship data usually resides with **sponsors, partner directories, contracts, or CIAM**, rather than internal HRIS alone. When a home organization also sends workforce status updates, the host should treat them as an authoritative signal within the agreed scope, while still enforcing its own policies and expiration windows.

| Phase | Trigger | Host Org IAM/IGA Actions | Completion Criteria |
| --- | --- | --- | --- |
| **Joiner** | User invited, contract signed, sponsor approved | Verify provenance, link IdP, provision account/least-privilege rights with expiry | Correct subject logs in, sees only permitted resources |
| **Mover** | Change project, role, or partner unit; change sponsor or contract scope | Re-evaluate RBAC/ABAC roles/rights, revoke old rights, approve new rights | Effective rights no longer exceed new contract and duties |
| **Leaver** | Partner ends contract, sponsor revokes, automatic expiry, IdP reports source account disabled | Block access, disable/deprovision guest account, revoke tokens/sessions/rights, review shares | No unauthorized access paths remain; evidence reconciled |

### Joiner: Do Not Turn Invitations into Permanent Rights

External access usually requires **explicit start and end timestamps**. For instance, a consultant engaged for 30 days must have an account tied to that expiration and a person accountable for renewal. If invitation dispatch and account creation occur independently, ensure invitation states cannot bypass permission approvals.

### Mover: Change Scope Rather Than Only Adding Groups

A user may move from an implementation project to operational support. The new role may require new permissions, yet old project rights must be **evaluated and revoked** when no longer justified. Check out-of-band grants too, such as document sharing links, manually granted app permissions, and technical environment accounts.

### Leaver: Multiple Termination Signals Exist

No single event covers every case. A partner removing a user from their IdP blocks future federated logins, but **does not guarantee** existing app sessions, personal access tokens, local credentials, or active invitations are revoked. Conversely, Org A must be able to revoke a guest when a contract ends, **even while that person remains employed at Company B**.

Coordinate revocation across the IdP/applications, disable provisioned accounts, expire or revoke sessions/tokens per platform capability, remove groups/permissions, and review document shares. Personal data deletion, transaction history retention, and audit logs must follow applicable retention/legal policies rather than blindly wiping all records upon revoking access.

## 10. Special Scenarios for External Identities

### User Changes Email or Identity Provider

If an email changes from `hana@partner.example` to `hana.n@partner.example`, IAM should update the contact attribute while keeping linkage via the verified subject key. If the partner migrates to another IdP, the `(issuer, subject)` pair may change completely. Binding a new IdP account to an existing `identityId` requires an approved migration workflow and matching evidence rather than auto-merging solely on matching emails.

### One Person Collaborating with Multiple Partners

An individual may appear under two contracts or represent two companies. Permissions must carry an explicit **organization/contract context**. Depending on policy, use one canonical identity with multiple relationships or separate profiles; the critical requirement is never mixing one partner's permissions into another's.

### B2C Customers Using Social Login

Social login proves the provider authenticated an account, but **does not inherently verify** legal identity, age, corporate representation authority, or ownership of a financial record. If business workflows demand higher assurance, add appropriate verification steps. Customers also need consent management, personal data request handling, and secure account recovery under CIAM policies.

### Partner Workloads Calling APIs

Machine-to-machine integrations do not perform browser SSO like humans. API access may rely on OAuth 2.0, workload federation, certificates, or other suitable mechanisms. Govern `clientId`/workload identifiers, credential sources, contract owners, token audiences/scopes, key lifecycles, and review schedules. Never use an engineer's personal email as the sole anchor for long-term integration access.

## 11. Security Controls and Auditing

Because external identities cross organizational boundaries, specific controls must be explicit in design and operations.

| Risk | Safeguard | Required Evidence / Reconciliation |
| --- | --- | --- |
| Blindly trusting any external IdP | Approved issuer/trust allowlist, strict audience and key/certificate configuration | Federation config records, issuer checks, certificate changes |
| Mis-merging accounts via email | Linking keys based on issuer + subject/stable ID, verification workflow on IdP migration | Identity mapping history and migration approvals |
| Unowned guests | Sponsor, contract, expiration date, periodic review | Reports on guests missing sponsors or past expiry |
| Cross-partner access leakage | RBAC/ABAC checking `partnerId`, least privilege, resource-level controls | Authorization decision logs, cross-scope resource checks |
| Lingering tokens/sessions after exit | Revoke/expire workflows, target account deactivation, closing alternate paths | Session/token/account reconciliation per system capability |
| SCIM/API sync failures, orphan accounts | Retry tracking, dead-letter queues, reconciling actual vs. approved rights | Unlinked accounts, failed provisioning requests, resolution latency |
| Partner staff changes unreported | Event-exchange agreements, host-side expiry checks, sponsor recertification | Recertification history, overdue guests |
| Over-collection of partner/customer PII | Attribute minimization, purpose/read controls, retention policies | Attribute catalog, access logs, data request handling |

Logs should capture `identityId`, event correlation ID, issuer, target app, timestamp, action, affected permissions, check/decision outcomes, and approver where applicable. **Never write access tokens, refresh tokens, passwords, or secret keys into logs.** Audits must distinguish **intended grant/revocation** from **confirmed actual outcome** to surface failed provisioning.

Useful metrics include percentage of external identities with valid sponsors/expiries, count of active overdue guests, revocation latency from Leaver events, orphan account count, permission drift from approvals, and failing federation or SCIM connections. Operational targets must align with organizational risk and policy.

## 12. End-to-End Example: Partner Invited, Scope Changed, Then Terminated

Suppose Company A operates a logistics system. Company B is authorized to process orders under contract `CT-45`. A Company B employee named Hana needs portal access for three months.

**Day 1 – Joiner.** A's sponsor verifies the contract, approves the `partner-orders-reader` role and access end date. IAM creates `identityId=ext-5834` and links it to B's IdP OIDC issuer/subject after valid authentication. Access is restricted to reading orders with `order.partnerId=partner-logistics-b`. Identity linking and permission grants are written to the audit log.

**Day 30 – Mover.** B reports Hana moved from lookup duties to dispatch coordination, and A's sponsor approves permission to update delivery statuses. IGA re-evaluates roles and order classifications: granting `partner-delivery-update` strictly within contract scope while removing unneeded old rights. One secondary app fails to update roles; reconciliation detects the drift and creates a remediation task.

**Day 90 – Leaver.** Contract `CT-45` expires while Hana still holds an account in B's IdP. A's system does not wait for B to lock the account: policy automatically moves the guest to a no-access state, triggers app account disable/deprovisioning, revokes permissions, and handles active sessions/tokens per product capability. Reconciliation confirms zero remaining rights on A's orders, while required transaction logs remain archived per policy.

This scenario demonstrates that **external authentication provenance** and **host organization access authorization** are two separate responsibilities. B's IdP verifies Hana signed in; A's policy decides whether Hana can view or modify A's orders, and for how long.

## 13. Decisions to Finalize When Designing External Identities

Before launching a B2B, B2C, or federation integration, IAM teams and app owners should align on:

1. Does the external identity represent a human, customer, or workload? Which legal/business entity is accountable, and what is the home organization?
2. Which system is authoritative for identity, partner/contract status, sponsor, roles, start date, and expiration date?
3. Which IdPs are trusted, over what protocols, and at what assurance levels? How are issuer changes, signing keys, certificates, and IdP outages handled?
4. Which key links external identities to internal `identityId`s? How are duplicates prevented across email changes, IdP migrations, or multi-org participation?
5. Are accounts pre-provisioned or JIT-provisioned? Do target apps support SCIM/APIs, deactivation, and group, session, or token revocation?
6. How do RBAC/ABAC prevent rights from crossing partner and resource boundaries? Who approves exceptions and for how long?
7. Where do Mover/Leaver events originate, is there an emergency revocation path, and how are residual accounts/rights checked?
8. What metrics, audit trails, personal data governance rights, and recertification cycles must be maintained?

External identity design is only complete when the organization can determine **who the external subject is**, **which source is trusted for each type of data**, **who decides local permissions**, **until when access remains valid**, and **what evidence confirms access has been revoked**. This brings external identities into the same controlled IAM lifecycle alongside IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing, curbing orphan accounts and residual access.
