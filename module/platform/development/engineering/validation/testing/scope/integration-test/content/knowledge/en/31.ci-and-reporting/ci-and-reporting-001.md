# Running Integration Tests by Change, Branch, Schedule, or On Demand

## 1. The problem: integration tests must run at the right time, with sufficient depth, and with evidence

A Spring Boot service with an HTTP API, PostgreSQL, Redis, and Kafka typically has multiple testing layers:

~~~text
Unit tests                       < 1 minute in an ideal CI setup
Spring slice tests               a few minutes
Fast integration tests           real DB / web context / HTTP stub
Infrastructure integration tests Kafka + PostgreSQL + Redis Testcontainers
End-to-end or resilience         multiple services, network faults, restarts
~~~

These numbers are illustrative examples to convey scale, not runtime guarantees for every project. Running the entire integration test suite on every small change can consume runner capacity and lengthen Pull Request (PR) feedback loops. Conversely, running only a handful of unit tests for every PR can miss errors in migrations, API-to-DB transactions, Kafka consumers, cache invalidation, and authentication.

The solution is not simply "run fewer tests on PRs and more tests at night." You need to design a **trigger and test-selection policy** around four signals:

1. **Changes**: which files, modules, or contracts were modified, what are the risks, and which tests are impacted?
2. **Branch/event**: what is the significance of a PR, push to a protected branch, release/hotfix, or tag?
3. **Schedule**: when should the full suite, resource-intensive tests, compatibility matrices, and slow-regression checks run?
4. **On demand**: who has permission to re-run or select scope when investigating, deploying, or verifying a hotfix?

This lesson belongs to the **CI and Reporting** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, aimed at teaching how to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. The examples center on JUnit, Spring TestContext, Testcontainers, fixtures, transactions, isolation, and keeping pipelines stable in CI.

**Expected outcomes:** after this lesson, you will be able to build a trigger → test scope matrix, configure a sample pipeline, classify tests by cost/risk, identify test-omission paths caused by path filters/impact analysis, configure JUnit XML and build gates, preserve failure evidence, and design CI strategies for PR, main, nightly, and traceable manual reruns.

## 2. Concepts: trigger, selection, execution, and gate are four distinct layers

A CI design must distinguish:

| Concept | Question | Example |
| --- | --- | --- |
| **Event/trigger** | Which event starts the pipeline? | PR opened/synchronize, push main, cron, workflow_dispatch |
| **Selection** | Once started, which test subset runs? | unit + DB integration, or full suite |
| **Execution** | How are those tests executed? | Maven Failsafe, Gradle Test, Docker/Testcontainers |
| **Gate/report** | Which result blocks merge/release and what evidence exists? | Required check, JUnit XML, container logs |

A common anti-pattern is using the CI system's `paths:` filter to **skip running the workflow** when only certain files change, while branch protection requires that exact check. Some systems, including GitHub Actions, can leave a required check in a pending state if the workflow is skipped by an event/path filter. You must design an **always-reporting gate** or adjust the check policy accordingly, rather than just changing the Maven command.

### 2.1. Three conceptual levels of "skip"

- **Not triggered:** the workflow never ran; there may be no concluding report or check.
- **Triggered but no tests selected:** the pipeline may report SUCCESS even though 0 integration tests ran; there must be selection evidence and a policy allowing the skip.
- **Tests selected but JUnit disabled/skipped:** the XML reports skipped tests; you must evaluate why and whether the skip count exceeds the threshold.

These three situations affect the gate differently. A "green build" report does not automatically prove that the right integration tests ran.

### 2.2. Choosing "right" based on risk, not just cheapness

The goal is not to minimize the number of tests, but to **optimize regression signal per wait cost**. A change in a Kafka schema, Flyway migration, or Spring Security config may reside in a single file yet impact many flows. Conversely, editing a README might not need to boot a PostgreSQL Testcontainer, provided policy allows skipping and the gate explicitly records the decision.

### 2.3. Integration tests are defined by real boundaries

For example, `OrderCreationIT` should not be treated as a unit test simply because it runs fast. If it starts a Spring context, sends HTTP requests via MockMvc/RANDOM_PORT, and writes to a real PostgreSQL database, it is an integration test by scope. Assign tags, class names, and runners based on the **boundary under test**, not solely on duration.

## 3. Four trigger types and their purposes

| Trigger | Subject | Suggested default scope | Gate criteria |
| --- | --- | --- | --- |
| PR/merge request | Pre-merge changes | Unit + impacted integration tests; critical baseline smoke | Required check before merge |
| Push protected main | Post-merge code | Broader integration, migrations/contracts, cross-module | Alert/revert/release decision |
| Schedule nightly/weekly | Drift, bugs appearing only on long/matrix runs | Full integration, concurrency, recovery, platform matrix | Track red/flaky runs and owner triage |
| Manual dispatch | Hotfix, failure investigation, rehearsal, compatibility check | Controlled selected scope; never weaken required gates | Record actor, ref, parameters, and artifacts |

A single test can appear in multiple lanes; for instance, `OrderRepositoryIT` runs on PRs when persistence changes and runs every nightly even without new commits. Avoid placing each test in only one lane and leaving unprotected gaps.

### 3.1. PR trigger

PRs need fast enough feedback for the author to iterate. They typically run:

- Unit tests for all code changes.
- Fast integration tests covering core contracts.
- Tests related to the modified module/path, including transitive dependencies.
- A baseline smoke suite verifying the Spring context, database migrations, and primary HTTP paths.
- Security/schema/broker tests whenever paths or dependency rules indicate impact.

If impact detection is unclear or hits a fail-open case, **select a broader scope** instead of automatically skipping everything.

### 3.2. Push to main after merge

Pushing to a protected branch typically runs a broader integration suite than PRs to catch issues caused by combining multiple merged commits, cache versions, real migrations, configs, and dependencies. This can serve as a release gate or an operational signal requiring triage; if the organization requires a merge queue, consider the corresponding event rather than assuming PR tests already verified the merge commit.

### 3.3. Schedule

Scheduled runs fill gaps left by constrained PR scopes: running the full test suite, different database versions, long race/retry tests, compatibility matrices, or infrastructure checks. Cron triggers can be delayed under high CI load, so the pipeline must handle overlapping runs, missed schedules, and result ownership. Nightly failures must not be ignored just because "PRs are still green."

### 3.4. On-demand execution

Manual runs are used to verify a hotfix on a specific commit or reproduce a failure. Scope inputs must be validated (e.g., `affected`, `full`, `recovery`), along with permissions/branch/ref checks and the risk of running scripts on code from untrusted sources. Manual runs must record the ref SHA, actor, scope, and artifacts; they do not replace mandatory merge gates.

## 4. Designing the test lane matrix before writing CI YAML

Suppose a system has these test groups:

| Lane | Suggested tag/type | Dependencies | Objective |
| --- | --- | --- | --- |
| `unit` | JUnit unit | No Docker | Pure logic, mapping, validation |
| `context-smoke` | Basic Spring context/MockMvc | Test DB if needed | Startup, filters, routes, wiring |
| `db-it` | Repository/JPA/transaction/Flyway | PostgreSQL Testcontainer | SQL, migrations, locking |
| `http-it` | Full MVC/WebFlux + DB + HTTP stub | PostgreSQL + stub | Request-to-effect |
| `messaging-it` | Kafka/Rabbit listener/outbox | Broker + PostgreSQL | Event delivery + committed outcome |
| `cache-it` | Redis + PostgreSQL | Redis + DB | Invalidation/convergence |
| `security-it` | AuthN/AuthZ context | API + DB/IdP stub | No cross-tenant effect |
| `recovery-it` | Crash/retry/idempotency | Multi-container | Duplicates, failures, leases |
| `full-it` | All integration tests | All needed infra | Broad regression |

Lanes are a **way of organizing execution**, not necessarily a one-tag-per-class rule. One test can belong to multiple risk categories; you need clear selectors rather than ad-hoc tag sets that allow tests to fall outside every suite.

### 4.1. Defining a non-skippable baseline

A project should have a small integration smoke set that genuinely crosses boundaries, for example:

- Spring Boot application context starts with migrations and test profiles.
- Successful HTTP API call → PostgreSQL row COMMIT.
- Invalid HTTP request / authorization denied produces no side effects.
- An outbox record is processed by the broker/consumer and DB state changes.
- Redis cache read or invalidation if it is a core capability.

Not every PR always needs to run all of Kafka+Redis if it is very expensive, but if the broker is critical architecture and a change can affect Kafka runtime, baseline/trigger rules must balance that risk.

### 4.2. Test names and tags are two separate axes

A `*IT.java` name can be discovered by Maven Failsafe; `@Tag("messaging")` helps with selection. JUnit `@Tag` will not cause Maven to run a class if it is excluded from the plugin's includes or if the test engine is not configured. Always verify **test discovery** via build logs and XML reports rather than assuming annotations alone suffice.

### 4.3. Do not confuse test size with risk

A small DB test protecting a unique constraint against double payments carries high value. A 30-second Kafka test might only verify low-risk secondary behavior. Weigh invariant criticality, change risk, and execution cost together.

## 5. Change-based selection: file paths are only an initial signal

Suppose a PR modifies:

~~~text
src/main/java/.../order/OrderService.java
src/main/java/.../payment/PaymentClient.java
src/main/resources/db/migration/V12__orders_unique_key.sql
src/test/java/.../OrderRepositoryIT.java
pom.xml
config/application-test.yml
~~~

These files likely impact different groups:

| Change type | Minimum tests to consider |
| --- | --- |
| Markdown/docs only | Unit/IT may skip per policy; required gate still reports decision |
| OrderService.java | Order HTTP + DB + messaging flows |
| PaymentClient.java | Payment HTTP stub + order retry/idempotency |
| Flyway/Liquibase migration | DB migration + repositories + impacted APIs |
| Kafka schema/serializer | Producer/consumer contract + messaging IT |
| Redis cache config | Cache IT + API read paths |
| Security config/filter | Security + protected API flows |
| `pom.xml`/`build.gradle`/wrapper | Broad scope, dependency/build integrity |
| Shared `application.yml`/profile | Context startup + multiple integration modules |
| CI workflow/scripts | Pipeline self-check, discovery, smoke gate |
| Docker/Testcontainers configuration | Container-based suites and readiness |

**Path → risk** can be configured, but indirect dependencies must also be considered. Modifying `common-auth` impacts multiple modules even though the file is not under the `order` directory.

### 5.1. Transitive dependency impact

~~~mermaid
flowchart TB
    A[common-security changed] --> B[order-api]
    A --> C[payment-api]
    A --> D[report-api]
    B --> E[OrderSecurityIT]
    C --> F[PaymentAuthIT]
    D --> G[ReportTenantIT]
~~~

If the change detector only matches `services/order/**`, changing `common-security` can skip all critical regressions. Build a dependency graph (Maven reactor/Gradle projects, source import mapping, service contract dependencies) or route shared code into broad/full trigger rules.

### 5.2. Watch out for renamed/deleted files and merge-base

A change detector must know the exact comparison range:

- PR base SHA and head SHA.
- **Added, modified, deleted, and renamed** paths.
- Merge base when using git diff to avoid missed changes from the target branch.
- Fallback when a shallow checkout lacks the base commit.
- Force pushes and base branch changes.
- Generated code/schemas from a spec file (changing the spec must trigger consumer tests).
- Multiple modules within a single repository.

Do not rely solely on `git diff HEAD~1 HEAD` for multi-commit PRs: it can miss changes from earlier commits. If detection fails due to missing history or API permissions, choose a broad/default-safe scope and record the reason.

### 5.3. Unknown impact must have explicit rules

Example rule:

~~~text
If changed paths unknown         -> FULL or BROAD
If shared config/build changes    -> BROAD
If migration/schema changes       -> DB + API + messaging related
If docs-only and policy allows    -> FAST / SKIP-IT with explicit gate
If tests-only changes             -> run corresponding test suite
Otherwise                         -> affected + baseline smoke
~~~

Store the selector as versioned configuration/logic with its own tests rather than letting an untested regular expression decide the quality of thousands of PRs.

## 6. Risk-based selection must not lose test discovery

A selector might return:

~~~json
{
  "changedPaths": [
    "order/OrderService.java",
    "db/migration/V12__orders_unique_key.sql"
  ],
  "reasonCodes": [
    "ORDER_SERVICE",
    "DATABASE_MIGRATION"
  ],
  "lanes": [
    "unit",
    "context-smoke",
    "db-it",
    "http-it",
    "messaging-it"
  ],
  "fallbackUsed": false
}
~~~

This is the **selection manifest**: evidence of which tests were chosen and why. If the selector picks `db-it` but Maven Failsafe runs 0 classes due to a wrong include pattern, the selection manifest alone is insufficient — you must verify the executed test count.

### 6.1. "Fail closed" rule when selection is untrusted

In a quality context, *fail closed* means if the impact of a change is unknown, **do not silently skip tests**. There are two controlled options:

1. Run a broad/full scope as a fallback.
2. Explicitly fail the selector job, forcing a configuration fix.

Never catch a selector exception, print `lanes=[]`, and let the job succeed.

### 6.2. Guarding against zero-tests green

A test engine or build tool can sometimes report SUCCESS when no tests are discovered, depending on configuration. On any lane expected to run integration tests, require:

- Failsafe/JUnit XML has at least one test case executed or meets the expected lower bound.
- Not all tests are disabled/skipped.
- Test artifacts do not consist solely of empty XMLs.
- The correct plugin/version was invoked, and required profiles/containers are enabled.
- The lane scope in the selection manifest matches actual test classes/tags.

If a lane is allowed to run zero tests due to docs-only changes, it needs `skipReason=DOCS_ONLY_APPROVED` in the manifest and an explicit gate; do not call that "0 tests pass."

### 6.3. A test may be selected in multiple lanes

A context smoke test can run in both PR affected and full nightly; this is intentional. Use unique report paths per lane so one job does not overwrite another job's XML. When aggregating, you can deduplicate by test ID or retain per-run/per-lane records to spot flaky behavior.

## 7. Running by branch: events differ from refs, merge queues differ from PR heads

A pipeline can run on:

- `pull_request`: code from the PR head/merge ref in the CI environment.
- `push` to `main`: commits pushed/merged into the protected branch.
- `merge_group` if using a merge queue: a candidate merge group differs from an individual PR head.
- `push` tag/release: release build, requiring artifact and migration verification.
- `workflow_dispatch`: manual, allowing branch/tag/commit selection per UI/API policy.
- `schedule`: cron typically runs on the repository's default branch (per GitHub Actions semantics); if you need to test a release branch periodically, design for it explicitly.

### 7.1. A green PR head does not guarantee a green merge group

Two independent PRs may modify configs/versions and pass individually, yet fail Flyway migrations or shared bean wiring when combined. A merge queue running on the merge group ref tests a state closer to the actual merge; if required checks are enforced on the merge queue, the workflow must subscribe to the corresponding event and report checks for it.

### 7.2. The main branch must have an owner for failures

PR gates usually block merges; post-merge `main` runs test code already on the branch. If the `main` integration suite fails, you need alerts/channels/owners, triage, and a rollback/revert/hold-release policy. Storing XML with no one acting on it leaves `main` red for extended periods.

### 7.3. Release/hotfix branches

For a hotfix branch, you can select broad smoke + tests for the change + migrations/contracts, with a full suite before release per policy. Do not allow a manual `skipAll=true` parameter to bypass merge/release protection without authorization and auditing.

## 8. Running on a schedule: purposeful nightly and weekly cadences

Scheduled suites are especially useful for:

- Container startup/OS/JDK/DB version compatibility.
- Full integration suites on large repositories that exceed the PR budget.
- Long-running retry, idempotency, and saga recovery scenarios.
- Concurrency races, lease expiration, and graceful shutdown.
- Security scans and auth contract regressions.
- Migrations from old schemas to new schemas.
- Broker/Redis network failure injection.
- Randomized property tests with persisted seeds.

### 8.1. Do not let nightly replace PR gates

If a payment unique constraint is only checked nightly, a PR removing the constraint can be merged and deployed hours before nightly flags the error. Put **critical invariants** in PR smoke or risk-triggered tests, leaving breadth and depth to nightly.

### 8.2. UTC cron and overlap planning

GitHub Actions cron uses UTC, can be delayed during peak load, and runs only against the default branch. Avoid picking local 00:00 without accounting for timezone/DST. If nightly takes 4 hours and runs every 3 hours, runs can overlap and compete for containers; choose `concurrency` and cancellation policies appropriate to the run type. Do not auto-cancel a long-running nightly run when the next run still needs evidence from the previous one.

### 8.3. Scheduled runs must also report zero tests

If a misconfigured nightly `mvn verify` causes Failsafe to discover 0 integration tests, the workflow must not report "all green" as if a full sweep completed. Count JUnit XMLs, check expected modules, and track coverage/selection metrics. You also need to know whether a scheduled run actually triggered or was skipped/delayed by the CI platform.

## 9. Manual dispatch: reproducible without creating a bypass

A manual run is useful when a developer wants to:

- Re-run the exact commit SHA and Testcontainers image versions from a CI failure.
- Run `full-it` on a release candidate.
- Select an intensive lane such as `recovery-it`.
- Check a DB compatibility matrix when upgrading PostgreSQL.
- Run a concurrency scenario with a specific seed.
- Compare retry behavior on a verified ref.

However, manual triggers must record:

~~~text
requestedBy
repository/ref/commitSHA
scope: affected/full/recovery
selection manifest/version
environment profile
image/dependency versions
random seed if applicable
workflow URL / runId
artifact retention/diagnostics
~~~

Inputs must never be interpolated unescaped into shell commands; avoid passing raw untrusted file paths/tags/branches to `eval` or command lines. Validate inputs with enums/regexes and shell quoting; more importantly, **do not let an untrusted fork PR run with production secrets** via a privileged manual workflow.

### 9.1. Execution permissions and environments

Manual runs can attach environment approvals for staging environments with credentials; run tests with least-privilege credentials, ephemeral infrastructure, and test-owned data. When someone wants to re-run a failure from an untrusted PR, prefer an isolated runner and withhold secrets from that code.

### 9.2. A manual rerun does not erase flakiness

If a rerun turns green, keep the first failure's XML/logs and seed/commit; mark the case as intermittent, and investigate Testcontainers readiness, races/fixture isolation, or resource contention. Do not automatically flip a previously failed required gate to success via another run unless policy explicitly permits it.

## 10. GitHub Actions: workflow triggered by four signals

The example below presents **structural concepts**, not a copy-paste workflow ready to run on every repository. Scripts like `ci/select-integration-scope.sh`, Maven profiles, and tags must be implemented and tested by the project itself.

~~~yaml
name: integration-validation

on:
  pull_request:
    branches: [main]
  merge_group:
    types: [checks_requested]
  push:
    branches: [main, release/**]
  schedule:
    - cron: "27 2 * * *"
  workflow_dispatch:
    inputs:
      scope:
        description: Integration test scope
        type: choice
        required: true
        default: full
        options: [affected, full, recovery]

permissions:
  contents: read

concurrency:
  group: integration-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

jobs:
  choose-scope:
    runs-on: ubuntu-latest
    outputs:
      scope: ${{ steps.route.outputs.scope }}
      reason: ${{ steps.route.outputs.reason }}
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Route event and select test scope
        id: route
        shell: bash
        env:
          EVENT_NAME: ${{ github.event_name }}
          MANUAL_SCOPE: ${{ inputs.scope }}
        run: |
          set -euo pipefail
          if [[ "$EVENT_NAME" == "schedule" ||
                "$EVENT_NAME" == "merge_group" ]]; then
            echo "scope=full" >> "$GITHUB_OUTPUT"
            echo "reason=scheduled-or-merge-group" >> "$GITHUB_OUTPUT"
          elif [[ "$EVENT_NAME" == "workflow_dispatch" ]]; then
            case "$MANUAL_SCOPE" in
              affected|full|recovery) ;;
              *) echo "invalid manual scope"; exit 2 ;;
            esac
            echo "scope=$MANUAL_SCOPE" >> "$GITHUB_OUTPUT"
            echo "reason=manual" >> "$GITHUB_OUTPUT"
          elif [[ "$EVENT_NAME" == "push" ]]; then
            echo "scope=full" >> "$GITHUB_OUTPUT"
            echo "reason=protected-branch-push" >> "$GITHUB_OUTPUT"
          else
            echo "scope=affected" >> "$GITHUB_OUTPUT"
            echo "reason=pull-request" >> "$GITHUB_OUTPUT"
          fi

  integration:
    needs: choose-scope
    runs-on: ubuntu-latest
    timeout-minutes: 35
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Run selected integration scope
        env:
          SCOPE: ${{ needs.choose-scope.outputs.scope }}
        shell: bash
        run: |
          set -euo pipefail
          case "$SCOPE" in
            affected) ./mvnw -B -ntp verify -Pci-affected ;;
            full)     ./mvnw -B -ntp verify -Pci-full ;;
            recovery) ./mvnw -B -ntp verify -Pci-recovery ;;
            *) exit 2 ;;
          esac

      - name: Preserve test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: integration-reports-${{ github.run_id }}
          path: |
            **/target/failsafe-reports/**
            **/target/surefire-reports/**
          if-no-files-found: warn
          retention-days: 7
~~~

In this workflow, `$GITHUB_OUTPUT` is the special file provided by GitHub Actions to pass outputs from the `route` step to downstream jobs; `$SCOPE` and `$MANUAL_SCOPE` are environment variables read by the shell. Passing manual inputs via `env` instead of interpolating values directly into the shell script reduces shell injection risk; enum validation is still required. This workflow does not perform impact analysis by itself: the `ci-affected` profile must implement changed-path selection and save the test selection manifest.

### 10.1. Pull request security considerations

Workflows running PR code may execute malicious changes in build scripts or tests; do not supply production secrets to untrusted PRs. Use `permissions: contents: read`, ephemeral test credentials, and test-owned containers. Be especially careful with `pull_request_target`: it executes in the privileged context of the base repository; **do not** check out and execute untrusted PR code in a job with secrets or write permissions without strict sandboxing and risk mitigation.

### 10.2. Checkout depth and impact analysis

`fetch-depth: 0` usually simplifies merge-base diffs but costs network bandwidth. If optimizing with shallow checkouts, fetch the exact provided base/head SHAs and implement a fallback when diff history is missing; never let a missing base turn into "no files changed → skip tests."

### 10.3. Manual run UI must constrain scope to a finite set

`type: choice` inputs help users select valid lanes, but the shell script must still validate the value. Never allow arbitrary raw Maven commands or Docker images to be passed into `eval`. For workflows using sensitive credentials or staging environments, add approvals/least privilege and log the requester.

### 10.4. The YAML file is the trigger mechanism; Maven profiles decide the actual tests

The workflow invokes `-Pci-affected`, `-Pci-full`, and `-Pci-recovery`, but those profiles must be configured in the build. Do not assume the pipeline is correct just because event mapping looks right. Design verification must cover workflow → profile → plugin → JUnit Platform → tests executed → XML.

### 10.5. Always upload reports when tests fail

`if: always()` lets the report upload step run even when the preceding test step fails (provided the job continues), but it does not guarantee artifact availability if the runner is lost, the workflow is cancelled beforehand, or the job never starts. The policy for missing artifacts must be explicit: e.g., **FAIL REPORTING** for `full-it` if XML is absent, rather than relying only on `if-no-files-found: warn` and calling the result a pass.

## 11. Always-on required gate: avoiding skip paths that leave checks pending

Some repositories use branch protection requiring a specific check, such as `integration-gate`. If the workflow triggers only on paths matching `src/**`, a docs-only PR can leave the required check with no result. A safer design is triggering the workflow on every PR, then having an internal router decide whether to run or skip.

~~~mermaid
flowchart TD
    A[PR event] --> B[Always-on selector job]
    B --> C{Impact classification}
    C -->|Critical/unknown| D[Broad integration suite]
    C -->|Known affected| E[Affected + baseline]
    C -->|Docs-only approved| F[Explicit no-IT decision]
    D --> G[Report + discovery check]
    E --> G
    F --> G
    G --> H[Required integration gate]
~~~

The gate must satisfy:

- If selected tests fail → FAIL.
- If a selected lane reports 0 tests contrary to expectation → FAIL.
- If the selector errors or cannot determine impact → run broad or FAIL.
- If a docs-only skip is permitted by policy → SUCCESS with `skipReason`.
- If the job is cancelled or timed out → do not falsely report SUCCESS.
- If a manual/full run is missing critical artifacts → handle per the reporting contract.

### 11.1. Be careful with skipped job semantics

In GitHub Actions, a job with `if: false` can be reported as skipped and interpreted as success in certain contexts; downstream jobs using `needs` by default may also be skipped. To build a reliable gate:

- Make the selector **always run and emit an outcome**.
- Configure the gate explicitly to run even when upstream jobs are skipped, failed, or cancelled as appropriate for the event; use `always()` and inspect `needs.<job>.result` per the exact semantics of your CI version.
- Never treat `skipped` implicitly as "tests passed"; require `reason=DOCS_ONLY_APPROVED` or an explicit policy decision.
- Never try to turn a cancelled run green.
- Before enforcing a required gate, rehearse it on a docs-only PR, unknown path, failing test, missing tests, and cancellation.

An always-running gate pattern can implement this reporting logic:

~~~text
If selector failed       → FAIL
If selected test failed  → FAIL
If selected test missing → FAIL
If approved skip         → PASS_WITH_SKIP_REASON
If selected test passed  → PASS
Else                     → FAIL
~~~

### 11.2. When using reusable workflows

Jobs inside reusable workflows may emit statuses differently from the caller, especially with conditional workflows or jobs. Exact required check/job names must remain stable; renaming a check can cause branch protection to wait forever for the old check name. Workflow changes should be paired with a branch protection/ruleset review.

### 11.3. Merge queues require their own event

If a repository enables merge queues, required checks must be emitted for the merge group ref. Subscribing only to `pull_request` can leave the queue without results even when PR checks are green. Configure `merge_group` and an appropriate scope policy; merge groups typically run broad/full suites to guard against cross-PR interactions.

## 12. Maven Surefire/Failsafe: keep integration tests out of the wrong lane

A common setup:

- Unit tests: `*Test.java`, run by Maven Surefire in the `test` phase.
- Integration tests: `*IT.java`/`IT*.java`, run by Maven Failsafe in the `integration-test` and `verify` phases.

Sample configuration (choose plugin versions from pinned/reviewed project dependency management):

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <version>${failsafe.plugin.version}</version>
      <executions>
        <execution>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
        </execution>
      </executions>
      <configuration>
        <includes>
          <include>**/*IT.java</include>
          <include>**/IT*.java</include>
        </includes>
        <failIfNoTests>true</failIfNoTests>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

The `${failsafe.plugin.version}` property should be defined with a pinned plugin version in `pom.xml` or the parent/plugin management section. This configuration mainly illustrates the lifecycle; a project may add `*ITCase.java`, JUnit tags, parallel test settings, report directories, and profiles.

### 12.1. Why use mvn verify instead of only integration-test?

~~~text
mvn test
  -> Surefire unit tests, does not run Failsafe ITs by default

mvn integration-test
  -> May run integration tests but does not always run
     the Failsafe verify goal to aggregate/fail the build properly

mvn verify
  -> Runs the lifecycle including integration-test and verify,
     proper Failsafe orchestration if configured
~~~

Do not run `mvn integration-test` alone and skip `verify` when using Failsafe, because the `verify` goal is responsible for evaluating test results and failing the build in the proper lifecycle phase. Other Maven plugins may have different semantics; always inspect the project configuration.

### 12.2. Test discovery and profile filters

If the `ci-affected` profile selects `@Tag("db-it")` while all test classes changed their tag, Maven may run 0 tests. Combine `failIfNoTests`, XML test-count checks, and the selection manifest to prevent false-green pipelines. Never pass `-DskipITs` on a gate while assuming the suite still runs; it skips Failsafe integration tests. Avoid `-Dmaven.test.skip=true`, which accidentally skips compiling tests as well.

### 12.3. JUnit Platform tags do not replace test names

~~~java
@Tag("db-it")
class OrderPersistenceIT {

    @Test
    void committedOrderIsVisibleFromAnotherTransaction() {
        // Real PostgreSQL Testcontainer and Spring context.
    }
}
~~~

`@Tag` is metadata for filtering; the runner/plugin must know how to read it. Do not write `OrderPersistenceIT` and forget to configure Failsafe includes; also do not let Surefire and Failsafe accidentally run the same set of classes, lengthening CI and duplicating side effects.

### 12.4. Multi-module Maven

A reactor build has API, persistence, messaging, and common modules. Running `mvn -pl :order-service -am verify` builds required upstream dependencies (`-am`), but **does not guarantee running integration tests of all impacted downstream modules**. The impact selector must select **dependents** when a shared library changes, not just dependencies of the selected module.

## 13. Gradle: separate integrationTest task and verify actual test counts

With Gradle, a project can define a separate `integrationTest` source set and `Test` task:

~~~kotlin
val integrationTest by sourceSets.creating {
    java.srcDir("src/integrationTest/java")
    resources.srcDir("src/integrationTest/resources")
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += output + compileClasspath
}

configurations[integrationTest.implementationConfigurationName]
    .extendsFrom(configurations.testImplementation.get())

tasks.register<Test>("integrationTest") {
    description = "Run integration tests with real dependencies"
    group = LifecycleBasePlugin.VERIFICATION_GROUP
    testClassesDirs = integrationTest.output.classesDirs
    classpath = integrationTest.runtimeClasspath
    useJUnitPlatform()
    shouldRunAfter(tasks.test)
}
~~~

This is an **abbreviated DSL example**: you must configure the Gradle Java plugin, source-set dependencies/runtimeOnly inheritance, version-appropriate imports, Testcontainers engine support, and how `LifecycleBasePlugin` is referenced. Do not treat this fragment as a complete build script. Other Gradle projects may use the JVM Test Suites plugin instead of manual source sets.

### 13.1. Wire into check, while keeping the lane independently runnable

~~~kotlin
tasks.named("check") {
    dependsOn("integrationTest")
}
~~~

When wired into `check`, every `./gradlew check` runs integration tests; if you want lightweight PRs, design an `integrationTestFast`/filtered task or omit the global hook and invoke explicit tasks from CI. Align with policy rather than hooking full IT into `check` while expecting docs-only PRs to stay fast.

### 13.2. No-tests green in Gradle

Gradle's behavior when no tests match depends on the task, test filtering, and Gradle version. When a lane requires tests, check result XMLs/counters and configure version-appropriate failure on no matching tests. Do not rely solely on exit code 0 from an `UP-TO-DATE`/`NO-SOURCE` `Test` task to claim regression verification ran.

### 13.3. Caching, incremental builds, and integration side effects

Gradle build cache and up-to-date checks can skip execution when modeled inputs/outputs appear unchanged; however, integration tests depend on containers, DB state, broker versions, and external dynamics not always fully modeled. For full validation/releases, define when re-runs are mandatory; if caching is used, report `reused result` separately from `executed tests`. Never skip an integration lane due to stale cached artifacts lacking provenance/input hashes.

## 14. Testcontainers on CI: Docker, readiness, and isolation

Even when Maven/Gradle selects the right ITs, tests will fail if the CI runner has no Docker daemon or lacks permission to start containers. Treat integration infrastructure as part of the contract:

~~~text
CI runner
  ├─ Java runtime (JDK/version pinned)
  ├─ Maven/Gradle + dependency cache
  ├─ Docker-compatible runtime
  ├─ PostgreSQL Testcontainer
  ├─ Kafka/Redis Testcontainers
  ├─ WireMock/MockWebServer local stub
  ├─ schema migrations and fixtures
  └─ JUnit XML + bounded diagnostic artifacts
~~~

### 14.1. Readiness differs from container started

`container.isRunning()` or an open port does not prove Flyway migrations completed, Kafka listeners were assigned, or Redis scripts loaded. The startup lane should check appropriate readiness; a test waiting 15s for order `CONFIRMED` cannot recover from a Kafka event missed because the consumer was not yet assigned with `auto.offset.reset=latest`.

### 14.2. Container reuse in CI

Testcontainers reuse can speed up local development, but in isolated CI, reusing containers across unrelated jobs/runs risks leftover data or breaks reproducibility. Do not arbitrarily enable reuse on shared runners; prefer per-run ephemeral resources, scoped schemas/topics/namespaces, and cleanup. With per-class containers, Testcontainers lifecycles must align with the Spring TestContext cache so datasources never point to stopped ports.

### 14.3. What to cache and what not to cache?

You normally cache downloaded Maven/Gradle dependencies and Docker layers (if supported by the runner), but never cache a mutable PostgreSQL data directory or Redis dump from integration tests and call it test isolation. If using a DB seed snapshot, version and sanitize it, rebuild from migrations, and reset properly. Database fixtures must be deterministic, independent of state from prior runs.

### 14.4. CI parallelism is a finite resource

Running 10 matrix jobs, each launching 3 containers, can overload host memory, disk, or CPU, causing timeouts even when logic is sound. Cap parallelism according to Docker resources, group heavy tests, and monitor startup time, CPU, memory, and pool saturation. Optimize test scope, shared immutable image layers, container startup, and fixture isolation rather than just raising `await().atMost(120s)`.

## 15. JUnit XML and reporting: the gate must see tests actually execute

A successful pipeline run should emit information such as:

~~~text
trigger=PR
ref=refs/pull/123/merge
commitSHA=abc123...
selection=affected + baseline
selectionReasons=[ORDER_SERVICE,SCHEMA_MIGRATION]
testsDiscovered=142
testsExecuted=141
testsFailed=0
testsErrored=0
testsSkipped=1
testDuration=3m42s
testReportFiles=7
buildExitCode=0
containerStartup=39s
reportArtifact=integration-it-...
~~~

If `testsDiscovered=0` and the pipeline reports PASS, that is a reporting quality bug. Similarly, if `testsSkipped=141` due to `@Disabled`, you should not declare the full suite passed.

### 15.1. Each lane needs its own report

To support analysis and parallel execution, XML outputs should use a namespace or artifact name containing:

~~~text
runId / module / lane / test-class / test-case
~~~

Avoid having two matrix jobs upload to the exact same artifact path/name and overwrite results. The aggregator must know which job files are present, which jobs failed before emitting XML, and whether all expected modules are accounted for.

### 15.2. JUnit XML alone is not enough for infrastructure

When Testcontainers fails to start because Docker is unavailable, no JUnit test case result may exist; attach sanitized build stdout/stderr, container startup diagnostics, and job status. Never translate missing XML into `testsPassed=0`/`testsFailed=0` and report success.

### 15.3. Meaningful status mapping

- **PASS:** selected tests ran and policy is satisfied.
- **FAIL:** assertion/exception/test-count mismatch.
- **INFRA_FAILURE:** container/Docker/dependency unreadiness.
- **SELECTOR_FAILURE:** unable to determine selection/scope.
- **CANCELLED:** cancelled; does not count as pass.
- **SKIPPED_APPROVED:** has a reason permitted by policy, check still emits a result.
- **FLAKY/RERUN_PASS:** first attempt failed, later passed; triage separately.

This is an internal reporting taxonomy; the CI platform may only expose success/failure/cancelled/skipped, so map accurately without inventing unsupported native statuses.

## 16. Matrix jobs and sharding: run broadly without dropping tests

When an integration suite grows from minutes to tens of minutes, you can partition it:

~~~text
CI integration suite
  shard-0: DB/JPA/schema IT
  shard-1: HTTP/security IT
  shard-2: messaging/outbox IT
  shard-3: cache/recovery IT
~~~

This is not a new trigger condition; it is a way to **execute the selected tests**. Improper sharding can drop classes or run duplicate tests against a shared Kafka topic or DB schema, causing interference.

### 16.1. Build a manifest before sharding

A selector should produce the list of test IDs (or test classes) to run, then partition by historical duration/cost or deterministic hash:

~~~text
selectedClasses = unique(discover(affected + baseline))
assert selectedClasses not empty unless explicit approved skip

for each selectedClass:
    shard = stable_hash(selectedClass) mod shardCount
    assign selectedClass to shard

assert union(shardClasses) == selectedClasses
assert pairwiseIntersections(shardClasses) == empty
~~~

If using JUnit dynamic tests or test templates, the unit of partitioning may differ from classes. Define the granularity and verify that final reports match the manifest rather than relying on hashing alone.

### 16.2. Matrix does not automatically mean isolated resources

Four jobs might use four Docker hosts, yet self-hosted runners or shared remote Kafka/PostgreSQL instances still share resources. Assign distinct `testRunId`/topic/consumerGroup/tenant/schema/key values, or group tests that cannot run concurrently. Each job must clean up and await background workers before releasing resources.

### 16.3. When a shard loses its report

If `shard-2` hits Docker OOM before JUnit runs, the aggregator must not merge the remaining three reports and declare the full suite passed. Verify expected shard count, job results, and expected class/test discovery counts. `0 tests` or "missing report" is an infra/selection failure.

### 16.4. Testcontainers resource budgeting

For example, 8 shards × (PostgreSQL + Kafka + Redis) = 24 containers and multiple JVMs. If the runner only has 8 GB RAM, execution can degrade sharply. Measure p95/p99 startup, DB connections, Kafka bootstrap, and disk utilization; find the optimal parallelism point instead of scaling shards indefinitely.

## 17. Practical CI schedules: purposeful nightly and weekly cadences

| Timing | Priority tests | Why |
| --- | --- | --- |
| Every PR | Affected + baseline smoke | Fast feedback, block regressions |
| Merge queue | Broad integration on merge candidate | Protect against cross-change interactions |
| Push main | Full or broad IT | Catch post-merge issues |
| Nightly UTC | Full IT + retry/idempotency | Drift and paths skipped on PRs |
| Weekly | Multi-JDK/DB/broker versions, failover | Heavy matrices |
| Pre-release | Full + migration + release artifact smoke | Release decision |
| Manual | Affected/full/recovery at specific ref | Hotfix/investigation |

This is a **template**, not a mandatory schedule. Continuous deployment teams may need critical flows on every deploy; low-churn systems may rely more on nightly runs.

### 17.1. Scheduled tests need owners and alerts

If nightly breaks and no one receives an alert, its value is limited. Report:

~~~text
lane=nightly-full-it
ref=main
commitSHA=abc123
startedAt=UTC timestamp
result=FAILED
firstFailedTest=PaymentIdempotencyIT
owner=Payments
evidenceArtifact=...
comparison=passed on previous night
~~~

Group failures by owner/risk; do not spam 200 alerts if a single Kafka startup failure turns 200 tests red. Separate infrastructure outages from functional regressions before deciding remediation.

### 17.2. Do not overlook a missed scheduled run

Cron does not guarantee exact execution times: high platform load, disabled repositories, or misconfiguration can prevent runs. Track "was there a completed nightly for main SHA/day?" and alert on **missed runs**. Having no red alert does not mean the full suite passed.

### 17.3. Prolonged red schedules require policy

If the full suite fails for multiple nights, require an owner/ticket, a remediation deadline, and controlled quarantine if genuinely flaky. A nightly protecting critical invariants should not be ignored in release decisions.

### 17.4. Track duration regressions

Maintain trends for setup time, test count, p50/p95 job duration, container startup, cache hits, and retry rate. If `full-it` grows from 10 → 35 minutes because every class boots a fresh Kafka container, find the bottleneck before cutting coverage.

## 18. Flaky tests: evidence and time-bounded quarantine

Integration tests can become flaky due to:

- Kafka consumer not yet assigned before producer sends.
- Worker writing after `@AfterEach` cleanup.
- Shared topics/Redis keys/tenants across parallel tests.
- `Thread.sleep` instead of bounded polling.
- Container lifecycle misaligned with Spring TestContext cache.
- Uncommitted fixtures or stale JPA persistence contexts.
- Non-deterministic timezones/DST and clock scheduling.
- Overloaded runner Docker CPU/IO.
- Stateful HTTP stubs not properly reset.

These may be test/environment design flaws or real production race bugs. Never label every failure "flaky" to ignore it.

### 18.1. Purposeful re-runs

~~~text
First run FAIL:
  preserve first failure XML/logs/seed/container versions
  re-run failed test once on same SHA with isolated resources
  if rerun PASS:
    mark INTERMITTENT and retain first evidence
    open or update owner triage
  if rerun FAIL:
    repeated failure, required gate remains FAIL
~~~

Some organizations allow a conditional green gate after rerun for known flakes, but this must follow an audited, expiring policy. Never run unlimited retries for "CI green at any cost."

### 18.2. Quarantine is strictly an owned exception

If a flaky test blocks all PRs, it can temporarily move from the PR gate to a nightly quarantine lane with:

- An issue/owner and root-cause hypothesis.
- An expiration/review date.
- The business risk tier the test protects.
- Replacement coverage if the test is critical.
- Selection manifest recording `quarantined=...`.
- Metrics tracking quarantined test count and backlog age.

Never quarantine a test guarding against double-charges without replacement coverage merely to boost throughput.

### 18.3. Do not treat flakiness with longer deadlines

If a Kafka event is missed because a `latest` consumer was not yet assigned, increasing Awaitility from 10 → 60 seconds will not help. If the test transaction has not committed, the worker cannot see the fixture. Fix causal readiness and transactions before raising timeouts.

## 19. Separating infrastructure, test logic, and assertion failures

| Failure class | Example | Action |
| --- | --- | --- |
| Selection failure | Unknown paths/script parser failed | Broad fallback or fail selector |
| Discovery failure | Failsafe 0 tests/wrong profile | Fail gate and fix build |
| Infrastructure startup | Docker unavailable/PostgreSQL not ready | Runner/container diagnosis |
| Environment config | Wrong secret alias/missing profile | Fix configuration |
| Test setup | Listener unassigned/fixture uncommitted | Fix synchronization |
| Functional assertion | Wrong HTTP response or DB invariant | Fix code/transaction |
| Liveness timeout | Job never reaches terminal state | Worker state/retry |
| Security regression | Wrong 403/cross-tenant effect | Fail fast and triage |
| Isolation/cleanup | Residual rows/late writes | Resource lifecycle |
| Reporting failure | Missing XML/diagnostics | Preserve failure, alert |
| CI canceled | Cancel/overlap policy | Do not count as pass |

### 19.1. Preserve evidence by ID

~~~text
OrderConfirmationIT
testRunId=it-X9 tenantId=T orderId=O eventId=E
expected=CONFIRMED lastObserved=RESERVED v2
outbox=DISPATCHED consumerAttempt=2 lastError=PAYMENT_TIMEOUT
providerSuccessfulCharges=0
CI selection=messaging-it reason=ORDER_SERVICE
ref=PR merge SHA abc123
~~~

Never dump raw JWTs, database passwords, full Kafka payloads, access tokens, or PII. The evidence collector must be read-only, bounded, and run before cleanup; if a source is unavailable, record `UNAVAILABLE`.

### 19.2. Reporting errors must not hide assertion failures

If a test fails and artifact upload also fails, the gate must remain FAIL. If tests pass but XML is missing in a full lane that requires reports, the reporting failure can also fail the gate. Never turn missing XML into "no test failures."

### 19.3. Status taxonomy for analytics

Distinguish `FAIL_ASSERTION`, `FAIL_INFRA`, `FAIL_DISCOVERY`, `CANCELED`, `FLAKY_RERUN_PASS`, and `SKIP_APPROVED` in summaries and tickets; do not pretend they are native statuses if the CI platform only supports success/failure/skipped/cancelled.

## 20. Measuring coverage by boundary, not just code coverage %

An integration path:

~~~text
HTTP POST → Spring Security → Service → JDBC/ORM → DB COMMIT
  → Outbox → Kafka → Consumer → Payment HTTP stub
  → Redis projection → HTTP GET
~~~

90% code coverage on `OrderService` does not prove outbox/Kafka/transaction propagation works. An integration coverage map:

| Boundary | Test(s) | PR trigger | Full trigger |
| --- | --- | --- | --- |
| HTTP auth + tenant | `OrderSecurityIT` | Security/order change | Main/nightly |
| API → DB COMMIT | `OrderCreationIT` | Order/shared DB | Main/nightly |
| Flyway migration | `FlywayMigrationIT` | Migration/config | Main/nightly |
| Outbox → Kafka → consumer | `OrderEventIT` | Messaging/order schema | Main/nightly |
| Payment idempotency | `PaymentRetryIT` | Payment client | Main/nightly |
| Redis version/invalidation | `OrderCacheIT` | Cache/read path | Main/nightly |
| Retry/crash recovery | `OutboxRestartIT` | Outbox/retry change | Nightly/weekly |
| Double-charge negative | `PaymentSafetyIT` | Payment/security changes | Main/nightly |

### 20.1. Test count does not replace critical invariants

A thousand trivial tests cannot replace one test preventing double payments. Quality gates must rely on covered critical invariants, test discovery, and outcomes. Test counts help detect lost coverage from filters, not serve as a standalone goal.

### 20.2. When adding a new API or consumer

Feature review asks: "Which file change triggers this integration test?" New code protected only in nightly leaves a risk window before merge/release. Update the risk map and selectors whenever new APIs, events, or schemas are introduced.

### 20.3. The selection map itself needs tests

Write tests for the path-map covering renames, deleted migrations, shared auth libraries, unknown paths, and docs-only changes. Do not let untested YAML/regexes decide whether critical regressions get skipped.

## 21. Treating the test selector as a separate software component

An impact selector can be modeled as a pure function:

~~~text
select(changedPaths, eventType, branch, riskMap)
    -> SelectionManifest {
         lanes,
         reasonCodes,
         fallback,
         commitSha,
         skipDecision
       }
~~~

A minimal selector test suite:

| Changed paths/event | Expected outcome |
| --- | --- |
| `README.md` in PR | Approved skip or baseline per policy |
| `order/OrderService.java` | Order HTTP/DB + baseline |
| `db/migration/V12.sql` | DB migration + impacted flows |
| `schemas/order-event.avsc` | Messaging producer/consumer |
| `security/AuthFilter.java` | Security + impacted API |
| `pom.xml` | Broad/full build/dependency |
| `ci/workflows/integration.yml` | Workflow self-test + smoke |
| `common/ClockProvider.java` | Dependents + time-sensitive IT |
| Rename old path → new path | Rules for both old/new paths |
| Delete shared config | Broad/full |
| No base SHA / diff error | Broad/full or selector failure |
| Multi-commit PR | Base/head diff, not HEAD~1 |
| Main push | Full/broad per policy |
| Merge group | Broad/full on merge candidate |
| Scheduled run | Full, independent of changed paths |
| Manual scope=recovery | Recovery lane, actor/ref recorded |
| Unknown manual input | Fail validation, no eval |

### 21.1. Verify both manifest and XML

Unit testing the selector proves the mapping, while end-to-end CI verification proves Maven/Gradle executed the right classes. For example, a rehearsal PR changing only a migration:

~~~text
selector output: lanes=[db-it,http-it]
JUnit reports: classes include FlywayMigrationIT, OrderRepositoryIT
actual testsExecuted > 0
noUnexpectedSkippedCriticalTests=true
gate=PASS only if all checks meet policy
~~~

If the selector prints "db-it selected" yet the plugin fails to discover `*IT.java`, the gate must still FAIL. This is why **two layers of verification** are needed rather than reading selector output alone.

### 21.2. Generated files and API contracts

Changing OpenAPI/Avro/Protobuf/JSON Schema files may regenerate gitignored code under `generated/**`. A selector watching only the generated directory will miss changes. Rules must recognize the **source contract** and downstream consumers; schema compatibility is a cross-module risk.

### 21.3. Guarding against shell command injection

File names can contain spaces, newlines, and special shell characters. Do not parse `git diff --name-only` with `for file in $(...)` and pass raw paths into shell commands. Use null-delimited output or SCM APIs; validate inputs/risk maps, avoid `eval`, and do not interpolate manual scopes into command strings. In the GitHub Actions snippet, manual scope is passed via an environment variable and enum-checked before use.

### 21.4. A selector may fail-open only by deliberate design

In a quality system, a failing selector that passes with `lanes=[]` is dangerous. You can design a broad/full fallback when diffs are uncertain, or fail the selector and require a fix. If policy allows docs-only skips, that is an explicit approved decision, not "no tests found."

## 22. Git diff: computing PR change scope accurately

On a checkout with sufficient history, the core logic might be:

~~~bash
set -euo pipefail

# BASE_REF points at the fetched, verified PR target branch.
base_sha="$(git merge-base "$BASE_REF" HEAD)"

# NUL-delimited status/path records, handles unusual filenames.
git diff --name-status -z "$base_sha" HEAD \
  > changed-paths.nul
~~~

This is an illustrative fragment for a **CI pipeline**, not a command to execute in this article. The parser must handle `--name-status -z` (renames/copies include both old and new paths) and check git exit codes. A multi-commit PR must compare base/head or the PR merge base per policy, **not** just `HEAD~1`.

### 22.1. Event payloads provide dedicated base/head SHAs

The CI platform may supply PR base/head SHAs or a merge ref. Use the reference matching the question: "Which files changed relative to base?", "What did the merge candidate test produce?", or "Which commits arrived on main push?". Never mix a PR head SHA with a merge-group SHA arbitrarily.

### 22.2. Monorepos require a reverse dependency graph

`mvn -pl :order-service -am verify` builds required upstream modules, but does not automatically run integration tests for **downstream** modules consuming a modified shared library. For a change to `common-security`, look up reverse dependents to select `order-api`, `payment-api`, and `report-api` tests.

### 22.3. Missing diffs cannot be treated as docs-only

Shallow checkouts, force pushes, API rate limits, or missing permissions can prevent retrieving changed files. Policy should be `DIFF_UNAVAILABLE → BROAD` or selector failure. Never catch the exception, return `[]`, and skip tests.

### 22.4. Workflow path filters differ from internal selectors

Workflow path filters suit auxiliary non-required workflows with clear scopes, but for a **required gate**, use path filters only if pending/skipped check semantics are handled. An always-on selector plus an internal selection manifest is usually easier to audit.

## 23. GitLab CI and Jenkins: same policy, different syntax

PR/branch/schedule/manual triggers also exist in GitLab and Jenkins, but syntax, permissions, and skip semantics differ. Do not copy GitHub Actions workflow logic verbatim into GitLab `rules` or Jenkins `when`.

### 23.1. GitLab CI: rules and JUnit reports

Illustrative fragment:

~~~yaml
integration-tests:
  image: eclipse-temurin:21
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "web"'
  script:
    - ./mvnw -B -ntp verify -Pci-full
  artifacts:
    when: always
    reports:
      junit:
        - "**/target/failsafe-reports/TEST-*.xml"
    paths:
      - "**/target/failsafe-reports/"
    expire_in: 7 days
~~~

This is an example of `rules` + `artifacts:reports:junit`, not an affected selector; it runs full on every matched event. `image: eclipse-temurin:21` does not provide a Docker daemon for Testcontainers: the GitLab runner needs a securely configured socket/VM/Docker-in-Docker setup. When using `rules:changes:compare_to`, verify behavior across MR, branch, and scheduled pipelines as well as required statuses.

### 23.2. GitLab manual/source semantics

Scheduled pipelines have `CI_PIPELINE_SOURCE=schedule`; pipelines triggered from the web UI have source `web`; API triggers may use other sources. Do not expose staging/prod secrets to untrusted MR code via protected variables/environments. The selector must record project/ref/SHA and scope.

### 23.3. Jenkins multibranch and cron

An illustrative declarative pipeline:

~~~groovy
pipeline {
  agent { label 'docker-java' }
  triggers { cron('H 2 * * *') }
  parameters {
    choice(name: 'SCOPE',
           choices: ['affected', 'full', 'recovery'])
  }
  stages {
    stage('Integration') {
      steps {
        sh './mvnw -B -ntp verify -Pci-full'
      }
      post {
        always {
          junit allowEmptyResults: false,
                testResults: '**/target/failsafe-reports/TEST-*.xml'
        }
      }
    }
  }
}
~~~

This script intentionally uses the full profile; event-based selection requires adding multibranch SCM hooks, `when { changeRequest() }`/`branch 'main'`, parameters, and trusted script routing. `H` in Jenkins cron spreads schedules by job hash rather than a fixed timezone offset. Agents must have Java, a Docker runtime, and sufficient resources/cleanup.

### 23.4. Platform-agnostic policy is the source of truth

Maintain the policy as a table:

~~~text
PR + order changed        → baseline + order-it
PR + unknown impact       → broad
Protected main push       → full-it
Schedule nightly          → full-it + recovery-it
Manual scope=recovery     → recovery-it
Docs-only approved        → explicit skip report
~~~

Then map it to GitHub `on`/jobs, GitLab `rules`, or Jenkins `when/triggers`. When migrating platforms, syntax changes **must not accidentally alter regression-protection semantics**.

## 24. Readiness/lifecycle control for repeatable CI runs

Integration test preconditions go beyond the runner launching Java:

~~~mermaid
sequenceDiagram
    participant CI as CI job
    participant TC as Testcontainers
    participant DB as PostgreSQL
    participant BR as Kafka
    participant APP as Spring context
    CI->>TC: Start dependencies
    TC->>DB: Wait for JDBC readiness
    TC->>BR: Wait broker ready
    CI->>APP: Start app and migrations
    APP->>DB: Flyway validate/migrate
    APP->>BR: Listener subscribe/assignment
    CI->>APP: Execute test command
    APP->>DB: Commit business record
    CI->>DB: Await committed outcome
    CI->>CI: Publish reports and diagnostics
~~~

### 24.1. Prevent Kafka listeners from receiving events too late

A classic flaky case: the producer sends record E, the broker ACKs, yet the consumer group has not established its partition position. If the consumer uses `auto.offset.reset=latest`, record E can be missed. High CI runner load makes this race more frequent. Tests must wait for a listener assignment/position barrier or use test-owned topics with appropriate earliest semantics, rather than extending business awaits indefinitely.

### 24.2. Do not wrap async fixtures in uncommitted transactions

If a `@Transactional` JUnit method seeds an order and publishes a Kafka record, a consumer in a separate transaction will not see the row until the test commits. By default, test-managed transactions roll back at the end of the test, so the worker never sees the committed fixture. Use `TransactionTemplate` to commit seeds before producing or invoke real APIs. Clean up by test IDs rather than relying on rollback to erase external side effects.

### 24.3. Clocks and timezones on runners

Running scheduler/TTL tests on runners with differing UTC/local settings can alter cron behavior. Business time should use an injected `Clock` and explicit `ZoneId`, while Awaitility deadlines measure monotonic elapsed time. Nightly CI crons also need explicit timezone/UTC config; never sleep waiting for a DST transition.

### 24.4. Parallel runs and cleanup

Jobs and tests should create separate `tenantId`, `topic`, `groupId`, `Redis key`, and `jobId` values. When tests fail, stop/await owned listeners/workers before deleting fixtures; otherwise, late DB writes destabilize subsequent suites. Ensure Spring TestContext caching and Testcontainers lifecycles are compatible.

## 25. Protecting data and permissions in CI pipelines

Pipelines can run code submitted by contributors or forks. This creates risks when test/build code can execute arbitrarily on runners and read environment variables or network resources.

### 25.1. Isolate untrusted PRs from environments with secrets

- PR checks use test-only credentials and disposable databases/containers.
- Never mount production keystores, tokens, or cloud credentials into PR jobs.
- Avoid `pull_request_target` when checking out and executing PR code with elevated tokens.
- Manual runs using staging resources require approval and branch/ref validation.
- CI tokens follow least-privilege permissions.
- Artifact/log outputs must redact PII, JWTs, DB passwords, and signed URLs.
- Self-hosted runners need isolation/cleanup because untrusted code can leave behind state.

### 25.2. Never use production datasources for Testcontainers tests

Tests must receive datasource URLs/usernames/passwords provided by test containers or stubs. `@DynamicPropertySource` or `@ServiceConnection` can configure this appropriately for your Spring Boot/Testcontainers version. If environment variables contain a production DB URL and accidentally override the test profile, tests can mutate out-of-scope data. Add fail-fast guards for hostname/profile/database ownership in CI test config rather than relying solely on `SPRING_PROFILES_ACTIVE=test`.

### 25.3. Supply-chain and version drift

Pin Maven/Gradle plugins and Testcontainers dependency versions, review container image tags/digests per policy, use dependency caches with provenance, and restrict untrusted caches. Nightly version matrices can proactively update images to spot compatibility issues, but never let a PR unexpectedly pull a mutable image and misattribute a regression to code.

### 25.4. The Docker daemon is a privileged resource

Access to the Docker socket typically grants high privileges on the host. Shared CI runners must have appropriate isolation and threat models; do not run untrusted PRs with privileged Docker-in-Docker or host sockets without evaluation. Testcontainers convenience does not automatically solve runner security boundaries.

## 26. Tracking CI cost and optimizing without losing coverage

Metrics to track:

| Metric | Measurement | Risk if mis-optimized |
| --- | --- | --- |
| PR time-to-feedback | From push to final gate | Running too few tests |
| Integration test duration p50/p95 | By module/lane | Relying on mean and ignoring outliers |
| Testcontainers startup | DB/Kafka/Redis ready | Replacing waits with fixed sleeps |
| Flaky rate | First fail then rerun pass | Indefinite quarantine |
| Failure classification | Infra/functional/discovery | Blindly rerunning every failure |
| Tests discovered/executed | Actual counts from XML/runner | 0-tests green |
| Affected selection breadth | Tests chosen / changed modules | Selecting too narrow a scope |
| Runner CPU/RAM/disk | Per shard | Overparallelization |
| Missed scheduled runs | Uncompleted nightlies | Assuming no red = passed |
| Critical invariant coverage | Boundary-to-test map | Focusing only on code coverage % |
| Artifact size/retention | Storage/PII risk | Dumping excessive logs |

### 26.1. Optimize in order

1. Eliminate `Thread.sleep` and unbounded polling.
2. Reuse Spring contexts safely; avoid indiscriminate `@DirtiesContext`.
3. Reuse immutable container/image layers safely; do not reuse mutable DB fixtures carelessly.
4. Separate fast smoke and heavy recovery tests by risk.
5. Use module/impact selection with verified fallbacks.
6. Shard by measured runtime and runner resources.
7. Reduce flakiness caused by readiness/transaction/isolation issues.
8. Only lastly increase runner size/cost when metrics justify it.

### 26.2. Do not cut critical safety tests because they are slow

A 20-second payment idempotency test can matter more than 100 unit tests taking 0.01 seconds each. If that test is slow, optimize fixtures, Testcontainers, or fault injection, or design a smoke safety variant rather than relegating it solely to weekly runs without replacement protection.

### 26.3. Reporting is part of optimization

If rerunning flakes 10 times wastes runner capacity, preserving first-failure evidence accelerates fixing the root cause. If 20 tests fail due to the same PostgreSQL startup issue, `INFRA_FAILURE` classification avoids investigating 20 independent assertions.

## 27. Phased policy rollout — do not enable path skipping on day one

A team currently running all integration tests on every PR can transition to selective CI in phases:

### Phase A — Understand the current system

- Inventory tests by module, source sets, tags, and Failsafe/Gradle discovery.
- Map critical business invariants and dependencies.
- Measure durations, flaky rates, Docker startup, and resource usage.
- Audit JUnit XML and missing-report policies.

### Phase B — Shadow selector

Run the selector on PRs and record the affected-lanes manifest, **while still executing the full suite**. Compare the predicted scope against tests that actually fail and changed code. Use this shadow period to uncover false negatives before narrowing scope.

### Phase C — Affected + baseline with safe fallback

Enable affected scope on PRs once the classifier is trustworthy. Keep the always-on required gate; route unknown/shared/build/schema changes to broad. Keep `main`/nightly full for verification.

### Phase D — Refine metrics and expand

Track cases where the PR lane passes but full `main`/nightly fails. If mismatches stem from missing affected mappings, update policies/tests rather than brushing off real regressions as "nightly flakes." Audit scheduled alert ownership, manual workflow permissions, and release gates.

### 27.1. Prove selector safety with data

You can compute `selection_miss_rate` = regressions detectable in the full suite that were skipped by the PR selector / total detected regressions, noting that metrics must compare runs on matching commits/setups to avoid noise. Any miss on a critical boundary requires triage and rule updates rather than being accepted as normal overhead.

### 27.2. Policy rollback must be simple

If a new selector skips mistakenly, maintain a feature flag to revert temporarily to broad/full PR tests without editing scattered YAML files across services. Store the policy/manifest version with the commit so past failures show which selector rules applied.

## 28. Case study: PR modifying Flyway migration and Kafka event contract

A PR contains these files:

~~~text
src/main/resources/db/migration/V38__order_idempotency.sql
src/main/java/.../OrderOutboxPublisher.java
src/main/resources/schema/order-created.avsc
pom.xml
docs/order-architecture.md
~~~

Product requirement: "Order creation commands with the same idempotency key create only one order; the Kafka consumer reads new events while staying compatible with the old schema; the API returns the correct order ID."

### 28.1. Change-based selection

| File | Rule | Lane |
| --- | --- | --- |
| Flyway migration | `DATABASE_MIGRATION` | DB + HTTP integration |
| Outbox publisher | `OUTBOX_WRITER` | Messaging/outbox |
| Avro schema | `EVENT_CONTRACT` | Producer/consumer compatibility |
| pom.xml | `BUILD_DEPENDENCY_CHANGE` | Broad/full fallback |
| docs | `DOCS` | Must not narrow the selected scope |

If policy treats `pom.xml` as a broad trigger, the final selection is not merely the union of a few tests but **broad/full**. Never let a docs file turn the entire PR into docs-only via "any docs changed → skip" logic.

Manifest:

~~~json
{
  "event": "pull_request",
  "refType": "merge_candidate",
  "changedPaths": 5,
  "reasonCodes": [
    "DATABASE_MIGRATION",
    "OUTBOX_WRITER",
    "EVENT_CONTRACT",
    "BUILD_DEPENDENCY_CHANGE"
  ],
  "scope": "broad",
  "fallback": false,
  "skip": false
}
~~~

### 28.2. Run tests in causal order

1. Build compile/unit, verify XML/discovery.
2. Testcontainers PostgreSQL readiness and real Flyway migrations.
3. Test creating an order with the same idempotency key from two concurrent requests; assert one committed row/outbox intent.
4. Test publishing/consuming the Kafka event with schema compatibility.
5. Test consumer idempotency/redelivery: one business effect even if attempts exceed one.
6. Test HTTP GET/read projection up to the expected version if part of the contract.
7. Stop owned listeners/tasks, clean up fixtures, and upload reports.

Everything does not have to run sequentially; independent tests can be sharded, but shared topics and DB schemas must be isolated.

### 28.3. If a test fails

~~~text
OrderIdempotencyIT
expected one order for (tenant=T,key=K)
actual committed rows=2
outbox events=2
testRunId=X9
lanes=[db-it,http-it,messaging-it]
failureType=ASSERTION
report=target/failsafe-reports/...
~~~

The gate FAILS and retention preserves the first-failure snapshot/trace. Do not carelessly retry the command, inflating counts and obscuring evidence. If failure is due to Docker unavailability, report `INFRA_FAILURE` separately.

### 28.4. If the PR is green but nightly is red

Compare the exact commit SHA and dependency versions. If nightly catches `OrderConsumerCompatibilityIT` that the PR selector skipped, that may be a selection miss: update the impact rule and add the test to PR scope. If nightly runs a different broker version, it may be a compatibility regression requiring a matrix/release policy; do not assume either is simply flaky.

## 29. Testing the CI workflow itself with failure scenarios

A CI workflow is code that can contain bugs. Before enforcing branch protection/rulesets, rehearse in a safe test branch/repository or pipeline simulator:

| Simulated scenario | Expected quality gate |
| --- | --- |
| Policy-approved docs-only PR skip | Gate SUCCESS + SKIPPED_APPROVED reason |
| Java source PR selecting affected tests | Tests actually run, XML non-empty |
| Shared security library change | Broad/dependent security IT |
| Unknown changed path | Broad fallback or selector FAIL |
| Missing base SHA | Selector must not return empty skip |
| Migration change | Flyway/DB IT runs |
| Intentional failing JUnit test | Gate FAIL + report uploaded |
| Exception inside selector | Gate FAIL or broad, no silent pass |
| Failsafe selected 0 tests | Gate FAIL (discovery) |
| Selected ITs all `@Disabled` | Gate per skip policy, not full PASS |
| Docker unavailable | INFRA_FAILURE, not PASS |
| JUnit XML missing | REPORTING_FAILURE per policy |
| One matrix shard missing | Aggregate gate FAIL |
| Manual invalid scope | Validation FAIL before shell |
| Untrusted PR from fork | No production secrets granted |
| Merge group trigger | Required check emitted on merge group ref |
| Scheduled nightly | Full scope independent of changed paths |
| Scheduled run skipped/missed | Monitor/alert, not treated as pass |
| CI cancel mid-test | Not pass, best-effort cleanup |
| Flaky first fail then rerun pass | First failure evidence preserved |
| Artifact upload failed after test failure | Primary failure preserved |

### 29.1. Verify the required check name in branch protection

A ref may require `integration-gate`. After renaming a job or extracting a reusable workflow, branch protection might still point to the old name. Test on docs-only, affected, failing, and merge-group PRs to ensure the required check has the exact name and result. Do not just look at the workflow UI saying "triggered."

### 29.2. Intentional failures must never pass

Test on a rehearsal branch without merging intentional failures to `main`:

~~~text
Selected lane → failing assertion → runner nonzero
    → JUnit XML present
    → upload artifact always()
    → aggregate gate FAIL
    → branch protection blocks merge
~~~

If XML is generated yet the aggregate gate still reports PASS, the policy lacks wiring to the test outcome. If the runner crashes before reporting, the aggregate gate must also FAIL due to missing results.

### 29.3. Testing no-tests discovery

In a sandbox, change a profile/tag so Failsafe discovers 0 classes; the expected gate outcome is FAIL. If the workflow reports "BUILD SUCCESS" without XML, the selector/runner lacks validation. Fix `failIfNoTests`/Gradle fail-on-no-match and count/manifest validation.

## 30. Hands-on exercises

### Exercise 1 — Docs-only PR modifying README

The repository requires check `integration-gate`. The workflow configures `on.pull_request.paths=['src/**']`; docs-only PRs leave the check pending.

**Task:** design an always-on gate and skip reason.  
**Hint:** trigger on all PRs; selector recognizes `DOCS_ONLY_APPROVED`; gate emits a result with reason.

### Exercise 2 — Modifying a common security library

A PR modifies `common/security/AuthFilter.java`. The selector only matches `services/order/**`, skipping order/payment/report security tests.

**Task:** fix the impact map.  
**Hint:** reverse dependency graph, shared config → broad/dependents; regression test the selector.

### Exercise 3 — Multi-commit PR

`git diff HEAD~1 HEAD` sees only README in the latest commit, missing a migration in the first commit.

**Task:** choose diff range and fallback.  
**Hint:** merge-base/base-head SHA; fetch history; unknown → broad/fail.

### Exercise 4 — Failsafe runs 0 tests

The `ci-affected` profile selects tag `db-it`, but all tests renamed the tag.

**Task:** fail the gate before merge.  
**Hint:** `failIfNoTests`, JUnit XML executed counts, selection manifest.

### Exercise 5 — Maven pipeline runs the wrong phase

The team runs `mvn integration-test`; Failsafe tests fail, but the build never runs the `verify` goal.

**Task:** explain the lifecycle and fix the command.  
**Hint:** `mvn verify` with Failsafe `integration-test` and `verify` goals.

### Exercise 6 — Docker unavailable on runner

Unit tests pass, Testcontainers fails startup.

**Task:** classify and select evidence.  
**Hint:** `INFRA_FAILURE`, Docker runtime/readiness, Testcontainers logs, no pass.

### Exercise 7 — Forgotten nightly

No nightly ran for three days, yet with no red emails, the team assumes full regression passed.

**Task:** design a missed-run monitor.  
**Hint:** last completed timestamp/main SHA, schedule owner, alert.

### Exercise 8 — Consumer unassigned before send

Messaging IT is flaky only under heavy CI load.

**Task:** fix readiness and lane selection.  
**Hint:** listener assignment barrier, per-test topic/offset policy, messaging IT on PRs when schemas change and full nightly.

### Exercise 9 — Recovery tag missed

A recovery class has `@Tag("recovery-it")` but its name does not match Failsafe includes.

**Task:** fix build/selector.  
**Hint:** includes/source set, assert actual executed count, profile convention.

### Exercise 10 — Matrix missing one shard

Four-shard suite: shard-3 OOMs before generating XML; the aggregator merges only three shards.

**Task:** design the aggregate gate.  
**Hint:** expected shards/jobs/manifest, missing report = failure.

### Exercise 11 — Manual scope injection

A manual workflow lets users enter `SCOPE` and interpolates it directly into a shell command.

**Task:** mitigate injection risk.  
**Hint:** choice enum, env vars, quoting, case validation, no eval, least privilege.

### Exercise 12 — Untrusted PR needing Testcontainers

A fork contributor edits `pom.xml`; CI wants to run Docker-in-Docker with staging AWS credentials.

**Task:** design the security boundary.  
**Hint:** isolated runner, no staging secrets, minimal token, separate approved environment.

### Exercise 13 — Red main after merge

Individual PR gates passed, then `push main` full IT fails because two merges conflict in Spring configuration.

**Task:** add merge-candidate protection.  
**Hint:** merge queue/`merge_group` check, broad main verification, owner triage.

### Exercise 14 — Quarantining a critical payment test

`PaymentSafetyIT` flakes 1/20 times; the team wants to remove it from all PRs.

**Task:** design a policy that preserves safety coverage.  
**Hint:** deterministic barrier, root cause, replacement coverage, quarantine owner/expiry.

### Exercise 15 — Downstream Maven reactor

`common-event-model` changed. The pipeline only runs `mvn -pl :common-event-model -am verify`.

**Task:** explain dependency direction.  
**Hint:** reverse dependents, impacted consumer contract ITs.

### Exercise 16 — GitLab schedule differs from MR

`rules:changes` triggers only on MRs; scheduled pipelines have no PR-style base diff.

**Task:** build an event matrix.  
**Hint:** `CI_PIPELINE_SOURCE` schedule → full; MR → affected; web → validated scope.

### Exercise 17 — Parallel Testcontainers overload

Increasing the matrix from 3 → 12 shards increases runtime and causes Kafka startup timeouts.

**Task:** analyze metrics and remediate.  
**Hint:** CPU/RAM/disk, bounded parallelism, safe context reuse, and shard balance.

### Exercise 18 — JUnit XML lost on failure

The workflow uploads reports only when the previous test step passes.

**Task:** fix reporting and missing-report policy.  
**Hint:** `if: always()`/`artifacts:when:always`, expected reports; upload error must not hide failure.

### Exercise 19 — Nightly catches a selection miss

Nightly on the same SHA finds an integration regression that did not run on the PR.

**Task:** update risk map and telemetry.  
**Hint:** selector shadow comparison, full vs affected, rule version and owner.

### Exercise 20 — Release candidate gate

A release includes a schema migration, Kafka serializer, and Redis cache logic.

**Task:** select full verification scope before deploy.  
**Hint:** full IT, migration compatibility, consumer contract, cache convergence, no-tests guard, XML/artifacts, approvals.

### Exercise 21 — Renamed branch protection check

The team renames `integration-gate` to `integration-validation`; branch protection still requires the old check.

**Task:** design a migration procedure.  
**Hint:** rehearse check on PR/`merge_group`, update ruleset, and never leave a pending required check.

### Exercise 22 — No nightly does not mean success

The schedule was disabled due to repository inactivity; the pipeline dashboard shows green because it displays last week's successful run.

**Task:** report freshness.  
**Hint:** last run `scheduledAt`/`finishedAt`/SHA, missed-run indicator, owner alerts.

## 31. Review checklist for event-driven CI integration testing

- [ ] Event trigger, selection, execution, and required gate are cleanly separated.
- [ ] PR checks emit results for every gated PR, including docs-only PRs.
- [ ] Docs-only skips carry an approved reason, not a failing selector.
- [ ] Unknown changed paths or diff errors never silently skip tests.
- [ ] PR changed files use accurate base/head/merge-base, not just `HEAD~1`.
- [ ] Renames, deletions, and generated schema/contract changes are classified.
- [ ] Shared libraries and reverse dependents are included in the impact map.
- [ ] Critical invariants have PR protection or clear compensating policies.
- [ ] Baseline smoke suite runs when appropriate, not unit tests alone.
- [ ] `main` pushes have broad/sufficient integration protection.
- [ ] Merge queue/`merge_group` events emit required checks on the right ref.
- [ ] Scheduled cron UTC/timezone/cadence and owners are explicitly defined.
- [ ] Nightly/full suites monitor both failures and missed runs.
- [ ] Weekly compatibility/recovery tests target specific risks.
- [ ] Manual inputs validate enums and record actor/ref/SHA.
- [ ] Manual workflows cannot bypass required gates outside policy.
- [ ] PRs from forks never receive production/staging credentials.
- [ ] CI tokens and runner Docker permissions follow least privilege.
- [ ] Maven Surefire/Failsafe scopes neither overlap nor drop classes.
- [ ] Failsafe `verify` goal runs in the integration lane.
- [ ] Gradle Test tasks/source sets are clear; caching does not mask actual execution.
- [ ] JUnit tags, class naming, and plugin includes align.
- [ ] Discovered/executed/skipped counts are tracked to catch 0-tests green.
- [ ] The selector has unit tests and emits a versioned selection manifest.
- [ ] Sharding union covers all selected classes with no missing shards.
- [ ] JUnit XML/artifact paths are isolated by module/lane/shard/run.
- [ ] Missing reports/shards are classified, never marked PASS.
- [ ] Testcontainers Docker runtime and dependency readiness are verified.
- [ ] PostgreSQL migrations/transactions/fixtures commit properly.
- [ ] Kafka listener assignment/offsets are synchronized before sends when needed.
- [ ] Redis/broker topics/tenant IDs are isolated for parallel tests.
- [ ] Spring TestContext caching and container lifecycles are compatible.
- [ ] Async workers stop/settle before cleanup to prevent late writes.
- [ ] Test failures preserve bounded logs/snapshots with correlation IDs.
- [ ] Diagnostics are redacted with defined retention and permissions.
- [ ] Infra, assertion, and selector failures are distinguished.
- [ ] Reruns preserve first-failure evidence; quarantines have owners and expiry dates.
- [ ] Missed scheduled runs are never ignored when no red alerts fire.
- [ ] Duration and resource metrics are measured before increasing parallelism.
- [ ] New APIs/consumers/schemas trigger updates to the impact map/coverage.
- [ ] Workflow is rehearsed on docs-only, unknown, fail, 0-tests, and cancel cases.
- [ ] Required check names stay stable across workflow/reusable-job changes.
- [ ] Total scope matches the commit and risk being guarded.
- [ ] Gates never turn cancelled/failed/skipped runs into false greens.
- [ ] Release gates review broad/full reports and critical-invariant outcomes.
- [ ] Selectors run in shadow mode tracking misses before reducing coverage.
- [ ] A fast fallback exists to revert to broad/full if the selector skips mistakenly.

## 32. Summary

**Running integration tests at the right time is a quality-gate design problem, not simply adding four triggers to YAML.** Changes must route to the right tests by module and dependency; PR, merge-group, and `main` branches serve distinct purposes; nightly/weekly cadences intentionally fill selection gaps; manual dispatch aids investigation without becoming a bypass.

A reliable pipeline follows: **event → resolve ref/base/head → classify impact/risk → select baseline + affected/full suite → execute JUnit/Spring TestContext/Testcontainers → verify actual test discovery/execution → aggregate JUnit XML + evidence → emit reasoned required gate → cleanup and monitoring**. Every milestone needs an explicit outcome. Unknown changes never skip; selected lanes executing 0 tests never pass; missing reporters or unready containers do not equal business correctness; when a scheduled full suite fails to run, silence is not green.

Start with a PR/main/schedule/manual matrix and a critical-invariant map; put selectors into shadow mode before optimizing; protect least-privilege runners and test-owned data; measure flakiness, startup, resource costs, and selection misses. JUnit XML, CI status, and bounded diagnostics should make clear to the team **which tests actually ran, why they were chosen, which assertions were protected, and whether the results can be trusted**.

The ultimate goal is not the shortest pipeline or the most green checkmarks, but **feedback fast enough for development and reliable enough to block regressions across API, database, messaging, cache, and external dependency boundaries**.
