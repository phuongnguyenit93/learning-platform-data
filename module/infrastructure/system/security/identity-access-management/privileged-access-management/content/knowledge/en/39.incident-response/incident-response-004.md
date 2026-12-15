# Emergency Credential Rotation

## Lesson Objectives

In Privileged Access Management (PAM) incident response, emergency credential rotation means replacing exposed or potentially compromised authentication material while eliminating the access paths that material created. Credentials may include admin passwords, service account passwords, SSH keys, API keys, or secrets used to obtain tokens.

A successful password change alone is not enough to declare an incident controlled. An attacker may still retain SSH sessions, database connections, already issued tokens, or privileges to mint new credentials. Legitimate applications may also continue holding old values in memory and suffer outages on reconnection.

After this lesson, learners can:

- Distinguish routine rotation from rotation under compromise conditions.
- Choose an isolation, revocation, and replacement sequence appropriate to exploitation severity.
- Identify consumers and dependencies before switching credentials.
- Verify both the functionality of the new credential and the invalidation of the old credential.
- Produce response evidence without placing secrets into tickets, logs, or documentation.

This lesson covers credentials used for authentication and privileged execution. Data encryption key rotation, replacing an entire certificate authority's keys, or restoring an entire identity domain are separate procedures; do not automatically execute those changes simply because one service account was exposed.

## 1. How Does Emergency Rotation Differ from Routine Rotation?

Routine rotation usually assumes the issuing, storage, and receiving systems remain trustworthy. Operations teams can prepare consumers in advance, test the new version, and schedule a cutover window.

During an incident, those assumptions must be re-evaluated. If a host running an agent is compromised, updating a secret on that very machine may hand the new credential to the same party controlling the old credential. If the account controlling rotation is exposed, a successful rotation cycle still fails to stop additional key creation.

| Aspect | Routine Rotation | Emergency Rotation |
| --- | --- | --- |
| Primary goal | Limit secret lifespan and exposure accumulation | Block continued exploitation and restore legitimate access |
| Trust conditions | Usually known and stable | Must re-evaluate devices, identities, vault, and target systems |
| Consumers | Time for inventory and cutover testing | Immediate minimal inventory required, refined in parallel |
| Old credential | May have a designed overlap window | Must be revoked early per actual risk, without waiting for scheduled intervals |
| Existing sessions | Usually not the main focus | Must be controlled separately |
| Rollback | Can revert to prior configuration if appropriate | Must never restore a credential known to be exposed |

An emergency rotation workflow must answer four independent questions:

1. Who or what component can still retrieve the new credential?
2. Where is the old credential still accepted?
3. Do accesses derived from the old credential still persist?
4. Do legitimate consumers operate with the new credential within approved privilege bounds?

Marking completion after answering only the last question creates a false sense of security.

## 2. Viewing Credentials as a Relationship Chain

A typical secret usage path may include:

```mermaid
flowchart LR
    I["Identity authorized to retrieve secret"] --> V["Vault / Secret manager"]
    V --> A["Agent or distribution mechanism"]
    A --> W["Legitimate workload"]
    W --> T["Target system"]
    T --> S["Established session / connection"]
    I --> D["Permission to create other credentials or tokens"]
```

Each edge may require a different action. Blocking an identity from retrieving secrets does not necessarily terminate open connections on the target system. Changing data in the vault does not prove the target system changed its password.

In principle, rotation must synchronize values where the secret is stored and where the credential is used for authentication. AWS describes rotation in Secrets Manager as updating credentials in both the secret and the database or associated service. That is why creating a new secret version should not be treated as proof of completing the entire operation. [AWS Secrets Manager documentation](https://docs.aws.amazon.com/secretsmanager/latest/userguide/rotating-secrets.html).

### Layers to Distinguish

- **Root credential:** password, private key, or API key used to authenticate.
- **Issuance privileges:** permission to create API keys, issue tokens, read secrets, or reset others' passwords.
- **Derived credential:** token, ticket, or short-lived credential issued after an authentication.
- **Active session:** PAM session, SSH session, application cookie, or authenticated connection.
- **Distributed copies:** copies in agents, process memory, configs, pipelines, or repositories.

A short-lived credential does not mean you must wait for it to expire. Immediate revocation may be needed, or blocking the principal at the privilege enforcement point if revocation does not take effect immediately.

In Vault, dynamic secrets have leases; KV storing arbitrary secrets does not provide that same lease mechanism. Therefore, a single lease-revocation action cannot be applied as a universal fix for every secret in a vault. [HashiCorp documentation on leases and revocation](https://developer.hashicorp.com/vault/docs/concepts/lease).

## 3. When to Trigger the Emergency Procedure?

The following signals are typically sufficient to bring a credential into investigation and response decision scope:

- A secret appears in logs, tickets, repositories, or build artifacts readable by unauthorized parties.
- Privileged logins occur from anomalous sources, devices, or times.
- An administrative device or workload holding credentials is compromised.
- A PAM session executes actions not matching its approved purpose.
- Unexplained new keys, tokens, or authentication methods appear.
- Control is lost over a location storing a secret copy.

There is no need to prove the entire attack chain before blocking an unauthorizedly used credential. However, action scope must follow evidence and dependencies rather than bulk-rotating every unrelated credential.

| Situation | Immediate Priority | Approach |
| --- | --- | --- |
| Ongoing unauthorized access with credential | Block access path and revoke privileges | Cut first, restore legitimate consumers with clean credential |
| Secret exposed in logs with no exploitation observed | Reduce usability immediately, identify consumers | Rapid cutover under plan with explicit boundaries |
| Host holding secret is compromised | Isolate host and its secret-reading privileges | Issue new from clean environment; do not redistribute to old host |
| Identity with secret-creation rights is compromised | Control issuance paths and admin privileges | Restore trusted source before or alongside dependent credentials |
| Only auth errors observed after a prior change | Reconcile target, vault, and consumer states | Do not trigger blind extra rotation cycles masking sync errors |

A leak from a logging system also requires restricting read permissions and handling copies per evidence retention policy. Deleting log lines does not invalidate a copied credential.

## 4. Choosing Between Cut-First and Bounded Transition

### 4.1. Cut First, Restore Later

Prefer this approach when exploitation is already observed, credential privileges are broad, or the source holding the secret cannot be trusted.

Typical sequence:

1. Block the identity, key, or access path where effective.
2. Terminate sessions and connections within incident scope.
3. Block secret re-read rights and self-issuance of other credentials.
4. Generate a new credential in a controlled environment.
5. Restore each legitimate consumer and verify.

This approach may cause service interruption, but downtime duration must be weighed against the harm of keeping an exploited privileged path open. The incident commander and service owner must understand the impact based on approved recovery mechanisms.

### 4.2. Bounded Transition

Some platforms support two keys or two identities operating concurrently during rotation. You can create a new credential, migrate consumers, and then revoke the old one, though the coexistence window is a risk decision.

Choose this only when effective containment controls exist and there is a basis to constrain use of the old credential. Specify:

- Allowed resources and network sources during the transition window.
- Start time, cutoff deadline, and owner accountable for disabling the old version.
- Signals requiring immediate termination of the transition.
- List of consumers that must complete before the deadline.
- How to restore the service using another clean credential if migration fails.

If the old credential still lets an attacker access sensitive resources, keeping it active solely to minimize downtime cannot be described as contained. Never apply a single universal overlap duration across all systems.

### 4.3. Do Not Assume Every Account Has Two Passwords

An account supporting only one active password cannot be handled like an API with two independent access keys.

Practical options may include briefly pausing consumers for synchronized update, failing over to a pre-designed backup identity, or creating an approved replacement identity. Creating another identity must maintain privilege boundaries and traceability; do not grant broader admin rights just to work around deployment issues.

## 5. Preparing Rescue Privileges and a Clean Control Channel

Before executing, establish a verified administrative path outside the suspected compromised scope.

For example, if a deployment service account is exposed, the response team should not reuse that deployment token to distribute the new credential. If an admin laptop is compromised, changing passwords from that laptop fails to restore operation trustworthiness.

Minimum requirements include:

- Coordinator defines scope, priority, and decision-makers.
- PAM operator receives JIT/JEA privileges scoped to exact targets and actions.
- Application owner confirms consumers and business verification checks.
- Security monitor observes usage behavior of the old credential.
- A tested break-glass path exists when cutting privileges could lock out the primary admin path.
- Evidence storage channel is protected and stores only necessary metadata.

Separating executor and verifier helps catch wrong targets or versions. In emergencies, use pre-designed expedited approval workflows; do not invent extra red tape that delays stopping exploitation.

Rescue privileges must also be time-bound. After the incident, revoke temporary rights, end rescue sessions, and rotate break-glass credentials if used or potentially exposed.

## 6. Inventory Enough to Act, Continue Refining During the Incident

The inventory table must not store raw secret values. Use credential IDs, principals, targets, versions, or evidence references aligned with organizational access controls.

| Component | Information Needed | Why It Affects Rotation |
| --- | --- | --- |
| Principal | Name/ID, account type, owner, permissions | Identifies blocked object and permissions to preserve |
| Target system | Environment, endpoint, region, replicas | Avoids updating one place while missing another |
| Secret issuer and store | Vault path or secret reference, version ID | Distinguishes active version from replacement |
| Online consumers | Services, replicas, agents, connection pools | Determines how to reload or recreate connections |
| Intermittent consumers | Cron jobs, batches, DR jobs, manual tasks | Prevents declaring success before they run |
| Derived credentials | Tokens, leases, issued sessions | Plans separate revocation |
| Related admin rights | Key creation, adding SSH keys, modifying policies | Prevents re-entry paths |
| Recovery mechanism | Clean identity, re-issuance procedure | Restores service without re-enabling exposed credential |

Do not wait for a perfect inventory to block ongoing unauthorized access. Contain identified targets immediately and refine the inventory in parallel. Any unverified consumer must remain marked incomplete rather than disappearing from reports.

### Consumer List Example

```yaml
incidentId: IR-DEMO-042
credentialRef: svc/order-writer
targetRef: database/orders-production
ownerTeam: order-platform
expectedPermissions:
  - orders.read
  - orders.update
consumers:
  - id: order-api
    instancesExpected: 4
    reloadMode: replace-connections
  - id: order-worker
    instancesExpected: 3
    reloadMode: controlled-restart
  - id: settlement-job
    instancesExpected: 1
    reloadMode: next-run-with-new-reference
oldCredentialState: blocked
verificationState: pending
```

This is an illustrative metadata template, not a specific product configuration. Never add real passwords, private keys, or tokens into these fields.

## 7. Emergency Rotation Runbook

The workflow below is a product-neutral operational design proposal. Command syntax, disable/revoke behavior, and actual latency must be confirmed against the deployed platform.

### Step 1 — Open Incident and Establish Initial Scope

Record detection time, alert source, principal, target, and suspicious behavior. Distinguish when the secret might have leaked from when exploitation was first observed.

Record metadata such as audit event IDs, request IDs, and protected log references. Never copy credential values from the leak source into a new ticket "as evidence."

If unauthorized activity is ongoing, begin containment immediately while gathering details. Preserving evidence does not mean keeping an attack path open until investigation concludes.

### Step 2 — Isolate Exposure Source and Re-Retrieval Paths

Depending on incident scope, apply approved measures:

- Isolate compromised machines or runners.
- Block the principal from reading secrets or self-issuing new credentials.
- Stop suspicious PAM sessions and block corresponding login paths.
- Restrict privileges on target resources to reduce impact.
- Pause automatic rotation jobs for the exact target object if they might contend with emergency operations.

Do not halt every rotation mechanism across the entire organization because of one secret. Record who paused what, exact scope, and conditions to re-enable.

If an active token cannot yet be blocked directly, blocking at the resource, gateway, policy, or receiving identity may be necessary. Verify actual effectiveness, not merely admin UI state.

### Step 3 — Hold Exclusive Coordination Lock for the Change

Two tasks rotating the same password simultaneously can leave the vault holding version A while the target received version B.

Use locks or generation checks built into the orchestration system. Record the version prior to rotation and re-check before publishing the new version. If the version changed unexpectedly, halt further actions to reconcile; do not overwrite based on stale read assumptions.

Lock mechanisms must also allow recovery if an operator worker crashes. Never let a stuck lock force anyone back onto an exposed credential.

### Step 4 — Generate New Credential from Clean Source

The new credential must:

- Be generated via platform-appropriate random generation or provisioning mechanisms.
- Be independent of the exposed value, not a simple variation of the old password.
- Carry least privilege and appropriate lifetime for the task.
- Be transmitted via secret delivery channels, never through chat or visible arguments.
- Never be distributed to isolated hosts or identities.

If the incident encompasses vault admin rights or credential-issuance privileges, restore a trusted issuance path before trusting that the new credential is safe. Rotating one child secret while the adversary retains full read access to all secrets only treats a symptom.

### Step 5 — Update Target System and Secret Store via Supported Mechanism

Use the product's rotation workflow when it handles target updates, testing, and version publication. If coordinating manually, clearly define sequence and intermediate states.

For single-password accounts, typically update the target and then publish the corresponding version to consumers per tested procedure. The interval between those two actions is a risky transitional state, not an atomic transaction on all platforms.

For systems supporting two independent credentials, issue an undistributed new version, verify proper privileges, migrate consumers, and invalidate the old version within the allowed timeframe.

In both cases:

1. Verify the target actually accepted the new credential.
2. Verify the secret reference points to the corresponding version.
3. Do not declare success if only one side changed.
4. Explicitly record which operations ran and which remain unconfirmed.

If the target updates successfully but writing to the vault fails, use a clean rescue channel to resynchronize or issue a subsequent clean credential. Never revert to the exposed value.

### Step 6 — Migrate Legitimate Consumers

Migrate observable consumer groups incrementally. Start with a canary when containment permits, then expand to remaining replicas and jobs.

Distinguish three confirmation levels:

- Consumer received notification of a new version.
- Consumer loaded the correct version.
- Consumer established a new connection and succeeded in an authorized operation.

The first level does not replace the latter two. With connection pools, old connections may continue working so an API returning 200 does not prove the new credential is used.

If replacing secrets via restart or rolling deployment, monitor healthy instance counts, auth errors, and target load. Do not simultaneously restart critical services without knowing fault tolerance limits.

### Step 7 — Revoke Old Credential and Related Accesses

If the old credential was cut immediately at the start, this step re-confirms effectiveness and cleans up remnants. If using a transition window, this is when overlap ends per deadline.

Beyond the root credential, examine:

- Related refresh tokens, access tokens, or leases.
- PAM sessions, SSH sessions, and database connections.
- Application tokens and self-issued application cookies.
- Secondary API keys, SSH keys, or accounts created during compromise.
- Modified privileges, policies, or recovery methods.

Use revocation mechanisms matching each layer. Microsoft notes that applications may manage separate session tokens, and revoking access in the identity system does not inherently invalidate all application sessions immediately. [Microsoft Entra documentation on revoking access](https://learn.microsoft.com/en-us/entra/identity/users/users-revoke-access).

Do not assume deleting an account terminates sessions; some systems require explicit session cancellation. Nor assume changing a password revokes every token previously minted with that password.

### Step 8 — Verify and Monitor Post-Cutover

Perform both positive and negative checks against exact targets and real network scopes:

- New credential establishes new connections with authorized permissions.
- New credential has no privileges beyond approved scope.
- Old credential fails authentication at relevant endpoints.
- In-scope derived sessions and credentials have been handled.
- Online consumers operate; unrun consumers are documented with controls.
- No anomalous credential issuance occurs after containment.
- No isolated component can read the new secret.

Set a monitoring window based on risk, consumer run frequency, and system latency. Never substitute a fixed wait timer for actual testing.

## 8. Adjusting by Credential Type

| Type | Primary Action | Commonly Missed Elements |
| --- | --- | --- |
| Human admin account | Block access, replace exposed auth methods, inspect privileges | Old sessions, trusted devices, new MFA/recovery methods |
| Service account | Rotate secret at target and distribution points, migrate consumers | Scheduled tasks, connection pools, embedded configs, DR jobs |
| SSH key | Replace key pair and remove old public key acceptance on exact targets | Open SSH sessions, authorized key copies, SSH cert issuance |
| API key | Issue clean key within privilege bounds, migrate consumers, disable/revoke old key | Secondary keys, other service principals, derived tokens |
| Dynamic secret | Revoke applicable leases and re-issue via trusted path | Backend revoke failures, consumer renewals, lease-request rights |
| Access/refresh tokens | Revoke per platform and block at enforcement points as needed | Valid self-contained tokens, app cookies, policy delay |
| Client certificates | Issue new key/certificate and handle trust of old certificate | Whether verifiers check revocation, open TLS sessions |

### SSH Keys: Changing the Private Key on the Admin Machine Is Insufficient

An old credential only loses its ability to create new connections when verifying systems stop accepting it per actual deployment mechanisms. Merely generating a new key pair on an admin workstation while leaving the old public key on targets will not invalidate the exposed key.

Open sessions must be handled separately. If the system uses SSH certificates, the process must consider the CA, principals, validity periods, and supported revocation mechanisms rather than searching only for a public key file.

### Tokens: TTL Is a Time Bound, Not Containment Proof

If a token still grants access and lacks an effective revocation mechanism, an exploitation window persists. Privileges may need reduction, principal blocking at the resource, or access-path isolation during the remaining validity window.

Do not mechanically apply one product's token lifetime assumptions to another. Record remaining TTL, revocation capability, and where privileges are checked for the exact system being handled.

### Root-Scoped Credentials

Credentials for accounts able to alter policies, issue tokens, or read an entire vault create an incident scope larger than a single secret. Enumerate credentials that could have been read or created, check persistence mechanisms, and reprioritize rotation by impact.

Do not automatically rotate every signing or encryption key just to make a report look thorough. Scope expansion must be driven by lost control over privileges and corresponding trust-restoration plans.

## 9. Handling Partial Failure States

Multi-system rotation comprises multiple operations that may succeed or fail independently. Persist progress to resume from confirmed states.

| State | Risk | Appropriate Action |
| --- | --- | --- |
| New credential created, unused anywhere | Orphaned credential exists | Keep secret, inventory, and revoke if not proceeding |
| Target changed, vault not updated | Consumers get old version and fail auth | Reconcile target, sync via clean channel, or issue next clean version |
| Vault has new version, target unchanged | Consumers load unusable secret | Halt premature publication and fix target per verified workflow |
| Some replicas unmigrated | Inconsistent behavior | Take unmigrated replicas out of service if needed; track per instance |
| Old credential disabled yet old sessions remain | Unauthorized access continues | Terminate sessions at session manager or block rights at target |
| Revoke requested but backend errors | Credential may still be valid | Verify directly, use alternate blocking control, keep incident open |
| Connection lost after sending change command | Unclear if target received command | Re-read state via clean admin path before retrying |
| Job not yet scheduled to run | Consumer unverified | Controlled test run or keep paused with owner and deadline |

A timed-out call does not mean the operation failed to execute. Blind retries may rotate the credential again and break newly migrated consumers. Use operation IDs, idempotency mechanisms, or version reconciliation if supported.

If reliable state querying is unavailable, record unknown state and coordinate with the system owner. Never infer completion merely because client-side errors stopped appearing.

### Orchestration Pseudocode

```text
function emergencyRotate(plan):
    require validIncidentAuthority(plan.incidentId)
    require trustedControlPath(plan)
    require exclusiveRotationOwnership(plan.credentialRef)

    observeAndRecordMetadataOnly(plan)

    containment = applyContainment(plan)
    require containment.hasEffectiveControlForChosenStrategy

    try:
        currentState = inspectTargetAndSecretReferences(plan)
        require currentState.matchesApprovedBaseline

        candidate = issueCleanCredential(plan.allowedPermissions)
        recordReferenceOnly(candidate.reference)

        applyCandidateAtTarget(plan, candidate)
        require freshAuthenticationWorks(candidate)
        require permissionsMatchApprovedScope(candidate)

        publishCandidateToApprovedConsumers(plan, candidate)
        verifyConsumersWithFreshConnections(plan, candidate)

        disableOldCredentialAtAuthority(plan)
        revokeDerivedAccessAndTerminateSessions(plan)

        require oldCredentialRejectedForExpectedReason(plan)
        require consumerAndAccessEvidenceComplete(plan)
        markRotationVerified(plan.incidentId)

    catch failure:
        recordSanitizedStateAndFailure(failure)
        keepContainmentEffective(plan)
        reconcileKnownStateBeforeAnyRetry(plan)
        # Recover only with a clean credential; never re-enable the exposed one.

    finally:
        disposeTemporaryCredentialMaterial()
        releaseRotationOwnership()
```

These functions represent responsibilities and preconditions, not built-in APIs. "Dispose" requires minimizing retention and in-process copies; it is not a guarantee that every runtime completely scrubs secrets from memory.

If the old credential was cut during the containment step, revocation must still be re-verified. If sessions must end before new issuance, do so immediately at containment rather than waiting until the end of the pseudocode.

## 10. Designing Conclusive Verification

### 10.1. Positive Checks Must Use Fresh Connections

After switching secrets:

1. Open a fresh authenticated connection from a clean consumer.
2. Execute a minimal operation within authorized privileges.
3. Verify the principal and version reference used via safe metadata.
4. Test over-privileged actions in an authorized testing environment or mechanism.
5. Repeat across consumer groups with distinct secret retrieval paths.

A health check reading only local cache does not verify target connectivity. A pre-existing open connection does not prove rotation succeeded.

### 10.2. Negative Checks Must Have a Clear Cause

A "cannot connect" result may stem from DNS, firewall, a stopped target, or the revoked credential itself.

Therefore, use the same authorized checkpoint to confirm:

- The path to the target works with a clean credential.
- The old credential is rejected with an appropriate authentication or authorization reason.
- The outcome is not caused by unintended lockout or target unavailability.

Negative checks must be bounded to avoid causing lockouts, alert storms, or further outages. Do not carry the old credential onto a personal machine just to test it. If direct safe testing is impossible, use admin and monitoring evidence accepted by the system owner, noting residual certainty.

Do not retain the old credential in readable form long-term as evidence. If direct testing is necessary, use controlled secret-testing mechanisms for the minimum time needed and omit values from output.

### 10.3. Covering Offline Consumers

Nightly cron jobs, month-end tasks, or standby systems may not appear on live health dashboards.

Each such consumer needs one of these explicit states:

- Test-run with the new version.
- Reference updated, paused, with an owner confirming prior to re-enabling.
- Isolated and not yet eligible for restoration.

Never call an untested consumer verified. Containment may conclude before every function is restored, but the report must separate those two states.

## 11. End-to-End Example: Exposed Order-Writing Credential

### Context

An order-writing service account appears in debug logs of a build runner. Simultaneously, SOC observes this account opening connections from a source outside known workloads.

Legitimate consumers include four API instances, three workers, and one settlement job. The account needs order data write permissions without database admin rights. The suspected compromised runner has read access to the active secret.

### Decision

The response team chooses cut-first because unauthorized usage is already evident. A brief interruption to order writing is accepted per service response procedures. Simply changing the password and pushing the new one back to the old runner would not fix the abused distribution source.

### Execution Steps

1. Isolate the runner and revoke secret-read privileges for the identity running the runner.
2. Invalidate the suspected exposed credential at the target and terminate in-scope connections per the database runbook.
3. Record audit event IDs, principal, access source, and timestamps without copying the password from logs.
4. From a clean admin environment, issue a new credential to an authorized identity. If choosing a replacement identity, re-verify exact required read/write permissions.
5. Synchronize the secret reference and verify the target accepts the new version.
6. Restore one API instance, establish a fresh connection, and execute an authorized test transaction.
7. Expand to remaining API instances and three workers, monitoring authentication errors and processing outcomes.
8. Update and test-run the settlement job under conditions approved by the service owner; if untestable yet, keep the job paused and track separately.
9. Confirm the old credential is rejected and no unauthorized connections remain.
10. Check secondary accounts, privilege changes, and other credentials created during the suspected compromise window.

### Required Reporting

Do not just report "password changed." The report must show:

- When the old credential was invalidated at the target.
- How old sessions and connections were handled.
- Seven online consumers using fresh connections; whether the eighth job was tested or remains paused.
- Old runner cannot read the new secret.
- Replacement credential permissions do not exceed approved scope.
- Checked persistence indicators and items remaining under investigation.

This example illustrates that the access-cutoff timestamp and full consumer-restoration timestamp may differ. Both must be recorded.

## 12. Evidence and Operational Metrics

### 12.1. What to Record?

A rotation record should include incident ID, credential reference, target, owner, executor, granted temporary privileges, before/after versions, action IDs, and timestamps.

Verification evidence should record outcomes and source log references without secret contents. For SSH keys or certificates, public fingerprints may be used per procedure; do not put ordinary hashes of weak passwords into tickets as they may provide material for offline password guessing.

Useful milestones:

| Milestone | Meaning |
| --- | --- |
| Detection | Response team becomes aware of signal |
| Containment effective | Exploitation path blocked with appropriate evidence |
| Old credential invalidated | Target no longer accepts that credential |
| Derived privileges handled | In-scope sessions/tokens revoked or blocked |
| Consumers restored | Legitimate services operating on clean credential |
| Verification complete | Evidence sufficient for declared scope |

Do not collapse milestones into a single timestamp. If a password changed in three minutes while old tokens stayed active for twenty more minutes, containment time cannot be recorded as three minutes merely because the password-change command returned success.

### 12.2. Which Metrics to Track?

Useful improvement metrics include:

- Time from detection to effective containment.
- Time from detection to old credential rejection.
- Time until in-scope derived privileges are handled.
- Verified consumers divided by total inventoried consumers.
- Authentication failure rate during and after cutover.
- Number of consumers lacking an owner, lacking reload support, or discovered only during the incident.
- Number of retries requiring reconciliation due to target and vault state mismatch.

Do not take a low-error dashboard as proof that unauthorized access is over. Healthy service operation and continued use of an exposed credential can happen simultaneously.

## 13. Common Operational Mistakes

### Only Updating the Secret in the Vault

Consumers load the new value while the target still expects the old value. Reconcile both places and test fresh authentication rather than relying on secret-store version IDs.

### Redistributing to a Compromised Host

The new credential is quickly exposed again. Isolate and restore host trust or move workloads to a clean environment before issuing secrets.

### Believing Password Reset Revokes All Sessions

Attackers retain active sessions or valid tokens. Track the session layer, derived credentials, and target-side blocking capability.

### Keeping Old Credentials for Rollback

If a credential is exposed, restoring it restores the attack path. Recover using a subsequent clean version or approved clean identity.

### Migrating Consumers Without Cleaning Up Old Versions

A forgotten API key or old public key remains valid. Every old version must have an invalidation outcome and evidence, not merely a future cleanup plan.

### Bulk Rotating Without Dependency Awareness

Can lock out secret distribution mechanisms or rescue paths. Prioritize by compromise scope, issuance privileges, and dependencies while preserving clean admin paths.

### Concluding from a Single Failed Test

The old credential "didn't work" only because network access was blocked on the test machine, while the attacker retains another path. Identify the privilege enforcement point and exact rejection cause.

### Logging Secrets in Rescue Logs

CLI commands, shell traces, HTTP errors, or screenshots create a new leak source. Use secret handles, output masking, and metadata-only records; never put secrets on command lines or in ticket examples.

## 14. Scenario Practice Exercise

### Prompt

An API key for a data sync service leaked in a build artifact. The key can read and update a set of production resources. There are three running replicas, one weekly job, and one standby environment. The system supports two keys for the same principal.

SOC observes a data read request from a source outside inventory. The same principal has permission to create additional keys. Replicas hold the secret in memory and do not reload automatically.

Propose a response plan without executing changes on real systems.

### Deliverables to Prepare

1. Decision between cut-first or transition, with containment conditions.
2. List of root credentials, issuance rights, and derived privileges to inspect.
3. How to block the compromised source from obtaining new keys.
4. How to migrate the three replicas while knowing which replica uses fresh connections.
5. How to handle the weekly job and standby environment that have not run yet.
6. Evidence to conclude the old key is invalidated.
7. Fallback plan if creating the new key succeeds but distribution fails.

### Analysis Hints

Observed usage from an unfamiliar source combined with permission to create extra keys makes merely issuing a second key and migrating gradually insufficient. You must block old key usage and control issuance rights; also inventory extra keys created during the incident window.

The three replicas must be replaced or reloaded via verified mechanisms, then establish fresh authenticated requests. The weekly job and standby environment must be test-run under control or kept un-restored with clear owners.

If distribution fails, maintain containment, protect the new key, and resolve the partial state. Never re-enable the exposed key. Supporting two keys is not by itself sufficient reason to keep an exploited key active.

## 15. Self-Check

- Why does a new vault version not prove rotation succeeded?
- When must a credential be cut before migrating all consumers?
- Why must a compromised host not receive a new secret immediately?
- Distinguish revoking root credentials, revoking tokens, and terminating sessions.
- How do you prove a connection pool migrated to the new credential?
- Why is a timed-out test of an old credential insufficient to conclude revocation?
- If the target changed but the secret store did not update, how must it be recorded and recovered?
- Why must cron, batch, and DR consumers have separate statuses?
- How does key-creation privilege on a compromised principal alter handling scope?
- What data is appropriate to store as evidence without re-exposing the secret?

An emergency rotation is verifiable when the old credential and in-scope related access paths are handled, the new credential reaches only trusted consumers, privileges remain minimal, and recovery state is clearly documented. Unverified items must remain visible in the incident record with specific owners and controls.
