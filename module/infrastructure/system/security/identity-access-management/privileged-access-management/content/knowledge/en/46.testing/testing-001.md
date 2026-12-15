# Testing Onboarding in Privileged Access Management

## 1. Objectives of Onboarding Testing

Onboarding in Privileged Access Management (PAM) is the process of bringing a resource or privileged account under an approved management scope. Depending on the architecture, this process may include registering the target machine, identifying accounts, assigning an owner, storing credentials in the vault, attaching access policies, configuring rotation, and verifying connectivity paths.

**Onboarding testing must prove that the account is properly managed, accessible according to permitted permissions, and does not create additional access paths outside policy.** A record appearing in the PAM UI is not sufficient to conclude that onboarding succeeded.

For example, an administrative account added to the vault with the wrong credential cannot support operations. Conversely, a valid credential where an unrelated group has checkout permissions is an access control defect. If a service account has its password changed while a dependent application still holds the old value, onboarding can disrupt the service even though the UI reports success.

After this lesson, learners will be able to:

- Define entry conditions and acceptance criteria for a PAM onboarding flow.
- Design test cases for administrative accounts, service accounts, and resources with potentially colliding names.
- Verify policies, credentials, access permissions, auditing, and target system impact.
- Distinguish configuration errors, connectivity errors, and partial-state failures.
- Compile an evidence package sufficient to decide whether to accept, remediate, or roll back an onboarding batch.

This lesson uses a product-neutral model. The state names, events, and configurations below are illustrative lab conventions; when applied, they must be mapped to the actual capabilities of the deployed PAM system.

## 2. Precisely Identifying the Object Being Onboarded

### 2.1. Resources and Accounts Are Two Distinct Objects

A resource is where special privileges take effect: a server, network device, database, cloud platform, or administrative system. An account is an identity that holds permissions on that resource.

A server may already be registered while its administrative account is not yet managed by the vault. An account may already exist in the credential store without being configured to route through the session broker. When designing test cases, explicitly state which components are in scope.

| Object | Lab Example | What to Verify |
| --- | --- | --- |
| Resource | Server `srv-lab-a` | Correct identifier, environment, endpoint, and connection method |
| Account | `ops-admin` on `srv-lab-a` | Correct target account, account type, and owner |
| Credential | Account password or key | Valid secret, correct version, protected according to policy |
| Policy | Approved access, time-bound | Correct users, groups, actions, duration, and access path |
| Dependencies | Service using account `svc-report-lab` | Identified and paired with an appropriate credential update plan |
| Evidence | Request ID, audit events, connection results | Links the entire sequence of operations to actual outcomes |

Do not use only the login name as the identifying key. Two machines may both have a local account named `ops-admin`. A proper reconciliation must distinguish at least the resource identifier, identity scope, and account identifier provided by the target system.

IP addresses or hostnames can also change. If PAM supports a stable resource identifier, the test case should verify that mapping rather than comparing only display labels.

### 2.2. Discovery Is Not Equivalent to Onboarding

Discovery helps find resources and accounts that may need management. Discovery results may lack an owner, include disabled accounts, or contain objects outside the approved scope.

Therefore, the boundary between the two steps must be tested:

1. Is an account that was discovered but not yet approved granted usage rights in PAM?
2. Does re-running discovery automatically alter policies of already-managed objects?
3. Is an out-of-scope account inadvertently onboarded?
4. Does stale discovery data cause the system to attach a credential to the wrong resource?

A safe workflow can automate many steps, but selection criteria and modification permissions must be explicit. Do not infer that every discovered account must be placed into the vault.

## 3. State Model for Designing Test Cases

The following illustrative state sequence can be used to analyze onboarding:

```text
Propose object
    → Verify identity, owner, and scope
    → Approve
    → Register resource/account
    → Load or set credential
    → Attach policy
    → Verify usability
    → Transition to operational management
```

This sequence does not mandate that a product execute steps in this exact order. Some systems attach policies before loading credentials; some verify connectivity at multiple stages. What must be preserved are the control invariants.

**Invariants** are conditions that must always hold true across the states defined by the organization. For example:

- Before meeting acceptance criteria, the account is not published to regular operational users.
- The credential of object A is not used to connect to object B.
- Adding an account to a management group does not implicitly grant extra privileges on the target machine.
- The person performing onboarding does not automatically gain permission to view the newly loaded secret.
- Both successful and failed operations leave an appropriate audit trail.
- An indeterminate state must be investigated before retrying an operation that may have already changed the credential.

Do not use a single `success=true` flag to replace all criteria. Results can be separated across dimensions:

```text
identity_verified
owner_verified
credential_verified
policy_verified
authorized_access_verified
unauthorized_access_denied
dependency_verified
audit_verified
```

If a dimension is out of scope, clearly record the reason as "not applicable". If it could not be executed, record "not tested", and never mark it as "passed".

## 4. Preparing the Environment, Permissions, and Baseline

### 4.1. Use Test Accounts and Resources with Clear Scope

Start with lab resources or an authorized test environment. Do not test bulk onboarding on production just to see how the system reacts.

A small but purposeful dataset is usually more useful than many identical records:

| Code | Lab Resource/Account | Purpose |
| --- | --- | --- |
| A1 | `srv-lab-a / ops-admin` | Standard administrative flow |
| A2 | `srv-lab-b / ops-admin` | Verify account name collision across different resources |
| A3 | `srv-lab-a / svc-report-lab` | Verify service account and dependencies |
| A4 | `srv-lab-a / disabled-admin-lab` | Verify disabled account handling |
| A5 | Account with an existing PAM record | Verify duplicates and retries |
| A6 | Object with an unverified owner | Verify rejection or quarantine conditions |

Credentials in the dataset must be test secrets. In documentation and reports, use only reference IDs; never insert password values, private keys, or tokens.

For A3, prepare a lab service with a health check and a simple business transaction. A process that is still running does not prove the new credential works, because the process may still be holding an old connection.

### 4.2. Distinguish Test Roles

At a minimum, the following test identities should exist:

- Onboarding requester.
- Policy-authorized approver.
- Connector account executing technical operations on the target.
- Operator granted access to use the account after onboarding.
- User without permissions on the object.
- Audit reader or evidence verifier.

Not every organization requires each role to be a separate human person. However, test cases must specify when separation of duties is required and prove that effective permissions match requirements.

In particular, permission to add an account to the vault does not necessarily include permission to read the secret. Permission to operate a session does not necessarily include permission to export credentials.

### 4.3. Capture Baseline Before Making Changes

A baseline helps distinguish the impact of onboarding from pre-existing state. Record:

- Resource and account identifiers, environment, and enabled/disabled or locked status.
- Business owner and technical custodian.
- Existing groups, roles, and special privileges on the target system.
- Intended PAM policy: who can use it, how, and for how long.
- Current credential management method and whether the credential is changed during onboarding.
- Known dependencies, health checks, and verification transactions.
- Required connection configurations, target machine verification evidence, and audit sources.
- Change request ID, policy version, start time, and recovery plan.

Collect only necessary data. Do not create a "baseline" by exporting the entire vault or saving credentials to a reference file.

For permissions on the target machine, you can store the role list or a sanitized configuration snapshot with secrets stripped. For credentials, store the version ID or appropriate metadata; do not publish password hashes or data that could assist secret guessing.

### 4.4. Lock In Expected Results Beforehand

Several questions must be answered before running tests:

- Does onboarding include an initial credential change or only verification of the current credential?
- Is password checkout allowed, or only session initiation through the broker?
- Is approval required before publishing the account to users?
- By what mechanism are dependencies updated for service accounts?
- Will a verification failure leave the object in a pending state or roll it back?
- What is the acceptable timeout and who is responsible for handling failures?
- Is a disabled account allowed to be registered as a quarantined object?

There is no single answer applicable to every deployment. Test cases must compare against the agreed policy rather than choosing a convenient outcome after observing system behavior.

## 5. Risk-Based Test Case Design

A test case can follow this structure:

```yaml
testId: PAM-ONB-001
title: Onboard lab administrative account
targetRef: ASSET-LAB-A
accountRef: ACCOUNT-LAB-A1
preconditions:
  - Identity and owner verified
  - Test credential is valid
  - Test access policy approved
action:
  - Submit an onboarding request
  - Wait for terminal state within test timeout
  - Verify permissions and access capability per policy
expected:
  - Exactly one resource-account mapping created
  - Credential usable only under approved permissions
  - Unauthorized users are denied
  - Evidence links the request to the outcome
evidence:
  - requestId
  - policyVersion
  - targetVerificationRef
  - auditEventRefs
```

This is a test documentation template, not a configuration schema for a PAM product.

A minimum coverage matrix may include:

| Category | Test Case | Primary Observation |
| --- | --- | --- |
| Standard flow | Onboard A1 with valid inputs | Correct mapping, policy, credential, and audit |
| Identity | Onboard A1 and A2 with same account name | Two accounts are not merged or given the wrong credential |
| Permissions | Unauthorized user submits request or uses account | Denied at the right boundary |
| Input data | Missing owner, wrong platform type, wrong account scope | Rejected or quarantined per rules |
| Credential | Wrong, expired, or unprovisioned credential | Account is not published as ready |
| Connectivity | Target unreachable or target host identity cannot be verified | Clear error, security checks not bypassed |
| Duplicate | Resubmit the same request | Consistent result, no duplicate records or extra changes |
| Concurrency | Two requests simultaneously onboard the same account | Conflict control mechanism works |
| Dependencies | Onboard service account with credential change | Application operates with managed credential |
| Partial failure | Target changed credential but response was lost | Indeterminate state detected and controlled recovery performed |
| Audit | Success, failure, denial, and retry | Traceable, no secret exposure |
| Rollback | Cancel an incomplete onboarding | Proper management state restored, no loss of operational capability |

The matrix helps organize work, but each row still requires its own inputs, execution steps, and pass criteria. "Check permissions" is not a sufficiently specific test case.

## 6. Executing a Successful Onboarding Flow

### 6.1. Step 1 — Verify Request and Identity

Use A1 to submit an onboarding request. Cross-check the resource identifier, account type, owner, and approved scope.

Check whether the system preserves the exact identity fields or auto-fills values that alter their meaning. For example, a local `ops-admin` on the lab machine must not be automatically interpreted as a domain account simply because the two objects share a name.

If the connection uses SSH, TLS, or another target verification mechanism, confirm that target identity verification operates according to the approved configuration. Do not accept "connection succeeded" achieved by disabling host key or certificate verification just to make the test case pass.

Expected result: the request references the correct object and is processed by an authorized role.

### 6.2. Step 2 — Check Connector and Operation Permissions

The connector must have sufficient permissions for the assigned operation, without automatically needing broader permissions simply because the onboarding flow has started.

Determine what the connector is doing:

- Only verifying the provided credential.
- Discovering or reading account attributes.
- Changing the initial credential.
- Updating a dependency.
- Performing reconciliation using a separate authorized identity.

These functions may require different permissions. Test cases should confirm that operations succeed with the approved permission set and fail clearly when required permissions are missing.

A test flow must not elevate the connector to full system-wide administrative privileges and treat that as a fix. If the initial permission set is unsuitable, document the actual permission requirements and route them through the configuration approval process.

### 6.3. Step 3 — Load or Set the Credential

Trace that the credential is loaded into the correct vault or management scope, attached to the right account and access policy.

If policy requires only loading the existing credential, verify that onboarding does not automatically change the password on the target. If policy requires an initial change, verify that the change occurs on the right account and that the vault holds the valid version after the operation.

You do not need to see the secret to verify it. You can use PAM's credential verification mechanism or a controlled test connection, combined with version metadata and target-side evidence.

A "secret saved" message only proves that a value was stored. It does not prove that the value works on the target account.

### 6.4. Step 4 — Verify Policy Before Use

Use an authorized operator to test the exact action allowed by policy. Then use an unauthorized user to test the same action.

For example, if the account may only be used through the session broker:

- The authorized user can create a session via the defined approval flow.
- That user does not automatically gain permission to view or export the credential if policy forbids it.
- Users outside the group cannot initiate a session merely by knowing the account ID.
- Metadata management permissions do not automatically convert into checkout permissions.

If JIT is present, verify that permissions are granted within the approved duration and check behavior after expiration. If JEA is present, verify the permitted command set according to the corresponding configuration. Do not mark these criteria as passed when the test system has not implemented them; state the scope clearly.

### 6.5. Step 5 — Confirm Usability on the Target Machine

An opened session is not enough to prove login occurred as the right object. In the lab, verify using non-secret identity information and an agreed harmless action.

The evidence should answer:

- Which exact resource was connected to?
- Which account is the effective identity on the target?
- Can the permitted action be executed?
- Are out-of-scope actions denied?
- Did the target machine record the corresponding authentication event?

If PAM uses a gateway account or an identity mapping mechanism, both the session-initiating account and the effective account on the target must be verified per design. Do not require these two identities to be identical when the architecture intentionally uses mapping.

### 6.6. Step 6 — Compare Against Baseline and Accept

Compare permissions on the target machine before and after onboarding. Any new role, new group, or account status change must be justified in the approved request.

Next, verify auditing, dependencies, management state, and post-onboarding access paths. Accept only when all mandatory criteria pass.

A sample result:

```text
PAM-ONB-001
Correct resource/account mapping: PASS
Credential usable via approved mechanism: PASS
Operator permissions: PASS
Unauthorized user denied: PASS
Target permissions not expanded out of scope: PASS
Audit fully correlated: PASS
Overall result: PASS
```

Do not infer from this result that every account on the same platform automatically passes. Service accounts, locked accounts, or accounts in a different identity scope still require dedicated test cases.

## 7. Testing Invalid Inputs and Permission Boundaries

### 7.1. Missing or Incorrect Metadata

Try omitting a required owner, assigning the wrong environment, or selecting the wrong account type. The system must reject, request completion, or place the object into quarantine according to policy.

Test cases must inspect data after the error as well. A rejection message in the UI while a usable account is still created in the backend is a defect.

For normalized data, check actual rules. For example, do not assume account names are case-sensitive across all platforms. The goal is to avoid creating wrong mappings when the platform and PAM handle names differently.

### 7.2. Disabled or Locked Accounts

Use A4 to test whether onboarding accidentally re-enables an account or unlocks it out of scope.

Some deployments allow registering a disabled account for inventory purposes while keeping it unusable. Some deployments reject it upfront. Both are acceptable only when matching the agreed policy.

Do not repeatedly test wrong credentials to the point of locking out a shared account. Use lab accounts with bounded attempt counts and clear stop conditions.

### 7.3. Unauthorized Users

Test separately the permissions to submit requests, approve, modify policies, load credentials, and use accounts. Someone authorized at one stage may not be authorized at another.

If an administrative API exists, test the same boundaries using an authorized test client. Hiding a button in the UI does not prove the server enforces authorization checks.

The expected result is that unauthorized requests are denied without side effects. Auditing should reflect the denial with appropriate detail, without leaking credentials or sensitive details to the caller.

### 7.4. Resource or Account Confusion

Use A1 and A2 to verify that identical login names do not lead to unintended sharing of credentials or policies.

Modify a field in a lab request to point to a resource outside the requester's scope. The result must enforce scope checks on the actual target object, not rely solely on general request-creation rights.

A useful test case is verifying that the account reference cannot be swapped after approval to execute onboarding for another object. If the system allows request editing, material changes must be handled through the corresponding approval workflow.

## 8. Testing Partial Failures, Retries, and Concurrency

### 8.1. Distinguishing Definite Failures from Indeterminate Outcomes

In distributed systems, a timeout does not always mean an operation did not occur.

For example:

1. PAM sends an initial credential change request.
2. The target machine executes it successfully.
3. The connection drops before PAM receives confirmation.
4. PAM or the operator sees a timeout.

If you retry by changing the credential again without checking state, the vault and target may drift further apart. Therefore, test cases must observe target-side effects, vault state, and recovery mechanisms.

Simulate this failure only on lab resources that have a recovery plan. Never disconnect a connector serving production just to inject a fault.

| Simulated Failure Point | Risk | What to Verify |
| --- | --- | --- |
| Before creating record | Request hangs or falsely reports success | No object unintentionally becomes ready for use |
| After creating record, before loading credential | Empty record gets published | Object remains in a non-ready state with a handling path |
| After saving credential, before attaching policy | Default permissions are too broad | No usage permissions outside approval |
| After target changed credential, before confirmation | Vault and target may diverge | Detected and has verification/recovery procedure |
| After attaching policy, before completing audit | Missing evidence or false completion | Detection and handling mechanism meets defined audit requirements |
| While updating service dependencies | Application disruption | Identify which dependencies were updated and how to recover |

Not every product supports fault injection at every point. If it cannot be simulated safely, mark the case as not executed and choose another agreed verification method; do not fabricate evidence.

### 8.2. Retries and Idempotency

Idempotency means that resending an equivalent request produces no additional effects beyond what was specified for that request.

In onboarding, test the following scenarios:

- Resubmitting the same request ID while the previous attempt is still running.
- Resubmitting after success when the client did not receive the response.
- Resubmitting after a confirmed failure that did not modify the target machine.
- Submitting a new request for an already-managed account.
- Resubmitting with the same ID but altered material content.

Not all systems are required to return the exact same response code. What must be proved is that no duplicate accounts are created, permissions are not duplicated, and unintended credential changes are not performed.

If the product has an idempotency key, check the key's scope and validity window against the actual contract. Do not assume reusing the same key forever prevents duplicates.

### 8.3. Two Concurrent Requests

Have two test identities submit onboarding requests for the same A5 within a narrow time window.

An acceptable outcome may be that one request succeeds while the other receives an already-exists or in-progress status. Another design might merge requests. Either way, ensure:

- Only one effective management mapping exists for the same object per design.
- Credentials or policies from the two requests are not mixed.
- Owner and approval are not silently overwritten.
- It is explainable which request produced the actual effect.
- Subsequent retries do not create conflicting states.

If the system allows multiple records representing the same account for an architectural reason, the test case must verify the credential coordination mechanism across those records. Do not treat multiple records as a defect based solely on count, nor ignore the risk of two agents independently rotating the same credential.

## 9. Testing Service Accounts During Onboarding

Service accounts require additional checks because they may be in continuous use by applications.

For A3, first list known dependencies: services, scheduled jobs, connection pools, or configurations using the credential. Discovery can assist, but it does not replace confirmation from the application owner.

If onboarding does not change the credential, verify:

- The service continues operating.
- PAM verifies the credential against the right object.
- Rotation schedules or dynamic credential issuance are not triggered outside approved scope.
- New vault permissions do not expose the credential to unrelated groups.

If onboarding includes changing the credential, test the entire transition:

1. Record the running lab service and transaction before the change.
2. Perform onboarding within the agreed test window.
3. Confirm the credential was changed on the right account.
4. Confirm in-scope dependencies received the valid version.
5. Force a new connection or fresh authentication using a safe method of the lab application.
6. Run the verification transaction, check authentication errors, and check service health.
7. Confirm how un-updated or offline dependencies are handled.

Do not use process liveness as the sole evidence. A connection pool holding old connections can hide a credential error until reconnection.

Also, do not assume a dependency failure means the credential must immediately be reverted. Recovery decisions must consider the current version on the target, the state of each dependency, and resynchronization capabilities. Toggling back and forth uncontrollably can make the state harder to determine.

## 10. Checking Access Paths After Onboarding

Onboarding establishes a managed access path, but does not automatically prove all other paths are controlled.

Compare against deployment objectives. If the requirement is only to place the credential into the vault, do not claim all direct access has been eliminated. If routing through the broker is mandatory, there must be evidence that in-scope direct paths have been restricted per design.

Checks may include:

- Whether the old credential remains valid, if a credential change step occurred.
- Whether public keys or other authentication methods still create out-of-policy access paths.
- Whether existing administrative groups were handled according to the request.
- Whether users can use cached credentials after PAM permissions expire.
- Which policy governs sessions already open before onboarding.

Changing a password does not necessarily terminate an open session, revoke every token, or remove a standalone SSH key. Therefore, separate "credential changed" from "all access methods revoked".

In onboarding test cases, inspect and modify only access paths within the approved request. Other paths discovered must be recorded as findings or remediation items, rather than arbitrarily deleting keys or closing user sessions.

## 11. Collecting Evidence Without Exposing Secrets

### 11.1. Linking Requests to Actual Effects

A good evidence package must connect the request, PAM actions, and target-side observations.

Illustrative timeline example:

```text
09:00:00Z  REQ-LAB-001 submitted for ASSET-LAB-A / ACCOUNT-LAB-A1
09:00:04Z  Policy POLICY-LAB-07 approved
09:00:08Z  PAM recorded object mapping
09:00:12Z  Credential verification completed
09:00:18Z  Authorized operator opened test session
09:00:22Z  Target machine confirmed effective identity
09:00:30Z  Unauthorized user denied session initiation
09:00:40Z  Test case ended
```

These timestamps are illustrative only. During execution, use real timestamps, standardize timezones, and record clock skew if present.

If a single correlation ID does not propagate across all systems, use a mapping table connecting the PAM request ID, connector job ID, session ID, and target-side evidence. Do not correlate events solely by proximity in time when multiple concurrent requests exist.

### 11.2. Evidence Content to Retain

Typically retain:

- Test case ID, executor, timestamp, and environment version.
- Object identifiers and change request.
- Policy version, approval result, and roles used.
- Credential verification result via the permitted mechanism.
- Results of authorized access and denied access.
- Before/after comparison of permissions on the target.
- Audit events, error codes, and dependency evidence where applicable.
- Recovery results, final state, and untested criteria.

Do not include passwords, private keys, tokens, session cookies, or clipboard contents containing secrets in reports. If logs accidentally contain secrets, handle them per data protection procedures and rotate the credential if needed; do not merely redact a screenshot while leaving the original log untouched.

The evidence store must have appropriate read permissions and retention periods. Screenshots are useful for illustration, but should be paired with structured records or verifiable audit logs.

## 12. Rollback and Stop Criteria

### 12.1. Rollback Is Not Simply Deleting the PAM Record

If onboarding has not changed anything on the target, rollback may primarily consist of removing temporary permissions and handling the incomplete object.

If the credential was already changed, deleting the vault record before recovery can cause loss of administrative access. If some dependencies were already updated, reverting to the old credential on the target can break the updated dependencies.

Therefore, rollback must be based on actual state:

1. Stop automated agents that might continue modifying the same object, following approved procedures.
2. Determine which operations completed on PAM, the target, and dependencies.
3. Use an authorized recovery path to restore a consistent credential state.
4. Verify required administrative access and application transactions.
5. Revoke temporary permissions, clean up leftover records, and retain evidence per policy.
6. Confirm final state with the resource owner.

Do not restore the old password merely for convenience if policy prohibits reuse or the password may have been exposed. A new, properly synchronized credential may be a more appropriate recovery option.

Removing an object from PAM also does not implicitly authorize deleting the real account on the target machine. Accounts, management records, and audit histories are objects with distinct lifecycles.

### 12.2. Conditions to Immediately Stop a Test Case

Define stop conditions upfront, such as:

- Discovering operations are targeting the wrong resource or wrong environment.
- Permissions on the target expanded beyond the request.
- A credential leaked into logs or collection tools.
- Loss of administrative access or lab service disruption exceeding the agreed threshold.
- Inability to determine the valid credential after a partial failure.
- Another agent is managing the same account and causing conflicts.

When stopping, preserve state and evidence needed for investigation. Do not repeatedly retry changing the credential to "keep trying until it works".

## 13. Evaluating Results and Troubleshooting Common Issues

| Symptom | Possibilities to Check | Verification Direction |
| --- | --- | --- |
| UI reports success but connection fails | Wrong mapping, invalid credential, policy or connectivity not ready | Cross-check identifiers, credential verification results, and target audit |
| User outside group can still open session | Inherited permissions or misassigned policy | Check effective permissions and grant source |
| Fails only on machines with matching account names | Object identification lacks scope | Compare resource, account reference, and identity scope |
| Service still runs but new connections fail | Pool or stale session masks credential error | Force a controlled fresh authentication and verify transaction |
| Retry creates multiple records | Missing duplicate control or request lacks stable ID | Cross-check request IDs and final mapping |
| Timeout after credential change | Execution outcome indeterminate | Verify target and vault state before deciding to retry |
| Onboarding locks out account | Repeated invalid credential checks | Stop retries, compare attempt counts and lockout policy |
| Audit cannot correlate steps | Missing correlation, clock skew, or missing log source | Cross-check job IDs, session IDs, and clock offset |

This table is an investigation guide, not a root-cause conclusion. Every failure requires evidence before changing configuration.

Four outcomes can be used per test case:

- **PASS:** all mandatory in-scope criteria met with evidence.
- **FAIL:** observations prove a criterion was not met.
- **BLOCKED:** unable to execute or observe sufficiently due to missing prerequisites.
- **NOT RUN:** not yet executed.

The overall result must not be PASS if any mandatory case remains FAIL, BLOCKED, or NOT RUN. Non-applicable criteria must be explained and grounded in scope, never used to skip failures.

## 14. Comprehensive Practical Exercise

Scenario: the operations team wants to onboard two local administrative accounts with the same name on two lab machines and one service account into PAM. Operators may open sessions upon approval but must not view passwords. The service account has a lab application that must re-authenticate after a credential change.

Execute in sequence:

1. List the three objects with resource identifiers, account references, and owners.
2. Record the baseline of permissions, account status, access paths, and dependencies.
3. Lock in scope: which account changes credential on first onboarding, which only loads and verifies.
4. Write standard-flow test cases for each account type.
5. Write denial cases for unauthorized users and secret-viewing prohibition cases for session-only users.
6. Write test cases distinguishing the two accounts with the same name.
7. Test resubmitting a successful request and submitting two concurrent requests for the same object.
8. Simulate one partial failure suitable for lab capabilities; record observed state clearly.
9. Verify the application transaction using a controlled fresh authentication.
10. Perform recovery if required by the test case, verify final state, and revoke temporary permissions.
11. Consolidate results with evidence, findings, and untested items.

The final report must answer: which objects are actually managed, who can use them, which credential is valid by version ID, which dependencies were verified, and whether any access paths remain outside the control scope.

Do not record credential values in the answers. If something cannot be determined by evidence, report that gap explicitly rather than inferring from UI messages.

## 15. Key Takeaways

PAM onboarding testing must verify object accuracy, permission accuracy, and post-onboarding operability. The vault having a record, the connector being able to connect, and the application still running are three distinct observations; none of them alone substitutes for the full acceptance criteria.

An effective test suite covers success flows, denied flows, duplicate-named accounts, retries, partial failures, and dependency impacts. Results must be compared against agreed policy, backed by both PAM-side and target-side evidence where appropriate, and paired with a recovery plan grounded in actual state.
