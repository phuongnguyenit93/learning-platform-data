# Comparing Test Durations Across Commits

## 1. The Quality Gate Must Answer "Which Test Got Slower, and Why?"

A pull request modifying the `orders` module increases `./gradlew test` from 4 minutes to 7 minutes. Looking at two numbers and concluding "module tests got 75% slower" is **insufficient evidence**: the new run may have downloaded dependencies, compiled more source, cold-started Testcontainers, or executed additional tests. Conversely, an unchanged total job duration can hide an `@ApplicationModuleTest` jumping from 2 seconds to 15 seconds while other tests got faster.

This lesson belongs to the **CI and quality gates** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`: building skills to verify architectural boundaries with `ApplicationModules`, practice `@ApplicationModuleTest`, test events, databases, and integrations. Specifically, this lesson implements **a workflow to measure, compare, and alert on test durations across commits** without weakening mandatory contract tests.

**Measurement contract for this lesson:**

| ID | Requirement | Evidence |
| --- | --- | --- |
| `TIME-01` | Compare baseline commit and PR commit under equivalent conditions | SHA, JDK, runner, Gradle command, and run ordering |
| `TIME-02` | Multiple timing samples per commit | At least 3 runs, keeping JUnit XML/logs separate |
| `TIME-03` | Don't confuse build time with test time | Gradle wall-clock and JUnit testcase times reported separately |
| `TIME-04` | Mandatory tests aren't deleted/skipped to "go faster" | Test identity and XML validation |
| `TIME-05` | Regressions exceeding thresholds turn the quality gate red | Median + absolute/relative thresholds |
| `TIME-06` | Diagnostic data, not just a single percentage | Per-commit/per-run artifacts, added/removed cases, startup/cache notes |

**Measurement goal:** after a change, answer *which test/group slowed down*, *whether the test set and environment were identical*, *whether the increase exceeds measurement noise*, and *what CI should warn on or block*. Never use "slow tests" as an excuse to drop `ApplicationModules.verify()` or cut `@ApplicationModuleTest` coverage.

## 2. Distinguishing Three Clocks Before Comparing

There are three different clocks:

| Metric | Start / End Boundaries | What It Includes | What It Doesn't Isolate Alone |
| --- | --- | --- | --- |
| **Job duration** | From runner job start to job completion | Checkout, JDK setup, cache, build, test, upload | Cost of JUnit alone |
| **Gradle invocation wall time** | Before/after `./gradlew ... test` | Gradle startup/configuration, task dependencies, JVM forks, and tests | Individual test methods alone |
| **JUnit XML testcase time** | Per `testcase` reported by JUnit/Gradle runner | Time runner attributes to one test invocation | `@BeforeAll` context cost, worker startup, compilation, broker/container startup |

For example, the same PR might show:

| Metric | Base Commit | PR Commit | Interpretation |
| --- | ---: | ---: | --- |
| Job duration | 4m10s | 6m55s | Pipeline-wide regression, source unclear yet |
| Gradle wall time | 185s | 290s | Could be compilation/context/containers/tests |
| `ModuleArchitectureTest` testcase | 0.9s | 0.9s | Architecture check did not slow down |
| `OrdersModuleContractTest` testcase | 0.12s | 0.15s | Tiny delta, easily noise |
| `OrderEventIntegrationTest` testcase | 5.2s | 19.8s | Investigate event/DB/test synchronization |

The numbers above are **illustrative only**, not Spring Modulith benchmarks.

**Especially with `@ApplicationModuleTest`:** `ApplicationContext` creation time may be attributed to different lifecycle/test-framework phases depending on runner, Gradle/JUnit versions, and context caching. Never assume `<testcase time="...">` equals **the entire module bootstrap cost**. To measure full startup, inspect Gradle task/wall times and matching logs/context instrumentation.

### Two Charts Never to Merge

- **CI efficiency:** total command and job wall time, useful for budgeting runner minutes/cost.
- **Contract test performance:** JUnit testcase or suite time, useful for spotting regressed tests.

If a commit adds 100 new tests, total suite duration may grow **even though no existing test regressed**. Report "increased check count" explicitly rather than lumping everything under "existing tests got slower".

## 3. Locking Down the Measurement Protocol: Same Tests, Same Host, Repeated and Alternated

A minimal comparison must record:

- **BASE_SHA:** chosen baseline commit (e.g., pull request base).
- **HEAD_SHA:** proposed commit.
- **Environment:** runner image/CPU class, JDK vendor/version, Gradle wrapper, OS, JVM options, and test profiles.
- **Command:** identical Gradle task, `--tests` filters, system properties, and available dependencies.
- **Attempts:** at least 3, better 5–7 when the environment is noisy and budget allows.
- **Order:** alternate base → PR, PR → base to limit "later run gets warm cache/JIT" bias.
- **Fixtures:** databases, brokers, Kafka consumer groups, test keys, and container state properly isolated between runs.
- **Reports:** save XML/logs for each SHA/attempt before the next run overwrites them.

Three-round illustrative model:

```text
Start runner and prepare two worktrees
  BASE_SHA  ---- testClasses warmup ----\
                                        +--- same JDK / same runner
  HEAD_SHA  ---- testClasses warmup ----/

Round 1: BASE -> HEAD
Round 2: HEAD -> BASE
Round 3: BASE -> HEAD

Save per attempt:
  base/1/wall_seconds.txt + junit/ + gradle.log
  head/1/wall_seconds.txt + junit/ + gradle.log
  ...
```

**Why warm up both before measuring?** Avoids skewing samples with one-sided initial dependency downloads/compilation. However, the workflow below uses `--rerun-tasks` to force tests to re-execute, so Gradle still re-runs **task dependencies**, which may include compilation. Thus `wall_seconds` is **the wall time of the chosen build+test command**, while per-test JUnit XML is a separate metric. Never label that wall time as `pure test time`.

### "Incomparable" Cases Must Be Reported Separately

1. BASE and HEAD use significantly different JDKs or Gradle wrappers.
2. Test classes/methods were renamed or deleted; no common identity to pair.
3. HEAD adds new integration tests; total duration rises due to **expanded test scope**.
4. An attempt hits an assertion failure, timeout, or infrastructure error—this is a **test failure**, never to be turned into a valid benchmark sample.
5. The test suite shares state and later runs inherit prior data.
6. The PR changes parallel forks, JVM args, or Testcontainers topology.
7. Caching from an earlier run lets execution order dominate results.

You may still collect both sets of numbers in these cases, yet flag them **incomparable** or require investigation; never declare a precise regression from samples taken under mismatched conditions.

## 4. Creating Two Spring Modulith Checks with Stable Identities

A timing measurement is meaningful only when testing **real contracts**, not tests marked `@Disabled` to make charts look prettier. We use two stable JUnit classes: architecture and module behavior.

Sample layout:

```text
com.example.shop/
├── ShopApplication.java
├── inventory/StockAvailability.java
└── orders/
    ├── OrderPlaced.java
    ├── OrderService.java
    └── OrderModuleContractTest.java       // in src/test/java

src/test/java/com/example/shop/ModuleArchitectureTest.java
```

Application root:

```java
// src/main/java/com/example/shop/ShopApplication.java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Public port in the `inventory` module:

```java
// src/main/java/com/example/shop/inventory/StockAvailability.java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean available(String sku);
}
```

API and service of `orders`:

```java
// src/main/java/com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

public record OrderPlaced(String orderId, String sku) {
}
```

```java
// src/main/java/com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final StockAvailability inventory;
    private final ApplicationEventPublisher events;

    public OrderService(
            StockAvailability inventory,
            ApplicationEventPublisher events) {
        this.inventory = inventory;
        this.events = events;
    }

    public boolean place(String orderId, String sku) {
        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                "Invalid orderId/sku");
        }

        if (!inventory.available(sku)) {
            return false;
        }

        events.publishEvent(new OrderPlaced(orderId, sku));
        return true;
    }
}
```

Dependency direction declaration:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

Architecture contract test **without Spring context bootstrap**:

```java
// src/test/java/com/example/shop/ModuleArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Module contract test loading `orders`, replacing the cross-module port with a test double:

```java
// src/test/java/com/example/shop/orders/OrderModuleContractTest.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

@ApplicationModuleTest
class OrderModuleContractTest {

    @Autowired
    OrderService orders;

    @MockitoBean
    StockAvailability inventory;

    @Test
    void publishesWhenStockIsAvailable(PublishedEvents events) {
        given(inventory.available("SKU-1")).willReturn(true);

        assertThat(orders.place("ORD-1", "SKU-1"))
            .isTrue();

        assertThat(events.ofType(OrderPlaced.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo("ORD-1");
                assertThat(event.sku()).isEqualTo("SKU-1");
            });
    }
}
```

`@MockitoBean` requires Spring Framework 6.2+ with compatible Boot/Modulith; older versions may need `@MockBean`. The two tests above verify **architecture** and **domain publication**, without running databases or Kafka. When timing an `@ApplicationModuleTest`, the goal is catching regressions in context/bootstrap and module behavior, never "optimizing" by removing `PublishedEvents` assertions.

### When Tests Are Edited Between Commits

If `publishesWhenStockIsAvailable` is renamed, a `classname#method` comparator sees **a removed test + a new test**. That is accurate identity tracking; never silently stitch two differently named tests into one continuous duration series without a reviewed mapping.

## 5. Collecting Data from Gradle and JUnit XML, Saved Separately per Commit

Typical Gradle Test outputs:

```text
build/test-results/test/
├── TEST-com.example.shop.ModuleArchitectureTest.xml
└── TEST-com.example.shop.orders.OrderModuleContractTest.xml

build/reports/tests/test/
└── index.html
```

A JUnit XML record typically contains `<testcase classname="..." name="..." time="...">`; the `time` attribute usually represents **seconds**. It depends on the runner, so inspect your project's actual XML before attributing startup time to a specific test.

### Local Check Command for a Commit

```bash
# Build + intentionally rerun tests to produce fresh reports.
./gradlew --no-daemon --console=plain \
  --rerun-tasks test \
  --tests com.example.shop.ModuleArchitectureTest \
  --tests com.example.shop.orders.OrderModuleContractTest
```

With `--rerun-tasks`, dependent tasks may also re-run; this command suits measuring **the cost of the selected pipeline invocation**, not JUnit alone. To measure **test-only wall time**, add a dedicated benchmark `Test` task with `outputs.upToDateWhen { false }` depending on `testClasses`, and invoke that exact task on both commits. If you add a task on HEAD that BASE lacks, backport the benchmark configuration or pick a common measurement method; never compare two different commands.

### Notes on Caching and Test Selection

- Never run `./gradlew test` repeatedly and trust ultra-short timings if Gradle reported `UP-TO-DATE`.
- Never disable the Gradle cache on one side while leaving it enabled on the other.
- Never alter `--tests` filters between BASE and HEAD when comparing matched test identities.
- Never save only `BUILD SUCCESSFUL`; preserve XML and validate valid test/case counts.
- When a test is `@Disabled`, reports may record `skipped` instead of failing Gradle; the comparator must detect and reject that sample.
- If `ApplicationModules.verify()` fails, that is an **architectural bug**, not a "timing regression" to re-run until green.

## 6. GitHub Actions Measuring BASE and HEAD on the Same Runner

The workflow below works for a **single-project Gradle** setup on Linux, measuring the two test classes from section 4. It creates two Git worktrees from the pull request's SHAs, pre-compiles both, then measures **three alternating rounds**. Each round preserves XML/logs before the next run.

Place the analysis script at `ci/compare_test_durations.py` per section 7 during real integration. **Authoring this lesson does not create scripts/workflows outside Markdown.**

```yaml
# Illustrative: .github/workflows/test-duration-compare.yml
name: Compare Modulith test duration

on:
  pull_request:

permissions:
  contents: read

jobs:
  duration-compare:
    name: Modulith duration comparison
    runs-on: ubuntu-latest
    timeout-minutes: 50

    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
          persist-credentials: false

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Measure BASE and HEAD
        shell: bash
        env:
          BASE_SHA: ${{ github.event.pull_request.base.sha }}
          HEAD_SHA: ${{ github.event.pull_request.head.sha }}
        run: |
          set -euo pipefail

          root="$RUNNER_TEMP/test-times"
          mkdir -p "$root"

          git worktree add --detach \
            "$RUNNER_TEMP/src-base" "$BASE_SHA"
          git worktree add --detach \
            "$RUNNER_TEMP/src-head" "$HEAD_SHA"

          # Prepare code/dependencies before measurement rounds.
          for name in base head; do
            (
              cd "$RUNNER_TEMP/src-$name"
              ./gradlew --no-daemon --console=plain \
                testClasses > "$root/compile-$name.log" 2>&1
            )
          done

          for round in 1 2 3; do
            if [ "$round" -eq 2 ]; then
              order="head base"
            else
              order="base head"
            fi

            for name in $order; do
              (
                cd "$RUNNER_TEMP/src-$name"
                out="$root/$name/$round"
                mkdir -p "$out"

                start=$(date +%s%N)

                ./gradlew --no-daemon --console=plain \
                  --rerun-tasks test \
                  --tests com.example.shop.ModuleArchitectureTest \
                  --tests com.example.shop.orders.OrderModuleContractTest \
                  > "$out/gradle.log" 2>&1

                end=$(date +%s%N)

                awk -v start="$start" -v end="$end" \
                  'BEGIN {
                    printf "%.3f\n",
                      (end - start) / 1000000000
                  }' > "$out/wall_seconds.txt"

                cp -R build/test-results/test "$out/junit"
              )
            done
          done

      - name: Compare medians and enforce timing budget
        run: >
          python3 ci/compare_test_durations.py
          "$RUNNER_TEMP/test-times"

      - name: Upload raw timing evidence
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: modulith-test-time-comparison
          path: ${{ runner.temp }}/test-times/
          if-no-files-found: warn
          retention-days: 7
```

### What the Workflow **Actually** Measures

- `BASE_SHA` and `HEAD_SHA` run on the same runner/JDK. Never claim both worktrees share the exact same Gradle wrapper if the PR changed the wrapper; **check versions when reading results**.
- `testClasses` is a prep step omitted from `wall_seconds.txt`. Yet `--rerun-tasks` can re-run compilation inside the timed command, so wall time still includes task dependencies.
- Each round swaps order, reducing part of warm-cache/order bias without eliminating all noise since runner load/GC/containers can still vary.
- If a test command fails, `set -e` FAILS the step; that is a **failure to investigate**, never letting a failing attempt's duration enter a comparison as a PASS. Artifacts from completed attempts still upload.
- Suites using PostgreSQL/Kafka require cleanup/isolation before each round and may need a different overall timeout; this workflow illustrates two non-DB/non-broker contract tests.
- `pull_request` runs PR code with `contents: read`, without exposing production secrets; **never use `pull_request_target` to execute arbitrary PR code**.

This is a **measurement template** to calibrate on real CI, not guaranteed timings for every Gradle/Spring Boot version. If BASE lacked or removed a filtered test class, the workflow must report **insufficient comparable data** and require another decision rather than silently altering filters.

## 7. Analysis Script: Medians, Matched Tests, and Regression Thresholds

Standard-library Python script with zero external dependencies. It reads three sets of JUnit XML and wall seconds per SHA, checks that required tests ran, rejects failed/skipped tests, detects deleted tests, and uses **medians** to dampen single-run outliers.

**Illustrative thresholds requiring project approval:**

- Testcase regression when HEAD median exceeds BASE by **over 50%** *and* absolute increase is **over 1 second**.
- Gradle wall regression when HEAD median exceeds BASE by **over 30%** *and* absolute increase is **over 20 seconds**.
- Any required test disappears → FAIL even if total time dropped.
- New tests → reported separately, never blaming existing tests for suite growth.

```python
# ci/compare_test_durations.py
from __future__ import annotations

from pathlib import Path
from statistics import median
import sys
import xml.etree.ElementTree as ET

ROUNDS = (1, 2, 3)
REQUIRED = {
    "com.example.shop.ModuleArchitectureTest"
    "#verifiesModuleBoundaries",
    "com.example.shop.orders.OrderModuleContractTest"
    "#publishesWhenStockIsAvailable",
}


def read_attempt(root: Path, label: str, number: int):
    folder = root / label / str(number)
    junit = folder / "junit"
    files = list(junit.rglob("TEST-*.xml"))

    if not files:
        raise ValueError(f"No JUnit XML: {label}/{number}")

    cases: dict[str, float] = {}

    for file in files:
        tree = ET.parse(file)

        for case in tree.getroot().iter("testcase"):
            klass = case.attrib.get("classname", "")
            name = case.attrib.get("name", "")
            key = f"{klass}#{name}"

            if not klass or not name:
                raise ValueError(f"Invalid testcase: {file}")

            if any(
                child.tag.rsplit("}", 1)[-1]
                in {"failure", "error", "skipped"}
                for child in case
            ):
                raise ValueError(
                    f"Non-passing test {key} in {file}"
                )

            if key in cases:
                raise ValueError(
                    f"Duplicate test identity {key}"
                )

            cases[key] = float(case.attrib["time"])

    missing = REQUIRED - cases.keys()
    if missing:
        raise ValueError(
            f"Missing required tests {label}/{number}: "
            f"{sorted(missing)}"
        )

    wall = float(
        (folder / "wall_seconds.txt")
        .read_text(encoding="utf-8").strip()
    )
    return cases, wall


def main(root: Path):
    samples = {
        label: [
            read_attempt(root, label, n)
            for n in ROUNDS
        ]
        for label in ("base", "head")
    }

    # Each run of the same commit must have a consistent
    # test set; differing selection indicates flawed data.
    for label, runs in samples.items():
        expected = set(runs[0][0])
        for cases, _ in runs[1:]:
            if set(cases) != expected:
                raise ValueError(
                    f"Inconsistent test identities for {label}"
                )

    base_ids = set(samples["base"][0][0])
    head_ids = set(samples["head"][0][0])

    removed = base_ids - head_ids
    added = head_ids - base_ids
    common = sorted(base_ids & head_ids)

    print(f"Matched tests: {len(common)}")
    print(f"Added tests: {sorted(added)}")
    print(f"Removed tests: {sorted(removed)}")

    failures = []

    if removed:
        failures.append(
            f"Removed tests require review: {sorted(removed)}"
        )

    for key in common:
        b = median(
            cases[key]
            for cases, _ in samples["base"]
        )
        h = median(
            cases[key]
            for cases, _ in samples["head"]
        )

        print(
            f"{key}: base={b:.3f}s, "
            f"head={h:.3f}s, delta={h-b:+.3f}s"
        )

        if h > b * 1.50 and h - b > 1.0:
            failures.append(
                f"Test time regression: {key}"
            )

    base_wall = median(
        wall for _, wall in samples["base"]
    )
    head_wall = median(
        wall for _, wall in samples["head"]
    )

    print(
        "Gradle wall median: "
        f"base={base_wall:.3f}s "
        f"head={head_wall:.3f}s "
        f"delta={head_wall-base_wall:+.3f}s"
    )

    if (
        head_wall > base_wall * 1.30
        and head_wall - base_wall > 20.0
    ):
        failures.append("Gradle wall regression")

    if not common:
        failures.append("No comparable test identities")

    for reason in failures:
        print(f"QUALITY GATE FAIL: {reason}")

    return 1 if failures else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(Path(sys.argv[1])))
    except (OSError, ValueError, KeyError) as exc:
        print(f"INVALID MEASUREMENT: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
```

### How to Interpret Exit Codes

- **Exit 0:** no regression exceeding **both configured thresholds** found in matched tests/wall; **does not mean performance is optimal**.
- **Exit 1:** at least one regression exceeded budget or a test present in BASE disappeared.
- **Exit 2:** invalid measurement data (missing XML, skipped/failed test, duplicate identity, missing file); fix measurement/test before drawing conclusions.
- Newly added tests are listed without artificially pairing them to other testcases.
- **Per-test** medians catch regressions hidden inside total suite time. Wall medians catch build+test overhead even when per-method times stay flat.

### One Limitation to State Frankly

The demo script does not compute statistical distributions, confidence intervals, container warmups, correlations, or hardware differences across runners. Three rounds/medians and two thresholds form a **simple quality gate** to catch obvious regressions; for noisy suites or subtle changes, increase sample counts, analyze variance/p95, and require investigation instead of forcing one "universal" threshold on all tests.

**Failing the gate when tests are removed in HEAD** is a policy blocking "optimization by deleting tests". If renaming intentionally, update identity mappings/contract inventories via review; never delete checks just for prettier numbers.

## 8. Reading Differences Accurately in Spring Modulith: Context, Events, DB

A slower module test does not necessarily mean a slower use case. Classify the source:

| Observation | Evidence to Look For | Direction to Address |
| --- | --- | --- |
| `ApplicationModules.verify()` got slower | Architecture class XML/wall, classpath size | Check module discovery/package scope, classpath; **never drop verification** |
| `@ApplicationModuleTest` slower after adding `@Import` | Context logs, bean count, auto-configurations | Keep context scoped to module, avoid arbitrary heavy imports |
| Context cache hits on one commit, misses on another | Test order, profiles, `@MockitoBean`, `@DirtiesContext` | Compare under equal conditions and separate startup costs |
| `PublishedEvents` test suddenly slower | Business code, synchronous listeners, event counts | Profile publish path; check listeners within module scope |
| `@ApplicationModuleListener` test slower | Thread scheduling, async queues, Awaitility timeouts | Await business condition; distinguish latency from timeout |
| `@TransactionalEventListener(AFTER_COMMIT)` waits long | Commit timing, DB locks, listener work | Measure transaction/commit and handler separately |
| Testcontainers cold start | Container logs, image pulls/readiness | Pin image, prepare image/cache and lifecycle |
| JPA integration slower | Query counts, migration time, flush/commit | Inspect real DB, indexing/fixtures; never replace with mocks |
| Newly added tests lengthen suite | Added test identities and total case count | Evaluate value/cost of new tests, don't blame old tests |
| Gradle wall grows while XML stays flat | Compile/configuration/dependency/worker startup | Inspect `--profile`/build logs, don't "optimize" JUnit assertions |

### Context Caching and Test Ordering

Spring TestContext can cache `ApplicationContext` across test classes with compatible configurations. If one run executes `OrderModuleContractTest` before another class, and another run executes it after the context is already warm, testcase duration can shift even when business code is unchanged. Therefore:

- Keep test selection and runner parallelism identical across commits.
- To compare **cold bootstraps**, intentionally isolate context/worker processes; never leave one side warm and the other cold.
- To compare **typical CI cost**, preserve the exact ordering and cache policy CI uses.
- Never scatter `@DirtiesContext` everywhere just to force cold starts; it slows suites and distorts real cache behavior.
- Read JUnit XML alongside wall/log/context metrics rather than inferring total bootstrap cost from one method time.

### Event/DB Integrations Need Complementary Measurements

`PublishedEvents` confirms a domain event was published, without waiting for a Kafka broker ack. If the target is **order confirmed → notification persisted**, measure from business event to post-commit state inside integration tests with real transactions, consumers, and databases—never time just the publish method and assume end-to-end latency is guarded.

When production switches from a synchronous to an asynchronous listener, testcase time may **drop** because the method returns earlier, while business-completion latency **rises**. The quality gate must track the right metric: **time to completion**, never rewarding returning early before work finishes.

## 9. Designing Budgets and Testing "Mutations" to Prove Gate Enforcement

### Thresholds Should Match Test Type

| Type | Suggested Metrics | Example Policy |
| --- | --- | --- |
| Architecture `verify()` | Testcase/suite time and task wall | Alert on significant jumps; always keep running |
| `@ApplicationModuleTest` | Per-test median, context load count | Block large jumps, audit context scope |
| DB/Kafka integration | Median + p95/p99 with enough samples, timeout rate | Dedicated budget due to noise and resources |
| Full PR suite | Gradle wall and job duration | Runner minutes/cost caps set by operations |
| Async event processing | Time-to-business-completion | Never use method-return time in place of completion |

The sample script in section 7 applies shared thresholds for simplicity. In real adoption, configure budgets per **test class/group**, backed by an owner, reviews, and a rule against quietly raising thresholds to hide regressions.

### Negative Drill: Intentionally Adding 2.5 Seconds to One Test

On a test branch, add the following **at the start** of `publishesWhenStockIsAvailable`, then revert:

```java
// ONLY FOR GATE VERIFICATION ON AN EXPERIMENTAL BRANCH.
Thread.sleep(2500L);
```

Because the method does not currently declare `throws`, adjust the signature during testing:

```java
@Test
void publishesWhenStockIsAvailable(
        PublishedEvents events) throws InterruptedException {

    Thread.sleep(2500L);  // Intentional counter-example.
    // ... keep publication assertions unchanged ...
}
```

**Expected:**

1. Both BASE and HEAD run all tests with zero `skipped`.
2. HEAD testcase median increases by roughly 2.5 seconds over BASE.
3. Under `h > b*1.50` and `h-b > 1.0s`, the comparator returns **exit 1**.
4. Workflow **Module duration comparison** turns red when branch rulesets require the check.
5. Artifacts retain XML/logs/timings per run, pinpointing which method regressed.
6. Revert the sleep and re-measure: difference becomes negligible and the gate returns to PASS.

This experiment validates **the sampler and per-test thresholds**, not production slowdown. Use only on a temporary branch; never put `Thread.sleep` into real suites to "stabilize" async tests.

### Cases That Must Return "Incomparable", Never "PASS"

- Changed JVM/Gradle wrapper without an impact assessment.
- Mandatory test class renamed/deleted or skipped.
- One commit enables/removes Kafka/Postgres infrastructure or changes worker forks.
- An attempt failed due to assertion/timeout.
- Base/head used different test data/conditions.

If environmental change itself is what **needs evaluation**, run a dedicated version-pinned compatibility benchmark; never pass off mismatched conditions as an apples-to-apples performance regression proof.

## 10. CI Checklist and Definition of Done

### Checklist for Pull Requests Slowing Down Tests

- [ ] Recorded exact `BASE_SHA` and `HEAD_SHA`; never merely compared two GitHub jobs from different days.
- [ ] Same runner/JDK/Gradle command; wrapper/config differences flagged and reviewed.
- [ ] Identical test selection; added/removed tests reported separately.
- [ ] At least 3 samples/commit in alternating order; explicit warmup/cache rules.
- [ ] `./gradlew test` never reported `UP-TO-DATE` without executing tests.
- [ ] Every sample has PASS exit code and JUnit XML; skipped/failed tests are never used as measurements.
- [ ] Both command wall time and per-test JUnit time captured without conflating them.
- [ ] Medians compared per matching test identity; budget combines relative and absolute thresholds.
- [ ] Never equated method time with total context/bootstrap latency.
- [ ] For `@ApplicationModuleTest`, inspected context scope/`@Import`/mocks/profiles/caching when durations rose.
- [ ] For async events/JPA, measured through business completion/commit when that is the contract.
- [ ] `ApplicationModules.verify()` and `PublishedEvents` assertions were **not removed** for speed.
- [ ] Script distinguishes **regression**, **incomparable data**, and **test failure**.
- [ ] CI archives XML/logs per commit and attempt; no secrets/PII leaked in artifacts.
- [ ] Timing job is a required check if policy blocks regressions; branch protection configured properly.
- [ ] Tested `Thread.sleep(2500)` mutation, observed red gate, and confirmed green after revert.
- [ ] Thresholds, owners, and exception/waiver handling documented; budgets never silently raised.

### Self-Check Exercises

**A.** BASE has 20 tests/150s; HEAD has 30 tests/190s. Can you conclude existing tests slowed down by 27%?  
**No.** HEAD added 10 tests; match test identities and separate total suite growth from test-level regressions.

**B.** Gradle wall rose by 40s while every JUnit testcase time stayed unchanged. Which layer needs inspection?  
**Gradle build/configuration, compilation, worker/context startup, caching, and test selection**; do not hastily edit assertions.

**C.** `OrderModuleContractTest` dropped from 10s to 0.1s because a developer added `@Disabled` to the slow test. May CI PASS?  
**No.** Verification was lost. The comparator must reject skipped/removed required tests, even though numbers look nicer.

**D.** A listener switched to async so `orders.place(...)` returns faster, yet notifications persist 30 seconds later. Did performance improve?  
**Cannot conclude yet.** Check the SLA: if the commitment is post-commit business outcome, measure end-to-end completion latency.

### Definition of Done

A quality gate for **comparing test durations across commits** is complete when:

1. **Reproducible:** captures commit SHAs, commands, environment, and test identities.
2. **Sufficient data:** multiple samples, XML/wall metrics, and per-attempt artifacts.
3. **Meaningful comparison:** pairs existing tests, separates new tests, and uses medians with intentional thresholds.
4. **Never rewards cutting verification:** deleting/skipping tests or weakening assertions invalidates the gate.
5. **Actionable:** deltas are classified across Gradle, context, module, and event/DB/integration layers.
6. **Clearly blocks regressions:** over-budget regressions turn required checks red; invalid measurements never pass.

**Remember:** comparing test durations across two commits is not subtracting *two job duration numbers*. Run the exact same contracts on BASE and HEAD under equivalent conditions, collect multiple JUnit and wall-clock samples, match by test identity, evaluate medians against noise thresholds, and force CI to catch **missing/skipped tests**. In Spring Modulith, this lets you optimize `@ApplicationModuleTest`, contexts, and event/database integrations **while keeping architecture and event quality gates intact**.
