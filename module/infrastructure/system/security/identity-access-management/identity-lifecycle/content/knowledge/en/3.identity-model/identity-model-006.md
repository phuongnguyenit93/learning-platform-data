# Organization Identity: Modeling Organizational Identities in IAM

## 1. What Is Organization Identity?

In **Identity and Access Management (IAM)**, *organization identity* is an identity record representing an organization or organizational unit with business significance for authentication, authorization, governance, and auditing. The represented entity may be a company, government agency, vendor, enterprise customer, partner, subsidiary, or internal business unit. How a system defines the boundaries of an "organization" depends on business requirements and the application's authorization model.

For example, a B2B SaaS platform needs to know:

- Which customer is **Acme Ltd.**, what stable organization identifier does it have, and which products is it permitted to use?
- Which users belong to Acme, who has Acme appointed as administrators, and are their permissions scoped strictly within Acme?
- Which Identity Provider (IdP) does Acme use for SSO sign-in, and is account synchronization via SCIM enabled?
- When an employee changes companies or the contract with Acme ends, how do we accurately remove only the permissions tied to that relationship?

Organization identity answers the **"which organization"** dimension of access decisions, alongside **"which person/machine,"** **"wants to do what,"** and **"on which resource."** It is a key component of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` identity lifecycle model, especially when integrating Joiner–Mover–Leaver, IdP, SSO, SCIM, RBAC/ABAC, service account governance, and residual access auditing.

> **Terminology note:** "Organization identity" is a modeling concept; there is no single industry-wide data structure that every IAM product must use. Some products call the corresponding object *organization*, *company*, *enterprise*, *customer account*, *directory*, *realm*, or *tenant*. Read each product's exact semantics rather than treating these names as absolute equivalents.

## 2. Distinguishing Organization, Person, Account, Tenant, and Domain

| Concept | Represents | Example | Common Design Mistake |
|---|---|---|---|
| **Organization identity** | Organization/unit with business relationship and governance responsibility | `org_7A31`: Acme Ltd. | Using display name or domain as the sole unique key |
| **Person identity** | An individual who may participate in multiple organizations | `person_28F`: Nguyen An | Treating each account in different orgs as a completely separate person |
| **Membership / affiliation** | Relationship of a person or machine to an organization, with status and scope | An is an Acme employee; An consults for Beta | Assigning permissions directly to the person while ignoring which org they represent |
| **Account** | Login or technical account within a system | `an@acme.example` in the IdP | Assuming one identity has only one account |
| **Tenant** | Logical boundary for data, configuration, operations, or policy in a service | SaaS workspace dedicated to Acme | Assuming every legal entity must have exactly one tenant |
| **Domain** | DNS/email domain or verified attribute | `acme.example` | Believing ownership of a domain equals legal entity status or access rights |
| **Role / entitlement** | Assigned role or specific permission | `ORG_ADMIN`, `invoice.read` | Granting platform-wide roles when access is needed in only one org |

These relationships are not necessarily 1-to-1:

- One **organization** may have many users, systems, and service accounts.
- One **person** may belong to multiple organizations, holding different roles in each.
- One **organization** may use multiple IdPs or multiple tenants; conversely, one tenant may serve multiple subsidiaries depending on design.
- Multiple organizations may share a domain, and one organization may use multiple domains.
- One **legal entity** may contain many departments; not every department requires an independent organization identity.

Accordingly, organization identification must not be inferred solely from `email.endsWith("@acme.example")`, display names, or account groups. Such attributes can serve as **signals** for verification or routing, but access decisions must rely on relationships governed by authoritative sources and explicit policies.

## 3. When Should Organization Identity Be Modeled?

An application serving a small internal team may only need users and roles. Organization identity becomes necessary when access depends on which organization a subject is acting on behalf of:

1. **Multi-tenant B2B SaaS:** each enterprise customer has its own users, admins, data, subscription tiers, and SSO policies.
2. **Enterprise conglomerate IAM:** multiple subsidiaries or business units have distinct HR sources, approval chains, and compliance requirements.
3. **Contractor/partner ecosystems:** third-party staff access host organization resources governed by contracts and sponsors.
4. **Cross-organization collaboration platforms:** one user simultaneously participates in multiple workspaces, projects, or organizations.
5. **Machine accounts and enterprise integrations:** apps, bots, or connectors belong to an organization/owner and must be revoked when the relationship ends.

Do not create a separate organization identity for every RBAC group, project name, or arbitrary tag. Establish an organization boundary only when it carries stable significance for **membership governance, resource ownership, policies, lifecycle, or auditing**. Short-lived projects typically fit better under a `project` or `group` structure within an organization.

## 4. Recommended Data Model

Practical designs typically separate **Organization**, **Subject**, **Membership**, **Account**, **Resource**, and **RoleBinding** rather than stuffing everything into a single user object. Each entity has its own lifecycle.

```mermaid
erDiagram
    ORGANIZATION ||--o{ MEMBERSHIP : "has members"
    SUBJECT ||--o{ MEMBERSHIP : "participates in"
    SUBJECT ||--o{ ACCOUNT : "uses"
    ORGANIZATION ||--o{ RESOURCE : "owns"
    ORGANIZATION ||--o{ ROLE_BINDING : "scopes"
    MEMBERSHIP ||--o{ ROLE_BINDING : "assigned"
    ACCOUNT }o--|| IDP_CONNECTION : "signs in via"
    ORGANIZATION ||--o{ IDP_CONNECTION : "configures"
    ORGANIZATION {
        string org_id PK
        string display_name
        string status
        string organization_type
    }
    SUBJECT {
        string subject_id PK
        string subject_type
        string lifecycle_status
    }
    MEMBERSHIP {
        string membership_id PK
        string org_id FK
        string subject_id FK
        string relationship_type
        string status
        datetime valid_from
        datetime valid_until
    }
    ACCOUNT {
        string account_id PK
        string subject_id FK
        string provider_subject_id
        string status
    }
    ROLE_BINDING {
        string binding_id PK
        string membership_id FK
        string org_id FK
        string role_id
    }
    RESOURCE {
        string resource_id PK
        string org_id FK
        string classification
    }
    IDP_CONNECTION {
        string connection_id PK
        string issuer
        string status
    }
```

This diagram is **one illustrative design choice**, not a mandatory SCIM or IAM schema. Specifically, the `ACCOUNT → IDP_CONNECTION` link is not always present: local accounts have no IdP, a subject may use multiple login methods, and real linkages require provider-specific identifiers. Complex systems may add `organization_hierarchy`, `tenant`, `contract`, `credential`, `approval`, `policy`, or direct permission grant tables.

### 4.1. Key Organization Fields

| Suggested Field | Meaning | Governance Principle |
|---|---|---|
| `orgId` | Immutable ID used for linking and auditing | Never reuse IDs after dissolution or account closure |
| `displayName` | Organization display name | Mutable; never use as an authorization key |
| `organizationType` | e.g., `CUSTOMER`, `PARTNER`, `INTERNAL_UNIT` | Must have clear business definitions |
| `status` | `PENDING`, `ACTIVE`, `SUSPENDED`, `OFFBOARDING`, `CLOSED` | Status must affect effective permissions per policy |
| `parentOrgId` | Parent organization if hierarchical | Do not automatically inherit all rights from parent to child |
| `owner / sponsor` | Party accountable for relationship and lifecycle | Verify authority of subjects making changes |
| `sourceSystem / sourceRef` | Authoritative source and reconciliation ID | Distinguish internal IDs from ERP/CRM/HRIS IDs |
| `verifiedDomains` | List of domains with proven control | Track verification dates and re-verify when needed |
| `lifecycleDates` | Start date, contract expiry, relationship close date | Never default to indefinite for partners/contractors |
| `policyVersion` | Applicable policy version | Supports traceability and reconciling permission changes |

Store legal, tax, business registration, or sensitive contact data only when genuinely necessary; restrict readers, usage purposes, and retention durations.

### 4.2. Separating Membership from the User

Example of one person participating in two organizations:

```json
{
  "subjectId": "person_28F",
  "memberships": [
    {
      "membershipId": "mem_001",
      "orgId": "org_acme",
      "relationshipType": "EMPLOYEE",
      "status": "ACTIVE",
      "roles": ["REPORT_VIEWER"]
    },
    {
      "membershipId": "mem_002",
      "orgId": "org_beta",
      "relationshipType": "CONTRACTOR",
      "status": "ACTIVE",
      "roles": ["PROJECT_CONTRIBUTOR"],
      "validUntil": "2027-03-31T23:59:59+07:00"
    }
  ]
}
```

This JSON illustrates the business model, **not a standard SCIM payload**. When the Beta contract expires, IAM revokes `mem_002` along with credentials/permissions tied to that relationship, while `mem_001` can remain active. Attaching all permissions directly to `subjectId` without `membershipId` makes it hard to tell which rights belong to which organization.

### 4.3. Persistent Identifiers and External Links

Internal organizations should have a stable `orgId`; external IDs should be stored as **namespace + external ID** pairs. For example, `(CRM, 7931)` and `(ERP, 7931)` are not necessarily the same organization. An organization that changes its name, domain, or CRM system keeps its internal `orgId` while source mappings are updated and audited.

IdPs and target apps also maintain their own IDs. In OpenID Connect, a user identity is typically identified within an issuer's context by the `(iss, sub)` pair; never rely on email as a guaranteed linking identifier. In SAML, subject identifiers must follow federation agreements and formats. Even when multiple organizations share one IdP, **memberships and organization scopes** must still be resolved separately.

## 5. Organization, Tenant, and Data Boundaries

A **tenant** is an isolation boundary within a software system, whereas an **organization** is a business entity with an identity and relationships. The two often appear together but are not identical:

- **One organization → one tenant:** straightforward model for B2B SaaS where each customer gets a dedicated data space.
- **One organization → multiple tenants:** a customer maintains separate test/production tenants or legal region isolation.
- **Multiple organizations → one tenant:** a corporate group has subsidiaries in one shared environment requiring policy and ownership scoping.

Tenant separation decisions must reflect security, data residency, operational, and contractual requirements. Regardless of model, `orgId` in access rights must bind to resources and be **verified server-side**.

### Example Organization-Scoped Access Check

```text
function canReadInvoice(actor, activeMembership, invoice):
    if actor.status != "ACTIVE":
        return DENY
    if activeMembership.status != "ACTIVE":
        return DENY
    if activeMembership.subjectId != actor.subjectId:
        return DENY
    if activeMembership.orgId != invoice.ownerOrgId:
        return DENY
    if "INVOICE_VIEWER" not in activeMembership.roles:
        return DENY
    return evaluateOtherPolicies(actor, invoice)
```

This pseudocode illustrates **checking membership and resource ownership**, not complete production code. Real systems must validate sessions/tokens, ABAC policies, tenant state, verified ownership, explicitly granted cross-org access, and other constraints.

**Never trust an `orgId` value from a request** as proof the user has rights in that organization. `GET /orgs/{orgId}/invoices/{id}` only expresses the context the client is asking for; the backend must verify the actor against membership, specific permissions, and the invoice's `ownerOrgId`. Skipping any of these checks risks *cross-tenant access* vulnerabilities (such as IDOR/BOLA).

## 6. Organization Administrative Rights and Delegation Model

Organizations may self-manage members, but **platform administration**, **organization administration**, and **regular membership** must be separated.

| Role | Typical Scope | Example Permissions |
|---|---|---|
| **Platform administrator** | Platform-wide per operations policy | Manage tenants, platform configuration, controlled technical support |
| **Organization owner** | A specific organization | Manage org settings, approve admins, coordinate ownership transfer |
| **Organization administrator** | A specific organization | Manage members, groups, SSO/SCIM plans within assigned scope |
| **Member / project role** | An organization or project | View/edit resources per role and attributes |
| **External auditor** | Granted audit scope | Read reports; cannot escalate own privileges or alter members |

For instance, a *role binding* needs at least `subject/membership`, `role`, `scopeOrgId`, issuance source, and expiration if applicable. The same person may be `ORG_ADMIN` at Acme while only `REPORT_VIEWER` at Beta. Software must never interpret `ORG_ADMIN` as authority over other tenants or the entire platform.

Appointing or revoking organization admins should enforce **authority checks**, logging, and, for sensitive privileges, approval or step-up authentication. When the last admin leaves an organization, a verified recovery workflow is needed to avoid administrative lockout or unauthorized takeover.

## 7. Organization Identity in IdP, SSO, and SCIM

### 7.1. Establishing Trust Relationships with an IdP

An enterprise customer may use its own IdP for employees to sign in to a SaaS app via SAML or OIDC. To tie logins to the right organization, the system must:

1. Identify and verify the organization authorized to configure the connection.
2. Configure the connection with issuer/metadata, appropriate certificates or keys, endpoints, and authentication policies.
3. Define how the connection is selected at sign-in (org slug, tenant config, verified domain discovery, or organization picker).
4. Link the IdP subject to the account/person using reliable rules and safeguards against mis-linking.
5. Verify membership, organization status, current permissions, and access conditions before issuing an application session.

**SSO authenticates users across a trust relationship**; it does not automatically confirm the user is still permitted to access every resource in the organization. Authorization, group reviews, membership termination, and session revocation must still operate.

For example, `an@acme.example` signs in successfully through Acme's IdP, yet their Acme membership has expired. The application must deny access to Acme resources or require valid restoration; never grant access merely because the IdP sent a valid assertion/token.

### 7.2. SCIM for Account and Group Management

SCIM (System for Cross-domain Identity Management) typically exposes **User** and **Group** resources to synchronize identities, statuses, and groups between a source system and target applications. Having an internal `Organization` object in SaaS **does not mean standard SCIM will create or delete that organization by default**.

In B2B setups, SaaS can map **an authorized SCIM connection** to its corresponding `orgId`. Upon receiving User/Group create, update, or disable calls, the service applies changes strictly within the organization scope that connection is authorized to manage. Handle users appearing in multiple organizations carefully to avoid accidentally deleting identities or rights belonging to another organization.

Key protections:

- Provisioning connection tokens must be org-scoped, least-privilege, rotatable, and revocable.
- `externalId` mappings must be scoped per connection namespace rather than assumed globally unique across the platform.
- Support lock/unlock and group sync aligned with actual provider capabilities.
- Group changes or `active=false` must be **reconciled against effective permissions** on the target application.
- Log sync errors, duplicate events, conflicting data, and unresolved backlogs.

## 8. RBAC, ABAC, and Organizational Relationships

With **RBAC**, each membership is assigned roles scoped to an organization or resource. With **ABAC**, policies can evaluate `subject.orgId`, contract type, membership status, resource owner, data classification, and access context.

Example condition for managing partner documents:

```text
ALLOW actor TO read partnerDocument
IF actor.membership.status == ACTIVE
   AND actor.membership.orgId == partnerDocument.ownerOrgId
   AND actor.membership.role == PARTNER_REVIEWER
   AND partnerDocument.classification != RESTRICTED
   AND actor.session.meetsRequiredAssurance == true
```

This rule is illustrative only; **sharing a domain or being a parent company** does not automatically grant read access to all child organizations' documents. If cross-organization access is required, model an **explicit delegation relationship** with bounded resources, duration, approver, and audit logs.

### Inheritance Policies in Organizational Hierarchies

```mermaid
flowchart TD
    H[Global Holding] --> A[Acme Manufacturing]
    H --> B[Acme Logistics]
    A --> X[Project Alpha]
    A --> Y[Project Beta]
```

This diagram shows business hierarchy, **not implicit permission inheritance**. If headquarters governance needs to view subsidiary reports, that access must be expressed via controlled policies; if data is restricted by legal entity, country, or contract, a parent-level role might not be authorized.

## 9. Organization Identity Lifecycle and Joiner–Mover–Leaver

The **organization** lifecycle and **member** lifecycle are related but must be managed separately. An organization may operate for years while individual employees and contractors continuously join, change roles, and leave.

### 9.1. Reference Organization Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Pending: Register / create relationship
    Pending --> Active: Verify and approve
    Active --> Active: Rename / domain / config / contract change
    Active --> Suspended: Policy-driven suspension
    Suspended --> Active: Verified restoration
    Active --> Offboarding: Terminate relationship
    Suspended --> Offboarding: Terminate relationship
    Offboarding --> Closed: Revoke, hand over, and reconcile
    Closed --> [*]
```

State names and transitions are design suggestions. `Suspended` may need to block access while preserving data pending resolution; `Closed` must comply with retention policies without automatically purging all audit evidence.

### 9.2. Joiner: Adding a Member to an Organization

1. Verify the authoritative source: the organization's HRIS, contract management team, or an authorized org admin.
2. Locate or link an existing person/subject; avoid creating duplicate records due to email changes.
3. Create the membership with `orgId`, relationship type, start/end dates, and sponsor if applicable.
4. Determine baseline permissions via RBAC/ABAC, check Separation of Duties (SoD) conflicts, and require approvals.
5. Provision accounts/rights in the IdP, applications, SCIM groups, or connectors; activate at the effective time.
6. Verify actual organization-scoped access and record reconciliation evidence.

In B2B SaaS, a newly hired Acme employee may need an **Acme membership** and SaaS permissions without creating an entirely new person record if they already have a valid global identity. Identity linking must include checks against account takeover.

### 9.3. Mover: Changing Roles or Organizations

**Mover within the same organization:** a user moves from `REPORT_VIEWER` to `BILLING_EDITOR`. IAM recomputes effective permissions, revokes unneeded old rights, checks SoD, grants new approved rights, and reconciles.

**Mover across organizations:** a user moves from Acme to Beta. If these are two independent legal entities or customers, the system must end the old membership and start the new one at their respective effective times; never blindly carry over old roles, data, or exceptions. The person identity may remain, while permissions are computed **per organizational relationship**.

**Restructuring/mergers:** two organizations merge or split into multiple units. Do not simply rewrite `orgId` across millions of records or merge tenants without settling data ownership, security boundaries, inherited permissions, contracts, and audit needs. Execute an old-to-new ID mapping plan, migrate resources per policy, and verify residual access.

### 9.4. Leaver: Leaving an Organization

When a member leaves Acme, IAM must handle **permissions stemming from the Acme membership**:

- Lock or terminate the Acme membership at the effective timestamp.
- Revoke role bindings, groups, direct grants, and application sessions associated with Acme.
- Revoke dedicated credentials or Acme-scoped tokens; check local access, API access, and privileged accounts.
- Hand over resources, admin rights, and ownership from the departing user to a designated successor.
- Reconcile target systems and remediate incomplete deprovisioning failures.

If that person also belongs to Beta, **never perform a global disable** that breaks Beta access just because they left Acme, unless policy or the source event genuinely terminates the global person/account. Conversely, if they leave the entire organization with no valid relationships remaining, IAM may need to disable the central account alongside any remaining sessions, tokens, and access channels.

### 9.5. Organization-Level Leaver: Offboarding a Partner or Customer

When discontinuing cooperation with an organization, inventory **all members, accounts, data, SSO/SCIM connections, API keys, bots, service accounts, integrations, and shared permissions** within that organization's scope. Offboarding may include locking logins, halting provisioning, revoking credentials, transferring or exporting data per contract, enforcing retention, terminating trust connections, and reconciling permissions across target systems.

Avoid deleting the organization too early and losing historical ownership or access evidence. Policies must distinguish **blocking access**, **terminating relationships**, **archiving records**, and **deleting data on schedule**.

## 10. Organization-Owned Non-Human Identities

Organization identity also governs **service accounts**, bots, API integrations, workload identities, hosts, and automated agents. These identities should track:

| Attribute | Meaning |
|---|---|
| `ownerOrgId` | Organization accountable for the application or workload |
| `responsibleTeam` / `sponsor` | Team or person authorized for approvals and handover |
| `purpose` | Technical purpose and accessed resources |
| `credentialType` | e.g., workload federation, certificate, token, application secret |
| `entitlements` | Actual rights, clearly separating environments and org scope |
| `expiration/reviewDate` | Date for revocation, renewal, or review |
| `lastUsedAt` | Signal for detecting inactive identities |

For example, an Acme invoice sync connector uses service identity `svc_acme_invoice_sync`. When the managing admin leaves, do not necessarily delete the connector immediately. Transfer ownership to an authorized custodian, review rights, **rotate secrets that might have been known**, and continue or retire the service as needed. When Acme is completely offboarded, all tokens and rights of the connector within Acme's scope must be revoked.

Architectures supporting **workload identity federation** or short-lived credentials reduce static key reliance. Still, this does not replace managing organizational ownership, trust relationships, and workload permission revocation.

## 11. Verifying Organizations and Protecting Trust Relationships

Creating an organization record via API does not mean the organization is **verified**. Verification rigor depends on purpose: verifying tenant management rights, domain ownership, signed contracts, or legal status. Distinguish:

- **Domain verification:** proves the registrant controls DNS/domain per verification protocol; does not automatically prove legal representation for all actions.
- **Business/contract verification:** verifies the organization, representative, sponsor, and signing authority through proper business workflows.
- **IdP federation trust:** verifies connection configuration, issuer, keys/certificates, connection admins, and the org scope allowed to provision users.
- **Membership approval:** verifies an individual or workload is genuinely permitted to join the organization; independent of merely having an email on the domain.

Common attacks include **domain/tenant hijacking**, **improperly claiming shared public domains**, **linking accounts via unverified emails**, **unauthorized IdP config changes**, and **assigning org roles from client-supplied claims**. Sensitive operations like changing the IdP, appointing owners, verifying domains, or enabling provisioning should require authorized actors, strong authentication, logging, and risk-triggered re-verification.

Furthermore, organizations can rename, get acquired, or lose domain ownership. Thus `verifiedDomains` requires a lifecycle and review process; never treat one past verification as permanent immutable proof.

## 12. Reconciliation, Auditing, and Detecting Residual Access

For organization identities, audit questions go beyond "who has access?" to **"who was granted what rights by which organization, in what scope, from which source, and is that access still valid?"**

A useful audit record when changing memberships or role bindings logs:

```json
{
  "eventType": "ORG_MEMBERSHIP_ROLE_REVOKED",
  "eventId": "audit_9842",
  "at": "2026-11-23T09:30:00+07:00",
  "actorId": "service_iam_orchestrator",
  "subjectId": "person_28F",
  "membershipId": "mem_002",
  "orgId": "org_beta",
  "roleId": "PROJECT_CONTRIBUTOR",
  "sourceEventId": "hr_evt_552",
  "targetSystem": "project-portal",
  "requestedAction": "REVOKE",
  "observedResult": "CONFIRMED"
}
```

This illustrates application audit data, not a standard SCIM payload. Exclude secrets, access tokens, and unnecessary personal data from logs; enforce read access controls, retention periods, and evidence integrity protections.

Control activities should include:

1. **Reconciliation:** compare authorized organizations/memberships/role bindings with actual accounts and permissions in each app. Identify orphan accounts and leftover rights after Mover/Leaver.
2. **Access review:** have authorized owners or admins review members, external users, admin roles, cross-tenant rights, and direct grants.
3. **Recertification:** periodically recertify sensitive rights, partner accounts, and service identities; record keep/revoke decisions, deciders, and timestamps.
4. **Event monitoring:** track owner changes, domain additions, IdP changes, SCIM enablement, API key creation, anomalous access, and revocation failures.
5. **Exception handling:** systems lacking connectors or experiencing revocation failures must generate tickets with an owner, SLA, and closure evidence.

### Suggested Operational Metrics

| Metric | Practical Definition | Purpose |
|---|---|---|
| Active expired memberships | Relationships past `validUntil` still permitting access | Detects lingering contractor/partner rights |
| Organization-scoped revocation time | From relationship termination until revocation confirmed at target systems | Measures latency and revocation SLA |
| Role bindings lacking owner/approval | Granted permissions untraceable to a valid source | Flags out-of-process grants |
| Unowned service identities | Bots/keys/connectors lacking an accountable admin team | Prioritizes review and ownership transfer |
| Blocked cross-tenant accesses | Denials when an actor requests an out-of-scope resource | Detects misconfigs, app bugs, or probing |
| Post-provisioning drift count | Expected rights differing from actual rights at target apps | Evaluates connector and reconciliation quality |

Blocked access counts alone do not prove an attack; evaluate context, trends, and sources before drawing conclusions.

## 13. Practical Scenario: One Person, Two Organizations

Suppose **An** is an employee at **Acme** and a fixed-term consultant for **Beta** on the same B2B platform:

| Time | Event | Desired State |
|---|---|---|
| T1 | Acme invites An to join | `person_28F` has Acme membership, `REPORT_VIEWER` role in `org_acme` |
| T2 | Beta approves consulting contract | Separate Beta membership created, `PROJECT_CONTRIBUTOR` role strictly in `org_beta` |
| T3 | An signs in via Acme SSO | App authenticates An and checks membership before showing Acme or Beta resources |
| T4 | Beta consulting contract ends | Beta membership, groups, tokens, and role bindings revoked; Acme membership remains valid |
| T5 | An leaves Acme | Remaining Acme rights revoked, related accounts/sessions disabled; check if any other valid relationships remain |

A flawed design might set `person_28F.role = "ADMIN"` platform-wide or disable the entire person at T4. A sound design binds roles to `(subject, membership, org, resource)` and distinguishes **ending a relationship with one organization** from **terminating an identity across the entire platform**.

In T3, if Beta access is permitted via an Acme login identity, **explicit account-linking and trust rules** must exist; never treat signing into Acme as proof that Beta granted access.

## 14. Edge Cases to Design For in Advance

| Scenario | Risk | Mitigation |
|---|---|---|
| Legal or brand rename | Broken links when keyed by name | Keep immutable `orgId`; update attributes and name history |
| Domain or IdP change | Existing users locked out; others mis-linked | Verify change, migrate identity links cleanly, review trust |
| Multiple subsidiaries in one tenant | Company A's permissions expose Company B's data | Bind roles by `orgId`/resource; no arbitrary inheritance |
| One person in two orgs simultaneously | Accidental global revocation when leaving one org | Separate membership IDs and independent lifecycles |
| Contractor expires after sponsor left | Residual access with no one monitoring | Backup owners, expiry dates, and automated alerts/revocation |
| Org merger or split | Data and rights moved wholesale out of scope | Map identities/resources, approve policies, reconcile post-migration |
| Last admin departs | No valid admin remains to manage tenant | Strong, verified succession/recovery workflow |
| SCIM disconnects or token expires | Old rights fail to revoke | Error detection, retries, ticketing, target-system reconciliation |
| Deleting org while data must be retained | Loss of audit evidence or retention violations | Lock access first, retain data per policy, delete only when eligible |
| Bot created by a departing employee | Unowned credentials persist | Transfer owner, rotate credentials, revoke if unneeded |

## 15. Checklist for IAM Designers

When adding organization identity to a system, verify:

1. **Semantics:** Does "organization" represent a legal entity, internal unit, customer, or governance space? Is the boundary defined consistently?
2. **Identifiers:** Are there immutable `orgId`s, authoritative sources, and external ID mappings? Do name/email/domain changes alter IDs?
3. **Relationships:** Is there a many-to-many membership model with effective dates, status, and sponsors? Can one person safely belong to multiple organizations?
4. **Permissions:** Are roles and entitlements scoped to specific organizations/resources? Are cross-tenant and hierarchy policies explicit?
5. **Integrations:** Are IdP/SSO/SCIM configs bound to the right organizations? Are issuer, domain, and admin changes controlled?
6. **Lifecycle:** Does Joiner grant exact rights, Mover drop old rights, and Leaver revoke by relationship? Does org closure handle all accounts, groups, bots, tokens, and data?
7. **Auditing:** Can you prove who granted permissions, on what basis, in which organization, and that they were genuinely revoked at target systems?

### Key Takeaway

**Organization identity defines the organizational and governance context of an access right; membership defines the subject's relationship to that organization.** Separating person, account, membership, organization, tenant, and role bindings enables the IAM model to handle multi-organization users, SSO/SCIM, RBAC/ABAC, and non-human identities accurately. In Joiner–Mover–Leaver, changes to an organizational relationship must trigger appropriately scoped permission changes with reconciliation evidence, curbing residual access without disrupting other valid relationships.
