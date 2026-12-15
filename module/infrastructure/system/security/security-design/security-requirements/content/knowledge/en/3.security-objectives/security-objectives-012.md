# Secure by default

## 1. Default state is a security decision

A system may support authentication, authorization, encryption, and logging yet still start up with authentication disabled, admin accounts using shared passwords, or data stores left publicly open. Operators must know to turn on each control manually before use.

In that case, protective capabilities exist, yet the initial state fails to protect users per established objectives.

**Secure by default** is the principle of choosing initial states and behaviors when no explicit choice exists so that the system maintains context-appropriate protection, rather than automatically granting broad permissions or exposing data.

A requirement following this principle must answer:

- On fresh installation, what does the system enable or disable automatically?
- When creating a new account, tenant, resource, or interface, what are the initial permissions and visibility?
- When configuration is missing, errors occur, or state is restored, how does the system respond?
- Must operators perform an undocumented step just to achieve required protection?
- Who can change defaults and how are those changes governed?

Safe defaults must be designed for real functionality. A system denying every action may avoid certain unauthorized accesses yet fail usage needs. Clear, convenient, and protected valid usage paths must be provided.

This lesson belongs to the **Security Objectives** chapter, focusing on turning this principle into implementable and verifiable requirements. Configs, requirement IDs, and scenarios below are hypothetical examples.

## 2. Distinguishing related principles

| Concept | Key question | Example |
|---|---|---|
| Secure by design | Do architecture and processes build security in from the start? | Permissions are enforced server-side before returning data |
| Secure by default | When uncustomized, is the operating state protected? | New resources do not auto-expose publicly or receive overly broad permissions |
| Least privilege | How minimal are the permissions granted to principals for tasks? | Job accounts read only datasets serving that job |
| Default deny | When no valid allow decision exists, what is the permission result? | Interfaces lacking allow policies do not auto-open access |
| Fail-safe defaults | When conditions are missing or fail, does the system preserve protective states? | Undetermined permissions prevent executing sensitive operations |
| Hardening | What adjustments reduce attack surface for a specific environment? | Narrowing unnecessary ports, features, and operational privileges |

These principles support each other without replacing one another.

An architecture with strong authorization mechanisms can still have bad defaults if every new account gets assigned an admin role. A hardening guide does not automatically make initial installations safe if operators must read to the end to discover they needed to disable shared accounts.

### 2.1. "Default" occurs at multiple points in time

Not only when running the application the first time. Consider:

1. Fresh installation or environment creation.
2. Creating accounts, tenants, keys, files, or permission groups.
3. Adding endpoints, jobs, or integrations.
4. Missing, invalid, or conflicting configurations.
5. Upgrades and data migrations.
6. Post-incident recovery or configuration resets.
7. Expiration of an exception or temporary permission.

A safe state at fresh install can be broken during upgrades or recovery. Requirements scope must cover all moments impacting assets needing protection.

### 2.2. No single set of values suits every product

An internal app, a public service, and a library have different default decisions.

For example, a login interface may need to be public by design, whereas customer data must have access controls. Explicitly identifying public interfaces is an intentional decision; do not open the entire API merely because the product has some public features.

Values such as session lifetimes, anti-abuse thresholds, and log retention periods must derive from risks, business needs, and applicable obligations. Principles do not supply a universal number to copy.

## 3. End-to-end context: multi-tenant invoicing service

Each tenant is a customer organization with its own data and permission boundaries.

The application allows:

- Initializing an organization and its first administrator.
- Adding members.
- Reading and approving invoices.
- Exporting data to files.
- Sending notifications and recording audit events.
- Backing up, upgrading, and restoring.

Assets to protect include invoice data, personal info, approval permissions, export files, integration secrets, and audit trails.

Risks directly tied to defaults:

| ID | Scenario | Consequence |
|---|---|---|
| R-DEF-01 | New accounts automatically get admin or approval permissions | Unauthorized persons create sensitive impacts |
| R-DEF-02 | New tenants or files automatically get broad access rights | Data leaks across customers |
| R-DEF-03 | Missing auth config causes app to skip checks | Unauthorized access after deployment errors |
| R-DEF-04 | Production runs sample configs containing shared secrets | Compromise of accounts or integration resources |
| R-DEF-05 | Debug mode and detailed error payloads enabled out of the box | Exposure of tokens, internal info, or customer data |
| R-DEF-06 | Upgrades or restores revert permissions and configs to weak states | Reopening revoked access or disabled features |
| R-DEF-07 | New integrations auto-accept overly broad sources or permissions | Data sent to wrong destinations or fake messages creating side effects |

These scenarios help convert "secure by default" into concrete obligations. Writing only "all configs must be secure" is insufficient for design or acceptance.

## 4. Starting with protective states and invariants

A **security invariant** is a condition that must hold across in-scope states. Examples:

- Never return invoice data without establishing appropriate read permission.
- Never let new accounts automatically hold approval permission without valid grant decisions.
- Never send authentication secrets to logs.
- Never confirm recovery complete until data and permission conditions are satisfied.

Invariants differ from configuration values. An auth-enabled flag can help realize invariants, yet does not prove every data-read path passes through authentication and authorization.

### 4.1. Choosing protected valid usage paths

For member creation, design can follow:

```text
Create tenant-scoped invitation
  -> recipient completes authentication conditions
  -> account activated per policy
  -> receives only defined basic role
  -> sensitive permissions granted via authorized operations
```

Do not expect operators to remember to downgrade every account after the system auto-grants admin permissions.

If the product must grant an initial role to be usable, precisely define that permission set and verify it includes no out-of-purpose permissions.

### 4.2. Distinguishing defaults from constraints that must not be arbitrarily lowered

There are two types of decisions:

- **Adjustable defaults:** initial values changeable within policy bounds, such as retention duration for an event type.
- **Mandatory constraints:** conditions that must hold in defined environments or functions, such as never disabling permission checks on customer data.

If a mandatory constraint can be turned off via an unchecked environment variable, setting a good default is insufficient.

Design must define who can make changes, change scope, and mechanisms rejecting invalid configs. Exceptions, if allowed, must be governed separately by authority.

## 5. Defaults to specify by requirement group

### 5.1. Authentication and admin initialization

Fresh installations must not leave shared, predictable, and usable administrative credentials in protected environments.

Initialization paths can use a dedicated, time-bound, protected mechanism. Specify:

- Who may start or complete initialization?
- Which channel delivers initialization credentials?
- How to prevent unauthorized actors from seizing the "first administrator" step?
- Is the initialization mechanism disabled upon completion?
- Can it be reused or re-initialized outside workflow?
- Do initialization secrets enter logs or sample docs?

Do not handle this by shipping a default account and merely adding a sentence "please change password." If workflows allow temporary initialization credentials, control issuance, usage, expiration, and deactivation of those credentials themselves.

MFA, when mandatory for admin groups under the chosen model, must apply during initialization flows and related admin access paths. Do not merely provide an option allowing it to be turned on later.

### 5.2. Authorization and tenant isolation

Defaults must avoid granting out-of-purpose permissions.

| New object | State to define |
|---|---|
| Member | Holds only approved basic permission set |
| Role | Does not implicitly receive unlisted permissions |
| Tenant | Does not automatically establish data-sharing relationships with other tenants |
| Protected endpoint | Allowed only with an appropriate policy |
| Machine identity | Granted only required resources and operations |
| Data export feature | Not auto-opened to all roles without granting policy |

An interface may be declared public if functionality demands it. Public lists and conditions must be explicit. New endpoints must not automatically inherit public access merely due to missing configuration.

Hiding UI buttons does not fulfill this obligation. The server must verify permissions prior to returning data or creating side effects.

### 5.3. Data and public visibility

Objects containing customer data must not automatically receive public read permissions or broad sharing.

Consider both originals and derived artifacts:

- Uploaded files and export files.
- Caches and temporary data.
- Backups.
- Queues.
- Search indexes.
- Error and tracing data.

If the product includes sharing features, opening sharing must specify target object, recipients, scope, and expiration. Generating a file must not silently equal publishing that file.

Encryption is part of data protection in suitable contexts. It does not replace permission checks for applications capable of decrypting.

### 5.4. Logging and error payloads

Defaults should emit events required for operations and auditing within scope, while never collecting secrets or excessive content by default.

Specify:

- Which events are enabled.
- Which fields are permitted and prohibited.
- Error detail level returned to users.
- Access permissions for observability data.
- Behavior of libraries auto-collecting requests, headers, or stack traces.
- Retention duration by data type and policy source.

"Turn on all logs" does not mean safe. "Turn off all logs to avoid leaking data" can break traceability obligations. Select content and permissions aligned with purpose.

### 5.5. Integrations and connections

New integrations must not automatically expand trust sources or calling permissions.

Examples:

- Identity issuers are defined by trust configuration.
- Client-supplied data never becomes key-source addresses or secret-delivery targets.
- Connection verification failures never cause the system to disable certificate checks to retry.
- Partner calling identities do not automatically receive permissions over all accounts or tenants.
- Webhooks are never accepted merely because payloads contain an "authenticated" field.

Public exposure of ports and admin interfaces must fit deployment environments. One cannot look solely at a process's bind address and conclude the whole access path is protected; consider routing layers, proxies, and related network policies.

## 6. Missing or invalid configurations must not bypass protection

Many weak defaults stem not from explicit choices, but from how config is handled:

- Missing auth-enable variable treated as disabled.
- Missing encryption key resulting in unencrypted storage.
- Failing to reach permission service resulting in allow to avoid disruption.
- Connection errors dropping target identity verification.
- A typo ignored while the system runs in an open mode.

If missing or invalid configuration states can occur, that behavior must be specified as part of requirements.

### 6.1. Defining precedence and validation rules

When config arrives from files, environment variables, runtime flags, and secret management systems, know which source may override which.

A startup flow may include:

```text
Read permitted config sources
  -> merge per published precedence order
  -> determine deployment profile
  -> validate types, values, and cross-field relationships
  -> validate mandatory security constraints
  -> open features only when corresponding conditions hold
```

No obscure config source should be able to silently disable mandatory constraints undetected.

Config errors must report enough to resolve without printing secret values. Field names or error codes may be logged instead of dumping the entire merged config into logs.

### 6.2. Distinguishing defaults from mandatory conditions

Examples:

- If non-sensitive log verbosity is missing, the app may pick an approved default level.
- If info needed to authenticate identity sources is missing, the app must never auto-accept all sources.
- If required decryption permissions are missing, decryption-dependent feature paths must never switch to storing or returning unprotected data.
- If file-sharing config is missing, new files must never auto-become public.

Not every omission requires halting the entire process. Dependent features may remain closed, provided remaining paths meet obligations and degraded state is accurately reflected.

### 6.3. Describing policies with explicit structure

The example below is an **illustrative policy model**, not configuration for a specific framework:

```yaml
securityPolicy:
  protectedApi:
    authenticationRequired: true
    defaultAuthorizationDecision: DENY
    publicAccessRequiresExplicitDeclaration: true
  newDataObject:
    publicReadAllowed: false
    crossTenantAccessAllowed: false
  diagnostics:
    returnInternalDetailsToClient: false
    recordAuthenticationSecrets: false
  configuration:
    rejectUnknownSecurityOptions: true
    rejectInvalidProtectedProfile: true
```

Field names merely express intent. Real systems need corresponding enforcement mechanisms and tests. A valid config file does not prove source code actually uses every field.

Cross-tenant access, if a valid product feature, needs an explicit granting policy rather than changing defaults to allow everything.

## 7. Translating principles into acceptable requirements

Every requirement should state scope, risk rationale, owner, acceptance criteria, and evidence. IDs below are illustrative only.

### 7.1. SR-DEF-AUTH-01 — No usable shared admin credentials

For installations under protected deployment profiles, the system must not open admin privileges using shared credentials packaged in the product, sample configs, or documentation.

If admin initialization is incomplete, the system must expose only policy-protected initialization actions. Upon completion, temporary initialization info or permissions must become unusable outside permitted workflows.

**Acceptance criteria:**

- Fresh installs disallow admin login using shared distribution credentials.
- Principals lacking initialization permission cannot seize the first admin slot.
- Reusing initialization mechanisms post-completion opens no out-of-policy permissions.
- Initialization secrets never appear in logs or public responses.
- Authorized users retain a valid path to complete initialization.

### 7.2. SR-DEF-AUTHZ-01 — Protected endpoints do not auto-open when policies are missing

For protected APIs, the server permits actions only with valid identity and permission decisions for the corresponding principal, tenant, action, and object.

If a new endpoint lacks an allow policy or valid public declaration, it must not auto-open access.

**Acceptance criteria:**

- Properly authorized principals can use the feature.
- Unauthenticated or unauthorized principals receive no data and cause no side effects.
- Endpoints without policies do not unintentionally inherit public permissions.
- Modifying tenant or object client-side does not expand permissions.
- Adding a new role does not auto-grant unlisted permissions.

### 7.3. SR-DEF-DATA-01 — New resources have restricted access scope

Export files containing invoice data must be created within defined tenant and permission scopes. Creating files must not auto-grant public read access or read access to other tenants.

Sharing beyond that scope, if supported, must be a separately authorized action with explicit conditions.

**Acceptance criteria:**

- After creation, authorized principals can download files via designed paths.
- Anonymous access or unauthorized tenants cannot obtain content.
- No direct download paths bypass obligations set by design.
- Injecting failures during permission assignment or object storage leaves no unintentionally public resources.
- In-scope temp files and copies also satisfy related policies.

### 7.4. SR-DEF-CONF-01 — Invalid configuration does not weaken protection

Under protected deployment profiles, missing or invalid mandatory configs for authentication, authorization, and data protection must not skip checks or open broad access.

The system must refuse to start affected features or maintain specified restricted states, while providing secret-free diagnostics.

**Acceptance criteria:**

- Removing mandatory configs one by one creates no protection-bypass paths.
- Wrong-typed, unrecognized, or conflicting values are handled per contract.
- No override source may silently disable mandatory constraints.
- Errors cause no secrets to enter logs.
- Independent functions remain usable if design permits without violating obligations.

### 7.5. SR-DEF-LOG-01 — Safe observability from initial configuration

Initial settings must record in-scope mandatory events using permitted field sets and never log passwords, access tokens, or integration secrets.

Client error responses must not contain internal info prohibited by policy. Details serving remediation must route to appropriately permissioned channels.

**Acceptance criteria:**

- Listed events appear when executing corresponding actions.
- Test payloads carrying secrets never leak through in-scope logs, tracing, error reports, or responses.
- Integrated libraries do not auto-collect prohibited fields under initial configs.
- Unauthorized principals cannot retrieve sensitive observability data.

### 7.6. SR-DEF-LIFE-01 — Upgrades and recovery do not auto-downgrade protection

Upgrades, data migrations, resets, or restores must preserve applicable security constraints. Never auto-reopen disabled accounts, sharing permissions, or access paths outside policy.

Incompatible old configurations must be handled explicitly rather than falling back to permissive modes.

**Acceptance criteria:**

- Valid restrictive settings are preserved or migrated per described policies.
- New config fields carry safe defaults rather than auto-enabling features.
- Restoring old data includes verifying permissions and sensitive states before reopening.
- Incompatible configs or unmet recovery conditions are detectable.
- Completion is not reported if mandatory obligations remain violated.

## 8. Safe defaults in upgrades, recovery, and changes

### 8.1. Do not overwrite stronger protective choices

Suppose new configs have more restrictive defaults than old configs. Upon upgrade, migration rules and impact notices are needed.

Conversely, operators may have configured stronger settings than defaults. Upgrades should not revert those settings to weaker values merely by overwriting config files from templates.

Distinguish:

- Applying defaults to non-existent fields.
- Migrating old fields with equivalent semantics.
- Preserving valid existing choices.
- Rejecting or requiring handling for configs no longer meeting constraints.

Not every case can be solved by "always keep existing" or "always use new template."

### 8.2. Recovery can resurrect invalid state

An older backup may contain:

- Accounts not yet locked at backup time.
- Approval permissions revoked afterward.
- Deleted files or sharing links.
- Secrets or trust-source configs that changed.

Completing data restoration does not automatically mean protective state is right.

Procedures must identify update sources, reconciliation steps, and feature-reopening conditions. If permissions remain unverified, old permissions should not automatically be used for sensitive operations.

### 8.3. Config resets must have clear scope

"Reset to defaults" can affect both functionality and security. Specify:

- Which parts reset?
- Are secrets deleted or rotated?
- Which accounts and permissions remain?
- Does data public visibility change?
- Is returning to initialization workflows required?
- Can the reset state be accessed remotely before protection finishes?

If initial defaults are safe yet reset creates a shared account, the overall lifecycle fails the principle.

## 9. Development environments and exceptions

### 9.1. Convenient development paths need clear boundaries

A product may offer a local development mode with dummy data and simplified setup. That mode must be clearly identified, use no real data, and never accidentally become a protected deployment configuration.

Avoid:

- Sample configs holding secrets usable across environments.
- Development mode auto-selected when environment configs are missing.
- A convenience flag disabling authentication, authorization, and connection checks simultaneously undetected.
- Artifacts or deployment templates carrying dev configs into real environments.
- Reusing high-privilege credentials across development and operations.

Do not rely solely on file names or doc warnings. Deployment pipelines and config validation must enforce corresponding constraints.

### 9.2. Changing defaults must be intentional

For policy-permitted changes, require:

- An authorized principal executing it.
- Scope of functions, data, and environments.
- Rationale and impact assessment.
- Change audit trail.
- Expiration or termination condition if temporary.
- Methods to detect config drift away from chosen protection baselines.

If a mandatory requirement prohibits disabling authorization in that environment, a config option must not turn into a privilege waiving that obligation.

Exceptions require proper authority. Unmet technical states must still be recorded accurately rather than marked passing merely because someone agreed to proceed.

## 10. Behavior on failure: preserve obligations, bound degradation scope

Secure by default concerns initial states and implicit choices. To protect during operations, combine it with safe behavior when conditions change.

| Failure scenario | Behavior to avoid | Specification direction |
|---|---|---|
| Unable to establish permission | Allowing to preserve response speed | Deny permission-requiring operations; describe paths still validly servable |
| Missing required key | Writing sensitive data unencrypted | Do not execute that protected path without valid means |
| Unable to verify connection | Disabling target identity checks | Keep verification requirements, handle failure within scope |
| Log ingestion store disrupted | Silently dropping mandatory events | Use obligation-compliant storage/buffering or restrict related operations |
| Payment provider times out | Treating as unprocessed and creating new transaction | Preserve undetermined state and reconcile per design |
| Invalid upgrade config | Running in open mode for compatibility | Reject or restrict parts failing constraints |

Every row must be specified for real systems. Not every failure requires halting every feature. Nor can availability needs be used to drop security obligations arbitrarily.

### Logging needs an explicit decision

If a permission change requires a durable trail, "if the log store breaks, drop logs" fails the requirement.

Design can persist events alongside changes or use another mechanism with appropriate reconciliation. If buffering is used, specify limits, data protection, and buffer-full behavior. "Having a buffer" is insufficient if losing the process loses all mandatory trails.

### Dependencies can alter service levels without changing implicit policies

For example, when an identity service is disrupted, one system may continue verifying sessions via valid stored data; another requires online checks.

Specify permitted staleness, revocation conditions, and feature limits. There is no universal rule that all sessions must be accepted or all features halted.

## 11. Verifying safe defaults

### 11.1. Use clean installs and published usage paths

If only an environment manually hardened by experts is tested, it remains unknown whether the product is secure by default.

Verification must begin from packages, deployment templates, and procedures provided to users. Supply mandatory inputs via designed paths, such as deployment secrets, without adding unpublished protective steps and treating them as defaults.

Record:

- Product version and deployment template.
- Environment profile.
- Supplied inputs.
- Effective configuration, with secret values protected.
- Initial data and permission states.
- Actions taken to finish initialization.
- Observed results and test limitations.

### 11.2. Illustrative verification matrix

| Scenario | What to observe |
|---|---|
| Fresh install before initialization completes | No public admin rights or usable shared credentials |
| Valid initialization completed | Authorized users work; temporary init path properly restricted |
| Create member | Receives only approved default permission set |
| Create new tenant | Cannot read other tenants' data |
| Create export file | No public read permissions outside policy |
| Add endpoint lacking policy | Does not auto-open data or side effects |
| Omit a mandatory config | Never falls into check-skipping mode |
| Supply conflicting configs from multiple sources | Described precedence and constraint rules apply |
| Trigger errors with payloads holding test tokens | No tokens leak via in-scope outputs |
| Upgrade from older config | Never drops valid protective settings or opens unintended features |
| Restore old backup | Permission and state verification step runs before reopening |
| Reset configuration | Recreates no shared accounts or public permissions |
| Temporary permission or exception expires | Never persists beyond decided conditions |

These cases are directions for building tests, not results executed for a concrete system.

### 11.3. Testing valid functionality too

A system rejecting every request can pass tests checking only "cannot access."

Evidence is needed that:

- Authorized persons can initialize and use the product.
- Basic members can perform granted business tasks.
- Users with approval permissions execute exact actions.
- Files download through valid paths.
- Intentionally public features still work without exposing protected parts.

The goal is enforcing policy accurately. Usability and protection must be designed together.

### 11.4. Evaluating from behavior, not just config flags

A config file having `authenticationRequired: true` is insufficient if a data-export path bypasses the authentication filter.

Combine enforcement-point reviews with integration testing and outcome observation. For permissions, check data effects; for logging, inspect actually written data; for recovery, verify reopening conditions.

Static checks can catch part of misconfigurations, yet cannot replace all behavioral evidence.

## 12. Linking with architecture and the development lifecycle

| Phase | Decisions to make | Evidence to prepare |
|---|---|---|
| Analysis | Which assets need protection in initial states and during changes? | Threat model, state list, and assumptions |
| Design | Which points enforce defaults, which points check constraints? | Permission policies, init diagrams, config rules |
| Implementation | Which states do new endpoints, roles, and data receive? | Shared mechanisms and tests for new paths |
| Packaging | Do sample configs, docs, and artifacts share the same intent? | Distribution package and clean-install verification |
| Release | Which conditions do environment profiles meet? | Verification results and unmet items |
| Operations | Has config drifted, have permissions auto-expanded? | Change tracking, reconciliation, and owners |
| Upgrade/recovery | How are old states migrated? | Migration tests and recovery drills |

Shared mechanisms reduce the burden on every team to remember adding protections manually. For instance, a policy-enforcement layer can deny protected endpoints lacking declarations. Yet paths bypassing that mechanism—such as background jobs, export files, or admin UIs—must still be checked.

Even a small change can alter defaults: adding roles, adding config fields, or altering config-source precedence. Reviews must follow impact on obligations, not just lines of code.

### Tracking metrics must reflect what is measured

"Number of endpoints with declared policies" helps manage coverage, yet does not prove policies are right.

"No observed violations" does not prove bypass paths do not exist if the system fails to observe those paths.

Link metrics to concrete requirements and maintain states: specified, implemented, verified, insufficient evidence, or excepted. Do not use one aggregate percentage to hide an unauthorized access path.

## 13. Common confusions

| Mindset | Problem | How to improve |
|---|---|---|
| "Having security features means secure by default" | Features may be off or not apply to all protected paths | Verify initial states and enforcement scope |
| "Users will read docs and turn it on themselves" | Protection relies on easily missed manual steps | Choose suitable defaults and document truly necessary customization |
| "Default deny means closing all APIs" | Fails to distinguish intentionally public vs protected functions | Declare policies per interface group |
| "New accounts should be admin for convenience" | Auto-grants permissions beyond purpose | Grant basic permission sets and separate sensitive grant paths |
| "Missing secret so use a sample value" | Can create shared or predictable secrets | Keep secret-requiring features closed without valid inputs |
| "Turning on all logs is safe" | Can expose data and secrets | Choose events, fields, and permissions by purpose |
| "Restoring data means service can open" | Permissions, secrets, and shares may be stale | Verify protective conditions prior to reopening |
| "Config flag is right so no behavioral tests needed" | Code may ignore or interpret differently | Inspect enforcement points and actual outcomes |
| "Dev mode is unrelated to production" | Templates or artifacts can carry into other environments | Identify profiles, check deployments, and avoid shared secrets |
| "Defaults are right so allow disabling any constraint" | Reconfiguring easily loses mandatory obligations | Separate options from non-downgradable conditions |

## 14. Practice exercises

### Exercise 1: Distinguishing capability from default

A product supports role-based access control, yet every new member is assigned the admin role.

Is the product secure by default regarding permissions?

**Hint:** no. Having authorization mechanisms is insufficient when initial state grants overly broad permissions. Define basic permission sets and authoritative admin-granting paths.

### Exercise 2: Missing configuration

When no verification key-source address exists, the app reads that address from client-sent info and accepts the corresponding key.

Where is the problem?

**Hint:** untrusted data is determining the trust source. Approved config sources and restricted behavior when verification conditions are missing are needed, rather than auto-expanding sources.

### Exercise 3: New files and public visibility

An export feature writes files into storage with public read permissions. The app UI displays links only to authorized users.

Does hiding links sufficiently protect the files?

**Hint:** no. Download paths and actual object permissions must be controlled. Creating files must not auto-expose publicly outside policy merely because the UI restricts display.

### Exercise 4: Upgrades and stronger configs

An organization disabled external sharing. An upgrade overwrites sample configs and re-enables sharing.

Can it be said that fresh installs remain safe so no default problem exists?

**Hint:** no. The lifecycle also includes upgrades. Rules preserving or migrating settings without downgrading valid protections outside policy are needed.

### Exercise 5: Restoring old permissions

A backup holds approval permissions for U, yet permissions were revoked after the backup point. After restore, U can approve again.

**Hint:** the procedure uses old permission state outside established conditions. Reconcile or update permissions before reopening sensitive operations, alongside concrete recovery criteria.

## 15. Questions before finalizing objectives

- Are initial states of accounts, tenants, endpoints, and new data clear?
- Do sensitive permissions require intentional granting actions?
- Do installs and initialization avoid shared credentials?
- Do missing or invalid configs preserve protective obligations?
- Are adjustable options separated from mandatory constraints?
- Does default logging capture required events while omitting secrets?
- Are sample configs, docs, and deployment packages consistent with requirements?
- Can upgrades, resets, and restores weaken permissions or visibility?
- Do authorized users have valid paths without removing protections themselves?
- Has evidence tested actual behavior in the exact environment profile?

Secure by default has value when normal usage paths place the system into a protected state, undeclared choices never auto-open permissions, and lifecycle changes never silently lose obligations. Concrete requirements plus verification checks turn this principle into an operational property of the product.
