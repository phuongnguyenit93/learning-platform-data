# Do Not Browse Email on a PAW

## Lesson objectives

A **Privileged Access Workstation (PAW)** is a workstation designed and administered to perform high-privilege work. Within Privileged Access Management (PAM), the PAW is where administrators authenticate, request JIT privileges, access the vault, and control sensitive administrative sessions.

Browsing email brings a stream of content of diverse origins directly into the environment capable of using special privileges. Therefore, a core design principle is keeping email and daily work activities off the PAW.

After this lesson, you will be able to:

- Explain why email increases risk to the administrative environment.
- Distinguish account separation, browser separation, and device boundary separation.
- Design workflows for intaking tickets, documents, and support files without opening a mailbox on the PAW.
- Apply technical controls and operational processes so the principle takes effect.
- Handle incidents or exceptions without assuming a PAW remains trustworthy after a single scan.
- Link endpoint risk to grants, PAM sessions, and credentials needing revocation.

Policy examples in this lesson are design descriptions, not product configurations usable as-is.

## 1. What does a PAW protect?

A PAW does not protect merely a computer. It protects the **control path** leading from the administrator to sensitive infrastructure.

```text
Administrator
    |
    v
Managed PAW
    |
    v
IdP / PAM / vault / authorization mechanism
    |
    v
Administrative session or tool
    |
    v
Production systems and sensitive infrastructure
```

If the machine at the head of the control path is compromised, an attacker can exploit sessions or actions the administrator is authorized to perform.

It is not necessary to capture a password to cause impact. An open session, a token, an administrative tool, or manipulating the user's actions can already create risk.

Keeping the PAW separate from email reduces one category of exposure to untrusted content. This must be paired with patching, device management, strong authentication, least privilege, JIT/JEA, and session controls; it does not on its own guarantee the PAW cannot be compromised.

## 2. Why is email unsuitable for a PAW environment?

### 2.1. External content enters the administrative flow

Email serves communication with many sources: colleagues, customers, vendors, and automated systems. A familiar sender name or thread does not guarantee all content is safe.

A message can lead a user to:

- Fraudulent sign-in or application-consent pages.
- Attachments, previews, or content requiring other handlers.
- Links to download unvetted tools or scripts.
- Urgent change requests creating pressure to bypass process.
- A legitimate address used to direct out-of-scope operations.

Not every opened email causes compromise. The issue is that email increases the exposure surface and susceptibility to social engineering inside an environment with severe incident consequences.

### 2.2. Same endpoint as privileged tools

If malicious content or a vulnerability affects the endpoint, separate accounts may still share risk on that machine.

For example, an administrator reads email with a standard account and then opens a PAM session with a privileged account on the same OS. Using two accounts separates some privileges, yet does not automatically create two independent device environments.

A process able to observe or control the user's environment can influence the administrative session. Impact depends on the system and acquired privileges, yet one should not assume switching accounts suffices to eliminate risk.

### 2.3. Email brings many secondary functions

A mail application can bring temporary file storage, content sync, document viewers, plugins, notifications, caches, or embedded browsers.

Uninstalling an email client does not solve everything if webmail, mailboxes inside collaboration tools, or exported mail files are still opened on the PAW.

The principle must cover **the activity of reading and processing email**, not merely the name of one piece of software.

## 3. MFA and the vault do not replace the PAW boundary

### 3.1. MFA protects part of the authentication path

Appropriate MFA reduces unauthorized login risk, yet does not automatically make a controlled endpoint trustworthy.

If a valid session is already open, whoever controls the endpoint can attempt to exploit that very session. A new MFA prompt could also be approved by the user within a manipulated context.

Therefore, “already have MFA” is not a reason to mix mailboxes and administrative tools on a PAW.

### 3.2. Vault reduces secret exposure but does not eliminate session abuse

PAM can establish sessions without displaying credentials to the administrator. This reduces certain password-copying risks.

However, whoever controls the session can still perform operations permitted by that session. If the input endpoint is compromised, not knowing the password is insufficient to prevent impact.

Session privileges must remain narrow, monitored, terminable, and the initiating device protected.

### 3.3. JIT reduces privilege lifetime

Privileges existing only within a short window reduce abuse duration, yet that interval may still suffice to perform a high-impact change.

A good design combines a PAW with a cleaner exposure surface alongside least privilege and time-bound access, rather than expecting one control to compensate for every other.

## 4. Model separating daily work and administrative work

A reference model:

```text
Daily work device
  - email
  - meetings, chat, routine documents
  - receiving requests and tickets
              |
              | ticket ID / controlled file flow
              v
PAW
  - permitted administrative tools
  - access to IdP, PAM, and needed admin resources
  - no mailbox, no routine email activity
              |
              v
Scoped and time-bound administrative session
```

What matters is that the information transfer path between the two environments is clearly designed rather than forming an arbitrary copy channel.

### 4.1. Account separation

Daily-work accounts serve email and routine tasks. Privileged accounts serve administrative roles.

Do not sign a privileged account into a mailbox merely to receive notifications or download files. Nor should a daily mailbox serve as a weak recovery path capable of resetting all special privileges without commensurate controls.

Notification and recovery design must be examined separately: administrators still need to receive alerts and have valid recovery means, yet those functions do not require opening a mailbox on the PAW.

### 4.2. Browser profile separation is not enough

Two profiles or two browsers on the same endpoint can separate cookies and some application data. They do not automatically establish the same boundary as two independent managed device environments.

A browser on the PAW may still be needed for web admin portals, IdP, or PAM. The goal is limiting applications and access sources to administrative functions, not banning all browsers by default.

### 4.3. Virtual machines, VDI, and remote desktops

An administrative VM or VDI can be part of the design, yet the entire input and control path must be evaluated.

If the user accesses the administrative environment from an already compromised daily machine, the source endpoint can observe or control interaction. The destination being a managed desktop does not automatically make the access source trustworthy.

If virtualization is used to separate environments on the same device, one must evaluate the host, management tools, clipboard, file sharing, device redirection, and inter-zone control paths. Do not assume “having a VM” satisfies the PAW objective.

Architectural choice depends on the threat model and required protection level. Remaining limitations must be known and verified.

## 5. Turning the principle into effective controls

A policy line stating “do not read email on a PAW” must be backed by workable configurations and procedures.

### 5.1. Restricting applications and capabilities

A PAW baseline may specify:

- Install only tools needed for administrative duties.
- Do not configure mail accounts or mailbox sync apps.
- Do not self-install browser extensions or plugins outside the managed list.
- Do not use email-viewing features inside other applications as an alternative path.
- Restrict document-processing applications and unnecessary content handlers.
- Manage opening external files, storage media, and file shares per policy.

Application names are not the sole boundary. An allowed administrative application might embed a webview or open external links, so actual behavior must be evaluated.

Allowing signed software or software from internal sources does not automatically prove all content it processes is safe. Versions, updates, and intended use must be managed.

### 5.2. Restricting service access

A PAW should reach services needed for administration and device operation, within a defined scope. Dependencies may include IdP, PAM, tool repositories, updates, endpoint security, name resolution, and time.

Accessing mailboxes or webmail does not belong to normal administrative activity on a PAW.

If a platform shares infrastructure across multiple apps, blocking or allowing purely by domain name can be overly broad or break sign-in. Combine application controls, proxies, managed browsers, or suitable service-access mechanisms.

Do not downgrade security checks merely to let a page open. Nor blindly block essential dependencies and deprive the PAW of updates or authentication mechanisms.

### 5.3. Do not retain old mailbox state

When converting a machine to a PAW or discovering misconfiguration, determine whether mail profiles, cached data, attachments, or related login sessions remain.

Merely removing a shortcut does not prove old state was handled. Depending on the model and trust level, the organization may need to rebuild from a managed baseline rather than continuing to use a renamed daily-work machine.

Do not delete data suspected of incident involvement before the accountable team decides how to preserve and handle evidence.

### 5.4. Monitoring drift

One can monitor installation of mail apps, opening of unpermitted email services, or related baseline changes. Know which mechanisms only detect and which actually block.

Signals should suffice to detect drift while avoiding unnecessary collection of mail content. One can record device identifier, application, target service, timestamp, and policy outcome rather than copying mailbox data.

## 6. Workflow for intaking work without opening email on the PAW

### 6.1. Receiving requests on the daily device

Administrators read email or chat in the daily work environment. When an infrastructure change request arrives, convert it into work inside the organization-managed system.

Needed details may include ticket ID, requester, owner, asset, purpose, window, and scope. An email claiming “already approved” does not replace checking the approval record.

### 6.2. Accessing the defined work source on the PAW

From the PAW, open the PAM portal or permitted work system via a managed address, such as an organization-provided bookmark. Use the ticket ID to locate the exact record.

Do not sign into a mailbox on the PAW to click links. Do not paste tokens, secret-bearing URLs, or recovery codes from email into the address bar.

Ticketing systems can also contain links, HTML, or files submitted by many people. If access is permitted on the PAW, appropriate configuration and content-handling procedures are needed; an “internal” label does not automatically make all data segments trustworthy.

### 6.3. Verify instructions before acting

Separating devices reduces certain technical infection paths, yet does not stop all social engineering. An administrator could still read a spoofed email on another machine and manually run a dangerous command on the PAW.

Verify the work, authorized party, asset, and runbook. If a request changes scope or conflicts with records, clarify before executing.

Retyping a command from an email instead of copying does not make that command safe.

### 6.4. Requesting and using privileges via PAM

Once the work is confirmed:

1. Sign in with the appropriate account and method.
2. Request the exact resource, action, and duration.
3. Wait for required approvals.
4. Activate JIT privileges or open a session per profile.
5. Perform the task within scope.
6. Terminate, revoke, and reconcile results.

Email can notify that a task needs attention in the daily environment. It is not a carrier for credentials or an automatic authorization into an administrative session.

## 7. Attachments, scripts, patches, and diagnostic packages

A common need is “the vendor emailed a patch”. Keeping email off the PAW still requires a path to bring necessary files into the system.

### 7.1. Controlled file flow

```text
File provider
       |
       v
Permitted intake channel in the appropriate zone
       |
       v
Inspect origin, content, and usage conditions
       |
       v
Managed file/tool repository
       |
       v
PAW pulls the exact approved artifact
       |
       v
Execute per runbook and least privilege
```

The process may include:

- Verifying the provider through an agreed channel.
- Checking signatures where available, hashes, and versions.
- Reviewing content or testing in an appropriate environment.
- Linking to the ticket, approver, and target asset.
- Assigning permissions to download, execute, and store the file.
- Recording which artifact was used, where, and when.

A hash helps match the exact file; it does not prove the file is safe. A valid signature also does not replace checking purpose, version, and impact. Scan results are not an absolute guarantee.

### 7.2. Scripts should not go straight from mailbox to admin shell

Scripts must be treated as artifacts capable of impacting systems. A familiar sender does not replace content review and testing.

A controlled code or tool repository can hold approved versions. The PAW pulls the artifact by specific reference, rather than fetching arbitrarily changing content from a link inside a message.

If a runbook takes parameters, check the asset and scope. Even an approved script can cause wrong impact if run against the wrong environment.

### 7.3. Clipboard, USB, and cloud sync

Do not use an uncontrolled alternative channel to bypass not opening email: copying arbitrary files from the daily machine, syncing personal folders, or plugging arbitrary storage devices into the PAW.

Data-transfer needs must have a designed path. That channel must limit data types, source, destination, permissions, and evidence by risk.

Outbound direction also needs control: logs, dumps, or diagnostic packages may contain tokens, configurations, and sensitive data. Do not email them out merely because the purpose is technical support.

## 8. Notifications, confirmations, and urgent work

### 8.1. Receiving notifications without bringing a mailbox onto the PAW

Task notifications can be received on the daily device, after which the corresponding record is opened from an allowed source on the PAW. It is not always necessary to disable all organizational notifications; one must design the right receiving place and transition into administrative work.

MFA or approval prompts must be checked against the exact action. Do not approve merely because an email just arrived saying “there will be a prompt”.

### 8.2. Vendor remote support

Vendors must be onboarded through an external-access process, personal identities, sponsors, and appropriate privilege scopes.

Do not install a control tool sent via email onto the PAW and treat it as normal support. Support tools and access paths must be evaluated, managed, and authorized per architecture.

### 8.3. Incidents needing immediate action

An incident can make intake procedures harder, yet does not automatically make email on a PAW necessary.

Communication devices, work portals, runbooks, and emergency paths should be prepared beforehand. If a component is unavailable, use the predefined fallback with an accountable owner.

Do not use “just open for one minute” to turn the PAW into a daily machine. If a genuine exception is needed, document risks, conditions, and how trust is restored; do not assume closing the tab suffices.

## 9. When email has been opened on a PAW

Incident severity depends on what actually occurred: merely attempting to open a blocked service, signing into a mailbox, opening a file, or executing content. Record actual facts rather than assuming all cases are identical.

### 9.1. Stop risk expansion and notify

Administrators should halt new privileged actions on the suspected affected machine and notify through a trusted channel per incident process.

Do not keep signing into more sensitive accounts to “check if the machine is okay”. Do not delete files, history, or install unauthorized tools yourself if doing so might destroy evidence.

Isolating the device, ending sessions, or keeping an investigative channel must be executed by accountable roles per plan, weighing service impact and collection capability.

### 9.2. Determine the affected scope

Key questions:

- Which emails or files were opened and during what timeframe?
- Was there sign-in, app consent, file download, or content execution?
- Which accounts signed into the PAW during the relevant window?
- Are PAM sessions or target-side administrative sessions active?
- Which credentials were displayed, downloaded, or potentially exposed?
- Are there grants, tokens, or privilege changes needing handling?
- Are there signs of tool installation, task creation, or configuration changes?

Secret values do not belong in reports. Use account identifiers, secret references, and protected session IDs.

### 9.3. Layered revocation

Blocking the device from administrative access paths does not automatically terminate all previously created state.

It may be necessary to handle IdP sessions, PAM sessions, JIT grants, target connections, and related credentials. Scope must rest on investigation and policy, rather than arbitrarily rotating every service account while ignoring dependencies.

Changing a password does not guarantee stopping old sessions. Disconnecting also does not automatically stop background tasks or undo a change already executed.

Results must be verified, explicitly documenting items not yet revoked along with owners.

### 9.4. Restoring trust

A clean scan without detections is insufficient to prove a machine is definitely clean. Depending on the event and organizational criteria, investigation, rebuilding from a trusted baseline, checking device management, and handling related device identities may be required.

Before returning the machine to administrative paths, confirm established conditions such as baseline, patches, endpoint security, enrollment status, access policy, and handling of old sessions or credentials.

Do not use an old device assessment to treat the machine as eligible after an incident. Return-to-service evidence must reflect post-remediation state.

## 10. Practice scenario: emergency patch sent via email

### 10.1. Context

A vendor emails Linh, a platform administrator, asking to run a script to fix a production service bug. Linh is using a PAW to monitor a maintenance session.

The message says the script must be downloaded from a link and run immediately with high privileges. The email signature looks familiar.

### 10.2. Appropriate handling

1. Linh reads and discusses email on the daily device.
2. Linh verifies the request via an agreed contact channel and checks the ticket.
3. The owner evaluates change scope, impact, and execution window.
4. The artifact enters the inspection process, is versioned, and placed in an allowed repository.
5. On the PAW, Linh opens the ticket and runbook through a managed source.
6. Linh requests the exact JIT privileges for the exact asset and profile.
7. Linh uses the approved artifact, executes it, and verifies the outcome.
8. Close privileges, sessions, and save evidence.

If the request is genuinely urgent, apply the emergency process with corresponding accountability and limits. Do not skip source and privilege verification merely because the message uses the word “urgent”.

### 10.3. Choices that break the boundary

| Choice | Problem |
|---|---|
| Opening webmail on PAW without installing a mail app | Email activity still occurs inside the administrative environment |
| Opening mail in another browser profile | Does not create an independent endpoint boundary |
| Downloading script on standard machine and copying straight to PAW | Bypasses artifact intake and inspection path |
| Retyping commands from the email | Does not verify correctness of the commands |
| Running script because the source is signed | Purpose, version, and impact have not been checked |
| Signing into mailbox with privileged account | Puts sensitive identity into an unnecessary flow |
| Assuming MFA and vault protect everything | Ignores endpoint and session control risks |
| Closing the email tab and continuing as if nothing happened | Related actions and state have not been assessed |

### 10.4. If Linh accidentally opened the file

Linh must record the action, report per procedure, and stop requesting further privileges from that PAW. Accountable teams assess the device, sessions, and artifact; handle active privileges; and decide recovery steps.

If service remediation must continue, use another eligible administrative path and device. Do not assume the suspected affected PAW is a safe place to fix both the infrastructure incident and its own incident.

## 11. Verifying the principle in operations

Test with test data and test accounts, not live malicious files, to prove controls.

| Test | What to confirm |
|---|---|
| Open mail app or configure mailbox on PAW | Application policy is enforced and logged |
| Access webmail | Blocking or restriction behavior matches design |
| Try email path inside another app | No unintended alternative paths exist |
| Use another browser profile | Does not bypass activity controls |
| Open unapproved mail file or artifact | Handled per application and file policies |
| Download script from link in support content | Does not bypass managed artifact flow |
| Transfer file from daily device | Goes only through permitted channels and checks |
| Open IdP, PAM portals, and required admin tools | Legitimate work remains supported |
| Check updates, DNS, time, and endpoint security | Access limits do not break protective dependencies |
| Access admin desktop from ineligible endpoint | Source not assumed trusted merely because destination is managed |
| Simulate PAW losing compliant state | Block or handling decision at appropriate access point |
| Tabletop/drill email incident on PAW | Communication, revocation, and recovery have owners |
| Return machine to service | Post-remediation evidence exists, not just old status |

Distinguish blocking from detection. If an action only raises an alert, reports must not describe it as prevented.

Also verify valid paths. A PAW unable to perform necessary work can drive users to create undesigned workarounds.

## 12. Evidence and accountability

### 12.1. Design records

Identify PAW owners, purpose, permitted accounts, baseline, applications, accessible services, and artifact transfer paths.

Dependencies and exceptions need accountable persons, expiration dates, or review conditions. An exception without a clear lifecycle easily becomes permanent practice.

### 12.2. Operational records

Useful information may include:

- Device and user identifiers.
- Baseline version and compliance status.
- Blocked applications or access attempts, with timestamps and outcomes.
- Ticket, artifact, version, and approved source.
- PAM request, grant, asset, and session ID.
- Loss-of-status, isolation, revocation, and recovery events.

There is no need to copy mailbox contents to prove a device attempted to access an email service. Evidence must be proportional to the goal, access-controlled, and retained per lifecycle.

### 12.3. Coordination across teams

The endpoint team manages baselines and device signals; the identity/PAM team enforces access conditions; service owners confirm work; the response team handles incident indicators.

If endpoint data fails to reach the authorization point, PAM may continue granting access from a machine no longer compliant. Coordination paths must be tested and actual latency understood.

## 13. Common mistakes

**Banning only the email app while allowing webmail.** Activity must be controlled, not just specific software.

**Using two accounts on one endpoint and calling it PAW separation.** Accounts and device boundaries solve different problems.

**Assuming all browsers are banned on a PAW.** Web admin portals may require a browser; the goal is permitted sources and functions.

**Separating email yet running commands verbatim from messages.** Technical boundaries do not replace verifying work and content.

**Creating arbitrary file-copy channels for convenience.** They can carry uninspected content onto the PAW via another route.

**Treating remote desktops as always clean regardless of source endpoint.** The controlling source is part of the administrative path.

**Closing email or scanning clean and concluding safety.** Evaluation and recovery criteria must match actual actions taken.

**Revoking one session while forgetting other states.** Grants, tokens, target sessions, and credentials may require separate handling.

## 14. Self-check

1. Why can a compromised endpoint still cause harm without obtaining a password?
2. Does using a standard account to read mail on the same PAW resolve all risks?
3. Why is a separate browser profile not equivalent to an independent device boundary?
4. How can a ticket reported by email be handled without opening a mailbox on the PAW?
5. Why does retyping a command from email not prove the command is safe?
6. What steps must a patch pass through before being used from a PAW?
7. If email was opened, which PAM states need review?
8. Is a clean scan without detections sufficient to return a PAW to service?

### Answer hints

1. Whoever controls the endpoint can abuse active sessions, tokens, or permitted actions.
2. No. Sharing an endpoint still leaves paths impacting the administrative environment.
3. It can separate app data, yet does not automatically isolate the entire OS and control path.
4. Use the daily device to receive notifications, then open the permitted work source on the PAW by reference ID.
5. Content and impact remain unverified; entry method does not change that.
6. Verify source, inspect artifact, assess and approve change, place into managed repository, then execute within scope.
7. IdP/PAM sessions, JIT grants, target sessions, and related credentials, per investigation scope.
8. Not sufficient on its own. Post-remediation criteria and evidence matching the event are required.

## Conclusion

Keeping email off the PAW reduces the introduction of untrusted content into the privileged control path. The principle must be supported by environment separation, application and service controls, workable work-intake paths, and managed artifact flows.

In PAM, a PAW must also coordinate with MFA, least privilege, JIT/JEA, vaults, session controls, and evidenced revocation. When a boundary is crossed, actual state must be assessed and trust restored before continuing to use sensitive privileges.
