# Boundaries for Applying MFA to Human Users vs. Machine Identities

## 1. Why Cannot the Same MFA Policy Be Applied to All Identities?

A company has two scenarios: an accountant logs in to approve payments, and a nightly service runs to reconcile data. The accountant is a **human**: they can verify via passkey, security key, or multiple factors when signing in. The reconciliation service is an **automated workload**: no human is constantly present to scan a fingerprint, tap a key, or read an OTP every night.

If the same "enter OTP code after password" requirement is imposed on every account, automated jobs can halt. Worse, operations teams might **embed a TOTP seed into a script** or create an MFA-exempt human account so the program can run. Both undermine the authentication goal.

**Principle of this lesson:** **Enforce appropriate MFA for humans at interactive authentication points; authenticate machine identities using cryptographic mechanisms and workload-specific policies.** Both identity types need strong protection, yet **human MFA** must not be conflated with **a machine using two token types or two network layers**.

This lesson belongs to the **Method Selection and Policy** chapter in the multi-factor authentication domain. It covers **general security** knowledge applicable to enterprises, cloud services, devices, payment systems, and internal systems; it is independent of any programming language.

After this lesson, you will be able to classify human identities and machine/workload identities; determine where MFA is required and where workload attestation/authentication is needed; choose among managed identity, certificates, mTLS, or short-lived tokens; and manage exceptions, privileges, credential lifecycles, and recovery plans.

## 2. Definitions: Who Is Proving Identity?

| Term | Nature | Examples | Notes |
|---|---|---|---|
| **Human identity** | Subject is a human capable of interacting with authentication prompts | Employees, administrators, customers | Needs MFA per policy; still requires authorization |
| **Machine / workload identity** | Non-human subject granted permissions to perform tasks | Web services, scheduled jobs, integration apps, software bots | Must prove the exact workload is authorized to access |
| **Service account / service principal** | Identity record used for an app/task; name and traits vary by system | `svc-reporting`, app registered in IdP | Not a human merely because it has a username |
| **Authenticator / credential** | Mechanism and material proving control of an identity | Passkey, private key, certificate, secret, token | Distinct from account name |
| **Access token / session token** | Issued value allowing access within a defined scope and lifetime | OAuth access token, session cookie | A valid token does not itself prove fresh human MFA |
| **Authorization** | Decides what a subject may do on which resources | Reading reports, deploying releases | Required for both humans and machines |

**A machine identity is not necessarily "a physical machine."** A workload can be a container, CI job, service in a cluster, or function lasting a few minutes. Conversely, an employee's laptop is a **device**, yet the person logging in remains a **human identity**. Classify by **the subject and how it is authorized**, not merely hardware type.

### 2.1. Three Questions to Define the Boundary

1. **Who decides to access?** Is a person actively logging in, or is a process operating autonomously?
2. **Who holds and uses the credential?** Does a human use an authenticator with user verification, or does a runtime hold a key/token itself?
3. **To whom are permissions granted and for how long?** Human session permissions, fixed service permissions, or temporary permissions arising from an approved action?

A system can involve **both identity types**: an administrator logs in with MFA to approve, and then a deployment service uses workload credentials. **Each boundary** must be protected rather than assuming MFA at the start of the workflow covers every subsequent action.

## 3. MFA for Humans: Where Should It Apply?

MFA uses evidence from **at least two appropriate authentication factor categories**: something the user knows, something they have/control, and/or biometric characteristics. A multi-factor cryptographic authenticator may also combine key control with local PIN/biometrics per policy.

### Typical Application Points

- **Interactive logins** to email, IdP/SSO, VPN, management interfaces, and systems holding sensitive data.
- **Privileged accounts**: administrators, payment approvers, personnel modifying authentication configs or granting permissions.
- **Step-up / reauthentication** when changing credentials, adding MFA methods, changing recovery addresses, accessing sensitive data, or executing high-value transactions.
- **Access recovery**: workflows must verify commensurately with risk, disallowing an arbitrary weak email path to bypass primary MFA.

### Choosing Methods by Risk

Prioritize **phishing-resistant FIDO2/WebAuthn, passkeys, or security keys** for critical accounts when supported and properly implemented. Password + TOTP still reduces risk if a password alone leaks, though OTP codes can be **relayed in real time**. SMS OTP adds SIM-swap risk and communication-channel dependency. Relying only on step counts or devices is insufficient to determine assurance level.

**MFA does not replace authorization or session controls.** After login, sessions/cookies can allow access without scanning biometrics on every request; enforce lifetimes, session revocation, and reauthentication where appropriate.

## 4. Machine Identities: Strong Authentication Without "Typing an OTP"

A workload must prove **it is the authorized process/service**, typically via cryptographic keys, runtime-issued platform identity, or evidence from a trusted system. It cannot meaningfully complete human interactive steps when no human is present.

| Machine Auth Method | Mechanism | When Suitable | Risks to Control |
|---|---|---|---|
| **Managed / workload identity** | Platform issues tokens to workload based on controlled runtime identity and boundaries | Cloud/cluster apps or supported environments | Wrong identity assignment, runtime compromise, overly broad trust configs |
| **Workload federation** | System trusts CI/cluster identity claims to issue scoped tokens | CI/CD, cross-system workloads with trust federation | Improper checks on issuer, subject, audience, or repo/job conditions |
| **mTLS with client certificates** | Machine proves private-key possession via TLS and verifies chain/identity | Service-to-service, controlled admin connections | Key leakage, expired certs, flawed identity/CA validation |
| **OAuth 2.0 client credentials** | Registered client authenticates to get an access token for **itself** | Machine-to-machine APIs needing no user session | Long-lived client secrets, broad token permissions, missing audience/scope limits |
| **Automation SSH keys / certificates** | Proves key possession when connecting to authorized machines | Automated machine admin within policy scope | Shared keys, excessive privileges, missing host/command restrictions |
| **Static secrets / API keys** | A secret presented when calling an API | Only when better options lack and risk permits | Exposure in source code, logs, artifacts; hard to revoke/rotate |

**Technology names alone do not guarantee safety.** A client certificate may be syntactically valid yet shared across hundreds of machines; an OIDC token may be accepted for the wrong target if the service skips checking `audience`. Assurance depends on **identity provisioning, runtime binding, credential protection, verifier checks, and revocation lifecycle**.

### 4.1. Why Do Two Machine Credentials Not Automatically Equal Two-Factor MFA?

Suppose a script has an **API key and a client certificate** on the same server. If an attacker compromises the server and reads/uses both, both credentials reside within **one compromised boundary**. That may be multi-layered machine authentication, yet **does not equal two independent human factors**.

Similarly, IP allowlists, VPNs, TLS, cloud-region info, or device posture can be **supplemental controls**, not automatically a second MFA factor. If a policy uses the term "multi-factor" for devices/workloads, it must explicitly define dedicated requirements and standards rather than extrapolating from human MFA.

### 4.2. Never Embed Human TOTP into Automated Tasks

Putting an employee's TOTP seed, recovery codes, or session cookies in a script to auto-fill codes is **misuse**: the program holds evidence meant to be under human control. That practice breaks independence boundaries and makes revocation, auditing, and staff turnover very difficult.

The proper solution is issuing a **dedicated machine identity** with least privilege and controlled non-interactive authentication. Do not disable MFA across the entire IdP just so one application can run.

## 5. Two Distinct Access Flows

```mermaid
flowchart TD
    U[Human User] --> M[Interactive MFA at IdP]
    M --> S[Authorized user session]
    S --> A[App checks user permissions]
    W[Scheduled Workload / Service] --> I[Workload authentication]
    I --> T[Token or connection with machine identity]
    T --> P[API checks machine permissions]
    A --> Z[Authorized Resource]
    P --> Z
```

Both flows may hit the same API, yet **should not share credentials or recognition policies**. An API must distinguish whether `subject` is a user or a service, its granted scope, intended usage, and corresponding audit logs.

**Example:** An employee views reports from a browser after MFA, while a nightly aggregation job uses workload identity to read source data. The aggregation job does not need the employee's OTP. If an employee approves an ad-hoc run, the system must store **approval evidence bound to the job/scope/duration**, rather than copying the employee's session into the job.

## 6. Policy Selection Matrix by Subject and Context

| Scenario | Subject to Authenticate | Preferred Method | Rules That Must Not Be Bypassed |
|---|---|---|---|
| Employee logging into email or SSO | **Human user** | MFA; prefer phishing-resistant where fitting | Check session, access location, and permissions per policy |
| Admin modifying permission policies | **Privileged human user** | Phishing-resistant MFA and step-up as needed | Never use weak recovery methods to remove controls |
| Server calling another server's API | **Workload** | Workload identity, mTLS, short-lived tokens | Verify client identity and permissions on target API |
| Unattended cron job | **Workload** | Dedicated machine identity, managed secrets/keys | Never embed user passwords/OTPs or disable MFA |
| CI deploying to cloud | **CI Workload**, plus human approver if needed | Job/repo-scoped federation + restricted tokens, audited approval | Bind exact issuer, branch/environment, no broad grants |
| User clicks "Run report" and server runs in background | **Human at request**, **workload at execution** | Authenticated user session + service identity | Check user permissions and job scope; never swap the two identities |
| IoT device sending telemetry | **Device/workload** | Per-device keys/certificates, onboarding and revocation | Never use one shared key across the whole fleet |
| Emergency response account | **Responder**, special workflow | Approved independent fallback MFA/credentials | Custody, monitoring, usage controls, and periodic testing |

### Decision Diagram

```mermaid
flowchart TD
    A[Who needs access?] --> B{Is a human interacting?}
    B -- Yes --> C[Human identity]
    C --> D[MFA per risk level and policy]
    D --> E[Check permissions + session + step-up as needed]
    B -- No --> F[Dedicated workload identity]
    F --> G[Cryptographic auth or platform identity]
    G --> H[Restrict audience, scope, lifetime, and environment]
    B -- Human initiates, machine executes --> I[Split into two boundaries]
    I --> J[Human: MFA/approval]
    I --> K[Machine: workload identity]
    J --> L[Restrict allowed commands and log trail]
    K --> L
```

**Do not use whether a system has a login screen as the sole criterion.** A desktop app might use a service principal under the hood; a service account might be used by an admin to log in via a UI. You must control **how the identity is actually used**, not just the account label.

## 7. Combined Operations: Human Approves, Machine Executes

This is the boundary most easily confused: an operation may be **initiated by a human yet executed by an automated process**.

### 7.1. Software Deployment Workflow

A sound workflow for sensitive systems:

1. **Developer** logs into the source-code system using human identity and MFA.
2. **Approver** confirms the release, artifact, environment, and deployment scope after proper authentication.
3. **CI Runner** proves its workload identity to the resource provider, e.g., a token issued via job federation with strict trust conditions.
4. Platform issues a **short-lived token** with minimal deployment rights solely to the target environment.
5. Runner performs the work, recording audit trails linking **who approved, which job, which artifact, and which machine identity acted**.

```mermaid
sequenceDiagram
    actor H as Approver
    participant CI as CI System
    participant ID as Workload Identity Issuer
    participant API as Deployment API
    H->>CI: Approve release via MFA-protected session
    CI->>CI: Check policy, artifact, and environment
    CI->>ID: Job proves identity and context
    ID-->>CI: Scoped workload credential/token
    CI->>API: Request deploy with machine identity
    API->>API: Validate token, check permissions/environment
    API-->>CI: Auditable result
```

**Do not conclude "the API was MFA-authenticated" merely because the button-clicker earlier passed MFA.** In reality there are **two boundaries**: the human authenticated at approval and the workload authenticated when calling the API. If human intent must be faithfully executed, **bind approval to the job contents** (artifact digest, scope, duration, approver), rather than relying on an unchecked `approved=true` flag.

### 7.2. "Acting on Behalf of a User" Cases

A service may need to call another API **on behalf of a logged-in user**. This differs from the service's own permanent permissions. Design should clarify:

- **Who is the original user**, at what level were they authenticated, and which permissions were consented?
- **Which workload** is making the request, and is it authorized to receive or exchange a delegated token?
- **What are the audience, scope, and lifetime** of the issued token?
- Does the resource side check **both user and application context** when the model requires it?

Appropriate protocol delegation or token-exchange mechanisms can preserve that context. Never copy **browser cookies or personal refresh tokens** into queues, scripts, or service environment variables to "act on behalf" indefinitely.

### 7.3. Manual Approval Is Not Always an Authentication Factor

"Two people clicking approve" can be a valuable **dual-control** safeguard, yet it does not turn into **MFA** if those two people were not authenticated under policy-compliant methods. Conversely, one person with MFA does not satisfy a **two-independent-approver** requirement. Authentication, authorization, and approval are three separate layers.

## 8. Machine Identity Lifecycle

Machines do not read OTPs on every run; trust must be built from **identity provisioning** through **privilege revocation**.

| Stage | Control Question | Preferred Practice |
|---|---|---|
| **Provisioning** | Which workload may receive this identity? | Dedicated identity per workload/environment; clear owner |
| **Trust bootstrap** | How does the machine first prove itself? | Platform identity, attestation, or controlled issuance channel; no shared root secrets |
| **Credential issuance** | For whom are tokens/keys issued? | Restrict audience, scope, environment, lifetime; prefer short-lived |
| **Usage** | Which attributes does the API check? | Signature/certificate, issuer, subject, audience, expiry, and proper permission policies |
| **Monitoring** | Can anomalous access be traced? | Log identity, job, resource, action, and outcome; never log secrets |
| **Rotation** | Do old keys/certs/tokens expire? | Automated rotation, controlled overlap handling, deployment checks |
| **Revocation / deprovisioning** | When a job/repo stops, do permissions linger? | Remove trust/roles, disable credentials, purge secrets, check active tokens/sessions |

### 8.1. Workload Identity Federation Does Not Mean "Trust Every OIDC Token"

Suppose a CI job receives an identity token from the CI platform and exchanges it for a cloud access token. The authorization issuer must verify **issuer**, **audience**, **job identity/context (subject)**, signature, expiration, and specific conditions like trusted repository, branch, and environment.

A configuration trusting every job in an organization or every branch can grant production access to untrusted code. **Zero static secrets in repos** is a major improvement, yet token federation still requires tight trust policies and least privilege.

### 8.2. Certificates and mTLS

In **mutual TLS**, the client can prove control of the private key matching the client certificate, while the client also verifies the TLS server. To use mTLS for machine identity, the receiver must also verify **the trust chain, authorized identity, validity/revocation where appropriate, and client permission mapping**.

**Transport encryption does not equal workload identity authentication.** Standard TLS primarily verifies the server; mTLS adds client authentication. Yet if every machine shares one certificate, accountability and per-compromised-machine revocation become very difficult.

### 8.3. Short-Lived Tokens and Keys

Short-lived credentials reduce the **exposure window** if copied, yet do not automatically invalidate a still-valid token or stop a compromised workload from requesting fresh tokens. Protect the **identity issuance point**, **trust revocation** capability, runtime monitoring, and permission scoping.

Rotating a secret-store encryption key, changing an app password, and **revoking machine identity permissions** are distinct operations; incident response must target the exact compromised credential type.

## 9. Building Policy Without Widespread "MFA Exemptions"

A clear access policy should not merely say "every account must enable MFA." It must classify **subjects, interaction flows, resources, risk levels, and how identity is proven**:

| Policy Group | Identification Criteria | Authentication Requirement | Accompanying Controls |
|---|---|---|---|
| **HUMAN-INTERACTIVE** | Users via browsers, apps, or interactive admin connections | Compliant MFA; prefer phishing-resistant for sensitive rights | Session management, step-up, recovery, and device posture |
| **WORKLOAD-NONINTERACTIVE** | Dedicated-identity jobs/services running automatically | Short-lived machine credentials or approved cryptographic auth; **never human OTPs** | Least privilege, trust binding, rotation, audit, network limits |
| **DELEGATED-OPERATION** | Human initiates a task executed later by a machine | MFA/approval for human **and** separate identity for workload | Bind approval to artifact, job, scope, duration |
| **EMERGENCY-ACCESS** | Humans using fallback path when primary systems fail | Approved, independent, tightly safeguarded fallback method | Immediate alerts, audit logs, post-event review |
| **UNKNOWN/UNMANAGED** | Unknown subject, owner, or purpose | **Deny by default** or route to classification workflow | Never auto-grant rights just because an account is named `svc-*` |

### 9.1. Illustrative Rules (Not Product Config Syntax)

```text
IF subject = human AND access = interactive:
    require risk-appropriate MFA
    if operation is sensitive: require reauthentication / step-up when appropriate

IF subject = workload AND access = non-interactive:
    do not require human-oriented OTP/push
    require registered machine identity, valid cryptographic proof
    verify issuer, audience, subject, expiry, scope, and context
    allow only granted resources and actions

IF human approves AND workload executes:
    authenticate human at approval step
    authenticate workload separately at execution step
    verify binding between approval, job, resources, and lifetime

IF identity is unclassified OR lacks an owner:
    deny access; never auto-exempt MFA
```

When implementing policy, account for **IdP technology**: some products distinguish interactive sign-in from non-interactive token flows; others configure workload identities in a separate section. Never assume a rule for **user sign-in** automatically protects all service principals, API keys, or service-to-service connections.

### 9.2. Exceptions Must Have Boundaries and Expirations

If a legacy system only supports static passwords/API keys and lacks workload federation, exceptions must be:

- Tied to a specific workload/resource, with an **owner** and business justification.
- Restricted in **scope, network, environment, duration, and permissions**, never exempting whole user groups from MFA.
- Credential protected via an approved secret manager/provisioning path, never embedded in source code.
- Residual risk documented with a review deadline and **migration plan to a better mechanism**.

A workload exception is not a license to create a human account with a shared password and no MFA. If an account is used for interactive sign-in, it must be assessed under **human and privilege** risks, even if its name starts with `service`.

## 10. Threat Model: What Happens If Credentials Are Compromised?

| Scenario | Common Mistake | Defensive Design |
|---|---|---|
| Script uses employee password + TOTP seed | Thinking MFA exists because the script types two codes | Replace with independent workload identity, revoke stored personal secrets |
| Single API key shared across all environments | Cannot tell which job/device leaked | Issue identity per service and environment, separate scopes, rotate |
| CI receives production access from any branch | Overly broad trust in CI platform identity | Bind trust by issuer, subject, repository/ref, environment, and approval |
| Service certificate copied | One cert shared across services or missing client identity check | Properly configured mTLS, dedicated cert/identity, key protection, revoke and reissue |
| Machine token has excessive admin rights | Treating a valid token as good enough for all APIs | Check audience/scope/resource, principle of least privilege, monitoring |
| Workload compromised at runtime | Relying only on short-lived tokens | Isolate workload, limit token-minting rights, detect anomalies, revoke trust |
| Admin's recovery email compromised | Allowing MFA removal with one link | Commensurately verified recovery, alerts, approved emergency workflows |
| Employee device and workload share session | Automation reuses browser cookies | Separate identities, never save personal sessions as service credentials |
| Employee leaves, yet bot keeps running | Automation account tied to single owner | Group ownership, access reviews, rotate/revoke workload credentials |
| Break-glass account used unnoticed | Unmonitored permanent exception | Independent custody, usage alerts, restricted rights, periodic checks |

### 10.1. "Having a Hardware Key" Does Not Prove the Machine Runs Clean Code

A private key stored in a TPM/HSM or dedicated hardware may be hard to **extract**, yet a malicious process on a compromised machine **can still ask the system to use the key** if policy allows. Thus, hardware-backed machine auth does not replace runtime isolation, software provenance checks, patching, authorization, and monitoring.

**Workload attestation** or execution-context verification mechanisms can raise trust where appropriate, yet they are platform verification layers, **not a human biometric check**.

### 10.2. Do Not Merge Human and Machine Identities in Logs

When a human approves work and a machine executes it, audit trails should distinguish:

- **Who approved:** human identity, timestamp, session, and applied policy.
- **Which machine executed:** workload identity, job ID, environment, involved artifact/target.
- **Which action was authorized:** scope and modified resources, result, and timestamp.

Logging "admin executed" for every bot-performed change can mask abuse of the bot's credential. Conversely, logging only `svc-deploy` hides **who approved** the deployment.

## 11. Four Practical Scenarios and Policy Choices

### Scenario A — Financial Report Running at 02:00

**Requirement:** Service generates nightly reports with no staff on duty. Security mandates MFA on all accounts.

**Don't:** use an accountant's account with password and TOTP secret stored in a config file; or disable enterprise-wide MFA so the job runs.

**Do:** create a **dedicated workload identity** for reporting, permitted only to read required sources and write results to an authorized target. Use short-lived tokens / managed machine credentials, constrain schedule and execution environment, and audit results. Accountants **still use MFA** when accessing the UI or changing policies/jobs.

**Lesson:** MFA protects **humans**, while machine identity protects **automated tasks**. A single workflow can require both at different stages.

### Scenario B — CI/CD Deploying to Production

**Requirement:** Devs push code; production releases require human approval.

**Do:** require developers/approvers to use MFA on the source-code platform, enforce branch/environment protections and approvals; the job receives a **workload credential** only after conditions pass. Tokens must bind to the exact workflow/job/environment with minimal deploy rights. Log **approver + job ID + artifact version**.

**Don't:** save a team lead's full-access token in a shared secret so any branch can deploy. The team lead's MFA login does not make that personal token safe when used out of context.

### Scenario C — Service A Calling Service B

**Requirement:** A sends data to B every minute.

**Do:** use mTLS or policy-verified machine-to-machine tokens; B verifies A's exact identity and allows only needed APIs/scopes. Issue, protect, rotate, and revoke certificates/keys/tokens per service.

**Don't:** have B accept requests merely because the IP is internal, or call APIs using a logged-in employee's cookie.

**Lesson:** Network checks are an extra layer; **machine identity and authorization** determine service permissions.

### Scenario D — Restoring Access When the Primary IdP Fails

**Requirement:** Operations must be able to respond when primary MFA/SSO is unavailable.

**Do:** pre-design an **emergency access** path with independently protected fallback credentials/authenticators, minimally scoped rights, few authorized holders, immediate usage alerts, and post-incident review. Test recovery procedures periodically.

**Don't:** create a shared "emergency" password known to everyone, never rotated, and unmonitored. The fallback path must be both **available during primary outages** and tightly constrained against abuse.

## 12. When a Machine Identity Is Exposed or Abused

**Scenario:** Logs reveal a read-only workload used its token to access an admin API from an unauthorized environment. An unfamiliar IP alone cannot pinpoint the cause, yet response must treat it as a suspected credential or runtime compromise.

Defensive workflow:

1. **Determine scope:** workload identity, app, environment, related tokens/keys, active permissions, and anomalous actions.
2. **Block access per urgency:** revoke credentials, remove trust/federation, or disable the identity as appropriate. Note that **already issued tokens may remain valid until expiry** if immediate revocation is unsupported.
3. **Isolate and investigate runtime:** inspect jobs, CI configs, containers/hosts, token-minting paths, and whether the attacker can request new tokens.
4. **Issue replacement identity or credentials under control:** constrain scope, audience, and environment; never simply copy the old secret elsewhere.
5. **Assess impact:** check accessed data, config changes, other identities granted extra rights, and incident start time.
6. **Recover and harden:** patch entry vector, review policies, update rotation, alerting, and accountable owners.

If the leak is a **personal token**, handle both **human identity and user sessions**. If the leak is a **machine key**, address workload identity/runtime; do not force every employee to rotate TOTP without evidence user accounts are affected.

**Evidence note:** Never paste raw API keys, bearer tokens, private keys, or cookies into tickets or chat. Record sanitized identifiers, timestamps, sources, actions, and indicators per investigation policy.

## 13. Misconceptions to Avoid

| Wrong Claim | Correct Distinction |
|---|---|
| "Every identity, including cron jobs, must scan a fingerprint or type an OTP" | Human interactive MFA and machine authentication target **different subject types** |
| "A script generating TOTP proves a human is present" | The script holds the seed; there is no proof of interactive human action |
| "A service with an API key and VPN has two-factor MFA" | Those may be multi-layered machine/network checks, not two human factors |
| "A valid client certificate alone grants access to any API" | Must check client identity, trust chain, and **resource permissions** |
| "A signed CI token is enough without checking which job" | Must verify issuer/audience/subject/context per trust policy |
| "If tokens live only minutes, a compromised runtime isn't risky" | The runtime can request new tokens while still trusted |
| "The approver's MFA means all bot-called APIs have MFA" | Approver and workload are **two distinct authentication boundaries** |
| "Two-person approval replaces MFA" | Dual control and MFA address two different requirements |
| "An account named `service-admin` is always a machine identity" | Examine **how the account is used**; interactive login carries human risks |
| "Enabling MFA at the IdP protects all API keys and service principals" | Separate policies are needed for non-interactive workload/token flows |
| "One shared certificate for all services is easy to manage" | Loses accountability and per-workload revocation |
| "Once a key is revoked, all old access tokens fail instantly" | Depending on verification/revocation mechanisms, issued tokens may persist until expiry |
| "Managed identity guarantees workload code isn't malicious" | Identity auth does not replace runtime protection and least privilege |
| "Emergency accounts must always be exempt from all controls" | Require protected, monitored, and strictly bounded fallback designs |

## 14. Scenario Exercises with Solution Guides

### Exercise 1 — Machine Auto-Filling OTP

**Prompt:** A backup job uses an employee's username/password and auto-generates TOTP from a seed saved in the same config file. Can we say the job performs MFA?

**Guide:** Should not be considered human multi-factor authentication. Both secrets sit within the same automation boundary, and no human authenticates interactively when the job runs. Migrate to a **dedicated workload identity**, revoke the stored personal secrets, and manage backup rights per service.

### Exercise 2 — Two Machine Credentials

**Prompt:** An API requires both a client certificate and an access token. Is this definitely "MFA for machines"?

**Guide:** Insufficient basis. That may be layered client auth and authorization; both credentials can be controlled by the same runtime. To assess strength, inspect provisioning/key protection, token-to-client binding, and access rights. Do not mechanically apply **human two-factor** terminology.

### Exercise 3 — Overly Broad Token Federation

**Prompt:** Any pull request in a repo can obtain a production deploy token because trust checks only the organization name. Where is the flaw?

**Guide:** Trust policy is too broad: untrusted workflows can claim high privileges. Restrict issuer, subject, repository, branch/environment, audience, and approval; grant least privilege only to genuinely approved jobs.

### Exercise 4 — Approver and Runner

**Prompt:** An employee passes MFA and approves a deploy. The runner uses a separate access token to modify production. Who should be recorded in the audit log?

**Guide:** **Both**: the approving human's identity and the executing **workload identity**, along with job, artifact, and granted rights. The approver's MFA does not replace validating the runner's token.

### Exercise 5 — Service Account Logging Into UI

**Prompt:** Account `svc-ops` is normally used for APIs, yet staff also log directly into a dashboard with it. Should MFA be exempted because the name starts with `svc`?

**Guide:** No. Isolate machine-to-machine work to a dedicated identity and use **personal MFA-protected accounts** for interactive access, avoiding shared interactive accounts that destroy individual accountability.

### Exercise 6 — Short-Lived Token Compromised

**Prompt:** A workload access token lives only 10 minutes, yet an attacker controlling the container can request fresh tokens. Is lowering TTL enough?

**Guide:** No. TTL only shrinks the window for an already issued token; you must isolate the runtime, restrict token-issuance permissions, revoke trust/identity when needed, and review prior activity.

### Exercise 7 — Emergency Account

**Prompt:** The primary IdP is unavailable. An organization wants to keep an un-audited shared admin password for emergency login.

**Guide:** Not recommended. Pre-design an independent, controlled, and monitored fallback access method, restrict users, test periodically, and review after every activation.

### Exercise 8 — Employee Leaves, Bot Keeps Running

**Prompt:** A bot uses the personal access token of its creator, who has since left the company.

**Guide:** Migrate the bot to a machine/workload identity with group ownership and managed permissions; revoke the old personal token, review the bot's actions, and set up rotation and deprovisioning when projects end.

## 15. Policy Review Checklist

- [ ] **Classified subjects**: human, machine/workload, or combined operations.
- [ ] All sensitive interactive **human** access has appropriate MFA; prefer phishing-resistant based on risk.
- [ ] Shared or service accounts are prevented from serving as interactive MFA-bypass paths.
- [ ] Non-interactive jobs use **dedicated machine identities**, never storing employee passwords/OTPs/sessions.
- [ ] Tokens, keys, and certificates have a defined **owner, purpose, environment, and lifecycle**.
- [ ] Receivers verify identity, signature/trust, audience, subject, expiry, and scope per mechanism.
- [ ] Prefer **short-lived credentials**, least privilege, and binding to the execution environment.
- [ ] Any remaining static secrets are centrally managed, exposure-limited, and slated for retirement.
- [ ] Avoid sharing one machine credential across multiple workloads or all environments when separation is possible.
- [ ] CI/deployments enforce separate checks on **human approver** and **executing workload**, with audit linking both.
- [ ] Provisioning/deprovisioning, device enrollment, and recovery policies are reviewed against risk.
- [ ] Capable of **revoking trust/credentials, monitoring issued tokens**, and inspecting runtimes during suspected incidents.
- [ ] Emergency accounts have dedicated custody, testing, alerting, and review procedures.
- [ ] Exceptions have scope, owner, review date, and replacement plans.

## 16. Official References and Further Learning

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticators, MFA, lifecycle, and assurance levels for **human identities**.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): continuous verification of identity, context, and access permissions, without implicitly trusting internal networks.
- [OAuth 2.0 — RFC 6749](https://www.rfc-editor.org/rfc/rfc6749): authorization framework and **client credentials grant** for applications authenticating on their own behalf.
- [OAuth 2.0 Mutual-TLS Client Authentication — RFC 8705](https://www.rfc-editor.org/rfc/rfc8705): client certificate authentication and certificate-bound tokens when implemented.
- [OAuth 2.0 Token Exchange — RFC 8693](https://www.rfc-editor.org/rfc/rfc8693): basis for certain token-exchange and contextual delegation designs.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): identity, ID tokens, and claims; do not treat every ID token as an access token.
- [SPIFFE — Workload Identity](https://spiffe.io/docs/latest/spiffe-about/overview/): workload identity model and reference documentation for service-to-service attestation.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): provisioning, protecting, rotating, and revoking secrets.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA method selection, recovery, and user management.

**Conclusion:** The sound boundary is not "every account enters an OTP," but rather **humans authenticate with appropriate MFA, while workloads prove machine identity via dedicated mechanisms**. When a human approves and a machine executes, **both** must be authenticated and authorized at their respective trust boundaries. Combining that policy with short-lived credentials, least privilege, auditing, and revocation enables operational automation without creating bypasses that weaken MFA.
