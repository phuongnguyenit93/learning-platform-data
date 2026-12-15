# Firewall administrator

A firewall administrator is an identity permitted to manage the configuration or operation of a firewall. This privilege may reside on a physical appliance, a virtual firewall, a centralized management system, or a network platform API.

In Privileged Access Management (PAM), this is a high-impact privilege because a single change can open paths to sensitive data, break network segmentation, block services, or disrupt the management path itself. A firewall administrator does not necessarily hold accounts on databases or application servers, yet can alter the conditions under which those systems are reachable.

This lesson focuses on administrative identities, privilege separation, time-bound access, session management, change approval, and evidence. Policies, device names, and addresses in examples are hypothetical for design or lab use; they are not direct configurations for any specific product.

## 1. Learning objectives

After this lesson, you will be able to:

- Define the scope of firewall administrative privileges on appliances and centralized systems.
- Distinguish viewing, authoring changes, validating, applying, and account administration privileges.
- Design task-based JIT and JEA rather than granting standing full-privilege accounts.
- Bind approvals to the exact change content and deployment scope.
- Protect management paths and maintain recovery options when a change causes connectivity loss.
- Distinguish terminating an administrative session, expiring a rule, and handling existing connections.
- Build evidence linking user, session, configuration, and actual network impact.

## 2. Why is firewall administrator a broad-impact privilege?

### 2.1. Impact on trust boundaries

A firewall typically participates in protecting boundaries between:

- Users and services.
- Application zones.
- Production and other environments.
- Internal systems and the Internet.
- Management networks and business networks.
- Branch offices, data centers, or cloud environments.
- Partners and the organization.

Permission to modify a firewall can alter these boundaries without touching the target systems.

For example, a rule allowing management service access from a user zone can turn a compromised server credential into real reachability. Therefore, privilege evaluation must consider both network paths and identities on target systems.

### 2.2. More than adding or deleting a rule

Depending on the product and assigned permissions, an administrator can change:

- Allow or deny policies.
- Policy order or placement.
- Address objects and service objects.
- NAT.
- Routes or interfaces.
- VPNs and peering relationships.
- Application identification profiles.
- Security inspection or logging.
- Administrative accounts and authentication mechanisms.
- Certificates or trust stores.
- HA synchronization.
- Log forwarding configuration.
- Backups, restores, or firmware.

A change to a shared object can affect many rules. A restore operation can reintroduce many configurations outside the approved change.

### 2.3. Impact on confidentiality, integrity, and availability

| Impact area | Example |
|---|---|
| Confidentiality | Opening paths to data, exporting sensitive configuration or packet captures |
| Integrity | Changing policies, NAT, routes, or authentication mechanisms |
| Availability | Blocking legitimate flows, breaking management connectivity, or impacting HA |
| Investigation capability | Disabling logs, altering destinations, or erasing configuration history |
| Persistent access | Creating admins, API tokens, or new access paths |

Evaluation must be based on actual capabilities, not merely role names such as operator, network-admin, or support.

## 3. Separating the management plane, policy, and data flows

### 3.1. Management plane

The management plane is where the appliance or management system is administered, such as:

- Web console.
- SSH or CLI.
- API.
- Out-of-band console.
- Centralized management system.
- Automation tools.

PAM must govern who can enter, with which credential, what they are allowed to do, and how sessions are recorded.

### 3.2. Configuration and the application process

One product may separate a candidate configuration from the active configuration; another applies changes through a different mechanism. Centralized management systems may also separate save, commit, and push-to-device steps.

Determine precisely:

~~~text
Where is the content edited?
        |
        v
Which version was approved?
        |
        v
Who is allowed to apply it?
        |
        v
Which devices received it?
        |
        v
Which policy is actually active?
~~~

Do not treat a "saved" state as always meaning traffic is flowing through the new policy.

### 3.3. Data flows

Data flows are connections between endpoints processed by the firewall. They are distinct from administrative sessions.

An admin ending their session does not automatically make a newly created rule disappear. Deleting a rule also must not be assumed to guarantee all existing connections are immediately severed.

The design must separately manage:

- Administrative sessions.
- Configuration lifecycles.
- Network connection state.

## 4. Inventorying administrative privileges

### 4.1. Inventorying devices and management domains

The inventory should include:

- Device ID or serial number where applicable.
- Location and owner.
- Environment.
- Software version.
- Centralized management system.
- Device group or tenant.
- Virtual system, VDOM, or administrative domain where applicable.
- HA members.
- Management paths.
- Audit destination.
- Recovery plan.

Display names can change or collide. Unique identification is required to avoid pushing policy to the wrong device.

### 4.2. Inventorying principals

Include:

- Individual admins.
- Groups from the identity system.
- Local accounts.
- Emergency accounts.
- API administrators.
- Automation service accounts.
- PAM connectors.
- Vendor or partner accounts.
- Centralized system administrative identities.

Do not overlook non-interactive accounts. An automation token can push changes across many devices.

### 4.3. Minimum privilege record

| Attribute | Information needed |
|---|---|
| Principal | Person, group, or workload |
| Owner | Who is accountable |
| Target | Device, domain, and environment |
| Method | Web, SSH, API, console, or manager |
| Privileges | View, edit, commit, push, identity admin |
| Scope | Device, tenant, object, or function |
| Purpose | Work to be fulfilled |
| Credential | Provisioning source, storage location, and rotation |
| Duration | Standing or grant-based |
| Evidence | Authentication, session, configuration, and outcome logs |
| Alternate paths | Other privileges that achieve the same capability |
| Exceptions | Owner, justification, and review date |

### 4.4. Indirect privileges

Also evaluate permissions to:

- Modify configuration deployment pipelines.
- Change templates or shared objects.
- Administer the AAA system.
- Change role mappings.
- Retrieve credentials from the vault.
- Reset accounts.
- Modify PAM connectors.
- Access configuration backups.
- Administer the platform hosting virtual firewalls.

Someone without direct permissions on a firewall can still control the people or systems that hold those permissions.

## 5. Separating administrative functions

### 5.1. Reference task matrix

| Business role | Required capabilities | Capabilities to separate if unnecessary |
|---|---|---|
| Reviewer | View scoped policies and evidence | Modify and apply |
| Change author | Create proposals within scope | Self-approve and publish outside scope |
| Approver | Assess content and impact | Arbitrarily alter approved payloads |
| Publisher / deployer | Apply only the authorized change | Edit arbitrary content or change identities |
| Account administrator | Manage admins and role mappings | Everyday policy operations if unnecessary |
| Audit administrator | Manage log sources and destinations | Hide their own activity |
| Automation | Defined operations on exact targets | Full system administration |

This is a design matrix; not every product provides every boundary at the same granularity.

If an important capability cannot be separated natively, clearly document the gap and verifiable compensating controls.

### 5.2. Role capabilities vary by product

For example, PAN-OS supports Admin Role Profiles and corresponding administrative privileges. Capabilities on each interface must be configured according to supported profiles and scope. [Palo Alto Networks Admin Role Profiles](https://docs.paloaltonetworks.com/ngfw/administration/firewall-administration/manage-firewall-administrators/configure-an-admin-role-profile).

FortiOS provides administrator profiles to restrict functional areas and CLI privileges; diagnostic command groups also need evaluation due to their special capabilities. [FortiOS 7.6.6 Administrator Profiles](https://docs.fortinet.com/document/fortigate/7.6.6/administration-guide/294491/administrator-profiles).

Do not copy the assumed meaning of a role across vendors or versions. Effective privileges must be tested on the target device.

### 5.3. Commit privilege is a separate capability

Someone permitted to edit a candidate configuration should not necessarily have permission to apply every change.

PAN-OS provides controls for commit, save, and validate; the Commit For Other Admins privilege affects committing or reverting changes created by other administrators. [Restrict Administrator Access to Commit and Validate Functions](https://docs.paloaltonetworks.com/ngfw/administration/firewall-administration/reference-web-interface-administrator-access/web-interface-access-privileges/restrict-administrator-access-to-commit-and-validate-functions).

Design implication: you must know whose changes and which configuration parts are included in a commit, not only who clicked commit.

### 5.4. View permissions can also be sensitive

Read-only access can expose:

- Network diagrams.
- Internal addresses.
- Access rules.
- VPN details.
- Certificate metadata.
- User logs.
- Diagnostic data.
- Configurations or backups containing secrets depending on product handling.

Check the actual returned data. Do not assume viewing the full configuration is appropriate for all support staff.

## 6. Protecting the management path

### 6.1. Use accountable identities

Prefer individual accounts or sessions clearly mapped to real people. For automation, use dedicated purpose-bound workload identities.

If a shared device account must be used through PAM:

- Authenticate the individual user at PAM.
- Record session and grant IDs.
- Control credential retrieval.
- Restrict direct paths.
- Correlate with device logs.
- Manage concurrent usage.
- Rotate according to appropriate procedure.

A log showing only `admin` cannot identify who acted if multiple people know the same credential.

### 6.2. Authentication, authorization, and logging are three functions

A successful login does not prove the user is permitted to modify the right object. Recording commands does not prove the command was authorized for the task.

Verify separately:

- Authentication mechanisms and step-up conditions.
- Mapping from identity to role.
- Operation authorization.
- Activity logging.
- Behavior when authentication or accounting services are unavailable.

If local fallback exists, know when it is used and what privilege level it grants. Do not leave broad local accounts standing permanently merely to avoid all identity system dependencies.

### 6.3. Restricting sources and endpoints

Management networks, gateways, or appropriate boundaries can be used to restrict access sources.

What must be proved:

- Only managed sources can reach protected endpoints.
- Connections use appropriate protocols and trust mechanisms.
- APIs do not become a bypass path.
- Endpoints of centralized systems and devices are all inventoried.
- IPv4, IPv6, or related VPN paths do not create silent exceptions.

An address whitelist does not replace identity authentication. Many people or workloads may egress behind the same NAT address.

### 6.4. Firewall admin privilege controls its own management path

This relationship easily creates self-lockout:

~~~text
Admin connects via a network path
                  |
                  v
Admin edits policy, route, VPN, or interface
                  |
                  v
Change affects the very path currently used for administration
~~~

Procedures must include a tested recovery method. Do not merely check "can I still use my existing tab" because an existing session may not reflect the ability to open a new connection.

## 7. JIT and JEA for firewall administrators

### 7.1. Task-based grants

A grant should specify:

- Requesting principal.
- Device and administrative domain.
- Environment.
- Operation set.
- Change or runbook.
- Approval conditions.
- Window during which sessions may open.
- Session duration limit.
- Mandatory recording or audit.
- Extension rules.
- Revocation conditions.

JIT limits duration of use. JEA limits capabilities to the task. A short super-admin session still carries a wide scope.

### 7.2. Illustrative grant

~~~yaml
grantId: FW-GRANT-2841
requester: operator-017
target:
  managerId: network-manager-prod
  deviceSet:
    - fw-billing-01
    - fw-billing-02
  administrativeDomain: billing-production
capabilities:
  - propose-policy-change
  - inspect-approved-change
changeReference: FW-CHG-2841
validity:
  startsAt: "2026-11-26T14:00:00+07:00"
  endsAt: "2026-11-26T14:30:00+07:00"
session:
  maximumDurationSeconds: 900
  recordingRequired: true
approvalState: approved
~~~

This is a PAM business model, not a specific device policy. Capabilities must map to real permissions.

If a product only supports broad roles, do not report that the grant is scoped to individual rules when technical controls cannot enforce it.

### 7.3. Avoid grants that exist only in the UI

If users are required to request approval in PAM but still retain equivalent direct credentials and permissions, the workflow does not control all access paths.

Testing should cover:

- No grant, accessing the endpoint directly.
- Grant for device A, selecting device B.
- Switching from web to API or CLI.
- Using old credentials.
- Using local accounts instead of centralized identity.

Every path permitted outside PAM must be explicitly defined rather than confused with unintended bypasses.

## 8. Firewall change requests must carry network semantics

### 8.1. Requests are more than "open port"

A request must describe:

- Source and owner.
- Destination and owner.
- Connection direction.
- Protocol and service.
- Business purpose.
- Environment.
- Required duration.
- Sensitive data or systems involved.
- How to test allow and deny cases.
- How to revoke.
- Impact on existing rules or objects.

Do not use any-any as a default solution for missing details.

### 8.2. Example flow to open

~~~yaml
changeId: FW-CHG-2841
businessPurpose: Check Billing connectivity to reporting service
source:
  address: 10.20.30.10
  owner: billing-application-team
destination:
  address: 10.40.50.20
  owner: reporting-team
transport:
  protocol: tcp
  destinationPort: 8443
environment: lab
requestedWindow:
  startsAt: "2026-11-26T14:00:00+07:00"
  endsAt: "2026-11-26T14:30:00+07:00"
requirements:
  auditChange: true
  verifyAllowedFlow: true
  verifyDeniedBoundaries: true
  verifyCleanup: true
~~~

This is an abstract lab request, not rule installation commands. The firewall still requires zones, objects, NAT, routes, or other attributes appropriate to the product and topology.

### 8.3. Shared object analysis

If a source object is a group used by multiple policies, adding an address to that group can widen more paths than the single rule the requester is looking at.

The assessment should state:

- Which object changes.
- Where it is referenced.
- Affected policies and devices.
- Whether unintended changes occur.
- How to verify after deployment.

Do not approve only a screenshot of one rule if the payload also modifies shared objects.

### 8.4. Rule order, NAT, and routing

Policy evaluation and processing order can differ across platforms. Align with the exact device model.

A rule that looks correct can still:

- Not be hit due to another policy.
- Fail to match because zones or addresses are evaluated at a different stage.
- Lack an appropriate route.
- Apply on only one cluster member.
- Use a different object than the display name the reader expects.

Therefore, syntax checking and text comparison are only part of acceptance.

## 9. Binding approvals to real content

### 9.1. Proposals and applied payloads must be linkable

Approval should be tied to:

- Target.
- Baseline version.
- Normalized change content.
- Dependent objects.
- Commit or push scope.
- Deploying person or workload.
- Window and conditions.
- Verification criteria.
- Rollback plan.

If the payload changes after approval, re-evaluate per policy. An open ticket does not authorize arbitrary subsequent changes.

### 9.2. Concurrency control

Multiple people may edit configuration simultaneously. Know:

- Who holds the candidate configuration or workspace.
- Whether the baseline changed since approval.
- Whether commit bundles someone else's changes.
- Whether a single push affects multiple devices.
- Whether deployment permission is properly scoped.

Do not delete another person's uncommitted changes merely to clean up your deployment. Resolve conflicts per product mechanisms and defined ownership.

### 9.3. Approval does not replace native permissions

PAM may know the user was approved to change one rule, while the device still grants permission to edit the entire policy. In that case, the gap between business scope and technical scope must be documented.

The gap can be narrowed through finer roles, payload-validating automation, gateways, or tested procedures. Do not claim a stronger boundary than actually exists.

## 10. Applying and verifying changes

### 10.1. Reference sequence

~~~text
Read current state
        |
        v
Reconcile baseline and approval
        |
        v
Validate or run equivalent checks
        |
        v
Apply within exact scope
        |
        v
Verify target devices and active version
        |
        v
Test allowed flows and denied boundaries
        |
        v
Store evidence and monitor post-change
~~~

There is no universal commit state name across all vendors. Product states must be translated into accurate business meaning.

### 10.2. Job success status is not sufficient evidence

A centralized system may report job acceptance or completion before every device reaches the expected state.

Verify:

- List of devices that actually received the change.
- Active version or objects.
- Per-member results according to architecture.
- Unsynchronized or excluded devices.
- Overridden or unapplied configuration sections.
- Related alerts.

Do not mark overall status as success when only part of the scope succeeded.

### 10.3. Connectivity tests must prove the right cause

An allow test must prove requests travel from the right source to the right destination under expected conditions.

A deny test must confirm failure is caused by the boundary under test, not merely because:

- The service is not running.
- DNS is wrong.
- Routing is broken.
- Wrong port.
- Missing application certificate.
- Network outage elsewhere.

Policy hits, traffic logs, connection state, and application evidence can be correlated as available. Do not treat successful ping as proof that a specific TCP service is properly permitted.

### 10.4. Testing what must not be permitted

Beyond the flow to open, test within lab or authorized scope:

- Other sources.
- Other destinations.
- Other ports.
- Unapproved directions.
- Access to management endpoints.
- Paths across other domains or devices.

One successful test does not prove a rule has not opened broader access than required.

## 11. Anti-lockout and rollback

### 11.1. Recovery plans must exist before the change

Identify:

- Console or out-of-band management path.
- Emergency identity.
- People able to operate it.
- Physical or remote access scope.
- Recovery configuration copy.
- Activation conditions.
- Credential protection.
- Evidence recording method.

A path labeled out-of-band that still depends on the very VPN or policy being modified may not be as independent as assumed.

### 11.2. Confirmed commit is used only when supported by the product

Junos provides `commit confirmed` to apply candidate configuration requiring confirmation; if not confirmed within the timeout, the system rolls back to the previous configuration according to its mechanism. This is an example of reducing the risk of management lockout, not a default capability on every firewall. [Junos Commit and Automatic Rollback](https://www.juniper.net/documentation/us/en/software/junos/cli/topics/topic-map/junos-configuration-commit.html).

When using similar mechanisms, test on the exact version and verify both rollback state and connectivity. Do not auto-confirm simply because an intermediate job returned success.

### 11.3. Rollback is also an impactful change

An older configuration may:

- Lack a recent security fix.
- Contain removed accounts.
- Use obsolete objects or endpoints.
- Overwrite valid changes made by others.
- Be incompatible with the current software version.

Choose an appropriate recovery scope. Restoring the entire configuration should not be the default undo button for a small mistake.

### 11.4. Protecting configuration backups

Backups can contain topology, accounts, certificates, or secrets depending on how the product stores them.

Govern:

- Who can create and download them.
- Encryption and read permissions.
- Storage location.
- Retention period.
- Recoverability.
- Handling after credential exposure.
- Restore permissions.

Someone who only needs to view a rule should not automatically have permission to download full backups.

## 12. HA and centralized management

### 12.1. Blast radius of a manager

A centralized management credential can be stronger than a single-device credential because it manages:

- Multiple firewalls.
- Shared objects.
- Templates.
- Device groups.
- Common policies.
- Push flows.
- Administrative accounts or mappings.

Restrict connectors and automation by administrative domain or device group when the platform supports it.

### 12.2. Do not treat HA as a simple mirror

Depending on architecture, members have distinct roles, node-specific configurations, and synchronization states.

Procedures must know:

- Which members receive changes.
- Which components synchronize.
- Whether per-node configuration exists.
- State before and after the change.
- Behavior if failover occurs mid-application.
- Whether changes remain accurate after failover.

Do not require every configuration byte to match if the product maintains per-node settings; compare the relevant target sections.

### 12.3. Partial deployment

If one of two devices fails to reach the new version:

- Record the status of each device clearly.
- Assess which flows are subject to which policy.
- Prevent reporting overall completion.
- Decide on retry, rollback, or exception per runbook.
- Preserve evidence for the applied portion.

Do not blindly repeat pushes before understanding what state the change is in.

## 13. Admin sessions, temporary rules, and existing connections

### 13.1. Three separate lifecycles

| Object | Example termination | What is not automatically guaranteed |
|---|---|---|
| Admin session | Grant expiration or gateway disconnect | Newly created rules are deleted |
| Temporary rule or policy | Schedule expiration or revocation | All existing flows are terminated |
| Data connection | Timeout or platform handling | Permission to create new rules is lost |

A request to "open for 30 minutes" must specify which objects are bounded.

### 13.2. Stateful behavior must be verified

For example, with Amazon EC2 security groups, modifying a rule does not immediately drop already tracked connections; behavior also differs between tracked and untracked flows. This is a concrete example of why one cannot assume "deleting a rule stops all flows" in a stateful mechanism. [Security Group Connection Tracking](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-connection-tracking.html).

Security groups are not identical to every firewall product. For managed appliances, consult documentation and test corresponding behavior.

If flows must be terminated, select product-appropriate, properly scoped measures with impact assessment. Do not clear the entire session table as a default cleanup action for one connection.

### 13.3. Temporary rule cleanup

Verify:

- Correct rule or object.
- Correct device and domain.
- No remaining references keeping the path open.
- No other rule granting equivalent access.
- Active policy updated.
- Old flows handled per requirement.
- Completion evidence present.

Do not merely delete a line in the manager and close the ticket.

### 13.4. Revoking administrative privileges

Following a revocation decision:

- Stop issuing or refreshing credentials per policy.
- Block new logins.
- Handle active sessions per capability.
- Revoke API tokens or related permissions.
- Clean up temporary privileges.
- Check permissions from other groups or local accounts.
- Reconcile changes made.

Changing a password should not be treated as proof that all web sessions, tokens, or jobs have stopped. Check each type.

## 14. Vault, API tokens, and automation

### 14.1. Human and machine credentials

Separate:

- Individual accounts.
- Broker accounts.
- Pipeline tokens.
- Backup accounts.
- Monitoring accounts.
- Emergency credentials.

Do not reuse one super-admin token for every function when narrower privileges are possible.

### 14.2. Role of the vault

A vault helps manage secrets, retrieval permissions, and rotation per product capabilities. It does not by itself narrow the profile privileges on the firewall.

Determine:

- To whom tokens or passwords are exposed.
- Where they can be reused.
- How long caches last.
- Whether connectors can select arbitrary devices.
- Whether rotation impacts manager, HA, or automation.
- Whether old credentials can still open new connections.
- How existing sessions are handled.

### 14.3. Automation must apply the right change

A pipeline holding strong credentials must verify:

- Code source.
- Approved payload.
- Permitted targets.
- Baseline version.
- Commit or push scope.
- Permission to modify scripts.
- Post-approval artifacts.
- Run ID and evidence.

If a requester can modify validation scripts or swap payloads after approval, initial controls may no longer hold.

### 14.4. Do not broaden permissions to fix automation errors

When a connector lacks permission, identify which operation was denied and why. Do not convert the entire account to super-admin just to keep jobs running.

Update the permission matrix and re-test against the actual change scope.

## 15. Monitoring and evidence

### 15.1. Sources to combine

| Source | Can help show |
|---|---|
| Identity system | Who authenticated and under what conditions |
| PAM | Who requested access, grants, and sessions |
| CLI or web recording | Observable interactive context |
| API audit | Automation requests and results by source |
| Configuration log | Who modified what and which changes |
| Commit or deployment log | Which revision was pushed where |
| Traffic log | Which flows were permitted or blocked per configuration |
| HA and system logs | Synchronization, failover, and operational health |

Do not use traffic logs instead of administrative logs. A permitted connection does not by itself tell you who created the rule allowing it.

### 15.2. Illustrative normalized record

~~~json
{
  "event": "firewall_change_verified",
  "grantId": "FW-GRANT-2841",
  "changeId": "FW-CHG-2841",
  "requester": "operator-017",
  "appliedBy": "network-deploy-pipeline",
  "managerId": "network-manager-prod",
  "targetDevices": ["fw-billing-01", "fw-billing-02"],
  "administrativeDomain": "billing-production",
  "approvedRevision": "proposal-019",
  "deploymentReference": "deploy-044",
  "deviceVerification": "all-targets-verified",
  "allowedFlowTest": "pass",
  "deniedBoundaryTests": "pass",
  "cleanupRequired": true,
  "correlationId": "fw-operation-019"
}
~~~

This is a proposed business schema, not a universal native log. Only report `verified` or `pass` states when supported by real checks.

### 15.3. Contents to retain

- Real principal and direct account.
- Session, grant, and change IDs.
- Device, domain, and version.
- Baseline and approved change content.
- Appropriate diff with sensitive data handled.
- Commit scope.
- Per-device results.
- Traffic tests.
- Rollbacks or exceptions.
- Timestamps, timezone, and source.
- Revocation and cleanup results.

Hashes or revisions help verify change content, but do not by themselves prove an accountable person approved it or that it applied successfully.

### 15.4. Protecting evidence and detecting log loss

Monitor:

- Whether sources are still sending.
- Whether destinations are still receiving.
- Latency.
- Parse errors.
- Time gaps with missing data.
- Filter changes.
- Time or log destination changes.
- Read and delete permissions.
- Ability to retrieve historical copies.

If a firewall or manager can modify local logs, an appropriate evidence storage boundary outside those operational permissions is required.

## 16. Hands-on scenario: temporarily opening an application flow

### 16.1. Context

Billing needs connectivity from source `10.20.30.10` to lab service `10.40.50.20` over TCP `8443` during a test window.

Current state:

- Operations team uses a shared admin account.
- Rule creators also self-commit.
- A shared address group is used across multiple policies.
- The ticket only says "open test port."
- There is no cleanup verification.
- One manager manages two firewalls.

### 16.2. Design deliverables

1. Inventory of principals, devices, and management paths.
2. Permission matrix for author, approver, and deployer.
3. Flow request with owner, direction, and duration.
4. Shared object analysis.
5. Approval binding to payload and target.
6. Management path check and recovery plan.
7. Deployment plan across two devices.
8. Allow tests and denied boundary tests.
9. Policy handling admin sessions, temporary rules, and existing flows.
10. Evidence and change closure workflow.

### 16.3. Mandatory questions

- Which source proves the real person behind the admin account?
- If the author widens the source to a broader subnet after approval, who blocks it?
- If a commit bundles someone else's changes, how is it detected?
- If only one firewall receives the configuration, what is the job status?
- If an old admin tab remains open, does that prove new logins still work?
- If the rule expires while old flows still run, how does policy require handling them?
- If a shared object opens additional unintended flows, who is accountable for reviewing it?
- If the manager loses connectivity, is the recovery method truly independent?

There is no single architecture. A passing design pairs every guarantee with an enforcement point and appropriate test evidence.

## 17. Acceptance test matrix

| Scenario | Expected result |
|---|---|
| Valid principal and grant for exact target | Receives permissions per designed scope |
| No grant, accessing mandatory management path | Denied |
| Switching to API or CLI | Does not bypass privileges merely by switching interfaces |
| Grant for domain A, accessing domain B | Restricted per effective permissions |
| Author-only role attempts commit | Blocked if this boundary is supported and required |
| Payload changed after approval | Not applied using old approval |
| Shared object affects multiple rules | Scope detected and evaluated |
| Candidate contains someone else's changes | Not mistakenly applied out of scope |
| One device did not receive change | Overall status not reported complete |
| Flow with right source, destination, and service | Works with appropriate evidence |
| Out-of-scope source or port | Blocked by the expected boundary |
| Change causes management path loss in lab | Recovers via tested mechanism |
| Grant expires | New issuance blocked and sessions handled per policy |
| Temporary rule expires | Active policy and old-flow behavior verified |
| API token revoked | Cannot continue use per confirmed mechanism |
| Recorder or log destination fails | Behavior and alerts match policy |
| Failover in lab | Configuration and permissions evaluated post-failover |
| Break-glass activated | Evidence and post-review present |
| Configuration restore | Restored accounts, policies, and audit reviewed |

Every test requires an authorized environment, inputs, expected results, and PASS criteria. Do not use real data or disrupt production merely to demonstrate permissions.

## 18. Misconceptions to avoid

| Misconception | Accurate understanding |
|---|---|
| Firewall admin is just opening ports | Can impact routes, NAT, VPN, identities, and audit |
| MFA means all actions are controlled | Must check privileges and bypass paths |
| Read-only accounts are always non-sensitive | Configurations and logs can hold critical information |
| Someone editing candidate naturally has commit rights | This is a capability to manage separately per platform |
| Job success means all devices applied it | Must verify each target and active configuration |
| One allowed flow passing proves the rule is narrow | Must also test out-of-scope cases |
| PAM session ending expires temporary rules | Sessions and configurations have separate lifecycles |
| Deleting a rule immediately drops all flows | Must verify state and platform behavior |
| Backups are just convenience files | They can contain sensitive configurations and secrets |
| Password change kills all tokens and sessions | Must manage each credential and connection type |
| Rollback is always safe | Can reintroduce old privileges or policies |
| A manager account equals one device | A manager can impact a much broader system |

## 19. Control maintenance metrics

Useful metrics:

- Number of standing full-privilege admins or tokens.
- Percentage of accounts with an owner and purpose.
- Percentage of management paths within monitored scope.
- Percentage of sessions linked to a person or workload and grant.
- Percentage of changes linking approval to effective payload.
- Number of unresolved partial deployments.
- Number of temporary rules not cleaned up on time.
- Number of unreviewed shared object exceptions.
- Time to block new logins after a revocation decision.
- Management path recovery test results.
- Completion rate of break-glass post-reviews.
- Number of audit gaps without an assigned owner.

Do not use rule count or login count as the sole measure. A single full-privilege token on a manager can create massive blast radius even with few accounts.

## 20. Self-check questions

**Why is firewall administrator considered a high privilege even without application accounts?**

Because that identity can alter network boundaries and reachability conditions for applications, data, or management systems.

**With ticket approval, can any payload be applied?**

No. Approval must bind to exact target, content, revision, and conditions.

**Why must shared objects be evaluated?**

A small edit can affect many policies or devices referencing that object.

**Can the manager's commit status serve as the sole evidence?**

Not sufficient. Per-device results and appropriate traffic behavior must be verified.

**Does an expired admin session invalidate newly created rules?**

Not automatically. Rule lifecycles must be managed separately.

**Does a deleted rule prove all old connections have stopped?**

No. Platform state and behavior must be evaluated, then handled within scope if required.

**Why must out-of-band paths be tested?**

Because a path named out-of-band can still depend on components being modified or unusable credentials.

**Does a vault automatically narrow firewall profile permissions?**

No. A vault manages credentials; permissions and operation scope must be enforced at the corresponding layers.

Firewall administrator must be governed by its actual ability to impact network boundaries. Individual identities, task-based privileges, content-bound approvals, per-target verification, and separate lifecycle management of sessions, policies, and flows allow PAM to keep this privilege explainable and verifiable.
