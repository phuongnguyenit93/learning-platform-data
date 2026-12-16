# Resource Allocation for Unit Tests, Integration Tests, and UI Tests

A test pipeline can run slowly even when individual tests are fast. The cause often lies in how resources are allocated: too many workers launching browsers at once, multiple integration tests contending over a single database, or unit tests queued behind heavy tasks. If every test type shares the same worker configuration and runner type, the team easily runs into CPU starvation, RAM exhaustion, overloaded dependent services, and unpredictable feedback times.

Effective resource allocation starts from the cost and risk profile of each test type. Unit tests are typically lightweight and can run broadly in parallel; integration tests require resources for databases, queues, or services; UI tests require browsers, memory, and display environments, so worker counts are usually lower. The goal is to shorten feedback time while keeping results stable, reproducible, and traceable.

## 1. Understanding the Resource Needs of Each Test Type

The three test types consume resources differently. Do not base worker counts solely on test counts; account for runtime, resource consumption, and contention levels.

| Test Type | Primary Resources | Characteristics | Typically Suitable Allocation |
|---|---|---|---|
| Unit tests | CPU, test process RAM | Many small tests, minimal network and external service dependencies | Many workers, split by file or independent tests |
| Integration tests | CPU, RAM, database, connection pool, queue, cache, network | Environment setup is costly; multiple tests may share services | Moderate workers, capped by service capacity and data isolation level |
| UI tests | CPU, RAM for browsers, GPU/display if applicable, network, test backend | Each browser context or process carries significant overhead | Fewer workers, sharded by runtime and browser/project |

Unit tests can usually run with high concurrency because each test verifies a unit of code using mocks or lightweight fixtures. Even so, tests can consume significant RAM if they load large modules, build large data structures, or run compilers/transpilers inside each worker.

Integration tests must initialize or access real components. A group of tests may share PostgreSQL, Redis, a message broker, containers, or a sandbox API. If the worker count exceeds connection limits or service throughput, runtimes climb and timeouts occur even when the application has no regressions.

UI tests typically launch browsers, load pages, create contexts, capture screenshots, and record traces. One UI worker can consume far more memory than multiple unit test workers. Running many browsers simultaneously can exhaust CI machine RAM, increase garbage collection time, or cause tests to contend over CPU and the backend.

## 2. Measuring Actual Capacity Before Choosing Worker Counts

Do not treat the host machine's CPU or RAM count as the sole limit. Runners may execute inside containers with lower CPU quotas and memory limits than the physical host. Before configuring concurrency, determine:

- Effective CPU cores processes inside the container are allowed to use.
- RAM limits and remaining RAM after reserving memory for the OS, runner, logging, and background services.
- Allowed concurrent database connections, queue consumers, browser processes, and requests.
- Capacity of dependent services: CPU, RAM, connection pools, throughput, quotas, and rate limits.
- Other jobs running concurrently on the same runner or shared test environment.
- Setup, teardown, container startup, and data creation time per worker.

Measure both under normal load and when multiple jobs run concurrently. An isolated runner may run fast with eight workers yet slow down markedly when four jobs share the same database. Measurements under realistic load are more valuable than configurations tuned on a developer machine.

### Estimating Worker Limits

An initial limit can be estimated using CPU and RAM:

\[
W_{max} = \min\left(\left\lfloor\frac{C_{usable}}{C_{worker}}\right\rfloor,
\left\lfloor\frac{M_{usable}}{M_{worker}}\right\rfloor,
W_{dependency}\right)
\]

Where:

- `C_usable` is the effective CPU count allocated to the job after subtracting reserve headroom.
- `C_worker` is the target average CPU per worker.
- `M_usable` is the remaining RAM available for workers.
- `M_worker` is the estimated RAM per worker under representative load.
- `W_dependency` is the limit imposed by databases, services, quotas, or shared resources.

This is a starting estimate, not a formula guaranteeing throughput. Workers vary in resource consumption over time; validate with load experiments and monitor actual utilization. To avoid swapping or OOM kills, always reserve headroom for peak memory and auxiliary tasks.

Illustrative example: a runner has 8 effective vCPUs and 16 GB RAM. After reserving 2 GB for the OS, agent, and reporting, about 14 GB remains for tests. If a browser worker can consume around 1.5 GB at peak, the theoretical RAM limit is 9 workers; however, CPU and the backend may only sustain 2–4 workers. Therefore, starting UI tests with 2 workers, measuring load, and scaling up gradually is safer than enabling 9 workers based solely on RAM division.

## 3. Dedicated Allocation for Unit Tests

Unit tests are usually the test layer with the highest test count and shortest feedback time. Take advantage of concurrency to run independent tests, while monitoring CPU, memory, and worker startup time.

Useful principles:

- Run unit tests on smaller runners or dedicated jobs so they do not wait on browsers and service containers to start.
- Start with a worker count near effective CPU count, then tune based on peak memory and actual duration.
- Split tests by file or groups with relatively balanced runtimes.
- Use lightweight fixtures and initialize data directly within tests; avoid loading massive datasets per worker.
- Avoid having multiple workers write to the same temporary file or shared global variable.
- Cap concurrency if tests spawn many child processes, compile code, or consume heavy RAM.

Jest configuration example:

```ts
// jest.config.ts
import type { Config } from 'jest';

const config: Config = {
  maxWorkers: process.env.CI ? 4 : '50%',
  testTimeout: 10_000,
  clearMocks: true,
  restoreMocks: true,
};

export default config;
```

`maxWorkers` caps the number of workers running tests in parallel. The value `4` is merely illustrative; set it according to CPU quota, RAM, and concurrent jobs on the runner. If tests are simple yet worker startup time accounts for a large share, adding workers may yield little improvement. Measure total suite duration and peak memory before increasing.

Do not force unit tests to run in parallel if they carry global state or ordering dependencies. Before increasing workers, fix tests to isolate the filesystem, environment variables, fake timers, module mocks, and data. Running in parallel is one way to surface hidden dependencies, but the pipeline must be stable before making high concurrency the default.

## 4. Allocation for Integration Tests

Integration tests must balance test runner concurrency against dependent service capacity. A single test may open multiple database connections, publish queue messages, call service containers, or wait on background tasks. Worker counts must reflect the limits of the entire service stack, not just runner CPU.

Before running, determine:

- Maximum database connections and the application's connection pool size.
- Number of schemas, databases, or namespaces that can be created per worker.
- Number of containers or service instances to start and their RAM footprint.
- Queue throughput, consumer count, and message processing latency.
- Rate limits of sandbox APIs or external services.
- Cost of data seeding, migrations, cleanup, and state resets.

If the database allows 40 connections, the test application uses 5 connections per worker, and other services require 10 connections, the database-imposed worker limit is 6. Still, leave extra headroom because connections can spike or remain held inside transactions. This number is only an illustrative calculation; measure actual connections and check for connection leaks.

### Isolating Shared Resources

When possible, provision dedicated namespaces for each worker or test run:

- Separate database schemas keyed by `runId` and `workerId`.
- Separate prefixes for Redis keys and queue topics.
- Separate bucket names or temporary directories.
- Separate accounts and fixture data per worker.
- Dynamic ports or dedicated addresses for service containers.

If separate environments cannot be created, use transaction rollbacks or fixtures with unique IDs, limit concurrency, and define explicitly which tests may touch shared data. Do not rely on test execution order for one test to create data for another.

### Starting Services Once vs. Per Worker

Starting a service container once for the entire suite reduces setup time, but raises the risk of data and state contention. Starting services per worker improves isolation, but consumes RAM, CPU, and startup time. Choose based on service cost and internal isolation capabilities.

For example, a single PostgreSQL container can be shared across workers if each worker gets its own schema and capped pool. A shared message broker may require separate topics or separate consumer groups. If a service lacks namespace support, consider lowering concurrency or spinning up dedicated instances for critical test groups.

## 5. Allocation for UI Tests

UI tests are usually the most resource-intensive layer. Browsers consume RAM for processes, tabs, contexts, JavaScript heaps, images, fonts, and video. Beyond the browser, each worker sends requests to the backend and may run its own server or fixtures.

To allocate effectively:

- Use runners with ample RAM and stable CPU; avoid packing too many browser workers onto small machines.
- Start with 1–2 workers on small runners, measure peak memory, and scale up gradually.
- Separate browser projects or devices into dedicated jobs when resource isolation is needed.
- Use sharding to split large suites by runtime rather than evenly by test count.
- Enable video, traces, and screenshots only according to policy to control disk space and I/O.
- Use dedicated data and accounts per worker to avoid backend race conditions.
- Cap concurrent browser matrices across the entire pipeline, not just within one job.

Playwright Test example:

```ts
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  workers: process.env.CI ? 2 : undefined,
  fullyParallel: true,
  retries: process.env.CI ? 1 : 0,
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
    {
      name: 'firefox',
      use: { ...devices['Desktop Firefox'] },
    },
    {
      name: 'webkit',
      use: { ...devices['Desktop Safari'] },
    },
  ],
});
```

`workers` is the maximum number of workers for one test run; it does not mean all three browser projects share only two browser processes across every configuration. The actual number of active browsers also depends on project scheduling, sharding, retries, and how jobs are invoked. If each browser runs in its own matrix job, the worker cap applies per job; total pipeline load is the sum across all running jobs. Set concurrency limits at the pipeline level as well so multiplied workers do not exceed runner and backend capacity.

`fullyParallel` lets the runner distribute tests within a file in parallel when the test structure supports it. Enable it only when fixtures and state are isolated. If tests share accounts, data, or server state, fix isolation before increasing parallelism.

## 6. Avoiding Multi-Layer Concurrency Multiplication

A common mistake is limiting workers inside the test runner while forgetting pipeline-level concurrency. Total active processes can be approximated as:

\[
W_{total} = J \times S \times W
\]

Where `J` is the number of concurrent jobs, `S` is the number of shards or project processes per job, and `W` is the number of workers per process. This formula is an approximation; runners may schedule projects differently, yet it exposes the risk of load multiplication.

For example: 3 browser jobs, each running 4 shards, with 3 workers per shard can generate up to 36 concurrent test workers. If each UI worker launches a browser, the backend may receive dozens of simultaneous user flows. Lowering `workers` inside each job may not be enough if matrix jobs and shards are too numerous.

Control concurrency at multiple levels:

- Pipeline: limit concurrent jobs or use an appropriate concurrency group.
- Matrix: set `max-parallel` to cap simultaneous matrix entries.
- Shard: cap active shards hitting the same environment.
- Test runner: size workers according to CPU, RAM, and dependent resources.
- Services: cap connection pools, request rates, and background tasks.

If unit, integration, and UI tests share a runner pool, consider separate runner labels or queues. That prevents browser jobs from occupying every slot and forcing lightweight unit tests to wait.

## 7. Layering Pipelines to Balance Speed and Coverage

A pipeline typically runs unit tests first to catch logic failures quickly. Once unit tests pass, integration and UI tests can run in parallel if sufficient runner capacity remains. For high-risk changes, UI scope can be expanded or the full browser matrix can run before release.

| Stage | Test Suite | Preferred Resources | Goal |
|---|---|---|---|
| Early pull request | Unit tests and static checks | Many CPU workers, lightweight runners | Fast feedback on logic errors |
| Post-unit pull request | Critical integration tests | Runners with services/database, capped concurrency | Verify contracts and integration flows |
| Pull request or nightly | UI smoke on primary browser | High-RAM runners, few browser workers | Verify critical user flows |
| Nightly or pre-release | UI regression, browser matrix, devices | Dedicated runners, matrix with `max-parallel` | Expand compatibility coverage |
| Change-based | Extended tests for impacted components | Resources matching the relevant test types | Reduce cost while keeping risk controlled |

There is no fixed unit/integration/UI ratio suitable for every product. A backend system with many protocols may need more integration tests; a web product with complex user flows may need focused UI coverage. Decide based on risk, reliability of each layer, and maintenance cost.

### GitHub Actions Pipeline Example

The following example shows unit tests running first, after which integration and UI tests can run independently on appropriate runners. This is an illustrative structure; runner names, services, and commands must be adapted to the project.

```yaml
jobs:
  unit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm
      - run: npm ci
      - run: npm run test:unit -- --maxWorkers=4

  integration:
    needs: unit
    runs-on: [self-hosted, integration]
    steps:
      - uses: actions/checkout@v4
      - run: npm ci
      - run: npm run test:integration -- --workers=2

  ui:
    needs: unit
    runs-on: [self-hosted, browser]
    strategy:
      fail-fast: false
      max-parallel: 2
      matrix:
        browser: [chromium, firefox, webkit]
    steps:
      - uses: actions/checkout@v4
      - run: npm ci
      - run: npx playwright install ${{ matrix.browser }}
      - run: npx playwright test --project=${{ matrix.browser }} --workers=2
```

With this configuration, integration and UI start after unit completes and can run concurrently. `max-parallel: 2` caps simultaneous browser matrix jobs. If each UI job uses two workers, at most four UI workers run concurrently within this matrix, excluding other jobs on the same runner pool. Account for the integration job and other pipelines sharing the backend before picking values.

## 8. Balancing Shards by Runtime

Splitting test counts evenly does not guarantee shards finish together. A shard with 20 small tests can finish well before a shard with 10 heavy UI tests. If one shard runs much longer, remaining runners sit idle while the pipeline waits on the final shard.

To balance:

1. Record test runtimes across multiple runs.
2. Partition groups by total expected runtime rather than test count.
3. Spread long tests across different shards to avoid tail skew.
4. Update allocations when new tests are added or runtimes shift significantly.
5. Keep tests sharing the same expensive fixture or resource together when splitting would inflate setup overhead.

Runners may support sharding by index or test duration. If sharding manually, store the algorithm version and each shard's test list to reproduce results. On retries, preserve test identities and isolated data so tests do not shift shards in a way that alters conditions.

## 9. Managing Data, Fixtures, and Shared Services

Adding workers can speed up tests, but also increases the risk of data collisions. Before raising concurrency, confirm each test or worker can:

- Create data with unique identifiers.
- Avoid depending on data created earlier by another test.
- Avoid overwriting shared files or keys.
- Clean up resources after the test ends, including on failure or cancellation.
- Restore mocks, clocks, environment variables, and global state.
- Use dedicated transactions, namespaces, or databases where appropriate.

For service containers, distinguish resources safe to share from state requiring isolation. A database container can be shared if schemas are separated. A browser binary can be shared on a host, but each test context must be independent. A shared login account may be unsafe if tests mutate profiles, permissions, or sessions.

If full isolation is impossible, cap concurrency on the contending test group and document why. This should be an intentional limit with an owner, reviewed as the system evolves.

## 10. Monitoring and Tuning Allocation

Do not tune by intuition or total pipeline duration alone. Monitor metrics on both runners and dependent services:

| Metric | Used to Evaluate |
|---|---|
| Runner/job queue wait time | Insufficient runner capacity vs. overly high concurrency |
| CPU utilization and throttling | Workers hitting CPU limits or contending for CPU |
| Peak RSS / memory pressure / OOM | Worker count exceeding RAM capacity |
| Database connections and query latency | Integration tests overloading DB or connection pools |
| Queue depth and processing latency | Background tasks piling up or insufficient consumers |
| Browser startup and p50/p95 test duration | UI worker, fixture, or shard imbalance |
| Flaky/timeout rate per worker | Resource contention or shared state |
| Runner cost per green run | Resource efficiency and operational cost |

Test worker changes incrementally. For instance, run the same suite with 1, 2, 3, and 4 workers; record total duration, peak RAM, CPU throttling, failures, and retries. If going from 2 to 4 workers reduces runtime by only 5% while RAM nears its limit and flakiness rises, the 2-worker configuration may be preferable.

Set alerts for runner OOMs, sustained CPU throttling, near-saturated DB connections, or suite durations exceeding thresholds. When a pipeline slows down, separate slot wait time, setup time, actual test time, and artifact upload time. Each segment requires a different remedy.

## 11. Resource Allocation Checklist

- [ ] Classified unit, integration, and UI tests by CPU, RAM, I/O, and service needs.
- [ ] Measured runner CPU quotas, memory limits, and remaining capacity.
- [ ] Selected worker counts using the minimum limit across CPU, RAM, and dependent services.
- [ ] Unit tests have high concurrency matching their isolation and peak memory.
- [ ] Integration tests have connection, queue, container, and namespace limits.
- [ ] UI tests have browser worker and matrix concurrency limits.
- [ ] Total concurrency across jobs, matrices, shards, and workers does not exceed capacity.
- [ ] Tests use dedicated data and resources when running in parallel.
- [ ] Shards are balanced by actual runtime.
- [ ] Artifacts, traces, and videos are factored into runner disk space and I/O.
- [ ] Monitored CPU, RAM, DB, queues, durations, and flaky rates.
- [ ] Concurrency changes are tested, documented, and reviewed periodically.

Good resource allocation does not mean always maximizing worker counts. It means each test type receives the right capacity, dependent services are not overloaded, and the pipeline delivers feedback within a predictable timeframe. By combining measurement, test isolation, multi-layer concurrency caps, and data-driven shard balancing, teams can increase throughput while keeping test results stable and reproducible.
