# Impersonation with Control and Traceability Requirements

Impersonation allows an authorized administrator to start a working session under the identity of another user. In a centralized identity platform like Keycloak, it is a powerful tool for user support and troubleshooting authorization bugs. At the same time, it creates a privileged path: support staff can enter applications with the target user's permissions without knowing their password.

Because Keycloak serves multiple clients, OIDC/SAML protocols, and potentially multiple tenants, the impact of impersonation reaches well beyond the user management screen. Designs must answer three recurring questions: **who may act on behalf of whom, what may they do, and what evidence proves it**.

After this lesson, learners can:

- Distinguish impersonation from normal login and other delegation mechanisms.
- Design administrative permissions and target-user scopes using least privilege.
- Build support workflows with time limits, tenant boundaries, and prohibited actions.
- Correlate events across Keycloak, approval workflows, and applications to trace the real actor.
- Handle active sessions, misuse incidents, and audit requirements.

## 1. Understand the True Identity of an Impersonation Session

Suppose support agent `support-anna` needs to investigate why `user-minh` cannot open a reports page. After impersonating, applications may receive a login session carrying `user-minh`'s identity, along with that user's roles, groups, and profile info.

That does not mean Minh just entered a password, completed MFA, or consented to Anna performing every transaction. The basis for the session is Anna's administrative privilege. If applications only inspect the target user's identity, they may be unable to tell a support session apart from a session Minh started directly.

| Aspect | Normal User Login | Impersonation Session |
|---|---|---|
| Actual human operator | Usually the user themselves | Administrator or support agent |
| Business identity at application | The logged-in user | Usually the target user |
| Authentication evidence | Login flow configured for user | Admin privilege and session authorizing impersonation |
| Permissions at application | User's permissions per app policy | May equal target user's full rights unless app adds restrictions |
| Audit accountability | Ties session to user | Must preserve both real actor and target user |

A session may successfully authenticate yet still be barred from financial actions, security setting changes, or bulk exports. Identifying the principal and authorizing actions remain two distinct decisions.

### Do Not Conflate with Other Mechanisms

- **Business delegation:** a user actively grants someone else permission to perform certain tasks. Applications can record "Anna acting for Minh," with scope and expiration. Admin impersonation does not automatically provide this business delegation model.
- **Service accounts:** machine identities for automated jobs. Never use impersonation to disguise automated processes under a human user's name.
- **Token exchange:** token-exchange mechanisms have rules and capabilities dependent on configuration, version, and flow type. Do not assume token exchange, Admin Console impersonation, and token actor/subject claims share identical semantics.
- **Password resets:** changing a user's authentication credential. There is no need to reset passwords or ask users for OTPs just to provide support via impersonation.

For tasks such as inspecting roles, groups, or profile attributes, checking configuration and logs may already suffice. Use impersonation only when observing real behavior under the target user's permissions is necessary.

## 2. Trust Boundaries and Blast Radius

An impersonation event spans multiple systems:

```mermaid
sequenceDiagram
    participant S as Support Agent
    participant P as Support & Approval Workflow
    participant K as Keycloak
    participant A as Business Application
    participant L as Centralized Evidence Store
    S->>P: Request with ticket, tenant, and target user
    P->>P: Check scope, approval, time window
    S->>K: Trigger impersonation with granted permission
    K-->>L: Enabled auth and admin events
    K-->>S: Establish session as target user
    S->>A: Open application using support session
    A->>A: Enforce permissions and action restrictions
    A-->>L: Log target user and trusted support context
    S->>P: Finish and confirm session closure
    P-->>L: Store outcome and correlate evidence
```

The diagram illustrates the control architecture to build. It does not mean Keycloak ships out of the box with approval gates, ticketing, read-only modes, or forwarding of the real actor to every application.

Separate the following boundaries:

1. **Administrative permissions in Keycloak:** who may invoke impersonation and against which target users.
2. **SSO sessions:** which clients the created session can log into.
3. **Permissions at applications/APIs:** what the target user may do and whether apps recognize support sessions.
4. **Data and tenants:** roles, groups, tenant attributes, and data filters governing visible records.
5. **Evidence:** who holds the link among admin, target user session, ticket, and resulting actions.

If you control only the Impersonate button while neglecting the other four boundaries, privileges can still leak into out-of-scope data or actions.

## 3. Grant Impersonation Permissions Under Least Privilege

### Administrative Rights Are a Separate Permission Tier

In Keycloak's admin model, the `impersonation` role of the `realm-management` client is a sensitive privilege to scrutinize. Viewing or searching users may also be needed for Admin Console workflows, yet full user-management permissions should not be granted just for search convenience.

Fine-grained admin permissions may enable tighter administrative scoping in supported setups. Capabilities, permission/scope names, and evaluation precedence depend on the Keycloak version and active authorization model. Validate actual policies with test accounts before relying on them to protect a target user group.

A broad admin role like `realm-admin`, or equivalent rights inherited via composite roles, can nullify narrow restrictions you configured elsewhere. Therefore, effective permission audits must check:

- Roles directly assigned to the administrator.
- Roles inherited from groups and composite roles.
- Administrative permissions from management realms or higher-tier accounts.
- Active fine-grained admin permissions.
- Direct Admin REST API call paths outside the admin UI.

**Hiding a UI button is not access control.** The same user must be rejected when calling the API directly if they fall outside allowed scope.

### Separate Accounts and Responsibilities

A sound operational model often includes these roles. These are illustrative organizational roles, not built-in Keycloak role names.

| Operational Role | Necessary Permissions | Key Constraints |
|---|---|---|
| Tier-1 support agent | Read diagnostic info | No default impersonation |
| Escalated support agent | Impersonate per approved request | Exact tenant, exact target, short duration |
| Approver | Verify justification and scope | Cannot self-approve own requests |
| Auditor | Read redacted evidence | Cannot start impersonation sessions |
| Emergency account | Incident recovery per dedicated procedure | Monitored and reviewed post-use |

Use individual admin accounts protected by MFA with clear ownership. Shared accounts destroy attribution of who actually initiated a session. Never grant permanent impersonation rights to an entire helpdesk team when most tasks only need read access.

If a privileged access management system supports just-in-time grants, use it to grant and revoke rights on a schedule. When implemented outside Keycloak, log grant time, expiration, and revocation results; do not assume Keycloak includes this workflow natively.

### Target Users Requiring Special Protection

Policy should deny impersonation by default for the following accounts unless an explicit exception procedure applies:

- Realm or platform administrators.
- Emergency break-glass accounts and accounts with privileged data access.
- Internal infrastructure service or operations accounts.
- Locked accounts or accounts under active investigation, if policy forbids further access.
- Users outside the tenant assigned to the support agent.

Do not rely purely on naming conventions such as `admin-` prefixes or mutable group names. Constraints must rest on verifiable identifiers and effective permissions.

## 4. Controlling Tenants and Clients

### Tenants Separated by Realm

When each tenant has its own realm, bind support permissions to permitted realms. Never grant broad central admin rights simply for agent convenience when switching tenants.

Evidence must record both realm and user identifier. An identical `username` in two realms does not prove it is the same identity.

### Multiple Tenants in One Realm

If multiple tenants share a realm, tenant roles or groups do not automatically restrict Keycloak impersonation permissions. Application business permissions and Keycloak admin permissions live at two different layers.

Example: Anna belongs to group `support-tenant-a`; Minh belongs to tenant B. If Anna holds a broad impersonation role, Anna's group name does not stop Keycloak from letting her impersonate Minh. You must enforce admin policies that genuinely constrain target users, or adopt an architecture removing direct rights that bypass a support portal.

A support portal checking tenants while leaving staff with broad Admin REST API impersonation rights fails to establish a real boundary. Align controls where privilege is enforced, and test direct API calls.

### One User Can Open Multiple Applications

An SSO session under the target user's identity may grant access to whichever clients that user can use, depending on client settings and policies. Writing "assist with reporting app" in a ticket does not restrict the session to the reporting app.

If organizational policy demands a support session enter only one client, design and verify that constraint. A dedicated support flow or app-level authorization check may be needed. Do not treat token client scopes as the sole boundary across all apps an SSO session can reach.

## 5. Procedure for Running a Support Session

### Step 1: Establish Need and Initial Evidence

Tickets must specify the bug, tenant, application, target user, expected duration, and why impersonation is required. Prefer stable user identifiers over display name or email alone.

Before opening a session, check whether the error is already explainable by role mappings, groups, profile attributes, app policies, or logs from the user's login attempt. Impersonation does not reproduce every failure in the original login flow.

For instance, an error occurring only during federated IdP login, MFA prompts, or required actions may not appear during impersonation. "Support agent got in" does not prove the user's real login flow works normally.

### Step 2: Verify Operator and Approval

Require staff to use personal admin accounts authenticated with strong methods per policy. Verify approved scope including both tenant and target user.

Admin MFA protects the privilege escalation path. It does not prove the target user just completed MFA. Business systems must never infer user MFA completion merely because a session started successfully.

### Step 3: Prepare the Operating Environment

Use a browser profile dedicated to support to avoid mixing cookies across personal work, admin work, and target users. Opening a new tab typically shares the profile's cookie jar and therefore does not isolate sessions.

Depending on whether the admin and target user reside in the same realm, impersonation flows can replace or affect the active browser session. Agents must verify the current identity before every important action and re-authenticate as admin when needed. Do not assume two tabs represent two independent identities.

### Step 4: Create the Session and Verify Target

On versions providing this feature, authorized admins can use Impersonate in the Admin Console. The Admin REST API also provides a management resource of the form:

```http
POST /admin/realms/{realm}/users/{user-id}/impersonation
Authorization: Bearer <admin-access-token>
```

This is a sensitive administrative path. The example merely illustrates the resource, not an instruction to store tokens in scripts or build full backend integrations around it. Admin impersonation flows usually involve establishing browser sessions and redirects; do not assume responses return target-user access tokens usable like a standard token-issuing API.

Once the session starts, confirm at least realm, tenant, target user identifier, and open application. Never rely solely on display name, as multiple users may share names.

### Step 5: Operate Within Approved Scope

Perform the defined reproduction steps. Collect only evidence needed for support; avoid copying personal data or capturing full screenshots containing out-of-scope info.

When investigating permission bugs, do not edit roles or groups and immediately reuse the old session as a clean test. Permission changes may require a new session or token to take full effect. Record timestamps of changes and refresh context according to system design.

### Step 6: Close Session and Revoke Temporary Privileges

Terminate the target user's sessions within needed scope, close the support app session, and confirm temporary rights are revoked. Log support outcomes in the ticket alongside links to evidence.

These three actions are distinct:

- Revoking permissions so the agent cannot start new impersonation sessions.
- Ending the created Keycloak session.
- Invalidating or expiring tokens and local sessions received by applications.

Doing only the first does not guarantee the other two happened. APIs validating JWTs locally may keep accepting unexpired access tokens without suitable revocation mechanisms. Applications may also maintain independent session cookies after receiving login results from Keycloak.

## 6. Restricting Actions Inside Applications

### "Read-Only" Must Be Enforced on the Backend

Keycloak does not automatically switch entire applications into read-only mode when a user is impersonated. If an app receives the target user's normal identity and roles, write APIs may still execute.

Read-only support mode requires backend enforcement that recognizes a trusted support context and blocks writes across all endpoints. A banner or disabled button in the UI only informs the operator; it cannot block direct requests.

Actions to evaluate individually include:

| Action Group | Typical Policy for Support Sessions |
|---|---|
| Viewing configs and non-sensitive info | Allowed within ticket scope |
| Viewing personal data | Allowed only as needed, audited |
| Bulk data exports | Denied by default or requires separate workflow |
| Changing email, password, MFA, recovery methods | Denied during normal support sessions |
| Granting permissions, adding users, creating API keys | Denied or separated into dedicated admin operations |
| Payments, approvals, digital signing, irreversible transactions | Requires explicit policy and evidence from authoritative principal |

The objective is preventing a support session from turning into persistent privilege takeover. For example, minting an API key under the target user's identity maintains access long after impersonation ends.

### Passing Support Context Requires a Trusted Source

Applications must not trust headers like `X-Impersonator`, URL parameters like `support=true`, or browser-supplied flags to identify the real operator. Attackers can forge, strip, or alter such values.

If apps need to recognize support sessions, organizations must design verifiable evidence propagation—such as a signed context from a trusted component or backend session correlation. Any solution must specify:

- Who is authorized to issue the context.
- Which target user, realm, tenant, client, and session it binds to.
- Expiration and replay protection outside the approved session.
- Detection of missing, expired, or mismatched contexts.
- Failure-mode policy when verification fails.

Do not assume standard OIDC tokens or SAML assertions always include a standard claim showing admin impersonation. When adding custom mappers, extensions, or integrations, verify actual emitted data and signatures on the receiving side. Do not invent an `act` claim and assume every system shares your actor semantics.

## 7. Designing Traceability from Keycloak to Business Actions

### Store Both Identities

A useful audit record distinguishes:

- **Actor:** who performed the action, e.g., admin `support-anna`.
- **Subject:** the target user represented in the app, e.g., `user-minh`.

Logging only `subject=user-minh` misattributes support actions to Minh. Logging only that Anna clicked Impersonate does not prove what Anna subsequently did inside the application.

Depending on version and event type, Keycloak may record impersonator details in events or session context. Do not assume every app log or every token automatically carries that info. Verify actual storage, retention, and correlation mechanisms in your deployment.

### Three Complementary Evidence Sources

1. **Support workflow:** ticket, justification, approver, scope, grant expiration.
2. **Keycloak:** session creation events, related admin actions, success/failure outcomes, and available identifiers.
3. **Application/API:** requests, business actions, affected resources, outcomes, and verified support context.

Enable and configure user events, admin events, and log exports per deployment needs. Both event types serve different purposes; enabling only one does not provide complete evidence across the chain.

Saving detailed representations in admin events must be evaluated carefully, as payloads can contain personal or sensitive data. Do not turn on unfiltered full-payload logging purely for debugging convenience.

### Example Normalized Audit Record

The sample below shows an illustrative internal schema after aggregating evidence. It is not a JSON format Keycloak guarantees to emit natively.

```json
{
  "audit_event_id": "audit-7d32",
  "event_type": "support.impersonation.started",
  "occurred_at": "2026-06-18T08:15:30Z",
  "actor": {
    "realm": "operations",
    "user_id": "admin-41"
  },
  "subject": {
    "realm": "tenant-a",
    "user_id": "user-928"
  },
  "tenant_id": "tenant-a",
  "support_session_id": "support-session-802",
  "ticket_id": "SUP-2048",
  "approved_by": "approver-17",
  "approved_until": "2026-06-18T08:30:00Z",
  "source_event_reference": "keycloak-event-reference-63",
  "result": "success"
}
```

Readable prefixes are illustrative only. In production, store system-issued stable identifiers and real event references. Never guess or fabricate links between two sessions merely due to close timestamps.

Subsequent business audit records can reference `support_session_id`, subject, action `report.view`, resource, and outcome. If reliable application correlation does not yet exist, document that gap instead of claiming actor attribution per request.

### What to Log and What Not to Log

| Log When Legitimately Grounded | Do Not Put in Audit Logs |
|---|---|
| Actor and subject IDs, realm, tenant | Passwords, OTPs, recovery codes |
| Timestamps, outcomes, ticket, approved scope | Access tokens, refresh tokens, session cookies |
| Client, action, necessary resource IDs | Full profile payloads if unnecessary for investigation |
| Session and event references from trusted sources | Authorization headers or unfiltered raw requests |
| Denial reasons and privileged role changes | Sensitive data kept "just in case" |

Synchronize clocks, use UTC across log sources, and protect log transport. Evidence stores require access controls, retention policies, and tamper detection. Admins with impersonation rights should not simultaneously hold rights to delete all evidence of their own actions.

## 8. Alerting and Handling Misuse

Useful monitoring signals include:

- Impersonation sessions created outside approved windows or lacking a corresponding ticket.
- One actor impersonating many users within a short span.
- Target users in another tenant or holding privileged accounts.
- Repeated denials when attempting out-of-scope target users.
- Data exports, recovery method changes, or new credential creation after impersonation starts.
- Impersonation permissions granted and immediately used, especially from anomalous IPs or devices.

Alert thresholds must match support scale. High volume does not automatically prove an attack, but serves as a signal to verify against on-call schedules, tickets, and app activity.

When misuse is suspected:

1. Preserve logs and evidence before making changes that might wipe context.
2. Revoke rights to create new sessions and isolate the admin account if needed.
3. Identify affected target-user sessions and app sessions to terminate within appropriate scope.
4. Assess issued tokens, remaining lifetimes, and per-app invalidation mechanisms.
5. Check for persistent backdoors or credentials created, such as API keys or MFA changes.
6. Identify accessed or modified data, notify per incident procedures, and remediate root causes.

Never declare an incident contained just because the Impersonate button is gone. Old sessions or app-issued credentials may still remain active.

## 9. Pre-Production Verification Matrix

Verification must include denial cases and post-revocation behavior. The table below outlines criteria for a control design, without claiming all exist in default Keycloak configs.

| Scenario | Expected Result |
|---|---|
| Read-only support agent requests impersonation | Rejected at permission enforcement point |
| Tenant A agent selects Tenant B user | Rejected via both UI and direct API |
| Target user is a protected administrator | Rejected with appropriate evidence |
| Valid target, expired approval window | Cannot create a new session |
| Unexpected composite role expansion | Caught during effective permission audit |
| Support session calls forbidden write API | Backend rejects, not just hidden UI button |
| Browser sends forged actor-impersonation header | Not trusted for attribution |
| Impersonation rights revoked mid-session | Separately verify new creation vs. existing session validity |
| Keycloak session ended while app keeps own cookie | Behavior observed and handled |
| Opening another client via same SSO session | Matches designed scope policy |
| OIDC login and SAML application | Each integration has corresponding evidence and limits |
| Log collection pipeline disrupted | Alert raised with clear support-session handling policy |

For sensitive actions requiring actor proof, you may choose to block starting new sessions if mandatory evidence cannot be recorded. That is an explicit availability/fail-closed operational design choice, not an assumption that Keycloak fails closed by default when an external log sink goes down.

## 10. Applied Scenario

An enterprise uses one realm for three tenants and a reporting client. A support agent needs to reproduce a bug where a Tenant A user cannot see reports.

An insufficiently strict design grants a broad impersonation role to the entire helpdesk, reminds staff to support only their assigned tenant, and logs only target-user logins. That leaves two gaps: staff can still pick Tenant B users, and report views may carry only the target user's name.

A stronger design enforces target-user boundaries where privilege is checked, grants time-bound permissions, links actor–subject–ticket records, and enforces restrictions in the backend. If targets cannot be reliably constrained in the current model, do not treat a support UI portal as a security boundary. You may need to change tenant isolation models or build narrower support features inside the application.

After the session, operations must be able to prove Anna opened a session for Minh in Tenant A under which ticket, at what time, which actions the application recorded, and how permissions/sessions were closed. Proving only that Minh had a successful login fails the traceability requirement.

## 11. Key Principles to Remember

- Impersonation is a privilege to spawn sessions under another's identity; govern it as privileged access.
- Target users may hold broad rights, so restricting who initiates impersonation does not alone bound blast radius.
- Admin MFA is not proof that the target user authorized a transaction.
- Tenant boundaries, client boundaries, and read-only modes must be enforced, not merely described in tickets or UIs.
- Accountability requires recording both actor and subject while correlating evidence from Keycloak to applications.
- Revoking session-creation rights, terminating SSO sessions, and invalidating app access are separate tasks.
- Permission configurations and audit records must be verified against the exact version, clients, and integrations in your system.