# Initialization, Reset, and Termination of State Sequences

An object or workflow typically has a lifecycle with multiple phases: unready, initialized, processing, completed, failed, or cancelled. State transition testing must verify that the system moves through these phases according to rules, responds appropriately to events, and keeps data consistent.

Three special points in time must be modeled explicitly: **initialization**, **reset**, and **termination**. Initialization establishes the initial ready state; reset returns a finished cycle to a state where a new cycle can start; termination closes the lifecycle of the object or session. If a team confuses these three operations, the system may retain stale data, permit operations after closing, miss releasing resources, or fail to restart safely.

In test design, distinguish the end state of a single run from the permanent terminal state of the object. A job may be `COMPLETED` while its processing session can still be reset to run the next cycle. Once a session is `TERMINATED`, new events must be rejected or handled per the termination contract; the same object must not be arbitrarily restarted.

After this lesson, learners can:

- Identify uninitialized, ready, active, and terminal states.
- Distinguish completing a single cycle from terminating the entire lifecycle.
- Model `initialize`, `reset`, `restart`, `cancel`, and `terminate` events along with their conditions.
- Design tests for repeated initialization, resetting from various states, and events arriving after termination.
- Verify data, cycle identifiers, history, and resources after each transition.
- Select criteria for state, transition, transition-sequence, and invalid-transition coverage.

## 1. States and State Sequences

A **state** describes the current condition of an object at a point in time. An **event** is something that occurs and can trigger a state transition. A **guard** determines when a transition is allowed. An **action** is the work the system performs when a transition is accepted.

Example with a job processing session:

- `UNINITIALIZED`: the object has not been initialized.
- `READY`: initialized and able to start a run.
- `RUNNING`: a run is currently executing.
- `COMPLETED`: the run finished successfully.
- `FAILED`: the run ended due to an error.
- `CANCELLED`: the run was cancelled.
- `TERMINATED`: the object's lifecycle has ended.

The states `COMPLETED`, `FAILED`, and `CANCELLED` are end states of a single run. The object can still continue its lifecycle if rules permit resetting. `TERMINATED` is the terminal state of the entire object in this model.

### 1.1. Components of a Transition

A transition should be described with the structure:

```text
Current state + Event + Guard
    -> Next state + Action + Observable result
```

Example:

```text
READY + start + valid configuration
    -> RUNNING + generate runId and begin processing
```

When designing tests, know clearly:

- How the initial state is established.
- Which event is sent and with what data.
- Which guards pass or fail.
- What target state must be reached.
- Which data, resources, and side effects change.
- What behavior occurs if the event is disallowed.

### 1.2. Initial State and Ready State

The initial state is the starting point of the lifecycle model. It does not necessarily mean the object is ready to accept work.

In this example, `UNINITIALIZED` is the initial state. Once configuration and dependencies pass checks, the `initialize` event moves the object to `READY`. While in `READY`, the system can accept the `start` event.

Distinguishing these two states helps catch defects such as:

- Allowing work to start before configuration is loaded.
- Marking ready even though mandatory connections have not been established.
- Partial initialization succeeding while still permitting usage.
- Repeated initialization overwriting configuration or creating duplicate resources.

### 1.3. Cycle End State vs. Object Terminal State

A run usually ends in `COMPLETED`, `FAILED`, or `CANCELLED`. These mark the end of the current cycle, yet the object can be reset to start another cycle.

`TERMINATED` closes the entire lifecycle. The object accepts no new work; resources needing release have been handled per contract. If running again is required after termination, the system must create a new object or session.

## 2. Distinguishing `initialize`, `reset`, `restart`, and `terminate`

Operation names are sometimes used interchangeably in conversation, yet they carry distinct testing meanings. Specifications must clarify which state and data each operation alters.

| Operation | Purpose | Typical Prior State | Typical Outcome |
|---|---|---|---|
| `initialize` | Create initial configuration and resources so the object is ready | `UNINITIALIZED` | `READY` |
| `start` | Begin a processing cycle | `READY` | `RUNNING` |
| `reset` | Clear data from a finished cycle and prepare a new cycle | `COMPLETED`, `FAILED`, `CANCELLED` | `READY` |
| `restart` | Reset then start again as a combined operation or workflow | Usually from a cycle end state | `RUNNING` after successful reset |
| `cancel` | Stop a running cycle per cancellation policy | `RUNNING` | `CANCELLED` |
| `terminate` | Close object lifecycle, release resources | `UNINITIALIZED`, `READY`, or cycle end states | `TERMINATED` |

`restart` may simply be shorthand for the sequence `reset` then `start`; if the product provides an atomic restart command, test the case where reset succeeds yet start fails as well. Do not assume `restart` equals `initialize`: `initialize` makes an object ready for the first time, whereas `restart` reuses an object that has gone through at least one cycle.

### 2.1. Illustrative Lifecycle Rules

To keep a consistent model throughout this lesson, assume a system managing a job processing session with these rules:

1. A new object starts in `UNINITIALIZED`.
2. `initialize` succeeds only when configuration is valid and mandatory dependencies are ready; success moves to `READY`.
3. If initialization fails, the object stays in `UNINITIALIZED`, retaining no partial resources or initialization data. Retries are allowed after fixing conditions.
4. `start` is accepted only from `READY`; on starting, the system creates a new run identifier (`runId`) and moves to `RUNNING`.
5. An active run ends with exactly one of three outcomes: `COMPLETED`, `FAILED`, or `CANCELLED`.
6. `reset` is accepted only from `COMPLETED`, `FAILED`, or `CANCELLED`; it clears temporary data of the current run, retains shared configuration, and returns the object to `READY`.
7. `reset` is rejected while `RUNNING`, because doing so could lose unfinished work. To stop first, the run must be cancelled before resetting.
8. `terminate` is accepted from `UNINITIALIZED`, `READY`, `COMPLETED`, `FAILED`, or `CANCELLED`. Direct termination while `RUNNING` is disallowed; it must complete or cancel first.
9. After `TERMINATED`, all other lifecycle events are rejected without altering data.
10. To run a new lifecycle after `TERMINATED`, the system must create a new object.

This is an illustrative model. In an actual product, resetting from `READY`, terminating directly while `RUNNING`, or reinitializing after terminate might be allowed. Such behaviors must be confirmed and explicitly modeled instead of guessed.

## 3. State Model for Initialization, Reset, and Termination

### 3.1. State Definition Table

| State | Meaning | Characteristic Data/Resources | Primary Valid Events |
|---|---|---|---|
| `UNINITIALIZED` | Not initialized | No runtime configuration or session resources | `initialize`, `terminate` |
| `READY` | Initialized, no active run | Shared config ready; no run executing | `start`, `terminate` |
| `RUNNING` | A run is active | Has `runId`, progress, and temporary data | `complete`, `fail`, `cancel` |
| `COMPLETED` | Run ended successfully | Final result and run history recorded | `reset`, `terminate` |
| `FAILED` | Run ended due to error | Error info and run history retained per policy | `reset`, `terminate` |
| `CANCELLED` | Run ended via cancellation | Cancel reason and run history retained per policy | `reset`, `terminate` |
| `TERMINATED` | Object lifecycle closed | Runtime resources released; no active runs | No valid lifecycle events |

### 3.2. State Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> UNINITIALIZED
    UNINITIALIZED --> READY: initialize succeeds
    UNINITIALIZED --> UNINITIALIZED: initialize fails / keep clean state
    READY --> RUNNING: start
    RUNNING --> COMPLETED: complete
    RUNNING --> FAILED: fail
    RUNNING --> CANCELLED: cancel
    COMPLETED --> READY: reset
    FAILED --> READY: reset
    CANCELLED --> READY: reset
    UNINITIALIZED --> TERMINATED: terminate
    READY --> TERMINATED: terminate
    COMPLETED --> TERMINATED: terminate
    FAILED --> TERMINATED: terminate
    CANCELLED --> TERMINATED: terminate
    TERMINATED --> [*]
```

The diagram shows `TERMINATED` as the final state of an object. Run outcome states retain a path back to `READY` via `reset`. Initialization failure is depicted as an attempt leaving `UNINITIALIZED` unchanged; if the product needs to store a separate initialization-error state, add `INIT_FAILED` and define corresponding retry/terminate transitions.

### 3.3. Diagram of a Sequence with Reset and Termination

```mermaid
flowchart LR
    A[UNINITIALIZED] -->|initialize| B[READY]
    B -->|start| C[RUNNING]
    C -->|complete / fail / cancel| D[Run end state]
    D -->|reset| B
    D -->|terminate| E[TERMINATED]
    B -->|terminate| E
```

A valid sequence might be:

```text
UNINITIALIZED
  -> READY
  -> RUNNING
  -> COMPLETED
  -> READY       (reset)
  -> RUNNING     (new run)
  -> FAILED
  -> READY       (reset)
  -> TERMINATED  (terminate)
```

This sequence verifies not only individual transitions but also object reusability across multiple runs.

## 4. Defining Initialization Behavior

Initialization typically involves validating configuration, loading data, creating resources, registering event listeners, and connecting dependencies. An `initialize` operation can fail partway through; hence tests must verify state and resources after both success and failure.

### 4.1. Successful Initialization

When configuration is valid and required dependencies are ready:

- State transitions from `UNINITIALIZED` to `READY`.
- Configuration is loaded accurately.
- Mandatory resources are created exactly once.
- Required runtime details are observable.
- The object can accept `start`.

### 4.2. Failed Initialization

When configuration is wrong or dependencies are unready:

- The object must not be marked `READY`.
- No partial resources or event subscriptions are left behind outside policy.
- Returns an error identifying the cause per contract.
- Allows retrying if the error is recoverable and policy permits.
- Does not corrupt other data or objects.

Failed initialization tests should observe state, resources, and retry capability. Checking only an error message is insufficient: the object might return an error while still leaking sockets, threads, or temporary records.

### 4.3. Repeated Initialization

In this model, `initialize` is valid only in `UNINITIALIZED`. Calling `initialize` again in `READY` is an invalid transition. The system must return an error per contract and keep existing configuration, resources, and state unchanged.

If the product intends `initialize` to be idempotent—meaning calling it again creates no extra resources and returns the ready state—document that as a dedicated rule. Do not assume repeated `initialize` calls are always permitted.

## 5. Defining Reset Behavior

Reset is not merely assigning the state back to `READY`. It must define which data is cleared, which data is retained, how run identifiers change, and how stale events are handled.

### 5.1. Data Cleared vs. Data Retained

In the illustrative model:

| Data Category | Behavior on Reset | Reason |
|---|---|---|
| Current run progress | Cleared | Do not carry old progress into new run |
| Current run outcome | Removed from active context; saved to history per policy | Do not display old outcome as new outcome |
| Prior run error | Cleared from active state; kept in history if needed | Do not let old error affect new run |
| Cancellation or completion flags | Reset to not-yet-occurred | Prepare new cycle |
| Shared configuration | Retained | No need to reinitialize the entire object |
| Audit logs | Retained per retention policy | Preserve traceability |
| Old `runId` | No longer the active run | Prevent stale events from updating the new run |
| New run identifier | Generated when next run starts | Distinguish cycles |

If reset deletes all history or alters configuration, that is a different behavior that must be clearly specified. Never use the word "reset" without specifying the scope of affected data.

### 5.2. Reset Only After a Cycle Ends

Per the illustrative model, reset is valid only from `COMPLETED`, `FAILED`, or `CANCELLED`. While `RUNNING`, reset is rejected because it could discard active work.

To stop a run and prepare again, the event sequence must be:

```text
RUNNING --cancel--> CANCELLED --reset--> READY
```

Tests must verify reset does not wipe data of an actively running execution. If the system has an atomic cancel-and-reset mechanism, explicitly model the steps or intermediate states of that mechanism.

### 5.3. Repeated Reset

In this model, after a successful reset, the object is in `READY`. A subsequent reset from `READY` is invalid because no new cycle has finished to be reset. The system preserves the ready state and data.

If the product allows resetting `READY` to clear draft data, add a dedicated rule. Distinguish clearing draft data from resetting a completed run.

### 5.4. Stale Events Arriving After Reset

A major risk arises in asynchronous systems. An old run may send callbacks or messages that arrive late after reset has prepared a new run.

Example:

1. Run A starts with `runId=A`.
2. A is cancelled and the object is reset.
3. Run B starts with `runId=B`.
4. A slow callback from A arrives while B is running.

The system must identify the callback as belonging to A and prevent it from updating B's progress, outcome, or state. Tests must verify the stale event is ignored or logged as outdated per contract.

## 6. Defining Termination Behavior

`terminate` closes the object's lifecycle. Actions may include stopping schedulers, unregistering event listeners, closing connections, freeing memory, closing files, and blocking new requests.

### 6.1. Conditions for Termination

Per the illustrative model, termination is allowed from `UNINITIALIZED`, `READY`, `COMPLETED`, `FAILED`, or `CANCELLED`. Direct termination from `RUNNING` is disallowed; work must finish or cancel first.

After termination:

- State is `TERMINATED`.
- Runtime resources are released per contract.
- No active work remains.
- No further `initialize`, `start`, `reset`, or `cancel` is accepted.
- Late events must not revive the object.

### 6.2. Terminate Is Not Reset

Reset prepares for a new run; terminate closes the object. Calling terminate and then reset on the same object is an invalid transition in the model.

If a product needs reinitialization after closing, clarify whether that constitutes a new lifecycle or a `CLOSED` state that can be reopened. This affects identifiers, resources, history, and consistency with late events.

### 6.3. Terminating While Running

If a system allows immediate closing while processing, it must specify how active work is handled: cancel immediately, wait for completion, save checkpoint state to resume, or roll back. It is impossible to test accurately with just a phrase like "close session."

In this lesson's model, terminating while `RUNNING` is rejected. Users must send `cancel`, wait for `CANCELLED`, and then terminate. This yields an easily verifiable sequence:

```text
RUNNING -> CANCELLED -> TERMINATED
```

### 6.4. Events After Termination

All lifecycle events after `TERMINATED` are rejected under the model. Tests must check:

- State remains `TERMINATED`.
- No new `runId` is created.
- No resources are reallocated.
- Completion history is not overwritten.
- No side effects occur, such as writing data or sending success notifications.

If the API returns a specific error code for a closed object, that code must be defined in the contract. What matters is that the event does not move the object back to an active state.

## 7. Valid and Invalid Transition Table

The following table summarizes behavior in the illustrative model. "Keep unchanged" means state and related data are not modified beyond allowed error responses or logs.

| Current State | Event | Condition | Next State | Result |
|---|---|---|---|---|
| `UNINITIALIZED` | `initialize` | Valid config and dependencies | `READY` | Initialization succeeds |
| `UNINITIALIZED` | `initialize` | Invalid config or dependencies | `UNINITIALIZED` | Return error; retain no partial resources |
| `UNINITIALIZED` | `terminate` | Always allowed | `TERMINATED` | Close uninitialized object |
| `READY` | `start` | Start conditions satisfied | `RUNNING` | Create `runId` and begin processing |
| `READY` | `initialize` | Already initialized | `READY` | Reject duplicate initialize |
| `READY` | `reset` | No finished run yet | `READY` | Reject reset; keep config unchanged |
| `READY` | `terminate` | Always allowed | `TERMINATED` | Release resources |
| `RUNNING` | `complete` | Processing succeeded | `COMPLETED` | Save final outcome |
| `RUNNING` | `fail` | Terminal error occurred | `FAILED` | Save error and related outcome |
| `RUNNING` | `cancel` | Cancellation accepted | `CANCELLED` | Stop work and record cancellation |
| `RUNNING` | `reset` | Any | `RUNNING` | Reject; do not clear active run data |
| `RUNNING` | `terminate` | Any | `RUNNING` | Reject; must complete or cancel first |
| `COMPLETED` | `reset` | Always allowed | `READY` | Clear run context, retain history |
| `FAILED` | `reset` | Always allowed | `READY` | Clear error from active context, retain history |
| `CANCELLED` | `reset` | Always allowed | `READY` | Prepare new run |
| `COMPLETED`, `FAILED`, `CANCELLED` | `terminate` | Always allowed | `TERMINATED` | Close lifecycle |
| `TERMINATED` | Any lifecycle event | Any | `TERMINATED` | Reject; no side effects |

In a real implementation, an invalid event may return an error code, be ignored, or be logged. The response method must follow the contract; tests must verify both state and effects, not just how errors are formatted.

## 8. Designing Tests for Initialization, Reset, and Termination Sequences

### 8.1. Initialization Testing

Required cases:

- Initialize with valid configuration and ready dependencies.
- Initialize with missing or wrong configuration.
- Initialize when a required dependency is unavailable.
- Retry after the error condition has been fixed.
- Call `initialize` a second time when the object is already `READY`.
- Call `start` before `initialize`.

For failed initialization, verify the object stays in the initial state, leaks no resources, and can retry if policy permits.

### 8.2. Reset Testing

Try resetting after each cycle end state:

- `COMPLETED -> READY`.
- `FAILED -> READY`.
- `CANCELLED -> READY`.

For each case, verify:

- Temporary data from the old run no longer exists in the new context.
- Shared configuration remains intact.
- History of the old run is retained per policy.
- The new run receives a different identifier.
- Prior outcome, error, or cancellation flags do not affect the new run.
- Can `start` again after reset.

Add cases for calling `reset` when `UNINITIALIZED`, `READY`, `RUNNING`, and `TERMINATED` to verify invalid transitions.

### 8.3. Termination Testing

Try `terminate` from each permitted state and verify resources are released. Try `terminate` from `RUNNING` to verify rejection per model. After `terminate`, send `initialize`, `start`, `reset`, and old callbacks to ensure the object does not become active again.

### 8.4. Testing Sequences Longer Than One Run

Some defects appear only after resetting and running again. For example, counters fail to reset to 0, listeners get registered multiple times, old results linger in cache, or callbacks from the previous run overwrite the new result.

Test at least one sequence with two runs, such as:

```text
initialize -> start -> complete -> reset
           -> start -> fail -> reset -> terminate
```

Verify each run has its own identifier, history is not overwritten, and resource counts do not grow abnormally after each cycle.

## 9. Sample Test Cases

| ID | Objective | Preconditions / Event Sequence | Expected Result |
|---|---|---|---|
| TC-LIFE-001 | Successful initialization | `UNINITIALIZED`; valid config; dependencies ready; call `initialize` | Transitions to `READY`; resources created exactly once |
| TC-LIFE-002 | Clean failed initialization | `UNINITIALIZED`; missing required config; call `initialize` | Remains `UNINITIALIZED`; returns error; no partial resources or data |
| TC-LIFE-003 | Retry after failed initialization | Init failed; fix config; call `initialize` again | Transitions to `READY`; no duplicate resources from prior attempt |
| TC-LIFE-004 | Prevent duplicate initialization | Object is `READY`; call `initialize` second time | Rejected; stays `READY`; config and resource count unchanged |
| TC-LIFE-005 | Disallow start before init | Object is `UNINITIALIZED`; call `start` | Rejected; stays `UNINITIALIZED`; no `runId` created |
| TC-LIFE-006 | Start a run | Object is `READY`; call `start` | Transitions to `RUNNING`; new `runId` generated |
| TC-LIFE-007 | Reset after completion | `RUNNING -> COMPLETED`; call `reset` | Transitions to `READY`; temporary data cleared; run history kept |
| TC-LIFE-008 | Reset after failure | `RUNNING -> FAILED`; call `reset` | Transitions to `READY`; old error no longer active error |
| TC-LIFE-009 | Reset after cancellation | `RUNNING -> CANCELLED`; call `reset` | Transitions to `READY`; cancel flag cleared from new context |
| TC-LIFE-010 | Do not reset while running | Object is `RUNNING`; call `reset` | Rejected; stays `RUNNING`; progress and `runId` unchanged |
| TC-LIFE-011 | Do not reset without a finished cycle | Object is `READY`; call `reset` | Rejected; stays `READY`; no new run created |
| TC-LIFE-012 | Start again after reset | `COMPLETED -> reset -> READY`; call `start` | Transitions to `RUNNING`; `runId` differs from previous run |
| TC-LIFE-013 | Terminate when ready | Object is `READY`; call `terminate` | Transitions to `TERMINATED`; resources released |
| TC-LIFE-014 | Do not terminate directly while running | Object is `RUNNING`; call `terminate` | Rejected; stays `RUNNING`; in-use resources not released mid-run |
| TC-LIFE-015 | Cancel then terminate | `RUNNING -> cancel -> CANCELLED -> terminate` | Transitions to `TERMINATED`; no active work remains |
| TC-LIFE-016 | Reject events after terminate | Object is `TERMINATED`; call `initialize`, `start`, `reset` | All rejected; state and data unchanged |
| TC-LIFE-017 | Ignore stale callback after reset | Run A cancelled and reset; Run B running; Run A callback arrives late | Run A callback does not alter B's state, progress, or outcome |

The tests above are examples for the stated model. If a product has a different contract for repeated initialize, resetting from `READY`, or terminating while running, adjust the model and expected results before using them as acceptance criteria.

## 10. State Sequence Coverage Criteria

### 10.1. State Coverage

Ensure every state in scope is reached at least once. State coverage verifies the system can reach `UNINITIALIZED`, `READY`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`, and `TERMINATED`.

However, reaching each state does not prove all transitions work. A test may reach `READY` via initialization without testing `READY` after reset.

### 10.2. Transition Coverage

Every valid transition in the model must execute at least once. In particular, test reset paths from all of `COMPLETED`, `FAILED`, and `CANCELLED`, because they may use different cleanup logic.

### 10.3. Transition-Pair and Sequence Coverage

Transition-pair coverage checks two consecutive transitions. Examples:

- `RUNNING -> COMPLETED -> READY`.
- `RUNNING -> FAILED -> READY`.
- `RUNNING -> CANCELLED -> READY`.
- `CANCELLED -> READY -> RUNNING`.
- `COMPLETED -> TERMINATED`.

Longer sequences catch cumulative defects such as duplicate listeners, unreset counters, resource leaks, or stale callbacks affecting a new run.

### 10.4. Invalid Transition Coverage

Test wrong-state events: `start` before `initialize`, `reset` while `running`, `terminate` while `running`, `start` after `completed` without `reset`, or any event after `terminate`. Each case must verify state and data are not altered improperly.

### 10.5. Failure and Recovery Coverage

Beyond happy paths, test initialization failure, processing failure, cancellation, post-failure reset, and retry. The goal is proving the object can recover to a valid state without carrying corrupted data or leftover resources.

## 11. Invariants to Verify

An invariant is a condition that must always hold true across states or transition sequences in scope.

In the illustrative model:

- An object has at most one run in `RUNNING` state.
- `RUNNING` must have an active `runId`.
- `READY` has no active running execution.
- `COMPLETED`, `FAILED`, and `CANCELLED` each have one final outcome for the corresponding run.
- Reset does not delete audit history if policy requires keeping history.
- After reset, temporary data from the old run does not appear as data of the new run.
- After `TERMINATED`, no runtime resources or active tasks remain outside what is permitted to be retained.
- Events carrying an old `runId` cannot change the state of a new run.
- A single run cannot simultaneously hold two different end states.

These invariants should be checked after every step in a sequence, not only at the final state. Checking only at the end lets a transient wrong state cause side effects and then get masked.

## 12. Controlling Repeatability and Test Isolation

Lifecycle tests are easily affected by leftover state from earlier tests. For stable results:

- Create an independent object or session for each test whenever possible.
- Use fixtures or helper APIs to deterministically establish initial state.
- Do not reuse a `TERMINATED` object for a subsequent test.
- Log `runId`, object identifier, and event order.
- Freeze time or external dependencies when they affect state transitions.
- Wait for async events to finish using observable conditions instead of fixed delays where possible.
- Clean up resources in teardown and verify cleanup succeeded.

If a test needs to verify reset, do not recreate a brand-new object between two runs because doing so fails to test reusing the same object. Conversely, terminate tests need their own objects so they do not disrupt other tests.

## 13. Common Misconceptions

**"Completed means the object has completely terminated."** Completed may only be the outcome of a single run. The object can still reset and run again if the model allows.

**"Reset is the same as initialize."** Initialize establishes the ready state for the first time; reset cleans the context of a finished cycle and prepares a new cycle. Data kept and cleared may differ.

**"Restart is always a single transition."** Restart may consist of reset then start. Define behavior when one step succeeds and the next fails.

**"Terminate can be called at any time."** If the object is running, specify whether work is cancelled, awaited, or rolled back. Never assume immediate release is valid.

**"Resetting the state label is enough."** Changing only the status label without clearing old data, changing run ID, or handling late callbacks can leave the new run with wrong data.

**"If an event is invalid, it doesn't need testing."** Invalid transitions are a major source of bugs. Verify the system rejects safely without creating side effects.

**"Testing one cycle is enough."** Leaks, duplicate listeners, and stale data often show up only after multiple resets and reruns.

## 14. Test Design Checklist

Before finalizing the test suite, review:

- Have initial state and ready state been distinguished?
- Does `initialize` have clear conditions, failure outcomes, and duplicate-call rules?
- Is ending one run distinguished from terminating the entire object?
- From which states is `reset` permitted?
- Which data is cleared, which is kept, and how do run identifiers change?
- Is resetting while running rejected, or is there a clear cancellation workflow?
- Does `terminate` specify conditions, resources, and post-termination behavior?
- How are post-terminate events and stale callbacks handled?
- Have success, failure, cancellation, and retry paths all been tested?
- Have state, transition, transition-pair, and invalid-transition coverage been addressed?
- Are invariants verified after critical steps?
- Are tests independent, repeatable, and cleaning up resources properly?

## 15. Self-Check Questions

1. Why must `COMPLETED` be distinguished from `TERMINATED`?
2. In the lesson's model, why is resetting while `RUNNING` rejected?
3. After reset, which data should be cleared and which may need to be retained?
4. A callback from an old run arrives after a new run has started. What must the system guarantee?
5. Why is checking state coverage insufficient to prove a state sequence is correct?
6. If `initialize` fails partway through, what must be verified before retrying?

**Suggested Answers:**

1. `COMPLETED` ends a single run, yet the object can reset to run again; `TERMINATED` closes the entire lifecycle and accepts no new events.
2. Because resetting could erase data of active work. Per the model, you must cancel so the run ends before resetting.
3. Clear progress, results, and errors from the active context; keep shared configuration and audit history per policy; never reuse an old run ID.
4. Old callbacks must be identified by run ID/generation and must not alter state, progress, or outcomes of the new run.
5. You can visit every state while missing a transition, a guard condition, or a buggy event sequence. Transition and sequence coverage are needed.
6. Verify the state remains clean, partial resources and event subscriptions have been released, the error is reported accurately, and retries do not create duplicate resources.

## 16. Key Takeaways for Lifecycle Testing

- Initialize establishes the initial ready state; reset prepares a new cycle; terminate closes the object's lifecycle.
- Distinguish a single run's end state from the object's permanent terminal state.
- Each transition needs a prior state, event, condition, post-state, and observable action.
- Clearly define cleared data, retained data, run ID, and history after reset.
- Test failed initialization, duplicate initialization, wrong-state resets, and post-termination events.
- Handle stale callbacks and messages so they cannot affect new cycles.
- Combine state, transition, sequence, invalid-transition, and invariant coverage.
