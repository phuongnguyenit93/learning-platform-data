# Triaging Warnings, Fixing Root Causes, and Adding Regression Tests

Analyzers provide evidence about suspicious paths or states in a program. A finding is not automatically a verified bug. To turn a warning into a code quality improvement, a reviewer must understand what the rule is claiming, trace the data flow or control flow, verify API contracts and callers, make an evidence-based disposition, fix the root cause, and add regression tests.

The lesson **"Triaging Warnings, Fixing Root Causes, and Adding Regression Tests"** belongs to the **Comprehensive Practice** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The module builds understanding of static analysis of Java source code and bytecode, control flow, data flow, abstract interpretation, bug detection rules, and security risks, while developing skills in reading warnings, spotting false positives, and integrating analyzers into IDEs, builds, and CI.

In this practice lesson, we work through a Java service containing a repository querying a database, a component reading a directory, and an adapter calling an internal API. The simulated report contains real defects, a finding requiring verification, and a warning that may be a false positive due to a resource ownership transfer contract. Rule IDs and reports are training data only and do not represent a specific analyzer product.

End-to-end workflow:

1. Read the rule's claim and locate the exact position/symbol.
2. Trace the relevant source, propagation, sink, or lifecycle.
3. Inspect callers, contracts, exception paths, and actual configuration.
4. Assign an evidence-backed disposition: confirmed issue, false positive, unknown, duplicate, or out of scope.
5. Fix the root cause while preserving valid business behavior.
6. Write regression tests reproducing the defect and confirming expected behavior.
7. Re-run tests and the analyzer on the same scope, verifying reports and CI.

## 1. Distinguishing Alerts, Findings, and Verified Bugs

These concepts are related yet not synonymous:

| Concept | Meaning | Example |
| --- | --- | --- |
| Alert / diagnostic | Notification emitted by a tool | Line 42 has a SQL injection alert |
| Finding | Specific rule result on concrete code and configuration | HTTP input reaches a SQL statement across two methods |
| Defect / bug | Actual behavior violating requirements or defined properties | A user can alter query syntax |
| False positive (FP) | The finding's claim is false within the verified scope and conditions | Analyzer does not understand an API transferring resource ownership to the caller |
| False negative (FN) | Real defect exists yet the analyzer did not report it | Input passes through an internal wrapper to an unmodeled SQL sink |
| Unknown / needs review | Insufficient evidence to conclude | Unknown whether an internal validator can return null |

A finding can be true per the rule yet not a severe business bug. For example, a complexity rule flagging an overly complex method is a maintainability violation against a chosen threshold; the team still decides priority. Conversely, a security finding can be critical even if it appears on a rarely invoked branch.

**Do not mark FP solely because you could not reproduce it with a test.** Concurrency bugs, path traversal, or injection may require rare conditions. When evidence is lacking, keep `UNKNOWN` or `NEEDS_REVIEW` and record what must be verified.

## 2. Reading the Report and Building a Finding Dossier

A useful report usually includes these fields:

| Field | Review question |
| --- | --- |
| Rule ID / rule name | Which property is the rule checking? |
| Severity | What is the potential impact under policy? |
| Confidence | How confident is the engine about the analysis path? |
| File, line, symbol | Which location and method are affected? |
| Primary location | Is this the source, sink, dereference, or violation site? |
| Code flow / trace | Along which path did data or control arrive here? |
| Source / sink / sanitizer | Which entry, usage, and sanitization operations were recognized? |
| Message / rationale | Why does the rule consider this an issue? |
| Analyzer version / ruleset | Under which configuration was this result produced? |
| Baseline / fingerprint | Is the finding new, old, or matched against prior results? |

Severity and confidence are two distinct axes. Severity describes impact if the claim holds; confidence describes analytical certainty. A High-severity, Medium-confidence finding still needs early triage, yet should not be presented as a confirmed bug.

### Triage Record Template

```text
Finding ID:
Rule:
Commit / analyzer version:
Module / symbol:
Claim:
Evidence inspected:
Caller / contract / environment:
Disposition:
Root cause:
Fix:
Regression test:
Reviewer / review date:
```

This template helps others understand the decision weeks later or when upgrading analyzer versions. Avoid single-word dispositions like `ignore` without rationale.

## 3. Practice Context and Simulated Report

Suppose the application has three components:

- `CustomerRepository`: looks up customers by email in a database.
- `DirectoryCounter`: counts entries in a directory.
- `ProfileAdapter`: normalizes names via an internal API.

Illustrative analyzer report:

| ID | Rule | Severity | Location | Initial status |
| --- | --- | --- | --- | --- |
| F-01 | SQL injection | High | `CustomerRepository.findByEmail` | Needs triage |
| F-02 | Resource leak | Medium | `DirectoryCounter.count` | Needs triage |
| F-03 | Possible null dereference | Medium | `ProfileAdapter.displayName` | Contract unclear |
| F-04 | Resource not closed in callee | Medium | `StreamProvider.open` | Possible ownership transfer |

The goal is not to close every finding at any cost. We verify each claim and fix only with evidence. F-01/F-02 will turn out to be real defects; F-03 stays unknown until its contract is verified; F-04 may be a false positive in the callee if ownership is validly transferred and callers close the resource.

## 4. F-01 — Verifying SQL Injection with a Source-to-Sink Trace

Initial code:

```java
final class CustomerRepository {
    private final DataSource dataSource;

    CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    List<String> findByEmail(String email) throws SQLException {
        String sql =
            "SELECT email FROM customers WHERE email = '" + email + "'";

        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement();
             ResultSet rows = statement.executeQuery(sql)) {
            List<String> result = new ArrayList<>();
            while (rows.next()) {
                result.add(rows.getString("email"));
            }
            return result;
        }
    }
}
```

The analyzer reports that untrusted `email` data is concatenated directly into a SQL statement and passed to `executeQuery`.

### Reading the Data Flow

| Component | In this example | Question |
| --- | --- | --- |
| Source | `email` parameter received from request/caller | Can the caller control the value? |
| Propagation | String concatenation into `sql` | Does data affect query syntax? |
| Sink | `Statement.executeQuery(sql)` | How does this API execute the assembled SQL? |
| Sanitizer/parameterization | None | Does anything separate data from syntax? |

Do not look only at the `executeQuery` line. Trace backward to the source and check whether input can alter statement structure or is safely bound as a value.

### Verifying Exploitation Conditions

- Does `email` come from an untrusted HTTP, message, file, or API caller?
- Does the query concatenate values directly into the SQL string?
- Are placeholders and `PreparedStatement` absent?
- Does any helper or sanitizer genuinely alter semantics?
- Does the database driver execute this statement in the usual way?
- Is there input validation in a controller, and does it prevent SQL syntax changes?

A regex validating email format does not replace a parameterized query. Data matching email syntax must still be passed as data, never concatenated into SQL syntax.

Disposition: `CONFIRMED_ISSUE`. Evidence-backed claim: caller-controlled data is concatenated into a SQL sink. This defect must be fixed at the query construction layer.

## 5. Fixing the Root Cause: Parameterized Query and Resource Management

Fix:

```java
final class CustomerRepository {
    private final DataSource dataSource;

    CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    List<String> findByEmail(String email) throws SQLException {
        String sql = "SELECT email FROM customers WHERE email = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, email);

            try (ResultSet rows = statement.executeQuery()) {
                List<String> result = new ArrayList<>();
                while (rows.next()) {
                    result.add(rows.getString("email"));
                }
                return result;
            }
        }
    }
}
```

Two meaningful changes:

1. Placeholder `?` keeps `email` separate from SQL syntax; `setString` binds data per JDBC.
2. `Connection`, `PreparedStatement`, and `ResultSet` are all managed with try-with-resources, so they close on normal exit or exception.

Do not merely swap `Statement` for `PreparedStatement` while still concatenating input into a dynamic query fragment. Placeholders are for **values**; table names, column names, keywords, or dynamic SQL clauses typically cannot be bound as values. If an identifier must be selected dynamically, use a fixed allowlist or mapping from an internal enum, never direct concatenation of arbitrary caller strings.

### Checking for Unintended Behavioral Changes

- Normal emails still return the right customer.
- Non-existent emails return an empty list.
- Strings with quotes or SQL characters are treated as ordinary data.
- JDBC exceptions are still propagated/handled per current contract.
- Resources are closed on every exit path.

## 6. Adding a Regression Test for SQL Injection

A regression test must fail on the old code and pass on the new code. Suppose the test fixture populates a database with one customer `alice@example.test`.

```java
@Test
void treatsSqlMetacharactersAsLiteralEmailData() throws Exception {
    assertEquals(
        List.of("alice@example.test"),
        repository.findByEmail("alice@example.test")
    );

    assertTrue(
        repository.findByEmail("' OR '1'='1").isEmpty()
    );
}
```

The test should run against a real test database or JDBC-compatible test database configured by the project. The fixture must ensure only Alice's record exists and data resets between tests. With the original concatenated code, the payload can make the `WHERE` condition unexpectedly true; with placeholders, the payload is merely a value to match.

### Adding Edge Cases

- Empty or null email per repository contract.
- Strings longer than business limits.
- Unicode characters.
- Single quotes and wildcard characters.
- Database returning multiple rows.
- Exception during query execution.

Do not create dozens of redundant tests. Pick representative cases covering the contract and verified failure path.

## 7. F-02 — Analyzing Resource Leaks Across All Exit Paths

Initial code:

```java
final class DirectoryCounter {
    long count(Path directory) throws IOException {
        Stream<Path> entries = Files.list(directory);
        return entries.count();
    }
}
```

`Files.list` returns a `Stream` holding a system resource that must be closed. Calling `count` is a terminal operation, yet **a terminal operation does not automatically close the stream**. If the method is invoked repeatedly, resources can leak.

### Tracing the Lifecycle

| Stage | Question |
| --- | --- |
| Acquire | Which API allocates the resource? |
| Use | Does an operation consume the stream? |
| Close | Is there try-with-resources or `close` in `finally`? |
| Exceptional path | If `count` throws an exception, is the resource closed? |
| Ownership | Does this method retain the resource or transfer it to the caller? |

Here the method creates the stream and consumes it internally; it does not return the stream to the caller. Therefore, the method owns the resource and must close it locally.

### Fix

```java
final class DirectoryCounter {
    long count(Path directory) throws IOException {
        try (Stream<Path> entries = Files.list(directory)) {
            return entries.count();
        }
    }
}
```

Try-with-resources closes the stream even when the terminal operation throws an exception. If multiple resources are needed, multiple resources can be declared in the same header; they are closed in reverse order.

## 8. Regression Testing for Resource Closure

A test checking only the file count confirms business output yet does not directly prove the stream was closed. You can extract the listing operation into a small dependency to verify lifecycle.

```java
@FunctionalInterface
interface DirectoryLister {
    Stream<Path> list(Path directory) throws IOException;
}

final class DirectoryCounter {
    private final DirectoryLister lister;

    DirectoryCounter(DirectoryLister lister) {
        this.lister = lister;
    }

    long count(Path directory) throws IOException {
        try (Stream<Path> entries = lister.list(directory)) {
            return entries.count();
        }
    }
}
```

Test using an `onClose` callback:

```java
@Test
void closesDirectoryStreamAfterCounting() throws Exception {
    AtomicBoolean closed = new AtomicBoolean(false);
    DirectoryLister lister = ignored ->
        Stream.of(Path.of("a"), Path.of("b"))
            .onClose(() -> closed.set(true));

    DirectoryCounter counter = new DirectoryCounter(lister);

    assertEquals(2L, counter.count(Path.of(".")));
    assertTrue(closed.get());
}
```

This example uses JUnit Jupiter and Java with `Path.of`. If the project uses older Java, substitute a compatible API. The test directly checks the stream close callback; an integration test against a real filesystem remains useful to verify wiring of the `Files.list` adapter.

### Testing the Exception Path

You can add a test where the stream throws during the terminal operation or use a resource wrapper with a close callback. The goal is to guarantee `close` still runs when processing fails. Avoid tests that assert only the returned count while ignoring the lifecycle property being fixed.

## 9. F-03 — Do Not Conclude Nullness Without Knowing the Contract

Code:

```java
final class ProfileAdapter {
    private final NameNormalizer normalizer;

    ProfileAdapter(NameNormalizer normalizer) {
        this.normalizer = normalizer;
    }

    String displayName(String rawName) {
        String normalized = normalizer.normalize(rawName);
        return normalized.trim();
    }
}
```

The analyzer reports `normalized` may be null at `trim`. This finding requires investigation. Read the contract and implementation of `NameNormalizer`, inspect all implementations, callers, and input data.

Questions:

- Is `normalize` permitted to return null?
- Are there different implementations per environment?
- Are existing nullness annotations understood by the analyzer?
- Can reflection, proxies, or dependency injection swap implementations?
- Which tests verify the contract?
- Should `displayName` return null, empty string, or throw an exception when there is no name?

### Two Ways to Fix Depending on Contract

**Case A — Contract permits null:** handle explicitly per business logic, e.g., return an empty string or raise a validation error. Do not pick a fallback arbitrarily if product requirements have not defined it.

```java
String displayName(String rawName) {
    String normalized = normalizer.normalize(rawName);
    if (normalized == null) {
        return "";
    }
    return normalized.trim();
}
```

Use this fallback only if empty string matches the contract. If null represents invalid data, throw an appropriate exception or return an error result per design.

**Case B — Contract guarantees non-null:** express the contract using tool-supported annotations, API docs, or analyzer models; verify implementations actually obey it. You can add a boundary assertion/guard to fail fast. Do not add a suppression merely to silence the warning while the contract remains unproven.

### Contract Tests

If `normalize` is allowed to return null, tests must verify how `displayName` handles that case. If the contract mandates non-null, test implementations to ensure they never return null on valid inputs and test that contract violations are handled explicitly. Keep `UNKNOWN` until contract and implementations are verified.

## 10. F-04 — Distinguishing a Resource Leak from Ownership Transfer

An API may open a resource and return it to the caller:

```java
final class StreamProvider {
    InputStream open(Path path) throws IOException {
        return Files.newInputStream(path);
    }
}
```

The analyzer may warn that the stream is unclosed in `open`. However, the method returns the `InputStream` to the caller and may be **transferring ownership**. If the contract states the caller must close it, not closing inside the callee is intentional.

Do not mark FP solely from the method name or the fact that it returns a resource. Check:

- Does API documentation state ownership is transferred?
- Do all callers in scope close the stream?
- Does any caller discard or hold the stream indefinitely?
- Are exceptions after receiving the resource handled properly?
- Does the analyzer understand the API's ownership annotations/contracts?

If the contract is clear and callers comply, the callee finding may be a false positive caused by a missing ownership model. If a caller fails to close, the real bug lies in that caller or along the ownership transfer path. If not all callers can be inspected, keep `UNKNOWN`.

### Proper Caller Usage

```java
try (InputStream input = streamProvider.open(path)) {
    return input.readAllBytes();
}
```

Try-with-resources places closing responsibility on the caller. For many callers or public APIs, consistent docs/annotations and lifecycle tests are needed. Any suppression, if needed, must be scoped to the exact rule/method, with the ownership contract rationale and caller evidence.

## 11. Disposition Table After Investigation

After reviewing all four findings, an illustrative outcome:

| Finding | Evidence | Disposition | Action |
| --- | --- | --- | --- |
| F-01 SQL injection | Caller controls input; input concatenated into SQL sink | CONFIRMED_ISSUE | Use `PreparedStatement`, test payload |
| F-02 Resource leak | Method allocates and retains `Stream`, never closes | CONFIRMED_ISSUE | Try-with-resources, test close |
| F-03 Possible null | `normalizer` contract unverified | UNKNOWN | Check implementations, annotations, and tests |
| F-04 Resource ownership | API transfers ownership; callers reviewed and close | FALSE_POSITIVE at callee, if evidence suffices | Add contract/model; narrow suppression if needed |

A false positive in one method does not mean the entire API is safe. Document the exact claim, scope, and evidence. If not all callers were reviewed, do not promote the label to a definite false positive.

## 12. Severity, Confidence, and Prioritization

You can use a priority matrix:

| Severity | Confidence | Handling |
| --- | --- | --- |
| Critical/High | High | Investigate immediately, fix or trigger security process |
| Critical/High | Medium/Low | Triage urgently, verify data path and exploitation conditions |
| Medium | High | Schedule into sprint or gate per policy |
| Medium | Low | Gather more evidence, check models/contracts |
| Low | High | Address alongside related changes or in backlog |
| Any | Unknown | Assign owner and review deadline; do not auto-suppress |

Do not sort solely by severity. A Medium finding may touch code handling every request; a High finding may sit in undeployed code. Exposure, reachability, data sensitivity, callers, exploitability, and remediation cost all affect prioritization.

## 13. Fixing Root Causes, Not Just Silencing the Analyzer

A good fix addresses the mechanism causing the bug:

| Finding | Surface fix | Root-cause fix |
| --- | --- | --- |
| SQL injection | Escape a few characters | Parameterized query; allowlist for dynamic identifiers |
| Resource leak | Call `close` at end of method | Try-with-resources guaranteeing all exit paths |
| Null dereference | Wrap in `try/catch NullPointerException` | Define nullness contract and handle at boundary |
| Path traversal | Strip `../` via `replace` | Canonicalize path, verify containment and policy |
| Weak authorization | Hide UI button | Enforce authorization check at server-side entrypoint |
| Concurrency defect | Add `sleep` so test passes | Fix synchronization, ownership, or state model |

A patch can make a finding vanish while leaving the bug intact. Manually escaping SQL via `replace` can miss encodings/database semantics. Catching `NullPointerException` can mask other errors in the method. Calling `close` only on the normal return path still leaks resources when an exception occurs.

### Checking Side Effects of Fixes

After each change, check:
- Did the public contract change?
- Do callers depend on old behavior?
- Did exception types/messages change?
- Did transaction or resource lifecycles change?
- Did performance degrade noticeably?
- Did it create a new false positive or break analyzer tracing?
- Is data/configuration migration needed?

## 14. Designing Valuable Regression Tests

A good regression test describes **the previously buggy behavior and the conditions triggering the defect**.

| Test type | Goal | Example |
| --- | --- | --- |
| Unit test | Check method logic and contract | Null input, empty input, boundary value |
| Integration test | Check real API/framework/database | `PreparedStatement` with test database |
| Resource lifecycle test | Check acquire/use/close | `onClose` callback or tracking stream |
| Security regression test | Ensure input does not alter query/path/command structure | SQL injection payload does not return all rows |
| Contract test | Check implementation obeys API contract | Normalizer never returns null if non-null promised |
| Negative control | Ensure safe cases are not flagged by rules | `PreparedStatement` bound value, valid ownership transfer |

### Tests Must Fail on the Buggy Code

A test that merely passes after the fix is not necessarily a regression test. Ask yourself:

- If the old code is restored, does the test fail?
- Does the assertion check the exact property being protected?
- Does the test depend on uncontrolled ordering or external state?
- Does the fixture reflect real callers, contracts, and environment?
- Does the test distinguish the bug being caught from valid exceptions?

For security defects, tests should verify observable effects, not merely assert that the method throws no exception.

## 15. Add the Test First or Fix the Code First?

An effective workflow:

1. Create a minimal test reproducing the bug on current code.
2. Run the test to confirm it fails for the right reason.
3. Fix the code.
4. Re-run the test and related tests.
5. Run the analyzer to confirm the finding is addressed.
6. Review the diff and check adjacent behavior.

For hard-to-reproduce bugs or tests risking destructive side effects, build the test on an isolated fixture first before fixing. For race conditions, do not rely on a flaky timing test; use appropriate concurrency primitives/test harnesses alongside happens-before reasoning.

### Do Not Write Tests Coupled to Implementation Text

If the fix uses `PreparedStatement`, a test checking only that source text contains `?` is brittle. An integration test confirming the payload is treated as literal data and does not alter result sets is far stronger. For resource leaks, checking a close callback directly is better than checking only the returned item count.

## 16. Re-running the Analyzer and Verifying the Exact Finding

After fixing, re-run the same analyzer/ruleset on the new commit. Verify:

- F-01 no longer has an unsafe data path from source to SQL sink.
- F-02 no longer leaks resources on any exit path.
- F-03 is resolved via tested contract/guard, or remains tracked as unknown.
- F-04 has a clear ownership contract and recorded disposition.
- New findings introduced by refactoring are not overlooked.
- Modules/source sets/bytecode were fully analyzed.
- The new report generated and parsed cleanly.

Do not look solely at a drop in warning count. Counts can drop because a rule was disabled, a module was skipped, or a source set was excluded.

### Comparing Before and After Reports

| Status | Interpretation |
| --- | --- |
| RESOLVED | Old finding is gone after a complete, compatible scan |
| UNCHANGED | Finding still exists |
| NEW | A new finding appeared |
| REINTRODUCED | Previously fixed finding reappeared |
| CHANGED | Severity, trace, or claim changed |
| UNKNOWN | Insufficient basis to compare |
| NOT_SCANNED | Corresponding scope was not scanned |

Mark `RESOLVED` only when rules, modules, bytecode, and reports are all valid. If a task timed out or was skipped, keep `UNKNOWN`/`NOT_SCANNED`.

## 17. Verifying in Build and CI

Example with Gradle Wrapper:

```bash
./gradlew clean test check
```

This is a generic command. Specific analyzer tasks depend on installed plugins; they may be dedicated tasks for SpotBugs, PMD, Checkstyle, or another analyzer. Inspect the project's task list and build configuration before using a specific task name.

With Maven:

```bash
mvn -B clean verify
```

If the analyzer is bound to the lifecycle, `verify` may run it; otherwise, invoke the appropriate goal/profile. Do not assume every plugin runs automatically just because the build succeeded.

### What Should CI Archive?

- Commit SHA and branch.
- JDK, build tool, analyzer/plugin versions.
- Ruleset/config hash.
- Modules/source sets and exclusions.
- Exit codes and task outcomes.
- Raw reports, SARIF/XML/JSON if available.
- Diff against baseline.
- Test reports.
- Scan completeness manifest.

The quality gate must fail or report incomplete when a required analyzer does not run, reports are invalid, or critical modules are skipped. Never let a pipeline turn green merely because a task was not wired into the lifecycle.

## 18. When to Use Suppressions and How to Document Rationale

Suppression is appropriate when a claim is verified not to apply or the analyzer does not understand a valid contract. Before suppressing, ensure:

- Specific rule ID.
- Exact finding identity or symbol.
- Verifiable technical rationale.
- Relevant contract/annotation/model.
- Owner and review date.
- Ticket or evidence.
- Narrowest possible scope.

Illustrative example:

```java
@SuppressWarnings("AnalyzerRule:OwnershipTransferred")
InputStream openForCaller(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

Rule names and annotations are examples only; use the actual syntax of your analyzer. Suppression comments or metadata should state that ownership transfers to the caller and point to the contract. If the tool supports custom models/summaries, centralized contract declarations may be preferable to per-callsite suppressions.

Do not use suppressions for:
- Unreviewed findings.
- Real bugs you lack time to fix right now.
- Noise caused by misconfigured scope.
- Entire packages/modules simply due to high warning volume.
- Findings that already disappeared after fixing the code.

## 19. Handling Findings That Persist After a Fix

If the analyzer still warns after a fix, do not rush to suppress. Check in order:

1. Is the analyzer reading the new commit's source/bytecode?
2. Did the build emit updated class files?
3. Is a cache stale or up-to-date check misfiring?
4. Does another module/callsite have the same error path?
5. Did the finding fingerprint mistakenly match an old result?
6. Is the rule claiming something different from what the team assumed?
7. Did the tool recognize your custom sanitizer/contract?
8. Does another path still reach the sink?
9. Is the finding a new issue in a caller after ownership transferred?

If needed, build a minimal reproducer with source, dependencies, JDK, tool version, and config. Never hand-edit reports to erase findings.

## 20. Finding Review Checklist

Before deciding, ask:

| Area | Question |
| --- | --- |
| Rule claim | What exactly does the rule say can happen? |
| Reachability | From which entrypoints can this call path be triggered? |
| Data flow | Can input control the data reaching the sink? |
| Control flow | Which guards/branches/exception paths govern the outcome? |
| Contract | Does the API guarantee nullness, ownership, or validation? |
| Environment | How does production config differ from test? |
| Evidence | Are trace, tests, caller review, or semantics available as basis? |
| Disposition | TP, FP, unknown, duplicate, or out of scope? |
| Fix | Was the root cause fixed? |
| Regression | Does the test fail on old code and pass on new code? |
| Re-scan | Did the analyzer run completely on the new revision? |
| Governance | Do suppressions/waivers have an owner and expiry? |

## 21. Group Capstone Practice

Divide the team into reviewer, developer, and CI owner roles.

### Reviewer Role

- Read all four findings F-01 through F-04.
- Record claims and evidence for each finding.
- Classify severity, confidence, and disposition.
- State what remains unknown.
- Do not rely on warning counts as the sole criterion.

### Developer Role

- Fix F-01 with a parameterized query.
- Fix F-02 with try-with-resources.
- Choose how to handle F-03 based on the agreed contract.
- Write before/after reproduction tests for every confirmed bug.
- Avoid broad suppressions.

### CI Owner Role

- Verify the analyzer is wired into the build lifecycle.
- Run tests and the analyzer on the same commit.
- Archive raw reports and scan manifest.
- Compare before/after findings.
- Configure the gate so skipped/partial tasks cannot pass.
- Verify suppressions have owners and expiration dates.

### Completion Criteria

- Every finding has a disposition and evidence.
- Real defects are fixed at their root causes.
- Regression tests protect fixed behavior.
- Relevant test suites pass.
- Analyzer reruns completely with a valid report.
- Unverified findings remain tracked as unknown.
- CI accurately reflects scan status.

## 22. Self-Check Exercises

### Exercise 1 — A Warning Is Not a Bug

The analyzer reports `PossibleNullDereference` at `value.trim()`. What must you inspect before assigning TP or FP?

### Exercise 2 — SQL Injection

A method validates input with an email regex and then concatenates it into SQL. Why is regex insufficient? What fix protects query syntax?

### Exercise 3 — Resource Lifecycle

`Files.list(path).count()` executes a terminal operation. Why can it still leak resources? Write the proper closing form.

### Exercise 4 — Ownership Transfer

A method opens an `InputStream` and returns it to the caller. When can a warning in the callee be a false positive? What evidence must be checked?

### Exercise 5 — Regression Test

A test only asserts that the method throws no exception on a SQL injection payload. Why is this assertion weak? What should be checked?

### Exercise 6 — Unknown

A custom normalizer has no annotations and its implementation has not been inspected. Should you suppress the nullness warning? Which status should be recorded?

### Exercise 7 — Root Cause

An analyzer warns of a resource leak on an exception path. Why is calling `close` right before the normal `return` insufficient?

### Exercise 8 — Post-Fix Report

An old finding disappeared, yet the module was skipped in the new scan. Can it be marked resolved? Why?

### Exercise 9 — Severity and Confidence

A finding has High severity yet Low confidence. Should it be ignored until the tool is more certain? What is the right triage approach?

### Exercise 10 — Post-Refactor Regression

After refactoring, F-01 disappears yet a new SQL finding appears in another repository. What must be checked before closing the old issue?

### Exercise 11 — Suppression

A finding is verified as an FP because the analyzer lacks an ownership contract. What information should the suppression contain?

### Exercise 12 — Green CI Yet Analyzer Did Not Run

Build and tests pass, yet the analyzer task was `SKIPPED`. Can you declare the quality gate passed? How must wiring or status be fixed?

### Exercise 13 — Resource Regression Test

Why does `assertEquals(2, counter.count(path))` not directly prove the stream was closed? Give a way to test lifecycle.

### Exercise 14 — Persistent Finding

After switching to `PreparedStatement`, the analyzer still reports SQL injection. List at least four possible reasons and how to verify them.

### Suggested Answers

1. Read `value`'s contract, implementations/callers, nullness annotations, guards, and branches before the dereference; check whether the environment can swap implementations. If data is missing, keep `unknown`.
2. Regex does not separate data from SQL syntax and can miss encodings/semantics. Use placeholders in `PreparedStatement` for values; allowlists for dynamic identifiers.
3. The stream from `Files.list` holds a system resource; terminal operations do not auto-close. Use try-with-resources.
4. The contract states ownership transfers to the caller, all callers close the resource, and the analyzer lacks an ownership model. Requires API docs/annotations, caller review, and lifecycle tests.
5. The test can pass even if the query returns all rows or wrong data. Assert the exact result set and that the payload is treated strictly as literal data.
6. No. Keep `UNKNOWN`/`NEEDS_REVIEW`, inspect implementations and contracts, and add annotations/models or guards/tests once semantics are understood.
7. An exception can occur before `return` and bypass `close`; try-with-resources ensures closing on both normal and exceptional exits.
8. No. A skipped module is `NOT_SCANNED`/`UNKNOWN`; the scan is insufficient to confirm the finding disappeared.
9. Triage early by potential impact, verify source/sink/entrypoint and exploitation conditions; do not present as a confirmed bug while evidence is lacking.
10. Verify code path, source/sink, module, and scan scope; the new finding may be a different bug path or the same root cause relocated. Do not close the issue merely because a fingerprint vanished.
11. Rule/finding identity, narrow symbol/scope, ownership rationale, contract/annotations, evidence, owner, creation date, and review deadline.
12. No. The gate must report incomplete/fail per policy. Fix build wiring so the task runs on the proper module; record task outcomes and valid reports.
13. The test checks only the return value without observing `close`. Inject a `Stream` with an `onClose` callback or tracking wrapper to assert the callback ran.
14. Build used stale class files; another query still concatenates strings; source/sink model was not updated; stale report/fingerprint; another module shares the path; rule claims something else. Check commit, bytecode, trace, all sinks, and report metadata.

## 23. Triage, Remediation, and Regression Completion Checklist

- [ ] Read rule ID, claim, severity, confidence, and code flow.
- [ ] Identified relevant source, propagation, sink, or lifecycle.
- [ ] Reviewed callers, contracts, annotations, and exception paths.
- [ ] Distinguished confirmed issues, false positives, and unknowns.
- [ ] Recorded evidence, commit, analyzer version, and reviewer.
- [ ] Fixed the root cause, not merely silenced the warning.
- [ ] Considered API contracts and affected caller behavior.
- [ ] Wrote a test that fails on the buggy code.
- [ ] Checked appropriate positive cases, negative controls, and boundary cases.
- [ ] Ran the relevant test suite.
- [ ] Re-ran the analyzer on the right revision and scope.
- [ ] Verified tasks were not skipped/partial/timed out.
- [ ] Verified reports are valid and finding statuses updated after matching.
- [ ] Any suppression is narrow, with rationale, owner, and review date.
- [ ] CI gate does not treat an incomplete scan as a pass.
- [ ] Remaining unknown findings have an owner and investigation deadline.

**Remember:** Triaging a warning is a decision grounded in claims and evidence. Trace data flow/control flow, check contracts and callers, distinguish real bugs from false positives or unknowns, fix the root cause, and write regression tests reproducing the exact faulty behavior. Then re-run the analyzer on the right commit, module, and ruleset, verifying both the report and scan status. **A finding is closed only with evidence of a fix and a complete verification run**; a warning vanishing because a task was skipped, a rule was disabled, or scope was narrowed is not a fix.
