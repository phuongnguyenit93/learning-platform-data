# Rule Structure: Identifier, Detection Condition, and Message

## Lesson Objectives

In **SAST (Static Application Security Testing)**, a rule describes **the code pattern or data flow of interest**, how the tool recognizes that pattern, and the information that must be displayed when it is detected. A well-designed rule helps developers fix the right issue; a vague rule easily causes false positives, misses vulnerabilities, or erodes team trust in scan results.

This lesson belongs to the **SAST Rules** chapter of the **DEVSECOPS_SAST_DAST** module. The module uses tools such as **Semgrep**, **CodeQL**, and **OWASP ZAP** to compare findings in source code against the behavior of the running application. This lesson focuses on **the structure of a SAST rule**; ZAP is a DAST tool and therefore does not directly use the same rule format.

After this lesson, you will be able to:

- Explain the three core parts of a rule: **identifier**, **detection condition**, and **message**.
- Distinguish extended fields such as language, severity, confidence, and metadata.
- Read and write a simple Semgrep rule in YAML format.
- Compare that structure with a CodeQL query consisting of metadata, conditions, and a result-returning clause.
- Test a rule using matching/non-matching examples; recognize false positives and detection blind spots.
- Organize rules in CI/CD based on stability, traceability, and regression testing principles.

## 1. What Questions Does a SAST Rule Answer?

A minimal rule must answer:

1. **What is this finding called?** A unique identifier helps track the same issue across multiple scans.
2. **What condition triggers it?** The SAST engine searches for syntactic patterns, program structures, or data paths matching the detection expression.
3. **What should the recipient do?** The message explains the risk indicator, the context that needs verification, and the remediation direction.

In practice, a rule also needs operational information:

| Component | Purpose | Example |
| --- | --- | --- |
| Identifier (*ID*) | Stable tracking, deduplication, baselining, and ticket linking | demo.python.subprocess-shell-true |
| Language/scope | Specifies the code type and syntax being analyzed | Python |
| Detection condition | Identifies code, API calls, or data flows meeting the criteria | Calling subprocess.run with shell=True |
| Message | States the issue and the action to review | Avoid passing untrusted input to a shell; use argv |
| Severity | Assists with initial remediation prioritization | WARNING |
| Metadata | Holds supplementary data for classification, triage, and reporting | CWE, category, confidence, reference docs |
| Rule testing | Prevents regressions when conditions change | Examples that must match and must not match |

The first three parts form the identity of a rule; the remaining fields help integrate it into development workflows and governance. The exact structure depends on the tool: **Semgrep uses rule configuration files typically written in YAML; CodeQL uses queries in the QL language accompanied by metadata**. There is no single universal rule schema understood by all SAST tools.

### Processing Model

~~~mermaid
flowchart LR
    A["Source code and configuration"] --> B["Parser / program model"]
    C["Rule ID + condition + metadata"] --> D["Matching / query engine"]
    B --> D
    D --> E{"Any matching results?"}
    E -->|Yes| F["Finding: rule ID, location, message, severity"]
    E -->|No| G["No findings under executed conditions"]
    F --> H["Dev / AppSec verifies and remediates"]
~~~

**No findings** only means the tool did not find cases satisfying the conditions within the **scope actually analyzed**. It does not prove the application is vulnerability-free. Conversely, a single finding is not enough to confirm an exploitable path; context must be verified.

## 2. Rule Identifier: Clear, Unique, and Stable

### Why Does the ID Matter?

When scanning across thousands of commits, CI/CD systems can use the ID to:

- Group findings originating from the same rule.
- Compare old and new alerts in a baseline.
- Map to tickets, dashboards, time-bound exceptions, and owners.
- Locate the exact tests or documentation explaining the rule.
- Track the impact when a rule is modified or replaced.

If you keep changing the ID just because you fixed a typo in the message, the system may treat old findings as new results, breaking continuity in metrics. If two different rules share the same ID, reports and test suites become hard to distinguish.

### Naming Conventions

A readable naming style is:

~~~text
<rule-group>.<language>.<risk-indicator>

demo.python.subprocess-shell-true
company.java.user-controlled-query
company.javascript.insecure-redirect
~~~

The strings above are examples only, not mandatory standards of Semgrep or CodeQL. Choose a convention that fits your scanner's mechanism, apply the same rules across repositories, and keep IDs **unique within your management scope**.

**Practical guidelines:**

1. Make the ID describe **the condition being detected**, avoiding overly broad labels like security-001.
2. Include a group/namespace prefix to distinguish internal rules from vendor-published rules.
3. Keep the ID stable when refining the same detection intent; maintain a changelog for updates.
4. If completely changing the meaning or merging/splitting multiple rules, plan ID and baseline migration to avoid duplicates or losing history.
5. Do not embed severity as part of the ID if severity can be tuned by context.

In Semgrep, the ID resides in the **id** field of each rule. In CodeQL, the identifier is typically declared via the **@id** metadata of the query; syntax and naming conventions differ between the two tools.

## 3. Detection Condition: Finding the Right Risky Behavior

The condition is the most critical part of scanning logic. There are three common paradigms:

### 3.1. Syntactic Pattern or Dangerous API

A rule looks for a code structure, such as a function call with sensitive configuration arguments. Syntactic structure analysis is usually more accurate than plain string search because it ignores many differences in whitespace and formatting.

Example: detecting Python **subprocess.run** calls with the **shell=True** argument. This pattern is useful because running commands through a shell can create an injection risk if the command string is influenced by untrusted input.

However, **shell=True is not synonymous with a proven vulnerability**. A hardcoded command containing no untrusted data has a different context from a command concatenated from an HTTP request query string. The triage reviewer must inspect the data path and safeguards.

### 3.2. Combining Presence/Absence Conditions and Context

Advanced rules may require:

- Pattern A **and** condition B.
- One of multiple patterns A **or** B.
- Pattern A present, **not** inside a valid exclusion case.
- Matching only within the context of a specific function, block, or structure.
- Constraints on the type or value of a metavariable.

In Semgrep, common building blocks include **pattern**, **patterns**, **pattern-either**, **pattern-not**, **pattern-inside**, **metavariable-regex**, and operators supported by the feature set and version. The **match range** relationship matters greatly: simply adding a negation condition does not guarantee excluding every unintended case.

A longer rule is not automatically more accurate. Every condition must be tested, especially when adding pattern-not or when logic depends on relationships between statements across different lines.

### 3.3. Data Flow Analysis (*Taint Analysis*)

An injection finding is typically much more trustworthy when it demonstrates:

1. **Source:** untrusted input data, such as HTTP parameters or user-supplied content.
2. **Propagation:** steps of assignment, string concatenation, transformation, or passing data through functions.
3. **Sink:** a sensitive operation such as shell execution, SQL construction, HTML output, or file path construction.
4. **Sanitizer/barrier:** a measure that removes or blocks dangerous data from reaching the sink in the appropriate context.

~~~mermaid
flowchart LR
    SOURCE["Source: untrusted data"] --> TRANSFORM["Transform / pass through functions"]
    TRANSFORM --> CHECK{"Handled safely for the context?"}
    CHECK -->|No| SINK["Sink: sensitive operation"]
    CHECK -->|Protected| SAFE["Path blocked or safe"]
    SINK --> FINDING["Finding requiring verification"]
~~~

Semgrep provides a taint analysis mode with corresponding source, sink, and sanitizer declarations; CodeQL provides data flow and path query libraries. **Interprocedural/interfile capabilities, framework handling, and analysis depth depend on the language, engine, tier/features, and version in use**. Do not assume a simple rule will trace every data path.

In particular, a sanitizer must **match the sink**: HTML escaping does not automatically protect a SQL query; simple character replacement in a string does not reliably prevent shell injection. A rule is only confirmed accurate after running against sample code and real-world scenarios.

## 4. Message: Helping Developers Take Action

A good message answers three questions: **what was found**, **why it matters**, and **how to verify or fix it**.

| Message Type | Example | Assessment |
| --- | --- | --- |
| Too vague | Security issue detected. | Does not clarify the risk or remediation |
| Overreaching conclusion | This is definitely command injection. | The shell=True pattern alone does not prove attacker-controlled input |
| Helpful and balanced | Detected subprocess.run with shell=True. Check the data source of the command; prefer passing an argument list without a shell. | Describes the indicator, conclusion limits, and remediation direction |

### How to Write an Effective Message

- **Name the exact API/pattern found:** avoid generic statements like "unsafe code."
- **State the condition that causes risk:** for example, a shell command influenced by untrusted input.
- **Suggest concrete remediation:** use argv with shell=False, parameterized SQL queries, server-side authorization checks, or context-appropriate output encoding.
- **Keep certainty proportional to evidence:** use "may cause" or "verify whether" if the rule only detects a risky API.
- **Keep it concise enough to read in a PR:** optionally attach a link to internal documentation for detailed guidance.
- **Avoid leaking sensitive data:** do not copy tokens, passwords, real payloads, or personal data snippets into messages, logs, and tickets.

Semgrep can use metavariables in the message to clarify the variable name or expression the rule matched. Even so, messages and evidence should be treated as potentially sensitive data; do not assume everything written to logs is safe to share.

## 5. Example Structure of a Semgrep Rule

A minimal Semgrep rule typically contains **id, languages, severity, message**, and **detection condition**. The following example checks Python **subprocess.run** when the **shell** argument is enabled:

~~~yaml
rules:
  - id: demo.python.subprocess-shell-true
    languages:
      - python
    severity: WARNING
    message: >-
      Detected subprocess.run with shell=True.
      Verify whether the command is influenced by untrusted data.
      Where possible, pass an argument list without using a shell.
    pattern: subprocess.run(..., shell=True, ...)
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-78: OS Command Injection"
~~~

**Field explanations:**

| Field | Role |
| --- | --- |
| **rules** | List of rules in the configuration file |
| **id** | Unique name for reporting and writing tests |
| **languages** | Applicable language(s), here Python |
| **severity** | Initial priority level of the finding; WARNING does not mean exploitability is proven |
| **message** | Guides the recipient to verify risk and fix the code |
| **pattern** | Syntactic match condition: subprocess.run call with shell=True |
| **metadata** | Supplementary classification info, such as security category, initial confidence assessment, CWE |

In YAML, the **>** marker on message denotes a multi-line folded scalar string. Line breaks in the description do not alter the rule condition. Values like confidence and cwe in metadata are informational fields to support organizational workflows; the scanner does not automatically compute confidence from those metadata fields.

### 5.1. Positive and Negative Examples

~~~python
import subprocess

def run_user_command(user_input: str):
    # This pattern matches the rule.
    subprocess.run(user_input, shell=True, check=True)

def run_literal_command():
    # This pattern also matches, but context must be verified.
    subprocess.run("echo ready", shell=True, check=True)

def run_with_argv():
    # Does not match the rule because shell=False and argv is used.
    subprocess.run(["echo", "ready"], shell=False, check=True)
~~~

Expected outcomes:

| Case | Rule Matches? | Security Conclusion |
| --- | --- | --- |
| user_input, shell=True | Yes | Must trace the source of user_input to confirm command injection risk |
| Constant command, shell=True | Yes | May be a signal for improvement, but does not prove injection |
| argv list, shell=False | No | Only states this rule did not match; does not prove all components are safe |
| subprocess.Popen with shell=True | No, for this specific rule | Blind spot because the rule only checks subprocess.run |

The rule only identifies usage of one API with one configuration. It does not automatically detect all wrapper libraries, import aliases, indirect calls, or other data paths. If the goal is to detect **user data paths to a shell sink**, the rule must be expanded around sources/sinks or designed as a suitable data flow query.

### 5.2. When to Use Multiple Conditions?

Suppose you want to detect multiple shell execution APIs instead of a single function; you can use an OR construct:

~~~yaml
rules:
  - id: demo.python.shell-execution-api
    languages: [python]
    severity: WARNING
    message: >-
      Detected system command execution API call requiring review.
      Verify input data and consider a non-shell API.
    pattern-either:
      - pattern: os.system(...)
      - pattern: subprocess.run(..., shell=True, ...)
~~~

Two patterns broaden coverage, but this rule still does not prove injection on its own. When designing a new rule, prefer explainable matching criteria and add test cases before expanding to many APIs.

For more sophisticated rules, Semgrep allows combining AND/OR/NOT conditions or taint analysis. Do not combine conditions by intuition without examining the match scope of each operator and testing on the actual tool version.

## 6. Comparing Structure with CodeQL

CodeQL does not write rules in a YAML schema like Semgrep. A **.ql** query consists of a metadata comment block, library imports, query conditions, and a **select** clause defining the reported results.

The example below only illustrates **query structure**; it finds method calls named executeQuery in Java code and does not prove SQL injection:

~~~ql
/**
 * @name Review calls named executeQuery
 * @description Finds method calls named executeQuery for manual review.
 * @kind problem
 * @problem.severity recommendation
 * @precision low
 * @id example/java/review-execute-query
 * @tags maintainability
 */
import java

from MethodAccess call
where call.getMethod().getName() = "executeQuery"
select call, "Review SQL construction here; this match alone does not prove SQL injection."
~~~

| CodeQL Component | Corresponding Meaning |
| --- | --- |
| **@id** | Stable identifier of the query |
| **@name / @description** | Name and description for UI, documentation, and reports |
| **@kind** | Query type and how the tool interprets results |
| **@problem.severity / @precision** | Severity and stated precision assessment of the query |
| **import** | Loads the CodeQL library for the language under analysis |
| **from / where** | Declares entities to inspect and the detection condition |
| **select** | Selects the reported location and accompanying message |

Selecting by method name alone has **low precision** because many executeQuery calls use constant queries or safe parameterization; it may also match non-JDBC methods sharing the same name. To build a genuine SQL injection query, you must verify API types, untrusted data sources, sink positions, and the corresponding data flow. CodeQL has the **path-problem** query kind to represent data propagation paths when properly designed; converting from problem to path-problem requires structured conditions and results, not just changing one metadata line.

### Comparing the Three Structural Parts

| Question | Semgrep | CodeQL |
| --- | --- | --- |
| Where is the ID placed? | id field in YAML | @id metadata of .ql |
| Where is the detection condition? | pattern, patterns, pattern-either, or taint mode and corresponding clauses | Program model, from/where, query libraries, and dataflow |
| Where is the message placed? | message field; can reference valid metavariables | Usually in select, plus descriptive metadata |
| Language scope | languages and engine/rule capabilities | Libraries, extractors, and database per language |
| Severity/metadata | severity and metadata by convention | @problem.severity, @precision, @tags, and other metadata |
| Results to verify | Match location and code context | select results, optionally with paths for appropriate queries |

Do not confuse a **rule identifier** with a **CWE weakness ID**. A CWE describes a class of security problem, whereas a rule ID describes how a tool detects a specific case. Multiple rules may map to the same CWE, and a rule may require richer metadata to reflect context.

## 7. Severity, Confidence, and CWE Are Not the Same Thing

These three pieces of information answer three distinct questions:

| Attribute | Question It Answers | Note |
| --- | --- | --- |
| **Severity** | If the finding is true, what is the initial triage priority? | Does not replace real risk assessment or CVSS |
| **Confidence / precision** | Is the rule likely to report a true signal or produce many false positives? | Depends on analysis type, rule, and validation data |
| **CWE** | Which weakness class does the finding belong to? | A taxonomy, not a severity or exploitability conclusion |

A high-confidence rule can still produce false positives due to framework behavior or runtime code paths. A high-severity finding that only appears in test code unreachable in production can be handled differently from one exposed on a public API.

**Do not convert scanner WARNING/ERROR outputs directly into release-blocking gates without a policy.** A policy may consider new findings, verified severity, asset scope, confidence, environment, and time-bound exceptions.

## 8. Rule Testing: Must Match, Must Not Match, and Known Limitations

A rule is also source code that needs regression testing. A good test suite should include:

1. **Positive case:** code that definitely satisfies the rule condition.
2. **Negative case:** similar code that does not satisfy the condition.
3. **Boundary case:** edge variants such as import aliases, wrappers, multiline expressions, and indirect calls.
4. **Context case:** code that triggers an alert despite mitigating controls; helps evaluate false positives.
5. **Performance case:** does the rule run within CPU/RAM/time budgets on real repositories?

### Example Semgrep Test File

Suppose you save the rule at rules/subprocess-shell.yml and create an accompanying Python test file:

~~~python
import subprocess

def example_insecure(command):
    # ruleid: demo.python.subprocess-shell-true
    subprocess.run(command, shell=True)

def example_not_matched():
    # ok: demo.python.subprocess-shell-true
    subprocess.run(["echo", "ok"], shell=False)
~~~

The **ruleid** and **ok** comments express expected outcomes in Semgrep's rule test layout. The rule name in the comment must match the real identifier. Fixture file placement and CLI flags must be verified against your installed Semgrep version.

An illustrative verification workflow:

~~~bash
# Test-run the rule on sample code in scope.
semgrep scan --config rules/subprocess-shell.yml example/

# Run rule tests if fixtures follow the conventions of your installed version.
semgrep test --config rules/
~~~

One passing test run is not enough for production. Confirm that the language parser and rule work on real codebases, then add samples from observed false positives and false negatives. For CodeQL, also test queries against sample source, test databases, and the CodeQL test suite; distinguish between a query compiling cleanly and detecting accurately.

### Simple Test Matrix

| Pattern | Expected | Meaning |
| --- | --- | --- |
| subprocess.run(input, shell=True) | Match | Detects the designed API/constraint |
| subprocess.run(argv, shell=False) | No match | Does not flag calls with shell disabled |
| subprocess.run("echo ok", shell=True) | Match, needs triage | Syntactic detection despite low risk in context |
| subprocess.Popen(input, shell=True) | No match for this specific rule | Documents a rule gap; consider an additional rule |
| Command executed via internal wrapper | Depends on call structure | Must define interprocedural analysis scope |

When modifying a rule, review **existing suppressed findings**: an exception approved under the old condition may no longer remain valid when the detection scope changes.

## 9. Reading a Finding and Handling False Positives

Suppose CI reports:

~~~text
rule_id : demo.python.subprocess-shell-true
file    : app/worker.py
line    : 42
severity: WARNING
message : Detected subprocess.run with shell=True...
~~~

This is an **illustrative example of an information format**, not an actual scanner report. The handler should check in order:

1. **Right source code?** Do the repository, commit, file, line, and rule set match the release under test?
2. **How did the pattern match?** Is shell=True genuinely present, or due to syntactic similarity/aliasing/branch logic?
3. **Where does the data come from?** Is the command variable influenced by requests, file uploads, queue messages, or untrusted data?
4. **Are there valid safeguards?** Is the call reachable? Are there input restrictions, argument separation, and OS-level permissions?
5. **What is the real impact?** Does the worker run in production, with what privileges, and can it access secrets or sensitive resources?
6. **Can the root cause be fixed?** Switch to argv with shell=False, use an appropriate library, or restrict invocation scenarios.
7. **How to retest?** Add regression tests, re-run the rule on the fixed commit, and verify behavior.

### Distinguishing Three Conclusions

| Conclusion | Example | Action |
| --- | --- | --- |
| **True positive** | User input is concatenated into a shell command and executed | Fix root cause; retest and assess blast radius |
| **False positive** | Rule labels injection, but evidence shows the code path cannot receive untrusted data or reach the sink within scope | Record evidence, bound scope, and consider refining the rule |
| **Needs information** | Variable source or execution environment is not yet determined | Gather additional evidence; do not close prematurely |

An alert about **discouraged behavior** such as shell=True with a constant command can still be a true positive for a "detect shell=True" rule, even when **there is no injection vulnerability**. Distinguish "rule matched accurately" from "confirmed exploitable risk" before marking false positive. If a rule aims to find injection but relies solely on shell=True, consider renaming the rule, adjusting its goal, or lowering its confidence.

**Suppression/ignore is not a fix.** If an exception is needed, it must have a concrete reason, owner, scoped impact, and review date. Avoid disabling an entire rule across the whole repository just to make a pipeline pass.

## 10. Introducing Rules into CI/CD Under Control

Rules should be managed like code:

~~~mermaid
flowchart LR
    SPEC["Describe risk and rule goal"] --> WRITE["Write rule + message + metadata"]
    WRITE --> TEST["Test positive / negative / boundary"]
    TEST --> PILOT["Pilot on real projects"]
    PILOT --> TRIAGE["Measure false positives and coverage"]
    TRIAGE --> REVIEW{"Quality sufficient?"}
    REVIEW -->|No| WRITE
    REVIEW -->|Yes| RELEASE["Review, version, deploy to CI"]
    RELEASE --> MONITOR["Monitor findings and regressions"]
    MONITOR --> SPEC
~~~

### Process for Releasing a New Rule

1. **Define the goal:** do you want to detect unsafe behavior, missing controls, or a data path reaching a sink? Document exact true criteria and insufficient-evidence cases.
2. **Choose language and scope:** does the rule apply to Python, Java, or JavaScript; does it need specific frameworks or analysis modes?
3. **Set ID and message:** use a namespaced ID, an actionable message explaining cause and fix, and an appropriately cautious tone.
4. **Write tests:** at least one must-match, one must-not-match, and one boundary sample; add variants as bugs appear.
5. **Pilot in non-blocking mode:** measure finding volume, analyzed code coverage, performance, noise, and true-match rate.
6. **Peer review:** Dev and AppSec verify matching criteria and remediation guidance; Platform confirms job config and runtime.
7. **Deploy with versioning:** store rules with change history, tag scan results with rule set versions, and assign owners.
8. **Set CI/CD policy:** decide which alerts only warn, which block when new and meeting criteria; manage time-bound exceptions.
9. **Monitor and improve:** when false positives, false negatives, or tool/framework upgrades occur, update rules and regression tests.

### Fields to Attach to Scan Results

| Report Field | Why It Is Needed |
| --- | --- |
| Repository, commit, and path | Reproduce the exact scanned code |
| Tool and version, rule set and version | Explain result differences across runs |
| Rule ID, severity, and message | Identify the finding type and remediation hint |
| Location/path and redacted evidence | Support verification |
| Scan status and coverage | Distinguish no findings from failed scans or skipped files |
| Owner, triage outcome, and exceptions | Track fixes and risk decisions |

Do not judge rule quality by finding count alone. An overly broad rule can generate thousands of alerts, while an overly narrow rule can remain silent despite real vulnerabilities. Quality must be assessed via test samples, coverage, precision, and remediation usefulness.

## 11. Common Rule Design Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Duplicate or arbitrarily changed IDs | Breaks baseline links, creates duplicate findings | Use namespaces and manage ID changes |
| Message only says "unsafe code" | Recipients do not know why or what to fix | State matched pattern, conditional risk, and remediation |
| Rule only searches plain keywords | Fires on comments or unrelated snippets | Use syntactic structures / appropriate program models |
| Detecting only one API when equivalent paths exist | False negatives | Document limits and add conditions/rules with tests |
| Treating any dangerous sink as proven injection | Inflated severity, many false positives | Add source/flow evidence or phrase message cautiously |
| Overly broad suppression | Hides new defects | Narrow exclusions with justification and expiration |
| Ignoring parse/timeout/coverage errors | Reports green even when code was not analyzed | Read logs and monitor scan health |
| Enabling blocking gate before piloting | Blocks CI widely, teams ignore the rule | Pilot, review, and define transparent blocking criteria |

## 12. Hands-on Exercise

You are tasked with designing a Semgrep rule to detect **os.system calls** in Python. Assume the organization wants a **review** alert, since not every os.system call receives external data.

**Requirements:**

1. Create an ID that clearly describes the behavior and does not collide with other rules.
2. Write the detection condition for os.system calls.
3. Write a message stating the need to check the command source and suggesting a safer API.
4. Choose severity and metadata indicating this is an alert requiring verification.
5. Propose positive, negative, and potentially noisy test cases.

### Reference Solution

~~~yaml
rules:
  - id: demo.python.os-system-call
    languages: [python]
    severity: WARNING
    message: >-
      Detected os.system call.
      Check the source of the command string; avoid concatenating untrusted data
      and consider subprocess.run with an argument list and shell=False.
    pattern: os.system(...)
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-78: OS Command Injection"
~~~

| Input | Expected Match | Reason |
| --- | --- | --- |
| os.system(user_input) | Yes | Matches API name and call shape |
| os.system("echo ready") | Yes | Rule detects the call itself, without evaluating data source |
| subprocess.run(["echo", "ready"], shell=False) | No | Not os.system |
| Alias or wrapper hiding the os.system call | Possibly not | Limitation to evaluate against real code |

Try running on a sample Python directory, verify the rule does not match comments, and avoid labeling a single call an "exploited vulnerability." If the policy goal is **command injection with untrusted data flow**, design an advanced rule specifying source, sink, and sanitizer and test across multiple data flows.

## 13. Checklist for Reviewing a Rule Before Enabling in CI

- [ ] Unique ID, clear behavior, and assigned owner.
- [ ] Language, framework, and file scope compatible with the active scanner version.
- [ ] Detection condition matches the intended goal, without mistaking syntax indicators for exploit proof.
- [ ] Message states the indicator, risk, and verification/remediation action without overclaiming.
- [ ] Severity and metadata accurately describe the rule's nature; CWE is not used in place of risk level.
- [ ] Positive, negative, boundary, and known noisy examples exist in tests.
- [ ] Scanner runs on the right source code without unexpected parse errors, timeouts, or exclusions.
- [ ] Rule has been piloted, representative findings triaged, and CI impact measured.
- [ ] Rule set is versioned; update/suppression process includes justification and expiration.
- [ ] Results record commit, rule ID, location, message, status, and coverage.

## Key Takeaways

A useful SAST rule must have a **stable identifier**, a **verifiable detection condition**, and an **actionable message**. Semgrep expresses conditions with YAML and syntactic/taint patterns; CodeQL uses QL queries, metadata, and select clauses. Do not equate a rule match with a confirmed vulnerability. Test rules on positive, negative, and boundary code, track false positives/false negatives, and manage changes in CI/CD just like production code.
