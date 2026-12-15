# Maintaining the Boundary Between External Identities and Internal Permissions

## Objectives and Context

In **Identity brokering**, Keycloak allows users to log in via an external identity provider. This enables convenient SSO, yet raises a critical question: is the organization trusting the provider to prove who the user is, or handing the provider authority to decide what that user may do inside the system?

These two decisions must remain separate. A successfully authenticated account does not automatically become an instructor, tenant admin, or realm admin. A validly signed claim does not automatically hold authority to grant administrative privileges. Boundaries must be enforced across account linking, mappers, roles/groups, tenant policies, and application-side checks.

This lesson focuses on Keycloak and OIDC/SAML protocols in a centralized identity management platform, independent of specific programming languages or application frameworks.

After this lesson, learners will be able to:

- Distinguish responsibilities delegated to an external IdP from those retained internally.
- Design account linking that does not rely solely on email.
- Govern translating external claims/groups into internal permissions.
- Protect tenant boundaries and administrative accounts.
- Evaluate permission revocation, IdP compromises, and required test cases.

## 1. Separating Authentication, Identity Linking, and Authorization

```mermaid
flowchart LR
    I[External IdP authenticates user] --> V[Keycloak validates response]
    V --> L[Link to internal account]
    L --> E[Evaluate internal conditions and permissions]
    E --> T[Issue appropriate data to client]
    T --> A[Application checks resource permissions]
```

Each step answers a distinct question:

| Step | Question |
|---|---|
| External authentication | Which subject did the IdP just verify, at what assurance level? |
| Protocol validation | Did the response come from the right source, for the right client, unexpired, and bound to the transaction? |
| Account linking | Which internal user corresponds to the external subject? |
| Internal authorization | What permissions is that user granted under system policy? |
| Resource authorization | For this request, may the user operate on this specific resource? |

Do not skip linking or authorization steps simply because a response is signed. A signature proves the signer issued the data under a verification mechanism—it does not prove internal systems agreed to every privilege mentioned inside that payload.

## 2. Define the Trust Contract per IdP

An IdP may be trusted for certain statements, yet not for all statements.

For example:

| Statement from IdP | When Can It Be Trusted? | Is It Enough to Grant Internal Permissions? |
|---|---|---|
| "This is subject `sub` X from issuer Y" | OIDC flow validated properly and trust relationship approved | Not enough; requires matching account and permissions |
| "This email is verified" | IdP's verification process meets requirements and trust config fits | Does not automatically grant roles or tenant access |
| "User belongs to employee group" | Group governed by authoritative source with reliable data | Takes effect only via approved mapping rules |
| "User has role admin" | Must clarify admin in which system and who grants it | Must never auto-translate to Keycloak or platform admin |
| "Transaction used MFA" | Contract exists on assurance requests/claims and validation | Only one condition; does not replace business permissions |

A field can be signed yet still be user-editable at the IdP. If a user can set `department = "IT"`, that value is not proof of belonging to the IT administration team.

Before using data for authorization decisions, document:

- Who owns and manages the field at the source.
- Whether users can edit it themselves.
- Format, stability, and semantic scope of the field.
- When data changes reach Keycloak.
- Who handles revocation and investigation when data is wrong.

## 3. Link Identities Using Stable Identifiers

One person can have multiple emails and log in via multiple IdPs. Conversely, the same email string can be reassigned to someone else over time.

With OIDC, external identities should generally be understood in `(issuer, sub)` context. Matching `sub` values from two different issuers are not automatically the same person. With SAML, agree on the IdP entity along with a suitable NameID/identifier attribute; transient NameIDs are not a stable choice for storing long-term links without additional design.

Keycloak maintains linked identity relationships per provider. The provider alias is an important internal config identifier, yet does not replace validating the actual source. Never repoint an alias with existing linked users to a different issuer and assume old links retain the same meaning.

### Email Is Contact Data, Not Sole Linking Evidence

Scenarios to avoid:

```text
IdP sends email matching an internal account.
System auto-links without verifying control over that account.
External user inherits all permissions of the internal account.
```

Even verified email does not resolve every case: corporate addresses can be revoked and reissued, or verification sources may follow different rules than internal systems.

When linking to an existing account, use an appropriate verification process such as re-authenticating the internal account or an approved administrative workflow. Exact flows must match your deployed Keycloak's capabilities and policies.

Never let a self-declared field on a profile review screen directly alter target account, tenant, or approval status. Editing profile info and proving account ownership are two distinct operations.

## 4. First Login Flow Is Only Part of the Lifecycle

First broker login flow governs actions like user creation, profile review, and initial link handling. It does not become continuous authorization enforcement for every session.

A design might permit:

```text
Successful authentication at IdP
    -> create/link internal user
    -> user can enter onboarding area
    -> allowed to use business features only after approved permissions exist
```

An existing, enabled user in the realm does not necessarily have permission to access every application. An account can remain active for profile management while holding no business permissions yet.

Check default roles and default groups. If every newcomer automatically inherits a strong role, adding an approval step in the UI may have zero protective effect on backend APIs.

If using an internal approval status, that status must be governed by an authoritative component. Never allow users to edit it via User Profile or allow external IdP mappers to overwrite it if the IdP is not delegated approval authority.

## 5. Translate External Data into Permissions via Allowlists

A mapper should translate approved values into an explicit set of internal permissions. Never ingest arbitrary source role/group names as local permission names.

| Permitted External Value | Contract Meaning | Approvable Internal Impact |
|---|---|---|
| `grp-teaching-staff` | Member of partner teaching staff | Eligible to enter instructor onboarding workflow |
| `grp-catalog-editors` | Group designated as editors by partner | Specific business client role, if direct delegation is approved |
| `admin` | No agreed semantic contract | Never auto-grant admin permissions |
| Unknown value | Outside allowlist | Create/grant no new permissions or groups |

Avoid rules like:

```text
external roles = ["x", "y"]
    -> create or assign internal roles with identical names
```

This turns editing roles at the source into defining authorization semantics at the target. Different systems often reuse the name `admin` for completely different scopes.

Prefer stable external group IDs over display names when supported by the source. Renaming a group should not accidentally grant or revoke permissions because an app matched readable strings.

### Permission Delegation Must Be Called by Its Real Name

If an organization decides every member of external group X immediately receives client role Y, it has delegated part of authorization decisions to whoever manages group X. That can be a valid choice, provided scope, ownership, auditing, and revocation SLAs are approved.

Never describe that choice as harmless data copying. Editing group membership at the IdP now directly alters internal system access.

## 6. Separate Eligibility Conditions from Granted Permissions

A policy may require both external eligibility and internal approval:

```text
May edit a course when:
    instructor eligibility confirmed from trusted source
    AND edit permission granted on the platform
    AND course belongs to assigned scope
    AND transaction meets required authentication level.
```

This is an authorization decision rule, not an automatic outcome of creating two roles.

In typical role models, adding more roles usually expands permissions per application logic. A composite role aggregates permissions; it does not turn child roles into a mandatory `AND` condition.

When an intersection of conditions is needed, applications or chosen policy engines must explicitly evaluate that expression. Do not name a role `approved-and-eligible` and assume the name creates enforcement.

Intermediate permissions/attributes can store individual conditions, yet you must answer who can grant each condition, how each is revoked, and where the final combined check runs.

## 7. Keep Administrative Privileges in a Tighter Trust Domain

Business permissions like viewing courses differ from Keycloak administrative privileges. Rights to manage users, clients, realms, or IdP config can alter authentication and authorization mechanics themselves.

Never broadly map external roles/groups into realm admin rights. Inspect admin-client roles and composite roles/groups that might pull those rights in.

Inspect effective permissions from all sources:

- Directly assigned roles.
- Roles inherited from groups and group hierarchies.
- Roles pulled in via composites.
- Default roles/default groups for new users.
- Hardcoded mappers applied to everyone from an IdP.

A mapper assigning a single group can still grant high privileges if that group holds admin roles. Modifying a target group's roles therefore constitutes modifying brokering policy.

### Compromised IdPs Can Still Impersonate Privileged Users

Keeping permissions internal does not eliminate upstream risks. If an internal admin account is linked to a compromised IdP, an attacker can impersonate that admin even without creating new roles.

Privileged accounts need tighter trust relationships: approved authentication sources, appropriate assurance levels, link controls, independent supplementary verification when needed, and protected emergency admin paths. Requiring re-authentication at the very IdP that is compromised provides no independent factor.

Emergency admin paths must hold narrowly scoped permissions, be secured, and be drilled; never use them as daily login paths bypassing policies.

## 8. Protect Tenant Boundaries

Validly logging in does not imply access to every tenant. `tenant` claims, email domains, or IdP aliases can assist context identification, yet require explicit membership policies.

### When Using Multiple Realms

Realms create separate identity management and configuration scopes. Applications/APIs must validate accepted issuers and interpret identities within that context. Never accept a token from another realm simply because it shares role names or `sub` strings.

Realms do not mean infrastructure or databases are automatically physically isolated. Protect shared admin permissions and deployment config according to required isolation levels.

### When Using One Realm for Multiple Tenants

A membership and resource-scoping model is required. A single user attribute `tenantId` may fail when users belong to multiple organizations or switch contexts.

Applications must check:

1. Is the user an authorized member of the active tenant?
2. Are granted permissions valid within that tenant?
3. Does the accessed resource genuinely belong to that tenant?
4. Do client/token/transaction contexts satisfy policy?

Never trust a `tenantId` submitted in a browser form or header without verifying membership. Hiding a tenant list in the UI does not stop users from modifying resource IDs to attempt cross-tenant access.

## 9. External Authentication Level Does Not Replace Internal Permissions

MFA and permissions are two independent dimensions. A user may authenticate strongly yet lack permission to view a course. Conversely, someone holding admin rights may hold a session too weak for sensitive actions.

When relying on assurance signals from an IdP, define a contract covering:

- How required authentication levels are requested.
- Which claims/attributes report results and what their values mean.
- How Keycloak validates, stores, and issues that info to clients when needed.
- Behavior when the IdP fails to meet requirements or omits data.
- Elapsed time since qualifying authentication.

Never infer "the IdP supports MFA" means "this transaction used MFA." Also examine alternate login paths: if a user can use a weak local password on the same privileged account, checking MFA solely on the broker path can be bypassed.

Sensitive clients and operations must verify appropriate conditions per deployment capabilities. Never work around this by assigning a permanent `mfa-user` role after one past MFA login and treating it as current transaction proof.

## 10. Data Sources and Internal Ownership

Fields affecting permissions—such as approval state, assigned tenant, or admin quotas—need authoritative sources. Never allow multiple IdPs to overwrite the same field without a precedence policy.

Dangerous example:

```text
IdP A authenticates employees.
IdP B is a social provider for personal accounts.
Both map claim "accountType" into the same internal attribute.
Application grants permissions based on the latest accountType value.
```

An account linked to multiple sources could elevate permissions simply by choosing whichever login route writes the more favorable value.

Ways to mitigate risk:

- Designate a single authoritative source per critical attribute.
- Separate externally sourced data from internal approval state where needed.
- Restrict attribute editing via User Profile, APIs, and admin UIs.
- Test mappers across every sync mode.
- Define handling for missing data, wrong types, or partial group feeds.

Never treat an attribute named `trusted` as trustworthy if users can modify it. Trustworthiness stems from source authority and write controls, not field names.

## 11. Revocation and Authorization Latency

Permission changes at an IdP do not automatically update Keycloak immediately. Mappers may run only during qualifying broker logins; token refreshes or continuing local sessions may not re-query the external IdP.

Revocation spans multiple layers:

```text
External source changes state
    -> internal data/permissions updated
    -> affected sessions or tokens handled
    -> application receives updated state
    -> new requests denied per policy.
```

If an employee leaves, do not assume they lose access instantly simply by being removed from an external group. Agree on maximum revocation latency and enforcement mechanisms: provisioning/lifecycle events, admin actions, account/permission disablement, or architectural session controls.

Already-issued self-contained JWTs may continue being accepted until expiration if resource servers validate only signatures and timestamps. Therefore, token lifetimes, status checks, and revocation needs must be designed together.

Never retain sensitive permissions indefinitely during source outages. Equally, never arbitrarily treat absent claims as confirmation to strip all rights unless the source contract guarantees that semantics. Failure rules must be explicit, monitored, and risk-aligned.

## 12. Restrict Claims Issued to Clients

After handling external identities, Keycloak issues tokens/assertions according to its internal model. Clients should receive only data required for business logic—not entire verbatim IdP payloads.

Review client scopes and protocol mappers to:

- Send only roles/groups needed by that client.
- Avoid broadcasting external group IDs or org structures unnecessarily.
- Never copy an external claim named `roles` into internal permission claims without policy.
- Keep data types clear and claim contracts stable.
- Avoid letting clients trust display attributes as authorization sources.

Applications must validate issuers, audiences, and tokens per their protocol. Never directly accept tokens from every IdP known to Keycloak unless the application is explicitly designed with a separate trust relationship. Brokering centralizes trust at Keycloak; avoid accidentally re-expanding it across every application.

## 13. Design Example for a Learning Platform

The platform lets partner instructors log in via a corporate IdP. The goal is using SSO while keeping course-publishing and tenant-admin permissions internal.

The design includes:

1. **Identity:** Keycloak verifies the right IdP and links external subjects to internal users via stable mechanisms.
2. **Account creation:** first login may create an onboarding-only user with minimal default roles.
3. **Partner eligibility:** group ID `grp-teaching-staff` only indicates eligibility to enter instructor onboarding.
4. **Internal permissions:** platform managers approve and assign course/tenant scopes via a separate workflow.
5. **Enforcement point:** publishing APIs verify user approval, policy eligibility, and that the course sits within assigned scope.
6. **Administration:** reject `admin` from the IdP as realm admin rights; privileged accounts enforce dedicated auth policies.
7. **Revocation:** contract defines handling when partner removes instructor status and maximum time before internal access stops.
8. **Data:** clients receive only business-needed rights and attributes, never full partner group lists.

If the organization later wants partners to decide editing rights for a specific course set, that delegation must be explicitly scope-approved. Never drop in a generic mapper and pretend policy stayed unchanged.

### Attack Scenario to Block

An IdP sends a valid user with payload:

```json
{
  "sub": "external-user-019",
  "email": "user@example.net",
  "roles": ["admin"],
  "tenant": "tenant-sensitive"
}
```

The system never auto-grants rights from `roles` or `tenant`. Only contracted data and approved rules take effect; applications still validate membership and internal resource scope.

However, if the IdP is compromised and impersonates a `sub` already linked to a privileged account, risk escalates. That scenario requires dedicated controls for privileged accounts and an incident plan for compromised trust relationships.

## 14. Testing Trust Boundaries

| Scenario | Policy-Expected Outcome |
|---|---|
| User authenticates validly yet lacks granted permissions | Cannot use unapproved business features |
| External claim contains `admin` or admin role name | Does not auto-create/grant rights outside allowlist |
| Email matches existing internal account | Does not link solely on email string |
| Same `sub` from different issuer | Not treated as the same identity |
| User edits attributes affecting approval/tenant | Blocked or exerts no unauthorized permission effect |
| Target group gains new composite role | Privilege-expansion impact detected and reviewed |
| Valid token yet resource belongs to another tenant | API rejects cross-tenant access |
| Login via second IdP with differing data | Does not overwrite authoritative source outside policy |
| IdP omits required MFA evidence | Cannot perform operations requiring that assurance level |
| Status removed at IdP while user holds session | Revoked within committed timeframe and mechanism |
| Client does not need org info | Receives no unnecessary external groups/claims |
| Alias repointed to another IdP | Evaluated/migrated explicitly, never silently reuses old links |

Test new users, existing users, multi-IdP users, and privileged users. For each case, inspect effective permissions in Keycloak and final decisions at APIs—not just login screens.

This list supports deployment testing. Exact option names, mapper capabilities, and default behaviors depend on Keycloak version; record outcomes against actual configuration.

## 15. Operations and Responding to IdP Incidents

Monitor changes across both domains: issuer/key config, mappers, target groups/roles, account links, and external source policies. Changing an internal group can widen access for every user placed into it by a mapper.

Audit trails should answer:

- Which external user is linked to which internal account.
- Which rule/authoritative source granted permissions.
- Who modified mappers or target group permissions.
- When permissions were revoked and why.
- Which client received permissions and performed sensitive operations.

Full tokens/assertions do not need logging to achieve this trail. Use appropriate identifiers and correlation IDs while restricting view access and retention.

When suspecting IdP compromise, disabling a login path blocks new transactions yet does not automatically invalidate existing sessions/tokens. Evaluate affected accounts, sessions, granted rights, config changes, and potential impersonation of privileged users.

If backup login paths exist, ensure they do not become policy bypasses. Operational availability and maintaining equivalent assurance levels must be weighed together.

## 16. Principles to Remember

- Trusting an IdP to authenticate users does not mean delegating all internal permissions to it.
- Stable identity, email, account linking, and permissions are distinct concepts.
- Mappers should translate only authoritative data per approved rules.
- Internal permissions may require multiple conditions; assigning multiple roles does not create an `AND` check.
- Tenant and resource boundaries must be enforced at business execution points.
- Privileged accounts require stricter trust relationships and assurance levels, even when permissions stay internal.
- Revoking at the source, updating Keycloak, and blocking old sessions/tokens are separate steps.
- Any delegation of authorization decisions to external sources requires clear scope, ownership, auditing, and revocation paths.
