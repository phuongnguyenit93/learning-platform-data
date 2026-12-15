# Break-glass identity

## Lesson objectives

In the **Privileged Identities** chapter, a break-glass identity is an identity prepared for emergency situations in which normal administrative paths are unusable or no longer trustworthy. This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_PRIVILEGED_ACCESS_MANAGEMENT` module, focusing on controlling special access across administrative accounts, services, and sensitive infrastructure.

After this lesson, you will be able to:

- Distinguish a break-glass identity from day-to-day administrative accounts and JIT access.
- Identify circular dependencies that render an emergency access path unusable in practice.
- Define owners, permission scopes, credential custody, and usage conditions.
- Design an evidence chain from activation through restoration of a secure state.
- Build drill scenarios to test both recovery capability and detection of abnormal usage.

## 1. What is a break-glass identity?

A **break-glass identity** is an identity dedicated to emergency access under a defined procedure, aimed at restoring or regaining control of systems when normal access paths cannot address the situation.

For example, a policy change may lock all administrators out of the identity system. Or a PAM platform outage prevents engineers from retrieving credentials or opening sessions to repair PAM itself. A break-glass identity provides a pre-staged access path for such scenarios.

The term evokes breaking a glass cover to reach rescue equipment: usage must have an emergency justification, be clearly noticeable, and trigger a follow-up handling sequence. In technical design, what matters is that the identity, credentials, connectivity path, and usage authority are prepared and verified.

Distinguish three components:

| Component | Meaning | Example |
|---|---|---|
| Identity | Object recognized by the system and assigned permissions | A recovery account at the identity administration plane |
| Credential and authentication factors | Means of proving the identity | Supported password, key, certificate, or hardware authenticator |
| Break-glass procedure | Conditions and controlled manner of use | Confirm incident, retrieve access material, operate, archive evidence, and revoke |

A high-privilege identity does not automatically become a break-glass solution. Without knowing who holds credentials, lacking a working connectivity path, or lacking alerts on use, that identity may simply be a forgotten administrative account.

## 2. The balancing problem: resilience and privilege risk

PAM normally reduces standing privilege via least privilege, JIT, and approval flows. Yet an incident can take down the privilege-granting mechanism itself. Relying solely on the broken mechanism leaves the organization unable to recover.

Break-glass identities address this resilience requirement. However, because they can reach critical functions and sometimes must retain pre-staged permissions, they create a risk surface requiring tight governance.

Two requirements must be designed together:

- **Usable when needed:** identity, authentication material, connectivity path, and authorized personnel remain functional in the anticipated outage scenario.
- **Hard to abuse:** permissions, who can retrieve credentials, custody location, usage conditions, and actual activities are all controlled and monitored.

There is no single default state suited to every platform. An account may be kept ready to sign in, or disabled with an independent activation path. If choosing to keep the account disabled, prove that unlocking it does not require the very component that is unavailable.

## 3. When to use break-glass vs. normal flows

| Scenario | Break-glass assessment |
|---|---|
| Misconfigured authentication policy locks out valid administrators | May be appropriate if matching a prepared scenario |
| Identity provider or federation system is disrupted | May be appropriate if the emergency path does not depend on the failed component |
| PAM or vault fails and requires access to recover | May be appropriate if emergency credentials and admin path are not locked inside that same system |
| Signs indicate the identity management system is compromised | Requires incident response procedure, trusted access path, and evaluating whether emergency identities are also affected |
| Operator forgot to request access before routine scheduled work | Should be handled through normal access request and work planning flows |
| Deployment task needs high privilege daily | Should design a workload identity and task-scoped permissions |
| Someone wants to skip approval wait times | Not sufficient grounds to activate emergency access |

Activation thresholds must be clear enough for on-call staff to apply under pressure. "Severe incident" alone can still be too vague; define impact, failed administrative path, and the recovery objective emergency access must fulfill.

## 4. Designing from outage scenarios

The first question is: **Which component needs recovery while which components are unavailable?**

A simple dependency diagram:

```mermaid
flowchart TD
    A[Administrator using normal identity] --> B[Identity provider]
    B --> C[PAM portal]
    C --> D[Operational vault]
    D --> E[Resource needing recovery]
    F[Authorized person using emergency path] --> G[Authentication material safeguarded per plan]
    G --> H[Verified emergency admin path]
    H --> E
    H --> I[Evidence and alerts remain available]
```

The diagram depicts logical goals. An emergency path need not be independent of every component, but must avoid depending on components assumed to have failed in the specific scenario.

### 4.1. Easily overlooked dependencies

| Dependency | Question to check |
|---|---|
| Authentication | Does the account still redirect to the failing identity provider? |
| Additional factor | Are the device, factor verification service, or enrollment steps still usable? |
| Credentials | Does unlocking the credential store require logging in through the system being rescued? |
| Network connectivity | Do VPN, DNS, proxy, or bastion depend on the same failing system? |
| Account activation | Who can unlock or assign permissions when routine admin flows are down? |
| Documentation | Does the runbook sit solely behind an interrupted login portal? |
| People | Can custodians of access material be contacted and reach it within required timeframes? |
| Visibility | Are alerting, communications, and log storage lost alongside the failing component? |

A credential stored inside a vault that cannot be unlocked when the identity provider goes down does not solve an identity provider outage scenario. Likewise, an emergency account reachable only over a failing VPN does not yet provide a usable recovery path.

### 4.2. Independence by failure domain

Independence should align with failure domains, such as an authentication policy, a datacenter, or a key management service. Two access artifacts stored in different places that share one unavailable decryption key can still fail simultaneously.

The number of backup identities or artifacts should follow architecture and common failure scenarios. Creating multiple identical accounts sharing the same dependency chain does not inherently increase resilience.

## 5. Identity classification and accountability assignment

Depending on architecture, an organization may need emergency paths across different layers:

- Identity management layer, to fix policies or restore administrative capability.
- PAM or vault layer, to recover privilege management and credential services.
- Infrastructure layer, such as management consoles or local accounts on critical systems when supported by technology.
- Application or database layer, if dedicated recovery needs exist that other layers cannot fulfill.

Avoid using a single identity with permissions everywhere simply for memorability. Separation should establish useful recovery boundaries without making procedures too complex to execute in an emergency.

An accountability model can include:

| Role | Primary responsibility |
|---|---|
| System owner | Confirm recovery objectives and needed permissions |
| Emergency identity owner | Maintain configuration, test schedule, and exception records |
| Access material custodian | Safeguard, hand over, and record opening access to credentials |
| Incident commander or decision authority | Authorize activation per approved criteria |
| Operator | Act within recovery-objective scope and document activity |
| Reviewer | Reconcile evidence, verify permissions, and confirm event closure |

One person may wear multiple hats if organizational size requires. Clearly document privilege concentration and suitable controls rather than assuming separation of duties exists on paper.

## 6. Sufficient permissions for recovery

A break-glass identity may require very strong permissions, yet those permissions must still tie to recovery objectives. Least privilege here means scoping to defined rescue tasks and actual authorization granularity of the platform.

Examples:

| Objective | Permissions to consider | What needs explanation if broader grants exist |
|---|---|---|
| Fix login policy locking out admins | Policy administration or appropriate role on the identity system | Business data access not serving recovery |
| Restore a PAM node | Necessary OS or platform administrative permissions | Permissions across every system managed by PAM |
| Restore network device configuration | Device or relevant config-domain admin permissions | Access to all unrelated devices |
| Restore from backup | Permissions to retrieve and restore required copies | Permission to delete all backups and edit all retention policies |

Some platforms do not offer granular enough roles for rescue scenarios. When broad rights must be kept, records must explain rationale, impact scope, and risk mitigations such as tight custody, restricted entry paths, alerting, and activity review.

### Relationship with JIT and JEA

JIT can help bound the duration of emergency privilege if the activation mechanism still works in the failure scenario. But if JIT activation requires the broken service itself, the organization must prepare a different recovery approach.

Restricting actions via JEA or a dedicated task interface can help if it has enough capability to execute recovery work. Avoid complete reliance on an interface unable to run when the target component fails. Pre-staged broad privilege, if required, must be tracked as a governed exception.

## 7. Safeguarding credentials and authentication factors

The goal is ensuring only authorized personnel can reach authentication material while that material survives and remains usable in anticipated incidents.

Options can include a controlled backup vault, physically secured hardware authenticators, encrypted recovery copies, or other platform-supported mechanisms. Evaluate each option against the same questions:

1. Who can retrieve or use the material?
2. Does retrieval leave an audit trail and trigger notification?
3. Does it remain functional when related services are disrupted?
4. Is there risk of simultaneous loss, failure, or compromise alongside the primary system?
5. How are integrity verification, replacement, and revocation performed?

### 7.1. Strong authentication must fit recovery scenarios

Disabling MFA should not be treated as a default trait of break-glass. Select authentication strong enough with a dependency chain suited to the scenario. Authenticators can still depend on power, browsers, prior enrollment, or server-side validation services; inspect the entire path.

If an exception to an authentication policy or access condition exists, explicitly bound the identity, reason, approver, and compensating controls. Exempting all controls without evaluating individual dependencies creates risk beyond the recovery objective.

### 7.2. Dual control and accessibility

For high-impact material, policy may require two people to retrieve or use it. That design must account for after-hours contact, alternates, and scenarios where one person is unavailable.

If secret sharing is used, adopt a properly designed and operated scheme with tested recovery. Splitting a password in half and sending pieces over arbitrary channels does not constitute a reliable control mechanism.

### 7.3. Avoiding uncontrolled copies

Never place real credentials into tickets, chat groups, runbooks, or incident logs. Handover logs should record reference IDs, recipients, timestamps, reasons, and seal or material condition rather than secret values.

When policy allows offline storage of a recovery artifact, location, encryption, authorized openers, and update processes must all be governed. Being offline only describes a technical trait; it does not prove security or availability by itself.

## 8. End-to-end usage procedure

```mermaid
flowchart TD
    A[Identify incident and failure of normal path] --> B[Evaluate activation criteria]
    B --> C{Within emergency scope?}
    C -- No --> D[Use appropriate normal admin flow]
    C -- Yes --> E[Confirm authority and record event]
    E --> F[Access authentication material per procedure]
    F --> G[Log in via prepared emergency path]
    G --> H[Execute recovery objective and retain evidence]
    H --> I[Verify safety and normal admin path]
    I --> J[End session and handle permissions, tokens, credentials]
    J --> K[Review event and restore ready state]
```

### 8.1. Confirmation before activation

Handlers must record at least impact, attempted or confirmed-unusable admin paths, access objective, and authorizing decision maker. If incident tooling is down, a prepared fallback recording method must exist.

Procedures may mandate dual confirmation or another emergency mechanism based on impact and reachability. If executing first and completing confirmation afterward is allowed in special cases, those conditions must reside in approved policy and undergo post-event review.

### 8.2. During use

Operators perform only operations serving the emergency objective. Changes should be logged with timestamp, target object, reason, and outcome. A scribe helping record or cross-check can be valuable when automated observability is degraded.

If the incident shows signs of attack, access paths and execution devices must be evaluated for trustworthiness. Using fresh credentials on a host suspected of compromise can expose those credentials. Restoring login capability alone does not prove the environment is safe for normal operations.

### 8.3. When emergency work finishes

Verify recovery objectives, test normal administrative paths, and address temporary changes. Then terminate sessions, handle active tokens or permissions, and return the break-glass identity to its designed ready state.

Closing a ticket does not substitute for safely restoring the identity and credentials.

## 9. Monitoring and evidence

Rarely used identities require monitoring for both **logins** and **configuration changes**. Successful login is not the only meaningful event.

| Event category | Examples to observe |
|---|---|
| Authentication | Successful/failed logins, access source, authentication factor |
| Credentials and material | Password changes, factor re-enrollment, key additions, vault unlock or material retrieval |
| Permissions and state | Role assignment, unlock, disablement, policy exception edits |
| Activity | Config changes, creating other identities, data access, resource actions |
| Closure | Session termination, token revocation where supported, credential rotation or revocation |

A valuable alert must reach someone still able to respond during an outage. If notification channels rely entirely on the unavailable service, prepare an appropriate fallback for that scenario.

Not every evidence source remains operational during break-glass use. Plans must identify which sources survive, how supplemental records are kept, and how data is reconciled back into records upon recovery. Visibility gaps must be stated clearly rather than treating manual notes as fully equivalent to automated logs.

### Accountability with shared target identities

Some architectures use a shared emergency identity. In those cases, link material retrieval events, operator, incident ID, timeframe, and target activity.

A record stating "person X retrieved credentials" proves handover, not that person X performed every subsequent action. Correlate session data, connection sources, target logs, and participants. Where platforms support distinct personal identities suitable for recovery, use them to strengthen accountability.

## 10. Example: login policy locks out administrators

### Context

A team updates login policies for the identity management layer. After the change, regular administrators cannot access it to revert the policy. The PAM portal also authenticates through this layer, so regular JIT requests fail.

The team had prepared an emergency identity and login path supported by the platform, with separately controlled authentication material for this scenario. Specific configuration must be verified for the technology in use; names like "local account" or "emergency account" do not prove independence.

### Handling sequence

1. On-call team confirms the outage blocks administration and logs an incident ID.
2. Decision authority activates the emergency procedure, scoping the objective to fixing the lockout policy.
3. Authorized person retrieves authentication material; handover is logged per plan.
4. Engineer logs in via the prepared path, inspects current configuration, and applies needed fixes to restore access.
5. Team verifies a normal administrative path works again with intended security conditions.
6. Team reconciles changes, checks for anomalies, and closes emergency access.
7. Used credentials, tokens, sessions, and material are handled per policy; usability of old material is checked when replaced.
8. Event is reviewed, runbook updated if needed, and identity returned to ready state.

### Distinguishing recovery from expanding exceptions

If editing a policy to let administrators back in, clearly scope changes and safety conditions. Disabling a broad set of controls and leaving them off can restore access while creating new risk. Temporary changes must have an owner and termination condition.

## 11. Example: PAM or vault unavailable

Suppose the vault goes down and the team needs server admin access on the vault host to restore the service. Yet the host's admin credentials reside only inside that vault.

This is a circular dependency: unlocking the vault requires credentials, while retrieving credentials requires a working vault.

Recovery design must identify an appropriate alternate access method, such as an infrastructure management mechanism or safeguarded credential recovery copy. Specific options must be tested across identity, decryption keys, network path, and authorized personnel.

Two separate problems need solving:

- **Access to recover:** can authorized staff log in and perform needed operations?
- **Restoring vault state:** are required data, keys, and configuration sufficient for the vault to run properly?

Having a break-glass account does not replace backups, recovery keys, or data restoration procedures. Conversely, having backups without an administrative path to perform recovery leaves the problem unsolved.

## 12. Post-use handling: sessions, tokens, and credentials

A single use may expose or widen access to material previously sealed. Examine each authentication material type rather than applying one generic action to every technology.

| Component | What to determine |
|---|---|
| Disclosed password | Rotation policy, update locations, and how to confirm the old value no longer works |
| Keys or certificates | Whether revocation, replacement, or trust-anchor update is needed |
| Hardware authenticator | Return-to-custody status, integrity, loss, or signs of cloning/tampering |
| One-time recovery codes | Whether codes were consumed and whether remaining codes need replacement |
| Tokens and sessions | Remaining lifetime, available revocation or session termination mechanisms |
| Temporary permissions or exceptions | Terminated, reverted, or requiring formal change approval |

Changing a password does not guarantee all issued sessions and tokens immediately lose validity. Target system behavior must be verified and handling outcomes recorded.

For backup material, updates must also avoid creating a window with zero recovery paths. Replacement ordering, verification of new material, and disposal of old material must be planned around platform capabilities. Never leave old credentials in backup custody and assume rotation is complete.

If identity compromise is suspected, investigate newly created identities, keys, assigned permissions, and altered configurations. Rotating the initial credential does not automatically eliminate persistence paths that may have been created.

## 13. Minimum profile for a break-glass identity

The example below describes an administrative profile, contains no secrets, and is not product-specific configuration:

```text
Identity ID: emergency-identity-plane-01
Scope: identity management layer
Owner: identity platform team
Custodian: role designated in plan

Recovery scenarios:
  - loss of normal admin login due to policy error
  - normal privilege-grant flow unavailable per verified scenario

Permission objective:
  modify configurations necessary to restore secure administration

Authentication material:
  reference to controlled custody record, store no secret values

Dependencies to verify:
  authentication, network, console, authentication material, documentation, and communications

Activation criteria:
  incident criteria and authority approved by the organization

Observability:
  alerts on logins, permission edits, material access, and critical actions

Closure:
  verify normal path, handle sessions/tokens/credentials, and review

Periodic check:
  schedule, executor, results, and gaps requiring remediation
```

Profiles must be updated when owners, authentication setups, network paths, or custody mechanisms change. Information accurate during one drill can become invalid after an infrastructure change.

## 14. Drills and readiness assessment

Checking that an account exists or its password has not expired touches only a small part of the problem. A useful drill tests the chain from activation decision through returning to a safe state.

| Drill item | Question to answer |
|---|---|
| Contacting authorities | Are on-call staff and alternates available in the chosen scenario? |
| Material retrieval | Can the right material be retrieved without using components assumed broken? |
| Authentication and connectivity | Does the emergency path work end-to-end? |
| Recovery permissions | Are permissions sufficient for representative recovery tasks and is impact scope understood? |
| Alerting | Are usage and identity changes detected and routed to the right people? |
| Evidence | Can authority, operator, session, and actions be correlated? |
| Closure | Are sessions/tokens handled, material updated, and readiness confirmed? |

Test operations must match environment and impact. Combine simulations, test environments, or approved operations to verify administrative capability without causing unnecessary disruption. Drill depth must uncover real dependencies rather than merely checking boxes on paper.

During planned drills, attach an event tag so monitoring teams can correlate. Do not turn off all emergency-identity alerts just to avoid notifications; working alerting is itself part of what must be tested.

Trackable metrics include time to reach a usable admin path in test scenarios, count of ownerless identities, drill success rate, open unresolved gaps, and time to complete post-use handling. Metrics should tie to specific scenarios rather than one generic SLA across all incidents.

## 15. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Emergency credentials stored only in the vault needing rescue | Unable to retrieve credentials when recovery is needed | Design recovery material to avoid circular dependencies |
| Account locked and only unlockable via failing IAM | Identity exists yet is unusable | Verify independent activation or choose a different ready state |
| Disabling all security policies for emergency accounts | Creates an easily abused access path | Evaluate individual dependencies and scope exceptions |
| Using break-glass for routine work | Erodes alert signal, increases credential exposure | Design roles, JIT, and workload identities for normal work |
| Sharing one identity across unrelated layers | Expands blast radius and blurs accountability | Separate appropriately by recovery objective |
| Alerting only on logins, ignoring key additions or permission edits | Misses preparation for abuse | Monitor full identity and material lifecycle |
| Changing password and closing incident immediately | Sessions, tokens, or other access paths may remain | Inspect complete access state and related changes |
| Failing to re-test backup after rotation | Backup fails to work when needed | Synchronize replacement workflow and run verification drills |
| Unreviewed identity because rarely used | Permissions or material grow stale unnoticed | Attach owners, test schedules, and post-change reviews |

## 16. Case study exercise

### Prompt

A company has an `emergency-admin` account to recover its PAM platform. The account is disabled; unlocking it requires the company's IAM portal. The password lives in a vault managed by PAM. The runbook and approver list exist only on a documentation portal using the same IAM. Login alerts go to a chat system also depending on that IAM.

Answer:

1. Which dependencies could prevent the emergency path from working?
2. How should identity, credentials, and connectivity path be redefined?
3. What evidence should be retained when using a fallback recording method?
4. After successful use, what must be done before concluding the identity is ready for next time?

### Analysis hints

The account depends on IAM to unlock, the vault to retrieve the password, and the same IAM to read instructions or receive alerts. If those components fall within the outage scenario, having an account name provides no real recovery capability.

Define recovery objectives, verify activation and authentication unblocked by failed components, prepare accessible material and documentation, and pick a still-usable connectivity path. Permissions must cover PAM recovery while broader rights require clear justification and compensating controls.

Fallback evidence should record decision authority, material recipient, operator, incident ID, timestamps, resources, changes, and outcomes. Once observability returns, reconcile against available logs and document gaps explicitly.

Closure requires confirming normal administration works safely, handling sessions and tokens, rotating or replacing material per policy, updating backups, and verifying next-time usability. Finally, review activation rationale, changes, and operational lessons learned.

## 17. Key takeaways

A break-glass identity is one component of privileged administration resilience. Its effectiveness depends on the identity, permission scope, authentication material, connectivity path, authorized personnel, and observability under a specific outage scenario.

Design must avoid circular dependencies, safeguard access material, define usage authority, and preserve an evidence chain. After every use or drill, permissions, sessions, tokens, and credentials must be properly handled to return the emergency path to a verified ready state.
