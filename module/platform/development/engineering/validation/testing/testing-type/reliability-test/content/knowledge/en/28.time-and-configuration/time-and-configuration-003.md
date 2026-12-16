# Distinguishing Wall Clocks from Interval-Measuring Clocks

A reliability test often needs to answer two different questions: when did an event occur, and how long did an operation take? These two questions require two different types of clocks. A **wall clock** represents points in time by calendar date, time of day, and timezone; a **monotonic clock** measures elapsed time moving forward in a single direction, suitable for computing durations, timeouts, and deadlines within one execution domain.

If a wall clock is used to measure intervals, system clock synchronization, manual adjustments, or timezone display changes can cause durations to become negative, abnormally short, or longer than reality. Conversely, if a monotonic clock is used to record event timestamps in logs or reports, those values cannot be interpreted as calendar dates and times.

This lesson belongs to the **Time and Configuration** chapter of the **Reliability Testing** module. The goal is to choose the right clock type for each measurement, handle time skew across machines, design safe timeouts/deadlines, and test time-dependent behaviors so reliability results can be trusted.

## 1. Two Concepts Answering Two Different Questions

### 1.1. Wall Clock

A wall clock represents a human-readable point on the timeline, for example:

- 2026-12-10T09:30:00+07:00
- 2026-12-10T02:30:00Z

These represent the same instant displayed in two different timezones. A wall clock is typically provided by the operating system as system time, which can be represented in UTC or converted to a local timezone for display.

A wall clock is suitable for:
- Recording timestamps for logs, audit events, and transactions.
- Recording incident start/end times.
- Scheduling jobs by calendar date or local time.
- Determining expiration points for certificates, contracts, or tokens per calendar rules.
- Correlating events between systems and humans.
- Reporting RTO/RPO and operational timelines.

A wall clock can be adjusted. Time synchronization services, administrative actions, machine configuration, or time source changes can cause the wall clock value to jump forward or backward. Timezones and daylight saving rules also change how local times are displayed.

### 1.2. Monotonic Clock

A monotonic clock provides a value that increases with elapsed time. It is not intended to represent calendar dates or times. Its origin epoch usually has no meaning to users; what matters is the difference between two readings within the same clock domain.

A monotonic clock is suitable for:
- Measuring request processing time.
- Computing timeouts and deadlines.
- Measuring retry/backoff intervals.
- Measuring internal startup, shutdown, and failover times.
- Measuring dependency latency.
- Determining how long an operation has been running.
- Measuring observation window durations within a process.

A key property is that its value does not move backward due to wall clock adjustments. Therefore, subtracting two monotonic readings is appropriate for measuring elapsed time. However, APIs and operating systems may differ on whether the clock counts time spent while the machine is suspended; check platform semantics if measurements involve sleep/hibernate.

### 1.3. An Intuitive Example

Suppose a request starts at 10:00:00. The system records the wall clock. While the request is running, the system clock is stepped back 30 seconds. The request finishes and the wall clock shows 09:59:45.

Subtracting the two wall-clock timestamps yields a processing time of minus 15 seconds, which cannot happen in reality. Measured with a monotonic clock, the duration is still 15 seconds matching actual elapsed time, regardless of how the wall-clock display changed.

Conversely, if logs only record a monotonic value such as 812345.67, investigators cannot tell what date the event occurred. Therefore, observability systems typically need both: wall-clock timestamps to identify when events happened, and monotonic durations to measure how long things took.

## 2. Comparing Wall Clocks and Monotonic Clocks

| Property | Wall clock | Monotonic clock |
|---|---|---|
| Represents calendar date/time | Yes | No |
| Suitable for event timestamps | Yes | No |
| Suitable for measuring duration | Should not be used directly | Yes |
| Can be adjusted forward/backward | Yes | Does not go backward due to wall clock edits |
| Affected by timezone on display | Yes | No |
| Has meaningful calendar origin | Yes, usually referenced to epoch/UTC | No meaningful calendar origin |
| Comparable across hosts | Possible, if clocks are synced and margin accounted for | Cannot directly compare values across hosts |
| Used for internal timeouts/deadlines | Should not be used to compute elapsed time | Suitable |
| Used for daily 09:00 schedule | Yes, with timezone and calendar rules | No |
| Used for request processing time | No | Yes |

Some APIs expose more than these two clock types, such as a coarse monotonic clock, a clock that includes suspend time, or a high-resolution clock. Choose based on measurement semantics, not merely function names.

## 3. Why Can a Wall Clock Change?

Wall clocks are typically maintained by hardware clocks and OS mechanisms, then synchronized with a time source. Values can change due to:

- **NTP/time synchronization:** the system adjusts its clock to stay close to a reference time source.
- **Manual adjustment:** administrators or software modify the system time.
- **VM/container environment:** virtual machines or virtualized environments can be influenced by the host or time service settings.
- **Timezone configuration:** changing the timezone alters displayed local time.
- **Daylight Saving Time (DST):** some regions shift clocks seasonally, moving local time forward or backward.
- **Clock drift:** hardware clocks run faster or slower than reference time.
- **Leap second handling:** systems may handle leap seconds via step, smear, or platform-specific rules.

### 3.1. Time Synchronization with NTP

Network Time Protocol (NTP) helps machines synchronize time with reference sources. Depending on implementation and offset size, a system may slew (gradual adjustment) or step (direct jump). Slewing alters the clock rate over an interval; stepping directly changes the wall clock value.

This has implications for measurements:
- The wall clock may run faster or slower than normal during slewing.
- A backward step can reverse the timestamp order of two consecutive events.
- A forward step can make a wall-clock-computed duration abnormally long.
- Logs from two hosts can differ even while both report being synchronized.

NTP reduces skew but does not guarantee every host has identical timestamps. Monitor clock offset, sync status, and time sources, especially in distributed tests.

### 3.2. Clock Offset and Clock Drift

- **Clock offset:** the instantaneous difference between one machine's clock and a reference source or another machine.
- **Clock drift:** the rate at which a clock gradually diverges over time due to oscillator characteristics or environmental conditions.
- **Clock skew:** a general term describing differences between clocks; usage may encompass offset or drift depending on context.

For example, if node A is 80 ms ahead of UTC and node B is 120 ms behind UTC, timestamps between A and B can differ by roughly 200 ms. An event on B might occur after an event on A yet appear earlier in logs.

When analyzing events closer together than the clock error margin, causal order cannot be inferred from timestamp order alone. Cross-check parent/child traces, request IDs, acknowledgements, sequence numbers, or audit events.

## 4. Timezones, UTC, and Daylight Saving Time

A timezone is a rule set mapping an absolute instant to local calendar display. UTC is a convenient standard for storing and exchanging timestamps across systems.

Best practices:
- Store event timestamps in UTC or ISO 8601 with an explicit offset.
- Use specific timezone IDs, such as Asia/Ho_Chi_Minh, for local business schedules.
- Convert to local time at the presentation layer.
- Do not store instants as timezone-naive strings if they must be compared across systems.
- Do not add/subtract a fixed offset manually to simulate a timezone across all dates.

DST creates two special situations in certain regions:
- A local hour does not exist when the clock jumps forward.
- A local hour occurs twice when the clock jumps backward.

A schedule to "run at 01:30" on a DST transition day can be ambiguous or non-existent. Schedulers need explicit policies: skip, run once, run twice, or shift to the nearest valid instant. Using a timezone database and timezone ID applies calendar rules accurately.

Local timezones should never be used as duration clocks. A request starting before a DST switch and finishing afterward can have confusing local timestamps even though actual elapsed time is normal.

## 5. Choosing a Clock Type by Purpose

| Need | Clock type to use | Reason |
|---|---|---|
| Record request arrival time | UTC wall clock | Need to correlate logs across systems |
| Measure request latency | Monotonic | Not distorted by wall clock steps |
| Dependency call timeout | Monotonic | Deadline not extended/shortened by clock edits |
| Retry backoff | Monotonic timer | Measures actual wait duration |
| Schedule backup at 02:00 local | Wall clock + timezone ID | Schedule bound to local calendar time |
| Measure process startup time | Monotonic | Needs elapsed time |
| Record commit/audit time | UTC wall clock, optionally with sequence | Needs business timestamp |
| Determine token/certificate expiration | UTC wall clock per protocol standard | Expiration is expressed as an absolute instant |
| Measure failover time in an agent | Monotonic duration + event timestamps | Needs both accurate duration and timeline |
| Compare events across multiple hosts | Synced wall clock + causal relationships | Monotonic clocks cannot be compared across hosts |

Practical rule: use wall clock for "when", use monotonic clock for "how long". If both are needed, record both rather than forcing one clock to serve every purpose.

## 6. Measuring Duration Properly

The general pattern is to read the monotonic clock at the start and end of an operation:

\[
Duration = M_{\text{end}} - M_{\text{start}}
\]

Where \(M\) is the monotonic value. Units may be nanoseconds, microseconds, or seconds depending on the API.

Python example:

~~~python
import time

started_at_utc = time.time()
started_monotonic = time.monotonic()

perform_operation()

finished_monotonic = time.monotonic()
finished_at_utc = time.time()

duration_seconds = finished_monotonic - started_monotonic

print({
    "started_at_epoch": started_at_utc,
    "finished_at_epoch": finished_at_utc,
    "duration_seconds": duration_seconds,
})
~~~

time.time() provides an epoch-based wall-clock timestamp; time.monotonic() measures elapsed time. Never subtract these two values from each other because they belong to different clock domains.

Java example:

~~~java
long startedAtMillis = System.currentTimeMillis();
long startedAtNanos = System.nanoTime();

performOperation();

long finishedAtNanos = System.nanoTime();
long finishedAtMillis = System.currentTimeMillis();

long durationNanos = finishedAtNanos - startedAtNanos;
long durationMillis = durationNanos / 1_000_000L;
~~~

In Java, System.currentTimeMillis() is suitable for recording calendar timestamps; System.nanoTime() is suitable for measuring elapsed intervals. nanoTime() values are not Unix timestamps and must never be converted to calendar date-times.

### 6.1. Do Not Mix Units or Clock Domains

Common mistakes:
- Subtracting epoch milliseconds from monotonic nanoseconds.
- Comparing monotonic values between two hosts.
- Saving a monotonic timestamp to a database and reusing it after a reboot.
- Dividing nanoseconds by 1,000 and thinking the result is milliseconds.
- Using timestamps rounded to seconds to measure requests taking only a few milliseconds.

Every field should have a clear name and unit, such as started_at_utc, duration_ms, deadline_remaining_ms. Avoid generic names like time or timestamp without defined semantics.

## 7. Timeouts and Deadlines Must Rely on Elapsed Time

A timeout is a wait limit for an operation. A deadline is the latest point in time by which an operation or chain of operations is allowed to complete. When implemented within a single process, deadlines should be computed using a monotonic clock.

Pseudocode example:

~~~python
deadline = monotonic_now() + timeout_budget

while not operation_complete():
    remaining = deadline - monotonic_now()

    if remaining <= 0:
        raise TimeoutError()

    wait_for_progress(timeout=remaining)
~~~

If wall clock is used for deadline - now, clock adjustments can cause remaining time to turn negative or grow unexpectedly. With a monotonic clock, the elapsed budget advances strictly with execution time.

### 7.1. Do Not Reset the Full Timeout on Every Retry

Suppose a request has a 2-second deadline and calls three dependencies sequentially. If each dependency is given a fresh 2-second timeout, total time can exceed 6 seconds. A better approach is a shared overall deadline:

1. Compute a monotonic deadline upon receiving the request.
2. Before each dependency call, compute remaining budget.
3. Grant the dependency only the remaining time.
4. Retries also consume from the same budget.
5. Once the budget is exhausted, stop retrying and return a timeout result per the API contract.

This makes end-to-end timeouts meaningful. Account for processing, serialization, and network overhead if requirements are strict.

### 7.2. Propagating Timeouts Across Services

Service A's monotonic timestamp has no direct meaning on service B. Never send a raw monotonic value from host A for host B to compare against its own clock.

Instead, propagate:
- Remaining timeout budget/duration.
- A UTC wall-clock deadline along with clock skew policy, if required by protocol.
- Trace context and metadata for timing observability.

The receiving service should establish a local monotonic deadline based on the remaining budget. If an absolute wall-clock deadline is used across multiple hosts, account for clock skew and prevent skew from giving a service more budget than intended.

## 8. Retries, Backoff, and Timers

Retry policies typically include exponential backoff, jitter, and attempt limits. Wait intervals between retries should be driven by monotonic timers so wall clock steps do not disrupt them.

Example:
- Retry 1 waits 100 ms.
- Retry 2 waits 200 ms.
- Retry 3 waits 400 ms.
- Jitter is applied and total time does not exceed the deadline.

Timers must be tested when:
- A process is paused or the machine suspends.
- The event loop or scheduler is overloaded.
- Timer callbacks execute late.
- The wall clock changes during the wait.
- Many retries wake up together causing a burst.

Distinguish the requested timer delay from when the callback actually executes. If a 100 ms sleep is scheduled but the scheduler resumes only after 500 ms, elapsed wait is 500 ms. Log both scheduled delay and actual elapsed duration when important for analysis.

## 9. Clocks in Distributed Systems

Nodes do not share a single perfect physical clock. Even when synchronized, each node has offset and error. Therefore, wall-clock timestamps are helpful for timelines but are not always sufficient to establish causal order.

### 9.1. Timestamps Do Not Prove Causality

Suppose:
- Node A records an event at 10:00:00.100.
- Node B records an event at 10:00:00.080.

One cannot conclude that event B happened before event A without knowing clock offsets. A could be 50 ms ahead of B.

To determine causal relationships, also use:
- Parent/child trace and span relationships.
- Correlation IDs or request IDs.
- Sequence numbers or log indices.
- Message offsets and acknowledgements.
- Versions/terms/epochs.
- Logical clocks or hybrid logical clocks when architecture requires them.

Wall clocks remain useful for placing nearby events on a timeline; causality must be verified via protocol or metadata.

### 9.2. Logical Clocks and Hybrid Logical Clocks

A logical clock represents event ordering based on causality rather than trying to capture exact calendar time. A Lamport clock guarantees that if A causally precedes B, then A's logical timestamp is smaller than B's; the converse does not necessarily hold.

A Hybrid Logical Clock (HLC) combines a physical time component with a logical counter to support event ordering in distributed systems. Some distributed databases use variants of this concept.

There is no need to build a custom logical clock for every application. Use it only when the data model or protocol requires explicit distributed ordering. For most tests, trace context, sequences, audit logs, and synchronized timestamps provide better diagnostics.

### 9.3. Monotonic Clocks Have Limited Comparison Scope

Monotonic values are used to compute durations within the same clock domain. Do not:
- Directly compare monotonic_now() across two hosts.
- Send a monotonic timestamp over a message for another consumer to compute elapsed time.
- Use monotonic values as long-lived database timestamps.
- Expect values to remain meaningful across a reboot or host migration.

To measure how long a message stays in a queue, record wall-clock event times at producer and consumer while accounting for clock skew; or use platform-supported broker timestamps/offsets and latency measurement mechanisms. Never subtract a producer's monotonic value from a consumer's monotonic value.

## 10. Leases, Expiry, and Ownership Time

A lease grants permission to use a resource for a bounded duration. Tokens, sessions, or certificates may expire at an absolute instant. These cases require distinguishing calendar time from duration.

- A certificate expiring at a UTC instant is a wall-clock condition.
- A process waiting 5 seconds to renew a lease is a duration suited to a monotonic timer.
- A distributed lock requires a consistent granting authority, proper expiration checks, and fencing so stale nodes cannot keep writing after losing ownership.

Do not rely solely on each node's local wall clock to decide exclusivity. If node A runs faster than node B, A might think the lease expired while B thinks it is still active, or vice versa. For critical resources, use a lease authority and a fencing token/epoch checked wherever side effects occur.

When testing leases:
- Create controlled clock skew between clients and the authority.
- Test renewal under network delay.
- Pause a process longer than the lease duration and then resume it.
- Verify the old node cannot write with its old token.
- Check the new token and resource state after failover.
- Document the clock source and error margin.

## 11. Calendar Time for Schedulers, Expiry, and Business Logic

Certain behaviors must align with civil calendars rather than elapsed durations:

- Running a report at 09:00 every day in the customer's timezone.
- Closing ledgers at the end of a business day.
- Expiring a subscription on a specific calendar date.
- Validating certificates against notBefore and notAfter.
- Sending notifications at a scheduled time.
- Computing retention periods per policy.

These tasks need a wall clock and timezone policy. If a requirement states "24 hours after creation," clarify whether that means 24 elapsed hours or the same clock hour the next day. The two can differ under DST or special calendar rules.

Examples:
- "Expires after 86,400 seconds" is a duration.
- "Expires at 00:00 on January 1 in the customer's timezone" is a calendar instant.
- "Runs every 24 hours" can be an elapsed cycle.
- "Runs at 09:00 every day" is a local calendar schedule.

Define requirements clearly to pick the right clock and avoid day/month boundary bugs.

## 12. Applying This to Reliability Testing

### 12.1. Measuring Latency and Timeouts

Use a monotonic clock on the client or service to measure:
- End-to-end request duration.
- Dependency call duration.
- Queue wait and processing duration within the same process.
- Retry delays and deadline exhaustion.
- Startup, shutdown, and health-check durations.

Record wall-clock timestamps alongside them to align results with deployments, alerts, and incident timelines.

### 12.2. Measuring Failover and Recovery

A failover experiment should record:
- fault_applied_at_utc
- leader_elected_at_utc
- first_successful_request_at_utc
- service_restored_at_utc
- Internal durations measured using a monotonic clock on the agent or orchestrator.
- Clock offsets of involved nodes.
- Run ID, trace ID, and transaction ID.

RTO is typically reported as the time from impact/disaster start until the business journey recovers stably. Wall-clock timestamps help correlate events; monotonic durations at a single measurement source calculate intervals more accurately. Document the source and start/end boundaries of each measurement.

RPO requires verifying up to what point data can be recovered, not just measuring duration. Wall-clock commit timestamps, database log sequences, replication offsets, or transaction IDs help pinpoint the recovery point; account for clock skew when comparing timestamps across hosts.

### 12.3. Soak Tests and Scheduled Tasks

In long-running tests, wall clocks determine scheduled milestones such as backups, token expirations, or cron jobs. Monotonic clocks measure test duration, latency, wait intervals, and timeouts. When a recurring task runs, record both scheduled wall-clock time and actual start/end durations to detect scheduler drift or backlog.

## 13. Testing Behavior When Clocks Change

A good test does more than check that the clock API returns valid values under normal conditions. It verifies the application tolerates wall-clock changes without corrupting timeouts, event ordering, or business schedules.

Scenarios may include:

| Scenario | How to simulate | Behavior to verify |
|---|---|---|
| Wall clock jumps forward | Fake clock or test environment time adjustment | Timeout durations do not shrink unexpectedly; calendar expiries follow policy |
| Wall clock jumps backward | Fake clock or clock test harness | Durations are non-negative; log timestamps may go back without breaking logic |
| Clock slew | Simulate clock running fast/slow over an interval | Monotonic-based timeouts still follow elapsed time |
| Cross-node clock skew | Each node uses a different simulated clock offset | Ownership or causal order is not decided solely from timestamps |
| DST transition | Run scheduler across skipped/repeated local hours | Scheduled tasks run per defined policy |
| Process pause/resume | Pause worker longer than timeout or lease | Deadlines, leases, and fencing are handled safely |
| Host suspend/resume | Sleep/hibernate or simulated environment | Verify monotonic clock and timer semantics on the platform |
| Clock sync disconnected | Temporarily make NTP source unavailable in test | Clock offset alerting and timestamp conclusion limits |
| Timestamp ingestion delay | Buffer logs and ship them late | Event time and ingestion time are not confused |

Never modify the clock on a shared machine or production environment for testing. Use fake clocks, clock abstractions, isolated containers/VMs, or dedicated test harnesses; define stop conditions and recovery steps before running.

## 14. Using Fake Clocks to Test Time Logic

A fake clock lets tests control time without waiting in real time. It is an effective way to test timeouts, expirations, retries, schedulers, and date/time-dependent logic.

Good design injects a clock dependency instead of calling the system clock directly everywhere:

~~~python
class Clock:
    def wall_time(self):
        raise NotImplementedError

    def monotonic(self):
        raise NotImplementedError


class RetryController:
    def __init__(self, clock):
        self.clock = clock

    def elapsed(self, started):
        return self.clock.monotonic() - started
~~~

In unit tests, a fake clock can:
- Advance monotonic time by 500 ms without changing wall time.
- Push wall time forward one hour while holding monotonic time fixed.
- Push wall time backward 30 seconds.
- Simulate an expiration instant.
- Step across a DST transition per the timezone database.
- Verify retries do not exceed the overall deadline.

Do not fake a monotonic clock by making it go backward or freeze when testing the monotonic API contract. Delayed timers can be simulated separately, but clock behavior must be distinguished from scheduler behavior.

### 14.1. Unit/Integration Checks

- Duration is always non-negative when the monotonic clock behaves properly.
- Wall-clock jumps do not alter elapsed timeouts.
- Retries share a single deadline instead of resetting the budget.
- Calendar expiries are computed per chosen timezone and policy.
- DST does not cause unintended duplicate schedule executions.
- Old leases are rejected after new ownership is granted.
- Log timestamps include timezone info and are not misinterpreted.
- Event time and ingestion time are stored separately.

## 15. Interpreting Results and Diagnosing Time Discrepancies

If negative durations, extreme latencies, or out-of-order events appear, check:

1. Did the measurement use a wall clock or monotonic clock?
2. Are the two timestamps in the same clock domain?
3. Are the units identical?
4. Did the host experience a clock offset or step event?
5. Is the timestamp event time or ingestion time?
6. Is there a DST or timezone conversion bug?
7. Did the process pause/suspend, and does the clock API include that time?
8. Was the timer callback delayed by the scheduler?
9. Was a monotonic value used across a reboot or across different hosts?
10. Do traces, sequences, acknowledgements, or audits confirm event relationships?

A critical mistake is using wall-clock duration for latency and seeing negative request times after an NTP step. The fix belongs at the measurement site: switch to a monotonic clock. Filtering out negative points or patching dashboards only hides the measurement bug.

## 16. Event and Duration Recording Template

Wall-clock timestamps and durations can be stored separately in a record:

~~~yaml
experiment_id: REL-CLOCK-003
run_id: REL-CLOCK-003-R01
operation: dependency-timeout-test

timestamps:
  started_at_utc: "2026-12-10T02:00:00.000Z"
  finished_at_utc: "2026-12-10T02:00:02.350Z"
  clock_source: system-wall-clock
  timezone: UTC

duration:
  value: 2.347
  unit: seconds
  source: monotonic-clock
  clock_domain: test-runner-process

deadline:
  budget_ms: 2500
  remaining_at_dependency_call_ms: 1800
  timeout_triggered: false

clock_health:
  time_sync_status: synchronized
  estimated_offset_ms: 3.2
  timestamp_quality: measured

evidence:
  trace_id: trace-example-001
  request_id: request-example-001
  metrics_run_id: REL-CLOCK-003-R01
~~~

This template illustrates separating absolute timestamps from durations. clock_domain identifies where the monotonic value was measured; never store raw monotonic values as if they were UTC instants. Offset and timestamp values are examples only.

## 17. Common Mistakes

- **Using wall clock for latency:** NTP steps or clock edits can make durations negative or wrong.
- **Using monotonic clock for event timestamps:** monotonic values cannot be converted into calendar date-times.
- **Comparing monotonic timestamps across two hosts:** each clock domain has its own origin.
- **Mixing wall-clock deadlines and monotonic now:** values come from different domains, making subtraction meaningless.
- **Resetting timeouts on every retry:** total time exceeds the business deadline.
- **Using local timezones for distributed events:** DST and timezone settings complicate correlation.
- **Assuming NTP makes all clocks identical:** offsets, drift, and ingestion delays still exist.
- **Using timestamps to infer causality:** clock skew can invert displayed ordering.
- **Ignoring suspend/resume semantics:** timers may account for sleep differently depending on API/platform.
- **Treating scheduled time as actual start:** schedulers can run late due to load or backlog.
- **Persisting monotonic values long-term:** after restarts or host moves, values lose comparative meaning.
- **Fixing only dashboards when durations are wrong:** fix the clock source where the measurement occurs.

## 18. Clock Selection and Testing Checklist

- [ ] Determined whether the requirement is a calendar instant or elapsed duration.
- [ ] Log/audit timestamps use UTC or explicit timezone offsets.
- [ ] Local schedules use timezone IDs and defined DST policies.
- [ ] Latency, timeouts, retries, and durations use monotonic clocks.
- [ ] Wall-clock and monotonic values are not mixed or cross-subtracted.
- [ ] Monotonic values are compared only within the appropriate clock domain.
- [ ] Clock offset, drift, and time-sync status are monitored as needed.
- [ ] Event time and ingestion time are kept distinct.
- [ ] Timeouts/deadlines propagate as remaining budget or via protocols accounting for clock skew.
- [ ] Retries share an end-to-end deadline.
- [ ] Leases/expiries have proper authority and fencing, not solely local wall clocks.
- [ ] Schedulers handle DST and local times per policy.
- [ ] Tests cover wall-clock jumps forward/backward, slewing, skew, and pause/resume.
- [ ] Fake clocks are used for reproducible time-logic testing.
- [ ] Reports document clock source, units, clock domain, and relevant error margins.

## 19. Takeaways

A wall clock answers **when an event occurred**; a monotonic clock answers **how long it took**. Use UTC and explicit timezones to record points in time; use monotonic clocks to measure latency, timeouts, retries, startup, shutdown, and failover durations. Never compare monotonic values across hosts or mix them with calendar timestamps.

In distributed systems, clocks can diverge and timestamps alone do not prove causality. Combine time synchronization, traces, sequences, acknowledgements, and audit evidence. Test wall-clock jumps, clock skew, DST, pause/resume, and fake clocks to ensure timing logic does not corrupt SLIs/SLOs, timeouts, leases, failovers, or RTO/RPO conclusions.
