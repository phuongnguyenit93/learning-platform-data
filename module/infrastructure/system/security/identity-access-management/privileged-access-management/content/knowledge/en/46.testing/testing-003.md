# Testing Rotation

## 1. Objectives of Rotation Testing in PAM

**Rotation** is the process of replacing an in-use credential with a new credential while transitioning consumers to the new version and handling the validity of the old version according to policy. In Privileged Access Management (PAM), credentials may include administrative account passwords, service account passwords, SSH keys, or authentication material used to connect to sensitive infrastructure.

**Rotation testing** checks more than whether a job returns a success status. Testing must prove the following conditions:

- The new credential authenticates on the exact target system.
- Authorized applications, jobs, and users can use the new credential.
- The old credential can no longer establish new access after the policy-mandated cutoff.
- Identity permissions remain scoped properly and do not escalate due to the credential change operation.
- Failures, retries, and competing operations do not cause PAM to lose track of which credential is currently valid.
- Traceable evidence exists without exposing secrets.

For example, PAM reports that it changed the password of service account `svc-report-lab`. An application continues operating normally thanks to a pre-existing connection pool. Looking only at the PAM screen and application status, a tester could falsely conclude rotation succeeded. Only when the application opens a fresh connection using a credential fetched via the standard delivery path can the actual transition be verified.

The objective of this lesson is to build repeatable rotation testing that distinguishes genuine success from superficial success and handles indeterminate states.

## 2. Precisely Identifying the Rotation Type

Different credential types do not share the same replacement mechanism. Test cases must follow the target system's mechanism rather than applying a single criterion to every secret type.

| Credential Type | Change to Verify | Common Pitfall |
| --- | --- | --- |
| Administrative account password | New password logs in; old password is rejected at all in-scope auth points | Old admin session stays open, creating false belief old password still logs in |
| Service account password | Target accepts new version; all consumers fetch new version and open fresh connections | Vault updated, but target system or consumer config not updated |
| SSH key | New key provisioned to right identity; old key removed from all relevant authorization sources | Removed from one file while another copy or auth mechanism remains |
| API key | New key accepted with right permissions; old key disabled per overlap policy | Consumer continues using old key while both keys are valid |
| Certificate | New certificate issued, deployed, and accepted with valid trust chain | Renewal succeeded, but endpoint still serves old certificate |
| Short-lived credential | New credential issued with right lease/TTL; old one expires or is revoked per SLA | Issuing new credential is mistaken for having revoked the old one |

For certificates, **renewal** and **key rotation** are not implicitly the same thing: issuing a new certificate may reuse the existing key depending on policy. If the test requires replacing the key as well, corresponding evidence is required.

For time-bound tokens or credentials, when validity ends depends on the authentication mechanism. A credential may only lose validity at expiration if the system lacks immediate revocation. Test results must be checked against actual commitments rather than assuming a "rotate" action always invalidates all old tokens instantly.

### 2.1. Three Common Transition Patterns

**Single active credential replacement:** the target system accepts only one password at a time. After changing on the target, un-updated consumers may hit authentication errors. Tests must measure the disruption window and verify the consumer update mechanism.

**Overlap allowed:** the system may accept both old and new versions during a bounded window. Tests must verify both the coexistence phase and the exact moment the old version is actually disabled.

**Short-lived credential issuance:** consumers receive a fresh credential instead of long-term use of a static one. Tests must cover issuance, expiration, revocation if applicable, and the consumer's ability to refresh authentication material.

If an overlap window is permitted, it must have a defined limit and proof of closure. "The application is already running with the new version" is insufficient if the old version retains indefinite access.

## 3. Establishing the Test Contract Before Execution

Every test needs specific objects, policies, and acceptance criteria. Without these, the same observation may be evaluated differently across runs.

A minimal contract should answer:

1. Which identity and target systems are being rotated?
2. Who or what process initiates rotation?
3. Which consumers are in scope to transition to the new version?
4. Is there overlap, and when is the overlap closure deadline?
5. Does invalidation apply to new logins, existing sessions, or both?
6. Is credential rollback permitted? Who decides?
7. What interruption window and authentication failure count are acceptable?
8. What evidence is mandatory to close the test?

The following example is an **illustrative test specification**, not a configuration schema for a PAM product:

```yaml
testId: ROT-LAB-003
environment: isolated-lab
accountRef: svc-report-lab
targetRefs:
  - report-db-lab
consumerRefs:
  - report-api-lab
  - report-worker-lab
rotationMode: single-active-password
policy:
  maxConsumerConvergenceSeconds: 60
  maxServiceInterruptionSeconds: 10
  maxUnexpectedAuthenticationFailures: 3
  oldCredentialNewLogin: denied-after-target-change
  existingSessions: expire-under-session-policy
  credentialRollback: prohibited
evidence:
  - rotation-operation-events
  - new-credential-fresh-authentication
  - each-consumer-fresh-connection
  - old-credential-denial
  - privilege-scope-check
  - sanitized-service-metrics
```

The numbers in the example are assumptions for a lab environment. They are not standard thresholds for every system. A service handling continuous transactions and a daily batch job have different transition requirements.

If the consumer list is incomplete, the test can only draw conclusions within the defined scope. Do not use the result of one consumer to represent an entire service account.

## 4. Preparing the Environment and Test Data

### 4.1. Use Isolated Test Identities and Targets

Rotation is a change that can break access. The lab environment should have:

- Test accounts with permissions equivalent to the target scope, restricted to lab resources.
- Recoverable target systems and test consumers.
- Initial credentials managed through the proper PAM flow, never hardcoded in documentation or source code.
- A verified independent recovery channel with an assigned owner.
- Log, metric, and test event collection points with synchronized time.
- Known lockout policies to avoid turning a negative test probe into an unintended account lockout.

Do not use break-glass accounts as routine rotation test subjects. If break-glass rotation needs testing, it must be a separate scenario with clear scope and recovery procedures.

### 4.2. Recording the Baseline

Before rotation, record the baseline state:

| Component | Required Baseline | Do Not Store |
| --- | --- | --- |
| Identity | Account reference, enabled/disabled status, permission scope | Password or private key |
| Auth target | Endpoint, realm/domain, relevant nodes/replicas | Connection strings containing secrets |
| PAM/vault | Current version reference, rotation policy, operation reference | Secret contents |
| Consumer | Instances, secret retrieval method, cache TTL, reconnect cycle | Environment variables containing credentials |
| Sessions | Session reference and expiration/revocation mechanism | Session cookies or bearer tokens |
| Service | Error rate, latency, new connection count during baseline | Unredacted requests/responses |

Use a **version reference or non-secret identifier** to distinguish old and new credentials. Do not log self-generated password hashes to "hide" a password; for guessable secrets, hashes still create risk. For certificates or public keys, public fingerprints can be helpful while still complying with organizational logging policy.

### 4.3. Preparing to Test the Old Credential

To prove the old version is rejected, the test harness may need to use it once. The harness must hold the secret via an authorized mechanism, limit its lifetime, and avoid placing it into:

- Command-line arguments that may be captured.
- Debug logs, stack traces, or session recordings.
- Fixture files, CI reports, or screenshots.
- Verbatim test case names, URLs, or headers logged in plaintext.

If policy prohibits retaining the old version, agree on an alternative verification method providing sufficient evidence or explicitly note the test limitation. Do not create a second secret store just for testing.

## 5. State Model and Invariants

Rotation typically spans multiple systems, so all steps cannot be assumed to commit in a single transaction.

A conceptual lifecycle may be:

```text
BASELINED
   |
   v
CANDIDATE_PREPARED
   |
   v
TARGET_CHANGE_REQUESTED
   |
   +-- indeterminate outcome --> RECONCILIATION_REQUIRED
   |
   v
NEW_CREDENTIAL_CONFIRMED
   |
   v
CONSUMERS_CONVERGED
   |
   v
OLD_CREDENTIAL_CLOSED
   |
   v
EVIDENCE_COMPLETE
```

This is a test model; a product is not required to use these state names. In a single-active-password system, the old version may lose validity immediately when the target accepts the new one; `OLD_CREDENTIAL_CLOSED` is then a verification step rather than a separate revocation action.

### 5.1. Invariants to Observe

**Never lose track of the active credential.** When the target has changed but PAM has not finished recording it, the workflow must have durable state and sufficient permissions to reconcile. Do not rely solely on worker memory or a single network response.

**Do not issue unconfirmed secrets as current.** If the design uses a staging area, consumers must not receive a candidate as ready before activation conditions complete. If the product uses a different sequence, testing must prove an equivalent mechanism protects consumers and recoverability.

**No privilege escalation.** Rotation changes authentication material; it must not turn a read-only account into an administrator.

**No two conflicting writers.** A scheduled rotation and an emergency operation must not cause consumers to receive conflicting versions.

**Do not conclude completion without sufficient evidence.** Indeterminate auth outcomes, unconverged consumers, or unclosed overlap windows must be reflected in the state.

### 5.2. Why "Timeout" Does Not Mean "Unchanged"

PAM sends a password change request. The target updates successfully, but the response is lost on the return path. PAM receives a timeout.

In this case, running an uncontrolled retry could create a third credential or overwrite the new state. Testing must verify that the system distinguishes:

- Definite failure before any change.
- Success confirmed by the target.
- Indeterminate outcome requiring reconciliation.

A timeout must never be automatically interpreted as a safe rollback.

## 6. Standard Scenario: Proving Rotation Success

### Step 1 — Verify Baseline with a Fresh Connection

Use the current credential to open a fresh connection to the right lab endpoint. Record the authenticated identity and perform a minimal permitted operation, such as reading a test record.

Also check that an out-of-scope operation is denied if safe and within test design. This serves as the baseline for comparing post-rotation permissions.

### Step 2 — Initiate a Single Operation

Initiate rotation with an operation reference to correlate events from the same run. Record:

- Initiating actor and reason.
- Account, target system, and pre-change version reference.
- Start timestamp and applicable policy.
- Mechanism preventing overlapping runs for the same object.

Do not put credential values into operation references or event names.

### Step 3 — Verify New Credential at the Target

Once the system reports the new version is ready, fetch the credential through the authorized path and perform a **fresh authentication**. Do not reuse sessions, connection pools, or login tokens created before rotation.

Verify:

- Correct target identity, without accidentally falling back to another account.
- Correct endpoint and authentication realm.
- Permitted operations succeed.
- Out-of-scope operations remain denied.
- The new version actually differs from the old version via an authorized verification mechanism.

A version reference change in the vault does not prove the secret on the target changed. The test harness may compare differences in protected memory, returning only a boolean result without exporting secrets or clues to derive them.

### Step 4 — Verify Each Consumer Converges

For each consumer, force it through the application's standard secret-retrieval path and open a fresh connection. Calling the target directly from the test harness only proves the new credential works, not that the application can retrieve it.

For multi-instance applications, test in-scope instance groups and caching mechanisms. A single freshly restarted instance does not represent other instances still holding old caches.

### Step 5 — Check the Old Version Against the Cutoff

Perform a bounded number of negative probes over a fresh connection. After the time when the old version must expire:

- The target must reject the old credential.
- No silent fallback switches to another credential.
- Probes must distinguish authentication rejection from network loss or missing authorization to execute an operation.

A request timeout is not evidence that the old credential has been invalidated.

### Step 6 — Check Sessions and Service Health

If policy permits old sessions to continue until expiration, verify that exact limit. If policy requires terminating old sessions, test the session revocation mechanism separately.

Measure interruption windows, auth errors, and ability to create new connections. Do not rely solely on a health check that reads cache or returns HTTP 200 without reaching the target.

### Step 7 — Finalize Evidence

Conclude PASS only when all mandatory conditions have determinate results. Record non-applicable items with justifications; never turn untested items into PASS.

## 7. Rotation Test Matrix

The matrix below serves as a framework. Each row must be instantiated with the environment's objects, data, execution steps, and expected outcomes.

| Code | Scenario | Primary Evidence | Expected Result |
| --- | --- | --- | --- |
| ROT-01 | Normal rotation | Fresh authentication, version reference, operation log | New version works with correct permissions |
| ROT-02 | Reuse old credential after cutoff | Fresh authentication result from target | Rejected as invalid credential |
| ROT-03 | Consumer holds stale cache | Version used by consumer, reconnect attempts | Consumer converges within limit or logs clear error |
| ROT-04 | New credential violates target policy | Secret-sanitized validation error | Not marked complete; current state remains determinate |
| ROT-05 | Target unreachable before change | Error event, proof of no change | Bounded retries, appropriate state retained |
| ROT-06 | Lost response after target changed | Reconciliation result after timeout | Does not assume failure; re-establishes state |
| ROT-07 | PAM state save fails after target update | Recovery state and recovery attempt | Does not serve old version as valid; reconciliation path exists |
| ROT-08 | Two concurrent rotation requests | Operation ordering, lock/fencing evidence | Old writer cannot overwrite new result |
| ROT-09 | Orchestrator restarts mid-flight | Pre/post-restart state | Controlled resume or recovery |
| ROT-10 | Consumer offline then comes back online | First secret fetch and connection | Uses current version before processing work |
| ROT-11 | Account permissions after rotation | Allowed/forbidden operations | Permissions match baseline |
| ROT-12 | Check all relevant endpoints/replicas | Topology-wide auth probes | No in-scope endpoint accepts old version past cutoff |
| ROT-13 | Loss of audit event delivery | Durable queue or blocking state per design | Mandatory evidence requirements not bypassed |
| ROT-14 | Emergency rotation due to suspected leak | Revocation evidence and session check | Suspected leaked credential is not restored |
| ROT-15 | Consumer uses hardcoded secret in config | Consumer's fresh connection | Misconfiguration detected, not masked by fallback |
| ROT-16 | Retry same operation | Actual change count at target | No side effects beyond idempotency commitment |

Not every row must be run for every credential type. For example, testing overlap of two API keys differs from testing a single active password. Document non-applicable items instead of leaving them blank without explanation.

## 8. Testing Failures and Recoverability

### 8.1. Failure Before Target Change

For example: target management endpoint unreachable or request rejected before updating the credential.

Items to verify:

- Current version remains accurately identified.
- Candidate has not been published as a ready credential.
- Retries are bounded with backoff and do not generate excessive failed logins.
- Alerts go only to the responsible team.
- No success notification merely because a secret was generated in the vault.

Inject the failure at a defined point in the lab, rather than randomly cutting the network and losing track of whether the change reached the target.

### 8.2. Failure After Target Change

This is the more critical scenario: the target accepted the new version, but PAM has not completed updating state or publishing to consumers.

The test must prove the system can:

1. Recognize an in-progress/incomplete operation.
2. Prevent other workers from making conflicting changes.
3. Determine which credential the target accepts via the designed mechanism.
4. Finalize PAM state or transition to a recovery procedure.
5. Retain sufficient evidence explaining timing and decisions.

Do not blindly try both old and new passwords repeatedly on an environment with lockout policies. Reconciliation mechanisms must respect authentication limits and the scope of the rotation admin account's permissions.

### 8.3. Partial Consumer Convergence

Suppose `report-api-lab` uses the new version, while `report-worker-lab` still holds an old cache.

Verify both questions:

- Does the service continue meeting committed operational thresholds?
- Does the system have visibility into unconverged consumers?

If a consumer still uses the old version past the deadline, the test must not PASS simply because API requests still work. Check alerts, cache refresh mechanisms, reconnects, and operation status.

Especially for cron jobs, a test cycle shorter than the job's schedule may miss defects. Trigger an authorized test job or design additional verification points confirming the next run will use the current version.

### 8.4. Roll-Forward and Rollback

**Roll-forward** moves the system to a confirmed new state: finishing publication of the new credential or rotating forward to another credential per procedure.

**Credential rollback** brings the old secret back into effect. This is used only if policy allows and after assessing consumers, permissions, change history, and rotation reason.

When rotation is initiated due to suspected secret exposure, restoring the old version reopens an access path that needed closing. This scenario must verify that the system does not automatically roll back to a suspected compromised secret to improve availability.

If policy prohibits rollback as in the Section 3 example, testing must confirm roll-forward mechanisms and emergency administrative paths work.

## 9. Testing Concurrency, Retries, and Schedulers

### 9.1. Two Operations Targeting the Same Account

Trigger two requests closely together in the lab: one from the scheduler and one from an operator.

Valid designs may reject, queue, or merge the second request. Common criteria are:

- A clear change sequence exists.
- Consumers are not regressed from a newer version to an older version.
- Workers that lose ownership stop committing results.
- No operation reports completion for a credential already superseded by another operation without reflecting that state.

Seeing "a lock exists" is not enough. If Worker A loses its lease and Worker B acquires ownership, a slow Worker A might still return to write results. Verify mechanisms like fencing/version checks or equivalents that genuinely block stale writers at critical write points.

If the target system does not support fencing, the design must provide appropriate orchestration and reconciliation safeguards; testing must not assume the target automatically blocks stale writers.

### 9.2. Retrying the Same Operation

Resend the same operation reference after a recoverable failure. Observe actual target effects and events.

If the API promises idempotency, calling again must not start an unintended independent rotation cycle. If the API lacks this guarantee, the orchestrator must have another mechanism to detect duplicate requests.

Do not assume an `operationId` field in JSON automatically creates idempotency. Behavior must be verified.

### 9.3. Timing and Schedules

For scheduled rotations, check:

- Which time source schedules the job and whether clock skew is handled.
- After downtime, how missed jobs are handled per policy.
- Whether retries overlap with the next scheduled run.
- Whether many accounts rotate simultaneously and cause overload.
- Whether credentials expire before consumers finish transitioning.

Use monotonic intervals to measure duration in the test harness where possible. Timestamps from multiple systems must account for clock skew; do not use two unsynchronized clocks to claim an SLA was missed by a few milliseconds.

## 10. Designing the Test Harness and Oracle

An **oracle** is the basis for deciding whether an outcome is right or wrong. In rotation testing, PAM's "Success" screen is one event source, not the sole oracle.

A harness should combine at least three perspectives:

| Perspective | Questions Answered |
| --- | --- |
| PAM control plane | Which states did the operation traverse, and which version was published? |
| Actual authentication at target | Do new/old credentials open fresh connections? |
| Consumers and services | How do applications actually fetch secrets and process work? |

The pseudocode below illustrates test organization. Functions are conceptual adapters requiring environment-specific implementation; this is not an off-the-shelf API:

```text
baseline = captureSanitizedBaseline(accountRef, targets, consumers)
oldHandle = obtainRestrictedEphemeralHandle(currentVersionRef)

operation = startRotation(accountRef, uniqueOperationRef)

outcome = waitForKnownOutcome(operation, boundedDeadline)
if outcome == UNKNOWN:
    recordInconclusive("reconciliation required")
    invokeApprovedReconciliation(operation)
    stopWithoutPassing()

if outcome == FAILED:
    verifyFailureStateAgainstContract(operation, baseline)
    stopWithFailureEvidence()

newHandle = obtainRestrictedEphemeralHandle(publishedVersionRef)

assert protectedComparisonShowsChange(oldHandle, newHandle)

for each target in inScopeAuthenticationTargets:
    assert freshAuthentication(target, newHandle) == AUTHENTICATED
    assert authenticatedPrincipal(target) == expectedPrincipal
    assert allowedReadProbe(target) == ALLOWED
    assert safeForbiddenProbe(target) == DENIED

for each consumer in inScopeConsumers:
    result = consumerReconnectThroughNormalSecretPath(consumer)
    assert result.usedCurrentVersion
    assert result.expectedWorkSucceeded

waitUntilPolicyRequiresOldCredentialClosed(boundedDeadline)

for each target in inScopeAuthenticationTargets:
    assert freshAuthentication(target, oldHandle) == CREDENTIAL_REJECTED

assert sessionBehaviorMatchesPolicy()
assert operationalMetricsWithinContract()
assert mandatoryEvidenceIsComplete()

releaseHandlesAndRemovePermittedEphemeralArtifacts()
markPass()
```

An actual harness needs cleanup blocks that always run on assertion failures or timeouts. Stopping a test must not leave behind secret handles, test sessions, or fault injections.

### 10.1. Standardizing Authentication Results

Do not lump every error into "denied". An adapter can return:

- `AUTHENTICATED`: authentication succeeded with verified identity.
- `CREDENTIAL_REJECTED`: target returned a clear invalid-credential signal.
- `AUTHENTICATED_BUT_NOT_AUTHORIZED`: logged in, but operation lacks permission.
- `ACCOUNT_LOCKED_OR_DISABLED`: account is locked or disabled.
- `UNREACHABLE`: cannot reach target.
- `UNKNOWN`: insufficient information to classify.

If the old version is rejected because the entire account was disabled, normal rotation has not been proven successful, as the new version might be unusable too. Verify usability of the new version and the rejection reason of the old version together.

### 10.2. Avoiding Self-Fulfilling Tests

If a mock always returns the new credential when queried, the test only proves the harness reads the mock properly. It does not prove the target received the secret.

Test doubles may be used to test orchestrator logic, followed by integration tests in the lab verifying the contract against real targets, caches, sessions, and consumers. Never substitute unit test results for end-to-end integration results.

## 11. Evidence and PASS/FAIL Criteria

A secret-sanitized test event might look like:

```json
{
  "testId": "ROT-LAB-003",
  "operationRef": "rotation-lab-run-024",
  "accountRef": "svc-report-lab",
  "targetRef": "report-db-lab",
  "phase": "OLD_CREDENTIAL_NEW_AUTH",
  "credentialVersionRef": "version-before-run",
  "result": "CREDENTIAL_REJECTED",
  "reason": "TARGET_CONFIRMED_INVALID_CREDENTIAL",
  "evidenceRef": "restricted-evidence/run-024/probe-07"
}
```

These values are illustrative data. Reports must not contain passwords, private keys, tokens, raw authorization headers, or unfiltered request dumps.

### 11.1. Conclusion Criteria

**PASS** when all mandatory contract conditions are proven: new version works, consumers converge, old version expires on schedule, sessions follow policy, permissions do not escalate, and evidence is complete.

**FAIL** when a condition is violated: old version still logs in past cutoff, consumer fails to reconnect, repeated operation creates changes outside contract, or secrets leak in test output.

**INCONCLUSIVE/BLOCKED** when grounds for decision are lacking: lost connection to target, missing telemetry, undefined topology, or change outcome unreconciled. This status must never be counted as PASS.

In fault-injection scenarios, a rotation operation reporting failure may be the right behavior. The test case PASSES only if the system handles the failure per contract, preserves recoverability, and provides adequate evidence.

### 11.2. Timestamps to Measure

- From initiation to target confirming the new credential.
- From new version publication to each consumer converging.
- Duration during which the service cannot create new jobs or connections.
- From old credential closure deadline to verified rejection.
- Time to detect and recover an incomplete operation.

If polling periodically, the time when the old credential is observed rejected indicates only a bound limited by polling resolution. Do not report higher precision than actual evidence supports.

## 12. Practical Scenario: Reporting Account Across Two Consumers

### 12.1. Context

Account `svc-report-lab` has read-only access to reporting datasets in a lab database. Two consumers use this account:

- `report-api-lab` maintains a connection pool.
- `report-worker-lab` fetches the secret at startup and runs scheduled tasks.

The target accepts only one password at a time. Policy prohibits restoring the old password. Authenticated sessions are handled under a separate session policy.

### 12.2. First Run

PAM changes the password at the target and publishes the new version successfully. The API continues returning data. The worker has not reached its run time, so no error appears.

Stopping here leaves the conclusion "rotation caused no service disruption" unsubstantiated.

Continue testing:

1. Force the API to open a fresh lab connection through the application's secret-fetching flow.
2. Trigger an authorized test job on the worker.
3. Record the version reference each consumer receives via sanitized telemetry.
4. Attempt a fresh login with the old version.
5. Verify out-of-scope write operations remain denied with the new version.

Result: the API fetches the new version and connects successfully. The worker continues using its startup-cached secret, so its fresh connection fails. The old version is rejected by the target.

**Conclusion:** the target update has evidence, but end-to-end rotation testing FAILS because the worker did not converge within the limit. A successful PAM event does not substitute for consumer requirements.

### 12.3. Run After Fixing the Consumer

The consumer is updated to refresh secrets via the application's designed mechanism. In the subsequent test run, both the API and worker open fresh connections using the current version; the old version is rejected; read permissions remain unchanged.

Only then test additional cases:

- Worker offline during rotation, then coming back online.
- Target changed, but response to PAM lost.
- Two nearly simultaneous rotation commands.
- Orchestrator restarts before closing the operation.

Each run must have its own operation reference and baseline. Do not mix credentials or results across runs to explain a PASS result.

## 13. Common Mistakes When Testing Rotation

| Incorrect Test Approach | Why Insufficient | Proper Verification |
| --- | --- | --- |
| Checking only secret version in vault | Vault and target may diverge | Fresh authentication at target |
| Reusing old connection pool | Does not authenticate with new version | Open fresh controlled connection |
| Testing only new credential | Does not prove old version lost validity | Negative test old version after cutoff |
| Treating timeout as credential rejection | Could be network fault or overloaded target | Classify authentication results |
| Checking only one endpoint | Replicas or other auth paths may be stale | Check topology in scope |
| Restarting only one instance | Remaining instances may hold old cache | Verify consumer convergence mechanism |
| Skipping permission checks | New credential might map to wrong identity or role | Verify identity and allowed/forbidden operations |
| Unbounded retries | Can lock out account or cause extra changes | Operation-scoped retries with clear limits |
| Auto-rolling back old secret on failure | May restore a suspected leaked credential | Follow defined recovery policy |
| Enabling full debug logging for evidence | Can expose credentials via logs | Collect secret-sanitized events |

A good test must expose the difference between "secret changed in one place" and "credential lifecycle completed according to policy".

## 14. Self-Check Exercises

### Exercise 1 — PAM Reports Success, Application Still Runs

An application uses a connection pool and has made no fresh connections since before rotation. Identify the missing evidence.

**Hint:** verify fresh authentication with the new version, consumer traversing the proper secret-fetching path, old version rejection after cutoff, and session behavior per policy. Old pool liveness only proves earlier sessions remain alive.

### Exercise 2 — Lost Response After Change Request

PAM times out after sending a password change request. Decide whether an independent request may be run immediately.

**Hint:** there is no basis to conclude the target did not change. Transition the operation into a reconciliation-required state, check idempotency design and recovery mechanisms before making further changes.

### Exercise 3 — Overlap Does Not Close

The new key works and all consumers have transitioned, yet the old key still calls the API after the overlap deadline.

**Conclusion to explain:** test FAILS because the old credential closure condition is violated, even though availability is fine.

### Exercise 4 — New Credential Logs In with Extra Permissions

Before rotation, the account could only read lab data; after rotation, it can write to the same dataset.

**Conclusion to explain:** fresh authentication capability is not enough. The test must FAIL due to out-of-contract privilege escalation and requires investigating misassigned identities or permission configuration changes.

### Exercise 5 — Design a Repeatable Failure Case

Choose a failure point after the target changed the credential but before PAM finalized state. Write:

1. Baseline and lab environment safety conditions.
2. How to inject the failure at the exact chosen point.
3. Observable states.
4. Evidence proving the reconciliation mechanism.
5. PASS criteria for the recovery test case.
6. Cleanup and confirmation that the system returns to a known state.

The answer must describe both what the system must do and how the tester observes it. A single line "retry succeeded" does not prove the system did not lose track of the active credential, issue the wrong version, or restore a secret that needed revocation.
