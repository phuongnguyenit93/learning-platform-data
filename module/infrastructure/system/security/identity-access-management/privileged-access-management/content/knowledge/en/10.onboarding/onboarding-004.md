# Onboarding Network Devices: Bringing Network Infrastructure into PAM Management

## 1. Objectives and Scope

**Onboarding network devices** is the process of bringing administrative access paths of network devices into the privileged access management scope of Privileged Access Management (PAM), from object inventory and account/credential management to session control, rotation, recovery, and evidence retention.

Targets may include routers, switches, firewalls, load balancers, VPN appliances, or network controllers. Devices may have multiple management paths: CLI over SSH, web interfaces, APIs, console, centralized controller platforms, and other management protocols.

The goal is not merely saving a password in the vault. A device brought under properly scoped management should answer:

1. How are the device and its components identified?
2. Which accounts are used for administrators, automation, and emergencies?
3. Who can access, via which path, with what privileges, and for how long?
4. How are credentials retrieved, used, changed, and revoked?
5. What activities are recorded and to what extent can accountability be attributed?
6. How is recovery performed when PAM, AAA, or management paths fail?

This is a lesson on deployment workflows and architecture. Illustrative structures are not commands or syntax for any specific vendor device. Actual capabilities must be verified for each device family, software version, and connector.

## 2. Distinguishing Control Layers

| Layer | Function | What Cannot Be Automatically Inferred |
|---|---|---|
| Vault | Protects credentials, manages access and versions | Credentials were never copied externally |
| PAM broker or connector | Issues, uses, checks, or changes credentials per capability | Device privileges have been restricted to actual needs |
| Management gateway | Mediates connections and can record sessions | All direct access paths have been blocked |
| AAA | Authentication, authorization, and accounting per configuration | Every command across every protocol is controlled identically |
| Device-side role or privilege mechanism | Restricts actions at the target | Existing sessions lose privileges immediately when roles change |
| Configuration management system | Maintains desired configuration and deploys changes | Local PAM changes are always preserved |
| Audit and monitoring | Correlates decisions, sessions, and target activity | Sufficient evidence exists for uncollected paths |

AAA comprises three distinct responsibilities:

- **Authentication:** verifying the logging-in subject.
- **Authorization:** deciding which actions the subject may perform.
- **Accounting:** recording activity via supported mechanisms.

A device authenticating successfully through a centralized system does not prove appropriate command authorization exists. A login record also does not prove full session content was captured.

When using TACACS+, RADIUS, or other AAA mechanisms, verify the functions supported by the device and platform. Do not select based solely on protocol name or assume all PAM features come automatically.

## 3. Inventorying Devices and All Management Paths

### 3.1. Device Identification

Do not use a single IP address as the sole identifier. IPs can change or be reassigned to another device; DNS names can also represent a cluster rather than a single node.

A minimum profile may include:

| Information Group | Content to Identify |
|---|---|
| Identification | Asset ID, serial, or appropriate platform identifier |
| Function | Edge router, firewall, core switch, controller |
| Environment | Production, test, standby |
| Owner | Technical team and related service owners |
| Platform | Device model, software version, connector type |
| Management points | Address, name, port, protocol, and network scope |
| Topology | Standalone device, cluster, nodes, and logical access points |
| Authentication mechanism | Local accounts, AAA, keys, tokens, or certificates |
| Dependencies | DNS, time, AAA, PAM, controller systems |
| Recovery | Console, out-of-band path, and accountable personnel |

Distinguish physical devices or nodes from a logical cluster endpoint. If one management address can reach multiple nodes, understand which host identity and credentials are valid at each location.

### 3.2. Listing Entry Paths Before Applying Controls

~~~text
Administrator
  → PAM gateway → SSH → device
  → web interface → device
  → console server → device console
  → network controller → device

Automation
  → API → device or controller
  → backup/deployment jobs → used management protocol
~~~

Do not consider a device fully controlled if only SSH goes through PAM while web, API, or console still use shared broad credentials.

The purpose of inventorying is to define actual scope. An unintegrated path needs an owner, compensating controls, and a clear remediation plan or exception.

### 3.3. Inventorying Credential Consumers

A password may be used by backup tools, deployment systems, diagnostic tasks, and operators.

If you only change the password and test one SSH session, other consumers may break afterward. Know where consumers fetch credentials, whether they cache them, and how updates occur.

## 4. Correctly Identifying Accounts and Credential Types

| Type | Purpose | Points to Watch |
|---|---|---|
| Personal admin account via AAA | Ties user identity to access | Roles and command scopes must be tested at the target |
| Routine local admin account | Access when required by model | Avoid broad sharing or reusing the same credential across devices |
| Emergency local account | Recovery in defined situations | Requires protection and usability independent of related failure points |
| Automation account | Backups, deployments, or integrations | Has consumers, owner, and task-scoped privileges |
| Privilege-escalation secret | Transitioning to higher-privilege mode when platform has this mechanism | May be a separate object from the login password |
| Client SSH key | Authenticating administrative accounts | Must manage private key, installed public keys, and revocation |
| API token or key | API access | Check scope, lifetime, and revocation capability |
| Other management credentials | Monitoring or managing via separate protocols | Do not assume automatic protection merely by onboarding SSH accounts |

**SSH host keys** used to verify devices differ from client keys used to log in. Confusing the two can lead to mismanaged lifecycles or connecting to spoofed devices.

A login account may also need a separate secret to elevate privileges. The connector must support the exact flow; do not treat a login check in low-privilege mode as proof all required privileges are managed.

If an account authenticates against AAA or a directory, identify the exact credential management authority. A centralized credential used across many devices must not be modeled as independent local passwords and rotated copy by copy.

## 5. Choosing an Appropriate Access Model

### 5.1. Vault-Managed Local Credentials

PAM stores and uses local account credentials, potentially through a gateway so users do not need to receive secret values.

The advantage is compatibility with many legacy devices. Limitations requiring management include:

- The account may be shared among multiple people.
- Target-side identity may only show the technical account name.
- Password changes depend on connector and device capabilities.
- The credential may still remain usable through other access paths.
- Privileges may be standing even if session opening is time-bound.

### 5.2. Individual Identity via AAA, PAM Controlling the Session Path

The device uses AAA to authenticate or determine privileges, while PAM mediates access and monitors per capability.

Check the identity flow: whether the device sees the real user or an intermediary account, what attributes AAA receives, and what evidence links the PAM session to the target session.

Do not infer that having AAA means PAM does not need to manage local accounts. Emergency accounts and automation accounts may still exist.

### 5.3. Access via API or Controller

In some infrastructures, administrative work occurs via a controller rather than individual nodes.

In that case, objects to onboard may include the controller, access tokens, and direct node management accounts. Understand which changes are maintained by the controller and which local changes may be overwritten.

### 5.4. Models That Can Work Together

~~~mermaid
flowchart LR
    U["Administrator"] -->|Identity and request| P["PAM"]
    P -->|Permitted session| G["Gateway"]
    V["Vault"] -->|Controlled credential| G
    G -->|Management channel| D["Device or node"]
    D -.->|Authentication, privileges, accounting per design| A["AAA"]
    W["Automation workload"] -->|Request by workload identity| B["Broker or secret integration"]
    B -->|Scoped credential or token| W
    W -->|Management API| C["Controller or device API"]
    G --> L["Audit and monitoring"]
    D --> L
    C --> L
~~~

The diagram is a logical architecture. Not every device supports all of these paths or mechanisms.

## 6. Preparation Conditions Before Making Changes

Before migrating management paths or enabling rotation, conditions appropriate to scope are needed:

1. Owner and account catalog confirmed.
2. Privilege needs defined by job function.
3. Connector compatible with platform and authentication flow.
4. Management network paths and host identity checks prepared.
5. Consumers and dependencies identified.
6. Recovery options usable.
7. Deployment timing aligned with service impact.
8. Initial state evidence and relevant configurations protected.
9. Acceptance criteria and stop conditions agreed upon.

An open administrative session can help handle certain situations, but does not replace a reliable recovery path. Sessions can expire, disconnect, or lack required privileges.

Do not simultaneously change AAA, management ACLs, credentials, and account privileges without a way to isolate faults and recover. Splitting changes into verifiable steps reduces indeterminate states.

## 7. Establishing Management Connectivity and Host Trust

### 7.1. Right Network Path

The gateway or connector must reach the exact management endpoint. Identify connection sources, destinations, ports, protocols, return paths, and relevant network segmentation mechanisms.

Do not check only "TCP connects." Connectivity does not prove successful login, sufficient privileges, or the right device.

If connections pass through NAT, load balancers, or cluster endpoints, understand which physical device handles the session and how logs represent the access source.

### 7.2. Verifying Device Identity

For SSH, manage host key trust. For HTTPS, verify server identity and appropriate trust chains.

Initial trust information should be cross-checked via a trustworthy source. Do not blindly accept any new key or arbitrary certificate just to finish onboarding.

Host key or certificate changes may be legitimate due to node replacement, upgrades, or rotation, but still require verification. Ignoring warnings loses the ability to detect misdirected targets.

### 7.3. Separating Trust Errors from Credential Errors

If host identity verification fails, do not proceed to send credentials and interpret the result as a login failure.

Classify at least:

~~~text
Cannot reach endpoint
Cannot verify server identity
Cannot authenticate account
Authenticated but lacks privileges
Connector does not understand flow or response
Command succeeded but final state unknown
~~~

Proper classification avoids unnecessary credential rotation or resets.

## 8. Registering Objects and Credentials in the Vault

An onboarding profile may represent:

~~~yaml
asset:
  asset_id: net-edge-firewall-prod
  environment: production
  management_model: two-node-cluster
  owner_team: network-operations

managed_account:
  account_id: local-pam-maintenance
  identity_source: device-local
  intended_role: approved-maintenance-role
  credential_reference: vault-object-017
  shared_across_devices: false

access:
  preferred_path: pam-gateway
  protocol: ssh
  target_scope: approved-management-endpoints
  secret_export: restricted-by-policy

lifecycle:
  rotation_state: pending-validation
  recovery_path_state: verified-for-defined-scenarios
  onboarding_state: registered
~~~

This is illustrative logical data. It contains no real passwords, private keys, or tokens; it is not a runnable configuration file.

Points to keep clear:

- Credential reference is a management reference, not the secret value.
- A vault object does not prove the credential has been authenticated at the target.
- A registered state is not equivalent to ready-for-production.
- Account scope must indicate whether the credential belongs to each node, the whole cluster, or a central source.
- Permissions to view metadata, use credentials, and export secrets should be separated.

Initial credentials must be imported via an appropriate secure mechanism. Do not copy into tickets, chats, public checklists, or screenshots used as evidence.

## 9. Verifying the Connector Before Enabling Automation

Network devices may have multiple CLI modes, prompts, authentication steps, pagination mechanisms, or confirmation workflows. The connector must handle the exact flow in use.

Verify:

| Capability | Verification Question |
|---|---|
| Login | Does it reach the right node and account? |
| Mode recognition | Does the connector know which privilege level it is in? |
| Privilege escalation | Does it properly manage secrets and escalation steps if needed? |
| Task execution | Are actions syntactically, scope-, and privilege-correct? |
| Response parsing | Does it distinguish errors, warnings, and success? |
| Termination | Does it close sessions and save required results? |
| Rotation | Does it change and verify credentials at the right source? |
| Indeterminate state recovery | Does it reconcile before retrying? |

A connector that logs in but misidentifies configuration mode may execute mistakenly or misreport results.

If the device has banners, locale changes, multi-step authentication, or version-dependent responses, test impact within supported scope. Do not expand account privileges merely to mask connector bugs.

Initial verification steps should use low-impact actions with clear purpose. Even a read-only command can display secrets or sensitive configurations; evidence and logs must be handled appropriately.

## 10. Workflow for Bringing a CLI Path into PAM

### Step 1: Cross-Check Objects

Verify asset, endpoint, node, account, and credential source. Ensure centralized accounts are not mistakenly put into local rotation workflows.

### Step 2: Prepare Recovery Options

Check console or out-of-band paths within needed scope, authorized personnel, and how to obtain emergency credentials. Identify dependencies that could fail together.

### Step 3: Bounded Check of Current Credentials

Perform controlled checks to avoid account lockouts from repeated attempts. On failure, classify errors before retrying.

### Step 4: Open Session via PAM

Verify requester identity, approval conditions if any, and permitted resource set. Verify the gateway reaches the exact device.

### Step 5: Verify Privileges at Target

Perform tasks representative of the role. Check boundaries using suitable methods, avoiding dangerous changes just to prove denial.

### Step 6: Verify Evidence

Correlate PAM user, device account, timestamps, session ID, and related logs. Clarify what is recorded and what is not.

### Step 7: Test Planned Rotation

Change credentials within prepared scope, verify fresh login, and update necessary consumers. Handle configuration persistence and synchronization per device model.

### Step 8: Narrow Legacy Access Paths

After the new path meets requirements, handle direct paths or privileges per policy. Keep emergency paths controlled rather than leaving all legacy paths operating unrestricted.

### Step 9: Acceptance and Handover

Record accounts, access paths, verified functions, remaining limitations, rotation schedules, and alert recipients.

Do not move to the next step merely because an operation returned a success code. Evidence matching what is claimed is required, such as fresh login after rotation or privilege state read back from the target.

## 11. Coordinating with AAA and Directories

### 11.1. The Device May See a Different Identity Than PAM

If the gateway uses a shared local account, the device may only see that account. Individual attribution must rely on PAM session mapping and related evidence.

If personal identities are passed to AAA or the device, verify the exact subject and effective privilege attributes. Do not look only at the display name in the PAM interface.

### 11.2. Separately Test Authentication, Authorization, and Accounting

A verification suite should distinguish:

- Valid user, sufficient privileges.
- Valid user, no privileges on this device.
- Disabled account.
- Role not permitted to perform sensitive actions.
- Accounting unable to reach collector.
- AAA source temporarily unavailable.

Expected results must be based on policy and platform capability. Do not assume an accounting failure always blocks access or is always permitted to be ignored.

### 11.3. Fallback Must Be Understood by Scenario

Devices may behave differently when AAA rejects a user versus when AAA is unreachable. Method order, fallback conditions, and impact on local accounts depend on deployment.

Test actual behavior per design. Do not assume an "AAA then local" configuration always allows rescue when needed or always denies the right cases.

A local account sharing the same name as a central account can complicate flow analysis. Know which identity was used and which source determines privileges.

### 11.4. Group Removal Does Not Handle Every Session

When a person's privileges are removed in the directory or AAA, PAM must stop issuing new access per policy. Already open sessions, exported credentials, and cached privileges may need separate handling.

Revocation evidence must reach the enforcement point, not stop at the source group having changed.

## 12. Least Privilege, JIT, and JEA for Network Devices

### 12.1. Separating Diagnostic and Change Needs

Someone viewing link status does not necessarily need permission to edit ACLs, change routing, or manage accounts.

A role model can distinguish:

| Need | Scope to Consider |
|---|---|
| Monitoring and diagnostics | Permitted status and operational info |
| Configuration backup | Reading needed config parts and protecting exported data |
| Configuration changes | Resources, tasks, timing, and deployment conditions |
| Account administration | Creating, modifying, revoking identities and credentials |
| Emergency recovery | Special scope, evidence, and post-event review |

Role names do not prove effective privileges. Check at the target and consider commands or APIs that could lead to broader actions.

### 12.2. JIT Must Have Enforcement Boundaries

Limiting session opening windows can reduce access time through the gateway. However, a local account that always has administrative privileges remains standing base privilege if it can still be used outside that window.

If using temporary grants or time-bound role assignments, identify which component revokes them and the behavior of already granted sessions.

### 12.3. JEA Depends on Platform Capabilities

Some systems support command, role, or task restrictions; others only have broad privilege levels. When tasks cannot be narrowed, keep limitations clear and consider alternative execution paths.

Do not call session video recording a replacement for action restrictions. Recording supports detection and investigation; it does not by itself prevent a disruptive configuration.

## 13. Onboarding APIs, SSH Keys, and Automation

### 13.1. APIs Are a Separate Privileged Path

Onboarding CLI does not automatically manage API tokens. Inventory each token or integration identity, scope, owner, consumer, expiration, and revocation method.

If the API uses HTTPS, verify server identity. If tokens are sent in headers, ensure proxies, traces, and logs do not record raw values.

### 13.2. SSH Keys Have Two Sides to Manage

For client-key authentication:

- Private keys must be protected and restricted in who can use them.
- Corresponding public keys or trust mechanisms at targets must be inventoried.
- Revocation must invalidate the authentication path at the target.
- Replacing a private key in the vault does not automatically remove old public keys from devices.

If the platform uses short-lived certificates, understand lifetimes, signing authorities, and revocation capabilities. Do not assume a lease in PAM is enforced by the device.

### 13.3. Automation Needs Separate Identities and Credentials

Backup or deployment jobs should not use a personal administrator's credentials merely because they are available.

Separate by need, restrict privileges, and manage secret retrieval. If credentials must be returned to workloads, evaluate storage locations, caches, logs, and copies.

When multiple consumers share one credential, rotation must be coordinated. Separating accounts by function often reduces blast radius, but must fit device and operational capabilities.

## 14. Rotating Credentials Without Losing Management Access

### 14.1. Understanding the Exact Object Being Changed

Before rotating, determine:

~~~text
Does the credential belong to:
  one node's local account?
  a cluster's shared account?
  an AAA-authenticated account?
  a privilege-escalation secret?
  a controller token?
  an automation task credential?
~~~

Changing the wrong source may fail to change the intended managed credential or unexpectedly affect multiple devices.

### 14.2. Reference Rotation Flow

~~~text
Confirm scope and consumers
  → check recovery conditions
  → prepare new credential via secure mechanism
  → apply change at the right source
  → record outcome or unknown state
  → update managed version and consumers per design
  → verify with a fresh connection
  → handle persistent saving and related sync
  → confirm final state and evidence.
~~~

This is not an atomic transaction across the device, vault, and consumers. Specific sequences must match supported mechanisms and ways to avoid desynchronization.

### 14.3. Do Not Equate Response with Actual State

The device may have changed the credential, but the connection dropped before the connector received the result. Automatically rerunning without reconciliation can cause PAM to create further state drift.

Distinguish at least:

- Definitely not applied.
- Applied and verified.
- Possibly applied but unverified.
- Vault or consumer out of sync.
- Recovered via authorized procedure.

Unknown states must be handled per runbook, never marked rotation successful merely because the task finished.

### 14.4. Verifying New and Handling Old Credentials

Open connections may continue after password changes. Therefore, open a fresh connection to test the new credential within scope.

Do not repeatedly attempt old credentials in bulk to prove invalidation if it could lock accounts or impact devices. Choose verification methods suited to platform capabilities and limit attempts.

Changing a password does not implicitly close old sessions, revoke other tokens, or delete SSH keys. Those objects must be handled separately if the goal is access revocation.

## 15. Saving Configurations, HA Clusters, and Controllers

### 15.1. Running Changes Differ from Persistent Changes

Some devices distinguish candidate, running, or startup-saved configurations. Other platforms have different models.

Know where account or credential changes are saved, when they take effect, and whether they survive reboots or state transitions.

Do not infer that a password change command persisted across all configuration layers. Nor perform broad save operations if doing so could persist other unapproved changes.

### 15.2. HA Clusters Require Mapping Nodes and Logical Objects

Questions to answer:

- Are credentials synchronized across nodes or managed separately?
- Does the management endpoint go to the active node, a logical address, or each node?
- Changes on which node act as the source?
- Is there synchronization latency?
- After failover, which host key or certificate is observed?
- How can each node's state be checked?

Do not assume one rotation through a logical endpoint updated every node. If local credentials are not synchronized, separate management objects may be needed.

Failover or reboot tests are performed only within plans appropriate to service impact. When a scenario has not been verified, the record must state the limitation instead of claiming confirmation.

### 15.3. Controllers and Desired Configuration

A controller or deployment tool may rewrite accounts, keys, or AAA settings according to templates.

If PAM changes a credential locally while the desired configuration source still holds the old value, the next deployment may overwrite it or create drift.

Agree on the authoritative source, secret reference mechanism, and update responsibilities. Configuration backups must also be protected since they may contain sensitive data or material enabling credential recovery.

## 16. Recovery, Reconciliation, and Break-Glass

### 16.1. Reconciliation Is a Privileged Action

In credential management, reconciliation typically refers to bringing target credentials and managed state back into sync, possibly via an identity with reset rights.

Reconciliation accounts must have scope, owners, and usage conditions. Do not use one infrastructure-wide admin credential just to simplify every error case.

Before resetting, know affected objects and consumers. Resetting a centralized credential can disrupt multiple systems.

### 16.2. Emergency Paths Must Address the Exact Failure Point

If PAM is down, an emergency account sitting only in a vault that requires PAM itself for access may not serve recovery goals.

If AAA is down, know whether local or console paths actually work in that scenario. If the management network fails, a console path traversing the same failure point may not help.

Design must specify dependencies and access methods tested within needed scope, along with appropriate protection and monitoring.

### 16.3. Rollback Based on Actual State

Rollback may involve restoring configurations, fixing mappings, adjusting connectors, or setting replacement credentials. It is not always restoring the old password.

If the old credential is suspected of compromise, reusing it to restore access could restore an intrusion path. Remediation must consider root cause and residual risk.

After break-glass usage, review actions, revoke temporary privileges, handle exposed credentials, and supplement evidence. Emergencies do not turn access paths into permanent exceptions.

## 17. Acceptance Evidence and Completion Criteria

### 17.1. Evidence Per Claim

| Claim | Appropriate Evidence |
|---|---|
| Object registered | Record with asset, account, owner, and scope |
| Connectivity verified | Right endpoint, host identity, and connection result |
| Credential usable | Fresh authentication at right source and right account |
| Appropriate privileges | Role or representative task test results at target |
| Sessions controlled | Request, decision, session, and identity correlated |
| Rotation works | Change, managed version, and post-change authentication |
| Consumers updated | Results from each in-scope consumer |
| Cluster synchronized | Verified node or synchronization mechanism evidence |
| Recoverable | Test results for defined recovery scenarios |
| Legacy access paths handled | Config, checks, or exceptions with clear owners |

A screenshot saying "account added" does not prove rotation, privileges, or recovery meet requirements.

### 17.2. Acceptance Record Content

References that can be recorded:

~~~text
asset_id
node_ids_or_logical_endpoint
managed_account_id
credential_reference_and_version
access_policy_version
connector_profile_and_supported_platform
session_test_reference
rotation_test_reference
consumer_validation_references
recovery_validation_reference
remaining_exceptions
owner_and_handover_reference
~~~

Do not put secret values into the record. CLI logs, configs, or videos may contain sensitive data and thus require appropriate access permissions and protection.

### 17.3. Limitations of Session Evidence

If users access via a shared account through a gateway, the requester can be linked to the gateway session. However, an out-of-gateway connection using the same account may not receive equivalent attribution.

Cross-check target logs, timestamps, and access paths. Time synchronization helps correlation, but does not replace session IDs or connection path evidence.

Do not claim full action capture if only screen recording one interface while APIs or consoles remain outside scope.

## 18. End-to-End Scenario: Onboarding a Firewall Pair

### 18.1. Current State

A production firewall pair has:

- Two node management endpoints and one logical endpoint.
- AAA for administrators.
- One emergency local account.
- One API account for the backup tool.
- One central controller maintaining configurations.
- A console path for recovery.

The goal is routing admin sessions through PAM, managing local credentials, narrowing backup tokens, and having rotation evidence.

### 18.2. Clarifying Scope Before Configuration

The deployment team must determine whether local credentials synchronize between the two nodes, where the logical endpoint routes, and whether the controller overwrites local changes.

The API account is profiled separately because it does not go through SSH sessions. The backup role is evaluated by needed read data, while protecting exported configurations.

AAA continues as an identity or privilege decision source per design. PAM must maintain mapping between administrators, gateway sessions, and target accounts.

### 18.3. Layered Deployment

A possible sequence:

1. Verify trust and connectivity to identified endpoints.
2. Register accounts and vault objects at the right sources.
3. Test a diagnostic session through the gateway.
4. Check privileges, logs, and approval conditions.
5. Test local rotation within prepared scope.
6. Verify new credentials and per-node state per the model.
7. Check that the controller does not revert to old states.
8. Verify backup integration with the new credential or token.
9. Narrow direct paths and hand over emergency procedures.

If step 6 lacks evidence for the remaining node, the record must keep that part incomplete. Do not extrapolate results from one node to the whole cluster.

### 18.4. Failure During Rotation

Suppose the task reports a timeout after the credential change step. The vault retains the old version, while it is unclear whether the device applied the change.

Handling must:

- Stop uncontrolled retries.
- Identify affected nodes and objects.
- Use appropriate verification or recovery mechanisms.
- Reconcile target-side credentials with vault state.
- Update in-scope consumers.
- Re-verify using a fresh connection.
- Clearly record the indeterminate window and final outcome.

Do not mark success merely because old sessions remain open. Nor reset every account across the whole cluster before knowing failure scope.

## 19. Scaling to Multiple Devices and Post-Onboarding Monitoring

### 19.1. Deploying by Cohorts with Similar Characteristics

Group by device family, software version, authentication mechanism, HA model, and connector.

A profile working on one device does not prove suitability for the entire fleet. Select a representative group, test differences, and expand under control.

Avoid enabling simultaneous rotation across many devices sharing a credential without understanding sources and dependencies. Incidents can escalate into widespread loss of administrative access.

### 19.2. Monitoring Drift

After onboarding, detect:

- New local accounts or keys outside the catalog.
- Expanded roles.
- Mismatched credentials or failed rotations.
- Controllers overwriting management settings.
- Newly opened direct management paths.
- Unexplained host key or certificate changes.
- Consumers continuing to use old credentials.
- Privileged sessions lacking corresponding requests or evidence.

Drift detection should lead to triage and remediation, not automatically deleting every unknown object without understanding impact.

### 19.3. Useful Metrics

| Metric | Meaning |
|---|---|
| Devices with inventoried owner, accounts, and management paths | Clarity of management scope |
| Accounts with platform-verified rotation | Credential lifecycle management capability |
| Failed or indeterminate rotations | Risk of state divergence and disruption |
| Time from revocation to invalidation at target | Response effectiveness |
| Sessions linking request, user, and target account | Accountability quality |
| Uncontrolled access paths having a remediation plan | Remaining residual risk |
| Credentials shared across multiple devices or consumers | Blast radius upon compromise |
| Recovery checks still matching current configuration | Ability to handle control-point failures |

Do not use the count of devices added to the vault as the sole metric. That number does not reflect privileges, sessions, rotation, or recovery paths.

## 20. Common Mistakes and Applied Exercise

### 20.1. Common Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Saving only a password then considering onboarding done | Misses privileges, sessions, and consumers | Accept by capability and scope |
| Using one password for the entire device fleet | Compromising one credential has broad impact | Separate credentials per appropriate model |
| Rotating AAA accounts like local accounts | Wrong source, can impact multiple devices | Identify credential source before changing |
| Disabling host key or certificate checks | May send credentials to spoofed targets | Manage trust and change lifecycles |
| Repeatedly retrying logins | Causes account lockouts or noise in investigations | Classify errors and limit retries |
| Testing with old sessions after password change | Does not prove new credential works | Authenticate with fresh connections |
| Ignoring backup or automation consumers | Jobs break after rotation | Inventory and verify consumers |
| Assuming clusters auto-sync credentials | Nodes retain old credentials or lose access | Check model and per-scope evidence |
| Controller retains old configuration | PAM changes are overwritten | Unify authoritative configuration source |
| Recording viewed as preventing all actions | Target-side privileges remain too broad | Restrict roles and tasks at enforcement points |
| Emergency account depends on same failure point | Cannot recover when needed | Design scenario-based recovery paths |
| Reporting success when rotation outcome is unclear | Vault and device may diverge | Reconcile and confirm final state |

### 20.2. Exercise

A team is preparing to onboard 40 switches. All use the same local account. A backup tool keeps the password in its own configuration. The connector logs in successfully on one switch, and the team wants to turn on fleet-wide rotation. They have not identified which switches are controller-managed; have not checked console access; and do not know whether password changes persist across reboots.

Answer:

1. What did the successful login result prove?
2. Which dependencies could cause rotation to affect multiple devices?
3. Why can you not extrapolate from one switch to the entire group?
4. Which states must be distinguished if rotation times out?
5. What evidence is needed before acceptance?
6. How can deployment be split into small steps?

Analysis hints:

- Successful login only proves one authentication path under tested conditions, not rotation or recovery.
- Shared credentials, backup tools, and controllers can create dependencies or overwrites.
- Device models, versions, management modes, and configuration saving models may differ.
- Distinguish not applied, applied, unknown, and unsynchronized consumers.
- Evidence is needed for right credential source, privileges, fresh connections, lifecycle, consumers, and recovery paths.
- Inventory, pick a representative cohort, verify each capability, then expand by understood scope.

## 21. Key Points to Grasp

Onboarding network devices into PAM means managing a privileged access chain from requester identity to target-side accounts, credentials, privileges, and sessions.

A device is only accepted within the scope supported by evidence. Storing secrets, logging in, successful rotation, cluster synchronization, and recoverability are distinct capabilities requiring separate verification.

When designing or operating, trace every management path and every consumer. Each object needs an owner, enforcement mechanism, lifecycle, and appropriate final-state evidence.
