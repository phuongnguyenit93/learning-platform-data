# Tool-Based Static Analysis and the Limits of Automated Rules

A piece of code may never have been executed and yet contain obvious signs of error: a variable declared and never used, an unreachable conditional branch, a potentially null value accessed directly, an SQL query concatenated from user input, or a secret committed into a repository. These issues can be detected by **analyzing work products without needing to execute the application**. This is the foundation of static testing and tool-based static analysis.

Tools such as linters, type checkers, static application security testing (SAST), dependency scanners, and secret scanners help detect risky patterns early, consistently, and in a way that integrates into development workflows. However, an automated warning does not automatically prove the product contains a defect; conversely, zero warnings do not prove the code is secure or business-correct. **Automated rules only check what they are designed, configured, and given enough context to recognize.**

This lesson belongs to the **Static and Dynamic Testing** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. Its content connects error, defect, failure; verification and validation; test conditions/cases/procedures; testing levels and types; data and environments; manual/automated selection; defect logging; and risk-based coverage. The focus is understanding how static analysis tools work, how to read and handle results, how to integrate them into CI, and the limitations that must be compensated by reviews, dynamic testing, security testing, and business evaluation.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what static analysis is and distinguish it from dynamic testing and manual reviews.
2. Identify tool categories: linting, type checking, static analysis, SAST, SCA, secret scanning, IaC scanning, and configuration quality checks.
3. Conceptually describe how tools use syntax, program structure, types, control flow, data flow, and rules to detect issues.
4. Distinguish **false positives**, **false negatives**, reproducible warnings, convention violations, and verified defects.
5. Evaluate severity and prioritize warnings based on exploitability, impact, scope, context, and mitigations.
6. Configure quality gates, baselines, suppressions, and warning triage workflows without losing critical signals.
7. Explain why static analysis results do not replace unit, integration, system, security testing, validation, or specialist reviews.
8. Build a feedback loop from warnings to code fixes, verification, regression, and rule improvements.

## 1. What Is Static Analysis?

**Static analysis** is inspecting source code or related work products without running the program along the actual behavior under test. Tools can analyze source code, bytecode, configurations, dependency manifests, build files, deployment scripts, schemas, or structured documents.

Static analysis can find:

- Invalid syntax or structure.
- Unused variables/functions, redundant imports, confusing branches.
- Data type errors and improper API usage.
- Potentially null/undefined values accessed unsafely.
- Data-flow paths risking untrusted input reaching sensitive operations.
- Passwords, tokens, or private keys placed in source.
- Dependencies with known vulnerabilities or unsupported versions.
- Infrastructure configurations with overly broad permissions or missing protections.
- Violations of architectural conventions, coding standards, or project policies.

Tools can run on every file save, in the IDE, pre-commit, on pull requests, in CI, or on a schedule. Outputs are typically lists of **diagnostics/findings** containing location, rule, severity, description, and fix suggestions.

### 1.1. Distinguishing Static Analysis, Dynamic Testing, and Reviews

| Activity | Object and How It Is Performed | Example Detection | Main Limitation |
| --- | --- | --- | --- |
| **Static analysis** | Reads/analyzes code, structure, types, flows, or configs without executing the app per test cases | Unused variables, data flow risking SQL injection | Does not fully observe runtime behavior and user context |
| **Dynamic testing** | Runs software with specific data/state, comparing actual vs. expected | API returns wrong total when applying a discount code | Only checks executed paths and conditions |
| **Manual review** | Humans read and evaluate requirements, designs, code, or results | Contradictory business rules, hard-to-maintain abstractions | Depends on knowledge, time, and discussion quality |
| **Static document testing** | Reading/reviewing requirements, designs, test cases, or docs before running the product | Acceptance criteria missing boundary rules | Does not prove the system executes correctly |

These activities complement each other. A linter can spot an unused variable; a reviewer can spot code using the wrong business concept; a unit test can prove a specific calculation is wrong; validation can uncover that users misunderstand the output. No single technique covers every quality question.

### 1.2. Static Analysis Is Not Necessarily Limited to Source Code Bugs

Some tools inspect:

- Container, pipeline, and infrastructure-as-code config files.
- Dependency manifests and lockfiles.
- SQL migrations, schemas, and permission policies.
- API definitions or data schema files.
- Deployment templates, policies, and security rules.

These work products can contain defects even when the program is not running. Tool scope must be stated clearly: an SAST scanning only a configured source directory does not mean deployment scripts and dependencies were checked.

## 2. How Do Analysis Tools View a Program?

Different tools use different techniques and depths of analysis. Understanding the concepts helps learners interpret warnings and recognize when a tool may miss or misreport issues.

### 2.1. From Text to Syntax Structure

A simple tool may search for strings or text patterns. For instance, it searches for `eval` calls or token-like strings. This is fast yet easily misses equivalent code and can trigger warnings in safe contexts.

A language-aware parser can transform code into an **Abstract Syntax Tree (AST)**. The AST represents structures such as function declarations, calls, conditionals, loops, and expressions. Rules can verify that a sensitive API is not called from an inappropriate layer or that a declared variable is used.

Example:

~~~javascript
function calculateTotal(price, quantity) {
  const debugLabel = "checkout";
  return price * quantity;
}
~~~

A linter can warn that `debugLabel` is unused. This is a redundant-code or convention issue, **not necessarily a defect causing wrong outputs**. Developers must check intent, policy, and context before acting.

### 2.2. Control Flow and Data Flow

**Control-flow analysis** examines which branches the program can traverse: conditionals, loops, returns, exceptions, and execution paths. It can detect unreachable code, unhandled branches, or variables used before receiving a valid value.

**Data-flow analysis** tracks how data is created, transformed, and used across functions or components. In security, a key technique is **taint analysis**:

- **Source:** where untrusted data enters, such as query parameters, request bodies, or file uploads.
- **Propagation:** data passed through variables, functions, and structures.
- **Sink:** where data is used in sensitive operations, such as SQL queries, OS commands, HTML, or file paths.
- **Sanitizer/validator:** context-appropriate validation or encoding steps that reduce risk.

If data flows from a source to a sink without appropriate safeguards, SAST can report a risky path. Results depend on how well the tool understands sources, sinks, frameworks, and sanitizers.

### 2.3. Type Checking and Type Inference

Type checkers verify whether a value is used consistently with declared or inferred types—for instance, passing a string into a numeric parameter, accessing a nonexistent property, or ignoring possible null values.

~~~typescript
type User = {
  id: string;
  email: string;
};

function welcome(user: User | null): string {
  return "Hello " + user.email;
}
~~~

A type checker can warn that `user` may be null before reading `email`. One fix is checking state:

~~~typescript
function welcome(user: User | null): string {
  if (user === null) {
    return "Hello";
  }
  return "Hello " + user.email;
}
~~~

Type safety catches certain errors before runtime, yet does not prove database data is always valid, user permissions are proper, or business content is accurate. A `number` type can still hold negative monetary amounts unless rules restrict it in the type/model.

### 2.4. Simple Rules vs. Interprocedural Analysis

Some rules inspect only one line or file. More complex rules trace data flows across multiple functions, modules, or frameworks. Wider analysis scope generally demands more compute resources and accurate configuration.

For example, warning about request data reaching an SQL query may require tracing:

~~~text
HTTP request -> controller -> service -> repository -> database driver
~~~

If a framework uses dependency injection, custom wrappers, or generated code, the tool needs configuration to understand the path. Otherwise, it may:

- Miss flows by failing to recognize a wrapper as a source/sink.
- Report false alarms by not knowing a function already validated/encoded data.
- Stop analysis at module or dependency boundaries.

### 2.5. Source Analysis vs. Build-Time Analysis

Some checks run directly on source; others must parse build configs, resolve dependencies, generate intermediate representations, or compile first. This does not make them dynamic testing: the application is still not run against business test cases.

However, if the build fails or dependencies fail to resolve, analysis results can be incomplete. Reports must state **what was scanned, what was skipped, and why**.

## 3. Common Categories of Static Analysis Tools

Product names and feature scopes vary by vendor. What matters is understanding which questions each tool category answers.

| Category | Objective | Example Detections |
| --- | --- | --- |
| **Linter** | Conventions, structure, suspicious code patterns | Unused variables, redundant imports, error-prone comparisons |
| **Formatter/style checker** | Formatting and presentation rules | Whitespace, import order, line length |
| **Type checker/compiler diagnostics** | Types and static program validity | Wrong argument types, nullability, nonexistent APIs |
| **General static analyzer** | Bug patterns, control/data flow, complexity | Potential null dereferences, unreleased resources |
| **SAST** | Vulnerability patterns in source/bytecode | SQL injection, command injection, path traversal, XSS |
| **SCA (Software Composition Analysis)** | Third-party components, versions, licenses, known vulnerabilities | Dependencies with CVEs or policy-incompatible licenses |
| **Secret scanner** | Potential committed secrets | API keys, tokens, private keys, credentials |
| **IaC/config scanner** | Infrastructure and deployment configurations | Unintentionally public storage, overly broad permissions, missing encryption |
| **Container/image scanner** | Packages and configurations inside images | Vulnerable OS packages, images running with excess privileges |
| **API/schema/policy checker** | Contract and policy consistency | Invalid schemas, breaking changes, policy violations |

One platform may bundle multiple categories in one dashboard. Do not infer from product names that every category is enabled. Check **rule sets, scanned directories/scope, versions, configurations, and completion status**.

### 3.1. Linters and Formatters

Linters look for bug-prone patterns or convention violations. Formatters standardize code presentation. Both typically provide fast feedback in IDEs or pre-commit hooks.

Example:

~~~python
def get_discount(price, rate):
    discount = price * rate
    unused_label = "promotion"
    return discount
~~~

A linter can warn that `unused_label` is unused; a formatter can normalize spacing or quotes. Learners should distinguish:

- **Style finding:** primarily about consistency/readability.
- **Code smell:** structural indicator that may increase bug risk or maintenance cost.
- **Potential bug:** pattern capable of causing wrong behavior.

Not every style warning should block merges. Teams should agree on conventions to prevent formatting from becoming personal debates.

### 3.2. Type Checkers and Compiler Diagnostics

Type checking catches errors before runtime, especially in statically typed languages or with strict checks enabled. Yet type checkers only enforce modeled constraints.

For instance, a function taking `amount` as a `number` can still receive `-100`, `NaN`, or an out-of-range business value if types/models do not express those constraints. Validation and rule-based tests are still needed.

### 3.3. SAST: Finding Security Risks in Code

SAST can inspect data flows, sensitive APIs, authentication handling, cryptography, and framework usage. An SQL injection example:

~~~python
# Insecure example: directly concatenating input into SQL
def find_user(cursor, user_name):
    query = "SELECT * FROM users WHERE name = '" + user_name + "'"
    cursor.execute(query)
~~~

A safer approach uses parameterized queries:

~~~python
def find_user(cursor, user_name):
    cursor.execute(
        "SELECT * FROM users WHERE name = ?",
        (user_name,)
    )
~~~

SAST can recognize string concatenation and warn. However, parameterized queries must match the driver and query structure; not all SQL positions can be parameterized equally (e.g., table/column names typically require separate allowlists). Nor should a sample fix snippet serve as sole proof; review, testing, and real data-flow evaluation remain necessary.

### 3.4. SCA: Dependency Analysis

Modern software relies on third-party libraries, frameworks, packages, container base images, and build components. SCA cross-checks component lists or dependency graphs against vulnerability databases and policies.

Outputs can include:

- Packages and versions with known advisories/CVEs.
- Transitive dependencies pulling risky components into the project.
- End-of-life versions or policy-noncompliant licenses.
- Available patches or alternative versions.

A CVE in a dependency **does not automatically mean the application is exploitable**. Check the actual version, configuration, whether code paths invoke the affected component, exploit conditions, and exposure. Conversely, seeing zero CVEs does not mean packages have no undisclosed flaws.

### 3.5. Secret Scanning

Secret scanners look for patterns resembling credentials or private keys in source, commit history, and sometimes artifacts. When a secret is detected:

1. Never copy the secret value into issues/chat/logs.
2. Verify via secure procedures whether the finding is a real secret or dummy data.
3. If a real secret was exposed, treat it as a security incident: revoke/rotate per procedure, assess access scope, and check usage history.
4. Remove the secret from source and switch to an approved secret management mechanism.
5. Add rules/pre-commit/CI checks to reduce recurrence.

Removing a secret from the latest commit does not necessarily purge it from Git history, artifacts, or clones. Handle exposure scope per procedure rather than merely closing the alert.

### 3.6. IaC and Deployment Configurations

Infrastructure as Code (IaC) describes resources and configurations in files. Tools can find:

- Unintentionally public buckets or storage.
- Overly permissive firewall/network rules.
- IAM permissions violating least privilege.
- Missing encryption or logging on sensitive resources.
- Containers running with higher privileges than needed.

A finding can be a **configuration risk**, not necessarily a code bug. Evaluate environment, assets, access paths, and approved exceptions.

## 4. How Do Automated Rules Work?

A rule typically includes:

1. **Scope:** files, languages, frameworks, packages, or resource types to inspect.
2. **Detection condition:** strings, AST patterns, types, control flow, data flow, or metadata.
3. **Context:** sources/sinks, trust boundaries, sanitizers, dependency graphs, configs, or annotations.
4. **Conclusion:** diagnostic, severity, location, description, and optional remediation hint.
5. **Exceptions:** excluded or reviewed cases per policy.

Example of a simple rule:

~~~text
Rule: NO-UNPARAMETERIZED-SQL
Scope: Source code of user query service
Pattern: SQL statement built via string concatenation with untrusted input
Finding: Potential SQL injection
Default severity: High
Remediation: Use parameterized queries or an appropriate allowlist
~~~

This is an illustrative rule description, not syntax of a specific tool. A rule may catch only certain patterns; if the app uses custom query builders or wrappers, rules must be configured and verified.

### 4.1. Rule-Based Does Not Mean Understanding Full Program Intent

Machines can verify formal conditions such as "this variable may be null" or "untrusted input reaches a sink." Yet the question "is this user actually allowed to view this submission under business contracts?" may require understanding class enrollments, ownership, roles, timestamps, and product policies.

A rule seeing a controller call `getSubmission(id)` may not know whether the repository already filters by tenant if filtering lives inside an abstraction the tool does not understand. Similarly, a quantity-limit rule may not know whether `PENDING` status reserves capacity under business rules.

### 4.2. Deeper Analysis Still Has Limits

Advanced static analyzers can trace interprocedural flows, model frameworks, use symbolic execution, or check multiple states. This catches subtler patterns yet still faces:

- Huge path spaces or unbounded loops.
- Reflection, dynamic dispatch, metaprogramming, and generated code.
- Runtime dependencies, remote configs, or production-only data.
- Native code, binaries, or packages lacking metadata.
- Time, memory, and scan-scope limits.

Consequently, tools may skip paths to complete analysis. A "scan completed" report must be read alongside **coverage, skipped files, unsupported languages, timeouts, and exclusions**.

## 5. Limits of Automated Rules: False Positives and False Negatives

### 5.1. False Positive

A **false positive** is a finding reported by a tool where, after contextual review, the warned condition does not actually exist or does not pose the risk assumed by the rule.

Examples:

- Scanner spots a string resembling an API key, which is actually a public dummy value.
- SAST warns input can reach an SQL sink, yet a wrapper already parameterizes properly and the tool misses it.
- Linter flags an unused variable, yet the framework accesses it via reflection or decorators.
- IaC scanner flags public storage on a resource intentionally holding approved public data.

False positives should not be resolved by disabling entire rules or ignoring all findings of that type. Document **why the finding does not apply**, its scope, and evidence.

### 5.2. False Negative

A **false negative** is an actual issue that exists yet goes unreported by the tool.

Examples:

- SQL injection passes through a custom wrapper unrecognized by the scanner.
- Wrong access permissions arise from runtime configurations fetched from an external system.
- A secret is encoded/assembled in a way that evades scanner patterns.
- A dependency is exploited in a configuration or code path unmodeled by the tool.
- A business logic bug like "returning success before finishing persistence" lacks a generic static rule with enough context to detect.

Zero findings **do not prove zero defects**. Supplement with reviews, dynamic tests, security tests, runtime config checks, threat modeling, and risk-based validation.

### 5.3. Comparison Table

| Outcome | Meaning | Action |
| --- | --- | --- |
| True positive | Finding reflects an actual issue | Prioritize resolution, verify fix, and run regression |
| False positive | Rule fired, yet context proves inapplicable | Record rationale, consider rule tuning or controlled suppression |
| False negative | Real issue exists, yet tool missed it | Add other techniques, expand rules/scope, and improve tests |
| No findings | Tool found nothing within scanned scope/analysis | Check coverage and limits; do not conclude absolute safety |
| Incomplete scan | Scan missed files/languages/dependencies or errored | Do not treat as full scan; fix and re-run |

### 5.4. Why Do False Positives and False Negatives Occur?

| Cause | Can Lead To |
| --- | --- |
| Overly broad or string-only rules | False positives |
| Rules unaware of frameworks/wrappers | Both false positives and false negatives |
| Insufficient file, language, or dependency coverage | False negatives/coverage gaps |
| Missing or wrong source/sink/sanitizer configs | Both |
| Generated code or dynamic behavior | Missed issues or false alarms |
| Outdated rule sets or advisory databases | Missing new information |
| Overly broad suppressions | Process-level false negatives |
| Build/scan timeouts without clear reporting | Wrongly concluding a full scan succeeded |

Tool quality depends on **rule sets, configuration, versions, scope, inputs, and how humans handle outputs**.

## 6. Reading Findings and Prioritizing by Risk

Do not triage alerts solely by color or default severity. Evaluate each finding in the product's context.

### 6.1. Factors to Examine

- **Exploitability:** can it be triggered remotely, what permissions are needed, are special conditions required?
- **Impact:** can it leak data, alter data, execute commands, disrupt service, or merely affect style?
- **Exposure:** is the code reachable from public endpoints or only internal tools?
- **Reachability:** is the warned component actually used in the built artifact/execution path?
- **Trust boundary:** does data arrive from users, partners, internal systems, or authenticated sources?
- **Mitigations:** are validation, encoding, permissions, or sandboxes appropriate and verified?
- **Confidence:** is the finding backed by a concrete data-flow path or speculative pattern matching?
- **Scope:** how many services, tenants, versions, or data types are affected?

Tool-assigned severity is a **triage input**, not a final verdict. Never downgrade a serious vulnerability just because no incident has happened yet; nor assume every Medium finding carries equal priority.

### 6.2. Example: Prioritizing a Vulnerable Dependency

A scanner flags a dependency with a critical CVE. The team should check:

1. Which version is actually packaged in the artifact?
2. Is the dependency direct or transitive?
3. Does that version fall inside the advisory's affected range?
4. Is the vulnerable component used in the application?
5. Do exploit conditions exist in real configs and call paths?
6. Is a patched version or safe workaround available?
7. What breaking changes in upgrading require regression tests?

If the package is absent from the release artifact, the finding may not affect the current release yet still needs repository or pipeline cleanup. If exploitable from a public endpoint, priority can be very high. **Do not rely solely on CVSS scores**; combine deployment context and organizational policy.

### 6.3. Distinguishing Severity and Priority

- **Severity** describes how serious the consequences are if the issue occurs.
- **Priority** describes resolution order and timing given context, resources, and commitments.

A style bug has low severity yet might get fixed immediately because fixing it in an open change is trivial. A critical vulnerability may demand urgent action despite complex remediation. Classification rules must be agreed upon within the project.

## 7. Running Example: Static Analysis for an Assignment Submission Feature

Suppose an online learning platform has a submission API. The system receives `assignmentId`, `studentId` from auth context, and file metadata; it then checks permissions, records the submission, and returns status.

### 7.1. Pseudocode with Multiple Points to Inspect

~~~python
def get_submission(db, request, submission_id):
    student_id = request.query["student_id"]
    sql = (
        "SELECT * FROM submissions WHERE id = '"
        + submission_id
        + "' AND student_id = '"
        + student_id
        + "'"
    )
    return db.execute(sql).fetchone()

def submit_file(storage, db, file):
    storage.upload(file)
    db.insert_submission(file.name, status="SUBMITTED")
    return {"status": "SUBMITTED"}
~~~

This is a simplified illustrative example, not real project code. Several questions arise:

- Where do `submission_id` and `student_id` come from, and are they trusted?
- Does the query concatenate inputs directly?
- Is view authorization checked server-side using authenticated identity?
- Can `storage.upload` fail or return an incomplete status?
- If storage saves the file but database insert fails, how are orphaned files handled?
- If database insert succeeds but the response is lost, does a retry create duplicate records?

SAST can detect the SQL injection risk in string concatenation. Linters/type checkers can find type or unhandled exception issues with suitable rules. Yet questions on transactions, business permissions, and state consistency need design reviews and dynamic tests.

### 7.2. Example of Controlled Partial Fix

~~~python
def get_submission(db, authenticated_student_id, submission_id):
    query = (
        "SELECT * FROM submissions "
        "WHERE id = ? AND student_id = ?"
    )
    return db.execute(
        query,
        (submission_id, authenticated_student_id)
    ).fetchone()
~~~

The snippet uses query parameters and takes identity from a system-supplied authentication context. In a real application, verify:

- `authenticated_student_id` truly comes from the authenticated principal, not client-chosen query/body fields.
- The driver supports the exact placeholder syntax.
- If instructors may view class submissions, the corresponding policy is explicitly checked.
- No content is returned when the record falls outside authorized scope.

The fix reduces one risk, yet is not comprehensive proof that the endpoint is secure.

### 7.3. Matrix of Findings and Verification Methods

| Finding / Question | Tools That Can Help | Additional Checks |
| --- | --- | --- |
| SQL query concatenates input | SAST/data-flow rules | Query review, safe payload testing in test environment |
| Identity read from request | SAST may miss trust boundaries | Security review and API negative tests with two accounts |
| Returns SUBMITTED after upload | Generic rules likely miss this | State review, storage-failure integration tests |
| Retries create duplicate submissions | Hard for simple linters to detect | Idempotency test after lost response and DB verification |
| Storage SDK dependency has CVE | SCA | Verify artifact, version, reachability, and upgrade |
| Sandbox token committed | Secret scanner | Verify/rotate per procedure and check history |

### 7.4. Evidence Required After Fixing

A finding is marked fixed when:

1. Code/config is fixed in an identified commit.
2. The relevant rule no longer fires, or the finding is explained per process if it persists.
3. Review confirms the fix respects trust boundaries and contracts.
4. Relevant dynamic tests ran with suitable data/conditions.
5. Regression tests are added when the risk could recur.
6. Reports record build, test runs, and evidence.

Never just click Dismiss in a dashboard or delete warning lines from a report.

## 8. Integrating Static Analysis into Development Workflows

Feedback closest to coding time is easiest to understand and fix. However, running every deep tool on every file save slows feedback down too much. Layer checks by speed, cost, and risk.

### 8.1. Integration Points

~~~mermaid
flowchart TD
    A["IDE / coding time"] --> B["Fast lint, format, type checks"]
    B --> C["Pre-commit / local checks"]
    C --> D["Pull request / CI"]
    D --> E["SAST, SCA, secret, IaC, policy scans"]
    E --> F["Finding triage and quality gates"]
    F --> G["Build artifact / release candidate"]
    G --> H["Dynamic testing and environment checks"]
    H --> I["Release decision"]
~~~

Deep scans can run on a schedule or on release-candidate artifacts. Crucially, **results must tie to the exact commit, build, and dependency graph**; scanning another branch is insufficient evidence for the current release.

### 8.2. Tiering Quality Gates

Illustrative policy example:

| Stage | Checks | Feedback / Conditions |
| --- | --- | --- |
| IDE | Format, lint, types | Immediate display to the author |
| Pre-commit | Fast rules, secret scan | Block easily caught errors before commit if suitable |
| Pull request | Lint, types, unit tests, scoped SAST/SCA | Block merge on new high-severity findings per policy |
| Main branch/nightly | Deeper scans, full dependency graph, IaC | Create backlog items and alert owners |
| Release candidate | Full scoped scans, artifact/image scans, exception checks | Do not release if mandatory criteria fail or lack sign-off |

Not every warning should block a PR. A policy can:

- Block new high-confidence Critical/High findings.
- Allow style warnings while tracking backlog remediation.
- Disallow real secrets in the repository.
- Require owners and expiration dates for suppressions.
- Check new findings rather than forcing a team to fix all legacy debt inside an unrelated PR.

Policies must be clear to avoid two extremes: blocking every change over thousands of old warnings, or waiving every finding because pipelines are too noisy.

### 8.3. Baselines: Managing Legacy Debt Without Hiding New Bugs

Older repositories often carry pre-existing findings. A **baseline** records the current state so the team focuses on preventing new issues while paying down legacy debt systematically.

Principles:

1. Snapshot findings, tool versions, and rule sets.
2. Identify new findings relative to the baseline.
3. Do not treat legacy findings as automatically safe; they still need owners/risk tracking if relevant.
4. Review baseline updates—never delete findings just to make metrics look clean.
5. Set debt-reduction targets by risk group and timeline.

Baselines enable gradual adoption, yet must not become permanent exemption lists.

## 9. Handling Findings, Suppressions, and Exceptions

### 9.1. Triage Workflow for a Finding

1. **Identify:** rule, file, line, component, version, and reported data-flow path.
2. **Reproduce/inspect:** read surrounding code, configurations, frameworks, and dependencies.
3. **Evaluate:** true/false positive, severity, exploitability, and impact.
4. **Decide:** fix now, file an issue, accept a controlled exception, or request deeper analysis.
5. **Fix and verify:** review, re-scan, dynamic testing, and regression.
6. **Record:** owner, due date, evidence, version, and final status.

### 9.2. When Is Suppression Permitted?

Suppression marks a finding as not requiring standard remediation in an explained context. It may be necessary for false positives or evaluated exceptions, but must be controlled:

- Specific rationale, never generic "ignore" or "tool bug."
- Narrow scope: only the necessary rule, file, line, or component.
- Approver/owner per policy.
- Review date or expiration window where appropriate.
- Supporting evidence for the assessment.
- Never disable a rule repository-wide for a single exception.

Example suppression note:

~~~text
Finding: SAST-1234
Rule: Untrusted input reaches HTML output
Disposition: Reviewed exception
Reason: Value is contextually encoded by a helper configured in the rule model;
        security test and helper review linked in internal issue.
Scope: Specific helper call line only
Owner: UI components team
Review date: Per policy review schedule
~~~

This is an example content template, not tool-specific suppression syntax. Avoid putting internal URLs, sensitive data, or secrets in annotations if channels are unsuitable.

### 9.3. Suppression Is Not Fixing

When a finding is suppressed:

- The tool may stop reporting at that location.
- Risk may still exist.
- Reports should retain exception details.
- When code or frameworks change, the old rationale may no longer hold.

Thus, suppressions must be re-evaluated on major changes or review deadlines. For real exposed secrets, suppression never replaces credential revocation/rotation.

### 9.4. When Tools Fail to Analyze

If a scanner skips files, lacks language support, or times out, never report "0 findings" as if fully checked. Reports must distinguish:

- Scan succeeded with zero findings.
- Scan succeeded with findings.
- Partial scan or skipped scope.
- Scan failed.

Skipped areas must be risk-assessed and covered by alternative methods.

## 10. Limitations by Issue Type

Not every defect has easily detectable static signatures.

| Issue Type | What Static Analysis Can Do | What Must Supplement It |
| --- | --- | --- |
| Syntax/types | Detect structural errors or type mismatches | Environment builds and tests |
| Null/undefined | Analyze potentially unsafe accesses | Unit tests and runtime data |
| SQL/command injection | Trace source-to-sink flows, spot risky patterns | Security tests, reviews, framework checks |
| Business permissions | Spot some missing auth patterns if modeled | Threat modeling, API negative tests, policy reviews |
| Race conditions | Some analyzers spot unsafe synchronization patterns | Concurrency tests, stress/fault tests, design reviews |
| Performance | Spot code smells or suspicious complexity | Profiling, load testing, production metrics |
| Wrong business results | Rarely grasps intent well enough to conclude | Independent oracles, unit/integration, validation |
| Misconfigured runtime | Scan static IaC/configs within file scope | Effective config checks, deployment, observability |
| Confusing UX | Virtually impossible to infer from code patterns alone | Usability tests and user feedback |
| Dependency vulnerabilities | Cross-check packages/versions with advisories | Artifact checks, reachability, configs, post-upgrade tests |

### 10.1. Race Conditions and Concurrency States

Rules can spot some improper lock usages or unsafe operations, yet many race conditions appear only under specific interleavings across threads, requests, or services. Static analysis cannot always model full execution schedules and distributed states.

For classroom seat reservation, verify:

- Capacity invariants.
- Transaction/locking/atomic update mechanisms.
- Tests for two requests competing for the last slot.
- Final database state verification.
- Retry and timeout recovery behavior.

### 10.2. Business Logic and Oracles

Suppose code contains:

~~~python
if submitted_at <= deadline:
    accept_submission()
~~~

A static analyzer can confirm syntax and types, yet does not know:

- Is `submitted_at` captured by the client or server?
- Which timezone is `deadline` in?
- Is submission right at the deadline accepted?
- Are clocks synchronized?
- Does the user belong to an extension-eligible group?

These questions require requirements, reviews, and testing against an approved oracle. Syntactically valid code can still be business-wrong.

## 11. Selecting Tools and Configuring Appropriate Rules

### 11.1. Evaluating Before Adopting a Tool

Ask:

- Which languages, frameworks, build systems, and versions does the tool support?
- Does it analyze source, bytecode, dependencies, images, or IaC?
- Which bug classes do rule sets cover; can sources/sinks/sanitizers be customized?
- Can it run in IDE/CI and report per commit?
- How are severity/confidence scored and false positives managed?
- Is any data sent to external services? Are there security constraints?
- What are runtime speed, cost, licensing, and maintenance overhead?
- Can it export machine-readable reports and link to issues?

Test tools on a representative codebase containing known buggy examples and matching safe examples. Evaluate **precision** (of reported findings, how many are truly useful) and **recall** (of known issues, how many are detected) where datasets allow. Never judge solely by finding count.

### 11.2. Selecting Rules by Risk and Actionability

A rule is valuable when it:

- Targets meaningful defects or risks.
- Has sufficient accuracy for assignees to act on.
- Offers clear fix guidance or investigation steps.
- Fits the project's language/framework.
- Can be enforced consistently.

Style rules can be warnings; real secrets or injection risks can block merges per policy. However, severities must be agreed upon and paired with an exception process.

### 11.3. Custom Rules and Internal Conventions

Teams can author rules to check:

- No direct calls to deprecated APIs.
- Data-writing endpoints must enforce permissions at the proper layer.
- Loggers must not output payloads with sensitive fields.
- Monetary operations must use standardized types/utilities.
- UI modules must not access the database directly.

Internal rules need documentation:

1. Issue/risk the rule mitigates.
2. Scope and pattern checked.
3. Valid and invalid examples.
4. Known false positives and allowed exceptions.
5. Severity, remediation, and owner.
6. Tests for the rule itself to prevent rule edits from introducing bad alerts.

An overly broad business rule can flood teams with false positives if it misunderstands architecture. Start with narrow scope, test on representative code, and expand carefully.

## 12. Measuring Static Analysis Quality

Rising finding counts do not automatically mean worse code; new rules may simply detect better. Dropping finding counts do not automatically mean better quality; scan scope may have shrunk or suppressions increased.

| Metric | Meaning | Caution |
| --- | --- | --- |
| **Scan coverage** | Share of in-scope files/languages/components analyzed | Must define denominator and skipped items |
| **New findings** | Findings new relative to baseline | Distinguish new rules from new bugs |
| **Confirmed true positives** | Findings verified as real issues | Requires consistent classification workflow |
| **False positive rate** | Share of reviewed sample identified as false alarms | Depends on sampling and definitions |
| **Time to remediate** | Time from discovery to verified fix | Avoid incentivizing unverified closures |
| **Suppression count/age** | Volume and age of exceptions | Rapid growth signals rule or process issues |
| **Rule/scan failures** | Tool failed to run or complete | Never treat as a clean scan |
| **Recurrence rate** | Same issue class reappearing after fixes | Indicates missing regression tests or weak rules |

### 12.1. Example of Context-Rich Reporting

Weak:

> "Scan had 0 critical, 3 high, 50 low."

Better:

> "Commit X was scanned with scanner version Y and rule set Z. In-scope source and dependencies were analyzed; generated directory A was excluded per config. There are 3 new High findings: 1 verified, 1 undergoing reachability investigation, 1 assessed as false positive with scoped suppression and owner. Zero scan errors; dynamic tests for authorization and persistence flows remain required in the plan."

The second report helps decision-makers understand scope, status, and missing evidence.

## 13. End-to-End Finding Handling Workflow

### Step 1 – Intake and Scoping

Record tool/version, rule ID, file, line, commit, component, and scan scope. Check whether the finding belongs to shipped code/artifacts.

### Step 2 – Context Inspection

Examine surrounding code, call graphs, or data flows if available; read contracts, frameworks, and configs. Verify whether inputs are trusted, sinks are truly sensitive, and sanitizers/authorization exist and apply correctly.

### Step 3 – Classify and Prioritize

Determine true/false positive, confidence, exploitability, impact, and scope. If evidence is insufficient, keep status investigating rather than forcing a conclusion.

### Step 4 – Decide Action

- Fix immediately if high risk with clear remediation.
- File an owned, due-dated issue if larger changes are required.
- Tune rules if patterns systematically cause false alarms.
- Suppress narrowly with justification and approval.
- Expand dynamic testing or specialist review if tools fall short.

### Step 5 – Post-Fix Verification

Re-run the exact scanner/rule on the fix commit; review diff; run related tests; verify dependencies/artifacts if applicable; confirm no regressions.

### Step 6 – Close and Learn

Record status, evidence, verifier, version, and rationale. If the bug could recur, add tests, rules, or checklists in the right place.

~~~mermaid
flowchart TD
    A["Static scan finding"] --> B["Check scope and context"]
    B --> C{"Real issue?"}
    C -- "Yes" --> D["Assess risk and prioritize"]
    D --> E["Fix / file issue / mitigate"]
    E --> F["Re-scan + review + dynamic tests"]
    F --> G{"Verified?"}
    G -- "No" --> E
    G -- "Yes" --> H["Close finding and update regression"]
    C -- "No / insufficient evidence" --> I["Investigate further or controlled suppression"]
    I --> J["Record reason, scope, owner, deadline"]
~~~

## 14. Practice Exercise: Evaluating Scan Results for a Submission API

A team building a submission API receives a scan report:

| ID | Finding | Initial Info |
| --- | --- | --- |
| F-01 | Potential SQL injection | Query concatenates `submissionId` from request into SQL |
| F-02 | Possible hardcoded secret | A string in a test fixture resembles a token |
| F-03 | Dependency advisory | Package X has a version within an advisory's affected range |
| F-04 | Potential missing authorization | Tool sees no permission check before repository call |
| F-05 | Unused variable | Variable `debugLabel` is declared yet unused |
| F-06 | Scan incomplete | Adapter directory is written in a language unsupported by the scanner |

After initial review:

- F-01 confirms query concatenation with unparameterized input.
- F-02 is a dummy token in a fixture with no real access rights.
- F-03 package exists in the artifact, yet the team has not checked whether code paths call the affected part.
- F-04 permissions are checked in custom middleware that the scanner is not configured to recognize.
- F-05 variable is genuinely unused.
- F-06 contains the adapter handling storage callbacks, posing risks to submission status.

### Questions

1. Classify each finding: true positive, false positive, needs further investigation, or coverage gap.
2. Which findings need priority handling first? Explain by impact and exploitability.
3. Can F-04 be closed immediately as a false positive? What evidence is needed?
4. How does F-06 affect a "clean scan" conclusion?
5. Propose supplementary dynamic tests or reviews for F-01, F-04, and F-06.
6. If F-02 is a dummy token, how should the team handle the finding? What if a real token was committed?

### Guided Answers

**1. Classification:**

| ID | Classification | Reason |
| --- | --- | --- |
| F-01 | True positive | Untrusted input enters SQL via concatenation; must fix and re-check |
| F-02 | False positive given current info | String is a dummy token; record evidence and apply narrow suppression if the tool keeps firing |
| F-03 | Needs further investigation | Package is in artifact and affected version, yet reachability and exploit conditions remain unclear |
| F-04 | Insufficient evidence to conclude | Middleware may enforce permissions, yet route coverage, middleware ordering, and all access paths must be verified |
| F-05 | Valid style/maintainability finding | Can clean up variable; priority typically lower than security risks |
| F-06 | Coverage gap/incomplete scan | Critical adapter was unanalyzed; cannot call results a complete scan |

**2. Priority:** F-01 needs early fixing due to a direct data path into SQL. F-03 needs triage by advisory severity, artifact inclusion, reachability, exposure, and upgrade path. F-04 needs authorization verification since it could affect student data. F-06 needs supplementary checking of the adapter, especially because it handles submission state callbacks. F-05 is typically lower priority. Exact ordering depends on organizational severity scales and policies.

**3. F-04 cannot be closed merely because middleware exists.** Verify the middleware is attached to all relevant routes, runs before the repository, derives identity from the authenticated principal, enforces ownership/role rules accurately, and has no bypass paths. Add API negative tests with two students and an instructor from another class.

**4. F-06:** scan missing the adapter means analysis scope is incomplete. Reports must note incomplete/unsupported language; never conclude "no issues." Perform manual reviews, contract/integration tests, and consider adding a tool supporting that language.

**5. Additional checks:**

- F-01: parameterized queries, special-input testing in a test environment, verifying no unintended query structure changes.
- F-04: unauthorized access tests, ownership tests, middleware and direct-call path reviews.
- F-06: simulate success/failure/timeout/delayed callbacks; verify final state and records; review callback signature/auth verification if applicable.

**6. F-02:** if a dummy token, document fixture source, zero real privileges, and narrow suppression; consider changing the fixture pattern so scanners do not misread it. If a real token was committed, never just delete it from the file: treat as secret exposure, revoke/rotate per procedure, assess access scope, and inspect history/artifacts.

## 15. Checklist for Responsible Use of Static Analysis

### Scope and Configuration

- [ ] Does the scanner support the project's languages, frameworks, builds, and versions?
- [ ] Are source, dependencies, IaC, containers, and critical files in scope?
- [ ] Are rule sets and source/sink/sanitizer configs version-controlled?
- [ ] Do reports state skipped files, unsupported languages, timeouts, and scan errors?
- [ ] Are results tied to exact commits, builds, and artifacts?

### Finding Triage

- [ ] Have surrounding code/config and context been read for each finding?
- [ ] Are real findings, false positives, false negative risks, and coverage gaps separated?
- [ ] Is severity assessed alongside exploitability, impact, exposure, and reachability?
- [ ] Do findings have owners, decisions, and due dates?
- [ ] Do suppressions have rationale, narrow scope, evidence, and review dates?

### Verification

- [ ] Have critical findings been fixed and re-scanned?
- [ ] Are appropriate reviews and dynamic tests verifying runtime behavior?
- [ ] Have actual dependencies/artifacts been inspected?
- [ ] Have real secrets been revoked/rotated per procedure, not just deleted from files?
- [ ] Have regression tests or new rules been added when needed?

### Process Quality

- [ ] Do quality gates block the right risks rather than arbitrarily blocking every warning?
- [ ] Do baselines avoid turning legacy findings into permanent exemptions?
- [ ] Do custom rules have valid/invalid examples and tests?
- [ ] Do reports state scan limitations and missing evidence?
- [ ] Does the team periodically review false positives, recurring findings, and expired suppressions?

**Key takeaway:** static analysis helps detect identifiable bug patterns and risks across code, dependencies, and configurations early before the application runs. Its value depends on **scan scope, rule sets, configuration, finding quality, and how humans act on results**. Findings require contextual investigation; a scan with zero findings can still miss defects. Combine tools with reviews, dynamic testing, security testing, validation, and operational monitoring to build trustworthy quality evidence.
