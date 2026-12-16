# Reading Locations, Data Paths, and Finding Evidence

A finding from Continuous Inspection typically points to a location in the source code, but the flagged location is not necessarily where the root cause begins. For security flaws, the reported line may be where data reaches a sensitive operation; unsafe data could originate elsewhere from a request, file, message queue, or external system. For bugs, the reported location may be where a null value is used, while the cause lies in an earlier initialization branch or data contract.

To handle a finding properly, you must read the **finding location**, the **data path or control flow**, and the **evidence provided by the rule**. Doing so helps identify the conditions that trigger the issue, assess whether the finding can happen in practice, choose a fix that addresses the root cause, and verify the result afterward.

## 1. What Information Does a Finding Typically Contain?

Depending on the analysis tool, a finding may include:

| Component | Content | How it is used |
|---|---|---|
| Finding ID | Identifier of the finding | Tracks status across analysis runs |
| Rule ID / Rule name | The rule that detected the code pattern | Understands the condition the tool is checking |
| Message | Short description of the issue | Grasps the initial signal |
| Primary location | Primary flagged file and line | Starting point for reading the relevant code |
| Secondary locations | Additional locations in the same finding | Traces where data originates, is transformed, or is used |
| Dataflow trace | Sequence of steps data passes through, if supported by the tool | Finds source, sink, and intermediate steps |
| Severity / Confidence | Consequence level and certainty of the finding | Prioritizes investigation and remediation |
| Status | States such as open, confirmed, false positive, or resolved | Tracks triage decisions |
| Analysis context | Commit, branch, PR, timestamp, and rule version | Identifies the exact code that was analyzed |

Field names and structures vary by product. Some tools show only a single location and message; others provide multiple locations, traces, snippets, or links to the rule description.

Do not read only the message and immediately make a change. First verify which commit and rule the finding belongs to, then open the code at the indicated location and review the accompanying evidence.

## 2. Reading Primary and Related Locations

### Primary Location Is Not Necessarily Root Cause

The primary location is usually where the tool wants the reviewer to look first. For some rules, it is the line containing the violating pattern. For dataflow analysis, it may be the sink — where data enters a sensitive operation. For null dereference errors, it may be the line accessing a property on a potentially null value.

Example:

```java
String customerId = request.getParameter("customerId");
String sql = "SELECT * FROM orders WHERE customer_id = '" + customerId + "'";
statement.executeQuery(sql);
```

The tool may flag the `executeQuery` call because that is where the query executes. However, the cause begins at `request.getParameter`, after which the value is concatenated into the SQL string without being passed through an appropriate parameterization mechanism.

If you only modify the flagged line without understanding the data source and how data reaches the sink, the fix may fail to resolve the problem.

### Secondary Locations Help Reconstruct Context

Additional locations can indicate:

- Where data is obtained from an external source.
- Where a variable is assigned or passed as an argument.
- Where data is concatenated, transformed, or stored in a property.
- Where data reaches a sensitive operation.
- Where a condition or decision branch can lead to an error.

When opening each location, read the surrounding code, function signatures, data types, and related calls. A single isolated line is rarely enough to understand a function's contract or execution conditions.

### Checking the Exact Code Version

Before investigating, confirm:

- Repository and branch.
- Analyzed commit SHA.
- Associated pull request or pipeline run.
- File and line numbers at that commit.
- Relevant scanner version, rule profile, and configuration.

Line numbers can shift after new commits. If you open an old finding against a newer code version, the flagged line may point to different code. Always use the commit tied to the analysis result or relocate the corresponding code in the current commit.

## 3. Understanding Data Paths: Source, Propagator, and Sink

In dataflow analysis, the tool tracks how a value is created, passed through the program, and used.

Three common concepts:

- **Source:** where data enters the program from a source that requires scrutiny, such as an HTTP request, command-line argument, file, database, message queue, or environment variable.
- **Propagator:** an operation that passes or transforms data, such as variable assignment, string concatenation, parameter passing, function return, or storing into an object.
- **Sink:** where data is used in a sensitive operation, such as executing a SQL query, constructing an OS command, generating HTML, opening a file, or writing logs.

A simple path has the form:

`Source → Propagator(s) → Sink`

Example with a SQL query:

```mermaid
flowchart LR
    A["HTTP request: customerId"] --> B["request.getParameter()"]
    B --> C["String concatenation to build SQL"]
    C --> D["executeQuery(sql)"]
    D --> E["Database"]
```

The source indicates data may be externally controlled. The sink is the operation that must be protected. The steps in between show how the data was transformed.

Not every source-to-sink trace is a vulnerability. You must examine whether the data can actually reach the sink along a feasible path and whether it is handled by an appropriate mechanism before use.

## 4. Reading a Dataflow Trace Step by Step

When the tool provides a trace, read it from source to sink or trace backward from sink to source. Each step typically indicates the file, line, variable, function call, or data-transfer operation.

A systematic approach:

1. **Find the source:** determine where the data originates and who can control it.
2. **Track variables:** see how data is assigned, copied, passed into parameters, or stored in fields.
3. **Read transformations:** determine whether data is concatenated, decoded, normalized, type-cast, or combined with other data.
4. **Look for validation or sanitizers:** check if any validation or safe transformation occurs along the path.
5. **Identify the sink:** understand the final operation using the data and its context.
6. **Check execution paths:** determine the conditions, branches, or access permissions required for the trace to occur.
7. **Cross-check evidence:** read why the rule considers that sequence of operations risky.

For example, a trace might show a request parameter passing through three functions before reaching a query. If an intermediate function calls a parameterized query builder, that can be important evidence. Still, verify the exact overload and how parameters are passed; a safe-sounding function name is not enough to conclude safety.

### A Trace Is Tool Evidence, Not the Whole Program

Static analysis may fail to track every framework, reflection call, dynamic dispatch, dependency, or inter-process data flow. Some traces are truncated or omit steps the tool does not model. If a trace does not show a sanitizer, that does not prove controls are absent elsewhere; conversely, if the tool marks a function as a sanitizer, you still need to confirm its actual usage satisfies the sink's requirements.

## 5. Distinguishing Data Flow from Control Flow

Dataflow answers the question **where a value comes from and goes to**. Control flow answers **which conditions cause a code segment to execute**.

A finding may require both kinds of evidence:

- Dataflow determines that an unsafe value can reach a sensitive operation.
- Control flow determines which branch must occur for that operation to execute.
- Call graph or call chain shows which functions call which.
- State analysis helps show whether a value can be null, uninitialized, or in an invalid state at a specific point.

Example with a null dereference:

```java
Order order = orderRepository.findById(orderId);

if (includeDetails) {
    return order.getDetails();
}
return OrderSummary.empty();
```

If `findById` can return null, the finding at `order.getDetails()` depends on at least two things:

1. The repository does not find the order and returns null.
2. `includeDetails` is true, causing the access branch to execute.

The flagged location is the dereference site, but the evidence requires examining both the repository's return contract and the branch control condition. If a caller-layer invariant guarantees the order always exists, verify whether that invariant genuinely holds across every path.

## 6. Validation, Sanitization, and Encoding Are Not the Same

When reviewing data paths, distinguish among handling mechanisms:

- **Validation:** checking whether data meets allowed rules. For example, an order ID may contain only characters from a specified set.
- **Sanitization:** transforming or removing unsafe elements according to a specific rule.
- **Encoding / Escaping:** representing data safely in a specific context, such as HTML text, an HTML attribute, or a JavaScript string.
- **Parameterized API:** passing data as separate parameters instead of embedding it into command syntax, such as a prepared statement for SQL.

One mechanism is not automatically safe for every sink. HTML escaping does not protect SQL queries; URL encoding does not replace file-path validation; filtering certain characters does not necessarily prevent injection.

Identify the sink's context first, then choose the matching defense. Also check processing order: is data transformed again after being validated or encoded?

## 7. Example: Verifying a SQL Injection Finding

### Risky Code

```java
String customerId = request.getParameter("customerId");
String sql = "SELECT * FROM orders WHERE customer_id = '" + customerId + "'";
ResultSet result = statement.executeQuery(sql);
```

How to investigate:

- **Source:** the `customerId` parameter from an HTTP request.
- **Propagator:** the value is concatenated into the SQL string.
- **Sink:** the query is executed.
- **Evidence:** request data can directly influence query structure.
- **Conditions:** the endpoint is reachable and the request parameter enters this function.

Without parameterization or equivalent controls elsewhere, this is strong evidence of SQL injection risk.

### Remediation with a Parameterized Query

```java
String customerId = request.getParameter("customerId");
String sql = "SELECT * FROM orders WHERE customer_id = ?";

PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, customerId);

ResultSet result = statement.executeQuery();
```

The value is passed as a separate data parameter rather than embedded directly into SQL syntax. After fixing, verify:

- The correct prepared statement API is used.
- The input value is bound to the right placeholder.
- No other query path concatenates the same data.
- Tests cover normal inputs and inputs containing special characters.
- Re-running analysis on the new commit no longer reports the finding, or a clear explanation is provided if the tool still flags it.

Do not merely rename a variable or add an arbitrary character filter and close the finding. Address the boundary between data and query syntax properly.

## 8. Example: Verifying a Possible Null Dereference Finding

A finding may flag a line invoking a method on a potentially null variable:

```java
Customer customer = customerRepository.find(customerId);
String email = customer.getEmail();
sendReceipt(email);
```

When investigating, determine:

- Does `find` return null, `Optional`, or throw an exception when not found?
- Is there a precondition guaranteeing the customer exists before the call?
- Can any caller pass an invalid `customerId`?
- Which branch might skip the check?
- What is the expected behavior when the customer is not found?

Depending on the contract, a fix may handle the missing case:

```java
Customer customer = customerRepository.find(customerId);

if (customer == null) {
    return ReceiptResult.customerNotFound();
}

sendReceipt(customer.getEmail());
return ReceiptResult.sent();
```

If the repository uses `Optional`, that API can express the contract more explicitly. What matters is identifying the expected business behavior and guarding every path that can reach the dereference, not merely silencing the scanner.

## 9. Evaluating Evidence to Classify a Finding

After reading the locations and trace, classify the result:

| Conclusion | Required evidence | Action |
|---|---|---|
| True positive | Feasible path, the rule's violating condition actually exists, and can cause harm | Fix the root cause, add tests, and re-analyze |
| False positive | Evidence that the rule's condition does not occur or is properly protected across all relevant paths | Document rationale, control location, and evidence; handle per triage workflow |
| Needs review / Security hotspot | Sensitive code exists, but evidence is insufficient to conclude a vulnerability | Have an appropriate reviewer verify context and usage |
| Accepted risk | Real risk, conditionally accepted by an authorized approver | Record scope, rationale, mitigations, owner, and review date |
| Unresolved | Insufficient data to verify or root cause not yet found | Gather additional traces, tests, logs, or contract details |

Do not use false positive to describe a real issue that is hard to fix. If the issue exists but the team decides to postpone it, record it as deferred or accepted risk per policy rather than claiming the finding is wrong.

### Confidence and Severity Support Decisions

- Severity describes the potential consequence if the issue occurs.
- Confidence describes how certain the evidence is for the finding.
- Likelihood describes how probable it is for the issue to be triggered or exploited in a specific environment.

A high-severity finding with low confidence still requires prompt verification. Do not ignore it simply because the trace is incomplete. Conversely, high confidence does not by itself prove production exploitability; exposure, execution conditions, and existing mitigations must still be evaluated.

## 10. From Finding to Verifiable Fix

A workflow for handling a finding may include:

1. **Confirm context:** repository, commit, branch, PR, rule, and tool version.
2. **Open primary location:** read the flagged line and surrounding lines.
3. **Open secondary locations:** trace source, propagators, sink, or related points.
4. **Read the rule:** understand the exact condition checked and the evidence required.
5. **Reconstruct the path:** examine dataflow, control flow, and call chain; determine feasibility conditions.
6. **Evaluate protections:** verify whether validation, sanitizer, encoding, or safe APIs genuinely apply to the sink.
7. **Classify:** true positive, false positive, hotspot, accepted risk, or unresolved.
8. **Fix the root cause:** change the point controlling the data or logic rather than masking symptoms.
9. **Add tests:** reproduce the error condition and test normal, boundary, and invalid cases.
10. **Re-run inspection:** confirm the result on the new commit and keep a link to the original finding.

### Minimum Evidence to Retain

- Finding ID and Rule ID.
- Commit SHA and pipeline run.
- Primary/secondary locations.
- Trace or description of dataflow/control flow.
- Source, sink, and intermediate handling steps when applicable.
- Relevant execution conditions or input data.
- Triage conclusion and rationale.
- Changes made and verification tests.
- Accountable person and final status.

Retaining evidence enables other reviewers to understand the decision without repeating the entire investigation.

## 11. When the Tool Does Not Provide a Full Trace

Not every finding includes a dataflow trace. Some rules rely on syntactic patterns or local structure. In those cases, the investigator must reconstruct context from code and tests:

- Find where the variable is initialized or assigned.
- Find callers and argument-passing sites.
- Use reference search to see where the variable or function is used.
- Check interfaces, return types, and dependency contracts.
- Read conditions before entering branches and guard clauses.
- Create a reproduction test if possible.
- Inspect logs or telemetry when needed to understand actual behavior while handling sensitive data safely.

Do not assume the absence of a trace means no path exists. It may simply fall outside the rule's or tool's analytical capability.

## 12. Common Mistakes When Reading Findings

| Mistake | Why it is wrong | Better practice |
|---|---|---|
| Reading only the flagged line | Misses the source or conditions causing the issue elsewhere | Open secondary locations and trace call/data flow |
| Assuming the source is always user input | Data can come from files, queues, databases, or configuration | Identify the real source and who controls it |
| Treating every source-to-sink path as a vulnerability | Context-appropriate parameterization or controls may exist | Verify sanitizers/validation and the API at the sink |
| Blindly trusting a safe-sounding function name | The name does not prove a safe implementation or call pattern | Read the implementation, overloads, and actual arguments |
| Ignoring control flow | The data path may be infeasible under current conditions | Check branches, guards, permissions, and state |
| Fixing the sink location without fixing the root cause | Other unsafe paths may still remain | Fix the data boundary or source contract |
| Closing a finding before re-running | No evidence the fix resolves the issue | Run tests and inspection on the new commit |
| Reading a finding against a different commit | Lines and traces may no longer match | Confirm the SHA and analysis version |

## 13. Checklist for Reading Locations, Data Paths, and Evidence

- [ ] Finding is linked to the exact repository, commit SHA, branch, and PR.
- [ ] Rule ID, message, severity, and confidence have been read.
- [ ] Primary location has been opened with sufficient surrounding context read.
- [ ] Secondary locations or traces have been reviewed if provided by the tool.
- [ ] Source, propagator, and sink have been identified for dataflow findings.
- [ ] Control flow, call chain, and execution conditions have been checked.
- [ ] Validation, sanitizer, encoding, or safe APIs are verified in the exact context.
- [ ] True positive, false positive, hotspot, and accepted risk have been properly distinguished.
- [ ] Fix addresses the root cause and includes reproduction or verification tests.
- [ ] Inspection has been re-run on the new commit.
- [ ] Finding has a traceable decision, owner, and supporting evidence.

## Conclusion

The location flagged by the tool is a starting point for investigation, not necessarily the root cause. Reading secondary locations, dataflow traces, control flow, and rule descriptions clarifies where data originates, what steps it passes through, and how it is used at the sink. When no trace is provided, the path can be reconstructed by examining callers, function contracts, conditions, and tests.

A reliable triage decision relies on evidence of a feasible path, protective controls, and real-world impact. Fixing the root cause, adding tests, and re-running Continuous Inspection on the new commit enable the team to verify that the finding is resolved while preserving a clear decision history within the code quality feedback loop.
