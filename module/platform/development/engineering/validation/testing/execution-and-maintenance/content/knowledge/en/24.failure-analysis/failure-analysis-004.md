# Minimizing Failure Scenarios Without Losing the Triggering Condition

When a test fails, the original inputs and execution sequence often contain far more detail than necessary to trigger the fault. Minimizing the scenario strips away unrelated noise, yielding a shorter, clearer, faster-running reproduction case. However, if you accidentally remove necessary data, initialization steps, timing conditions, or concurrent interactions, the failure can vanish. A tiny reproduction that no longer exhibits the original fault will mislead the team into wrong conclusions.

In failure analysis, the objective is to find the simplest possible scenario that preserves **both the triggering condition and the failure signature**. Minimization must be repeatable, log every change, and maintain links to the original evidence. This lesson covers how to minimize inputs, data, operation sequences, configurations, and execution conditions without losing the cause under investigation.

## 1. Defining Exactly What Must Be Preserved

Before altering a failing scenario, specify the failure using an observable verification condition. This condition is called a *failure oracle*—the criterion confirming a run still reproduces the exact fault.

A solid failure oracle should specify:

- Which test or operation is failing.
- Which assertion, exception, response code, or erroneous state must appear.
- Which components and environments are involved.
- What input conditions, initial state, and sequence are likely triggering the fault.
- Secondary signatures to preserve, such as request IDs, log signatures, or trace spans.

Avoid overly broad criteria like "command exits non-zero" or "test does not pass." During minimization, a new configuration mistake can make the command exit non-zero even after the original bug disappears, causing the process to retain an unrelated scenario.

For example, if the original failure is an API returning `500` when updating an order with two line items and one discount line, the failure oracle should require the exact endpoint, the same server error type, or the same business error code. A `401` due to an expired token does not count as a successful reproduction just because the request failed.

### Distinguishing Reproducing the Symptom from Reproducing the Cause

A minimized scenario may retain the failure symptom without retaining the root cause. For instance, changing input data could trigger a different exception on the exact same line of code. Alongside the failure oracle, record identifying signatures such as exception type, error code, stack frame, request/trace ID, or violated invariant.

If the failure is non-deterministic, the oracle can be probabilistic rather than single-run. Define the trial count and acceptance threshold prior to minimizing—for example, the failure must occur at least 4 times out of 10 runs under identical conditions. Specific thresholds depend on test stability and cost; keep the rule constant throughout comparison.

## 2. Freezing Original Evidence and Initial Conditions

Before minimizing, save an unmodified baseline copy. The original copy lets you revert whenever a reduction step eliminates the fault or introduces a different failure.

Record at minimum:

- Commit SHA or artifact digest, test suite version, and test ID.
- Execution command, arguments, non-sensitive environment variables, and runner configuration.
- Runtime, dependency, OS, browser, or involved service versions.
- Input data, random seeds, snapshots, and initial system state.
- Operation sequence, event ordering, timestamps, and concurrency details if applicable.
- Original logs, reports, screenshots, videos, network traces, and error codes.
- Observed run count, failure count, and success count.

Never include secrets or personal data in the reproduction package. If sensitive data is required for the fault to occur, generate an anonymized dataset retaining structural properties; verify that the anonymized version reproduces the same error before using it as input for minimization.

Create a dedicated working copy and record checksums for the baseline package if integrity preservation is required. Each reduction step should produce a new version or small commit so you can compare and roll back.

## 3. Controlled Minimization Workflow

Follow this general workflow:

```mermaid
flowchart TD
    A[Freeze original failing run] --> B[Define failure oracle]
    B --> C[Confirm stable reproduction]
    C --> D[Choose one dimension to minimize]
    D --> E[Try removing or simplifying]
    E --> F{Does the same failure still occur?}
    F -->|Yes| G[Accept change and record]
    G --> D
    F -->|No| H[Revert change]
    H --> I[Try smaller slice or another dimension]
    I --> D
    D --> J[Re-verify minimized reproduction]
    J --> K[Save reproduction bundle and history]
```

Follow these principles:

1. Select a single dimension to minimize per iteration—e.g., input item count or operation step count.
2. Create a smaller candidate from the current baseline.
3. Run the exact command, environment, and defined failure oracle.
4. If the same failure occurs per defined criteria, accept the candidate and log the change.
5. If the failure vanishes, a different failure appears, or results are unreliable, revert the candidate.
6. When no further reduction is possible along that dimension, move to another dimension.
7. Rerun the final minimized version multiple times to verify stability.

Never change data, configuration, and operation order simultaneously in a single trial. If the failure vanishes, you will not know which change removed the triggering condition.

## 4. Minimizing Inputs and Data

Inputs can be JSON, CSV, binary files, strings, lists of records, request bodies, or structures produced by property-based testing. Reduce data layer by layer:

- Remove optional fields or fields never read by the failing code.
- Reduce element counts in arrays, lists, or record sets.
- Shorten strings, character counts, or nesting depth.
- Simplify values while preserving required types, relations, and constraints.
- Remove records not participating in the failing relationship.
- Try smaller boundary values if the fault depends on size, length, or count.

Never assume smaller data is automatically equivalent. A fault may rely on duplicate keys, record ordering, foreign key relationships, total element count, encoding, Unicode characters, exact length, or a specific null value. Document which properties must be preserved.

### Example: Minimizing a JSON Request

Suppose the original request contains many fields:

```json
{
  "customer": {"id": "test-17", "region": "north", "label": "demo"},
  "items": [
    {"sku": "A", "quantity": 1, "discount": 0},
    {"sku": "B", "quantity": 2, "discount": 15},
    {"sku": "C", "quantity": 1, "discount": 0}
  ],
  "currency": "VND",
  "note": "test checkout",
  "source": "web"
}
```

If the failure oracle indicates a fault in discount calculation on a line item, iteratively remove `note`, `source`, unused customer attributes, and unrelated line items. After each edit, resend the request on synthetic data and confirm the exact calculation error still occurs. Do not remove `discount` or break the relationship between `quantity` and discount value until you know whether they trigger the fault.

### Minimizing Relational Structures

For relational data, preserve minimal structural validity. For instance, if an order references a customer and order lines reference products, deleting the customer first may cause the test to fail with a foreign key error instead of the target fault. Minimize by dependency groups: retain the customer, order, and one required product; drop uninvolved entities.

If data is schema-generated, use a generator or factory to build small yet valid inputs. Save the seed and generator version. After structural edits, validate against the schema before running the test to avoid mistaking invalid-data errors for the original bug.

## 5. Using Delta Debugging to Reduce Input Sets

Delta debugging partitions an input and drops slices to locate a smaller subset that still fails. Given a list of elements or operations, the general procedure is:

1. Partition the current set into `n` chunks.
2. Test each complement (current set minus one chunk).
3. If a complement still produces the same failure, keep that complement and start a new round.
4. If no complement retains the failure, increase granularity to try smaller chunks.
5. Stop when no single element can be removed while still satisfying the failure oracle.

The result is typically *1-minimal*: removing any single element drops the failure. It is not guaranteed to be the global minimum, as another combination might be smaller without being discovered by the search.

Illustrative pseudocode for testing removal of independent elements:

```python
def still_fails(candidate):
    # Run in the reproduction environment and verify the exact failure oracle.
    ...

def partition_ranges(length, parts):
    base, extra = divmod(length, parts)
    result = []
    start = 0
    for index in range(parts):
        width = base + (1 if index < extra else 0)
        end = start + width
        result.append((start, end))
        start = end
    return result

def reduce_items(items):
    current = list(items)
    granularity = 2

    while len(current) >= 2:
        ranges = partition_ranges(len(current), min(granularity, len(current)))
        reduced = False

        # Try complements first: drop a contiguous slice from the current set.
        for start, end in ranges:
            candidate = current[:start] + current[end:]
            if candidate and still_fails(candidate):
                current = candidate
                granularity = max(2, granularity - 1)
                reduced = True
                break

        if reduced:
            continue

        # If no complement preserves the failure, try individual slices.
        for start, end in ranges:
            candidate = current[start:end]
            if candidate and still_fails(candidate):
                current = candidate
                granularity = max(2, granularity - 1)
                reduced = True
                break

        if reduced:
            continue

        if granularity >= len(current):
            break
        granularity = min(len(current), granularity * 2)

    return current
```

This is illustrative pseudocode, not a general-purpose delta debugging implementation. It uses index ranges so duplicate values in the input are not deleted together by mistake. For relational data, add dependency checks so only valid candidates are tested. `still_fails` must enforce the same failure oracle, environment, and repetition rules defined upfront.

## 6. Minimizing Operation Sequences and System State

For sequence-dependent faults, the input is not just data—it is the sequence of actions. Suppose a test has 15 steps: create cart, add item, change address, apply coupon, update quantity, simulate payment, and more. Try removing unneeded groups of steps first, then trim individual steps.

When reducing sequences, preserve:

- Preconditions and initial state required by the fault.
- Relative ordering among related operations.
- Steps that create or mutate resources used by the fault.
- Synchronization points, transaction boundaries, or required async events.
- Cleanup steps if cleanup impacts subsequent runs.

For example, a fault happens only when updating a record after the cache refreshes. Removing the cache refresh makes the error vanish; that step is part of the triggering condition even though it does not fail itself. You may simplify how the cache entry is populated, but you cannot discard the corresponding cache state.

### Minimizing State Machines

For state-transition bugs, map the required states and transitions. Drop transitions that do not reach the failing state, while honoring invariants such as "order must be confirmed before payment." If dropping a step puts the system into a state impossible in production, the resulting error no longer represents a real scenario.

If a test depends on leftover data, identify the exact pre-existing data needed before execution. Build a minimal fixture to construct that state directly if possible; document how the fixture simulates the state and verify equivalence to the original state.

## 7. Minimizing Time-, Concurrency-, and Randomness-Dependent Failures

Race conditions, timeouts, and flaky tests easily vanish during minimization because investigation alters timing. Never default to serializing parallel tests or inserting arbitrary delays.

### Time Conditions

- Record clocks, timezones, timestamps, and wait durations of each step.
- If the fault involves date/time logic, use a simulated clock or fixed time in tests when architecture permits.
- Preserve relative event timing—e.g., the second request arrives before the first finishes.
- Replace fixed delays with synchronization points when doing so preserves the original contention window.
- Never raise timeouts so high that they mask the timeout bug under investigation.

### Concurrency Conditions

- Record worker/thread/process counts, launch order, and involved barriers/locks.
- Retain at least the operations participating in the race; remove unrelated workers step by step.
- Save seeds or scheduling traces if the framework supports deterministic scheduling.
- Never serialize operations if the bug requires overlapping execution.
- If the failure appears only under high load, step down load gradually and record the threshold where the error disappears.

### Randomness Conditions

- Record the seed, generator version, and data generation parameters.
- Reproduce with the original seed before modifying data.
- When reducing, keep the seed or save the generated input directly so the generator does not emit a different sequence.
- Distinguish an intermittent failure from a stable failure oracle through repeated trials.

For intermittent faults, "not seeing the error in one run" is insufficient to reject a candidate. Execute the predefined number of trials. For low-probability bugs, simplifying the scenario can change failure probability; report failure frequencies before and after minimization rather than a bare pass/fail.

## 8. Minimizing Configuration and Environment

Configuration includes feature flags, environment variables, service versions, browsers, dependencies, account permissions, resource limits, and runner options. Change configuration one field at a time and record old/new values.

A sensible sequence:

1. Keep the environment fixed and reduce data first.
2. With a small input established, try removing unrelated feature flags or parameters one by one.
3. Keep component versions linked to the stack trace or failing protocol.
4. Replace dependent services with stubs/fakes only when the stub preserves the fault-triggering behavior.
5. If replacing a real service with a stub makes the failure disappear, treat that as evidence that the service or integration interaction is involved; do not treat the stub as an equivalent environment.

Never strip security configurations or required permissions simply to make tests easier to run. If the bug involves authorization, preserve the failing identity and role. If it involves TLS, preserve the matching protocol/certificate setup in the test environment. If it happens only with one dependency version, lock that version in the reproduction bundle.

When shrinking an environment from multiple services down to one, verify the protocol, data, and timing of replaced services. A mock returning instantaneously can eliminate real race conditions or retry behaviors.

## 9. Acceptance Criteria for a Minimized Reproduction

Do not evaluate a minimization by size alone. It must meet these criteria:

- **Same failure oracle:** the failure exhibits the defined type, assertion, or technical signature.
- **Sufficiently stable reproduction:** trial count and failure rate meet the agreed threshold.
- **Minimal meaningful input:** every remaining field, step, and config setting has a reason to stay.
- **Valid conditions:** remaining data and state remain reachable in the real system.
- **Repeatable:** includes required command, seed, config, environment, and dependencies.
- **Traceable:** links back to the original test run, report, logs, and initial evidence.
- **Safe:** data is synthetic or sanitized, free of unnecessary secrets and personal data.

A smaller reproduction may take longer overall if multiple repetitions are needed to catch an intermittent bug. Balance input size, reproduction reliability, and execution cost; never sacrifice reliability just to hit the fewest steps.

## 10. Recording Minimization History for Developer Handoff

Every trial must be logged so others understand why particular data or steps were kept. A simple history table can look like:

| Version | Change | Oracle Result | Decision |
| --- | --- | --- | --- |
| R0 | Original, 12 operations, 8 records | Same failure 5/5 times | Keep as baseline |
| R1 | Removed 3 unrelated description fields | Same failure 5/5 times | Accept |
| R2 | Removed third product record | Same failure 5/5 times | Accept |
| R3 | Removed cache refresh step | Original failure disappeared | Revert; step is required |
| R4 | Kept cache refresh, dropped 4 other ops | Same failure 5/5 times | Accept |

The numbers in this table only illustrate record-keeping. The handoff package should include:

- Description of the original failure and failure oracle.
- Minimal reproduction along with the exact run command.
- Initial state setup and cleanup steps.
- Synthetic data, seeds, config, and environment versions.
- History of attempted edits, reverted edits, and reasons.
- Logs, reports, and evidence linked to both the original run and minimized version.
- Reproduction frequency and remaining limitations.

The fixing team can use the minimized reproduction to write a regression test. When writing the regression test, aim assertions directly at the violated invariant or faulty behavior; avoid copying unnecessary random data. After fixing, run the minimized case to verify the fault is gone and run related tests to ensure no new regressions are introduced.

## 11. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Checking only exit code or failed status | Retains unrelated errors created by minimization | Use a failure oracle with a specific error signature |
| Changing multiple factors at once | Unknown which change erased the bug | Vary only one dimension per round |
| Ignoring preconditions | Creates an impossible state in production | Record and verify invariants and initial state |
| Concluding after a single rerun | Misses intermittent failures | Predefine trial counts and reproduction thresholds |
| Mocking services too early | Loses integration or timing bugs | Keep environment close to original until dependencies are understood |
| Deleting original data after minimizing | Loses comparability and traceability | Preserve baseline and version history |
| Keeping only the smallest reproduction | Loses context needed for investigation | Retain both original and minimized bundles |

## 12. Completion Criteria

A minimization process is ready for handoff when:

- The original failure has a clear failure oracle and baseline evidence.
- Necessary conditions—data, ordering, timing, concurrency, and configuration—are identified.
- Each change was tested individually, recorded with results, and remains reversible.
- The reproduction preserves the exact failure signature at reliable frequency.
- Remaining data and state are valid, minimal, and free of unnecessary sensitive information.
- Exact commands, environment, seeds, metadata, and links to original evidence are provided.
- The team can use the reproduction to write a regression test and verify the fix.

Pick a failing test with large inputs or long step sequences, freeze the original run, define the oracle, and minimize piece by piece. Whenever a change makes the error vanish, revert and document the removed condition. The outcome should be a shorter reproduction case that still demonstrates the exact fault, runs repeatably, and supplies enough context for the fixing team to proceed.
