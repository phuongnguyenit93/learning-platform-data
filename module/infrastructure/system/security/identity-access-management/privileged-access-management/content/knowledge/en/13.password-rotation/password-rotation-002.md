# Rotation on Suspected Compromise

## Lesson Objectives

In the **Password rotation** chapter, rotation on suspected compromise is the controlled changing of a password to terminate the usability of a secret that is no longer trusted, while also addressing related access paths and dependencies.

In **Privileged Access Management (PAM)**, the target may be an administrative account, service account, or an account with privileges on sensitive infrastructure. Rotation must connect with permission inventory, least privilege, JIT/JEA, vaulting, session monitoring, and evidence for incident response.

**A successful password change alone does not prove the incident is under control.** The old credential may still be accepted in part of the system, already-open sessions may continue running, and a principal that used privileges may have created additional access paths.

After this lesson, you will be able to:

- Distinguish emergency rotation from scheduled rotation.
- Scope the account, exposure source, and capabilities that remain active.
- Choose a trustworthy execution path to avoid immediately exposing the new password.
- Coordinate changes across the vault, target system, and dependent parties.
- Handle indeterminate outcomes without retrying blindly.
- Verify invalidation of the old credential, handle sessions, and preserve evidence.
- Maintain service availability through appropriate means rather than restoring the suspected-compromised secret.

## 1. When Must a Credential Be Considered Untrusted?

Indicators that may trigger an emergency assessment include:

- The password appears in logs, source code, configuration files, or unauthorized exports.
- Secret retrieval occurs from an anomalous identity, source, or scope.
- An administrator's device or workload runtime environment is suspected of compromise.
- Logins or actions occur at the target that do not match known work.
- An unauthorized person may still hold a copy of a shared password.
- The vault, broker, connector, or secret distribution mechanism shows signs of compromise.
- There is evidence of credential sharing outside approved workflows.

An anomalous signal does not by itself prove account takeover. However, it is not necessary to wait for proof of successful abuse before acting on a secret that has appeared in an unauthorized location.

### Distinguishing Conclusions

| Conclusion | Meaning |
| --- | --- |
| Anomalous indicator | Requires correlation with context and risk level |
| Likely exposed | Insufficient basis to trust that the secret remains solely within authorized scope |
| Confirmed exposed | Evidence exists that the secret or a copy moved outside acceptable scope |
| Unauthorized use occurred | Evidence exists of unauthorized actions |
| Credential handled | Evidence exists of change and invalidation within defined scope |
| Incident closed | Broader decision encompassing impacts and remaining tasks |

Avoid using a single "password changed" status to replace all of the conclusions above.

## 2. How Does Emergency Rotation Differ from Scheduled Rotation?

| Aspect | Scheduled | On Suspected Compromise |
| --- | --- | --- |
| Primary goal | Maintain lifecycle per policy | Cut off ability to use an untrusted secret |
| Urgency | Per plan and operational conditions | Per potential impact and signs of active abuse |
| Distribution path | Pre-designed flow | Must evaluate whether that path is still trustworthy |
| Dependencies | Prepared per schedule | Requires rapid coordination, possibly accepting authorized disruption |
| Old credential | Handled per transition plan | Must not be left usable long-term by default for convenience |
| Derived sessions and privileges | Per lifecycle objectives | Must be evaluated as part of containment |
| Recovery | Per prepared plan | Must avoid resurrecting the suspected-compromised secret |

Urgency does not mean rotating every password findable without understanding scope. Nor does it mean delaying all action until an inventory is perfect.

Two efforts must be coordinated: limiting current impact and refining the remediation scope. Prioritization decisions belong to authorized personnel under the incident response process.

## 3. Defining Concrete Containment Objectives

Before making changes, state verifiable objectives.

For example:

> The old password version of service account A can no longer authenticate at target systems within scope; legitimate applications switch to the new credential via a trusted distribution path; derived sessions and access paths are handled per response decision.

This objective has multiple parts, not just a single password-change command.

### Actions That May Need Coordination

- Restrict further credential issuance from the vault.
- Revoke privileges of identities suspected of compromise.
- Restrict network paths or session paths within appropriate scope.
- Stop an untrusted workload, job, or execution environment.
- Change or reset the password at the authoritative source.
- Migrate legitimate consumers to the new secret.
- Address derived tokens, sessions, keys, or principals.
- Preserve and correlate evidence.

Each action has a different scope and impact. Blocking new secret retrieval does not revoke copies already taken; changing a password does not automatically terminate all sessions.

## 4. Assigning Responsibilities Before and During Changes

| Role | Typical Responsibility |
| --- | --- |
| Incident coordinator | Sets priorities, decision scope, and coordination |
| Credential or account owner | Explains purpose, account details, and usage relationships |
| Resource owner | Confirms impact and authority over resources |
| PAM/IAM team | Manages vault, issuance permissions, connectors, and assigned operations |
| Application or consumer owner | Switches credentials, tests functionality, and handles caches |
| Platform or target system team | Supports resets, sessions, clusters, and recovery |
| Security team | Analyzes evidence, monitors, and evaluates alternative access paths |

One person may hold multiple roles, but it must be clear who decides when security and availability conflict.

If a business owner cannot yet be located, assign a temporary coordination point of contact. Do not let an ownership gap indefinitely delay authorized containment.

Emergency privileges require scope, duration, and evidence. Do not turn the account performing rotation into a permanent system-wide administrator.

## 5. Scoping the Right Credential and Target Systems

An account name alone does not sufficiently define scope.

Record:

- Principal and native ID when available.
- Authoritative authentication source.
- Related system, tenant, domain, instance, or cluster.
- Environment and endpoints.
- Vault record and known credential version.
- Time window during which out-of-scope distribution may have occurred.
- People, workloads, brokers, or tools that could have received it.
- Consumers and areas not yet fully inventoried.
- Principal privileges and ability to create alternative access paths.

Do not copy the password value into records to identify the object. Use protected references and version information.

### Reused Passwords and Multiple Managed Records

If there are signs the same secret was used across multiple accounts or environments, expand assessment based on evidence and risk level.

Do not assume changing one vault record covers every target. Likewise, do not assume two records with different names represent two independent credentials.

Reconcile actual relationships to avoid having multiple rotation engines simultaneously modify the same principal.

### External Authentication Sources

If the password is managed by a directory system or another identity source, the change must go to the authoritative source. A local operation on a target application may not affect the authentication mechanism actually in use.

Do not apply one generic reset command to every account type.

## 6. Preserving Evidence Without Prolonging Exposure

Data to preserve may include:

- Time and location of discovery.
- Credential, principal, and resource identifiers.
- Retrievals, policy changes, and access decisions.
- Source, sessions, and actions at the target.
- Identity performing containment or rotation.
- Outcomes, errors, and indeterminate points.

Evidence requires restricted access because it may describe privileged infrastructure.

### Do Not Spread Secrets During Handling

Do not paste passwords into tickets, chats, screenshots, or reports. If logs contain secrets, restrict access and preserve related data per procedure while preventing further dissemination.

Do not arbitrarily delete all logs to "erase the password," as that may destroy forensic evidence. Handling artifacts containing secrets must distinguish investigative data from copies that continue creating risk.

If handling sensitive material during investigation is unavoidable, use protected mechanisms with proper authorization; ordinary reports should contain references only.

### Act in Parallel When Needed

Evidence collection should not become a reason to wait indefinitely while abuse potential persists. Coordinate preservation and containment actions commensurate with urgency.

Document data limitations when full discovery cannot be completed before making changes.

## 7. The Rotation Path Must Still Be Trustworthy

If the new password traverses the very environment under compromise, it may be exposed immediately after creation.

Assess:

- Machine or identity of the operator.
- Broker, connector, and rotation process.
- Vault, policies, and entities with read access.
- Pipeline or tool receiving and distributing secrets.
- Consumer runtime environment.
- Target performing authentication.
- Whether logging mechanisms expose responses.

### Example of Re-Exposure

A database password leaked via pipeline logs. Simply changing the password and re-running the pipeline with the same configuration that prints secret variables may repeat the incident.

If the runner is suspected of compromise, deleting a log line does not make the runner trustworthy again. Evaluate or replace the execution environment per procedure before introducing a new credential there.

### Ordering by Trust Dependencies

When a powerful identity can read or reset many credentials, examine that control path before considering target rotations durable.

It may be necessary to protect or recover the identity source, vault permissions, connector, or administrative environment before distributing new secrets.

There is no rigid order applicable to every incident. Plans must be based on privilege relationships, active abuse state, and service continuity requirements. Temporary restrictive measures can run in parallel.

## 8. Preparing the New Password and Transition Plan

The new password must be generated using a cryptographically suitable random mechanism, meet target system constraints, and not be reused across independent accounts.

Do not generate a password by appending a character to the old value or using a predictable string derived from the incident name.

Check connector and target capabilities:

- Length, character sets, and acceptance rules.
- Whether current password is needed to change or if a reset mechanism exists.
- Constraints preventing consecutive changes.
- Whether multiple credentials can be valid simultaneously.
- Whether clustering sync applies and by what mechanism.
- Whether status can be verified without locking out the account.

Do not disable system-wide policies to bypass a compatibility error. If a reset path or exception is needed, use an authorized mechanism and record its scope.

### Single Active Credential

If the target accepts only one password, changing it may cause new connections from consumers using the old value to fail. Coordinate updates or accept a disruption window per appropriate decision.

Do not promise zero disruption when system capabilities do not support it.

### Two-Credential Phase

If the platform supports multiple credentials, consumers can be migrated before revoking the old one. However, on suspected compromise, every coexistence interval retains an exposure path.

Limit the transition period per response decision and verify final revocation. Do not keep the old value indefinitely as a "fallback."

## 9. Executing Rotation as a State Sequence

~~~mermaid
flowchart TD
    Suspect[Suspected exposure detected] --> Scope[Scope and containment decision]
    Scope --> Trust[Prepare trusted execution path]
    Trust --> Prepare[Prepare protected new version]
    Prepare --> Apply[Apply at authoritative source]
    Apply --> Unknown[Indeterminate outcome]
    Unknown --> Reconcile[Controlled reconciliation]
    Reconcile --> Verify[Verify at target]
    Apply --> Verify
    Verify --> Consumers[Migrate and test consumers]
    Consumers --> Revoke[Handle old credential and related sessions]
    Revoke --> Observe[Monitor and record evidence]
~~~

The diagram is a responsibility model, not a literal command order usable verbatim on every platform. Some steps must run in parallel or in a different order due to target mechanisms.

### Protecting In-Flight State

During the change, storing a candidate version or operation state may be necessary for error recovery. Such data must be protected as a secret, with clear access controls and lifecycle.

Do not log candidate passwords just to avoid "losing track" on timeout.

### Do Not Declare Success Prematurely

Distinguish:

1. New password generated.
2. Change request sent.
3. Target accepted.
4. Vault or management system recorded correct state.
5. New connection authenticated.
6. Consumers operational.
7. Old credential and sessions handled within scope.

Each state requires corresponding evidence. Success at an earlier step does not substitute for outcomes of later steps.

### Coordinating by Principal

Avoid having two orchestrators or two people simultaneously change the same password. Locks, versioning, or equivalent coordination must fit the platform.

When resuming an interrupted job, know its prior state rather than blindly starting a fresh rotation.

## 10. Verification at Target and Dependent Parties

### 10.1. New Connection with the New Credential

Test from the right usage path and right principal. An existing active session does not prove the new password is in use.

For applications with connection pools, have a way to verify new connections without shutting down all sessions outside the plan.

For brokers, maintain linkage across requester, target account, and session. For connectors, ensure verification results belong to the right account and endpoint.

### 10.2. Valid Operations

Being able to log in does not prove the consumer can complete its tasks.

Select an approved representative operation, such as an application function or narrow administrative check. If the task requires writing data, a simple read may be insufficient.

Testing must match acceptable impact; do not use destructive operations in production as evidence.

### 10.3. Old Credential No Longer Effective

Verify via status mechanisms or controlled authentication checks supported by the platform.

If attempting authentication with the old version, protect that material, limit attempts, and consider lockout risk. Do not take a secret from an untrusted leak and spray it across numerous targets.

Distinguish rejection due to invalid credential from network errors, wrong endpoints, or unavailable services.

### 10.4. Clusters and Authentication Scope

Success at one endpoint does not prove all authentication sources in scope are consistent. Account for relevant nodes, regions, or caching mechanisms per actual design.

If the system has propagation delay, document what is verified, what is pending, and acceptance limits per decision. Do not invent an arbitrary wait time and treat its expiration as guaranteed safety.

## 11. Sessions, Tokens, and Derived Access Paths

Changing a password primarily affects one authentication mechanism. It does not automatically address every capability created beforehand.

Objects to examine depending on the platform include:

- Active administrative sessions or database connections.
- Tokens or login sessions with independent lifecycles.
- Added keys, certificates, or authentication methods.
- Newly created principals or accounts.
- Added role assignments and bindings.
- Modified workload, job, or pipeline configurations.
- Permissions managing audit, backups, or recovery mechanisms.

Do not claim "the password was changed so all access is gone."

### Handling Impactful Sessions

Terminating sessions may interrupt legitimate tasks. Coordinators must weigh risk against service continuity within delegated authority.

If an active session cannot be terminated immediately, record it as residual risk with mitigation actions rather than treating revocation as complete.

### Other Credentials

Passwords, tokens, API keys, SSH keys, and certificates have different issuance, revocation, and verification mechanisms.

If evidence indicates other credential types were affected, apply corresponding workflows. Do not assume changing a password invalidates all keys or certificates of that principal.

## 12. Error Handling and Indeterminate Outcomes

| Situation | Risk | Handling Approach |
| --- | --- | --- |
| Connection lost after change request | Unknown whether target changed | Keep indeterminate state and reconcile |
| Vault holds old version, target changed | Consumers receive mismatched credential | Verify and bring management state to correct version |
| Vault holds new version, target not accepted | New connections fail | Do not publish verified status prematurely |
| Consumers not reloaded | Part of service keeps using old version | Coordinate cutover and test each consumer |
| Continuous retries | May lock account or worsen drift | Limit retries, classify errors, and stop on defined conditions |
| Management path suspected compromised | New password may re-leak | Use or restore a trusted execution path |
| One target in scope not updated | Old credential may still be accepted | Keep task open, restrict risky paths, and continue verification |

An error message does not always prove the operation did not occur. Retries must rely on state and action repeatability.

### Safe Recovery Directions

Options may include:

- Completing consumer updates to the verified new credential.
- Performing a controlled reset using a protected recovery identity.
- Using another new credential through a trusted path.
- Switching to an appropriately scoped alternative identity per decision.
- Temporarily restricting access paths while recovering service.

Do not default to restoring the suspected-compromised password to get connections working again. If a high-risk emergency decision must be made, require proper authority, scope, compensating controls, and a remediation deadline.

An old backup or configuration file can also reintroduce a suspected-compromised credential. Restoration must be paired with secret lifecycle reconciliation.

## 13. End-to-End Example: Service Password Appears in Logs

A deployment pipeline accidentally prints the password of service account A into logs. This account is shared by an API and a background job. Anomalous access appears at the target, though evidence is not yet sufficient to identify the user source.

### 13.1. Scoping and Containment

The response team identifies the vault record, principal, permissions, and known consumers. Access to logs containing the secret is restricted, evidence is preserved, and the configuration printing secrets is remediated.

If signs indicate the runner was compromised, do not deliver the new password back to that runner until appropriate measures are taken.

The team evaluates restricting access paths and new issuances under proper authority while preparing rotation.

### 13.2. Changing via a Trusted Path

The rotation engine is verified for identity, permissions, and endpoints. The new version is securely managed, applied at the authentication source, and tested.

The API switches to the new version. A new connection performs a legitimate function.

### 13.3. Incomplete Dependencies

The background job still uses old configuration and starts hitting authentication errors. The team does not re-enable the old password just to keep the job running.

The consumer owner coordinates stopping unnecessary retries, updating secret retrieval, and testing an appropriate run. Meanwhile, transition status remains incomplete.

### 13.4. Checking Remaining Scope

The team verifies the old credential via target mechanisms, handles related sessions per decision, and checks for privilege or principal modifications during the suspect window.

Audit records link exposure, retrievals, rotation operation, new connections, and target actions. Sources lacking data are explicitly noted.

### 13.5. Scoped Conclusion

Credential rotation within scope can be confirmed complete when relevant criteria pass. Investigation of anomalous access, potential data exposure, and derived access paths can continue.

Do not close the entire incident just because the API reconnected.

## 14. Emergency Rotation Record

The following example is an **illustrative record description, not a direct runtime configuration for a product**. The record contains no secret values.

~~~yaml
emergency_rotation:
  reference: rotation-incident-example
  incident_reference: protected-incident-record
  reason: suspected-credential-disclosure
  coordinator_reference: authorized-incident-role

scope:
  principal_reference: service-a-runtime
  authentication_authority: production-platform-a
  managed_credential_reference: service-a-password
  affected_version_reference: version-example-old
  target_scope_reference: approved-target-scope

trusted_execution:
  management_path: verified-recovery-path
  distribution_path: approved-secret-delivery
  compromised_old_value_as_normal_fallback: prohibited

dependencies:
  - consumer_reference: service-a-api
    verification: complete
  - consumer_reference: service-a-background-job
    verification: pending

verification:
  new_target_authentication: complete
  required_consumer_operations: pending
  old_credential_invalidity: complete
  existing_session_handling: pending
  additional_access_paths_review: in-progress

evidence:
  secret_value_in_report: false
  rotation_operation_reference: protected-operation-record
  target_verification_reference: protected-target-evidence

decision:
  rotation_closure: not-yet-complete
  incident_closure: separate-decision
~~~

Statuses in the record must have corresponding evidence. "Complete" for one part does not automatically close items that remain pending.

Trusted execution source details must also be verified; a "verified" label self-entered by a requester is insufficient.

## 15. Completion Criteria and Handover

A rotation item on suspected compromise may require the following criteria, depending on scope:

- Correct principal, credential, and authentication source identified.
- Dissemination source or untrusted path addressed within decision scope.
- New credential generated and distributed over an approved path.
- Target accepts the new credential.
- In-scope consumers use the new secret and pass valid operations.
- Old credential is no longer valid across the scope to remediate.
- Sessions, tokens, and derived privilege paths handled or given explicit status.
- Audit and evidence link these conclusions.
- Emergency privileges or temporary measures reviewed.
- Operations receives handover along with remaining work.

### Statuses That Must Stay Separate

| Status | Meaning |
| --- | --- |
| Containment in progress | Limiting impact and refining scope |
| Rotation outcome indeterminate | Needs reconciliation of changes at target or store |
| New credential verified | Does not automatically prove consumers and old sessions are handled |
| Consumers migrated | Does not automatically prove all derived access paths are revoked |
| Rotation complete within scope | Meets criteria for the defined credential and scope |
| Incident still open | Other investigative or remediation issues remain |

If an exception remains, record the resource, owner, risk, compensating controls, and expiration or review condition. Do not count an exception as having invalidated the old credential.

## 16. Post-Change Monitoring and Control Improvement

After rotation, monitor relevant signals:

- Authentication failures still using the old version.
- Missed jobs or consumers.
- Secret retrievals from unexpected sources.
- Remaining privileged sessions or activity.
- Changes to principals, roles, or authentication methods.
- Logs or configurations continuing to expose secrets.
- Unclosed exceptions and emergency privileges.

Absence of alerts is insufficient to prove absence of activity if monitoring paths lack data.

### Metrics to Separate

Measure durations from discovery to restricting new issuance, to verifying old credential invalidation, to completing consumer cutover, and to handling sessions.

These milestones reflect different outcomes. Do not use vault password-change time as a proxy for total containment time.

Potential exposure windows must also note limits: discovery time may be later than when out-of-scope access to the secret began.

### Reducing Recurrence Risk

Depending on root cause, measures may include:

- Fixing logging and secret handling in pipelines.
- Separating principals for consumers with different purposes.
- Narrowing privileges at targets and vault read permissions.
- Reducing direct human secret distribution.
- Using workload identities or short-lived credentials where appropriate.
- Improving consumer inventory and rotation verification.
- Protecting management, audit, and recovery paths.

JIT, JEA, and vaults help reduce risk but do not automatically fix a compromised workload or an overly privileged principal.

## 17. Common Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Waiting for proof of unauthorized login before acting on exposed secret | Prolongs exposure to abuse | Perform emergency assessment based on exposure and impact |
| Changing only the value in the vault | Target may still accept the old value | Change at the authoritative authentication source and verify |
| Sending new password through untrusted runner | New secret may re-leak immediately | Remediate execution and distribution paths |
| Treating password change as ending all sessions | Privileges may persist | Inspect sessions, tokens, and derived permissions |
| Failing to inventory consumers | Causes outages or leaves paths using old value | Coordinate consumers and test new connections |
| Continuously retrying changes on timeout | State drift or account lockout | Keep indeterminate state and reconcile |
| Restoring suspected-compromised password to reduce errors | Reopens risk path | Choose appropriate recovery through a trusted path |
| Pasting secret into investigation tickets | Creates additional uncontrolled copies | Use references and protected evidence |
| Immediately deleting all logs containing secrets | May destroy forensic evidence | Coordinate preservation and restrict dissemination |
| Closing incident once rotation finishes | Misses impact or other access paths | Separate rotation criteria from incident closure decision |

## 18. Self-Assessment Exercise

An administrative password was exposed in deployment logs. The team rotates the password using that same pipeline, updates the vault, and sees an open administrative session still running. Applications begin failing on new connections. To recover quickly, the team plans to restore the old password.

Answer:

1. Why might the new password still be untrusted?
2. What does the active session prove, and what does it not prove?
3. What layers must be checked when applications fail new connections?
4. Why might restoring the old password defeat containment objectives?
5. What evidence is needed before closing the rotation item?
6. What issues might keep the incident open?

### Analysis Hints

**Execution path:** the pipeline may still log secrets or remain untrusted. Remediate the dissemination source and environment before considering the new password protected.

**Sessions:** proves only that the existing session remains active under target behavior. Does not prove the new credential works or that all old sessions were revoked.

**Applications:** check exact principal, authentication source, version, distribution, caches, endpoints, and operations. Do not assume errors mean missing permissions and grant broader admin rights.

**Recovery:** the old password is no longer trusted; reusing it can let anyone holding a copy regain access. Move forward to a verified new state.

**Closing rotation:** requires confirming new credential, consumers, old value, sessions, and evidence within scope.

**Closing incident:** must still assess derived access paths, actions at target, affected data, exposure source, and under-investigated areas.

## 19. Key Takeaways

- Rotation on suspected compromise is part of containment, not merely changing a password value.
- Identify the exact principal, authentication source, consumers, and still-valid access paths.
- New passwords must be generated, applied, and distributed over trusted paths.
- Vault, target, and consumers have distinct states; ambiguous outcomes must be reconciled.
- Changing a password does not automatically revoke prior sessions, tokens, keys, or grants.
- Do not default to recovering with a suspected-compromised secret; continuity plans must consider security objectives.
- Conclude only based on verified portions and separate rotation completion from closing the entire incident.
