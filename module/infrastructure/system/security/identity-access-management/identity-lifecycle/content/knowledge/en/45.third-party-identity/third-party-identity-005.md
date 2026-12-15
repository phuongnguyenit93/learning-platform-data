# Guest Accounts in IAM Identity Lifecycle Management

## 1. What is a guest account and why must it be managed?

In **Identity and Access Management (IAM)**, a **guest account** is an identity record or account created by a **resource-providing** organization so a principal **outside its internal workforce** can use approved applications, data, or services. A guest may be a consultant, vendor, partner employee, auditor, or project collaborator.

Example: Company A invites an engineer from Company B to view documents for project P42. A creates a guest record bound to B, A's sponsor, project P42, document read rights, and an access expiry. B's engineer can authenticate via B's IdP and then use the guest record at A to receive approved permissions. When the contract ends, A revokes guest access even if the home account at B remains active.

Thus, a guest account typically represents two distinct aspects:

- **Identity/authentication:** Who signed in, via which identity source, and is the evidence valid?
- **Local authorization/lifecycle:** Does organization A accept that principal as a guest, bound to which sponsor/tenant/project, permitted what actions, and until when?

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, guest accounts are a key case of **Joiner–Mover–Leaver** lifecycle management: verifying, inviting/creating accounts, linking identities, granting access; adjusting permissions as assignments shift; reviewing and revoking access when no longer needed. The topic connects directly to **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**.

### Distinguishing easily confused terms

| Term | Meaning | Relation to guest accounts |
|---|---|---|
| External user | External human needing access | May be represented by a guest record in system A |
| Guest account / guest record | Access record at the receiving organization | Stores linked identifier, status, owner, memberships, and permissions |
| Home identity | Origin identity managed elsewhere | Person B signs in via IdP B |
| Federated identity | Identity proven via trust between IdP and application | A guest can use OIDC/SAML for authentication |
| Partner/vendor identity | External org-level identity and relationship | One partner/vendor may have multiple guests |
| Member/internal account | Identity within internal governance scope per system policy | Has a different lifecycle and event source |
| Service account/workload identity | Identity of a program, agent, or automated job | Must be managed separately; never use human guests as robots |

**"Guest" does not necessarily mean a separate password at organization A.** In many models, A only stores a guest record and delegates authentication to IdP B. Other systems use A-managed accounts or one-time login methods. Precisely specify **who authenticates**, **who authorizes**, and **who revokes sessions** rather than guessing from the "guest" label alone.

## 2. Three common guest account models

### 2.1. Guest linked to an external IdP

Users authenticate with existing accounts at their own organization's IdP. A's application or IAM validates the token/assertion and maps the external identity to a guest record at A.

**Pros:** reduces fragmented passwords, supports SSO, can leverage a trusted IdP's MFA. **Limits:** A depends on federation config and timeliness of Mover/Leaver signals from the partner; sessions and permissions at A still require separate control.

### 2.2. Guest using an identity managed by organization A

A issues a dedicated login method for the outsider, such as a directly managed account, password plus MFA, or passwordless login per A's policy.

**Pros:** A has greater control over authentication, account locking, and user support. **Limits:** introduces responsibility for credential protection, auth method resets, departure synchronization, and preventing orphan accounts.

### 2.3. Guest using invitations or email-verified sign-in

Some applications support invitations with confirmation links and one-time code/link logins. This can suit short-term collaboration depending on data types and risk policies.

**Limits:** Receiving an email or holding a link does not prove the recipient belongs to the right organization, holds a valid role, or has been granted full permissions. Invitations must expire, resist reuse where appropriate, bind to the right person/context, and have separate approvals.

| Criterion | Federation via external IdP | A-managed account | Email-based invitation/login |
|---|---|---|---|
| Authentication source | External organization's IdP | System A | Email mechanism and additional checks |
| Credential maintenance | Primarily external | A | Depends on login service provider |
| SSO | Usually suitable | Design-dependent | May not apply |
| Resignation signal | Needs integration/reconciliation | Primarily sponsor or HR/partner | Needs access expiry and independent review |
| Responsibility for A's resources | A | A | A |

No model is automatically safe in every situation. Choice depends on risk, collaboration duration, MFA requirements, data sensitivity, provisioning capability, and partner accountability.

## 3. Architecture: IdP, guest record, membership, and resource server

~~~mermaid
flowchart LR
    subgraph OUT["External: organization B"]
      USER["User B"] --> IDP["IdP B"]
    end
    subgraph IN["Organization A"]
      APP["Application / SSO entry"]
      GUEST["Guest directory / identity record"]
      MEM["Membership + grant + expiry"]
      POL["RBAC / ABAC policy"]
      DATA["APIs and tenant-scoped resources"]
      AUD["Audit + access review"]
      APP --> POL
      POL --> GUEST
      POL --> MEM
      POL --> DATA
      GUEST --> AUD
      MEM --> AUD
      DATA --> AUD
    end
    IDP <-->|"OIDC / SAML when federated"| APP
    SP["Sponsor / resource owner A"] -->|"Invite, approve, review"| MEM
    PROV["Controlled lifecycle source"] -->|"SCIM if supported"| GUEST
~~~

In this model, **IdP B** is responsible for authentication evidence from an A-trusted source. A's **guest directory** stores linked external identities, states, and trails. **Memberships/grants** determine which tenants, groups, projects, resources, and actions the guest may access. **Backend policies** check all conditions before allowing access.

### 3.1. Useful minimum data for a guest

| Field | Purpose | Example |
|---|---|---|
| `guest_id` | Stable internal key | G-1084 |
| `external_subject` | Verified IdP identifier | `(issuer, subject)` pair |
| `home_organization_id` | Verified origin organization | `partner-B` |
| `sponsor_id` | Accountable internal person | `employee-A-17` |
| `invitation_id` / `request_id` | Origin and approval | INV-2042 |
| `status` | `pending`, `active`, `suspended`, `revoked`... | active |
| `membership` | Tenant, project, group/role | `tenant-B` / P42 / viewer |
| `valid_from` / `expires_at` | Effective start and expiration times | 2026-12-31 |
| `last_reviewed_at` | Most recent review evidence | Per internal schedule |
| `provisioning_source` | Invitation, JIT, SCIM, or other process | invitation |

**Guest record and entitlements are entities that can have different lifecycles.** A guest may remain in the directory to preserve audit history yet hold zero active memberships. Conversely, an `active` guest must never be assumed to automatically hold access to every resource.

### 3.2. Do not use email as the sole matching key

Emails can change after mergers, be reissued to new hires, or serve multiple identities. With OIDC, systems should link by **(iss, sub)** after validating the ID token. With SAML, bind a stable identifier from a registered issuer. When changing IdPs, a controlled process proving old–new identity and migrating bindings is needed.

Do not automatically merge a new person into an old guest solely because emails match. Doing so could allow the newcomer to inherit the predecessor's permissions and history.

## 4. Guest Joiner: requesting and inviting access

**Joiner** for a guest begins with a **valid access need**, not merely typing an email address into an invite list.

### 4.1. Verify need and sponsor

Before sending an invitation, the resource owner or sponsor must confirm:

1. Who is the invitee, which organization do they belong to, and is the collaboration purpose genuine?
2. Who at A is accountable for the business need and account reviews?
3. Which applications, tenants, projects, data objects, and actions are required?
4. For how long are permissions granted, with automatic expiry and renewal conditions?
5. Is the data sensitive or requiring privileges, MFA, or extra approval steps?
6. Are the user's authentication source and identity verification channel sufficiently trustworthy?

For contractors working in production systems, read-only dashboard access and server admin privileges are two distinct requests in terms of risk. Never use one collaboration invitation to grant all permissions.

### 4.2. Invitation request record

Illustrative data model example:

~~~yaml
invitation:
  id: "INV-2042"
  requested_identity:
    email_for_delivery: "consultant@partner.example"
    expected_organization: "partner-B"
  sponsor_id: "employee-A-17"
  project_id: "P42"
  tenant_id: "tenant-B"
  requested_role: "document_reader"
  business_reason: "review-design-document"
  invitation_expires_at: "2026-12-01T00:00:00Z"
  access_expires_at: "2026-12-31T00:00:00Z"
  approval_state: "approved"
~~~

This is a logical structure, not a specific API standard. The **`invitation_expires_at`** field only bounds how long the invitation can be accepted; **`access_expires_at`** bounds how long access exists after acceptance. Both deadlines must be managed separately.

### 4.3. Common states

| Illustrative state | Meaning | Safe action |
|---|---|---|
| requested | Proposal submitted, not yet approved | Do not grant resource permissions |
| invited / pending | Invitation issued, not fully verified/accepted | Only allow steps to finish onboarding |
| active | Identity linked, conditions met, valid grant exists | Check permissions on every request |
| suspended | Temporarily locked due to risk, verification needed, or unclear sponsor | Deny access within suspended scope |
| expired | Validity period no longer active | Do not auto-renew permissions without approval |
| revoked | Permissions or guest revoked by IAM decision | Block related permissions/sessions, keep audit per policy |

State names and transition models depend on the system. **Accepting an invitation does not equate to permanent access**; local principal, membership, and grant statuses must all satisfy active policy.

## 5. Invitation redemption: safely accepting invitations

**Redemption** is the process where the recipient uses an invitation to prove they are the intended principal and complete linking the guest record to the actual login identity.

~~~mermaid
sequenceDiagram
    participant S as Sponsor A
    participant I as Invitation/IAM A
    actor U as Recipient B
    participant IDP as IdP B
    participant APP as App A
    S->>I: Request + approval + scope/expiry
    I-->>U: Time-limited invitation
    U->>I: Open invitation
    I->>IDP: Redirect to trusted auth source
    U->>IDP: Authenticate / MFA per policy
    IDP-->>I: Valid assertion or token
    I->>I: Verify subject, issuer, invitation binding
    I->>I: Link guest and approved grants
    U->>APP: Access resource
    APP->>I: Check status, scope, expiry
    I-->>APP: Allow or deny
~~~

Redemption concerns:

1. **Bounded, contextual invitations:** attach request, sponsor, intended recipient, and scope; do not turn invitations into open-ended access URLs.
2. **Genuine authentication:** verify the redeemer via an IdP or policy-approved mechanism, not by trusting a display name.
3. **Identity binding:** verify issuer and subject or another trusted identifier; require extra confirmation if an invitation might be forwarded or identity mismatches.
4. **Anti-replay and anti-abuse:** limit attempts, token TTL, invitation revocation, and suspicious behavior monitoring where supported.
5. **Independent permission approval:** clicking "Accept" confirms onboarding completion, without bypassing role, tenant, or resource approval steps.
6. **Audit logging:** who invited, who approved, which login source, when linked, accepted or rejected result.

### Two important scenarios

**Forwarded invitation:** A sends an invitation to person B, yet the email gets forwarded to someone else. If the system only checks who holds the link, an outsider could claim access. Restrict identity or apply context verification and approvals strong enough for the protected resource.

**Recycled email:** someone at B leaves, and that email is reassigned to a newcomer. Never automatically link the newcomer to the old guest keeping previous roles; if the external subject changed, treat it as an identity linking event requiring verification.

## 6. Guest provisioning: invitation, JIT, and SCIM

Three record initialization methods can be combined depending on the application:

| Mechanism | When appropriate | What to control |
|---|---|---|
| Invitation/pre-provisioning | Need prior sponsor approval, guest list known ahead | Invite expiry, context, pending status, least privilege |
| JIT provisioning | External user creates local guest only on first login | Block auto-granting permissions without valid invitation/relationship |
| SCIM provisioning | Source and target systems support user/group sync | Correct source/partner, error handling, mapping, and deactivation |

### 6.1. JIT is not automatic permission granting

**Just-in-time (JIT) provisioning** creates a local guest on first sign-in. For example, after a successful OIDC login, IAM may create the user in a pending/no-access state. Only when a valid invitation and sponsor-approved grant exist does the guest receive specific permissions.

If an app is configured so "every account in domain B gets editor role," unrelated B staff can obtain permissions. That violates **least privilege** and breaks tenant boundaries.

### 6.2. SCIM manages status and groups

With SCIM, an authorized provisioning source can create, update, or deactivate users/groups at the receiving system. Example SCIM PATCH:

~~~http
PATCH /scim/v2/Users/guest-1084 HTTP/1.1
Authorization: Bearer <provisioning-access-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "Replace", "path": "active", "value": false}
  ]
}
~~~

This example illustrates syntax only; not all IdPs/apps support SCIM or this operation. Systems must authenticate SCIM clients, restrict rights per partner/tenant, reconcile responses, and handle retries on sync failures.

**SCIM differs from SSO.** SCIM updates user/group records; OIDC/SAML handles authentication; RBAC/ABAC decides permissions. SCIM setting `active=false` does not guarantee all app sessions or issued access tokens are killed instantaneously.

### 6.3. Which source is the source of truth?

Assign ownership for each attribute:

| Attribute | Typically appropriate owner |
|---|---|
| Does person B still belong to organization B | B's IdP/HR or B-authorized admin contact |
| Is the A–B relationship/contract still valid | Partner/contract management system and A's owner |
| Which projects at A can person B access | Sponsor/resource owner and A's IAM |
| Which sessions has user used in app A | Application/session manager A |
| Actual permissions in a target application | The application itself and integrated IAM |

Do not let a B-modifiable attribute decide all permissions at A. When signals from B are missing or delayed, access expirations and access reviews at A become vital safeguards.

## 7. Authorizing guests: RBAC, ABAC, and tenant isolation

**Having a guest record does not mean permissions have been granted.** After authentication and identity linking, A must still determine what the guest can do on the exact requested resource.

### 7.1. Task-based RBAC

**Role-Based Access Control (RBAC)** groups designed permissions into roles:

| Illustrative role | Primary permissions | Mandatory limits |
|---|---|---|
| `guest_document_reader` | Read shared documents | Specific project and documents |
| `guest_project_commenter` | Read and comment | Cannot change owners or re-share arbitrarily |
| `guest_support_viewer` | View assigned tickets | Contract-scoped tenant and tickets |
| `guest_auditor_readonly` | Read audit evidence | Approved timeframe and data scope |
| `guest_project_editor` | Edit project content | Resource owner approval, access expiry |
| `guest_privileged_support` | Sensitive support actions | Temporary elevation via PAM/JIT when needed |

Avoid creating a generic "guest" role allowing access across all systems. Roles describe action capabilities; **memberships and grants** must describe organization, tenant, project, data, time, and context.

### 7.2. ABAC adds access conditions

**Attribute-Based Access Control (ABAC)** can evaluate guest status, external org, sponsor, project, data classification level, environment, working hours, or strong auth requirements. A simple policy:

~~~text
authorize(guest, action, resource, context):
    if not context.authentication_valid: DENY
    if guest.status != "active": DENY

    partner = lookup_partner(guest.partner_id)
    if partner.status != "active": DENY

    membership = lookup_membership(guest.id, resource.tenant_id)
    if membership is missing or membership.status != "active": DENY
    if now >= membership.expires_at: DENY

    grant = lookup_grant(guest.id, resource.id)
    if grant is missing: DENY
    if now >= grant.expires_at: DENY
    if action not in grant.allowed_actions: DENY
    if resource.project_id != grant.project_id: DENY
    if resource.tenant_id != grant.tenant_id: DENY
    if not satisfies_data_policy(guest, resource, context): DENY

    ALLOW
~~~

This is pseudocode to clarify policy, not a specific engine's syntax. In practice, specify trusted attribute sources, status propagation, and cache/authorization fallback when IAM is unavailable.

### 7.3. Preventing cross-tenant access

Suppose guest U of B has `document_reader` role for project P42. If the backend only checks the role and accepts a document ID from the URL, U can swap IDs to view C's documents. This is an object-level authorization flaw.

To avoid this, **the backend must verify the document truly belongs to the tenant/project granted to U**. Hiding menus or filtering lists only on the frontend does not protect the API. Data query filters should bind to a trusted tenant context from the session and authorization result, rather than using a caller-supplied `tenant_id` directly.

### 7.4. Guests across multiple groups and projects

A guest may belong to multiple groups at A or use multiple linked accounts. Effective permissions should be determined per **membership and resource context**; never blindly sum permissions across two different partners/tenants. When removing a guest from P42, P42 grants must expire even while the person remains validly in P51.

One group or invitation can grant permissions indirectly across multiple applications. To avoid leftover permissions, the system must know **which source issued the grant** and which resources received it. Exercise particular caution with large groups holding sensitive data permissions.

## 8. Mover: changing a guest's roles and relationships

**Mover** occurs when a guest changes projects, receives elevated permissions, switches sponsors, changes organizations, changes IdP, or alters data-usage purpose. IAM must compare old permissions against new ones and re-evaluate all conditions.

| Mover event | Questions to answer | Appropriate handling |
|---|---|---|
| Guest moves from P42 to P51 | Are P42 permissions still needed? | Remove P42 grant, approve and grant P51 |
| Guest receives editor permission | Does resource owner approve elevation? | Approve new permission, time-bound and logged |
| Sponsor A transfers roles | Who assumes responsibility for the guest? | Hand over sponsor and review permissions |
| Partner B changes IdP | Is the guest still the exact invited person? | Account linking via verification procedure |
| User email changes | Is the original subject stable? | Update attribute via trusted source |
| Contract narrows scope | Which resources are no longer permitted? | Revoke grants outside new scope |
| Guest transitions from consultant to internal employee | Should account type, permissions, and lifecycle change? | Evaluate separately under HR/IAM, do not auto-inherit permissions |
| Guest added to a new group | Does the group grant rights beyond initial invitation intent? | Control group mapping and resource scope |

### 8.1. Avoiding permission accumulation

Example: U of B starts as P42 viewer, then moves to P51 editor. If the system only adds the P51 role, U can still read P42. That is **residual access** formed by an incomplete Mover. Proper workflow:

1. Identify U's current roles and grants across all relevant systems.
2. Evaluate the new assignment and approve necessary permissions in P51.
3. Revoke invalid P42 grants, including groups and direct shares.
4. Apply time-bound P51 permissions and verify backend authorization.
5. Record before/after permissions, reason, sponsor, and execution outcome.

### 8.2. Changing IdP or login method

If U moves from old IdP B to new IdP B, the system may observe a **different issuer/subject**. Never automatically merge the new guest with the old guest by email. Confirm the change from a trusted source, vet identity linking, check which grants continue, and remove old bindings/auth sources on schedule.

Changing authentication methods must not create opportunities for **account takeover** or accidentally restore previously revoked permissions.

## 9. Leaver: deactivating guests and revoking actual permissions

Leaver can stem from B's employee resigning, contract expiry, project completion, sponsor revoking the invitation, overdue review, or security incident. Many of these signals originate outside A's internal HR, making coordination of **expiry, owner review, and partner events** necessary.

### 9.1. Three revocation scopes

| Scope | Desired outcome |
|---|---|
| Revoke a single guest membership | Guest loses access to that project/tenant while keeping other valid permissions |
| Revoke the entire guest | Guest is no longer permitted to access A's resources via the local account |
| Offboard an entire partner/vendor | All dependent guests, workloads, groups, trusts, and grants are processed |

When only one project ends, deleting the guest identity is unnecessary if they still hold valid rights in another project. When the entire relationship ends, every permission originating from that relationship must be located.

### 9.2. Leaver workflow

1. **Verify signal:** receive event from sponsor, vendor/partner manager, contract system, IdP, SCIM, review, or incident response; confirm scope and effective timestamp.
2. **Block new access:** place guest, membership, or partner relationship into revoked/suspended state so new authorization decisions deny.
3. **Remove grants and shares:** groups, roles, project memberships, in-app ACLs, document view rights, SaaS shares, and related delegations.
4. **Invalidate sessions:** end application sessions and refresh tokens where supported; check revocation capability or remaining lifetime of access tokens.
5. **Check other credentials:** user-bound tokens/API keys, PAM sessions, guest-derived credentials; separate machine accounts requiring independent offboarding.
6. **Prevent permission recreation:** ensure JIT/SCIM/old invitations cannot auto-reactivate revoked accounts; restrict restoration rights.
7. **Reconcile target systems:** confirm the guest retains no permissions in relevant resources; record failed systems and remediation measures.
8. **Preserve data and evidence per policy:** accounts may be disabled first and deleted/anonymized later; never strip required audit trails.

### 9.3. Why disabling at the IdP alone is not enough

If IdP B locks U, application A may still hold **its own login sessions**, refresh tokens, short- or long-lived access tokens, in-app groups, and direct document shares. In particular, already-issued JWTs may remain accepted by APIs until expiration if the resource server lacks status checks or revocation mechanisms.

Therefore distinguish:

| State layer | Question to check |
|---|---|
| Home IdP | Does B still allow U to perform new authentications? |
| Guest principal at A | Does A still accept U as an active guest? |
| Memberships and grants | On which projects/objects does U still have rights? |
| Sessions and tokens | Are sessions/refresh tokens revoked? How long are access tokens valid? |
| Downstream apps | Do SaaS, repositories, APIs, or file shares still hold standalone rights? |

No single "disable guest" button guarantees every external component automatically updates state without corresponding integration and testing.

### 9.4. Handling account deletion

**Disable, revoke access, and delete are different operations.** Disabling can block logins, yet grants still need removal. Deleting can erase the local record yet still miss API keys or external shares. Deletion must also weigh audit history retention requirements, personal data, and retention windows.

Once a guest has been offboarded, a re-invite request requires a **new approval workflow**, especially avoiding automatically restoring old grants solely due to the same email address.

## 10. MFA, Conditional Access, and protecting guest sessions

Guests may arrive from devices, networks, and IdPs outside A's administrative control. Access policies should rely on **resource risk and authentication assurance**, not merely whether an account is tagged as guest.

### Applicable controls

- **Appropriate MFA:** especially for sensitive data and privileges; prioritize phishing-resistant methods where feasible.
- **Verified federation trust:** issuer, signature, audience, token lifetime, and authentication claims must be validated per protocol.
- **Step-up authentication:** require stronger authentication when accessing sensitive resources if the system and IdP support it.
- **Device posture:** inspect device compliance signals when a trusted source exists; do not assume all external devices are managed by A.
- **Session limits:** TTL, idle timeout, re-authentication, and risk-based session termination.
- **Anomaly monitoring:** logins from unusual sources, device changes, spikes in authorization denials, or anomalous data operations.
- **Least privilege and deny by default:** deny per policy when trusted guest/membership state is missing.

In some B2B setups, organization A may choose to trust certain MFA claims from a partner IdP. This must be a **controlled trust decision** with agreed claim semantics and operations, rather than trusting arbitrary group names or externally asserted strings.

### Session lifetime and permission lifetime differ

Example: guest U has approved access through Dec 31, while a login session has an 8-hour TTL. If the sponsor revokes access on Dec 20, **a still-valid session is no reason to continue allowing access**. The backend needs to evaluate current status/grants appropriately; sessions need a way to be invalidated when permissions are revoked.

Similarly, a 48-hour invitation validity does not mean accepted access lasts only 48 hours. Distinguish **invitation validity**, **account validity**, **grant validity**, **session lifetime**, and **access-token lifetime**.

## 11. Access review and handling orphan guests

For guests, **access reviews** are particularly critical because no internal HR system reliably tracks all external personnel changes.

Reviewers at A should answer:

1. Does this person still belong to the approved organization/project?
2. Does the sponsor still work at A and hold valid accountability?
3. Which specific resources does the guest still need to view, and is the role overly broad?
4. Are the contract, project, and data-sharing purpose still valid?
5. Are there long-unused, expired, or unredeemed-invitation guests?
6. Are there special privileges, shared groups, app permissions, or unreconciled downstream rights?
7. Are any tokens, service accounts, or robots being run under a personal guest account?

### When the sponsor leaves the organization

If a guest's sponsor resigns, IAM should not leave the guest record ownerless indefinitely. Options include:

1. Transferring ownership to a confirmed new accountable person;
2. Requiring the new sponsor to reconfirm business need and permission scope;
3. Suspending sensitive rights or rights not re-approved on time;
4. Revoking when no accountable owner or access purpose remains.

Review cadence depends on risk. A guest granted production maintenance rights requires tighter control than someone merely reading public docs during a brief collaboration. Beyond periodic reviews, Movers and security incidents must trigger policy-based reviews.

### An inactive guest is not necessarily harmless

An account with no logins for six months may still hold groups, tokens, or sensitive shares. **Last sign-in** is only one signal; revocation decisions must also weigh contracts, owners, permissions, target apps, and existing access paths.

## 12. Audit and reconciliation: proving permissions were handled

Guest account auditing must record both **account lifecycle** and **permission lifecycle**. Login logs alone cannot answer why an outsider had rights or whether permissions were fully revoked.

| Event group | Data required |
|---|---|
| Invite request and approval | Invitation ID, requester, sponsor, resource owner, reason, scope, expiry |
| Invitation redemption | Guest ID, authentication source, linked subject, outcome, timestamp |
| Create/modify guest | Before–after state, operation source, correlation ID |
| Grant/change/remove grant | Group/role, tenant, project, resource, approver, timestamp |
| Application access | Principal, resource, action, allow/deny, needed access source |
| Review | Reviewer, keep/remove decision, evidence, new review due date |
| Leaver | Input event, target systems, revocation status, open errors |
| Federation/SCIM change | Issuer, provisioning source, changed keys/config, approver |

Illustrative log example for a revocation:

~~~json
{
  "event_type": "guest.grant.revoked",
  "timestamp": "2026-11-23T08:00:00Z",
  "guest_id": "G-1084",
  "partner_id": "partner-B",
  "resource": "project-P42",
  "role": "document_reader",
  "reason": "project_finished",
  "requested_by": "sponsor-A-17",
  "result": "applied",
  "correlation_id": "revocation-82f3"
}
~~~

Logs should use internal identifiers or appropriate references, minimize stored personal data, restrict viewers, guarantee integrity, and enforce policy retention. **Do not store passwords, private keys, session cookies, or usable access tokens in audit logs.**

### 12.1. Desired state and actual state

**Desired state**: Per contract, sponsor, and approved grants, guest U only retains view permissions on P51. **Actual state**: A document app still keeps previously directly granted P42 read access. Checking IAM alone could lead the organization to falsely conclude revocation is complete.

A reconciliation workflow:

~~~text
for each guest in external_identity_registry:
    desired = calculate_approved_access(
        guest.status, guest.memberships,
        valid_contracts, approved_grants
    )
    actual = discover_access_from_target_systems(guest.id)
    differences = compare(desired, actual)

    if differences:
        notify_owner(guest.sponsor_id, differences)
        remediate(differences)
        verify_revocation_or_approved_exception()
~~~

This is pseudocode, because not every application provides a permission management API. For systems unable to export permissions automatically, suitable alternative checks are required, explicitly noting unverified scope.

### 12.2. Metrics to monitor

- **Expired guests still active:** detects permissions not closed on schedule.
- **Guests without a valid sponsor:** detects orphan accounts.
- **Overdue pending invitations:** unused invitations not yet invalidated.
- **Grants not reviewed on schedule:** reduces privilege-accumulation risk.
- **Time to revoke access:** from Leaver receipt until target systems confirm revocation.
- **SCIM/JIT errors and downstream permission drift:** evaluates automation reliability.
- **Guests with sensitive/privileged access:** measures high-risk group needing tight control.

No single time threshold fits every guest. Systems must set SLAs and review cadences based on data sensitivity, privilege level, contracts, and operational requirements.

## 13. Special cases

### 13.1. One person with multiple guest records

The same person may be invited to two tenants, two projects, or via two authentication methods. Not every pair of records with matching emails is a duplicate identity. Verify issuer/subject, creation source, sponsor, and project relationship before merging. Improper merging can accidentally give the user the **union of permissions** from two separate accounts.

### 13.2. Guests with directly shared documents

Beyond formal groups/roles, a system might allow users to share documents individually with a guest. On Leaver, reconcile **direct shares**, ACLs, external links, and app-specific groups too. Removing only IAM groups may leave directly granted rights intact.

### 13.3. Guests working for multiple partners

A consultant may work simultaneously for B and C. The system must explicitly represent which context the guest acts in, which partner and tenant it belongs to, and which sponsor approved it. Never carry permissions from B over to C just because the principal is the same person.

### 13.4. Guests needing temporary special privileges

An external engineer needs to perform production maintenance per ticket. Consider **Privileged Access Management (PAM)** or session-based **Just-in-Time elevation**: strong authentication, time-bound approval, specific scope, and audit trail. The guest can retain normal ticket-viewing rights after the production privilege expires.

### 13.5. Loss of login access at external IdP

If IdP B suffers an outage, do not "patch" it by attaching an unverified email account to a guest holding sensitive permissions. Recovery options require vetting, identity binding, permission limits, and auditing. When sensitive access requests cannot be verified, policy should deny safely.

### 13.6. Transitioning from guest to internal employee

When an outsider is hired as an employee, the organization must apply HR's Joiner flow, verify the new identity source, and evaluate permissions by internal role. Merely flipping a label from guest to member can leave old project permissions behind in violation of least privilege. If the platform supports conversion, controlled mapping and permission revocation/re-granting are required.

### 13.7. Using a guest as a service account

Occasionally a team uses person B's guest account to run scripts, cron jobs, or API integrations. This is error-prone: passwords/MFA belong to a human, permissions are hard to audit, and when B leaves, the job either breaks or gets retained indefinitely.

Move machine tasks to a **dedicated workload identity/service account** with an owner, credentials managed in a secret manager, least-privilege scope, rotation, and a lifecycle bound to the application/contract. The human keeps a separate guest for interactive work.

## 14. Practical scenario: collaborating with audit specialists

Company A invites two specialists from Company B to examine records of project P42 for 45 days. A has a document portal, a status dashboard, and a ticket-tracking application.

| Day | Event | Appropriate IAM action |
|---|---|---|
| 1 | Sponsor A needs two people to view P42 records | Verify relationship B, submit request, approve resources, scope, and 45-day expiry |
| 2 | Two invitations sent | Time-limited invite, bound to project and intended identity |
| 3 | User U redeems invitation | Authenticate via IdP B, verify identifier, create guest record G-1084 |
| 3 | User V has not responded | Keep pending state, grant no resource permissions yet |
| 10 | U needs additional P42 dashboard view permission | Resource owner approves grant for the exact project and logs audit |
| 20 | B reports V is no longer participating | Revoke pending invitation, prevent old link from activating access |
| 25 | U transfers to project P51 | Remove unneeded P42 rights, approve new P51 rights |
| 35 | Sponsor A changes role | Hand over guest ownership, review role and access expiry |
| 45 | Audit contract ends | Revoke all grants under that relationship, handle sessions, and reconcile |

### Testing after invitation redemption

**Valid case:** U is approved, has an active guest, valid ID token verification, active P42 `document_reader` grant, document belongs to P42. Resource server allows reading.

**Wrong-tenant case:** U swaps the document ID to P99 belonging to partner C. Despite valid SSO login and `document_reader` role, the API denies because the resource is outside the grant.

**Mover case:** After U moves to P51, an old P42 document URL remains in email. The backend continues denying P42 because the grant was removed, even if the old URL still renders the UI shell.

**Incomplete Leaver case:** A disables guest G-1084, yet in a SaaS application U remains in a direct-share ACL. Reconciliation catches the ACL and asks the app owner to remediate and re-verify.

### Takeaways from the scenario

The existence of an invitation, a guest record, app permissions, and active sessions are separate states. A high-quality workflow connects them into an **evidence chain from business need to actual permission revocation**.

## 15. Common mistakes and how to avoid them

| Mistake | Risk | Mitigation |
|---|---|---|
| Invite by email and auto-grant full permissions | Anyone receiving the invite gets excessive access | Identity verification, sponsor, approval, and least privilege |
| Using email as identity key | Email changes/reuse mis-link people | Stable external subject + issuer |
| Setting no expiry for guests | Orphan accounts after contract | Expiry, auto-review, and recertification |
| Keeping invitations never-expiring | Old invite links can be abused | Invite expiry, revocation mechanism, proper binding |
| Letting all same-domain users claim rights | Outsiders outside project get unauthorized access | Per-individual, scoped invitations/grants |
| Blindly trusting roles/groups from IdP B | Partner can self-elevate at A | Mapping managed by A's resource owner/IAM |
| Viewer role without tenant/object binding | Cross-data reading | Backend authorization by resource |
| Forgetting to update sponsor | Nobody accountable for reviews | Ownership transfer and suspension when needed |
| Only disabling home IdP | Sessions and grants at A stay active | Session revocation and downstream deprovisioning |
| Deleting guest record before revoking ACLs | Loses link to find leftover rights | Revoke, verify, and retain trail before deletion |
| Sharing one guest across multiple people | Cannot attribute individuals | Individual accounts, MFA, per-principal audit |
| Using human guest for automated APIs | Machine credentials and rights lack proper lifecycle | Dedicated workload/service identity |
| Restoring old guest by email | Resurrects revoked permissions | New onboarding and approval |

## 16. Troubleshooting guest accounts

When a user reports being unable to access, determine whether the failure is in **invitation, authentication, identity linking, provisioning, authorization**, or **session**.

| Symptom | Possible cause | Check |
|---|---|---|
| Invitation not received | Wrong contact address, mail blocked, invitation not issued | Invite request and delivery status |
| Invitation reports expired | Redeemed too late or invitation was canceled | Validity, sponsor, and re-invite request |
| Redeemed invite creates a different guest | Changed issuer/subject or wrong account during login | Account linking and authentication source |
| Login denied | Wrong issuer/audience/signature or MFA conditions | Federation trust and security policy |
| Login succeeds but app missing | Missing membership/grant or guest still pending | Local principal, approval, role, and scope |
| Enters app yet cannot read documents | Document outside tenant/project or grant expired | Resource ownership, role, expiry |
| Guest locked yet session still active | Session not invalidated or token not expired | Session manager and resource-server validation |
| Resigned user still in groups | SCIM/deprovision error or manually created rights | Sync logs, group mapping, and reconciliation |
| Guest has no sponsor | Sponsor left company or owner not handed over | Ownership transfer and access review |
| Re-invited guest gets old permissions | Restore workflow auto-carries old grants | Revocation history, re-approval, and grant migration |

**Do not bypass signature/token checks or grant temporary admin just to troubleshoot login errors.** When authentication evidence or authorization is missing, verify configuration and bring the system back into policy compliance.

## 17. Guest lifecycle implementation checklist

### Identity and invitation

- [ ] Guest has a stable ID, verified identity source, and clear owner/sponsor.
- [ ] Invitation includes request, justification, scope, approver, and expiration.
- [ ] Redemption binds recipient to a trusted external subject; invitations can be revoked.
- [ ] OIDC or SAML IdP/SSO is configured and validates issuer, audience, signature, and protocol conditions.
- [ ] Guests created via JIT/SCIM do not auto-grant broad access without approval.

### Authorization and operations

- [ ] Roles, groups, and grants are bounded by tenant, project, resource, action, and time.
- [ ] Backend enforces RBAC/ABAC with object ownership; deny by default when conditions are missing.
- [ ] Risk-appropriate MFA/access conditions and application session management exist.
- [ ] Mover workflow removes old permissions and approves new permissions.
- [ ] Sponsor handover, inactive guest handling, and access review processes exist.
- [ ] Privileged guest access is granted only per task and duration, considering PAM/JIT.

### Leaver and verification

- [ ] Leaver has trusted event sources and sensitivity-aligned SLAs.
- [ ] Revokes guest/memberships/grants, sessions/tokens where supported, and downstream permissions.
- [ ] SCIM/JIT/invitations do not accidentally reactivate permissions after revocation.
- [ ] Related service accounts and workloads are managed separately with owners.
- [ ] Audit logs and reconciliation prove actual permissions were handled.
- [ ] Post-offboarding retention and personal data handling follow policy.

## 18. Self-check

**Question 1.** Someone accepted an invitation and the guest record is `active`. Do they automatically get permission to view all project data?

**Answer:** No. Active guest only reflects identity status; access also depends on grants, memberships, tenant/project scope, expiry, and resource-server policy.

**Question 2.** Why must invitation expiry and access permission expiry be managed separately?

**Answer:** Invitation expiry controls how long the recipient is allowed to complete the invite step; grant expiry controls how long they may use resources after acceptance.

**Question 3.** IdP B locked user U, yet U can still use application A via an already-open browser tab. What must be checked?

**Answer:** Sessions and tokens issued by A/related apps, guest and grant statuses at A, the resource server's ability to check revocation, and direct permissions at target applications.

**Question 4.** Guest U moves from P42 to P51. Is adding the P51 group sufficient?

**Answer:** No. You must evaluate and revoke P42 permissions no longer appropriate, approve P51, apply the new policy, and verify at the backend.

**Question 5.** Person B's old email is reissued to someone else. Should IAM attach the newcomer to the old guest?

**Answer:** Not automatically. Email is not an immutable identifier; verify the external subject and issuer, and perform controlled onboarding/linking.

**Question 6.** A guest holds the viewer role yet tries viewing a tenant C document. Why must permissions be checked at the API?

**Answer:** The viewer role does not specify which tenant owns a resource. The API must verify object ownership and the grant of the right membership, even when the UI hides links.

**Question 7.** SCIM already set a user to inactive—is access review still needed?

**Answer:** Yes. SCIM may sync incompletely, fail, or not reach sessions and rights in other apps; access reviews and reconciliation catch permissions that no longer have a justification.

**Question 8.** Should an engineer's guest account be used to run scheduled API jobs?

**Answer:** No. Machine tasks require workload/service identities with dedicated owners, credentials, and scopes, binding their lifecycle to integrations and contracts.

## Conclusion

**Guest accounts** bridge **external identities** and **access permissions at the resource-owning system**. Effective management requires verifying identity sources, accountable invitations, stable principal linking, **RBAC/ABAC** authorization scoped accurately by tenant/resource and time, while coordinating **IdP, SSO, SCIM, MFA, auditing, and access reviews**. By fully applying the **Joiner–Mover–Leaver** model, organizations control who is invited, who genuinely holds access, which permissions must change, and which must be verifiably revoked to reduce residual access.
