# Cloud administrator identity

## 1. What is a cloud administrator identity?

A **cloud administrator identity** is an identity capable of performing critical administrative actions across a cloud environment, directly or by assuming another role. These actions may include resource management, modifying access policies, creating identities, managing keys and secrets, configuring networking, or controlling monitoring systems.

In Privileged Access Management (PAM), what must be identified is **actual impact capability**, not merely account names or role names. An identity without "admin" in its name can still be highly sensitive if permitted to edit trust policies, issue credentials for other accounts, or alter code of a broad-privilege workload.

For example, an engineer with VM management permissions may not hold admin rights over the entire cloud environment. Conversely, someone allowed to modify policies of a deployment role may expand their own privileges even without holding a role named "Administrator".

This lesson in the Privileged Identities chapter helps learners:

- Distinguish cloud admin identities from OS admin accounts and workload identities.
- Identify direct, inherited, and indirect paths to privilege.
- Design the lifecycle of granting, activating, monitoring, and revoking admin privileges.
- Manage identity federation, credentials, temporary sessions, and emergency access.
- Identify evidence needed for auditing and responding when an identity is compromised.

Examples in this lesson use a cloud-neutral model. Naming and authorization rules vary across platforms; when implementing, map the model to the target environment's mechanisms.

## 2. Distinguishing identity, role, credential, and session

One administrator can appear across multiple objects in an access chain. Lumping them all together as "admin account" makes inventories and revocations prone to missing active rights or sessions.

| Concept | Meaning in this lesson | Example |
| --- | --- | --- |
| Source identity | Identity used to prove who the human or workload is | Engineer's personal account in the organization's identity system |
| Cloud principal | Object recognized by the cloud authorization mechanism | Federated identity or a platform-supported security principal |
| Role or permission set | Description of allowed actions and applicable scope | VM operations role in a production project |
| Credential | Material used to authenticate or prove access rights | Key, certificate, or token |
| Admin session | An access instance with context and lifecycle | Temporary session assuming a role to handle a ticket |
| Accountable owner | Person or group able to justify the need and manage lifecycle | Payments infrastructure operations team |

On some platforms, a role is also a type of principal or is used to create a session principal. The table separates responsibilities for clearer analysis rather than claiming every cloud shares one object model.

A person may log in via a source identity, map to a permission set, and spawn multiple sessions via console and CLI. Removing an assignment at the source does not necessarily invalidate already-issued sessions immediately. Thus, PAM must govern both links between objects and the lifecycle of each access capability.

### 2.1. Cloud administration differs from administration inside a VM

OS administrative rights allow actions within the managed host. Cloud administrative rights can create or delete machines, alter network configs, adjust disk access permissions, or swap identities attached to workloads, depending on actual policy.

These two permission layers are not identical, yet can lead into one another. Someone controlling VM launch configuration can influence code or runtime inside the machine. Someone with permissions on the machine can reach workload credentials if safeguards are inadequate. Inventory both layers and the bridges between them.

## 3. Identity types to classify

### 3.1. Personal administrative identity

This is an identity tied to a specific individual serving assigned administrative duties. The typical model uses a regular work account plus a separate administrative context or account.

The goal is reducing standing privilege during daily activity while maintaining accountability. Account separation only adds value when permissions, usage conditions, and credentials are also governed properly.

### 3.2. Federated identity from the enterprise identity system

**Federation** allows the cloud to rely on a configured trusted identity system to authenticate users or receive their attributes. Users can obtain cloud privileges without maintaining separate cloud login passwords for each environment.

Federation does not constrain permissions automatically. Govern who receives roles, group or attribute mappings, resource scope, session conditions, and surviving local login paths.

### 3.3. Local or direct-login cloud identities

An environment may retain direct-login identities due to technical constraints, deployment history, or emergency plans. These are easily overlooked if an organization tracks only central identity system accounts.

Assign an owner, rationale for existence, authentication method, credentials, permissions, and review schedule to each identity. Never assume every local account is an emergency account.

### 3.4. Environment ownership or recovery identities

Some platforms feature special identities or mechanisms tied to environment ownership, access recovery, or special operations. Do not assume these behave like ordinary admin roles.

Separately identify ownership rights, recovery capabilities, contact info, authentication material, and custodians. A recovery email or external verification channel outside the cloud can become a path to taking over the environment.

### 3.5. Privileged automation identities

Deployment pipelines, infrastructure-as-code tools, and automated tasks can also hold cloud admin privileges. They are not human accounts, even if sharing the same permission set.

Manage them as workload identities: clear owner, purpose, authorized invocation sources, scope, and credential lifecycle. Never use a personal admin's credentials for a pipeline or use a shared service account as a daily operator identity.

### 3.6. Vendor or partner identities

Contractors, support units, and external teams may receive access via cross-tenant federation or dedicated personal accounts. Identify both the external identity and permissions in the target environment.

Contract termination must trigger access revocation at the organization, not merely asking the partner to delete accounts on their side.

## 4. Where do privileges live in the cloud?

### 4.1. Control plane and data plane

The **control plane** manages resources and configurations. The **data plane** handles operations on data or service functions.

For instance, creating a storage repository and altering its access policy is resource administration; reading objects inside it is a data operation. Depending on the authorization model, an identity may hold permissions in one plane without holding them in the other.

However, administrative rights can open paths to data. If a user can alter read policies, attach another identity, or modify data-processing code, they can unlock data access despite initially lacking direct read rights. Therefore, never conclude a role "cannot read data" solely from its current action list.

### 4.2. Scope and inheritance

Permissions may be assigned at organization, identity environment, account, management region, project, or individual resource levels. Naming and inheritance rules vary by platform.

A permission appearing narrow at the project level can become broad if the same identity holds rights at a parent level. Conversely, an organizational guardrail may block actions allowed by a local role. Determine **effective permissions** after combining all policy sources.

Do not apply one universal permission-evaluation rule across all clouds. Identity policies, resource policies, permission boundaries, and organization guardrails evaluate differently across platforms.

### 4.3. Permissions to watch beyond resource management

| Capability | Why it can carry high privilege |
| --- | --- |
| Editing groups, roles, or authorization policies | Can expand privileges for self or others |
| Editing identity federation configurations | Can change which people or sources the cloud trusts |
| Switching roles or assuming another identity | Can obtain broader rights than current permissions |
| Creating or retrieving credentials of other identities | Can exercise rights under that identity |
| Managing keys or secrets | Can open access to sensitive data and services |
| Editing privileged pipelines, scripts, or configs | Can act through the automated task's identity |
| Managing logs or monitoring configs | Can reduce detection and investigation capability |
| Administering backups and restores | Can read centralized data or destroy recovery capability |

These permissions must be evaluated along concrete impact chains. Not every permission in the table always grants full control, yet all warrant inspection in PAM inventories.

## 5. Inventorying cloud administrator identities

A useful inventory connects accountable owners, source identities, cloud permissions, and related credentials or sessions.

| Information group | Data to record |
| --- | --- |
| Identification | Stable identifier, display name, identity type, environment |
| Accountability | Owner, operations team, person validating need |
| Login path | Federation, local login, role assumption, PAM access |
| Permissions | Direct permissions, groups, inheritance, cross-environment links |
| Scope | Relevant resources, projects, accounts, or org scopes |
| Credentials | Credential type, management location, consumers, lifetime or rotation policy |
| Lifecycle | Grant date, reason, review date, expiration conditions |
| Observability | Auth logs, grant events, action logs, and revocation outcomes |

Stable identifiers prevent confusing two people with identical display names or renamed accounts. When federating systems, understand which attribute truly identifies the user; never assume caller-supplied strings or emails are always trustworthy.

Inventory sources can include identity systems, cloud policies, PAM, vaults, and usage telemetry. Exporting only members of a group named "Cloud Admin" misses direct assignments, local identities, or role-assumption paths.

Recently unused permissions are a signal for review, not absolute proof they are unnecessary. Recovery or periodic tasks appear infrequently; confirm with owners before revoking.

## 6. Designing roles around tasks

A request saying "need cloud admin" should be clarified into an explainable, bounded task.

| Task | Scope to analyze | Permissions not automatically included |
| --- | --- | --- |
| Operate application VMs | View status, perform operational actions on specific host group | Manage all identities and environments |
| Deploy an application | Update version and deployment config within application scope | Read all secrets or edit org logs |
| Network administration | Alter assigned network configs | Create identity admin accounts |
| Access administration | Manage groups or roles within authority | Self-approve all requests and delete evidence |
| Data incident support | Defined diagnostic or recovery actions | Standing read access to all data |
| Monitoring administration | Configure log collection and operations | Arbitrarily delete privileged activity history |

The table is an analytical starting point, not a verbatim role catalog. A specific platform admin action can carry indirect permissions broader than its business label suggests.

Separate production from test environments and avoid letting one identity hold broad permissions across every environment just for support convenience. However, separating accounts or projects does not establish a boundary if users still hold parent-level rights or cross-environment role assumption.

For sensitive tasks, separation of duties may forbid requesters from approving their own access. Inspect permission combinations too: someone able to edit both authorization policies and logs can bypass multiple controls even if each individual role looks reasonable.

## 7. Identity federation and temporary privilege grants

### 7.1. A typical access flow

In a federated model with PAM, an administrative flow may proceed as follows:

1. Administrator authenticates with a personal identity at the enterprise identity system.
2. Policies verify conditions such as authentication method and managed admin device.
3. User requests privilege for a specific resource, task, and duration.
4. System validates request eligibility, applies policy approval, and activates the right permission set.
5. Cloud issues or accepts a session matching the granted scope.
6. Actions across console, CLI, or API are recorded at appropriate points.
7. Upon completion, system handles role assignments, sessions, and issued credentials.

```mermaid
flowchart TD
    A[Cloud administrator] --> B[Authenticate personal identity]
    B --> C[Check conditions and work request]
    C --> D{Granted?}
    D -->|No| E[Deny and record reason]
    D -->|Yes| F[Activate scoped, time-bound role]
    F --> G[Console, CLI, or API session]
    G --> H[Action on cloud resource]
    H --> I[Logs and evidence]
    G --> J[Terminate or revoke]
    J --> K[Verify active permissions and sessions]
    K --> I
```

PAM may orchestrate requests, manage credentials, or broker sessions depending on deployment. Some permissions are enforced directly by cloud mechanisms. Identify which component enforces each step rather than assuming every cloud operation traverses a PAM proxy.

### 7.2. Managing trust relationships

Federation and role assumption require rules defining which identity sources are trusted and which permissions they map to. Changes to these rules are high-privilege changes.

Inspect:

- Which identity sources and subjects may assume roles.
- Which attributes or groups decide permissions, and who can edit them.
- Which environment scopes the trust relationship unlocks.
- Lifetime, conditions, and evidence tied to role-assumption sessions.
- How unauthorized edits to trust configurations are detected and revoked.

A narrow list of eligible users is insufficient if another group can edit the rule itself to add people to that list.

### 7.3. JIT and JEA must work together

JIT reduces standing privilege by enabling activation on demand. JEA bounds administrative actions to just enough; implementation relies on platform mechanisms.

Granting an environment-wide admin role for one hour solves only part of the exposure duration. If the task is merely restarting one application's host group, actions and scope must still be narrowed.

Not every cloud supports separating every action to the desired granularity. When hitting limits, document remaining broad permissions, rationale, duration, and supplemental controls rather than describing those permissions as fully constrained.

## 8. Console, CLI, and API are paths exercising the same privilege

Administrators may use web consoles, CLI tools, SDKs, or infrastructure-as-code tools. The same identity can exhibit different effective permissions across sessions due to role-assumption methods, token issuance timing, or applied policies.

### 8.1. Console sessions

Web sessions must link to the source identity, cloud role, and login conditions. Signing out of one UI or disconnecting a PAM session must not be assumed to invalidate all tokens or other sessions.

Session credentials and browser data are also sensitive assets. A compromised admin device can undermine prior authentication steps.

### 8.2. CLI or SDK sessions

Administrators may obtain temporary credentials to call APIs. Know where tools cache them, which applications can use them, their lifetime, and whether early revocation is supported.

Never place credentials in source code, command history, or shared tickets. If an operational pattern requires copying tokens manually, evaluate how to limit token exposure and unapproved out-of-band usage.

### 8.3. Automation

A pipeline should use a workload identity dedicated to its task. If a pipeline uses an individual administrator's credential:

- Distinguishing human actions from automated actions becomes difficult.
- That person transferring teams or leaving can disrupt the pipeline.
- Permission scope is usually broader than the task needs.
- Revoking one credential can impact uninventoried consumers.

Separating identities is the first step; still govern who edits the pipeline, who triggers it, runtime environment rights, and deployed workload permissions.

### 8.4. Screen recording does not cover all cloud actions

Session recording helps for PAM-supported flows, yet API or SDK actions require matching logs. Even with web UI recordings, cloud-side events remain vital to confirm target resources, actions, and outcomes.

Verify which event types are actually logged, whether control-plane or data-plane, enabled in required scopes, and where they forward. Do not assume all data-read actions are thoroughly logged simply because admin logging is enabled.

## 9. Example: granting operational access to a production application

### 9.1. Context

Engineer Mai belongs to the payments application operations team. The team currently holds broad admin roles in production for support convenience, even though most work requires only viewing status and restarting application host groups.

The goal is replacing standing privilege with task-matched access while preserving incident-response capability. Ticket `INC-9154` asks Mai to handle host group `payment-app`.

### 9.2. Proposed design

| Component | Illustrative decision |
| --- | --- |
| Source identity | Mai's personal administrative identity in the enterprise identity system |
| Cloud scope | Production environment of the payments application |
| Resources | Designated `payment-app` host group |
| Actions | View status and perform approved restart operations |
| Conditions | Strong authentication, compliant admin device, valid on-call duty |
| Activation | JIT tied to `INC-9154`, policy-based approval |
| Duration | E.g., maximum 30 minutes |
| Out of scope | IAM administration, creating credentials for others, altering logs, modifying unrelated resources |
| Closure | Remove temporary grant, handle sessions and tokens, reconcile evidence |

The 30-minute limit is illustrative for this example. Choosing actual durations must factor in task needs, renewal capabilities, and real limits of tokens or sessions.

### 9.3. Expressing authorization intent

The JSON below is an **illustrative model**, not configuration loadable directly into a cloud or PAM product. Action and resource names must map to the target environment's enforcement mechanisms.

```json
{
  "requestId": "INC-9154",
  "subject": {
    "identityType": "humanAdministrator",
    "sourceIdentity": "admin-mai"
  },
  "target": {
    "environment": "production",
    "application": "payment",
    "resourceGroup": "payment-app"
  },
  "allowedActions": [
    "compute.readStatus",
    "compute.restartApprovedInstances"
  ],
  "activation": {
    "mode": "justInTime",
    "maxDurationMinutes": 30,
    "requireStrongAuthentication": true,
    "requireApprovedAdminDevice": true
  },
  "evidence": [
    "sourceIdentity",
    "cloudSessionIdentity",
    "grantDecision",
    "resourceActions",
    "revocationOutcome"
  ]
}
```

This action list does not automatically disable privileges Mai holds from other sources. Upon rollout, revoke old broad roles after verifying the new flow meets task needs.

If scope depends on resource tags or attributes, control who can edit those tags or attributes as well. An identity able to edit scope-defining conditions itself renders resource limits meaningless.

### 9.4. Verifying behavior

An implemented design should be verified against scenarios:

- Mai executes granted operations on the right host group.
- The same session cannot perform equivalent operations on another application.
- Cannot create credentials or edit IAM policies outside scope.
- Inherited permissions and role-assumption paths do not restore broad administration.
- Upon termination, new session issuance is blocked and issued sessions are handled per design.
- Logs correlate source identity, cloud session, ticket, and affected resources.

These are criteria for an actual system, not commands required by this lesson.

## 10. Vault and credential lifecycle

### 10.1. Managing remaining long-lived secrets

Where passwords, access keys, or long-lived authentication material persist, know which identity owns them, who uses them, and which resources they can affect. Vaults can support custody, issuance, and policy-based rotation.

Placing credentials in a vault does not narrow the underlying identity's permissions. An environment-wide admin key remains highly sensitive even when centrally stored.

For credentials used by tools or pipelines, rotation requires plans to update consumers, verify outcomes, and handle failures. Changing a secret in one place while overlooking dependents can cause both outages and lingering old access.

### 10.2. Preferring temporary access where appropriate

Federation, role assumption, and short-lived credentials reduce the need to issue long-lived admin keys to individuals. Benefits depend on controlling recipients, permission scope, and validity duration.

Temporary credentials are not inherently immune: while still valid, holders can invoke granted actions absent matching preventative conditions.

### 10.3. Distinguishing revocation actions

| Action | Impact to verify | What must not be assumed |
| --- | --- | --- |
| Disable source identity | Blocks new authentication or session issuance per mechanism | All existing cloud sessions terminate immediately |
| Remove group or permission assignment | Alters ability to receive or use rights per platform | Previously issued tokens stop working |
| Disable or rotate credential | Blocks continued use of old material per auth mechanism | Already-spawned connections and jobs halt |
| Terminate brokered session | Cuts the access path managed by the broker | Other tokens or direct paths are also blocked |
| Target-side revocation | Enforces control where privileges are exercised | Everywhere synchronizes instantaneously |

If early revocation is unsupported for a token type, record remaining lifetime and suitable containment measures. Do not report revocation complete solely from a "removed from group" status.

## 11. Ownership identities and emergency access

### 11.1. Protecting ownership and recovery

Identify mechanisms able to recover or transfer environment ownership, including special identities, contact channels, and verification material. Management depends on the platform and cannot be inferred from routine role administration.

Questions to answer:

- Who is accountable for the ownership identity or mechanism?
- Who holds authentication material and who is authorized to use it?
- Does the recovery channel depend on one individual or a system prone to access loss?
- How are usage events or edits to recovery info detected?
- If the accountable person leaves, how is handover verified?

Securing cloud accounts while leaving recovery email or external verification channels exposed can leave an environment takeover path open.

### 11.2. Break-glass has purpose and lifecycle

Break-glass is an emergency access mechanism for defined scenarios, such as the primary identity system failing and needing recovery. Special ownership identities and break-glass accounts may relate, yet should not be treated as identical objects by default.

Specify:

- Usage conditions and authorized activators.
- Permissions and scope required for recovery.
- How access material is safeguarded, including when primary components fail.
- How alerts are generated and surviving evidence collected.
- Termination, credential rotation when needed, and post-use review.

Do not disable every control merely to avoid primary identity dependencies. Backup authentication and evidence collection must match anticipated outage scenarios.

Emergency mechanisms require controlled drills. An account named "emergency" lacking usable credentials or depending on the broken system proves no recovery capability.

## 12. Cloud administrator lifecycle

### 12.1. Starting the job

Confirm owner, work group, environment, and task. Provision or link personal identity, configure authentication and device conditions, and grant eligibility to request the right role.

Eligibility to request a role does not mean constantly holding that role's permissions. JIT models should clearly distinguish eligible state from active state.

### 12.2. Changing teams or responsibilities

Review groups, direct grants, cross-environment links, and approval rights. Merely adding new rights while keeping all old ones causes privileges to accumulate over time.

Cloud roles, identity-system permissions, and PAM admin rights must be reconciled together. Someone switching teams may lose a cloud role yet retain rights to edit the group that grants that exact role.

### 12.3. When access is no longer needed

Revoke assignments, role eligibility, and related credentials. Handle active sessions and hand over ownership of service identities previously managed by that person.

Do not rush to delete evidence linked to departed personnel. Traceability must preserve who acted historically per organizational retention policies.

### 12.4. Periodic and event-driven reviews

Reviews must compare permissions against tasks, usage, owners, and indirect paths. Events such as org restructuring, adding cloud environments, or changing identity platforms can also shift effective scopes.

Rubber-stamping a list of names is insufficient if reviewers do not know what those permissions allow or where they inherit from.

## 13. Responding when an admin identity is suspected of compromise

### 13.1. Scope determination and stopping ongoing access

First identify source identity, cloud principals, sessions, assumed roles, and potentially affected resources. Containment may include blocking new logins, removing role eligibility, disabling credentials, and handling sessions at enforcement points.

Use a trusted administrative path to conduct response. If admin devices or identity sources are suspected compromised, continuing via the same path can expose remediation steps.

### 13.2. Hunting for persistence

Beyond the initial session, look for changes creating backdoors:

- Newly created identities or credentials.
- Altered groups, roles, policies, or trust relationships.
- Permissions granted to external parties or other environments.
- Modified pipelines, scripts, and workload configs.
- Accessed keys, secrets, data, or backups.
- Disabled logs or monitoring configurations.

Changing one person's password alone may be insufficient if the attacker created another identity or widened trust relationships.

### 13.3. Retaining evidence and recovering

Preserve events needed to connect source identity, cloud session, actions, and resources. Protect collected data from unauthorized alteration or deletion while restricting viewers.

After containment, verify trust and authorization configs, revert unauthorized edits, handle exposed credentials, and inspect related workloads. Re-granting access to users should rely only on verified clean states.

If revocation cannot be confirmed in one place, record that location and remaining limitations. Response status must reflect actual effective permissions rather than merely sending an account-lock command.

## 14. Evidence and governance metrics

### 14.1. Evidence chain

An administrative operation should connect the chain:

**originating human or workload -> work request -> grant decision -> cloud session -> action on resource -> revocation outcome**.

Required data typically includes stable identifiers, timestamps, roles or permission sets, scope, request or session IDs, and action outcomes. A standalone display username is rarely enough to correlate across systems.

Identity-source logs show login; PAM logs show PAM-managed decisions or sessions; cloud logs show cloud-recorded actions. Do not assume any single source fully replaces the other two.

Permissions to change log configs, read records, and delete evidence must be governed as sensitive privileges. Retention and granularity must match organizational operational, audit, and data-protection needs.

### 14.2. Useful metrics

| Metric | Meaning to inspect |
| --- | --- |
| Number of identities with standing admin rights by environment | Where large exposure windows remain |
| Admin privileges lacking an owner or rationale | Inventorying and accountability gaps |
| Local identities outside primary federation flows | Login paths needing separate tracking |
| Long-lived credentials tied to human admins | Reliance on secrets easy to copy or forget |
| Temporary grants still active after task completion | Effectiveness of privilege termination in practice |
| Time from revocation decision to access loss | Responsiveness at enforcement points |
| Sessions uncorrelatable to source human or workload | Accountability gaps |
| Break-glass usage counts and review outcomes | Reliance on exceptions |

Metrics require measurement scope. Rising federated login counts do not prove local accounts, long-lived keys, and legacy role-assumption paths were revoked.

## 15. Common mistakes

| Practice | Issue | Remedy |
| --- | --- | --- |
| Treating accounts with "admin" in the name as all privileged identities | Misses indirect rights, automation identities, and external links | Inventory by impact capability and privilege paths |
| Granting full production rights for quick support | Scope exceeds need and resists selective revocation | Task-based roles, resource scoping, and JIT |
| Assuming federation solves authorization | Central auth can still map to overly broad permissions | Manage groups, mappings, conditions, and actual cloud rights |
| Using personal keys for pipelines | Mixes human accountability with automation | Separate workload identities and managed credentials |
| Recording only web sessions | Misses CLI, API, and automated actions | Combine identity, PAM, cloud, and target logs |
| Locking user and claiming full revocation | Sessions, tokens, or new identities may remain usable | Handle each access capability type and verify effect |
| Treating emergency accounts as daily work accounts | Exceptions become standing privilege | Usage conditions, alerts, duration limits, and reviews |
| Believing resource admins cannot read data | May miss policy, code, or credential manipulation paths | Trace paths from admin rights to data |

## 16. Practice: building an identity profile

Suppose an engineer holds VM operational rights in production, receives an extra support role in another environment, and holds a key used by an automation tool.

Build a profile containing:

1. Source identity, cloud identifier, and accountable person.
2. Direct, inherited, and role-assumption permissions.
3. Needed tasks, permitted resources, and environments.
4. Related console, CLI, API sessions, and credentials.
5. Plan to move standing rights to task-based access.
6. Approach to separate the automation tool from personal identity.
7. Revocation steps when the person changes teams.
8. Evidence confirming no out-of-scope access remains.

The key is explaining every access capability and how it terminates. If active tokens or cross-environment roles remain unknown, record that as an inventory gap needing resolution before concluding revocation is complete.

## 17. Key takeaways

Cloud administrator identities are defined by effective permissions and paths leading to privilege, not merely account names. Sound management links source identity, roles, resource scope, credentials, sessions, and owners.

In PAM, the objective is granting the right privilege for the right task, reducing standing rights, governing console alongside CLI and API, protecting emergency paths, and verifying revocation with evidence where privileges are exercised.
