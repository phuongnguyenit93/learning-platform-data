# Policies for administrator and sensitive accounts

Compromising a learner account can expose that individual's data. Compromising an account authorized to edit authentication flows, link IdPs, reset credentials, or assign roles can impact many accounts and applications at once. Therefore, policies for administrator accounts must be based on effective impact, not merely account names or job titles.

In Keycloak, authentication, administrative permissions, sessions, access paths, and recovery procedures must work together. An MFA prompt on the login screen is insufficient if the account retains overly broad privileges, has a weak recovery path, or shares uncontrolled admin secrets with automated clients.

This lesson builds identity-platform policies covering both Keycloak administrators and high-impact application accounts. Content is independent of application languages or frameworks.

## 1. Classify by blast radius upon compromise

| Group | Examples | Consequences to examine |
|---|---|---|
| Server-wide administration | Managing multiple realms | Alters trust boundaries across systems |
| Realm administration | Modifying clients, users, roles, and policies in a realm | Takeover or privilege changes across realm subjects |
| Delegated administration | Supporting users or a scoped group of clients | Impact within allowed resources and actions |
| Sensitive application accounts | Approvals, bulk data exports, tenant management | Business and data impact inside applications |
| Administrative service accounts | Pipelines calling Admin REST API | Automated changes under granted privileges |
| Emergency accounts | Recovery when normal admin paths fail | Special privileges under incident conditions |

An account without an "admin" label can still be highly sensitive if it may reset MFA for others, manage client secrets, or assign privileged roles.

Inspect effective permissions from composite roles, groups, service accounts, and other authorization mechanisms. Checking only directly assigned roles can miss major privilege paths.

## 2. Separate admin identities from daily work

Administrators should hold dedicated identities for privileged tasks and avoid using them as routine accounts to browse content, test applications, or participate in unrelated activities.

The goal is shrinking privileged credential/session exposure and making audits clearly show who did what. Individual accounts tie actions to accountable people; shared accounts obscure attribution and make revocation harder when someone leaves a team.

An inventory should capture:

```text
Owner and privilege approver
Account type: human, service, or emergency
Realm and resource scope
Required effective permissions
Authentication and recovery methods
Expiration or review cycle
Permitted clients and access paths
```

Never attach admin privileges to default roles or broad groups for convenience. If privileges flow through a group, managing that group's membership becomes a privileged action needing protection.

Service accounts must have a human owner or accountable team. "Not a human user" never justifies indefinite, unreviewed privileges.

## 3. Least privilege first, strong authentication alongside

Keycloak distinguishes server administrators with the `admin` role in the `master` realm, realm administrators with `realm-admin` in a specific realm, and delegated administration via fine-grained admin permissions. The first two carry broad corresponding scopes and are not constrained like delegated admin permissions. See [Delegating realm administration using permissions](https://www.keycloak.org/docs/latest/server_admin/).

Never grant `admin` or `realm-admin` expecting fine-grained permissions to narrow down all those built-in capabilities. When designing delegated administration, inspect how built-in admin roles interact with the permission model in use.

A task-oriented permission table might look like:

| Job function | Scope to specify |
|---|---|
| Login support | Specific target users and support actions |
| Integration management | Assigned clients and configurations |
| Tenant administration | Exact users, groups, and resources of that tenant |
| Viewing logs or configs | Read access only, without implicit edit rights |
| Platform administration | Granted only to those truly needing broad impact |

Exact scope or permission names must match your Keycloak version. Never treat a business matrix as proof endpoints are locked down without testing both allowed and denied cases.

### Check privilege escalation paths

Someone allowed only to manage a user group must not be able to assign admin roles to themselves or edit admin groups. Someone managing clients may touch sensitive settings like secrets, redirects, or mappers; evaluate that access by real impact rather than dismissing it as harmless configuration.

Also audit sensitive read access, impersonation, and credential management rights. Authenticator reset rights can become full account takeover if verification procedures are weak.

## 4. Authentication policy for privileged holders

A reference policy can require:

- Mandatory MFA across all in-scope interactive login paths.
- Preference for phishing-resistant methods where environment supports them.
- Dedicated, protected credentials with managed backups.
- Fresh re-authentication for credential changes or extra-sensitive actions.
- Inability to self-downgrade by deleting the last factor or using a weaker login path.

WebAuthn/passkeys may fit well, provided User Verification, credential types, and policies are verified. Never assume every key tap is multi-factor authentication or every passkey shares the same key-protection model.

If phishing resistance is mandatory, a password/OTP fallback may not meet the same bar. Clearly designate fallback as a controlled exception, recovery path, or routine login path—never leave it open while claiming all access is phishing-resistant.

### Enroll before granting sensitive privileges

Sending a Configure OTP action or opening a registration page does not prove the user possesses and uses the required method. Provisioning workflows should confirm enrollment and a qualifying authentication before the account begins privileged work.

For non-compliant accounts, never let a "user configured MFA" condition turn off the mandatory MFA step itself. Enrollment paths and denial behavior must be explicit.

## 5. Passwords and backup credentials

If accounts still have passwords, apply strong password policies: length, blocking common/breached values, no reuse of ordinary credentials, and verifier protection. Never treat composition rules as a replacement for MFA.

For backup credentials, evaluate independence. Two devices sharing one synced provider account are convenient but not independent if that provider experiences an issue or compromise. Two keys stored in the same drawer can be lost in a single event.

A credential decision table should record:

| Issue | Required decision |
|---|---|
| Primary authenticator lost | Which backup method or recovery path applies? |
| Suspected credential cloning | How are credentials disabled and sessions/tokens handled? |
| Adding a new credential | How is sufficiently strong and fresh verification enforced via existing factors? |
| Deleting the last credential | How are MFA removal or unintended lockouts prevented? |
| Administrator leaves role | Which privileges, credentials, and sessions are revoked? |

Enrolling, replacing, and deleting methods require auditing and notifications. If an attacker hijacks a session and adds their own authenticator, changing the password alone may leave that backdoor open.

## 6. Every login path must satisfy policy

Suppose the admin portal has a custom Browser flow with MFA. Still ask:

```text
Can the account log in via an IdP?
Can an SSO session from a weaker client be reused?
Are any non-interactive token paths tied to this user?
Can reset/recovery bypass requirements?
Does the application validate required context?
```

A flow named `admin-strong` does not automatically guarantee strong assurance. Cookie executions or ALTERNATIVE branches can skip extra checks if structure allows.

When brokering, never treat logging in through a "corporate IdP" as proof MFA occurred. Require an assurance-level contract, inspect returned claims and mappings, or run supplemental steps in Keycloak by design.

For sensitive application accounts, enforce checks at the resource. Strong login does not grant export rights across every tenant. APIs still must validate issuer, audience, permissions, and context per protocol and policy.

```mermaid
flowchart LR
    A[Right human identified] --> B[Authentication requirements met]
    B --> C[Session valid and fresh enough]
    C --> D[Scoped permissions verified]
    D --> E[Execute administrative action]
    E --> F[Audit and anomaly detection]
```

Never skip one link because another link is strong. MFA does not compensate for excessive privileges; strict authorization does not compensate for an easily hijacked recovery flow.

## 7. Admin sessions and authentication recency

Policy must distinguish:

| Limit type | Question |
|---|---|
| Idle timeout | How long without activity before the session is no longer accepted? |
| Maximum age | After how long must re-authentication occur despite ongoing activity? |
| Recency for sensitive actions | Is existing proof fresh enough to change credentials or critical settings? |
| Token lifetime | Until when do APIs continue accepting issued tokens? |
| Offline access | Is maintaining access after interactive logout permitted? |

NIST distinguishes total session lifetime from inactivity timeouts and stresses that a session must never exceed the assurance level of the authentication event that created it. See [Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/).

Pick values based on risk, workflow patterns, and disruption tolerance. Never enter one number and assume Keycloak, applications, and APIs all share identical expirations.

A fresh access token can be minted via refresh from an existing session. Therefore, token issuance time alone never proves an administrator just re-authenticated.

### Logout and revocation during incidents

When an admin account is suspected compromised, evaluate Keycloak sessions, app sessions, refresh/offline access, and tokens accepted by APIs. Deleting a credential or removing a role does not prove old tokens are instantly rejected across all APIs.

For sensitive privileges, define concrete containment time targets and matching enforcement mechanisms. If relying solely on access token expiration, acknowledge and accept that window in policy.

## 8. Administrative service accounts need separate policies

A pipeline calling the Admin REST API is not a human who can tap a key or type an OTP on every run. Never solve that by letting the pipeline use a human admin's password with MFA disabled.

Use an appropriate client/service account model with:

- Dedicated identities per purpose and environment.
- Least privilege restricted to exact resource types and actions.
- Supported, appropriate client authentication methods.
- Secrets or keys stored in protected vaults with owners and rotation lifecycles.
- Tokens and credentials kept out of logs, build artifacts, and user browsers.
- Behavioral monitoring and revocation paths if a job or credential is compromised.

Never grant realm-wide admin rights just so one job can update a single client. If a job needs elevated privileges during a migration window, define expiration, scope, and post-migration removal.

Separate report-reading jobs from identity-mutating jobs when their privilege needs differ. That limits blast radius if one automation component is exploited.

## 9. Admin endpoints and hostnames do not replace access controls

A dedicated admin hostname can help organize access paths, such as:

```text
App SSO:        https://sso.example.com
Admin Console:  https://identity-admin.example.com
```

However, `hostname-admin` does not automatically block Admin REST API access through the frontend URL. Keycloak requires reverse-proxy controls if you want to restrict that path. See [Exposing the Administration Console on a separate hostname](https://www.keycloak.org/server/hostname).

Inspect:

| Surface | Control objective |
|---|---|
| Admin Console | Reachable only by authorized networks and users |
| Admin REST API | Controlled across admin hostname, frontend URL, and internal paths |
| Admin realm auth endpoints | Matches access design without unintended public exposure |
| Direct node access | Cannot bypass proxy and security assumptions |
| Health/metrics | Exposed only to required operational components |

Keycloak reverse proxy documentation separates the UI/API port from the management interface used for health/metrics. Do not treat the management port as the sole location of the Admin REST API, and never expose the entire management interface publicly just to make Admin Console work. See [Configuring a reverse proxy](https://www.keycloak.org/server/reverseproxy).

VPNs, admin networks, or device checks can act as extra layers. They do not replace MFA and least privilege; conversely, MFA is no reason to leave admin surfaces broadly exposed.

## 10. Emergency accounts and restoring admin access

Emergency accounts exist for when normal admin paths fail. If obtaining emergency access depends on the very IdP, secret vault, or factor currently broken, recovery creates a circular dependency.

Case to analyze:

```text
Retrieving emergency secret requires logging into corporate IdP
Corporate IdP depends on the broken system being recovered
→ emergency path is not independent during that outage
```

Design must specify:

| Item | Policy requirement |
|---|---|
| Activation triggers | Which incidents permit using the emergency path? |
| Authorized holders | Clear roster and responsibilities |
| Credential protection | Isolated storage, restricted access, and retrieval alerting |
| Privilege level and duration | Just enough to restore access per procedure |
| Alerting | Every use produces clear operational signals |
| Post-use cleanup | Remove temporary rights, rotate related credentials, and review incident |
| Drills | Test usability without making out-of-scope changes |

Emergency paths must never turn into shared accounts for daily work. Recovery availability and privilege controls must be assessed together.

### Distinguishing bootstrap from recovery

Keycloak describes bootstrap accounts as temporary and notes they should be manually removed once secure admin access is restored. Startup bootstrap options create an account only on initial setup when the `master` realm does not yet exist. Recovery uses a dedicated command with specific operational preconditions, including stopping nodes before running it. See [Bootstrapping and recovering an admin account](https://www.keycloak.org/server/bootstrap-admin-recovery).

Therefore, never treat resetting bootstrap environment variables and restarting as a universal admin reset procedure. When recovery is needed, follow instructions for your exact version and target the right database and realm.

Never leave temporary accounts lying around after resolving an incident assuming "temporary" means auto-expiring or auto-deleting. Incident closure must include reading back state and confirming temporary privileges are gone.

## 11. Privilege lifecycle

### Granting privileges

Before granting, confirm the accountable owner, task, scope, duration, and authentication policy compliance. If MFA is required, enrollment and backups must be completed before using sensitive rights.

### Role changes

When someone changes teams or duties, recompute effective permissions. Do not just add new roles while keeping all old ones. Audit permissions across groups, composite roles, service accounts, and direct grants.

### Leaves or departures

Revoke permissions per workflow and handle sessions/tokens according to containment goals. Review which secrets or keys that person could previously read, not just accounts bearing their name.

### Periodic reviews

Reconcile each account against ongoing need. Pay special attention to dormant accounts, service accounts without active jobs, and temporary post-project rights.

An entitlement record should answer:

```text
Who holds the privilege?
Where does the effective privilege originate?
Why is it needed?
Which targets does it apply to?
When must it be reviewed or revoked?
When were denied test cases last verified?
```

## 12. Auditing actions and protecting log data

Changes to monitor include:

- Assigning or removing privileged roles or group memberships.
- Adding, deleting, or replacing credentials and recovery methods.
- Editing authentication flows, bindings, MFA, or password policies.
- Changing IdPs, clients, secrets, mappers, and related trust boundaries.
- Creating or using emergency accounts and admin service accounts.
- High-impact actions on users, tenants, or data.

Every event should tie actor, realm, resource, timestamp, action, and outcome. Never log passwords, OTP seeds, recovery codes, client secrets, or full tokens.

Protect logs so someone authorized to alter the system cannot trivially erase their own tracks, per your organization's operational model. Alerts need owners and response runbooks; a dashboard without an action process is an incomplete control.

## 13. Sample policy across three account groups

This table shows an organizational example, not Keycloak defaults:

| Group | Authentication | Authorization | Sessions and lifecycle |
|---|---|---|---|
| Platform administration | Phishing-resistant method meeting policy; managed backup | Broad rights only when required by role | Controlled sessions, tight review, independent recovery |
| Tenant support | Mandatory MFA; sufficiently fresh proof for credential changes | Only users/actions within assigned tenant scope | Cross-tenant negative tests; revoked on role change |
| Config sync job | Appropriate client auth; secret/key in protected vault | Only resources and operations the job requires | Managed token/credential lifecycle with named owner |

If an account serves both as a human platform admin and an automation runner, split those duties. If a support operator needs an out-of-scope task, use a scoped elevation workflow instead of granting permanent broad rights.

Business accounts like financial approvers or bulk data exporters may not hold Admin Console rights yet still demand strict authentication, session, and recovery policies. Never protect only Keycloak admins while neglecting high-impact application actors.

## 14. Testing privilege policies

| Test case | What to prove |
|---|---|
| Fresh admin login | All mandatory factors satisfied |
| Existing SSO from normal client | Cannot bypass admin requirements with weaker session |
| Unenrolled MFA user | Cannot use sensitive rights outside enrollment policy |
| Deleting last factor | Cannot self-downgrade admin account to weak auth |
| Login via IdP | Assurance level verified or supplemented per design |
| Support agent acting inside assigned tenant | Permitted within delegated scope |
| Support agent acting across tenants or self-escalating | Denied in both UI and API |
| Account with broad role plus fine-grained permissions | Permissions do not mistakenly seem to restrict broad role |
| Job calling out-of-scope operations | Denied |
| Frontend path calling Admin API | Enforces network and permission controls, not admin hostname alone |
| Lost authenticator / IdP outage | Audited recovery works per procedure |
| Privilege revocation or incident response | Sessions, refresh/offline access, and APIs blocked per targets |
| Post-recovery closure | Temporary accounts and rights removed |

Document Keycloak version, relevant settings, and test scope. Permission or recovery behaviors that change across versions must be retested on upgrades, not only at initial setup.

## 15. Scenario exercise

A team grants `realm-admin` to all support staff, then creates fine-grained permissions hoping to restrict them to managing users of a single tenant. MFA is prompted only if a user already configured OTP. The team also sets a separate `hostname-admin` and assumes the Admin API is no longer reachable via the SSO hostname. A bootstrap account is kept around "just in case."

Point out the assumptions that must be corrected.

An appropriate solution is that broad roles are not automatically narrowed by fine-grained permissions as the team expects; delegated permissions must be scoped without broad built-in admin roles. Conditioning MFA on already-configured credentials does not enforce mandatory MFA. `hostname-admin` does not block Admin REST API access over frontend URLs. Temporary bootstrap accounts must follow recovery lifecycle closure rather than remaining an uncontrolled daily admin path.

After fixing the design, test SSO logins, unenrolled users, cross-tenant API calls, and emergency procedures. A policy meets requirements when authorization, authentication, access surfaces, and recovery all enforce the exact promised boundaries.