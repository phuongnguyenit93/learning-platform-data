# Emergency Stop and Automatic Fault Removal Mechanisms

Fault injection testing intentionally introduces a fault condition to observe how a system detects, isolates, and recovers. Because the injected condition can degrade service, lengthen queues, or impact data, every experiment must have an emergency stop and automatic fault removal mechanism installed. This mechanism must function even if the test controller hangs, disconnects, or the service under test stops responding.

The objective goes beyond stopping the fault-generation tool. After stopping, the system must verify that the fault condition has been cleared, resources and configurations have returned to expected states, in-flight operations have been handled per rules, and the service has recovered within SLIs/SLOs. If those cannot be confirmed, the outcome must be recorded as not yet fully recovered and handed to operators for continued handling.

## 1. Why are both emergency stop and automatic removal needed?

A scenario may add network latency, cap bandwidth, refuse connections to a dependency, stop a test process, fill dedicated storage, or induce intentional errors inside a component. These actions can trigger cascading effects:

- Increased retries keep driving load upward against the dependency.
- Queues accumulate and keep consuming capacity even after the initial fault clears.
- Circuit breakers trip open, connection pools exhaust, or workers fail to restart automatically.
- An isolated node causes a cluster to lose quorum or transfer write ownership.
- The fault injection controller loses connectivity and fails to send recovery commands.
- The fault condition persists longer than planned because the test runner exited or the test host restarted.

**Emergency stop** is a priority action that terminates the experiment and demands immediate removal of the fault condition upon signs of breaching safety limits. **Automatic fault removal/cleanup** is a mechanism that self-expires or gets triggered by an independent monitor to erase the fault condition without depending on the fault initiator staying alive.

Both mechanisms complement each other. Emergency stop lets operators or monitors react rapidly; automatic expiration protects when stop commands cannot arrive. Never treat termination of the fault-injection process as proof the fault was cleared, since changes may reside in proxies, test firewalls, orchestrators, runtime configs, or external state.

## 2. Defining safety boundaries before inducing faults

Before running, clearly document where the fault will apply, which components it impacts, and maximum bounds. Experiment scope should be constrained by identifiers for environment, cluster, namespace, service, version, request cohort, or authorized resource set.

A minimal experiment configuration must specify:

| Attribute | Details to define |
| --- | --- |
| Experiment ID | Unique identifier linking fault creation, stop, cleanup, and evidence |
| Target scope | List of authorized resources, with environment and identifying labels |
| Fault type | Fault category, parameters, and point of application |
| Start condition | Preconditions and confirmation the system is in a ready state |
| Maximum duration | Maximum validity window for the fault condition |
| Stop conditions | SLI, resource, error, or blast-radius thresholds forcing abort |
| Cleanup action | Concrete restoration steps and expected post-restoration state |
| Owner and contact | Responsible person or team and active contact channel during test |

Permit the fault injector to act only on targets inside the experiment's allowlist. Verify both environment and resource identity immediately before applying the fault, as configuration may shift between planning and execution. If the target cannot be identified with certainty, do not start the experiment.

Separate permissions for fault creation, emergency stop, and fault removal. Operators or monitors need authority to halt an experiment without needing permission to create additional faults. Stop commands should also enforce authorization, log the caller, and carry a specific Experiment ID to avoid halting the wrong test.

## 3. Designing an independent emergency stop path

The stop path must remain usable when the component under test or primary data path is failing. If stop commands travel over the very API, network, or queue disrupted by fault injection, the system may never receive the command when needed most.

A practical design typically includes:

1. **Separate control plane:** receives start, stop, and experiment status commands over a reliably provisioned management channel, avoiding faulted dependencies whenever possible.
2. **Kill switch:** a stop signal issuable by an operator, monitoring system, or safety policy, bound to the Experiment ID and taking priority over continuation commands.
3. **Independent watchdog:** tracks controller heartbeats or leases; when heartbeats time out or leases expire, the watchdog triggers cleanup.
4. **Local fault remover:** the component actually installing the fault condition must know how to erase it even when the controller disconnects.
5. **Evidence and state:** logs stop command receipt time, cleanup start, each completed step, and verification outcomes.

The stop path should have fewer dependencies, fewer steps, and less state than the experiment-start path. Where multiple stop triggers exist, all should converge to the same safe state transition and idempotent cleanup actions.

### Distinguishing stopping the experiment from restoring the service

Stopping the experiment means halting new load or new fault generation. Restoring the service means removing the fault condition and resolving resulting aftereffects. For example, disabling a network delay injector restores network latency to normal, yet queues may remain backed up and circuit breakers may still be open. Thus, stop state and recovery state must be tracked separately.

## 4. Automatic expiration via TTL or lease

Every fault condition should have a predefined maximum lifetime. This can be implemented via Time-To-Live (TTL), time-bounded leases, or scheduled automatic rule deletion. Upon expiration, the fault-applying component must clear the condition automatically even if the controller never sends an end command.

Design principles:

- Lifetimes bind per Experiment ID and per target; avoid a single shared TTL that is hard to reconcile.
- Lifetimes are set before enabling the fault; no unbounded fault states exist.
- Renewals must be explicit, authorized, capped at a maximum limit, and logged.
- Lost heartbeats or expired leases trigger stop and cleanup.
- If time or lease state cannot be read reliably, the system defaults to its defined safe behavior—typically halting new faults and demanding removal of active conditions.
- TTL must account for clock skew and cleanup execution time; do not wait until the exact expiration instant to plan restoration.

For example, an experiment adds 200 ms latency for at most 10 minutes. The controller establishes a 10-minute lease bound to the specific target. If the controller disconnects, the injector tracks lease expiry and deletes the delay rule automatically. If an operator aborts at minute 3, the stop command immediately revokes the lease and triggers cleanup. In both cases, the harness must verify latency returns to baseline and no test rules remain active.

TTL does not guarantee cleanup succeeds if the rule-storing component crashed or the fault device lacks expiration support. For such faults, add an external watchdog or infrastructure-layer recovery mechanism capable of inspecting actual state.

## 5. State model for an experiment

An experiment should maintain explicit states to avoid situations where the controller believes testing stopped while the injector continues applying faults.

| State | Meaning | Permitted actions |
| --- | --- | --- |
| PREPARED | Target, limits, and cleanup plan verified | Can start if preconditions remain valid |
| ACTIVE | Fault condition actively applied within time limit | Monitor SLIs, resources, leases, and stop conditions |
| STOP_REQUESTED | Stop command received or safety limit breached | Block all new fault commands; begin cleanup |
| CLEANING | Removing fault conditions and restoring state | Allow controlled cleanup steps only |
| VERIFYING | Cleanup executed; verifying actual state | Read state, run probes, and reconcile |
| RECOVERED | No fault conditions remain and recovery criteria met | Save evidence and close experiment |
| RECOVERY_FAILED | Cleanup or verification failed | Alert, preserve failure details, and require intervention |

Key state transitions:

- `PREPARED` to `ACTIVE` only when preconditions hold and the lease is created successfully.
- `ACTIVE` to `STOP_REQUESTED` upon kill switch, lease expiry, watchdog heartbeat loss, or safety threshold breach.
- `STOP_REQUESTED` to `CLEANING` must block new fault creation before removing active conditions.
- `CLEANING` to `VERIFYING` only when cleanup actions return results or are recorded as indeterminate for continued reconciliation.
- `VERIFYING` to `RECOVERED` only when post-condition checks pass.
- Any cleanup failure or verification timeout leads to `RECOVERY_FAILED` and triggers alerts.

`RECOVERED` must never be assigned solely because a rule-deletion command returned success. Verify where the fault was enforced that the condition is truly gone and the service is serving again.

## 6. Emergency stop and automatic fault removal procedure

A general workflow applicable across fault injection types:

1. **Receive stop signal:** from operator, kill switch, watchdog, TTL, or SLI/resource thresholds.
2. **Close fault gate:** reject any new fault commands or lease renewals for the stopped experiment.
3. **Mark `STOP_REQUESTED`:** record timestamp, stop source, reason, and last controller state.
4. **Remove fault condition:** delete rules, revert parameters to pre-test values, or release test resources per saved configuration.
5. **Verify target:** re-read actual config and state at the enforcing component; confirm no rules tagged with Experiment ID remain.
6. **Inspect aftereffects:** check connections, queues, circuit breakers, workers, replicas, in-flight transactions, and business data.
7. **Run recovery probes:** send a set of safe requests; verify SLIs, latency, and dependency errors across the defined verification window.
8. **Close or escalate:** transition to `RECOVERED` only when post-conditions pass; otherwise move to `RECOVERY_FAILED`, alert owners, and preserve evidence.

Cleanup must be designed idempotently: calling it once or many times brings the system to the same terminal state with no extra side effects. For instance, deleting an already deleted rule must return an "absent" status; releasing an expired lease must not re-grant it; parameter restoration must use the experiment's saved baseline rather than a generic default that might differ from initial config.

## 7. Saving baseline and restoring exact pre-test state

Never restore by guessing default values. Prior to applying faults, capture sufficient baseline to recreate pre-test state:

- Initial configuration or rules on the exact target.
- Pre-change parameter values and configuration version identifiers.
- State of services, replicas, pools, queues, and related resources.
- Which changes are owned by the experiment versus independent operational changes.
- Version IDs or checksums to detect if another actor updated configuration during the experiment.

During cleanup, revert only changes owned by the experiment. If another valid deployment updated configuration after the test began, do not blindly overwrite the new configuration with the stale baseline. Flag the conflict, halt the overwrite, and escalate to operators to determine the right state.

For network faults, verify rules were deleted at the exact enforcement layer and traffic paths recovered. For resource-limit faults, verify quotas, capacities, or test caps were restored. For process faults, check processes or replicas returned to expected states per recovery runbooks. For test-data faults, run reconciliation and data restoration per dedicated plans; clearing a fault condition does not automatically repair mutated data.

## 8. Handling interrupted or failed cleanup

Cleanup itself can fail: management APIs become unreachable, injectors restart, part of the targets restore while others do not, or delete commands succeed in the control plane without reaching the data plane. Design cleanup to resume safely from recorded state.

Key principles:

- **Track per target:** record cleanup outcomes per target; never mark the whole experiment clean if only a subset restored.
- **Bounded retries:** retry transient errors with backoff and retry caps; avoid infinite retry loops that overload the control plane.
- **Re-read state:** after a cleanup command times out, query actual state before resending. A timeout does not reveal whether the operation failed or succeeded with a lost response.
- **Never re-open faults:** once in `STOP_REQUESTED`, never revert to `ACTIVE` merely because cleanup failed or the controller restarted.
- **Clear alerts:** report which targets remain dirty, which fault conditions persist, last cleanup attempt, and next steps.
- **Preserve audit trails:** store errors, timestamps, Experiment ID, and baseline so operators can resume without guessing.

If both watchdog and controller dispatch cleanup, operations must be concurrency-safe or locked by Experiment ID. Avoid scenarios where two recovery flows write conflicting baselines. A compare-and-set mechanism or short-lived lock ensures only one process owns state updates at a time; the underlying rule-deletion operation itself must still be idempotent.

## 9. Thresholds triggering emergency stop

Thresholds must be set before execution based on SLOs, infrastructure limits, and permitted blast radius. Common signals include:

| Signal group | Example stop conditions |
| --- | --- |
| User experience | Error rate or p95/p99 exceeds threshold over a sustained window |
| Dependencies | Database timeouts, connection errors, or replication lag exceed limits |
| Resources | CPU, memory, disk, file descriptors, or connection pools hit safety limits |
| Queues | Backlog or message age exceeds defined caps |
| Data | Duplicate transactions, lost acknowledged records, or broken business invariants detected |
| Scope | Fault injector impacts outside allowlist or target becomes unidentifiable |
| Test control | Lease expires, heartbeat lost, controller state indeterminate, or safety ack missing |

Do not trigger stops off a single noisy sample where noise is expected. You can require sustained threshold breach over a brief window or multiple corroborating signals, yet retain an instant-stop path for severe conditions such as wrong environment targeted, data corruption, or loss of injector control.

Upon emergency stop, prioritize removing the fault condition and halting impact spread. Only afterward run supplementary recovery actions such as resetting circuit breakers per procedure, draining backlogs, restarting workers, or reconciling data. Those actions need separate criteria; never automate actions that could overwrite data or further disrupt another component.

## 10. Example: stopping a dependency latency experiment

Suppose the team tests fault tolerance when the payment API responds slowly. The injector applies bounded added latency to test requests targeting the intended staging component.

**Before running:**

- Save baseline network rules and target identity.
- Attach Experiment ID, maximum TTL, and owner.
- Confirm stop commands traverse an independent control plane.
- Set stop thresholds based on error SLI, p99, timeouts, and backlogs.
- Prepare probes checking test payments, queue state, and idempotent transactions.

**During execution:**

- Monitor SLIs/SLOs, retries, timeouts, connection pools, and queue depth.
- Log each fault application and lease expiration.
- If a threshold breaches or an operator triggers the kill switch, transition to `STOP_REQUESTED`.

**During cleanup:**

- Block renewals or creation of additional latency rules.
- Delete rules tagged with the Experiment ID.
- Re-read injector state and network config to confirm rules are gone.
- Verify retries and backlogs returned to acceptable levels.
- Send probes to the dependency verifying latency and success rate.
- Reconcile test transactions to catch indeterminate or duplicate operations.

If the rule is removed yet p99 stays elevated due to backlog, the experiment cannot be reported `RECOVERED`. Record explicitly that the fault condition was cleared while the service is still recovering, and continue monitoring or hand off to operations.

## 11. Evidence to capture for every stop

A stop report must show who or what triggered the stop, which fault conditions existed, what cleanup performed, and what evidence confirms final state.

- Experiment ID, target, fault type, parameters, and pre-test baseline.
- Fault start timestamp, TTL/lease limits, and any renewals.
- Stop source: operator, kill switch, watchdog, TTL, or automated threshold.
- Timestamps for `STOP_REQUESTED`, `CLEANING`, `VERIFYING`, and final outcome.
- Per-target cleanup results, including retries and errors.
- Post-removal rule/config state confirming no active fault condition remains.
- SLIs/SLOs, resources, queue depth, replication lag, and pre/post-recovery probes.
- Data reconciliation results, indeterminate transactions, and any supplementary recovery actions.
- Emitted alerts, assigned responders, and open actions if cleanup is incomplete.

Distinguish three outcomes clearly: **fault removed** means the fault condition was cleared; **service recovered** means the service returned to serving criteria; **data verified** means data and transactions were reconciled. An experiment is fully complete only when all three achieve required criteria or gaps are explicitly documented.

## 12. Checklist before permitting fault injection

- [ ] Target and environment constrained by allowlist and verified immediately before applying faults.
- [ ] Experiment ID, owner, fault type, baseline, and maximum duration defined.
- [ ] Emergency stop path is independent of the faulted component or transport path.
- [ ] TTL/lease or watchdog can trigger cleanup if the controller disconnects.
- [ ] Stop commands block new fault generation and lease renewals.
- [ ] Cleanup is idempotent, safely retryable, and tracked per target.
- [ ] Baseline is saved; configuration conflicts are detected before reverting.
- [ ] Stop thresholds cover SLIs, resources, dependencies, data, and blast radius.
- [ ] Probes and post-conditions verify the fault condition disappeared.
- [ ] Handling for `RECOVERY_FAILED`, alerting, and operator handoff is ready.
- [ ] Reports distinguish fault removed, service recovered, and data verified.

Emergency stop and automatic fault removal are integral parts of test design and must be verified before an experiment can cause significant impact. Combining an independent stop path, TTL/lease, watchdog, idempotent cleanup, and post-condition verification lets testing teams bound the lifetime of intentional faults and prove the system returned to a safe state.
