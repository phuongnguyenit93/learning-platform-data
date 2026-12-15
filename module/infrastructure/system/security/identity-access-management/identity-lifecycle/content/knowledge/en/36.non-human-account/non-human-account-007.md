# Interactive Login for Non-human Accounts: When to Block and When Exceptions Are Needed

**Interactive login** is the process by which a subject establishes a **sign-in session to interact directly with an operating system, application interface, or administrative environment**—for example, logging into a desktop, RDP, SSH shell, SSO portal, or console using an account. In the topic of **Non-human accounts**, the critical question is: **may an account dedicated to a service, workload, or automated task be used to open interactive sessions like a human account?**

**Default principle:** **Non-human accounts (NHAs/NHIs)** serving machine-to-machine tasks or automation should be **designed to disallow interactive human login**, except in scenarios that are explicitly evaluated, approved, and controlled separately. The fact that an administrator can sign in through a service account does not make that account a human identity; on the contrary, it creates **shared access**, destroys **attribution**, exposes credentials, and opens privilege-escalation paths. However, certain **robotic process automation (RPA)** bots or legacy applications force GUI interaction, and certain **break-glass** emergency recovery paths require interactive sessions. You must **classify the exact subject and use case**, rather than forcing one rigid technical rule onto every account type.

This lesson belongs to the **Non-human account** chapter of the **Security — Identity and Access Management (IAM) — Identity Lifecycle** module. The module's goal is managing identities under **Joiner–Mover–Leaver (JML)**: verification, account creation, permission assignment, review, changes, and revocation when roles change. Here we connect interactive login with **IdP/SSO, OAuth/OIDC, SCIM, RBAC/ABAC, PAM/JIT, service accounts, auditing, and reducing residual access**.

> **Three things never to conflate:** **(1)** An account able to authenticate via API does not automatically gain permission to open desktop/browser sessions. **(2)** An automated GUI-driving process may create a session resembling interactive login, yet the subject remains automation, not a human identity. **(3)** Blocking interactive login does not automatically revoke API keys, service logon rights, role grants, or issued tokens.

## 1. What Exactly Is Interactive Login?

Interactive login is defined by **each platform's semantics**, not solely by whether requests originate from a keyboard or use HTTP.

Examples:
- **Windows console logon**: a human uses an account to open a desktop directly.
- **Remote Desktop Services (RDP)**: opens a remote Windows session; typically classified RemoteInteractive.
- **Linux/Unix shell login** via console or SSH: subject receives a shell/terminal to run commands.
- **Browser SSO**: a human enters/confirms credentials at the Identity Provider (IdP) and receives an app session.
- **UI-based application**: account is used directly via the UI post-authentication.
- **RPA bot**: software driving a browser/desktop, sometimes forced to spawn an OS session with interactive characteristics.

Mechanisms that are **not necessarily** interactive login:
- A service running under an account via the service manager.
- A scheduled job executing with batch/service logon rights.
- OAuth 2.0 **client credentials** calling machine-to-machine APIs.
- A Kubernetes Pod using a ServiceAccount token to talk to the API server.
- A workload using managed identity, certificates, or mTLS to call a resource server.
- A CI/CD pipeline using workload identity federation to receive short-lived tokens.

### 1.1. Distinguishing Business Purpose from Technical Logon Type

An RDP session launched by an RPA bot may carry a **technical logon type resembling human sign-in**, yet its purpose is automation. Conversely, an employee using a service account to call APIs via a script creates no desktop session, yet remains **human misuse of machine credentials** if forbidden by policy.

Effective control therefore examines:
1. **Account identity/type**: human, service, workload, robot, emergency.
2. **Authentication mechanism and session type**.
3. **Actual initiating actor** (human or job, whether authorized).
4. **Purpose/target/action** and permission scope.
5. **Risk, owner, and policy exceptions**.
6. **Timing and identity lifecycle**.

### 1.2. Comparison Diagram

~~~mermaid
flowchart TD
    I["Task needing access"] --> Q{"Need human/bot UI interaction?"}
    Q -->|No| N["Machine-to-machine auth: managed identity, mTLS, OAuth client credentials"]
    Q -->|Human| H["Named human identity -> SSO/MFA -> scoped role"]
    Q -->|Bot/RPA requiring GUI| R["Dedicated robot identity + approved interactive exception"]
    Q -->|Recovery when IdP/PAM fails| E["Pre-designed break-glass human access path"]
    N --> A["Resource-side RBAC/ABAC + audit"]
    H --> A
    R --> A
    E --> A
~~~

This diagram is a classification aid, **not imposing one protocol on every application**. RPA should still prefer API/platform-native automation when feasible.

## 2. Why Are Non-human Accounts Usually Blocked from Interactive Login?

Non-human accounts often exhibit one or more traits:
- Hold standing privileges to keep services running.
- Have credentials stored in secret managers/configs or issued by platforms.
- Are not tied to a single individual.
- Are used across multiple jobs/instances if not separated.
- Hold privileges exceeding ordinary users, such as bulk data reads or config edits.
- Do not participate in human passwordless/MFA workflows equivalently.

If someone uses such an account to open a shell/RDP/SSO session, risks emerge:

| Risk | Mechanism | Impact |
| --- | --- | --- |
| **Lost attribution** | Multiple people sign in as `svc-billing`. | Logs cannot tell who acted. |
| **Credential exposure** | Password/secret disclosed so people can log in. | Secrets get copied and reused outside the workload. |
| **Privilege escalation** | High-privilege DB/cloud service principal accessed via shell. | Admin actions outside the service's task. |
| **Lateral movement** | Account accesses multiple hosts or resources. | Attackers pivot to other systems. |
| **Bypassing human controls** | Account lacks human MFA/conditional access. | Missing step-up, device posture, and needed SoD. |
| **Orphaned access** | Caretaker becomes Mover/Leaver. | Someone still knows the password or PAT. |
| **Persistence** | Hard-to-detect sessions/tokens/direct grants created. | Access survives after the job or incident ends. |
| **Incident complexity** | Cannot disable account because production depends on it. | Hard to isolate attackers without outages. |

**Blocking interactive login is an attack-surface-reduction control**, not a guarantee the entire account is safe: network logons, service rights, API authentication, and credentials still need separate controls.

## 3. Identity, Account, Credential, and Session: Four Distinct Objects

For example, the `billing-etl` system has:

~~~text
Logical machine identity: billing-etl-prod
Owner team: finance-data-platform
OS account (if any): svc-billing-etl
Cloud principal: app-billing-etl-042
Database user: billing_writer
Credential: projected token / private-key JWT / secret
Entitlement: SELECT view-vn, INSERT summary-vn
Session: DB connection or API token session
~~~

**Identity** answers "which workload," **account/principal** is the representation in a specific system, **credential** proves the claim, and **session** is the established access state. Blocking **console login** on `svc-billing-etl` does not mean:
- The cloud principal lost its roles.
- The OAuth client secret was revoked.
- Open database sessions were closed.
- Targets stopped accepting PATs/API keys.
- Service principal impersonation rights were removed.

### 3.1. Human Owner Is Not the Service Runtime Account

Owner `person-2048` holds approval and operational responsibility, while the service uses `billing-etl-prod` to call APIs. When the owner leaves, remediate **human access and credential exposure** without **accidentally deleting the running workload**.

### 3.2. Accounts Sharing Labels Differ in Nature

Some apps call every object a "User," including bots. Clouds have "service principals"; Kubernetes has "ServiceAccounts"; Windows has domain service accounts/gMSAs; DBs have technical users. **Never infer login type from a label alone.** Inspect how the account authenticates, runs, and is authorized by actual policies.

## 4. Account Classification and Interactive Login Choices

| Identity/Account Type | Purpose | Default Interactive Login | Preferred Solution |
| --- | --- | --- | --- |
| **Human named account** | Employees logging in to work. | Permitted per role/policy. | IdP/SSO, phishing-resistant MFA where appropriate, RBAC/ABAC. |
| **Service account** | Runs services/daemons/batches. | **Deny**, except governed exceptions. | Service/batch logon, managed identity, non-interactive tokens. |
| **Workload identity** | Pods, functions, CI/CD, jobs. | **No human login**. | Attestation/federation, mTLS, short-lived tokens. |
| **OAuth app/service principal** | Machine-to-machine APIs. | Never use browser user login for client auth. | Supported client credentials/federation. |
| **RPA/unattended bot account** | Automates UI actions. | May **require interactive session** by design. | Dedicated bot account, vault/PAM, scoped session, owner, and logs. |
| **Attended RPA** | Bot assisting active human UI user. | Should normally use named user context per platform/policy. | Delegated user context, human-aligned controls. |
| **Shared emergency/break-glass** | Recovers when primary paths fail. | May require interactive login. | Separate emergency path, custody/attribution/post-use review. |
| **Device identity** | Device authenticating to control plane. | Not human desktop login. | Hardware-backed key/certificate and enrollment. |

**Deny by default does not mean deny all access.** A service must be allowed to **run its exact task** with proper credentials; what is forbidden is opening interactive sessions without business basis.

## 5. Common Non-Interactive Sign-In Patterns

### 5.1. Service Execution

The OS/service manager launches a daemon under a configured account. No desktop session opens; it still holds a **process token/identity**, file/network permissions, and needed credentials.

### 5.2. Batch and Scheduled Tasks

Scheduled or orchestrator-launched jobs may use service/batch logon semantics depending on OS. **Disabling interactive rights must not break legitimate job execution**; verify which rights serve the process and which are unneeded.

### 5.3. OAuth 2.0 Client Credentials

Workloads obtain access tokens for **the client itself**, not on behalf of an interactive human.

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Workload / API client
    participant AS as Authorization server
    participant RS as Resource server
    W->>AS: Token request + client authentication
    AS->>AS: Validate client/trust, requested scope, policy
    AS-->>W: Short-lived access token
    W->>RS: API request + access token
    RS->>RS: Validate issuer, audience, exp, scope + resource policy
    RS-->>W: Permit/Deny
~~~

**OAuth client credentials** require neither human browser login nor user consent per request. Depending on the server, clients authenticate via client secrets, mTLS, or private-key JWTs. **Client ID is an identifier, not a secret.**

### 5.4. Workload Identity Federation

A cloud/Kubernetes/CI platform emits a workload assertion; the target verifies **issuer, subject, audience, environment, and trust binding**, issuing scoped short-lived credentials. This usually avoids long-lived static keys.

### 5.5. mTLS, Certificates, and Managed Identities

Workloads prove identity via keys/certificates or managed identity mechanisms. **Authentication success does not replace authorization**: APIs must still evaluate roles, resources, actions, tenants, and lifecycle states.

## 6. Windows: Interactive, Remote Interactive, Batch, and Service Logon

Windows security events record **logon types** that distinguish **technical authentication methods**.

| Common Logon Type | Meaning | Relevance to Non-human Accounts |
| --- | --- | --- |
| **2 — Interactive** | Local console/desktop logon. | Service accounts should generally not appear here. |
| **10 — RemoteInteractive** | Remote Desktop/Terminal Services logon. | RDP by a service account is a signal to investigate. |
| **4 — Batch** | Batch processing/scheduled tasks. | May be valid if the account runs jobs. |
| **5 — Service** | Service Control Manager starting a service. | Valid for dedicated service identities. |
| **3 — Network** | Network authentication. | Can be valid or abused; check target/protocol/action. |
| **7 — Unlock** | Unlocking an existing session. | Correlate with session origin. |
| **11 — CachedInteractive** | Interactive logon via cached credentials where applicable. | Do not overlook when assessing workstation access. |

These types/IDs apply to **analyzing Windows security events**, not universal Unix/cloud/SSO definitions. Windows has additional variants; identifying behavior requires correlating **event ID, account SID, source host, workstation, logon process, and target**.

### 6.1. Controlling via Logon Rights

Service accounts may need:
- **Deny log on locally**: blocks console interactive logons on policy-targeted hosts.
- **Deny log on through Remote Desktop Services**: blocks RemoteInteractive.
- **Log on as a service** or **Log on as a batch job**: granted only when the workload needs them.
- Separate review of network rights, delegation, and local administrator membership.

**Do not blindly strip all logon rights** from an active service account, as that can stop the service. Similarly, denying interactive logon does not block network logons, Kerberos delegation, or service-to-service authentication.

### 6.2. Where Do GPOs Apply?

A deny policy takes effect only on **hosts/OUs receiving that policy**. If a service account retains interactive rights on another workstation, users can still sign in there. Required steps:
1. Inventory hosts allowed to run the service.
2. Identify accounts/groups under policy.
3. Evaluate GPO precedence, exceptions, and effective enforcement.
4. Test on target machines to avoid breaking valid services/batches.
5. Monitor Windows logon events for type 2/10 sign-ins by service accounts.

### 6.3. Group Managed Service Account (gMSA)

In Windows/Active Directory, **gMSA** fits many services because the platform manages credentials and restricts account usage compared to self-managed user/password accounts. Still govern:
- Which hosts are authorized to retrieve the gMSA.
- Service/logon rights and local privileges.
- SPNs/delegation per actual need.
- Target/resource permissions and auditing.
- Ownership, inventory, and decommissioning.

**gMSA does not automatically secure every logon/delegation type**, nor replace permission reviews.

### 6.4. Common Scenario

~~~text
Expected:
  account: svc-report-export
  host: app-server-02
  logonType: Service (5)

Unexpected:
  account: svc-report-export
  host: admin-workstation-17
  logonType: RemoteInteractive (10)

Investigate:
  who used the credential?
  is the host authorized?
  were roles/secrets changed?
  was there credential leakage or lateral movement?
~~~

Never automatically assume every type 10 event is an attack; an approved RPA/legacy exception may be valid, provided it has **approved scope, actor attribution, and expiration**.

## 7. Linux/Unix: Shells, SSH, Sudo, and System Services

A Linux service identity can be a dedicated daemon OS user configured with a **non-interactive login shell** (such as `/usr/sbin/nologin` where appropriate). However, this is only **one control layer**, not a guarantee that all APIs, SSH/key paths, sudo, or service privileges are blocked.

### 7.1. Distinguishing Shell Login from Service Processes

| Access Path | What to Check |
| --- | --- |
| **Console/SSH shell** | Login shell, `sshd` config, PAM, `authorized_keys`, access restrictions. |
| **systemd/daemon** | `User=`, filesystem permissions, capabilities, sandboxing, network grants. |
| **Scheduled cron/batch** | Owner, user context, task restrictions, credential locations. |
| **sudo/su** | Who can switch to the service user/root and on which hosts. |
| **SSH forced command/subsystem** | Which actions remain allowed even without a normal shell. |
| **API/DB auth** | Tokens, keys, and app authorization, independent of shell. |

### 7.2. Illustrative Design Principles

~~~text
OS service user: svc-ingest
Human SSH login as svc-ingest: denied by policy
Daemon process as svc-ingest: allowed on approved host
Filesystem scope: only /srv/ingest and required secrets
Network scope: only intended upstream/downstream services
sudo to root: not granted
Credential rotation and audit: configured
~~~

This is a **design description**, not deployment commands. A shell control alone may fail to block **remote commands, authorized keys, APIs, or direct privileges**; test each protocol directly.

### 7.3. Never Share Root Passwords Instead of Workflows

When staff need to debug a service, they should sign in using a **named human account** and elevate via PAM with auditing. Never share `svc-ingest` or root passwords for direct SSH. If a legacy app truly forces login via a technical account, govern it as an **exception** with expiration, owner, and controls.

## 8. Kubernetes and Cloud: Never Misapply Human Login Semantics

### 8.1. Kubernetes ServiceAccount

A Kubernetes ServiceAccount gives Pods an identity to interact with the Kubernetes API or federation. It is **not a password-based user logging into a dashboard**, though it can be abused via API tokens.

Related risks:
- Tokens extracted from Pods or metadata/trust paths.
- Overbroad RBAC on the ServiceAccount.
- Users allowed to `exec` into Pods and use workload credentials.
- Uncontrolled token creation via `TokenRequest`/ServiceAccount impersonation permissions.
- Mapped cloud roles broader than the service's purpose.

**Blocking interactive login on a Linux account does not protect Kubernetes service-account tokens** if Pods/tokens are improperly accessible. Enforce cluster RBAC, admission controls, token audience/binding, trust policies, and runtime hardening.

### 8.2. Cloud Service Principals, Managed Identities, and Human Users

Many clouds distinguish:
- **Human/workforce identities** for console/browser sign-in.
- **Application/service principals** for APIs or delegated integrations.
- **Managed/workload identities** authenticated and credentialed by the platform.

Not every cloud service principal has an OS-style "interactive login" toggle. Instead of hunting for one universal checkbox, verify:
1. Are credentials exposed to humans?
2. Are role assignments and trust policies valid?
3. Is there any portal/console login path via linked human accounts or service users?
4. Do tokens match issuer/audience/scope and expiration?
5. Does it hold rights to impersonate, create keys, or assign roles?
6. Is there evidence of humans using service credentials outside valid runtimes?

### 8.3. CI/CD Pipelines Must Not Use Shared Console Accounts

Pipelines should use workload federation/short-lived scoped identities where supported. A named human signing into a cloud portal and pasting an admin token into a pipeline creates:
- Dependence on the person and their MFA session.
- Difficult revocation on Leaver.
- Overbroad job grants.
- Credentials leaked in runners/artifacts.
- Broken SoD between code author, approver, and deployer.

## 9. IdP, SSO, and OAuth/OIDC: Choosing the Right Protocol

An organization may govern both humans and apps in the same IdP, yet **authentication flows** carry different meanings.

| Case | Typical Flow/Context | Key Considerations |
| --- | --- | --- |
| Employee logs into web app | OIDC Authorization Code or SAML SSO. | Human sessions, MFA, Conditional Access, and user permissions. |
| Backend calls API automatically | OAuth 2.0 Client Credentials / workload federation. | App-only context, issuer, audience, scope, client auth. |
| Service calls on user's behalf | Delegated/on-behalf-of flow if supported. | Validate both caller workload and end-user context per policy. |
| UI-only RPA with no API | Robot session per platform policy. | May need browser/desktop auth; never disable MFA by default. |
| Recovery account when IdP fails | Dedicated break-glass path. | Must be independent of the failed dependency, with audit/custody. |

### 9.1. Interactive OIDC vs. App-Only Tokens

In OIDC Authorization Code, the **end user** typically authenticates at the IdP via browser; the relying party receives an ID token/session. In OAuth Client Credentials, the client authenticates **as an application** to receive an access token.

Never use an **ID token** in place of an access token to call APIs. Never treat `client_id` as a secret. Resource servers must validate issuer, audience, expiration, token binding where applicable, scopes/roles, and resource-level authorization.

### 9.2. Avoid Building Automation on User Password Grants

Flows sending raw username/password (commonly `password grant`/ROPC) heighten human credential exposure and clash with modern MFA. Never choose it merely to "headless-ify" a human or service user. Prefer **appropriate machine-to-machine protocols** or governed RPA mechanisms.

### 9.3. Device Authorization Flow Is Not a Bot MFA Trick

OAuth Device Authorization Grant is built for input-constrained devices where **a human performs authorization on a second device**. Using it for a robot to silently simulate a human or harvest tokens without human authority misuses the flow and introduces phishing risk. Workloads should use appropriate app-only flows/identities.

### 9.4. An SSO Portal Bot Tile Does Not Prove Safety

A portal may expose app tiles per assignment. Seeing a tile or logging in through a browser **does not prove permissions match business need**, nor guarantee sessions terminate when the service account changes. Inspect **target permissions and session lifecycles**.

## 10. RPA: When Bots Must Drive User Interfaces

**Robotic Process Automation (RPA)** commonly appears in two forms:
- **Attended automation**: bot assists an active human, usually running under the human's session.
- **Unattended automation**: bot runs autonomously in a designated environment, potentially opening a desktop/browser session under a robot account.

Not every RPA process needs a shared service account with interactive login. Whenever a system offers **stable APIs, webhooks, scheduled jobs, or machine-to-machine integrations**, those paths are far easier to scope and audit.

### 10.1. When No API Exists

A legacy GUI-only app may require an unattended robot account. Instead of giving `svc-admin` access everywhere, design:
- **Dedicated robot identity** per use case, environment, and app.
- Clear service owner/business sponsor and technical owner.
- Separately approved **interactive exception**, reviewed periodically.
- **Exclusive authorized** robot host/VDI/broker.
- Credentials protected by a vault or RPA credential manager.
- Only **required UI roles/actions** assigned.
- Humans prohibited from using the robot account outside workflows.
- Session/activity logs, job ID, queue ID, and incident correlation.
- Timeouts, concurrent session limits, and session termination.
- Evaluated compatible MFA/auth mechanisms rather than disabling MFA globally.
- A roadmap to migrate to APIs/standard integrations when the app upgrades.

### 10.2. Separating Approver from Executing Robot

If an RPA bot creates and also approves payments, SoD breaks even with nobody sitting at the UI. Transaction approvals require an independent actor when policy dictates. One technical account shared across workflows lacks proper attribution.

### 10.3. Preserving Attribution

~~~text
Robot identity: rpa-invoice-processor-prod
Job ID: run-2026-1042
Business task: invoice-approval-assist
Human sponsor: finance-operations
Target: legacy-erp
Allowed host: rpa-runner-vn-02
Credential source: managed vault
Session: brokered/recorded as supported
Transaction maker/checker: independent human identity
~~~

The target may see only the robot account. The RPA/IGA platform must link **job ID, robot identity, human approver, and target transaction ID** for traceability without fabricating human login events.

### 10.4. RPA Accounts Are Conditional Exceptions, Not the Default

If a robot account requires a long-lived password due to a legacy app, define **rotation, retrieval, expiry/review, offboarding, session controls, and compromised-credential response**. The fewer interactive logins exist, the smaller the attack surface.

## 11. Legacy Service Accounts: Handling Interactive Login Exceptions

Older applications sometimes:
- Require a Windows user signed into a desktop before starting processes.
- Require a desktop session to print/export reports.
- Lack OAuth app-only or managed identity support.
- Use a technical user for UI-based administrative tasks.
- Have operational scripts relying on a service user's shell.

These are **design constraints** to govern, not excuses to drop all controls.

### 11.1. Exception Evaluation Steps

1. **Verify product limitation**: is there genuinely no API/service execution equivalent?
2. **Define the task**: exact action/resource and minimum privilege?
3. **Separate accounts**: can a dedicated robot/maintenance account be created separate from the core service account?
4. **Constrain host/network**: allowed machines/jump hosts only.
5. **MFA/credential controls**: evaluate valid auth methods usable by automation.
6. **Actor attribution**: who/what opened the session, and under which ticket?
7. **SoD/approval**: are there sensitive actions needing an independent reviewer?
8. **Time limit**: JIT/PAM session or exception expiration date.
9. **Monitoring/audit**: OS logs, app transactions, and privileged commands.
10. **Retirement plan**: who is accountable for replacing the legacy mechanism?

### 11.2. Never Enable Interactive Login on Domain-Wide Service Accounts

If GUI access is unavoidable, **split functions/credentials**: keep a narrow robot account for UI separate from the backend service account. Avoid accounts combining RDP access, local admin/domain-wide rights, and database credentials known to multiple people.

### 11.3. Exceptions Must Expire and Be Reviewed

Each exception needs `exceptionId`, business rationale, owner, allowed account/host/actions, start/end/review dates, approvers, compensating controls, target tests, and a remediation roadmap. **Never turn an exception into a permanent right** simply because a ticket was once approved.

## 12. Break-Glass Accounts vs. Service Accounts Used for Login

**Break-glass** is an emergency access path, usually for **authorized human operators** during IdP/SSO/PAM or control-plane outages. This is a **different use case** from batch service accounts.

A break-glass account may need **interactive console/portal login**. However, it must be:
- Prepared and tested prior to outages.
- Assigned an owner, custody controls, and authorized retrievers.
- Configured with an authentication mechanism resilient to the failure mode.
- Equipped with alerting/session logging or fallback evidence.
- Used strictly under policy-permitted emergencies.
- Scoped/time-bounded where feasible, with post-use review.
- Rotated/resealed after use per policy.
- Not wholly dependent on the very IdP that failed.

### 12.1. Never Casually Treat a Service Account as Break-Glass

An account `svc-database` whose password is shared across multiple jobs must not become an uncontrolled "emergency admin login." That mixes **availability dependencies, attribution, and permissions**. Maintain a separate, bounded, properly governed recovery path.

### 12.2. Ticket Expiry Does Not Mean Access Ended

If an emergency ticket expires while an RDP/SSH session or OAuth token remains usable, **actual privileged access may linger**. Enforce revocation/rotation/session termination and target readback; never equate `EXPIRED` with `VERIFIED_CLOSED`.

## 13. PAM/JIT: Debugging Services Without Sharing Passwords

A safer operational model:

~~~mermaid
sequenceDiagram
    autonumber
    actor O as Named operator
    participant IDP as IdP/MFA
    participant PAM as PAM/JIT
    participant POL as IAM policy
    participant T as Target host/application
    participant AUD as Audit
    O->>IDP: Authenticate as individual
    IDP-->>O: Authenticated session
    O->>PAM: Request scoped maintenance, ticket, duration
    PAM->>POL: Eligibility, SoD, owner approval
    POL-->>PAM: Permit within policy
    PAM->>T: Broker target access; no shared password disclosure if supported
    T-->>PAM: Scoped privileged session
    PAM-->>AUD: Person, request, target, session ID
    O->>T: Perform approved maintenance
    PAM->>T: Close/revoke when ending or expired
    PAM-->>AUD: Revocation + verification
~~~

### 13.1. Named Operator First, Privilege Second

Maintainers **sign in with personal identities**, never using `svc-app` as their own identity. PAM can broker/proxy target access using privileged credentials or grant JIT entitlements depending on the product. What matters is **identifying the real human and bounding scope**.

### 13.2. Never Equate PAM Recording with Prevention

Session recording aids auditing, yet if PAM lets an operator wield an overprivileged service account out of scope or fails to kill sessions upon expiry, least privilege is not enforced. Require **command/resource restrictions, approvals, expiration, and readback**.

### 13.3. Separate Job Editing from IAM Policy Editing

Anyone able to create/rotate service credentials can often build a login path for themselves. Changing policies, resetting passwords, enabling interactive login, granting RDP rights, or adding admin groups require **privileged change governance** and independent approvals when risk warrants.

## 14. MFA and Conditional Access for Non-human Accounts

### 14.1. Why Human MFA Cannot Be Forced on Every Machine Request

A daemon running 24/7 cannot tap a push notification or touch FIDO2 every minute. Workloads need appropriate **machine authentication**:
- mTLS/key possession.
- Short-lived workload tokens.
- Trusted issuer + audience/subject bindings.
- Managed identity/federation.
- Hardware-backed keys or platform attestation where needed.
- Vault/PAM and credential rotation.

**Lacking interactive MFA does not mean skipping authentication.** Workload security is established via appropriate trust and credential controls, not by disabling signature/scope validation.

### 14.2. When Operators Administer Technical Accounts

Humans requesting machine admin privileges must pass **human MFA/step-up** per risk. For GUI robot exceptions, use platform-supported auth and policy approval; never add "MFA excluded" to an entire service-account group just because one legacy bot cannot handle push MFA.

### 14.3. Conditional Access Varies in Scope

IdPs may offer distinct policies for **users**, **workload identities/service principals**, or **sign-in risk**, depending on product and licensing/configuration. Never assume one rule labeled "Block interactive login for service accounts" covers **every IdP and every app**.

Check separately:
- Human browser/console sign-ins.
- Service principal sign-ins.
- OAuth client credentials.
- Legacy/basic auth protocols.
- Direct application/local logins bypassing the IdP.
- RPA/automation exceptions.

### 14.4. Never Configure Blanket Exceptions

An overly broad MFA/conditional access exception lets attackers use a service user's password in a browser from any device. When an exception must exist, constrain **account, app, protocol, trusted execution location, resource, duration, and monitoring** per system capability.

## 15. SCIM and Account Status: Active Does Not Mean Interactive

**SCIM 2.0** standardizes common User/Group provisioning and provider extensions, yet **does not define a universal `interactiveLoginAllowed` User attribute** to block interactive logins across all systems.

An account modeled as a SCIM `User` may serve:
- A human user.
- A robot/service account in a specific product.
- A shared technical account (suboptimal).
- A local/app-only principal mapped by a connector.

### 15.1. Caution with `active=false`

SCIM User `active=false` is commonly interpreted by providers to deactivate the account per app semantics; it may **block legitimate workload/API operations**, not just desktop login. If your goal is blocking interactive login while keeping batches/services running, never use `active=false` as a "universal non-interactive switch" without checking provider behavior.

### 15.2. Use the Right Source of Authority

For example, the IdP manages app assignment while the target SaaS enforces local login policies. Removing an IdP group may not block local password sign-in if the target still permits it. Conversely, blocking local UI logins without governing OAuth client grants leaves NHIs unguarded.

### 15.3. Deprovisioning on Retirement

When a service account genuinely retires, address:
- IdP/directory account and app assignments.
- SCIM Users/Groups or target-specific roles.
- API keys, OAuth client registrations, secrets/certificates.
- Local accounts and sessions.
- Dynamic memberships/direct grants.
- Reconciliation to verify no re-provisioning occurs.

**A successful SCIM response does not prove all credentials lost access.**

## 16. RBAC/ABAC: Blocking Access by Actor, Channel, and Context

Good policies evaluate **identity type and access channel**, never trusting client-asserted claims.

~~~text
function allowInteractiveSession(subject, loginContext, resource):
    if subject.lifecycleStatus != ACTIVE:
        return DENY

    if subject.accountClass in {SERVICE, WORKLOAD, AUTOMATION}:
        exception = trustedPolicy.findActiveException(
            subject.identityId,
            loginContext.protocol,
            resource.id,
            loginContext.trustedTime
        )

        if exception missing or exception.controlsNotSatisfied:
            return DENY

    if not subject.hasExplicitLoginRight(resource, loginContext.channel):
        return DENY

    if not trustedAuthenticationAssuranceSatisfiesPolicy:
        return DENY

    return evaluateResourceRBACAndABAC()
~~~

This is **conceptual pseudocode**: in real environments, different platforms enforce logon rights, protocol restrictions, and PEPs differently. A "human/service" flag from a request header is never trustworthy evidence.

### 16.1. Blocking UI Alone Is Not Enough; Reduce Roles

A service account blocked from RDP yet holding `DomainAdmin` or `DatabaseSuperuser` still poses severe risk over the network/APIs. **Deny interactive** and **least privilege** are two distinct control layers.

### 16.2. Scope by Environment

A production robot account must not run in staging, or vice versa, when trust boundaries differ:
- Environment-specific identities.
- Exact resource scopes.
- Allowed execution hosts/runners.
- Appropriate network controls and egress constraints.
- Dedicated secret vaults and credential rotation.
- Auditing by tenant, action, app, and job.

### 16.3. Separation of Duties in Administration

The person requesting interactive login for a service account should not simultaneously approve the exception and delete their own logs when policy requires independence. Enforce **SoD approvals** and protect account policy configuration rights.

## 17. Source of Truth and Inventory of Non-human Accounts

No policy can be verified if the organization does not know **which NHIs exist**.

### 17.1. Fields to Manage

| Field | Why It Matters |
| --- | --- |
| `machineIdentityId` | Stable identifier for workload/service. |
| `accountId`, `system`, `tenant` | Concrete account in OS/IdP/SaaS/cloud/DB. |
| `accountClass` | `SERVICE`, `WORKLOAD`, `RPA`, `EMERGENCY`, or matching type. |
| `businessPurpose` | Why it exists and permitted tasks. |
| `ownerTeam` / `sponsor` | Who is accountable and handles alerts. |
| `environment`, `allowedHosts` | Bounds where it may run/sign in. |
| `interactivePolicy` | `DENY_BY_DEFAULT` or conditional `EXCEPTION_APPROVED`. |
| `allowedProtocols` | RDP, SSH, web GUI, API, service/batch per policy. |
| `credentialRefs` | Credential type, management location, expiry/rotation, no plaintext. |
| `entitlementRefs` | Roles/groups/direct grants and effective permissions. |
| `reviewDueAt`, `exceptionExpiresAt` | Review date and exception expiration. |
| `lifecycleState` | Active, Suspended, Retired, VerifiedClosed. |
| `targetEvidence` | Enforcement state and readback. |

### 17.2. Discovery Sources

- Active Directory/directory service accounts and gMSAs.
- Windows services, scheduled tasks, host logon events.
- Linux OS users, systemd units, cron/SSH configs.
- Cloud service principals/managed identities, role assignments.
- Kubernetes ServiceAccounts, RoleBindings, and tokens.
- OAuth clients, API gateway keys, SaaS technical users.
- RPA/VDI orchestration platforms, robot credential vaults.
- Database technical accounts and secret managers.
- IAM/IGA certification/approval records, CMDB/service catalogs.

An organization checking only "accounts starting with `svc_`" will miss human-named bots/service users. Use **multi-source classification** and owner attestations.

### 17.3. Never Infer an Account Is Useless from Low Login Counts

A DR/recovery identity may go unused for months yet remain critical. Never auto-disable solely because `lastInteractiveLoginAt=null`. Verify **service purpose, dependencies, owner, scheduled usage, and emergency readiness**.

## 18. JML: Staff Joiner Should Never Spawn Shared Service Logins

During **Joiner**, HRIS/contractor registries verify person identity, manager, and assignment. Employees receive IdP/human SSO accounts per policy.

A common design mistake is: to let a new employee troubleshoot, an admin shares the `svc-finance` password before the user receives proper permissions. This:
- Bypasses personal identity proofing/authorization.
- Destroys attribution.
- Creates prolonged credential exposure.
- Omits employee-linked access reviews.
- Makes revocation hard when the employee leaves.

### 18.1. The Right Way

- Verify Joiner identity via HRIS.
- Provision a named human account/SSO and appropriate MFA.
- Assign minimal support/operator roles via RBAC/ABAC and approval.
- Provide privileged access via PAM/JIT when needed.
- Never let humans sign in directly using service identities.
- Keep service identities dedicated to workloads.

### 18.2. Workload Joiner

When a new service deploys:
- Owner registers workload/service.
- IAM issues identity/credentials per trust.
- Grant only needed machine-to-machine roles.
- Configure default deny-interactive where the platform supports the concept.
- Test that services/batches keep working.
- Record inventory and rotation schedules.

**Never confuse human JML with service lifecycles**; they connect via ownership.

## 19. Mover: Owner Changes Roles While Workload Keeps Running

For example, Lan manages `billing-etl` and transfers from Finance Data to Security.

### 19.1. Separating Two Handling Tracks

**Human Mover track:**
- Remove Lan from secret-manager admin, CI/CD deploy, database owner, and NHI management roles no longer justified.
- Re-evaluate PAM eligibility/SSO app assignments.
- Block Lan from opening interactive sessions via robot/service accounts.
- Address PATs, SSH keys, or credentials Lan previously controlled.

**Workload continuity track:**
- Update `ownerTeam`/`sponsor` of `billing-etl`.
- Keep the workload running with valid least privilege.
- Check whether credentials need rotation.
- Review interactive/RPA exceptions, if any, with the new approver.
- Never delete the service account just because the human owner moved.

### 19.2. Risk When Old and New Permissions Overlap

An engineer moving to audit who retains permission to open interactive logins as `svc-payments-admin` can act outside their new role. Revoke management paths **at `effectiveAt`**, without waiting for the new manager to approve unrelated rights.

### 19.3. Never Reuse Old Exceptions for New Roles

An interactive exception tied to Operations support duties must not carry over when the person transfers to Finance. Re-evaluate **purpose, scope, approvers, allowed hosts, and effective dates**.

## 20. Leaver: Departure Does Not Mean Stopping Services

Once HRIS/contractor sources confirm an effective Leaver:
1. Disable human IdP/SSO accounts and privileged identities per policy.
2. Remove management rights across workloads, vaults, CI/CD, cloud IAM, and RPA orchestrators.
3. Revoke personal PATs/API tokens and SSH keys.
4. Address shared service secrets the person saw/could retrieve; **rotate per risk**.
5. Terminate any no-longer-authorized interactive service-account sessions.
6. Transfer owner/sponsor and on-call responsibilities.
7. Check approvals/delegations/exceptions still naming the departed person.
8. Reconcile target accounts, group memberships, direct grants, and session/token access.
9. Keep workloads running if business purpose and valid owners remain.

### 20.1. Service Accounts Do Not Automatically Become Leavers

A payment service running under `svc-payments` may still need to run after its creator departs. **Disabling the service account via `active=false` solely to process a human Leaver** can take down payments. Revoke **human permissions**, assess shared credential exposure, and run an independent **service lifecycle review**.

### 20.2. When a Service Password Was Shared

If a Leaver knew a service password capable of RDP/SSH, disabling human SSO **does not guarantee** they lost access. Must:
- Rotate/disable affected credentials and open sessions.
- Enforce interactive logon denial on the service account per policy.
- Inspect host/network paths.
- Check logs for post-cutoff credential use.
- Maintain service availability via managed credentials/rollover if needed.

### 20.3. Rehire

Returning employees must not automatically regain access to service accounts they knew previously. Require identity revalidation, fresh approvals, and least privilege for their current assignment.

## 21. Decommissioning Non-human Accounts and Residual Access

When a service/job genuinely retires, its technical accounts must be **deprovisioned** across the appropriate scope.

~~~mermaid
flowchart TD
    S["Service retired / use case ended"] --> I["Inventory identity, account, credential, sessions, grants"]
    I --> D["Compute desired access and dependencies"]
    D --> R["Revoke source-of-authority grants"]
    R --> T["Rotate/revoke keys, clients, tokens, sessions"]
    T --> V["Target readback + effective-access verification"]
    V --> Q{"Access still usable?"}
    Q -->|No| C["VERIFIED_CLOSED + audit"]
    Q -->|Yes| M["REMEDIATION_REQUIRED + owner/SLA"]
    M --> R
~~~

### 21.1. Paths to Inspect

- OS local/domain accounts and interactive/service/batch rights.
- SCIM Users/Groups, IdP group/app assignments.
- Cloud service principals and resource-based IAM policies.
- Kubernetes ServiceAccounts, bindings/tokens.
- OAuth client secrets/certificates and token grants.
- Database users, direct SQL GRANTs, SSH keys.
- RPA credential vaults, scheduled robot jobs, desktop sessions.
- API keys/PATs and long-lived application sessions.
- PAM eligibility, active sessions, and emergency paths.

### 21.2. Revoking Interactive Rights Is Not Wiping Everything

If the use case only requires **blocking UI logins** while the service keeps running, retain service/batch capabilities and justified grants. Only when the service retires completely should **full deprovisioning** apply. Both require readback, negative tests, and audits.

### 21.3. Never Close Tickets Just Because a Connector Returned 200

A PATCH/group removal may succeed while:
- Password still logs into the app directly.
- Local account stays active.
- Token/cookie sessions remain uninvalidated.
- Direct DB roles survive.
- Dynamic groups re-provision membership.

Those are **residual access** requiring remediation; `APPROVED`/`EXECUTED` does not equal `VERIFIED_CLOSED`.

## 22. Detecting Anomalous Interactive Logins via Audit

### 22.1. Indicative Signals

| Signal | Possible Meaning | How to Verify |
| --- | --- | --- |
| Service account logs Windows logon type **2/10**. | Local/RDP interactive use. | Is there an approved robot/PAM exception? |
| Service user opens SSH shell from strange host. | Human/debug or misuse. | Source IP, command audit, owner, and incident. |
| NHI appears in **interactive IdP sign-in**. | Technical user used browser flow. | Auth flow, account classification. |
| OAuth client repeatedly uses user/password flow. | Automation using wrong protocol. | Client app, owner, IdP config. |
| Service credential used from a workstation. | Credential copied or shared. | Expected runners/hosts, PAM checkouts. |
| Robot account logs in outside schedule window. | Misuse/compromise or unusual task. | Job schedule, exceptions, incident. |
| Interactive session persists past expiry. | Privileged residual access. | Session/token state and target enforcement. |
| Service account creates new roles/credentials. | Escalation or permitted admin task? | Authorized workflow, IAM logs, SoD. |
| Multiple regions/hosts use the same service key. | Shared/copied or distributed workload. | Trust environment and deployment inventory. |
| Exception approver became Leaver. | Approval authority no longer valid. | Current JML status and delegation. |

**Alerts are not definitive proof of attack.** A logon type 3 may be normal service network authentication; never treat every network logon as interactive human access.

### 22.2. Audit Fields to Correlate

- `eventTime`, normalized timestamp/timezone.
- `accountId`, `machineIdentityId`, tenant/resource.
- `accountClass` and `ownerTeam`.
- `logonType`, protocol/flow if applicable.
- `sourceHost`, network/device, `targetHost`.
- `actorPersonIdentityId` if session was brokered via PAM or human-operated RPA job.
- `sessionId`, `jobId`, `ticketId`, `exceptionId`.
- `credentialRef` (reference, **never store secrets**).
- `policyDecision`, `reasonCode`, `result`, and target evidence.

### 22.3. Prevent Credential Exposure in Logging

Never log passwords, OTPs, private keys, full access tokens, session cookies, or RDP files holding secrets. Logs must be **access-controlled, retained per policy, and integrity-protected**, especially if monitored principals hold rights to alter monitoring.

## 23. Policy Model: Non-Interactive by Default, Constrained Exceptions

A policy may be structured as follows:

~~~text
POLICY NHI-INTERACTIVE-01

Default:
  SERVICE, WORKLOAD, API_CLIENT -> DENY interactive login

Allowed noninteractive:
  service/batch execution on registered hosts
  API workload federation / mTLS / client credentials
  scoped target resource access

Exception categories:
  LEGACY_GUI_ROBOT
  APPROVED_MAINTENANCE
  PREDEFINED_EMERGENCY_RECOVERY

Exception required fields:
  accountId, owner, resource, protocol, allowed host,
  purpose, start, end, approvers, compensating controls,
  audit plan, revocation plan, reviewDueAt

Prohibited:
  self-approval for privileged exceptions
  one secret shared broadly across users
  blanket MFA bypass where not authorized
  indefinite unrestricted interactive admin
~~~

This is an **illustrative internal policy template**, not a deployment config for any specific Windows/IdP/cloud product. Some machine identities do not support interactive login at the product level; do not create "UI exceptions" for those types.

### 23.1. Scenario Decision Flow

~~~mermaid
flowchart TD
    Q["Login attempt + identity/account classification"] --> I{"Human named identity?"}
    I -->|Yes| H["Human SSO/MFA/role policy"]
    I -->|No| T{"Non-human account?"}
    T -->|Unknown| U["Investigate classification; no unverified exception"]
    T -->|Yes| C{"Interactive channel?"}
    C -->|No| N["Noninteractive service/workload AuthN + AuthZ"]
    C -->|Yes| E{"Approved scoped exception active?"}
    E -->|No| D["DENY + alert/audit"]
    E -->|Yes| V["Check owner, source, host, time, MFA/PAM, SoD"]
    V -->|Pass| P["PERMIT narrow session + monitoring"]
    V -->|Fail| D
~~~

### 23.2. No-Self-Approval and Delegation

A service owner may request an exception, yet elevated rights may require **independent Security, resource owner, or risk owner** approval. Never use two accounts belonging to the same person to fake two approvals when policy mandates two distinct humans. Delegations must be scoped/time-bounded and never exceed authority.

## 24. Illustrative Exception Record JSON

~~~json
{
  "accountId": "rpa-invoice-processor-prod",
  "accountClass": "RPA_ROBOT",
  "machineIdentityId": "robot-finance-invoice-prod",
  "ownerTeamRef": "finance-operations",
  "target": {
    "applicationRef": "legacy-erp",
    "tenantRef": "tenant-vn",
    "resourceScope": "invoice-processing"
  },
  "interactiveAccess": {
    "defaultPolicy": "DENY",
    "exceptionId": "NHI-EX-2026-007",
    "approved": true,
    "allowedChannels": ["GUI_SESSION"],
    "allowedHosts": ["rpa-runner-vn-02"],
    "validFrom": "2026-12-02T09:00:00+07:00",
    "validUntil": "2026-12-02T17:00:00+07:00",
    "controlRefs": [
      "vault-managed-credential",
      "session-monitoring",
      "transaction-approval-sod"
    ]
  },
  "access": {
    "roleRefs": ["InvoiceProcessingRobot"],
    "privilegedOperations": "NONE"
  },
  "lifecycle": {
    "status": "ACTIVE",
    "reviewPolicyRef": "rpa-quarterly-access-review"
  },
  "verification": {
    "interactiveExceptionActive": "PENDING_TARGET_CHECK"
  }
}
~~~

This is an **illustrative internal schema**, not a standard SCIM extension or OIDC claim. `approved=true` in a registry **does not automatically cause Windows, SaaS, or an RPA broker to enforce the exception**. Targets must evaluate policy or be configured accordingly, followed by readback/testing.

### 24.1. Session Record Bound to Human or Job

~~~json
{
  "eventId": "interactive-attempt-2026-0910",
  "time": "2026-12-02T10:15:00+07:00",
  "accountId": "rpa-invoice-processor-prod",
  "jobId": "rpa-run-3018",
  "sourceHost": "rpa-runner-vn-02",
  "targetApplication": "legacy-erp",
  "loginChannel": "GUI_SESSION",
  "policyRef": "NHI-EX-2026-007",
  "decision": "PERMIT",
  "sessionRef": "rpa-session-991",
  "credentialRef": "vault-secret-ref-27"
}
~~~

Logs should never hold plaintext secrets or full tokens. If the account is human-operated via PAM, add **actor person ID** from authoritative evidence.

## 25. Pseudocode: Checking Interactive Sessions for Technical Accounts

~~~text
function decideInteractiveLogin(accountId, context, now):
    account = resolveTrustedAccountAndMachineIdentity(accountId)
    if account missing or account.status != ACTIVE:
        return DENY

    if context.channel is not INTERACTIVE:
        return evaluateNonInteractiveAuthNAndAuthZ()

    if account.classification == HUMAN:
        return evaluateHumanLoginPolicy(context, account)

    if account.classification not in {SERVICE, RPA_ROBOT, AUTOMATION}:
        return DENY

    exception = loadCurrentApprovedException(
        account.machineIdentityId, account.target, context.channel
    )

    if exception missing or exception.versionInvalid:
        return DENY

    if now < exception.validFrom or now >= exception.validUntil:
        return DENY

    if context.sourceHost not in exception.allowedHosts:
        return DENY

    if not exception.hasRequiredIndependentApprovals:
        return DENY

    if not exception.compensatingControlsActive:
        return DENY

    if not authenticationAssuranceMeetsPolicy(context):
        return DENY

    if account.ownerTeamMissing or account.serviceRetired:
        return DENY

    return evaluateScopedTargetAuthorization(account, context)
~~~

This is **conceptual pseudocode**, not a ready-made IAM function. Real deployments must prevent time-of-check/time-of-use bugs, stale directory reads, race conditions, forged client contexts, and bypasses via local/app-specific logins.

### 25.1. Never Use Client-Submitted Account Types

A browser request might send `accountClass=HUMAN`, yet the system must retrieve classification from a **trusted identity registry/target policy**. Likewise, self-reported source IPs or user agents are insufficient proof of actor. Use platform logs, session brokers, and verified device/network identities where applicable.

### 25.2. Expiry Must Take Effect at the Target

If an exception expires at 17:00 while a SaaS session stays alive until 20:00, the process fails to **enforce the time limit**. Use session termination, claim/credential revocation, runtime checks, or shortened session TTLs per target capabilities—never merely flip an `expired=true` flag in IAM.

## 26. Sample Audit and Detection Rule Design

### 26.1. Normalized Event Format

~~~json
{
  "eventType": "NHI_INTERACTIVE_LOGIN",
  "timestamp": "2026-12-02T09:15:00Z",
  "accountRef": "svc-report-export",
  "machineIdentityRef": "service-report-export-prod",
  "accountClass": "SERVICE",
  "platform": "WINDOWS",
  "logonType": 10,
  "sourceHost": "admin-workstation-17",
  "targetHost": "app-server-02",
  "approvedExceptionRef": null,
  "decision": "ALERT",
  "severity": "HIGH"
}
~~~

Example event normalized from Windows logs; **`logonType=10` is not a universal JSON field emitted natively by Windows in this exact schema**. SIEMs typically ingest and normalize heterogeneous logs.

### 26.2. Monitoring Logic

~~~text
if event.accountClass in {SERVICE, WORKLOAD, RPA_ROBOT}
   and event.loginChannel is INTERACTIVE:
    if no approved matching exception
       or event.sourceHost not allowed
       or event.timestamp outside exception window:
        alert security + account owner
        consider containment according to policy
~~~

Account for false positives:
- Legitimate GUI RPA.
- Scheduled tasks that are non-interactive.
- Windows type 3 service network authentication.
- PAM-brokered maintenance.
- Policy-compliant break-glass emergency recovery.

### 26.3. Response When Misuse Is Detected

- Identify account, source host, target, timestamp, and owner.
- Verify exceptions/tickets and which human or job truly used the account.
- Preserve logs, session metadata, and event correlation.
- If unauthorized: block interactive path, lock sessions, isolate host or credential as appropriate.
- Inspect admin rights/direct grants, tokens, and secret exposure.
- Rotate/revoke credentials if leak risk exists; avoid uncoordinated service outages.
- Reconcile performed actions and check for privilege escalation.
- Document incident/remediation, root cause, corrective controls, and validation.

Never blindly disable a critical production service account on an unverified alert if availability impact is severe; use tiered risk containment playbooks, yet **never delay** stopping active harmful behavior.

## 27. End-to-End Scenario: Service Account Used for Production RDP Debugging

**Context:** A reporting app runs on a Windows server under domain account `svc-reports`. The account can read certain secrets and connect to the database. A new engineer lacks server access, so a manager shares the `svc-reports` password to RDP in and debug an error.

### 27.1. What Is Wrong

1. The engineer uses the service's identity instead of an employee identity.
2. Windows logs show `svc-reports`, lacking human attribution.
3. The service password is disclosed to a human and can be reused off-task.
4. RDP opens a new access path beyond service execution.
5. When the engineer becomes a Mover/Leaver, disabling personal SSO will not block the known service password.
6. If the account holds broad DB/network rights, attackers can abuse it.
7. Rotating the password abruptly can stop the service from starting without rollout coordination.

### 27.2. Remediation

- Engineer logs into jump hosts/targets using a **named human account** per policy.
- Grant minimal troubleshooting rights or scoped PAM/JIT elevation tied to a ticket.
- Block local/RDP interactive login for `svc-reports` on applicable hosts **after testing the service still runs**.
- Consider migrating to gMSA or platform-managed service credentials where appropriate.
- Safely rotate the shared password and check all dependent services.
- Inspect Windows logon events, source hosts, credential usage, and target actions.
- Review database/direct roles and reduce unneeded privileges.
- Document owner, access review, session/token validation, and remediation.

### 27.3. Results to Prove

| Test | Expected Result |
| --- | --- |
| Service restarts post-deployment/reboot. | Operates with authorized account/credential. |
| Employee debugs via personal account through PAM. | Reaches only approved hosts and actions. |
| Someone attempts RDP as `svc-reports`. | Denied by policy on target hosts. |
| Unauthorized host calls DB with old key. | Old credential revoked or blocked. |
| Configuration edit logs. | Attributes human, jump host, and ticket. |
| Former staff becomes Leaver. | Retains no unjustified secrets or workload admin rights. |

**Never conclude remediation is done just by enabling Deny RDP**: if the password leaked, **service credential rotation, network logons, and direct API/DB access checks** remain mandatory.

## 28. Scenario: Unattended RPA in a Legacy ERP System

An invoice-processing robot logs into an ERP app that only supports GUI, with no authorized API.

### 28.1. Desired Design

- Dedicated robot account: `rpa-invoice-prod`.
- Classified **RPA_ROBOT**, not mistaken for human identity.
- Holds only owner-approved UI roles for invoice handling.
- Interacts strictly from registered runners/VDIs.
- Vault-protected credentials with rotation/custody and secret masking.
- An approved **interactive exception** with owner/risk review/expiry.
- Bot cannot approve payments it created when transaction SoD requires a separate human.
- RPA job audits link transaction ID, session, business approver, and artifact.
- Detection for logins from unfamiliar sources, off-hours, or altered roles.
- Plan to migrate to APIs once ERP upgrades.

### 28.2. When the Bot Owner Leaves

Do not delete the bot account immediately if the job still runs. Transfer ownership, revoke the former person's rights in RPA/vault/ERP, rotate risky credentials, revalidate the interactive exception, and audit transactions.

### 28.3. When the Bot Is No Longer Needed

Disable schedules/runners, remove ERP roles/accounts and interactive exceptions, revoke secrets/sessions, read back target access, and ensure connector reruns do not re-enable jobs.

## 29. Scenario: CI/CD Pipeline Using a Human Account to Deploy

A pipeline uses an employee's username/password to log into a cloud console and copy a session token for deployment. Consequences:
- Pipeline depends on a person/password/MFA and breaks on Leaver.
- Tokens and passwords can leak in runners/logs.
- Cloud audits attribute deployments to that human rather than the workload/job.
- Permissions are typically overbroad and unbound to artifacts.
- SoD between commits and production deploys is easily bypassed.

### 29.1. Redesign

1. Register a logical workload identity for the pipeline.
2. Use federation/managed identity or appropriate client authentication.
3. Bind subject/audience/issuer and repository/environment/workflow in trust policies.
4. Issue short-lived tokens with minimal role/resource scope.
5. Require independent approval before prod deploy if SoD policy demands.
6. Log job ID, code revision/artifact, approver actor, and target.
7. Revoke human password grants/old tokens and verify the pipeline still runs.
8. On owner Mover/Leaver, transfer ownership and revoke **human permissions** without breaking the pipeline.

Never grant pipelines `iam:assign-role` or ability to alter approval policies uncontrolled, as that creates a **self-escalation path** even without interactive login.

## 30. Interactive Login Testing Matrix

| Test | Scenario | Expected Result |
| --- | --- | --- |
| **T1** | Windows service account attempts console logon. | Denied on host per policy. |
| **T2** | Windows service account attempts RDP. | Denied unless valid exception exists. |
| **T3** | Same account starts registered service. | Service runs normally with needed rights. |
| **T4** | Authorized batch job runs on schedule. | Not blocked by confusing batch=interactive. |
| **T5** | Valid service network authentication. | Evaluated by proper AuthZ; not false-flagged across all type 3. |
| **T6** | SSH shell as Linux service user. | Denied if forbidden by policy, without breaking daemon. |
| **T7** | Service private key used from unfamiliar workstation. | Denied/alerted per trust/policy; investigate exposure. |
| **T8** | OAuth client credentials used properly app-only. | API Permits scoped calls without browser user session. |
| **T9** | Browser interactive login with unexempt service account. | Denied/audited. |
| **T10** | IdP conditional access covers only humans while service principal stays overbroad. | Enforce separate service-principal policy/target AuthZ. |
| **T11** | Robot GUI login from valid runner inside approved window. | Permits narrow action and logs attribution/job ID. |
| **T12** | Robot GUI login from unfamiliar host. | Denied and alerted. |
| **T13** | Robot session persists past exception expiry. | Terminated/restricted; not marked Verified. |
| **T14** | Robot creates and self-approves same payment. | Blocked if transaction SoD required. |
| **T15** | Owner Mover while interactive exception stays active. | Re-evaluated and revoked if unjustified. |
| **T16** | Human owner Leaver while service still needed. | Human rights revoked; workload gets new owner. |
| **T17** | Leaver knew service password. | Rotate/revoke exposed credentials and sessions; keep service stable. |
| **T18** | SCIM `active=false` on active service account. | Avoid using to block interactive if it causes unintended downtime. |
| **T19** | Account retired yet OAuth key still works. | Closure fails; remediation required. |
| **T20** | Kubernetes ServiceAccount token from wrong pod. | Blocked by issuer/subject/audience/trust policy. |
| **T21** | PAM operator logs in with personal identity. | Proper attribution and least privilege. |
| **T22** | One person uses two accounts to self-approve exception. | SoD check blocks if independence required. |
| **T23** | Dynamic group re-adds service principal post-revoke. | Regrant detected; fix authoritative source. |
| **T24** | SIEM alert on NHI logon type 10 with approved RPA exception. | Recognized as valid yet still verifies host/time/actions. |

### 30.1. Positive and Negative Tests

- **Positive:** workloads continue calling APIs/starting services/running batches properly after interactive login is blocked.
- **Negative:** cannot open desktop/browser/shell sessions against policy.
- **Exception:** approved robot/emergency paths work within exact host, window, and scope.
- **Closure:** post-expiry/Leaver/retirement, accounts or credentials yield no unjustified access paths.
- **Audit:** distinguishes human actors, robot jobs, machine identities, and target actions.

Never run unauthorized access tests in production; use **authorized test accounts/systems, controlled test targets, or policy simulation**.

## 31. KPIs and Measuring Effectiveness

| KPI | Meaning | Caution |
| --- | --- | --- |
| **NHI inventory coverage** | Machine/service/robot accounts in inventory. | Do not count only `svc_` prefixes. |
| **Owner coverage** | NHIs with current `ownerTeam`/business purpose. | Leaver owners do not count as valid. |
| **Interactive-deny coverage** | Share of eligible NHIs enforcing UI/shell/RDP blocks. | Measure on actual hosts/targets, not just policy registries. |
| **Interactive NHI sign-ins** | Interactive sessions by account, host, exception. | Valid RPA exceptions differ from unauthorized logins. |
| **Unapproved interactive incidents** | Sessions lacking policy/exception. | Never infer 100% from a single log type. |
| **Exception expiry compliance** | Exceptions end on time and sessions terminate. | `EXPIRED` in a ticket is not target-verified. |
| **Shared credential count** | Secrets/service accounts shared across workloads/humans. | Separate legitimate replicas from cross-service sharing. |
| **Secret exposure response latency** | Time to block unauthorized credential use. | Rotating keys alone may not stop an attacker inside the workload. |
| **Human-owner Leaver handover SLA** | Time to transfer owners/revoke departed staff access. | Never delete still-valid services. |
| **API-first migration progress** | Legacy GUI bots replaced by standard integrations. | Never sacrifice business controls/SoD. |
| **Residual interactive access** | Sessions/tokens/logins remaining valid past revoke deadline. | Require target-side evidence. |
| **SoD exceptions reviewed** | Exceptions holding independent owner/risk approvals. | Approval click counts do not measure quality. |
| **Target verification rate** | Verifying both interactive denial and service continuity. | Isolated 200/403 logs are insufficient. |

**There is no universal target percentage** across all systems; segment by sensitivity, privilege, environment, automation type, and observability.

## 32. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating service accounts as handy RDP debug users. | Lost attribution and leaked passwords. | Named human accounts + PAM/JIT. |
| Setting `Deny log on locally` and assuming service is fully safe. | Network/API privileges stay broad. | Least privilege and grant-path reviews. |
| Stripping all service/batch logon rights to "block login." | Services/jobs halt. | Block interactive types selectively; test continuity. |
| Exempting all NHIs from MFA/Conditional Access globally. | Humans can use service passwords via browser. | Machine-specific AuthN + scoped GUI exceptions. |
| Requiring API bots to answer MFA push every call. | Automation breaks, incentivizing workarounds. | Client credentials/federation/mTLS. |
| Using an employee's OIDC browser session as CI/CD credential. | Depends on human Leaver and leaks tokens. | Workload identities and protected deployment approvals. |
| Sharing one account/secret across RPA and backend services. | Wide blast radius, hard revocation. | Split identities by purpose/trust boundary. |
| Treating Kubernetes ServiceAccounts as Windows/Linux interactive users. | Controls applied in the wrong place. | Token/issuer/RBAC/runtime controls. |
| Relying solely on `svc_` prefixes for inventory. | Misses human-named bots/technical accounts. | Multi-source discovery and ownership. |
| Treating Windows logon type 3 alone as human misuse. | False positives. | Correlate protocol/host/job/use case. |
| Approving indefinite exceptions. | Interactive privilege becomes permanent. | Scope, expiry, re-approval, target verification. |
| Letting robots create and self-approve transactions. | SoD bypassed. | Independent transaction controls. |
| Using SCIM `active=false` to block GUI on an active service. | Service outage. | Provider-specific interactive policies. |
| Not rotating passwords when a knowledgeable employee leaves. | Leaver keeps an access path. | Credential exposure review and rotation. |
| Deleting machine identities when human owners become Leavers. | Workload outage. | Owner handover + human permission revocation. |
| Closing tickets once IdP groups are removed. | Local accounts/tokens/sessions persist. | Target readback and effective-access tests. |
| Forgetting shared emergency accounts in inventory. | Unattributed recovery misuse. | Dedicated break-glass governance. |
| Sending passwords/full tokens to SIEM. | Logs become a credential store. | Redaction and secret references. |

## 33. Design and Operations Checklist

### 33.1. Before Creating an NHI

- [ ] Accurately classify SERVICE/WORKLOAD/RPA/DEVICE/EMERGENCY/HUMAN.
- [ ] Assign owner team, service purpose, environment, and target account mapping.
- [ ] Determine whether the task truly needs machine-to-machine or GUI.
- [ ] Prefer API/federation/mTLS/managed identity where feasible.
- [ ] Never use human passwords for daemons/jobs.
- [ ] Never share secrets/admin accounts unnecessarily across trust boundaries.
- [ ] Grant minimal RBAC/ABAC permissions only.
- [ ] Enforce deny-interactive at enforceable layers, barring valid exceptions.
- [ ] Test that the account retains needed service/batch rights.
- [ ] Establish secret storage, rotation/expiry, auditing, and owner reviews.

### 33.2. For RPA or Legacy Exceptions

- [ ] Document why API/non-interactive options cannot meet the need.
- [ ] Use a dedicated robot/maintenance account separate from full-privilege backend identities.
- [ ] Exception specifies scope, host, protocol, duration, owner, and approvals.
- [ ] Product-compatible MFA/auth mechanism selected, avoiding blanket bypasses.
- [ ] PAM/RPA broker and secret vault protect credentials.
- [ ] Sensitive user actions/transactions enforce independent SoD where needed.
- [ ] Logs link sessions/jobs, targets, and requesters/approvers.
- [ ] Session termination and revocation/readback occur at expiration.
- [ ] Roadmap exists to migrate away from GUI dependencies.

### 33.3. During JML and Retirement

- [ ] Human Joiners use named SSO identities, never shared service passwords.
- [ ] Human Movers lose stale access to vaults, CI/CD, PAM, robots, and targets.
- [ ] Human Leavers have personal accounts disabled, secret exposures assessed, and ownership transferred.
- [ ] Never delete workloads retaining business purpose just because an owner left.
- [ ] When services retire, revoke OS/cloud/DB/SCIM/OAuth keys/tokens/sessions.
- [ ] Clean up direct grants, dynamic groups, and scheduled re-provisioning.
- [ ] Read back targets and verify negative interactive access.
- [ ] Test positive business tasks still run when only GUI login is blocked.
- [ ] Audits capture decision, actor/job, owner, policy, target, and timestamp.
- [ ] Mark `VERIFIED_CLOSED` only when no unjustified access paths remain.

## 34. Self-Check Exercises

### 34.1. Exercise A — Type 5 or Type 10?

A Windows service using `svc-report` generates logon type 5 on an app server, then the same account appears as logon type 10 from an unfamiliar workstation. How do the two events differ? Investigate by host/actor/exception and explain how to keep the service running while blocking RDP.

### 34.2. Exercise B — Linux Shell and APIs

A Linux service account has a `nologin` shell yet its API key still holds admin-creation permissions in another system. Why is "cannot log into a shell" short of least privilege? Design grant inventory and credential controls.

### 34.3. Exercise C — IdP and OAuth

A developer wants a batch job to sign into web SSO using human username/password because they are unfamiliar with OAuth client credentials. Distinguish interactive user flows, app-only tokens, and MFA, then propose the right architecture.

### 34.4. Exercise D — Unattended RPA

A bot must process invoices in a GUI-only ERP. Explain when an exception can be valid, required controls, how to separate maker/checker, and how to trace jobs to target transactions.

### 34.5. Exercise E — Break-Glass Is Not a Service Account

The IdP is offline. An operator suggests using the password of `svc-database-admin`, shared by three jobs. Propose a separate recovery path with custody/audits and explain why service credentials should never become human logins.

### 34.6. Exercise F — Human Mover/Leaver

The engineer owning `billing-etl` transfers teams and later leaves, while the workload account still holds DB INSERT rights. Which permissions must be kept vs. revoked? When should keys rotate and why not blindly delete the workload?

### 34.7. Exercise G — SCIM Inactive

A connector sends `active=false` for a User representing a service account to "block interactive login." The service API fails immediately. Where is the design flaw? Which policies block GUI selectively while preserving service operations?

### 34.8. Exercise H — Kubernetes Tokens

A Pod uses the `default` ServiceAccount holding `cluster-admin`; an attacker extracts the token from the Pod. Why doesn't Windows Deny RDP help? Which issuer, audience, K8s RBAC, token projection, namespace, and runtime controls are needed?

### 34.9. Exercise I — Tokens Outliving Expiry

A robot's interactive exception expires at 17:00, yet the browser session keeps processing invoices at 18:00. Why is an EXPIRED ticket not `VERIFIED_CLOSED`? Propose session termination and target negative tests.

### 34.10. Exercise J — SIEM Detection

Security creates a rule "every logon type 3 of `svc_*` is an attack," flooding thousands of alerts. Explain network/service/interactive logon differences and design a rule using account classification, logon types 2/10, hosts, exceptions, owners, and baselines.

### 34.11. Exercise K — Shared Credentials

Three workloads and two employees share the `svc-finance-admin` password. One workload retires and one employee leaves. Design separating principals, migrating each workload, rotating/revoking keys, and preserving business continuity.

### 34.12. Exercise L — Measuring Effectiveness

An organization reports blocking interactive login for 100% of NHIs in its IdP, yet local Windows accounts, RPA bots, and SaaS local logins were never inventoried. Is this 100% coverage? Build metrics anchored in **multi-source NHI inventory and target-enforced verification**.

**Key point to remember:** **Interactive login on a non-human account must be treated as a risky capability requiring explicit control**, not a default property of every service identity. Distinguish **interactive sessions** from **service/batch/network/API authentication**, protect **human attribution**, and **deny interactive by default** wherever enforceable, while keeping legitimate machine-to-machine workflows running. When legacy GUI/RPA or break-glass genuinely needs login, use **dedicated accounts/paths, approvals, PAM/credential vaults, scopes, time limits, SoD, and auditing**. Across the **Joiner–Mover–Leaver** IAM lifecycle, revoke **human admin** rights when unjustified, manage **workload owners** independently, and reconcile IdP/SSO, SCIM, RBAC/ABAC, and sessions/tokens/credentials until **actual target access** matches policy, eliminating **shared access and residual privilege**.
