# Partner: Partner Subjects in Identity and Access Management

In Identity and Access Management (**IAM**), a **partner** is an external individual or organization with a formal collaborative relationship with the system-operating entity, such as a distributor, supplier, integrator, logistics partner, or co-delivery enterprise. When a partner needs to use a B2B portal, API, data, or internal applications, IAM must clearly determine **who belongs to which partner, what they are permitted to do, who sponsors them, and until when that access remains needed**.

Partners are a subject type in the **Subjects and Roles** chapter. This concept connects directly to identity lifecycle management (**Joiner–Mover–Leaver**): a partner begins collaboration, personnel or contract scope changes, and eventually the contract or access ends. Successful sign-in via **IdP/SSO** only verifies identity under the configured mechanism; permitting access to organizational data still requires **RBAC/ABAC**, resource scope controls, and periodic review.

## 1. Distinguishing Partner Organization, Partner Personnel, and Technical Accounts

| Entity | Example | What IAM Must Manage |
| --- | --- | --- |
| Partner organization | Logistics Company A | Partner ID, contract status, internal owner, data boundaries |
| Partner user | Delivery staff at Logistics A | Individual identity, partner relationship, role, MFA, end date |
| Internal sponsor | Contract management employee | Approve need, review permissions, and request revocation |
| Partner application | Logistics A's system calling APIs machine-to-machine | Workload identity/client, credentials, scope, access rights |
| Application account | User on B2B portal or API account | Provisioning state, entitlements, and audit trail |

**A partner organization is not synonymous with an individual identity.** One enterprise can have many users, each with distinct permissions. Conversely, one person may collaborate with multiple organizations under different relationships; systems must decide how to isolate access contexts to prevent using a permission from relationship A to read data belonging to relationship B.

Similarly, a **partner service account** must not be treated like a partner employee's account. Workloads have different owners, lifecycles, authentication methods, and usage limits than human identities.

## 2. Identity Model and Partner Scope

A minimal model should describe:

- **Partner organization:** unique partner ID, relationship status, start/end dates, accountable internal unit.
- **Partner membership:** which organization the user belongs to, sponsored or confirmed by whom, from which date to which date.
- **Partner subject:** stable identity ID, authentication method, status, link to IdP or application account.
- **Role and entitlement:** permitted business operations, project/order/customer scope, temporary permissions.
- **Audit and review:** grant decisions, review dates, access events, and revocation outcomes at target applications.

Illustrative example structure (not a standard SCIM or IdP schema):

```json
{
  "subjectId": "partner-user-317",
  "subjectType": "human",
  "partnerId": "logistics-a",
  "membershipStatus": "active",
  "sponsorId": "employee-204",
  "validUntil": "2027-03-31",
  "roles": ["shipment-viewer"],
  "allowedProjects": ["project-north"],
  "idpIssuer": "https://login.partner.example",
  "externalSubjectId": "user-9837"
}
```

Here, the application's `subjectId` is an internal ID; `externalSubjectId` only has meaning within the context of the issuer `idpIssuer`. Do not rely solely on email for unique identification: email can change, be reused, or collide across different identity systems.

When a partner has multiple subsidiaries, projects, or legal entities, clearly define authorization boundaries by **tenant**, organization, contract, and dataset. Merely tagging an account as "partner" is not enough.

## 3. Three Ways to Manage Partner Authentication

### 3.1 Accounts Issued by the System-Operating Organization

Partner accounts are created directly in an IdP or portal managed by the organization. This gives direct control over authentication policies, yet the organization must run its own processes for verification, credential resets, locking accounts, and handling partner employee departures.

### 3.2 Identity Federation

Partners sign in using their own IdP via an appropriate federation protocol such as **OpenID Connect (OIDC)** or **SAML**. The receiving system accepts authentication assertions while independently determining the corresponding internal account, contract status, and permissions on its resources.

For example, the partner's IdP confirms that employee Binh logged in. The B2B portal must still verify that Binh is linked to Logistics A, the relationship remains valid, and the `shipment-viewer` role covers only Logistics A's shipments.

### 3.3 Provisioning and Lifecycle Synchronization

When supported by both sides, **SCIM** or connectors can create, update, and disable users and groups across systems. However, federated SSO **does not automatically** imply SCIM; disabling an account in the source IdP does not guarantee immediate removal of all local accounts or sessions in the target application.

| Option | Main Advantage | Control Points Required |
| --- | --- | --- |
| Local accounts | Direct control over authentication and user management | Support overhead, detecting departures at the partner |
| Federation SSO | Partner uses existing IdP, fewer separate accounts/passwords | Trusting issuer, identity mapping, revoking internal sessions and permissions |
| SCIM/connector | Automates account/group changes | Source data, sync latency, deprovisioning errors, and reconciliation |

These options can be combined depending on architecture and trust agreements between the two organizations.

## 4. Joiner–Mover–Leaver for Partners

Partners have **two coupled lifecycles**: the lifecycle of the inter-organizational partnership and the lifecycle of each person/workload with access. Ending a contract may require revoking **all** members and applications belonging to that relationship; a single partner employee leaving only requires handling that individual's identity and linked permissions.

```mermaid
flowchart TD
    A[Contract and sponsor verified] --> B[Joiner: create membership / account]
    B --> C[Grant permissions by role and scope]
    C --> D[Review and reconcile]
    D --> E{Any changes?}
    E -->|Role, project, contract| F[Mover: adjust and revoke old permissions]
    F --> D
    E -->|Relationship ends| G[Leaver: lock, revoke, disable]
    G --> H[Verify each target system]
```

### Joiner: Onboarding the Partner and Authorized Personnel

1. Verify the partner has a valid relationship, contract scope, and internal sponsor.
2. Identify the partner's users or workloads, identity verification method, and authoritative data source.
3. Create a membership with an effective date, expiration date, organization/project scope, and required roles.
4. Configure appropriate authentication, potentially including SSO federation and risk-based MFA.
5. Provision accounts/groups to relevant applications; verify that actual permissions match the approved scope.

Example: partner Logistics A has a shipping contract in the Northern region. An employee is granted permission to view the status of **Northern-region orders belonging to Logistics A**, and cannot view other carriers' data or edit payment details.

### Mover: Changes in Personnel, Duties, and Contract Scope

A member may move from operations to reconciliation, change projects, or switch partner companies. IAM must review old entitlements, update attributes, resource limits, and new permissions. Permissions granted for an old project should not automatically continue existing.

If Logistics A adds a Central-region project, expanding scope must come from recorded contract terms and approvals; do not change every member's role to "full access" merely because the partner gained another project.

### Leaver: Individual or Entire Partner Ends Access

When a partner employee departs, a workload stops running, or a contract expires:

- Disable memberships and accounts within the terminated scope.
- Revoke related roles, groups, local permissions, API keys, and credentials.
- Handle active sessions, refresh tokens, and unexpired tokens according to target system capabilities.
- Reconcile orphaned accounts and applications that do not support automated revocation.
- Revoke or transfer resource ownership; retain evidence per policy.

Do not treat **"SCIM disable command sent"** as proof that permissions have lost effect. Inspect target applications and the remaining validity of tokens that cannot be revoked immediately.

## 5. RBAC, ABAC, and Partner Data Isolation

**RBAC** is useful for standardizing functions: `shipment-viewer` views waybills, `invoice-submitter` submits billing documents, `partner-admin` can manage members within an assigned scope. **ABAC** adds context such as `partnerId`, `projectId`, contract status, data type, or session assurance level.

An illustrative policy example:

```text
ALLOW read_shipment IF
    subject.type == "human"
    AND subject.partner_membership_status == "active"
    AND subject.partner_contract_status == "active"
    AND "shipment-viewer" IN subject.roles
    AND resource.partner_id == subject.partner_id
    AND resource.project_id IN subject.allowed_project_ids
    AND action == "read"
ELSE DENY
```

This is **pseudocode**, not the default syntax of an IAM product. Checking `partner_id` must be enforced server-side/at the API based on verified data; do not trust a `partnerId` value sent by the browser to decide authorization.

In particular, prevent **cross-tenant data exposure**: partner A knowing partner B's order ID must still not be able to view that order. Access control must be enforced on **each individual resource**, not just by hiding UI buttons or filtering lists in the frontend.

## 6. Managing Delegation and Partner Admin Accounts

Some organizations allow a `partner-admin` to invite users or adjust roles within the partner's scope. These administrative rights must have clear boundaries:

- Operate only on accounts belonging to the assigned organization or tenant.
- Do not self-grant roles exceeding what the system-operating organization permits.
- Require additional approval mechanisms for sensitive permissions or broader data scope.
- Revoke or transfer admin rights when the responsible person changes roles.
- Log for audit who invited whom, who approved, which permissions were granted, and until when.

If a partner application calls an API on behalf of a user, it may be necessary to distinguish the **calling application** from the **represented user**, then verify both the application's permissions and the user's delegation scope. Workload tokens should not implicitly carry all permissions of partner users.

## 7. Auditing, Review, and Reducing Residual Access

Partner access carries specific risks: the organization does not directly manage partner staffing changes, data spans multiple applications, permissions expand with contracts, and integration credentials are used long-term.

A control program should include:

1. **Sponsor ownership:** every partner relationship, account, and workload has an active accountable point of contact.
2. **Expiration by default:** temporary access and memberships expire with the contract or approval period; renewal requires confirming need.
3. **Access certification:** review users, roles, privileged permissions, and data scopes periodically as well as upon Mover/Leaver events.
4. **Reconciliation:** compare partner/IdP data against actual permissions in portals, legacy apps, and API systems.
5. **Revocation verification:** measure from receiving a termination event until access is actually blocked at the target application.
6. **Auditability:** record partner ID, subject, resource, action, allow/deny result, and policy basis; do not log passwords, API keys, or raw tokens.

Tracked metrics may include the number of partner accounts lacking a sponsor, overdue memberships, permissions untied to a contract, applications with incomplete deprovisioning, and denied tenant-boundary violation attempts.

## 8. Practice Scenarios

**Scenario A – Partner employee leaves:** The partner's IdP locks the account, yet the B2B portal still holds an old session. Can you conclude all permissions are revoked? **No.** Tokens/sessions and local portal permissions must be checked, and the deprovisioning mechanism verified.

**Scenario B – Contract expansion:** Logistics A takes on an additional project, but only one approved team participates. Should access automatically open for all Logistics A employees? **No.** Update project scope and memberships or attributes only for eligible personnel.

**Scenario C – Partner A sends partner B's data ID:** Should the portal return the data if the user holds the `shipment-viewer` role? **No.** Roles must be combined with resource ownership and tenant context checks.

**Scenario D – Contract termination:** The organization disables user accounts yet forgets an integrated application's client credentials. Is Leaver complete? **No.** Both human identities and service/workload identities associated with the contract must be reviewed and revoked.

## Key Takeaways

A **Partner** in IAM is an external subject bound to a business relationship, a sponsor, and a defined permission scope. Good management links **partner – individual/workload – account – role – resource – contract**, uses **IdP/SSO** for authentication, **SCIM** or connectors for lifecycle sync, **RBAC/ABAC** for resource control, and **Joiner–Mover–Leaver** to grant, review, and revoke access. The essence is preventing partners from accessing beyond their assigned scope and proving access becomes invalid when collaboration ends.
