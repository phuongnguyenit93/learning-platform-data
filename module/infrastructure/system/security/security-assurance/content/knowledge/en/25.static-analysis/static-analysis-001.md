# What Is SAST? Static Source Code Security Analysis and Security Assurance Evidence

## 1. Learning Objectives

Upon completing this lesson, learners can:

1. Explain **SAST (Static Application Security Testing)** and distinguish SAST from the broader concept of **static analysis**.
2. Explain why SAST can detect certain security weaknesses **without running the application**, as well as the limitations of conclusions based on source code.
3. Describe the concepts of **parsing, AST, control-flow graph, call graph, data-flow analysis, taint analysis, source, sink, sanitizer, interprocedural analysis**.
4. Identify the categories of flaws SAST commonly supports: injection, insecure API usage, cryptography misuse, hardcoded secrets, path traversal, SSRF, deserialization, and certain insecure configurations.
5. Distinguish **finding, warning, vulnerability, false positive, false negative, reachability, and exploitability**; understand why a tool does not automatically produce a final risk conclusion.
6. Compare SAST with **SCA, DAST, IAST, fuzzing, secret scanning, IaC scanning, code review, and penetration testing**.
7. Design a SAST implementation workflow in the SDLC/CI/CD: scope, baseline, pull request scan, full scan, quality gate, triage, suppression, remediation, and retest.
8. Write a Java/Spring Boot example with SQL injection risk or input-handling flaw, explaining how data flows from an **untrusted source** to a **sensitive sink**.
9. Evaluate flaws in **resource-level authorization, tenant isolation, business logic, concurrency, and runtime configuration** for which SAST cannot be treated as sufficient evidence.
10. Translate SAST results into a **risk–control–evidence mapping** to evaluate design effectiveness and operating effectiveness within a defined scope.
11. Design test cases/verification for tool configuration, scan coverage, false-positive triage, rule drift, and finding closure.
12. Prepare an assurance report stating **source revision, tool/ruleset version, scope, scan result, triage decisions, remediation, limitations, and residual risk**.

This lesson belongs to the **Static analysis** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module aims at **evidence-based evaluation** that a system meets its security objectives — from risk and requirements analysis and security control design to testing, auditing, finding remediation, and continuous assurance across development and operations. Therefore, the central question is not merely “How many warnings did SAST find?” but also:

> **What exact code did the tool analyze, what did it detect, what assumptions make the results trustworthy, who verified the findings, and which security claims can those results support — with what limitations?**

## 2. What Is SAST?

**SAST (Static Application Security Testing)** is a set of methods/tools that examine **source code, intermediate code, bytecode, or other static representations of a program** to identify implementation patterns that may cause insecurity, **without running the application as a complete system and sending attack requests to it**.

SAST tools can:

- Analyze program syntax and structure.
- Find APIs or patterns that commonly lead to weaknesses.
- Track how input data propagates through functions, objects, and branches.
- Find uncontrolled data entering dangerous operations.
- Compare rules/policies against how code handles inputs, outputs, credentials, and errors.
- Report findings along with file location, line, data path, weakness category, conditions, and remediation guidance depending on the tool.

Some tools only perform **pattern matching**; some perform deep semantic, data-flow, or bytecode analysis; some combine multiple tools and models. Therefore, one must not assume that every product labeled SAST has the same capabilities or accuracy.

### 2.1. Static Analysis Is Broader Than SAST

**Static analysis** can be used to check:

- Coding style, formatting, and naming conventions.
- Unused variables, dead code, code complexity.
- Nullability, type correctness, resource leaks.
- Maintainability and architecture conventions.
- **Security weaknesses**.

**SAST** is the **application security** testing subset within that group. A linter reporting an unused variable is not necessarily a SAST finding; a tool analyzing a data path reaching a dangerous SQL query can be a SAST finding.

### 2.2. “Not Running the Application” Does Not Mean the Scanner Runs No Programs

The scanner itself is still a program running on CI/a workstation and may use parsers, compiler front-ends, dependency resolution, or build artifacts. For Java, some analyses require compilation/bytecode/classpath; tool setup may execute build steps, and **build scripts/plugins are capable of executing code**. A distinction must be made between:

- **Static analysis of the target:** not starting the application as a service to attempt exploits.
- **Operating the analysis tool:** may run compilers, build tasks, or helper scripts and still requires isolation/secret controls.

Do not conclude that “running SAST is always safe on untrusted PRs” solely because it is *static*.

## 3. Why Is SAST Needed?

Security issues can arise when a developer:

- Concatenates input directly into SQL or a shell command.
- Forgets to bind data to a tenant/owner on certain code paths.
- Uses an inappropriate cryptographic primitive.
- Logs tokens, passwords, or customer information.
- Deserializes untrusted data using an unsafe API.
- Reads files using a caller-controlled path.
- Calls a URL from a client via the server without SSRF controls.
- Uses a function prohibited by secure coding policy.
- Accidentally introduces an insecure configuration or debug route into code.

SAST helps detect **a subset** of these patterns early, before commits or PRs reach production. Common benefits include:

1. **Shift left:** faster feedback compared to waiting until the system is deployed.
2. **Scale:** can run repeatedly across many files/commits.
3. **Consistency:** applies the same ruleset to similar changes.
4. **Traceability:** findings are linked to source file/line/flow and commit.
5. **Regression control:** previously fixed flaws can trigger alerts if they reappear.
6. **Assurance input:** provides evidence of code-inspection controls and remediation.

SAST **cannot predict every system behavior or prove the absence of vulnerabilities**. A SAST pass is a conditional observation: the specific tool, language, ruleset, code scope, and revision produced no findings violating the gate—not that “the application is completely secure.”

## 4. Inputs SAST Typically Examines

A scan may use one or more sources:

| Input | Purpose | Risks/limitations |
| --- | --- | --- |
| Source files | Read code structure and logic | Generated/dynamic code may be missing |
| Compiled bytecode | Analyze Java/Kotlin after compilation | Debug symbols/mapping and dependencies affect accuracy |
| Dependency stubs/classpath | Understand method calls and data types | Missing libraries can break data flow |
| Framework models | Recognize Spring controllers, DI, routes, annotations | Wrong model version may miss paths |
| Configuration files | Find insecure API/settings patterns | Runtime config differs from source |
| Custom rules | Check organization-specific conventions | Incorrect rules can cause false positives/negatives |
| Data-flow models | Assign source/sink/sanitizer to framework-specific methods | Insufficiently deep models may infer incorrectly |
| Git diff/baseline | Observe only new changes or compare trends | Old findings or paths outside the diff still remain |
| Generated code | Identify patterns in generated source | Noise; code generated only at build time may not be scanned |

### 4.1. Scope Is a Decisive Factor

A repository contains:

- `src/main/java`, business services/controllers.
- `src/test/java`, test fixtures and helper code.
- Generated sources and annotation processors.
- YAML/properties/configuration.
- SQL migration scripts.
- Build scripts (`build.gradle.kts`, plugin logic).
- Workers/CLIs and administrative tools.
- Multiple modules/subprojects or languages.

If the scanner only looks at one directory, the conclusion **does not cover** the other parts. Therefore, files, modules, branches, profiles, exclusions, and scan mode must be verified.

### 4.2. One Repository Is Not the Entire System

A Java service may use Cloud IAM, gateways, Terraform, Kubernetes, managed databases, third-party APIs, and worker queues. SAST against Java source does not automatically verify the security policies of all those components.

## 5. How Does SAST Work Conceptually?

A tool may go through the following stages:

```mermaid
flowchart TD
    A["Source / Bytecode / Configuration"] --> B["Parse and Resolve Symbols"]
    B --> C["AST + Type Information"]
    C --> D["Control / Call / Data-flow Models"]
    D --> E["Security Rules and Taint Models"]
    E --> F["Candidate Findings"]
    F --> G["Prioritize and Triage"]
    G --> H["Fix / Suppress with Rationale / Risk Decision"]
    H --> I["Re-scan and Evidence"]
```

Steps may be combined or implemented differently depending on the tool. The diagram is a **teaching model** and does not assert a single standard SAST architecture.

### 5.1. Parsing and AST

A parser converts source into a syntactically meaningful structure. The **AST (Abstract Syntax Tree)** represents method declarations, expressions, calls, control statements, and other constructs. This enables a rule to search for “a method receiving an untrusted string and passing it to a database query builder” rather than merely searching for keywords in a text file.

For example, `"SELECT " + userInput` in a string literal is different from a SQL query inside a comment or test snapshot. A parser helps reduce noise when analyzing context.

### 5.2. Control-Flow Graph (CFG)

The CFG models which branches can execute, helping the tool evaluate:

- Whether code is inside an `if` or `try/catch`.
- Whether input is checked before reaching a sink.
- Whether error handling has a dangerous execution branch.
- Whether there is a bypass path via an early return or exception.

The CFG is a static model; with reflection, dynamic dispatch, native code, or concurrency, conclusions may be approximate or incomplete.

### 5.3. Call Graph

A call graph describes which functions can call which functions. In Spring Boot:

```text
HTTP request
  -> @RestController method
  -> @Service method
  -> Repository / JDBC helper
  -> SQL execution
```

To find SQL injection, a tool may need to track data across multiple methods. If framework-created entry points, dynamic proxies, or interface implementations are omitted, call paths may be missed.

### 5.4. Data-Flow Analysis

Data-flow analysis examines where values are defined, assigned, passed, transformed, and used. A tool can identify a variable in a controller passed through a service, concatenated into a string, and inserted into a SQL query.

### 5.5. Taint Analysis

**Taint analysis** marks data from an untrusted source (**source**) and tracks its flow to a dangerous operation (**sink**), evaluating whether an appropriate safe control/transformation (**sanitizer/validator/encoder**) is present.

SAST is not required to perform taint analysis to be called SAST; rules looking for dangerous configurations or APIs may rely solely on pattern or syntax/semantic models.

## 6. Source, Sink, Sanitizer: Three Key Concepts

| Role | Meaning | Examples in Java/Spring Boot |
| --- | --- | --- |
| **Source** | Untrusted input or input with a special security context | `@RequestParam`, request body, HTTP headers, message payload, external environment data |
| **Propagation** | Data passing through assignments, method calls, fields, transformations | `service.search(input)`, DTO → entity → repository |
| **Sink** | Operation requiring data control to avoid risk | Dynamic SQL, shell execution, template rendering, file access, URL fetch |
| **Sanitizer/encoder** | Context-specific input processing to prevent an attack class | SQL parameter binding, context-aware HTML encoding, validated URL policy |
| **Validator** | Ensures format/schema/bounds/policy | Enum allowlist, range check, resource authorization |
| **Barrier/guard** | Condition making a malicious path unable to reach the sink in the model | Trusted authorization check, immutable data scope |
| **Finding path** | Data path reported by the tool | Source file/line → propagation → sink |

### 6.1. SQL Injection Flow Example

```text
Source: GET /users?name=<input>
  -> Controller passes name
  -> Service constructs WHERE name = '<input>'
  -> Sink: database query execution
Risk: attacker-controlled SQL syntax changes query meaning
```

This is a conceptual description, not an exploitation guide. An effective control is **parameterized SQL with bound data**, not merely stripping a few dangerous characters.

### 6.2. Sanitizers Must Match the Sink

- HTML encoding does not make input safe for SQL.
- SQL parameter binding does not make a string safe to pass to a shell.
- URL validation does not prove a user is authorized to access a resource.
- HTML encoding is context-dependent (element text, attribute, JavaScript, URL); there is no single “escape all” that fits everywhere.
- If a sort column/table name is generated dynamically, parameter binding for *values* does not automatically allow binding SQL identifiers; identifiers require a separate allowlist.

A method named `sanitize()` should not be treated as proof that taint has been removed if its implementation and context have not been verified.

### 6.3. Sanitization Can Differ from Validation

Validation checks whether content belongs to an allowed domain; sanitization/encoding transforms or constrains representation so data is not interpreted as dangerous syntax at the sink. For security data, **applying the right control at the sink** is usually stronger than vaguely stripping characters at input.

## 7. Interprocedural Taint Analysis

Consider a simplified Java example:

```java
@RestController
class SearchController {
    private final SearchService searchService;

    @GetMapping("/users/search")
    List<UserView> search(@RequestParam String name) {
        return searchService.searchByName(name);
    }
}

@Service
class SearchService {
    private final UserRepository users;

    List<UserView> searchByName(String name) {
        return users.queryByName(name);
    }
}

@Repository
class UserRepository {
    private final JdbcTemplate jdbc;

    List<UserView> queryByName(String name) {
        // INSECURE EXAMPLE: concatenating user-controlled input into SQL.
        String sql = "SELECT id, name FROM users WHERE name = '"
                   + name + "'";
        return jdbc.query(sql, (rs, i) ->
            new UserView(rs.getLong("id"), rs.getString("name")));
    }
}
```

A data-flow SAST tool might report:

```text
SOURCE: SearchController.search(name)
  -> SearchService.searchByName(name)
  -> UserRepository.queryByName(name)
SINK: JdbcTemplate.query(sql, ...)
RULE: Untrusted value enters SQL syntax without parameter binding
CWE CATEGORY: SQL injection weakness
```

**Note:** Different tools may assign different rule names, sources/sinks, and severities. “Might report” does not mean every SAST tool will always find this exact path.

### 7.1. Fix Using Parameter Binding

```java
@Repository
class UserRepository {
    private final JdbcTemplate jdbc;

    List<UserView> queryByName(String name) {
        String sql =
            "SELECT id, name FROM users WHERE name = ?";
        return jdbc.query(sql,
            (rs, i) -> new UserView(
                rs.getLong("id"), rs.getString("name")),
            name);
    }
}
```

This is an example **for a SQL injection issue regarding value binding**. A real system still needs authentication/authorization, tenant scope, rate limits, query cost controls, and data minimization. The query above still lacks a tenant predicate, so **“SQL injection fixed” does not mean “user data access authorized.”**

### 7.2. What to Verify

- Does the scanner still report the same source–sink path?
- Do unit/integration tests confirm the search logic still works?
- Do negative/boundary tests check special input safely?
- Does the query use real parameter binding rather than ad-hoc string escaping?
- Is tenant/resource authorization evaluated independently?
- Does the runtime artifact contain the fix from the right commit/build?

## 8. Analysis Levels and Trade-Offs

| Analysis type | Strengths | Limitations |
| --- | --- | --- |
| **Pattern/regex** | Fast, easy to explain, finds banned APIs | Noisy, little context understanding |
| **AST/syntax aware** | Understands code structure | May miss dynamic behavior |
| **Semantic/type-aware** | Understands symbols/types/method signatures | Depends on compilation/classpath |
| **Intraprocedural data flow** | Tracks data within one function | Misses paths across multiple functions |
| **Interprocedural analysis** | Tracks call chains across methods | Resource-intensive; hard with dynamic dispatch |
| **Context-sensitive** | Distinguishes calling contexts | Analysis cost increases |
| **Path-sensitive** | Considers certain conditions/branches | Large state space, requires approximations |
| **Whole-program analysis** | Broader coverage | Missing runtime code/reflection can still miss paths |
| **Incremental/diff scanning** | Fast PR feedback | May miss cross-file/legacy issues |
| **Bytecode analysis** | Inspects post-compile code | Source mapping and build profiles matter |

There is no “deeper is always better” option for every organization. One must balance **risk, performance, scan latency, alert quality, language/framework support, and triage capacity**.

### 8.1. Soundness and Completeness in Practice

In analysis theory, avoiding missing any behavior requires a very conservative model, which can produce many false alerts. Practical tools use approximations to finish within a reasonable time. Therefore, assessors must understand **false positives, false negatives, and model limitations**, rather than expecting a scanner that neither errs nor misses anything.

## 9. What Weakness Categories Does SAST Commonly Find?

Actual capability depends on ruleset, language, and framework models.

| Weakness category | Pattern SAST can detect | Additional verification needed |
| --- | --- | --- |
| SQL injection | Untrusted input reaching dynamic SQL sink | Actual query, bindings, DB privileges |
| Command injection | Input affecting shell/process command | Execution mode, arguments, environment |
| Path traversal | User path reaching file access outside root | Canonical path, symlinks, filesystem permissions |
| XSS | Unencoded data reaching HTML/template sink | Output context, browser behavior, sanitization |
| SSRF | Untrusted URL entering HTTP client | Redirects, DNS/IP, egress policies |
| Unsafe deserialization | Untrusted data entering risky deserializer | Library config, allowed classes, reachability |
| Crypto misuse | Inappropriate algorithm/mode/key handling patterns | Threat model, data classification, crypto review |
| Hardcoded credentials | Secret-like literal or credential API | Whether it is a real secret, already exposed, rotate/revoke |
| Sensitive logging | Token/password/PII passed to logger | Runtime format, redaction, access/retention |
| Insecure random | PRNG used for security-sensitive token | Real use case, entropy/security guarantees |
| TLS misuse | Disabled hostname/certificate verification | Client config, deployed transport |
| File upload | Weak filename/path/content controls | Storage policy, parser isolation, AV/size checks |
| Resource leaks | Unclosed resources on sensitive paths | Runtime impact/DoS relevance |
| XML parsing | Unsafe parser config leading to XXE | Specific library/version/config |
| Authentication misuse | Certain insecure API/routing patterns | Identity protocol/policy and bypass |
| Authorization omission | Certain missing-guard/framework patterns | Object/tenant/business semantics |

### 9.1. A Single Rule Does Not Completely Define a Vulnerability

A tool flags “weak cryptography” because it sees an old algorithm name. One must evaluate **what purpose the algorithms serve**, organizational policy, protected data, and how keys are managed. Conversely, code may use an approved library yet misimplement nonces, key lifecycle, or authenticated data semantics in ways the rule does not see.

### 9.2. SAST Can Check Configurations but Does Not Replace Runtime Verification

A rule can find `permitAll()` in Spring Security config, a debug flag, risky XML settings, or secrets in source; that does not prove what config/policy is deployed in production. Design/implementation evidence differs from operating evidence.

## 10. Flaws SAST Struggles or Fails to Prove Adequately

Several categories of issues:

- **BOLA/IDOR:** an authenticated user accesses another tenant's resource.
- **Business authorization:** a transfer creator self-approves; a customer is allowed to cancel someone else's transaction.
- **State machine:** a CANCELLED transfer can still be executed.
- **Pricing/discount/quota logic:** complex business rules are bypassed.
- **Race/TOCTOU:** concurrent requests violate an invariant.
- **Cross-service confused deputy:** a worker using a broad service account acts on behalf of a low-privilege client.
- **Architecture-level trust error:** a gateway trusts a token with the wrong audience or a service trusts the internal network.
- **Deployment drift:** source is right, but runtime config/policy differs.
- **Supply-chain behavior:** a compromised package exists even when application source has no buggy patterns.
- **Misconfiguration outside the repo:** cloud IAM, storage ACLs, cluster admission, network policies.
- **Vulnerabilities in runtime/native dependencies** that source scanning cannot see.
- **Bugs in reflection/generated code/dynamic loading** lacking models.

### 10.1. BOLA Example in Spring Boot

```java
@GetMapping("/reports/{id}")
@PreAuthorize("hasAuthority('REPORT_VIEW')")
ReportDto getReport(@PathVariable UUID id) {
    Report report = reportRepository.findById(id)
        .orElseThrow(NotFoundException::new);
    return ReportDto.from(report);
}
```

The method has a role check, so a SAST rule looking for “missing annotation” might not alert. However, `findById` lacks a tenant/owner predicate. **A user in tenant B with the same `REPORT_VIEW` authority could attempt to read tenant A's report** if the ID is known and no other control exists.

SAST with appropriate custom rules or data-flow models *may* assist detection, but a **domain threat model, code review, and negative integration tests with real out-of-scope resources** are still needed to prove enforcement.

### 10.2. Secure APIs Cannot Be Concluded from “Zero Findings”

Finding no issues in a scan does not prove **every code path, every input, every environment, or every tenant** is secure. One must state which parts the tool did not analyze, scan errors, partial compilation, disabled rules, and requirements outside SAST.

## 11. SAST and SCA: Two Different Types of Checks

**SAST** focuses on how code is written and uses APIs/data flows; **SCA (Software Composition Analysis)** focuses on components/dependencies and known/recorded risks, typically via package/version/SBOM mapping.

Examples:

- Your source concatenates `name` into a SQL query: SAST may report SQL injection.
- A JSON library dependency has a parser advisory: SCA may report the affected version.
- Code calls a risky dependency API under specific conditions: SAST/reachability-enhanced tools can help identify usage paths, though not every SAST/SCA tool can analyze this automatically.
- A developer writes insecure custom authorization: SCA may report nothing because it is not a package vulnerability with an advisory.

### 11.1. Comparison Table of SAST and Other Techniques

| Technique | Target | Strengths | Limitations |
| --- | --- | --- | --- |
| **SAST** | Static source/bytecode/config | Points to code location and flow | Does not prove runtime/exploitation |
| **SCA** | Dependencies/packages/SBOM | Identifies advisories/affected versions | Does not prove actual exposure/behavior |
| **Secret scanning** | Patterns/credentials in source/history/artifacts | Finds secret-like material | May miss transformed/temporary secrets |
| **DAST** | Running HTTP/API/app | Observes responses and runtime behavior | Requires deployment, test data, path coverage |
| **IAST** | Runtime app with instrumentation | Combines execution context and code insight | Only sees exercised paths |
| **Fuzzing** | Parsers/APIs/stateful interfaces | Finds unexpected crashes/invariants | Depends on harness, oracle, corpus |
| **Manual code review** | Diff + domain/architecture context | Detects business-logic, trust errors | Depends on reviewer and scope |
| **Threat modeling** | System/data flows/actors | Identifies attack paths before coding | Does not verify implementation |
| **IaC/cloud scanning** | Terraform/K8s/cloud policies | Detects misconfig patterns | Does not prove runtime policy is always right |
| **Penetration testing** | Scoped system/paths | Tests specific exploit chains | Bounded by time/scope |
| **Audit/assurance** | Control design/operation/evidence | Conditional conclusions and residual risk | Does not generate technical coverage by itself |

### 11.2. Do Not Add Up Passing Tools into a Security Conclusion

SAST pass + SCA pass + DAST pass are **multiple sources of information**, yet all could still miss a tenant authorization flaw or a dynamic dependency. Results only support claims corresponding to **coverage, assumptions, test cases, target build, and configuration**.

## 12. CWE, CVE, CVSS, and Finding Names

- **CWE:** weakness classification, such as SQL injection/authorization-related weakness; supports pattern grouping and triage.
- **CVE:** identifier for a recorded vulnerability in a product/version; not every SAST finding has a CVE.
- **CVSS:** severity scoring system based on specific criteria; does not automatically measure business risk.
- **Finding ID:** specific identifier assigned by SAST or an issue tracker, often containing rule ID, path/line, or fingerprint.
- **Priority:** determines remediation order based on impact, exposure, reachability, and deadline.
- **Severity:** issue seriousness according to a framework/scoring policy.

### 12.1. Example

SAST reports `SQL Injection / CWE family` in `ReportRepository.java`. This may be a **candidate weakness**; it does not need a CVE to be addressed. When concluding, examine whether attacker-controlled input actually reaches the query, data/DB privileges, row/tenant constraints, exploit preconditions, and remediation options.

### 12.2. Do Not Fabricate Exact Severity

The same rule can have different impact between a public payment API and an offline test utility. Use scanner severity as a **starting point**, not the sole decision; asset and risk owners must participate when risk is significant.

## 13. False Positive, False Negative, and Unknown

**False positive (FP):** the tool reports an issue, but in the verified context, that behavior does not occur or does not create the corresponding vulnerability.

**False negative (FN):** an issue actually exists, but the scanner does not detect it.

**True positive (TP):** a finding matches a weakness in scope, after appropriate verification.

**Unknown/Needs review:** insufficient data to confirm or refute the finding.

### 13.1. Common Causes of False Positives

- The tool does not recognize a custom validator/sanitizer.
- The flow path is unreachable due to a business guard the scanner does not model.
- The input is actually a constant/trusted value.
- The code exists only in a non-deployed test fixture with no similar risk.
- The rule does not understand framework semantics/version.
- Reporting paths lack call context or proxy logic.

### 13.2. Common Causes of False Negatives

- The scanner does not support the language/framework/construct.
- Not all modules/branches/generated code were analyzed.
- Missing classpath cuts off interprocedural analysis.
- Dynamic reflection, runtime plugins, or native calls are not modeled.
- Missing source/sink/sanitizer rule or disabled rule.
- Scan timeout, error, sampling, or diff-only scope.
- Vulnerability depends on runtime deployment/business state.
- New custom code/pattern lacks detection logic.

### 13.3. How to Act When Uncertain

Do not mark `false positive` solely because “the developer says it's fine.” Record **rationale, evidence (code path, control, test), reviewer, timestamp, scope, and reopen triggers**.

Conversely, do not treat a high-severity finding as an exploited incident without evidence; distinguish **potential weakness**, **confirmed vulnerability**, and **confirmed exploitation**.

## 14. Tool Quality: Precision, Recall, and Coverage

Detection quality can be measured using:

\[
\text{Precision} = \frac{TP}{TP + FP}
\]

\[
\text{Recall} = \frac{TP}{TP + FN}
\]

In real systems, **FN is usually not fully known** because there is no complete list of all real vulnerabilities. Therefore, recall on a benchmark/historical sample must not be presented as general production recall.

### 14.1. Do Not Measure Quality by Finding Count

- A tool reporting few findings may be very accurate **or** have weak rule coverage.
- A tool reporting many findings may find many issues **or** create triage fatigue.
- “Zero critical” may be due to disabled critical rules, unscanned source, or CI ignoring the scanner exit code.
- “Many issues closed” may be due to mass suppression without rationale.

Look at **supported languages, rule coverage, true-positive yield, false-positive rate on reviewed samples, scan completeness, developer latency, and escaped defects**.

### 14.2. Benchmarks Have Limitations

Synthetic benchmarks help compare tools on known vulnerability patterns. However, results may not reflect Java code with reflection, dependency injection, generated routes, real tenant workflows, or runtime configuration. Tool selection should include a **pilot on real code**, combined with risk-based finding review.

## 15. SAST in the SDLC: When to Run?

```mermaid
flowchart LR
    REQ["Risk / Requirements / Threat Model"] --> CODE["Code and Local Checks"]
    CODE --> PR["Pull Request / Incremental SAST"]
    PR --> REV["Triage and Security Review"]
    REV --> MERGE["Protected Merge Gate"]
    MERGE --> FULL["Full Repository / Release Scan"]
    FULL --> FIX["Remediation / Verified Exception"]
    FIX --> BUILD["Controlled Build + Deployment"]
    BUILD --> RUNTIME["DAST / Runtime Verification"]
    RUNTIME --> ASS["Assurance Evidence + Monitoring"]
    ASS -. "Lessons learned" .-> REQ
```

### 15.1. Local/IDE Scan

Strength: early feedback, developers fix while context is fresh. Limitation: local config and ruleset may differ from CI; local results do not automatically serve as evidence of an enforced gate.

### 15.2. Pull Request Scan

Strength: focuses on new findings, fast feedback, supports branch protection. Limitations:

- Diff scans may miss context changes outside the diff.
- The scanner may need the full repository to trace data flow.
- Scanning only one new file does not check logic in another module.
- If a PR adds suppressions or edits config, it could bypass the gate if the ruleset is not protected.
- Results must bind to the exact commit SHA; old approvals do not apply to new commits.

### 15.3. Periodic or Pre-Release Full Scan

Supplements detection in legacy code, ruleset updates, new dependency/framework models, and broad-scope scanning. Requires policies on scan latency, compute resources, triage backlog, and risk-based SLAs.

### 15.4. Post-Release

SAST on source does not prove which code is deployed. There should be **source-to-build-to-deployed artifact mapping**, runtime configuration tests, and vulnerability/incident feedback. A new SAST finding in source may require examining already-released versions/artifacts, not just fixing the main branch.

## 16. Baseline: Distinguishing Legacy Security Debt from New Flaws

In a large codebase, enabling SAST for the first time can surface many historical findings. Blocking everything immediately stalls releases or causes teams to turn off the scanner. A **baseline** can be used conditionally:

- Record findings at the starting point, along with owners and risk classes.
- Apply stricter gates to **newly introduced** issues.
- Plan remediation for high-risk legacy findings.
- Do not treat the baseline as indefinite accepted risk.
- Control how fingerprints are computed when files move/refactor.
- Re-evaluate when rulesets update or threat exposure changes.
- Prevent developers from arbitrarily pushing new findings into the baseline without review.
- Track backlog, reopens, and due dates.

### 16.1. Baseline Is Not a Whitelist for Everything Old

A reachable/public high-impact flaw may still need escalation/hotfix even if pre-existing. Risk owners need authority to override a “new code only” policy.

### 16.2. Report Conclusions Must Distinguish

- Current total findings.
- New findings since baseline.
- Existing open findings.
- Verified false positives.
- Policy-governed suppressed findings.
- Remediated/retested findings.
- Unknown/unscanned code.

Saying only “0 new vulnerabilities” can be misleading if 50 historical high-risk findings remain.

## 17. Triage Process for a SAST Finding

**Triage** is the process of verifying and deciding how to handle a candidate finding in actual risk context. One should neither demand developers “fix every warning” without classification nor let every finding automatically become a false positive.

### 17.1. Information to Gather

| Information | Question |
| --- | --- |
| Finding ID / rule ID | Which pattern did the tool detect, under which ruleset version? |
| Source revision | Does the reported code belong to the current commit/build? |
| File/line/flow | How is the path from input to sink indicated? |
| Entry point | Public API, internal workload, CLI, test, or dead code? |
| Attacker control | Is the input truly controlled by an untrusted actor? |
| Existing guard | Is there verified validation, parameterization, authorization, or sandboxing? |
| Impact | What data, privileges, and business processes could be affected? |
| Exposure/reachability | Can the code path run in the current deployment? |
| Verification | What code review, unit/integration test, or safe reproduction supports it? |
| Decision | Confirmed, false positive, accepted risk, unknown, remediation required? |
| Owner/deadline | Who fixes or accepts residual risk? |
| Evidence | Redacted comments/code snippets, test results, config, and reviewer? |

### 17.2. A Practical Triage Workflow

1. **Verify scan integrity:** correct repository, branch, commit SHA, ruleset, tool configuration.
2. **Open the finding path:** inspect source, propagation, and sink.
3. **Inspect context:** is the code actually reachable from an entry point, with untrusted data?
4. **Identify controls:** validation/sanitization, parameter binding, framework security, network/data constraints.
5. **Assess impact:** data classification, tenant exposure, process privileges, environment.
6. **Make a disposition:** confirmed/false-positive/unknown/risk exception.
7. **Fix root cause** or issue a valid mitigation/exception decision.
8. **Verify:** re-run SAST and relevant technical tests.
9. **Store evidence:** source revision, code diff, tests, reviewer, status.
10. **Reassess:** when dependencies/frameworks, deployment, attacker exposure, or ruleset change.

### 17.3. A Finding Path Is Not Yet an Exploitation Path

A scanner showing a data-flow path is evidence of a **code/data-flow model**. An attacker may still lack exploitation conditions due to ACLs, preconditions, feature flags, or network controls. Conversely, “not yet proven exploitable” is not enough to ignore a finding when impact is high and evidence is missing.

### 17.4. Example of a Good Triage Note

> **SAST-FIND-014 — Confirmed SQL injection candidate:** Input `name` from endpoint `GET /users/search` is concatenated into a SQL statement in the repository, with requests from external users. No parameter binding exists on the reviewed flow. Recommended replacing with prepared statement/JdbcTemplate bound parameters, adding negative tests, and reviewing similar query paths. Owner: API team. Retest requires the exact fixed commit and runtime artifact.

Avoid concluding “exploited” when only code evidence exists.

## 18. Remediation: Fixing the Root Cause, Not Just Silencing the Scanner

A SAST finding may disappear after changing a few characters while the weakness remains on another path. Therefore, distinguish:

- **Fix implementation:** change code or config.
- **Test fix:** prove behavior/security invariant.
- **Scope review:** examine similar functions/paths.
- **Risk closure:** verify the finding is absent in the relevant build/deployment.
- **Documentation:** record decisions and limitations.

### 18.1. Example: Fixing SQL Injection

A fix using **parameterized queries** is stronger than manual string escaping. Also check:

- Dynamic ORDER BY, table/column identifiers (allowlist).
- Other query builders in the same module.
- Bulk/search/export paths using the same helper.
- Tenant/owner predicates are not missing.
- Result DTO returns only permitted fields.
- Real prepared statement parameterization on the driver in use.

### 18.2. Example: Fixing Path Traversal

If SAST reports `filePath = base + request.filename` followed by `Files.readAllBytes`, one must:

1. Define the allowed root/namespace.
2. Canonicalize/resolve using proper API/platform semantics.
3. Verify the result remains within the allowed root.
4. Check symlinks, races, filesystem permissions, and file types.
5. Test invalid filenames, path normalization, encoded forms.
6. Prevent callers from reading files from another tenant even if the path lies within the allowed root.

Using only `filename.replace("../", "")` may not fully resolve path traversal.

### 18.3. Example: Fixing SSRF

For an API that fetches URLs, review:

- Who is allowed to request outbound fetches, and for what purpose?
- URL allowlist by protocol/host/port and DNS/IP.
- Redirect policy and resolution/re-resolution behavior.
- Destinations to private/loopback/link-local/cloud metadata addresses.
- Network-level egress restrictions.
- Credential leakage via headers/redirects.
- Logging/monitoring and timeout/size limits.

Do not assume a regex checking “starts with https” is sufficient mitigation.

### 18.4. When Is a Finding Closed?

At minimum, this requires:

- Reviewed code/config change.
- SAST re-scan under the right rule and commit.
- Security-specific test or justification of verification method.
- No similar alternate vulnerable paths in scope.
- Clear runtime deployment status when the finding affects production.
- Evidence and residual risk with an owner.

**A SAST scan pass does not replace acceptance testing of security requirements.**

## 19. Suppression and Accepted Risk: Different, Both Require Governance

Some findings are verified as non-applicable, or a fix must be deferred. The two cases must be separated:

- **False-positive suppression:** the tool reports a pattern that does not correspond to a security weakness in the verified context.
- **Risk acceptance/exception:** a weakness or risk exists, but an authorized owner accepts it conditionally, with a time bound and compensating controls.

### 19.1. Suppression Governance Requirements

An ideal suppression should include:

- Finding/rule/fingerprint ID.
- Narrowest scope (file, line, symbol, or flow).
- Specific verified reason.
- Reviewer and decision date.
- Evidence link or testcase reference.
- Expiry/re-review trigger where appropriate.
- Audit history and re-verification when rule/tool/version changes.

Do not suppress a broad group of files or ruleset just to keep the dashboard green.

### 19.2. Rationale Example

> False positive: the value flagged by the rule as attacker input is actually derived from a fixed server-side enum after identity validation and cannot be controlled by the client; code path, test, and reviewer reference are attached. Re-review when the input source changes.

This rationale can be right or wrong depending on actual code; **there must be evidence**, not just words.

### 19.3. Time-Bounded Accepted Risk

> Confirmed issue on legacy admin workflow. Access is restricted by a dedicated network + JIT approval, with monitoring and a replacement plan. Risk owner accepts until date X; must not be marked “fixed,” and will be reassessed when exposure changes or the exception expires.

Use `accepted` instead of `false positive` to avoid hiding real risk visibility.

### 19.4. Suppression as Code

Inline suppress comments can be convenient but are easily abused. Require protected reviews for suppressions, allowlist rules, or a centralized exception registry. A scanner should not allow a PR to alter required rulesets without independent approval.

## 20. Configuring and Updating Rulesets

Tools do not automatically know each organization's security objectives. Rulesets should be governed like a **security control configuration**:

- Select appropriate language/framework profiles.
- Enable rules for weaknesses tied to the threat model and data classes.
- Create rules/models for internal wrappers, validated input sources, sanitizers, domain-specific sinks.
- Remove/baseline noisy rules with evidence rather than silencing them quietly.
- Track tool engine version, rule pack version, and analyzer mode.
- Test the ruleset itself with positive/negative fixtures.
- Approve ruleset and policy gate changes.
- Record deployment date, owner, backward compatibility, and rollback.
- Reassess findings when updating engines/rulesets because results can change even if source does not.

### 20.1. How Do Custom Rules Help?

In a Java project, custom rules can be built to find:

- Calling a custom SQL executor with string concatenation.
- Using `RestTemplate`/HTTP client wrapper with a caller-controlled URL.
- Omitting `tenantId` from certain repository/query patterns by convention.
- Logging a DTO type containing sensitive fields.
- Using a deprecated custom crypto helper.
- Calling raw `Runtime.exec` or a risky deserializer in a protected package.

**Custom rules do not automatically prove semantics** if they only check method names/annotations. For instance, a repository having `findByIdAndTenant` does not mean every caller passes a trusted tenant. Manual review and integration tests are required.

### 20.2. Rule Tests Should Include Safe Examples

If a rule flags every `query` method as SQL injection, CI will be noisy. Include fixtures for:

- Vulnerable concatenated SQL → expected finding.
- Parameterized SQL → expected no finding.
- Untrusted URL passed to fetch helper → finding if model supports it.
- Constant URL with approved host → no SSRF report under conditional rule.
- Context-correct trusted sanitizer → no finding if modeled.
- Bypassed sanitizer path → must still report.

No exploit needs to be run to test a rule; detection behavior can be verified using synthetic code.

## 21. Integrating SAST Properly into CI/CD

A pipeline may include:

```mermaid
flowchart TD
    PR["PR / Commit SHA"] --> RULE["Protected Scanner Configuration"]
    RULE --> BUILD["Safe Source / Bytecode Preparation"]
    BUILD --> SCAN["SAST Tool Execution"]
    SCAN --> FORMAT["Normalized Findings (e.g., SARIF)"]
    FORMAT --> TRIAGE["New vs Existing + Risk Triage"]
    TRIAGE --> GATE{"Blocking condition?"}
    GATE -->|"Yes"| FAIL["Block merge / require remediation or approved exception"]
    GATE -->|"No"| APPROVE["Merge under branch rules"]
    FAIL --> RESOLVE["Fix + Review + Re-scan"]
    RESOLVE --> SCAN
    APPROVE --> RELEASE["Controlled Build + Deployment"]
    RELEASE --> VERIFY["Runtime security checks and evidence"]
```

### 21.1. Boundaries to Protect

A SAST scanner may be asked to process PR-controlled source. If build preparation runs PR Gradle plugins/test tasks, the scan environment could execute untrusted code.

Design must enforce:

- Low-trust PR runners without production secrets.
- Minimal CI token permissions and independent branch protection.
- Not using PR source to control release signing/publishing.
- Scanner config/ruleset cannot be arbitrarily disabled by a PR.
- Only trust scan artifacts from a verified run/commit.
- Safe artifact upload avoiding leaks of proprietary code, tokens, or data.
- Separate trusted promotion step if results need to be published.
- Network egress and dependency resolution aligned to risk.
- Job timeouts/resources to prevent scan-induced denial of service.

### 21.2. CI Gates Must Inspect Real Results

A workflow with a step named “SAST passed” where the scanner fails and a script uses `exit 0` can let commits pass. The gate must verify:

- The scanner process actually succeeded, without timeout/partial execution.
- Code coverage and ruleset match policy.
- Findings are parsed in the expected format/version.
- Unapproved blocking findings block merge.
- Scan results bind to the SHA of the merged code.
- Branch rules are not bypassed outside audit.
- Tool unavailability has a defined **fail-safe/exception**, not automatic permission.

### 21.3. Never Mark Status “Safe” When the Scanner Fails

If scan infrastructure breaks, the outcome must be recorded as **scan failed/unknown**, distinct from **scan completed/no blocking findings**. Depending on criticality, merge may be blocked or granted an exception with an owner/time limit and follow-up check. Do not fabricate a pass.

## 22. Illustrative CI Pipeline Sample

The sample below is a **pseudo-configuration**, not a copy-pasteable runnable workflow. All action refs, scanner commands, and permissions must be replaced with concrete, reviewed configurations before production.

```yaml
name: security-static-analysis-example

on:
  pull_request:

permissions:
  contents: read

jobs:
  sast:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - name: Checkout reviewed PR revision
        uses: actions/checkout@<APPROVED_PINNED_COMMIT>
        with:
          persist-credentials: false

      - name: Prepare language environment
        uses: actions/setup-java@<APPROVED_PINNED_COMMIT>
        with:
          distribution: temurin
          java-version: "21"

      - name: Run approved scanner
        shell: bash
        run: |
          # Replace with the actual approved scanner command,
          # project paths, ruleset, policy and SARIF output settings.
          echo "Scanner invocation intentionally omitted"

      - name: Evaluate policy gate
        shell: bash
        run: |
          # Replace with trusted status/report validation.
          # A real gate MUST NOT claim success if the scan did not run.
          echo "No effective gate in this training example"
```

### 22.1. Why Is This Example Not Production-Ready?

- Scanner invocation and policy gate are placeholders; it **performs no actual scan**.
- Hosted runner image `ubuntu-latest` can change; production requires targeted version/source governance.
- No dependency resolution/compilation isolation for Java.
- No reports, commit SHA binding, branch enforcement, or exceptions.
- No secure artifact upload and evidence retention.
- No coverage error handling or tool failure behavior.

**Do not use the config above to prove a SAST control operates.** It only illustrates step placement and trust boundaries.

### 22.2. Repositories with Multi-Module Gradle

Ensure the scanner properly handles:

- `settings.gradle`/module discovery.
- Java source and generated code requiring analysis.
- `runtimeClasspath` or `compileClasspath` when required by the analyzer.
- Profiles, Spring component scanning, framework models.
- Worker/CLI modules outside the web API.
- JDK version and bytecode compatibility.
- Compile errors and partial analyses.
- Dependency/plugin execution in an isolated runner.

In authoring this lesson, neither Gradle nor a scanner was executed on the repository; commands are illustrative only.

## 23. Java/Spring Boot: Common Inspection Surface

| Component | Examples of patterns to watch | Additional verification needed |
| --- | --- | --- |
| Controller | `@RequestParam`/`@RequestBody` to sensitive service | Validation and authorization |
| Service | String composition, data transformation | Context and business invariants |
| Repository | Dynamic JPQL/SQL, native query | Bind parameters, tenant constraints |
| HTTP clients | `RestTemplate`/`WebClient` receiving external URLs | SSRF/redirect/network egress |
| Serialization | Generic deserializer and polymorphic types | Trusted type controls, library config |
| XML processing | Factory/parser allowing external entities | XXE protection per API |
| Logging | Token/PII/request body into logger | Redaction, retention, and access |
| Cryptography | Hardcoded keys, risky modes | Algorithm policy, IV/nonce/key lifecycle |
| Auth/security config | Permissive matchers, disabled guards | Runtime filter chain and route coverage |
| File API | Client path/filename → filesystem | Canonicalization, permissions, tenancy |
| Async handlers | Message content → command/query | Producer trust, delegated scope |
| Build/config | Debug settings, credentials, vulnerable helpers | Environment-specific runtime state |

### 23.1. Spring Annotations Do Not Automatically Create Complete Security

- `@Validated` or bean validation addresses format/bounds, not resource-level authorization.
- `@PreAuthorize` may check a coarse role while missing tenant/owner/state.
- `@Transactional` supports transaction semantics but does not protect against all races/business invariants.
- `@Repository` does not prove queries use parameter binding.
- `@ControllerAdvice` can standardize errors yet still needs to avoid leaking secrets/PII.
- A security filter chain on a set of routes does not automatically cover asynchronous jobs or storage URLs.

### 23.2. Framework-Specific SAST Models

If a scanner has models for Spring MVC/Security/JDBC, it can track data flow better than a generic Java parser. However, versions, custom wrappers, and DI proxies can cause flows to be missed or miswired. Choose a pilot test reflecting the actual architecture in use rather than relying solely on “supports Java” marketing.

## 24. Java Example: SSRF and SAST Limitations

An API accepts a URL for the server to fetch a resource:

```java
@RestController
class PreviewController {
    private final RestTemplate httpClient;

    @GetMapping("/preview")
    String preview(@RequestParam String targetUrl) {
        // INSECURE EXAMPLE: uncontrolled external URL.
        return httpClient.getForObject(targetUrl, String.class);
    }
}
```

A SAST tool may treat `targetUrl` as a source and `getForObject` as an HTTP sink, reporting **SSRF** risk.

### 24.1. What the Scanner Has Not Proven

- Does the server have a network route to internal/metadata hosts?
- Does the service have a blocking proxy/egress policy?
- How are redirects/DNS/rebinding handled?
- Is the URL restricted to approved targets by other guards?
- What authentication/permissions does the caller need?
- Is the response exposed back to the user or logs?
- Does the HTTP client automatically send sensitive credentials/headers?

### 24.2. Secure Design Direction

Do not merely allow strings starting with `https://...`; define a destination policy per business use case: canonical parsing, allowed host/port/scheme, relevant DNS/IP checks, redirects, network-level egress restrictions, token stripping, and timeouts/resource quotas.

If only a few internal templates ever need to be viewed, a better design is **not accepting an arbitrary URL**, instead accepting a key for an allowlisted resource. A security design decision can eliminate the entire attack surface rather than searching for complex sanitizers.

### 24.3. Verification

- SAST shows code no longer passes an untrusted URL directly to the sink, if the model supports it.
- Configuration review confirms destination policy is correct.
- Integration tests with allowed/denied targets in a sandbox.
- Safe-environment testing of redirects, DNS/IP edge cases, and network egress.
- Resource authorization/data minimization and logs are checked.

## 25. Java Example: Sensitive Logging and Confidential Information

```java
@PostMapping("/login")
public LoginResponse login(@RequestBody LoginRequest request) {
    // INSECURE EXAMPLE: may log password and PII.
    log.debug("login attempt payload={}", request);
    return authService.authenticate(request);
}
```

If `LoginRequest.toString()` contains the password, logs may accidentally retain credentials. SAST may identify certain patterns passing sensitive fields to a logger, but may not know DTO serialization, log appenders, and runtime redaction.

### 25.1. Remediation Approach

- Do not log full request/response bodies on credential endpoints.
- Log minimal audit metadata such as opaque subject ref, event type, reason code, correlation ID.
- Review `toString()`/serialization of DTOs and error pathways.
- Using fake test data, inspect logs at the sink/collector.
- Restrict access, retention, and integrity of the log store.

### 25.2. If Credentials Were Already Exposed

Removing the logging statement is not enough: assess the scope already logged, access/retention, revoke/rotate credentials, and perform incident handling according to risk. A SAST finding can signal an **exposure that has already occurred**, not just a potential source bug.

## 26. Testing the SAST Control: Verifying the Tool Works Properly

Separate **testing a scanner rule** from **testing application security behavior**.

### 26.1. Rule Detection Test

Feed a Java fixture with an unsafe SQL concatenation path and verify the scanner detects it. Feed a parameterized version and verify false positives drop. Verify scan errors and rule activation.

### 26.2. End-to-End Control Test

Run an intentionally insecure code fixture through a test PR pipeline (in a sandbox) and verify:

- The scanner scans the exact commit.
- The rule generates a finding with properly parsed data.
- The policy gate blocks merge under configured conditions.
- The author cannot disable config/ruleset without review.
- Approved exceptions have scope/expiry.
- Retest after fix produces the corresponding status.
- Evidence artifacts have provenance and retention.

### 26.3. Application Security Test

For SQL injection, use unit/integration tests to prove parameter binding and prevent input from altering query semantics. For BOLA, use a valid token from tenant B against a real resource in tenant A, verifying deny + no side effects. Application tests supplement what a scanner cannot infer.

### 26.4. Failure Injection

If the scanner is unavailable, report format is malformed, the tool times out, or build preparation fails, CI must report **unknown/failure** per policy, not convert it into “0 vulnerabilities.”

## 27. Scan Completeness and Analysis Code Coverage

**Scan coverage** is not test line coverage. It answers which code the tool read and analyzed under which rules.

Factors:

- Total repositories/modules in the population.
- Supported language/bytecode versions.
- Included or excluded files/paths.
- Generated code and build profiles.
- Framework models/classpath completeness.
- Compile failures and unresolved symbols.
- Full vs incremental scope.
- Rulesets and disabled categories.
- Max file size, timeout, resource cutoffs.
- Unscanned third-party components and binaries.
- Tested/assessed revision vs deployed revision.

### 27.1. False Assurance from the Wrong Denominator

If a scanner only scans the web API without scanning the background worker, a dashboard claiming “100% critical services scanned” can be misleading. Define the **population** by services/repos/modules/critical paths, not merely by successful CI job count.

### 27.2. An Analyzer Error Budget Does Not Replace a Vulnerability Budget

A tool skipping some files due to parser errors may still exit zero depending on config. Alerts and policies are needed for **partial scans**. Do not treat 95% files scanned as 95% vulnerabilities covered.

## 28. Standardized SAST Results and SARIF

Many tools support structured reporting formats; **SARIF (Static Analysis Results Interchange Format)** is an interchange format for static analysis results. It can describe tools, rules, results, locations, code flows, and metadata.

### 28.1. Key Fields to Check

- Scanner name/version and ruleset/analysis profile.
- Rule identifier, severity/level, CWE mapping if available.
- File path/line/column and message.
- Code flow/source–sink trace if available.
- Result fingerprint for tracking across commits.
- Commit/repository/run identity and environment.
- Scan status, scope, errors, and exclusions.
- Triage/resolution/suppression references.
- Provenance/integrity of the report artifact.

### 28.2. SARIF Is a Report, Not Security Proof

A validly parsed SARIF report does not prove:

- The scanner scanned all source.
- Rules recognized framework behavior.
- Findings were reviewed.
- Fixes were deployed.
- The system is safe from business logic flaws.

Combine **report + scan config + pipeline logs + tested commit + reviewer decisions + runtime verification**.

### 28.3. Fingerprint Drift

File renames, code movement, and ruleset changes can make a finding appear under a new ID or falsely appear fixed. Baseline reconciliation needs to inspect matching logic and sample reviews rather than just counting disappeared findings.

## 29. Risk–Control–Evidence Mapping for SAST

For SAST to contribute to Security Assurance, tie findings to security objectives and controls instead of just totaling warning counts.

| Risk scenario | Control objective | SAST / control contribution | Evidence and supplemental checks |
| --- | --- | --- | --- |
| SAST-R01: Input controls SQL | Queries do not execute unauthorized syntax | Taint rule for SQL sink | Source–sink trace, parameter binding review, tests |
| SAST-R02: Shell command injection | No untrusted input passed to shell | Rule detecting process/shell use | Code review, safe negative tests |
| SAST-R03: Client URL causes SSRF | No access to prohibited destinations | Taint rule for HTTP sink | Egress/redirect/DNS tests |
| SAST-R04: Path traversal | Access files only within authorized root | File-path source/sink detection | Filesystem/canonical path tests |
| SAST-R05: Token/PII in logs | No disclosure of sensitive data | Sensitive-logging rules | Log inspection, redaction, retention |
| SAST-R06: Inappropriate crypto primitive | Use cryptography per policy | Insecure algorithm/API rules | Crypto review and config/test vectors |
| SAST-R07: Insecure deserialization | Input does not cause unsafe object execution | Deserializer pattern rule | Deserialization config, sandbox tests |
| SAST-R08: BOLA in report API | Only authorized tenant/owner can read | SAST may catch a missing-guard pattern | **Mandatory cross-tenant integration test** |
| SAST-R09: User self-approves transfer | SoD and business-state authorization | SAST has limited coverage | Domain rule review, state/SoD tests |
| SAST-R10: Scanner skips worker | No missed critical code paths | Scanner scope policy | Module/worker scan coverage report |
| SAST-R11: Rule disabled in PR | No bypassing security gate | Protected scanner config and approval | Ruleset diff, branch policy audit |
| SAST-R12: False positive suppressed arbitrarily | Evidence-based triage | Suppression workflow | Rationale, reviewer, expiry, evidence |
| SAST-R13: Tool crash treated as pass | Prevent false assurance | Fail-safe scan status handling | Tool outage/failure tests |
| SAST-R14: Fix only on main branch | Production must run fixed code | Source-to-deploy trace | Build/deploy digest, runtime verification |
| SAST-R15: Legacy high-risk backlog lingers | Remediate risk within deadlines | Risk-based baseline and backlog review | Finding owner, SLA, escalation |
| SAST-R16: Missing framework model | Evaluate critical paths | Model validation and complementary testing | Pilot test, negative ruleset tests |
| SAST-R17: Malicious PR abuses scanner | Protect CI identity and secrets | Isolated scan runner | Token permissions, secret/network denial |
| SAST-R18: Report tampered/replaced | Evidence integrity | Provenance and protected artifact store | SHA/report run ID, audit |
| SAST-R19: Advisory in dependency | Handle known vulnerable package | **SCA**, not SAST alone | SBOM, vendor advisory, affectedness |
| SAST-R20: IAM/config runtime drift | Running policy meets requirements | Runtime policy verification, outside SAST | Deployed config, IAM/PEP tests |

### 29.1. One Risk May Require Multiple Controls

For SQL injection, SAST is **detection**; parameterized queries and restricted DB privileges are **preventive controls**; integration tests are **verification**; monitoring is a **detective control** at runtime. Do not substitute one category for another.

### 29.2. Do Not Count Findings as Coverage

A SAST tool might detect 5 SQL injections while missing 3 background jobs. Finding many issues proves the tool is useful, **not that every attack path was scanned**.

### 29.3. Evidence Maps to Control Claims

Do not use a “zero new critical findings” report to prove tenant isolation, crypto key rotation, or production access governance. Each objective requires appropriate evidence.

## 30. Claim–Argument–Evidence: SAST as an Assurance Component

### 30.1. Example Claim

> **CLAIM-SAST-001:** Java/Spring Boot changes to the Transfer API on protected branches are scanned by SAST with an approved ruleset prior to merge; findings exceeding acceptable risk are triaged, remediated, or handled via valid exceptions and verified within policy scope.

### 30.2. Argument

1. A repository/module inventory exists and classifies code paths requiring scanning.
2. Official CI triggers the scanner for every protected PR and release change in scope.
3. The tool and ruleset support the Java/Spring Boot patterns in use, verified via fixtures.
4. Scan results include success/failure status, commit SHA, and config version.
5. The quality gate reads real results and blocks findings above thresholds, with no unaudited bypasses.
6. Triage records owners, finding status, evidence, false-positive rationale, and exceptions.
7. Remediation is verified via re-scan and security-relevant tests.
8. Merged/deployed revisions have traceability to review/build results and runtime.
9. Periodic full scans, drift reviews, incident feedback, and metrics surface gaps.

### 30.3. Expected Evidence

- Approved SAST policy, threat/risk mapping, and ruleset.
- Tool language/framework support & fixture validation.
- CI workflow/ruleset version and branch protection.
- PR/source/merge commit IDs and run IDs.
- SARIF/findings reports with provenance, scan coverage, errors.
- Reviewer triage notes, exceptions, and deadlines.
- Remediation commits with re-scan/retest.
- Release artifact digest and runtime deployment mapping.
- Population/coverage report, missed scans, and security assessment.

### 30.4. Assumptions and Limitations

- Repository/module inventory is complete per defined scope.
- CI platform/counter-signing/evidence store are trustworthy within approved boundaries.
- Tool rules do not fully cover business logic and runtime policies.
- Absence of findings does not prove absence of vulnerabilities.
- Dynamic/reflection/third-party code may lie outside analyzer coverage.
- Failed and bypassed scans must be recorded separately, not counted as passes.

### 30.5. Appropriate Conclusion

If CI scans and rulesets are right, evidence can support the conclusion **“SAST control operated effectively for the sampled PR population within the stated scope.”** It does not support the conclusion **“all APIs have no security vulnerabilities.”**

## 31. YAML Template for a SAST Assurance Record

The template below **only illustrates how to structure evidence**, not an active scanner configuration or real assessment data.

```yaml
sast_assurance:
  assessment_id: "SAST-DEMO-001"
  service: "transfer-api"
  module: "SECURITY_SECURITY_ASSURANCE"
  period: "<review-period>"
  scope:
    repository: "<repository-id>"
    modules:
      - "api"
      - "application"
      - "report-worker"
    protected_refs: ["<approved-branch-ref>"]
    exclusions: ["<documented-exclusion>"]
    primary_language: "java"
    framework: "spring-boot"
  policy:
    policy_id: "<sast-security-policy-id>"
    version: "<approved-policy-version>"
    owner: "<appsec-owner>"
    gate: "<blocking-findings-rule>"
    baseline: "<reviewed-baseline-reference>"
    suppression_workflow: "<suppression-policy>"
  scanner:
    name: "<approved-scanner>"
    engine_version: "<scanner-version>"
    ruleset_id: "<ruleset-reference>"
    ruleset_version: "<ruleset-version>"
    framework_models: ["<model-ids>"]
    analysis_mode: "<full-or-incremental>"
  sample_run:
    ci_run_id: "<ci-run-id>"
    commit_sha: "<scanned-commit>"
    started_at: "<UTC-time>"
    finished_at: "<UTC-time>"
    scan_status: "not_assessed"
    compilation_status: "not_assessed"
    analyzed_modules: []
    skipped_files: []
    report_ref: "<protected-report-link>"
    report_integrity_ref: "<digest-or-signed-evidence>"
  finding_summary:
    candidate: null
    confirmed: null
    false_positive: null
    unresolved: null
    accepted_exception: null
    blocking_open: null
  sampled_finding:
    finding_id: "<finding-id>"
    rule_id: "<scanner-rule-id>"
    severity: "<rule-severity>"
    context_risk: "<risk-assessment-reference>"
    disposition: "pending"
    owner: "<engineering-owner>"
    fix_commit: null
    retest_run_id: null
    verification_ref: null
  related_controls:
    - id: "SAST-CI-GATE"
      evidence: "<branch-protection-audit>"
    - id: "SAST-TRIAGE"
      evidence: "<finding-review-log>"
    - id: "SAST-RULE-QUALITY"
      evidence: "<rule-fixture-test>"
  runtime_trace:
    build_digest: "<artifact-digest>"
    deployment_id: "<deployment-id>"
    environment: "<environment>"
    limitations:
      - "Business authorization verified separately"
  evidence_provenance:
    collector: "<authorized-collector>"
    collected_at: "<UTC-time>"
    storage: "<restricted-evidence-store>"
    integrity_reference: "<managed-integrity-id>"
  assessment:
    design_effectiveness: "not_assessed"
    operating_effectiveness: "not_assessed"
    conclusion: "insufficient_evidence"
    residual_risk_owner: "<risk-owner>"
    next_review_trigger:
      - "Scanner or ruleset change"
      - "New framework or module"
      - "Security incident or escaped vulnerability"
      - "Change to protected CI configuration"
```

### 31.1. Why Record Scan Status Explicitly?

A missing report could mean the scan did not run, failed, failed to upload an artifact, or truly had no findings. Only the `scan_status` field together with logs distinguishes these; never record `0 findings` for an unexecuted scan.

### 31.2. Store Only Authorized Identifiers and Evidence

Do not put raw secrets, access tokens, passwords, customer data, or unnecessary proprietary code into finding notes. Tool artifacts may contain source excerpts/flows and require controlled access/retention.

## 32. Case Study: Deploying SAST for a Multi-Tenant Transfer Platform

### 32.1. System Context

Assume an organization develops a system with:

- Java/Spring Boot API for customers and staff.
- PostgreSQL storing account/transfer/report metadata.
- Kafka or similar broker handling payment/export jobs.
- Kubernetes running multiple replicas and workers.
- Identity provider and policy engine granting permissions by tenant/action/resource.
- Gradle multi-module build with direct/transitive dependencies.
- CI producing JARs/container images and promotion pipeline.
- Financial data and PII with sensitive classification.

The AppSec team deploys SAST to find **unsafe data-flow patterns, insecure APIs, cryptographic/logging misuse** prior to merge.

### 32.2. Defining the Risk Scope

| Risk | SAST contribution | Mandatory supplement |
| --- | --- | --- |
| Input into SQL | Data-flow rule | DB parameterization/tests |
| File upload/path | Path source/sink | Filesystem permissions/tests |
| Partner callback URL causes SSRF | HTTP source/sink | Egress/redirect tests |
| Token logged | Sensitive logging rule | Log inspection/incident treatment |
| Report belonging to another tenant | Custom missing-guard may assist | Negative resource authorization tests |
| Maker self-approves | SAST struggles to infer domain meaning | State-machine/SoD tests |
| Duplicate payment execution | May see risky patterns, insufficient | Idempotency/concurrency/provider tests |
| Vulnerable dependency | Outside traditional SAST | SCA/SBOM/vendor advisory |
| Public object storage | Outside Java source scan | IaC/cloud/runtime verification |

### 32.3. Findings Detected in a PR

A PR adding a report search feature has:

1. **SAST-F01:** `reportName` concatenated into native SQL in the repository.
2. **SAST-F02:** `ReportRequest.toString()` contains customer email and payment metadata fields, passed to debug logging.
3. **SAST-F03:** `previewUrl` goes to an HTTP client without a clear destination policy.
4. **SAST-F04:** a helper processing a path from an upload filename lacks verified canonical path handling.

Meanwhile, a security reviewer discovers additionally:

5. **MANUAL-F05:** `GET /reports/{id}` only checks role and lacks tenant/resource authorization.
6. **MANUAL-F06:** the export worker trusts `tenantId` in the job payload from an unverified source.
7. **MANUAL-F07:** a transfer maker can approve their own transaction if they hold two roles.

### 32.4. Lessons from the Analysis

- **SAST helps detect specific patterns** and pinpoints where to fix.
- **Reviewers/domain tests** uncover authorization, delegation, and SoD flaws that SAST may not recognize.
- Do not call the three manual findings “SAST missed” out of context if they fall outside the designed ruleset. Instead, record **coverage gaps and required supplemental controls**.
- The scanner may still report false positives; each rule/source/sink must be triaged.

### 32.5. Remediation Plan

- F01: use parameterized SQL and check dynamic column names, tenant scope.
- F02: replace full DTO logging with minimized metadata; inspect historic logs and secret exposure if applicable.
- F03: design server-side approved destination list/egress policy and tests.
- F04: canonical file handling, allowlisted storage, resource authorization.
- F05: subject–action–resource authorization and tenant-scoped query.
- F06: trusted producer/job context/worker identity, reauthorization, and replay control.
- F07: creator–approver relation check with state-machine tests.

### 32.6. Case Acceptance Matrix

| Case | Verification | Evidence |
| --- | --- | --- |
| F01 SQL | Source–sink SAST scan and safe integration tests | Scan report + query test |
| F02 Logging | Negative log inspection with fake PII | Log/audit result |
| F03 SSRF | Destination/network policy test | HTTP client config + egress trace |
| F04 Path | Traversal/boundary tests on sandbox | File access tests |
| F05 BOLA | Valid tenant A token → existing report B denied | API + DB/no-side-effect result |
| F06 Worker | Forged/out-of-scope job rejected | Queue/worker policy test |
| F07 SoD | Maker cannot approve own transfer | Business state test |

### 32.7. Version and Deployment Analysis

PR re-scan is clean on commit B, but production still runs an artifact from commit A. Reports must distinguish **source remediated** from **production remediated**. Closing a finding with production impact requires tracing source → tested build digest → deployed digest, runtime verification, and incident assessment if signs of exploitation preceded the fix.

### 32.8. Review Decision

If F01–F04 are fixed while F05–F07 still pose serious risk, do not approve release just because “SAST 0 high findings.” Separate release conditions are needed for manual findings and control evidence.

## 33. Test Matrix for a SAST Assurance Program

The following scenarios are for **sandbox environments, fake data, and authorized test repositories**, not a recommendation to run dangerous code in production.

| Test ID | Condition / action | Expected outcome |
| --- | --- | --- |
| SA-T01 | Java fixture with untrusted input concatenated into SQL | Rule identifies source–sink if policy requires |
| SA-T02 | Same query using bind parameters | Does not report the same false finding |
| SA-T03 | Input flows controller → service → repository | Interprocedural rule detects if supported |
| SA-T04 | Scanner lacks required classpath | Reports partial/incomplete, not treated as pass |
| SA-T05 | Generated code file contains risky API | Inclusion/exclusion recorded per policy |
| SA-T06 | PR modifies file outside configured scan paths | Coverage gap detected/escalated |
| SA-T07 | Ruleset changes between two runs | Clear version history and rebaselining |
| SA-T08 | PR attempts to disable scanner or blocking rule | Protected configuration/approval gate blocks |
| SA-T09 | Scanner process times out | CI status failed/unknown, not recorded as zero findings |
| SA-T10 | Scanner returns malformed output | Fail-safe parser/gate |
| SA-T11 | Scanner reports confirmed high-risk finding | Gate blocks per policy |
| SA-T12 | Finding marked false positive without rationale | Triage review rejects |
| SA-T13 | Valid suppression expires | Re-review trigger fires |
| SA-T14 | Legacy high-risk finding baselined | Risk backlog stays visible with owner |
| SA-T15 | Finding fixed in PR but source revision changes again | Re-scan/approval freshness enforced |
| SA-T16 | Scan report belongs to different commit than merge commit | Gate does not accept mistakenly |
| SA-T17 | Valid SQL injection path fixed in code | SAST re-scan and security tests pass |
| SA-T18 | Input from header flows to HTTP client URL | SSRF taint rule triggers if modeled |
| SA-T19 | Sensitive DTO logged | Rule or compensating review/test detects |
| SA-T20 | Key/secret-like literal is a fake fixture | Evidence-based triage, does not hide real secrets |
| SA-T21 | Tool reports CVE unrelated to source weakness | Routed properly to SCA/affectedness |
| SA-T22 | Source SAST clean but runtime dependency vulnerable | SCA continues to detect |
| SA-T23 | API has BOLA despite method role check | Negative cross-tenant API test detects |
| SA-T24 | Maker self-approves violating policy | Domain test detects outside SAST |
| SA-T25 | PR scan passes but worker module unscanned | Overall coverage report does not pass |
| SA-T26 | SARIF report modified after generation | Artifact integrity/provenance check catches |
| SA-T27 | Scanner must not receive production secrets | CI identity/secret isolation test |
| SA-T28 | Current scan “0 findings” with 5 open baseline issues | Dashboard displays full picture |
| SA-T29 | Fix deployed to only one region | Scope/production status reports partial |
| SA-T30 | Vulnerability reappears after refactor | Reopen or new fingerprint reconciled |
| SA-T31 | New framework version lacks analyzer model | Tool validation and risk review |
| SA-T32 | Evidence store unreachable | Assessment records insufficient evidence |
| SA-T33 | Wrong scanner owner modifies gate directly | Change governance detects and handles |
| SA-T34 | SAST false negative in known benchmark | Tool limitation and compensating test recorded |
| SA-T35 | Direct API request uses invalid token to test BOLA | Test oracle rejected because it never reached authz |
| SA-T36 | Release artifact does not match scanned source | Traceability gate/assessment fails |

### 33.1. Distinguishing Detection Tests from Effectiveness Tests

- **Detection test:** scanner recognizes a known coding pattern.
- **Process/control test:** pipeline runs scanner, gate/triage/remediation follow policy.
- **Application test:** runtime behavior does not violate security requirements.
- **Assurance sample:** select a population of PRs/commits/runs to evaluate actual control operation.

Passing one layer does not replace the others.

### 33.2. Negative Test Oracles Must Be Precise

If a test only checks CI exit code without confirming the scanner ran, a step can print “scan success” and return 0. If a test only counts findings without verifying scanned files/modules, 0 can mean **unscanned**. Always check preconditions, run status, policy configuration, and evidence.

## 34. Quality Gate: Choosing Thresholds by Risk and Handling Capacity

A gate may consider:

- New confirmed high/critical findings in changed code.
- Rule categories with special impact (e.g., credential exposure).
- Scan completeness and tool health.
- Confidence level, exploitability/reachability when evidence exists.
- Mandatory triage for findings in security-critical modules.
- Historical risk backlog and exception validity.
- Reviewer approval of suppressions/risk acceptances.
- Mandatory code review and security tests for specific requirements.

### 34.1. Why Not “Block Every Warning”?

An overly noisy rule can drive developers to ignore results or disable the scanner. A risk-based gate works better with **detection quality, review ownership, time budgets, and escalation**.

### 34.2. Why Not “Only Block Critical”?

A moderate finding in an exposed API handling sensitive or multi-tenant data can represent high risk. Gates should reflect context rather than a single default scalar severity.

### 34.3. When the Scanner Breaks

Use distinct statuses:

```text
SCAN_SUCCESS + NO_BLOCKING_FINDING
SCAN_SUCCESS + BLOCKING_FINDING
SCAN_PARTIAL / ANALYSIS_INCOMPLETE
SCAN_FAILED / INFRASTRUCTURE_ERROR
SCAN_NOT_RUN / SKIPPED
EXCEPTION_APPROVED_WITH_SCOPE_AND_EXPIRY
```

Do not merge the last four statuses into “SAST passed.”

## 35. Valuable Metrics and Dashboards

| Metric | Question answered | Interpretation warning |
| --- | --- | --- |
| Repos/modules in scan population | Are we scanning the right places? | Missing worker/admin/legacy code |
| Scan success vs failure/partial rate | Is the scanner working? | Zero findings when the tool did not run |
| Critical code paths covered | Are high-risk paths scanned? | Lines scanned ≠ vulnerability coverage |
| New confirmed findings by category | What weaknesses are detected? | Increases may reflect better detection |
| True-positive yield/triage accuracy | Are rules useful? | Sample bias and unknowns |
| False-positive rate | Does noise impact developers? | Improper suppression can make numbers look good |
| Median time-to-triage | Are findings assessed quickly? | Fast does not mean accurate |
| Time-to-remediate by risk | Are findings resolved on time? | Ticket closed does not mean deployed |
| Reopened findings | Fix/regression quality | Fingerprint drift needs reconciliation |
| High-risk backlog / expired exceptions | Residual risk | Baseline is not a pass |
| Security rule coverage | Do security objectives have matching rules/tests? | Scanner cannot cover every domain invariant |
| Tool/ruleset drift | Does config still match policy? | Newer version is not automatically better |
| Blocked merges with confirmed findings | Is the gate effective? | Many blocks alone do not prove the system is safe |
| SAST findings escaped to production | Improvement opportunities | Not all escaped defects are known |
| Evidence build/commit alignment | Are results still applicable? | Scanning right commit does not prove deployment |
| Developer review load | Is the process sustainable? | Counting comments encourages box-ticking |
| Security-specific tests accompanying fixes | Verifiability | Test name does not guarantee a right oracle |

### 35.1. Denominator for Scan Coverage

```text
SAST Process Coverage =
  Required source revisions/modules with completed,
  policy-compliant SAST runs
  ---------------------------------------------
  All source revisions/modules requiring SAST
  during the assessment period
```

Separate **not run, failed, partial, exception** from completed. Do not call this metric “percentage of vulnerabilities detected.”

### 35.2. Zero Findings Is Not a Standalone Success KPI

The tool may lack support for a framework or developers may have suppressed all findings. Combine **coverage, quality, remediation, incidents, independent testing, and rule validation**.

## 36. Roles and Responsibilities

| Role | Responsibility |
| --- | --- |
| **Application/Service Owner** | Accountable for risks in the codebase and release decisions |
| **Development Team** | Fix weaknesses, update tests, participate in triage |
| **Security/AppSec** | Policy, ruleset, findings review, and security guidance |
| **SAST Platform Owner** | Tool configuration, availability, CI integration, and versioning |
| **Build/CI Platform Team** | Runner isolation, tokens, branch protection, artifact provenance |
| **Security Architect** | Mapping threats/requirements to SAST and other controls |
| **QA/Security Testing** | Positive/negative tests and verification of fixes |
| **SCA/Supply Chain Team** | Dependencies, SBOM, package/advisory affectedness |
| **SecOps/Incident Response** | Risk/exploitation signals, credential/data incident handling |
| **Risk Owner** | Approve exceptions and residual risk with scope/expiry |
| **Independent Assessor/Audit** | Evaluate design/operating effectiveness based on evidence |
| **Data/Privacy Owner** | Sensitive fields, log retention, and data-handling requirements |

### 36.1. Who Has Authority to Close a Finding?

Depending on policy: developers propose fixes/triage, reviewers or AppSec verify; risk owners accept risk above thresholds; release authorities make go/no-go decisions. Do not allow the same person to modify scanner rules, suppress findings, and bypass protected branches without commensurate controls.

## 37. Common Mistakes When Using SAST

| Mistake | Why dangerous | Improvement |
| --- | --- | --- |
| “SAST is the only static analysis” | Ignores other lint/type/semantic analyses | Understand each method's scope |
| “SAST doesn't run code so the runner is harmless” | Build prep/plugins can execute code | CI sandbox and least privilege |
| “SAST pass = secure system” | Ignores runtime/domain/architecture | Complementary testing + threat model |
| “Zero findings = zero vulnerabilities” | FNs, unscanned paths, disabled rules | Coverage/limitations reporting |
| “CVE = SAST finding” | Confuses package vulnerabilities with code weaknesses | Distinguish SCA/CVE/CWE |
| “Scanner severity = final risk” | Ignores exposure/impact/assets | Context-aware triage |
| “Scanner report is definitely exploitable” | False positives and assumptions exist | Validate conditions and test |
| “SAST always finds BOLA” | Tenant/business authorization needs domain logic | Negative resource tests |
| “Role annotation means right authorization” | Object/tenant/field scope may be missing | Resource-specific policy tests |
| “Adding more tools guarantees higher coverage” | Tools may share blind spots | Complementary independent evidence |
| “Scanning diffs alone is enough” | Legacy and interprocedural paths are missed | Full/periodic scans |
| “Only scan the web module” | Worker/CLI/admin paths lose coverage | Inventory modules and entry points |
| “Excluding generated code has no impact” | Generated/runtime paths may matter | Scope decision and tests |
| “Fix scanner warning with arbitrary escaping” | Wrong sink/context possible | Root-cause control |
| “Fixing the warning fixes production” | Correct artifact not yet deployed | Build/deploy traceability |
| “Suppressed means false positive” | Accepted risk gets hidden | Rationale, owner, expiry |
| “Tool error counts as a clean scan” | Creates false assurance | Fail-safe status handling |
| “CI job named sast means real scanning” | Step might run a no-op/`exit 0` | Validate execution/reports |
| “Code passed scanner so no secrets exist” | Secrets may be in logs/builds | Secret scanning and access review |
| “High precision means high recall” | Two different metrics | Pilots, benchmarks, independent tests |
| “Newer tool version is always better” | Rule/model drift and regressions | Validation/rollback |
| “SARIF output is enough evidence” | Lacks provenance, triage, runtime | Full evidence package |
| “Compliance met at 100% scanned” | Does not prove requirements are met | Design + operating effectiveness |
| “Every new flaw must block every merge” | Noise and availability impact | Risk-based thresholds + exceptions |
| “Zero high-risk backlog after re-baselining” | Hides known risks | Backlog visibility and ownership |

## 38. SAST Checklist for Security Assurance

### 38.1. Scope and Objectives

- [ ] Are SAST objectives tied to the risk register, threat model, and security requirements?
- [ ] Is the repository/module/API/worker/CLI inventory complete?
- [ ] Are languages, frameworks, JDK, and generated sources supported by the tool?
- [ ] Are full/incremental scan types and exclusions justified?
- [ ] Are compiler/classpath/framework models verified as correct?
- [ ] Do the baseline and risk backlog have owners/review triggers?
- [ ] Is SAST not confused with SCA/DAST/pentesting and runtime controls?

### 38.2. Tool, Rules, and Pipeline

- [ ] Are tool/engine/ruleset versions pinned/logged and approved?
- [ ] Are there positive/negative fixtures verifying rule detection?
- [ ] Do CI jobs run with least privilege and avoid exposing production secrets?
- [ ] Is build preparation for untrusted PRs isolated?
- [ ] Can protected branches/rulesets not be arbitrarily disabled by a PR?
- [ ] Are scan errors, timeouts, and partial runs distinguished from passes?
- [ ] Are scan results bound to commit SHA, CI run, and policy version?
- [ ] Do reports/artifacts have integrity/provenance and access/retention controls?
- [ ] Does the quality gate handle blocking findings and approved exceptions properly?
- [ ] Are periodic full scans and re-scans run when tools/rulesets change?

### 38.3. Triage and Remediation

- [ ] Do findings have sufficient rule, source–sink flow, file/line, and evidence?
- [ ] Did the reviewer verify attacker control, reachability, and impact?
- [ ] Is severity evaluated in context rather than using scanner defaults alone?
- [ ] Do false-positive suppressions have appropriate rationale/owner/expiry?
- [ ] Is accepted risk separated from false positive and fixed statuses?
- [ ] Does the fix address the root cause rather than rewriting code to evade the rule?
- [ ] Are there security-specific unit/integration/negative tests?
- [ ] Are test oracles and preconditions aligned to boundaries?
- [ ] Were similar paths and bypass conditions reviewed?
- [ ] Was re-scan/test run on the exact commit after fix, with reviewer closure?

### 38.4. Evidence and Operating Effectiveness

- [ ] Are the population/denominator of scan coverage clearly defined?
- [ ] Are counts of completed/failed/skipped/partial runs reported?
- [ ] Is evidence for design effectiveness separated from operating effectiveness?
- [ ] Does source-to-build-to-deployed digest traceability exist where needed?
- [ ] Are runtime authz/PII/config checked outside SAST?
- [ ] Are tool findings connected to risk–control–requirement–test–evidence?
- [ ] Are backlog/incident trends and escaped defects used to improve rules?
- [ ] Are scanner limitations and untested domains disclosed?
- [ ] Does the conclusion state repository, modules, revisions, period, environment, and residual risk?
- [ ] Are logs/report data protected, avoiding unnecessary secrets/PII?

A checklist standardizes questions; **it does not by itself prove every control is effective**. Reviewers must inspect concrete evidence, especially authorization and runtime logic paths that SAST cannot prove alone.

## 39. Applied Exercises

**Exercise 1 — Concept.** Explain what SAST is and distinguish style/nullability static analysis from security-oriented rules.

**Exercise 2 — Program Structure.** Using a simple Java method, describe AST, CFG, and call graph; show why regex is insufficient in certain cases.

**Exercise 3 — Source–Sink–Sanitizer.** Given a controller taking `@RequestParam` and concatenating into SQL, mark source, propagation, and sink; propose parameter binding and tests.

**Exercise 4 — Context-Correct Sanitizer.** Explain why HTML encoding is not SQL protection, and why parameterized SQL does not replace file-path authorization.

**Exercise 5 — Interprocedural Flow.** A controller → service → repository chain passes input across 4 methods. List the required scanner models/classpath and how to verify the finding.

**Exercise 6 — False Positive.** The scanner reports SSRF, but the URL is selected from a server-side enum. Write a triage rationale requiring source, guard, evidence, and reviewer.

**Exercise 7 — False Negative.** SAST misses SQL injection in a dynamic query builder. Propose rule model/pilot tests and supplemental checks.

**Exercise 8 — BOLA.** A method has `@PreAuthorize("hasAuthority('REPORT_VIEW')")` and then `findById(id)`. Explain why a SAST pass is not proof of tenant isolation; design a negative integration test.

**Exercise 9 — SAST vs SCA.** A dependency has an advisory while application code has no warnings. Specify SCA/affectedness responsibilities and runtime version verification.

**Exercise 10 — Scanner Policy.** Select gate criteria for a high-risk Java PR: tool health, changed findings, severity/context, approved exceptions, scan completeness, and report integrity.

**Exercise 11 — CI Failure.** The scanner times out, but the workflow uses `exit 0`. Identify the control gap and a negative test ensuring the gate fails safely.

**Exercise 12 — Suppression.** A developer adds a package-wide suppression to ship quickly. Design approval/risk exception/expiry instead of treating every finding as a false positive.

**Exercise 13 — Baseline.** A project has 40 historical findings, 3 of which are in the public auth API. Create a plan for baselining, risk triage, remediation, and backlog disclosure.

**Exercise 14 — Sensitive Logging.** A login DTO exposes the password in `toString()`. Write a review finding, risk, remediation, historic exposure assessment, and log redaction test.

**Exercise 15 — SSRF.** A controller receives a URL from a client. Propose destination/redirect/DNS/egress controls and identify what SAST cannot prove.

**Exercise 16 — Tool Comparison.** Design a pilot to select a Java/Spring scanner based on supported rules, triage quality, scan runtime, cost, data handling, language/framework models, and report format.

**Exercise 17 — Report/SARIF.** A report contains 0 findings but lacks scan status and analyzed files. Explain why evidence is insufficient and what metadata must be added.

**Exercise 18 — Rule Quality.** Author 3 positive and 3 negative fixtures for a SQL injection rule (concatenation, parameterized, trusted constant, untrusted path across methods).

**Exercise 19 — Transfer Platform Case.** Create a risk–control–evidence mapping for SQL injection, BOLA, transfer self-approval, sensitive logging, and SSRF; identify techniques outside SAST.

**Exercise 20 — Source-to-Production.** SAST re-scan passes on a new commit, but the cluster still runs the old image. Write an accurate status assurance conclusion and a plan to verify the deployed digest.

**Exercise 21 — Metrics.** A dashboard reports “100% SAST passed”; identify denominator, partial scans, disabled rules, baseline debt, and additional quality metrics needed.

**Exercise 22 — Claim–Argument–Evidence.** Write an assurance case for “changes in protected Java API modules are scanned by SAST before merge,” linking policy, CI run, source SHA, triage, and exceptions.

**Exercise 23 — Business Logic.** The scanner does not detect maker self-approval. Design a threat scenario, resource/state authorization requirement, and Gherkin tests.

**Exercise 24 — Regression.** After fixing SQL injection, a later refactor introduces string concatenation in a new helper. Design scanner coverage/fingerprint tracking and regression tests.

**Exercise 25 — Capstone.** Design a SAST program for 5 Java services, 2 workers, a GraphQL gateway, and multi-repository CI: inventory, ruleset, PR/full scan, owners, gates, remediation, evidence, monitoring, and residual risk report.

## 40. Conclusion

**SAST (Static Application Security Testing)** is the analysis of source code, bytecode, or static representations to detect **implementation patterns likely to create security weaknesses**, typically without running the application as a complete system for exploitation. Some tools rely on patterns/ASTs, while others use **control-flow, interprocedural data-flow, and taint analysis** to track data from untrusted sources to sensitive sinks. Consequently, SAST helps detect issues early—such as injection, risky API usage, cryptography misuse, path traversal, SSRF, or sensitive data logging—depending on language, framework, and ruleset.

**SAST does not prove an application is free of vulnerabilities.** False positives, false negatives, unscanned code, dynamic behavior, resource/tenant authorization, business workflows, runtime configuration, and deployment drift all limit what a scan result means. Therefore, SAST must be combined with **threat modeling, secure design/code review, SCA, negative integration tests, DAST/runtime verification, and operational controls**.

In **SECURITY_SECURITY_ASSURANCE**, a trustworthy conclusion must connect **risk/security objective → SAST requirement and ruleset → source revision/modules → scan execution/status → finding triage → remediation and retest → build/deployment traceability → evidence, limitations, and residual risk**. A “scanner pass” status is meaningful only when the scope is right, the tool/rules operated properly, finding decisions were reviewed, and results match the exact code. When source, frameworks, tools/rulesets, or environments change, evidence must be re-evaluated to maintain continuous security assurance across development and operations.
