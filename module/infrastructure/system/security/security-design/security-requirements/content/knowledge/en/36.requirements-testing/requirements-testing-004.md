# Boundary testing: testing boundaries of security requirements

## 1. What does boundary testing verify?

**Boundary testing** checks behavior at and near the points where system rules change. A value may be valid on one side yet invalid on the other; a permission may still be valid before a moment in time yet expire at that exact moment. A tiny discrepancy at a boundary can cause major consequences if it is an authentication, authorization, or data-disclosure decision point.

For example, the system allows at most 5 concurrent running export jobs per organization. If the condition check is wrong or updates are non-atomic, a 6th job can still be accepted. If download deadlines are interpreted differently by the API and the storage store, one download path may continue serving data when another path has already denied it.

In testing security requirements, the goal is not only finding off-by-one bugs. You must confirm that the system enforces the specified limit, creates no side effects when denying, and misses no access path within the requirement's scope.

This lesson uses two related perspectives that must be distinguished:

- **Boundary value analysis:** checking around the start, end, or threshold of an ordered value domain.
- **Protection boundary testing:** checking transitions across subjects, organizations, resources, roles, or trust zones. This is not necessarily a less-than or greater-than numeric problem.

After this lesson, learners can turn a security requirement into a boundary model, select test data, write expected results, and evaluate evidence limits. Numbers and rules in the examples are hypothetical for the lesson and must be re-determined in real contexts.

## 2. Turning requirement wording into a boundary model

### 2.1. Specify domain, units, and comparison conditions

Before writing tests, look for words like "maximum," "at least," "before," "no more than," "expires," "only," "same organization," and "after revocation." Each term must be turned into a condition clear enough to conclude true or false.

| Component to specify | Question to answer | Example |
| --- | --- | --- |
| Quantity or attribute | What is being compared? | Count of running jobs, file size, age of authentication evidence |
| Value domain | Integer, timestamp, string, or a set of roles? | Count is an integer, not an arbitrary floating-point number |
| Unit and resolution | Bytes or characters? Seconds or milliseconds? | File limit counted in bytes after transport decoding |
| Boundary and inclusivity | Is a value equal to the threshold permitted? | Size equal to the limit is accepted |
| Authoritative source | Which value is trusted for the decision? | Server clock, owning organization in system data |
| Enforcement point | Checked at UI, API, worker, or data store? | Every in-scope content-serving path must check |
| State and timing | Rule applied at creation, processing, or download? | Permission may be revoked between queuing and execution |
| Failure behavior | What to do if unable to measure or verify? | Deny new downloads when permission cannot be verified |

"Files must not be too large" is not enough to create boundary tests. "Document content after transport decoding has a maximum size of B bytes" is clearer, yet still needs overflow behavior, streaming handling, and policy for compressed content if supported.

### 2.2. A boundary condition can have multiple layers

A download request may simultaneously require a valid identity, right organization permission, unexpired deadline, and undeleted resource. Testing each condition separately helps find local bugs; testing combinations helps find wrong ordering, bypass branches, or state errors.

Do not assume a UI condition is the final protective condition. Testers must call server-side processing paths directly in permitted environments while checking workers, administrative paths, or other download paths if the requirement applies to them.

## 3. Selecting values around numeric boundaries

### 3.1. Inclusive integer interval on both ends

Suppose an API accepts a page-row parameter per requirement:

> `pageSize` must be an integer between 1 and 100 inclusive. Values outside the range must be rejected, not automatically clamped to the nearest value.

The basic boundary data set includes:

| Value | Position | Expected result |
| --- | --- | --- |
| 0 | Just below lower bound | Reject |
| 1 | At lower bound | Accept |
| 2 | Just inside lower bound | Accept |
| 99 | Just inside upper bound | Accept |
| 100 | At upper bound | Accept |
| 101 | Just above upper bound | Reject |

For short intervals, some points may overlap; take the unique set of values rather than creating identical cases just to hit a count. Have a representative middle value to confirm the normal valid path, though it does not replace boundary cases.

If the requirement allows normalization or automatic clamping instead of rejection, expected results must follow the exact approved rule. Do not pick behavior convenient for testing when the requirement is undecided.

### 3.2. Boundaries are not always one unit apart

For integers, adjacent points are usually `b - 1`, `b`, `b + 1`. For time or decimal numbers, choose steps per the real resolution of the contract and storage mechanism. Do not pick an arbitrary epsilon and assume it is the system's adjacent value.

If the API accepts milliseconds yet the storage tier rounds down to seconds, test conversion at the boundary. If data uses fixed-precision decimals, choose points representable at that precision. Do not use floating-point error to justify a security rule that requires exact limits.

### 3.3. Far-off boundaries and invalid representations are a supplementary class

For `pageSize`, also consider negative numbers, very large values, fractional numbers, strings, `null`, and missing fields. These cases test input domain and representation handling, not all of which are boundary values in the narrow sense.

Very large values can expose casting or overflow bugs during conversion. The right outcome is not merely "no data returned": the system must not turn it into an unintended allowed value, bypass limits, or corrupt processing state.

## 4. Data boundaries: missing, empty, Unicode, and normalization

### 4.1. Do not collapse all empty forms into one case

The following inputs may carry different meanings:

- Field absent from request.
- Field present with value `null`.
- Empty string or whitespace-only string.
- Empty list or list containing empty elements.
- Value provided yet unparseable per specified type.

If an absent field is replaced by a default, verify that the default is safe and matches the contract. If a target organization field is missing, using a previous organization from a cache can create out-of-scope access.

Zero returned records also does not mean bad input. A valid query may find no data. Distinguish parameter domain from result count to avoid setting wrong expectations.

### 4.2. Characters, code points, UTF-16 units, and bytes are not the same

If a requirement limits length without stating how to count, testing lacks a clear basis. Strings that look short can still have multiple representations.

| Illustrative string | Unicode code points | UTF-16 code units | UTF-8 bytes |
| --- | --- | --- | --- |
| `A` | 1 | 1 | 1 |
| `é` as U+00E9 | 1 | 1 | 2 |
| `e` followed by U+0301 | 2 | 2 | 3 |
| `🙂` as U+1F642 | 1 | 2 | 4 |

In Java, `String.length()` counts UTF-16 units, not UTF-8 bytes or user-perceived characters. Even code point count can differ from displayed grapheme clusters.

If the limit is in bytes, craft test data so the **actual byte count** lies just below, at, and just above the threshold. If the limit is grapheme clusters, an agreed segmentation rule is needed; do not substitute the result of a different count.

### 4.3. Normalization must be consistent across layers

Steps like trimming whitespace, decoding, Unicode normalization, or changing case can alter values before comparison. You must know whether limit checks apply before or after which step.

For instance, if identifiers are normalized before uniqueness checks, tests must use distinct inputs that map to the same canonical form. If policy forbids transforming a secret or identifier type, do not add normalization to expected outcomes yourself.

For encoding-invalid data, check contract behavior at the ingestion point. Do not let one layer replace bad characters while another layer rejects or interprets them differently, and then use differing interpretations for authorization checks.

## 5. Time boundaries of authentication, expiration, and revocation

### 5.1. Validity windows with start and end points

Suppose a temporary permission has a validity window:

```text
notBefore <= now < expiresAt
```

The permission becomes effective at `notBefore` and expires right at `expiresAt`. This is the rule chosen for the example, not to be implicitly applied to every type of deadline.

With millisecond resolution, cases should include:

| Check point | Result under example rule |
| --- | --- |
| 1 ms before `notBefore` | Not yet valid |
| Exact `notBefore` | Valid |
| 1 ms after `notBefore` | Valid if not yet expired |
| 1 ms before `expiresAt` | Valid |
| Exact `expiresAt` | Expired |
| 1 ms after `expiresAt` | Expired |

If acceptable clock skew exists, specify how it is applied and its threshold; then check around the adjusted boundaries. Do not add tolerance to test cases merely because the execution environment is unstable.

### 5.2. Authentication freshness can have different inclusivity

The requirement "MFA completed no more than 10 minutes before the operation" can be specified as:

```text
0 <= now - authenticatedAt <= 10 minutes
```

At exactly 10 minutes, evidence still satisfies the example's freshness condition. At 10 minutes plus one contract time unit, it must require the specified re-authentication branch or denial.

Also test authentication timestamps lying in the future. Do not treat a negative age as "very fresh" if the contract forbids it. Identity, integrity, and the source of the authentication timestamp must be verified at the appropriate layer; a lone time comparison does not prove evidence is trustworthy.

### 5.3. Revocation latency limits differ from expiration times

Suppose a requirement specifies all new download requests must reflect revocation within at most 60 seconds from when the change is successfully recorded at the authoritative permission source, called `T0`.

| Timestamp | Evaluation |
| --- | --- |
| Before `T0 + 60 seconds` | System may already deny early; do not force it to keep allowing |
| Exact `T0 + 60 seconds` | Must deny new download requests from the subject who lost permission |
| After `T0 + 60 seconds` | Must continue denying, not resurrect via cache or another path |

This is a propagation completion limit, not a guarantee of access throughout the 60 seconds. Writing a test requiring success at second 59 imposes behavior the requirement never demanded.

Measurement points must include all in-scope delays: updates, propagation, caches, tokens, or issued download paths. If a direct URL cannot be invalidated within the limit, the API denying on time is not enough for the whole requirement to pass.

### 5.4. New download requests differ from open streams

A revocation requirement for new downloads does not automatically define whether an in-flight data stream must be interrupted. If interruption is needed, specify check timing, data already sent, and intervention limits.

Data downloaded before revocation cannot be taken back solely via server-side permission changes. Expected results must reflect this limit so as not to make a claim unprovable by testing the current system.

## 6. Quota, counter, and concurrency boundaries

### 6.1. Distinguish current count from count after adding one

Suppose each organization is allowed at most 5 running jobs. If a new operation increments the counter by one, the acceptance condition is running count **less than 5**, followed by reserving the slot and incrementing consistently.

| Running count before request | Expected result |
| --- | --- |
| 0 | May accept if other conditions are met |
| 4 | Accepts one job, total becomes 5 |
| 5 | Rejects or queues per policy; does not make running total 6 |
| Greater than 5 | Detects violation state or runs recovery per spec; do not silently treat as normal |

Checking the right expression in one function is not enough. Two concurrent requests can both see 4 and both be accepted if reading, checking, and reserving are not guaranteed atomic by design.

### 6.2. Concurrency test case at the boundary

An integration case can prepare organization A with 4 jobs and simultaneously send two valid requests, using a test synchronization point so the two requests contend for the single remaining slot.

Outcomes to verify:

- At no processing point may A's total running jobs exceed 5 per the agreed rule.
- Only one request is accepted into running state; the other behaves per policy.
- Two resources, two reservations, or unintended half-baked states are not created.
- When a request fails or is cancelled, reserved slots are released per rule.
- Organization B's quota is not mistakenly decremented by A's counter.

Do not conclude safety from a single run showing no error. Inspect atomic mechanisms, transaction boundaries, or distributed coordination, along with relevant retries and mid-step failures.

### 6.3. Rate-limit window boundaries

For time-based request limits, know whether windows are fixed or sliding, keyed by account or organization, recording timestamps, and rules for denied requests.

A fixed-window system can behave differently from a sliding window right before and after window boundaries. Expected results must follow the specified algorithm and goal, not a generic boundary dataset shared across all limiters.

Try changing identities, sessions, or ingress points within permitted scope if the requirement must maintain unified limits across those paths. A limit on the UI or a single app node may not meet the system-wide requirement.

## 7. Size, streaming, and recovery boundaries

### 7.1. Measuring the right data layer

Suppose document content is permitted up to `B = 1,048,576` bytes after transport decoding. Create test data of actual sizes `B - 1`, `B`, `B + 1` bytes at that layer.

Do not use total network request size instead of document size if the contract excludes framing. Do not trust the declared length field alone if the system must protect based on actual bytes received.

If compressed content is allowed, separate limits are needed for compressed data, decompressed data, and processing resources. A small wire payload can produce huge output; testing the pre-decompression limit does not prove the post-decompression limit.

### 7.2. Boundaries not aligned with transmission chunk boundaries

With streaming processing, the byte exceeding the threshold may occur mid-chunk or right at a chunk transition. Create different chunking splits while keeping the same content to test that total size is calculated consistently.

When exceeding the limit, check stopping reception per design, cleaning temporary files, returning quotas, and not publishing incomplete resources as valid resources. A proper error response that leaves behind a downloadable file is a security failure.

### 7.3. Recovery objective boundaries

Boundary testing also applies to recovery requirements. For instance, if the recovery data point must be no older than 15 minutes before the outage, determine which data point serves as baseline and check levels just under, at, and over the limit.

For recovery time, define the start milestone and minimum functions that must work again. Completing file copying may not mean the business is ready, with decryption keys, right identities, and right authorization.

A drill finishing earlier than the limit provides evidence for the executed scenario. It does not prove all loss scenarios recover within the limit. When needed, combine drills with design, dependency, and operational-capacity assessments.

## 8. Subject, organization, and resource boundaries

### 8.1. These are permission boundaries, not identifier arithmetic

For authorization requirements, the key point is the relationship between subject and resource. An identifier one greater or one less does not automatically reflect a permission boundary.

A test matrix may include:

| Subject | Resource | Relationship | Expected result per requirement |
| --- | --- | --- | --- |
| Admin A | A's report | Right org, sufficient permission | Allow if other conditions are valid |
| Admin A | B's report | Different org | Deny, do not disclose content |
| Regular member A | A's report | Same org, lacks export permission | Deny |
| Recently revoked user | Previously allowed report | Permission no longer valid | Follow specified revocation limit |
| Worker | Job requesting B's data yet registered to A | Mismatched relationship info | Do not process using worker's broad privileges |

Knowing a resource identifier is not proof of permitted access. Tests should prepare real resources existing outside the subject's scope, rather than sending non-existent IDs and treating error responses as right authorization.

### 8.2. Checking both response and side effects

A denied request must not silently create reports, issue URLs, elevate permissions, or send notifications containing sensitive data. Observe the database, queues, file store, or corresponding business effects within test scope.

Error messages must follow the contract and not disclose out-of-permission data. Do not assume every system must use the same response code to avoid existence leaks; what matters is a clear, consistent, appropriately verified rule.

Cache checks must also follow exact boundaries. An allow result for user A or organization A must not be reused for user B or organization B merely due to matching local identifiers or call paths.

## 9. Boundary combinations and state transitions

### 9.1. Choosing combinations along harm paths

Checking each dimension independently can miss bugs that appear only when conditions coincide. Notable combinations include:

- Permission expires right when a worker begins reading data.
- Two requests contend for the last slot in the same organization's quota.
- File exceeds by one byte yet already created a record and emitted a completion event.
- User is revoked while cache still holds stale results and the permission service temporarily fails.
- Restoring an old backup resurrects expired resources or permissions.

There is no need to run the Cartesian product of every value in every dimension. Partitioning and reasoned combination selection can be used, but multi-condition combinations needed to reproduce key abuse paths must be kept. Pairwise coverage does not guarantee finding bugs requiring three simultaneous conditions.

### 9.2. Diagramming states before writing test cases

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Processing: Conditions met to execute
    Pending --> Denied: Permission no longer valid
    Processing --> Ready: Completed and eligible to publish
    Processing --> Failed: Error or limit violation
    Ready --> Expired: Expired or revoked
    Expired --> [*]
```

The diagram is an example for discussion, not a default rule for all jobs. Specify what happens if permissions change during processing or if failures are retried. Do not let retries transition an expired resource back to downloadable state without corresponding permitting conditions.

### 9.3. Checking conditions at meaningful moments

Checking permissions when receiving a request does not automatically ensure permissions remain valid when the worker uses data or when serving content. This is the issue of state changing between check and use.

Test cases must control event ordering: create job, hold worker at wait point, change permission, then let worker continue. Expected results must follow the agreed requirement on when permissions are re-evaluated, not what is convenient for implementation.

## 10. Designing a conclusive boundary test case

### 10.1. Specifying conditions and expected-result sources

A test case needs at minimum:

1. Requirement identifier and applicable version.
2. Boundary, domain, unit, and inclusivity under test.
3. Initial data, subject, resource, and state.
4. Action together with the invoked enforcement point.
5. Expected functional outcomes, data, and side effects.
6. Mandatory audit events or operational signals if within requirements.
7. How time, concurrency, or dependency failures are controlled.
8. Cleanup conditions and evidence to preserve.

If an expected outcome cannot be written at the exact threshold, that may be a specification gap. Log the question and complete the requirement before using the test case as an acceptance criterion.

### 10.2. Example traceability catalog

| Test case | Illustrative requirement | Boundary point | What must be proven |
| --- | --- | --- | --- |
| BT-PAGE-01 | SR-PAGE-01 | 0, 1, 2, 99, 100, 101 | Integer domain and inclusivity at both ends |
| BT-TIME-01 | SR-TEMP-01 | Before, at, after expiration | No permission granted from exact expiration moment |
| BT-FRESH-01 | SR-AUTH-01 | 10-minute age and right after | Authentication freshness per finalized rule |
| BT-REV-01 | SR-REV-01 | At and after propagation limit | All new download paths reflect revocation |
| BT-QUOTA-01 | SR-QUOTA-01 | Last slot with two concurrent requests | Does not exceed quota, no reservation leaks |
| BT-SIZE-01 | SR-DATA-01 | B - 1, B, B + 1 bytes | Limit at right data layer, no unintended valid resource left behind |
| BT-AZ-01 | SR-AZ-01 | Same and different org, sufficient and lacking permission | Permission on resource, not merely existence |
| BT-STATE-01 | SR-JOB-01 | Revocation between queue and processing | Permission evaluated at the time specified by requirement |

Test case names and link counts do not by themselves prove coverage. Data, execution steps, and results must be read to see how far each commitment was verified.

## 11. Automating time with a controllable clock

### 11.1. Java example for validity conditions

The snippet below illustrates checking the validity window `notBefore <= now < expiresAt` using a fixed clock. It checks only the time condition; it does not perform signature, identity, resource-permission, or revocation verification.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public final class BoundaryTimeExample {
    static boolean isWithinWindow(
            Clock clock, Instant notBefore, Instant expiresAt) {
        Instant now = clock.instant();
        return !now.isBefore(notBefore) && now.isBefore(expiresAt);
    }

    static void verify(
            Instant now,
            Instant notBefore,
            Instant expiresAt,
            boolean expected) {
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        boolean actual = isWithinWindow(clock, notBefore, expiresAt);
        if (actual != expected) {
            throw new AssertionError("Unexpected result at " + now);
        }
    }

    public static void main(String[] args) {
        Instant start = Instant.parse("2030-01-01T10:00:00Z");
        Instant end = start.plusSeconds(600);

        verify(start.minusMillis(1), start, end, false);
        verify(start, start, end, true);
        verify(start.plusMillis(1), start, end, true);
        verify(end.minusMillis(1), start, end, true);
        verify(end, start, end, false);
        verify(end.plusMillis(1), start, end, false);
    }
}
```

Do not use sleeps to try catching exact expiration times in unit tests. Controllable clocks allow hitting exact points and avoid depending on runner speed. Invalid inputs, ordering of the two timestamps, and error behavior need separate contracts and test cases if the receiving function or class is responsible for handling them.

### 11.2. Limits of testing pure functions

A right time function does not prove the whole flow is right. Calling layers may not use that function, may pass timestamps from untrusted sources, round wrongly, or skip checks on another path.

Therefore, appropriate evidence layers are needed: unit tests for conditions, integration tests for conversions and time sources, and system tests for in-scope execution paths. Select layers by requirement and risk; do not copy the same case across every layer just to inflate counts.

## 12. Collecting evidence and avoiding flaky results

### 12.1. Recording full execution context

Evidence should contain requirement version, test case, build, configuration, environment, boundary data, measurement units, and result. For time boundaries, reliable measurement milestones are needed; for concurrency, explainable ordering or synchronization points.

Keep passed, failed, not-run, blocked, and partially verified states separate. Do not treat skipped or data-setup-failed cases as passed. If expectations remain vague, log a requirement gap instead of altering expectations to match current results.

### 12.2. Do not blur boundaries to hide unstable environments

A measurement with uncertainty larger than the interval to distinguish lacks sufficient basis to conclude at the boundary. Improve control or measurement, choose an appropriate test layer, or record a bounded conclusion; do not relax requirement thresholds yourself.

In distributed systems, know which clock serves as baseline and which skew can affect measurements. Using averages or percentiles does not prove a maximum commitment for every request if the contract is not written in percentiles.

When flaky failures occur, keep evidence and find the root cause. Retrying until getting one green run and discarding red results masks the exact contention or timing bugs boundary testing is meant to find.

### 12.3. Checking both audit and sensitive data

If requirements demand recording denied decisions, boundary cases should verify the event has sufficient subject, resource, outcome, and appropriate correlation IDs. Do not log tokens, secrets, or customer data into reports just to prove the test case.

A right denial whose log contains prohibited content can still violate another requirement. Track outcomes separately so a success does not hide a failure on the same network request.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Testing only values just outside the range | Misses erroneous rejection right at the bound | Test below, at, and inside the boundary appropriately |
| Not deciding the equals sign | Expectations differ across teams | Specify inclusivity before finalizing test cases |
| Using character counts instead of bytes | Limits can fail on multi-byte data | Measure right units and data layer |
| Lumping missing, null, and empty together | Misses default branches or separate handling branches | Partition representations per contract |
| Using wall clock and sleep | Flaky cases, fails to hit exact boundaries | Control time at the appropriate layer |
| Requiring allowance before revocation deadline | Creates a commitment absent from the requirement | Distinguish completion deadline from window that must remain permitted |
| Testing only one request when near full | Misses last-slot contention bugs | Test concurrency and reservation mechanisms |
| Looking only at response codes | Misses temporary files, jobs, or unintended granted permissions | Check state and side effects |
| Using only non-existent resources | Does not prove denial of real out-of-permission resources | Prepare real resources outside the subject's scope |
| Assuming API passes because UI blocks | Direct call path bypasses checks | Test at the requirement's enforcement point |
| Closing entire requirement because one path passes | Misses workers, direct paths, or admin channels | List in-scope paths and corresponding evidence |
| Adjusting test thresholds to match results | Legitimizes bugs or weakens requirements | Re-evaluate requirements via process if changes are truly needed |

## 14. Practice and handoff conditions

### 14.1. Test case design exercise

A system grants support permission for exactly one organization for 30 minutes. Staff must have MFA evidence no older than 10 minutes before granting permission. Each organization may have at most 3 active support sessions. When permission is revoked, all new data-read requests must reflect the change within at most 60 seconds. Export files have a business-confirmed size limit; permissions and configurations can be restored from backups.

Perform the following:

1. Identify value, time, counter, state, and access-permission boundaries.
2. Document inclusive or exclusive rules at each point; note which parts still need clarification.
3. Create data just below, at, and just above each ordered threshold.
4. Distinguish the 30-minute expiration milestone from the 60-second revocation propagation limit.
5. Design a case with two requests contending for the last slot in the 3-session quota.
6. Design a case with an existing resource belonging to another organization, including a previously issued download path.
7. Define file size by unit and data layer, then test exceeding the limit along with side effects.
8. Verify recovery does not resurrect expired permissions; record the current permission source to check against.
9. Link each case to requirements, evidence to preserve, and conclusion status.

Do not assume every variant currently has a bug. The goal is creating cases capable of distinguishing right from wrong per requirements and covering key harm paths.

### 14.2. Checkpoints when handing off a boundary test suite

- Boundaries have clear domains, units, resolutions, and inclusivity.
- Expected results are derived from confirmed requirements, not current behavior.
- Data exists at and around boundaries, along with relevant missing or wrong-type forms.
- Time boundaries use appropriate time sources and measurement milestones.
- Quotas are tested with concurrency, retries, and mid-step failures if in scope.
- Organization, subject, and resource boundaries are tested with real existing data in the test environment.
- Key state transitions and risk-grounded combinations are covered.
- Rejections create no side effects or disclose out-of-contract data.
- Traceability exists to requirements and evidence by execution version.
- Measurement limits, untested paths, and open specification questions are documented.

A useful boundary test suite must pinpoint exactly where rules change, mandatory behavior at that point, and observable evidence. Its value lies in proving protective limits are properly enforced across the requirement's scope while exposing conditions not yet specified clearly enough.
