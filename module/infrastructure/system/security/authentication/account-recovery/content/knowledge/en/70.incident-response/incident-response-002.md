# Emergency recovery shutdown: halting account recovery flows in an emergency

## 1. Which privileges does an emergency shutdown block?

**Emergency recovery shutdown** is a temporary measure to prevent account recovery operations within the scope affected by an incident. The goal is to stop the creation or use of privileges that could be abused to change passwords, remove MFA, add passkeys, or replace authentication devices, while preserving the ability to investigate, notify, and support users through a still-trusted process.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, recovery is the path to change account control when users no longer have one or more authentication methods. If this path has a verification flaw or is compromised, even a short window can generate credentials and sessions that an attacker continues using after the endpoint is closed.

For example, the system detects that a recovery grant can be used to replace MFA on another account in the same tenant. Pausing password reset emails does not block already-issued grants, MFA reset completion endpoints, in-flight workers, or support interfaces sharing the same service. A shutdown decision must specify which actions must be blocked where privileges are actually enforced.

[NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) places incident response within risk management, covering preparation, detection, response, and recovery. This lesson concretizes an application-layer control; the states, examples, and criteria below are illustrative designs, not a shutdown protocol prescribed by NIST.

An emergency shutdown does not solve the root cause by itself. Nor does it automatically revoke all issued sessions or revert committed credential changes. Three tasks must be managed separately: **preventing new changes**, **handling existing privileges**, and **conditionally restoring service**.

## 2. Selecting scope based on incident evidence

A system-wide kill switch may be necessary, but not every incident has the same scope. One must balance blocking the exploited path against the impact on users legitimately needing to recover their accounts.

| Illustrative situation | Scope to consider | Unwarranted assumption |
| --- | --- | --- |
| One provider's SMS channel suspected of abuse | Issuance channel and evidence linked to that provider | Previously sent SMS evidence is automatically invalidated |
| Shared MFA reset verification flaw across all tenants | Faulty MFA recovery operations system-wide | Only the first-detected tenant is affected |
| One tenant's support account compromised | Manual recovery and changes made within that scope | Disabling web self-service blocks support tools |
| Grant-issuing service or signing key suspected compromised | Issuance, exchange, and use of potentially forged grants | Rotating to a new issuing key blocks verifiers still trusting the old key |
| Traffic spike without privilege-bypass evidence | Rate limiting or source isolation per investigation | High traffic always means closing all recovery |
| Exploited path unidentified and unauthorized mutations ongoing | Scope broad enough to block paths executing the same privileges | System is blocked merely because the UI shows maintenance |

Scope should have clear dimensions: tenant, recovery type, channel, account set if justified, and enforcement points across infrastructure. Region is often a deployment dimension that must be covered; blocking only one region is insufficient if requests can route to another region.

When evidence shows a shared component is affected, do not restrict scope merely because alerts currently appear in only one group of accounts. Conversely, matching an IP or user-agent alone is insufficient to group all accounts into the same revocation scope.

[OWASP Multifactor Authentication Cheat Sheet, Resetting MFA section](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa) emphasizes that the path to regain access must not become a way to bypass MFA. When closing one channel, alternative support paths must still enforce appropriate verification conditions; do not switch to a weaker method merely to keep serving requests.

## 3. Separating issuance pause from full recovery shutdown

An illustrative state model:

| State | Meaning | Actions requiring control |
| --- | --- | --- |
| `NORMAL` | Recovery operates under normal policy | Still enforce verification, attempt limits, and single-use as designed |
| `ISSUANCE_PAUSED` | Temporarily pause creating or sending new evidence | Block start/resend; old evidence handled by separate decision |
| `RECOVERY_FROZEN` | Halt accepting recovery privileges within scope | Block grant verification, grant exchange, credential changes, and recovery session issuance |
| `LIMITED_REOPEN` | Reopen a verified subset of actions | Allow only defined scope and actions, keeping remaining controls active |

State names must come with a contract. Do not use a `recoveryEnabled=false` flag that each service interprets differently. Under `ISSUANCE_PAUSED`, allowing old tokens to remain usable may be intentional, but it must be documented that this state is not equivalent to closing all recovery.

During `RECOVERY_FROZEN`, paths may still be needed to read incident status, view receipts of completed operations, receive compromise reports, and execute privilege revocations to protect accounts. Those paths have their own authorization and limits; "read-only" does not mean operation data is public.

```mermaid
stateDiagram-v2
    NORMAL --> ISSUANCE_PAUSED: Pause issuance by scope
    NORMAL --> RECOVERY_FROZEN: Incident requires blocking privilege use
    ISSUANCE_PAUSED --> RECOVERY_FROZEN: Expand containment measures
    RECOVERY_FROZEN --> LIMITED_REOPEN: Pass recovery gates
    LIMITED_REOPEN --> NORMAL: Verify full reopening
    LIMITED_REOPEN --> RECOVERY_FROZEN: Issue re-detected
```

The diagram does not prescribe that every incident must pass through every state. Each state transition requires a reason, an authorized actor, a scope, a policy version, and readback evidence. A decision review deadline is not a command to automatically reopen upon expiry.

## 4. Paths that must be on the emergency shutdown map

The web endpoint list is usually not the entire enforcement surface. Every path capable of creating or using the same recovery privileges must be identified.

| Surface | Example actions | Required control |
| --- | --- | --- |
| Web, mobile, and public APIs | Start, resend, verify, complete | Consistently apply effective policy by scope |
| Evidence-to-grant exchange endpoints | OTP or link into recovery session | Do not issue new privileges when scope is frozen |
| Credential mutation endpoints | Reset password, remove MFA, re-enroll passkey | Check policy at the mutation execution boundary |
| Legacy APIs or internal routes | Older versions of complete recovery | Do not omit merely because new UIs no longer call them |
| Support and admin tools | Manual recovery, change recovery address | Do not create bypasses outside incident decisions |
| Queues and scheduled jobs | Complete or continue asynchronous flows | Read current decision before executing privilege |
| Provider callbacks | Verify or transition state after delivery | Do not let stopped flows auto-resume |
| Multi-region verifiers | Accept recovery grants or sessions | Do not use stale config to grant new privileges |

Blocking at the gateway helps reduce traffic and immediately affect public paths. However, the gateway does not replace controls inside executing services, especially for jobs and internal APIs. Hiding the "Forgot Password" button only changes the UI; clients can still send requests directly.

A shutdown command usually has at least two layers: blocking intake to reduce new work, and blocking privilege issuance or usage at the authoritative service. Multi-layer enforcement must share the same scope and semantics so operators know which layer is in effect.

## 5. The control plane must remain trustworthy

**Control plane** here refers to the mechanism managing shutdown state, distinct from ordinary recovery requests. It may reside in a policy service, a controlled configuration store, or a record in the application database.

An illustrative record:

```yaml
exampleOnly: true
incidentRef: IR-DEMO-42
policyVersion: 43
scope:
  tenant: tenant-A
  recoveryKinds:
    - PASSWORD
    - MFA
    - PASSKEY
  channels: ALL
mode: RECOVERY_FROZEN
minimumAcceptedRecoveryEpoch: 8
reasonCode: SUSPECTED_RECOVERY_AUTHORIZATION_BYPASS
changedByRef: authorized-responder-7
changedAt: '2026-11-24T03:00:00Z'
reviewAt: '2026-11-24T03:30:00Z'
automaticReopen: false
```

Timestamps are example data only. `policyVersion` tracks decision changes; `minimumAcceptedRecoveryEpoch` is an illustrative mechanism to reject privileges from older generations. They do not replace each other: a new configuration might keep the same epoch, whereas a revocation wave might increment the epoch while remaining in freeze mode.

Do not let recovery clients send tenant, version, or shutdown state to self-determine policy. Scope must be resolved from trusted context and reconciled against the relevant grant or principal. When multiple policies apply, precedence rules must be explicit; a tenant allowlist must not accidentally override a global freeze.

Activation permissions and reopening permissions can be separated so blocking happens quickly while reopening has stricter conditions. If the organization requires two-person approval or a specialized role, prepare that mechanism in advance rather than letting incident containment depend on an account or channel suspected of compromise.

Audits must record who made the change, from which version to which version, what scope, reason, and application result. Using conditional updates based on expected version prevents two operators from overwriting each other's decisions. Permissions to modify audit logs and change policies must be appropriately restricted.

If the control plane is unreadable, decisions for sensitive actions must follow a defined mechanism. A lease confirming policy freshness may have a timeout; an expired lease must not default back to `NORMAL`. Persistent freeze mode must also not disappear due to process restarts, cache evictions, or a rollout restoring an old default configuration.

## 6. Activation sequence and verifying the block

A runbook-level execution sequence:

1. Create an incident reference and record initial evidence and the privilege type at risk of abuse.
2. Select a scope sufficient to block relevant paths; determine which operations remain permitted for account protection and investigation.
3. Activate the policy via a still-trusted administrative channel with version control.
4. Read back state at the authoritative source, recording the version and confirmed update timestamp.
5. Check relevant enforcement points, workers, and regions; isolate paths that have not applied the decision.
6. Reconcile in-flight requests, old grants, and operations with unknown outcomes.
7. Run functional probes proving new privileges are no longer created or used within scope.

Do not delay blocking ongoing abuse merely to collect every possible log. In parallel with containment, preserve at-risk evidence such as policy versions, operation records, and deployment traces. There is no need to copy raw tokens or passwords into the incident dossier.

"Configuration update command succeeded" only proves the control plane received the command. It does not prove every enforcement point applied it. Distinguish acknowledgment from the configuration source, acknowledgment from each enforcement group, and behavioral evidence at endpoints or workers.

Probes should use synthetic fixtures, dedicated identifiers, and managed test tokens. Do not execute a test mutation on a real account just to verify the kill switch. For queues, probes or evidence at consumers are needed; HTTP returning maintenance does not prove background jobs stopped granting privileges.

## 7. Handling in-flight requests and effective boundaries

A simple race:

```text
t0  Request A reads policy NORMAL
t1  Operator writes RECOVERY_FROZEN
t2  Gateway starts rejecting new requests
t3  Request A uses result from t0 to change credential
```

If checked only at request start, the mutation at `t3` can still happen. Adding another policy read right before calling the repository narrows the window but still leaves a race if policy changes between that read and the credential write.

[OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html#28-system-should-check-each-transaction-execution-and-make-sure-it-has-been-properly-authorized) recommends final controls tied to transaction execution to avoid authorization bypass and TOCTOU flaws. Applied to shutdown, permitting recovery must be coordinated with the execution boundary of sensitive changes.

### Distinguishing timeline milestones

| Milestone | Meaning | What is not yet proved |
| --- | --- | --- |
| `T_requested` | Operator requested shutdown | Policy has been persisted |
| `T_control_committed` | Control plane source confirmed decision | All executors have applied it |
| `T_enforcers_confirmed` | Enforcement points in scope confirmed or isolated | All old operations have final outcomes |
| `T_barrier` | Shutdown boundary per contract is proven | Prior changes have been revoked or remediated |

The contract must state after which milestone no further mutations may be accepted. Do not treat button-click time as an instantaneous boundary for a distributed system. If the design only provides a bounded propagation window, publish and measure that bound; do not describe it as an absolute simultaneous stop.

### A coordination model when policy and mutation share a database

A simple model can be built as follows:

```text
Recovery transaction:
  Acquire shared locks on relevant policy records
  Resolve effective decision by scope and fixed lock order
  If allowed: verify privilege, consume, and change credential
  Commit before releasing policy locks

Freeze transaction:
  Acquire exclusive lock on policy records to close
  Wait for transactions holding corresponding locks to finish
  Write freeze state and new version
  Commit decision
```

In this model, recovery transactions that already acquired execution privileges can finish before the freeze transaction acquires the lock. Recoveries starting after the freeze decision must read the new state and be blocked. When all relevant write paths follow the same mechanism, the freeze commit can create a clear boundary for mutations in that database.

This is a synchronization model, not a prescription to use one lock type for all databases. If global, tenant, and channel policies exist, records must be locked and resolved in a consistent order. A missing policy row must not be interpreted as allowed when the design requires an explicit decision. Long transactions can make freeze commands wait; early intake throttling, deadlines, and appropriate path isolation are needed.

### When policy lives in another service

A flag read over HTTP is not automatically atomic with a credential transaction in another database. Leases, versions, or fencing checked at the authoritative write point may be needed. Fencing is only effective if the writer actually rejects stale privileges or versions; putting `policyVersion` into a token without checking it on write creates no barrier.

Caches and leases can create a window where an executor still uses an old decision. Lease expiry must block sensitive actions per contract rather than renewing a lease from stale data. If a region loses contact with the control plane yet can still write credentials using cached policy, measure that window or isolate the write path before declaring full-scope shutdown.

Do not treat sending a "stop" message to a queue as proof that all messages before or after it were processed in order across all partitions. Checks at the consumer and the task privilege acceptance boundary are required.

### Operations committed without caller awareness

A request that lost its response may have already changed the credential before the freeze. Reconcile the operation at the authoritative source and allow viewing receipts under proper authorization. Do not re-run the mutation to "finish it up" just because the client did not receive a 200.

A success receipt returned during freeze does not automatically prove a new mutation occurred. Distinguish response return time, privilege acceptance time, and commit time. Conversely, a 503 does not prove no mutation occurred if the server wrote before returning the error.

## 8. Handling existing tokens, grants, and sessions

Closing recovery and revoking old privileges are two distinct actions. Runbooks must specify which states only pause usage temporarily and which permanently invalidate evidence within its lifecycle.

| Privilege type | Handling to consider within incident scope |
| --- | --- |
| Unused reset token | Temporarily block redemption or revoke by generation, account, or incident scope |
| Open OTP or challenge | Block exchange into privilege; revoke challenge if no longer trusted |
| Verified recovery grant | Disallow completion within frozen scope; evaluate revoking linked grants |
| Limited recovery session | Block endpoints capable of changing credentials or creating child privileges |
| Stored recovery codes | Decide based on code exposure risk or verifier bug; do not auto-invalidate all unnecessarily |
| Issued full sessions and refresh tokens | Revoke per compromise evidence and separate response policy |
| MFA or passkey added by suspicious action | Investigate ownership and invalidate untrusted credentials per procedure |

If using epochs or generations, a token is only accepted when the epoch in the privilege matches the current threshold of the account or scope. Epoch increments must reach verifiers; claims inside a token do not magically know the system has a new threshold.

A timestamp cutoff must also address clock skew, time sources, and the risk that a suspected compromised issuer could set `issuedAt` itself. When the issuer may be compromised, issuer-declared timestamps should not be the sole evidence distinguishing safe tokens from forged ones.

Only rotate keys when the situation and design require it. If old keys must stop being trusted, check verifiers, key caches, and all token types sharing the key; rotating the issuing key while verifiers still accept the old key does not revoke already-issued grants. Do not delete investigation data or lose the ability to determine which operation used which key merely to clean up state.

Upon reopening, a revoked token must not come back to life just because global state returns to `NORMAL`. If a decision only temporarily paused a set of still-trusted tokens, re-check expiration and current policy before accepting them; pause duration does not automatically extend token lifetime. For untrusted evidence, re-issue through a fixed flow meeting verification conditions.

### Full sessions require a separate decision

[OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#manual-session-expiration) describes that session invalidation requires server-side effect; merely deleting client cookies is insufficient. In a recovery incident, inspect sessions or refresh tokens issued from suspicious operations and credentials an attacker might still use.

Stopping recovery does not automatically revoke JWTs issued to offline-verifying verifiers. Revocation mechanisms or acceptance windows per design and proof that those limits are enforced are needed. Avoid declaring an account safe merely because the reset button no longer works.

## 9. Queues, callbacks, and manual support paths

Already-accepted tasks may still sit in queues when the system is frozen. Tasks must be categorized by impact:

| Task category | Illustrative behavior during freeze |
| --- | --- |
| Issue grant, change credential, or add authenticator | Do not execute new privileges within scope; preserve enough state for reconciliation |
| Resend OTP or new link | Block if within issuance-paused scope |
| Send security notice for committed operation | May continue via still-trusted channels |
| Revoke compromised sessions or credentials | May need to continue to protect accounts |
| Read receipts and process support requests | Preserve authorization, data minimization, and auditing |

Do not mechanically stop all workers if doing so disables the path revoking compromised sessions. Conversely, a "backlog-only" consumer can still change passwords using old grants; it must enforce policy at execution time.

Held jobs can be flagged due to the incident or moved to controlled quarantine. Do not bulk-delete queues to prove no requests remain, as that can destroy evidence, receipts, or mandatory security work. Storage and access controls must match the actual data, especially when payloads contain sensitive information.

Late callbacks must not automatically transition a flow from a revoked state back to allowed completion. Duplicate callbacks and provider retries must also be bound to the operation or flow rather than creating additional grants after shutdown.

For manual recovery, support tools must check the same policy or a separately designed exception mechanism. Exceptions cannot simply be a "bypass MFA" button for staff. A pre-prepared emergency process needs authorized personnel, appropriate identity evidence, narrow scope, time bounds, and audited operations; it must not open automatically merely because self-service is closed.

Alternative support channels need to verify incident notices and contact paths from trusted sources. A new email address or phone number appearing in a request from someone claiming to be the account owner must not be treated as a safe channel just because recovery is experiencing an incident.

## 10. Java illustration of policy decision at a check point

The following Java 17 snippet only represents a decision based on an **already-resolved effective policy**. It does not load policy, verify users, or synchronize with transactions. Those parts must be implemented in infrastructure and authoritative services.

```java
import java.util.Objects;
import java.util.Set;

final class EmergencyRecoveryPolicy {
    enum Mode {
        NORMAL, ISSUANCE_PAUSED, RECOVERY_FROZEN, LIMITED_REOPEN
    }

    enum Action {
        ISSUE_EVIDENCE,
        VERIFY_AND_GRANT,
        COMMIT_CREDENTIAL,
        ISSUE_RECOVERY_SESSION,
        READ_RECEIPT
    }

    record Snapshot(long version, Mode mode, boolean trustedAndFresh,
                    Set<Action> allowedDuringReopen) {
        Snapshot {
            Objects.requireNonNull(mode, "mode");
            allowedDuringReopen = Set.copyOf(allowedDuringReopen);
        }
    }

    record Decision(boolean policyAllows, String reason, long policyVersion) {}

    static Decision decide(Snapshot snapshot, Action action) {
        if (action == null) {
            return new Decision(false, "UNKNOWN_ACTION", -1);
        }
        if (snapshot == null || !snapshot.trustedAndFresh()) {
            return new Decision(false, "CONTROL_STATE_UNAVAILABLE", -1);
        }
        if (action == Action.READ_RECEIPT) {
            return new Decision(true, "RECEIPT_STILL_REQUIRES_AUTHORIZATION",
                    snapshot.version());
        }

        boolean allowed = switch (snapshot.mode()) {
            case NORMAL -> true;
            case ISSUANCE_PAUSED -> action != Action.ISSUE_EVIDENCE;
            case RECOVERY_FROZEN -> false;
            case LIMITED_REOPEN -> snapshot.allowedDuringReopen().contains(action);
        };
        return new Decision(allowed,
                allowed ? "POLICY_ALLOWS_CONTINUATION" : "RECOVERY_TEMPORARILY_BLOCKED",
                snapshot.version());
    }
}
```

`trustedAndFresh` must be determined from a trusted policy channel and designed freshness semantics; never accept it from client requests. `allowedDuringReopen` is resolved after considering scope and higher-precedence policies. A local allowlist has no authority to override a freeze applied at another layer.

`policyAllows=true` only permits proceeding to business checks. It does not prove a token is valid, matches the account, meets MFA conditions, is unexpired, or is unused. Similarly, `READ_RECEIPT` still requires verifying the caller is authorized to view that specific operation; the snippet does not make receipts public.

`policyVersion` in the result aids decision observability. For it to prevent races, the version or corresponding privilege must be coordinated with the write point via an authoritative mechanism; do not merely log the version and continue writing credentials with a stale snapshot.

In the example, `ISSUANCE_PAUSED` still allows other actions past the policy check. This is intentional to show how it differs from `RECOVERY_FROZEN`. When a product adds actions such as changing recovery addresses, manual approvals, or multi-step passkey registration, all actions must be mapped and unmodeled cases must default safely and explicitly.

## 11. Communication and preserving support capability

Users who have lost authentication methods are often primed to follow urgent instructions. Shutdown notices must direct them to trusted support sources without creating new phishing opportunities.

Illustrative public notice:

> Some account recovery operations are temporarily unavailable. You can follow updates on our official status page or use published support channels. Support staff will never ask you to send passwords, OTPs, or recovery codes via chat.

Actual content must match scope: do not say all recovery is down if only one channel is affected, and do not promise "no accounts were impacted" before investigation has sufficient evidence. Do not put exploitation details, account lists, MFA statuses, or bypass instructions into public responses.

Unauthenticated endpoints must still preserve anti-enumeration policies. A real account and a nonexistent identifier must not produce differing signals beyond accepted disclosure merely because the first branch reaches a frozen service. For users authorized to view their own operation, appropriate status can distinguish completed, under reconciliation, or restart required.

Do not report a reset succeeded merely because the request was logged before the freeze. If an operation committed but the response was lost, status instructions should rely on reconciled receipts. Do not encourage repeated resends or self-switching to an unverified new channel.

Security notices for changes that actually occurred may need to continue over still-trusted channels. If the notification channel itself is suspected compromised, choose communication paths per incident procedure rather than sending more recovery links over that same channel.

Support teams need unified guidance: which scope is paused, which actions are allowed, escalation paths, and what data to collect. Do not ask users to send screenshots containing recovery codes or paste raw reset links into tickets. Attach internal incident and account references to link cases while minimizing secret copying.

## 12. Verifying shutdown through actual behavior

A verification suite should exercise authoritative enforcement points rather than merely checking dashboard flag values.

| ID | Scenario | Required evidence |
| --- | --- | --- |
| S01 | Start and resend within issuance-paused scope | No new evidence issued or sent outside contract |
| S02 | Use token issued before freeze | No credential change or grant issuance while freeze policy is effective |
| S03 | Complete using already-open recovery session | No mutations or child privileges created outside current decision |
| S04 | Request reads `NORMAL`, pauses at barrier, then freeze activates | Result obeys defined transaction boundary; no missed mutations |
| S05 | Message or callback arrives after freeze | Consumer does not use old privileges to continue flow |
| S06 | Legacy APIs and support tools | Consistently enforce scope or explicitly designed exceptions |
| S07 | One region or instance fails to receive new policy | Sensitive actions blocked by lease or execution path isolated |
| S08 | Control plane unreachable | Does not default to `NORMAL` to issue privileges |
| S09 | Process restart or cache eviction during freeze | Freeze remains effective; no re-issuance of privileges |
| S10 | Application deployment or rollback | Does not unintentionally revert response decision to old config |
| S11 | Unaffected scope | Behaves per its own policy without unexpected privilege expansion or narrowing |
| S12 | Limited reopen followed by testing revoked token | Token remains invalid; old privileges do not revive |
| S13 | Look up receipt of pre-freeze operation | Only authorized caller can view; no new mutations generated |
| S14 | In-flight session revocation task | Not accidentally halted from protecting accounts by recovery shutdown |

In S04, controlled interleaving should be constructed. If a request committed before the boundary as permitted by contract, that is not a freeze mechanism bug; the operation's impact must still be investigated and remediated. If a mutation is accepted after the committed boundary, that is evidence the barrier does not cover that execution path.

Sending concurrent requests from a client does not guarantee hitting the exact race window. Test hooks can be used at policy check, consume, or commit boundaries, reconciled against the operation journal. Hooks belong strictly in test infrastructure; never create policy-bypass APIs in production.

Oracles should include credential versions, grant states, committed operation counts, new authenticators or sessions, and relevant policy decision versions. HTTP statuses, email counts, or access log counts are insufficient substitutes for these quantities.

To test old tokens or grants, use fixtures representing states: unused, used, expired, revoked, and in-flight with unknown outcome. Rejecting an already-expired token does not prove an unexpired token is properly frozen.

Do not treat zero mutations during a period with no traffic as proof of effective blocking. Probes or representative requests must be known to have reached relevant enforcement points. If logs are missing or an executor is unobservable, record the unverified portion and maintain corresponding isolation.

### Metrics needing clear names

| Metric | Illustrative meaning |
| --- | --- |
| Shutdown command acceptance time | From `T_requested` to `T_control_committed` |
| Enforcement coverage time | From shutdown request to executor confirmation or isolation of exposed paths |
| Post-boundary mutation count | Detects new changes violating shutdown contract |
| Unknown-outcome operation count | Work requiring reconciliation before concluding impact |
| Verified revoked tokens or sessions | Old privileges are genuinely no longer accepted within scope |
| Legitimate user impact | Measures blocked attempts and access to safe support |

Keep incident references, policy versions, and operation references in controlled logs or traces. Avoid using emails, tokens, or arbitrary operation IDs as unbounded-cardinality metric labels. An audit event saying "shutdown requested" must not be conflated with "shutdown enforced."

## 13. Reopening criteria and preserving revocation decisions

Reopening is a privilege change requiring concrete gates. Decreasing alerts or an expiring review timer does not prove the exploited path has been eliminated.

A recovery gate may require:

- Scope sufficiently determined to evaluate root cause and affected paths; uncertain areas remain controlled.
- Verification flaw or policy bypass fixed or blocked by verifiable temporary controls.
- Unknown-outcome operations reconciled or held in a state unable to auto-grant new privileges.
- Evidence, grants, authenticators, or sessions assessed as untrusted handled per scope.
- Probes and tests for races, replay, queues, and support flows pass relevant criteria.
- Accountable owner for the reopening decision, monitoring scope, and return-to-freeze triggers.

An account having changed its password does not by itself prove the account is clean. Changes to recovery addresses, MFA, passkeys, and sessions that may have been added during the incident window must be checked. Do not automatically revert an entire account to an old snapshot: the snapshot might contain legitimately changed info or credentials known to be unsafe.

### Reopening by verified scope

`LIMITED_REOPEN` may apply to an eligible recovery type or tenant group, then expand as evidence warrants. Do not open a final stage like completion without checking whether existing grants remain trustworthy. New privileges should be issued via restored verification paths and current policy.

Scopes frozen at higher layers remain effective until modified with proper authorization. When updating allowlists, read back the effective decision at the service; a changed tenant record does not prove global policy allows it.

Retain epochs or revocation markers applied during the incident. Returning mode to `NORMAL` must not lower `minimumAcceptedRecoveryEpoch`, clear consumption marks, or restore revoked grants. If any exceptional privilege restoration occurs, it must be treated as a separate change with justification and appropriate verification.

### Application rollback does not roll back incident decisions

Code rollback can reintroduce an implementation unaware of new freeze states or a default config permitting recovery. Verify compatibility of policies, revocation data, and deployment versions before treating rollback as safe.

When restoring a database from backup, also check whether the backup predates revocation decisions or completed operations. Do not let restored data reactivate used tokens or drop incident records blocking privileges. Reconciling and restoring such decisions must belong to durability and recovery plans, not just a service-start command.

After each scope expansion, run functional probes and observe mutations, replay rejections, sessions, and support workloads. If an unexpected privilege-granting path appears, return to freeze per prepared procedure. Do not wait for all availability metrics to degrade before acting on clear privilege-bypass evidence.

## 14. Verifiable incident handoff template

The template below is **synthetic data**, illustrating how to record response state; it is not output from a real system:

```yaml
exampleOnly: true
incidentRef: IR-DEMO-42
decision:
  effectiveMode: RECOVERY_FROZEN
  policyVersion: 43
  scope: tenant-A-all-recovery-kinds
  minimumAcceptedRecoveryEpoch: 8
  automaticReopen: false
enforcement:
  controlPlaneReadback: confirmed
  applicationExecutors: confirmed
  backgroundConsumers: confirmed
  legacyAndSupportRoutes: confirmed
  uncoveredReachableExecutors: 0
inFlight:
  committedBeforeBarrier: 2
  rejectedOrStoppedByBarrier: 3
  unresolvedOperations: 0
verification:
  newIssuanceBlocked: confirmed
  credentialMutationBlocked: confirmed
  recoverySessionPrivilegeBlocked: confirmed
  revokedGrantRejected: confirmed
  securityRevocationJobsStillRun: confirmed
reopen:
  state: NOT_AUTHORIZED_BY_THIS_RECORD
  nextAction: evaluate-remediation-and-recovery-gates
```

An actual handoff should reference secret-redacted evidence: policy readbacks, scoped enforcement point lists, probe traces, and relevant operations. Full account dossiers or bearer tokens need not be pasted into the handoff body.

If unverified executors remain, list them and their isolation method rather than listing only PASSed ones. If operations with unknown outcomes remain, assign the person or system responsible for reconciliation; do not assume they rolled back.

Separate the conclusions "new privilege issuance blocked in scope," "incident impact fully remediated," and "ready to reopen." These three conclusions may be reached at different times and require different evidence.

## 15. Self-check scenarios

**Scenario 1:** The forgot-password form was hidden and `/recovery/start` blocked, yet old links can still complete MFA resets. Can full emergency recovery shutdown be reported?

No. Current measures only block part of intake or issuance. One must check grant-consumption endpoints, recovery sessions, legacy APIs, workers, and support paths capable of executing the same privileges.

**Scenario 2:** The config service reports update success, while one region lost connectivity to the config service and still uses a cached `NORMAL` state. What is missing?

There is no proof policy was enforced across full scope. Clear freshness or lease semantics, checks at write points, and isolation for executors that have not applied the decision are needed. Configuration source acknowledgment cannot substitute for acknowledgment by all verifiers.

**Scenario 3:** A request returns a success receipt after the freeze, but the operation committed before the shutdown boundary. Was the barrier definitely bypassed?

No. Commit time and privilege decision must be reconciled against the contract. Returning an authorized receipt is not a new mutation. However, pre-boundary operations must still have their impact evaluated if they fall within the incident window.

**Scenario 4:** Reopening by restoring the old policy version and old epoch because that was the pre-incident configuration. What is the problem?

That approach can revive revoked grants or tokens. Reopening requires a new decision keeping revocation markers effective, rather than reverting all security state to before incident detection.

**Scenario 5:** Support staff are allowed to bypass MFA because users cannot self-serve during freeze. Is this a sufficiently safe fallback path?

Insufficient. Fallback paths must have pre-designed verification procedures and operational permissions, clear scope, and per-operation auditing. If closing self-service merely shifts exploitation to support tools, the containment goal has not been met.

Emergency recovery shutdown is effective when the stop decision reaches where privileges are created and used, in-flight operations are reconciled, old privileges are handled on a sound basis, and reopening does not erase containment results already achieved. Those are properties that must be prepared and verified before a real incident forces the system to pull the kill switch.
