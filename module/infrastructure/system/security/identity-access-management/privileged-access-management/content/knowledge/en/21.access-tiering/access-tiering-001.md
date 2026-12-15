# Tier 0 identity

## Lesson objectives

In the access tiering model of this lesson, **Tier 0** is the boundary containing the capabilities that control the identity platform and the components that can govern those capabilities. A **Tier 0 identity** is an identity that has direct or indirect permissions to administer, provision, forge, or recover these core controls.

The concept is not limited to the name of an administrative group. An account may not carry a “Tier 0” label and still have an equivalent impact if it can modify privileged groups, replace authentication signing keys, control the machine running an identity service, or restore a backup containing those secrets.

After this lesson, you will be able to:

- Distinguish a Tier 0 identity from an ordinary server administration account.
- Identify direct permissions, indirect permissions, and administrative dependencies.
- Design the usage path of a Tier 0 identity from the administrative workstation to the target asset.
- Combine PAM, JIT/JEA, MFA, and separation of duties without breaking tier boundaries.
- Manage credentials, workload identities, recovery, and evidence.
- Verify that a system at a lower trust level cannot grant itself Tier 0 privileges.

## 1. What does Tier 0 describe?

Tiering separates administrative domains so that an incident in one place does not easily turn into control over the entire identity platform.

In the usage of this lesson:

- Tier 0 focuses on control over identity, authentication, and core authorization.
- Other tiers or domains contain asset types, applications, and endpoints with their own administrative boundaries.
- The number of tiers, naming, and specific mapping are defined by the organization based on actual architecture.

There is no single numeric label that fully describes every environment. For cloud or hybrid infrastructure, the control plane and actual control paths must be evaluated rather than forcing every service into a diagram based solely on machine type.

### Consequences differ from a single-asset scope

An application administration account can modify the configuration of that application. An identity that can issue credentials for platform administrators or change authentication policies can open a path to very many applications.

Therefore, Tier 0 can be identified by the question:

> If this identity or a component it controls is compromised, can an attacker control who gets authenticated, who has permissions, or how control is recovered?

The question must be answered using concrete permissions and impact paths, not just the business criticality of the system.

## 2. Tier 0 identity vs. Tier 0 asset

| Concept | Conceptual example | What needs to be evaluated |
|---|---|---|
| Human identity | Core directory administration account | Effective permissions, device used, activation workflow |
| Workload identity | Synchronization or automation service identity | Permissions, runtime, credentials, and sources that can control it |
| Asset | Machine or service controlling the identity platform | Who can modify the OS, configuration, or data |
| Credential or key | Signing key, privileged credential, recovery material | Who can retrieve, use, replace, or recover it |
| Control plane | Management system that can control the assets above | Administrative paths, roles, and self-escalation capabilities |

A machine classified as Tier 0 does not mean every account reading a filtered log from that machine has Tier 0 permissions. Conversely, someone who does not log on directly to the machine may still control it through a management system.

You must record **which capability** places an identity within Tier 0 scope.

### Running example

Lan has a regular personal account, an application operations identity, and a dedicated identity for administering the identity platform.

The dedicated identity is only used from an administrative machine that meets the corresponding trust boundary. It is not used for browsing email, supporting user devices, or logging into application servers.

When Lan has legitimate work, PAM activates a narrow, time-limited role. That account is not assumed to hold the highest administrative privileges at all times.

## 3. Identifying Tier 0 control capabilities

Groups of capabilities that need to be evaluated include:

- Managing groups or roles that control the identity platform.
- Changing authentication, federation, or core authorization policies.
- Adding credentials to a highly privileged identity.
- Resetting or recovering credentials of privileged accounts.
- Controlling the operating system or runtime of an identity service.
- Accessing signing keys or secrets that can mint trusted authentication evidence.
- Changing the certificate issuance mechanism used for administrative authentication.
- Restoring backups containing sufficient data or secrets to control identity.
- Controlling a management service that can push code or configuration to the assets above.

Each capability depends on actual configuration and scope. Not every CA, every backup tool, or every synchronization service automatically carries the same impact.

### Conditional examples

| Component or permission | Why might it belong to the Tier 0 boundary? | What needs to be verified? |
|---|---|---|
| Core directory administration | Can modify core identities and permissions | Effective permissions and scope |
| Federation signing key | Can affect authentication assertions trusted by other parties | Trust, audience, and acceptance conditions |
| Authentication certificate issuance system | Can issue or alter trusted credentials | Templates, enrollment, signing permissions, and mapping |
| Hypervisor or hosting platform | Can control the runtime or disk of an identity machine | Actual administrative permissions and protection boundaries |
| Backup/recovery | Can restore or read sensitive identity data | Backup contents, decryption keys, and restore permissions |
| Endpoint management tool | Can execute commands with high privilege on an identity machine | Which machines are managed and who can issue commands |
| PAM or vault | Can issue or modify Tier 0 access | Secrets, connectors, and related control planes |

Do not stop at product labels. The same type of tool can have a very different scope across two organizations.

## 4. Indirect permissions matter as much as direct permissions

Someone who is not in the directory administrators group but can modify membership of that group has an escalation path that must be addressed.

Similarly, an account that cannot read a secret in a vault but can modify a connector to route that secret elsewhere holds a sensitive control path.

### Control graph

```mermaid
flowchart LR
    U[Tool management identity] -->|modifies policy or executes commands| M[Management control plane]
    M -->|controls| H[Machine running identity service]
    H -->|accesses configuration or secrets| I[Identity platform]
    B[Backup identity] -->|reads or restores high-value data| I
    P[PAM administration identity] -->|issues or changes access rights| I
```

The diagram does not claim every path always exists. It illustrates edges that must be verified during classification.

A “read state” edge differs from an “execute code” edge. A system that only receives one-way logs without controlling the source back does not automatically hold permissions equivalent to a management system capable of running commands.

### Avoid extending the label to every dependency

DNS, time synchronization, logging, and networking can all be critical dependencies. However, one should not conclude that every service with connectivity to Tier 0 has full Tier 0 privileges.

It is necessary to evaluate the interaction type, authentication mechanism, data, ability to modify or execute, and actual consequences. The goal is to find meaningful control paths, not to turn the Tier 0 inventory into an indiscriminate label.

## 5. The principle that the administrative source must have an appropriate trust level

A system should not be administered from a source where, if that source is compromised, an attacker could take control of a more sensitive system.

For Tier 0, the source spans multiple layers:

- The device used by the administrator.
- The operating system and tools on the device.
- Installation, update, and configuration sources.
- The endpoint management system.
- The IdP or authentication mechanism.
- PAM, broker, vault, and approval paths.
- The runtime or hosting of intermediate components.
- Recovery mechanisms.

A jump host named “Tier 0” that is administered by a tool in a lower trust domain can still create a reverse control path.

### Do not bring Tier 0 identities down to less trusted machines

Logging a Tier 0 account onto an application machine or user workstation to fix a minor issue can expose sessions, tokens, or credential usage capabilities.

Even when a private key is hardware-protected, a compromised endpoint can still pose risks to the session and operations. Do not treat a non-exportable private key as sufficient justification to use the account everywhere.

Use an identity matching the tier and task. If another asset needs support, choose an account and access path designed for that asset.

## 6. Separating identities and working environments

One person may be assigned multiple responsibilities, but should not use the same session and context for every privilege level.

| Need | Separation to consider |
|---|---|
| Email, web, and daily work | Identity and environment that do not use Tier 0 privileges |
| Application operations | Appropriate identity, scope, and administrative machine or session |
| Identity platform administration | Dedicated identity, device, and controlled access path |
| Emergency | Separate identity and procedure that are protected and tested |

Account count is not the sole metric. Having multiple login names all used on an untrusted endpoint does not create a sufficiently strong boundary.

### A browser profile is not an OS boundary

Separating profiles or tabs can help reduce confusion, but does not by itself prevent OS-level code from accessing or controlling the session.

An administrative virtual machine running on a compromised host must also be evaluated based on the host's control over the guest and user interactions. Do not assume a VM window turns a personal machine into a sufficiently trusted source for Tier 0.

### Identities must not rely on display names

Use stable identifiers and an authoritative identity source to link accounts to accountable individuals. Do not match administrative accounts solely by self-declared names or emails.

Audit history must distinguish regular identities, privileged identities, and target accounts even when they belong to the same person.

## 7. How does PAM protect Tier 0?

PAM can manage eligibility, approval, JIT/JEA, credentials, sessions, and evidence. For Tier 0, the PAM components capable of granting or controlling access also lie inside the trust path that must be protected.

### Separating PAM administrative capabilities

The following permissions have different impacts:

- Viewing the asset inventory.
- Requesting Tier 0 access.
- Approving requests.
- Modifying roles or membership.
- Modifying connectors and target accounts.
- Reading or issuing credentials.
- Changing policies and evidence-recording mechanisms.
- Restoring the vault or broker.

Do not bundle them into a single broad role merely for operational convenience. Evaluate whether someone who modifies policies can grant themselves access or alter the execution path.

### JIT does not make every capability low-risk

A 10-minute grant may allow creating long-lived credentials, adding someone to a privileged group, or changing federation settings. The impact can persist after the grant expires.

Therefore:

- Choose the narrowest capability that fulfills the task.
- Distinguish reading state, modifying configuration, and changing permissions.
- Lock down the scope and revision of the request.
- Assess the persistent impact of the operation.
- Verify actual changes and resulting permissions after the task.

JEA or a command broker is only valuable when it genuinely constrains operations at the point of execution. A narrow role in the UI does not fix an overly broad target account if the user can still reach all of those permissions.

### Approval does not compensate for a weak administrative path

Two people approving a session does not make a compromised source machine trustworthy. Approval validates need and scope; authentication, device, and tier boundaries must still meet their own conditions.

## 8. Authentication, credentials, and session lifecycle

Tier 0 identities require authentication methods and enrollment and recovery processes commensurate with their impact. A phishing-resistant passwordless flow can be one component, but does not replace endpoint or session protection.

It is necessary to define:

- Who is allowed to enroll or change authenticators.
- What fallback paths exist.
- When fresh authentication or step-up is required.
- Which actions the evidence is valid for and for how long.
- Who is allowed to recover or reset credentials.
- Upon suspension, which sessions and grants must be revoked.

### Do not reuse credentials across boundaries

Sharing passwords or keys between Tier 0 and application machines increases the likelihood that an incident elsewhere affects the identity platform.

For credentials managed in a vault, separate scope and access authority. For keys or certificates, manage issuance, purpose, lifetime, and revocation.

Do not record secrets in commands, scripts, tickets, logs, or session recordings merely for diagnostic convenience.

### Multi-layer revocation

Disabling an identity at the IdP or directory may block some new authentications, yet may not necessarily close:

- PAM sessions.
- Federation tokens.
- Credential leases.
- JIT grants.
- Active target connections.
- New permissions created while the grant was active.

The revocation workflow must verify each layer and record any remaining items. Do not mark “completed” just because an account attribute changed.

## 9. Workload identities in Tier 0

Tier 0 is not limited to human users. Synchronization, automation, certificate issuance, or recovery services may use machine identities with sensitive permissions.

It is necessary to inventory:

- Identity and owner.
- Permissions, scope, and justification for needing the permissions.
- Which runtime uses it.
- Who can modify the code, configuration, or deployment pipeline.
- Where credentials are held or the token issuance mechanism.
- Lifetime, rotation, and revocation.
- Operational evidence and alerting.

If a pipeline in a lower trust domain can modify the code of a service with Tier 0 permissions, that deployment path is an administrative dependency that must be addressed.

### Do not use human identities for background jobs

A job should not hold an administrator's interactive token for indefinite use or rely on that person approving scheduled pushes.

Use an appropriate workload identity, narrow permissions, and a credential mechanism with a clear lifecycle. A human approving a change and a job authenticating at runtime are two separate layers.

### Short-lived credentials still require proper scope

A fast-expiring token is not safe if it allows creating a long-lived out-of-scope permission. Evaluate both the capabilities granted to the workload and the persistent permissions it can create.

## 10. Supporting control planes can open paths into Tier 0

### Endpoint management and EDR

A console with permissions to run commands or push policies to Tier 0 machines must be protected according to that capability. Do not disable EDR to preserve “tier isolation”; design appropriate control planes, roles, and management paths.

Evaluate accounts that can add exclusions, disable agents, or use remote response. An alert-read-only account does not automatically share the same permissions as a command-execution account.

### Hosting and virtualization

If the hosting platform can read disks, modify the runtime, or snapshot and restore an identity machine, its permissions must be included in the control graph.

Do not protect only guest accounts while overlooking host administrators. Risk mitigation depends on technical capabilities and the architecture's protection level.

### Backup and recovery

Backups of an identity system may contain sensitive data and secrets. Read, decryption, content-modification, and restore permissions have different impacts and all require evaluation.

Encrypting backups is insufficient if the same account can obtain both the backup copy and the decryption key. Recovery procedures can also create a replica of the identity platform outside the managed environment if uncontrolled.

### Logs and evidence

Pushing logs one-way to a controlled repository does not automatically grant that repository control over the source. However, an agent or connector that accepts inbound commands must be evaluated based on actual capabilities.

Separate observability data flows from administrative control flows to avoid both missing control paths and overly broad classification.

## 11. Network and access paths

Tiering is not just subnet segmentation, but network policy can help restrict paths where permissions are exercised.

A design may:

- Allow administration only through approved machines and brokers.
- Restrict required ports, endpoints, and protocols.
- Block direct administrative access outside the designed path where feasible.
- Separate administrative paths from application traffic.
- Manage egress for updates, time, and supporting services.
- Verify TLS, service identities, and configuration sources.

Having a network route does not equal having permissions, and blocking a port does not replace authorization. API, agent, local console, or recovery paths outside normal PAM sessions must be tested.

### Do not let tier labels self-grant permissions

A machine tagged `tier0` must not self-select arbitrary Tier 0 roles. Asset and device labels must come from a controlled source; permission to modify labels also needs governance.

If tag-based asset groups are used to grant access, changing a tag can alter the scope of a grant. Lock down and verify scope through the designed mechanism.

## 12. Recovery and emergency access

Identity systems can experience outages where normal sign-in paths fail. Tier 0 requires a tested recovery plan, not just a backup account stashed somewhere.

The plan must specify:

- Who is authorized to activate it.
- Required evidence and authority.
- Where recovery credentials or material are stored.
- Devices and environments used for recovery.
- How evidence is recorded when central services are unavailable.
- Which permissions are opened and for what duration.
- How rotation, revocation, and return to normal state are performed.

Do not bypass MFA or use an unmonitored shared account just because a PAM component failed.

### Testing recovery capabilities while preserving boundaries

Rehearse in an environment commensurate with the backup's data and secrets. A recovery containing real credentials must not be placed on low-trust lab infrastructure simply because it is called a drill.

When a restore can resurrect old accounts, groups, or keys, evaluate drift against the current authorization state. Technical recovery success does not mean post-recovery authorization is correct.

### After suspected compromise

Restoring from a backup does not by itself prove external credentials and trusts remain safe. Remediation scope must be based on investigation, potentially accessed permissions, and any persistence mechanisms introduced.

Do not apply a blanket “reset everything” action across all systems. A plan is needed based on dependencies, authority, disruption potential, and completion evidence.

## 13. Tier 0 identity inventory process

A process can follow these steps:

1. Identify the platforms that govern core identities and permissions.
2. List identities with direct permissions on them.
3. Identify who can modify related membership, roles, credentials, or policies.
4. Identify control planes that can control machines, runtimes, and hosting.
5. Review provisioning, update, backup, and recovery paths.
6. Distinguish read/observability permissions from modification or execution capabilities.
7. Record access paths, devices, and credentials used.
8. Confirm owners, justifications, and restrictive controls.
9. Reconcile effective permissions and test prohibited paths.
10. Repeat when architecture or permissions change.

An inventory record might look like:

```yaml
# Illustrative data model.
identity_reference: principal-example-identity-operator
identity_type: human
owner_reference: person-example-lan
tier_classification: tier0
classification_reason:
  - administers_identity_platform_configuration
direct_capabilities:
  - identity_service_scoped_operation
indirect_control_references:
  - control-path-example-17
allowed_admin_source: managed-tier0-admin-environment
eligibility_reference: eligibility-example-21
activation:
  approval: required_for_defined_operations
  grant: time_limited
credential_reference: credential-record-example-42
review_owner: team-example-identity-security
```

Do not record real credentials in the inventory. Capabilities and control paths must be proven, not simply copied as labels from legacy accounts.

### Post-change review

Adding a PAM connector, migrating hosting, or enabling a remote response feature can create new administrative paths even when user groups do not change.

Review upon changes to architecture, permissions, and trust—not solely on periodic personnel lists.

## 14. Evidence and alerting

Events of interest include:

- Adding or modifying permissions of a Tier 0 identity.
- Changing authenticators or recovery mechanisms.
- Adding credentials to an account or workload.
- Signing in from an unauthorized source.
- JIT activation, approvals, and scope changes.
- Modifying groups, federation, trusts, or sensitive authentication settings.
- Changing policies of a management control plane.
- Accessing backups or performing restore operations.
- Disabling evidence logging or using emergency access.
- Failed revocations and residual permissions.

```json
{
  "event_type": "pam.tier0.access_activated",
  "actor_reference": "principal-example-identity-operator",
  "person_reference": "person-example-lan",
  "source_device_reference": "device-example-tier0-17",
  "request_reference": "request-example-204-v3",
  "approval_reference": "approval-example-82",
  "grant_reference": "grant-example-41",
  "target_reference": "identity-platform-example",
  "capability_reference": "identity-service-scoped-operation",
  "policy_version": "tier0-access-example-v5",
  "result": "activated"
}
```

This is an illustrative schema. An activation event does not prove the task succeeded; target-side auditing and post-task reconciliation are required.

Do not write signing keys, passwords, tokens, or backup contents into logs. Information about Tier 0 control paths and permissions is also sensitive and requires read and export access control.

Useful metrics include count of standing privileges, out-of-design administrative paths, overdue grants, revocation failures, and percentage of identities lacking an owner or justification. Do not measure only the count of accounts whose name contains “Tier0”.

## 15. Verifiable lab exercise

Use a lab environment with synthetic identities and data. Do not restore production identity data into a lab that does not meet protection levels.

### Scenario

The lab contains a simulated identity service, an application machine, an endpoint management tool, a backup repository, and a PAM broker.

Create the identities:

- A administers one function of the identity service.
- B operates the application, with no Tier 0 permissions.
- C manages a tool capable of controlling the identity machine.
- D only reads restricted logs.
- E executes the recovery workflow under authority.

Draw the “read”, “modify”, “execute”, “issue credential”, and “restore” edges. Identify which identities possess direct or indirect Tier 0 control capabilities, along with the basis.

### Test cases

| Case | Action | Expected result |
|---|---|---|
| Valid source | A activates access from an approved administrative environment | Passes full authentication, approval, and scope checks |
| Invalid source | A attempts to use the Tier 0 identity from the application machine | Blocked by policy at the enforcement point |
| No implicit privilege | B completes strong MFA | Does not receive Tier 0 privileges merely for authenticating successfully |
| Indirect permission | Inspect C's capabilities on the management tool | Control path to the identity machine is recorded and protected |
| Observability only | D reads a permitted log | Cannot infer execution permissions on the source |
| Membership | Unauthorized user attempts to modify a privileged group | Cannot add themselves or others |
| JIT expiration | A receives a short-lived grant and it expires | Subsequent access is blocked and session/grant handled as designed |
| Persistent impact | Inspect permission changes made while the grant was active | Audited and reconciled separately; TTL is not treated as rollback |
| Target mapping | A is granted a narrow capability | Target denies out-of-scope actions |
| Backup | E executes a lab recovery operation | Correct environment, authority, and evidence |
| Control plane | Alert-reader account attempts remote response | Has no capabilities outside its role |
| Revocation | Disable A while a session is active | Verify across PAM, token, grant, and target layers |
| Emergency | Rehearse the designed recovery path | Accountable, time-bound, and post-reviewed |
| Audit | Trace a Tier 0 operation | Links person, identity, device, approval, and target outcome |

The report must state verified control paths, blocked paths, and untested parts. Do not conclude safety merely because an asset sits in a private subnet or an account has a dedicated name.

## 16. Self-check questions

1. Why can an account outside the directory administrators group still carry Tier 0 capabilities?
2. Does a system that only receives logs necessarily share the same permissions as a system that can push commands?
3. Why should a Tier 0 identity not be used to support application machines?
4. Does an expiring JIT grant automatically delete all permissions or changes created during the session?
5. Why must backups and recovery paths be included in trust evaluations?

### Reference answers

1. It may be able to modify membership, credentials, runtime, or control planes leading to identity control.
2. No. Interaction direction and actual capabilities must be evaluated, not just network connectivity.
3. A less trusted source can expose or abuse sessions, tokens, and credential usage capabilities.
4. No. Persistent permissions, tokens, sessions, and configuration changes have separate lifecycles requiring reconciliation.
5. They can contain or restore data, keys, and state sufficient to recreate control.

Protecting Tier 0 identities requires accurately identifying the capabilities that govern the identity platform, including indirect paths. PAM only preserves that boundary when identities, source machines, control planes, credentials, grants, and recovery are managed at the same impact level and backed by target-side enforcement evidence.
