# Built-in administrator account

## 1. Objectives and context

In the **Privileged Accounts** chapter, a *built-in administrator account* is an administrative account pre-integrated into a system or product to serve platform administration functions. This account may appear immediately upon installation, initialization, or commissioning of an appliance.

In PAM, this is an account group requiring clear identification and management because it typically holds strong privileges, can exist outside centralized identity systems, and is easily shared by multiple people. Management must include permission inventory, least privilege, access path restrictions, credential protection and rotation, session monitoring, and retaining evidence for audits and incident response.

After this lesson, you can:

- Distinguish built-in administrative accounts from user-created administrative accounts, service accounts, and emergency accounts.
- Identify accounts by target system and actual identifier rather than relying solely on name.
- Evaluate permission scope, authentication methods, and dependencies before changing account state.
- Choose appropriate credential storage, rotation, and usage controls.
- Explain the limitations of renaming, password disabling, JIT, and session recording.

## 2. What is a built-in administrator account?

### 2.1. Core characteristics

A built-in administrator account is an account pre-defined by the platform for an administrative purpose. Familiar examples include the built-in Administrator account in some Windows systems, the `root` account on Unix/Linux-style systems, or the built-in administrative account of appliances and applications.

These examples do not imply identical behavior. Authentication methods, permission scope, and the ability to rename, disable, or delete the account vary across platforms and configurations. An account may hold special privileges due to its intrinsic system identifier or semantics, not merely from being added to an administrative group.

Therefore, evaluate on the actual target system:

- Which account is genuinely built-in?
- By what name or identifier does the system recognize it?
- What permissions are attached to it and what limits exist?
- Which login or usage methods does it permit?
- Which operational or recovery components still depend on it?

Display name is only one attribute. A renamed account may still be the built-in account, whereas a manually created account named "admin" is not necessarily a built-in account.

### 2.2. Do not conflate closely related concepts

| Concept | Meaning | Point to distinguish |
| --- | --- | --- |
| Built-in administrator account | Pre-defined by platform for administration | May have special behavior and unique management constraints |
| Custom-created administrative account | Created and granted permissions by organization or deployer | Permissions are usually assigned via roles, groups, or policies |
| Default administrative account | Account used initially per product workflow | May be built-in or created during initialization |
| Default credential | Initial value or authentication method provided by deployment process | Means of authentication, not the account itself |
| Service account | Identity used to run applications or tasks | Built-in admin accounts should not automatically be used for this purpose |
| Emergency account | Identity prepared for recovery situations | Only a usage role of an account if corresponding design and procedures exist |

A built-in account does not necessarily have a common default password, and not every default account holds high administrative privileges. Actual state must be verified rather than inferred from labels.

### 2.3. Login and identity existence are two separate things

A platform may still need a privileged identity for internal operations even when humans are disallowed from logging in directly with that identity. For instance, restricting direct `root` login does not mean all processes running with `root` privileges cease to exist.

Accordingly, when saying "disable the account", specify what is being changed: account state, password authentication, remote login, console access, or another specific method. These changes are not necessarily equivalent.

## 3. Permission scope must tie to the administrative domain

Two accounts with the same name belonging to two different systems can be two completely separate subjects. For example, a local administrative account on host A and an identically named account on host B do not become one identity merely because their names match.

Similarly, local administrative accounts, identity-domain administrative accounts, and application administrative accounts must be distinguished by where they exist and are authorized.

An identification record should link at least:

> Resource or administrative domain → account identifier → current name → account type → permission scope.

The phrase "full privilege" must also be understood within scope. An account may hold very high permissions over one server or application, yet remain subject to boundaries, protections, or limits enforced by the underlying platform. Do not infer unlimited permissions across the entire infrastructure from administrative rights on a single target.

Conversely, a local account with strong permissions can affect credentials, data, and configurations residing on that host. If those assets open paths to other systems, the impact scope can extend beyond the initial target. Identify concrete impact paths and required conditions.

## 4. Why does this account group matter to PAM?

### 4.1. Can sit outside centralized identity management

An organization may revoke an employee's account in the central identity system without handling local administrative credentials that person previously knew. If the password or key remains valid, offboarding or role transfer may not have ended access capability.

Therefore, human lifecycle management must connect to shared privileged credentials and target systems outside the central domain.

### 4.2. Easily loses accountability

If multiple people log in using the same built-in account, target logs may record only that account name. When changes or incidents occur, determining who acted is difficult without an additional correlation chain.

PAM can help connect personal identity, request, credential issuance, or opened session to the account at the target. However, if users can still retrieve the credential and take another unlogged path, the accountability chain can break.

### 4.3. Credential reuse increases blast radius

Using the same administrative password or key across multiple hosts can allow exposure of one value to affect many targets. Cloning hosts or deploying from a template can also inadvertently duplicate credentials if provisioning workflows do not address it.

The goal is to manage distinct credentials per appropriate scope and be able to change them per target. Putting a secret into a vault does not solve reuse if all targets still accept that same secret.

### 4.4. Can be a critical recovery path

When the identity system or PAM gateway fails, the built-in account may be part of a platform-supported recovery path. That does not make it an account permitted for arbitrary use.

If used for emergencies, define in advance the usage conditions, decision-maker, how authentication means are obtained, access paths, and post-use handling. Also check for circular dependencies: a recovery credential stored only inside the broken vault will not help in that situation.

## 5. Inventorying before making changes

### 5.1. Information needed

| Information group | Details to establish |
| --- | --- |
| Resource | Server, appliance, application, or domain to which the account belongs |
| Identifier | Internal identifier if any, current name, markers confirming built-in status |
| Permissions | Special privileges, groups, roles, and effective constraints |
| Status | Enabled or not, lock status, and still-accepted authentication methods |
| Access paths | Console, remote login, API, broker, or other mechanisms |
| Credential | Authentication factor types and management references; do not store secret values |
| Owner | Person accountable for the resource, account, and credential lifecycle |
| Users | Human groups or workloads currently able to use the account |
| Dependencies | Services, scheduled jobs, backups, integrations, or recovery procedures involved |
| Evidence | Log sources, session data, and how it links to personal identity |
| Access termination | How to revoke usage permissions, sessions, tokens, and authentication factors |

An account may accept multiple authentication methods. Changing a password does not necessarily address login keys or other still-permitted methods. Disabling remote login for one protocol does not necessarily block console or other access paths.

### 5.2. Confirm operational dependencies

Before changing credentials or restricting logins, identify which applications and tasks use the account. Pre-existing misuse may exist, such as a business service running under a built-in administrative account.

Discovering a dependency does not mean maintaining it indefinitely. Plan a migration to a dedicated service identity with required permissions while confirming jobs continue operating after transition.

No recent login events does not prove the account is unneeded. It may only be used in an infrequent task or a recovery procedure that has not occurred. Cross-check usage data with owners and operational design.

## 6. Choosing status and usage purpose

No single action fits every built-in account. Decisions must rest on platform capabilities, needs, and recovery paths.

| Situation | Handling direction to consider | What must be confirmed |
| --- | --- | --- |
| Direct login unneeded and platform allows restriction | Block or disable corresponding login methods | Does not break internal operations and valid admin paths remain |
| Needed for installation or initialization | Use only within defined deployment scope | End of initialization phase, handle credentials, transition to routine admin |
| Needed for emergency recovery | Maintain a separately managed recovery path | Independent of expected failure modes, with evidence and periodic testing |
| Still used for routine operations | Gradually migrate to personal accounts and narrow delegation where possible | Work completes without sharing broad admin privileges |
| Product forces retaining certain account capabilities | Record limitations and add access path, credential, and monitoring controls | Permissions and exceptions understood, with clear owner |

Do not arbitrarily delete or alter a platform account without confirming product support and consequences. Some characteristics of built-in accounts cannot be modified like regular accounts.

Renaming can align with management conventions where the platform permits, yet is neither an authentication control nor a privilege-reduction measure. If the internal identifier and permissions remain unchanged, access capability still requires control by other layers.

## 7. Reducing direct use with least privilege and JIT/JEA

### 7.1. Prioritize personal identities and task-based delegation

For routine work, consider having administrators use personal identities and receive permissions to perform exact required functions. For instance, needing to restart a service does not itself require logging in as the built-in admin account and editing all configurations.

Benefits include clearer accountability and reduced sharing of strong credentials. However, examine delegated permissions, parameters, and other access paths to avoid creating a narrow interface that still permits arbitrary execution behind it.

### 7.2. Understand which layer JIT restricts

For a built-in account with intrinsic privileges, JIT can restrict when users are allowed to open a session, receive credentials, or pass through a broker. This does not necessarily make the account itself low-privilege once outside the usage window.

For example, an engineer is allowed to open an administrative session on host A for 20 minutes. This limits using the account via the authorized mechanism. If the credential can still be used directly from outside that mechanism, the gateway timer does not guarantee access at the target has ended.

Therefore, determine which permissions are activated, which paths are opened, and which mechanism enforces the duration. JEA adds action and resource limits; a short window cannot substitute for limiting execution capabilities.

### 7.3. Ending usage permission differs from ending sessions

When a request expires, the system may stop opening new sessions or stop issuing credentials. Existing sessions, tokens, or connections may require separate handling per the target system's mechanisms.

Changing the password also does not guarantee all authenticated sessions terminate. Have a way to verify results and record remaining limitations rather than concluding success solely from displayed status.

## 8. Managing credentials with vault and rotation

### 8.1. Onboarding must reflect actual state at the target

An account recorded in a vault is not necessarily fully managed. Verify the exact target identifier, current valid credential, proper retrieval policies, and that credential changing actually works.

Where possible, a broker mechanism can use credentials on the user's behalf to reduce secret disclosure. With or without brokering, the initiator still needs authentication and correlation to target activity.

### 8.2. Verified rotation loop

A conceptual rotation workflow includes:

1. Verify the exact account, target, authentication methods, and dependencies.
2. Prepare a new value or new factor per supported mechanism.
3. Apply the change at the target and update management state accordingly.
4. Confirm the new factor works and handle old factors per policy.
5. Check dependent services or tasks.
6. Store outcomes, error parts, and accountable owner for follow-up.

Detailed ordering and multi-factor coordination depend on the platform. What matters is not treating "change request submitted" as "consistent state confirmed".

If target change succeeds while vault update fails, ability to retrieve the right credential may be lost. If only the vault updates while the target remains unchanged, the new factor fails while the old factor may remain valid.

Have reconciliation and management-state recovery procedures for failures. When an old secret has been exposed, do not default to restoring it back into use; select an approach suited to the incident state.

### 8.3. Avoid concurrent usage conflicts

If multiple people or tasks use the same account, rotating after one usage may affect another. Conversely, postponing indefinitely because a task is always running defeats credential control.

Identify active usages, authentication methods, and session policies. Long-term, separate service tasks from shared administrative accounts and reduce how many people need direct secret retrieval.

### 8.4. Handle credentials in deployment templates

Credentials should not be placed in host images, deployment code, or task outputs in ways that give multiple targets a shared secret. Every new resource must go through authentication factor initialization and proper onboarding.

When reprovisioning or replacing resources, reconcile identifiers again. A hostname may be reused, yet the new resource is not necessarily the same managed object as before. Relying solely on names can cause vaults or inventory systems to attach the wrong credential.

## 9. Example: onboarding a local built-in admin account into PAM

### 9.1. Context

An operations team manages 12 servers. Each host has a local built-in admin account, yet the team uses the same password. Everyone knows the password and accesses directly. A maintenance job on two hosts also uses this account.

There are three distinct issues:

- Reused credentials increase the number of resources affected if one secret leaks.
- Shared accounts weaken accountability.
- Dependent tasks may break if credentials change or logins are restricted before migration.

### 9.2. Transition design

| Phase | Work to perform | Result evidence |
| --- | --- | --- |
| Inventory | Confirm each target, account identifier, and authentication methods | Per-host account catalog |
| Dependency analysis | Identify people and tasks currently using it | Owners, needs, and transition plan |
| Prepare routine administration | Use personal identities, task-based permissions, and controlled access paths | Legitimate work succeeds within scope |
| Separate tasks | Move maintenance to appropriate service identity | Tasks operate and no longer need built-in admin credentials |
| Credential management | Apply distinct factors per target and onboard to management | Confirmed state at vault and target |
| Restrict legacy paths | Block unneeded access methods per platform capability | Verify allowed and blocked paths |
| Monitoring, recovery | Track usage and test chosen recovery path | Alerts, session evidence, recovery test results |

The number 12 only illustrates the scenario and does not form a standard scale. Transition plans must phase steps appropriately to the environment's criticality and testability.

### 9.3. Conceptual usage policy

The following pseudocode illustrates conditions to open a session, not a product deployment configuration:

```text
Access request:
  initiator = personal_identity
  target = approved_server
  account = built_in_identifier_on_that_exact_target
  purpose = documented_work
  duration = accepted_limit

Before opening session:
  check requester_permission, target, purpose, and conditions
  deny if no_longer_valid or out_of_scope
  open session using appropriate credential_management_mechanism
  log request_id, initiator, target_account, and session_id

Upon ending:
  stop allowing new_access under request
  handle related sessions_and_factors per target_mechanism
  rotate if policy_requires
  reconcile state and log remaining_errors
```

If users already knew the old password, merely asking them to switch to a broker while leaving that password valid does not end the legacy access path. Credentials and actual access methods must be handled per transition plan.

## 10. Monitoring and evidence

### 10.1. Events to observe

Useful events include credential retrieval, session opening, direct logins, authentication method changes, account status changes, permission changes, and sensitive configuration changes at the target.

Alerts may be needed when a built-in account is used outside authorized workflows, from unexpected sources, or under conditions where login should no longer be permitted. These signals must be correlated with approved changes and operational context; a single isolated failed authentication is insufficient to conclude compromise.

### 10.2. Accountability chain

| Layer | Evidence to connect |
| --- | --- |
| Personal identity | Who requested and authenticated to the management system |
| Decision | Purpose, target, account, and permitted duration |
| Access | Who received credential or opened session; timestamp and mechanism |
| Target activity | Account, source, session, action, and result |
| Termination | Access termination outcome, rotation, and errors needing handling |

Interactive session recording can support investigation yet does not cover every path such as console, API, or automated tasks. Combine session data with appropriate target logs and authorization mechanism logs.

Do not put credentials into tickets, screenshots, command logs, or diagnostic records. Evidence should contain identifiers and processing outcomes, not secret values. Sensitive configurations or outputs must also be managed within appropriate access scopes.

Users holding high administrative permissions may have the ability to affect target logs. Evaluate supplementary evidence sources, storage management permissions, and remaining limits rather than assuming all logs are tamper-proof.

## 11. When a credential is suspected exposed

Response plans must examine the authentication factor, account permissions, and activities that occurred.

Items to handle include:

1. Identify affected accounts and actual resources, including places reusing the same credential.
2. Preserve evidence from suitable sources to assess timing and usage scope.
3. Revoke or replace affected authentication factors via a sufficiently trusted administrative path.
4. Handle sessions, tokens, keys, or other methods that might still allow access.
5. Review accounts, permissions, tasks, and configurations created or modified to maintain access.
6. Restore consistent management state and confirm operational and recovery capability.

If multiple targets share a secret, do not treat changing it on one host as having resolved the entire scope. Also check dependencies so changes remain controlled without leaving dangerous permissions unexpectedly active.

Do not arbitrarily delete platform identities or remove the last recovery path to handle an exposed credential. The goal is to end unauthorized access capability, handle consequences, and restore control via appropriate platform mechanisms.

## 12. Common mistakes

| Misconception | Understanding to use |
| --- | --- |
| An account named admin is definitely built-in | Confirm by platform and actual identifier |
| Renaming makes the account safe | Names do not replace authentication, permission limits, and monitoring |
| Disabling passwords blocks all access | Check other authentication methods and access paths |
| Disabling direct login means deleting the identity from system operation | Distinguish user access from internal platform needs |
| Same name across hosts means the same account | Bind identifier to exact resource and administrative domain |
| Putting credentials in a vault solves overly broad permissions | Factor management and permission restriction are related but separate layers |
| Granting a built-in account for a few minutes equals JEA | Time limits do not automatically restrict actions |
| Changing passwords closes all sessions | Check session mechanisms and handle accordingly at target |
| No logins seen so it can be disabled immediately | Cross-check dependencies, infrequent tasks, and recovery needs |
| A built-in account is naturally a break-glass account | Requires separate purpose, conditions, storage, testing, and evidence |

## 13. Practice exercise

An appliance has a built-in administrative account. The team renamed the account and stored the password in a vault, yet still uses the same password for other devices. Several people keep private copies. Access through PAM expires after 30 minutes, while direct login remains permitted. Nobody has verified whether the backup job uses this account.

Analyze:

1. Which layers—name, credential, permissions, and access paths—did the actions taken actually affect?
2. Why is the current mechanism insufficient to guarantee access ends after 30 minutes?
3. What must be verified before rotating or restricting logins?
4. How can the blast radius of an exposed credential be reduced?
5. What evidence is needed to determine who performed a change on the appliance?

**Answer guidance:** renaming does not change permissions; the vault does not solve reuse or still-valid copies; PAM expiration does not block direct paths outside PAM. Dependencies must be inventoried, credentials managed uniquely per target, legacy factors handled, and session mechanisms checked. The evidence chain must connect initiator, request, target account, actions, and end of use.

## 14. Takeaways

Built-in administrator accounts must be managed by identifier, permission scope, and actual platform behavior. An account may continue existing for internal or recovery needs while direct login is restricted by design.

Effective PAM for this account group must reduce shared usage, manage credentials per appropriate scope, control access paths, and confirm termination via mechanisms at the target. Every decision to change credentials, disable, or retain must rest on verifiable inventory of permissions, dependencies, and recovery capability.
