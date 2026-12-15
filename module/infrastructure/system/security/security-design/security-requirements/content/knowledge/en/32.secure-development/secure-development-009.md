# Fuzz testing

## 1. What must fuzz testing find and prove?

**Fuzz testing**, often called fuzzing, executes a test target repeatedly using systematically generated, mutated, and selected inputs or action sequences while observing for violations of an oracle. Inputs may be bytes, structured documents, requests, or stateful action sequences.

An **oracle** is the rule defining which outcomes are allowed and which are failures. Crashes, timeouts, or memory check errors are common oracles, yet security also requires oracles for access control, data, side effects, and resource limits. An API returning HTTP 200 with another tenant's data can be a critical failure even if the process never crashes.

In the **Secure development** chapter of the security requirements module, fuzzing must tie to concrete risks and invariants. "Run a fuzzer overnight" leaves targets, failure criteria, scope, environment, reproducibility, and change-acceptance criteria undefined.

For example, a report importer must reject malformed data, bound nesting depth, and never grant access to reports outside the tenant. A campaign calling only the parser with random bytes can uncover parser bugs without ever checking authorization behavior of the service using that parser.

### Learning objectives

After this lesson, learners will be able to:

1. Select targets by entry point, trust boundary, and impact level.
2. Translate security requirements into observable oracles.
3. Design harnesses, corpora, and suitable input-generation strategies.
4. Manage limits, repeatability, failure minimization, and finding workflows.
5. Specify CI gates and acceptance criteria without mistaking clean runs for proof of zero vulnerabilities.

## 2. How does fuzzing differ from fixed-example testing?

### 2.1. Input generation and guidance strategies

| Approach | Core mechanism | Key considerations |
| --- | --- | --- |
| Mutation-based | Mutates seeds/corpus via byte flips, deletions, repeats, splicing, or field edits | Good seeds help pass initial format checks |
| Generation/grammar-based | Synthesizes inputs from a described structure/grammar | Must actively exercise both valid structures and constraint violations |
| Coverage-guided | Uses execution signals to prioritize inputs opening new code paths | Meaningful only when instrumentation and feedback work properly |
| Black-box | Observes outputs/behavior without internal coverage | Hard to see which code regions remain unreached |
| Stateful/model-based | Generates action sequences and checks state against a model | Requires clean resets, permission models, and accurate transition rules |

Approaches can be combined. Mutation need not produce gibberish; structure-aware mutators can keep most of a document valid while breaking one constraint. Conversely, grammar-valid data can still violate business semantics or exhaust resources.

Fuzzing and property-based testing overlap in generating many inputs and checking properties. A security campaign must specify generation, guidance, oracles, and real evidence; tool names or labels alone do not determine test quality.

### 2.2. How far do coverage and execution counts go?

Coverage indicates which execution points the measurement observed, such as edges or branches within instrumented scope. It does not prove every value, state, or security condition along those paths was checked.

A million inputs rejected at the first byte can be less useful than a small corpus reaching permission verification and storage steps. Inspect path quality, rate of inputs reaching critical regions, explored states, and triggered oracles—not execution speed alone.

Never compare coverage before/after changing instrumentation or target scope without context. Never use an arbitrary coverage threshold as sole evidence that a feature is secure.

## 3. Threat model and target selection

### 3.1. Boundaries well-suited for testing

| Target | Controllable inputs | Risks and evidence to seek |
| --- | --- | --- |
| Parser/decoder | Bytes, lengths, nesting, encodings, and repeated fields | Crashes, misinterpretation, resource exhaustion, or accepting banned structures |
| File/archive handler | Metadata, paths, entry counts, decompressed sizes | Escaping storage scope, partial handling, or exceeding budgets |
| API/service | Requests, object IDs, extra fields, protocol headers | Privilege escalation, tenant mixing, failures with side effects |
| Workflow/job | Sequence of create/edit/revoke/delete/retry | Invalid states, replays, duplicate effects, or stale permissions |
| Adapter/native library | Data crossing from managed runtime to native | Memory bugs, contract mismatches, and platform-dependent behavior |
| Config/protocol handler | Config settings or cross-party messages | Out-of-policy fallbacks, parser differentials, or opened privileges |

Choose targets based on input reachability and impact, not merely the easiest function to invoke. A pure parser is great for high speed, while a separate service target is needed if requirements govern permission decisions or data side effects.

### 3.2. Product risks and risks of the campaign itself

| ID | Scenario | What to control |
| --- | --- | --- |
| R1 | Malformed inputs crash, misparse, or exhaust resources | Parser/resource oracles and boundary checks |
| R2 | Wrong permissions or states succeed without crashing | Business/security oracles and authoritative models |
| R3 | Harness skips real controls or catches all errors as normal | Target fidelity, narrow error handling, and harness health tests |
| R4 | State leaks across inputs, external deps, or timing cause non-reproducibility | Resets, isolation, fixtures, and capturing full execution conditions |
| R5 | Weak corpus/coverage gives illusion of deep testing while stuck on rejections | Seeds, structured mutation, and critical-path metrics |
| R6 | Crash artifacts/corpora hold secrets or fuzzer hits real services | Synthetic data, least privilege, and egress limits |
| R7 | Failed/interrupted campaigns or unaddressed findings still report clean | Gates, result statuses, triage, and revision evidence |

### 3.3. Scope and limits must be locked down

Each target needs an owner, entry point, format, assumptions, dependencies, revision/artifact, platform, and untestable exclusions. A parser target must not be reported as if it fuzzed the entire system's authentication, networking, storage, and concurrency.

Never call production or use real credentials to find error-inducing data. Features capable of sending emails, webhooks, payments, or writing external data must route through controlled fixtures/isolation. Stubbing external-boundary side effects may be necessary, yet never replace authorization checks with an always-allow mock and claim authorization was verified.

## 4. Turning security requirements into oracles

### 4.1. An oracle needs an observation point

| Oracle type | Property to verify | Appropriate observation point |
| --- | --- | --- |
| Crash/exception | Zero unexpected internal errors on in-scope inputs | Out-of-contract exceptions, exit status, and crash traces |
| Memory | Zero memory errors per suitable detector | Memory-checking runtime/instrumentation on native parts if applicable |
| Time/resources | Inputs do not exceed specified budgets unhandled | Supervisor, CPU/RAM, byte counters, and cancellation outcomes |
| Authorization | Subjects read/write/execute only granted actions | Independent decisions, storage/signer/event sinks, and data state |
| Integrity/state | Rejections leave no partial data; retries do not duplicate effects out of contract | Snapshots, events/outbox, jobs, and idempotency keys |
| Data leakage | Responses/errors/logs omit out-of-scope data or fixture secrets | In-scope outputs, including logs/traces and crash artifacts |
| Semantic relations | Serialize–parse preserves meaning or two handlers align per contract | Semantic comparison model, not necessarily byte equality |

Oracles must separate valid rejections from internal bugs. A cleanly defined exception for invalid input may be right behavior. Crashes or timeouts likewise do not auto-confirm exploitable vulnerabilities; they are signals to triage by reachability, impact, and product limits.

### 4.2. Example contract for report import

The illustrative profile uses these requirements; numbers are example design parameters, not universal standards:

| ID | Requirement and measurable boundary |
| --- | --- |
| REP-FZ-01 | Input body max 256 KiB in bytes; exceeding threshold must be rejected before unbounded processing. |
| REP-FZ-02 | JSON must match schema with zero unknown fields or duplicate keys; container nesting depth max 32, root object/array counts as depth 1. |
| REP-FZ-03 | Max 1,000 items; numeric fields and types follow schema without coercing out-of-range values. |
| REP-FZ-04 | Only authorized principals access corresponding reports; tenant comes from auth context, never self-declared body data. |
| REP-FZ-05 | Rejected inputs create no usable report, issue no link, and emit no business success events. |
| REP-FZ-06 | Responses/errors/logs expose zero secrets or another principal/tenant's data. |

If the product accepts compressed formats, add decompressed size, entry count, and path limits per contract. For example, 2 MiB post-decompression might be set, yet that limit must be tested in the matching decoder; a non-decompressing JSON target cannot prove it.

### 4.3. Differential and metamorphic oracles

Comparing two parsers or versions can reveal differences, though neither side is automatically the ground truth. Define canonical behavior and permitted differences, such as error formatting or output field order. An old parser accepting bad data is no reason to force a new parser to keep that bug.

For round-trips, `parse(serialize(model))` can be required to preserve model meaning within valid domains. Byte equality is unnecessary if the format allows alternate encodings. These properties aid bug hunting without replacing authorization oracles or proving every canonicalization is safe in all contexts.

## 5. Designing trustworthy harnesses

### 5.1. The harness is part of the verification system

A **harness** translates fuzzer-generated inputs into target calls, sets up environments, checks oracles, and outputs evidence on failure. It must be small enough to understand while preserving real production controls: parsers, limit checks, permission policies, and in-scope sinks.

Never strip authorization checks to boost executions per second and then report results for permission requirements. Never catch all exceptions or `Throwable` and return "invalid input," as assertion failures, internal bugs, or resource errors get masked. Catch only contract-defined rejection errors; anything else must surface as a signal.

### 5.2. Pseudocode for a parser target

```text
fuzz_report_parser(input_bytes):
    fixture = fresh_pure_parser_fixture()
    try:
        before = snapshot_observable_side_effects(fixture)
        try:
            result = production_report_parser.parse_with_limits(
                input_bytes,
                max_input_bytes=256KiB,
                max_container_depth=32,
                max_items=1000,
                reject_unknown_and_duplicate_fields=true
            )
            outcome = ACCEPTED(result)
        catch DeclaredInvalidReport:
            outcome = REJECTED

        assert no_unauthorized_io_or_side_effect(before, fixture)
        if outcome is ACCEPTED:
            assert schema_and_numeric_invariants_hold(result)
            assert result.item_count <= 1000
            assert semantic_round_trip_holds_for_valid_model(result)
    finally:
        release_fixture_resources(fixture)
```

Functions and options express responsibilities, not standard APIs providing built-in guarantees. The actual parser must enforce corresponding limits rather than merely passing arguments in the harness and assuming the library obeys them. Cleanup belongs in mechanisms guaranteed to run on normal/error exits; full process crashes are handled by supervisors and isolated environments.

Narrow catching avoids hiding assertions or internal bugs. Validity of `DeclaredInvalidReport` also needs inspection: a wrapper converting all failures into this exception drops signals even when the harness looks right.

### 5.3. Stateful targets need an independent model

For the reporting service, a harness can pick principal A/B from authenticated fixture identities, create reports, grant/revoke permissions, read, delete, and retry. It must not fabricate an arbitrary "trusted" context bypassing authentication if that layer is in scope.

A reference model tracks permissions and report state per approved rules; after each action, compare responses and real side effects against allowed outcomes. Never use the target's own permission function as the sole oracle, as the same defect can sit in both execution and checking.

Example sequential flow: A creates report → B tries reading → A grants B access → B reads → A revokes → B tries reading again. The example contract requires new operations after revocation commits to be denied. If the product uses active leases/links, the oracle must accurately describe the accepted window instead of assuming otherwise.

Fuzzing sequential chains does not prove concurrency safety. To test TOCTOU or interleavings, use targets and scheduling/synchronization controls capable of recording execution order and permission-decision timing oracles.

### 5.4. Reset and repeatability

Each case needs deterministic initial state: fixture data, caches, globals, clocks, auxiliary seeds, and temp resources. State leaking between inputs causes false positives or bugs that disappear when run standalone.

If reusing processes for speed, test reset mechanisms and run multi-iteration state/resource checks. Isolating each case in a fresh process limits state pollution yet may miss leaks appearing only in long-lived processes; choose based on goals rather than assuming equivalence.

## 6. Corpora, dictionaries, and mutation strategies

### 6.1. Seeds to reach deep logic and seeds to probe failure edges

Initial corpora should hold small/large valid inputs, schema/feature variants in scope, and invalid inputs near critical boundaries. For the report example, include seeds near byte limits, depths 31/32/33, item counts 999/1,000/1,001, bad encodings, duplicate keys, wrong numeric types, and differently permissioned fixture report IDs.

Harness input-size bounds must permit crossing product limits. For instance, generators can emit up to 512 KiB to test bodies over 256 KiB; if the harness truncates every input to 256 KiB before calling the target, it never verifies oversized rejection.

Right-sized inputs still need valid schema/semantics to test legitimate paths. A 256 KiB seed with broken syntax does not prove the system accepts valid documents at the boundary.

### 6.2. Preserving structure while breaking targeted constraints

Dictionaries can hold field names, format tokens, and contract boundary values. Structure-aware mutation keeps structural scaffolding to reach deep logic while altering one property like item count, length relationships, IDs, or action ordering.

Do not generate only valid inputs: include unknown fields, trailing data, incomplete formats, and feature combos. Nor break formatting indiscriminately: send enough cases into authorization, storage, and state decisions so oracles there get chances to trigger.

### 6.3. Treating corpora as sensitive artifacts

Seeds should use synthetic data with owners, versions, and scope. Corpora may accumulate code-like strings, malformed documents, or crash-captured data; never open or run them casually with privileged tools.

Corpus minimization can keep coverage-expanding cases, yet verified security reproducers must be saved as contracted regressions even if they add no new edges. Never delete an authorization test simply because its coverage overlaps another seed.

When sharing corpora/crashes, enforce access controls, redact data, and keep secrets or real customer data out of unapproved channels. Redaction must preserve reproduction conditions or clearly note limitations if both cannot coexist in one shared copy.

## 7. Resource budgets and execution environments

### 7.1. Separating product limits from campaign limits

Limits like 256 KiB or depth 32 belong to the example's input contract. Worker RAM caps, watchdog timers, and total campaign durations belong to test operations. A resource-capped worker killing a run does not prove the product rejected the input cleanly.

The reference profile sets illustrative parameters:

| Attribute | Value and interpretation |
| --- | --- |
| Max fuzzer-generated input size | Up to 512 KiB to probe beyond the product's 256 KiB body limit |
| Stateful sequences | Max 32 actions per case; individual actions and payloads carry separate caps |
| Per-case watchdog | Over 1 second elapsed logs a timeout for triage; supervisor kills worker no later than 2 seconds from case start |
| RAM per worker | Max 512 MiB enforced via process/cgroup or equivalent; do not confuse with a heap-only cap |
| Egress | Only authorized fixtures and test services; zero route to production |
| PR affecting targets | Run full mandatory corpus/regressions plus 10-minute discovery campaign for relevant targets |
| Periodic campaign | 2 hours per critical target per operational schedule, with an owner processing results |

Numbers are not universal defaults for all parsers or CI runners. Size them to contracts and runner capacity, tracking CPU/wall time, total process memory, temp disk, and worker counts. Never raise caps blindly to make a timeout vanish without root-cause understanding.

A 10-minute campaign does not mean every input was tested. Mandatory corpora must finish, engines need valid health, and all error signals must follow gate rules. Runs aborted by infrastructure before completion must never report as completed with zero findings.

### 7.2. Supervisors and resource cleanup

Watchdogs must monitor what can hang, not just a waiting thread. Canceling a future does not guarantee native parsers or child processes stopped. Provide verified termination/isolation and cleanup of child processes, temp files, sockets, fixture data, and runner slots.

When a case exceeds RAM, times out, or receives a signal, isolate the result and metadata for triage. Distinguish inputs causing unbounded product resource growth from under-provisioned runners, broken network fixtures, or unsuitable deadlines. Both fail runs, yet causes and fixes differ.

Never grant host admin privileges, mount production secrets, or attach signing/release permissions to fuzz workers simply because they run in CI. Generated inputs can steer parsers, filesystems, or network paths; the test environment itself must bound blast radius when targets fail.

### 7.3. Engine health signals

Record loaded targets, executed corpus, completed cases, duration, watchdog statuses, coverage feedback if used, and active oracles. Uninvoked targets, unloaded corpora, or lost instrumentation signals must fail as configuration/campaign errors.

For coverage-guided fuzzing, run a health seed with a known execution path and confirm the engine receives matching feedback. Never judge a fuzzer effective merely because the process stays alive printing rising counters. An engine feeding every input into a stub or rejecting wrapper may never touch the target needing protection.

## 8. Reproduction, minimization, and triage

### 8.1. What must a finding retain?

Minimum records need target/oracle, original input or action sequence, protected failing artifact reference, revision and artifact digest, harness/corpus/config, platform/runtime, build/instrumentation options, limits, and fixture conditions. Stateful/concurrency cases need initial state, auxiliary clocks/seeds, and key execution schedules if relevant.

An engine's RNG seed alone rarely guarantees reproduction once engines, corpora, thread schedules, or environments change. Keep the exact input/sequence and invocation context. Input digests identify cases yet cannot substitute for reproducer payloads when re-running.

Crash artifacts can hold raw bytes, stack traces, memory dumps, or fixture data. Set suitable access permissions and retention; never print raw inputs to public logs. When sharing, supply authorized redacted versions while preserving links to originals.

### 8.2. Reproduce and minimize

```text
triage_fuzz_signal(signal):
    preserve_original_case_and_execution_context(signal)
    replay = run_reproducer_on_matching_target(signal)
    classify_product_bug_harness_bug_or_environment_issue(replay)

    if signal_is_confirmed:
        minimal = reduce_input_or_sequence_preserving_relevant_oracle(signal)
        verify_original_and_minimal_cases(signal, minimal)
        record_impact_reachability_and_owner()
        add_required_regression_with_expected_behavior()
```

Functions depict responsibilities. Minimization must preserve the exact failure condition and oracle; for action sequences, deleting create/permission steps might trigger a different error instead of the original flaw. Store both original and minimized cases with evidence rather than overwriting originals immediately when shorter inputs appear.

Grouping by stack trace or error message aids coordination yet does not prove identical root causes. Two distinct flaws can crash inside the same helper, and one flaw can yield multiple stack traces. Verify grouping decisions so affected scope is not lost.

### 8.3. Security assessment and fix verification

Triage must verify whether inputs are reachable from untrusted parties, target privileges, data/resource impact, and remaining controls. Never call every exception a vulnerability, nor ignore an authorization bug simply because it did not crash.

In the example profile, confirmed security findings and untriaged unexpected crashes/hangs on sensitive targets block affected new releases until disposed per policy. Incoming signals require triage within 24 hours; real-world impact or data exposure signs trigger incident response immediately without waiting for timers.

Fixes must make reproducers/regressions behave properly, keep legitimate paths working, and re-fuzz relevant targets. Never just special-case the exact crashing bytes while leaving the general flaw intact. If using policy-permitted exceptions, the example profile caps them at 7 days with an owner and zero auto-renewal; exceptions do not erase defects.

## 9. Integration into CI and the development lifecycle

### 9.1. Complementary execution layers

Small verified regressions should run early and deterministically. Short PR campaigns focus on impacted targets; longer campaigns deepen exploration on critical targets. Longer budgets cannot make up for wrong oracles or harnesses skipping real code.

```text
fuzz_gate(candidate):
    targets = affected_and_required_targets(candidate, trusted_policy)
    for target in targets:
        verify_harness_fixture_and_feedback_health(target)
        require required_corpus_and_regressions_pass(target, candidate)
        campaign = run_bounded_discovery(target, candidate, approved_budget)
        require campaign.completed_with_valid_health
        require no_unresolved_blocking_signal_or_finding(campaign, target)

    bind_results_to_candidate_harness_config_and_corpus()
    authorize_gate_result_for_exact_candidate()
```

Policies selecting targets and pass rules must come from authoritative sources. Never let a PR drop hard targets, catch all errors, or slash budgets to self-approve that change. Editing mandatory harnesses/oracles/corpora directly affects evidence quality and requires matching reviews.

### 9.2. Revisions and run statuses

Reports must bind source revision/artifact, harness, dependencies/runtime, platform, corpus, and engine configuration. Results from prior commits, different platforms, or altered oracles do not carry over to the current candidate.

Distinguish at least: completed passing, blocking findings, infra/harness errors, aborted, and insufficient data. Canceled runs must never flip to success simply because no crash was saved. Campaigns finishing on budget can record complete per contract; conclusions still apply only to the executed time and scope.

### 9.3. Maintaining targets after bug fixes

When schemas, parsers, native libraries, permission models, or workflows change, update corpora/models and re-check assumptions. Old reproducers may need adapters to preserve business meaning, yet never delete them merely to fix a red build without justified decisions.

Monitor uninvoked targets, lost coverage feedback, sharp drops in deep-reaching inputs, and recurring findings. Metrics must reveal gaps rather than creating incentives to inflate execution counts by dropping checks or side-effect oracles.

## 10. Verifiable security requirement matrix

Requirements below belong to the illustrative profile. Feature owners are accountable for product invariants; test/platform teams own harnesses/runners/gates; security supports impact assessments and exceptions. Assign concrete owners and values when adopting.

| ID / risk | Requirement | Enforcement point | Acceptance evidence |
|---|---|---|---|
| FZ-01 / R1, R2 | Targets require owners, scope, entry points, requirements/oracles, and untested exclusions; parsers and services cannot report identical scope. | Target profile and review | AC-01: identifies exact tested layers, including critical stateful paths. |
| FZ-02 / R2 | Oracles must catch relevant authorization/integrity/resource violations, not just crashes or status codes. | Model, assertions, and sink observers | AC-02: fixtures returning unauthorized success or creating pre-error effects are caught. |
| FZ-03 / R3 | Harnesses must invoke real in-scope controls, catch errors narrowly, and never mask assertions/internal bugs. | Harness and health tests | AC-03: out-of-contract fault fixtures are not turned into valid input rejections. |
| FZ-04 / R4 | Cases require deterministic resets/initial states and full reproduction conditions, including sequences/clocks/schedules where relevant. | Fixtures, supervisor, and reproducers | AC-04: standalone and interleaved runs reproduce accurately; state leaks detected. |
| FZ-05 / R1, R5 | Corpora/mutations must reach valid paths, semantics, and above-limit boundaries without pre-truncating inputs before tested controls. | Corpus, generator, and review | AC-05: bytes/depth/items on both sides of thresholds reach target and oracle. |
| FZ-06 / R4, R6 | Runners must cap RAM/time/egress, kill overdue workers, and clean resources without unnecessary production privileges. | Sandbox and supervisor | AC-06: hung/OOM fixtures or banned network calls stay contained with accurate status. |
| FZ-07 / R3, R5 | Instrumentation/feedback and target invocation require health checks; lost signals never count as clean runs. | Engine health and gate | AC-07: stubbed targets or broken feedback mark campaigns unqualified. |
| FZ-08 / R4, R7 | Findings preserve raw inputs/context, undergo triage, preserve errors when minimized, and have owners; never merge by stack alone. | Reproducer store and triage workflow | AC-08: original/minimized cases reproduce target oracle with full metadata. |
| FZ-09 / R1, R2, R7 | Fixes require requirement regressions, working valid paths, and re-fuzzing; results bind to exact revision/config/platform. | CI regressions and fuzzing | AC-09: reproducers fail on flawed build, pass on fix, and preserve invariants. |
| FZ-10 / R7 | Affected PRs run mandatory corpus/regressions and 10-min campaigns; periodic 2-hr campaigns per profile; aborted/errored runs never succeed. | CI/gate and operational schedule | AC-10: missing corpora, aborted runs, or blocking findings prevent gate passing. |
| FZ-11 / R6 | Corpora/crashes/logs enforce access controls, synthetic data, and secret redaction without sending raw inputs/dumps out of bounds. | Artifact store, logs, and egress | AC-11: fixture sensitive markers are protected while reproducers remain manageable. |
| FZ-12 / R7 | Signals triaged within 24h; blocking findings not ignored; permitted exceptions max 7 days, scoped, non-auto-renewing. | Finding/exception management and gate | AC-12: deadlines, dispositions, and expirations enforced/observed accurately. |

## 11. Tests and acceptance criteria

### 11.1. Verifying the fuzzing mechanism

Use harmless targets and fault fixtures, synthetic data, test principals, and counted sinks. Some cases deliberately seed defects into fixtures to test whether harnesses/oracles catch them; that tests mechanism health rather than substituting production targets with mocks to declare the product safe.

All time limits need start/end points and acceptable measurement tolerances; use controlled clocks for expiration checks. Observe results at targets, state/sinks, supervisors, and gates, not just final stdout lines.

### 11.2. Acceptance criteria

**AC-01 — Targets and scope, traces to FZ-01.**

Create parser, service, and action-sequence targets for the example. Profiles must state which REP-FZ requirements are tested where and which dependencies remain out of scope. A parser-only report cannot mark authorization requirement REP-FZ-04 passed. Control verification includes owners, revisions, and active oracles per claimed target.

**AC-02 — Non-crash oracles, traces to FZ-02.**

Provide a fixture erroneously returning B's report to A without throwing, plus a variant returning an error after invoking signer/emitting events. Oracles must catch both unauthorized data and side effects violating REP-FZ-04/05. After fixing the fixture per model, valid cases succeed while unauthorized ones create zero prohibited effects.

**AC-03 — Narrow catching and harness fidelity, traces to FZ-03.**

Trigger a declared format error, an out-of-contract internal error, and an assertion failure in the fixture. Only the valid format error classifies as rejection; the other two must surface as signals. Test a wrapper converting all errors to rejections or replacing permission checks with always-allow; health checks/reviews must catch it and block using it as security evidence.

**AC-04 — Resets and reproducers, traces to FZ-04.**

Run case X alone, run Y then X, and re-run X with a clean fixture. Initial states and oracles must stay consistent per contract; cache/permission leaks from Y must not mask X's bug. Stateful cases preserve full create/grant/revoke/read chains; schedule-sensitive targets reproduce relevant clocks/schedules. An engine seed without input/context is not a complete reproducer record.

**AC-05 — Boundaries and deep reachability, traces to FZ-05.**

Supply valid documents constructed at exact lengths `256 KiB - 1`, `256 KiB`, and an oversized `256 KiB + 1`; the two within bounds are not rejected merely for hitting limits, while the oversized one is blocked per contract. Test depths 31/32/33, items 999/1,000/1,001, duplicate keys, unknown fields, and bad encodings/numeric types. Verify targets receive true bytes without harness truncation. Corpora must include cases reaching deep logic rather than all halting at byte zero.

**AC-06 — Resources and isolation, traces to FZ-06.**

Run fixtures that hang, consume controlled RAM, and try connecting to prohibited fixture destinations. Past 1 second yields a timeout signal; workers terminate by 2 seconds per profile, RAM obeys the 512 MiB cap, and unauthorized egress is blocked. Check child processes, temp files, and slots post-termination. Never treat worker killing as proof the target returned a clean limit error.

**AC-07 — Feedback and target health, traces to FZ-07.**

Run a health seed through a target with known execution signals; engines using coverage guidance must record matching target/coverage feedback. Disable instrumentation, point entry points to stubs, or fail corpus loading; campaigns must enter error/unqualified states. Rising counters in wrappers cannot substitute for evidence that target code was actually called.

**AC-08 — Triage and minimization, traces to FZ-08.**

Create a fixture finding with a long input or multi-step sequence. Save original and metadata, then minimize; both original and minimal inputs must reproduce the target violation on the exact target. If a minimized input only triggers a different setup error, it cannot replace the original cause. Create two faults sharing a stack trace to verify grouping never auto-closes an unanalyzed finding.

**AC-09 — Regressions and fixes, traces to FZ-09.**

Verified reproducers must fail the oracle on the flawed build and meet expected behavior on the fix candidate. Run valid, boundary, and related targets per profile; fixes blocking only one specific byte sequence while same-bug variants still violate fail verification. Test submitting reports from mismatched revisions/platforms or outdated harnesses; gates must reject them as evidence for new candidates.

**AC-10 — Gates and incomplete runs, traces to FZ-10.**

Run mandatory corpora/regressions and PR campaigns within the 10-minute budget; verify periodic campaigns run under the 2-hour profile with owners. Deliberately abort runs, inject worker infra failures, skip a mandatory regression, or leave blocking findings unresolved; none may yield success merely for lacking new crash saves. Completing discovery on budget with valid health and conditions is distinct from aborted runs.

**AC-11 — Sensitive artifacts, traces to FZ-11.**

Place a fixture secret marker inside a controlled crash artifact. Raw bytes/dumps must not enter stdout, comments, or unauthorized stores; under-privileged principals cannot download artifacts. Redacted shared copies preserve links to originals and state whether reproduction persists. Verify runners hold zero production credentials and make zero out-of-scope calls to real endpoints.

**AC-12 — Deadlines, dispositions, and exceptions, traces to FZ-12.**

Record signals at `t0`, measure triage within 24h, and check owners/dispositions. Blocking security findings or untriaged sensitive crashes/hangs cannot be dismissed as "fuzz flaky." Policy-permitted exceptions match exact target/revision/risk with max 7 days; past expiration or condition changes, gates reject stale records. Real-impact signals escalate immediately to incident workflows.

### 11.3. Acceptance conditions and conclusion limits

FZ-01–FZ-12 require owners, configs, target/candidate-matched evidence, and AC-01–AC-12 results. Cases here are acceptance specifications, not claims of execution on a specific system.

Runs finding zero violations support conclusions only for the executed scope, oracles, corpora, budgets, and environment. They do not prove absence of logic flaws, side channels, races, misconfigurations, or unexplored inputs. Those require suitable complementary requirements and verification methods.

## 12. Example linking findings to the development lifecycle

For the report importer, the team chooses a parser target for REP-FZ-01–03, a service target for REP-FZ-04–06, and a stateful model for permission grant/revocation. Corpora mix deep-reaching valid data with specified boundaries; runners use only fixtures and test privileges.

The fuzzer generates a sequence where B reads a report after permissions were revoked. The process does not crash, yet the model and sink counters catch the violation. The team preserves sequence/context, reproduces, minimizes, and diagnoses stale permission-cache invalidation rather than lumping it with parser bugs.

The fix updates the permission/cache decision point, regressions retain the minimal sequence alongside valid, retry, and never-granted cases. CI runs on the new candidate, re-fuzzes affected targets, and binds reports to harnesses/corpora/configs. Findings close only upon verified fix evidence and authoritative approval.

Fuzz testing delivers value when explored inputs meet accurate oracles and accountable handling workflows. Security requirements define what must not occur; harnesses and environments enable observation; reproducers and regressions carry those lessons into future development cycles.
