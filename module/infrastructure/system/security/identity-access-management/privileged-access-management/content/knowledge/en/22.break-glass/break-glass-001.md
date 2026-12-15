# Break-glass account

## 1. Break-glass accounts are used to restore the administrative path

A break-glass account is an account prepared for emergency situations when the normal administrative path is unavailable or cannot meet an identified recovery need. This account is also commonly referred to as an emergency access account.

In PAM, the normal path may include the IdP, MFA, approval, vault, and session broker. If a component fails or a misconfigured policy locks out all administrators, the organization still needs an authorized way to recover.

A break-glass account is not merely a backup username and password. To be usable and auditable, it must be accompanied by permission scope, authentication method, custody location, authorized users, activation conditions, evidence, and a process to return to a ready state after the incident.

AWS describes break-glass as a mechanism that supports incident response, with appropriate permissions, MFA, alerting, and links to response/recovery procedures. [AWS — Implement break-glass procedures](https://docs.aws.amazon.com/wellarchitected/latest/devops-guidance/ag.sad.5-implement-break-glass-procedures.html)

The goal is to safely restore administrative capability, not to create a convenience account to bypass JIT, JEA, or daily approvals.

This lesson belongs to the Break-glass chapter and focuses on emergency accounts in privileged access management. The profiles and procedures below are reference models, not ready-to-use configurations for every product.

## 2. When is it warranted and when is the basis insufficient?

| Situation | Possibly a break-glass scenario? | What must be determined |
|---|---|---|
| Primary IdP or federation is down | Yes, if the emergency path was designed for that failure | Is the alternate authentication party still operational? |
| Policy locks out all administrators | Yes | Is the emergency account blocked by the same policy? |
| No one remains who can activate a recovery role | Possibly | How has an emergency authorization mechanism been prepared? |
| Vault or broker is down | Possibly | Is there an alternate administrative path with the right scope? |
| Incident requires a task outside normal operational permissions | Possibly | Does the task fall within the emergency policy and authority? |
| Someone forgot their device, but normal recovery is still available | Not necessarily | Can the normal recovery procedure be used first? |
| Do not want to wait for approval or do not want session recording | Not an automatic basis | Follow the normal flow or a valid exception |
| Cloud provider suffers an outage across all related services | The account might not help | Does the failure lie beyond what the account can address? |

Urgency and authority are two different questions. A user entering “urgent” in a ticket does not automatically gain the right to retrieve backup credentials.

Nor should a new account be created mid-incident and treated as a tested backup path. Certain failures can eliminate the very ability to create accounts, assign roles, or register MFA.

Break-glass must exist beforehand, be maintained, and be exercised for the failures it is intended to handle.

## 3. Distinguishing the account, emergency permissions, and a single use

| Object | Lifecycle or meaning |
|---|---|
| Emergency principal | Identity that exists to serve a set of recovery scenarios |
| Permissions attached to the principal | Capability that is pre-provisioned or activatable by design |
| Credential/authenticator | Way to prove the right to use the principal |
| Emergency use record | A specific single use, tied to the operator and the incident |
| Issued session or credential | Evidence of actual access during that use |
| Recovery changes | Impact applied to the system |

An account may need to exist long-term to remain ready, while each use must have a purpose and an endpoint. Do not confuse a standing account with arbitrary use without accountability.

Conversely, do not leave every emergency account in an unactivatable state if the activation operation depends on the very service they are meant to recover.

### 3.1. Standing vs. JIT permissions depend on the scenario

The normal path should reduce standing privileges whenever possible. However, an account meant to recover a locked-out activation system cannot rely solely on that same activation system.

One design may require a pre-assigned recovery role paired with appropriate custody and compensating controls. Another design may grant time-bound emergency permissions using an independent component that remains operational.

There is no single “always disable” or “always keep all permissions active” rule applicable to every system. The decision must be justified by the scenario, dependencies, and enforceability.

### 3.2. An emergency account does not mean organization-wide root

Permissions should be sufficient to restore the targeted component. An account used only to administer a network device does not automatically need permissions across all databases.

However, a failure at the identity layer may require very high privileges to recover. If it cannot be further restricted while still meeting the objective, the blast radius must be acknowledged and protected accordingly, rather than renaming the role to make it sound less sensitive.

## 4. Designing around failure modes and dependencies

### 4.1. The backup path must not share the same point of failure

A simple dependency diagram:

```text
Normal path:
    Administrator -> Primary IdP -> activation/PAM -> vault/broker -> target

Emergency path:
    Authorized person -> appropriate available authentication method
    -> prepared administrative path -> specific recovery scope
```

One must answer: will every component in the emergency path remain operational in the assumed scenario?

| Component | Example dependency to examine |
|---|---|
| Authentication | Does it redirect back to the failing IdP? |
| Authenticator | Does it depend on a phone, PKI, or network that is down? |
| Credential retrieval | Does it require opening the very vault that is locked out? |
| Approval | Does it require a service or person who is no longer available? |
| Device | Is there a compliant and usable PAW or administrative source? |
| Network | Are DNS, management paths, and endpoints operational? |
| Documentation | Can the runbook be read when the internal portal is inaccessible? |
| Alerting | Is there an alternate contact channel when the primary channel fails? |

Independence does not mean discarding all management components. It means not depending on the same point of failure for a specific scenario.

### 4.2. “Having emergency access” must specify which failures it covers

AWS notes a direct federation access configuration that can be used when IAM Identity Center is unavailable, though it still requires the IAM data plane and the external IdP to be operational. [AWS — Emergency access to the Management Console](https://docs.aws.amazon.com/singlesignon/latest/userguide/emergency-access.html)

That example shows a backup path can be useful without covering every outage. If the goal includes failure of the external IdP as well, another design or an additional backup layer is needed.

Similarly, a cloud-only account can avoid internal federation dependencies, yet it will not bypass every cloud service outage or every sign-in blocking configuration.

### 4.3. Emergency accounts per system may need separation

Accounts for recovering a directory, cloud tenant, vault, hypervisor, and network device have different scopes. Using a single shared secret for all of them increases the blast radius and complicates post-exposure remediation.

An inventory and recovery dependency map should be built. An account should not simultaneously be the recovery credential for a vault and be stored exclusively inside that same vault without an appropriate alternate access path.

## 5. Identity, authentication, and accountability

### 5.1. Strong authentication aligned with prepared capabilities

Break-glass does not automatically mean removing MFA. A method must be chosen that is sufficiently strong, usable during the failure scenario, and tested along the actual sign-in path.

For example, Microsoft Entra guidance recommends two or more cloud-only emergency accounts, phishing-resistant authentication, appropriately prepared required roles, and a secure administrative source. This is guidance for a specific environment, not a template for every system. [Microsoft — Emergency access accounts](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access)

If an exception is needed for a policy that could lock out the emergency path, the exception must be intentional, tested, and monitored. Do not turn it into disabling all authentication or exempting all policies for every admin account.

For a target that does not support the desired method, evaluate the remaining protection, administrative path, and compensating controls. Do not claim a password has become MFA merely because it was retrieved from a safe.

### 5.2. Individual accounts vs. custodied shared accounts

An emergency principal tied to an individual or a principal held under a custody mechanism may be used. The choice depends on the platform, recovery capability, and traceability requirements.

With an individual principal, ensure that offboarding or loss of that person's authentication method does not eliminate total recovery capability.

With a custodied principal, logs showing only the account name may not prove which individual acted. Evidence of checkout authorization, custodian handover, device, time, and session must be linked. If this linkage is missing, document the traceability gap rather than inferring the actor from a display name.

Multiple people should not use the same account simultaneously without a way to distinguish activities. If a scenario requires multiple concurrent operators, design appropriate identification and boundaries.

### 5.3. Do not use for routine automation

A service or pipeline using an emergency account daily stops it from being a rarely used backup path. Rotation, investigation, and restriction can then disrupt unknown consumers.

Workloads need dedicated identities and permissions per task. Break-glass accounts should be reserved for defined scenarios, not become a dumping ground for undesigned integrations.

## 6. Custody of credentials and authenticators

### 6.1. Retrievable when needed, not accessible to everyone

Custody must balance two goals: recoverability and preventing unauthorized use.

A design may use an appropriate independent electronic vault, stored authentication hardware, or a managed sealed/physical mechanism. Depending on the choice, define:

- Who is authorized to access and who has authority to hand over.
- How to verify the recipient when the primary identity path is down.
- The location or channel for retrieving the material.
- Evidence of opening, receiving, using, and returning.
- Contingency plan when a location or custodian is unavailable.
- How to revoke custody rights upon personnel changes.

Do not send passwords, private keys, recovery codes, or PINs in tickets or large group chats just so everyone “has them handy.”

### 6.2. Dual control does not mean splitting a password manually

Two responsibilities may need to participate together to authorize retrieving or using a credential. That is different from manually cutting a password into two halves and believing a secure cryptographic mechanism has been created.

If secret sharing techniques are used, a mechanism designed and operated properly for that purpose is required. If two-person handover is used, verify two distinct individuals, their authority, and an absence contingency.

A policy requiring two people without preparing alternates can cause a deadlock. The fix is to define a backup plan in advance, not silently count one person as two votes.

### 6.3. Do not let material silently expire or become invalid

Authenticators, certificates, passwords, role permissions, device identities, and safe-opening mechanisms can change or expire. An account unused for a long time may fall under automated cleanup rules.

Usability must be tested and maintained, with renewal plans and exceptions aligned with the emergency function. Do not choose to leave credentials completely unmanaged just to avoid expiration.

Recovery key documentation and identification details also need updating. An accurate runbook paired with unusable material still causes the emergency path to fail.

## 7. Permissions, scope, and usage controls

### 7.1. Define recovery tasks upfront

An emergency profile should describe what it is prepared to do:

| Category | Example |
|---|---|
| Identity recovery | Fix a federation relationship or policy causing a lockout |
| PAM/vault recovery | Restore orchestration capability or administrative access |
| Infrastructure recovery | Fix network/management paths needed per scenario |
| Intrusion response | Block permissions or change configuration within authorized scope |
| Service restoration | Execute a set of tasks required to return to the normal path |

A powerful profile may be technically capable of more than the authorized task list. When the platform cannot enforce granular technical restrictions, distinguish **actual capability** from **authorized scope of use** and apply corresponding monitoring.

Do not use wording like “fix bugs only” to claim an account cannot read data if the actual permissions allow it.

### 7.2. Separate authority to use from authority to modify the break-glass path

A person authorized to use an account during an incident is not automatically authorized to change credential custody, expand roles, disable alerts, or edit the authorized-users list.

Such changes can compromise the backup mechanism. They require separate workflows, permissions, and auditing.

### 7.3. Duration of a single use differs from account lifespan

An incident use may specify a 30-minute window or a duration tied to incident progression, while the ready account itself may still need to exist afterward.

If the platform supports time-bound sessions or independent temporary permissions, enforce and verify them. If the account has pre-assigned roles, a `use_until` field in a ticket does not automatically expire the permissions or session.

When the required level of automatic termination is unavailable, acknowledge the limitation and design appropriate enforcement/reconciliation checkpoints. Do not call an administrative deadline a technical expiry.

## 8. Controlled usage flow

```mermaid
flowchart TD
    A[Detect loss of administrative path] --> B[Identify scenario and scope]
    B --> C[Emergency authority per policy]
    C -->|Insufficient| D[Wait or escalate as defined]
    C -->|Sufficient| E[Obtain right to use and record custody]
    E --> F[Sign in from prepared source]
    F --> G[Notify and record evidence]
    G --> H[Execute recovery tasks]
    H --> I[Verify normal path]
    I --> J[End session and handle credential/permissions]
    J --> K[Post-incident review and revalidate readiness]
```

### 8.1. Define the incident and the stopping point

It is necessary to know which component is down, what impact must be reduced, and what conditions permit returning to the normal path.

Do not start with the goal of “using the emergency account to finish all backlogged work.” Once the normal path is restored, other tasks return to the corresponding approval/JIT workflow.

### 8.2. Authority must exist even during the failure scenario

Normal processes may require multi-person decisions, or there may be a pre-authorized branch for on-call staff under specific conditions. That branch must be clearly documented along with evidence and post-use review.

Do not infer authority merely from someone knowing where the secret is stored. The ability to retrieve material and the authority to decide its use must be governed together without being confused.

If in practice only post-incident review applies under an emergency policy, the audit must record that accurately. Do not fabricate a record claiming pre-approval existed prior to use.

### 8.3. Record scope and actual changes

There should be an incident/use reference, actor, account, resources, reason, timestamp, and recovery plan concise enough to use during an incident.

When a significant scope change is needed, follow the defined escalation mechanism. Do not let a single checkout for resource A turn into permission across all environments.

## 9. Example: recovering a misconfigured federation

### 9.1. Context

After a change, administrators cannot sign in via normal federation. The cloud identity service is still operational, the management network path remains usable, and an emergency account has been prepared for federation loss.

The goal is to restore the authentication relationship configuration to an approved state, then return to the normal flow. Do not use the account to expand permissions or read application data.

### 9.2. Readiness and single-use description

```yaml
emergency_profile_ref: identity-federation-recovery-v3
account_ref: emergency-identity-admin-a
target_scope_ref: approved-cloud-identity-scope
covered_failure:
  normal_federation_unavailable: true
  cloud_identity_service_available: required
access_material:
  custody_ref: independent-emergency-custody
  authentication_profile_ref: approved-emergency-authentication
source:
  workstation_profile_ref: privileged-recovery-workstation
authorized_use:
  incident_ref: incident-731
  operator_ref: principal-oncall-17
  authority_ref: emergency-authority-record-731
  purpose: restore_approved_federation_configuration
  planned_use_until: "2026-11-26T14:30:00+07:00"
evidence:
  use_record_ref: emergency-use-731
  notify_responsible_parties: required
  capture_change_and_signin_events: required
closure:
  normal_path_validation: required
  session_and_credential_review: required
  readiness_revalidation: required
```

This is synthetic data describing intent and evidence relationships, not a product configuration. `planned_use_until` does not automatically disable the session or role.

### 9.3. Illustrative walkthrough

1. The on-call team confirms the failure matches the scenario and verifies the required cloud service is still operational.
2. Emergency authority is verified via the prepared path; the incident and actual actor are recorded.
3. Authentication material is accessed according to custody procedures without placing it in a ticket.
4. The engineer uses a compliant PAW or recovery environment and signs in to the emergency account.
5. Alerts are sent; if the primary channel fails, the defined alternate channel is used and its status recorded.
6. The engineer verifies the approved configuration to restore from a trusted source.
7. The minimum necessary change is applied and the change reference/result is recorded.
8. The normal federation path is tested in a controlled manner.
9. Once restored, use of the emergency account stops and operations return to normal identities/flows.
10. Sessions, material, permissions, and changes are reconciled, and account readiness is restored.

Do not grab just any old configuration backup and assume it is safe: it may contain previously revoked trusts or credentials. The restore point must be selected and verified appropriately for the incident.

### 9.4. Unsuccessful branches

| Situation | What must be clarified |
|---|---|
| Cloud identity service is also down | This account might not help; switch to the corresponding recovery plan |
| Authenticator is unusable | Use the prepared backup method; do not arbitrarily disable authentication |
| Authorized approver is missing | Follow the existing escalation/delegation branch |
| Recovery configuration source is untrusted | Do not apply it just to test quickly |
| Alert fails to send | Record the gap; use the alternate channel per policy |
| API return is unconfirmed | Track the outcome; do not report restoration as certain |
| Normal path is not yet usable | Do not close the incident/use as completed |
| Out-of-scope changes occurred | Record honestly and route for appropriate review/response |

## 10. Evidence and monitoring under degraded conditions

### 10.1. Every use must be accounted for

Break-glass accounts are normally inactive, so every sign-in or related change merits review, including drills.

Evidence to link:

```text
Scenario and incident
    -> Authorizing party and operator
    -> Custody/checkout of right to use
    -> Emergency principal and authentication method
    -> Device, session, and scope
    -> Changes/actions and outcomes
    -> Normal path restoration
    -> Closure and post-use readiness
```

Do not use timestamp proximity as the sole proof that the person who retrieved the credential performed every action. Verifiable references and relationships are needed based on actual system capabilities.

### 10.2. Logging, recording, and notification are different

Notifying the on-call team does not replace action auditing. Screen recording does not automatically cover every cloud API call or task running outside the recorded session.

Identify which source proves sign-in, which proves changes, and which confirms outcomes. Do not require a system to produce evidence it cannot observe.

If central logging fails, policy may permit a prepared alternate recording method or disallow certain tasks from continuing. The choice must be defined by scenario and risk.

Local temporary logs on a device must also be protected and transferred to the central repository once available. Do not log passwords, PINs, private keys, or tokens to prove handover.

### 10.3. Do not erase traces during post-incident cleanup

Access history, authenticator changes, custody records, and cloud events must be retained according to evidence procedures. Terminating a session/token to revoke access is different from deleting logs of that session.

If a piece of evidence is missing, report the scope and cause clearly. Do not replace it with a summary that looks complete without verifiable sources.

## 11. Ending usage and returning the account to readiness

### 11.1. Restore the normal path before concluding

Confirm that authorized personnel can sign in, activate, and perform appropriate tasks through the normal path. A policy-fix API returning success is not enough to prove the entire chain works.

Verify that changes did not expand permissions beyond intent, leave temporary exceptions behind, or break remaining backup paths.

### 11.2. Sessions, credentials, and permissions have separate lifecycles

Ending an emergency use may require:

- Closing related administrative and application sessions as supported by the platform.
- Revoking temporary credentials or blocking subsequent use when needed.
- Handling passwords/keys that were exposed or suspected of being copied.
- Closing temporary permissions and exceptions created during the incident.
- Reconciling asynchronous tasks or still-running changes.
- Confirming material has been returned or custody re-established.

Do not assume changing a password disconnects all sessions. Nor assume an account must be disabled after every use if doing so destroys the designed readiness path.

### 11.3. Rotation must match material type and exposure level

Passwords exposed to an operator may need rotation per system policy and procedure. Confirm the new value works and is stored securely so nobody is locked out afterward.

Cryptographic authenticators do not necessarily need deletion and re-enrollment after every valid use. Assess device control, exposure indicators, platform limits, and policy.

If routine consumers use the same emergency secret, that is a design flaw that must be fixed. Rotation should not be delayed indefinitely just because an uninventoried integration exists.

### 11.4. Closure is more than closing a ticket

A use record may remain unclosed while unverified sessions, unhandled credentials, or untransferred evidence remain. Keep pending items and responsible owners visible.

When completed, the account must return to a verified ready state rather than simply becoming “locked for safety” or “left open for next time.”

## 12. Drills and maintaining recovery capability

Break-glass is part of system contingency planning and must tie into recovery objectives and real operational capability. NIST SP 800-34 provides a framework for system-based contingency planning and operational priorities. [NIST — Contingency Planning Guide](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final)

### 12.1. End-to-end chain testing

A drill should verify:

| Area | What to confirm |
|---|---|
| Account/role | Principal exists, has correct permissions, and was not inadvertently cleaned up |
| Authentication | Authenticator, credential, and sign-in path work |
| Custody | Authorized individuals can retrieve material via the proper procedure |
| Source/network | Device, DNS, endpoints, and backup path are ready |
| Task | A safe test representative of the objective can be executed |
| Alerting | Correct recipients receive info and distinguish drills from incidents |
| Evidence | Actor, account, and actions can be linked |
| Closure | Sessions/material/permissions are handled and readiness is re-confirmed |

Testing only that a password works is insufficient if the account lacks roles or cannot reach the endpoint.

### 12.2. Drills must not compromise production control

Use low-impact checks, appropriate environments, and authorized scope. If drilling on production, clearly define the tasks and how unintended changes are prevented.

Drills may be labeled and pre-announced to the monitoring team. That is different from turning off all alerts and never verifying whether they work.

Testing frequency should follow risk and platform guidance; beyond scheduled intervals, evaluate changes to identity, policy, network, personnel, custody, or authenticators. Do not let prior results substitute for testing after a major change.

### 12.3. Managing people and documentation

When a custodian leaves the organization or changes responsibilities, update lists, access rights, related material, and alternates.

Runbooks must be clear enough for trained personnel to follow under pressure. They need scenarios, conditions, contacts, scope, and stopping points; they must not contain plaintext secrets readable by everyone.

A managed backup copy of documentation may be kept in case the internal portal is unavailable. Version control is also required so on-call staff do not follow outdated instructions.

## 13. Common design mistakes

| Mistake | Impact | Adjustment |
|---|---|---|
| Emergency account depends on the same IdP it must recover | Unusable when needed most | Analyze dependencies per scenario |
| Credential stored only in the locked-out vault | Account exists but cannot be accessed | Prepare appropriate custody and test |
| Always disabled, requiring the failing service to enable | Creates an activation deadlock | Select readiness model per covered failure |
| Regularly used as a daily admin account | Loses emergency nature and increases exposure | Separate daily tasks and monitor every use |
| Dropping MFA because it is an emergency | Creates a weak sign-in path | Choose a strong method that works |
| Only one person or location holds all material | Loss of recovery if person/location unavailable | Maintain authorized alternates |
| Shared account without actor linkage | Cannot establish accountability | Link custody, operator, device, and session |
| Ticket states expired while session keeps running | Confuses business deadline with enforcement | Verify session/credential/permission per layer |
| Rotating password without re-testing | May accidentally break the emergency path | Verify new value and readiness |
| Closing incident while leaving temporary exceptions | Privilege escalation path persists | Reconcile changes and perform post-use review |

## 14. Practice modeling an emergency account

Choose a lab system with no production data. Assume the normal sign-in path is unusable due to a defined failure, such as a misconfigured federation.

Design an emergency account/profile with sufficient permissions for the goal, authentication method, administrative source, custody, and authorized decision-makers. Build a dependency table showing which components must still operate; clearly state which failures this account does not solve.

Describe a single use with synthetic data: incident, operator, authority, scope, planned duration, evidence, and stop conditions. Do not put real credentials into the exercise.

Then test the branches: unusable authenticator; missing custodian; primary doc store down; alerts failing to send; unconfirmed recovery task; old session still active; and incomplete rotation.

The output must demonstrate that the administrative path can be restored via a prepared mechanism while preserving boundaries and accountability. An account is only considered ready when its identity, permissions, material, people, connectivity path, and closure process are all usable under the defined scenario.
