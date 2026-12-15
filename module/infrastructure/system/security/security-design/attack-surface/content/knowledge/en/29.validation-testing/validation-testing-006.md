# Input Fuzz Testing

## Lesson Objectives

After this lesson, you will be able to explain fuzz testing and its role in validating the attack surface; choose appropriate input surfaces, parsers, and trust boundaries to test; design harnesses, seed corpora, mutation strategies, and test oracles; distinguish coverage-guided, mutation-based, generation-based, property-based, and protocol-aware fuzzing; detect crashes, memory corruption, parser differentials, resource exhaustion, and logic flaws; and triage, reproduce, fix bugs, and safely integrate fuzzing into CI/CD. You will also know how to restrict scope, protect data and services, manage findings, and prove remediation with regression tests.

## 1. What is fuzz testing?

**Fuzz testing (fuzzing)** is a technique that automatically generates, mutates, or replays a wide variety of inputs to observe how a program handles them. The goal is to uncover abnormal behavior that manually written test cases may miss, such as crashes, unhandled exceptions, memory corruption, parser disagreements, inconsistent states, or excessive resource consumption.

A fuzzer can generate random inputs, mutate valid inputs, synthesize data from grammars/schemas, or explore execution paths guided by coverage. Inputs are fed into a **target** (a function, parser, API, service, or protocol implementation) through a **harness** (the environment that invokes the target and inspects results). An **oracle** decides which behaviors count as failures.

High-level flow:

~~~text
Seed corpus / input model
        |
        v
Mutation or generation engine
        |
        v
Input normalization and limits
        |
        v
Harness -> Target under test
        |
        v
Crash / sanitizer / invariant / timeout / coverage
        |
        v
Triage -> Minimize -> Reproduce -> Fix -> Regression corpus
~~~

Fuzzing does not replace unit tests, integration tests, code reviews, threat modeling, or penetration testing. It complements them by systematically exploring a broad, hard-to-predict input space.

## 2. Why is fuzz testing important for the attack surface?

An attack surface has many points that accept data from outside or from other components: APIs, file uploads, message queues, webhooks, protocols, parsers, imports/exports, configurations, archives, images, documents, tokens, and RPCs. Every entry point can receive incomplete, malformed, anomalous, or intentionally crafted data.

Fuzzing helps:

- Find missing or inconsistent input validation.
- Detect parser crashes, memory safety bugs, and boundary-value handling flaws.
- Uncover differences among gateways, proxies, frameworks, and backends when interpreting the same input.
- Test limits on size, depth, element counts, timeouts, and concurrency.
- Detect state machines mishandling out-of-order messages or retries.
- Verify assumptions across trust boundaries and data flows.
- Find bugs in libraries, codecs, and dependencies shared across many services.
- Build a regression corpus to prevent bugs from reappearing.

A parser called from a public API can be a critical entry point. A parser that only receives internal messages still needs testing if another producer can publish data or a compromised workload can write to the queue.

## 3. Distinguishing fuzzing from other testing techniques

| Technique | Approach | Complementary Role |
|---|---|---|
| Unit testing | Tests explicitly written cases | Confirms expected behavior and prevents regressions |
| Boundary testing | Tests chosen boundary values | Covers known limits |
| Property-based testing | Generates data and checks properties/invariants | Finds counterexamples to general rules |
| Fuzz testing | Generates/mutates many inputs and observes behavior | Discovers unanticipated cases |
| Static analysis | Analyzes source/bytecode without executing the target | Identifies risky patterns and data flows |
| Dynamic analysis | Observes the program during execution | Detects runtime, memory, and behavioral bugs |
| Penetration testing | Tests exploitability within an approved scope | Evaluates real-world attack paths |

Property-based testing and fuzzing can be combined. A property such as "parsing then serializing preserves the canonical value" can be tested across thousands of automatically generated inputs.

## 4. Basic terminology

- **Target:** the function, binary, service, endpoint, or protocol implementation under test.
- **Harness:** code or environment that feeds inputs to the target, sets up state, and observes outputs.
- **Seed corpus:** the initial set of inputs, typically containing valid inputs representing key branches.
- **Mutation:** altering a seed by inserting, deleting, flipping bytes, changing fields, or modifying structure.
- **Generation:** creating inputs from grammars, schemas, models, or constraints.
- **Coverage:** the extent of code/branches/states executed during a fuzzing run.
- **Feedback:** signals helping the fuzzer pick the next input, such as new coverage or crashes.
- **Oracle:** the rule that detects erroneous behavior.
- **Crash artifact:** the minimal or triggering input saved for reproduction.
- **Corpus minimization:** removing redundant inputs while preserving necessary coverage/behavior.
- **Reproducer:** the command, harness, seed, and configuration to reproduce a finding.
- **Flaky finding:** an intermittently reproducible failure caused by races, timing, environment, or nondeterminism.

## 5. Defining scope and safety rules

Fuzzing can generate high volumes of requests or malformed inputs. Before running, clearly define targets, environments, intensity, and permitted impact.

Minimum scope:

- Target, version, build ID, and owner.
- Environment: local, dedicated test, staging, or explicitly approved production.
- Entry points, routes, protocols, parsers, and downstream dependencies.
- Source identity and test credentials.
- Data classification; use only synthetic or approved data.
- Limits on request rate, concurrency, payload size, CPU, memory, and duration.
- Permitted network egress and destinations.
- Stop conditions, rollback, on-call contacts, and communication channels.
- Storage location for corpora, crash artifacts, logs, and retention.

Safety principles:

- Fuzz only systems owned by the organization or authorized in writing.
- Prefer isolated local/container targets or dedicated test environments.
- Never fuzz third-party public services or Internet-wide targets.
- Never use customer data, real credentials, or real secrets as seeds.
- Never allow automated tests to send real emails, process payments, delete data, or trigger real side effects.
- Block unnecessary egress and use least-privilege test identities.
- Enforce resource quotas, timeouts, rate limits, and a kill switch.
- Never run destructive payloads out of scope; the goal is observing input handling, not causing disruption.

If only production is available to check, prioritize config reviews, offline harnesses, canary endpoints, or constrained synthetic tests with change approval. Never assume "light fuzzing" is automatically safe.

## 6. Selecting input surfaces

Start from the entry point and data flow inventory. Identify where bytes or structured inputs enter a parser/handler.

| Input Surface | Examples | Characteristics to Fuzz |
|---|---|---|
| HTTP/API | Paths, queries, headers, bodies, cookies | Encoding, methods, duplicate fields, sizes, schemas |
| File upload/import | JSON, XML, YAML, PDF, images, archives | Parsers, compression, metadata, nesting, truncation |
| Authentication | Tokens, JWTs, SAML/OIDC responses, session blobs | Encoding, claims, signature boundaries, expiry, parsers |
| Network protocols | TLS framing, custom binary protocols | Lengths, state transitions, fragmentation, malformed frames |
| Messaging | Queue events, webhooks, RPC messages | Schemas, ordering, duplicates, replays, versions |
| Database boundaries | Query parameters, serialized fields, migration inputs | Types, encoding, constraints, transaction invariants |
| Configuration | YAML/TOML/JSON/env/config files | Unknown keys, types, nesting, defaults, precedence |
| Archives/documents | ZIP/TAR, office documents, media containers | Entry counts, paths, compression, malformed structures |
| CLI/IPC | Arguments, environment, pipes, local sockets | Quoting, delimiters, lengths, state, permissions |
| Cloud integrations | Event payloads, metadata responses, policy documents | Trust context, schemas, pagination, sizes, retries |

Do not fuzz only public endpoints. A file passed to a worker, a message from a partner, or a configuration loaded at startup can all be part of the attack surface.

## 7. Prioritizing targets

Not everything can be fuzzed at once. Select targets based on risk and observability.

Prioritization factors:

- Exposure level: Internet, partner, internal, privileged, or local.
- Sensitivity of downstream assets.
- Complexity of the parser/protocol and dependency count.
- Privileges of the process/worker handling the input.
- History of bugs, CVEs, crashes, or incidents.
- Extent to which inputs are attacker-controlled.
- Number of services sharing the parser/library.
- Feasibility of building a stable harness and oracle.
- Impact if the target crashes or exhausts resources.

Prioritize public parsers handling files or tokens with high privileges over low-exposure internal helpers. However, a shared library used across many services can have a large blast radius and needs library-level fuzzing.

## 8. Fuzzing approaches

### 8.1. Mutation-based fuzzing

Mutation-based fuzzers start from seeds and alter inputs:

- Bit/byte flips, insertions, deletions, and duplications.
- Altering delimiters, encoding, lengths, or magic values.
- Changing numbers, strings, nulls, booleans, and enums.
- Reordering or repeating fields.
- Truncating inputs at various offsets.
- Splicing segments across multiple seeds.
- Substituting boundary values and Unicode characters.

The advantage is simplicity—leveraging realistic inputs and often preserving enough structure to reach deeper parser paths. The disadvantage is that random mutations may break structure too early and fail to pass complex validation.

### 8.2. Generation-based fuzzing

Generation-based fuzzers synthesize inputs from grammars, schemas, or models—for example, generating JSON from an API schema, messages from a protobuf descriptor, or requests from a state machine.

Advantages:

- Produces many valid inputs that reach deep into business logic.
- Controls types, fields, and cross-field dependencies.
- Can focus on combinations of boundary values.

The disadvantage is needing to build and maintain grammars/schemas; if the model mirrors the implementation too closely, it may miss divergences in the parser.

### 8.3. Coverage-guided fuzzing

Coverage-guided fuzzers measure executed code paths/branches and prioritize inputs that yield new coverage. This is effective for parsers, codecs, and libraries with stable harnesses.

Coverage is not a complete measure of security. Executing a branch does not mean its logic is right; high code coverage does not prove every state or authorization path has been checked.

### 8.4. Grammar-aware and structure-aware fuzzing

Fuzzers that understand input structure can modify fields or nodes while keeping the format valid—for example, JSON AST mutation, XML tree mutation, or protocol message mutation.

Combine both valid and structurally malformed inputs to test:

- Parser acceptance/rejection.
- Schema validation.
- Semantic validation.
- Error handling and resource limits.
- Differences between pre-gateway and post-gateway parsers.

### 8.5. Stateful/protocol fuzzing

A protocol may depend on message ordering and session state. Stateful fuzzers generate sequences of operations rather than isolated single inputs.

Example:

~~~text
Connect -> Authenticate -> Create resource -> Update -> Close
~~~

Variants may include sending update before authenticate, duplicate creates, repeated closes, token expiration mid-flow, or out-of-order messages. Test only in test environments with synthetic resources.

### 8.6. Differential fuzzing

Differential fuzzing feeds the same input into two implementations or two versions and compares outputs. It helps find parser disagreements between proxies and backends, across runtime versions, or between serializers and deserializers.

A difference is not automatically a vulnerability. Determine the intended semantics, normalization rules, and whether the disagreement creates a bypass, data corruption, or security boundary mismatch.

### 8.7. Property-based fuzzing

Property-based testing generates many values and verifies invariants. Examples:

- Parsing valid inputs never crashes.
- Serializing then re-parsing preserves the same canonical value.
- Parsers reject data exceeding limits.
- Authorization never allows tenant A to read tenant B's resources.
- Idempotent operations create no duplicate side effects on retry.

Properties must be independent of the implementation to avoid tests simply confirming the same bug.

## 9. Harness design

The harness determines whether fuzzing reaches the intended code paths and produces trustworthy results.

A harness should:

- Accept input through a standard interface, such as a byte array or message object.
- Reset state between runs if the target requires clean state.
- Initialize mock dependencies or test fixtures.
- Invoke the target with timeouts/resource limits.
- Catch expected exceptions without masking abnormal crashes.
- Check invariants and outputs.
- Avoid external system calls or real side effects.
- Reproduce deterministically from a single input.
- Record build ID, target version, and seed ID.

A poor harness can mask bugs by catching all exceptions and returning success, or cause false positives via leftover state from prior inputs. Validate the harness before running long campaigns.

### 9.1. Parser harnesses

Parsers are often strong targets because they run in-process, need no network, and offer easy input control. A basic harness invokes the parser, checks the output contract, and releases resources.

Pseudocode:

~~~text
fuzz_one(input_bytes):
    if len(input_bytes) > MAX_INPUT:
        return

    result = parser.parse(input_bytes)
    if result is accepted:
        assert result conforms to documented invariants
    else:
        assert rejection is controlled and does not leak secrets
~~~

Do not catch and ignore every error. Crashes, sanitizer findings, timeouts, or invariant violations must be preserved for triage.

### 9.2. API harnesses

API harnesses can call handlers directly inside a test app or send requests to a dedicated service. Prefer in-process for speed and control; use integration harnesses when testing gateways, auth middleware, serialization, or network boundaries.

API harnesses need:

- Test tenants/users and synthetic credentials.
- Sandboxed databases/storage/queues.
- Cleanup or transaction rollbacks.
- Request rate/concurrency limits.
- No real emails, payments, or webhooks.
- Verification of status, response schemas, side effects, and audit events.

### 9.3. Native parser harnesses

For native or memory-unsafe parsers, use builds with sanitizers, symbols, and debug information. Isolate processes if crashes can halt the test runner; enforce memory/CPU limits and save failing inputs.

## 10. Seed corpora

A good seed corpus helps the fuzzer reach deeper code paths.

Seed sources:

- Valid inputs from schemas/specs and test fixtures.
- Minimal inputs for each message/format.
- Inputs covering each version or feature.
- Regression tests from previously fixed bugs.
- Synthetic samples representing real data without PII/secrets.
- Handcrafted edge cases.
- Valid protocol sequences.

Seeds should be small, diverse, and categorized. Do not put logs or customer files directly into a corpus. Strip credentials, tokens, identifying metadata, and unnecessary data.

Corpus management:

- Tag ID, format, source, version, and expected behavior.
- Hash files to detect duplicates.
- Minimize inputs while retaining essential features.
- Review seeds before committing.
- Separate public, internal, and sensitive corpora.
- Retain crash reproducers per policy.
- Monitor corpus size and execution time.

## 11. Mutation strategies and boundary values

Effective mutation must cover syntactic, structural, and semantic errors.

Mutation categories:

- **Length:** 0, 1, maximum limit, over limit, length mismatches.
- **Encoding:** malformed UTF-8, Unicode normalization, null bytes, invalid sequences.
- **Structure:** missing/extra fields, duplicate keys, deep nesting, empty/large arrays.
- **Type:** string instead of number, boolean instead of object, null for required fields.
- **Ordering:** swapping field/message order, duplicating or reordering events.
- **Numeric:** negative, zero, max/min, overflow boundaries, exponents, and precision.
- **Path/identifier:** separators, case, percent-encoding, reserved characters.
- **Compression/archive:** entry counts, metadata, truncated streams, ratio boundaries.
- **State:** token expiry, duplicate operations, retries, disconnects, and reconnects.

Do not fuzz only completely random inputs. Near-valid inputs often penetrate deeper into application logic and yield higher-value findings.

## 12. Test oracles and behaviors to detect

A fuzzer needs to know what constitutes abnormal behavior. Without an oracle, a campaign can run for hours collecting hard-to-interpret output.

Common oracles:

- Process crashes or unexpected terminations.
- Memory sanitizers: out-of-bounds, use-after-free, double-free, undefined behavior.
- Unhandled exceptions or disallowed panics.
- Timeouts or resource consumption exceeding budgets.
- Invariant/business rule violations.
- Parser accepting out-of-schema inputs or rejecting valid inputs.
- Two implementations interpreting the same input differently on security-relevant fields.
- Unauthorized side effects or partially mutated state.
- Authorization/tenant isolation invariant violations.
- Missing audit events or misrecorded actors/outcomes.

An HTTP 500 may warrant investigation, though not every 500 is a vulnerability. An HTTP 400 may be correct behavior for bad input. Oracles must distinguish safe rejection from crashes, leakage, or state corruption.

## 13. Memory safety and runtime instrumentation

For native code, sanitizers and runtime instrumentation help reveal hard-to-spot bugs.

Signal types:

- AddressSanitizer: certain out-of-bounds memory accesses, use-after-free.
- UndefinedBehaviorSanitizer: certain undefined behaviors in C/C++.
- MemorySanitizer: certain reads of uninitialized memory.
- ThreadSanitizer: data races under suitable configurations and workloads.
- Leak sanitizers/profilers: memory leaks or resource growth.
- Runtime assertions and invariant checkers.

Select instrumentation suited to the target and toolchain. Sanitizer builds can run slower than production builds and may not reflect every runtime behavior; use them to find bugs, then verify in appropriate build configurations.

## 14. Resource exhaustion and denial of service

Inputs can cause a parser or service to consume excessive resources without crashing.

Check:

- Payload size and decompressed size.
- Nesting depth, object count, field count, and alias expansion.
- CPU time and memory allocations.
- Regex/backtracking and algorithmic complexity.
- Queue backlogs, retry storms, and concurrency.
- Connection/session exhaustion.
- File descriptors, threads, sockets, and temporary storage.
- Timeout propagation and cancellation.

Set clear budgets per iteration. Stop the campaign if the target breaches agreed thresholds. Never send huge payloads or extreme concurrency to production to "see if it crashes".

## 15. Fuzzing API and web inputs

For HTTP/APIs, fuzz each input layer and observe how components interpret them.

### 15.1. Request components

- Path segments and path normalization.
- Query parameters, duplicate parameters, and parameter ordering.
- Header names/values, duplicate headers, and case handling.
- Cookies and session encoding.
- JSON/XML/form/multipart bodies.
- Content-Type, Content-Length, and transfer framing.
- Methods, versions, and route fallbacks.
- Unicode, percent-encoding, and canonicalization.

### 15.2. Security-relevant oracles

- Do gateway and backend resolve the same route?
- Is authorization applied to the exact canonical resource?
- Do duplicate parameters bypass policy or alter validated values?
- Do rejected requests cause side effects?
- Do parser errors leak stack traces or secrets?
- Are rate limits and request size limits enforced consistently?

HTTP fuzzing must use test gateways/backends and synthetic accounts. Never direct high request volumes at unauthorized systems.

## 16. Fuzzing file, document, and archive parsers

File parsers typically have large input spaces, rich metadata, and native dependencies.

Example targets:

- Image decoders and thumbnail generators.
- PDF/document previewers.
- XML/JSON/YAML importers.
- ZIP/TAR/archive extractors.
- Audio/video codecs.
- Font, metadata, and binary resource parsers.
- Backup/restore readers.

Test dimensions:

- Empty, truncated files, or magic bytes mismatching extensions.
- Inconsistent headers/lengths/checksums.
- Duplicate, missing, or mistyped metadata.
- Deeply nested objects/archives and high entry counts.
- Compression ratios and decompressed sizes.
- Unusual path entries and filenames inside a sandbox.
- Unsupported versions/features.
- Inconsistent parser outputs across libraries/versions.

File fuzzing should run inside a sandbox with a mock filesystem, non-root privileges, no secrets, and blocked network egress. Never extract or open fuzzed files in production/shared directories.

## 17. Fuzzing protocols and state machines

Protocol fuzzing must test both framing and interaction sequences.

Dimensions:

- Length prefixes, delimiters, and frame boundaries.
- Fragmentation, coalescing, and partial messages.
- Version negotiation and unsupported features.
- Invalid state transitions.
- Duplicate, replayed, reordered, and out-of-sequence messages.
- Disconnects/reconnects and timeouts.
- Authentication before/after messages.
- Concurrent requests and cancellation.

For stateful protocols, the harness must reset or create fresh sessions between test cases to avoid state leakage. When fuzzing sequences, save the full sequence and state setup for reproduction.

## 18. Differential fuzzing at trust boundaries

An attack path may pass through multiple parsers or normalization layers. The same input may be interpreted differently by a CDN, WAF, API gateway, framework, and backend.

Differential test design:

1. Select two implementations/layers to compare.
2. Define semantic equivalence for outputs, not merely byte-for-byte equality.
3. Generate valid and near-valid inputs.
4. Send inputs in a test environment.
5. Compare routes, identities, parsed fields, authorization decisions, and side effects.
6. Classify discrepancies: expected normalization, compatibility issue, or security boundary mismatch.

Do not assume every discrepancy is a vulnerability. Focus on discrepancies that allow a gateway to pass a request while the backend interprets it as a different resource/action, or vice versa.

## 19. Fuzzing authorization and tenant isolation

Fuzzing is not limited to parsers. Combinations of principals, roles, tenants, object IDs, actions, and states can be generated to test invariants.

Example invariants:

- A tenant A user cannot read or modify tenant B objects.
- Read-only roles cannot perform write/delete/export operations.
- Expired or wrong-audience tokens are never accepted.
- Revoked resources cannot continue to be accessed via stale caches beyond policy limits.
- Denied requests produce no side effects.
- Retrying with the same idempotency key never creates duplicate transactions.

Use synthetic tenants/users and clearly owned fixtures. Never fuzz by altering IDs against real customer data or triggering real payment/authorization actions.

## 20. Coverage and campaign effectiveness

Coverage helps evaluate whether the fuzzer is reaching deeper into the target.

Metrics:

- Function/line/branch coverage suited to the target.
- Unique paths or coverage edges.
- Input executions per second.
- Corpus size and corpus growth.
- Unique crashes/sanitizer findings.
- Timeout/hang rates.
- Resource usage and campaign stability.
- Time from finding to reproducer and fix.
- Percentage of findings converted into regression tests.

Do not optimize solely for executions per second. A fast fuzzer that fails early validation or lacks an oracle can be ineffective. Rising coverage does not automatically reduce risk; map targets and findings back to attack surfaces/assets.

## 21. Campaign design and duration

A campaign needs clear objectives, configurations, and exit criteria.

A campaign record should include:

- Target/build/version/commit.
- Harness and fuzzer/tool versions.
- Seed corpus hash/version.
- Mutation/generation configuration.
- Sanitizer/runtime flags.
- CPU/memory/worker quotas.
- Start/end times and duration.
- Environment and network scope.
- Coverage snapshot.
- Crash/hang counts and finding IDs.
- Accountable owner and triage status.

Run smoke fuzzing on pull requests or nightly; schedule longer campaigns periodically or pre-release for critical parsers. Choose duration per target based on risk, throughput, and budget. Never use "ran for 24 hours" as absolute proof that a target is safe.

## 22. Triaging findings

Fuzzing can produce many similar artifacts or unstable errors. Triage separates real bugs, duplicates, harness defects, and expected rejections.

Workflow:

1. Save the failing input, command, build ID, seed, and environment.
2. Re-run the input on the exact same target/harness version.
3. Identify crash, sanitizer, timeout, invariant, or differential mismatch.
4. Check whether the harness reset state properly and whether the oracle is valid.
5. Minimize the input to strip unnecessary parts.
6. Group duplicates by stack trace, root cause, and code location.
7. Determine reachability from entry points and attacker control.
8. Identify process privileges, assets, and impact.
9. Assess reproducibility and confidence.
10. Create a finding with owner, severity, evidence, and remediation.

Do not assign every crash the same severity. A crash in a test-only utility differs from memory corruption in a public parser running with broad privileges. Conversely, a DoS crash on a public endpoint can still have high impact.

## 23. Reproduction and minimization

A valuable finding needs a small, reliable reproducer free of sensitive data.

Reproduction details:

- Minimal input or sequence.
- Target version/commit and build flags.
- Harness/fuzzer version.
- Environment and dependencies.
- Safe command to run the test.
- Expected behavior and observed behavior.
- Appropriately redacted stack trace/sanitizer report.
- Reproduction rate and dependent conditions.

Minimization can drop bytes, fields, nodes, or messages while preserving the failure. Keep the original in an evidence store per policy; do not overwrite it with the minimized sample if forensic preservation is needed.

## 24. Severity and attack-path context

Severity of a fuzz finding must be evaluated by how an attacker can deliver the input to the target and the consequences of the bug.

Factors:

- Public, partner, internal, or privileged entry point.
- Authentication/authorization requirements.
- Whether an attacker controls the full input or only part of it.
- Privileges and network access of the parser process.
- Downstream assets that can be read, modified, or disrupted.
- Whether the crash is remotely repeatable or requires a local file.
- Whether memory corruption can affect confidentiality/integrity/execution.
- Presence of sandboxing, resource limits, rate limits, and monitoring.
- Number of services sharing the parser/library.
- Exploitability, confidence, and preconditions.

Record impact, likelihood, exploitability, and confidence separately. Do not infer remote code execution from a sanitizer report alone; equally, do not downplay DoS if an attacker can trigger it cheaply from a public endpoint.

## 25. Remediation and regression corpus

When fixing bugs, address the root cause rather than adding a localized check just for the discovered input.

Remediation may include:

- Validating schemas/types/ranges before processing.
- Fixing parser bounds, ownership, lifetimes, and error handling.
- Replacing outdated libraries or configuring parsers safely.
- Limiting size, depth, decompression ratio, and timeouts.
- Normalizing inputs consistently across proxies/gateways/backends.
- Enforcing authorization and tenant scope at the server/data layer.
- Isolating parsers from secrets and reducing process privileges.
- Adding rate limits, quotas, circuit breakers, and monitoring.

After fixing:

1. Add the minimized reproducer to the regression corpus.
2. Write a deterministic test for the root cause.
3. Run the target with sanitizers and a short fuzz campaign.
4. Verify valid behavior is not broken.
5. Check other versions/consumers sharing the parser.
6. Verify alerts/logs and resource limits.
7. Record finding closure evidence and residual risk.

The regression corpus must be reviewed and must contain no secrets, PII, or proprietary files outside permitted storage scopes.

## 26. Integrating fuzzing into CI/CD

Not every campaign belongs in every pull request.

| Stage | Testing | Objective |
|---|---|---|
| Pull request | Unit/property tests and short smoke fuzz | Detect regressions quickly |
| Merge/main | Corpus replay and sanitizer tests | Protect the main branch |
| Nightly | Quota-bounded coverage-guided campaigns | Discover new inputs |
| Pre-release | Targeted campaigns for critical parsers/APIs | Assess release risk |
| Dependency update | Corpus replay and differential tests | Detect behavior drift |
| Incident fix | Regression reproducer and retest | Prevent bug recurrence |

Pipelines must:

- Pin fuzzer/toolchain versions.
- Store corpora and crash artifacts with access control.
- Cap CPU, memory, duration, and parallelism.
- Distinguish expected timeouts from findings.
- Prevent untrusted PRs from accessing secrets or production credentials.
- Isolate runners and block out-of-scope egress.
- Assign triage owners and SLAs for findings.
- Avoid auto-publishing artifacts containing sensitive inputs.

## 27. Example: fuzzing a JSON parser in an import API

A service accepts JSON imports via API, validates the schema, and sends a message to a worker. The worker runs with permission to read object storage and write to the tenant database.

Test plan:

1. Create schema fixtures for valid import types.
2. Generate inputs with missing/extra fields, duplicate keys, wrong types, nested arrays, Unicode, and numeric boundaries.
3. Bound payload bytes, nesting depth, and item counts.
4. Use a test tenant, test bucket, and sandboxed database.
5. Verify the parser does not crash, time out, or exhibit abnormal memory growth.
6. Verify schema rejections emit no messages and create no side effects.
7. Verify tenant ID is taken from server-side context, ignoring client-supplied fields.
8. Verify errors return safe reason codes and audit events record outcomes.
9. Save every input causing crashes or invariant violations.
10. Minimize inputs, fix parser/validation, and add regression tests.

Primary oracles:

- Valid inputs are processed per schema.
- Invalid inputs are rejected cleanly.
- No messages or database writes occur when validation fails.
- Cross-tenant reads/writes are impossible.
- CPU/memory/time remain within budget.
- Audit events contain actor, tenant, outcome, and request reference; raw payloads are not logged.

## 28. Example: property-based test for tenant boundaries

A property can verify that every returned object belongs to the verified principal's tenant.

~~~python
from hypothesis import given, strategies as st

@given(
    caller_tenant=st.uuids(),
    object_tenant=st.uuids(),
    object_id=st.uuids(),
)
def test_read_never_crosses_tenant(caller_tenant, object_tenant, object_id):
    principal = test_principal(tenant_id=caller_tenant)
    resource = test_object(id=object_id, tenant_id=object_tenant)

    result = read_object(principal, resource.id)

    if caller_tenant != object_tenant:
        assert result.is_denied_or_not_found()
    else:
        assert result.is_allowed()
        assert result.object.tenant_id == caller_tenant
~~~

This is an illustrative example; `test_principal`, `test_object`, and `read_object` must use isolated fixtures. Tests should check side effects, caches, and the repository layer, not just HTTP responses. If an API intentionally hides existence with 404, the oracle must accept those semantics.

## 29. Common mistakes when deploying fuzzing

- **Harness swallowing exceptions:** catching all errors and returning success blinds the oracle.
- **Unreset state:** prior inputs pollute later inputs, creating flaky results.
- **Using only random inputs:** parsers reject too early without reaching deep business logic.
- **Unrepresentative seeds:** corpus lacks critical formats, versions, or states.
- **Missing oracles:** counting requests without checking invariants or side effects.
- **Unbounded resources:** fuzz campaigns exhaust runners or services.
- **Fuzzing at the wrong boundary:** testing a parser directly while bypassing normalization/auth layers that need evaluation.
- **Not saving reproducers:** findings cannot be verified or turned into regression tests.
- **Not triaging duplicates:** multiple crashes with the same root cause get counted as separate findings.
- **Equating coverage with security:** high coverage does not prove the absence of vulnerabilities.
- **No owner:** crash artifacts pile up unfixed.
- **Putting real data into corpora:** creates another store of PII/secrets and leakage risk.
- **Unbounded production fuzzing:** risks outages and real side effects.

## 30. Input fuzz testing checklist

- [ ] Target, owner, build/version, and environment are defined?
- [ ] Scope, permissions, rate, concurrency, time, and stop conditions are approved?
- [ ] Input surfaces and trust boundaries are inventoried?
- [ ] Parser, protocol, API, file, message, and configuration inputs are classified?
- [ ] Harness resets state, isolates dependencies, and reproduces reliably?
- [ ] Seed corpus includes valid, boundary, and regression cases?
- [ ] Mutation/generation strategy fits the target's structure?
- [ ] Oracle detects crashes, sanitizers, timeouts, invariants, and side effects?
- [ ] Resource limits for input size, CPU, memory, time, and concurrency are enforced?
- [ ] Fuzz runners use non-secret test identities, synthetic data, and egress restrictions?
- [ ] Campaigns track coverage, executions, crashes, timeouts, and corpus metrics?
- [ ] Crash artifacts include build ID, command, seed, and environment for reproduction?
- [ ] Findings are minimized, deduplicated, assessed in attack-path context, and assigned owners?
- [ ] Root causes are fixed and the regression corpus is updated?
- [ ] CI/CD separates smoke fuzz, nightly, and pre-release campaigns?
- [ ] Artifacts/corpora are protected from PII, secrets, and unauthorized access?
- [ ] Incident/stop procedures exist if the target experiences load or side effects?

## Conclusion

Input fuzz testing reveals how applications handle unexpected data across entry points, parsers, and trust boundaries. Effectiveness depends on choosing targets by risk, building trustworthy harnesses and oracles, combining valid seeds with mutation/generation, bounding resources, and keeping the test environment safe. Every finding must be reproduced, minimized, linked to assets and attack paths, fixed at the root cause, and added to the regression corpus. When smoke fuzzing, nightly campaigns, and pre-release testing are integrated into CI/CD, organizations catch input handling bugs early and reduce the chance of old bugs returning.
