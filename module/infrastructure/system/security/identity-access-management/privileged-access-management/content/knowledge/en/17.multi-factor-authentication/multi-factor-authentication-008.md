# Vendor MFA in Privileged Access Management

## 1. What Does MFA for Vendor Users Solve?

**Vendor** in this lesson refers to a supplier, support partner, or third party whose personnel need privileged access to the organization's resources. Examples include maintenance engineers diagnosing network devices, supporting production applications, or troubleshooting databases.

**Vendor MFA** covers how third-party users perform multi-factor authentication, how the organization receives that evidence, and how the outcome is used inside PAM.

A vendor stating "MFA is enabled" does not yet answer key questions:

- Which accounts and which login flows does MFA apply to?
- Do individual engineers have separate identities or share an account?
- Do primary, fallback, and recovery methods meet requirements?
- Can PAM receive and verify appropriate evidence?
- Is the evidence still fresh enough when opening a privileged session?
- When an engineer leaves, loses a device, or finishes a contract, can the organization stop access promptly?

The goal is maintaining individual accountability and access control across organizational boundaries. MFA must be combined with account inventory, least privilege, JIT/JEA, vaulting, session management, and audit evidence.

## 2. Trust Boundaries and Responsibilities

A flow typically involves at least three parties:

1. **The resource-owning organization** decides who can access targets, with what permissions, and under what conditions.
2. **The vendor** manages personnel, devices, an identity source, or part of the authentication workflow.
3. **PAM and related components** enforce policy, provision sessions, and correlate evidence.

If the vendor operates the IdP, the organization is trusting an external authentication source within a defined scope. That does not mean the vendor holds authority to self-grant entitlements to any organizational resource.

| Item | Responsibility to Define |
|---|---|
| Confirming engineer belongs to vendor | Vendor and agreed onboarding workflow |
| Accepting individual into support scope | Organization's owner or sponsor |
| Enrolling and recovering authenticators | Authenticator-managing party, using accepted mechanisms |
| Issuing authentication outcomes | Corresponding identity source or authentication service |
| Accepting MFA methods for PAM | Resource-owning organization |
| Granting target, role, and duration | Organization's policy and authority |
| Recording sessions and target activity | Components within respective control scopes |
| Reporting departure or device loss | Vendor per coordinated procedure |
| Revoking privileges and sessions in PAM | Organization and its enforcement systems |

The responsibility matrix must tie to an operable process. If each party assumes the other will lock the account, someone whose assignment has ended may retain privileges.

The organization must be able to stop granting access within its own scope without waiting for the vendor to finish all actions on their IdP.

## 3. Individual Identity Before Discussing Authentication Factors

### 3.1. Every Engineer Must Be Distinguishable

Shared accounts like `vendor-support` undermine attribution. If multiple people share a password and an OTP-receiving phone, MFA logs only prove the shared account passed authentication; they do not identify which individual acted.

A third-party user profile should correlate:

~~~text
Individual identity
  -> vendor and accountable contact
  -> sponsor inside the organization
  -> contract or assignment scope
  -> granted entitlements
  -> requests, sessions, and activity.
~~~

The target account may still be a technical account due to platform limits. In that case, PAM must maintain the link from the individual requester to the target account rather than using a shared account as the sole identity.

### 3.2. Do Not Rely Solely on Email as a Stable Identifier

Emails can change, be recycled, or be aliases. In federation, use identifiers per platform and issuer mechanisms to avoid colliding users across different trust domains.

Having an email address under a vendor domain does not by itself prove:

- The individual still works for the vendor.
- The individual holds a valid support assignment.
- The account completed appropriate MFA.
- The person is permitted onto the requested target.

Approved support rosters and privilege lifecycles must still be managed.

### 3.3. Subcontractors and Personnel Changes

If a vendor uses subcontractors, know who actually receives access. Do not automatically extend privileges to all vendor partners solely from trusting an initial organization.

When replacing an engineer, create or update appropriate identity relationships and evaluate permissions for the new person. Do not hand the departing person's authenticator and personal account to the replacement to keep history intact.

## 4. Usable MFA Models

### 4.1. Organization Manages Identities and MFA

The organization issues separate accounts for each engineer and controls authentication methods.

Advantages can include tighter control over policies, enrollment, recovery, and evidence. In return, the organization must manage non-employee account lifecycles, support devices, and prevent stale accounts.

Organization-issued accounts still need sponsors and expiration dates. Controlling the identity does not automatically make access need perpetually valid.

### 4.2. Federation with the Vendor's IdP

The engineer authenticates at the vendor's IdP. PAM or an intermediary system accepts the outcome via a trusted federation configuration.

This model must clarify:

- Which issuers are trusted.
- Which set of subjects is accepted.
- Which evidence indicates authentication method and timestamp.
- Which flows may use fallbacks.
- Who manages enrollment and recovery.
- How changes or incidents affecting trust levels are communicated.

A validly signed result proves the issuer generated the message and it was not altered under the checked mechanism. It does not prove the issuer's MFA procedures are properly designed and operated.

Therefore, trust configuration must accompany behavior verification and coordinated accountability.

### 4.3. Federation Combined with Organization-Controlled Step-Up

The organization can use vendor identities while requiring an additional policy-compliant authentication step before opening sensitive sessions.

This capability depends on the platform and identity binding. Ensure the extra step belongs to the exact user and exact request rather than creating two unlinked accounts.

Entering passwords twice across two systems still uses only something you know. Do not call it MFA merely because there are two login screens.

Hybrid models must also weigh user experience, recovery, and evidence. More prompts do not automatically equate to higher assurance.

## 5. Defining Accepted MFA Profiles

### 5.1. Profiles Must Describe Properties

A profile for vendor users can specify:

- Accepted authentication methods or properties.
- Authenticator user verification requirements where applicable.
- Evidence freshness at session launch time.
- Conditions for SSO reuse.
- Fallback methods and scenarios where they are prohibited.
- Enrollment, device replacement, and recovery conditions.
- Behavior when mandatory attributes cannot be verified.

Do not merely write "vendors must have MFA" and let each party interpret it differently.

### 5.2. Distinguishing Methods

Passwords combined with OTP add a factor, yet standard OTP flows can be phished to surrender codes. Push notifications can be approved by mistake or abused with unsolicited floods.

Clear contextual details and matching mechanisms can reduce some risks. They do not automatically turn every push flow into a protocol-level phishing-resistant method.

Some public-key mechanisms bind responses to a valid verifier. When used, inspect actual properties, configuration, and user verification requirements. Do not infer from a "passkey" or "security key" label that all usages share identical characteristics.

If keys or passkeys sync, procedures protecting the sync account, adding devices, and recovery also affect the trust boundary.

### 5.3. Fallbacks Are Part of the Profile

A strong primary flow can be degraded if users can easily switch to a non-compliant fallback method.

Inspect scenarios such as:

- Selecting another method on the login screen.
- Using recovery codes.
- Having helpdesk reset MFA.
- Adding a new authenticator.
- Recovering the account after losing a device.
- Using another intermediary IdP.

If a case fails the profile yet is permitted under an exception, the record must accurately note the exception. Never report it as satisfying the normal profile.

## 6. Onboarding and Enrolling Vendor Users

An onboarding workflow can include:

1. Owner confirms support need and sponsor.
2. Verify individual and relationship to vendor per agreed procedure.
3. Create or link the right person's identity.
4. Check authentication source and applicable MFA profile.
5. Enroll authenticator per authority.
6. Grant narrow, appropriately time-bounded entitlements.
7. Test a representative access flow and related evidence.

Receiving an email requesting enrollment does not prove the sender has authority to add engineers into support scope. When verification is needed, use contact channels established through organizational procedures.

Do not ask users to send OTPs, recovery codes, or private keys to administrators to "verify MFA". Verification must rely on authentication outcomes and system capabilities, never collecting authenticator secrets.

If the organization issues authentication devices, maintain issuance, revocation, loss, and backup-key records. If the vendor manages devices, agree on equivalent conditions and how necessary evidence is provided.

## 7. Accepting MFA Evidence via Federation

### 7.1. Protocol-Compliant Message Verification

PAM or the receiving component must verify per supported protocol and integration. Items requiring proper handling include issuer, audience, integrity, expiration, subject, and binding to the authentication request.

Do not accept a browser-asserted flag like `vendor_mfa=true` as sufficient grounds.

If an intermediary component exists, understand which data it verifies and how it forwards evidence. Checking only the final hop without knowing data semantics from prior hops can create misplaced trust.

### 7.2. Understanding Method and Assurance Semantics

Method names or codes may differ across systems. An explicit mapping is needed: which evidence from which source satisfies which PAM profile.

A generic label like "MFA" may not indicate which method the user used, whether user verification occurred, or whether a fallback was used.

If necessary information is not emitted or not checked by PAM, treat it as a gap to resolve. Do not inject a default value so every session looks compliant.

### 7.3. Checking Freshness

A newly issued token or message may rest on an old SSO session. Issuance time does not automatically equal the time the user just performed MFA.

Understand which data field reflects the relevant authentication event and how the issuer populates it. If policy requires fresh authentication, test flow behavior rather than only outbound parameters.

When freshness cannot be verified, the system may need supported step-up or deny normal-flow issuance. Do not default to treating timestamp-less evidence as always fresh.

### 7.4. Trust Changes Need an Owner

Rotating signing keys, changing IdPs, altering attribute mappings, or modifying vendor MFA policies can affect how the organization accepts evidence.

Assign an owner, update workflow, and capability to detect unexpected changes. Do not widen trust to every tenant, issuer, or user group merely to fix an uncategorized federation error.

## 8. Vendor Privileged Access Flow

~~~mermaid
sequenceDiagram
    participant U as Vendor engineer
    participant I as Authentication source
    participant P as Organization PAM
    participant O as Owner or approver
    participant G as Gateway
    participant T as Target
    U->>P: Request target, role, and window
    P->>P: Verify onboarded identity and entitlement
    P->>O: Request approval if required by policy
    O-->>P: Scoped decision
    P->>I: Authenticate or step-up per integration
    I->>U: MFA interaction
    U->>I: Complete interaction
    I-->>P: Authentication outcome
    P->>P: Verify evidence and current conditions
    P->>G: Bounded session launch permission
    G->>T: Connect using managed account
    G-->>P: Session result and evidence identifiers
~~~

The order of approval and authentication may vary by architecture. Constraints to preserve:

- The subject receiving privileges is clearly identified.
- Passing MFA does not bypass entitlement or approval.
- Decisions bind to appropriate target, role, and time.
- Conditions are checked before privileges can be used.
- The gateway does not become a path to arbitrary targets.
- Target activity can be linked back to the vendor user.

Even if the organization trusts vendor-performed MFA, it must retain access decision authority. An engineer authenticating successfully at the vendor does not automatically become a member of production admin groups.

## 9. Combining with Least Privilege, JIT/JEA, and Vault

### 9.1. MFA Authenticates; Roles Bound Tasks

A `support` role may be broader than the actual task. Inspect effective permissions: what data can be viewed, what modified, which shell or tools opened, and whether other accounts or secrets can be fetched.

A vendor account with MFA can still cause major impact if given full rights on many targets. Scope must align with tasks and target-side enforcement capabilities.

JEA can restrict tasks if the platform supports it and configuration is verified. A note saying "diagnostics only" creates no technical boundary.

### 9.2. JIT Reduces Privilege Holding Duration

Account lifetimes, entitlements, approvals, launch permissions, and sessions can differ. Design coordination rather than setting only a contract end date.

For example, an engineer's account may exist for the partnership duration while production access activates per task. After the window closes, sessions must no longer be issued from expired temporary entitlements.

Extensions must be handled per policy. Fresh MFA does not automatically extend approvals or support windows.

### 9.3. Vault and Target Credentials

The gateway can use credentials from the vault so engineers do not need to know secrets. This reduces exposure, yet gateway permissions and paths using target accounts still require control.

If a vendor checks out a secret, MFA at checkout time does not prove every subsequent use of that secret was reauthenticated.

When the need ends, handle credentials by type and dependencies: revoke grants, expire temporary credentials, rotate, or apply other appropriate measures. Do not automatically rotate a credential shared with services without evaluating impact.

## 10. Example: Vendor Engineer Supporting a Production Server

### 10.1. Context and Illustrative Policy

Engineer Mai from Vendor A needs to diagnose `app-prod-a`. The organization's sponsor confirms identity, assignment, and scope.

Assume the system supports a vetted diagnostic role and a gateway capable of recording per the scenario's requirements.

Illustrative policy:

- Only Mai receives privileges under this request.
- Only `app-prod-a` and the diagnostic role are granted.
- Work window is 20:00 to 20:30 UTC+07:00.
- MFA evidence used to open the session is no older than 5 minutes.
- No credential export and no unapproved data transfer channels.
- Session duration cannot exceed window end.
- Reconnects must be checked against current policy.

Time values serve the example only. Deployments need policies fitted to their environment.

### 10.2. Evaluating MFA from Vendor

Mai authenticates at the vendor's IdP. PAM receives a valid message yet sees only results based on an old session, unable to verify sufficiently fresh MFA evidence.

Reauthentication via a supported mechanism or organization-controlled step-up may be required. If there is no compliant way to satisfy it, the request is ineligible under normal flows.

Do not alter mappings to "always MFA passed" to work around missing data. If the job truly requires an exception, it must go through separate exception authority and conditions.

### 10.3. Opening the Session

Once evidence passes, PAM re-checks entitlement, approval, and window. Session launch permission binds to Mai, target, and granted role.

The gateway verifies the target, retrieves credentials per privilege, and opens the session. Logs must correlate the authentication event with request, grant, gateway session, and target account.

If Mai switches to another server or needs configuration-editing permissions, that is a scope change. Successful MFA does not validate that change on its own.

### 10.4. Termination and Reconnect

If connectivity drops at 20:20, resuming does not create a new 30-minute window. Defined limits still apply.

At 20:30, the system handles privileges and sessions per design. If the gateway disconnected while target state remains unconfirmed, accurately record the pending piece.

After work finishes, the sponsor and relevant procedures handle temporary privileges, evidence, and remaining items. Closing a ticket does not prove credentials, tokens, and all sessions have expired.

## 11. Vendor Devices and Session Hijacking Potential

MFA helps reduce certain identity-hijacking risks, yet does not automatically protect every activity on an already-compromised endpoint.

Vendor devices may run inappropriate software, be lost, or expose displayed content and session data. Controls suited to environmental capabilities may include:

- Accepted device posture or access environment conditions.
- Organization-controlled administrative workspaces.
- Clipboard, file transfer, or auxiliary channel restrictions as needed.
- Not revealing target credentials.
- Time-bounded sessions and intervention mechanisms.
- Activity and anomalous behavior monitoring.

A remote workspace does not eliminate all endpoint risks. Users can still view or type data via the client; protection levels must be assessed realistically.

Cookies, tokens, and launch permissions after MFA also need protection. If an artifact lets someone continue access when stolen, initial MFA does not prevent reuse of that artifact.

Do not place tokens, sensitive resume links, or credentials into logs and tickets unnecessarily.

## 12. Lost Devices, Method Changes, and Recovery

### 12.1. Identifying Who Has Authority to Act

If the vendor manages authenticators, the organization's helpdesk may lack permission to reset at the vendor's IdP. Conversely, the vendor has no unilateral authority to waive the organization's PAM conditions.

Coordinated workflows must define who verifies identity, who executes changes, and who decides return to access.

A request from a self-declared phone number or email is insufficient to waive MFA. Use established workflows and verification sources, especially when requests are urgent.

### 12.2. Handling Access Pending Verification

Depending on the scenario and policy, new provisioning may need to be blocked or related sessions within the organization's scope handled while the vendor investigates the lost device.

Distinguish:

- Locking or replacing the authenticator.
- Locking the source account.
- Revoking privileges in PAM.
- Invalidating tokens or cookies.
- Terminating gateway sessions.
- Confirming results at targets.

An MFA reset action does not automatically perform all remaining actions.

### 12.3. Fallback Methods

Fallback methods meeting the defined profile may exist. Issuing and storing them must preserve individual accountability and revocation capability.

Do not share recovery codes across an entire support team to avoid disruption. If a fallback method is weaker than required, follow exception policy rather than treating it as equivalent.

After recovery, inspect change history and related access. If spoofing indicators exist, the user signing in successfully again is not enough to close the incident.

## 13. Vendor Leaving Project, Staff Turnover, or Incidents

### 13.1. Event-Driven Revocation

Events to incorporate into the privilege lifecycle include:

- Engineer leaving or changing roles.
- End of assignment, contract, or subcontractor relationship.
- Lost device or suspected account exposure.
- Vendor changing IdP, MFA methods, or recovery workflows.
- Discovery of an incident potentially impacting the vendor's trust domain.

Notification timelines and channels must be agreed upon per organizational need. Do not rely solely on "checking at the next review cycle".

### 13.2. Revocation Within the Organization's Scope

A plan may need:

~~~text
Stop accepting or provisioning anew for the affected subject.
Revoke entitlements and scoped grants.
Invalidate unused session launch permissions.
Handle related system tokens, cookies, and sessions.
Disconnect or terminate gateway sessions per authority.
Verify target state within supported scope.
Handle credentials at risk of out-of-band use.
Preserve evidence and remaining pending items.
~~~

Signing out of the vendor's IdP does not prove all application and PAM sessions have lost validity. Target systems can have independent lifecycles.

If the vendor's authentication source is suspected compromised, merely asking the vendor to re-issue MFA evidence may not address the degraded trust boundary. Assess scope and decide evidence acceptance per incident response workflows.

### 13.3. Do Not Merge Human Activity with Workloads

A vendor may have both interactive engineers and automated integration services. Inventory the two separately.

A workload does not perform interactive MFA like a human, yet still needs machine identity, narrow permissions, managed credentials, and appropriate evidence. Do not use an engineer account with shared OTP codes to run long-term automation.

## 14. MFA Service Outages and Emergency Paths

Define behavior when the IdP, MFA service, or federation integration is down:

- Can new sessions be issued from existing evidence, and under what limits?
- Which conditions apply to already-active sessions?
- How are reconnects or privilege elevations handled?
- When may an authorized emergency route be used?
- Who is accountable for decisions and post-audit?

Do not default to halting every session immediately or letting every new request drop MFA. Behavior must rely on policy and each flow's enforcement capability.

If break-glass exists for vendor support, that route needs an accountable identity, narrow scope, time limit, and evidence suited to incident conditions. Another execution model may be needed by design, such as an organization operator executing tasks in a supervised support workflow.

Afterward, handle temporary privileges, credentials, and exceptions. Sessions opened under exceptions must never be recorded as "MFA passed" if corresponding evidence does not actually exist.

## 15. Evidence for Auditing and Investigation

A useful evidence chain needs to correlate:

~~~text
Individual and vendor
  -> sponsor, assignment, and expiration
  -> authentication source, event, and accepted profile
  -> policy decisions and approvals
  -> entitlement or grant
  -> gateway session and target account
  -> observable activity
  -> termination, revocation, and unverified portions.
~~~

Information may include authentication event IDs, issuer, evaluation timestamp, profile check result, request ID, and session ID. Specific data depends on integration capability.

Do not store OTPs, private keys, recovery codes, full tokens, or raw biometric data to prove MFA occurred. Evidence must suffice for the purpose with appropriate access controls.

The organization and vendor must agree on how to coordinate reconciliation during incidents, including time zones, identifiers, and data retrieval capability. If only the vendor holds a critical log source, understand limits and access mechanisms; do not assume the organization will always have data immediately when needed.

A "MFA succeeded" log does not prove every operation in the session was valid. Activity investigation still requires session and target evidence.

## 16. Deployment Verification

| Scenario | Outcome to Observe per Policy |
|---|---|
| Engineer with individual identity, right assignment, and passing MFA | Only granted scope opens |
| Vendor account not on accepted roster | Not granted merely because authentication succeeded |
| User self-asserts MFA flag | Not treated as trusted evidence |
| Result from out-of-scope issuer | Not accepted as configured source |
| New message with stale authentication event | Freshness requirements applied properly |
| Fallback flow fails profile | Not silently mapped to passed |
| Target or role modified after authentication | Scope cannot be exceeded via modified parameters |
| Two people share an account or authenticator | Individual accountability not concluded solely from MFA logs |
| Engineer removed from PAM while vendor IdP stays active | No new provisioning from revoked rights |
| MFA reset or device addition | Recorded with evidence and related access checked |
| Reconnect outside work window | Does not automatically extend permissions |
| Direct administrative path bypassing gateway | Detected and handled within scope |
| Vendor changes IdP or attribute emission config | Corresponding update and verification workflow exists |
| MFA source unavailable | Defined normal or emergency behavior applied |
| Vendor or engineer assignment ends | Privileges, sessions, and related artifacts revoked per design |

Testing must use authorized accounts and resources. Do not collect real OTP codes in reports; use event IDs and check results.

When access fails, distinguish federation errors, non-compliant evidence, entitlements, approvals, network paths, and target credentials. Do not disable MFA or widen trust solely to resolve a generic error message.

## 17. Metrics and Common Mistakes

Metrics supporting operations include:

- Vendor users with clear sponsors, assignments, and expirations.
- Sessions linkable to profile-compliant MFA evidence.
- Requests denied due to stale evidence, missing attributes, or fallbacks.
- Accounts lacking valid sponsors or assignments.
- Time from project-departure notice to revocation outcomes across each layer.
- Overdue MFA exceptions.
- Unreconciled authenticator or trust changes.
- Vendor access paths not yet inside PAM scope.

Denominators must be clear. Compliance rates across gateway sessions do not represent all administrative paths if VPN, web, API, or console paths remain out of scope.

| Mistake | Consequence | Fix |
|---|---|---|
| Trusting "vendor has MFA" without defining a profile | Parties interpret assurance differently | Agree on properties and verify flow |
| Granting whole vendor domain access to production | Subject scope far too broad | Control individual identities and entitlements |
| Using shared support account with one phone | Weak attribution | Individual identities and authenticators |
| Treating fresh token as fresh MFA | Accepts overly stale authentication | Check evidence semantics |
| Mapping every fallback to MFA passed | Bypasses mandatory requirements | Separate methods and exceptions |
| Bypassing approval once MFA passes | Grants access misaligned with need | Separate authentication from authorization |
| Assuming vendor locking account stops all sessions | Organization tokens and sessions may remain | Revoke and verify layer by layer |
| Resetting MFA on unverified request | May hand access to an impersonator | Authorized recovery workflow |
| Deleting only one account at contract end | Misses grants, credentials, or other paths | Inventory and revoke entire related scope |
| No owner for federation trust | Changes may go unreviewed | Assign accountability and change lifecycle |

## 18. Applied Exercise

An enterprise lets a vendor team share a VPN account and one PAM account. The vendor states MFA is enabled at the IdP, yet PAM cannot store method or authentication time details. When rotating engineers, the team simply hands the OTP-receiving phone to the new person. At the end of the support engagement, the sponsor closes the ticket without checking remaining sessions and privileges.

Develop a response plan answering:

1. Which identities need to be separated to preserve individual accountability?
2. What details must be verified before trusting MFA from the vendor?
3. What are the organization's and vendor's responsibilities across enrollment, recovery, and revocation?
4. How are requests bound to the exact target, role, and work window?
5. Which access paths or credentials might still be usable outside the PAM session?
6. What evidence is needed to confirm privileges have ended?
7. If the vendor cannot yet emit sufficiently fresh evidence, what options can satisfy policy and who approves exceptions if needed?

A plan meets objectives when it clearly states users, evidence sources, acceptance policies, enforcement layers, and revocation lifecycles. Simply toggling an MFA option or adding a clause to a contract is not enough to prove vendor privileged access is controlled.
