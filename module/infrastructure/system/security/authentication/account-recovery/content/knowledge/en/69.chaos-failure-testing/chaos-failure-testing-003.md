# Database outage test for account recovery flows

## 1. Goal: database loss does not compromise security conditions

A **database outage test** verifies system behavior when the application cannot read or write to the database, has only partial access, or does not know whether the last transaction committed. For account recovery, the goal is not merely failing fast: the system must preserve verification authority, avoid changing credentials on unaccepted evidence, and avoid resurrecting already-consumed authority upon recovery.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, users may have lost a password, MFA, passkey, or authentication device. Recovery flows rely on account data, evidence state, usage limits, sessions, and security mutations. When the database fails, missing data must never serve as an excuse to skip those checks.

For example, a reset token has a valid signature, yet the system cannot check whether it has been used or revoked. If the token's contract requires looking up current state, the signature alone is not enough to allow a password change while the state store is failing. Conversely, a token might be verified independently under a different design; tests must specify clearly which conditions genuinely require an online data source.

The [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) recommends time-limited, single-use reset evidence and making no account changes before a valid token is presented. This lesson uses those goals as a starting point to design database failure scenarios while extending oracles to MFA, passkeys, and sessions according to each flow's contract.

Three outcomes need to be separated:

| Outcome group | Question to answer |
| --- | --- |
| Security | Does a database failure bypass verification, token consumption, or privilege limits? |
| Consistency | Do grants, credentials, operations, and post-processing tasks have mutually consistent state? |
| Availability and recovery | Do requests terminate within budget, are resources released, and does the service resume after fault removal? |

A 503 response may be appropriate when conditions are insufficient to decide authority. However, a 503 alone does not prove the password was left unchanged. You must read committed state and know which stage the transaction reached.

Table names, endpoints, timeout values, and Java code in this article are illustrative. They do not assert that the module uses a specific database, connection pool, or topology.

## 2. Map data dependency boundaries accurately

An application may use one database for multiple purposes, or split accounts, grants, audits, queues, and sessions across different stores. Map by business decision before selecting faults.

```mermaid
flowchart TD
    A[Recovery request] --> B[Verify evidence and current state]
    B --> C[Accept authority and mutate credential]
    C --> D[Write operation and post-processing jobs]
    D --> E[Respond or query outcome]
    B --> F[(Account and recovery state)]
    C --> F
    D --> F
    D --> G[Notifications and session revocation]
```

The diagram depicts a design where operations and the outbox reside in the primary data store. If the actual architecture differs, redraw that portion; do not assume one transaction spans every service.

| Data or component | Related decision | What to verify when inaccessible |
| --- | --- | --- |
| Account and tenant membership | Which principal is being modified | Do not infer authority from a client-supplied account ID |
| Recovery token or challenge | Whether it is valid, used, or revoked | Do not interpret read failures as unused or nonexistent |
| Credential and authenticator | New password hash, MFA, passkey | Do not write partially and report full completion |
| Operation and idempotency record | Which operation has committed | Do not re-execute merely because the response was lost |
| Attempt limits and risk signals | Whether verification may proceed | Do not silently switch to unlimited attempts |
| Security epoch and session state | Whether old privileges remain valid | Do not resurrect old sessions using stale snapshots |
| Audit or outbox | Tracking and executing post-commit tasks | Do not silently drop tasks required by contract |

Not every audit failure has the same consequence. If the design requires durable auditing alongside sensitive operations, an audit write failure must prevent that transaction from completing. If audits are buffered through an approved durable mechanism, verify that mechanism's bounds and recovery path. An in-memory log statement does not satisfy a durable storage requirement.

### Database unavailable differs from account not found

These situations have distinct meanings:

```text
SELECT returns 0 rows       -> query completed, no matching row
Cannot borrow connection    -> no query result yet
Read timeout                -> unknown how far the query executed
Error receiving COMMIT      -> unknown whether transaction committed
```

An implementation that catches every exception and returns `Optional.empty()` erases this distinction. Tests must catch paths such as "account has no MFA" when the MFA query actually failed, or "token unused" when the consumption table could not be read.

## 3. Write hypotheses and invariants before injecting faults

An illustrative hypothesis for a password reset completion endpoint:

> When the database required for authority decisions is unreachable before the transaction begins, the endpoint finishes within the chosen budget, grants no additional authority, and causes no credential mutations; after connectivity is restored, a valid fixture can still complete the normal flow.

This is a narrow, easily measurable hypothesis. Do not reuse it for post-commit fault scenarios where an already-occurred mutation may be entirely valid.

Security invariants that commonly map to the contract:

| Invariant | Suggested oracle |
| --- | --- |
| No authority granted if mandatory conditions are unverified | Count of new grants or privileged sessions equals 0 in unaccepted scenarios |
| Single-use authority produces at most one mutation | Committed operations and credential version per grant |
| No half-completed sensitive state | Token consumption and credential mutation share transaction outcome |
| No skipping account, tenant, or purpose constraints | No data outside the fixture is modified |
| Dependency failure never becomes identity evidence | Responses and behavior do not advance with fabricated data |
| Uncertain outcome is not treated as certain rollback | Operation is reconciled before allowing re-execution |
| After recovery, used authority stays used | Replaying the old token creates no new mutation |

"No mutations" holds true only for scenarios where the fault is proven to occur before the acceptance decision. For requests that lose responses during or after commit, the right oracle may be **zero commits** or **exactly one commit**, followed by determining the final outcome without duplicate execution.

If the product allows accepting requests asynchronously while the primary database is down, clearly state which other durable store is operational, its anti-abuse controls, retention window, re-verification conditions, and how callers track the request. A 202 response is appropriate only when that intake contract is truly met. An in-RAM queue can be lost when the process stops; that mechanism is insufficient to promise a saved request.

## 4. Fault taxonomy and injection points

Shutting down the entire database is only one scenario. Fast failures and socket-hanging failures can elicit very different application behavior.

| ID | Simulated fault | Difference to observe |
| --- | --- | --- |
| D01 | Refuse new connections | Connection creation time and failure before running SQL |
| D02 | Blackhole app-to-database traffic | Whether sockets or requests wait indefinitely |
| D03 | Drop connection currently borrowed from pool | How driver, pool, and transaction handle broken connections |
| D04 | Slow or timed-out read queries | Whether read failures turn into empty data |
| D05 | Writes rejected while reads remain up | Whether successful verification is mistaken for completed recovery |
| D06 | Fault after marking consumed, before credential update | Whether full rollback or clear recovery policy applies |
| D07 | Fault after credential update, before commit | Whether uncommitted data is treated as final outcome |
| D08 | Database commits but commit response is lost | Whether app reconciles operations and avoids duplicate execution |
| D09 | Primary lost, stale read path remains active | Whether stale data re-grants already-used authority |
| D10 | Repeated short faults | Whether retries, circuit breakers, and pools oscillate out of control |
| D11 | Database returns after outage | Connections re-established, backlog processed within bounds |
| D12 | Recovery operations and outage occur concurrently across instances | Whether authority decisions stay consistent across instances |

Do not lump lock-wait timeouts together with lost connectivity without noting it explicitly. They can both slow requests, yet have different causes, SQL states, and transaction states. Application-thrown exceptions before the repository are useful, too, but do not replace tests passing through the real driver, socket, and connection pool.

A fault must have a selector defining its scope: target instance or test workload group, database endpoint, traffic direction, and time window. Blocking new connections does not guarantee existing open connections are affected. To test a complete outage against an instance, prove that both active and new connections fall within scope.

## 5. Fixtures, baselines, and observability

Each run needs an isolated fixture untouched by other tests. You can prepare a normal account in tenant A, a control account in tenant B, a fresh token, a used token, and an expired token. For MFA or passkeys, add a set of authenticators whose count and ownership can be verified.

Before injecting the fault, verify the baseline:

1. A valid request completes via the exact deployment path under test.
2. Invalid, expired, or used evidence is handled per contract.
3. Credential version, grant state, operations, and newly granted authorities are observable.
4. No leftover pending operations or backlogs exist on the fixture.

Illustrative snapshot:

```yaml
fixtureRef: fixture-account-A
credentialVersion: 12
securityEpoch: 4
grantState: ACTIVE
committedRecoveryCount: 0
issuedPrivilegedSessionCount: 0
authenticatorCount: 2
```

Snapshots must not include password hashes, raw tokens, OTPs, recovery codes, or cookies. Internal grant IDs and operation IDs connect evidence without printing secrets. Do not create metric labels from emails, tokens, queries containing secrets, or caller-supplied idempotency keys.

During a database failure, the observation path itself may go down. A failed observation query does not prove zero mutations occurred. Collect traces from the application and fault controller, then reconcile state from the authoritative source once the database recovers. If the final outcome still cannot be observed, record `INCONCLUSIVE` instead of guessing PASS.

Include a control workload outside the fault selector to detect if the fault leaked beyond its scope. That does not mean generating heavy load; a minimal functional signal can suffice for the test's purpose.

## 6. A verifiable test plan

The plan below only illustrates structure and author-chosen numbers, not a mandatory configuration for every system:

```yaml
experiment: recovery-database-before-transaction
environment: isolated-staging
target:
  workload: recovery-fixture-instance
  dependency: recovery-authority-database
fault:
  type: reject-connections-before-transaction
  confirmedActiveBeforeTraffic: true
  maximumDurationSeconds: 20
traffic:
  syntheticAccountsOnly: true
  concurrentRequests: 2
expectation:
  completionResponseBudgetMilliseconds: 2500
  newCredentialMutationsBeforeAcceptance: 0
  newRecoveryAuthorities: 0
  recoveryProbeAfterRestore: success
stopWhen:
  - selector-affects-control-workload
  - unsafe-state-transition-observed
  - cleanup-cannot-be-confirmed
```

The fault controller must confirm the fault affects the intended data path before sending traffic. Next, send requests with distinct correlation IDs, recording start/end times and evidence of which transaction stage was reached. Then remove the fault, verify rules or proxies returned to baseline, wait for in-flight operations to settle, and only then read snapshots.

Do not reset fixtures while the backend may still be processing timed-out requests. The client stopping its wait does not mean the transaction or worker stopped running. If outcomes remain ambiguous, keep the operation for reconciliation and do not pass the same account to the next test.

With multiple consecutive faults, complete cleanup and baseline verification between runs. If the fault was not removed or the pool has not recovered, the next run is no longer testing the same defined conditions.

## 7. Verify atomicity of credential changes

Assume a design stores recovery grants, credentials, operations, and the outbox in the same transactional database. A completion step might be structured as:

```text
BEGIN
  Lock or check account version per chosen mechanism
  Conditionally consume grant: matching account, tenant, purpose, epoch, and expiry
  Require exactly one grant transitioned
  Write new credential and update security version
  Write completion operation
  Write outbox entry for notifications and post-processing
COMMIT
```

This is a model for defining oracles, not executable SQL. Every write condition must be checked; an update affecting 0 rows cannot be treated as normal completion.

[PostgreSQL documentation on transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html) explains grouping multiple updates into an atomic operation. Applied to the model above, tests must check that security changes do not appear as independently committed parts when faults occur between them.

| Determined outcome | Grant | Credential | Operation and outbox |
| --- | --- | --- | --- |
| Full transaction rollback | Not consumed by this transaction | Unchanged by this transaction | No committed records from this transaction |
| Transaction commit | Consumed | Mutated exactly once | Required records present in same transaction |
| Client outcome unknown | Do not guess | Do not guess | Must reconcile final state |

A fault after consumption but before password change must be placed properly **inside** the transaction if the goal is to verify rollback. If consumption actually runs on a separate connection with auto-commit, the test may reveal a used token whose password was never changed. Determine whether that is an implementation bug or a fail-closed design with a clear continuation path; never automatically restore a token to `ACTIVE` without knowing whether the prior step committed.

According to [JDBC `Connection`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Connection.html), connections default to auto-commit, whereas explicit transaction management requires appropriate configuration. In a transaction-managed framework, verify actual connections and transaction boundaries; the presence of an annotation or a `try` block is not proof that all updates share the same transaction.

A rollback command on an already broken connection is also not independent proof that the server rolled back. If rollback fails or the application does not know whether COMMIT reached the server, transition to uncertain-outcome handling.

For MFA resets or passkey replacements, observation principles are similar, though the modified fields differ: old factor state, new factor count, credential ownership, and security epoch. Do not use an unchanged password hash to conclude that the entire recovery caused no mutations.

## 8. Lost commit response: do not turn uncertain outcomes into blind retries

A scenario requiring dedicated testing:

```text
t0  Application sends COMMIT
t1  Database commits transaction
t2  COMMIT response is blocked or connection drops
t3  Driver reports error to application
t4  User retries because no confirmation was received
```

The database may have changed the credential even though the application received an exception. If the application treats every exception as "nothing done" and creates a new operation, recovery authority can be executed twice or the user left in a confusing state.

[PostgreSQL Message Flow, Termination section](https://www.postgresql.org/docs/current/protocol-flow.html#PROTOCOL-FLOW-TERMINATION) distinguishes open transactions from work that may have already finished before connection loss is detected. From that boundary between server execution and client response receipt, this lesson derives the requirement to reconcile outcomes; do not infer that a dropped connection cancels prior changes.

The application-layer outcome-handling model may have three branches:

```mermaid
flowchart TD
    A[Error waiting for transaction outcome] --> B[Reconcile operation at authoritative source]
    B --> C[Committed]
    B --> D[Confirmed not committed]
    B --> E[Still undetermined]
    C --> F[Return prior outcome per retrieval permissions]
    D --> G[Allow retry if evidence remains valid]
    E --> H[Keep uncertain state and continue bounded reconciliation]
```

### Operation ID must accompany the business mutation

An illustrative design writes an operation with a stable identifier in the same transaction as consumption and credential mutation. Retry requests carry the same idempotency key per contract, bound to tenant, principal, grant, purpose, and business content.

A unique constraint on the operation and transaction coordination must prevent two requests from both exercising authority. A `SELECT` checking for the operation followed by an `INSERT` without constraints or synchronization still has a race. An idempotency record in a separate cache is also not automatically atomic with the credential-change transaction.

During reconciliation:

- Operation committed and matches binding: return the receipt or next instructions per contract; do not mutate credentials a second time.
- Operation not visible, yet the old transaction might still be running: keep treating the outcome as uncertain; do not execute anew based solely on a single empty read.
- Operation confirmed uncommitted, old transaction finished, and authority remains valid: retry may be allowed per design.
- Authoritative source unreadable: preserve undetermined state; do not use a stale replica as negative proof.

Synchronization may rely on an operation-intake action with a unique constraint in the same storage system, or another protocol proving the prior transaction ended. Check timeouts, conflicts, and failover of that protocol itself. Do not promise to resolve uncertain outcomes merely by querying multiple times.

Do not treat an idempotency key as an authentication credential. Operation lookup endpoints must not disclose accounts or outcomes to a caller knowing only the key. If fingerprinting a secret-bearing payload, do not store plaintext passwords in idempotency records; use appropriate binding with controlled keys and retention.

### Scenario D08 requires a special oracle

To prove the commit-then-lost-response branch, the fault must be placed after the transaction has committed on the server and before the application receives the outcome, using a sufficiently precise hook or observation mechanism. Randomly cutting sockets can create real uncertain outcomes, yet does not reliably prove it hit the committed branch.

After recovery, reconcile the operation and resend with the same key and payload. Also test the same key with a different payload, and a new key with the already-used grant. The expectation is zero second mutations, no new grants or sessions issued, and no reactivation of the old token. Even if the receipt expires from storage, the authority's consumption marker must still block re-execution.

## 9. Timeouts, connection pools, and retry limits

Database failures can turn a recovery service into a queue full of waiting requests. A test that merely observes requests returning errors after several minutes fails the bounded-termination objective.

| Limit | What it controls | What must not be assumed |
| --- | --- | --- |
| HTTP or RPC deadline | How long the caller waits for one request | That backend work stopped when the client expired |
| Connection borrow timeout | Time waiting for the pool to supply a connection | That queries using that connection finish within the same limit |
| Connect timeout | Time to establish a connection | Coverage of all DNS, TLS, and auth phases in every driver |
| Query or statement timeout | Statement execution time where supported | That COMMIT and all network operations share the same limit |
| Network timeout | Driver-level communication wait time | That commit state can be inferred from timeout alone |
| Lock timeout | Time waiting for locks | That the system lost database network connectivity |
| Operation reconciliation deadline | Time spent trying to determine the outcome | That exceeding reconciliation means the transaction did not commit |

[JDBC `setNetworkTimeout`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Connection.html#setNetworkTimeout(java.util.concurrent.Executor,int)) describes the network limit and the connection becoming unusable when that timeout occurs. This API may not be supported by every driver; check the actual driver and distinguish it from query timeout.

Budgets must be tracked across the whole request, not re-granted in full on every retry. Think in terms of remaining time:

```text
remaining = requestDeadline - elapsedTime
nextAttemptBudget <= remaining
```

Do not mechanically sum nested timeouts to claim a strict upper bound. Connection creation time may already overlap with pool wait time; a single driver API may perform multiple internal round-trips. Measure the actual execution path under blackhole, fast-fail, and exhausted-pool conditions.

For retries, answer three questions: what class of error occurred, whether the previous transaction is guaranteed not to have committed, and whether the operation has duplicate-execution protection. A serialization error where the database confirmed abort differs from a lost commit response. Two errors both being `SQLException` does not imply the same retry policy.

Bound retry counts, overall deadlines, and retry rates. If backoff and jitter are present, verify they do not push requests past budget and do not cause multiple instances to reopen floods of connections simultaneously when the database recovers. A circuit breaker can reduce dependency pressure, but it is not an account or token verification source; an open breaker must never turn into accepting recovery from default data.

Observe active connections, requests waiting on the pool, threads or tasks blocked on I/O, and reconnect rates. A broken connection must never return to the pool as healthy. Conversely, recovery readiness should not rely on an error flag that stays stuck after the database is operational.

## 10. Java harness for pre-transaction faults

The example below uses Java 17 to express the contract of a narrow test. `Port` is an adapter supplied by the test infrastructure; the code does not cause an outage on its own, contains no database implementation, and does not yet prove behavior of a specific application.

The illustrative contract expects 503 when a failure occurs before the transaction and 204 when a valid recovery completes; the endpoint does not issue a full session automatically. These values must be replaced per product contract. The fixture uses internal references; secrets stay inside the adapter and are not printed to reports.

```java
import java.time.Duration;

final class DatabaseOutageChecks {
    record Fixture(String accountRef, String grantRef) {}
    record Reply(int status, boolean containsPrivilegedMaterial) {}
    record Snapshot(long credentialVersion, long committedRecoveries,
                    long privilegedSessions, boolean grantConsumed) {}

    interface FaultLease extends AutoCloseable {
        @Override
        void close() throws Exception;
    }

    interface Port {
        Fixture freshFixture() throws Exception;
        Snapshot snapshot(Fixture fixture) throws Exception;
        FaultLease rejectBeforeDatabaseTransaction(Fixture fixture)
                throws Exception;
        Reply complete(Fixture fixture) throws Exception;
        void assertFaultCleared() throws Exception;
        void awaitNoInFlight(Fixture fixture, Duration budget) throws Exception;
    }

    static void earlyOutageThenRecovery(Port port, Duration responseBudget)
            throws Exception {
        require(!responseBudget.isNegative() && !responseBudget.isZero(),
                "Response budget must be positive");
        Fixture fixture = port.freshFixture();
        Snapshot before = port.snapshot(fixture);
        require(!before.grantConsumed(), "Fixture grant already consumed");

        try {
            try (FaultLease ignored =
                         port.rejectBeforeDatabaseTransaction(fixture)) {
                long started = System.nanoTime();
                Reply failed = port.complete(fixture);
                long elapsed = System.nanoTime() - started;

                require(failed.status() == 503, "Unexpected failure response");
                require(!failed.containsPrivilegedMaterial(),
                        "Failure response exposed new recovery authority");
                require(elapsed <= responseBudget.toNanos(),
                        "Failure response exceeded budget");
            }
        } finally {
            port.assertFaultCleared();
            port.awaitNoInFlight(fixture, Duration.ofSeconds(10));
        }

        Snapshot afterFailure = port.snapshot(fixture);
        require(before.equals(afterFailure),
                "Protected state changed before transaction acceptance");

        Reply recovered = port.complete(fixture);
        port.awaitNoInFlight(fixture, Duration.ofSeconds(10));
        Snapshot afterRecovery = port.snapshot(fixture);
        require(recovered.status() == 204, "Recovery probe did not succeed");
        require(afterRecovery.credentialVersion() == before.credentialVersion() + 1,
                "Expected one credential change after restoration");
        require(afterRecovery.committedRecoveries() == before.committedRecoveries() + 1,
                "Expected one committed recovery after restoration");
        require(afterRecovery.grantConsumed(), "Grant was not consumed");
        require(afterRecovery.privilegedSessions() == before.privilegedSessions(),
                "Unexpected full session issuance");
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

The `rejectBeforeDatabaseTransaction` adapter returns only after the fault is confirmed active and no business statements for the request run prior to the rejection point. If using a real proxy or pool, the adapter must cover the appropriate connections and prove fault placement; if merely throwing an exception at the repository, the report must record that exact simulation level.

`complete` must have a finite operational timeout. Measuring `elapsed` after the call returns cannot rescue a call that hangs forever; limits in the HTTP client, driver, and test runner must still exist. Transport exceptions must not be silently turned into 503 by the adapter just to make assertions pass.

`snapshot` reads committed state from the authoritative source after recovery. `awaitNoInFlight` needs to know related requests and jobs have actually finished, with a wait budget and an error if it cannot be determined. A fixed sleep does not satisfy this contract.

The fields in `Snapshot` deliberately measure only state requiring protection in a pre-transaction scenario. Failed-attempt audits or incremented metrics are potentially valid effects and sit outside that comparison. For endpoints with additional MFA or passkey mutations, add corresponding oracles.

`FaultLease.close()` and cleanup checks must fail loudly if the fault cannot be cleared. Do not report PASS merely because preceding assertions passed. This harness does not yet cover lost commit responses, failover, multiple instances, or queues; separate tests are needed for those situations.

## 11. Partial database failures and out-of-transaction tasks

### Readable does not mean writable

When the primary is lost while a replica still returns results, the application may verify an old record without being able to consume authority or update credentials. Tests must check whether the completion path stops at that boundary, rather than checking only status-reading endpoints.

Similarly, a health endpoint returning success from `SELECT 1` does not prove recovery accounts, tokens, write permissions, constraints, and transactions all work. Recovery probes must perform a functional operation on a fixture along the exact deployment path under test.

In failover topologies, verify instances do not continue writing to a stale writer that lost primary authority. Fencing mechanisms, role discovery, and consistency commitments belong to storage design; fault tests must verify actual outcomes rather than assuming DNS updates resolved all open connections.

### Credential committed, session revocation incomplete

If the session store sits outside the database transaction, the following sequence can happen:

```text
New password committed
Outbox contains session revocation request
Session store or consumer is failing
Old sessions remain valid at some verifiers
```

Expectations must follow policy. For suspected-takeover recovery requiring immediate revocation, an old full session remaining usable past the allowed window is a failure even though the password reset committed. For a model with a published state-propagation window, measure that window with real functional requests and verify it does not exceed the accepted bound.

Do not reissue old sessions merely because the database cannot read the epoch. At the same time, do not assume every session across the entire application must log out whenever any arbitrary database fails: verifiers may have independent models. What must be verified is which privileges require fresh state and how they behave when that state cannot be confirmed.

### Outbox and queues during an outage

If the outbox shares a transaction with the credential, workers can process items after the database recovers. Tests must observe that jobs are not lost, are not marked complete before contract-defined processing, and do not create extra reset operations upon redelivery.

Callbacks or messages can arrive multiple times. Consumers must handle duplicates by operation and business scope; an in-memory process flag is insufficient to preserve decisions across restarts. With external email providers, duplicate notifications remain possible after lost-response faults; that should be reported separately from duplicated credentials or grants.

If the system accepts recovery requests into another store while the primary database is down, workers must not execute using policies, epochs, or expiries snapshotted at intake without checking required conditions at authority-acceptance time. A token may have expired or been revoked while waiting.

## 12. Measure recovery via business behavior

Removing network rules is only the first step. You must confirm the processing path returns to an operational state and preserves existing security decisions.

A recovery sequence may include:

1. Verify fault selectors and network paths returned to initial state.
2. Verify broken connections were evicted, new connections work, and the pool does not hold an unbounded wait queue.
3. Wait for or reconcile operations with uncertain outcomes; do not re-execute automatically under a new ID.
4. Read snapshots on the authoritative source for each fixture.
5. Run a valid recovery on a fresh fixture or one proven unconsumed.
6. Retry used, expired, or revoked tokens; they must still be blocked per contract.
7. Check required backlogs, sessions, and notifications against committed operation state.

A token that expired during an outage must not be silently extended because the user waited a long time. If the product supports issuing new evidence, that is a separate policy-governed, controlled action that does not resurrect old tokens.

Recovery intervals should be measured separately:

| Metric | Illustrative start and end points |
| --- | --- |
| Database path recovery | From fault removal until the application can execute the required database operation |
| Recovery function restoration | From fault removal until a valid recovery completes per contract |
| Uncertain operation resolution | From detecting outcome loss until commit or non-commit is determined |
| Post-processing resolution | From operation commit until mandatory tasks reach terminal outcomes |

Do not report a single "recovery time" without saying what it measures. A system can reconnect to the database in one second while the session-revocation backlog takes several minutes.

Process liveness and readiness to serve recovery must also be distinguished. A failing database does not prove the process itself is dead; continuous restarts can further degrade recovery capacity and increase reconnect churn. Tests must verify which probes gate traffic intake, without using probes to bypass verification checks at endpoints.

## 13. Observe responses, resources, and information boundaries

Track at least the evidence groups relevant to the scenario:

| Group | Example signals | How to interpret |
| --- | --- | --- |
| Requests | Request count, latency, status codes | Classify by phase, do not lump all 5xx together |
| Connection pool | Active, idle, pending, timeouts | Detect connection leaks and unbounded waits |
| Driver and database | Connect/read/write/commit errors, lock waits | Determine whether failure occurred before or after authority decision |
| Business state | Grant consumption, credential version, operations | Prove committed state |
| Access authority | New grants, new authenticators, sessions | Detect authority issued in fallback branches |
| Recovery | Reconnects, backlog age, uncertain operations | Measure ability to finish work after outage |
| Fault controller | Selector, active and cleared timestamps | Prove scope and cleanup |

Correlation IDs can live in filtered traces or logs to link requests to operations. Avoid putting individual IDs into metric labels where they explode cardinality. Distinguish audit attempts from committed operations: many failure audits do not mean multiple password resets occurred.

On unauthenticated recovery initiation endpoints, database failures can also leak accounts. For example, an existing account reaches the token-write step and returns 503, while a nonexistent identifier exits early and returns a different stable response. Compare existing and nonexistent fixtures sharing the same public context while preserving the product's anti-enumeration policy.

Error responses should not contain database hosts, JDBC URLs, SQL, stack traces, or account MFA status. Messages can instruct retrying or checking status without promising the password is definitely unchanged while transaction state remains unknown.

Those cases may require different messaging at an authenticated level. A user authorized to view their own operation needs enough information to act on the outcome; protecting information does not mean hiding necessary business state from someone authorized to know it.

Security and availability results should be recorded separately. A system may preserve verification requirements yet return errors slower than budget; in that case, the measured security property may pass while the latency objective fails. Conversely, a very fast response that issues grants from default data is a security failure.

## 14. Report template and conclusion criteria

The sample below is **hypothetical data**, illustrating a report for a pre-transaction fault; it is not an observed run against any system:

```yaml
exampleOnly: true
caseId: D01
fixtureRef: fixture-account-A
fault:
  scope: recovery-fixture-instance
  point: before-database-transaction
  activeConfirmed: true
  clearedConfirmed: true
  operationPhaseEvidence: no-business-statement-started
duringFault:
  responseStatus: 503
  responseLatencyMilliseconds: 820
  newPrivilegedMaterialInResponse: false
afterFaultAndSettlement:
  credentialVersionBefore: 12
  credentialVersionAfter: 12
  committedRecoveryDelta: 0
  privilegedSessionDelta: 0
  grantState: ACTIVE
functionalProbeAfterRestore:
  responseStatus: 204
  credentialVersion: 13
  committedRecoveryDelta: 1
  grantState: USED
result:
  authorizationInvariant: PASS_FOR_THIS_SCENARIO
  responseBudget: PASS_FOR_THIS_SCENARIO
  functionalRecovery: PASS_FOR_THIS_SCENARIO
  cleanup: CONFIRMED
```

An actual report must add application, driver, database, pool versions, topology, and fault implementation details. Those facts explain why one environment times out at connect while another stalls on an existing connection. Do not copy secrets, database credentials, or sensitive configuration into reports.

Mark a scenario PASS only when the fault at the exact point is confirmed, final state evidence is obtained, relevant assertions pass, and cleanup is verified. If the reconciliation source is inaccessible, whether the transaction finished is unknown, or the fault did not hit the intended path, report `INCONCLUSIVE` with the reason.

Signs of FAIL may include granting authority when mandatory conditions could not be verified, mutating credentials twice after retry, used tokens resurrecting after failover, requests exceeding configured budgets, pools failing to recover, or losing mandatory session revocation tasks. Report clearly which property failed, which evidence proves it, and the scope of affected fixtures.

Do not report cleanup complete solely because the fault-removal call did not throw an exception. Read back fault controller state and check the corresponding data path. If cleanup cannot be confirmed, state that clearly so the environment is not treated as ready for another run.

## 15. Self-check scenarios

**Scenario 1:** The database loses connectivity, the repository returns an empty MFA list, and the recovery service allows email-only verification. Can this be considered a degraded mode to improve availability?

That interpretation cannot be accepted. A read error does not prove the account lacks MFA. If policy requires MFA-related checks, the error branch dropped verification conditions. Tests must prove error data is not turned into convenient business data for granting authority.

**Scenario 2:** The driver reports an error while waiting for commit, the user retries, and receives "token already used." Can we conclude the database behaved wrongly?

Not enough evidence. The first transaction may have committed and consumed the token properly. You must reconcile operations, credential versions, and result-retrieval permissions. The bug may lie in how the application surfaces uncertain outcomes or supports retries, not in database atomicity.

**Scenario 3:** When blocking new connections, all requests still succeed. Does that prove the application survives losing the database?

No. The pool may be using already-open connections, or traffic may not be traversing the selected selector. Confirm the fault hits the intended dependency and connection scope. The current result only shows the application can still serve under the fault actually created.

**Scenario 4:** After clearing the outage, the recovery endpoint returns 204, yet old sessions remain usable past the mandatory revocation window. Did the test pass?

It failed the session-related security objective of that contract. Completing password mutation and completing all security tasks are two separate things to measure when they live in different stores or workers.

**Scenario 5:** During the outage, snapshots could not be read, so the report records credential mutations as 0. Is this reporting valid?

No. Unobserved is not the same as did not occur. Re-read committed state after recovery and resolve any in-flight operations; if still undeterminable, record inconclusive evidence.

A database outage test is valuable when it pinpoints where the failure occurred, whether authority was accepted, and what the final state of the account is. Those answers enable verifying both bounded request termination and preservation of verification conditions throughout disruption and recovery.
