# Clock Jumps, Timezone Changes, and Expiration Conditions

Time is a critical dependency in almost every distributed system. Applications use time to measure timeouts, compute data age, expire tokens, coordinate schedules, validate certificates, handle retries, and determine event ordering. If the system clock jumps forward, jumps backward, or skews between nodes, behavior can change even when business logic stays the same: tokens expire prematurely, locks are released while the owner is still working, retries fire in bursts, data is treated as stale, or jobs execute at the wrong time.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLIs/SLOs, long-running tests, fault injection, failover, and post-incident recovery. The objective is to distinguish calendar time from measured duration, understand the impact of clock jumps and timezones, define clear expiration conditions, and build reproducible time tests without distorting reliability results.

## 1. Two Time Concepts to Distinguish

Applications typically work with two types of clocks serving different purposes:

- **Wall clock:** represents a point on the calendar timeline, usually as a UTC date-time or timestamp. It is used for auditing, schedules, record creation/update times, absolute deadlines, and user display.
- **Monotonic clock:** provides a counter that only moves forward within a clock domain and is not adjusted backward or forward for ordinary calendar time changes. It is suitable for measuring durations, timeouts, and wait intervals within a process.

Do not use a wall clock to measure duration if the system can adjust the clock during measurement. For example, a request starts at 10:00:00 on the wall clock. While the request runs, the clock is stepped back 5 seconds. Subtracting start time from end time can yield a negative duration or one longer than reality. Using a monotonic clock to measure elapsed time avoids this distortion.

Conversely, a monotonic clock is not a calendar point in time. Its values are generally meaningless if stored in a database for others to interpret as date-time, and should not be compared directly across different machines. It is only suitable for computing intervals within the same clock domain per platform semantics.

| Need | Appropriate time type | Example |
|---|---|---|
| Measuring request latency | Monotonic | From sending the request to receiving the response |
| In-process timeout | Monotonic | Stop waiting after 2 seconds elapsed |
| In-process retry backoff | Monotonic | Wait 500 ms then retry |
| Storing transaction timestamp | UTC wall clock | `2026-12-10T08:30:00Z` |
| Token expiration at a point in time | Wall clock/Instant | `expires_at` |
| Schedule running at 09:00 in Hanoi | Local date-time + timezone ID | 09:00 `Asia/Ho_Chi_Minh` |
| Measuring failover recovery time | Monotonic at measurement source or synchronized timeline | Duration from fault to user recovery |

## 2. Wall Clock, UTC, Offset, and Timezone

A timestamp representing an absolute instant needs a clear convention. UTC is the standard reference for storing and exchanging points in time. For example, `2026-12-10T08:30:00Z` represents the exact same instant regardless of where the viewer is located.

A timezone is a set of rules converting between an absolute instant and local calendar time. Do not equate a timezone with a fixed offset. `UTC+07:00` is an offset at a point in time; `Asia/Ho_Chi_Minh` is a timezone identifier carrying historical and ongoing rules maintained by the timezone database. Some regions change offsets seasonally or by legal decree; the current offset is insufficient to describe past or future schedules for that region.

### 2.1. Storage and Display Rules

For events that have already occurred, usually store the absolute instant in UTC or an equivalent type with instant semantics. When displaying, convert to the timezone required by the user or business logic.

For a recurring schedule in local time, such as "run at 09:00 every day in Paris," store both the schedule rule and the timezone ID. Storing only a single UTC timestamp for the next run fails to capture the intent when seasonal offsets change.

For business dates without a specific time of day—such as birth dates, holidays, or settlement dates—use a date-only type. Do not convert a date-only value through UTC as if it were an instant; conversion can shift the displayed date by a day.

| Data | Representation to consider | Reason |
|---|---|---|
| Event that already occurred | UTC instant/timestamp | A single unambiguous point on the timeline |
| Date-time entered in local timezone | Local date-time + timezone ID or confirmed offset | Preserves the user-intended time |
| Regional recurring schedule | Schedule rule + timezone ID | Respects calendar offset transitions |
| Date without time | Date-only | Prevents off-by-one-day shifts from timezone conversion |
| Duration/timeout | Duration or monotonic elapsed time | Independent of calendar date and timezone |

### 2.2. An Offset Does Not Replace a Timezone ID

A system storing `2027-03-28 09:00 +01:00` knows the offset at that moment, but does not know whether the user wants to keep "09:00 local time" if regional rules change in the future or preserve the absolute instant. For future schedules, store the timezone ID along with a policy for rule changes.

When receiving time from clients, clarify whether the client sends UTC, an offset, or local time with a timezone. A string like `2026-12-10 09:00` without timezone info can be interpreted differently by different servers. Do not rely on the default timezone of a server or container.

## 3. Clock Jumps and Clock Skew

A clock jump is a sudden change in the wall clock value. A clock may jump forward or backward due to time synchronization, manual adjustment, VM/snapshot restore, hypervisor bugs, or misconfiguration.

- **Clock step forward:** wall clock jumps ahead. Deadlines or tokens may be treated as expired early; schedulers may skip scheduled ticks between the old and new values.
- **Clock step backward:** wall clock jumps back. Expired tokens may appear valid again; jobs may run repeatedly; new timestamps may be smaller than previously recorded timestamps.
- **Clock slew:** the clock is adjusted gradually by running slightly faster or slower to reduce offset without introducing a large step. Wall-clock-measured durations can still have distorted drift rates.
- **Clock skew:** the difference between clocks across nodes or between a system clock and a reference source.
- **Clock drift:** divergence that grows over time due to oscillator frequency characteristics or operating conditions.

Clock jumps and clock skew are distinct issues. One node can experience a clock jump while others do not; or all nodes advance steadily while remaining several seconds apart. Distributed systems must handle both.

### 3.1. Sources of Time Changes

Common causes include:

- Time synchronization services (NTP/PTP or platform mechanisms) adjusting the clock.
- Administrators manually changing the clock or timezone on a machine.
- VM/container hosts being paused, resumed, snapshotted, or migrated.
- Servers losing connectivity to the time source for an extended period and then resynchronizing.
- Inconsistent timezone configurations or timezone database versions across environments.
- Applications inconsistently using host clocks, virtualized clocks, or simulated clocks.
- Leap second events or time-provider leap smear policies.

Not every wall clock change produces the same effect on the monotonic clock. Exact behavior depends on the OS, runtime, hypervisor, and clock configuration. When testing, measure and record both rather than assuming all platforms react identically.

## 4. Why Clock Jumps Affect Reliability

Time often sits inside control conditions rather than just display data. When a time condition is wrong, a component can make incorrect decisions even when other data and algorithms are valid.

### 4.1. Timeouts and Deadlines

If a timeout is computed as `wall_clock_now - start_time`, a backward clock jump can make a request wait longer than expected; a forward jump can trigger an immediate timeout. This can cause clients to close connections while the server is still processing, or trigger retries after an operation has already committed.

Timeouts should be represented as durations and measured with a monotonic clock within a process. For absolute deadlines passed across services, specify timezone/UTC, clock skew tolerance, and how the deadline converts into remaining budget at each hop.

### 4.2. Token, Session, and Credential Expiration

Tokens can carry `issued_at` and `expires_at`. If the verifier's clock is faster than the issuer's, tokens can be rejected early; if slower, tokens can be accepted past their intended policy expiration. A clock skew tolerance may be supported, but it must be strictly bounded because it extends or shrinks the validity window.

Session inactivity timeouts must also distinguish absolute time from idle duration. If each request updates `last_seen_at` using the wall clock and the clock steps backward, the idle duration calculation can break. For inactivity durations within a single process or node-bound session, monotonic time can work; for distributed sessions, a clear time model and synchronization rules are needed.

### 4.3. Leases, Distributed Locks, and Leader Election

Leases grant resource ownership for a period of time. If node A thinks its lease is still valid due to a backward clock jump while node B has already been granted a new lease, both can perform operations simultaneously. If node B's clock runs fast, it may claim ownership prematurely.

Do not rely solely on each node's local wall clock to guarantee distributed mutual exclusion. The design needs fencing tokens, epochs, quorums, or a lease authority with well-defined semantics. The write-receiving system must reject operations bearing an old fencing token, even if the previous owner still believes its lease is active.

### 4.4. Cache TTL and Data Expiration

Caches may use TTL to determine how long an entry stays valid. If TTL is implemented using an absolute wall-clock timestamp, a clock jump can evict entries early or keep them alive too long. If the cache uses an internal monotonic duration, wall-clock jumps may not affect it directly, though restarts or cross-node entry distribution still require handling remaining time.

For data that must expire at a business instant—such as a coupon expiring at midnight in a specific timezone—store the properly converted absolute instant. For a 5-minute cache TTL from creation time, duration semantics are usually more appropriate.

### 4.5. Retries, Backoff, and Circuit Breakers

Retry backoff and circuit breaker open periods are durations. If based on the wall clock, a backward jump can prolong the wait state; a forward jump can trigger many retries simultaneously, creating a thundering herd. Use monotonic time for in-process elapsed timers and add jitter where needed to spread retries.

In distributed systems, circuit breaker state may be shared across nodes. In that case, define how deadlines are stored, how clock skew is handled, and how to prevent all nodes from retrying a dependency at the exact same moment.

### 4.6. Event Ordering and Auditing

Wall-clock timestamps are useful for auditing and investigation, but they do not guarantee causal order across nodes. A later event can carry a smaller timestamp due to clock skew. When transaction or message ordering matters, use sequences, offsets, versions, causal metadata, or appropriate logical timestamps rather than sorting solely by wall clock.

## 5. Expiration Semantics

"Expires after 10 minutes" sounds simple, yet can be interpreted in multiple ways. To test properly, define the starting point, clock type, comparison boundary, and post-expiration behavior.

An expiration policy must answer:

1. Does the lifetime start at creation, commit, issuance, or when the user receives the resource?
2. Does expiration use a duration or an absolute timestamp?
3. Does the boundary use `now >= expires_at` or expire only when `now > expires_at`?
4. Does the system deny access immediately upon expiration or only purge data later?
5. Is there a grace period or clock skew tolerance?
6. If time is unavailable or the clock source fails, does the system fail-open or fail-closed?
7. Must expiration be enforced consistently across cache, database, API, and workers?

### 5.1. Duration TTL vs. Absolute Expiration

**Duration TTL** describes a time span starting from an event, e.g., a cache entry lives for 300 seconds after creation. If the TTL tracks duration within a single node, a monotonic clock avoids wall clock jump issues.

**Absolute expiration** describes a specific point in time, e.g., a certificate or coupon expires at `2027-01-01T00:00:00Z`. The system must compare against a wall clock with a clear convention and handle clock skew among issuer, verifier, and service.

Do not substitute one for the other without considering business meaning. "Hold reservation for 15 minutes from creation" differs from "reservation expires at 17:00 local time."

### 5.2. Expiration and Cleanup Are Two Separate Concerns

A record can become invalid immediately at its expiration instant while being physically deleted later by background cleanup. Delayed cleanup is not necessarily a bug if APIs and queries always check `expires_at` before use. Conversely, timely physical deletion does not guarantee access is blocked if caches or replicas still serve stale data.

Measure separately:

- **Logical expiration:** the instant a resource is no longer permitted to be used.
- **Enforcement latency:** the delay from expiration until all access paths properly reject it.
- **Physical cleanup latency:** the delay until the data is purged from storage/cache.

SLOs should focus on what users and the business require. For example, access must be denied right after the deadline within defined tolerance, whereas physical cleanup may complete within a few minutes.

### 5.3. Grace Periods and Clock Skew Tolerance

Some protocols allow a small tolerance to absorb clock differences. For instance, a verifier accepts a token slightly before its valid-from time or slightly after its expiration within a defined margin. A grace period can reduce errors from minor skew, but it widens the effective validity window of credentials or resources.

Document the tolerance, which side applies it, and the security/business impact. Do not stack multiple tolerances across layers without calculating the total effective validity window.

## 6. Timezone Changes and Calendar Edge Cases

Timezones affect how local time, schedules, cutoff dates, and business deadlines are interpreted. A timezone can change its offset due to daylight saving time (DST), legislative decisions, or timezone database updates.

### 6.1. Non-Existent or Repeated Local Times

When local clocks spring forward for DST, a block of local time does not exist. For example, a schedule set for 02:30 on a transition day may have no corresponding instant. When clocks fall back, a block of local time occurs twice, creating two distinct instants with the same local time string.

For recurring schedules, policies must be defined:

- If a local time does not exist, skip the run, run immediately after the gap, or shift to the next valid time?
- If a local time occurs twice, run once or twice?
- If timezone database rules change in the future, will existing schedules follow the new rule or keep the original instant?

Do not let the runtime pick an implicit default undocumented. These decisions can affect recurring billing, backup schedules, reports, and business jobs.

### 6.2. Local Schedules vs. Absolute Instants

These two requirements are different:

- "Run exactly 24 hours after the previous run" is a duration-based schedule.
- "Run at 09:00 every day in local time" is a calendar-based schedule.

Using a fixed 24-hour interval for the second requirement causes the displayed hour to shift when the timezone changes offset. Conversely, using local 09:00 for the first requirement means the elapsed gap between runs may not equal 24 hours on DST transition days.

### 6.3. Leap Seconds and Leap Smear

UTC has rules for handling leap seconds. Some systems represent leap seconds directly, while some platforms use leap smear to spread the adjustment over a window. Inconsistent handling can cause discrepancies across timestamp sources.

Ordinary applications should rely on platform clock APIs and semantics rather than assuming every UTC day has exactly 86,400 seconds across all representations. If a system has strict timing precision requirements, document the clock source, leap policy, and cross-node synchronization approach.

## 7. Interaction Between Clock Jumps and Expiration Conditions

Hard-to-detect bugs often emerge when multiple time mechanisms interact. For example, a token is issued on node A, verified on node B, cached in C, and used to call service D. If nodes have clock skew, cache TTLs and token `exp` claims can yield conflicting outcomes.

| Situation | Possible behavior | What to verify |
|---|---|---|
| Clock jumps forward | Tokens/sessions expire early; cleanup runs prematurely | Divergence between business time and system time |
| Clock jumps backward | Tokens remain valid longer; TTL extends; jobs re-run | Expiration policy and deduplication |
| Node A faster than node B | A issues a token that B rejects prematurely | Clock skew tolerance and time sync |
| Node A slower than node B | B accepts a token past the issuer's deadline | Acceptance bounds and validity extension risk |
| Different timezones | Jobs or expiration dates shift by hours or days | UTC, timezone ID, and runtime configuration |
| DST spring forward | Local schedule time does not exist | Skip or shift policy |
| DST fall back | Job may execute twice | Execution count policy and idempotency |
| VM resume after pause | Timers or leases may expire during pause | Platform monotonic clock behavior and lease check on resume |
| Replica lag combined with expiration | Replica returns pre-expiration or post-expiration state | Consistency, cache invalidation, and time source |

For leases and locks, test both clock jumps and network partitions. An old node may pause, its lease expires at the coordinator, a new node is granted ownership, and then the old node resumes and continues executing. A fencing token or epoch must block the old node from writing data even if it has not received notice that its lease expired.

## 8. Designing Reproducible Time Tests

Changing the system clock in a shared environment can affect many other processes, certificates, schedulers, logs, and services. Therefore, prefer injecting time at the application layer or in an isolated environment via a clock abstraction. Only test OS-level system clock jumps in dedicated environments with controlled scope, permissions, and recovery mechanisms.

### 8.1. Decoupling Clocks from Business Logic

Design the application so time-sensitive logic accepts a clock interface or time provider. In production, the provider reads the OS wall clock and monotonic clock; in tests, the provider can be controlled to advance, rewind, or freeze.

Pseudocode example:

```text
interface Clock:
    instant_now()       // calendar instant
    monotonic_now()     // duration counter

function is_expired(expires_at, clock):
    return clock.instant_now() >= expires_at

function wait_until_deadline(duration, clock):
    start = clock.monotonic_now()
    while clock.monotonic_now() - start < duration:
        wait_briefly()
```

This is a conceptual example. Exact APIs vary by language and runtime. What matters is that test code can control time without altering the clock of the entire machine.

### 8.2. Testing Expiration Boundaries

For a deadline `expires_at`, test these points:

- Just before the expiration instant.
- Exactly at the expiration instant.
- Just after the expiration instant.
- After any grace period, if applicable.
- When the clock source is skewed within tolerance.

Verify read APIs, write APIs, background workers, caches, and internal access paths. One endpoint might reject properly while a worker still processes expired jobs.

### 8.3. Testing Clock Step Forward/Backward

Using a simulated clock:

1. Start a request or session with a timeout duration.
2. Record monotonic start and wall-clock start.
3. Advance the wall clock by an amount larger than the timeout.
4. Verify the duration timeout does not trigger falsely if logic uses the monotonic clock.
5. Step the wall clock backward past the start time.
6. Verify the duration is still measured accurately and audit timestamps are not misinterpreted.
7. Check that absolute deadlines react according to the defined policy.

For system-level tests, record state before and after adjustment, the reference clock, the clock source, and all affected processes.

### 8.4. Testing Timezones and DST

Create test cases for:

- The same instant displayed in UTC and local timezone.
- A local time inside a skipped DST gap.
- A local time repeated when DST ends.
- A recurring schedule by timezone ID across an offset transition day.
- Changing the container/host default timezone without altering stored instants.
- Updating the timezone database and verifying future schedules.

Ensure test data records the timezone ID, offset, local time, and expected instant so others can verify it.

### 8.5. Testing Multi-Node Clock Skew

In the test environment, configure node clock providers with different simulated offsets, e.g., node A +2 seconds and node B -3 seconds. Check:

- Tokens issued on A and verified on B.
- Leases granted on A and checked on B.
- Cache TTL created on one node and read on another.
- Event timestamps ordered and reconciled across nodes.
- Failover when a skewed node becomes leader or standby.

Do not test nodes only in isolation. Many bugs only surface when two components have different views of the same deadline.

## 9. Scenario and Evidence Matrix

| Scenario | Objective | Evidence to collect |
|---|---|---|
| Wall clock step forward | Detect premature expiration or skipped schedules | Clock events, token/TTL state, job executions, and API results |
| Wall clock step backward | Detect extended expiration or duplicate jobs | Expiry decisions, duplicate jobs, last-seen and audit timestamps |
| Monotonic duration across clock jump | Ensure timeouts/latency are not skewed | Monotonic start/end, wall-clock start/end, elapsed duration |
| Clock skew between issuer/verifier | Verify token validity | Offset per node, `iat`/`nbf`/`exp`, verification outcomes |
| Lease expiry and node pause/resume | Prevent stale owners from continuing writes | Lease state, epoch/fencing token, write acceptance/rejection |
| Distributed cache TTL | Verify entries expire per semantics | Creation time, TTL, node clock, read/eviction results |
| DST gap | Handle non-existent local times | Timezone ID, local schedule, policy, and execution records |
| DST overlap | Avoid missed or duplicate job runs | Two instants matching local time, run IDs, and idempotency |
| Timezone database update | Preserve accuracy of future schedules | Timezone data version, schedule definition, and expected instant |
| VM pause/resume | Check timers, leases, and deadlines after resume | Pause/resume events, monotonic behavior, lease validation |
| Disconnected clock source | Verify drift, alerts, and fallback behavior | Clock offset, sync status, alarms, and SLIs |

## 10. Example: Expiring Tokens and Recurring Jobs

Suppose a platform issues access tokens with a 15-minute lifetime. Tokens are generated on node A and verified on node B. At the same time, an expired-data cleanup job runs every minute in UTC. The team wants to verify that clock skew does not cause tokens to be rejected too early or accepted too late, and that the job does not run multiple times when the clock changes.

### 10.1. Baseline Setup

Record wall clock and monotonic time on A, B, and the worker. Verify clock sync status, runtime timezone, timezone database version, and tolerance settings. Generate tokens with known `issued_at`, `not_before`, and `expires_at`; document expected behavior before, at, and after expiration.

### 10.2. Injecting Clock Skew

Simulate A being 4 seconds ahead of B, then reverse the direction. Send tokens to verifier B, observe outcomes, and compare against approved tolerance. Verify tokens are not accepted past the allowed window. Record offsets, test token IDs, verification outcomes, and observation timestamps.

### 10.3. Injecting Clock Jumps

Advance the worker's wall clock by 10 minutes in an isolated environment. Check whether the cleanup job processes due records per policy, skips schedules, or triggers a burst of runs. Next, step the wall clock backward and verify the job does not re-execute side effects. Each job has a run ID and idempotency key for reconciliation.

### 10.4. Verifying Results

The team verifies that tokens are valid within the defined window, expire within tolerance, jobs follow the rules, still-valid data is not deleted by mistake, and no duplicate side effects are created. If physical cleanup runs late while all APIs reject expired data, enforcement requirements may pass while the cleanup latency metric is still tracked separately.

## 11. Metrics and Signals to Observe

| Category | Metric or event | Meaning |
|---|---|---|
| Clock health | Offset, drift, sync status, source, step/slew events | Is the clock diverging from the reference source? |
| Duration | Monotonic elapsed, request latency, timeout count | Are duration measurements affected by wall clock jumps? |
| Expiration | Expired/valid decisions, expiry enforcement latency | Are expiration rules enforced on time? |
| Token/session | Reject reasons, clock skew rejections, session age | Are credentials rejected early or accepted late? |
| Lease/lock | Lease owner, expiry, epoch, fencing rejections | Is there a risk of two nodes thinking they own the resource? |
| Scheduler | Scheduled time, actual start, duplicate/missed runs | Are jobs running on schedule and the right number of times? |
| Cache | TTL remaining, stale hits, eviction time | Are entries expiring and evicted from read paths properly? |
| Timezone | Zone ID, tz database version, offset transitions | Do nodes interpret schedules identically? |
| Audit | Event timestamp, sequence/version, correlation ID | Can event order and causality be reconstructed? |

Break down metrics by node, runtime, region, and client type where appropriate. Avoid putting token IDs, user IDs, or request IDs into high-cardinality metric labels; use controlled logs/traces to investigate individual cases.

## 12. Common Mistakes

- **Using wall clock to measure timeouts:** clock jumps make durations negative, too long, or too short.
- **Using monotonic values as stored timestamps:** values are not calendar instants and generally cannot be compared across machines.
- **Storing only an offset without a timezone ID:** future schedules cannot be reproduced accurately when regional rules change.
- **Relying on the server's default timezone:** dev, test, and production environments may interpret the same time string differently.
- **Equating cleanup with expiration:** records may become invalid before physical deletion occurs.
- **Failing to define expiration boundaries:** components may inconsistently use `>` vs. `>=`.
- **Stacking tolerances across multiple layers:** total credential acceptance time can become longer than expected.
- **Relying on per-node wall clocks for distributed locks:** clock skew can produce dual owners; fencing or equivalent mechanisms are required.
- **Assuming DST always changes on a fixed rule:** local laws and timezone databases can change.
- **Failing to test duplicate jobs on backward clock jumps:** schedules may run twice or replay side effects.
- **Testing only a single node:** bugs commonly appear when issuer, verifier, cache, and worker have different clocks.
- **Changing the system clock in a shared environment:** can disrupt services outside the test scope.

## 13. Time and Expiration Testing Process

1. **Identify time requirements:** classify instants, local date-times, calendar schedules, and durations; state SLIs/SLOs or business deadlines.
2. **Identify clock sources:** record wall clock, monotonic clock, timezone ID, sync source, and allowed skew.
3. **Describe expiration semantics:** start point, duration, boundary condition, tolerance, enforcement, and cleanup.
4. **Set up clock abstraction:** allow tests to control time at the application layer while keeping initial data reproducible.
5. **Measure baseline:** record offset, drift, latency, tokens/sessions, TTLs, leases, and normal schedule runs.
6. **Run isolated scenarios:** step forward, step backward, slew, cross-node skew, DST gap/overlap, and timezone updates.
7. **Run combined scenarios:** tokens across nodes, leases with pause/resume, cache TTLs, and schedulers under skewed clocks.
8. **Reconcile:** verify outcomes before/at/after deadlines, missed/duplicate jobs, access control, and side effects.
9. **Restore:** return the clock provider to normal state, verify synchronization, and re-run baseline checks.
10. **Report:** archive configuration, timezone data, clock events, seeds/test timelines, logs/metrics, and deviations from requirements.

Overall flow:

```mermaid
flowchart TD
    A[Classify instants, durations, and local schedules] --> B[Define expiration semantics]
    B --> C[Select clock source and timezone]
    C --> D[Establish baseline]
    D --> E[Inject clock jump or skew]
    E --> F[Verify timeouts, tokens, TTLs, leases, and schedulers]
    F --> G[Reconcile outcomes and side effects]
    G --> H[Restore clocks and re-verify]
    H --> I[Save evidence and conclude]
```

## 14. Completion Criteria and Reporting

A reproducible time test must record:

- Components and features using time: timeouts, tokens, TTLs, leases, schedulers, or audits.
- Clock type used for each calculation: wall clock, monotonic, or calendar/timezone.
- Clock source, offset, drift, timezone ID, timezone database version, and leap policy if applicable.
- Clock step/slew/skew scenario, direction, magnitude, duration, and node scope.
- Expiration semantics: start anchor, deadline, boundary condition, tolerance, enforcement, and cleanup.
- Baseline, test data, token/lease/job markers, and expected results.
- Timestamps, monotonic durations, logs/metrics/traces, and correlation IDs.
- Outcomes before/at/after expiration, missed/duplicate jobs, and data discrepancies.
- Clock recovery time, post-test sync status, and any measurement limitations.

Conclusions must distinguish expiration logic bugs from clock source, timezone, or cross-node skew errors. If tested only with a simulated clock in a single process, conclusions cannot be drawn about NTP, hypervisor, or full OS behavior. If DST or timezone database updates have not been tested, do not extrapolate conclusions to local schedules in regions with changing rules.

Clock jumps, timezone changes, and expiration conditions directly affect timeouts, tokens, caches, leases, and scheduled jobs. By using a monotonic clock for durations, a UTC wall clock for instants, timezone IDs for local schedules, and clearly defined expiration semantics, teams can create reproducible test scenarios, catch clock skew/jump bugs, and prove the system maintains correct behavior under abnormal timing conditions.
