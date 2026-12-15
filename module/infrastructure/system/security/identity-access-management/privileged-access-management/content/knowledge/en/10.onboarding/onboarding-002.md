# Onboarding a Target System into PAM

Onboarding a target system is the process of bringing a target system into the privileged access management scope of Privileged Access Management (PAM). A target system may be a Linux or Windows server, database, network device, infrastructure cluster, or resource administered via API.

The desired outcome is not merely having an asset row appear in the PAM interface. Authorized personnel must access the right system, using the right identity and privilege scope, through a controlled connection path; credentials are managed by design; sessions and critical changes have evidence; and the operations team knows how to handle failures in the PAM flow.

In the Onboarding chapter, this lesson focuses on the lifecycle of bringing a target system under management. Bringing individual administrative or service accounts into the vault is a related part that must be verified separately. A target may already be declared in PAM while accounts, policies, or session recording capabilities are not yet ready.

## 1. Objectives and Foundational Concepts

After this lesson, learners can:

- Identify the information and prerequisites needed before onboarding a target system.
- Distinguish between declaring a target, bringing accounts under management, and opening user access.
- Design connection paths, verify target identity, and restrict privileges of integration components.
- Bind the target to appropriate least privilege, JIT, JEA, credential management, and audit policies.
- Build acceptance tests, rollback plans, and demonstrable handover criteria.

| Concept | Meaning in This Lesson | Example |
| --- | --- | --- |
| Target system | System or resource affected by privileged operations | Order-processing server in the production environment |
| Endpoint | Address and protocol to reach a function of the target | FQDN and SSH port; management API address |
| Managed account or principal | Identity with privileges on the target managed or used via PAM | Maintenance account, temporary role, service principal |
| Credential | Material used to authenticate an identity | Password, SSH key, certificate, or token |
| Connector | Integration component to connect, manage accounts, or execute certain operations | Connector that checks credentials and changes passwords |
| Session gateway | Intermediary component for the designed access path through PAM | Gateway forwarding SSH or RDP and recording sessions |
| Owner | Person or team responsible for the system and change acceptance | Database platform operations team |

An endpoint does not necessarily correspond to a physical asset. A database cluster may have a failover role-switching endpoint; a server may have multiple management interfaces. Determine the unit of management and privilege boundaries before creating the target to avoid accidentally granting permissions to the entire cluster or missing a node.

## 2. Defining "Onboarded" Through States

Progress should be represented by states with clear criteria rather than a single generic completion flag:

```mermaid
flowchart LR
    A[Proposed] --> B[Identified and owner confirmed]
    B --> C[Target declared without broad access]
    C --> D[Connectivity and authentication passed]
    D --> E[Credentials and policies passed]
    E --> F[Controlled pilot testing]
    F --> G[Operational handover]
    F --> H[Halt or rollback]
    H --> C
```

This is an illustrative state model. State names in a product may differ, but the meaning should be preserved: creating a target object does not automatically enable broad access rights. Transition to operations only after corresponding acceptance criteria are met and the owner confirms.

For example, a target may establish SSH connections successfully but not yet have JIT privilege revocation tested. The appropriate state is not yet ready for JIT user groups, rather than marking complete because a single login worked.

## 3. Gathering the Intake Profile

### 3.1. Identification, Scope, and Responsibility

| Information Group | Required Content | Why It Matters |
| --- | --- | --- |
| Asset identification | Stable Asset ID, display name, system type, management boundary | Avoids confusing objects when names or IPs change |
| Environment | Production, staging, development; network zone or tenant | Prevents applying test-environment policies to sensitive systems |
| Criticality | Function, outage impact, involved data | Guides change window selection, pilot scope, and evidence requirements |
| Owner | Owning team, operational contact, handover acceptor | Prevents targets from existing without someone accountable |
| Management path | Protocol, port, endpoint, planned gateway or agent | Designs connection flows and network controls |
| Accounts and roles | Human identities, shared accounts, service accounts, existing privileges | Distinguishes interactive access needs from application needs |
| Dependencies | Services, scheduled jobs, HA clusters, processes using credentials | Avoids disruptions when changing credentials or revoking privileges |
| Change management | Change scope, execution window, stop conditions, rollback method | Reduces risk when migrating access paths |
| Evidence | Event types, session recordings, lookup location, and policy retention period | Establishes auditability after operational cutover |

Discovery data can be an input, but scan results alone are insufficient to prove ownership, criticality, or asset accuracy. Do not automatically put every discovered account into credential rotation before knowing who uses them.

### 3.2. Classifying Identities Before Intervening

At least the following groups must be separated:

- **Administrators:** prioritize preserving individual identity across requests, approvals, and access sessions.
- **Shared administrative accounts:** require mapping to actual users, restricted checkout, or brokered access by design.
- **Service accounts:** require identifying the application and all credential consumers before making changes.
- **PAM integration accounts:** used to check, manage, or recover credentials; must have restricted privileges and monitoring.
- **Emergency identities:** serve special cases under a separate workflow, with post-use verification and reconciliation.

Do not assume an account named "admin" is idle or has no dependencies. Nor assume a service account is low-risk merely because no human logs in interactively.

## 4. Designing Connection Paths and Trust Boundaries

### 4.1. Separating Paths to Verify

```mermaid
flowchart LR
    USER[User] --> PORTAL[PAM Portal and Authentication]
    PORTAL --> POLICY[Evaluation and Approval]
    POLICY --> GATE[Session Gateway]
    GATE --> TARGET[Target System]
    VAULT[Vault] --> GATE
    MGMT[Management Connector] --> TARGET
    MGMT --> VAULT
    GATE --> AUDIT[Audit and Session Evidence]
    MGMT --> AUDIT
    TARGET -. target logs if integrated .-> AUDIT
```

The diagram shows logical relationships; it does not require every product deployment to have the same communication direction or component count. Inspect the actual network paths of the deployed product, including outbound agent connections to PAM if any.

Three paths commonly confused with each other are:

1. User to PAM portal to request or open a session.
2. Gateway to target system to establish an administrative session.
3. Connector to target system to check, change, or handle credentials.

Being able to access the PAM UI does not prove the gateway can reach the target. Being able to open a session also does not prove the connector has sufficient permissions to change passwords. Each path needs its own checks and evidence.

### 4.2. Opening Restricted Connectivity

Network rules must specify source, destination, protocol, port, and specific purpose. Prefer allowing from assigned gateways or connectors rather than the entire administrative network zone.

Check DNS, routing, firewalls, proxies, and time synchronization on relevant components. For HA systems, consider standby nodes, failover role-switching endpoints, and behavior when a gateway fails over to another node. Do not test only one IP and assume all recovery paths work.

If the goal is to force administrative access through PAM, creating the target is not enough. Implement appropriate controls at the network, target configuration, or identity layer to restrict direct access paths. Emergency paths, if any, must be defined and managed as a separate exception.

### 4.3. Verifying the Right Target System

A successful TCP connection does not prove you reached the right machine. Before transmitting credentials or accepting a session, an appropriate target identity verification mechanism is required:

- For SSH, verify the host key or host certificate according to the chosen trust model.
- For protocols using TLS, verify the trust chain, target hostname, and certificate validity per appropriate configuration.
- For APIs or cloud platforms, verify the right endpoint, tenant or platform account, resource ID, and resource scope.

Initial fingerprints or trust information must be confirmed through an appropriate authoritative source. Do not disable target identity verification as a standard step to make connections succeed. When a host key or certificate changes unexpectedly, stop and verify instead of automatically accepting the change.

## 5. Declaring the Target with Narrow Initial Access

The illustrative configuration below describes information that needs to be agreed upon. This is not an import schema or API of any specific product:

```yaml
target:
  asset_id: asset-linux-orders-02
  display_name: Orders maintenance host 02
  environment: production
  owner_group: platform-orders
  resource_scope: host-only
  endpoint:
    hostname: orders-admin-02.corp.example
    protocol: ssh
    port: 22
  connection:
    gateway_pool_ref: prod-admin-gateways
    trust_profile_ref: verified-ssh-hosts
  credential_management:
    credential_ref: vault-ref-managed-maintenance-account
    connector_profile_ref: linux-maintenance-managed
  access:
    policy_ref: production-maintenance-jit
    allowed_group_ref: pam-onboarding-pilot
    recording_profile_ref: privileged-terminal-evidence
  lifecycle:
    readiness: pilot
    change_ref: CHG-PAM-002
```

Fields ending in `_ref` are logical references. Do not embed passwords, private keys, or tokens directly into the target profile. The `host-only` scope in the example expresses the intent to manage only a single machine; the deployed system must have practical mechanisms to enforce that scope.

When declaring, check for duplicates by asset identifier and environment context. Two different names may point to the same machine; an IP may be reused for another asset. Creating duplicate targets can cause users to go through two different policies or credentials to be rotated simultaneously by two workflows.

Keep the permitted user group to pilot scope. Do not assign a broad user group merely because the connector connected successfully.

## 6. Bringing Identities and Credentials Under Management

### 6.1. Determining Minimum Integration Permissions

Connectors may need capabilities such as verifying credentials, changing passwords for a set of accounts, or querying target attributes. These capabilities depend on the platform and integration method. Identify the exact operations needed, test them, and restrict permissions accordingly.

Do not assume every connector needs system-wide administrative privileges. If a powerful privilege is strictly required, document the reason, restrict connection sources, restrict affected accounts, and monitor usage of that privilege.

Distinguish the following functions:

| Function | Question to Answer |
| --- | --- |
| Check credential | Can the currently stored credential authenticate to the right account and right target? |
| Change credential | Can the credential be changed and the new version stored safely? |
| Reconcile and restore synchronization | When the vault and target mismatch, who is authorized to determine and restore the right state? |
| Provision temporary identity or privileges | Where are privileges created, how do they expire, and can revocation be verified? |

A successful credential check only proves a capability at the time of testing. It does not automatically prove credential changes or failure recovery will succeed.

### 6.2. Caution with Accounts That Have Dependencies

Before enabling rotation for a service account, list where the credential is consumed: applications, Windows services, scheduled jobs, connection pools, configuration files, agents, or integrated systems.

Determine how consumers are updated, the execution order, and the behavior of active connections. Some systems support multiple credentials or overlap periods; others require restarting components. Do not assume you can change a password and every application will automatically use the new value.

For SSH keys, distinguish changing authorized keys at the target from key distribution on the client side. For certificates or short-lived tokens, the issuance, expiration, and revocation lifecycle can replace traditional password changes. Acceptance criteria must match the actual credential type.

### 6.3. Handling Credential Drift Cases

During a password change, a situation may occur where the target changed successfully, but PAM did not receive the response or failed to save the new version. Blindly retrying can increase divergence or cause account lockout.

The onboarding plan must specify how to distinguish success, failure, and unknown outcomes; who performs reconciliation; and what synchronization recovery mechanisms are supported. Monitor account lockout thresholds and authentication test limits so a test does not become an operational incident.

Do not record credential values in tickets or logs as evidence. Use account IDs, version references, timestamps, and appropriate verification results.

## 7. Binding Access Policies to the Right Scope

### 7.1. Policy Dimensions

Before allowing target usage, agree on:

- Who can request access: specific groups, identities, or workloads.
- Which roles or accounts they may use on the target.
- Authentication conditions, approvals, purpose, and allowed times.
- Validity duration and how privileges are revoked or sessions terminated.
- Set of permitted tasks if applying JEA or an equivalent restriction mechanism.
- How credentials are used: via gateway, issued to workloads, or controlled checkout.
- Session recording, audit requirements, and behavior when evidence components fail.

Apply least privilege on both sides: PAM policies and effective privileges at the target. Allowing a role named "maintenance" provides no meaningful restriction if that role still has full privileges on the target system.

### 7.2. JIT and JEA Must Be Enforced

For JIT, identify when privileges are granted, on which component, how long they remain valid, and how expiration or revocation is verified. Setting a duration in a request is insufficient if static privileges on the target still persist afterward.

For JEA, an appropriate platform-level task restriction mechanism is required. A list of operations in an approval ticket does not automatically stop a user from opening a shell or invoking another tool. Test both allowed operations and out-of-scope operations at the enforcement point.

Feasible scope may vary across targets. If a system only supports brokering full-privilege sessions, accurately reflect that limitation in privilege design and risk acceptance; do not label it JEA merely because sessions are recorded.

### 7.3. Non-Interactive Paths

Service accounts or workloads typically do not open sessions through a user interface. Separately design how workloads prove identity, obtain credentials or short-lived privileges, and are constrained to resources.

Do not force an automated process to share a personal account for onboarding convenience. Nor assume interactive user approval policies can be applied verbatim to every automated run.

## 8. Verifying Audit and Session Evidence

An onboarded target needs a trace connecting the initiating user or workload, request, grant decision, effective identity, and target resource.

| Milestone to Observe | Expected Evidence |
| --- | --- |
| Target creation or modification | Acting subject, timestamp, modified attributes, and change reference |
| Request and decision | Request ID, requester, scope, approver if applicable, policy decision |
| Access initiation | Session ID or usage ID, target ID, source identity, and effective identity |
| In-session activity | Events or recordings per protocol observability and configuration |
| Termination and revocation | Session close result, expiration or privilege revocation, errors needing handling |
| Credential management | Check, change, or reconciliation result; version reference when needed |

Test reopening a recording using the permissions of an assigned reviewer, rather than just seeing a "recording enabled" message. Verify target identification, timestamps, completeness, and linkage between events and recording objects.

Do not promise visibility into every operation simply because video or command logs exist. Protocols, applications, and encryption layers affect observability. Parts requiring target-side logs must be identified and integrated by design.

Restrict permissions to view and export recordings because they may contain sensitive data. At the same time, test the evidence pipeline when the gateway loses connectivity, recording uploads are slow, or the storage repository fails according to the approved operating mode.

## 9. Pilot and Acceptance Testing

Perform first in an appropriate environment or on a representative target with approved scope. For production, use a change window, monitors, and clear stop conditions.

Acceptance testing must demonstrate both allowed behavior and denial capability. The matrix below is a reference framework; execute only cases suited to the actual architecture:

| Group | Test | Pass Condition |
| --- | --- | --- |
| Target identification | Cross-check asset ID, endpoint, and server identity | Connects to the right system and right environment |
| Valid access | Pilot group member requests and opens a session | Right account or role, right scope and duration |
| Access denial | Out-of-scope user requests target or disallowed role | Denied with appropriate evidence |
| Authentication and approval | Missing required conditions or using an expired approval | No privileges granted contrary to policy |
| JIT | Grant time-bound privilege then let it expire or revoke | State at target matches policy and can be reconciled |
| JEA | Perform an allowed task and an out-of-scope task | Out-of-scope task is blocked at the enforcement mechanism |
| Credential | Check, change, and re-verify if required by the model | Vault and target are consistent; dependencies continue operating |
| Evidence | Look up events and open a test session recording | Correctly links identity, target, and session; notes unobservable parts |
| Direct access paths | Test from designated sources within test scope | Restricted by design; controlled exceptions |
| Resilience | Test gateway failover or approved failure scenarios | Behavior matches design without silently bypassing policies |
| Emergency | Verify approved emergency access workflow | Accountable subject, evidence, and post-use reconciliation |

Do not cause production outages just to complete a test row. Disruptive scenarios may need testing in a representative environment or under a separate change plan. Untested parts must be honestly recorded with an owner and handling plan before acceptance.

When saving results, use test IDs, timestamps, conditions, observed outcomes, and evidence references. Do not rely solely on a screenshot of the target list to prove the entire workflow operates.

## 10. Cutover: Transitioning to the Official Operational Path

After the pilot, transition usage rights in small groups rather than opening immediately to the entire team. Reference sequence:

1. Confirm acceptance conditions and remaining limitations with the owner.
2. Re-check endpoints, policies, user groups, target privileges, and trust configuration.
3. Finalize the credential change plan and update dependencies if any.
4. Open the PAM flow for the first operational group, monitoring results and service impact.
5. Restrict legacy paths by design after the new flow is confirmed operational.
6. Monitor login failures, account lockouts, failed sessions, credential drift, and audit gaps.
7. Expand scope per plan, then hand over operational and incident contacts.

Keep parallel access paths only with clear justification, owner, and expiration deadline. If legacy paths remain open indefinitely, users may bypass PAM and negate the benefits of bringing the target under management.

For HA or clustered systems, identify which configurations must remain consistent across nodes, whether credentials are shared, and behavior during role failover. Avoid leaving one node routed through PAM while the standby node still uses the legacy mechanism.

## 11. Stop and Rollback Plan

### 11.1. Pre-Defining Stop Conditions

Stop conditions may include:

- Target identity does not match the confirmed profile.
- Authentication causes repeated errors, signs of impending account lockout, or service impact.
- Changing credentials breaks a critical dependency.
- Unable to revoke privileges or determine effective privilege state.
- Mandatory sessions or events are not recorded as committed.
- No authorized party to accept risk or no suitable recovery path available.

When stopping, preserve evidence and distinguish between not executed, executed, and unknown states. Do not continue trying different credentials without understanding the cause.

### 11.2. Rollback Must Consider State Outside PAM

Deleting the target object from PAM does not automatically restore firewalls, target privileges, credentials, or service configurations. The rollback plan must list changes made and their corresponding handling.

| Change | Rollback Considerations |
| --- | --- |
| Target declaration and user groups | Narrow or disable the new access path per workflow, retaining change trail |
| JIT privileges or temporary accounts | Check state at the target and revoke still-valid parts |
| Changed credentials | Reconcile active version; restore operability via supported mechanism |
| Dependent application configuration | Update to a consistent state and verify service |
| Firewall or agent | Restore per approved change plan, avoiding broad access gaps |
| Recordings and audit | Preserve evidence of both successful and failed attempts |

Do not blindly restore an old vault configuration if credentials on the target have already changed. Nor assume changing back to the old password is an appropriate rollback: it may violate policy, be unsupported by the system, or no longer be a safe secret.

A successful rollback must be confirmed by actual service, privilege, and credential state, not merely by reverting the UI.

## 12. Practical Scenario: Bringing a Maintenance Server into PAM

The Orders team has a production server administered via SSH. Engineers currently use a shared administrative account; there is a nightly job using a separate credential. The goal is to route administrator access through PAM, preserve personal identities, restrict grant duration, and record sessions.

### Step 1: Finalize Scope

The owner confirms asset ID, endpoint, criticality, and change window. The team separates the nightly job account from administrator access paths to avoid changing credentials outside inventoried scope.

The user path is onboarded first. The nightly job account is only changed under a separate plan once it is known how the application consumes new credentials.

### Step 2: Verify Connectivity and Trust

The gateway is permitted to reach SSH on the exact server. The connector has only the management permissions needed for the selected account. The host key is cross-checked against the confirmed trust profile; connections do not use check-bypass modes.

The team tests from the assigned gateway and connector themselves. An admin laptop being able to log in is not used in place of testing these two paths.

### Step 3: Bind Identities and Policies

The pilot group comprises two engineers with personal accounts. Each request must specify purpose, target, and duration. Target privileges are restricted by design, with a mechanism to verify revocation; out-of-scope tasks must be blocked if a JEA model is applied.

Do not open a broad operational group at this stage. Shared accounts must not become a free pass for everyone to bypass personal identity.

### Step 4: Test and Observe

One engineer opens a valid session; someone outside the pilot group is denied. The team checks the right target, effective identity, session recording, and termination event. After the JIT duration expires, the team reconciles privileges at the target.

If the session closes but privileges have not been revoked, the target does not meet JIT usage criteria. The team resolves the cause and repeats the relevant check before expanding.

### Step 5: Handover

After owner acceptance, the team expands in waves and restricts direct SSH paths per plan. Emergency exceptions follow a separate workflow. The handover record contains operational info and evidence references, without credentials.

## 13. Handover Package and Post-Onboarding Maintenance

A practical handover package includes:

- Confirmed asset ID, resource scope, endpoint, and owner.
- Integration type, gateway or connector, network flows, and target trust model.
- Managed identities, credential types, and known dependencies.
- Usage policies, privilege durations, approval requirements, and accepted exceptions.
- Test results, observability limitations, and incomplete parts with assigned owners.
- How to look up audit logs, session recordings, and credential management results.
- Incident contacts, recovery plans, and conditions to place the target into a restricted state.
- Change reference and owner acceptance confirmation.

Onboarding does not end management responsibility. Re-evaluate when owners change, environments shift, OS upgrades occur, endpoints change, host keys change, target policies change, or credential-consuming applications change.

A rebuilt asset may retain the same DNS name but have a different host identity and privilege scope. Decommissioned assets also require revoking privileges, handling credentials, cleaning up policies, and retaining evidence per defined lifecycle. Do not assume a previous onboarding proves the current configuration remains secure.

Useful metrics include targets missing an owner, consecutive failed credential checks, missing session recordings, unrevoked temporary privileges, unreachable targets, and overdue direct-access exceptions.

## 14. Common Mistakes and Practice Exercise

| Common Mistake | Consequence | Design Mitigation |
| --- | --- | --- |
| Marking complete right after creating the target | Unknown whether login, credential change, or session recording works | Use acceptance criteria per capability |
| Identifying solely by IP | Easy to mismanage when IPs change or are reused | Use asset ID and verify target identity |
| Changing service account credentials before knowing dependencies | Disrupts applications or jobs | Inventory consumers and test update workflow |
| Using a full-privilege integration account for all targets | Increases blast radius if integration is compromised | Restrict privileges and partition management scope appropriately |
| Enabling session recording without reviewing evidence | May miss segments, target wrong host, or fail retrieval | Test searching and opening recordings during pilot |
| Testing only authorized users | Fails to catch overly broad policies | Test denial and out-of-scope cases as well |
| Rolling back by deleting the target | Target-side privileges, credentials, and changes remain | Roll back according to the actual state of each change |
| Keeping legacy paths open indefinitely | Users continue bypassing PAM | Assign owner, scope, and expiration to each exception |

To practice, select an interactive server and a service with an automated account, then perform a paper design:

1. Build the target profile, owner, endpoint, scope, and dependencies.
2. Separately diagram the user session path and credential management path.
3. Define how target identity is verified before supplying credentials.
4. Select access policies and describe how least privilege, JIT, or JEA is enforced if applicable.
5. Write a test matrix covering valid cases, denied cases, privilege expiration, and credential errors.
6. Set stop conditions, rollback plans, and evidence to confirm recovery.
7. Define precisely when the target qualifies for handover and who accepts it.

The design meets requirements when every "ready" conclusion is tied to a verified capability. For a fully onboarded target, the operations team must know who can access it, where privileges are enforced, how credentials are managed, and what evidence proves the access path is operating properly.
