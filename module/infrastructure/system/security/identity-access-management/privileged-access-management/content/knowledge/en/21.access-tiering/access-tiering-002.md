# Tier 1 server identity in the access tiering model

## Lesson objectives

In an access tiering model, server administration identities must be constrained so that an incident on one machine or group of machines does not easily spread to the identity system, user devices, or the entire infrastructure.

In this lesson, a **Tier 1 server identity** is an identity used or administered within the application and service server tier, with permissions, sign-in paths, and lifecycles suited to that scope. The focus is on individual identities for server administration; the lesson also distinguishes them from machine and workload identities to avoid conflating different permission types.

After this lesson, you will be able to:

- Define Tier 1 scope within a tiering model selected by the organization.
- Separate server administration accounts from daily accounts and identity-system administration accounts.
- Distinguish human, server, service, and local accounts.
- Design resource restrictions, sign-in paths, and JIT/JEA authorization.
- Identify administrative dependencies that can push a system beyond Tier 1 scope.
- Verify effective permissions, credentials, sessions, and layered revocation.

Tier names and layering schemes are not a single universal standard for every organization. This lesson uses an illustrative three-tier model; it must be mapped to actual architecture and policy before deployment.

## 1. What does Tier 1 mean in this lesson?

A conceptual breakdown:

| Illustrative tier | Primary scope | Protection goal |
|---|---|---|
| Tier 0 | Systems or permissions capable of controlling the identity domain and core trust mechanisms | Prevent compromise of one component from leading to identity control or very broad infrastructure scope |
| Tier 1 | Application servers, databases, and services within classified scope | Restrict administration by service, environment, and asset set |
| Tier 2 | User devices and daily activities under this model | Reduce impact paths from high-exposure content environments to administrative infrastructure |

This is a reference model, not a rule that “every server is Tier 1”.

A machine running a tool that can replace trust keys, modify identity policies, or control virtual machines of Tier 0 systems may belong to a higher control scope, even though its operating system is also a server OS.

Conversely, a database containing highly sensitive business data does not automatically become Tier 0 by the definition of identity-control permissions. It still requires controls commensurate with sensitivity and impact, and may be divided into separate administrative zones.

Both **infrastructure control capability** and **business sensitivity** must be evaluated. A tier label does not replace the full risk model.

## 2. Which boundaries must a Tier 1 identity protect?

One goal of tiering is to limit bringing credentials or permissions of one trust scope into an environment that can be controlled by another scope.

For example:

- Do not use an identity-system administration identity to log in for routine application-machine maintenance.
- Do not use a server administration identity to read email or handle daily documents.
- Do not allow server administration accounts to administer user devices outside their duties.
- Do not let permissions on one service automatically spread across all servers in the same tier.

Tiers are not simply levels where “higher tiers can access everywhere”. Logging into a less trusted machine with a broadly privileged identity can expose or enable abuse of those permissions.

### Example of desired boundaries

```text
Daily identity
    -> email, communication, and routine work applications

Tier 1 server administration identity
    -> approved administrative path
    -> PAM and JIT permissions
    -> exact target Tier 1 server/service set

Core trust domain administration identity
    -> separate administrative path at corresponding protection level
    -> not used as an application-machine maintenance account
```

An administrative workstation can be engineered with an appropriate trust level to initiate Tier 1 work. One should not infer a source's tier solely from whether it is a desktop or laptop. Its function, controls, and management path are what matter.

## 3. Four types of identities to distinguish

### 3.1. Individual server administration identity

This is an account or principal representing a person performing Tier 1 duties. It requires:

- An identified individual owner.
- Provisioning source and lifecycle tied to personnel status.
- Asset and action scope.
- Authentication, device, and access-path conditions.
- Appropriate temporary authorization, approval, and evidence mechanisms.

One person may have separate identities for different duties. Using different names does not create a boundary on its own if credentials, permission groups, or recovery paths remain merged.

### 3.2. Server machine identity

A server may have a machine account, certificate, or device identity to join a domain, authenticate to services, and receive configuration.

That identity is not the identity of the administrator opening a session. You must distinguish:

- Which machine is connecting.
- Which person requests and controls the action.
- Which account executes operations on the target.

What permissions a machine account holds and where it can affect things must be evaluated separately. Do not assume all machine identities in Tier 1 share the same privilege level.

### 3.3. Service or workload identity

An application may use a service account, key, certificate, or workload identity to access databases and other systems.

Workload identities must be scoped to machine functions; personal administrative accounts should not be used as long-running execution identities.

Nor should a workload be given domain-wide administrative privileges merely because it needs to read a data source. If a workload's permissions can control core trust systems, the tiering boundary must be re-evaluated.

### 3.4. Local accounts and emergency accounts

Systems may require local accounts for administration or recovery. These accounts must be inventoried, credential-managed, and usage-restricted.

Using the same local administrator password across multiple machines increases the blast radius if the secret is exposed. Where platform-appropriate, separate per-credential management and verified rotation are required.

An emergency account is not an indefinite exception to every boundary. It requires usage conditions, an accountable owner, scope, and evidence.

## 4. Separating individual identities by duty

An illustrative naming scheme:

| Identity | Purpose |
|---|---|
| `trang.user` | Daily work |
| `trang.server` | Administering servers within Tier 1 scope |
| `trang.identity` | Core trust domain administration duties, if assigned to that person |

Names are only supporting cues. Effective permissions, sign-in conditions, and lifecycle determine the actual boundary.

### 4.1. Do not share credentials

If accounts share the same secret or have a weak recovery path allowing takeover of all of them, name separation delivers less value than intended.

Provisioning, authentication-method enrollment, recovery, locking, and review must be controlled. Every identity must have a clear purpose and accountable person.

### 4.2. Identity separation does not imply standing privilege

An account `trang.server` may exist for accountability, while server administration rights are only activated for a specific task.

For example, the account is eligible to request a maintenance profile; a JIT grant creates permissions on a specific machine only within the approved window.

Everyone with a `.server` suffix should not be made a standing administrator of the entire tier.

### 4.3. Traceability when shared technical accounts are required

A legacy system may force PAM to use a technical account at the target. In that case, the session must map from the individual identity to the executing account, and credentials must be held in an appropriate management mechanism.

If concurrent sessions on the same account prevent target logs from distinguishing who operated it, that limitation must be addressed through session design or workflow. Do not claim individual accountability based solely on a shared account name.

## 5. Classifying by actual control paths

Do not ask only which application the server serves. Ask who can control that machine and which other systems that machine can control.

### 5.1. Dependencies that can cross tiers

| Component or permission | Classification question |
|---|---|
| Virtualization platform | Can it alter disks, memory, or configurations of machines in a higher trust scope? |
| Backup and recovery system | Can it read sensitive data or restore control content onto higher-tier systems? |
| Configuration deployment tool | Can it push code or policies onto systems outside Tier 1? |
| Code repositories, artifacts, and pipelines | Can it alter code executed with privileges in another scope? |
| Certificate or key infrastructure | Can it issue or alter secrets that establish higher trust relationships? |
| Endpoint/PAW management tools | Can they control the source initiating administrative sessions? |
| PAM and vault | Which scopes can they grant access to, disclose secrets for, or open sessions to? |

If an application-machine administration identity can also administer a platform with Tier 0 control permissions, the intended boundary has already been crossed.

Remediation may include narrowing permissions, separating management platforms, or elevating component protection and classification. Do not merely rename the account label while leaving every control path intact.

### 5.2. Segmentation within Tier 1

Tier 1 can be very broad: payments, HR, reporting, and multiple environments. Two assets in the same tier do not mean every administrator of one asset may administer the other.

Scope should be segmented by service, business unit, environment, or operational responsibility. Sensitive scopes may require separate groups and access paths.

A test machine should likewise not become a place where production administrative credentials are introduced simply because both are labeled Tier 1.

### 5.3. Authentication dependencies do not equal administrative privileges

Application servers may need name resolution, time synchronization, or authentication with an identity service. One cannot conclude that every connection to identity infrastructure violates tiering.

It is necessary to distinguish:

- Consuming a service under required normal permissions.
- Having the ability to administer, modify, or seize control of that service.
- Introducing privileged credentials from a higher trust scope onto an application server.

Network and identity policies must be granular enough to permit valid dependencies without opening unintended administrative paths.

## 6. Restricting sign-in and usage paths for Tier 1 identities

### 6.1. Administrative source

Tier 1 identities should be used from an administrative source meeting conditions, such as a PAW or an architecture evaluated as equivalent for that duty.

Do not use this identity for email, general web browsing, or from a non-compliant source machine merely because the target connection passes through a jump host.

A managed intermediate machine does not automatically eliminate risk from a compromised input-controlling endpoint.

### 6.2. Targets and sign-in types

Permitted assets and usage types must be defined:

- Interactive administrative logon.
- Remote control sessions.
- API or network access for administration.
- Scheduled task execution.
- Service execution.

They have different permission mechanisms and behaviors. A restriction applied only to console logon may fail to block remote or API access paths.

Conversely, blocking a network authentication type without analysis can break application dependencies. Policies must be mapped to platform mechanisms and tested per type.

Individual administrative identities should not be used as accounts running services or long-lived tasks. Workload identities should likewise not hold broad interactive logon rights if the job does not require them.

### 6.3. Multi-layer enforcement

Controls may include:

- Identity policies defining permitted people and sources.
- Device conditions at the access point.
- PAM constraining resources, accounts, and profiles.
- Network segmentation limiting administrative paths.
- Logon and execution rights on target machines.
- Monitoring and detection of out-of-design paths.

An OU, group name, or tier label can aid governance but does not create a boundary by itself. Corresponding permissions and enforcement policies are required.

If a path still exists to use the same credentials for direct login bypassing PAM, that path must be evaluated and controlled.

### 6.4. Avoiding carrying credentials across scopes

Do not log onto a Tier 1 machine using a core trust domain administration identity to “do something quickly”, nor use a Tier 1 identity on a daily-use device.

Exposure of credentials, tickets, tokens, or session capabilities depends on protocols and configuration. Do not assume routing through PAM or using remote sign-in always removes every credential artifact from intermediate components.

You need to know which mechanism is used, where secrets appear, and which systems can control the session.

## 7. Granting Tier 1 access through PAM

### 7.1. Describing the task instead of granting the whole tier

An appropriate request might be:

> Trang needs to read logs and restart the payments service on asset-2041 during the maintenance window. No administration of directory services, user assets, or reporting servers is needed.

PAM must accurately evaluate principal, resource, action, time, and conditions, then map to sufficiently narrow target permissions.

### 7.2. Policy intent template

```yaml
tier1_access_intent:
  principal_reference: person-trang-server
  purpose: payments-service-maintenance
  source:
    workstation_profile: managed-tier1-admin-source
    authentication_profile: privileged-human-strong
  target_scope:
    tier: tier1
    resource_ids:
      - asset-2041
  allowed_profile: service-restart-limited
  activation:
    require_approval: true
    maximum_duration_minutes: 30
    require_current_identity_status: true
  credential_handling:
    disclose_to_operator: false
  excluded_administrative_scopes:
    - core-identity-control
    - user-endpoint-administration
    - unrelated-server-services
  session:
    controlled_path_required: true
    required_evidence: session-and-target-events
```

This is an intent model, not a configuration schema. Source labels and profiles must be translated into real conditions, permissions, and enforcement capabilities.

30 minutes is an illustrative value. There is no universal duration suitable for every task.

### 7.3. JIT and JEA complement tiering

Tiering defines administrative boundaries. JIT limits how long permissions exist. JEA limits which actions can be performed.

A Tier 1 account holding indefinite full administration over all servers still carries a large blast radius. A short grant that allows creating persistent permissions also requires evaluation.

For restricted profiles, actual tools and operations must be inspected. A list of command names is insufficient if that tool can spawn a shell, modify executables, or create another permission path.

### 7.4. PAM and management infrastructure must match the controlled tier

A broker, vault, or management system can affect multiple scopes. It must be protected according to its actual control capability, with designed separation of permissions, data, sessions, and administrative paths.

A “Tier 1 broker” label is insufficient if its administrators can retrieve Tier 0 credentials. When sharing a platform, boundaries and administrative rights across scopes must be evaluated rather than separated only by folder names.

## 8. Machine and workload identities within Tier 1 scope

### 8.1. Machine identity permissions

Verify which services a server may access, which secrets it can read, and where it has rights to modify objects or configurations.

A machine being a member of a domain does not mean the machine's administrator gains domain administration rights. However, rights on the machine may allow access to data and credentials of workloads running on it, so they must be counted in the blast radius.

### 8.2. Workload identities

Service accounts should be tied to a purpose and required assets, with an owner and lifecycle. Where suitable mechanisms exist, favor credential and permission issuance that reduces long-lived or unnecessary shared secrets.

Rotation impact must be assessed: which applications depend on it, how new credentials are received, and how operations are verified. Do not rotate secrets uncontrollably and disrupt services.

### 8.3. Do not use human MFA as an automation mechanism

Machine tasks should not retain `trang.server`'s session, share OTPs, or use recovery codes to run on a schedule.

If an administrator creates or modifies a privileged task, that action must be controlled. The task's execution identity must still be granted separate permissions by function and scope.

## 9. Lifecycle and revocation of Tier 1 identities

### 9.1. Provisioning and review

Server administration identities must be provisioned by duty, not solely by job title. Records should reflect the owner, service scope, approval source, and usage conditions.

When personnel change teams, evaluate eligibility, membership, active grants, and direct target permissions. Do not assume legacy administrative identities remain valid simply because the daily account is still active.

Reviews must inspect effective permissions, including inherited rights, overlapping groups, and rights through management tools. A list of account names is not enough to understand scope.

### 9.2. Credentials and secrets

Credentials need an owner, associated resources, usage mode, and post-checkout or incident handling plans.

For local or shared technical accounts, it is necessary to know whether credentials are used across multiple machines. Secret reuse can turn a local incident into lateral spread within Tier 1 or across tiers.

Do not store higher administrative credentials in scripts, configuration files, or helper tools on Tier 1 machines. If a workload genuinely needs a sensitive permission, that relationship must be designed and evaluated rather than hidden under a “service account” label.

### 9.3. Layered revocation

| Layer | What needs to be verified |
|---|---|
| Identity | Account is locked or restricted per policy |
| Eligibility and groups | Can no longer request or activate out-of-duty privileges |
| Grants | Existing grants are processed per revocation conditions |
| PAM sessions | No new sessions opened or resumed when unauthorized |
| Target | Temporary permissions and target sessions have no residual access outside policy |
| Credentials and tokens | Associated secrets or access evidence are handled appropriately |
| Tasks and new access paths | Mechanisms created while permissions were active are not overlooked |

Changing a password does not automatically guarantee all open sessions terminate. Disconnecting a session does not automatically undo changes or stop all background tasks.

When revoking a grant, distinguish permissions created by that grant from valid permissions originating from another source. Avoid late revocation jobs accidentally removing permissions belonging to a new grant.

### 9.4. When an identity is suspected compromised

Assess which assets the identity can control, related sessions and credentials, and paths to management tools or other scopes.

An incident on a Tier 1 machine does not by default mean Tier 0 was compromised. However, if higher credentials were ever used on that machine or a reverse control path exists, the investigation scope must cover that relationship.

Response should follow evidence and actual capabilities while revoking risky access under an accountable process.

## 10. Practical scenario: payment server maintenance

### 10.1. Context

Trang has a separate daily identity and server administration identity. Trang needs to perform service maintenance on `asset-2041`.

Desired design:

- The daily identity does not open production administration sessions.
- The Tier 1 identity is only used from an appropriate administrative source.
- Trang can request the maintenance profile for the exact asset.
- Granted permissions are time-limited, without disclosing credentials unnecessarily.
- There are no rights to administer identity infrastructure, user devices, or other service servers.
- Sessions and revocation produce evidence.

### 10.2. Requests and decisions

| Request | Desired behavior |
|---|---|
| Trang reads email using the daily account | Performed in the normal work environment |
| Trang uses the Tier 1 identity from a non-compliant daily machine | Administrative path is not opened per policy |
| Trang uses an approved source without approval | Required-approval permission is not activated |
| Trang opens a session for the right resource, profile, and window | Allowed with defined constraints |
| Trang switches target to an out-of-scope reporting machine | Denied |
| Trang requests core trust domain administration credentials | Not part of the Tier 1 identity's entitlements |
| Trang uses the Tier 1 identity to administer a user machine | Not part of the designed usage path |
| Task completes ahead of schedule | Revoked early per procedure and verified |

### 10.3. Variant: an identity-related bug needs fixing

During maintenance, Trang discovers a configuration issue related to the identity service.

It should not be resolved by logging in with a higher administrative account directly on the application machine. That portion of work must be handed off to the appropriate person and administrative path, identifying the resource and scope requiring changes.

If Trang is also assigned that higher role, the exact identity and administrative source for that role must still be used. One person holding multiple duties does not mean all credentials may be mixed in one session.

### 10.4. Variant: misclassified backup tool

A backup machine was marked Tier 1 because “it is a support server”. Investigation reveals its administrators can modify recovery copies used for the core identity system.

This control capability must be evaluated. Measures may include separating backup scopes, narrowing administrative permissions, or protecting the component at the corresponding level.

Keeping only the Tier 1 label and continuing to let the application-server team administer the whole thing leaves the paper boundary mismatched with actual capability.

### 10.5. Variant: session ends but permissions remain

The grant expires and the broker closes the session, yet temporary membership on the target has not been removed.

Incomplete revocation must be surfaced, assigned to an owner, and reconciled. Do not treat a closed session status as sole proof that the identity no longer holds permissions.

If a task was launched during the session, evaluate it separately. The task's existence is not automatically governed by the PAM window state.

## 11. Verifying the Tier 1 boundary

Execute in authorized environments, accounts, and assets. The goal is to confirm actual permissions and sign-in paths.

| Test | Expected result |
|---|---|
| Use daily identity to open Tier 1 administration | Receives no out-of-design permissions |
| Use Tier 1 identity from a non-compliant source | Blocked at the appropriate control point |
| Use Tier 1 identity to administer a Tier 0 target | Fails according to the defined boundary |
| Use Tier 1 identity to administer a user endpoint | Has no out-of-duty permissions |
| Use higher-privileged identity on an application machine | Sign-in policy and operational path prevent out-of-scope use |
| Access a Tier 1 machine of a different service | Not permitted simply for being in the same tier |
| Test interactive, remote, API, and task logons | Restrictions cover all relevant usage types |
| Call administrative path directly bypassing PAM | Does not create an out-of-design bypass |
| Activate without approval or with expired grant | Does not grant special privileges |
| Attempt actions beyond the restricted profile | Enforcement point blocks per designed capabilities |
| Workload tests out-of-function permissions | Has no default broad permissions |
| Revoke user while session is active | Session, grant, and target layers are handled with evidence |
| Inspect permissions on backup, virtualization, deployment | Detects cross-boundary control paths |
| Change membership or asset scope | Effective permissions and lifecycle update per policy |
| Use emergency path | Subject to conditions, accountability, time limit, and review |
| Inspect target state after revocation | No residual permissions or sessions overlooked |

Not all cross-tier communication needs to be blocked. Tests must distinguish legitimate service dependencies from administrative capability or out-of-scope credential placement.

If a restriction is only detected without being blocked, records must reflect that accurately. Do not describe an alert as an enforced technical boundary.

## 12. Evidence for operations and audit

An evidence chain should connect:

```text
Identity owner
    -> Tier 1 role and scope
    -> Administrative source and authentication evidence
    -> Request/approval
    -> Grant for resource and profile
    -> Individual session and executing account
    -> Activity at target
    -> Revocation and verification outcome
```

Useful data includes:

- Protected links between daily identity, administrative identity, and owner.
- Membership, entitlements, and asset-scope versions.
- Tier classification and control-capability rationale.
- Access source, logon type, and target asset.
- Approvals, grants, profiles, and timestamps.
- Credential references, not secret values.
- Blocked events, emergency paths, and configuration changes.
- Results of permission removal, session termination, or related rotation.

Sufficient history must be kept to explain past decisions. Current membership or tier labels do not by themselves prove the scope of an old grant.

Evidence may also contain infrastructure details and sensitive data. Appropriate read authorization, integrity protection, retention periods, and access trails are required.

## 13. Common mistakes

**Assuming all servers are Tier 1.** Higher identity or infrastructure control capabilities can change the classification.

**Assuming higher tiers can log in everywhere.** Introducing strong credentials onto less trusted machines can break boundaries.

**Separating account names while sharing secrets or permission groups.** Boundaries must reside in effective permissions and actual usage paths.

**Lumping all of Tier 1 into one admin set.** Scoping by service and duty is required.

**Using personal administrative accounts to run services.** Workloads need separate identities and lifecycles.

**Treating OUs or tier labels as blocking mechanisms.** Corresponding policies and enforcement points are required.

**Overlooking backup, virtualization, and deployment tools.** These components can create cross-tier control paths.

**Assuming PAM not displaying passwords is enough.** Session operators can still act within the session's permission scope.

**Closing a session and assuming revocation is finished.** Target permissions, tokens, and tasks may require additional handling.

## 14. Self-check

1. Why is a backup machine not automatically Tier 1 just because it is a server?
2. How does an individual administrative identity differ from a machine identity and a workload identity?
3. Why should an identity-system administration account not be used to fix application machines?
4. Should someone eligible to use a Tier 1 account be a standing admin of all servers?
5. Does sharing the same tier mean cross-administering every service?
6. Why is it necessary to test multiple logon types?
7. Does an application machine contacting an identity service automatically violate tiering?
8. Are an expired grant and a closed PAM session sufficient to confirm no permissions remain?

### Answer hints

1. One must examine which systems it can read, modify, or restore; control capabilities may exceed application server scope.
2. Individual identity assigns human accountability; machine identity authenticates a device; workload identity performs automated functions under separate permissions.
3. Application machines can become a point of exposure or abuse for broader-scoped credentials and sessions.
4. No. Access should be constrained by resource, duty, and time-limited grants where appropriate.
5. No. Tiering does not replace service segmentation and least privilege.
6. A restriction might block only console logon while leaving remote, API, or task paths open.
7. No. Legitimate dependency usage must be distinguished from administrative rights or out-of-scope credential placement.
8. Not sufficient. Remaining permissions, target sessions, credentials/tokens, and state must be verified per policy.

## Conclusion

Tier 1 server identities must be governed according to actual control capabilities: the right person, right administrative source, right server set, and right action types. Identity separation only holds value when permissions, credentials, and sign-in paths uphold that boundary together.

Combining tiering with least privilege, JIT/JEA, vaults, session control, and evidenced revocation helps contain blast radius when a machine or identity experiences an incident. Dependencies such as backup, virtualization, and PAM must also be evaluated so that tier boundaries reflect the real system.
