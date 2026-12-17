# Testing Mid-Pipeline Failures

A pipeline can print output that looks completely valid — even returning exit code `0` — even though a **middle** stage failed. For example, the input reader succeeds, the filter fails after forwarding part of the stream, and the final counter processes the remaining lines and exits normally. Checking only the line count or the pipeline's `$?` can report a **false PASS** and continue deploying with incomplete data.

In the **Testing** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson shows how to design deliberate tests that catch failures in mid-pipeline stages, read stdout/stderr and exit codes accurately, inspect truncated data, and organize reproducible error handling. The content connects shell fundamentals, quoting, I/O streams, pipelines, exit codes, and safe automation while distinguishing Bash, POSIX `sh`, PowerShell, and other shells.

> **Scope and safety:** `produce_demo`, `middle_demo`, and `consume_demo` are test functions operating on **dummy data**, without reading secrets or writing files. Never inject failures in production jobs to deliberately drop data. Commands can run in an authorized Bash terminal; on Git Bash/Windows/WSL, signals, buffering, and external tools may differ from Linux. Never draw conclusions from a single timing-sensitive run.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain why **a middle stage can fail while the final stage succeeds**, making overall pipeline status misleading.
- Distinguish **stdout data**, **stderr diagnostics**, **per-stage exit status**, and **overall pipeline exit status**.
- Inject controlled mid-stage failures: failing before emitting output, emitting partial output then failing, and failing after forwarding all output.
- Use `PIPESTATUS`, `set -o pipefail`, `$?`, and capture order properly in **Bash**, even when subsequent inspection commands would overwrite status.
- Explain why `pipefail` reports failure yet **does not replace** capturing per-stage status or validating data.
- Test pipelines under `set -e` without letting the shell exit before capturing evidence; understand `errexit` limitations.
- Distinguish `grep` finding no match (`1`) from other execution errors, and how `head`/consumers closing pipes early can trigger `SIGPIPE` in producers.
- Trace error paths over stderr without contaminating the data stream.
- Write assertions preventing **false passes** when output is truncated or corrupted.
- Know alternatives when **POSIX `sh` lacks `PIPESTATUS`** and `pipefail` is not guaranteed.
- Compare pipeline error observation across PowerShell, CMD, Zsh, and Fish against actual runtimes.
- Design reproducible CI test suites covering signals, process cleanup, encoding, empty inputs, and domain-meaningful nonzero codes.

## 2. A pipeline has multiple outcomes, not just one

Consider three connected stages:

```text
     Stage 0                     Stage 1                     Stage 2
   PRODUCER                    TRANSFORMER                  CONSUMER
 read/gen data ──stdout──►  filter/transform ──stdout──►  count/store
       │                           │                           │
       │ exit 0                    │ exit 37                   │ exit 0
       ▼                           ▼                           ▼
   status[0]                   status[1]                   status[2]

                         stderr of each stage
                                   │
                                   ▼
                          diagnostics / logs
```

A **middle stage** is any stage that is neither the initial producer nor the final consumer. With only two stages, no middle stage exists in this sense; this lesson uses three or more stages.

A pipeline produces at least three layers of evidence to verify:

1. **Status:** What success/failure code did each command report?
2. **Data:** Is the final output complete and valid per contract?
3. **Diagnostics:** Did errors appear on stderr or logs in the right place without being ignored?

In Bash without `pipefail`, the **overall exit status** of a standard pipeline is the exit status **of the last stage**. Thus, a succeeding consumer does not prove the transformer succeeded.

### 2.1. Why valid-looking output does not prove every stage succeeded

A transformer can:

- Emit valid output and then return `37` when a post-check fails.
- Read half the input, emit partial output, and terminate on a parser error.
- Emit nothing and return an error code; the consumer still processes the empty stream and exits `0`.
- Write diagnostics to stderr yet return `0` (some tools warn without failing).
- Return nonzero with business meaning, such as a filter finding zero matches.

Therefore, **valid-looking format** never substitutes for **data and status contracts**.

### 2.2. `|` connects stdout without merging stderr automatically

In Unix-like shells:

```bash
producer | transformer | consumer
```

Each pipe forwards the left command's **stdout** to the right command's **stdin**. Stderr goes to its separate stream by default (e.g., caller's terminal or log capture). If the transformer prints `ERROR` to stderr, the consumer **does not read** that string.

Using `2>&1`, `|&`, or redirections merges stderr into stdout, risking error messages being parsed as data. Never merge streams as a way to "fix" status handling.

## 3. Creating a reproducible, safe mid-stage failure

For deterministic testing, avoid networks, clocks, filesystems, and production services. Use Bash functions with dummy data:

```bash
produce_demo() {
    printf 'alpha\nbeta\n'
}

middle_demo() {
    cat
    printf 'SIMULATED: transformer failed after forwarding input\n' >&2
    return 37
}

consume_demo() {
    wc -l
}
```

`produce_demo` generates **two lines**; `middle_demo` reads and forwards all input with `cat`, prints a dummy error message to **stderr**, and returns exit status **37**; `consume_demo` counts lines from stdin and returns `0` if `wc` succeeds.

Try:

```bash
produce_demo | middle_demo | consume_demo
```

Expected stdout is typically:

```text
2
```

And stderr:

```text
SIMULATED: transformer failed after forwarding input
```

`2` still appears even though **the middle stage failed**. This is the central counterexample of this lesson. Never treat producer/consumer success as proof the full pipeline succeeded.

### 3.1. Why fail *after* reading all input?

If the transformer exits immediately without reading input, the producer may encounter a **closed pipe** and receive `SIGPIPE`, making status dependent on data volume and scheduling. In this baseline experiment, `cat` reads to EOF before returning `37`, **reducing `SIGPIPE` noise**. We test early pipe closure intentionally in a dedicated section.

### 3.2. Intentional error vs. broken `cat`

Prefixing with `SIMULATED:` separates test errors from real environment errors. Exit code `37` is a **test-chosen convention**, not a standard Bash or `cat` code. Real apps may return different codes; check each stage's documentation.

### 3.3. `return` applies inside functions

Here `middle_demo` is a Bash function, so it uses `return 37`. Standalone scripts/processes use `exit 37` per contract; never swap `return` for `exit` in an interactive shell carelessly, or you will terminate your current session.

## 4. Failure masked when `pipefail` is disabled

In a Bash shell with `pipefail` **disabled**, test the three functions from Section 3:

```bash
(
    set +o pipefail
    produce_demo | middle_demo | consume_demo
    snapshot=( "$?" "${PIPESTATUS[@]}" )
    printf 'pipeline=%s stages=(%s %s %s)\n' \
        "${snapshot[0]}" "${snapshot[1]}" \
        "${snapshot[2]}" "${snapshot[3]}"
)
```

Assuming `cat` and `wc` work normally, expected output:

```text
2
pipeline=0 stages=(0 37 0)
```

The dummy error still prints to stderr without being counted in `wc`'s stdout.

**Explanation:** the last stage's status is `0`, so the pipeline's `$?` is `0` when `pipefail` is off. Yet `PIPESTATUS` shows the middle stage returned `37`. Both expansions run **before the `snapshot=(...)` assignment finishes**, capturing the statuses of the pipeline that just ran.

### 4.1. Why capture `$?` and `PIPESTATUS` simultaneously?

Bash updates status after many simple commands, including print statements and assignments. **Wrong** approach:

```bash
produce_demo | middle_demo | consume_demo
overall=$?
stages=( "${PIPESTATUS[@]}" )
```

After `overall=$?`, `PIPESTATUS` reflects only **the assignment that just ran**, no longer the three original stages. Thus `stages` is no longer the evidence you wanted. Capture the array first, or capture both `$?` and `PIPESTATUS` in **the same assignment** as shown above.

### 4.2. Never `echo` before capturing

```bash
# COUNTEREXAMPLE:
produce_demo | middle_demo | consume_demo
echo 'pipeline finished'
printf '%s\n' "${PIPESTATUS[@]}"
```

At the final line, Bash retains only `echo`'s status, corrupting the measurement. Even seemingly harmless debug commands like `printf`, `true`, `:`, or `local` can overwrite the status you meant to inspect.

### 4.3. `PIPESTATUS` is a Bash feature, not POSIX `sh`

`"${PIPESTATUS[@]}"` uses Bash array syntax. Never place it in a `#!/bin/sh` script assuming every `/bin/sh` on Linux is Bash. Other shells provide similar variables with different names and indexing.

## 5. Enabling `pipefail` surfaces failure, yet is insufficient for testing

In Bash:

```bash
(
    set -o pipefail
    produce_demo | middle_demo | consume_demo
    snapshot=( "$?" "${PIPESTATUS[@]}" )
    printf 'pipeline=%s stages=(%s %s %s)\n' \
        "${snapshot[0]}" "${snapshot[1]}" \
        "${snapshot[2]}" "${snapshot[3]}"
)
```

Expected output when other stages succeed:

```text
2
pipeline=37 stages=(0 37 0)
```

In Bash, `pipefail` sets overall pipeline status to **the rightmost failing command's exit status**, or `0` if every stage succeeded. It does not combine errors across all stages, nor does it fix or roll back data already emitted.

### 5.1. `pipefail` does not turn errors into exceptions

`pipefail` changes **overall status calculation** only. If the caller ignores status or suppresses it with `|| true`, the script keeps running as if nothing failed. If the consumer already wrote a partial file before the transformer failed, `pipefail` does not delete the file or roll back transactions.

### 5.2. Multiple simultaneous failures: only one overall status

Suppose the producer returns `12`, transformer returns `37`, and consumer returns `0`. With Bash `pipefail`, overall status is **37**, the rightmost failing stage. If the consumer also fails with `9`, overall status becomes **9**. You lose the other stages' statuses unless you snapshot `PIPESTATUS` immediately.

### 5.3. Keep `pipefail` explicitly scoped

Turning on `set -o pipefail` across an interactive shell or long script can affect **other** pipelines, especially commands using `head` to read a few lines and close the pipe early. This lesson uses **subshells `(...)`** to isolate shell options; in production scripts, define explicit error policies and test each pipeline.

## 6. Testing three mid-stage failure modes without network dependencies

Let's extend the experiment to simulate **no output**, **partial output**, and **post-output error**. These scenarios uncover three distinct false-pass bugs.

```bash
middle_case() {
    local mode=$1
    local line
    local seen=0

    case "$mode" in
        success)
            cat
            ;;
        no_output)
            cat >/dev/null
            printf 'SIMULATED: discarded data then failed\n' >&2
            return 41
            ;;
        partial)
            while IFS= read -r line; do
                ((seen += 1))
                if ((seen == 1)); then
                    printf '%s\n' "$line"
                fi
            done
            printf 'SIMULATED: partial output then failure\n' >&2
            return 42
            ;;
        late_failure)
            cat
            printf 'SIMULATED: final check failed\n' >&2
            return 43
            ;;
        *)
            printf 'Unknown test mode: %s\n' "$mode" >&2
            return 64
            ;;
    esac
}
```

**Intentional design:** both `no_output` and `partial` **drain input to EOF before returning an error**. That reduces `SIGPIPE` interference in the producer. The example assumes test data ends with a newline like `produce_demo`; production handling of final lines without trailing newlines needs its own read/write contract.

### 6.1. Success baseline

```bash
produce_demo | middle_case success | consume_demo
stages=( "${PIPESTATUS[@]}" )
printf 'stages: %s\n' "${stages[*]}"
```

When working normally, `wc -l` prints `2` and statuses are `0 0 0`. This is the **baseline**: before forcing transformer failures, prove the happy path processes data properly and completes.

### 6.2. No output emitted yet consumer still succeeds

```bash
produce_demo | middle_case no_output | consume_demo
stages=( "${PIPESTATUS[@]}" )
printf 'stages: %s\n' "${stages[*]}"
```

Consumer prints `0` and statuses are `0 41 0`. A CI job checking only `wc -l`'s final exit status reports success **even though the middle stage produced zero valid data**.

### 6.3. Partial output emitted before failing

```bash
produce_demo | middle_case partial | consume_demo
stages=( "${PIPESTATUS[@]}" )
printf 'stages: %s\n' "${stages[*]}"
```

Consumer prints `1` and statuses are `0 42 0`. Tests must never pass just because output is non-empty or `wc` succeeded. Verify **data completeness** per contract alongside transformer status.

### 6.4. Full output emitted before post-check failure

```bash
produce_demo | middle_case late_failure | consume_demo
stages=( "${PIPESTATUS[@]}" )
printf 'stages: %s\n' "${stages[*]}"
```

Consumer prints `2` and statuses are `0 43 0`. Even **100% intact-looking output** does not substitute for checking status: the transformer can fail while closing resources, verifying checksums, committing, or flushing at the end.

### 6.5. Test both stderr and status without brittle exact-string coupling

In this model, stderr holds `SIMULATED:` and status holds predefined error codes. Tests can check both, yet in real apps avoid coupling strictly to **prose messages that change across locales and versions**. Prefer exit codes, machine-readable error categories, and output contracts.

## 7. Capturing `PIPESTATUS` at the exact moment

In Bash, `PIPESTATUS` is **an array of statuses from the most recent foreground pipeline**, including a single simple command. It **does not** retain history across multiple commands.

### 7.1. Standard capture pattern for direct pipelines

```bash
produce_demo | middle_case partial | consume_demo
result=( "$?" "${PIPESTATUS[@]}" )

printf 'pipeline=%s\n' "${result[0]}"
printf 'producer=%s transformer=%s consumer=%s\n' \
    "${result[1]}" "${result[2]}" "${result[3]}"
```

With `pipefail` off, expected output is `pipeline=0`, `producer=0`, `transformer=42`, `consumer=0`. With `pipefail` on, pipeline exit status follows the rightmost failing stage, while **the per-stage status array itself does not change simply from enabling `pipefail`**.

### 7.2. Why `result=( "$?" "${PIPESTATUS[@]}" )` works

Expansions on the right-hand side occur before the assignment completes and updates status; thus both sources read from **the same pipeline that just ran**. In production scripts, document array indices clearly: `result[0]` is aggregate, `result[1]` onward are each stage in order.

### 7.3. Do not save into a single variable hoping to read the array later

```bash
# COUNTEREXAMPLE:
produce_demo | middle_case partial | consume_demo
code=$?
printf 'code=%s\n' "$code"
printf 'stages=%s\n' "${PIPESTATUS[*]}"
```

By the end, `PIPESTATUS` has been overwritten by the assignment/`printf`; it no longer describes the original three stages.

### 7.4. Watch out for command substitution

```bash
# COUNTEREXAMPLE for measuring individual stages in the outer shell:
output=$(produce_demo | middle_case partial | consume_demo)
stages=( "${PIPESTATUS[@]}" )
```

The outer shell sees **a single assignment command containing a command substitution**; outer `PIPESTATUS` does not automatically hold the three inner stages from the command substitution subshell. To retain per-stage statuses, capture **inside the pipeline's execution context** and pass them out over a structured channel (controlled FD/log), or use a process orchestrator tracking each child.

### 7.5. Capturing final output *and* pipeline status

When only **final output** and **aggregate `pipefail` status** are needed:

```bash
if output=$(
    set -o pipefail
    produce_demo | middle_case partial | consume_demo
); then
    overall=0
else
    overall=$?
fi

printf 'overall=%s output=<%s>\n' "$overall" "$output"
```

Expected: `overall=42`, and `output` holds `1` (possibly padded with whitespace from `wc`; command substitution strips trailing newlines). **Do not infer from `overall=42` that only the middle stage failed** if other stages might also fail; distinguishing stages requires snapshotting inside the inner context.

### 7.6. Auditing every stage and output in CI

Two architectural choices:

- Run the pipeline under a runner/harness supporting **per-process status collection**, data contracts, and structured logs.
- Split stages into standalone steps passing output through safely created temporary files/artifacts, verifying status/checksum/schema between steps — appropriate when I/O, storage, and cleanup are acceptable.

Never mix status text into data stdout to "smuggle it out" if the consumer expects raw bytes; use separate channels or process APIs. Avoid `eval` on command outputs.

## 8. `set -e` and `pipefail`: avoid losing evidence via early exit

Many Bash scripts begin with:

```bash
set -e
set -o pipefail
```

If a pipeline fails where `errexit` applies, the script may **exit before executing the `PIPESTATUS` capture line**. `set -e` has numerous exceptions (`if` conditions, `&&`/`||`, `!`, parts of pipelines, functions), so it is **not a general-purpose exception handler**.

### 8.1. Use `if` to control expected failures

```bash
(
    set -e
    set -o pipefail

    if produce_demo | middle_case partial | consume_demo; then
        stages=( "${PIPESTATUS[@]}" )
    else
        stages=( "${PIPESTATUS[@]}" )
    fi

    printf 'stages=(%s)\n' "${stages[*]}"
)
```

Inside `if`, the pipeline acts as the condition, so `errexit` does not abort the shell on that expected failure. **`stages=(...)` must be the very first statement** in each branch, because any preceding command overwrites `PIPESTATUS`.

### 8.2. Never use `|| true` to swallow all errors

```bash
# COUNTEREXAMPLE:
produce_demo | middle_case partial | consume_demo || true
```

`|| true` makes sense only when nonzero is deliberately permitted; used without capturing status and checking business outcomes, it **makes the pipeline report success** even when the middle stage failed. Never use it as a "fix" to turn CI green without identifying the failing stage.

### 8.3. `! pipeline` and aggregate status

In Bash/POSIX shells, `!` inverts a pipeline's status. That helps express negated conditions, yet **masks the pipeline's original exit code** if you read only aggregate `$?`. When diagnosing which stage broke, capture status explicitly instead of wrapping in boolean inversions.

### 8.4. `local result=$(...)` can also mask errors

In a Bash function, declaring:

```bash
# COUNTEREXAMPLE for catching command failures:
local result=$(some-command)
```

returns the status of the `local` builtin instead of the command substitution. When checking errors, **separate declaration from assignment**:

```bash
local result
result=$(some-command)
rc=$?
```

This belongs inside a Bash function, and if `set -e` is active, wrap expected failures in `if` to preserve control flow. Never read `$?` after another command.

## 9. Mid-pipeline failures go beyond exit codes: output data may be incomplete

A consumer needing only "at least one line" can report success while the transformer **dropped 50% of the input**. Testing solely for non-empty stdout causes false passes.

### 9.1. Data contracts and process contracts are two checks

| Inspection target | Example evidence | What to avoid |
| --- | --- | --- |
| Producer | Generated exact input record set | Assuming all inputs exist |
| Middle stage | Status `0`, processed all records, no dropped fields | Checking only for one output line |
| Consumer | Read/wrote completely, right status | Equating consumer success with full pipeline success |
| End-to-end data | Count, checksum, schema, ordering, IDs | Checking length while ignoring content |
| Diagnostics | Stderr/error code from exact stage | Merging stderr into data before parsing |

With dummy data containing `alpha` and `beta`, a test can require **exactly two** output records. In practice, a legitimate filter reduces counts; define whether the contract permits that.

### 9.2. Test checking both status and data

```bash
(
    set -o pipefail
    if output=$(produce_demo | middle_case partial | consume_demo); then
        rc=0
    else
        rc=$?
    fi

    printf 'captured_count=<%s> pipeline_status=%s\n' \
        "$output" "$rc"

    if [[ $rc -eq 0 && $output =~ ^[[:space:]]*2[[:space:]]*$ ]]; then
        printf 'PASS\n'
    else
        printf 'FAIL: status or completeness mismatch\n'
    fi
)
```

For `partial`, this **FAILs** because status `42` and count `1` fail the checks. The regex accepts padding spaces because `wc -l` can pad output; for production protocols, choose machine-readable parsers/schemas rather than environment-dependent whitespace formatting.

### 9.3. Protect atomicity when the consumer has side effects

If the consumer writes files or databases, it may commit **partial output** before the middle stage returns an error. `pipefail` does not undo committed writes. A safer pattern is **staging output in a protected temporary location**, verifying status, schema, and hash, and only then atomically publishing/renaming where supported by the storage system. Never assume every filesystem, network share, or database offers identical atomic commit guarantees.

## 10. `SIGPIPE`: mid-stage failure or intentional early consumer close?

A pipe has a **reader** and a **writer**. If all read ends close while a process keeps writing, Unix-like OSes typically deliver `SIGPIPE` or fail writes with `EPIPE` if the signal is ignored/handled. The producer can terminate **before finishing its output**.

```text
producer ---> transformer ---> consumer
   |                |              |
   |                |              +-- Reads one line and exits
   |                +-- Keeps writing, hits closed pipe
   +-- May hit cascading write error if transformer exits
```

### 10.1. Familiar example with `head`

```bash
# Illustrative only: no need to test on huge data for basic behavior.
printf 'alpha\nbeta\n' | head -n 1
```

Consumer `head` wants one line and then closes the pipe. With tiny inputs, the producer often finishes writing before the read end closes, avoiding **`SIGPIPE`**. With larger/slower producers, it hits the closed pipe; exact outcome depends on buffering and scheduling.

### 10.2. Never hardcode "always 141"

In many Bash/Unix environments, a process killed by `SIGPIPE` (signal 13) yields status **141 = 128 + 13** by shell convention. However, signal numbers, signal handlers, Windows emulation, and write timing can differ. Not seeing `141` in a small run **does not prove** `SIGPIPE` cannot happen.

### 10.3. `pipefail` can mark intentional early truncation as failure

A pipeline intentionally taking only the first few records can cause a nonzero status in the producer when downstream stops early. Under `pipefail`, overall status becomes nonzero even though the business goal ("grab the first line") succeeded. Here you must **define expected producer/consumer behavior** instead of disabling `pipefail` script-wide.

### 10.4. Avoid timing sensitivity first when testing mid-stage failures

To test status policies, use `middle_case` reading input to EOF before `return 41/42/43`. Once deterministic checks pass, add a separate group for **downstream cancellation, `SIGPIPE`, and timeouts** if the real workload carries those risks. Never mix everything into a single test, or pinpointing root causes becomes impossible.

### 10.5. Never blindly retry if the consumer has side effects

If the consumer wrote partial output before the middle stage died, retrying the whole pipeline can **duplicate data**. Design idempotency contracts, transaction boundaries, or output staging, and test rollback/cleanup on the target environment. `SIGPIPE` does not automatically roll back transactions.

## 11. Distinguishing "no matches found" from "processing error"

Some tools return nonzero to report valid business outcomes. Typically, `grep` uses:

| `grep` exit code | Common meaning |
| --- | --- |
| `0` | At least one matching line |
| `1` | No matching lines |
| Greater than `1` | Execution/read/option error per implementation |

This is the tool's standard usage contract, not a universal rule for all filters. Modes like `grep -q` have subtle match/error behaviors; check docs for your exact version.

### 11.1. `grep` mid-pipeline can let downstream report success

```bash
printf 'alpha\nbeta\n' | grep 'not-present' | wc -l
stages=( "${PIPESTATUS[@]}" )
printf 'statuses=(%s)\n' "${stages[*]}"
```

Here `grep` finds no match and normally returns `1`, while `wc -l` counts `0` lines and exits `0`. If the contract requires **at least one match**, this is a failure. If the contract **permits empty results**, `grep` status `1` can be accepted while still distinguishing codes greater than `1`.

### 11.2. Avoid mechanical `grep ... || true`

```bash
# COUNTEREXAMPLE if no-match and I/O errors must be separated:
grep pattern || true
```

This turns **every** failure into success, including unreadable files and invalid regexes. When a tool assigns distinct meanings to nonzero codes, inspect the exact code and branch:

```bash
if printf 'alpha\nbeta\n' | grep -q 'not-present'; then
    printf 'match exists\n'
else
    rc=$?
    if ((rc == 1)); then
        printf 'no match (accepted in this test)\n'
    else
        printf 'grep failed with status %s\n' "$rc" >&2
    fi
fi
```

This places `grep` at the **end** of the pipeline for clarity; handling errors from both producer **and** `grep` requires stage status tracking/`pipefail` per shell. Note `grep -q` can close stdin early and cause upstream `SIGPIPE` in other scenarios.

### 11.3. Exit status is a protocol, not a moral judgment

Tests must define which codes represent **expected outcomes**, **transient failures**, and **permanent failures**. Exit `1` is normal for a filter yet abnormal for a schema validator. Never apply a single `status==0` assertion to every tool regardless of spec.

## 12. stderr, stdout, and logs from middle stages

Stderr lets a stage report errors without corrupting stdout data. In our experiments, `middle_demo` and `middle_case` intentionally write `SIMULATED:` to stderr.

### 12.1. Never merge stderr into data and count lines

```bash
# Counterexample stream design when consumer expects pure data:
produce_demo | middle_demo 2>&1 | consume_demo
```

Because `2>&1` routes the middle stage's stderr into the consumer's stdout pipe, `wc -l` counts **3 lines**: `alpha`, `beta`, and `SIMULATED:...`. That does not mean data was "repaired"; it is **data-channel contamination**.

### 12.2. Why does `|&` require caution?

In Bash, `|&` pipes both stdout and stderr of the left command (with corresponding redirection rules). That helps log-processing tasks yet breaks consumers expecting **pure data records**. POSIX `sh` does not require `|&`.

### 12.3. Observing stderr cleanly

During testing, inspect the output/stderr of **each individual stage** or logs tagged with process/stage identifiers, alongside asserting exit codes. If saving stderr to files, use **authorized isolated paths**, protect secrets, and clean up; never write predictable `/tmp` filenames in production tests.

Error text varies across locales and versions; for automation, prefer **machine-readable error codes**, request IDs, categories, and stage identities over raw stderr substrings.

### 12.4. A stage can write to stderr and still succeed

Never assume "non-empty stderr = failure". Many tools emit warnings or progress to stderr while returning `0`; conversely, buggy tools can print errors and still exit `0`. Test against the explicit contract: status, output invariants, and diagnostic level.

### 12.5. Simultaneous streams lack a strict global ordering

Stdout and stderr typically use separate buffering and file descriptors. When a terminal or CI log aggregator merges both streams, line order in the log does not necessarily reflect **exact chronological order** across processes. Never deduce execution order solely from interleaved log line positions.

## 13. Why pipeline functions may not update variables in the parent shell

In Bash, each pipeline component normally executes in a separate process/subshell environment. Consequently, a middle function:

```bash
middle_with_state() {
    saw_record=yes
    cat
}

saw_record=no
printf 'alpha\n' | middle_with_state | wc -l
printf 'parent saw_record=%s\n' "$saw_record"
```

typically leaves `saw_record=no` in the parent shell even though the middle stage assigned `saw_record=yes`. A test expecting a middle function's variable mutation to appear in the caller fails due to **process scope**, not pipeline data loss.

### 13.1. Some shells make an exception for the last stage

Bash has `lastpipe` under specific conditions; Zsh and other shells also behave differently for pipeline builtins/functions. Never assume the last stage is "definitely a subshell" or "always runs in the caller" across all runtimes. **Middle stages in multi-stage pipelines should always be treated as process boundaries** for clean protocol design.

### 13.2. To pass state, use data or status channels

Never use a global variable mutated by a middle stage as proof that a function processed enough lines. Use stdout record contracts, stderr diagnostics, exit statuses, supported file descriptors, or a process-managing orchestrator.

### 13.3. Background pipelines need different waiting mechanics

```bash
# Structural illustration only:
# produce_demo | middle_demo | consume_demo &
# wait ...
```

In a background pipeline, `&` returning control immediately does not mean stages finished; foreground `PIPESTATUS` does not track background children. `wait`, job control, and process APIs have differing semantics and may return only the status of the awaited job/PID; test with the actual launcher and never infer all stages' statuses from `$!`.

## 14. POSIX `sh`: never assume `pipefail` or `PIPESTATUS` exist

A `#!/bin/sh` script may run under `dash`, `ash`, Bash in compatibility mode, or another implementation. **Do not assume** Bash-specific extensions like `"${PIPESTATUS[@]}"` exist in all of them.

### 14.1. Last stage masks middle stage failures

```sh
#!/bin/sh

produce() {
    printf 'alpha\nbeta\n'
}

middle_fail() {
    cat
    return 37
}

consume() {
    wc -l
}

produce | middle_fail | consume
printf 'visible pipeline status=%s\n' "$?"
```

In a POSIX-style shell with default pipeline semantics, overall status follows **the final command** (`consume`), yielding `0` even though the middle stage returned `37`. `return` did run; the **pipeline status model** masked it.

### 14.2. More portable designs: split stages or use an orchestrator

When an environment lacks per-stage status arrays, reliable options include:

- Run each stage as an **independent step**, checking `$?` after each; pass data via safely created temporary files with cleanup if persistence is acceptable.
- Use a **programming language with process APIs** to wire pipes, collect each child's return code, and inspect stream outputs.
- Use structured tool failure protocols/wrappers when available.
- Declare an explicit dependency on **Bash** instead of labeling a script POSIX `sh` when `PIPESTATUS` is truly required.

Never assume `set -o pipefail` is universally supported or behaves identically across every `/bin/sh`. When a target platform offers a needed extension, **test that exact feature and version**.

### 14.3. Beware "re-running each stage individually to measure"

Running producer/transformer/consumer together for output and then re-running each stage separately to collect statuses can yield **different results** if inputs depend on time, network, state, randomness, FIFOs, or writes. For side-effecting pipelines, **never replay production commands** just to measure exit status; use pre-designed test fixtures and instrumentation.

## 15. PowerShell: object pipelines and error behavior differ from Bash

PowerShell pipelines pass **.NET objects** from stage to stage rather than connecting raw byte streams between Unix native commands by default. PowerShell commands can emit **non-terminating errors** while the pipeline keeps processing subsequent objects.

### 15.1. A *terminating* error in a middle stage

```powershell
& {
    function Invoke-SimulatedMiddle {
        process {
            if ($_ -eq 'beta') {
                throw 'SIMULATED: middle stage failed on beta'
            }
            $_
        }
    }

    try {
        $result = @('alpha', 'beta', 'gamma') |
            Invoke-SimulatedMiddle |
            Measure-Object

        Write-Output 'FAIL: pipeline unexpectedly completed'
    }
    catch {
        Write-Output 'PASS: caught the intended middle-stage error'
    }
}
```

`throw` raises a **terminating error**; `try`/`catch` intercepts it cleanly. No files or network calls are needed. This tests **PowerShell function/cmdlet pipelines** and does not automatically cover pipelines composed of native `.exe` executables.

### 15.2. `Write-Error` does not always halt a pipeline

In many PowerShell contexts, `Write-Error` emits a **non-terminating error**: the caller continues and downstream stages still produce output. To test an error that must stop the workflow, consider `throw`, `-ErrorAction Stop` on supporting cmdlets, or `$ErrorActionPreference` inside a **controlled scope**.

Never alter `$ErrorActionPreference` across your entire profile just to fix a test. `-ErrorAction Stop` also does not apply uniformly to every native executable.

### 15.3. `$?` and `$LASTEXITCODE` serve different roles

| PowerShell observable | Key meaning |
| --- | --- |
| `$?` | Success status of the latest operation/pipeline per PowerShell |
| `$LASTEXITCODE` | Exit code of the latest relevant **native executable/script**; can stay stale if no new native process ran |
| `$Error` | Error records retained by PowerShell, not an array of native pipeline stage statuses |
| `try`/`catch` | Catches **terminating errors** and appropriately promoted non-terminating errors |

When a native command in the middle of a pipeline returns nonzero followed by cmdlets, **do not assume `$LASTEXITCODE` lists every native process's exit code**. PowerShell 7 has version-specific changes around `$PSNativeCommandUseErrorActionPreference`; test on the actual runtime instead of assuming Bash `PIPESTATUS` equivalents.

### 15.4. Testing PowerShell pipelines with native commands

If the workflow chains multiple native processes, you may need `.NET Process`/`System.Diagnostics.Process` or an orchestrator managing **each child process**, wiring streams, enforcing timeouts, and capturing every exit status. That interface is lower-level than cmdlet object pipelines and requires draining stdout/stderr buffers properly to avoid deadlocks.

### 15.5. `-ErrorVariable` does not replace per-stage statuses

PowerShell allows collecting error records via `-ErrorVariable` on supporting cmdlets. However, an error variable does not necessarily hold exit codes for every native executable, nor do error record counts map one-to-one to failed processes.

## 16. Zsh, Fish, and CMD: measure using shell-appropriate mechanisms

### 16.1. Zsh has its own `pipestatus`

In **Zsh**:

```zsh
middle_zsh() {
    cat
    return 37
}

print -r -- 'alpha' | middle_zsh | wc -l
statuses=("${pipestatus[@]}")
print -r -- "producer=$statuses[1] middle=$statuses[2] consumer=$statuses[3]"
```

Zsh indexes arrays starting at **1** by default. `pipestatus` is **lowercase**, unlike Bash `PIPESTATUS`. Zsh supports `PIPE_FAIL`/`pipefail` in relevant versions, though aggregate rules and emulation options must be verified on the target Zsh.

Never paste this verbatim into Bash: `print -r` and 1-based indexing are Zsh-specific.

### 16.2. Fish has `$pipestatus` as a list

In **Fish**:

```fish
function middle_fish
    cat
    return 37
end

printf 'alpha\n' | middle_fish | wc -l
set -l statuses $pipestatus
printf 'producer=%s middle=%s consumer=%s\n' \
    $statuses[1] $statuses[2] $statuses[3]
```

Fish uses list variables indexed from **1**. `$pipestatus` differs from **`$status`**, which holds the last command/pipeline status. Fish also does not use Bash function syntax or `set -o pipefail`; never port shell options or functions blindly.

### 16.3. CMD lacks Bash `PIPESTATUS`

In **CMD/batch**, a pipeline launches command interpreters/processes with distinct expansion and `errorlevel` semantics. Reading `%ERRORLEVEL%` after an entire pipeline **does not yield a per-stage status array** like Bash `PIPESTATUS`.

To test all steps reliably on Windows:

- Split into separate steps, checking exit codes immediately after each step and passing data via managed channels.
- Or use a process orchestrator that collects each child's exit code.
- Note whenever invoking PowerShell, native CLIs, or `cmd /c` adds another parser.

Do not assume putting `set -o pipefail` in a `.cmd` script turns CMD into Bash. For complex native Windows workflows, PowerShell or a language with a process API makes failures much easier to observe.

### 16.4. Git Bash, WSL, and Linux share syntax yet differ in signal behavior

Git Bash/MSYS emulates Unix on Windows; WSL runs Linux userland across a different Windows integration boundary. `SIGPIPE`, exit codes passing through native executables, path conversion, and console encoding can all differ. Tests checking only **status 37 returned by a Bash function** share ideas across environments; tests involving signals, TTYs, or concurrency must run on the actual target platform.

## 17. Building a mid-stage failure test harness

A good test **forces the middle stage into failure modes**, captures statuses immediately, and applies explicit pass/fail criteria — never merely checking whether `wc -l` printed some number.

### 17.1. Three-stage assertion in Bash

```bash
assert_stage_statuses() {
    local mode=$1
    local expected_middle=$2
    local -a stages

    produce_demo | middle_case "$mode" | consume_demo
    stages=( "${PIPESTATUS[@]}" )

    if (( ${#stages[@]} != 3 )); then
        printf 'FAIL: expected 3 status values\n' >&2
        return 1
    fi

    if (( stages[0] != 0 || stages[1] != expected_middle || stages[2] != 0 )); then
        printf 'FAIL: statuses=(%s)\n' "${stages[*]}" >&2
        return 1
    fi

    printf 'PASS: %s middle=%s\n' "$mode" "$expected_middle"
}

assert_stage_statuses success 0
assert_stage_statuses no_output 41
assert_stage_statuses partial 42
assert_stage_statuses late_failure 43
```

This function uses **Bash arrays**, `local`, arithmetic expressions, and the helpers from Sections 3 and 6; do not use verbatim under `#!/bin/sh`. Inside the function, `stages` must be captured **before** any debug print or `if` check.

Because the `middle_case` fixture drains input to EOF, these tests are relatively deterministic. This template verifies **status**; verifying **output** requires an additional data check.

### 17.2. End-to-end data assertion

For pure deterministic fixtures with no side effects, you can run once more to check **stdout + aggregate status**:

```bash
assert_output_and_failure() {
    local mode=$1
    local expected_rc=$2
    local expected_count=$3
    local output rc

    if output=$(set -o pipefail; produce_demo | middle_case "$mode" | consume_demo); then
        rc=0
    else
        rc=$?
    fi

    if (( rc != expected_rc )); then
        printf 'FAIL: expected rc=%s, got=%s\n' "$expected_rc" "$rc" >&2
        return 1
    fi

    if [[ ! $output =~ ^[[:space:]]*[0-9]+[[:space:]]*$ ]]; then
        printf 'FAIL: output is not a count\n' >&2
        return 1
    fi

    if (( output != expected_count )); then
        printf 'FAIL: expected count=%s, got=%s\n' "$expected_count" "$output" >&2
        return 1
    fi

    printf 'PASS: %s rc=%s count=%s\n' "$mode" "$rc" "$expected_count"
}

assert_output_and_failure success 0 2
assert_output_and_failure no_output 41 0
assert_output_and_failure partial 42 1
assert_output_and_failure late_failure 43 2
```

**Important limitation:** this example runs the pure fixture **a second time** only because inputs are fixed and functions mutate no external state. For production pipelines with side effects, never re-run the pipeline just to gather assertion data. Use an orchestrator/runner capturing **both output and statuses in a single run**.

### 17.3. Why are both assertions needed?

`assert_stage_statuses` tells you **which stage failed**, while `assert_output_and_failure` tells you **whether output matched the contract**. Using only the second check shows `rc=42` without telling you if another stage also failed. Using only the first could pass on statuses even when output was truncated or disordered.

### 17.4. Testing a counterexample without editing fixtures

Add a consumer that intentionally fails after reading all input:

```bash
consume_fail_demo() {
    wc -l
    printf 'SIMULATED: consumer post-check failed\n' >&2
    return 55
}

(
    set -o pipefail
    produce_demo | middle_case partial | consume_fail_demo
    statuses=( "$?" "${PIPESTATUS[@]}" )
    printf 'overall=%s stages=(%s %s %s)\n' \
        "${statuses[0]}" "${statuses[1]}" "${statuses[2]}" "${statuses[3]}"
)
```

Expected when both functions return their errors: `stages=(0 42 55)`, aggregate status `55` because the consumer is **the rightmost failing command**. This shows why `pipefail` **cannot replace** `PIPESTATUS` during root-cause diagnosis.

### 17.5. Do not ignore `cat` or `wc` errors inside test functions

To harden fixtures, functions can check `cat`/`wc` exit codes before returning the simulated error. If `cat` fails due to an environment issue, returning `37` right afterward **masks the real `cat` error**. This lesson assumes basic utilities work in a controlled test environment; production harnesses should **fail fast on dependency/tool errors**.

## 18. Test planning, troubleshooting, and CI

### 18.1. Choosing test levels by risk

| Level | Tests to run | Evidence |
| --- | --- | --- |
| Transformer unit test | Small inputs, expected output/status | Middle logic works standalone |
| Contract test | Invalid/empty input, encoding, status codes | Consistent success/error/no-match semantics |
| 3-stage integration | Controlled mid-stage fail pre/post output | No false pass despite consumer `0` |
| End-to-end | Input/output schema, completeness, ordering | Never publishes incomplete data |
| Cancellation test | Early consumer exit, middle timeout/broken pipe | `SIGPIPE` handling, cleanup, retries |
| CI regression | Re-run cases on exact shell/OS/version | Behavior preserved after updates |
| Security test | Zero secrets in stdout/stderr/artifacts | Logging sanitized |

Not every simple script needs a heavy orchestrator. Yet pipelines updating data, deploying, backing up, or handling payments must prioritize **atomicity and idempotency** far more than a report-printing script.

### 18.2. Concrete test matrix for mid-stage failures

| Case | Producer | Middle | Consumer | Key expectation |
| --- | --- | --- | --- | --- |
| Success | `0` | `0` | `0` | Complete and accurate output |
| Middle no output | `0` | `41` | `0` | Count `0` not treated as success |
| Middle partial output | `0` | `42` | `0` | Missing data caught |
| Middle post-check error | `0` | `43` | `0` | Complete output yet pipeline fails |
| Middle + consumer fail | `0` | `42` | `55` | All stage statuses kept; `pipefail` reports `55` |
| Producer + middle fail | `12` | `37` | `0` | `pipefail` reports `37`, without hiding `12` |
| Early consumer exit | Possible `SIGPIPE` | Behavior-dependent | `0` | Do not assert fixed signal code out of context |
| Filter no match | `0` | `1` | `0` | Distinguish no-match from runtime error |
| Middle input error | `0` or nonzero | Nonzero != `1` | Possibly `0` | Explicit error category, no false pass |
| Middle warning only | `0` | `0` | `0` | Non-empty stderr not equated with failure |
| Valid empty input | `0` | `0` | `0` | Count `0` valid per contract |
| Invalid empty input | `0` | Defined nonzero | `0` | Empty data never published |
| Unicode/CRLF | `0` | `0`/parse error | `0` | Encoding and boundaries checked |
| Mid-stage timeout | Unfixed | Timeout/cancel status | Unfixed | No orphan processes left behind |
| Partial output write | `0` | Nonzero | Consumer may have committed | Staging/rollback/idempotency |

Values `12`, `37`, `41`, `42`, `43`, `55` are **hypothetical test-fixture codes**, not universal standards for all CLIs.

### 18.3. Observable failures and how to investigate

| Symptom | Possible cause | Verification step |
| --- | --- | --- |
| Pipeline exits `0` despite middle error | Bash defaults to last stage | Capture `PIPESTATUS` before any other command |
| `pipefail` on yet unclear which stage failed | Aggregate holds only one code | Save the full stage status array |
| `PIPESTATUS` holds only one value | `echo`/assignment/`local` ran first | Capture immediately after pipeline |
| `$()` output capture loses stage statuses | Pipeline ran in command-substitution subshell | Capture inside or use orchestrator |
| `set -e` aborts test immediately | Nonzero in `errexit` context | Use `if pipeline; then ... else ... fi` |
| `wc -l` > 0 yet data is wrong | Partial records got through | Assert completeness/schema/checksum |
| `wc -l` prints `0` with status `0` | Missing input or middle dropped all | Test empty-input contract + stage statuses |
| `grep` returns `1` | No matches found | Separate no-match from errors > 1 |
| Occasional exit `141` | `SIGPIPE` from early downstream close | Inspect reader lifecycle, not single runs |
| stderr inflates output line count | `2>&1` merged into data stream | Keep stderr out of data pipes |
| Middle variable fails to update caller | Bash pipeline process boundary | Never use shared shell variables as IPC |
| CI differs from local terminal | Shell/`PATH`/locale/utility version | Run same fixture in CI context |
| PowerShell `catch` never runs | `Write-Error` is non-terminating | Use `throw`/`-ErrorAction Stop` where appropriate |
| `$LASTEXITCODE` misses full pipeline | Holds only latest native exit | Track each native child via process API |
| CMD `%ERRORLEVEL%` misses middle error | No Bash-style stage array | Split steps or use orchestrator |
| Test hangs | Stage ignores stdin / pipe deadlock | Enforce timeouts, close handles, lifecycle |
| Logs leak data | Xtrace/env dumps/raw stderr | Dummy data, redaction, log permissions |

### 18.4. Short diagnostic workflow

```text
Pipeline emits suspicious output
          |
          v
Verify shell, version, stage count
          |
          v
Create DUMMY DATA input fixture
          |
          v
Run baseline: every stage must succeed
          |
          v
Force middle failure at 3 distinct points
          |
          v
Capture per-stage status + separate stdout/stderr
          |
          v
Assert data contract and error contract
          |
          v
Test signals, timeouts, cleanup if risky
          |
          v
Integrate into CI on exact target runtime
```

### 18.5. Practices that make tests unreliable

- **Checking only `$?`** when Bash `pipefail` is off.
- **Enabling only `pipefail`** without inspecting aggregate statuses or partial output.
- **Running `echo` before reading `PIPESTATUS`**.
- **Wrapping pipelines in `$()` and reading outer `PIPESTATUS`**.
- **Using `|| true`** to hide all failures.
- **Grepping only for `ERROR`** in stderr instead of checking status/error categories.
- **Merging stderr into stdout** so consumers read error text.
- **Hardcoding `141`** for every early downstream exit.
- **Re-running production pipelines** with side effects just to inspect statuses.
- **Assuming PowerShell/CMD share `PIPESTATUS`** with Bash.
- **Picking arbitrary PIDs/production processes** to simulate kills/timeouts.

### 18.6. Choosing testing tools

Syntax checks (`bash -n`, `sh -n`) and linters like ShellCheck catch structural and expansion bugs, yet **do not verify** runtime transformer failures. Frameworks like Bats for Bash or Pester for PowerShell can organize tests and assertions per installed runtime; they are unnecessary for small cases when a clean harness suffices.

In CI, record **minimum runtime versions**, locales, and binary dependencies (`cat`, `wc`, `grep`). On Windows, separate Git Bash/MSYS, WSL, native PowerShell, and CMD; never extrapolate one pipeline syntax across all environments.

### 18.7. Safety in failure-injection testing

Simulate errors using only **test-owned functions/processes** and harmless data. When testing real cancellations/timeouts, manage exact child PIDs, process groups, and cleanup deadlines; never run `killall`, broad `pkill`, `kill 0`, or stop unrelated services. Never enable `set -x`, `env`, `printenv`, or dump `argv` in tests carrying real credentials.

## 19. Exercises with solutions

Exercises use the `produce_demo`, `middle_demo`, `middle_case`, and `consume_demo` fixtures defined earlier with dummy data. Never run test snippets against production files, databases, or services. If the exact interpreter is unavailable, **reason through the semantics** rather than running under a different shell.

### Exercise 1 — What is the default pipeline exit code?

**Prompt:** In Bash without `pipefail`, `produce_demo | middle_demo | consume_demo` has stage statuses `(0 37 0)`. What is `$?` immediately afterward?

**Solution:** Typically **`0`**, because default overall exit status follows **the last command** (`consume_demo`). Checking only `$?` produces a false pass.

### Exercise 2 — What does enabling `pipefail` change?

**Prompt:** Given the same stages `(0 37 0)`, enable `set -o pipefail` in Bash.

**Solution:** Overall status becomes **`37`** (rightmost nonzero). Per-stage statuses remain `(0 37 0)`. `pipefail` does not complete truncated data or roll back emitted output.

### Exercise 3 — Why can `PIPESTATUS` drop down to one number?

```bash
produce_demo | middle_demo | consume_demo
printf 'finished\n'
printf '%s\n' "${PIPESTATUS[@]}"
```

**Solution:** `printf 'finished\n'` is a command after the pipeline and overwrites `PIPESTATUS`. Save `stages=( "${PIPESTATUS[@]}" )` **immediately after the pipeline**, before any logging command.

### Exercise 4 — Capturing aggregate and stage statuses together

**Prompt:** Write Bash code capturing both `$?` and the three `PIPESTATUS` elements from one pipeline.

**Solution:**

```bash
produce_demo | middle_demo | consume_demo
result=( "$?" "${PIPESTATUS[@]}" )
printf 'overall=%s middle=%s\n' "${result[0]}" "${result[2]}"
```

Expanding both in the same assignment prevents an earlier assignment from overwriting `PIPESTATUS`.

### Exercise 5 — Zero output yet consumer still succeeds

**Prompt:** With `middle_case no_output`: what are expected statuses and consumer stdout?

**Solution:** Typically `(0 41 0)`, and `wc -l` prints `0`. If business logic requires data, this is a failure; even if empty input is allowed, check **stage statuses** rather than trusting `wc`'s `0`.

### Exercise 6 — Partial output

**Prompt:** `produce_demo` emits 2 records; `middle_case partial` forwards one record and returns `42`.

**Solution:** Consumer prints `1` and returns `0`; stage statuses are `(0 42 0)`. An assertion checking only "at least one line counted" **PASSES falsely**. Verify completeness/schema and error codes.

### Exercise 7 — Complete output yet post-check fails

**Prompt:** `middle_case late_failure` forwards both `alpha`/`beta` and then returns `43`.

**Solution:** Consumer normally prints `2`, yet transformer status is `43`. Even though output looks complete, the pipeline **must be treated as failed** if the contract requires transformer status `0`.

### Exercise 8 — Two stages fail simultaneously: what does `pipefail` return?

**Prompt:** Stage statuses are `(0 42 55)`.

**Solution:** Bash `pipefail` typically returns **`55`**, the **rightmost nonzero**. To know the middle stage also failed with `42`, capture `PIPESTATUS`; aggregate status lacks that detail.

### Exercise 9 — Why does capturing output with `$()` complicate stage status checks?

```bash
output=$(produce_demo | middle_case partial | consume_demo)
stages=( "${PIPESTATUS[@]}" )
```

**Solution:** The pipeline runs inside a command-substitution subshell; the outer shell sees the assignment command's status rather than **the three inner stage statuses**. Use `pipefail` inside the subshell if aggregate status suffices, or capture statuses inside via a separate channel or orchestrator.

### Exercise 10 — Testing with `set -e` without early abort

**Prompt:** A script sets `set -e; set -o pipefail` and must intentionally test a pipeline whose middle stage returns `42`, then still print the result.

**Solution:** Place the pipeline in an `if` condition and save status as the first command in the branch:

```bash
(
    set -e
    set -o pipefail
    if produce_demo | middle_case partial | consume_demo; then
        statuses=( "${PIPESTATUS[@]}" )
    else
        statuses=( "${PIPESTATUS[@]}" )
    fi
    printf 'middle status=%s\n' "${statuses[1]}"
)
```

This array holds **only stage statuses**, so the middle stage is at index `1`, unlike `result=( "$?" ... )` where it sits at index `2`.

### Exercise 11 — Is `grep` no-match a system failure?

**Prompt:** `printf 'alpha\n' | grep beta | wc -l` in Bash. Why is the middle status typically `1`?

**Solution:** `grep` found no matching line, so under its standard contract it returns `1`. Depending on business rules, that may be a valid empty result or a FAIL condition. I/O/option errors return codes greater than `1` and must be separated.

### Exercise 12 — When can `SIGPIPE` occur?

**Prompt:** A producer writes lots of data while consumer `head -n 1` exits after the first line. Will the producer always return `141`?

**Solution:** No. The producer might finish writing before the pipe closes; signal delivery, OS/shell, and buffering vary. On many Unix/Bash systems, `SIGPIPE` yields `141`, yet never hardcode that value across all platforms. Test data and cancellation contracts directly.

### Exercise 13 — How does merging stderr alter data?

```bash
produce_demo | middle_demo 2>&1 | consume_demo
```

**Solution:** The `SIMULATED` line written to stderr by the middle stage enters the stdout pipe and gets counted as data by `wc`. The consumer can print `3` instead of `2`. Keep stderr on a separate channel when the consumer processes records only.

### Exercise 14 — Can a middle function mutate a local caller variable?

**Prompt:** `middle_with_state` sets `saw_record=yes`, yet after the pipeline the caller still sees `no`.

**Solution:** Bash pipelines normally run stages in subshells/separate process environments, so variable changes in the middle stage **do not propagate back to the parent shell**. Pass information over stdout, exit statuses, or IPC instead of assuming shared global variables.

### Exercise 15 — Does POSIX `sh` have Bash `PIPESTATUS`?

**Solution:** You cannot rely on it. `PIPESTATUS` is Bash-specific, and `pipefail` is not guaranteed across every target `/bin/sh`. When per-child status is needed, split stages, use an orchestrator, or require Bash explicitly.

### Exercise 16 — How can PowerShell miss a middle-stage error?

**Prompt:** A PowerShell function mid-pipeline emits `Write-Error`, yet the downstream stage keeps running.

**Solution:** `Write-Error` normally emits a **non-terminating error**; the pipeline continues if preferences/contracts allow. When errors must halt execution, use `throw` or `-ErrorAction Stop` on supporting cmdlets inside `try/catch`. Never treat `$LASTEXITCODE` as an array of error codes for all PowerShell/native stages.

### Exercise 17 — What do Zsh and Fish use to store per-stage statuses?

**Solution:** Zsh uses the **`pipestatus`** array (1-based indexing); Fish uses the **`$pipestatus`** list (1-based indexing). Bash uses **`PIPESTATUS`** (0-based indexing). Never copy snippets between shells without adapting syntax and testing on the real runtime.

### Exercise 18 — Consumer already wrote partial output

**Prompt:** The middle stage emitted half the records and failed; the consumer wrote those rows to a database and returned `0`. Is enabling `pipefail` enough to prevent bad writes?

**Solution:** No. `pipefail` changes only **aggregate exit status**, without undoing committed writes. You need staging, transaction boundaries, or idempotency, tested against partial writes and rollbacks on the real storage engine.

### Exercise 19 — Is grepping stderr alone sufficient in tests?

**Prompt:** A test passes if stderr contains the word `ERROR`.

**Solution:** No. A tool can log warnings to stderr and still succeed, or exit nonzero without printing `ERROR`; messages also vary by locale. Assert **exit status, machine-readable error categories, data contracts, and stage identity**, not just a substring.

### Exercise 20 — Designing a CI regression test

**Scenario:** CI processes a record source into a report; the transformer can fail mid-way, while the consumer always writes a report file (even if empty). Goal: never publish a report when the transformer fails.

**Proposed solution:**

1. Use **dummy data** fixtures with known expected count, schema, and hash; never inject faults using production secrets or databases.
2. Run the baseline success case, asserting all stages exit `0` and output is valid.
3. Inject mid-stage failures **before output**, **after partial output**, and **after full output** using distinct error codes.
4. In Bash, enable `pipefail` and capture `PIPESTATUS` immediately (or use an equivalent orchestrator) instead of checking consumer status alone.
5. Verify **data** and **status** separately; never treat positive record counts as success.
6. Keep stderr/diagnostics on a separate channel and never log secrets.
7. Stage output; publish only after both status and data validation pass.
8. Add cases for **producer + transformer both failing**, consumer failing, and `grep` no-match if applicable.
9. Test intentional cancellation/`SIGPIPE`/timeouts when applicable, on the exact OS/shell/runner with test-owned processes.
10. Never replay side-effecting pipelines just to take extra measurements; capture evidence in **a single run** when non-reproducible.
11. Test cleanup and retry idempotency; verify no partial report is ever published.
12. Record minimum Bash/PowerShell/runtime versions, tool dependencies, and test outcomes in CI reports.

**Acceptance criteria:** Every mid-stage failure case **publishes zero reports**, logs contain no secrets, per-stage statuses are handled accurately, and the success path runs completely.

## 20. Key takeaways

- **Mid-pipeline failures can be masked by the final stage.** In Bash without `pipefail`, default pipeline status reflects only the last command; a consumer returning `0` does not prove the transformer succeeded.
- **A pipeline has multiple statuses and multiple output streams.** Check each stage's status, aggregate status, contract-compliant stdout, and stage-specific stderr/error categories.
- **`PIPESTATUS` must be captured immediately.** Use `stages=( "${PIPESTATUS[@]}" )`, or `result=( "$?" "${PIPESTATUS[@]}" )` to capture aggregate and per-stage statuses together. A preceding `echo` or assignment overwrites the evidence.
- **Bash `pipefail` returns the rightmost failing code.** It flags pipeline failure when any stage fails, yet does not list every failing stage or roll back written output.
- **Inject failures at multiple points deliberately.** Test mid-stage failure before output, after partial output, and after full output; all three can fool consumers checking only stream presence.
- **Start with deterministic fixtures.** Having the middle function read to EOF before returning a dummy error suppresses `SIGPIPE` noise; add cancellation/timeout tests only after the baseline passes.
- **`set -e` is not an exception handler.** Use `if pipeline` to observe expected failures without `errexit` aborting measurement; capture statuses as the first statement in the branch.
- **Command substitution creates a different status context.** When a pipeline runs inside `$()`, outer `PIPESTATUS` does not hold the inner stages; capture at the right scope or use an orchestrator.
- **`grep` returning `1` on no-match is not automatically a system failure.** The application contract decides whether no-match is valid; never mask all errors with `|| true`.
- **`SIGPIPE` depends on lifecycle and timing.** An early reader exit can fail the producer; never hardcode `141` across all OSes/runtimes/schedules. `pipefail` can mark intentional early-stop pipelines as nonzero.
- **Stderr is not data.** `2>&1`/`|&` can mix diagnostics into the consumer's input, making output look "full" while corrupting its schema.
- **Pipeline stages can run in separate subshells/processes.** Never rely on a shell variable mutated by a middle function to report results back to the caller.
- **POSIX `sh`, Zsh, Fish, PowerShell, and CMD lack identical status APIs.** Handle Bash `PIPESTATUS`, Zsh `pipestatus`, Fish `$pipestatus`, and PowerShell terminating/non-terminating errors and native exit codes individually.
- **Declaring success requires verifying the data contract.** Assert record counts, schemas, hashes/IDs, or ordering per business rules; positive counts or syntactically valid stdout are insufficient.
- **Never publish partial output when a pipeline fails.** Use staging, transactions, and idempotency, testing rollback and retries on the actual storage/runtime.
- **CI tests must be reproducible and safe.** Use dummy data, bounded inputs, and test-owned child processes; document shell/OS/dependencies without logging secrets or touching production.

## References

The following resources describe common semantics; always verify against the **exact version and platform** of your interpreter/tools before applying in production:

- [GNU Bash Reference Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html): pipeline status, `pipefail`, `!`, and pipeline behavior.
- [GNU Bash Reference Manual — Bash Variables](https://www.gnu.org/software/bash/manual/html_node/Bash-Variables.html): the `PIPESTATUS` variable.
- [GNU Bash Reference Manual — The Set Builtin](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html): `-e`, `-o pipefail`, options, and exceptions.
- [GNU Bash Reference Manual — Command Substitution](https://www.gnu.org/software/bash/manual/html_node/Command-Substitution.html): subshell context and output capture.
- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): shell pipelines, exit status, and command grammar.
- [GNU Grep Manual — Exit Status](https://www.gnu.org/software/grep/manual/html_node/Exit-Status.html): distinguishing match, no-match, and error.
- [GNU Coreutils Manual — head](https://www.gnu.org/software/coreutils/manual/html_node/head-invocation.html): reading the beginning of input.
- [Linux signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html): `SIGPIPE` and Linux signal handling.
- [Microsoft Learn — about_Pipelines](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipelines): PowerShell pipelines and object passing.
- [Microsoft Learn — about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables): `$ErrorActionPreference` and version-specific native command error policies.
- [Microsoft Learn — Write-Error](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/write-error): non-terminating error records and parameters.
- [Zsh Manual — Parameters](https://zsh.sourceforge.io/Doc/Release/Parameters.html): `pipestatus` and shell parameters.
- [Fish Documentation — The Fish Language](https://fishshell.com/docs/current/language.html): pipelines, `$status`, `$pipestatus`, functions, and lists.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): logging sensitive data and audit design.

**Conclusion:** Testing mid-pipeline failures is not waiting for a pipeline to print `ERROR`. **Force the middle stage to fail in a controlled way**, capture statuses immediately, verify the output/data contract, and ensure the caller **never publishes results** when the workflow is incomplete. In Bash, `pipefail` provides a useful failure signal while `PIPESTATUS` captures per-stage evidence; in other shells, choose child/error monitoring appropriate to the exact runtime rather than guessing from similar syntax.
