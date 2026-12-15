# Configuration write permission

Configuration write permission can carry power equivalent to administrative permission even if the grantee cannot log into servers or read secrets directly. A configuration change can cause an application to run under a different identity, load code from a new source, send data to a different destination, bypass access checks, or stop emitting logs.

In the Application privilege chapter of Privileged Access Management (PAM), **configuration write permission** is permission to create, modify, delete, or activate configuration governing application behavior. This permission must be governed according to the actual impact of the configuration, rather than treating every file edit or record update as routine operational work.

This lesson focuses on how to inventory, restrict, grant temporarily, monitor, and revoke configuration write permissions. Application names, paths, APIs, and policies in examples are illustrative; they are not configuration syntax directly usable for a specific PAM product.

## 1. Learning objectives

After this lesson, you will be able to:

- Identify configurations capable of creating direct or indirect privileges.
- Distinguish permissions to author changes, approve, apply, and administer control mechanisms.
- Restrict permissions by data field, resource, environment, tenant, and time.
- Design change flows with version checks, content-bound approvals, and evidence.
- Identify alternative write paths that can bypass primary controls.
- Build test scenarios, permission revocation, configuration recovery, and incident response.

## 2. Why is modifying configuration a privileged action?

### 2.1. Configuration determines what an application does and under whose permissions

An application typically receives configuration from multiple places:

- Files on servers or volumes.
- Environment variables supplied by the deployment system.
- Databases or centralized configuration services.
- Admin APIs, operations UIs, or command-line tools.
- Deployment repositories and pipelines.
- Workload or infrastructure resource metadata.
- Feature flags and dynamic configuration mechanisms.
- References to secrets in a vault.

Someone lacking permission to call administrative APIs directly can still cause administrative impact if permitted to edit the configuration of an application allowed to call those APIs.

For example, a report-export service is allowed to read customer data. If an operator can change the report recipient address to a server they control, configuration write permission creates a data-exfiltration path. Direct database read permission is unnecessary.

~~~text
Configuration write permission
        |
        +--> change data destination --> data leaves allowed boundary
        |
        +--> change runtime identity --> use stronger principal's permissions
        |
        +--> change plugin or command --> execute code inside application
        |
        +--> disable access checks --> open path for unauthorized actions
        |
        +--> alter auditing --> reduce detection and reconciliation capability
~~~

Not all configuration write permissions carry identical risk. However, that boundary must be proven by application behavior and enforcement mechanisms, not merely by role names.

### 2.2. Impact also depends on where configuration is consumed

The same field named endpoint can carry vastly different meanings:

- Address of a public service fetching non-sensitive content.
- Destination receiving production backups.
- Address of the authentication system the application trusts.
- Address for fetching plugins or executable packages.

Classification must consider traversed data, connection identities used, code execution capability, and effects on security mechanisms.

A configuration value looking like a normal string can also be interpreted by the application as a command, expression, or code-loading path. In that case, restricting to "edit only one field" is insufficient to reduce privilege if that field controls critical behavior.

### 2.3. Delete and restore permissions must also be considered

Deleting configuration can cause an application to:

- Fall back to defaults with broader permissions.
- Lose connection to vault or auditing.
- Run in a less controlled recovery mode.
- Stop operating or lose data.

Restoring an old version is also a change. Old copies may contain untrusted endpoints, revoked secret references, or removed authentication mechanisms. Do not assume every rollback is safe by default.

## 3. Inventorying permissions along the actual change chain

### 3.1. Separate authoring, approving, applying, and using permissions

A change typically passes through multiple states:

~~~text
Propose -> Validate -> Approve -> Apply -> Activate -> Verify
~~~

Corresponding permissions do not necessarily belong to the same principal.

| Capability | Meaning | Risk needing control |
| --- | --- | --- |
| Read configuration | View values or metadata | May expose secrets or sensitive info |
| Create proposal | Draft intended configuration | May inject hard-to-spot changes |
| Approve | Permit a specific change | May legitimize out-of-scope changes |
| Apply | Write to effective configuration source | May modify production directly |
| Activate | Reload, restart, or switch version | May bring saved copy into operation |
| Restore | Select and apply a prior copy | May reintroduce old risks |
| Policy administration | Change who may edit and validation workflow | May self-expand permissions or disable controls |

If the system saves configuration and immediately activates it upon write, write permission also includes activation permission. If the two steps are separate, permission to move the version pointer or request reloads must still be evaluated.

### 3.2. Inventory must cover both humans and machines

Do not list only administrators. Inventory:

- User accounts and separate admin accounts.
- Pipeline service accounts.
- Agents on hosts.
- Configuration sync services.
- Vendor support accounts.
- Principals used in recovery and break-glass.
- Runtime identities capable of writing configuration themselves.

A minimal record should answer:

| Attribute | Example |
| --- | --- |
| Application and resource | Billing API, runtime config set |
| Environment and tenant | Production, defined internal tenant |
| Granted principal | Pipeline `config-publisher-prod` |
| Owner | Billing operations team |
| Write path | Configuration API and deployment repository |
| Permitted fields or operations | Adjust concurrency within approved range |
| Privileged impact | Alters load and availability |
| Authentication mechanism | Workload identity, not individual accounts |
| Conditions | Approved change, valid window |
| Duration | Temporary grant or reviewed baseline permission |
| Evidence | Change ID, policy decision, version, and outcome |

The application owner is not automatically the owner of all permissions. For authentication, audit, or trust configurations, security-control owners may need to participate.

### 3.3. Map every write path

A well-protected administrative UI is still insufficient if the same configuration can be edited via other paths:

- Direct database connections.
- Host shells.
- Files mounted from shared volumes.
- Legacy APIs or batch endpoints.
- Other pipelines using the same credential.
- Platform administrative tools.
- Permission to edit config-generating templates.
- Permission to alter precedence order among configuration sources.

Identify which source is authoritative and which source takes precedence at runtime. If a repository file is correct yet overridden by an environment variable, actual control lies where that environment variable is set.

## 4. Classifying configuration by impact potential

The table below is an analytical framework, not a fixed classification for every system.

| Configuration group | Example | Potential consequences |
| --- | --- | --- |
| Identity and authorization | Runtime identity, role mapping, trust issuer | Privilege escalation or accepting inappropriate identities |
| Secrets and credentials | Secret reference, vault path | Using wrong secret or switching to another party's source |
| Code execution | Plugins, startup commands, script hooks | Running code with application permissions |
| Data destinations | Webhooks, backup targets, export destinations | Sending data to out-of-scope destinations |
| Network connections | Proxies, callbacks, upstream endpoints | Accessing unintended services or leaking connection details |
| Security controls | Access checks, TLS validation, admin features | Weakening authentication, authorization, or transport protection |
| Audit and monitoring | Log sinks, event filters, sampling | Missing events or disrupting detection |
| Availability | Pool size, concurrency, timeouts | Overload, resource exhaustion, or service outage |
| Data lifecycle | Retention, purge, archive | Premature deletion, non-compliant retention, or lost recoverability |

### 4.1. Analyze field combinations as well

A single field may be safe while a combination of changes creates a new impact path.

Example:

- The destination field allows only a set of internal domains.
- The proxy field allows routing all connections through an intermediary host.
- The TLS verification field allows turning off certificate checks.

If the same principal can edit all three, the destination control may no longer guarantee its intended meaning. The effective configuration must be checked after merging all fields and sources.

### 4.2. Feature flags can carry administrative privilege

A flag named `enableDiagnostics` might open memory reading, configuration export, or diagnostic command execution. Do not grant permission to toggle all flags merely because the system calls them product features.

Classify by behavior when enabled or disabled, who accesses the feature post-change, and which identity that feature uses.

### 4.3. Values without secrets can still be highly sensitive

A reference to a secret does not necessarily contain the secret value. Yet if a principal can pick any reference freely and runtime holds broad read permissions, the application can access secrets beyond need.

Therefore, restrict:

- Which secrets the runtime is permitted to read.
- Which secret references configuration editors are permitted to select.
- Functions using secrets and where results are sent.

Merely rotating credentials or moving values to a vault does not by itself narrow configuration write permissions.

## 5. Designing least privilege for configuration write permission

### 5.1. Restrict across multiple dimensions

A grant should be described by:

~~~text
Principal
  + action
  + application / resource
  + configuration field or group
  + environment / tenant
  + valid value domain
  + approval conditions
  + validity duration
~~~

Example: an on-call engineer proposes increasing `workerConcurrency` of Billing API production from 8 to 12, within the permitted range of 4 to 16, with a defined change expiration and approver. That grant does not include permission to change secret references, audit sinks, or runtime identity.

### 5.2. Separate routine configuration permissions from security configuration

A possible division:

- Operations team tunes defined performance parameters.
- Security team approves changes to trust or authentication controls.
- Pipeline applies approved versions using a separate identity.
- Policy-admin principals are managed via a separate workflow.

There is no need to create one role per field if that makes the system inoperable. Fields sharing owner, impact, and conditions can be grouped. However, groups must have clear meaning; a "config-admin" role containing all capabilities usually erodes boundaries needing protection.

### 5.3. Validate values and relationships, not just field names

Permission to update timeouts needs type and range checks. Permission to update endpoints also needs allowed-destination checks and checks on how the application uses that destination.

Checks commonly needed:

- Field name belongs to allowlist.
- No unexpected or hidden fields that can alter behavior.
- Appropriate type, size, and value domain.
- Relationships among fields remain valid.
- Referenced objects belong to the exact environment and tenant.
- Network destinations, plugins, and trust sources comply with policy.
- Final merged configuration satisfies security conditions.

If the API accepts deletions, full-document replacements, imports, or patches, evaluate each form separately. Checking a few fields in a request is insufficient if a document-replace operation can delete mandatory fields.

### 5.4. Runtime permissions should be narrower than release permissions

Applications usually only need to read configuration. Do not grant runtime permission to write back to the authoritative configuration source merely because it needs to update operational state.

If the application must persist dynamic state, separate that data area from administrative configuration. Permission to write job state should not allow altering policies or secret paths.

Release permissions also need restriction. A pipeline able to write to all production applications creates a broad blast radius even if individual users can only submit small changes.

## 6. Change workflows with approvals and time-bounded permissions

### 6.1. Approvals must bind to exact content

A request "allow editing Billing config today" is too broad to prove an approver accepted the actual change.

Approval records should bind to:

- Specific application, environment, and resource.
- Source configuration version.
- Change diff or canonicalized target content.
- Proposer and principal that will apply.
- Application conditions and expiration.
- Purpose, impact assessment, and recovery plan.

Change digests can help bind content. However, digests only assist verification: the system must still protect approval records and enforce checks. A client-sent hash does not prove approval.

If content changes after approval, defined re-evaluation rules must apply. Do not use an approval for version A to release version B.

### 6.2. JIT is more than setting token lifetime

Just-in-Time permissions must explicitly specify:

1. Conditions for granting.
2. Which operations and objects the grant permits.
3. Start and end times.
4. How new operations are prevented after expiration or revocation.
5. How already-accepted requests or pending jobs are handled.

Short-lived tokens do not guarantee in-flight requests or queued jobs stop automatically. The system needs a clear contract for those cases and checks at appropriate points of impact.

An interactive change path may use a PAM-proxied session with bounded operations. A pipeline usually fits better with workload identities and grants bound to release versions. Not every API operation needs to be forced into a terminal session.

### 6.3. Separate proposer and approver by impact level

For critical configurations, one person should not both propose and self-approve via another role they also control. Real identity relationships must be checked, not just two account names.

Not all changes need the same number of approvers. Tiering by risk can apply:

- Operational parameters within safe bounds: auto-validated and applied per policy.
- Production changes with significant impact: approved by appropriate owner.
- Changes to trust, privilege, or auditing: stricter independent control.
- Break-glass: time-bounded emergency flow with post-review per regulations.

Even when auto-approved, the system still needs to record which policy conditions permitted the change.

## 7. Enforcement at the configuration service

### 7.1. Reference check flow

~~~text
Human or pipeline
        |
        v
Authenticate principal
        |
        v
Check permissions on app, environment, tenant, and fields
        |
        v
Check source version and change content
        |
        v
Check schema, relationships, and security policies
        |
        v
Reconcile approval, grant, and expiration
        |
        v
Write new version with concurrency control
        |
        v
Activate per policy
        |
        v
Read back effective state, monitor, and store evidence
~~~

A gateway can authenticate and check general permissions, yet the configuration-aware service must still check objects and content. A token with `config.write` scope does not by itself authorize modifying every field of every application.

### 7.2. Example update request

~~~http
PATCH /v1/apps/billing/configuration
Authorization: Bearer <access-token>
If-Match: "config-v41"
Content-Type: application/json

{
  "environment": "production",
  "changeId": "CHG-2841",
  "changes": {
    "workerConcurrency": 12
  }
}
~~~

In this example, the API may use `If-Match` to require the current version still be `config-v41`. Header names and version IDs illustrate concurrency control mechanisms; implementations must clearly define concrete contracts.

Client-sent `environment` and `changeId` values are merely request information. The server must reconcile them against verified identity, real resources, and trusted records.

### 7.3. Illustrative policy

~~~yaml
policyName: billing-production-tuning
subject:
  principal: config-publisher-prod
resource:
  application: billing
  environment: production
actions:
  - configuration.update
allowedFields:
  workerConcurrency:
    type: integer
    minimum: 4
    maximum: 16
requirements:
  approvedChange: true
  approvedPayloadMatch: true
  currentVersionMatch: true
  activeGrantAtCommit: true
~~~

This describes intent, not a policy guaranteed to run on a specific engine. Nor does it permit changing fields outside `allowedFields`.

If the resource has tenants, the policy must add tenant boundaries. If a field changes network destinations or permission references, checks deeper than numeric value ranges are required.

### 7.4. Pseudocode for the update point

~~~text
function updateConfiguration(request, authenticatedPrincipal):
    target = resolveApplicationAndEnvironment(request)

    requireAuthorizedAction(
        authenticatedPrincipal,
        "configuration.update",
        target
    )

    current = readCurrentConfiguration(target)
    proposed = applySupportedPatch(current, request.changes)

    requireAllowedFields(authenticatedPrincipal, target, request.changes)
    validateSchema(proposed)
    validateSecurityConstraints(target, proposed)
    validateReferencedResources(authenticatedPrincipal, target, proposed)

    approval = loadTrustedApproval(request.changeId)
    requireApprovalMatches(
        approval,
        target,
        current.version,
        canonicalChange(current, proposed)
    )

    requireActiveGrant(authenticatedPrincipal, target, approval)

    committed = conditionalCommit(
        target,
        expectedVersion = current.version,
        newConfiguration = proposed,
        authorizationContext = approval
    )

    recordDecisionAndResult(committed)
    return committed.version
~~~

The pseudocode only describes responsibilities. In real implementations, control the interval between check and write. If permissions or approvals can be revoked in that gap, enforcement mechanisms matching the revocation contract at commit time are required.

Two steps "check once" and "write afterward" cannot be treated as atomic merely because they sit next to each other in source code.

### 7.5. Asynchronous jobs must carry protected context

If a request only creates a job, the worker applying configuration needs to know:

- Exact resource and source version.
- Content permitted to apply.
- Approval and accountable principal.
- Expiration and conditions needing re-checking.
- Policy when permissions are revoked before execution.

A bounded request must not be turned into a job running with general administrative permissions that trusts every field in the payload. Broad worker credentials are no basis for letting callers perform arbitrary changes.

Clearly define which permissions must remain active when the job runs and which cases may complete after the proposer's session ends. When required conditions are no longer met, the job must stop or move to a state needing review per the published contract.

## 8. Protecting alternative write paths

### 8.1. Configuration in repositories

Permission to edit repositories can become permission to edit production if pipelines auto-release changes. Controls must cover:

- Protected branches and paths.
- Who has permission to bypass checks.
- How approved commits are identified.
- Permissions to edit workflows, templates, and config-generating scripts.
- Pipeline identities and permissions.
- Ability to alter artifacts after approval.

Applying approvals only to configuration files while letting the same principal edit validation scripts can nullify the workflow's value.

### 8.2. Configuration on hosts

File write permissions must account for parent directory permissions and file replacement mechanisms. Paths may exist to replace a file via renaming, changing symlinks, or writing from another mount even if direct permissions on the file look restricted.

Examine service accounts, ownership, filesystems, deployment tools, and actual environments. Do not rely on a single permission setting while ignoring directory modification capabilities or tools running with higher privileges.

If using privileged tools to edit configuration, restrict both operations and input values. A wrapper allowing arbitrary paths or sub-commands can become broad execution permission.

### 8.3. Configuration in databases

Application accounts that only need to read configuration should not have permission to update administrative configuration tables. If direct-access support tools exist, manage separately and reconcile with the standard flow.

UI triggers or checks do not by themselves protect all write paths. Know which policies are enforced in the database, which sit in services, and which access paths can bypass them.

### 8.4. Configuration on deployment platforms

Permission to edit workload definitions, environment variables, or volumes can override configuration from repositories. Permission to change workload identity, images, or startup commands can also go far beyond editing a parameter.

Inventory resource update permissions, identity-attachment permissions, and corresponding admission or policy administration permissions. Restricting the application config UI is insufficient if the principal still administers the entire platform running that application.

## 9. Secrets, vaults, and release identities

### 9.1. Avoid putting secrets into diffs and logs

Configurations should use secret references where appropriate. However, diffs, validation errors, and audit events can still expose sensitive values if the system logs entire documents.

Design:

- Classification of sensitive fields.
- Masking or stripping secret values from logs and responses.
- Read permissions for configuration versions.
- Storage for old and recovery versions.
- Ways to limit plaintext in memory, temp files, and artifacts.

A value masked in the UI does not mean APIs, logs, or old saved copies also mask it.

### 9.2. Separate pipeline credentials and runtime credentials

Pipelines use credentials to release; runtimes use credentials to operate. These two purposes usually require different permissions.

Prefer workload identities and time-bounded credentials when infrastructure supports them. If vault-stored credentials must be used, restrict who or what machines can retrieve them, usage durations, rotation, and revocation mechanisms.

Rotating credentials does not automatically delete grants or roles assigned to a principal. When revoking configuration write permission, address both effective permissions and related authentication paths.

### 9.3. Do not store all permissions in one shared credential

One shared account for all pipelines reduces traceability and increases blast radius. If unable to separate immediately, document exceptions, owners, scope, remediation deadlines, and bounding controls.

Evidence that "deploy account modified it" is insufficient to identify which pipeline, version, and request caused the change.

## 10. Evidence, drift detection, and verifying effectiveness

### 10.1. Recording decisions and outcomes

An audit event should allow linking:

- Authenticated principal and proposer if any.
- Applying principal and call path.
- Resource, environment, and tenant.
- Before and after versions.
- Changed fields or diff with sensitive data sanitized.
- Related change ID, approval, and grant.
- Policy decision and allow/deny reason.
- Write, activation, and verification outcomes.
- Timestamp and correlation ID.

Illustrative example:

~~~json
{
  "event": "configuration.applied",
  "actor": "config-publisher-prod",
  "requestedBy": "operator-017",
  "application": "billing",
  "environment": "production",
  "changeId": "CHG-2841",
  "fromVersion": "config-v41",
  "toVersion": "config-v42",
  "changedFields": ["workerConcurrency"],
  "grantId": "grant-184",
  "decision": "allow",
  "activationState": "verified",
  "correlationId": "cfg-operation-019"
}
~~~

Do not put access tokens, secret values, or intact sensitive contents into events. Approval records and evidence must be protected from the principal modifying configuration to an appropriate degree.

### 10.2. Write success differs from taking effect

What can happen:

- API saved the new copy, yet the application has not reloaded.
- Some instances received the configuration while others have not.
- Environment variables override the new value.
- Caches still use the old copy.
- Application rejected the configuration and fell back to the previous copy.
- A sync task overwrote with a different value.

Therefore, readback needs to confirm both the saved copy and effective version when system mechanisms allow. Across multiple instances, define completion thresholds and how partial application is handled.

It is unnecessary to output all sensitive values to prove readback; version, appropriate digest, metadata, and designed behaviors can be checked.

### 10.3. Drift detection

Drift is the difference between expected configuration and actual configuration. Detection sources can be:

- Comparing authoritative source against saved copy.
- Comparing released version against versions instances are using.
- Monitoring change events outside pipelines.
- Detecting write principals outside allowed flows.
- Alerting when security or audit configuration changes.

Not all drift is malicious. It could be emergency changes, sync errors, or temporary differences. Handling procedures must identify owners, impact levels, verification methods, and decisions to keep or restore.

Automatically overwriting all drift can erase a necessary recovery change. Auto-remediate only in defined and tested cases.

## 11. Permission revocation, rollback, and incident response

### 11.1. Revoking write permission does not undo applied changes

If a principal changed an export destination, revoking the grant only prevents future operations per enforcement mechanisms. Malicious configuration may still be operating.

During incident response, address separately:

1. Block new permission grants or credential issuance.
2. Prevent new changes across all relevant write paths.
3. Handle existing sessions, tokens, and jobs per system capabilities.
4. Identify applied changes.
5. Restore configuration and verify effective state.
6. Assess impacted secrets, data, or other permissions.
7. Preserve evidence for investigation.

Do not assume disabling an account immediately cancels all issued access tokens or jobs. Check actual behavior of authentication mechanisms, permission caches, and execution services.

### 11.2. Rollback requires a still-suitable recovery version

Before rolling back, verify:

- Whether the old copy is compatible with the current application version.
- Whether secret references remain valid.
- Whether endpoints and trusts are still allowed.
- Whether it loses a security patch.
- Whether external data or state changed in ways configuration cannot reverse.
- Whether coordination order among services is needed.

Configuration rollback does not recover externally exported data or undo every effect of a change. For irreversible impacts, corresponding response measures are needed.

### 11.3. Break-glass must be bounded and post-reviewed

During incidents, modifying configuration may be needed when the standard pipeline is down. Break-glass flows need:

- Separate identity and clear owner.
- Minimum scope per platform capabilities.
- Activation conditions and expiration.
- Operation monitoring and evidence.
- How to close permissions after use.
- Reconciling configuration back to the authoritative source.
- Post-incident review of justification, impact, and accompanying changes.

Avoid letting an emergency fix create a standing unmonitored write path.

## 12. Designs that frequently fail

| Design | Why it misses the goal | Fix direction |
| --- | --- | --- |
| Every engineer has role to edit all configs | Scope broader than work need | Restrict by app, environment, and field group |
| Only protect admin UI | APIs, databases, or shells can still write | Inventory and control all write paths |
| Approve by generic ticket | Applied content can differ from viewed content | Bind approval to resource, version, and change diff |
| Have JIT so skip checking background jobs | Jobs can run after conditions expire | Specify and enforce conditions at appropriate time |
| Hide buttons editing sensitive fields | Clients can craft requests directly | Enforce checks server-side |
| Runtime allowed to edit its own config | App bug can become policy or privilege edit | Separate config read from state write |
| Log only successful requests | Unknown which copy actually runs | Track write, activation, and readback |
| Rollback always exempt from checks | Old copies may no longer be safe | Check current policies and compatibility |
| Rotating credentials after incident is enough | Old configs and grants may still exist | Revoke permissions and remediate altered state |

## 13. Practical exercise: restricting write permissions on Billing API

### 13.1. Context

Billing API production has these fields:

~~~yaml
workerConcurrency: 8
requestTimeoutSeconds: 30
exportDestination: https://reports.example.internal
runtimeIdentity: billing-runtime-prod
auditEnabled: true
secretReference: vault://billing/prod/database
~~~

This is a hypothetical configuration for analysis, not a complete deployment file.

Currently the on-call group can edit the entire document via UI. Pipelines also have permission to write the entire configuration. Additionally, support accounts have permission to directly update the configuration table.

The real need of the on-call shift is to increase `workerConcurrency` when clearing backlogs and adjust `requestTimeoutSeconds` within a defined range. This group does not need to change runtime identity, secret references, auditing, or export destinations.

### 13.2. Design to create

Propose a solution satisfying the requirements:

1. On-call engineers may propose only the two stated operational parameters.
2. Values must fall within domains confirmed by the application owner.
3. Production permissions cannot be used for staging and vice versa.
4. Pipelines apply only approved versions to the exact application.
5. Proposers do not self-approve changes falling under independent approval.
6. Changes must check source version to avoid overwriting other changes.
7. Direct database write paths are handled by explicit policy.
8. Readback of active version and reconciliation evidence exist.
9. Means exist to revoke and handle pending jobs.

### 13.3. Test matrix

| Scenario | Expected result |
| --- | --- |
| Change concurrency within valid range with all conditions met | Allow, record version, and verify effectiveness |
| Change concurrency outside range | Deny due to value validation |
| Include `runtimeIdentity` in the same request | Deny out-of-permission modification per API contract |
| Remove `auditEnabled` via patch or document replace | Must not create config missing mandatory control |
| Use staging grant to edit production | Deny by environment boundary |
| Swap app in URL while keeping old `changeId` | Deny because approval mismatches resource |
| Alter payload after approval | Deny because content mismatches |
| Submit change based on stale version | Do not overwrite silently; return conflict per contract |
| Job accepted before grant was revoked | Handle per defined job policy and log reason |
| Call API directly instead of UI | Still subject to same server checks |
| Modify config via unpermitted database path | Blocked; if exception exists, monitored and reconciled |
| One instance has not received new version | Do not report entire deployment verified |
| Rollback to version with invalid secret reference | Do not skip checks merely because it is a rollback |

Testing must prove the denial reason. A request failing due to connection errors or malformed data does not prove field-level authorization is working.

### 13.4. Required deliverables

- Inventory of principals, write paths, and owners.
- Permission matrix by application, environment, and field group.
- Proposal, approval, application, and activation workflow.
- Policies for JIT, revocation, and pending jobs.
- Plan for handling the database write path.
- Evidence template containing no secrets.
- Test results for both allowed and prohibited paths.
- Rollback and effective-configuration reconciliation plan.

The exercise passes when a reviewer can clearly explain who may modify which values, why it is permitted, and what evidence confirms the change took effect within scope.

## 14. Metrics for maintaining control

Do not merely count roles or PAM sessions. More useful metrics include:

- Percentage of config sources and write paths with owners.
- Number of principals retaining broad config write permissions.
- Number of overdue production permission exceptions.
- Percentage of changes linkable from approval to effective version.
- Elapsed time from revocation decision until new operations are denied.
- Time to detect and handle drift outside standard flows.
- Number of security config changes bypassing mandatory conditions.
- Percentage of privileged fields with denial tests and alternate-path checks.

State denominators clearly. "Every change is audited" is meaningful only when APIs, pipelines, administrative tools, and brought-under-control exceptions are all included.

## 15. Self-check questions

**Why can permission to edit an endpoint be privileged?**

An endpoint can determine where data is sent, trust sources, or where code is loaded. Impact depends on how the application uses the value and runtime identity.

**Once secrets are placed in a vault, is configuration write permission still risky?**

Yes. Editors can change secret references or alter paths using secrets. Vaults must pair with narrow runtime permissions and allowed-reference checks.

**Is approving a ticket sufficient to allow all updates under that ticket?**

That should not be assumed by default. Approvals must bind to content, resource, version, and concrete conditions per policy.

**If a token expires, do jobs stop automatically?**

There is no universal guarantee. The system must define conditions applying to jobs and enforce them at appropriate points.

**Does revoking write permission automatically return configuration to its old state?**

No. Future permissions and already-altered configuration are two distinct states needing separate handling.

**Why must workflow modification permissions be examined alongside configuration write permissions?**

Workflows can determine how configuration is validated, approved, and released. Someone controlling workflows can affect the entire execution chain without appropriate independent boundaries.

**Is readback that only reads the saved document sufficient?**

Not necessarily. You need to know which version the application is using, whether another source overrides it, or whether any instance has not received the configuration.

**Should rollback always be allowed for anyone with normal edit permissions?**

No. It must be evaluated by permission and real impact; an old version may restore configuration that is no longer appropriate.

Configuration write permission must be governed as a capability affecting application behavior, data, and privileges. Only when inventory covers all write paths, permissions are bounded by content and resources, approvals bind to exact versions, and evidence links to effective state can PAM control this permission throughout operational lifecycles.
