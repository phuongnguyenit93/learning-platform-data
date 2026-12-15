# Federation Mapping in IAM: Mapping Identities, Attributes, and Permissions Across Trust Domains

> **Chapter:** Federation  
> **Lesson:** Federation mapping  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Context:** Identity lifecycle management under **Joiner–Mover–Leaver (JML)**, from verification, account creation, and access provisioning to adjustment and revocation; connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access.

## 1. What Is Federation Mapping and Why Does It Matter?

When an employee signs in to an internal application, the application may manage user accounts directly. However, in organizations with many SaaS services or partner collaborations, applications often **rely on an external Identity Provider (IdP)** to authenticate users. This connection model is called *identity federation* (identity linking across trust domains).

**Federation mapping** is the controlled process of translating **verified identifiers, attributes, and authentication contexts** from an identity-issuing system into the identity and authorization model of a receiving application.

In simplified form:

~~~text
IdP issues verified identity proof
                 |
                 v
  Verify issuer, signature, audience, expiration
                 |
                 v
    Map identity + attributes + context
                 |
                 v
   Link account/role/policy at application
                 |
                 v
      Check permissions on resources
~~~

For example, employee An belongs to customer support in Hanoi. The enterprise IdP authenticates An and supplies a stable identifier along with permitted attributes. The SaaS CRM must map:

- **Who is signing in?** Which CRM account links to the IdP identifier?
- **What may they do?** How do attributes or groups map to role `crm.support-agent`?
- **On which data?** How are Hanoi-branch restrictions enforced in the CRM?
- **Do changes propagate?** When An transfers branches or leaves, what triggers updating/revoking the CRM account and permissions?

If mapping fails, an identity can be mis-linked to someone else's account, an ordinary group can turn into an admin role, or legacy permissions can persist after Mover/Leaver.

**Initial conclusion:** Federation enables an app to **trust authentication results from an IdP**, while mapping governs how the app **interprets received data**. Incorrect mapping can create authorization vulnerabilities even when SAML/OIDC messages carry valid signatures.

## 2. Concepts to Distinguish

| Concept | Meaning | Example |
|---|---|---|
| **Identity Provider (IdP)** | Authenticates subjects and issues authentication results/identity assertions per protocol | Enterprise IdP |
| **Service Provider (SP)** | Application receiving SAML assertions and creating sessions under trust | Project management SaaS |
| **Relying Party (RP) / OIDC Client** | Application consuming OIDC authentication results | Internal portal using OIDC |
| **Issuer** | Identifier of assertion/token issuing source, e.g., `iss` in OIDC | `https://login.example.org/tenant-a` |
| **Subject** | Principal identified in proof, e.g., `sub` in OIDC or SAML NameID | `u-79ac12` |
| **Claim / Attribute** | Information about subject or context supplied by issuer | Department, group ID, auth context |
| **Account linking / correlation** | Binding federated identity to account at target application | `(issuer, subject) → crm_user_id` |
| **Role mapping** | Translating trusted attributes/groups into app roles/permissions | Source group A → `crm.viewer` |
| **JIT provisioning** | Creating/registering accounts upon first user login per policy | New user enters CRM after first SSO |
| **SCIM provisioning** | Syncing User/Group lifecycles and memberships via API if target supports | Create, update, deactivate CRM accounts |
| **Authorization** | Deciding whether actions on resources are allowed | Whether customer record 42 can be viewed |

**Federation mapping is not identical to SCIM mapping.** Federation usually runs when a system receives an authentication result or token. SCIM provisions accounts/groups via an administrative channel that can run independently of login sessions. Both must follow the **same identity linking principles**, yet account state, roles, and update timing can differ.

### 2.1. Subjects Differ from Resources

During a login, a **subject** may be an employee, partner, or guest account. During a non-interactive API call, the subject/client may be an **application principal or workload identity**. Subject types must be identified before mapping rights: human user roles should not be granted automatically to machine-to-machine clients.

### 2.2. Successful Authentication Does Not Grant Automatic Access

An IdP properly authenticating An proves only that An completed an accepted authentication flow. The CRM must still check:

1. Is the IdP trusted for this application?
2. Which CRM account links to this identity, and is the account active?
3. Does An hold valid roles/entitlements?
4. Is the accessed resource within the right branch, tenant, and permitted scope?

## 3. Four Critical Mapping Layers

Federation mapping can be classified into four layers to avoid mixing responsibilities.

| Layer | Trusted Input | Output | Risk If Done Wrong |
|---|---|---|---|
| **1. Trust mapping** | Issuer, signing keys, metadata, audience, client/SP config | Accept or reject assertion/token source | Trusting a rogue IdP or assertions meant for another app |
| **2. Identity mapping** | Issuer + stable subject identifier; approved link | Account at target application | Signing into wrong account, account takeover |
| **3. Attribute mapping** | Claims, attributes from authoritative sources | Department, tenant, region, status, profile data | Wrong or stale attributes causing wrong access grants |
| **4. Entitlement mapping** | Group IDs, roles, policies, and approvals | Roles/permissions/scopes inside SP/RP | Privilege escalation, SoD conflicts, residual access |

Beyond these four layers lies **session/authentication-context mapping**: the app interprets authentication time, method, or assurance level to demand additional verification (*step-up*) for sensitive actions. This is not a business permission, but a **condition of an access decision**.

### 3.1. Choosing Which System Is Authoritative

A claim appearing inside a token **does not prove** the IdP is the rightful authority for that attribute. For example:

- HRIS may be authoritative for employee status, department, and termination date.
- The IdP emits identities/groups after ingesting data and applying organizational policies.
- Resource owners approve rights to export sensitive customer data.
- Target applications may own per-record, tenant, or transaction authorization data.

Therefore, mappings must document **attribute provenance**, **transformation rules**, and **authority permitting an attribute to drive access**.

## 4. Trust Mapping: Validate Messages Before Trusting Claims

A severe flaw is reading claims first and assigning roles without fully validating the token/assertion or binding it to an approved source.

### 4.1. Baseline OIDC Checks

Depending on flow/protocol, the RP must verify per formal configuration:

- **Issuer (`iss`)** is a registered issuer, not merely a similar-looking domain.
- **Signature and algorithm** valid against the issuer's trusted keys; never accept arbitrary keys/algorithms from untrusted data.
- **Audience (`aud`)** matches the client receiving the ID token.
- **Time bounds (`exp`, `iat`, relevant conditions)** per policy.
- **Nonce** when required by flow, linking authentication results to initiated requests.
- **State and PKCE** in Authorization Code flows to reduce CSRF/code-abuse risks.
- **Auth context** if the app needs to verify authentication methods or freshness.
- Policies on permitted **tenants** and issuers; never accept arbitrary tenants solely because they share a vendor.

For APIs, **access tokens** must be validated against the authorization server contract and the API's own audience; never use a web client's ID token as an API access token.

### 4.2. Baseline SAML Checks

With SAML, the SP must verify exact message/assertion types and trust contracts, such as:

- Digital signature and IdP verification key config; ensuring consumed data is the exact verified portion.
- Issuer and target constraints: `AudienceRestriction`, `Destination`, `Recipient` per profile.
- Time/condition checks: `NotBefore`, `NotOnOrAfter`, and permitted clock skew.
- `InResponseTo` for request–response flows and appropriate anti-replay protections.
- Subject confirmation and proper endpoint/certificate settings.
- Assertion encryption if needed for data confidentiality, without treating encryption as a replacement for signature checks.

SAML has multiple profiles and setups; systems must follow parameters and trusted libraries for the active profile. **Never build custom XML parsers or assertion acceptance logic relying solely on a NameID field.**

## 5. Identity Mapping: Binding One Subject to One Exact Account

This layer directly governs **account linking takeover** risk.

### 5.1. Use Namespaced Stable Identifier Keys

In OIDC, the baseline representation is the pair:

~~~text
Federated subject key = (trusted_issuer, subject)
Example:
  issuer  = https://login.example.org/tenant-a
  subject = 7a4b9c21

Application binds the pair above to:
  localAccountId = crm-user-2048
~~~

**Never use `sub` alone while omitting issuer.** Two issuers can mint subject `123` for two different people. Conversely, one person can receive different subjects across multiple issuers or RPs.

In OIDC, `sub` is scoped to the issuer and must fit the issuer's subject model. Some issuers emit **pairwise subjects** that vary per relying party, so one must never assume two clients see identical `sub` values for one person.

With SAML, mapping can use **persistent NameID**, issuer plus NameID format, or an agreed stable attribute. Transient NameIDs are unsuitable as keys for long-lived accounts.

### 5.2. Why Not Auto-Merge by Email?

Email can change across domains, change upon marriage, be reassigned to someone else, or be unverified at external sources. If an application auto-links simply because an external email matches an internal email, someone may hijack another account.

Example:

~~~text
Local account:
  email = alex@company.example
  role  = admin

External assertion from untrusted issuer:
  email = alex@company.example
  email_verified = true

If system skips issuer/trust and auto-links by email:
  RISK: external person logs into local admin account
~~~

`email_verified=true` has meaning within the context of the **verified issuer** and its rules, not global proof that an external account owns an internal account. Especially in multi-tenant federation, email is not a safe unique linking key.

**Safety principle:** use namespaced stable IDs; perform initial linking via grounded onboarding/approval workflows rather than auto-merging sensitive accounts on a matching field.

### 5.3. Account Linking Lifecycle

An identity–account link may transition through:

1. `UNLINKED`: no relationship with the app yet.
2. `PENDING_VERIFICATION`: app/IAM verifying eligibility to link.
3. `LINKED`: stored pair issuer+subject ↔ local account ID.
4. `SUSPENDED`: risk detected or status no longer valid.
5. `RELINK_REQUIRED`: issuer/tenant/identifier change requiring transition proof.
6. `UNLINKED_REVOKED`: link revoked per workflow; accounts/sessions handled separately.

These are **illustrative states**; real systems may use different enums. Unlinking an identifier does not automatically delete all account data if retention, handover, or auditing requirements apply.

## 6. Attribute Mapping in OIDC

An OIDC ID token can carry standard claims and extended claims under contract between IdP and RP. Simulated example:

~~~json
{
  "iss": "https://login.example.org/tenant-a",
  "sub": "7a4b9c21",
  "aud": "crm-web-client",
  "iat": 1795400000,
  "exp": 1795400300,
  "email": "an@company.example",
  "email_verified": true,
  "name": "Nguyen An",
  "department": "customer-support",
  "region": "HN",
  "groups": ["grp-crm-users", "grp-crm-support-hn"],
  "acr": "corp-mfa",
  "auth_time": 1795399980
}
~~~

This is an **illustrative payload**, not a real token or a claim set present in every IdP. Adding `department`, `region`, or `groups` requires appropriate configuration/data sources. Timestamps are illustrative Unix epoch numbers.

A mapping can be specified as:

| Verified Source Claim | Target Attribute | Transformation Rule | When Missing or Invalid |
|---|---|---|---|
| `iss` + `sub` | `federatedIdentityKey` | Combine with namespace; compare against trusted issuer list | Reject link/login |
| `email` | `contactEmail` | Store as contact info if policy permits | Never use as sole linking key |
| `name` | `displayName` | Normalize display, sanitize length/characters | Use default display name; grant no rights |
| `department` | `departmentCode` | Accept only values from valid catalog | Never default to elevated rights |
| `region` | `dataRegion` | Map region code via owned lookup table | Never expand to all regions |
| `groups[]` | `externalGroupIds[]` | Accept only group IDs with explicit mappings | Never auto-grant unknown roles |
| `acr`, `auth_time` | `authenticationContext` | Interpret per issuer contract | Demand step-up or deny sensitive actions |

**Crucial point:** users may be able to edit a profile field in a source system, which does not make that field eligible to govern roles. A `department` source driving authorization must be controlled by an authoritative governance mechanism.

### 6.1. Normalize Data While Preserving Stable Identifiers

Display names, branch codes, or UI locales can be normalized for convenience. However, never:

- Alter `sub` formats by stripping leading zeros, changing case arbitrarily, or applying lossy transforms that cause ID collisions.
- Merge subjects from different issuers simply because short IDs match.
- Convert unrecognized `region` values into `ALL`.
- Turn unmapped group values into `admin`.

Distinguish **display attributes** from **identification keys and authorization sources**. Transform identifier keys only under explicit vendor contracts and testing.

### 6.2. Group Claims May Be Incomplete

Some IdPs cap the number of groups embedded in a token or emit an overage indicator requiring API queries. Therefore, never assume a `groups` array always contains complete memberships. When an app needs effective groups:

1. Check IdP capabilities and contracts.
2. Call only trusted APIs with scoped permissions when extra lookups are required.
3. Account for direct memberships, nested groups, and sync cadences.
4. Handle missing/uncertain states safely per policy.

Do not always treat an empty claim as "zero permissions" in every operational context, yet for **granting sensitive access**, never infer "permitted"; represent the undetermined state explicitly and apply conservative security decisions.

## 7. Attribute Mapping in SAML

SAML uses assertions containing subject statements, conditions, and Attributes sent by the IdP to the SP under contract. An abbreviated example of **data semantics**:

~~~xml
<saml:AttributeStatement xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion">
  <saml:Attribute Name="department">
    <saml:AttributeValue>customer-support</saml:AttributeValue>
  </saml:Attribute>
  <saml:Attribute Name="region">
    <saml:AttributeValue>HN</saml:AttributeValue>
  </saml:Attribute>
  <saml:Attribute Name="groupId">
    <saml:AttributeValue>grp-crm-support-hn</saml:AttributeValue>
  </saml:Attribute>
</saml:AttributeStatement>
~~~

This XML illustrates an AttributeStatement only, **not a complete signed SAML assertion**. Never use this snippet alone as authentication input or a valid message.

### 7.1. Difference Between NameID and Attributes

- **NameID:** expresses the subject identifier within the context of NameID format, issuer, and profile. Transient vs. persistent identifiers carry different properties.
- **Attribute:** supplementary data like department or groups, which may change and hold multiple values.
- **AuthenticationStatement/Context:** supplies authentication event and context details under the SAML model.

Never use `displayName` or `department` as a long-term account key. One subject can change departments many times while needing to preserve the exact account link.

### 7.2. Common Pitfall: Renaming Attributes Breaks Mappings

Previously an IdP emitted `Department`, and after an upgrade it emits `department`. If the SP matches names case-sensitively, mappings silently drop data. The fix is versioned mapping contracts, testing, and controlled rollouts; **never blindly accept arbitrary aliases** if an alias could read an unapproved attribute.

## 8. Role and Group Mapping: From Attributes to Business Permissions

This is where authentication decisions easily turn into overly broad authorization.

### 8.1. RBAC via Explicit Mapping

Suppose CRM uses roles `crm.viewer`, `crm.support-agent`, and `crm.export-approver`. Mapping table:

| Group ID from IdP | CRM Role | Scope | Approval |
|---|---|---|---|
| `grp-crm-users` | Baseline CRM account usage | Does not auto-grant data reads | Onboarding policy |
| `grp-crm-support-hn` | `crm.support-agent` | Hanoi branch | App/data owner defined |
| `grp-crm-support-dn` | `crm.support-agent` | Da Nang branch | App/data owner defined |
| `grp-crm-export-approved` | `crm.export-approver` | Approved data and expiration | Sensitive access approval |

**Never map by keywords** like `groupName.includes("admin")` or auto-grant roles whenever any group named `administrators` appears. Group names can collide across tenants with different meanings. Use **stable group IDs scoped to trusted issuers/tenants** alongside an owned mapping table.

### 8.2. ABAC Adds Data-Driven Conditions

Even when group `grp-crm-support-hn` grants role `crm.support-agent`, APIs must verify actual customer records belong to Hanoi.

Example:

~~~text
ALLOW if:
  principal.accountStatus == ACTIVE
  AND principal.hasRole("crm.support-agent")
  AND principal.region == customer.region
  AND action IN ["customer.read", "customer.update"]
  AND customer.classification != "restricted"

Otherwise: DENY
~~~

This is pseudocode describing policy. `principal.region` must come from a trusted source under the mapping contract, and `customer.region` from protected business data; **never use browser-supplied region fields for access decisions**.

### 8.3. Permissions Across Multiple Sources

One person might receive CRM roles via federation groups, SCIM provisioning, local admin grants, or direct assignments. Removing a source group may leave local grants intact. IAM must track **entitlement provenance**: through which channel each permission arrived, whether it remains valid, and where revocations must be sent.

### 8.4. Separating Administrative Roles from User Roles

IdP administration, federation connection administration, and business roles inside CRM are three distinct sets. Someone holding `crm.support-agent` **must not** automatically gain permission to edit SAML certificates, OIDC client configurations, or mapping policies. Administrative mappings may require approvals, PAM/JIT, strong authentication, and change auditing.

## 9. Federation Mapping with SCIM and JIT Provisioning

Two common ways exist to ensure target applications hold accounts on time.

### 9.1. SCIM Provisioning Prior to Sign-In

IAM relies on HR sources, groups, and approvals to push account creation commands to SaaS. SCIM can sync Users, Groups, and memberships per provider support.

Benefit: accounts are ready before start dates; Leaver states update immediately upon events rather than waiting for the next sign-in.

Consistent mappings must be maintained between:

| Field in IAM Model | Target SCIM Field / Entity | Function |
|---|---|---|
| Source Identity ID | `externalId` per integration contract | Links back to governance source |
| Target Account ID | `id` assigned by SCIM provider | Object identifier in target app |
| Name/email | `userName`, `emails` if appropriate | Login/display per product |
| Lifecycle state | `active` if provider honors semantics | Controls account usability |
| Group membership | `Groups` / `members` | Coordinates membership within supported scope |

`externalId` semantics are managed by the **provisioning client** per agreement; it is not inherently OIDC `sub`. `id` assigned by a SCIM provider does not necessarily match `localAccountId` in another app.

### 9.2. JIT Provisioning on First SSO

Some SPs/RPs permit **Just-In-Time (JIT) provisioning**: when a valid assertion arrives for an unmapped subject, the app creates an account.

Conditions to consider:

- Only approved issuers/tenants may create users.
- Identifiers map safely; never auto-link on insufficiently verified email.
- Policies govern who is eligible for JIT into the application.
- Default role is **least privilege**, never admin.
- Independent deprovisioning exists for inactive users; never rely on "last login time" to auto-delete.
- Handle duplicate accounts, migrations, and data ownership.
- After creation, record target account ID and correlation for reconciliation.

**JIT account creation does not replace the Leaver lifecycle.** If a user never logs in again, the app must still deactivate accounts when contracts or employment end.

### 9.3. When SCIM and JIT Coexist

Race conditions can arise: SCIM creates an account first while JIT misses it and creates a second record; or JIT binds the wrong account before SCIM syncs. Define a clear **authoritative account manager**, ID linking, anti-duplication rules, and change ordering. Only one channel should automate sensitive roles unless reliable conflict resolution exists.

## 10. Mapping Authentication Context for MFA and Step-Up

Federation can carry details about authentication events so apps decide whether to demand extra MFA or reauthentication.

In OIDC, implementations may use:

- `auth_time`: when user authentication occurred.
- `acr`: issuer-defined authentication context class.
- `amr`: references to authentication methods performed, per issuer contract.

In SAML, elements tied to Authentication Context and AuthenticationStatement can feed SP policies.

**There is no universal rule that "`acr=2` means strong MFA" across all IdPs.** An **issuer-specific** mapping table approved by security owners is needed.

Example:

| Context Verified by IdP | Interpretation per Internal Contract | Applicable Decision |
|---|---|---|
| Fresh login with basic method | Suitable for low-sensitivity features | Allow reading internal news |
| Used method satisfying `crm-standard` policy | Meets standard CRM requirements | Consider viewing profiles if user holds role |
| Used phishing-resistant method and fresh | Meets higher-sensitivity policies | Proceed to check roles/SoD before approval |
| Claim missing or unmappable | Lacks assurance proof per policy | Step-up or deny per risk |

MFA/step-up is an **authentication condition**, not a creator of business rights. Someone passing MFA still cannot export customer data without `crm.export-approver`.

## 11. Joiner–Mover–Leaver in Federation Mapping

Federation mapping should not be a "set once and forget" config. Identity links, roles, attributes, and trusts also have lifecycles.

### 11.1. Joiner: Establishing Initial Identity Links

When Lan joins the organization:

1. HRIS or authoritative source verifies identity and effective date.
2. IdP creates an account and provides a **stable subject ID** per policy.
3. IAM determines which apps Lan needs; app owners approve sensitive roles.
4. SP/RP receives federation assertion/token over a trust-configured connection.
5. System links `(issuer, subject)` to the target account pre-created via SCIM or validly JIT-created.
6. Attribute and group/role mappings compute per policy and effective timestamp.
7. Read back accounts, memberships, and actual functionality; never stop at a successful login screen.
8. Record event ID, mapping policy version, and reconciliation outcomes.

**Joiner pitfall:** a new user shares an email with a departed employee and the app auto-links into the old high-privilege account. Prevent this by linking on stable IDs, handling email recycling, and requiring verification workflows during migrations.

### 11.2. Mover: Updating Attributes and Rights While Preserving Identity

Lan transfers from Hanoi to Da Nang. Subject ID typically stays intact if domain/issuer do not change; `region` attributes and groups/roles must change:

~~~text
Before:
  subject   = (issuer-A, sub-Lan)
  region    = HN
  app role  = crm.support-agent@HN

After:
  subject   = (issuer-A, sub-Lan)  [link preserved]
  region    = DN
  app role  = crm.support-agent@DN

Must revoke:
  crm.support-agent@HN
~~~

If the app only adds the new role, Lan can access both branches. That is **residual access**. Reconcile direct groups, nested groups, local roles, SCIM mappings, and sessions/tokens carrying stale attributes.

Never change account links simply because email, display name, or department changed. Those are **mutable attributes**, not proof another person took over the account.

### 11.3. Leaver: Terminating Trust for a Specific Subject

When Lan departs:

- IdP blocks new logins at the effective timestamp.
- IAM/SCIM/APIs disable target accounts and revoke permissions/groups per policy.
- SP/RP handles old sessions, tokens, local logins, and independent credentials as supported.
- Identity links are retained/flagged per audit policy; never auto-reactivate from delayed assertions.
- Reconcile that sensitive resource access is no longer active.
- If Lan owned apps/workloads, transfer ownership of still-needed principals and revoke personal access separately.

**Deleting a federated link might not block already-issued sessions**, and disabling at the IdP might not remove local rights across all apps. Leaver requires controlling authentication, authorization, and credentials.

## 12. Mapping in Multi-IdP Organizations or B2B Federation

When Enterprise A admits Partner B's employees into a shared portal, trust boundaries must stay sharp.

~~~mermaid
flowchart LR
    B[Partner B Employee] --> IDPB[Partner B IdP]
    IDPB -->|Assertion/token per approved link| RP[Enterprise A Partner Portal]
    R[Issuer registry / policy / account linking] --> RP
    RP --> MAP[Attribute and role mapping]
    MAP --> AUTHZ[Tenant and resource authorization]
    AUTHZ --> DATA[(Data within shared scope)]
~~~

### 12.1. Constraining by Issuer/Tenant

Avoid policies like "anyone from IdP vendor X may enter Portal A." Define **specific tenants or trusted issuers**, exact audiences, permitted user groups, and approval workflows.

A group ID meaningful in tenant A does not automatically share the same meaning in tenant B. If a partner manages their own `admins` group, Enterprise A's internal app must never auto-map it to internal admin rights.

### 12.2. Partner Entitlements Are Approved Internal Rights

For example, IdP B confirms employee B is in group `partner-sales`. Enterprise A should apply its own policy deciding which sections of the partner portal that person can enter, instead of letting the partner dictate all internal roles.

A policy table might permit only:

- Issuer B belongs to the list of contracted partners.
- Subject B was invited/permitted into the portal, linked to an approved partner entity.
- Only role `partner.quote-reader` on resources tagged `partnerId=B`.
- Rights to export data or alter contracts require separate approval inside A.

### 12.3. When a Partner Ends the Contract

Party A needs a **relationship Leaver**: terminate issuer trust or withdraw partner-scoped access, disable accounts/guests, end sessions/tokens, revoke API grants, and reconcile shared data. Do not simply wait for IdP B to lock their staff.

## 13. End-to-End Mapping Workflow

~~~mermaid
sequenceDiagram
    participant U as User
    participant RP as Application / RP
    participant I as IdP
    participant M as Federation mapping service
    participant D as Account & entitlement store
    participant A as Resource API
    U->>RP: Request login
    RP->>I: Initiate federation flow
    I->>U: Authenticate per policy
    I-->>RP: Result per SAML/OIDC
    RP->>RP: Verify signature/issuer/audience/expiration/flow
    RP->>M: Verified claims/assertion
    M->>M: Check issuer policy + normalize data
    M->>D: Look up account via stable identifier
    D-->>M: Account, status, entitlements
    M-->>RP: Internal principal + trusted auth context
    RP->>A: Request with proper access mechanism
    A->>A: Check role, tenant, policy, resource
    A-->>RP: ALLOW or DENY
~~~

The diagram is a logical model, not mandating that the RP call an external mapping microservice or forward claims to APIs over arbitrary channels. An app may embed mapping inside its SAML/OIDC handler. **APIs must never trust a client-supplied header claiming `role=admin`**; identity and auth context must cross protected trust boundaries.

## 14. Example Policy Mapping Design for a CRM

### 14.1. Requirements

A company operates two tenants/issuers:

- `issuer-corp`: internal IdP for employees.
- `issuer-partner`: approved IdP for partners.

The CRM app requires:

- Hanoi support staff: view/edit tickets in Hanoi.
- Da Nang support staff: view/edit tickets in Da Nang.
- Partners: view only reports shared with their own partner entity.
- Never assign admin rights from partner-named groups.
- Never auto-link accounts via insufficiently verified email.
- Departed employees/terminated partners retain zero access.

### 14.2. Illustrative Configuration (Vendor-Agnostic)

~~~yaml
federationPolicyVersion: "2026-11-v1"
trustedIssuers:
  - id: issuer-corp
    issuer: "https://login.corp.example/tenant-001"
    subjects: "issuer-plus-sub"
    jitProvisioning: "approved-users-only"
    defaultRole: "none"
    groupMappings:
      - sourceGroupId: "grp-support-hn"
        targetRole: "crm.support-agent"
        targetRegion: "HN"
      - sourceGroupId: "grp-support-dn"
        targetRole: "crm.support-agent"
        targetRegion: "DN"
  - id: issuer-partner
    issuer: "https://login.partner.example/tenant-802"
    subjects: "issuer-plus-sub"
    jitProvisioning: "invited-subjects-only"
    defaultRole: "none"
    approvedRoleMappings:
      - sourceGroupId: "grp-partner-read"
        targetRole: "crm.partner-reader"
        scopeFrom: "approved-partner-assignment"
onMissingSubject: "DENY"
onUnknownGroup: "NO_ROLE"
onUnverifiedAccountLink: "DENY"
onInactiveIdentity: "DENY"
onInsufficientAuthentication: "STEP_UP_OR_DENY"
audit:
  recordPolicyVersion: true
  requireTargetReadbackForPrivilegeChanges: true
~~~

This YAML snippet expresses design only and is **not an official schema** of any IdP/SP. Even if `sourceGroupId` strings match across issuers, semantics must be **namespaced per issuer/tenant**.

### 14.3. Mapping and Authorization Pseudocode

~~~text
function resolveFederatedPrincipal(tokenOrAssertion):
    proof = validateUsingConfiguredProtocolAndTrust(tokenOrAssertion)

    if not proof.valid:
        return DENY

    issuer = findExplicitlyTrustedIssuer(proof.issuer)
    if issuer is NONE:
        return DENY

    key = (issuer.id, proof.stableSubject)
    account = lookupLocalAccountByFederatedKey(key)

    if account is NONE:
        if not approvedJitPolicyAllows(issuer, proof):
            return DENY
        account = createMinimalAccountAfterLinkingChecks(key)

    if account.status != ACTIVE:
        return DENY

    roles = resolveOnlyApprovedRoleMappings(
        issuer.id,
        proof.trustedGroupIds,
        account.approvals,
        currentPolicyVersion
    )

    return TrustedPrincipal(
        accountId = account.id,
        issuerId = issuer.id,
        roles = roles,
        authenticationContext = validateAuthContext(proof)
    )

function authorizeReadCustomer(principal, customer):
    if not principal.roles.canReadCustomer:
        return DENY

    if customer.tenantId != principal.allowedTenantId:
        return DENY

    if customer.region not in principal.allowedRegions:
        return DENY

    return ALLOW
~~~

This is **pseudocode explaining control order**, not a ready-to-use library. In real systems, `validateUsingConfiguredProtocolAndTrust` must follow exact protocols and profiles; `createMinimalAccountAfterLinkingChecks` must resolve collisions, verify owners, and prevent duplicates; `roles` must never be drawn straight from client-asserted data.

## 15. Security Risks and Common Mapping Errors

| Error | Manifestation | Consequence | Control |
|---|---|---|---|
| **Wrong issuer** | Accepting tokens from unapproved tenant | Outsiders sign in as internal staff | Issuer/tenant allowlist and signature, audience validation |
| **Matching by email** | Linking local accounts solely by matching email | Account takeover when emails recycle | Stable key (issuer, subject), verified linking workflow |
| **Wrong audience** | Tokens meant for another app accepted | Token substitution / cross-app access | Exact audience checks |
| **Skipping signature check** | Parser reads claims from arbitrary input | Forging groups or admin status | Trusted protocol library, fail closed |
| **Generic group names** | Any `admin` group → admin role | Privilege escalation | Map by issuer+group ID; separate approval for elevated rights |
| **Missing attribute** | `region` absent yet app defaults to `ALL` | Expanded data exposure | Never auto-grant rights when claims are missing |
| **SCIM and JIT ID mismatch** | One person gets two SaaS accounts | Revoking wrong account or residual access | Correlation IDs, stable linking, reconciliation |
| **Stale group memberships** | Mover changed departments yet token keeps old role | Access to old branch | Token/session policies, sync, and API-level permission checks |
| **Truncated claims** | IdP omits full groups list | Missing rights or mis-evaluation | Follow claim overage contracts and trusted APIs |
| **Unplanned issuer migration** | Changing `iss`/`sub` breaks old links | Lost accounts or mis-links | Approved migration, mapping tables, verification |
| **Trusting user-supplied metadata** | Client passes `role` or `tenant` itself | Authorization bypass | Read exclusively from verified/policy-trusted sources |
| **Forgetting SP-side Leaver** | IdP locks user while SaaS keeps session | Residual access | SCIM/API deprovisioning, session revocation, readback |

### 15.1. Preventing Privilege Escalation via Mapping

Administrative rights normally demand verification of necessity and separate approval. A **default deny/no role** policy for unregistered issuers, unmapped groups, or unverified account links is far safer than assigning a broad role "so users don't get errors."

If mapping fails due to missing data, return a pending/actionable status rather than temporarily elevating to admin.

### 15.2. Preventing Errors as Data Crosses Multiple Trust Domains

An attribute may travel HRIS → IdP → assertion → app → cache/API. Each hop introduces latency. Clarify:

- Who can create/modify the source attribute?
- When is the attribute refreshed?
- Does the app persist roles in a local DB?
- On Leaver, which channel blocks access if old sessions persist?
- For high privileges, can accounts/entitlements be re-checked close to request time?

### 15.3. Privacy Attention and Data Minimization

Do not emit all HR attributes, birthdates, or sensitive details to every RP merely because the IdP holds them. Transmit only claims needed for login and approved functions, aligned with contracts, purpose, and data protection requirements.

## 16. Changing Mappings and Safe Migrations

Mappings may change when an enterprise:

- Migrates to a new IdP or switches tenants.
- Changes HRIS systems, department codes, or group sources.
- Replaces SaaS apps or upgrades SCIM connectors.
- Restructures, changes branches, or merges two companies.
- Renames SAML attributes or OIDC claim formats.
- Separates administrative rights from broad user groups.

### 16.1. Change Cycle

1. **Analyze current contract:** issuer, audience, subject format, attribute sources, role mappings, and impacted app list.
2. **Inventory linked accounts:** identify active mappings, direct grants, and nested groups.
3. **Assess risks:** account collisions, issuer/sub changes, admin rights, tenant isolation, and still-valid tokens.
4. **Design new mapping:** explicit version, owner, and approver; define behavior on missing claims.
5. **Test in suitable environments:** use test accounts covering both valid paths and attack/failure conditions.
6. **Controlled rollout:** canary, error-rate monitoring, and bounded, approved compatibility windows if supported.
7. **Readback and reconcile:** verify account links, roles/permissions, sessions, and target API behavior.
8. **Revoke legacy trust:** eliminate unneeded issuers, signing keys, role mappings, or connectors.
9. **Retain audits:** decisions, timestamps, policy versions, and migration evidence.

There is no reason to allow **two issuers to simultaneously self-grant admin rights** indefinitely merely to avoid cutover risk. Overlap windows must be time-bounded and reconciled.

### 16.2. Key Rotation Differs from Account Migration

When an IdP rotates **token/assertion signing keys**, issuer/subject can remain unchanged. That is a change of **trust material**, not automatically requiring re-linking all accounts. During metadata/JWKS rollover, validate active keys against trusted sources and retire old keys on schedule.

Only when issuer or subject formats actually change must **identity relinking/migration** be evaluated with dedicated proof. Never create a new user or merge accounts simply because signing keys rotated.

## 17. Auditing and Reconciling Federation Mapping

An IAM system must be able to answer **"why was this identity linked and granted access in that application?"**

### 17.1. Useful Fields to Retain

- Trust connection ID and accepted **issuer ID**.
- Linked subject ID or masked/minimized internal ID per policy.
- Local account ID and account status at SP/RP.
- Mapping policy version, matched rules, and source groups/attributes used.
- Assigned roles/permissions, resource scope, and approver.
- Protocol validation results, authentication context, and step-up checks if applicable.
- Enforcement timestamp, correlation ID, provisioning status, and readback.
- JML events, unlink/revoke actions, and sessions/tokens requiring handling.
- Exceptions, deadlines, and accountable owners.

Never store raw ID tokens, SAML assertions, access tokens, private keys, secrets, or excess HR details in logs merely to debug mappings.

### 17.2. Example Audit Record

~~~json
{
  "eventId": "fed-map-2026-0008",
  "trustConnectionId": "corp-idp-crm",
  "issuerId": "issuer-corp",
  "federatedSubjectRef": "subject-ref-79ac",
  "targetAccountId": "crm-user-2048",
  "mappingPolicyVersion": "2026-11-v1",
  "eventType": "ENTITLEMENT_RECALCULATED",
  "roleBefore": ["crm.support-agent@HN"],
  "roleAfter": ["crm.support-agent@DN"],
  "reason": "MOVER_REGION_CHANGE",
  "executionStatus": "SUCCESS",
  "targetVerification": "PENDING_READBACK",
  "correlationId": "IAM-MOVER-0108"
}
~~~

This is an illustrative schema. `executionStatus=SUCCESS` **must not automatically imply** `targetVerification=CONFIRMED` without evidence that effective permissions at the CRM actually changed.

### 17.3. Metrics to Track

| Metric | Meaning |
|---|---|
| Count of accounts unmappable to an authoritative subject | Risk of orphan accounts or broken mapping |
| Count of logins blocked due to wrong issuer/audience/subject | Signal of misconfig or attack |
| Share of role mappings with owners and policy versions | Governance and traceability maturity |
| Count of sensitive roles granted via unapproved mappings | Overprovisioning risk |
| Share of JML events reconciled at SP/RP | Enforcement of actual permission changes/revocations |
| Latency from Mover/Leaver until target rights are verified | Residual access exposure window |
| Count of multi-account links or multi-subject accounts | Mis-linking risk |
| Count of ownerless/purposeless trust connections and mappings | Residual attack surface |

Metrics must explicitly define denominators, app scope, and data limits. Counting SSO login successes alone never proves mapping security.

## 18. Testing Scenarios and Troubleshooting

### 18.1. Test Cases Needed

| Scenario | Expected Behavior |
|---|---|
| Valid token/assertion, linked subject, active account | Sign in with approved permissions |
| Validly signed token from unknown issuer | Deny |
| Right issuer yet wrong audience | Deny |
| Different subject yet email matches an existing admin account | Do not auto-link to admin; require valid workflow |
| Unmapped group | Do not auto-grant roles from unknown groups |
| Partner group named `admin` | Do not map to internal admin rights |
| Region claim missing/malformed | Do not grant access across all regions |
| Mover changes region HN → DN | Remove HN, grant DN, verify at resource API |
| Leaver disables account | Block new logins, handle sessions/tokens/rights per policy |
| SCIM creates account prior to JIT | Do not create duplicate record |
| Approved migration changes issuer/sub | Link to right account without mis-merging |
| Old token after role removal | API enforces revocation/session bounds |
| Nested groups or token missing groups | Follow source contract; never guess rights |
| Authentication context misses requirement | Step-up or DENY for sensitive actions |
| Application principal uses app-only token | Never interpret as human user permissions |

### 18.2. Diagnosing Successful Login with Missing Permissions

When a user signs in via SSO yet cannot access CRM:

1. Verify which target account the subject linked to.
2. Verify the account is active, in the right tenant, and within app scope.
3. Verify emitted groups/attributes match the contract.
4. Check mapping policy version and whether roles were granted accurately.
5. Check SCIM/local roles/direct grants and target state.
6. Check resource-level policies, not just UI pages.
7. Check whether tokens/sessions hold stale claims.
8. Log cause using IDs/correlation without logging raw tokens.

### 18.3. Diagnosing Departed Users Retaining Access

Do not inspect only IdP outcomes. Determine whether the user still has:

- Active SP/RP account or local password.
- Unexpired session, access token, or refresh token.
- Roles/direct grants from channels not governed by federation.
- Service accounts/API keys formerly owned by that individual.
- Federation/JIT links capable of reactivating accounts blocked by Leaver.

Each path must be revoked/verified, recording `PARTIAL` or `ESCALATED` if closure cannot complete.

## 19. Common Misconceptions

**"If SAML/OIDC has a valid signature, the user can enter every feature."** False. Signatures verify message source/integrity per policy; authorization is an independent decision.

**"Matching emails mean the same identity."** False. Emails change/recycle; issuer+subject and reliable linking workflows are required.

**"A partner group named `admins` equals internal admin."** False. Role mappings must constrain issuer/tenant, group IDs, and approvals.

**"SCIM created the account, so federation linking isn't needed."** False. Target account IDs and assertion subjects must be safely correlated to avoid duplicates or takeovers.

**"JIT login handles Leavers automatically."** False. Users who stop signing in still keep accounts and sessions; event-driven deprovisioning is needed.

**"When changing issuer, we can just match emails to reconnect accounts."** Dangerous. Identity migrations require proof, mappings, and anti-mislinking tests.

**"Once the IdP verifies MFA, APIs don't need RBAC/ABAC."** False. MFA is an authentication condition; resource permissions still require checking.

**"Removing the IdP group guarantees the SaaS removed the permission."** Not necessarily. Local rights and tokens/sessions may persist; reconcile effective access.

**"Partner permissions can be left for partners to self-decide via arbitrary claims."** Undesirable. The receiving enterprise owns bounding resources and rights inside its domain.

## 20. Practice Scenarios

### Scenario A: One Person, Two Subjects

The same employee Mai shows two different `sub` values across the project portal and CRM from the same IdP due to pairwise subjects. An admin wants to force them identical.

**Analysis:** Do not tamper with `sub` values or merge by email. Design per-RP account linking using issuer+subject; use an authoritative enterprise ID and an approved mapping process if cross-app correlation is needed.

### Scenario B: Partner Group Becomes Admin

A partner IdP emits `groups=["admin"]`. The app has a rule `if group == "admin" → superadmin`.

**Analysis:** This is privilege escalation via mapping. Disable the rule, use issuer-scoped group IDs and owner-approved mappings; internal admin roles must never stem from an ungrounded external group.

### Scenario C: Recycled Email

An ex-employee leaves, and `sales1@company.example` is reassigned to a new hire. The SaaS looks up accounts by email and signs the new hire into the old account.

**Analysis:** Potential account-linking takeover/data leak. Use stable subjects, avoid email auto-linking; deactivate old links on Leaver and create new accounts/links for the rightful subject.

### Scenario D: Mover Retains Old Region Rights

An transfers from Hanoi to Da Nang. OIDC emits region `DN`, yet SaaS still holds role `crm.support-agent@HN`.

**Analysis:** Federation claims updated while local provisioning/roles lagged or sessions retained old state. Revoke HN rights and confirm APIs block HN data; any handover window requires approval and expiration.

### Scenario E: ID Token Used to Call API

A developer uses an ID token issued to a web client to call a Resource API because "it's signed by the IdP."

**Analysis:** APIs must demand access tokens carrying proper audience/scope/roles. ID tokens are not default API authorization tokens.

### Scenario F: Partner Leaver

A partner ends its contract, yet guest accounts at Portal A remain active even though IdP B locked one employee.

**Analysis:** Party A must execute relationship Leaver, revoking trust/guest accounts and rights, checking sessions/tokens and API grants rather than relying solely on IdP B.

## 21. Federation Mapping Design Checklist

Before promoting a trust connection and mapping to production, answer:

1. **Trust boundary:** Which IdP/issuer/tenant is accepted, for which app/client, and for what term?
2. **Protocol validation:** Are tokens/assertions checked for signature, issuer, audience, expiration, and flow bindings properly?
3. **Subject key:** Does account linking use stable IDs with issuer namespacing?
4. **Account linking:** Do JIT/SCIM prevent duplicate accounts and avoid email-only auto-linking?
5. **Attribute provenance:** Do department/region/group come from authoritative, controlled sources?
6. **Mapping rules:** Does the claim/group ID → role/scope table have owners, versions, and approvals?
7. **Default behavior:** Are missing claims, unknown groups, or invalid issuers handled fail-safe?
8. **RBAC/ABAC:** Do APIs check permissions at resource, tenant, action, and SoD levels?
9. **Authentication context:** Does the IdP supply trustworthy MFA/step-up signals, interpreted per contract?
10. **SCIM/JIT:** Which mechanism provisions accounts/roles, with clear ownership and state readback?
11. **Joiner:** Do new users get rightly linked accounts, least privilege, and activation strictly on effective dates?
12. **Mover:** Are new attributes/groups updated and invalid old permissions revoked?
13. **Leaver:** Are accounts, roles, local logins, tokens/sessions, and related trusts handled/verified?
14. **Multiple IdPs/B2B:** Are partners prevented from arbitrarily mapping claims into internal privileges?
15. **Workloads:** Do application-only principals have separate mappings from human delegated flows without inheriting user roles?
16. **Migration:** Do issuer/sub, cert/key, or claim-name changes have plans, tests, and safe rollbacks?
17. **Auditing:** Can trust sources, mapping versions, links, grants/revocations, approvals, and target outcomes be traced?
18. **Data minimization:** Are only truly needed attributes transmitted, without logging raw tokens/assertions?
19. **Testing:** Are negative tests included for rogue issuers, wrong audiences, matching emails, missing claims, and forged groups?
20. **Readback:** Has effective permission state been verified rather than inferred solely from SSO success?

---

**Key takeaway:** **Federation mapping** bridges **identity proof from a trusted domain** with **identities/accounts, attributes, roles, and policies at a receiving application**. Secure design must validate the protocol before trusting claims, bind stable subjects per issuer, map permissions strictly through authoritative policies, and fail safe when data is missing or wrong. Combined with IdP, SSO, SCIM, RBAC/ABAC, and **Joiner–Mover–Leaver** workflows, IAM enables convenient federated sign-in while detecting and revoking **residual access** after role changes or relationship terminations.
