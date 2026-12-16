# Minimizing, Classifying, and Storing Failure-Inducing Inputs

## Objectives and Scope

Fuzzing generates diverse inputs to uncover defects that fixed test suites may miss. When an input makes the system crash, hang, violate an assertion, or return wrong results, the team must preserve enough evidence to reproduce and investigate it. Initial inputs are often huge or complex: deeply nested JSON structures, long byte streams, files with thousands of records, or multi-step stateful operation sequences. Saving only the error message without the input and runtime environment can render the bug irreproducible. Saving the raw input without minimizing it makes reading, debugging, and writing regression tests unnecessarily costly.

Minimizing failure-inducing inputs (test case minimization or shrinking) finds a smaller input that still reproduces the same failure or failing condition. Failure classification determines which category an observed phenomenon belongs to and whether it likely stems from the product, test harness, fuzzing tool, or environment. Failure preservation ensures raw data, minimal data, metadata, and reproduction recipes are retained for investigation, sharing, and regression testing.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson focuses on handling notable cases after fuzzing discovers them: preserving the raw input before modifying anything, confirming stable reproduction, shrinking systematically, classifying from evidence, deduplicating sensibly, and adding valuable cases to the corpus. An input counts as a confirmed counterexample only when the team can reproduce the behavior and distinguish it from environment or harness defects. Shrinking must preserve the failure condition under investigation; a smaller input that triggers a different bug is not an equivalent minimization.

After this lesson, learners will be able to:

- Explain why raw fuzz inputs must be preserved before shrinking.
- Distinguish crashes, hangs, timeouts, assertion failures, semantic failures, and harness errors.
- Define a clear failure predicate to steer shrinking.
- Minimize byte, text, grammar-structured, and action-sequence inputs.
- Apply delta debugging, hierarchical reduction, and grammar-aware shrinking.
- Distinguish stably reproducible defects from flaky defects.
- Preserve failure type, stack trace, or failing property during shrinking.
- Detect when a shrinker alters trigger conditions or produces a different bug.
- Classify and group failures by signature, root cause, and impact.
- Store raw inputs, minimized inputs, seeds, versions, configs, and evidence.
- Manage corpora, deduplication, and regression tests.
- Protect sensitive data inside inputs and artifacts.
- Design a triage workflow traceable from failure to test case and requirement.

## 1. Why Minimize and Store Failure-Inducing Inputs?

A fuzz run can generate megabyte-sized inputs or long operation sequences. Error messages usually reveal only where the program stopped, not the minimal data that triggered the bug. Minimization turns an unreadable artifact into an understandable, reproducible example.

For example, suppose a parser crashes on a 20,000-line CSV file. The original input might contain:

- Many unrelated valid lines.
- Several optional fields.
- Delimiters and escape characters.
- One malformed data row.
- Complex headers.
- An invalid encoding byte sequence.

After shrinking, the team may discover that just a single-column header and one line with an unclosed quote suffice to make the parser access memory out of bounds. The minimal example helps developers diagnose the root cause faster and build cleaner regression tests.

### 1.1. Benefits of Minimization

- **Easier to understand:** strips away noise to expose the triggering structure.
- **Faster reproduction:** small inputs usually run faster with fewer environmental dependencies.
- **More efficient debugging:** reduces branches and states to trace.
- **Clearer regression tests:** small tests are easy to review, maintain, and run in CI.
- **More accurate classification:** helps separate multiple bugs hidden inside one large input.
- **Safer sharing:** lets teams drop unrelated sensitive data after preserving the original per policy.

### 1.2. Why Never Discard the Raw Original?

A minimized version may omit surrounding context present in the original. Meanwhile, the raw input is exact proof of what fuzzing generated. Keeping only the shrunk version means:

- You cannot audit the shrinking process.
- You may lose track of a second defect within the same input.
- You cannot recreate the original fuzz run outcome.
- It is harder to verify whether the seed or generator built the data properly.
- Special bytes or metadata in the original file may be lost.

Therefore, save the raw input first, then store the minimized version as a separate artifact. Never overwrite the raw input.

### 1.3. Three Artifacts to Distinguish

| Artifact | Content | Purpose |
|---|---|---|
| Raw failure input | Exact input generated by fuzzing | Initial evidence and exact recreation |
| Minimized input | Reduced input still satisfying the failure predicate | Debugging, review, and regression |
| Regression fixture | Managed input retained for long-term execution | Preventing bug recurrence |

All three artifacts may be identical if the initial input was already minimal. Still, they serve distinct roles and lifecycles, requiring clear IDs and links.

## 2. Confirming the Failure Before Shrinking

Never run a shrinker immediately upon seeing a failed test. First verify that the phenomenon is real, reproducible, and tied to the input.

### 2.1. Distinguishing Failures from Expected Outcomes

An invalid input causing an API to return HTTP 400 per contract is a successful negative test, not a crash. A parser rejecting a malformed file with a controlled error message is likewise not a failure if requirements specify that behavior.

Check the oracle:

- Did an unexpected crash occur?
- Did the process exit abnormally?
- Did a timeout exceed the SLA?
- Was an assertion or invariant violated?
- Was data corrupted or lost?
- Did unwanted side effects occur?
- Did the response contradict requirements?

Do not treat every non-zero exit code or exception as a product bug.

### 2.2. Re-Running the Original Input

Before shrinking:

1. Copy the raw input to immutable storage.
2. Save the exact command or test harness used to run it.
3. Record seed, build version, and configuration.
4. Re-run the exact input under equivalent conditions.
5. Record outcome, duration, exit code, stack trace, and logs.
6. Verify whether the failure reproduces consistently.

If the failure does not reproduce, mark it flaky or unconfirmed. Never declare an input confirmed solely from a single failing run.

### 2.3. Confirmation Run Counts

Iteration counts depend on stability and execution cost. You might run a fixed number of trials—say, 5 to 10 times for probabilistic bugs—though that is only an illustrative baseline. For race conditions, test varied schedules or raise trigger odds using appropriate instrumentation.

Record:

- Total runs.
- Failure count.
- Reproduction rate.
- Time to failure.
- Seed or event schedule.
- Environment and load.
- Whether sanitizers or debug builds are required.

A failure happening 2/10 times needs different handling from one happening 10/10 times. Never apply one arbitrary threshold to conclude across all bug classes.

### 2.4. Identifying Input State and Environmental Factors

Some bugs depend on state beyond the input itself:

- Database or cache data left from earlier runs.
- Environment variables.
- Feature flag configurations.
- Locale and timezone.
- File or directory ordering.
- CPU load, memory pressure, or thread scheduling.
- Dependency versions.
- External services.
- Access permissions and user identity.

Without fixing or recording these factors, a shrinker can yield inconsistent results. An input may fail in environment A while passing in environment B.

## 3. Classifying Failure Phenomena

Classification steers shrinking strategy and triage priority. Distinguish observed symptoms from root causes: a crash is a symptom, while the root cause may be out-of-bounds access, use-after-free, null dereference, or bad data handling.

### 3.1. Crash

A crash means a process or component stops abnormally:

- Segmentation fault or access violation.
- Abort from an internal assertion.
- Unhandled exception.
- Runtime panic.
- Process killed by the operating system.

Evidence should include exit code, signal or exception type, stack trace, sanitizer report, and raw input.

Do not lump all crashes into one group. Two crashes with identical exit codes can have unrelated root causes; conversely, one memory bug can surface with varied stack traces depending on the build.

### 3.2. Hang and Timeout

A hang means the system stops making progress under defined conditions. A timeout means an observation limit was exceeded.

Possible causes:

- Infinite loop.
- Deadlock.
- Lock waiting.
- Unbounded retries.
- Excessive recursion depth.
- Algorithms with sudden complexity spikes.
- Waiting on unresponsive I/O or dependencies.

Separate test runner timeouts from product-defined timeouts. Shrinking hangs is slower than shrinking crashes because every trial takes time; enforce controlled timeouts and collect stack or thread dumps where possible.

### 3.3. Assertion or Invariant Failure

An expected condition was violated:

- Negative balance.
- Debit and credit totals out of balance.
- Wrong post-processing item count.
- Invalid state reached.
- Same entity appearing twice.
- Broken model invariant.

Assertion failures can originate from product assertions, test assertions, or harness oracles. Always record the assertion source so test bugs are not mistaken for product bugs.

### 3.4. Semantic Failure

A semantic failure means the system runs normally yet returns wrong results:

- Parses successfully yet drops fields.
- Computes wrong totals.
- Grants wrong permissions.
- Skips records.
- Makes invalid state transitions.
- Writes incorrect data.
- Responds contrary to requirements.

This category is easily missed if the fuzz harness treats only crashes as failures. Detecting it requires oracles, invariants, or metamorphic relations.

### 3.5. Resource Exhaustion

An input triggers excessive resource usage:

- Memory exhaustion.
- CPU spikes.
- Stack overflow.
- File descriptor leaks.
- Disk exhaustion.
- Unbounded queue growth.
- Oversized allocations.

Not all high resource usage is a bug. Check against limits, SLAs, input sizes, and environment. Record peak memory, CPU time, wall-clock time, and configured limits.

### 3.6. Harness, Generator, or Environment Errors

Examples:

- Generator emits structure violating what the harness expects.
- Harness decodes output incorrectly.
- Test timeout set too low.
- Missing fixture.
- Disconnected dependency.
- Runner container or host out of disk space.
- Sanitizer runtime failure.
- Misconfigured fuzzing tool.

Log these cases without automatically filing product defects. Without proper classification, the corpus gets polluted with harness-failing inputs.

### 3.7. Initial Classification Table

| Failure Class | Symptoms | Evidence to Preserve |
|---|---|---|
| Crash | Process stops abnormally | Exit code, signal, stack, raw input |
| Hang | No progress | Timeout, thread dump, trace |
| Assertion | Condition violated | Assertion ID, actual/expected |
| Semantic | Wrong output or state | Input, output, oracle, state diff |
| Resource | Exceeded resource bounds | CPU, memory, time, limit |
| Harness | Runner or generator error | Harness logs, config, version |
| Environment | Dependency or host failure | Environment snapshot, service logs |
| Flaky | Fails inconsistently | Reproduction rate, seed, schedule |

## 4. Failure Predicate: The Condition Preserved During Shrinking

A shrinker must know whether a smaller candidate still reproduces the failure. This condition is called the failure predicate or interestingness test.

### 4.1. Overly Broad Predicates

Suppose the original input causes a use-after-free. If the predicate checks only whether the process crashes, the shrinker might find a smaller input causing a null dereference. The new input still crashes, yet it no longer represents the original bug under investigation.

That smaller bug may be valuable on its own, yet it must not replace evidence of the original failure.

### 4.2. Overly Narrow Predicates

If the predicate requires a line-by-line identical stack trace, shifting memory addresses or build symbols can reject valid smaller candidates. Overly narrow predicates stop the shrinker from finding smaller inputs even when the bug still reproduces.

Choose stable signals:

- Crash class or sanitizer category.
- Relevant function or module.
- Assertion ID.
- Specific error code.
- Observed faulty property.
- A combined set of conditions.

### 4.3. Multi-Level Predicates

Three levels can be defined:

1. **Reproduction predicate:** confirms the primary failure phenomenon occurs.
2. **Same-failure-class predicate:** confirms the error category still matches the original failure.
3. **Same-cause or same-location predicate:** confirms the bug remains in the specific code region or condition.

Initially use reproduction and same-class predicates. Once root cause is clearer, tighten with more specific signals. Save raw results so reviewers understand the shrinking criteria.

### 4.4. Example Crash Predicate

~~~text
interesting(input):
    result = run_target(input, timeout=2 seconds)
    return (
        result.exit_kind == CRASH
        AND result.sanitizer == "heap-buffer-overflow"
        AND result.stack_contains("parse_record")
    )
~~~

Illustrative example only. In practice, stack functions may be inlined or renamed across builds; pick signatures appropriate for your toolchain and version.

### 4.5. Example Semantic Failure Predicate

~~~text
interesting(input):
    actual = run_target(input)
    expected = reference_model(input)
    return actual.status == "SUCCESS"
        AND actual.total != expected.total
~~~

Oracles must be independent and sound. If the reference model shares the same implementation or formula bug, the predicate will miss failures.

### 4.6. Example Hang Predicate

~~~text
interesting(input):
    result = run_target(input, timeout=5 seconds)
    return result.timed_out
        AND result.target_process_alive
~~~

Distinguish a hung process from a runner blocked reading output due to pipes or harness bugs. Thread dumps or heartbeats may be required for confirmation.

## 5. Input Minimization Techniques

Choose techniques suited to the data representation. Not every input can be shrunk by deleting random bytes.

### 5.1. Byte-Level Reduction

For byte inputs, try:

- Deleting a slice of bytes.
- Deleting a single byte.
- Replacing bytes with `0`.
- Replacing bytes with repeated values.
- Reducing buffer lengths.
- Dropping block counts.
- Shortening payload segments.

This works well for binary parsers or simple protocols. For complex formats, deleting bytes breaks syntax and makes the failure predicate false.

### 5.2. Delta Debugging

Delta debugging shrinks inputs by splitting them into parts and trying to drop each part. A common algorithm is `ddmin`:

1. Split input into `n` chunks.
2. Try removing each chunk.
3. If removing a chunk preserves the failure, keep the smaller input.
4. If no single chunk can be removed, increase `n` to split finer.
5. Repeat until no further reduction is possible under the strategy.

For example, a 64-operation list can be split into halves to quickly drop unneeded operations while keeping the bug.

Delta debugging does not guarantee finding the global minimum. Results depend on trial order, chunk boundaries, and the predicate.

### 5.3. Hierarchical Reduction

For hierarchical data such as JSON, XML, ASTs, or object graphs, reduce top-down:

- Remove optional fields.
- Remove array elements.
- Remove child objects.
- Reduce node counts.
- Reduce nesting depth.
- Shorten string values.
- Reduce field counts or sizes.

Maintain valid structure if the bug only appears on valid inputs. If testing how a parser handles malformed data, schema validity is unnecessary; preserve the specific parser error class instead.

### 5.4. Grammar-Aware Shrinking

For grammar-defined inputs, shrinkers understand syntactic units:

- Tokens.
- Expressions.
- Statements.
- AST nodes.
- Schema fields.
- Protocol segments.

For example, an expression:

~~~text
((a + b) * (c - d)) / e
~~~

can be reduced to:

~~~text
a / e
~~~

or subexpressions can be replaced with constants if the grammar permits. This preserves valid syntax much better than deleting arbitrary bytes.

However, if the bug lies in parsing malformed input, a grammar-aware shrinker producing only valid syntax will lose the bug. Two parallel strategies may be needed: one keeping valid grammar, one keeping malformed traits.

### 5.5. Value Shrinking

Shrink data values:

- Integers toward `0` or small bounds.
- Negative integers toward `-1` or `0`.
- Strings toward shorter lengths.
- Arrays toward fewer elements.
- Timestamps toward simpler dates.
- Structural depth toward shallower levels.
- Enums toward defaults if the failure remains.

Never assume smaller values are semantically simpler. For overflows, large values may be mandatory; the shrinker must preserve the triggering threshold.

### 5.6. Sequence Shrinking

For stateful fuzzing, the input is an operation sequence. You can:

- Delete a single operation.
- Delete a contiguous slice.
- Shorten the sequence.
- Replace an operation with a no-op.
- Shrink operation parameters.
- Simplify initial state.
- Drop unneeded setup steps.

Preserve preconditions of remaining operations. If removing account creation causes a later transfer to fail because the account does not exist, that new error is not the original bug.

## 6. Semantics-Preserving Minimization

Minimizing an input is not just reducing byte count. The goal is preserving the triggering condition and required constraints.

### 6.1. Preserving Structure

For JSON, require shrunk candidates to remain parseable. For XML, keep tags balanced. For protocols, keep headers and length fields consistent. For ASTs, keep trees syntactically valid.

If the defect resides in malformed-input parsing, the predicate must ensure candidates remain within the relevant malformed class. Never turn a malformed input triggering a buffer overflow into a valid file failing ordinary validation.

### 6.2. Preserving Data Relationships

Suppose the input satisfies:

- `total = subtotal - discount`.
- `start_date <= end_date`.
- `item_count` matches element count.
- `length` field equals payload length.
- IDs reference existing graph nodes.

If those relationships are preconditions for the bug, the shrinker must update dependent fields after each reduction. Conversely, if the bug stems specifically from a mismatched `length` field, never auto-fix it.

### 6.3. Preserving State

For an operation sequence:

- Create account.
- Deposit funds.
- Lock account.
- Withdraw funds.
- Unlock account.

If the failure happens when withdrawing while locked, the shrinker must preserve the `LOCKED` state at the withdrawal step. Dropping the lock operation breaks the trigger.

A state model can verify that candidates still reach the required state before invoking the product.

### 6.4. Preserving Environment and Configuration

A bug may occur only when:

- A feature flag is enabled.
- A specific locale is set.
- A low memory limit applies.
- High thread counts are active.
- Sanitizers are enabled.
- A specific dependency version is installed.
- A specific database state exists.

Minimized inputs must remain paired with that configuration. Never shrink by changing the environment until the bug disappears, or claim a minimal input under altered conditions.

## 7. Controlled Shrinking Workflow

### 7.1. Preparation

Before running the shrinker:

- Save the raw input immutably.
- Compute and store its checksum or hash.
- Save seed and command.
- Save target build and configuration.
- Confirm the failure predicate.
- Set per-trial timeout and resource budgets.
- Choose shrinking strategies matching the format.

### 7.2. Executing Reduction

Each candidate should:

1. Be derived from the current best input via a deterministic reduction step.
2. Pass structural or precondition checks if required.
3. Run against the target with a timeout.
4. Be evaluated by the failure predicate.
5. Be accepted if the predicate still holds.
6. Be discarded if the predicate fails, moving on to another reduction step.
7. Be logged with attempt count, duration, and result.

Never edit candidates manually without recording changes. If manual edits follow automated shrinking, store them as a new artifact with documented differences.

### 7.3. When to Stop?

Stop when:

- No remaining reduction preserves the predicate.
- Time or trial count budget is reached.
- Practical minimum size is achieved.
- Candidate is small enough to understand and write a regression test.
- The shrinker stops making progress.

Report status explicitly:

- **1-minimal under strategy:** no single reduction unit can be removed while keeping the predicate.
- **Locally minimal:** no reduction found within tried transformation operators.
- **Budget exhausted:** budget ran out before reaching minimality.
- **Not shrinkable:** no suitable reduction operators or unsupported structure.

Never claim a candidate is globally minimal unless the algorithm formally proves global optimality.

### 7.4. Post-Shrink Verification

Once a minimized input is obtained:

- Re-run multiple times under the exact confirmation conditions.
- Compare its failure signature against the raw input.
- Verify the failure class matches.
- Verify no harness errors occurred.
- Ensure the candidate depends on no temporary artifacts.
- Save an independent reproduction command.

If the raw input triggers bug A while the minimized input triggers bug B, preserve both and classify them separately.

## 8. Classifying Failures by Signature and Root Cause

Once you have a small input, refine classification to avoid duplicates and misgrouped defects.

### 8.1. Failure Signatures

A signature can combine:

- Failure class.
- Signal or exception type.
- Sanitizer category.
- Stable stack frames.
- Assertion ID.
- Module or function.
- Error code.
- Violated state invariant.
- Normalized log excerpt.

Example:

~~~text
ASAN: heap-buffer-overflow
module: csv_parser
function: parse_field
build: parser-v4
~~~

Do not use raw stack traces containing memory addresses as deduplication keys, since addresses shift across runs.

### 8.2. Separating Symptoms from Root Causes

Maintain two distinct fields:

- **Symptom:** observed effect such as crash, timeout, or wrong output.
- **Root cause:** confirmed cause such as out-of-bounds read, race condition, or wrong formula.

Upon initial discovery, root cause is usually `Unknown`. Never assign root cause solely from an exception name.

### 8.3. Deduplication

Merge failures only with evidence they share one defect:

- Same stable failure signature.
- Same code region or assertion.
- Same trigger condition.
- Same confirmed root cause after investigation.

Never merge solely by matching exit code or test name. Two inputs can trigger two independent bugs that both crash the process.

### 8.4. Retaining Valuable Variants

Even with identical signatures, keep multiple inputs when they represent:

- Different code paths.
- Different data structures.
- Different triggering conditions.
- Different product versions.
- Different severity levels.
- One minimal variant and one realistic variant.

Deduplication does not mean deleting evidence. Pick one primary regression fixture and store links to related variants.

## 9. Storing Inputs and Reproduction Metadata

A failure artifact must contain enough detail for anyone else to reproduce without guessing.

### 9.1. Information to Store

- Raw input.
- Minimized input.
- Hash or checksum.
- Fuzz engine seed.
- Generator or harness version.
- Target binary or source revision.
- Compiler and build flags.
- Sanitizers or instrumentation.
- OS, architecture, and runtime.
- Relevant environment variables.
- Command and timeout.
- Total runs and reproduction count.
- Failure signature.
- Stack trace, logs, or thread dumps.
- Shrink strategy and reduction step count.
- Requirement, model, or test IDs if applicable.
- Triage status and owner.

Not every field applies to every project. Mark non-applicable fields explicitly rather than leaving recipients wondering if they were forgotten.

### 9.2. Artifact Identifiers

Use stable IDs:

~~~text
FAIL-2026-0042
RAW-FAIL-2026-0042
MIN-FAIL-2026-0042
REG-FAIL-2026-0042
~~~

Filenames should avoid embedding sensitive data or usernames. Hashes verify file integrity:

~~~text
sha256: <digest>
~~~

Hashes verify integrity; they do not replace storing the input contents or metadata.

### 9.3. Storing Raw and Minimized Separately

Example directory structure:

~~~text
failures/
  FAIL-2026-0042/
    raw-input.bin
    minimized-input.bin
    reproduction.txt
    metadata.json
    stdout.log
    stderr.log
    stacktrace.txt
    shrink-history.json
    README.md
~~~

Illustrative example only. Teams must use approved artifact repositories, access controls, and retention policies. Do not create folders directly inside product repositories if policy mandates external artifact stores.

### 9.4. Sample Metadata

~~~json
{
  "failure_id": "FAIL-2026-0042",
  "classification": "CRASH",
  "status": "CONFIRMED",
  "raw_input": {
    "file": "raw-input.bin",
    "sha256": "..."
  },
  "minimized_input": {
    "file": "minimized-input.bin",
    "sha256": "..."
  },
  "fuzzing": {
    "engine": "example-fuzzer",
    "seed": "0x1234",
    "harness_version": "harness-2.1"
  },
  "target": {
    "revision": "commit-id",
    "build": "debug-asan",
    "platform": "linux-x64"
  },
  "reproduction": {
    "command": "./target minimized-input.bin",
    "timeout_seconds": 5,
    "runs": 10,
    "failures": 10
  },
  "shrink": {
    "strategy": "grammar-aware",
    "attempts": 420,
    "status": "LOCALLY_MINIMAL"
  },
  "signature": "ASAN_HEAP_BUFFER_OVERFLOW_parse_field",
  "requirement_ids": ["REQ-PARSE-04"]
}
~~~

Data above is illustrative. Never write tokens, passwords, session cookies, personal information, or secrets into unprotected metadata.

## 10. Reproducing and Managing Flaky Failures

Flaky bugs occur intermittently. Shrinking them requires a different strategy since any candidate may fail only probabilistically.

### 10.1. Probabilistic Reproduction

Record trial counts and failure counts. Example:

- Raw input: crashed 8/10 times.
- Candidate A: crashed 2/10 times.
- Candidate B: crashed 0/10 times.

Candidate A may still hold the bug at lower probability, requiring more runs to conclude. Candidate B shows no evidence of preserving the predicate.

### 10.2. Predicates for Flaky Failures

You can define:

- Crashes at least `k` times out of `n` runs.
- Times out at a specified rate.
- Fails an assertion with the same ID.
- Exhibits a corrupt state after an operation sequence.

Thresholds `k/n` must balance cost and confidence. Document thresholds explicitly; never shift them silently mid-shrink.

### 10.3. Controlling Randomness and Concurrency

For races or timing defects:

- Record seeds and scheduler configs if available.
- Pin clocks where suitable.
- Save event schedules or traces.
- Increase candidate trial counts.
- Use instrumentation to log operation ordering.
- Maintain identical resource limits.
- Avoid running competing shrink jobs concurrently if they distort timing.

Never strip out concurrency just to stabilize a bug if concurrency itself is the triggering condition.

### 10.4. Classifying Flaky Shrink Outcomes

- **Confirmed:** reproduces sufficiently per criteria.
- **Probable:** reproduces occasionally yet short of confirmation threshold.
- **Flaky:** rate fluctuates sharply or depends on scheduling.
- **Not reproduced:** failed to reproduce within allocated budget.
- **Blocked:** cannot run due to environment or dependencies.

Never convert `Not reproduced` into `Infeasible`. It simply means it did not reproduce under the tested conditions.

## 11. Practical Example: Minimizing a Parser-Crashing Input

Suppose fuzzing discovers an 8 KB binary file that crashes a parser with a sanitizer report pointing to an out-of-bounds read inside the field-parsing function.

### 11.1. Preserving Original Evidence

Record:

- Raw input and SHA-256.
- Seed.
- Debug build with sanitizer enabled.
- Run command.
- Stack trace.
- Failure class: crash.
- Signature: heap-buffer-overflow in parser.
- Reproduction counts.

Leave the raw input unmodified.

### 11.2. Defining the Predicate

~~~text
P(input):
    run parser with ASAN
    return:
      process crashes
      AND report category is heap-buffer-overflow
      AND stack contains parse_field
~~~

This predicate locks in the exact failure class. If a candidate only triggers a parse error or a segfault in a different module, reject it as a shrunk version of the current failure.

### 11.3. Executing Reduction

Illustrative sequence:

1. Drop the second half of the payload.
2. Re-evaluate the predicate.
3. If the failure persists, keep the smaller candidate.
4. If the failure disappears, revert and try another slice.
5. Drop unneeded blocks.
6. Reduce record counts.
7. Shorten fields.
8. Reduce byte-sequence lengths.
9. Try simplifying headers.
10. Re-verify the final candidate multiple times.

The input may shrink from 8 KB down to a few dozen bytes. There is no fixed target size; final size depends on format structure and the predicate.

### 11.4. Classifying and Storing

| Field | Illustrative Result |
|---|---|
| Failure ID | FAIL-2026-0042 |
| Failure class | CRASH |
| Signature | ASAN heap-buffer-overflow / parse_field |
| Raw input | 8 KB |
| Minimized input | 34 bytes |
| Reproduction | 10/10 runs |
| Shrink strategy | Byte + structure-aware |
| Shrink status | Locally minimal |
| Root cause | Pending investigation |
| Regression status | Ready for review |

Never mark root cause as confirmed before a developer verifies it. The 34-byte input can be used to create a regression test after review.

### 11.5. When the Shrinker Triggers a Different Bug

Suppose a 12-byte candidate no longer triggers `heap-buffer-overflow` and instead triggers only a parse error. This candidate fails the predicate. You may save it as a separate validation test if useful, but never replace the 34-byte minimized input.

## 12. Creating Regression Tests from Minimized Inputs

Minimized inputs deliver lasting value once turned into repeatable tests.

### 12.1. Criteria for Adding to the Regression Corpus

A candidate qualifies when it:

- Reproduces the defect or clearly represents a confirmed bug.
- Has a failure signature and metadata.
- Depends on no out-of-scope data or secrets.
- Runs stably in the appropriate CI environment.
- Has acceptable runtime.
- Links to a defect or requirement.
- Has been reviewed and approved for retention.

Not every fuzz input belongs in the main regression suite. Oversized, flaky, or environment-dependent inputs can stay in a separate exploratory corpus.

### 12.2. What Should the Regression Test Verify?

For a fixed crash, the regression test can verify:

- The parser does not crash.
- It returns a controlled error if malformed.
- No out-of-bounds read or write occurs.
- Previously processed data is not corrupted.
- No unintended side effects are produced.

Do not assert exit code `0` alone if the contract requires rejecting malformed input. A controlled error response may be the expected result.

### 12.3. Keeping Links to Defects

Regression fixtures should store:

- Failure ID.
- Defect ID.
- Related requirement or rule.
- Raw input reference.
- Minimized input reference.
- Expected behavior after fix.
- First build or version containing the fix.
- Reviewer.
- Date added to corpus.

This documents why the fixture exists and when it can be retired.

## 13. Corpus Management and Deduplication

A corpus is the retained collection of inputs for ongoing fuzz exploration. It may hold initial seeds, coverage-expanding inputs, failure-inducing inputs, and regression fixtures.

### 13.1. Not Every Input Should Be Kept Long-Term

Organize into distinct groups:

- **Seed corpus:** initial inputs bootstrapping fuzzing.
- **Coverage corpus:** inputs expanding coverage.
- **Failure corpus:** recorded failure-inducing inputs.
- **Regression corpus:** inputs guarding fixed defects.
- **Quarantine corpus:** flaky or untriaged inputs.

Each group follows distinct retention and execution policies. Never delete a failure artifact just because it adds no extra coverage.

### 13.2. Coverage-Based Deduplication

Some fuzzers keep a new input only if it adds coverage or reaches new states. This is coverage-signal deduplication, not proof that two inputs are semantically identical.

An input adding no coverage can still hold value if it:

- Triggers a new failure.
- Trips a different assertion.
- Represents a high-risk data class.
- Serves as a regression case.
- Helps reproduce a flaky bug.

### 13.3. Failure Deduplication

To group failures, use stable signatures and triage. Keep raw and minimized inputs for every failure ID; if multiple IDs share a root cause, link them to one defect without erasing provenance trails.

### 13.4. Retention and Lifecycle

Define policies for:

- Who can add, edit, or delete corpus entries.
- When quarantined entries move to confirmed.
- When regression fixtures enter CI.
- How long raw artifacts are retained.
- How sensitive data is handled.
- How incompatible fixtures are archived.
- How entries are re-verified when targets or harnesses change versions.

Never auto-expire artifacts solely by age without a retention policy.

## 14. Protecting Data and Artifact Integrity

Fuzz inputs may contain personal info, tokens, production data, or sensitive payloads. Retention must comply with organizational data policies.

### 14.1. Sensitive Data

Before sharing:

- Check for secrets or personal data.
- Store originals in repositories with proper access controls.
- Create redacted versions if broad sharing is needed.
- Document clearly which version was altered.
- Verify that redaction does not remove the failure condition.
- Never put secrets into filenames, commit messages, or public logs.

If exact failing bytes must be preserved, store the protected original and build a separate sanitized version. Never replace the original with the redacted version.

### 14.2. Integrity Verification

Use hashes to verify files have not been altered. Store hashes for both raw and minimized inputs. After copying between artifact stores and CI environments, verify hashes before running.

### 14.3. Access Controls and Auditing

Log who:

- Created the artifact.
- Minimized it.
- Edited metadata.
- Updated triage status.
- Added it to the regression corpus.
- Deleted or archived it.

For security bugs, restrict visibility and follow the organization's vulnerability handling workflow.

## 15. Root-Cause Analysis After Obtaining Minimized Inputs

A minimal input aids investigation, though it does not automatically pinpoint root cause.

### 15.1. Hypothesis-Driven Analysis

Using the failure signature, form hypotheses:

- Wrong length field size.
- Parser lacks bounds check.
- State machine permits invalid transitions.
- Unbounded retries.
- Variable used before initialization.
- Race condition between two operations.
- Faulty normalization rule.

Then write tests or add instrumentation to confirm. Never patch the product based purely on guesswork.

### 15.2. Comparing Raw and Minimized Inputs

Compare:

- Retained fields.
- Removed bytes or nodes.
- Minimal remaining structure.
- Path or state conditions.
- Before/after side effects.
- Stack traces and signatures.
- Time to failure.

Differences highlight which parts were unnecessary, though they do not prove removed parts are meaningless in all contexts.

### 15.3. When One Input Contains Multiple Bugs

One large input can trigger multiple defects. Shrinking with predicate A can strip out bug B. Therefore:

- Keep the raw input.
- Record each failure signature.
- Run independent predicates where needed.
- Create separate minimized inputs for each bug.
- Link all of them back to the same raw failure ID.

Never force one minimized input to represent multiple distinct bugs.

## 16. Practical Workflow from Fuzz Failure to Regression

1. **Detect:** record failure event and unique ID.
2. **Preserve:** save raw input, hash, seed, and logs before making any changes.
3. **Capture environment:** record target build, harness, config, and dependencies.
4. **Confirm:** re-run raw input under reproducible conditions.
5. **Initial classification:** crash, hang, assertion, semantic, resource, harness, or environment.
6. **Define predicate:** specify signals to preserve during shrinking.
7. **Select shrinker:** byte-level, delta debugging, hierarchical, grammar-aware, value, or sequence.
8. **Minimize:** evaluate candidates within budget and log reduction history.
9. **Verify minimized input:** re-run multiple times and compare signatures.
10. **Detailed classification:** symptom, confirmed root cause if known, impact, and status.
11. **Deduplicate:** match equivalent failures by signature and triage.
12. **Create regression:** convert minimal input into a fixture with expected behavior.
13. **Store:** retain raw, minimized, metadata, and defect links.
14. **Security review:** check for secrets and personal data.
15. **Update corpus:** place in right bucket and configure CI.
16. **Monitor:** re-evaluate when target, harness, dependencies, or policies change.

## 17. Practical Templates

### 17.1. Failure Record Template

| Field | Content |
|---|---|
| Failure ID | FAIL-YYYY-NNNN |
| Detected at | Detection timestamp |
| Target | Module or binary |
| Failure class | Crash / Hang / Assertion / Semantic / Resource / Harness |
| Symptom | Observed phenomenon |
| Raw input reference | Artifact ID or path |
| Input hash | SHA-256 |
| Seed | Fuzz seed |
| Reproduction rate | Failed runs / total runs |
| Environment | OS, runtime, build, config |
| Signature | Stack, assertion, or semantic signature |
| Status | New / Confirming / Confirmed / Flaky / Blocked |

### 17.2. Shrink Record Template

| Field | Content |
|---|---|
| Shrink ID | SHRINK-001 |
| Failure ID | FAIL-2026-0042 |
| Predicate | Failure verification condition |
| Strategy | Byte / Delta / Grammar / Sequence |
| Raw size | Original size |
| Minimized size | Post-shrink size |
| Attempts | Candidates evaluated |
| Duration | Elapsed time |
| Failure signature preserved | Yes / No |
| Minimality status | 1-minimal / Local / Budget exhausted |
| Seed / Environment | Reproduction details |
| Reviewer | Reviewer name |

### 17.3. Reproduction Record Template

| Field | Content |
|---|---|
| Reproduction ID | REPRO-001 |
| Failure ID | FAIL-2026-0042 |
| Command | Reproduction command |
| Working directory | Execution directory |
| Input artifact | Raw or minimized |
| Target revision | Commit or version |
| Build flags | Debug, sanitizer, optimization |
| Timeout | Execution limit |
| Runs | Total attempts |
| Failures | Reproduction count |
| Output evidence | Logs, stack, trace |
| Result | Confirmed / Flaky / Not reproduced |

### 17.4. Failure Triage Template

| Field | Content |
|---|---|
| Failure ID | FAIL-2026-0042 |
| Symptom | Crash |
| Suspected component | Parser |
| Root cause | Unknown / Confirmed cause |
| Severity | Per project scale |
| Product defect? | Yes / No / Pending |
| Harness issue? | Yes / No / Pending |
| Related failures | Related Failure IDs |
| Defect ID | Linked ticket |
| Owner | Assignee |
| Decision | Fix / Duplicate / Invalid / Defer |
| Evidence | Artifacts and logs |

### 17.5. Regression Fixture Template

| Field | Content |
|---|---|
| Regression ID | REG-001 |
| Failure ID | FAIL-2026-0042 |
| Defect ID | BUG-001 |
| Fixture | Path to minimized input |
| Expected behavior | No crash; reject or process per contract |
| Requirement ID | REQ-PARSE-04 |
| Target version | Version containing fix |
| CI group | Smoke / Regression / Fuzz seed |
| Retention | Per policy |
| Review status | Approved / Pending |

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Shrinking before saving raw input | Loses original evidence | Save original and hash first |
| Predicate checks only for a crash | Shrinker switches to another bug | Preserve failure class or signature |
| Predicate depends on exact stack trace | Fails to shrink still-valid bug | Use suitable stable signals |
| Running only once to confirm | Confuses flaky or environment errors | Re-run and record rate |
| Dropping setup steps in stateful inputs | Candidate loses trigger condition | Preserve state preconditions |
| Deleting arbitrary bytes in structured data | Only produces unrelated parse errors | Use hierarchical or grammar-aware shrinking |
| Calling candidate globally minimal | Claims exceed evidence | Record 1-minimal, local, or budget exhausted |
| Merging all crashes with same exit code | Hides independent defects | Deduplicate by signature and triage |
| Saving only minimized input | Loses raw evidence | Store raw and minimized separately |
| Omitting seeds and build info | Cannot reproduce | Save complete metadata |
| Storing semantic failures without an oracle | Unclear which output is wrong | Attach requirements or independent oracles |
| Putting every failure into CI | CI becomes slow and flaky | Select stable regression fixtures |
| Deleting inputs not adding coverage | Loses regressions or risk classes | Manage corpora across multiple goals |
| Sharing raw inputs with secrets | Data leaks | Restrict access, redact shared copies, protect originals |

## 19. Pre-Handoff Checklist

- [ ] Raw input is saved before shrinking.
- [ ] Hash or checksum of raw input is recorded.
- [ ] Seed, command, target version, and environment are saved.
- [ ] Failure was re-run and reproduction rate is recorded.
- [ ] Product failure is distinguished from expected rejection.
- [ ] Failure class is identified.
- [ ] Symptom and root cause are stored separately.
- [ ] Failure predicate is clearly defined.
- [ ] Predicate preserves the target failure class or property under investigation.
- [ ] Shrinking strategy fits the input format.
- [ ] Candidates are checked for structure and state where needed.
- [ ] Timeout and shrink budget are recorded.
- [ ] Minimized input is re-verified across multiple runs.
- [ ] Raw and minimized inputs are saved as separate artifacts.
- [ ] Minimality status matches available evidence.
- [ ] Other defects inside the raw input are reviewed independently.
- [ ] Failure signatures are normalized to support deduplication.
- [ ] Bugs are not merged solely by exit code.
- [ ] Metadata suffices for reproduction in another environment.
- [ ] Sensitive data is protected and access-controlled.
- [ ] Regression fixtures include expected behavior and Requirement IDs.
- [ ] Corpora are categorized and governed by retention policies.
- [ ] All triage decisions have an owner and supporting evidence.

## Conclusion

Minimizing, classifying, and storing failure-inducing inputs bridge fuzzing with bug fixing and regression testing. Raw inputs must be preserved before modification. Shrinkers need a failure predicate precise enough to retain the same phenomenon or failure class; a candidate that merely causes a different crash is not an equivalent minimization. Classification must separate symptoms from root causes and distinguish product defects from harness or environment errors.

A useful failure artifact contains raw input, minimized input, seed, version, configuration, command, logs, signature, and triage status. Once confirmed, minimal inputs can become regression fixtures with expected behaviors and traceability to requirements or defects. Corpus management must retain both discovery value and regression evidence while safeguarding sensitive data and reproducibility.
