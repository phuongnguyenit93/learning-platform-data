# Session Recording – Recording Privileged Access Sessions in the IAM Lifecycle

## Learning Objectives

After this lesson, learners will be able to:

- Explain **session recording** in **Privileged Access Management (PAM)**: goals, captured data, evidence limitations, and differences from **session monitoring, audit logging, command logging, and screen capture**.
- Describe architectures using **PAM gateways/proxies, bastions, or jump hosts**, IdP/SSO authentication, **JIT/JEA** policies, credential vaults, connections to target systems, and protected recording stores.
- Select appropriate recording approaches for **SSH, RDP, web admin, databases, containers/Kubernetes, and cloud control planes**, without assuming every protocol produces identically replayable video.
- Design bindings between **real human identity, privileged session, approval request, target system, privileges, timestamps, and security events** using auditable correlation IDs.
- Analyze requirements for **security, integrity, availability, retention, privacy, recording view permissions, anti-tampering/deletion**, and evidentiary limits of recorded data.
- Design handling policies when **recording fails, proxies are bypassed, sessions disconnect, break-glass triggers, permissions are revoked mid-session**, or recordings capture confidential info.
- Connect session recording with **Joiner–Mover–Leaver (JML)**, **IdP/SSO, SCIM, RBAC/ABAC, service accounts, reconciliation, incident response**, and reducing **residual access**.
- Build operational procedures, metrics, checklists, and end-to-end test suites for session recording systems.

## 1. What Is Session Recording?

**Session recording** is the controlled **capture and storage of activities occurring during an access session**, especially sessions holding **special privileges** such as server administration, production database edits, network configuration changes, system deployments, or IAM permission grants.

A **privileged session** usually involves more sensitive events than ordinary user sessions:

- An administrator SSHing into a production server.
- A DBA opening a database connection and executing data-modifying statements.
- An operator logging in via RDP to fix a Windows service.
- An engineer using a web interface to modify cloud, IdP, or PAM settings.
- An SRE running `kubectl exec` to inspect an application inside a container.
- A contractor accessing enterprise systems within an approved time window.

Session recording can store **terminal input/output streams, screen images, interaction events, executed commands, connection metadata, protocol-level events, or a combination of data types**. The exact format depends on the tool, protocol, observation point, and policy.

**Recording a session does not imply full video exists, nor guarantee every action replays accurately.** An SSH gateway might store a byte transcript; an RDP tool might capture frames; cloud auditing might log API calls without video. Each format has different completeness and investigative utility.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, session recording is a complementary control under **Privileged access**: knowing **who** received rights after Joiner, **which rights** changed at Mover, **which access paths** must be revoked at Leaver, and **which actions actually occurred** while privileges remained valid. Session recording **does not replace** permission enforcement or account revocation.

### 1.1. Primary Goals

| Goal | Question Recordings Can Assist With | Limits |
| --- | --- | --- |
| **Accountability** | Who used the privileged session and on which target? | Must bind human identity to session, not just shared accounts |
| **Incident investigation** | Before the incident, what did the user do? | Actions outside captured channels may not appear |
| **Compliance evidence** | Did the access workflow leave appropriate evidence? | Retention, integrity, and scope must be sound |
| **Deterrence** | Do privileged users know activities may be reviewed? | Never rely on recording instead of permission restrictions |
| **Operational review** | Which steps occurred during a production change? | Needs correlation with tickets, changes, target logs, and timestamps |
| **Training / postmortem** | Can an error-causing action sequence be analyzed? | Recordings may contain secrets; never share freely |
| **Threat detection** | Are there signs of dangerous commands, anomalies, or exfiltration? | Real-time analysis depends on product capabilities |

## 2. Distinguishing Recording, Monitoring, Logging, and Enforcement

| Concept | Core Question | Example | Does Not Handle |
| --- | --- | --- | --- |
| **Session recording** | What interactions occurred in the session? | SSH transcript, RDP screen recording | Automatically blocking forbidden operations |
| **Session monitoring** | What is the session doing now, is it anomalous? | Live viewer, command alerts | Necessarily saving video |
| **Session control** | How are sessions allowed, blocked, severed, restricted? | Idle timeout, terminate, block clipboard | Automatically explaining full context |
| **Authentication** | Who just proved their identity? | IdP + MFA/passkey | Granting admin privileges by itself |
| **Authorization/PEP** | May the actor operate on this resource? | JIT, RBAC/ABAC, command policies | Automatically generating action playback |
| **Audit/event log** | Which structured events occurred? | API calls, process execution, IAM policy changes | May omit screen/output capture |
| **Endpoint detection / system logs** | Which processes, connections, and OS events occurred? | Process tree, Windows Security Events, Linux audit | Necessarily identifying which PAM session caused it |
| **Credential vault** | How are secrets/credentials issued and rotated? | Check-out/check-in, rotation | Tracking session contents directly |
| **Reconciliation** | Do actual rights and controls match desired state? | Residual Leaver rights, unrecorded sessions | Being video or transcripts |

**Session recording is an observational and evidentiary control.** If policy forbids deleting data yet the gateway merely records the deletion while letting it run, capturing video **does not make that action valid**.

### 2.1. Recording More Does Not Mean Safer

Recordings can capture **passwords, tokens, keys, customer data, medical records, account numbers, or private content**. Unrestricted recording increases investigative material while simultaneously creating a **new high-value store of sensitive data**. Choose scope, data types, and retention based on risk, intended use, and applicable legal policies.

## 3. Types of Privileged Sessions to Consider

Not only `root` SSH sessions are privileged sessions.

| Session Type | Example Actions | Common Recording Method |
| --- | --- | --- |
| **SSH/terminal** | Edit configs, run shells, deploy, manage users | Terminal stream, command/output events, TTY recording |
| **RDP/remote desktop** | Windows admin, edit policies, run GUI tools | Screen frames + input/session metadata |
| **Web privileged console** | IAM admin, cloud console, SaaS admin | Web proxy/screen replay or API/browser audit events |
| **Database** | `ALTER`, `DELETE`, manage grants | Proxy query logs, DB native audits, client tool recording |
| **Kubernetes/containers** | `kubectl exec`, `port-forward`, alter workloads | Kubernetes audit + terminal recording + cluster controls |
| **Network devices** | SSH/CLI to routers, firewalls | Command transcript + change logs |
| **Privileged file transfer** | Upload scripts, pull data copies | File transfer metadata, DLP/hashes, and flow control |
| **Cloud CLI/API** | Assign roles, create access keys, alter policies | Cloud control-plane audit, proxy/session metadata |
| **Automation/service principal** | Pipelines modifying infrastructure | Job/run logs, API events, workload identity, artifact provenance |

**Video playback is most useful for interactive interfaces.** For non-UI API activity, structured logs and provenance usually matter far more than “screen-recording” an automated job.

### 3.1. Targets and Protection Levels by Risk

Resources commonly prioritized for session recording:

- Domain controllers, IdP, PAM, credential vaults, and IAM systems.
- Production databases and systems storing sensitive data.
- Cloud organizations/accounts, core networks, firewalls, and secrets management.
- Payment, financial, and strictly regulated data systems.
- Contractor or vendor environments holding administrative rights.
- Privileged operations risking disruption or mass deletion of data.

Never assume only the **Domain Admin group** needs recording. A `role.grant` permission on the IdP or `secret.read` in the cloud can also have huge impact.

## 4. Typical PAM Session Recording Architecture

Deployments often route privileged access through a **PAM gateway/proxy** or **bastion** to verify identity, scope, and capture session data.

~~~mermaid
flowchart LR
    U["Admin / contractor"] --> IDP["IdP / SSO / MFA"]
    U --> PORTAL["PAM portal / access request"]
    IDP --> PORTAL
    IGA["HRIS / IGA / JML"] -->|"Account, owner, eligibility"| PORTAL
    PORTAL --> AUTHZ["PDP / JIT approval"]
    AUTHZ --> GATE["PAM gateway / Session PEP"]
    VAULT["Credential vault / broker"] -->|"Short-lived credential or injection"| GATE
    GATE -->|"SSH / RDP / DB / web"| TARGET["Target system"]
    GATE --> REC["Recording collector"]
    REC --> STORE["Protected evidence storage"]
    TARGET --> LOG["Target audit logs"]
    STORE --> SIEM["Audit / SIEM / investigation"]
    LOG --> SIEM
    AUTHZ --> SIEM
~~~

This is a **logical architecture**, not a mandatory blueprint of a single product. Some systems record via **endpoint agents**, **host services**, **terminal servers**, or cloud providers rather than proxies. Some combine multiple sources.

### 4.1. Trust Boundaries

1. **User → PAM:** identity authentication, anti-session hijacking, JML evaluation, MFA/step-up, and approvals.
2. **PAM → Target:** issue appropriate credentials/rights, restrict direct entry.
3. **Target → Recorder:** capture activities the gateway/agent genuinely observes.
4. **Recorder → Storage:** secure transport, integrity verification, encryption.
5. **Investigator → Replay:** view permissions, approvals, lookup, and viewer auditing.
6. **PAM/IdP/IGA → SIEM:** correlate identities, tickets, sessions, policies, states, and events.

**If admins can still SSH directly to targets outside the gateway, gateway recordings cannot cover all access paths.** Network and credential controls must make the governed path the actual path.

## 5. Privileged Session Flow From Request to Closure

### 5.1. Standard Sequence

~~~mermaid
sequenceDiagram
    autonumber
    actor A as Admin
    participant IDP as IdP / SSO
    participant PAM as PAM / PEP
    participant APPROVAL as IGA / Approval
    participant TARGET as Target
    participant STORE as Recorder / Evidence Store

    A->>PAM: Request privileged access
    PAM->>IDP: Authenticate + check assurance
    IDP-->>PAM: Trusted identity/session
    PAM->>APPROVAL: Eligibility, JML, ticket, scope, expiry
    APPROVAL-->>PAM: Approved / denied
    PAM->>PAM: Create sessionId, policy, metadata
    PAM->>STORE: Initialize recording & health check
    alt Recording and authorization satisfy policy
        PAM->>TARGET: Connect via broker/credential
        A->>PAM: Privileged operations
        PAM->>STORE: Stream/send events per policy
        PAM->>TARGET: Forward permitted operations
        TARGET-->>PAM: Output/results
        PAM-->>A: Output
        PAM->>STORE: Finalize, hash/manifest, and timestamps
        PAM->>APPROVAL: Close grant / update status
    else Ineligible
        PAM-->>A: Deny or approved break-glass
    end
~~~

The diagram simplifies some parallel tasks. Real systems must handle network drops, disconnect/reconnect, crashes, idle timeouts, and permission changes occurring mid-session.

### 5.2. Milestones Not to Conflate

| Milestone | Meaning |
| --- | --- |
| **requestedAt** | User requested access |
| **approvedAt** | Owner/approver confirmed scope |
| **grantEffectiveAt** | JIT privilege begins taking effect |
| **recordingStartedAt** | Recorder actually ready to receive data |
| **targetConnectedAt** | Connection to target system established |
| **lastActivityAt** | Most recent observed activity |
| **disconnectedAt** | Network or client disconnected |
| **targetSessionEndedAt** | Session on target is no longer usable |
| **recordingFinalizedAt** | Recording closed, stored, and integrity-checked |
| **verifiedAt** | Reconciliation confirmed recording exists and scope matched |

Closing the PAM browser window **does not necessarily** end background processes, tunnels, or target sessions. Define closure rules and independent verification.

## 6. Data Types in Session Recordings

No single format fits every system. Data can be divided into:

| Data Type | Contents | Usefulness | Risks |
| --- | --- | --- | --- |
| **Session metadata** | Actor, target, protocol, policy, sessionId, times | Tracing and correlation | Wrong attribution if shared accounts used |
| **Terminal transcript** | SSH/TTY input/output streams | Search commands and view output | Secrets may appear in terminal |
| **Screen recording** | GUI frames or video | Replay interaction flows | May capture PII/credentials on screen |
| **Input/command events** | Keystrokes, command boundaries, events | Searching and alerting | Depends on visibility; can be misinterpreted |
| **Database query audit** | Queries and DB context | Investigate data changes | Queries may contain sensitive data |
| **File transfer metadata** | Filenames, direction, sizes, hashes | Detect exfiltration | Not file contents or full permissions |
| **Target-native audit** | OS processes, DB DDL/DML, cloud APIs | Determine system effects | May miss GUI-driven cues |
| **Integrity manifest** | Chunk IDs, hashes, timestamps, states | Detect recording edits/deletions | Useful only when metadata is protected |

### 6.1. Screen Replay vs. Command Replay

**Screen replay** shows frames displayed to/by the proxy at that moment. It does not prove all backend changes if actions caused effects unseen on screen.

**Command replay/transcripts** show character sequences and terminal responses, yet do not necessarily record every process spawned by shell scripts, subprocesses, or other APIs.

**API/OS audits** can prove a call or state change invisible to UI recording. For critical systems, **correlate multiple sources** instead of treating one source as “absolute truth.”

## 7. SSH and Terminal Session Recording

Sessions through an SSH proxy can store TTY streams, shell calls, or command input/output per capability. Each has gaps:

- **Interactive shell:** commands, outputs, terminal control sequences can be captured via PTY.
- **Non-interactive SSH command:** if the proxy only handles interactive PTYs, direct commands may lack expected transcripts.
- **SCP/SFTP:** usually requires separate file-transfer policies rather than expecting terminal video.
- **SSH port forwarding/tunnels:** can create data channels whose content terminal recorders cannot observe.
- **Multiplexed sessions:** multiple channels inside one SSH connection; must identify and record each channel properly.
- **Full-screen terminal apps:** e.g., editors using terminal control codes; reading raw text lines misleads; TTY playback must process terminal state.
- **SSH agent forwarding:** can expose credential usage to targets; restrict or ban based on risk.

### 7.1. Does Command Logging Capture Enough?

Suppose:

~~~text
operator> ./deploy.sh
deploy.sh invokes:
  modify service configuration
  run data migration
  call API to change roles
  restart multiple applications
~~~

Recording sees `./deploy.sh`, yet does not necessarily see **every API call or side effect** inside the script. Combine **process audits, CI/CD logs, DB audits, and cloud control-plane events**.

### 7.2. Protecting Secrets When Recording Terminals

When someone types a password into a command or a shell prints an access token to stdout, transcripts can store raw secrets. Some tools provide **masking/secret redaction** or skip certain input fields, yet these capabilities **must not be assumed always accurate**.

You must:

- Minimize displaying secrets in workflows by using credential injection where suitable.
- Reduce users viewing/copying secrets, favoring short-lived credentials.
- Restrict read permissions on raw transcripts.
- Define procedures to detect and remediate recordings that leaked secrets.
- Avoid silently trimming recordings and breaking chains of evidence; if redacting, record provenance and separate privileges.

## 8. RDP and Graphical Interface Recording

For **RDP**, recorders can capture screen frames, keyboard/mouse events, clipboard, or file transfer metadata depending on product and policy.

### 8.1. What Video Can Show

- Admin opening management consoles and changing settings.
- User browsing folders, viewing files, launching tools.
- Popups, approval dialogs, or error messages.
- Sequence of GUI interactions prior to an incident.

### 8.2. What Video Can Miss

- Background commands/unseen processes.
- Backend state changing off-screen.
- Clipboard or file transfer contents if the gateway does not capture corresponding metadata.
- Certain security screens, UAC/secure desktops, session switches, or graphics features restricted by the product.
- Actions in another RDP connection or direct access path.
- Data generated when the recorder disconnects, drops frames, or pauses.

**Never claim “100% complete RDP recording” without testing real-world cases** including multiple monitors, reconnects, clipboards, file redirection, and application quirks.

### 8.3. Resolution and Readability

Heavily compressed video may show general movement while making filenames or commands unreadable. Conversely, high resolution increases storage and captured sensitive data. Select settings per **investigative purpose, performance, security, storage, and retention**, and test replay.

## 9. Web, Database, Cloud, and Container Recording

### 9.1. Web Admin Consoles

Cloud/SaaS admins usually operate over HTTPS. Tools may capture **browser activity** via proxies, extensions/agents, or screen recording under approved models. However:

- If traffic is end-to-end encrypted without valid gateway inspection capability, it cannot read contents on its own.
- Dynamic web apps and session tokens may not replay cleanly as standard video.
- Consoles may invoke background APIs invisible to recorders.
- Actions in another browser/tab may fall outside recording scope.

**Cloud audit logs and application audits** are essential sources to reconcile web session effects.

### 9.2. Database Privileged Sessions

DB proxies can log metadata and SQL statements; native DB audits can record DDL, DML, roles/grants, or transaction outcomes per configuration.

Example:

~~~sql
-- Example statements requiring control and auditing, not execution commands.
ALTER ROLE finance_reader NOLOGIN;

REVOKE SELECT ON payroll FROM finance_reader;
~~~

Capturing a statement **does not prove the transaction COMMITted successfully**; reconcile with DB native logs and actual state.

Queries can contain customer details or secrets in literals; logs need masking and strict access controls. DDL, stored procedures, and app-mediated calls can produce side effects beyond visible query text.

### 9.3. Kubernetes and Containers

Someone with `kubectl exec` can open a shell inside a container. Session recording must determine:

- Who is allowed to exec into which pods/namespaces?
- Does the path route through a governed gateway/agent/terminal?
- Does Kubernetes auditing log API requests and identities?
- Is terminal output saved, or only `pods/exec` events?
- Are `kubectl cp`, `port-forward`, ephemeral containers, or direct APIs in scope?
- Can ServiceAccount tokens inside workloads be extracted and reused outside the session?

**A Kubernetes API audit event normally does not replace full shell transcripts.** Conversely, transcripts do not replace cluster audit evidence of changed objects.

### 9.4. Cloud CLI and API-Only Automation

A pipeline may call cloud APIs with no screen at all. In that case, capture:

- Workload principal, issuer/audience/token scope, or linked identity.
- Pipeline/job/run IDs, artifact digests, and approvals.
- Cloud API audit logs, resource IDs, requests/results, timestamps.
- States of granted or revoked privileges.
- Hashes of executed artifacts/scripts where permitted and useful.

Do not try to “record video of an API session” by capturing the screen of an automated runner; that misses vital signals and increases sensitive data sprawl.

## 10. Binding Real Identities to Privileged Account Sessions

A major reason for session recording is **tracing who performed operations**, especially when targets use shared accounts like `root`, `Administrator`, or `db_admin`.

### 10.1. Required Attribution Chain

~~~text
Human identity (identityId)
  -> IdP authentication + assurance
  -> PAM access request / approval
  -> JIT grant and policy
  -> PAM sessionId
  -> Privileged target account / credential
  -> Target session / connection ID
  -> Recording / target audit events
~~~

If logs show only `root` logged in without a protected link to **which person used root**, accountability remains weak.

### 10.2. Identification Data to Use

| Component | Example | Notes |
| --- | --- | --- |
| **Internal identityId** | `person-1042` | Persistent and managed by identity registry |
| **IdP issuer + subject** | `(issuer, sub)` | Never use email as sole key |
| **PAM actor ID** | `pam-user-718` | Must map to exact identity |
| **PAM session ID** | `ps-20261123-8492` | Unique in scope, can bind segments |
| **Access request ID** | `req-2146` | Evidence of request and approval |
| **Approval ID** | `approval-1120` | Bound to exact action, target, TTL |
| **Target account** | `root`, `svc-deploy` | Does not equal the real human |
| **Target resource ID** | `server-prod-07` | Avoid relying on recycled hostnames |
| **Recording ID** | `rec-4842` | Reference to protected evidence |

Platforms vary in identifiers; the focus is **provable correlation, never joining blindly by display name or matching email**.

### 10.3. Shared Accounts and Credential Checkout

If PAM lets multiple people **check out the same password during overlapping windows**, checkout timestamps alone cannot determine who ran a command. Enforce:

- Independent sessions tied to each actor.
- Restricting or blocking logins outside PAM.
- Credential brokering/injection or rotation per design.
- Binding sessions to target systems, IPs/channels, session IDs, and events.
- Investigation workflows when attribution is uncertain.

**Session recording does not fix shared credentials on its own.** Designs should prioritize named personal privileged identities or attribution-capable brokers.

## 11. JIT, JEA, and Conditions for Granting Recorded Sessions

**Just-in-Time (JIT) privileged access** bounds how long privilege is granted. **Just Enough Administration (JEA)** or command/task least privilege restricts what users may operate on.

Illustrative policy example:

~~~text
PERMIT privileged_session.start WHEN
    identity.lifecycleStatus == ACTIVE
    AND identity.proofingSatisfied
    AND actor.hasApprovedEligibility("PROD_OPERATOR")
    AND accessRequest.target == "prod-server-07"
    AND accessRequest.ticketIsValid
    AND approval.isValidFor(actor, target, purpose)
    AND now BETWEEN grant.startsAt AND grant.expiresAt
    AND authentication.assuranceSatisfiesRequiredLevel
    AND sessionRecording.isHealthy
    AND targetAccess.mustUseManagedGateway
ELSE DENY
~~~

This is **pseudocode**, not syntax of a specific PAM or PBAC product. Conditions must come from trusted sources, never client-supplied fields.

### 11.1. JIT Expires While Session Remains Open

A common flaw is granting 30 minutes of access while SSH/RDP sessions survive hours past grant expiry.

Define one of these behaviors based on risk:

- Terminate session upon TTL expiry.
- Block new actions, require renewal and re-approval.
- Revoke target credentials or session capabilities per product support.
- Allow a running in-scope operation to finish narrowly if policy permits, with auditing and a hard cap.

**Grant TTL expiry does not kill processes on targets.** Combine session recording with session management and target telemetry to catch lingering paths.

### 11.2. A New Session Needs a New Decision

Do not reuse an approval for `prod-server-07` on `prod-db-02` or open concurrent sessions beyond limits if policy forbids. Every session must bind to specific action/resource/scope/TTL.

## 12. Step-Up, Approvals, and Segregation of Duties

Privileged sessions may require:

- Fresh authentication or MFA meeting assurance per IdP/PAM contract.
- A valid **business justification** or change/incident ticket.
- Approval by the proper owner or delegate.
- **Segregation of Duties (SoD)**: requester cannot self-approve their own access where policy prohibits.
- Device, network, risk score, and time-window conditions.
- Recorder health checks and evidence storage.
- Clear task scope and completion procedure.

### 12.1. Approval Does Not Replace Target Authorization

An approved ticket to fix service A does not grant permission to delete database B. PAM/PEP must restrict exact target/permissions; if the target account still holds overbroad rights, reduce rights on the target or apply compensating controls.

### 12.2. Step-Up Does Not Fix Invalid Privileges

A user who transferred from Operations to Finance may authenticate with a strong passkey, yet **lacks eligibility** for Operations production hosts. Successful step-up **does not validate a revoked role**.

## 13. Protecting Integrity and Chain of Evidence

A recording holds investigative value when it proves **what was captured, when, how integrity was preserved, and who accessed it**.

### 13.1. Protection Principles

1. **Collect from authoritative sources:** PAM gateway, agent, or native audit per governance model.
2. **Unique session IDs:** correlating actor, target, approval, timestamps, and events.
3. **Chunked or streamed writing:** limits data loss on long sessions/crashes; logs partial status.
4. **Hashes/checksums:** detects byte changes to files/chunks post-hashing.
5. **Verified manifests:** binds chunk order, hashes, sizes, timestamps, completion state, and capture source.
6. **Protect write/edit/delete permissions:** separate recorder writers from investigator readers.
7. **Immutable/WORM retention where appropriate:** blocks out-of-process edits/deletions.
8. **Encrypt at rest/in transit:** protects sensitive recordings.
9. **Time sync and timezone notation:** correlates PAM, IdP, OS, DB, and SIEM.
10. **Chain of custody:** logs who exported, viewed, shared, or transferred evidence.

### 13.2. Hashes Alone Do Not Prove the Right Actor

Example:

~~~text
Recording chunk 1 -> sha256: <digest-1>
Recording chunk 2 -> sha256: <digest-2>
Recording manifest:
  sessionId
  recordingId
  chunk sequence
  sizes
  digests
  start/end times
  capture-complete status
  integrity/signature reference
~~~

A hash proves **data matches the stored hash** if hashes and storage are trusted. It does not prove **the person on screen was the approved user**, nor that the recorder captured every activity.

Similarly, a valid manifest signature does not turn omitted data into recorded data. **Completeness** must be verified separately.

### 13.3. UTC, Clocks, and Event Ordering

Use explicit timezone timestamps, normally storing UTC and converting to local time on display. Sync via NTP or trusted time services per architecture.

If PAM and target clocks drift, events may appear out of order relative to login. Investigations should record **clock source, observed skew, and correlation ID**, rather than trusting raw timestamps blindly.

## 14. Storage, Viewing Permissions, and Retention

Session recordings can contain **entire production screens, customer data, confidential info, configuration details, and credentials**. Stores require protection equal to or higher than standard logs.

### 14.1. Authorization in the Evidence Store

| Role | Suggested Permissions | Should Not Implicitly Allow |
| --- | --- | --- |
| **Recorder service** | Create/append assigned recordings | Read all sessions or delete history |
| **PAM operator** | View metadata, check health | Freely watch sensitive videos |
| **Security investigator** | View/replay case-authorized sessions | Unaudited bulk export |
| **Compliance reviewer** | Access evidence within approved scope | Edit or delete contents |
| **Retention admin** | Enforce lifecycle per policy | Arbitrarily delete legal-hold items |
| **Key administrator** | Manage encryption keys per SoD | Simultaneously view unapproved data |
| **System owner** | Request viewing recordings of owned resources | View all credentials inside recordings |

**PAM operational admins must not implicitly delete recordings of their own sessions.** Enforce SoD, dual approval, or independent auditing for destructive/recovery actions on evidence.

### 14.2. Data Minimization and Retention

A retention policy must weigh:

- Purpose and scope of sessions to record.
- Data forms: transcripts, video, metadata, command logs, API events.
- Retention duration per risk, legal, and contractual obligations.
- Staff/partner notification policies where applicable.
- Access rights, personal data, jurisdiction, and cross-border transfers if any.
- Legal holds, incident preservation, deletion audit trails, and scheduled purging.
- Encryption, key rotation, recovery, and secure erasure.

**No single fixed retention period fits every enterprise or jurisdiction.** Legal, security, and data owners must set actual requirements. Do not cite compliance as an excuse to retain forever by default.

### 14.3. Recording vs. Privacy

Admin session monitoring must balance **security and privacy**. Limit capture to purposeful administrative sessions, avoid recording personal screens outside scope, disclose policies to recorded subjects, and tightly control who views recordings.

## 15. Protecting Secrets and Handling Sensitive Content in Recordings

A key risk of session recording is **unintentionally capturing more secrets than expected**. Admins may view vault secrets, copy access tokens, run commands containing passwords, or open PII tables. Storing everything verbatim turns recordings into a high-value **credential leak source**.

### 15.1. Multi-Layer Prevention

- **Before session:** issue credentials via broker/injection or short-lived tokens, reducing typing/copying passwords.
- **During session:** restrict secret reads, control clipboard/file transfer, mask supported fields, enforce command controls per policy.
- **During capture:** avoid saving password fields, private keys, or raw tokens if tools allow; test real masking effectiveness.
- **At storage:** encrypt, segregate rights, restrict replay/download, enforce approvals and audits.
- **During investigation:** prefer redacted copies where suitable; protect originals for chain of custody.
- **On secret exposure:** open incident, restrict viewers, evaluate rotation/revocation, and trace who accessed the recording.

### 15.2. Masking Is Not an Absolute Guarantee

A tool might mask characters typed in a password prompt while missing **terminals printing secrets to stdout**, or users pasting tokens into text editors. Likewise, automated PII detection in video may miss items or over-redact.

Therefore, operational docs should state:

> **Redaction reduces exposure risk; it does not prove a recording contains zero secrets.**

Never promise recordings can be freely shared merely because a masking toggle was enabled.

### 15.3. Originals vs. Shared Copies

If policies require preserving evidence, manage:

1. **Original protected recording** – strictly limited access group.
2. **Derived/redacted copy** – used for scoped reviews.
3. **Provenance metadata** – identifies source recording ID, processing timestamp, actor, and tool/version.
4. **Audit trail** – logs export/view/share/deletion actions and usage deadlines.

Never alter originals directly and still claim they are unedited. Depending on regulations, some data may require removal or processing per data protection obligations under organization-approved procedures.

## 16. When the Recorder Is Unavailable: Fail-Safe and Break-Glass

Systems need policies **before incidents occur**: can a privileged session start if the recorder is down? What happens if the recorder fails mid-session?

### 16.1. Decision Model

~~~mermaid
flowchart TD
    S["Privileged session request"] --> A{"Authorization/JIT valid?"}
    A -->|"No"| DENY["DENY + audit"]
    A -->|"Yes"| H{"Recorder and storage healthy?"}
    H -->|"Yes"| START["Start session, log sessionId"]
    H -->|"No"| R{"Approved break-glass for this target?"}
    R -->|"No"| DENY
    R -->|"Yes"| BG["Limit rights, TTL, MFA, alert, target audit"]
    START --> L{"Recording still active?"}
    L -->|"Yes"| CONT["Continue, check TTL/lifecycle"]
    L -->|"No"| G{"Policy on lost recording?"}
    G -->|"Terminate"| STOP["Block operations, end session"]
    G -->|"Controlled fallback"| BG
    CONT --> CLOSE["Close session, finalize, verify"]
    BG --> POST["Review exception and extra evidence"]
~~~

This is a logical model, not a requirement that every organization **terminate every session** on recording loss. Weigh risk and operational safety; critical-system operations may require protected emergency procedures instead of abrupt disconnects causing outages.

### 16.2. What Constitutes Recording Health?

Checking that the recorder process is alive is insufficient. Observe:

- **Recorder ready:** able to create recordings for this protocol/target.
- **Capture started:** real data received, not merely an ID created.
- **Buffer/backlog:** risk of buffer overflow or dropped frames/chunks?
- **Storage reachable:** able to stream and write data as required.
- **Integrity checks:** chunks/manifests verified.
- **Finalize status:** recording closed consistently.
- **Replay validation:** sample recordings can genuinely be read/replayed.
- **Time sync:** timestamps accurate enough for correlation.
- **Alert delivery:** capture failures reach owners/SIEM?

### 16.3. Controlled Break-Glass

When recording is impossible during an urgent incident, break-glass mode may enforce:

- Named individual actor, appropriate MFA/step-up.
- Mandatory Incident ID and reason.
- Approval or compensating controls matching risk tier.
- Restricted targets/actions, short duration.
- Target-native auditing, SIEM alerts, notifications, and post-use review.
- Automatic grant revocation on expiry.
- Logging an explicit **exception** rather than pretending a recording exists.

**Never tag `recorded=true` on a session that only logged PAM start/end events.** Honesty about completeness is vital audit information.

## 17. Preventing Paths That Bypass Session Recording

Session recording fails if users reach targets via another unmanaged path.

### 17.1. Common Bypass Paths

| Bypass Path | Example | Control |
| --- | --- | --- |
| **Direct SSH/RDP** | Admin VPNs straight to target IP skipping gateway | Firewall/host policy allows governed path only |
| **Local admin account** | Physical/VM console login outside PAM | Inventory, local account controls, audit, and break-glass policy |
| **Cloud console/API** | Direct cloud role use without broker | IAM roles, federation, audit/control plane |
| **Credential leak** | Shared account password used outside vault | Rotation, broker, avoid secret disclosure |
| **SSH tunnel/port forwarding** | Open DB tunnel behind terminal-only proxy | Restrict forwarding or monitor channels properly |
| **SFTP/SCP** | Data transfer outside shell transcript | File transfer controls/DLP/metadata |
| **Alternate protocol** | WinRM, PowerShell Remoting, or other DB client | Enforce target protocol allowlist and coverage |
| **Container exec** | Direct cluster API access | Kubernetes audit/RBAC and proxy/terminal controls |
| **Service account key** | Machine credential used from elsewhere | Secrets management, rotation, audience/scope |
| **Agent tampering** | Disabling endpoint recording service | Hardening, independent alerts, integrity monitoring |

**Never assume network segmentation or PAM proxies cover all protocols automatically.** Catalog access paths capable of exercising privilege and verify they are restricted or carry equivalent evidence sources.

### 17.2. Reducing Bypass Possibilities

- Separate management plane from ordinary application networks.
- Allow admin protocols only from gateways/approved jump hosts where appropriate.
- Restrict creating local admins, SSH keys, or service tokens out of band.
- Protect PAM systems and PAM admin rights with MFA, SoD, and auditing.
- Monitor direct target logins even when proxies are deployed.
- Reconcile privileged accounts and sessions lacking PAM correlation IDs.
- Audit emergency access paths rather than deleting them blindly.

## 18. Session Recording in the Joiner Lifecycle

**Joiner** verifies new hires, creates identities/accounts, and grants role-based rights. For incoming administrators, provisioning must ensure **privileged sessions route through governed channels**.

### 18.1. Illustrative Flow

1. HRIS/contract confirms new hire, workerType, effectiveAt, manager/sponsor.
2. Identity proofing establishes trust and assigns stable `identityId`.
3. IdP issues account and enrolls appropriate authenticators (MFA/passkeys).
4. IGA defines **privileged eligibility** per role and approval; never auto-grant admin on account creation.
5. PAM creates actor mapping, permitted groups, and product enrollment.
6. Target accounts/credentials are provisioned/brokered per design with owners.
7. Policies force SSH/RDP/DB sessions through gateways with recording/health checks.
8. Reconciliation verifies accounts, roles, and recording coverage for critical targets.

**A Joiner who logs into SSO successfully without production admin permissions must still be denied target access.** Recording is never an excuse for temporarily granting overbroad roles.

### 18.2. Preboarding and Effective Dates

PAM accounts may be pre-provisioned before start dates, yet do not enable production access prior to `effectiveAt` without dedicated policy. Pre-configuring recorders does not make access valid.

### 18.3. New Hires Lacking Proper Mapping

If IAM has not linked the user to a PAM actor, **never fall back to shared admin accounts assuming attribution works**. Deny or route to exception/approval flows until mapping is trustworthy.

## 19. Session Recording in the Mover Lifecycle

**Mover** changes departments, duties, projects, or admin groups. Users may remain ACTIVE while no longer needing previous target rights.

### 19.1. Duty Change Example

~~~text
Before Mover:
  role: DatabaseOperator
  allowedTargets: [prod-db-01, prod-db-02]
  PAM eligibility: DBA-PROD
  active privileged session: ps-109

After Mover:
  role: ApplicationDeveloper
  desiredTargets: [dev-app-01]
  DBA-PROD: REVOKE
  active privileged session ps-109: evaluate/terminate
~~~

Mandatory steps:

- IGA recomputes **desired privileged access**, revoking DBA-PROD and old target permissions.
- PAM updates eligibility, groups, JIT grants, and pending approvals.
- Evaluate **open sessions**: still allowed, terminate, or force re-auth/approval?
- Rotate/revoke credentials reusable outside PAM.
- Check local target accounts and old cloud roles.
- Reconciliation verifies old permissions are removed and sessions retain no paths.
- Prior session recordings remain under retention and proper access rules.

### 19.2. Recording Does Not Revoke Rights

A recording showing a user operating post-Mover is **risk evidence**, not a block. Once policies remove rights, **PAM/PEP must deny or sever sessions per capability and policy**; the recorder merely assists investigation.

### 19.3. Tokens/Sessions Still Carrying Old Roles

SSO claims or PAM sessions may cache old roles. Once DBA rights are revoked, check **lifecycle/current entitlement** and enforce invalidation or short TTLs rather than waiting for the user to log out.

## 20. Session Recording in the Leaver Lifecycle

**Leaver** requires blocking access paths upon separation or contract end. Especially for production rights, never conclude offboarding based solely on a disabled IdP account.

### 20.1. Layers to Handle

~~~mermaid
flowchart TD
    HR["HRIS: Leaver effectiveAt"] --> IGA["IGA: Revoke privileged access"]
    IGA --> IdP["IdP: block logins and sessions per policy"]
    IGA --> PAM["PAM: revoke eligibility/JIT, terminate session"]
    IGA --> TARGET["Target: remove roles/keys/accounts/credentials"]
    IGA --> SCIM["SCIM/API: deprovision SaaS/cloud"]
    PAM --> REC["Finalize recording + integrity"]
    IdP --> VERIFY["Reconciliation"]
    TARGET --> VERIFY
    SCIM --> VERIFY
    REC --> VERIFY
    VERIFY --> Q{"In-scope access paths blocked?"}
    Q -->|"Not yet"| EX["Exception + owner + escalation"]
    Q -->|"Verified"| CLOSE["Audit and close"]
    EX --> VERIFY
~~~

### 20.2. Active Sessions After effectiveAt

Suppose a contractor is permitted access until 18:00 yet opens SSH at 17:55. If PAM checks authorization only at connection open, commands may still run at 18:01.

Design must address:

- Does **grant expiry** terminate existing sessions?
- Does PAM receive Leaver events promptly?
- Do PEPs or targets run **current-state checks** on sensitive actions?
- Do SSH tunnels/background processes survive after gateway closure?
- Are issued credentials or tokens revoked/rotated within scope?
- Are recordings finalized with integrity evidence?

**IdP disabled does not automatically end all PAM sessions, target sessions, or API tokens.** Independent channels require explicit actions.

### 20.3. Retaining Recordings of Departed Staff

Closing an identity or deleting a PAM user must not auto-delete recordings under active retention or legal hold. Store recordings using **immutable IDs** and historical mappings for investigations while complying with privacy policies.

### 20.4. Multiple Employment/Contract Relationships

Someone may end contract A while holding valid contract B. Revoke **targets/approvals/privileged eligibility tied to A**, rather than indiscriminately keeping or wiping everything by shared email. Identity registries and policies must enforce scope.

## 21. Service Accounts, Automation, and Recording Privileged Activity

Not all privileged sessions involve a human sitting in front of a screen.

### 21.1. Non-Human Identities

- **CI/CD pipelines:** deploy software and alter cloud resources.
- **Service accounts:** run jobs, applications, or connectors.
- **Managed identities:** receive rights to call cloud APIs.
- **Database maintenance bots:** run scheduled SQL migrations.
- **Break-glass automation:** execute system recovery playbooks.

For automation, prioritize **job logs, structured API audits, artifact provenance, workload identity, owner, and specific rights**, rather than claiming screen recordings exist.

### 21.2. Attribution Chain for Automation

~~~text
Human change requester / approver (if any)
    -> source commit / change ID
    -> CI/CD pipeline run
    -> workload identity / credential
    -> target resource / API
    -> native audit event + job logs
    -> evidence record and checksum
~~~

Distinguish **who approved the workflow** from **the principal executing APIs**. The approver did not necessarily fire every individual API call.

### 21.3. Owner Mover or Leaver

When a service account custodian leaves or changes roles:

1. Remove personal rights on repos, PAM, vaults, and cloud.
2. Hand over service account ownership and recording policies.
3. Rotate/revoke secrets or tokens accessible to the departed custodian.
4. Check workload rights still align with business purpose.
5. Avoid accidentally shutting down critical production workloads.
6. Reconcile job/API audits and store handover evidence.

**Human session recording does not replace service identity governance.**

## 22. Live Session Monitoring and Intervention

Beyond post-event playback, some PAM tools deploy **live monitoring** enabling authorized observers to watch and intervene mid-session.

### 22.1. Action Types

| Action | Example | Protections Needed |
| --- | --- | --- |
| **Live view** | Security watches admin session | Approval, scope, and viewer auditing |
| **Keyword/command alert** | Alerts on dangerous commands | Accuracy, handling false positives |
| **Suspend/pause** | Freezes interaction on risk | Avoid breaking apps or corrupting data |
| **Terminate** | Cuts session at gateway | Check if target processes/tunnels survive |
| **Force reauthentication** | Requires step-up for sensitive actions | Never treat MFA as permission |
| **Escalate incident** | Sends events to SOC/on-call | Right owner, minimal data |
| **Require dual control** | Two people supervise sensitive actions | SoD and audit |

### 22.2. Monitoring Is Not Infallible

Pattern-based command detections can be bypassed via scripts, aliases, encoding, or APIs. They can also false-positive when users type commands inside documentation rather than executing them.

**Never build a system around a simple banned-string list and call it total privilege blocking.** Enforce target rights, command/role scopes, and OS/API audits.

### 22.3. When to Intervene?

Procedures should define:

- Risk thresholds triggering alert, suspend, or terminate.
- Who holds authority to kill sessions.
- Notification and reason-logging procedures.
- Preserving recordings during abrupt disconnects.
- Handling operations impacting system safety/availability.
- Reviewing interventions to refine detections.

## 23. Incident Investigation With Session Recordings

When a production change causes an outage or privilege abuse is suspected, recordings form part of **incident evidence**, never the sole source.

### 23.1. Analysis Workflow

1. **Scope the incident:** targets, time window, change type, affected data.
2. **Find actor/session:** check IdP auth, PAM access requests, sessionId, target accounts, target logs.
3. **Preserve evidence:** place authorized retention holds, avoid altering originals, check hashes/manifests.
4. **Check completeness:** is recording end-to-end, or are chunks missing / did recorder crash?
5. **Review replay/transcript:** with authorized access, trace actions and anomalies.
6. **Correlate target evidence:** OS audits, DB transactions, cloud APIs, Kubernetes audits, file transfers.
7. **Determine impact:** actual changes, exercised rights, accessed/transferred data.
8. **Compare against policy:** roles, JIT approvals, targets, effectiveAt, and SoD at execution time.
9. **Record conclusions with confidence levels:** distinguish direct observation from inference.
10. **Remediation and follow-up:** revoke credentials, close bypasses, add detections, re-verify.

### 23.2. Conclusions Not to Draw From Recording Alone

- “Not seen on video” **does not prove** an API action did not happen.
- “Command visible on video” **does not prove** it completed and committed successfully.
- “Logged in as root” **does not identify the real human** without linked shared-credential attribution.
- “Recording has a valid hash” **does not prove the recorder covered every path**.
- “Session closed at gateway” **does not prove** background jobs or tokens were revoked.
- “Recording exists” **does not mean the operation was approved**.

Strong investigation reports state **which evidence supports which claim**, limits per source, and unexplained gaps.

## 24. Metadata Schema and Audit Correlation

Metadata must link recordings and permission events without storing tokens/passwords.

~~~json
{
  "recordingId": "rec-20261123-08492",
  "sessionId": "pam-session-10492",
  "actorIdentityRef": "person-1042",
  "actorType": "HUMAN",
  "idpSubjectRef": "trusted-subject-reference",
  "pamAccountRef": "pam-user-718",
  "targetResourceId": "prod-db-07",
  "targetAccountRef": "db_admin",
  "protocol": "SSH",
  "accessRequestId": "req-2146",
  "approvalRef": "approval-1120",
  "grantId": "jit-grant-900",
  "grantExpiresAt": "2026-11-23T18:00:00+07:00",
  "recordingStartedAt": "2026-11-23T17:15:00+07:00",
  "recordingEndedAt": "2026-11-23T17:44:00+07:00",
  "recordingStatus": "COMPLETE",
  "manifestDigest": "sha256:illustrative-placeholder",
  "integrityVerified": true,
  "reviewClassification": "PRIVILEGED_CONFIDENTIAL"
}
~~~

This is an **illustrative JSON sample**. No single mandatory format exists across all PAMs. `integrityVerified=true` is trustworthy only after real verification runs, never a user-supplied boolean.

### 24.1. Separating Multiple States

~~~text
ACCESS_REQUEST: APPROVED
PAM_SESSION: TERMINATED
TARGET_CONNECTION: CLOSED
RECORDING_CAPTURE: PARTIAL
RECORDING_INTEGRITY: VERIFIED_FOR_AVAILABLE_CHUNKS
RECONCILIATION: EXCEPTION_OPEN
~~~

The data above illustrates a realistic outcome: session closed yet capture missed a portion, while remaining chunks stay intact. Never collapse these into a misleading **SUCCESS** line.

### 24.2. Completeness Criteria

Policies may require verifying:

- Capture starts **before** interactive target access opens.
- No unexplained gaps between start and end.
- All segments/chunks logged with order and status.
- Reconnects or child sessions linked properly.
- Target connection terminated or residual status logged.
- Manifests, signatures, or checksums verified.
- Recordings replayable to supported fidelity.
- Exceptions assigned owners and remediation deadlines.

## 25. Secure Replay, Search, and Export

Recordings can be searched by sessionId, actor, target, time, ticket, command, or alert. Search accelerates investigations yet raises **mass sensitive-data access** risk.

### 25.1. Replay Flow

1. Investigator holds an authorized case/ticket and proper permissions.
2. System checks RBAC/ABAC by **target, data, tenant, purpose, and time**.
3. Open protected recording, verifying integrity/completeness.
4. Audit log: viewer, recordingId, purpose, timestamp, segments viewed.
5. Use redacted versions where suitable, accessing raw content only with authority.
6. When exporting, generate packages with manifests, watermarks, or access controls.
7. Apply sharing expirations and dedicated retention on copies.

### 25.2. Searching Sensitive Content

Tools may index SSH transcripts to search `useradd` or SQL `GRANT`. If indexes store **full secrets** and let any operator search, the search index itself leaks secrets.

Limit index scope, tokenize/redact where feasible, restrict query rights, and manage retention. Do not promise search finds every action because transcripts may hide obfuscation or GUI/script work.

### 25.3. Exporting Evidence

An investigative export should include:

- Recording ID, session ID, target, timestamps.
- Properly scoped content/chunks.
- Checksums/digests and manifest.
- Export source, exporter, timestamp, case ID.
- Record of any redaction/processing applied.
- Secure storage/transfer instructions and expiration.

**Never send sensitive video files directly over general chat/email** without organization-approved protections.

## 26. Operational Metrics and Alerts

| Metric | Meaning | Points to Watch |
| --- | --- | --- |
| **Required-session recording coverage** | Share of record-required sessions holding valid capture | Denominator must come from session inventory, not just recorder logs |
| **Complete recording rate** | Share of recordings with full segments per policy | Differs from count of created recording IDs |
| **Recording start gap** | Delay between target connect and capture start | Blind spot at start of privileged sessions |
| **Unrecorded privileged access count** | Sessions/paths lacking evidence | Detects bypasses or missing instrumentation |
| **Recorder health / availability** | Gateway, collector, storage, and replay checks | Not just checking process alive |
| **Storage backlog / dropped chunks** | Queued or lost data levels | Potential missing captures |
| **Integrity verification failures** | Mismatched hashes/manifests, corrupt files | High-priority investigation |
| **Session termination latency** | From revoke/JML event until target session blocked | Measures Mover/Leaver risk |
| **JIT overrun count** | Sessions continuing past grant expiry | Indicates surviving target processes |
| **Recording review access anomalies** | Unusual downloads, replays, exports | Signs of evidence-store abuse |
| **Retention compliance** | Purging/holding on schedule and legal holds | Avoid infinite storage or early deletion |
| **Critical alert response latency** | Time from detection to response | Monitoring without responders is weak |
| **Attribution completeness** | Share of sessions linked to real human/workload owners | Shared accounts pose risk |
| **Bypass channel findings** | Non-PAM SSH/RDP/API channels discovered | Must block or provide equivalent evidence |

### 26.1. Never Use Video Hours as the Sole KPI

An enterprise might record hundreds of thousands of video hours while still suffering:

- Unaudited cloud APIs.
- Direct SSH bypassing gateways.
- Root sessions using shared credentials without actor attribution.
- Recorders dropping the first 10 minutes of sessions.
- Unprotected or unplayable videos.
- Leavers holding old tokens.

Measure quality by **coverage, attribution, completeness, integrity, detection, session control, and effective access**.

## 27. Operations, Troubleshooting, and Error Handling

### 27.1. Common Incident Patterns

| Symptom | Possible Cause | What to Inspect |
| --- | --- | --- |
| PAM has session without recording | Collector failed to start, misrouted policy, storage error | Session path, health, policy, collector events |
| Recording lasts only seconds | Client disconnect, recorder crash, chunk upload error | Segment timeline, backlog, target logs |
| SSH transcript missing commands | Non-PTY, tunnel, alternate shell/channel | SSH mode, channel instrumentation, OS audit |
| RDP replay black/blank | Graphics features, secure desktop, capture limitation | Product capability, GUI testing |
| Unreadable video | Resolution/compression too low | Replay fidelity, storage/cost policy |
| Unable to attribute actor | Shared account, wrong SSO mapping | IdentityId, sessionId, approval, and target audit |
| Missing signatures or hashes | Finalize failed, manifest ungenerated | Integrity jobs and storage state |
| Admin enters outside PAM | Direct network path, credentials still valid | Firewalls, local accounts, key management |
| Session survives after revoke | PAM only removed eligibility, target session independent | Session terminate, target processes, token TTL |
| Playback fails despite file presence | Codec/format/key/role error | Tool compatibility, key management, audit |
| Legal hold deleted accidentally | Wrong retention policy/ACL or workflow | Hold registry, deletion logs, permissions |

### 27.2. Safe Troubleshooting Steps

1. **Determine scope:** actor, target, protocol, timestamps, sessionId, and recordingId.
2. **Classify risk:** production admin, credentials, Leaver, or sensitive data involved?
3. **Check actual access path:** gateway/agent/target, any bypasses?
4. **Check collector and storage:** health, startup, backlog, chunks, finalization.
5. **Correlate target logs:** which sessions/commands/APIs appear at the source?
6. **Verify permissions and durations:** approvals, JIT, session TTLs, JML, credentials.
7. **Preserve evidence:** avoid deleting/trimming originals, open incident if needed.
8. **Remediate per runbook:** config, permissions, storage, or network; never open indefinite direct admin access.
9. **Re-test:** run a sample session over the exact protocol and target, replay/verify.
10. **Close exception:** record owner, root cause, impact scope, fix timestamp, and verification.

Do not treat “restarted collector” as a complete fix if **unrecorded direct SSH paths** still exist.

## 28. Integrated Walkthrough: Production Administration Across JML

Assume an enterprise governs **production databases** through a PAM gateway; employees log in via IdP/SSO and receive JIT only after approval.

### 28.1. Joiner: New DBA

**Lan** starts on 2026-12-01:

- HRIS confirms employment and effective date; identity proofing completes.
- IdP creates account and MFA/passkey per policy.
- IGA approves `DBA_PROD_ELIGIBLE`, never granting continuous database access.
- PAM maps Lan to identityId, requiring tickets and approvals per production session.
- Gateway brokers credentials, issues sessionId, checks recorder health, then connects to DB.
- Recording saves transcript, metadata, and hash manifest; DB audit logs actual executed statements.

**Key point:** a valid recording does not replace granting only approved DBA rights within valid durations.

### 28.2. Mover: Transfers to Application Development

Three months later, Lan becomes an Application Developer:

- HRIS/IGA updates desired roles, removing `DBA_PROD_ELIGIBLE`.
- PAM blocks new DB sessions and evaluates active DBA sessions.
- If open sessions exist, PAM terminates or enforces revocation per risk.
- DB credentials/roles and local admins are removed/rotated as needed.
- Existing recordings are kept per retention.
- Reconciliation verifies no DB rights and no active privileged sessions remain.

**Key point:** video showing Lan acting post-Mover is an audit trace, whereas the goal is **blocking the action**.

### 28.3. Leaver: Contractor Ends Engagement

Contractor **An** is authorized until 18:00. An opens SSH at 17:45 and runs a deployment. At 18:00, Leaver takes effect:

- IdP blocks new authentication.
- IGA revokes JIT and PAM eligibility.
- PAM terminates the SSH session per policy, logging end reason `LIFECYCLE_REVOKE`.
- Target audit checks connections and related processes; secrets/keys revoked as needed.
- Recorder finalizes, stores evidence; SIEM correlates to HRIS and tickets.
- Reconciliation closes Leaver once required access paths are blocked.

If PAM disconnects while a `nohup` job keeps running, **target/session/automation checks** must handle it separately. Recording does not stop detached processes.

### 28.4. Recorder Crash Mid-Session

During an urgent recovery session, the collector loses connection:

- PAM receives a recording health alert.
- Policy for sensitive targets requires halting new actions or switching to approved break-glass.
- Evidence store marks `PARTIAL`, never faking `COMPLETE`.
- Target native audits/SIEM assist investigation for the gap, yet are never labeled a full recording.
- Post-incident, ops verifies the collector and runs negative tests.

**Key point:** honesty about evidence gaps is essential for trustworthy audits.

## 29. Session Recording Test Matrix

| Test Case | Simulated State | Expected |
| --- | --- | --- |
| Joiner before `effectiveAt` | Has PAM account, ineligible | DENY production session |
| Approved admin, right target | Valid JIT, healthy recorder | Start, record, finalize, integrity PASS |
| Wrong target | Approved for server A, enters server B | DENY |
| Missing step-up | Eligible actor, low assurance | Block, require appropriate auth |
| Mover loses DB role | Old token retains DBA group | Cannot open new session; handle active session |
| Leaver mid-SSH | HRIS contract expires during session | Terminate/revoke per policy, audit |
| Recorder broken pre-connect | Capture not ready | Refuse normal session; exception if approved |
| Recorder dies mid-session | Dropped chunks or unreachable storage | Execute fail-safe, mark PARTIAL |
| Shared account unmapped | Root login lacks human ID | Deny or exception, never claim attribution PASS |
| RDP reconnect | Session drops and reconnects | Segments mapped cleanly, no unlogged gaps |
| SSH port forwarding | Tunnel outside TTY | Block or govern/audit separately |
| File transfer via SFTP | No shell commands | File-transfer controls/metadata within scope |
| Unauthorized replay | Reviewer lacks tenant/target rights | DENY replay |
| Export recording with secrets | Investigator requests raw file | Approval/SoD, protection, and audit |
| Chunk altered post-capture | Digest mismatch | Integrity FAILURE and alert |
| Expired recording on legal hold | Deletion job runs | Do not delete under valid hold |
| Service pipeline calls API | No interactive session | Workload/API evidence instead of fake video |
| Unjustified break-glass | Actor requests bypassing recorder | DENY or enforce per policy |
| PAM proxy bypassed | Direct SSH to target | Network block or detection/alert |
| Session ends while job lives | Background process persists | Detect and remediate per policy |

### 29.1. Negative Testing Is Crucial

A demo merely proving **recordings replay** does not prove privileged access control. Test **unauthorized paths**, wrong actors, wrong targets, expired grants, old tokens, recorder outages, network drops, secret leakage, unauthorized replays, and sessions lingering post-revocation.

### 29.2. End-to-End Tests

Complete tests should prove:

~~~text
HRIS/IGA state
   -> IdP authentication
   -> PAM authorization/JIT grant
   -> Gateway/session policy
   -> Recorder actual capture
   -> Target audit / effect
   -> Secure storage/integrity
   -> Replay access controls
   -> Reconciliation + audit
~~~

Inputs and final results must share correlation IDs or reliable mappings.

## 30. Design and Deployment Checklist

| Verification Question | Expected Evidence |
| --- | --- |
| Are privileged actions/targets requiring recording classified? | Target inventory, risk tiers, owners |
| Is session recording distinguished from audit logging? | Protocol coverage matrix |
| Are access paths restricted to PAM where required? | Network/target policies, bypass tests |
| Are human identities separated from shared target accounts? | identityId, approval, sessionId mappings |
| Is JML status checked before and during sessions? | Policies, revocation signals, tests |
| Are JIT/JEA, MFA/step-up, and approvals enforced? | Access requests, SoD, TTLs |
| Does recording initialize before target connection? | Capture start evidence |
| Are interactive/non-interactive SSH modes handled? | Protocol test cases |
| Are SFTP/SCP/tunnels and file transfers governed? | Specific controls, audit events |
| Does RDP GUI replay meet scope fidelity? | Fidelity/secure desktop tests |
| Do web/cloud/DB/Kubernetes have complementary native audits? | Correlated evidence |
| Are COMPLETE/PARTIAL/FAILED states tracked? | Metadata and integrity jobs |
| Are hashes/manifests and provenance protected? | Verification and key controls |
| Are buffers, storage, and dropped chunks monitored? | Health telemetry and alerts |
| Are recordings encrypted with separated view/delete rights? | ACL/RBAC/ABAC, key management |
| Do investigators need tickets and replay audits? | Case-scoped access records |
| Are secrets/PII inside recordings governed? | Redaction process and raw access rights |
| Are retention and legal holds policy-enforced? | Schedules, deletion/hold audits |
| Is failure behavior defined when recording fails? | Fail-safe/break-glass runbooks |
| Are termination rules set when JIT expires? | Session terminate/capability revoke tests |
| Are background jobs/tunnels checked post-disconnect? | Target audits and active session checks |
| Are surviving Mover/Leaver sessions handled? | Revoke latency and reconciliation |
| Do service/workload identities have owners? | Inventory and credential lifecycles |
| Are IdP/PAM/target/SCIM logs correlated? | Correlation IDs and SIEM |
| Is direct privileged access outside PAM monitored? | Endpoint/network alerts |
| Are incident evidence preservation procedures defined? | Chain of custody, review scope |
| Are coverage, completeness, integrity, and bypass KPIs tracked? | Dashboards, owners, escalations |

## 31. Common Misconceptions

1. **“Having a PAM recorder means every action is recorded.”** Verify protocols, paths, agents/gateways, and actual coverage.
2. **“Recording means video for every session.”** SSH, DB, APIs, and automation yield different evidence formats.
3. **“Video recording equals blocking unauthorized actions.”** Authorization/PEP must check and deny.
4. **“A root session proves the human actor.”** Shared accounts need identity and PAM session correlation.
5. **“Recorder process running means full capture.”** Verify capture start, chunks, finalization, and replay.
6. **“Valid hashes prove all activity was captured.”** Hashes only help detect tampering of stored data.
7. **“RDP video proves a command committed.”** Verify target/database audits and observed state.
8. **“Logging SSH commands shows everything a script did.”** Scripts/APIs/subprocesses cause effects unseen in transcripts.
9. **“Disabling IdP ends all SSH sessions instantly.”** PAM/target sessions and tokens have separate lifecycles.
10. **“JIT expiry auto-stops background processes.”** Control or verify at targets.
11. **“Every recording should be kept forever.”** Follow retention, privacy, legal holds, and data minimization.
12. **“Masking password fields means zero secrets in recordings.”** Secrets appear in stdout, clipboards, or other screens.
13. **“PAM operators can always watch all videos.”** Replay is sensitive, needing SoD and auditing.
14. **“With session recording, native audits aren't needed.”** Evidence sources complement one another.
15. **“Break-glass means unrestricted access without evidence.”** Bound it, log exceptions, and conduct post-use reviews.
16. **“Service accounts don't need auditing without humans.”** Workloads need owners, job provenance, and API events.
17. **“Closing PAM browser kills all connections/tunnels.”** Perform target-level verification.
18. **“COMPLETE recording means Leaver is finished.”** Revoke rights and verify zero remaining access paths.
19. **“Video suffices to conclude user intent.”** Recordings are observational data, never proof of motive.
20. **“More video hours means a better system.”** Quality is coverage, attribution, integrity, and enforcement.

## 32. Self-Assessment Questions

1. How does session recording differ from audit logs and session monitoring?
2. Why must privileged target accounts bind to human `identityId`s?
3. Does an SSH transcript PAM gateway capture all SCP, SFTP, and port forwarding activity?
4. What limits does RDP screen recording have when analyzing backend incidents?
5. Why should cloud API calls be investigated with native audits rather than browser video alone?
6. Which conditions must a PEP check before opening a JIT privileged session?
7. If a JIT grant expires while an SSH session remains open, what should the system do?
8. Why cannot step-up MFA restore privileges revoked after Mover?
9. What do hashes/manifests prove and fail to prove?
10. How do you verify a `COMPLETE` recording versus a `PARTIAL` one?
11. If the recorder fails before connecting to a target, should access be allowed? What factors shape that decision?
12. Through which paths can an admin bypass PAM? Choose two preventive controls.
13. Why do recording stores need dedicated view/export permissions and viewer audits?
14. If a recording captures an access token, what mitigates storage and investigative risk?
15. When a Joiner receives an IdP account early, why must admin rights stay locked?
16. A Mover lost a DBA role while holding an open RDP session: how should PAM/IGA respond?
17. Why does disabling IdP on Leaver not guarantee all API tokens and background jobs stopped?
18. How do you preserve evidence while redacting copies to share outside the investigation team?
19. What is attribution in a session using a shared `root` account?
20. Which correlation fields link HRIS events, PAM sessions, target audits, and recordings?
21. When a CI/CD pipeline calls cloud APIs, what evidence fits instead of interactive video?
22. Name five key KPIs measuring privileged session recording quality.
23. Why is recorder availability insufficient without direct-access bypass detection?
24. Logs show `DROP TABLE` typed in a terminal: what evidence confirms the transaction actually ran?

## 33. Key Takeaways

**Session recording** is the control that **captures, protects, and enables reviewing activities inside privileged access sessions**. Data may include **terminal transcripts, RDP screen captures, command metadata, database audits, or API events**, depending on protocol and observation point. Trustworthy recordings require **accurate human/workload attribution, sessionId, target, approval, timestamps, completeness, integrity, retention, viewing authorization, and chain of custody**.

Across **Joiner–Mover–Leaver**, **HRIS/identity proofing/IGA** determines principals and approved rights, **IdP/SSO** authenticates, **PAM/JIT/RBAC/ABAC** restricts sessions and actions, **SCIM/APIs** provision or revoke target accounts, and **auditing/reconciliation** verifies whether privileges genuinely remain. **Recording does not replace authorization, auto-terminate live sessions, revoke credentials/tokens, or prove all actions were captured.** To curb residual access, systems must **block bypasses, handle recorder failures, terminate sessions on Mover/Leaver, protect sensitive recordings, and reconcile with target logs**. The ultimate goal is **privileged access for the right person, within the right scope, at the right time – backed by trustworthy evidence for verification and investigation**.
