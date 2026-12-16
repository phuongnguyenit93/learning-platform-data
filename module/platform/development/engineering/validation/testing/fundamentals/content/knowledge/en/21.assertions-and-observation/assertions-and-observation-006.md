# Numeric Tolerances and Time Comparison Conditions

> **Learning Objectives:** After this lesson, learners will be able to (1) explain why two numeric values or timestamps can differ at the representation level despite having the same meaning per requirements; (2) distinguish exact equality, absolute tolerance, relative tolerance, and combined tolerance intervals; (3) choose tolerances based on requirements, data precision, and risk rather than picking an arbitrary epsilon; (4) distinguish computational error from business rounding rules; (5) handle floating-point numbers, decimals, currency, `NaN`, and infinity in assertions; (6) distinguish instants, local date/times, timezones, and durations; (7) design timestamp comparison conditions by precision, time windows, and inclusive/exclusive boundaries; (8) avoid flaky tests caused by clocks, timezones, fixed sleeps, and asynchrony; and (9) write assertions with diagnostic messages sufficient for investigation.

This lesson belongs to the **Assertions and Observation** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing *error – defect – failure*, *verification – validation*, test levels, and test types through test case design, data/environment setup, choosing manual vs. automated testing, defect logging, and evaluating risk-based coverage. This lesson focuses on two scenarios that easily make assertions unstable or misleading: **comparing numeric values with representation error** and **comparing times with differing precision, timezones, or boundaries**.

## 1. Assertions Must Reflect the Right Comparison Rules

An assertion is a condition used to decide whether an observation meets an expected result. For some data types, exact equality is appropriate. For others, comparisons require explicit tolerances or time rules.

Examples:
- Item quantities stored as integers: usually require exact equality.
- Monetary amounts normalized to the currency's smallest unit: usually require exact equality per business rules.
- Floating-point calculation results: may require tolerance due to binary representation.
- Timestamps stored to milliseconds while the API returns seconds: require specifying precision comparison rules.
- Response latency: requires checking a bound or distribution, not comparing against a fixed timestamp.
- Asynchronous jobs: require verifying completion within a deadline or permitted window.

Do not use the same comparison for every data type. Before writing an assertion, identify:
1. What quantity is being compared?
2. What are the unit and precision of each side?
3. Does the contract require exact equality, falling within a range, or preserving a relationship?
4. What deviation is acceptable, and on what basis?
5. Are boundaries inclusive of values right at the threshold?
6. If it fails, what data must be displayed for diagnosis?

## 2. Why Can Floating-Point Numbers Differ from Expected Decimal Values?

Computers typically represent real numbers using binary floating-point formats. Many finite decimal fractions have no finite binary representation, just as some fractions have no finite decimal representation.

Example in many languages:

~~~js
0.1 + 0.2 === 0.3
// false under standard floating-point comparison
~~~

The sum may be close to 0.3 while stored as a neighboring binary value. This is not necessarily an addition defect; it is a property of the representation type and arithmetic.

### 2.1. Representation Error and Algorithmic Error

Distinguish:
- **Representation error:** a value cannot be represented exactly in the chosen data type.
- **Rounding error:** a result is rounded according to precision or rounding mode.
- **Accumulated error:** chained operations increase deviation.
- **Algorithmic error:** an approximation algorithm or one with finite numerical stability.
- **Business discrepancy:** an outcome violating product rules, such as miscalculating tax or fees.

Never use tolerance to mask a business discrepancy. Tolerance is appropriate only when requirements permit error or when numeric types produce known representation differences.

### 2.2. Exact Comparison Remains Necessary Where Appropriate

Cases that should generally use exact comparison:
- Integer counts;
- Enums or status codes;
- Monetary amounts normalized to minor units;
- Decimal values stored with defined scale and rules;
- Checksums or digests;
- Outputs matching reference tables when the contract requires exactness.

For example, if item quantity must be 3, asserting `actual == 3` is appropriate. Using a tolerance of `0.01` for quantity could mask a bug producing `3.005` or `2.995` even though those values are invalid.

## 3. Absolute Tolerance

**Absolute tolerance** measures the distance between actual and expected values:

\[
e_{abs} = |actual - expected|
\]

An assertion with absolute tolerance requires:

\[
|actual - expected| \leq \epsilon_{abs}
\]

Where \(\epsilon_{abs}\) is the acceptable absolute error threshold.

Example:
- Expected: `10.0`
- Actual: `10.0004`
- Absolute tolerance: `0.001`
- Error: `0.0004`
- Result: passes because `0.0004` is less than or equal to `0.001`.

### 3.1. When Is Absolute Tolerance Appropriate?

- Quantities have stable units and scale.
- Allowable error is roughly independent of value magnitude.
- Physical measurements have defined resolution.
- Results near zero, where pure relative tolerance can be overly strict.
- An API guarantees values deviate by at most a fixed amount.

For instance, a temperature sensor has a specified allowable error of ±0.2 °C. An absolute tolerance of 0.2 °C makes sense because the requirement directly defines maximum deviation.

### 3.2. Limitations

A fixed absolute tolerance can be too wide at small scales and too narrow at large scales.

Example tolerance `0.01`:
- For expected `0.02`, a deviation of `0.009` is nearly half the value.
- For expected `1,000,000`, a deviation of `0.009` is negligible.

Consider value magnitude and domain meaning before choosing a fixed threshold.

## 4. Relative Tolerance

**Relative tolerance** measures deviation relative to the scale of the value:

\[
e_{rel} = \frac{|actual - expected|}{|expected|}
\]

For non-zero expected values, a relative assertion may require:

\[
|actual - expected| \leq \epsilon_{rel} \cdot |expected|
\]

Example:
- Expected: `1,000`
- Actual: `1,002`
- Relative tolerance: `0.5%`
- Deviation: `0.2%`
- Result: passes.

### 4.1. When Is Relative Tolerance Appropriate?

- Results span multiple orders of magnitude.
- Requirements are stated as percentage error.
- Numerical algorithms have error proportional to input magnitude.
- Comparing performance or throughput by percentage change when defined in percentages.

### 4.2. Why Is Relative Tolerance Hard to Use Near Zero?

If expected is zero, division is undefined. If expected is very small, a tiny absolute deviation can produce a huge relative error.

Example:
- Expected: `0.000001`
- Actual: `0.0000011`
- Absolute error: `0.0000001`
- Relative error: `10%`.

Depending on the domain, this absolute deviation may be small or large. Relative tolerance alone cannot decide without an absolute threshold.

## 5. Combining Absolute and Relative Tolerance

In many problems, combining both is best. A common rule is:

\[
|a-b| \leq \max\left(\epsilon_{abs},\ \epsilon_{rel}\cdot\max(|a|,|b|)\right)
\]

Where:
- \(a\): actual value;
- \(b\): expected value;
- \(\epsilon_{abs}\): absolute tolerance;
- \(\epsilon_{rel}\): relative tolerance.

This approach is symmetric in both values and provides an absolute floor near zero. Some libraries use variants or different conventions; read your assertion library's exact semantics before using it.

### 5.1. Example Threshold Calculation

Suppose:
- \(a = 100.0005\)
- \(b = 100\)
- \(\epsilon_{abs}=0.000001\)
- \(\epsilon_{rel}=0.00001\)

Combined threshold:

\[
\max(0.000001,\ 0.00001 \times 100.0005)
\approx 0.001000005
\]

The actual error is `0.0005`, so the assertion passes.

When expected is near zero, the absolute tolerance term sets the minimum threshold. That is why both parameters must be chosen from requirements and data ranges.

### 5.2. Assertion Pseudocode

~~~ts
function assertClose(
  actual: number,
  expected: number,
  absTol: number,
  relTol: number
): void {
  if (Number.isNaN(actual) || Number.isNaN(expected)) {
    throw new Error("NaN is not an acceptable numeric result");
  }

  if (actual === expected) {
    return; // Includes matching signed infinities if allowed by contract
  }

  if (!Number.isFinite(actual) || !Number.isFinite(expected)) {
    throw new Error("Unexpected infinite numeric value");
  }

  if (!Number.isFinite(absTol) || absTol < 0 ||
      !Number.isFinite(relTol) || relTol < 0) {
    throw new Error("Tolerances must be finite and non-negative");
  }

  const difference = Math.abs(actual - expected);
  const scale = Math.max(Math.abs(actual), Math.abs(expected));
  const relativeDifference = scale === 0
    ? 0
    : Math.abs(actual / scale - expected / scale);

  if (difference > absTol && relativeDifference > relTol) {
    throw new Error(
      "Numeric mismatch: actual=" + actual +
      ", expected=" + expected +
      ", difference=" + difference +
      ", absTol=" + absTol +
      ", relativeDifference=" + relativeDifference +
      ", relTol=" + relTol
    );
  }
}
~~~

This is pseudocode in TypeScript syntax. The relative comparison is scaled to reduce overflow risk when subtracting two very large finite numbers or multiplying `scale` by `relTol`. If the domain distinguishes `+0` and `-0`, standard equality is insufficient; write a dedicated assertion for the sign of zero.

### 5.3. Do Not Use One Global Tolerance for All Quantities

A blanket tolerance like `0.001` across an entire test suite usually lacks justification:
- Currency may require exactness to minor units;
- Angles may allow error in degrees;
- Coordinates may use meters or degrees;
- Latency uses milliseconds;
- Ratios use percentages;
- Numerical models may use relative error.

Name thresholds by domain and unit, such as `temperatureToleranceCelsius`, `coordinateToleranceMeters`, or `latencyBudgetMs`. This makes assertions easier to read and review.

## 6. Choosing Tolerances from Requirements, Not Observations

Tolerance is part of acceptance criteria. Never run tests repeatedly, observe the largest deviation, and widen the tolerance just to make the suite pass.

A selection workflow:

1. **Read requirements/contracts:** is error or precision specified?
2. **Identify the domain:** what units, scale, and valid range do values have?
3. **Identify error sources:** representation, algorithm, measuring device, conversion, transmission, or rounding?
4. **Determine allowable error:** from specifications, standards, or approved technical limits.
5. **Choose absolute, relative, or combined:** matching the value scale.
6. **Check across levels:** near zero, normal values, large values, boundaries, and extremes.
7. **Independent review:** have an accountable owner confirm the tolerance.
8. **Document units and rationale:** so thresholds are not altered arbitrarily.

### 6.1. Tolerance Must Be Smaller Than the Distance to Meaningful Defects

If a business bug shifts a result by 1 unit while the tolerance permits 2 units, the test cannot catch that defect. Determine the smallest deviation the system must detect based on requirements and risk.

### 6.2. Input and Output Precision

If inputs are accurate only to `0.1` while the output contract requires `0.001`, understand whether the system interpolates or performs additional calculations. You cannot choose a tolerance solely from the number of displayed digits.

For example, a temperature sensor reports in `0.1 °C` increments. The API may return `23.4` or `23.400`; formatting differences do not necessarily mean value differences. However, if the API averages many samples, output precision may be specified separately.

### 6.3. Accumulated Error and Calculation Chains

If each step introduces small errors, many steps can create substantial drift. Check:
- Large element counts;
- Repeated addition;
- Multiplication/division;
- Catastrophic cancellation between large, nearly equal numbers;
- Iterative algorithms;
- Extreme data values.

Final-result tolerance must come from requirements and error analysis of the whole chain, not just a single isolated operation.

## 7. Arithmetic Error and Rounding Rules Are Two Different Problems

**Tolerance** decides whether two values are close enough. **Rounding** decides how a value is converted to a specific number of digits or units.

Price example:
- Value before rounding: `10.005`;
- Rounding rule: half-up, half-even, or another policy;
- Stored value: depends on the rule and currency.

Do not use tolerance as a substitute for rounding rules. If policy requires `10.01`, a result of `10.00` is unacceptable even if a `0.01` deviation happens to fall within a tolerance.

### 7.1. Currency Should Use Appropriate Representations

For money:
- Prefer integer minor units (e.g., cents/smallest unit) or decimals with explicit precision;
- Avoid binary floating point for business-critical calculations when appropriate alternatives exist;
- Specify currency and decimal places;
- Specify order of applying discounts, taxes, and fees;
- Specify rounding mode and when rounding occurs;
- Specify remainder allocation rules.

For example, store `12,345 VND` as the integer `12345` when currency and domain use whole VND units. For currencies with smaller minor units, store in the specified minor unit.

### 7.2. Decimals Still Require Checking Scale and Rounding

Decimals avoid many binary representation errors yet do not solve everything automatically:
- Scale may be truncated;
- Rounding modes may differ;
- Division may lack finite decimal results;
- Database columns have finite precision/scale;
- Conversions between decimal and float can lose precision.

Tests should check both value and scale/format when required by the contract.

### 7.3. Do Not Round Actual Results Before Comparing If It Hides Bugs

Anti-pattern:

~~~ts
expect(round(actual, 2)).toBe(round(expected, 2));
~~~

If the contract requires 4 decimal places of precision, rounding both down to 2 places hides discrepancies in the remaining two digits. Normalize using a rounding rule only when that rule itself is part of the contract under test.

## 8. Special Numeric Values and Edge Cases

Numeric assertions must define behavior for non-standard values.

### 8.1. NaN

`NaN` represents "not a number." In many languages, `NaN` does not equal itself under standard comparison. A failing calculation can return `NaN`, and assertions must never inadvertently treat it as valid.

Determine:
- Is `NaN` permitted by the contract?
- If not, the assertion must fail explicitly.
- If yes, check using dedicated predicates and verify its cause/source.

### 8.2. Infinity

Positive infinity and negative infinity can arise from division by zero or overflow. If the business domain prohibits them, tests must reject them. If an algorithm uses infinity as a sentinel, the contract must state so clearly.

Never let tolerance comparisons handle infinity implicitly. Check finiteness first, or handle special values under explicit policy.

### 8.3. Positive Zero and Negative Zero

Some floating-point types distinguish `+0` and `-0` at the representation level even though standard numeric equality treats them as equal. If sign matters to an algorithm, write a dedicated assertion. In most business domains they are equivalent, yet you must know this behavior exists.

### 8.4. Overflow, Underflow, and Extreme Values

Test:
- Very large numbers;
- Very small numbers;
- Out-of-range values;
- Multiplication/division results;
- Sums of many elements;
- Type conversions;
- Null values or parse failures.

Do not test only typical mid-range values. Arithmetic defects frequently surface at extremes or when magnitudes differ by many orders.

## 9. Time Models: Instant, Local Time, and Duration

Time comparisons start by identifying which kind of time is being compared.

### 9.1. Instant

An **instant** is a specific point on the global timeline, typically represented as a UTC timestamp or epoch value. Two representations with different timezone offsets can refer to the exact same instant.

Examples:
- `2026-12-14T10:00:00Z`
- `2026-12-14T17:00:00+07:00`

These two strings represent the same instant. If the goal is comparing points in time, parse/normalize to instants rather than comparing raw strings.

### 9.2. Local Date/Time

**Local date/time** is a calendar date or wall-clock time that may not map to a unique instant without a timezone.

For example, "09:00 on Dec 15" requires knowing the timezone and regional rules. Never assume it is UTC.

Common types:
- `Date-only`: calendar date without time.
- `LocalDateTime`: local date and time without offset.
- `OffsetDateTime`: date and time with an offset.
- `ZonedDateTime`: date and time bound to a timezone and calendar rules.
- `Instant`: global point in time.
- `Duration`: elapsed span of time.

### 9.3. Duration

Duration measures the distance or span between two points in time. When measuring execution time inside a process, use a monotonic clock if supported by the platform, because wall clocks can be adjusted by time synchronization or operators.

- Wall clocks provide calendar time, suited for recording timestamps and coordinating across systems.
- Monotonic clocks are solely for measuring elapsed intervals, not for calendar timestamps shown to users.

## 10. Timezones, UTC, and Daylight Saving Time

### 10.1. Normalize Instants While Preserving Local Semantics

Storing or transmitting instants in UTC helps keep comparisons consistent. However, business rules such as opening hours, holidays, appointments, or payment deadlines may depend on a local timezone.

Distinguish:
- Instant when an event occurred;
- Regional calendar date;
- Local wall time;
- User's timezone;
- Business location's timezone.

For example, an appointment at 09:00 at a clinic must be interpreted in the clinic's timezone if policy states so, independent of the tester's machine timezone.

### 10.2. Daylight Saving Time

In regions observing daylight saving time (DST), local clocks can:
- Skip forward past a range of hours when transitioning to summer time;
- Repeat a range of hours when transitioning back to standard time.

A local time may not exist or may occur twice on DST transition days. If the product supports such regions, tests must establish:
- How non-existent times are handled;
- How ambiguous repeated times are disambiguated;
- Timezone database version;
- How offsets are displayed and stored;
- Reminder or expiration rules.

Do not assume DST applies to every timezone; many regions do not observe DST.

### 10.3. Do Not Rely on the Test Runner's Default Timezone

CI environments may use UTC while developer machines use another timezone. Tests must:
- Specify timezones explicitly in test data;
- Pin locales when formatting depends on locale;
- Avoid parsing offset-less date/time strings when the contract requires an instant;
- Check results after conversions across date boundaries.

## 11. Timestamp Comparison Conditions

### 11.1. Exact Equality

Use exact equality when:
- Both values are expected to represent the exact same instant;
- Both use the same precision;
- The contract requires the exact timestamp;
- No conversion step strips precision.

If the database stores microseconds while the API returns milliseconds, exact comparison may fail even though the system satisfies its contract. Clarify what precision the contract returns.

### 11.2. Comparison Within Time Tolerance

If the contract permits time deviation, check:

\[
|t_{actual}-t_{expected}| \leq \epsilon_t
\]

Where \(\epsilon_t\) has explicit units, e.g., milliseconds.

For example, a system records event timestamps with up to 500 ms error due to clock synchronization bounds. Tests can compare against a reference timestamp within a 500 ms tolerance if requirements allow.

Never pick a 1-second tolerance just because tests seem more stable. Base it on:
- Clock accuracy;
- Storage precision;
- Transmission latency;
- Contract precision;
- Synchronization limits;
- Business impact of skew.

### 11.3. Checking Time Intervals and Boundaries

Many time rules are expressed as intervals—for instance, a session valid from `start` to `end`.

Determine whether the interval is:
- Closed: \([start,end]\);
- Open: \((start,end)\);
- Half-open: \([start,end)\) or \((start,end]\).

The half-open convention \([start,end)\) is often useful for adjacent bookings so a boundary timestamp is not counted twice. Use it only when the contract specifies it.

For example, one booking runs 09:00 to 10:00 and the next starts at 10:00:
- If the interval is \([09:00,10:00)\), the first booking does not occupy the instant 10:00;
- The second booking can begin right at 10:00 without overlapping.

If the system uses a different rule, tests must follow that rule.

### 11.4. Expiration Times

Suppose a token is valid until `expiry`. Clarify:
- Right at `expiry`, is the token still valid or already expired?
- Is the check `now < expiry` or `now <= expiry`?
- How much clock skew can occur?
- Is there a grace period?
- Which timezone and precision are used?

Boundary tests should cover:
- Immediately before `expiry`;
- Right at `expiry`;
- Immediately after `expiry`.

Use fake clocks to control these points instead of waiting for real wall clocks to reach expiration.

## 12. Clock Skew and Distributed Systems

In multi-node systems, machine clocks can drift apart. A timestamp created on service A and checked on service B can differ even for the same event.

### 12.1. Sources of Clock Skew

- Unsynchronized machine clocks;
- NTP or time-service disruptions;
- VM/container pauses and resumes;
- Manual or automated clock adjustments;
- Network delays;
- Untrusted client-supplied timestamps;
- Differing timezones or parsing.

### 12.2. Choose Assertions Per Contract

If the system requires timestamps across nodes to stay within a skew threshold, tests should:
- Introduce or simulate clock skew;
- Identify timestamp sources;
- Measure drift against a reference clock;
- Verify behavior when drift is within limits;
- Verify behavior when drift exceeds limits.

If the goal is event ordering, wall-clock timestamps are not always a reliable ordering source. Sequence numbers, logical clocks, versions, or partition ordering may be required.

### 12.3. Do Not Use Timestamps as a Substitute for Uniqueness

Two events can share the same timestamp due to coarse precision. Never assume timestamps are unique unless guaranteed by contract. Use event IDs, sequences, or idempotency keys for identification.

## 13. Testing Wait Times and Asynchronous Processing

A common anti-pattern is sleeping for a fixed time and assuming work is done:

~~~ts
await sleep(1000);
expect(await repository.findById(id)).toBeDefined();
~~~

Tests may fail in slow environments or waste time in fast environments.

### 13.1. Poll on Conditions with a Deadline

A better approach is waiting on the expected condition with an explicit deadline:

~~~ts
async function waitUntil(
  predicate: () => Promise<boolean>,
  timeoutMs: number,
  intervalMs: number
): Promise<void> {
  const deadline = monotonicNow() + timeoutMs;

  while (monotonicNow() < deadline) {
    if (await predicate()) return;
    await sleep(intervalMs);
  }

  throw new Error("Condition was not met before deadline");
}
~~~

This is pseudocode; `monotonicNow` must use the test environment's monotonic clock. In practice, also add:
- Polling attempt logs;
- Final observed state;
- Configured timeout;
- Dependency errors;
- Appropriate interval/backoff;
- Cancellation so polling stops after the test finishes.

### 13.2. Timeout Is Not Expected Completion Time

If the SLA states a job completes in 30 seconds under specified load, tests can set deadlines aligned with that criterion. If a test is merely an integration test running in a slower environment, configure timeout for test conditions and do not use it to assert production SLAs.

Reports must distinguish:
- Functional timeouts to keep tests from hanging;
- Service-level objectives;
- Business deadlines;
- Retry/backoff policies.

### 13.3. Eventual Consistency

For asynchronously updated data, states may not appear immediately. Tests must define:
- Final state;
- Maximum acceptable time;
- Polling condition;
- How to verify no duplicate side effects occurred;
- Behavior when the deadline expires.

Do not assert that a record must appear within the exact same millisecond as publishing if the architecture is eventually consistent.

## 14. Designing Diagnosable Test Cases and Assertions

A good assertion does more than pass/fail; it helps readers understand discrepancies.

### 14.1. State Quantities and Units Explicitly

Avoid:
- "Close-to" assertions without stating tolerance;
- Checks that time is below a limit without explaining units.

State:
- `actual latency: 420 ms`;
- `maximum allowed latency: 500 ms`;
- `timestamp difference: 120 ms`;
- `absolute tolerance: 0.001 °C`;
- `relative tolerance: 0.01%`.

### 14.2. Example Numeric Test with Tolerance

~~~ts
const actual = calculateDistance(pointA, pointB);

assertClose(
  actual,
  expectedMeters,
  0.001,  // absolute tolerance: meters
  0.00001 // relative tolerance
);
~~~

Expected values must come from an independent oracle. Tolerances must have a rationale tied to distance-accuracy requirements.

### 14.3. Example Timestamp Comparison

~~~ts
const actual = parseInstant(apiResponse.createdAt);
const expected = parseInstant("2030-06-30T10:00:00Z");

const differenceMs = Math.abs(actual.epochMs - expected.epochMs);

expect(differenceMs).toBeLessThanOrEqual(500);
~~~

Use 500 ms only if the contract genuinely allows that deviation. If the API promises to return the exact stored timestamp down to the millisecond, compare at that precision.

### 14.4. Interval Assertions

~~~ts
expect(actualInstant).toBeGreaterThanOrEqual(windowStart);
expect(actualInstant).toBeLessThan(windowEnd);
~~~

This snippet expresses the interval \([windowStart, windowEnd)\). Check both bounds to avoid bugs where only `start` or only `end` is verified.

## 15. Common Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Comparing floats with exact equality | Flaky or failing due to representation | Use justified tolerances |
| Using overly large tolerances | Masks business defects | Choose from requirements and risk |
| Using only relative tolerance near zero | Meaningless or overly strict threshold | Combine with absolute tolerance |
| One epsilon for all quantities | Ignores units and scale | Domain-specific tolerances |
| Arbitrarily rounding both actual and expected | Masks errors in dropped precision | Follow exact rounding contract |
| Using float for money | Accumulated error and hard-to-control rounding | Integer minor units or decimal |
| Failing to check `NaN`/infinity | Abnormal results slip through | Handle special values explicitly |
| Comparing timestamps as raw strings | Different formats/offsets for same instant | Parse and compare as proper time types |
| Dropping timezones | Date or hour shifts | Specify zone/offset explicitly |
| Using wall clock to measure duration | Clock adjustments skew elapsed time | Use monotonic clock |
| Fixed sleeps | Flaky and slow | Poll on conditions with deadlines |
| Skipping expiry boundaries | Inclusive/exclusive bugs | Test before, at, and after threshold |
| Using tolerance to mask clock skew | Hides severe sync issues | Define clock budgets and test skew |
| Omitting units | Hard-to-review assertions | Include units in variable names and messages |

## 16. Running Example: Testing Pricing and Coupon Expiration

### 16.1. Requirements

An order:
- Has a subtotal in whole VND;
- Has a 10% discount coupon;
- Discount is rounded down to whole VND;
- Coupon is valid until `2030-06-30T17:00:00Z`;
- Requests are accepted when current time is strictly less than expiry;
- At or after expiry, the coupon is expired.

### 16.2. Testing Numeric Values

Because subtotal and discount are represented in whole VND after rounding rules, expectations should be compared exactly:
- `subtotal = 500,000`;
- `discount = 50,000`;
- `total = 450,000`.

Do not use float tolerance for normalized monetary results. If an intermediate step uses decimals, check rounding mode and precision at the appropriate boundary.

### 16.3. Testing Expiration

Use a fake clock:
- `2030-06-30T16:59:59.999Z`: coupon still valid;
- `2030-06-30T17:00:00.000Z`: coupon expired;
- `2030-06-30T17:00:00.001Z`: coupon expired.

Expectations rely on the rule `now < expiry`. Do not depend on the test runner's timezone.

### 16.4. Testing Stored Timestamps

If the database stores timestamps to microseconds while the API returns milliseconds:
- Check whether the API contract requires truncation or rounding;
- Compare instants after normalizing to contracted precision;
- Do not ignore timezone offsets;
- Do not use a tolerance wider than guaranteed precision.

## 17. Practice Exercise: Assertions for Measurements and Appointments

### Context A – Measurements

A distance calculation service returns results in meters. Requirements:
- Absolute error must not exceed 0.02 m for distances under 10 m;
- Relative error must not exceed 0.1% for distances of 10 m or more;
- Results must be finite and non-negative.

Tasks:
1. Choose assertions for each range.
2. Explain why a single tolerance is not used.
3. Handle expected values near zero.
4. Identify tests for negative values, `NaN`, infinity, and extreme values.
5. Write assertion messages containing actual, expected, unit, and allowed error.

Hints:
- Below 10 m, use absolute tolerance `0.02 m` per requirement.
- From 10 m upward, use relative tolerance `0.1%` if specified that way by requirements.
- Check finiteness and non-negativity separately.
- Do not let tolerance accept small negative values if the required domain is non-negative.
- Test both `9.999 m` and `10 m` to verify mode-selection boundaries.

### Context B – Appointments

An API accepts start and end timestamps:
- Times must be in the future;
- Schedule interval is half-open \([start,end)\);
- Appointment length is 15 to 120 minutes;
- Stored as UTC instants;
- Displayed in the location's timezone.

Tasks:
1. Identify time types for input and storage.
2. Design tests before/at/after the current time.
3. Verify the interval includes `start` and excludes `end`.
4. Test durations of 14, 15, 120, and 121 minutes.
5. Test different timezones representing the same instant.
6. Use a fake clock to avoid execution-time dependencies.
7. Propose additional DST tests if locations observe DST.

Hints:
- Compare instants after parsing offsets.
- Check `start` is accepted per future rule; `end` must exceed `start`.
- With \([start,end)\), an event right at `end` does not belong to the slot.
- Durations of 15 and 120 minutes are accepted; 14 and 121 are rejected.
- Two strings with different offsets representing the same instant must be recognized as the same point in time.
- Do not infer local time from the runner's default timezone.

### Self-Check Questions

1. Why might `0.1 + 0.2` not equal `0.3` in floating-point comparisons?
2. How do absolute tolerance and relative tolerance differ?
3. When should the two tolerance types be combined?
4. Why must tolerances derive from requirements?
5. How does tolerance differ from rounding?
6. Why does money usually require integer minor units or decimals?
7. How should `NaN` and infinity be handled?
8. How does an instant differ from local date/time?
9. Why can the same instant have two different timestamp strings?
10. When should a monotonic clock be used?
11. Why do fixed sleeps cause flaky tests?
12. What does the interval \([start,end)\) mean?
13. When do timestamp comparisons require tolerance?
14. Why must you test before, at, and after expiry?
15. Why must wide tolerances never be used to mask clock skew?

**Answer Key:** (1) Decimal fractions may lack exact binary representations. (2) Absolute measures fixed-unit deviation; relative measures deviation proportional to magnitude. (3) When both a near-zero floor and multi-scale support are needed. (4) To avoid arbitrary thresholds or masking defects. (5) Rounding produces a value per rules; tolerance evaluates closeness. (6) To preserve monetary arithmetic in business units and precision. (7) Check explicitly per contract instead of letting them slip past generic comparisons. (8) An instant is a global point in time; local time is calendar time needing a timezone to resolve to an instant. (9) Different offsets/formats resolving to the same instant. (10) Measuring duration inside a single process. (11) Completion times vary with environment and load. (12) Includes `start`, excludes `end`. (13) When the contract allows drift from clock/precision limits. (14) To catch inclusive/exclusive and state-transition bugs. (15) Because it can mask synchronization defects affecting ordering or correctness.

## 18. Assertion Checklist for Numbers and Time

**Numeric Values**
- [ ] Are data type, unit, and precision clear?
- [ ] Is approximate comparison genuinely necessary?
- [ ] Are absolute, relative, or combined tolerances chosen with justification?
- [ ] Is tolerance small enough to catch significant defects?
- [ ] Is the expected oracle independent and verified?
- [ ] Are rounding mode and rounding timing defined?
- [ ] Does money use a representation suited to the currency?
- [ ] Are `NaN`, infinity, signed zero, and extremes handled?
- [ ] Is accumulated error considered?
- [ ] Do assertion messages include actual, expected, difference, allowed error, and units?

**Time**
- [ ] Are instants, local date/times, and durations distinguished?
- [ ] Are timezones/offsets explicitly specified?
- [ ] Are storage, API, and test precisions aligned?
- [ ] Are inclusive/exclusive boundaries documented?
- [ ] Are points before, at, and after expiry/windows tested?
- [ ] Are fake clocks used for time-dependent logic?
- [ ] Are monotonic clocks used for measuring duration?
- [ ] Are clock skew and timezone/DST considered within supported scope?
- [ ] Do async tests wait on conditions with deadlines instead of fixed sleeps?
- [ ] Do time tolerances stem from contracts and realistic bounds?

---

**Key Takeaways:** Assertions must reflect data semantics. For floating-point numbers, use absolute tolerance when error is fixed, relative tolerance when error scales with magnitude, and combine both when needed; thresholds must come from requirements, units, and risks. Distinguish tolerance from rounding, use appropriate numeric types for currency, and handle `NaN`/infinity explicitly. For time, distinguish instants, local times, and durations; specify timezones, precision, interval boundaries, and clock sources. Use fake clocks to test logic, monotonic clocks to measure elapsed time, and bounded polling for async work. **Never loosen tolerances just to make tests pass; clarify what deviation is truly permitted and provide diagnosable evidence.**
