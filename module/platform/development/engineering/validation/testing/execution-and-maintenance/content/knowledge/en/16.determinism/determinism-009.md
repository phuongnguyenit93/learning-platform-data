# Intentionally Changing Seeds or Inverting Order to Uncover Hidden Dependencies

A test may consistently pass when run alone yet fail when executed as part of the full suite. Sometimes a test passes only after another specific test, fails only on a second worker, or fails only under a particular random dataset. These symptoms usually indicate that the test relies on shared state, execution order, timing, data, or environmental conditions that it never explicitly declared.

Varying seeds and changing execution order are proactive techniques for exposing such dependencies. Seeds recreate specific sequences of random choices; reversing or shuffling order exposes assumptions about which earlier test prepared state. When sufficient run details are preserved, teams can reproduce failures, pinpoint polluting tests, and fix root causes for a more stable suite.

## 1. What Are Hidden Dependencies in a Test Suite?

An independent test prepares its own required data and state, performs the action, asserts outcomes, and cleans up resources it created. A hidden dependency arises when a test's outcome depends on conditions established by another test, another process, or the external environment without declaring them.

| Hidden Dependency | Common Symptom | Possible Root Cause |
|---|---|---|
| Test order | Test B passes only after Test A | A creates an account, config, cache, or record implicitly used by B |
| Shared data | Rerunning the suite gives varying outcomes | Tests mutate the same record, database table, or fixture file |
| Process state | Passes alone, fails when running the full file | Unrestored globals, singletons, module caches, mocks, or event listeners |
| Time | Fails near midnight, month-start, or when slow | Depends on real wall clock, timezone, current date, or uncontrolled timers |
| Randomness | Fails only on certain runs | Random data hits boundary values, collisions, or untested action sequences |
| Concurrency | Passes sequentially, fails with multiple workers | Resource contention, colliding data names, file overwrites, or concurrent updates |
| Environment | Fails only on one host or pipeline | Differing runtime versions, locales, env vars, configs, or dependent services |

Not every order-dependent failure means the failing test's assertions are wrong. A prior test may have left behind state that altered the failing test's starting conditions. Alternatively, a test using valid data may assume no stale data exists, or a background job from an earlier test may still be running when the next test starts.

## 2. Distinguishing Data Seeds from Order Seeds

A seed initializes a pseudo-random number generator (PRNG). Given the same algorithm, seed, and call sequence, a PRNG produces an identical sequence of values. This allows recreating synthetic data, branch choices, or shuffled orders.

In testing, distinguish two purposes:

- **Data seed:** controls generated data—such as item counts, boundary values, names, dates, or attribute combinations.
- **Order seed:** controls the execution sequence of tests or operations fed into a run.

Although related, these two should not share a single PRNG stream. If one test draws an extra random number, subsequent tests receive different data even with the same root seed. If a single PRNG both shuffles tests and generates data, adding a test or changing call order alters generated inputs too. Separate order seeds from per-test data seeds.

A seed governs only choices routed through that PRNG. It does not control `Date.now()`, `Math.random()` called elsewhere, OS-generated UUIDs, system clocks, server-side data, network response order, or database state. Therefore, a reproducible run must record both seeds and key environmental conditions.

## 3. Preparing for Controlled Order Changes

Before shuffling, establish a stable baseline. Run the suite under current configuration and record commit, command, runtime version, individual test outcomes, durations, and worker settings. If the suite already fails intermittently, document that so existing flakiness is not misattributed to the new ordering.

Start with a narrow scope and expand gradually:

1. Run the suspect test individually to confirm standalone behavior.
2. Run tests in the same file or group in normal order.
3. Reverse the order within the group to detect tests relying on prior state.
4. Shuffle order using a recorded seed.
5. Rerun with the exact same seed to verify reproducibility.
6. Once results are consistent, scale out to multiple seeds, workers, or shards.

Do not change ordering, data, worker count, browser, and environment simultaneously at the start. Changing multiple dimensions at once obscures which condition triggered the failure. Vary one factor, record results, and combine risky dimensions only afterward.

### Reversing Order

Reversing order is a simple check: if the original list is A, B, C, D, run D, C, B, A next. This effectively catches tests relying on data created by earlier tests. While it does not cover every permutation, results are easy to interpret and help narrow down the interacting pair.

In multi-file suites, clarify whether you are reversing tests inside a single file or reversing the order of test files. These two scopes differ. Some runners only shuffle tests within each file while file order is governed by a separate test sequencer. Check your runner version's capabilities before interpreting results.

### Seeded Shuffling

Random shuffling exercises diverse orderings. A mandatory requirement is logging the seed before executing tests, even if the suite aborts mid-run. The same seed reproduces the same order only when the shuffling algorithm, input test list, and tool version also remain identical.

With Jest using the `jest-circus` runner and a version supporting these flags, you can run:

```bash
npx jest --randomize --seed=41721 --showSeed
```

To rerun a failing file with the exact same seed:

```bash
npx jest path/to/failing.test.ts --randomize --seed=41721 --showSeed
```

In Jest, `--randomize` shuffles tests within each file; it does not imply shuffling across test files. This flag depends on the `jest-circus` runner; verify `npx jest --help` and your project's Jest version before adding the command to CI. Record both Jest and runner versions, as shuffling algorithms or scopes can vary across configurations.

## 4. Generating Independent Seeds per Test

When tests generate random data, derive an isolated seed from the root seed and a stable test identifier. That keeps a test's data consistent even when suite order changes. Identifiers must be stable, such as `user-can-edit-profile`, rather than the test's current index in a list.

The snippet below demonstrates a seeded RNG and shuffle in a minimal JavaScript harness. In production projects, prefer randomization built into your test runner or property-based testing library; if custom-built, keep the algorithm stable and record its version in run metadata.

```ts
type TestCase = {
  id: string;
  run: (context: { random: () => number }) => Promise<void>;
};

function createRandom(seed: number): () => number {
  let state = seed >>> 0;
  if (state === 0) state = 0x9e3779b9;

  return () => {
    state ^= state << 13;
    state ^= state >>> 17;
    state ^= state << 5;
    return (state >>> 0) / 0x1_0000_0000;
  };
}

function deriveSeed(baseSeed: number, testId: string): number {
  let hash = 2166136261;
  const input = `${baseSeed}:${testId}`;
  for (let i = 0; i < input.length; i++) {
    hash ^= input.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

function shuffle<T>(items: T[], seed: number): T[] {
  const result = [...items];
  const random = createRandom(seed);
  for (let i = result.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [result[i], result[j]] = [result[j], result[i]];
  }
  return result;
}

async function runSuite(testCases: TestCase[]): Promise<void> {
  const baseSeed = Number(process.env.TEST_SEED ?? '41721');
  if (!Number.isInteger(baseSeed) || baseSeed < 0 || baseSeed > 0xffffffff) {
    throw new Error('TEST_SEED must be an unsigned 32-bit integer');
  }

  console.log(`ORDER_SEED=${baseSeed}`);
  const ordered = shuffle(testCases, baseSeed);

  for (const testCase of ordered) {
    const testSeed = deriveSeed(baseSeed, testCase.id);
    console.log(`TEST_ID=${testCase.id} TEST_SEED=${testSeed}`);
    await testCase.run({ random: createRandom(testSeed) });
  }
}
```

This snippet illustrates the principle rather than a full test runner. It executes sequentially to make ordering clear. Under parallel execution, runners must pass seeds keyed by test ID and record the assigned worker or shard. Never share a mutable PRNG object across workers, as scheduling alters consumption order.

Deriving seeds from test IDs insulates a test's data from adding or removing other tests. However, it does not automatically isolate databases, filesystems, caches, or external services. Each test remains responsible for preparing and cleaning up the state it owns.

## 5. Sources of Randomness and Timing to Control

When a failure appears only under a specific seed, identify which source of variation that seed controls. Common sources include:

- Randomly generated data: item counts, boundary values, strings, dates, statuses, and cross-record relationships.
- Ordering: tests, workflow steps, events, messages, or queued jobs.
- Time: current date, timezone, DST, timeouts, timers, and background job schedules.
- Identifiers: UUIDs, file names, account names, sequence numbers, or shared keys.
- Execution scheduling: workers, shards, concurrency, promise resolution order, and network responses.
- Environment: locale, timezone, encoding, environment variables, runtime versions, and service config.

For time, use fake or controllable clocks in tests. For random data, pass a PRNG into data factories instead of scattering `Math.random()` calls across business and test code. For IDs, build unique namespaces keyed by run ID and test ID. For async tasks, await explicit conditions or events instead of arbitrary fixed sleeps.

Do not pin everything blindly. If the product handles real-time behavior, randomness, or concurrency, tests still must exercise those behaviors. What needs control is how test conditions are constructed and recorded on failure so teams can repeat any specific scenario.

## 6. Finding the Polluting Test When Order Failures Occur

Suppose `save-profile` fails after shuffling yet passes standalone. Investigate step by step:

1. Rerun the exact commit, seed, command, runner version, and worker config that failed.
2. Run `save-profile` alone with the same data and data seed. If it still fails, focus on the test itself or the environment.
3. Run the test group in original order, then reverse order. Record the test running right before the failure.
4. Bisect prefixes or subsets of the test list to isolate likely polluters.
5. Run the suspect pair together: state-preparing test then failing test. Then run each against clean fixtures.
6. Inspect shared data, globals, mocks, fake timers, listeners, caches, temp files, and background jobs.
7. After fixing, rerun the failing seed, standalone mode, normal order, and several additional seeds.

Example: `create-admin` creates a user with a fixed email and never deletes it afterward. `edit-user` looks up the user by that email assuming only one exists. When `edit-user` runs first, it finds nothing; when it runs after, it may edit stale data. The fix is having `edit-user` create its own fixture with an isolated ID and clean it up during teardown rather than relying on `create-admin`.

If the failure vanishes when run alone, never dismiss it as "not reproducible". That is direct evidence of a dependency on ordering, shared state, or scheduling. Preserve the failing order and narrow down the subset before fixing.

## 7. Fixing Hidden Dependencies at the Root

Common root-cause fixes include:

- **Dedicated fixtures:** each test creates its own records and identifiers without relying on records from other tests.
- **Reliable cleanup:** use `try/finally`, teardown hooks, or transaction rollbacks so cleanup runs even when assertions fail.
- **Restoring global state:** reset mocks, timers, environment variables, listeners, module state, and configs after each test.
- **Resource isolation:** assign dedicated schemas, namespaces, temporary folders, or accounts per test or run.
- **Controlled clocks:** use fake clocks for time logic and verify timezones explicitly when needed.
- **Condition-based waits:** await requests, events, or completion states; avoid arbitrary sleeps.
- **Isolated PRNG streams:** seed per test ID so other tests cannot consume random values needed by the current test.
- **Controlled background tasks:** await job completion, purge test queues, or namespace queues by run ID.

Do not "fix" the failure by locking tests into a fixed execution order unless that sequence is a real business constraint. Ordering tests to hide a dependency ensures failures will return whenever the runner updates, new tests are added, or parallelism is enabled. When sequence is genuinely part of an integration scenario, model it within a single workflow test with explicit state management.

## 8. Integrating Seed and Order Testing into CI/CD

A practical strategy balances feedback speed with bug detection:

| Stage | Recommended Run | Goal |
|---|---|---|
| Pull request | One stable seed, smoke or P0 suite | Fast regression detection and easy comparison |
| Post-merge | Curated set of seeds, including recent failure-inducing seeds | Broader coverage within bounded time |
| Nightly | Rotating multiple seeds, plus reversed and shuffled orders | Uncover dependencies rarely seen in standard runs |
| Pre-release | Known failure seeds, relevant regression suites, production-like config | Confirm fixes hold under realistic conditions |

Seed count and run cadence should reflect pipeline budgets, risk, and defect history. You do not need hundreds of seeds on every pull request. What matters is an expanded recurring schedule, traceable seeds, and a workflow promoting failure-inducing seeds into regression coverage.

When a test fails, the pipeline should:

1. Log the order seed, data seed, commit, command, and tool versions right at startup.
2. Save the list of tests in actual execution order, including tests not yet reached.
3. Retain logs, traces, screenshots, reports, and inputs needed for reproduction.
4. Retry using the exact original seed and config to confirm—never swap seeds before reproducing.
5. If a retry passes, mark the first run flaky or unstable and open an investigation; never erase the initial failure trace.
6. Once a failure-inducing seed is identified, add it to a curated regression list with a documented reason.

Under distributed execution, record the shard, worker ID, worker count, and sharding strategy. The same seed across a different test list or shard split yields a different execution schedule. Reproducing contention bugs may require matching both concurrency and worker count from the failing run.

## 9. Capturing Enough Information for Reproduction

A seed alone is rarely enough to reproduce a failure. Reports should capture:

| Field | Example or Content |
|---|---|
| Build ID / commit | SHA or artifact version |
| Run command | Full command and test filters |
| Runner and version | Jest, Vitest, Playwright, or active tool |
| Order seed | Seed value and shuffle algorithm if custom |
| Data seed | Root seed and derived seed for the failing test |
| Actual order | Ordered list of tests or files executed |
| Execution schedule | Worker, shard, concurrency, retries, and timeouts |
| Runtime | Node.js or runtime version, OS, container image |
| Environment | Relevant config vars, locale, timezone, feature flags |
| Data | Fixtures, ID namespaces, initial state, or generation steps |
| Outcome | First failing test, error, frequency, and retry results |
| Evidence | Logs, reports, traces, screenshots, and correlation IDs |

Report template suitable for tickets:

```text
Title:
Build ID / commit:
Run command and filters:
Runner / version:
Runtime / OS / container image:
ORDER_SEED:
DATA_SEED:
Randomization algorithm / version:
Actual test order:
Worker / shard / concurrency:
Locale / timezone / feature flags:
Initial data / fixture / namespace:

First failing test:
Immediately preceding test:
Outcome when run standalone:
Outcome under reversed order:
Outcome when rerun with same seed:
Outcome with another seed:
Logs / reports / traces:
Reproduction steps:
Confirmed root cause or hypothesis:
```

Never write tokens, passwords, auth cookies, or personal data into CI artifacts. If data snapshots are required, use synthetic or sanitized data with appropriate access controls. Seeds themselves are generally not secrets, yet data derived from seeds may leak sensitive details if tests draw from real data.

## 10. Mistakes to Avoid

- Changing the seed after a failure without saving the initial failing seed.
- Retrying with a new seed and treating a green run as proof the bug is gone.
- Sharing a single mutable PRNG across the whole suite, coupling data to consumption order.
- Using test list index to derive seeds; adding a test shifts seeds for subsequent tests.
- Shuffling tests without saving the actual execution order list.
- Changing seed, workers, browser, and data simultaneously, obscuring root causes.
- Using long `sleep` calls to dodge race conditions instead of real synchronization.
- Ignoring or indefinitely quarantining flaky tests without an owner or deadline.
- Hardcoding a fixed test order to mask state leaks between tests.

Randomization is a discovery mechanism. It does not replace independent test design, isolated data, and reliable cleanup.

## 11. Operational Checklist

- [ ] Baseline and standard run command exist before enabling randomization.
- [ ] Order seed and data seed are separated and logged at startup.
- [ ] Every test has a stable identifier and isolated data.
- [ ] Runs can be replayed with the exact seed, runner version, and configuration.
- [ ] Reversed and shuffled orders have been exercised across appropriate scopes.
- [ ] On failure, the actual test order list and immediately preceding test are saved.
- [ ] Standalone runs and subset bisection were performed to isolate polluters.
- [ ] Data, timers, mocks, listeners, and shared resources are properly cleaned up.
- [ ] Retries preserve the original seed to confirm; retry passes never erase initial failures.
- [ ] Failure-inducing seeds are added to regression coverage with clear rationale.
- [ ] Pipelines record worker, shard, concurrency, and required evidence.

When teams systematically vary seeds and execution order in a controlled cadence, hidden dependencies surface early in development. Preserving seeds, actual execution order, and environment configurations turns debugging from guesswork into deterministic reproduction. Once fixed at the source, tests run reliably standalone, in varying orders, and across parallel workers.
