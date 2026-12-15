# No MFA for PAM

## 1. Lesson objective

Privileged Access Management (PAM) concentrates capabilities that can alter systems: administering servers, retrieving secrets, initiating privileged sessions, modifying policies, and handling emergency access. Consequently, a PAM portal requiring only a password can turn into a single point of concentrated risk. If a password leaks and lacks sufficiently strong additional controls, an attacker can use the very infrastructure deployed to protect administrative accounts.

After this lesson, you should be able to:

- Recognize the "no MFA for PAM" anti-pattern, even when the organization has already enabled MFA on certain login screens.
- Distinguish multi-factor authentication, authorization, approval, and session monitoring.
- Identify human access paths requiring control and automation paths requiring dedicated identity mechanisms.
- Propose how to implement MFA alongside least privilege, JIT/JEA, vaults, credential management, and evidence retention.
- Verify enrollment, recovery, emergency access, and bypass paths before considering MFA coverage complete.

The focus is on architectural and operational pitfalls rather than configuration instructions for a specific product.

## 2. Opening scenario: a secure secrets vault behind a weak front door

An enterprise puts administrative accounts into a vault. Passwords rotate periodically, users access servers through a session broker, and sessions are recorded. The operations team assumes administrative accounts are well protected.

However, the PAM portal only requires an enterprise directory username and password. An administrator enters their credentials into a phishing site. The attacker uses that password to sign into the PAM portal, picks an asset the user is authorized to access, and launches a session.

The controls continue functioning as configured:

- The vault does not reveal passwords outside workflow.
- The broker connects only to authorized servers.
- Logs accurately record the signed-in identity.
- Policy permits that account to perform administrative operations.

The failure point lies in the assumption: "whoever enters the right password must be the administrator."

MFA adds authentication proof beyond a password, reducing the likelihood that a stolen password alone suffices to take over access. However, MFA does not automatically fix overly broad permissions, stolen sessions, or weak recovery procedures. Those issues must be addressed within the same design.

## 3. Understanding MFA properly in PAM systems

### 3.1. Two steps do not necessarily mean two factors

Authentication factors generally fall into three categories:

| Factor category | Examples | Points to watch |
|---|---|---|
| Something you know | Passwords or PINs per authentication mechanism design | Two passwords or a password plus security questions may still belong to one category |
| Something you have | Security keys, cryptographic key-holding devices, issued token generators | Registration, replacement, and revocation must be controlled |
| Something you are | Biometrics used within an appropriate authentication mechanism | Understand how the device verifies the user and how the system validates the result |

A cryptographic authenticator can combine device possession with a PIN or biometric to verify the user. Whether that mechanism meets multi-factor requirements must rest on configuration, verifiability, and actual policy; it cannot be concluded merely from labels like "passkey" or "biometric."

Two password prompts do not constitute MFA. A code sent over a channel accessible from the already compromised login session may not deliver the expected independence.

### 3.2. Authentication, authorization, and approval answer different questions

| Control | Primary question |
|---|---|
| Authentication | Who is requesting access, and is their identity proof trustworthy enough? |
| Authorization | Which actions is this identity permitted to perform on which assets? |
| Approval | Has the specific request been approved by someone with authority? |
| JIT | For what time window is the privilege granted and when is it revoked? |
| JEA or command limits | Inside an authorized session, which operations are allowed? |
| Session recording and monitoring | What did the user do, and are there signs requiring intervention? |

An approved request does not replace authentication proof for the person executing it. Conversely, passing MFA is no reason to grant all privileges or bypass approvals.

### 3.3. MFA does not mean immunity from account takeover

Effectiveness also depends on the method and full access lifecycle. OTP codes can be entered into phishing pages and relayed in real time. Push prompts can be abused via prompt bombing until a user accidentally approves. Already authenticated sessions can be hijacked if the device or session token is compromised.

Verifier-bound cryptographic mechanisms, such as proper implementations of WebAuthn/FIDO2, can resist login-spoofing attacks that OTP codes cannot. They still require proper enrollment, device management, user verification, recovery, and session protection.

Therefore, the goal must be verifiable authentication assurance for each type of privileged access, not simply adding a code-entry box.

## 4. Symptoms of the anti-pattern

This anti-pattern appears in many forms:

1. The PAM portal requires only a password.
2. MFA is enabled for regular users while PAM admin accounts are exempted.
3. The web interface has MFA, while desktop clients, APIs, or other connection endpoints accept passwords directly.
4. PAM trusts SSO assertions without checking authentication level, authentication freshness, or policies applied to the PAM app.
5. A fallback local account sits around for years accessible with just a password.
6. Users can connect directly to target hosts with old credentials bypassing the protected path.
7. Support staff are allowed to disable MFA after a weakly verified request.
8. Users can self-enroll a new factor using only a weak session or a link sent to an already compromised channel.
9. MFA is enforced once at initial login, yet sessions persist for a very long time and remain usable after offboarding or privilege revocation.
10. An automation token carrying system-wide admin privileges is used instead of human login.

Not every account lacking an MFA prompt is an error. A workload using a machine identity with short-lived credentials follows a different design than a human opening an administrative session. The mistake is failing to classify identities and allowing low-assurance paths to reach the same privileged capabilities.

### 4.1. Signals requiring investigation

The following answers are insufficient to prove MFA is thoroughly implemented:

- "The company's SSO system supports MFA."
- "Users must connect to VPN first."
- "PAM sits on the internal network so a second factor isn't needed."
- "Passwords are very long and rotated daily."
- "All sessions are video-recorded."
- "There are only a few exception accounts."
- "This API is internal-only."

Follow-up questions must ask: which policy is enforced, on which access paths, for which identities, and where is the evidence that bypass paths are denied?

## 5. Why missing MFA is especially dangerous for PAM

### 5.1. One authentication can unlock many capabilities

PAM is not just a password store. Depending on role, a user may be able to:

- Launch brokered SSH or RDP sessions.
- View, check out, or issue credentials.
- Alter policies and asset scopes.
- Add connectors, identities, or authentication methods.
- Manage approval rights and emergency access privileges.
- Change session recording, log shipping, or evidence export settings.

Impact depends on effective permissions. An account limited to narrow sessions does not carry the same blast radius as a vault admin account. Yet both require protection commensurate with the capabilities they can exercise.

### 5.2. Typical attack paths

| Initial condition | Potential outcome with password-only | Controls needed in coordination |
|---|---|---|
| Password exposed via phishing | Attacker logs in as legitimate user | Appropriate MFA, device protection, anomalous login detection |
| Password reused on another service | Credential stuffing leads to PAM access | Unique passwords, login controls, MFA, and alerting |
| Vendor account still active | Person with no remaining assignment keeps using privileges | Expiration dates, offboarding, least privilege, MFA |
| Fallback local account compromised | Bypasses organization's SSO policy | Local account governance and emergency workflow |
| Session token stolen | Attacker uses an already MFA-authenticated session | Token protection, session lifetimes, revocation, and action-based step-up |
| Helpdesk tricked into resetting factor | Attacker registers their own factor | Independent recovery verification, separation of duties, alerting |

MFA closes certain identity-takeover paths; it does not eliminate all conditions leading to unauthorized access.

### 5.3. Session recording does not replace prevention

Logs and session recordings assist investigation, detection, and evidence collection. They do not guarantee harmful actions are stopped before happening. If an attacker receives an authorized session with sufficient rights, a sensitive change can complete before monitors respond.

Good design combines prevention, detection, blast-radius containment, and recovery capability.

## 6. Where to place MFA to avoid "enforced in one place, exposed elsewhere"

### 6.1. Trace the access path end-to-end

A human access path can be illustrated as follows:

```mermaid
flowchart LR
    U[Administrator] --> I[IdP and authentication policy]
    I --> P[PAM portal or client]
    P --> A[Authorization and approval]
    A --> J[JIT grant or bounded session]
    J --> B[Broker and target system]
    P --> E[Auth and access decision logs]
    A --> E
    B --> E
```

The diagram depicts only a typical path. When designing, inventory paths that bypass it: local accounts, CLI, APIs, emergency accounts, direct connections to target hosts, and factor-reset procedures.

Users do not necessarily have to enter a second factor at every hop. A federated identity architecture can convey sufficiently strong authentication proof from the IdP to PAM. What matters is that PAM receives and properly validates the proof, issuer, audience, validity, and required assurance attributes per supported protocol.

### 6.2. SSO having MFA is insufficient if app policies mismatch

Answer these questions using tests and logs:

- Is the PAM application covered by an MFA-enforcing policy?
- Are administrative groups, vendors, and new accounts included?
- Are there network, device, or group exemptions users could exploit?
- Can an old IdP session be used to sign into PAM without meeting freshness requirements?
- Does PAM validate the authentication context required by policy?
- Do local logins or alternate endpoints bypass the IdP?
- How does revocation at the IdP affect running PAM sessions and target host sessions?

Claim names and meanings, authentication context representation, and step-up capabilities depend on protocols and products. Do not treat every claim containing the word "MFA" as equivalent proof.

### 6.3. Administering the PAM platform demands commensurate assurance

Actions such as adding administrators, changing access policies, disabling session recording, or altering IdP configurations can affect numerous assets. They should be treated as a distinct class of sensitive actions.

Beyond initial MFA, organizations may require sufficiently fresh re-authentication, independent approval, time limits, managed admin workstations, or separation of duties. Specific choices depend on threat models and system capabilities; do not impose a single fixed timeout across every environment.

## 7. Selecting authentication methods by risk

| Method | Primary value | Limitations to address |
|---|---|---|
| OTP codes from authenticator app or hardware token | Adds possession proof beyond password in proper designs | Codes can be phished and relayed; protect seed, enrollment, and recovery |
| Push with context display or number matching | Helps users distinguish legitimate requests from unexpected ones | Does not inherently defeat all phishing; device and approval flow can still be attacked |
| Codes sent via phone/SMS | Can add control under certain conditions | Relies on telecom channels, number-porting risks, and channel reachability |
| Verifier-bound cryptographic mechanisms | Can increase resistance against verifier spoofing | Must check configuration, user verification, key lifecycle, and recovery paths |
| Backup codes | Supports recovery when primary factor is lost | Sensitive secrets that can be stolen and used if poorly stored |

For highly sensitive privileges, prioritize phishing-resistant mechanisms aligned with deployment capabilities and threat models. If weaker methods remain available as fallback paths, they can determine the actual assurance floor of the entire account.

Selection criteria include:

- Resistance to phishing and proof relaying.
- Degree of key binding to the device and user-verification mechanism.
- Enterprise-managed devices versus personal devices.
- Provisioning, backup, revocation, and replacement capabilities.
- Operational environment: online, air-gapped, on-call shifts, or special locations.
- Handling contractors and users without corporate devices.
- User support without creating permanent exemptions.

User experience directly impacts security. If workflows repeatedly prompt admins without clear context, they may approve prompts mechanically or seek bypasses. Prompt frequency should align with risk and session state rather than simply increasing prompt volume.

## 8. Enrollment and recovery are part of the MFA system

### 8.1. First-factor enrollment

Anyone enrolling a factor must be verified before binding it to a privileged identity. If anyone knowing the password can enroll the first factor after account creation, the pre-enrollment window can become an account-takeover window.

A workflow can include identity verification per organizational policy, controlled provisioning channels, activation deadlines, and restricted privileges prior to completing enrollment. Invited accounts not yet enrolled must be tracked rather than left sitting in admin groups.

### 8.2. Adding or replacing factors

Adding a new factor is a sensitive action: it can grant sign-in capability to another device.

Controls needed:

- Current authentication proof and proof freshness.
- Additional verification when changes originate from risky environments.
- Notifications to pre-established channels.
- Logs of requester, processor, replaced factor, and timestamp.
- Revocation of old factors when lost, stolen, or no longer permitted.
- Review of existing sessions depending on the reason for change.

Notifications are a detective control, not a substitute for pre-change verification.

### 8.3. Recovery when a device is lost

Recovery must not be reduced to "call the helpdesk and read your employee ID." Such details may be known beforehand or harvested.

Recovery workflows require verification commensurate with the capabilities of the account being restored. High-privilege accounts may need independent verification, an approver separate from the executor, and limited validity windows for temporary workarounds.

When device compromise is suspected, issuing a new factor alone is insufficient. Evaluate revoking sessions, related keys or tokens, and reviewing privileged actions already taken.

### 8.4. Avoid recovery weakening the primary method

An account protected by a phishing-resistant security key that can be reset via an email channel open on a compromised machine still carries risk from that reset channel. Assurance must be evaluated end-to-end from enrollment to recovery, not solely at the daily login prompt.

## 9. Emergency access: exceptions must be designed upfront

IdPs, networks, or authentication services can fail. PAM still needs to support infrastructure recovery in anticipated scenarios.

The solution is not an "emergency" account whose password is known to many people and used routinely. A break-glass process is needed with an owner, activation criteria, and verifiability.

Depending on architecture, emergency designs can use independent authentication methods, sealed or controlled-issuance credentials, split custody of recovery material, and restricted access paths. Some situations require exception paths with non-standard authentication; those exceptions must be explicit decisions, never quietly expanded into routine logins.

At minimum, define:

1. Which incidents allow activation and who decides.
2. Which identities, assets, and capabilities are granted in that scenario.
3. How requesters are verified when primary authentication systems are down.
4. How notifications are sent, justifications logged, and evidence reconciled.
5. Access duration, termination procedures, and session revocation.
6. Which credentials, factors, or recovery materials must be replaced after use.
7. How drills prove the mechanism actually works.

If a single outage knocks out PAM, the IdP, authentication devices, and every recovery option simultaneously, the design fails availability goals. Conversely, if the emergency path stays perpetually open with minimal oversight, it can nullify routine MFA policies.

## 10. Service accounts and automation do not use human-style MFA

A pipeline, agent, or service cannot perform interactive MFA the way a human approves a login. Attaching a phone to a pipeline and having an on-call engineer tap approve is not a sustainable machine-identity design.

Separate two distinct layers:

| Access layer | Protections to consider |
|---|---|
| Humans logging in or administering pipelines | MFA, authorization, approvals, and appropriate device protection |
| Pipelines or services calling PAM | Workload identity, certificates, or supported cryptographic mechanisms; short-lived credentials and least privilege |
| Humans provisioning or changing machine identity configs | Privileged admin controls, sufficiently strong auth, and change evidence |
| Bootstrap tokens or secrets still required | Scope limits, storage location, lifetimes, rotation, and revocation capability |

Do not let a human choose "log in as service" to skip MFA. Machine identities must be bound to authorized workloads or environments, with visibility into who can deploy, edit configs, or use them.

A long-lived token carrying vault-wide admin rights remains a separate problem even if an API does not support interactive MFA. The fix is redesigning permissions, identities, and token lifecycles—not merely adding the API to an MFA exemption list.

## 11. Policy design example

Suppose an organization has three groups:

- Operations staff opening admin sessions per approved requests.
- PAM platform admins modifying policies.
- Vendors accessing specific assets during support windows.

A design matrix could look like:

| Request type | Authentication and conditions | Granted rights | Evidence |
|---|---|---|---|
| Routine operations session | User authentication at sufficient assurance, meeting freshness rules | Asset and duration per approved request | Identity, policy decision, request, and session ID |
| PAM policy change | Auth mechanism suited for platform admin rights; step-up when required | Task-bounded administrative capabilities | Before/after diff, actor, and approval if applicable |
| Vendor session | MFA per vendor policy; active account validity | Only assigned assets, protocols, and support window | Organization, sponsor, support ticket, and session recording |
| Workload secret retrieval | Machine auth bound to workload | Only needed secrets and operations | Workload identity, issuance decision, and expiration |
| Emergency access | Pre-approved emergency mechanism | Minimal recovery scope | Activation reason, participants, and post-audit results |

This is an architectural example, not loadable configuration syntax for a product.

### 11.1. Illustrative decision flow

```text
When a human requests a privileged action:
    Verify identity and session validity.
    Determine required assurance level and freshness for the action.
    If proof is insufficient:
        Require step-up authentication or deny per policy.
    Check authorization for the asset and action.
    Check approvals and required operational conditions.
    Grant capability with explicit scope and duration.
    Log decision and correlate to session or request.

When a workload requests a secret:
    Apply the corresponding machine-identity policy.
    Never fall back to human login to bypass MFA conditions.
```

Specific technical sequencing can differ, yet one control must never be skipped just because another succeeded. Each decision should generate evidence sufficient to explain why access was allowed or denied.

### 11.2. When the MFA service is unavailable

Define outage behavior beforehand:

- Routine access must not silently degrade to password-only.
- Running sessions are handled per agreed risk and availability policies.
- Emergency paths open only under designed conditions.
- Degraded states and every exception usage are logged.

Do not conclude "fail-closed everywhere" or "always allow to maintain operations" without analyzing the systems needing recovery. Security and availability goals must be solved jointly through architecture and concrete drills.

## 12. Deploying where MFA is currently missing

### 12.1. Map access paths and capabilities

Start with a list of what actually exists:

- Portals, clients, CLIs, APIs, and broker endpoints.
- SSO, local accounts, and platform admin accounts.
- Vendor accounts, temporary accounts, and unenrolled accounts.
- Recovery methods, break-glass accounts, and technical support paths.
- Target host credentials still allowing direct login.
- Machine identities and tokens capable of granting privileged capabilities.

For each path, record owner, authentication method, permission scope, session lifetime, exceptions, and test evidence. Do not merely count accounts.

### 12.2. Prepare recovery options before tightening policies

Verify test accounts, on-call responders, backup devices, and how to regain access if misconfigured. Pay special attention to mutual dependencies between IdP and PAM admin privileges.

Rollback plans must restrict executors and duration to avoid reverting to a permanent password-only gap. Emergency policy overrides must also be logged.

### 12.3. Pilot with representative flows

Pick a representative group: routine ops, PAM admins, vendors, and after-hours on-call. Test both allow and deny cases, enrollment, factor replacement, and recovery.

The pilot's goal is uncovering coverage gaps or operational failures. A single successful login does not prove the entire system is ready.

### 12.4. Enforce and narrow legacy paths

Once flows are verified, roll out according to plan with clear owners. Remove unneeded exemptions, close legacy login methods per design, and audit inactive accounts.

Remaining exceptions need justification, owner, scope, compensating controls, and review or expiry dates. Logging an exception in a tracking sheet does not make the risk acceptable; an authorized owner must decide based on concrete evidence.

## 13. Monitoring and evidence retention

### 13.1. Events to observe

- Successful and failed logins by method and access path.
- MFA or step-up challenge decisions and outcomes.
- Factor additions, removals, replacements, and recoveries.
- Exception creations or extensions.
- Usage of local accounts and emergency accounts.
- Changes to authentication policies or IdP configurations.
- Grants, revocations, and usage of privileged sessions.
- Mismatches between authentication, approval requests, and accessed assets.

Never write passwords, OTP codes, seeds, backup codes, or session tokens into logs as "evidence." Device, network, and user metadata must also be protected with appropriate access controls.

### 13.2. Simplified event example

```json
{
  "eventType": "PRIVILEGED_SESSION_REQUEST",
  "actorId": "operator-024",
  "assetId": "app-host-07",
  "requestId": "REQ-DEMO-184",
  "authenticationContext": "ORG_PRIVILEGED_POLICY",
  "authenticationFreshnessSatisfied": true,
  "authorizationDecision": "ALLOW",
  "approvalSatisfied": true,
  "decision": "ALLOW",
  "sessionId": "SESSION-DEMO-910"
}
```

This is an illustrative schema with dummy values. A log entry stating "MFA succeeded" is only one piece of evidence. Cross-check the issuing source, policy decision, and actual session; never trust a client-supplied claim value.

### 13.3. Useful metrics

| Metric | Interpretation and limitations |
|---|---|
| Percentage of privileged human identities enrolled | Must state which groups form the denominator; does not yet prove every path enforces MFA |
| Percentage of privileged requests meeting auth policy | Reflects actual access; must separate humans and workloads |
| Count of unresolved password-only paths | Surfaces bypass routes instead of only counting enrolled users |
| Count of overdue or ownerless exceptions | Reflects exception governance quality |
| Count of anomalous factor changes or recoveries | Aids detecting account takeover via authentication lifecycle |
| Emergency drill results | Proves recovery capability under tested conditions |

For instance, "100% of admins enrolled in MFA" can be true while hiding an API or local account permitting password-only access. Reporting should cover identities, access paths, and actions together.

## 14. Exercise: proving MFA is effective

This exercise is intended for authorized test environments without using production credentials or assets. It can be performed by analyzing mock configs and logs if no PAM lab is available.

### 14.1. Inputs

Suppose there are:

- An operations identity allowed to access only lab servers.
- A PAM configuration admin identity.
- A time-bound vendor account.
- A workload permitted to read only one test secret.
- A documented recovery workflow and break-glass path.

Build a table for each path listing: endpoint, identity type, required assurance level, permission scope, duration, and evidence source.

### 14.2. Test cases

| Test case | Expected observation |
|---|---|
| Enter valid password without completing MFA | Receives no privileged capability under standard policy |
| Sign in via MFA without asset authorization | Denied by authorization |
| Authorized yet missing mandatory approval | Cannot open session |
| Use stale authenticated session for sensitive action | Prompts re-authentication or denies per defined policy |
| Sign in via local path or alternate client | No undesigned bypass path appears |
| Expired vendor account | Denied even when authentication factor remains valid |
| Replace factor without meeting verification rules | Denied and logged |
| Revoke identity or session | Actual behavior matches published revocation policy |
| Primary auth service disrupted during drill | Routine and emergency access behave as designed |
| Workload accesses out-of-scope secret | Denied even when machine authentication succeeds |

If a product lacks support for a designed condition, clearly document the gap and remediation plan. Never mark a test as passing by rewriting the test name.

### 14.3. Deliverables

1. Map of access paths, including local accounts, APIs, and recovery.
2. Matrix of identities, permissions, and assurance levels.
3. Actual outcomes, timestamps, and request IDs or session IDs per case.
4. List of uncovered paths, accountable owners, and remediation directions.
5. Proof that logs contain no authentication secrets.

Pass criteria require proving policy enforcement across identified paths and stating remaining limitations. A screenshot saying "MFA enabled" cannot replace these results.

## 15. If PAM is discovered being exploited due to missing MFA

When signs of account takeover appear, enabling MFA is part of long-term remediation, not the sole action to close the incident.

Response workflows should coordinate:

- Identify potentially affected identities, sessions, assets, and credentials.
- Block unauthorized access by locking, revoking sessions, or restricting rights per response plan.
- Preserve authentication logs, approvals, session recordings, and policy change history.
- Inspect newly added factors, new accounts, tokens, and attacker-created exceptions.
- Rotate potentially exposed credentials while managing dependencies to avoid cascading failures.
- Investigate actions on target hosts, including those bypassing PAM.
- Verify devices and recovery paths before restoring accounts.
- Re-test access paths after configuration fixes.

Revocation at the IdP does not always immediately terminate PAM sessions or sessions to target hosts; verify actual behavior and remediate layer by layer. Credentials extracted from a vault may also remain valid until replaced or revoked.

## 16. Common misconceptions

| Misconception | More accurate assessment |
|---|---|
| Having a vault means no MFA needed | Vaults protect secrets; you must still verify who is authorized to use them |
| VPN is enough | Must know what VPN authenticates, who can enter, and what other paths PAM exposes |
| Having SSO means PAM has MFA | Must check applied policies, authentication contexts, and local paths |
| Passing MFA grants admin rights | Permissions, approvals, JIT, and session limits remain separate decisions |
| Prompting MFA repeatedly is always safer | Must balance freshness, risk, context, and user behavior |
| Every account must tap push prompts | Machine identities need dedicated authentication mechanisms and lifecycles |
| Emergency accounts may skip all controls | Must have activation rules, compensating controls, evidence, and post-audit |
| MFA enabled means no session protection needed | Authenticated tokens and devices can still be compromised |
| 100% enrollment means completion | Must prove access paths, actions, and factor lifecycle |

## 17. Self-check questions

1. A portal enforces MFA, yet an admin API accepts long-lived tokens belonging to the same user. What must be inspected before assessing coverage?
2. Why could a request approved by a manager still be executed by an attacker?
3. An account uses a security key, yet recovery relies solely on an email inbox open on a compromised machine. Where is the weakness?
4. How do you distinguish workload API access from humans using machine identities to dodge MFA?
5. When the IdP goes down, what evidence proves the emergency path remained controlled?
6. Why must target-host sessions be checked after revoking a session at the IdP?
7. What else should an organization report besides the percentage of users enrolled in MFA?

## 18. Key takeaways

No MFA for PAM is an anti-pattern because weak proof at the front gate can unlock extensive administrative capabilities. Remediation must cover all human access paths, sensitive operations, enrollment, recovery, and emergency access.

MFA delivers value when paired with least privilege, time-bound grants, action limits, vaults, credential management, session protection, and evidence retention. Success is proven by enforcement outcomes and bypass testing, not merely an enabled toggle.
