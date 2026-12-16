# Analyzing Recent Changes Using Diffs, History, and Bisect When Appropriate

Within the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, when a test or pipeline begins failing, the team must pinpoint which change shifted behavior from passing to failing. The most recent commit is a useful starting point, yet it should never be assumed guilty by default. The fault may originate from an earlier change, surface only after a dependency upgrade, or stem from data and environment shifts without any corresponding code commit.

Analyzing recent changes combines three sources: **diffs** to inspect exact modifications, **Git history** to understand timing and relationships across changes, and **git bisect** to locate the first commit introducing the failure when a clear version range and repeatable check exist. Each tool answers a different question; reliable conclusions must be confirmed by regression tests and commit-linked evidence.

## 1. Identifying Exactly What Changed

Before reading diffs, confirm the failure under investigation. Record the failing test ID or job, expected vs. actual outcome, timestamp, commit, environment, data, seed, worker count, and run command. Preserve reports, logs, traces, and artifacts from the first failure. If the failure occurs in only one environment, note both that environment and the environments that passed.

Distinguish three milestones:

- **Last known good:** the most recent commit or artifact verified to pass under comparable conditions.
- **First known bad:** the earliest commit or artifact verified to fail.
- **Suspected change:** a change currently under consideration as a potential cause.

The reliable search range lies between last known good and first known bad. The "latest commit" is only first known bad if prior commits were tested and passed. If the latest pipeline failed while earlier commits were never tested, establish a verified baseline first.

A change can simply make a latent bug easier to trigger—for instance, increasing concurrency so an existing race condition surfaces more often. Distinguish the **triggering change**, the **underlying defect**, and the **detection point**. Diffs typically reveal the trigger; deeper investigation uncovers the underlying defect.

## 2. Preparing Evidence Before Comparing Commits

Collect the same set of metadata for both failing and passing runs:

| Category | Information to Record |
|---|---|
| Source | Commit SHA, branch, tag, working tree state, and submodule revisions |
| Testing | Test ID, suite, command, arguments, expected/actual, retries, and duration |
| Environment | Runner, OS, architecture, runtime, compiler, browser, and package manager |
| Dependencies | Lockfile, image/container digests, service versions, and build artifacts |
| Data | Migrations, fixtures, seeds, namespaces, and initial state |
| Configuration | Feature flags, non-sensitive env vars, timezone, locale, and timeouts |
| CI | Run ID, job ID, shard, workers, timestamps, and report/log links |

Never compare two runs that differ simultaneously in commit, data, config, and runner and then blame source code for everything. When you cannot hold every factor constant, record what changed and verify those factors separately.

If the test is flaky, repeat it on the same commit to estimate failure frequency and verify reproducibility. Never treat a single lucky pass as a good milestone. For load-dependent failures, hold load generation, concurrency, and resources constant across comparisons.

## 3. Using Diffs to Scope Modified Content

Diffs show where two source trees diverge. Start with an overview to gauge scope before reading line by line:

```bash
# Inspect current commit and working tree status
git status --short
git rev-parse HEAD

# Inspect recent commit history
git log --oneline --decorate -n 20

# High-level comparison between verified milestones
git diff --stat <last-good>..<first-bad>
git diff --name-status <last-good>..<first-bad>
```

Next, read diffs along paths exercised by the failing test:

```bash
# View full changes with rename detection
git diff --find-renames <last-good>..<first-bad>

# Focus on a specific area or set of files
git diff <last-good>..<first-bad> -- src/payments/ tests/payments/

# Check for whitespace or patch formatting issues
git diff --check <last-good>..<first-bad>
```

High-value areas to inspect:

- Business logic, boundary conditions, error handling, and operation ordering.
- Tests, fixtures, mocks, assertions, timeouts, and retry configs.
- Direct/transitive dependencies, lockfiles, runtimes, and build tools.
- Schemas, migrations, seeds, sample data, and API contracts.
- CI config, worker counts, sharding, caches, container images, and environment variables.
- Generated files, deployment scripts, file permissions, and path changes.

Do not inspect only files named similarly to the failing test. Changes in shared libraries, schemas, or CI configurations can impact distant modules. Trace dependencies and data flow from the test into the components it invokes.

### 3.1. Read Diffs by Behavioral Impact, Not Line Count

A tiny diff can cause huge behavioral shifts—such as changing `>` to `>=`, altering a default timeout, reordering transactions, or dropping a cleanup step. Conversely, a massive diff from formatting or regenerated code may change zero runtime behavior.

For each suspect change, record:

1. Behavior before and after the change.
2. Execution paths affected by the change.
3. Which tests traverse those paths.
4. Input conditions needed for the fault to manifest.
5. Evidence capable of confirming or refuting the link.

For instance, raising worker count from 2 to 8 may break tests sharing a database. Verify whether those tests contend over the same rows or exhaust the connection pool; seeing a concurrency config diff alone is insufficient to conclude.

### 3.2. Inspecting Specific Files and Individual Commits

Once a commit draws attention, use `git show` to inspect metadata and patch contents:

```bash
git show --stat --oneline <commit>
git show --format=fuller --find-renames <commit>

# History of a specific file
git log --oneline --follow -- src/payments/order-service.ts

# Who last modified specific lines and in which commit
git blame -L 80,130 -- src/payments/order-service.ts
```

`git blame` locates the history of current lines, yet it does not prove the shown commit or author caused the bug. That line may merely detect invalid state created elsewhere; lines may also have been moved, renamed, or touched across multiple commits. Always open the full commit and examine broader context.

## 4. Using Git History to Understand Change Sequences

History reveals the order in which changes landed, which branches introduced them, and how merges relate. Useful commands:

```bash
# Inspect commit graph and branches
git log --oneline --graph --decorate --all -n 40

# Inspect commits touching a given path
git log --oneline --follow -- path/to/file

# Inspect full metadata and patch for a commit
git show --format=fuller <commit>

# Inspect commits within the investigation range
git log --oneline --decorate <last-good>..<first-bad>
```

When reading history, watch for:

- Which commits add logic vs. refactor, format, or update generated files.
- Whether changes were merged from another branch or cherry-picked.
- Subsequent reverts or hotfixes.
- Multiple commits modifying the same contract or editing the same tests.
- Whether commit timestamps align with when CI failures began.
- Whether dependency or config edits landed alongside code changes.

Commit time and failure detection time can be far apart. Scheduled pipelines, caches, partial rollouts, or tests skipped on PRs can allow a defect to sit undetected for days before surfacing.

### 4.1. Checking Non-Code Changes

If application code diffs do not explain the error, widen the search. Inspect lockfiles, Dockerfiles, base images, CI workflows, test scripts, migrations, config variables, secret versions, feature flags, and service versions. An unpinned image tag can point to new contents even with zero repo commits. Dependencies updated outside a lockfile can resolve differently across environments.

Inspect the actual artifact that executed, not just intended config. Record checksums or digests when needed. If the same commit yields different artifacts, investigate build inputs and the build environment before blaming an application commit.

## 5. Establishing a Verifiable Good/Bad Range

Before bisecting, confirm both endpoints:

- The **good** point ran the same test and passed under sufficiently equivalent conditions.
- The **bad** point ran the same test and failed reproducibly.

If only one endpoint is verified, check historical pipeline runs, artifacts, or verified tags. You may rerun historical commits in compatible containers or runners. Never assume a release tag is good just because its name includes "stable"; verify test or artifact evidence.

If the test depends on external schemas, fixtures, or services, verify those versions run across both endpoints. An older commit may fail to build with today's toolchain; in that case, recreate the historical toolchain or mark the commit untestable instead of labeling it bad.

## 6. When to Use `git bisect`

`git bisect` binary-searches commit history to locate the first commit flipping from good to bad. It excels when:

- One good commit and one bad commit are confirmed.
- Many commits lie between them.
- A relatively fast, deterministic check classifies commits reliably.
- Failure behavior is roughly monotonic over the range: once introduced, subsequent commits keep failing under equivalent conditions.

Avoid blind bisection when tests are flaky, external data or services shift unpredictably, bugs require a combination of commits, or intermediate commits fail to build/run. In those situations, narrow down manually, use `git bisect skip` for untestable revisions, or build a reliable reproducer first.

### 6.1. Running Bisect Manually

Suppose `v2.3.0` is known good and `HEAD` is bad:

```bash
# Start bisect session
git bisect start

# Mark bad and good bounds
git bisect bad HEAD
git bisect good v2.3.0
```

Git checks out a midpoint commit. Run the exact reproduction test there:

```bash
npm ci
npm run test:regression -- --runInBand
```

Based on the outcome:

```bash
# If failure reproduces
git bisect bad

# If test passes
git bisect good

# If commit cannot be tested due to missing dependencies/toolchain
git bisect skip
```

Repeat until Git identifies the first bad commit. Save the SHA, commit message, diff, and verification evidence. End the session to restore your working tree:

```bash
git bisect log
git bisect reset
```

`git bisect reset` returns the repository to where you started; before beginning, stash or commit active work and check `git status` to avoid mixing uncommitted edits.

### 6.2. Automating with `git bisect run`

With a reliable reproduction script, let Git test commits automatically:

```bash
git bisect start
git bisect bad HEAD
git bisect good <last-known-good>
git bisect run ./scripts/reproduce-regression.sh
git bisect reset
```

The script must follow `git bisect run` exit code conventions:

- `0`: good commit, test ran and passed.
- `1` through `127`, except `125`: bad commit, test ran and confirmed the failure.
- `125`: untestable commit; Git skips this revision if possible.
- Greater than `128`: aborts due to fatal script error or signal.

Never return a bad exit code when dependency installation fails, services are unready, or runners run out of resources. Those are untestable runs and must return `125` after logging diagnostics. If too many revisions are skipped or untestable, bisect cannot yield a trustworthy answer.

Example shell script skeleton:

```bash
#!/usr/bin/env bash
set -u

# Install dependencies and start test services.
if ! npm ci; then
  echo "Cannot prepare dependencies for this revision" >&2
  exit 125
fi

# Classify as bad only when tests actually run and confirm the target failure.
mkdir -p artifacts
rm -f artifacts/test-report.xml
npm run test:regression -- --runInBand
result=$?

if [ "$result" -eq 0 ]; then
  exit 0
fi

# Distinguish runner/infrastructure errors from assertion failures.
# Adapt this check to your project's test framework and report format.
if [ -f artifacts/test-report.xml ] && grep -q '<failure' artifacts/test-report.xml; then
  exit 1
fi

echo "Test result is inconclusive; inspect artifacts" >&2
exit 125
```

This is an illustrative skeleton; adapt report paths, XML formats, and assertion-vs-infra checks to your project. Test the script's exit codes against at least one known-good commit, one known-bad commit, and one unrunnable revision before trusting it.

## 7. Limitations to Know When Reading Bisect Results

Bisect finds the first commit matching the good/bad predicate you supplied. It does not understand defects, prove causality, or guarantee the identified commit is the root cause.

Common pitfalls skewing bisect:

- **Flaky tests:** the same commit passes and fails sporadically. Repeat runs with predefined classification criteria; if still unstable, do not trust automated binary search.
- **Interacting changes:** one commit sets up conditions and a later commit triggers the fault. Which commit bisect fingers depends on your test predicate and range.
- **Unbuildable intermediate commits:** mark them `skip` when genuinely untestable; never mark them `bad` due to toolchain breakage.
- **External dependencies outside the repo:** the same commit yields different outcomes over time if images, packages, or services are unpinned.
- **Merges and parallel branches:** topological ancestry differs from chronological order. Inspect the commit graph and choose bounds carefully.
- **Non-monotonic failures:** one commit introduces a bug, a later commit masks it, and a third restores it. Binary search may miss the true boundary.

In merge-heavy histories, consider `git bisect --first-parent` to locate the merge commit on the main branch, noting that it answers a different question than bisecting across every ancestor commit. Document your strategy and inspect the diff of the identified commit and adjacent commits.

## 8. Confirming a Suspected Commit Experimentally

When diff, history, or bisect points to a commit, verify it before assigning cause:

1. Run the reproducer on the commit immediately preceding the change and verify it passes.
2. Run the same test on the suspected commit and verify the failure occurs.
3. Hold environment, dependencies, data, seed, command, and worker count constant.
4. Read the diff to explain the exact mechanism leading to failure.
5. Where appropriate, cherry-pick/apply just the suspect change onto the good commit, or revert just that part on the bad commit, to test your prediction.
6. Repeat enough times if timing- or load-sensitive.
7. Run related tests to verify impact matches predicted scope.

If removing just the suspect edit makes the bug vanish and reapplying it brings the bug back under identical conditions, causal evidence is much stronger. Still verify dependency interactions and side effects with concurrent changes.

Distinguish the **first commit that failed the test** from the **verified root cause**. A commit may merely expose a latent wrong assumption—such as raising load and surfacing an existing race in test or product code. Reports should state confidence level and verified scope clearly.

## 9. Choosing Remediation After Finding the Change

You should not always revert the identified commit. Decide based on blast radius, confidence in the cause, and the original goal of the change.

| Situation | Typical Appropriate Action | Required Evidence |
|---|---|---|
| Change introduces regression and is not needed | Controlled revert, then run regression | Tests pass after revert and fail before revert |
| Change is needed but implementation is flawed | Fix the logic or configuration | Test fails before fix and passes after fix |
| Change exposed a pre-existing defect | Fix underlying defect; keep triggering change if valid | Proof of triggering condition and regression test covering defect |
| New dependency is incompatible | Pin/adjust version or update integration | Verified across old and new versions with contract/regression tests |
| Test or fixture is wrong | Fix test, data, or isolation level | Proof product behavior is correct and test matches requirements |
| Purely infrastructure failure | Fix runner, quota, service, or ops config | Infra logs/metrics and post-fix verification run |

On shared branches, prefer `git revert` to create an explicit reversal commit with clean history. Avoid rewriting history with reset or force-push unless governed by special team workflow. If part of a large commit is valid while another part broke, ship a focused, tested, reviewed fix instead of reverting the whole commit blindly.

## 10. Writing a Regression Test from Findings

After pinpointing the fault, add a regression test at the right layer:

- Unit test if the bug lives in pure logic and reproduces in isolation.
- Component or integration test if the fault occurs at component boundaries.
- Contract test if API/schema or protocol edits caused incompatibility.
- End-to-end test if the bug lives in a critical user journey unverifiable at lower layers.
- Environment/CI test if the cause stems from runner config, dependencies, or sharding.

The new test must fail before the fix and pass after the fix under documented conditions. Avoid writing tests coupled solely to current implementation details without validating requirements. For flaky bugs, execute multiple trials and track before/after failure rates; one passing run does not prove stability.

When failures depend on concurrency, write tests with explicit synchronization, barriers, or reproducible load. Avoid long `sleep` calls hoping a race occurs. For time-dependent bugs, use mock clocks or controllable time providers.

## 11. Complete Investigation Workflow Example

Suppose integration test `create_refund` begins failing after recent updates. The team proceeds:

1. Preserve reports and confirm the failure on commit `B` in CI; the test receives HTTP 409 instead of 201.
2. Locate the most recent passing pipeline on commit `A`; rerun `A` and `B` with identical containers, seed, and command to confirm the boundary.
3. Run `git diff --stat A..B` and `git diff A..B -- src/refunds tests/refunds` to scope changes.
4. Read commit history in the range; notice a commit altering order-status validation ordering and a migration.
5. Run bisect using a stable reproducer, pinpointing commit `C` as the first failing commit.
6. Inspect `C`'s patch; find status validation runs before the transaction commits along one processing branch.
7. Write a regression test reproducing that exact race state; confirm it fails on `C` and passes on the fix.
8. Run the integration suite, relevant full regression suite, and CI across required environments; attach reports to the fix commit.

This is an illustrative example. In real investigations, draw conclusions only when logs, traces, tests, and diffs all support the same mechanism. If bisect fingers commit `C` yet experiments fail to show `C` caused the error, keep investigating rather than stopping at a commit hash.

## 12. Change Analysis Documentation Template

Use this template in defects or test reports:

```markdown
## Failure Scope
- Run ID / CI job:
- Test ID / module / shard:
- Environment:
- Expected / actual:
- Reproduction rate:

## Verified Milestones
- Last known good commit/artifact:
- First known bad commit/artifact:
- Conditions held constant:

## History and Diff Analysis
- Commits in range:
- Relevant files/changes:
- Plausible failure mechanism:
- Non-code changes inspected:

## Bisect (if applicable)
- Good/bad range:
- Reproduction command:
- Good/bad/skip criteria:
- Identified commit:
- Bisect log:

## Cause Verification
- Before/after experiments:
- Supporting evidence:
- Refuted hypotheses:
- Remaining limitations:

## Remediation and Regression
- Revert or fix:
- Regression test:
- Post-fix CI results:
- Artifacts/reports:
```

This template clarifies how the commit was located, which conditions were controlled, and what remains hypothetical. If bisect was skipped, document why—e.g., short commit range or unstable reproducer.

## 13. Things to Avoid

- Do not assume the latest commit is guilty simply because it is closest to detection time.
- Do not use `git blame` to assign blame or treat the line's author as the cause of the defect.
- Do not bisect flaky tests without defined classification rules and trial counts.
- Do not treat toolchain build errors as regression test failures.
- Do not change multiple conditions simultaneously and credit one change for fixing the bug.
- Do not ignore lockfiles, images, CI configs, migrations, or data just because app code diffs look small.
- Do not discard initial reports or keep only final retry results.
- Do not close a defect merely because a suspect commit was reverted; verify tests pass on the new artifact.
- Do not force-push or rewrite shared branch history when `git revert` solves the issue safely.

## 14. Checklist Before Concluding a Commit Caused the Failure

- [ ] Evidence exists for last known good and first known bad under comparable conditions.
- [ ] Run ID, commit, test ID, environment, data, seed, and command preserved.
- [ ] Reviewed overview diffs and relevant file diffs, including dependencies/config/CI.
- [ ] Reviewed commit history, merges, reverts, and related dependency updates.
- [ ] Distinguished triggering commit, underlying defect, and detection point.
- [ ] If bisecting, check was deterministic and good/bad/skip exit codes matched conventions.
- [ ] Identified commit was re-tested or confirmed via independent experiment.
- [ ] Alternative hypotheses and confounders were considered.
- [ ] Cause is stated accurately to the level of evidence, noting limitations.
- [ ] Fix or revert includes a regression test failing before and passing after the fix.
- [ ] CI reran on required environments with reports linked to the fix commit.
- [ ] Logs, bisect logs, diffs, and artifacts retained for traceability.

Diffs reveal what changed, Git history supplies context, and bisect narrows down the first commit flipping a test's outcome. Output from these tools provides structured leads; only when corroborated by controlled reproduction, related evidence, and regression tests does the team have solid footing to conclude and resolve the defect reliably.
