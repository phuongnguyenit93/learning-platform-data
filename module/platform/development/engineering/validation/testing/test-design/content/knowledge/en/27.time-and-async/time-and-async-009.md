# Identifying Data and Evidence to Preserve for Reproduction

Within **VALIDATION_TESTING_TEST_DESIGN**, a test case is genuinely useful only when someone else can understand the inputs, initial state, actions, and expected results. For bugs tied to time and asynchronous processing, reproduction also depends on event ordering, latencies, schedules, queue states, clocks, service versions, and environment conditions. Saving only an error message or screenshot leaves the team without enough information to recreate the scenario.

Reproduction is the process of reconstructing the conditions needed to observe the same defect or behavior. Data to preserve must suffice to recreate inputs and state; evidence to preserve must suffice to confirm what happened, when it happened, and across which components. These two parts complement each other: payloads let you rerun the scenario, while logs, traces, timestamps, events, and snapshots verify whether the bug truly recurred.

After this lesson, learners will be able to:

- Distinguish reproduction data from defect-confirmation evidence.
- Identify input data, initial states, and action sequences to preserve.
- Record timestamps, timezones, clock sources, seeds, and execution schedules.
- Collect evidence for queues, events, retries, timeouts, and race conditions.
- Design versioned reproduction bundles with correlation IDs and replay instructions.
- Minimize failing cases while retaining the triggering conditions.
- Distinguish reproducible defects from flaky behavior and environment noise.
- Protect sensitive data when storing requests, logs, snapshots, and traces.
- Define retention periods, storage locations, and evidence access controls.
- Link reproduction artifacts to test cases, requirements, risks, and defects.

## 1. Why Preserve Data and Evidence?

An asynchronous defect may surface only when a callback arrives after a timeout, two workers update the same record nearly simultaneously, or a message is reprocessed after a consumer already committed. Once timing conditions shift, re-running the same payload alone may fail to reproduce the bug.

Examples:

- First time, a payment callback arrived after the order had been cancelled.
- A retry job ran right as source data was updated.
- Two requests shared one idempotency key yet executed on two separate instances.
- Cache was invalidated before a read replica converged.
- A test timed out because a worker processed a message slower than the limit in a specific environment.

To reproduce, you need not only the request, but also initial state, event schedules, observed timestamps, and component versions.

### Reproduction Data vs. Observational Evidence

| Category | Question Answered | Examples |
|---|---|---|
| Reproduction data | What must be reconstructed to rerun? | Requests, fixtures, database snapshots, event sequences |
| Execution controls | On what schedule did events happen? | Seeds, fake clocks, delays, barriers, retry schedules |
| Observational evidence | What happened during the failure? | Logs, traces, metrics, responses, queue records |
| Environmental context | Under what conditions did it run? | Commits, images, configs, dependencies, topology |
| Reproduction outcome | Did the rerun hit the same failure? | Assertions, outputs, stack traces, timelines |

Do not dump everything into one massive log file. Structure the reproduction bundle so others know which data is executable input and which is strictly reference evidence.

### Goals of Preservation

A solid bundle enables teams to:

- Rerun the defect without guessing inputs.
- Pinpoint exact software versions and configurations.
- Compare the original failure against the reproduction run.
- Minimize the case to isolate root causes.
- Turn defects into automated regression tests.
- Share evidence with fixers without leaking secrets.

## 2. Identifying Input Data to Preserve

What inputs to keep depends on the target. For APIs, keep requests and headers; for parsers, raw files; for stateful workflows, command sequences; for background jobs, messages and metadata.

### Requests and Payloads

Record:

- HTTP method or command type.
- Path, query string, and API version.
- Raw body, or normalized form if normalization is part of the system.
- `Content-Type`, encoding, and size.
- Meaningful headers such as idempotency key, correlation ID, tenant context, and version.
- Sanitized auth details or equivalent test identities.

Never store reusable access tokens, session cookies, or secrets in shared bundles. Replace them with placeholders and instructions for issuing fresh test credentials.

### Files and Binary Data

For file uploads, parsers, or decoders, preserve:

- The exact failing input file.
- File size and checksum.
- Format, encoding, and relevant metadata.
- Generation steps if the raw file cannot be stored directly.
- Version of the tool that generated or converted the file.

Do not save only the filename or a screenshot of contents. Two files sharing a name can differ byte-for-byte. Checksums verify the exact file is reused.

### Parameters and Generated Data

When data is randomly generated, record:

- Seed.
- Generator version and configuration.
- Size or element counts.
- Applied constraints.
- Shrunk payload.
- Full pre-shrink payload if needed for comparison.

A seed alone is not always sufficient to reproduce if generator algorithms, RNG call order, or library versions change. For critical bugs, preserve the exact failing concrete data as well.

### Action Sequences

For stateful bugs, preserve the ordered sequence of actions:

~~~text
1. create order ORD-42
2. submit payment with key PAY-42
3. wait for payment timeout
4. cancel order
5. deliver delayed payment callback
6. read order and payment state
~~~

Each step should record:

- Start timestamp or triggering condition.
- Input.
- Observed outcome.
- Request/event identifier.
- Post-step state if collectable.

Action sequences reproduce order-dependent bugs instead of merely re-running the final request.

## 3. Preserving Initial State and Dependent Data

Identical inputs can yield different outcomes when initial states differ. Describe or snapshot fixtures before triggering the bug.

### Database State

Capture relevant records:

- Entity IDs and relationships.
- Values of critical fields.
- Versions or optimistic lock counters.
- Observable transaction state.
- Related outbox, inbox, retry, or audit records.
- Creation and update timestamps.

You do not need to dump the entire database. Prefer a minimal snapshot preserving required relationships to reproduce the bug.

### Caches and Read Models

For stale reads or cache invalidation bugs, store:

- Sanitized cache keys or namespaces.
- Before/after values or versions.
- TTL or expiration timestamps.
- Invalidation/update events.
- Read source: primary, replica, cache, or search index.
- Convergence status at assertion time.

If caches hold sensitive data, store sanitized fixtures or synthetic equivalents per policy.

### Queues and Messages

Record:

- Message ID and correlation ID.
- Payload and schema version.
- Topic/queue or subscription.
- Partition, offset, or sequence if supported by the technology.
- Delivery attempt count.
- Retry count and dead-letter metadata.
- Consumer group and processing instance.
- Publish, receive, acknowledge, and retry timestamps.

Identical message payloads with different offsets, orderings, or delivery counts can behave differently.

### Dependent Services

Record influential dependency responses:

- Status or response codes.
- Sanitized bodies.
- Timeouts or latencies.
- `Retry-After` headers or error codes.
- Endpoint or API versions.
- Sandbox state.

For external dependency bugs, fake responses or recorded interactions help reproduce in component tests. Retain raw evidence of live calls separately if the bug occurs solely against the real provider.

## 4. Recording Time, Timezones, and Clocks

Time is test input data—especially for timeouts, expirations, schedules, business dates, and retries.

### Timestamps Need Full Context

When recording timestamps, specify:

- Time value.
- Timezone or offset.
- Clock source.
- Precision and units.
- Whether it is event occurrence time or system recording time.

Prefer UTC timestamps with offsets or timezone metadata whenever local-time rules must be reproduced. A timestamp string lacking timezone details can be interpreted differently across test machines.

### Distinguishing Time Types

| Type | Meaning | When Used |
|---|---|---|
| Wall-clock time | Calendar time visible to users | Payment deadlines, business dates |
| Monotonic time | Steadily increasing clock unaffected by OS clock jumps | Measuring timeouts and durations |
| Event time | When an event actually occurred at the source | Business ordering |
| Processing time | When a consumer processed the event | Measuring lag and retries |
| Ingestion time | When the system received the data | Pipeline tracking |

Do not use wall-clock timestamps to measure durations if system clocks can adjust. For timeouts, monotonic clocks are usually more appropriate.

### Fake Clocks and Controllable Time

If the application supports clock injection, tests can pin time:

~~~text
clock.set("2026-12-10T09:00:00Z")
create payment session with expiry = 10 minutes

clock.advance(9 minutes)
assert session is still valid

clock.advance(1 minute)
assert session is expired
~~~

Record the initial timestamp, advance steps, and timezone. This keeps time-boundary tests fast and reproducible.

### Real Time and Clock Skew

When bugs depend on real clocks, capture:

- UTC timestamps across involved components.
- NTP or time-sync status where available.
- Estimated clock skew.
- Timezone and locale configurations.
- Container/host generating each timestamp.

Never assume machines share exact clocks. Even a few milliseconds of skew can alter event ordering in distributed systems.

## 5. Preserving Event Schedules and Execution Order

In asynchronous workflows, ordering often matters more than absolute timestamps. A bug may arise when two valid events arrive in a different sequence.

### Event Timelines

Build a timeline containing:

- Event ID.
- Event type.
- Producer.
- Consumer.
- Event time.
- Receive time.
- Processing start/end.
- Retries or redeliveries.
- Processing outcome.

Example:

| Order | Event | UTC Timestamp | Outcome |
|---:|---|---|---|
| 1 | PaymentRequested | `09:00:00.000` | Published |
| 2 | PaymentTimeout | `09:00:05.000` | Order moved to `PENDING_REVIEW` |
| 3 | OrderCancelled | `09:00:05.120` | Committed |
| 4 | PaymentCaptured callback | `09:00:05.300` | Arrived late |
| 5 | Reconciliation | `09:00:06.000` | Detected inconsistent state |

Timelines must clarify whether timestamps came from producers or consumers. Never sort logs purely by timestamp across hosts lacking synchronized clocks or reliable sequence numbers.

### Sequence Numbers and Offsets

If the system exposes sequence numbers, partition offsets, or event versions, preserve them alongside timestamps. They are normally more reliable than timestamps for ordering within a stream.

### Race Trigger Conditions

Document:

- The two or more competing operations.
- Barriers or synchronization points.
- Start and completion ordering.
- Observed locks or versions.
- Outcome of each operation.

If a bug appears when two requests read version 5 concurrently and both write, record the initial version and interleaving schedule—not just the request bodies.

## 6. Recording Timeouts, Retries, and Backoff

Timeouts and retries spawn extra execution attempts that can cause duplicate side effects or inconsistent states.

### Data to Preserve

- Configured timeouts.
- Start and end times of every attempt.
- Attempt count.
- Delay or backoff between attempts.
- Jitter if any.
- Outcome of each attempt.
- Idempotency key.
- Request/event ID per transmission.
- When the client stopped waiting versus when the server finished.

### Example Retry Timeline

~~~text
attempt 1: 10:00:00.000 -> timeout at 10:00:02.000
backoff:   500 ms
attempt 2: 10:00:02.500 -> response received at 10:00:03.100
callback:  10:00:03.250 -> duplicate success notification
~~~

Keeping only the final response misses that attempt 1 already produced a side effect before the client timed out.

### Identify Timeouts at the Right Layer

A single request may involve:

- Client timeout.
- Gateway timeout.
- Application deadline.
- Database query timeout.
- Queue visibility timeout.
- Consumer processing timeout.

Document which timeout triggered retries. Two different timeout layers can produce two distinct execution schedules.

### Preserve Idempotency Details

For duplicate bugs, store:

- Sanitized idempotency key or a stable synthetic substitute.
- Key scope.
- Request fingerprint if used.
- Cached outcome stored for the key.
- Validity TTL.
- Repeated requests and outcomes per attempt.

Do not swap the key for a fresh random key during reproduction, as doing so can remove the very condition triggering the bug.

## 7. Evidence to Collect

Evidence confirms the failure and separates application defects from environment glitches.

### Structured Logs

Logs should include:

- Timestamp with timezone or UTC.
- Service, instance, and environment.
- Request ID, correlation ID, and trace ID.
- Sanitized entity/resource IDs.
- Event ID or message ID.
- Attempt/retry count.
- Before/after states where needed.
- Error codes and stack traces.

Free-text logs lacking correlation IDs make stitching events across services very hard.

### Distributed Traces

Traces reveal:

- Which span started first.
- Which dependency ran slowly.
- Which services handled the request.
- Where retries or callbacks originated.
- Queue wait time versus processing time.

Preserve trace IDs and export traces per policy. If tracing is sampled, document sampling settings; an absent trace does not prove a request never ran.

### Metrics and Resource Evidence

For hangs or timeouts, capture:

- CPU, memory, and thread/worker utilization.
- Queue depth and oldest message age.
- Request latency and error rates.
- Connection pool usage.
- Retry rates and dead-letter counts.
- Database locks/waits or query latencies if available.

Collect a time window spanning before and after the incident. A single metric data point rarely explains trends.

### State Snapshots

Snapshots may include:

- Records before and after operations.
- Versions or revisions.
- Outbox/inbox records.
- Queue metadata.
- Cache entries/versions.
- Job status.

Tag snapshots with capture timestamps and sources. A post-failure dump alone cannot reveal pre-failure state without an initial snapshot or audit history.

### Responses and Side Effects

Keep:

- Sanitized requests/responses.
- Status codes and relevant headers.
- Created/updated records.
- Emitted messages.
- Dependency calls.
- Disallowed side effects if any.

An `HTTP 200` response does not prove a workflow succeeded; cross-check persisted state and emitted events.

## 8. Defining the Minimal Evidence Bundle

Not every defect requires the same volume of data. The minimal bundle depends on the bug type.

| Bug Type | Minimal Reproduction Data | Evidence to Preserve |
|---|---|---|
| Time validation bug | Input, timezone, clock, and boundary | Response, expected/actual, timestamp |
| Timeout | Request, timeout configs, dependencies, environment | Timeline, trace, latency, logs |
| Duplicate message | Payload, message ID, idempotency key, initial state | Delivery count, consumer log, record count |
| Out-of-order events | Event sequence and sequence/offset numbers | Timeline, event states, final state |
| Race condition | Shared fixture, interleaving schedule, concurrency setup | Trace, versions/locks, per-worker outcomes |
| Stale read | Source value/version, cache/replica, read timestamps | Read path, version timeline, cache metadata |
| Bad retry | Timeouts, backoff, attempts, per-attempt responses | Attempt log, side effects, keys |
| Misscheduled job | Schedule, timezone, clock, job state | Scheduler log, next-run time, execution record |

### The Minimal-Yet-Sufficient Principle

Keep anything capable of altering outcomes:

- Inputs.
- Initial state.
- Timing and execution schedule.
- Configuration.
- Versions.
- Observational evidence.

Do not export entire production datasets when a small fixture reproduces the bug. Excess data increases security exposure and makes bundles unwieldy.

## 9. Creating a Structured Reproduction Bundle

A reproduction bundle should carry a manifest so recipients know which files exist, how to run them, and what outcome to compare against.

### Suggested Layout

~~~text
repro-case/
    manifest.yaml
    README.md
    input/
        request.json
        events.jsonl
        fixture.json
    evidence/
        timeline.csv
        application.log
        trace.json
        metrics.json
        state-before.json
        state-after.json
    expected/
        expected-result.json
    scripts/
        replay-command.txt
~~~

This structure is illustrative. Teams may use an artifact store or defect tracker instead of a physical folder, provided components are linked and versioned.

### Manifest

The manifest should document:

- Reproduction ID.
- Defect ID.
- Test ID or campaign ID.
- Target service and endpoint.
- Build/commit/image version.
- Environment and configuration.
- Timezone and clock mode.
- Seed and generator version.
- Artifact list and checksums.
- Replay instructions.
- Expected signal.
- Owner and retention period.

### Replay Instructions

The README should cover:

1. Prerequisites.
2. How to seed initial data.
3. How to configure the clock or seed.
4. How to send requests or emit events.
5. How to wait for the workflow.
6. How to inspect expected outcomes and failure signals.
7. How to clean up resources.

Never hardcode real secrets into commands or READMEs. Use environment variables and dedicated sandbox credentials.

## 10. Reproducing Time Bugs with Controllable Clocks

When bugs depend on specific instants, fake clocks eliminate real-time instability.

### Exact-Boundary Expiration Example

Suppose a session expires 15 minutes after `createdAt`:

~~~text
clock.set("2026-12-10T08:00:00Z")
session = createSession(ttl = 15 minutes)

clock.advance(14 minutes 59 seconds)
assert session is valid

clock.advance(1 second)
assert session is expired
~~~

The reproduction bundle must preserve:

- `createdAt`.
- TTL.
- Clock source.
- Advance steps.
- Boundary operator (`>` vs. `>=`).
- Expected state before and at expiration.

### Local Dates and Daylight Saving

For local-time schedules, preserve:

- IANA timezone if using a timezone database.
- Local date/time.
- Corresponding UTC instant.
- Daylight saving rules if applicable.
- Timezone database version when reproducing across long timespans.

A `09:00` local schedule does not always map to the same UTC offset around daylight saving transitions.

### Monotonic Clocks

If timeouts use a monotonic clock, faking the wall clock may fail to control the timeout. Inject the exact clock abstraction or scheduler used by the code, and note the clock type in the manifest.

## 11. Reproducing Async Bugs and Race Conditions

Race defects rarely reproduce by re-running the same request once. Control interleaving across concurrent operations.

### Using Barriers or Latches

One way to deterministically force an interleaving:

~~~text
Worker A: read account version 7
Worker B: read account version 7

barrier: wait until both reads completed

Worker A: update balance and commit
Worker B: update balance and commit

assert expected concurrency behavior
~~~

The reproduction bundle should record:

- Number of workers.
- Barrier/latch placement.
- Shared data.
- Pre-write version.
- Release order.
- Per-worker outcomes.

### Recording Scheduler Execution

If using a controllable scheduler or test runner, preserve:

- Seed or schedule ID.
- Task execution order.
- Yield or await points.
- Injected delays.
- Worker/thread identities.

A seed alone does not guarantee identical thread scheduling across all runtimes. For race-dependent bugs, save the execution schedule or trace whenever supported by tooling.

### Injecting Targeted Delays

Inject delays at controlled boundaries:

- Right before commit.
- Right after publishing a message.
- Right before consumer acknowledgement.
- Right before callbacks.
- Inside fake dependencies.

Never inject arbitrary sleeps into production code to reproduce bugs. Use test hooks, fake dependencies, or test-designed schedulers.

### Preserve the Race Condition

When shrinking a race case, never drop barriers or reduce concurrency in ways that eliminate the bug. The minimal case must keep the required timing relationship intact.

## 12. Reproducing Timeouts and Flaky Tests

Flaky tests produce varying outcomes despite seemingly unchanged code and inputs. Causes include races, timing, environment, shared state, or assertions waiting on wrong conditions.

### Data to Capture for Flaky Tests

- Test ID and suite execution order.
- Run ID and worker/shard ID.
- Seed and execution order.
- Start/end timestamps.
- Timeouts at every layer.
- CPU/memory and environment load.
- Queue depth or dependency latencies.
- Retry counts.
- Pass/fail results per run.

### Measuring Frequency

Run controlled repetitions and record:

- Total runs.
- Failure count.
- Failure rate.
- Environmental conditions.
- Seed or schedule per run.

Never write simply "fails occasionally." Rates and conditions reveal whether a fix genuinely improved stability.

### Do Not Mask Bugs with Unlimited Timeout Increases

Raising timeouts can make tests pass while hiding:

- Deadlocks.
- Stalled consumers.
- Queue backlogs.
- Retry storms.
- Abnormally slow dependencies.

When adjusting timeouts, anchor them to SLAs or contract limits, document the rationale, and track metrics to catch regressions.

### Distinguish Test Timeouts from Business Timeouts

A test-runner timeout may abort the test while the server already accepted the request and keeps processing. Reproduction bundles should capture both client and server states so retries do not spawn unintended side effects.

## 13. Minimizing Data While Preserving Failure Triggers

Minimization makes reproduction bundles smaller, clearer, and faster to run. For timing/async bugs, shrinking must preserve critical orderings, states, and timing relationships.

### What Can Be Minimized

- Remove unrelated payload fields.
- Reduce fixture record counts.
- Reduce message counts.
- Shorten event sequences.
- Reduce worker count while keeping the race intact.
- Trim irrelevant logs or metrics once the critical timeline is isolated.
- Shrink time intervals if triggering conditions remain satisfied.

### What Must Never Be Lost

- Duplicate-causing idempotency keys.
- Initial versions or states.
- Late or out-of-order events.
- Barriers or synchronization points creating the race.
- Timeouts and attempts triggering retries.
- Timezones or clock modes altering dates/times.
- Dependency responses triggering failure branches.

### Verify After Shrinking

After each minimization step:

1. Rerun the shrunk bundle.
2. Verify the exact same failure signal appears.
3. Compare timelines and states.
4. Keep both the original and shrunk versions.
5. Document mandatory conditions for reproduction.

Never overwrite the original artifact with a shrunk version until verifying the smaller bundle reproduces the exact same bug.

## 14. Protecting Sensitive Data and Evidence Integrity

Reproduction bundles may hold PII, tokens, financial records, or internal configs. Preservation must balance reproducibility against data protection.

### Sanitization

Before sharing:

- Strip or replace tokens, passwords, cookies, and secrets.
- Replace real emails, phone numbers, and addresses with synthetic data.
- Tokenize identifiers while keeping referential links intact across records.
- Remove unnecessary personal data.
- Inspect logs, traces, headers, files, and metadata too.

Never blindly delete fields needed to reproduce. If an ID links multiple records, apply a consistent mapping across the entire bundle.

### Preserve Structure and Semantics

Effective redaction preserves:

- Data types.
- Referential relationships.
- Meaningful lengths or formats.
- Uniqueness when uniqueness triggers the bug.
- Ordering and occurrence counts.

For example, replacing every ID with the same placeholder string can accidentally create false duplicates or break distinctness. Maintain consistent cross-file mappings.

### Checksums and Integrity

Compute checksums for key artifacts:

- Request payloads.
- Input files.
- Sanitized database snapshots.
- Event sequences.
- Trace exports.

Checksums confirm artifacts were not altered during transfer across systems. Manifests should record the hash algorithm and checksum values.

### Access Controls and Retention

Define:

- Who may read the reproduction bundle.
- Approved storage locations.
- Retention period.
- Revocation or deletion procedures.
- Guidelines for external sharing.

Never retain evidence indefinitely without justification and policy approval.

## 15. From Evidence to Regression Tests

Once root cause is confirmed, convert the reproduction case into an automated test guarding the fix.

### Selecting Regression Data

Keep:

- Minimal input that still reproduces.
- Required initial state.
- Controllable clock or schedule.
- Concrete expected result.
- Assertions targeting the fixed failure mode.

Regression tests do not need all diagnostic logs and metrics inline. Keep full diagnostics in the defect evidence bundle.

### Duplicate Callback Example

~~~text
given:
    order.status = CANCELLED
    payment state = PENDING
    idempotency key = PAY-42

when:
    deliver PaymentCaptured callback
    deliver the same callback again

then:
    no duplicate capture/refund side effect
    order/payment state follows late-callback policy
    exactly one reconciliation record exists
~~~

Tests must preserve callback payload, key, initial order state, and delivery order. If the late-callback policy is unclear, clarify expected behavior before writing the regression test.

### Regression vs. Exploratory Evidence

Regression tests lock in confirmed behavior. Full traces, logs, and timelines should stay attached to the defect to aid investigations if the bug resurfaces.

## 16. Assessing Reproducibility

Not every bug reproduces 100% of the time across every environment. Classify the evidence strength.

| Level | Description | Evidence |
|---|---|---|
| Deterministic | Same bundle and config always reproduce | Multiple runs yield identical failure |
| Schedule-controlled | Reproduces under the same schedule or barrier | Schedule ID, trace, and states |
| Probabilistic | Reproduces with some probability | Run count, failure rate, and seeds |
| Environment-dependent | Reproduces only under specific config/load | Image, config, metrics, and dependencies |
| Not yet reproduced | Original failure evidence exists, replay has not reproduced yet | Original evidence bundle and replay attempts |

Never mark "fixed" after a single passing rerun. Once fixed, rerun the reproduction bundle, the regression test, and related risk-adjacent branches.

### Comparing Failure vs. Replay Runs

Compare:

- Input checksums.
- Initial state.
- Build and dependency versions.
- Clock and timezone.
- Event order.
- Timeout/retry schedules.
- Failure signals.
- Final states.

If any factor differs, note the difference before concluding a bug does not reproduce.

## 17. Common Pitfalls

| Mistake | Consequence | Improvement |
|---|---|---|
| Saving only screenshots or error messages | Not enough data to rerun | Keep inputs, state, timeline, and environment |
| Saving only random seeds | Generator updates alter data | Keep concrete payload and generator version |
| Omitting timezones | Calendar or expiry bugs hard to reproduce | Record UTC, offset, and timezone |
| Saving timestamps without ordering | Unclear which event ran first | Keep sequences, offsets, and timelines |
| Saving only the final response | Misses retries or prior-attempt side effects | Record every attempt and dependency result |
| Omitting initial state | Replay runs against different data | Save minimal fixture/snapshot |
| Shrinking away race conditions | Bug disappears or shifts cause | Preserve barriers, schedules, and ordering |
| Using fixed sleeps to reproduce | Results depend on machine load | Use controllable clocks, latches, or schedulers |
| Omitting versions/configs | Unclear which code ran | Record commit, image, dependencies, and config |
| Storing secrets in artifacts | Credential leakage | Redact, issue test credentials, restrict access |
| Skipping checksums | Silent artifact tampering | Record checksums in manifest |
| Declaring fixed after one pass | Flaky bugs linger | Rerun multiple times and verify per reproducibility level |

## 18. Sample Reproduction Bundle and Traceability Matrix

### Sample Manifest

~~~yaml
reproductionId: REPRO-ASYNC-001
defectId: DEF-1001
testId: TC-TIME-RETRY-01
target:
  service: payment-worker
  endpoint: callback-handler
build:
  commit: <commit-id>
  image: <image-digest>
environment:
  name: test
  timezone: UTC
  clockMode: controlled
  configVersion: <config-version>
input:
  requestFile: input/callback.json
  fixtureFile: input/state-before.json
  eventFile: input/events.jsonl
  seed: 421337
evidence:
  timeline: evidence/timeline.csv
  logs: evidence/worker.log
  trace: evidence/trace.json
  stateAfter: evidence/state-after.json
expectedSignal: duplicate side effect is detected
replay:
  commandFile: scripts/replay-command.txt
retention:
  owner: <team>
  expiresAt: <retention-date>
~~~

Values in the manifest are illustrative placeholders. Never include real secrets or personal data.

### Sample Evidence Checklist

| Category | Artifact | Required? | Notes |
|---|---|---|---|
| Input | Request/file/message | Yes | Keep exact bytes or defined payload |
| State | Pre-failure fixture/snapshot | Yes | Minimal yet preserving relationships |
| Time | UTC, timezone, clock mode | Yes for time bugs | Record clock source |
| Schedule | Event order, delays, barriers | Yes for async/race bugs | Keep sequences and attempts |
| Environment | Commit, image, config | Yes | Sufficient to identify build version |
| Observability | Logs, traces, metrics | Per bug type | Include correlation IDs |
| Outcome | Responses, post-state, assertions | Yes | Compare expected vs. actual |
| Integrity | Checksums | Recommended | For critical artifacts |
| Privacy | Redaction record | Yes when sanitizing | Preserve data relationships |

### Sample Traceability Matrix

| Requirement / Risk | Test ID | Data to Preserve | Evidence to Preserve |
|---|---|---|---|
| RULE-PAY-01: Duplicate callbacks cause no duplicate effects | TC-TIME-RETRY-01 | Callback payload, idempotency key, initial state | Delivery count, trace, payment/refund records |
| RULE-EXPIRY-01: Exact-boundary expiration | TC-TIME-EXPIRY-01 | `CreatedAt`, TTL, timezone, clock steps | Timeline and before/after state |
| INV-ORDER-01: Late callbacks do not break cancelled state | TC-TIME-LATE-01 | Event sequence, order snapshot, payment state | Event timeline, final state, and audit |
| INV-CONCURRENCY-01: No lost concurrent updates | TC-TIME-RACE-01 | Shared fixture, schedule, versions | Worker traces, locks/versions, per-request outcomes |
| RULE-QUEUE-01: Retries preserve correlation | TC-TIME-QUEUE-01 | Message, key, retry policy | Attempt logs, offsets, and consumer state |

IDs are illustrative examples. Link to real project requirement, risk, defect, and test IDs.

## 19. Process for Identifying Data and Evidence to Preserve

1. **Describe the bug:** record trigger, expected, actual, and impact.
2. **Identify the target:** API, service, job, queue, scheduler, or workflow.
3. **Assemble reproduction data:** inputs, initial state, fixtures, and relationships.
4. **Capture time controls:** clocks, timezones, timeouts, delays, seeds, and event schedules.
5. **Capture environment:** commit, image, config, dependencies, and topology.
6. **Collect evidence:** logs, traces, metrics, responses, snapshots, and side effects.
7. **Create a manifest:** list artifacts, checksums, replay instructions, and expected signal.
8. **Sanitize data:** redact secrets/PII while preserving structure and relationships.
9. **Reproduce and minimize:** confirm the same failure, shrink without losing trigger conditions.
10. **Create regressions:** save automated tests and link evidence bundles to defects.
11. **Manage retention:** enforce access controls, retention periods, and artifact deletion.

## 20. Pre-Packaging Evidence Checklist

- [ ] Trigger, expected, actual, and impact are described.
- [ ] Exact inputs or raw artifacts with checksums are preserved.
- [ ] Minimal initial state and dependent data are included.
- [ ] Action/event sequences are preserved in exact order.
- [ ] UTC timestamps, timezones, and clock sources are recorded where relevant.
- [ ] Timeouts, retries, backoff, attempts, and idempotency keys are included.
- [ ] Seeds and generator versions are preserved if data was generated.
- [ ] Build, commit, image, dependencies, and configuration are recorded.
- [ ] Correlation IDs, trace IDs, event IDs, and request IDs are present.
- [ ] Logs, traces, metrics, and snapshots fit the bug type.
- [ ] Responses and side-effect evidence are included.
- [ ] Replay instructions and expected failure signal are documented.
- [ ] The bundle has been rerun or marked not yet reproduced.
- [ ] Shrunk versions still trigger the exact failure and conditions.
- [ ] Secrets and personal data have been safely sanitized.
- [ ] Checksums and metadata verify artifact integrity.
- [ ] Access permissions and retention periods are defined.
- [ ] The evidence bundle links to Test ID, Requirement ID, Risk ID, and Defect ID.

## Conclusion

Reproducing time and asynchronous defects requires preserving inputs, initial state, event schedules, clocks, configurations, and observational evidence. Single payloads are rarely enough to reconstruct timeouts, retries, late callbacks, or race conditions. A reproduction bundle containing a manifest, timeline, correlation IDs, sanitized artifacts, checksums, and replay instructions enables teams to confirm failures, minimize cases, and turn findings into maintainable regression tests.
