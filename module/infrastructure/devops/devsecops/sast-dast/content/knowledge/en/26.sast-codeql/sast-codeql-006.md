# Getting Started with Structural and Dataflow Queries

## Lesson Objectives

A Java application may contain a call to **Runtime.exec(...)**, a concatenated SQL string, or an HTML rendering point using external data. With SAST, learners often begin with the question: **does the source code use a sensitive construct?** As skills grow, the more important question becomes: **where does untrusted data come from, which functions does it pass through, and is it properly controlled before reaching a sensitive point?**

**CodeQL** supports both approaches. **Structural (AST) queries** find entities and relationships in a program: methods, calls, expressions, types, or assignments. **Dataflow queries** examine whether values can propagate from a **source** to a **sink**; depending on the model, they can analyze within one function or across multiple methods, files, and libraries. **Taint tracking** extends this idea to data influenced by untrusted input even when its value transforms.

This lesson belongs to the **SAST with CodeQL** chapter of the **DEVSECOPS_SAST_DAST** module. Per module objectives, we distinguish SAST from DAST, choose appropriate techniques, practice reading, verifying, and triaging false alerts, and bring checks into CI/CD with **Semgrep, CodeQL, and OWASP ZAP**. This content focuses on **how to read, write, test-run, and explain introductory CodeQL queries**, not on certifying that a rule catches every vulnerability type in a product.

After this lesson, you will be able to:

- Explain the roles of a **CodeQL database**, language extractors, program-modeling libraries, and QL queries.
- Write/present a **structural query** to find Java method calls via the AST and understand its limitations.
- Distinguish **local dataflow, global dataflow, taint tracking**, and **path queries**.
- Design source, sink, and barrier/sanitizer models while avoiding conclusions that go beyond static evidence.
- Understand dataflow paths from an HTTP request to a command execution API; recognize safe cases and false positives.
- Read query metadata, finding locations, path traces, and SARIF files without mistaking them for runtime logs.
- Prepare a database, run queries, use test fixtures, compare results across engine/query pack changes, and integrate into CI/CD.
- Build a test matrix, triage coverage, and decide when to complement with Semgrep or DAST.

## 1. CodeQL Views a Program as a Queryable Set of Entities

In CodeQL, authors ask questions about program code through the **QL language** and libraries that model syntax/semantics for each language. A helpful way to visualize this:

~~~mermaid
flowchart LR
    A["Source code + build context"] --> B["CodeQL extractor"]
    B --> C["CodeQL database"]
    D["QL query + language libraries"] --> E["Query engine"]
    C --> E
    E --> F["Result locations / dataflow paths"]
    F --> G["SARIF / review / quality gate"]
~~~

Here, **database** does not mean a business database (PostgreSQL, MySQL), but rather a **program representation created by CodeQL for analysis**. The extractor may require build commands, dependencies, language details, and proper configuration; how a database is created depends on the language and CLI/workflow mode.

For example, in Java, CodeQL can model:

- **Class, interface, method, constructor, field**.
- **Expressions**, such as method calls, literals, variables, and string concatenation.
- **Type relations**, such as which type declares the method targeted by a call.
- **Control-flow/dataflow nodes** and dataflow relations when using the appropriate libraries.

A QL query uses these relations to produce a **result set**. It does not need to run the application or send an HTTP request.

### What CodeQL Can and Cannot Observe

| Can Analyze via Static Model | Cannot Infer from Code Alone |
| --- | --- |
| API calls, sources/sinks, and many dataflow paths | That a real request reached the production server |
| Class/method/expression structure | That a specific role is granted at runtime |
| Certain supported control flows, libraries, and frameworks | Whether a gateway/WAF/egress rule blocks behavior in deployment |
| Code locations needing review and how data might reach a sink | That an exploit definitely succeeds or real customer data leaked |

Therefore, CodeQL is **SAST**, while **ZAP** is **DAST** observing a running application; the two forms of evidence complement each other.

## 2. Two Security Questions Lead to Two Query Types

Consider a Java snippet:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;

class DiagnosticsController {
    void run(HttpServletRequest request) throws IOException {
        String cmd = request.getParameter("cmd");
        Runtime.getRuntime().exec(cmd);
    }
}
~~~

This is **intentionally insecure code for learning SAST**. Do not put it into real systems or deploy an endpoint that executes shell commands. No attack payloads are needed to analyze the security condition.

Two questions:

1. **Structural:** How many calls exist to a method named **exec**, or specifically to **java.lang.Runtime.exec**?
2. **Dataflow:** Is there a data path from **request.getParameter(...)** to the **first argument of Runtime.exec(...)**?

A safer design, if business logic only permits fixed tasks, is to **not let the client choose commands**:

~~~java
class ApprovedTaskRunner {
    void executeApprovedTask(String taskId) {
        if (!"refresh-cache".equals(taskId)) {
            throw new IllegalArgumentException("Unsupported task");
        }
        // Execute internal logic for a defined task,
        // without turning taskId into a shell command string.
        refreshCacheSafely();
    }

    void refreshCacheSafely() {
        // Server-controlled implementation.
    }
}
~~~

Do not fix this merely by **filtering a few special characters** in `cmd` while still letting users pick the command. The goal is to shift from **arbitrary commands** to **approved named business operations**.

### Query Decision Table

| Question | Query Type | Needs Source Model? | Must Follow Dataflow? |
| --- | --- | --- | --- |
| Find a prohibited API call in source | Structural/AST | No | No |
| Find methods with sensitive annotations | Structural/AST | No | No |
| Check if a value flows from an expression to a sink in the same function | Local dataflow | Yes | Yes, within local scope |
| Find HTTP request values passing through helpers to SQL/command sinks | Global dataflow/taint | Yes | Yes, per interprocedural model |
| Display source → step → sink in the finding | Path query | Yes | Yes, and generates paths |

## 3. Skeleton of a QL Query

A CodeQL query can use this structure:

~~~ql
/**
 * @name Review calls named exec
 * @description Find method calls with name exec for manual review.
 * @kind problem
 * @problem.severity warning
 * @id java/example/review-exec-name
 */

import java

from MethodAccess call
where call.getMethod().hasName("exec")
select call, "Review this exec() invocation and its context."
~~~

This is an **introductory QL example for Java**; library APIs, query metadata, compilation, and outputs must be checked against the **actual CodeQL CLI/query pack version**. It looks only at the **method name**; unrelated classes might still define a method named `exec`.

Explanation of each part:

| Component | Role |
| --- | --- |
| **Metadata comment** | Name, description, query kind, severity, and rule ID for code scanning |
| **import java** | Imports the QL library for Java, providing classes/relations |
| **from MethodAccess call** | Declares a result variable of type method call |
| **where ...** | Filter condition — here, method name is `exec` |
| **select call, "..."** | Selects the location/message shown in results |

**QL is not SQL querying business data.** Despite the familiar **from/where/select**, it is a query language over a **program model** with its own types, predicates, classes, and data libraries.

### 3.1. What Is the Result Set?

If the repository contains:

~~~java
class Example {
    void a() { new JobExecutor().exec(); }
    void b() throws Exception { Runtime.getRuntime().exec("echo demo"); }
}
~~~

a query **filtering only on the name exec** may report both calls if extracted and resolved accurately. It **does not prove both are OS command executions**.

### 3.2. When Does a Query Produce No Findings?

- The code does not contain the exact construct the query looks for.
- The file is not in the extracted database.
- The method has a different name or goes through a wrapper/alias.
- The query did not run due to compile/database/timeout errors.
- API/class models or framework versions differ from expectations.

**An empty list is only a meaningful result when database/query/coverage verification is complete.**

## 4. Structural Queries: From Method Name to the Exact API

The query in Section 3 has **name-based false positives**. Let's add a condition on the **method's declaring type**:

~~~ql
/**
 * @name Review Runtime exec calls
 * @description Find direct calls to java.lang.Runtime.exec.
 * @kind problem
 * @problem.severity warning
 * @precision medium
 * @id java/example/runtime-exec
 */

import java

from MethodAccess call, Method method
where
  method = call.getMethod() and
  method.hasName("exec") and
  method.getDeclaringType().hasQualifiedName("java.lang", "Runtime")
select call, "Review OS command execution and its inputs."
~~~

This query **illustrates combining AST/type conditions**; QL library methods/fields may differ in the CodeQL version you use, so compile and test it before putting it into a production rule pack.

### Why Does Adding the Type Matter?

~~~java
class JobExecutor {
    void exec() {
        // A normal business method.
    }
}

class TaskRunner {
    void a() { new JobExecutor().exec(); }

    void b() throws Exception {
        Runtime.getRuntime().exec("echo demo");
    }
}
~~~

Expectations under the contract **“find direct Runtime.exec calls”**:

- **b()** is positive.
- **a()** is negative because **JobExecutor.exec** is not **Runtime.exec**.

However, if `JobExecutor.exec` **internally** calls `Runtime.exec`, code review goals may require analyzing the **body of the wrapper** or interprocedural dataflow. A structural rule targeting a direct API **does not inherently reveal indirect callers**.

### 4.1. When You Need to Check the Method Signature

An API may overload multiple variants; sometimes you need to know:

- Method name.
- Class/qualified name declaring the method.
- Number and types of parameters.
- What type the receiver can resolve to.
- Whether the method has inherited overrides, wrappers, or dynamic dispatch.

Do not check merely via **substrings in source text**. Methods with the same name in different classes have different semantics; overloads or imports can resolve to different calls.

### 4.2. When You Want to Reduce False Positives

| Answer Type | Simple Query | Refined Query |
| --- | --- | --- |
| Is there a method named `exec`? | Match by name | May report unintended APIs |
| Is there a direct `Runtime.exec`? | Filter declaring type | Narrowed to sensitive API |
| Does user input reach the command argument? | Cannot answer | Needs dataflow/taint and sources/sinks |
| Does an OS command actually execute when a request arrives? | Cannot answer | Needs appropriate runtime/integration evidence |

**Do not over-refine to the point of missing target cases.** If the contract is “all command execution APIs,” targeting only `Runtime.exec` misses `ProcessBuilder` and other wrappers/platforms. Write appropriate rules/queries or models and test them.

## 5. QL Concepts to Know Before Reading Longer Queries

| Concept | Meaning | Example from Lesson |
| --- | --- | --- |
| **Type/class** | Kind of modeled program entity | `MethodAccess`, `Method`, `Expr` |
| **Variable** | Variable ranging over elements of a type | `call`, `method` |
| **Predicate** | Condition or relation returning results/boolean | `getMethod()`, `hasName(...)` |
| **Conjunction** | Multiple conditions that must all hold | `and` |
| **Disjunction** | One of the conditions may hold | `or` |
| **Exists** | Constraint requiring at least one matching element | `exists(MethodAccess c \| ...)` |
| **Select** | Data/location output by the query | `select call, "..."` |
| **Query metadata** | Identifying information for the rule | `@id`, `@kind`, `@name` |
| **Module** | Component/configuration declaration used in dataflow libraries | `DataFlow::ConfigSig` |

### QL Example with exists

~~~ql
import java

from Method m
where
  m.hasName("run") and
  exists(MethodAccess call |
    call.getMethod() = m
  )
select m, "This run() method is called somewhere in the database."
~~~

Idea: find methods named `run` **that have a statically resolvable call**. This is **not** a complete security query and does not prove the method is reachable from a request. **CodeQL QL select** returns a location and message; security finding quality depends on conditions and metadata.

### Language Note

The **MethodAccess/Method/Expr** classes in these examples use the **Java QL** library. Queries for JavaScript/TypeScript, Python, C#, Go, or other languages have their own classes/libraries and semantics. Do not copy Java imports/classes verbatim into Python QL and expect them to work.

## 6. Limitations of Structural Queries

A structural query can be very helpful to:

- Find prohibited or deprecated APIs.
- Identify unmigrated calls during library upgrades.
- Find sensitive annotations or configuration types.
- Detect patterns lacking an obvious guard in a code snippet.
- Filter candidates for fast AppSec/developer review.

But it struggles to answer:

1. Does the argument come from a **request** or a **server-chosen constant**?
2. How many intermediate functions does the input pass through?
3. Does the SQL query use **parameter binding** or dynamic string concatenation?
4. Is sanitization/validation applied at the right place and for the right sink type?
5. Is the path actually reachable in the deployed version?

That is why CodeQL also provides **dataflow/taint libraries**. Switching to dataflow does not make every answer automatically right: it requires **source/sink models**, analysis scope, and testing.

## 7. Dataflow: Where Does Data Travel From and To?

Look at this example:

~~~java
String requestValue = request.getParameter("cmd");
String copy = requestValue;
String modified = copy.trim();
Runtime.getRuntime().exec(modified);
~~~

Possible data path:

~~~mermaid
flowchart LR
    A["request.getParameter(...)"] --> B["requestValue"]
    B --> C["copy"]
    C --> D["trim()"]
    D --> E["Runtime.exec(argument)"]
~~~

Here we must distinguish:

- **Source:** point receiving data that may be externally influenced.
- **Propagation:** assignments, returns, arguments/parameters, and certain transformations.
- **Sink:** location where untrusted data can cause dangerous impact.
- **Barrier/sanitizer:** control proving the dataflow is **no longer dangerous for a specific sink**.

However, two relations must be separated:

### 7.1. Value-Preserving Dataflow

Under a **value-flow** model, a variable assigned directly from another variable can carry the **same value**. An operation modifying the string (such as **trim()**) may cause the **value to no longer be identical**, even though it remains influenced by user input.

### 7.2. Taint Tracking

**Taint** models the **influence of untrusted input**. When user input goes through transformations like string concatenation, substring, or formatting, the result may still be considered **tainted**, even if it is not the exact original value. Not every transformation is automatically supported by the engine/model.

| Code | Value Flow | Taint Meaning |
| --- | --- | --- |
| `b = a` | Can carry the same value | Influence of `a` passes to `b` |
| `b = a.trim()` | String may change | `b` may still be influenced by `a` |
| `b = "prefix-" + a` | Different value | `b` depends on `a` |
| `b = constant` | Independent of `a` | Typically no flow from `a` |
| `b = strongValidatedMapping(a)` | Depends on implementation | Only a barrier if the policy truly holds |

**Note:** Taint analysis can **overapproximate**: the model saying “data may flow” does not necessarily prove an active runtime path. And if library models are missing, it can cause **false negatives**.

## 8. Local Dataflow: Starting Within One Function

**Local dataflow** finds dataflow relations inside a modeled local scope, typically suited when source and sink are in the same callable and do not need to cross arbitrary method calls. It is easier to start with and usually less expensive than global analysis.

Suppose:

~~~java
class DemoController {
    void a(jakarta.servlet.http.HttpServletRequest req) throws Exception {
        String input = req.getParameter("cmd");
        String alias = input;
        Runtime.getRuntime().exec(alias);
    }

    void b() throws Exception {
        Runtime.getRuntime().exec("echo fixed");
    }
}
~~~

A **beginner-oriented** local query:

~~~ql
/**
 * @name Local request value to exec
 * @description Explore local dataflow from getParameter to exec.
 * @kind problem
 * @problem.severity warning
 * @id java/example/local-request-to-exec
 */

import java
import semmle.code.java.dataflow.DataFlow

from MethodAccess getParam, MethodAccess execCall,
     DataFlow::Node source, DataFlow::Node sink
where
  getParam.getMethod().hasName("getParameter") and
  execCall.getMethod().hasName("exec") and
  source.asExpr() = getParam and
  sink.asExpr() = execCall.getArgument(0) and
  DataFlow::localFlow(source, sink)
select execCall, "A value from getParameter() may reach exec() locally."
~~~

Key points to understand:

- **source.asExpr()** links the dataflow node to the **getParameter()** call expression.
- **sink.asExpr()** links the sink node to the **first argument** expression of the `exec` call.
- **DataFlow::localFlow(source, sink)** asks whether a local dataflow relation exists per the model.
- Filtering **only by method name** is too broad for a production rule: many other APIs share the names `getParameter`/`exec`. Declaring types/method receivers and library models must be tightened.
- Because this is **value-preserving local flow**, do not assume it covers string transformations or paths across other methods.

**This is a learning query:** when using it on a specific CodeQL version, it must be compiled and tested; Java modeling APIs and query libraries can change across versions. Do not label this simple local query as “detects all command injection.”

### Example Distinguishing Structural from Local Flow

| Code Snippet | Structural `Runtime.exec` | Local `request-to-exec` |
| --- | --- | --- |
| `exec("echo fixed")` | May alert per prohibited-API contract | Does not alert without a source |
| `input=req.getParameter(...); exec(input)` same function | Alerts | May alert per model |
| `input=req.getParameter(...); exec(input.trim())` | Alerts | Value-preserving flow may miss it; needs taint |
| Input read in Controller then passes through another Service | Alerts at sink | May lack interprocedural tracking |
| `input=req.getParameter(...); log(input)` | No `Runtime.exec` | No `exec` sink |

**A query “not alerting” is only a result within its model and scope.** If the source is in another function or passes through transformations, further evaluation is needed.

## 9. Global Dataflow: Tracking Data Across Callables

Global dataflow extends the ability to trace data paths **across methods and supported library models**. Three-class example:

~~~java
class HttpController {
    private final CommandService service;

    HttpController(CommandService service) {
        this.service = service;
    }

    void submit(jakarta.servlet.http.HttpServletRequest request) throws Exception {
        String name = request.getParameter("cmd");
        service.handle(name);
    }
}

class CommandService {
    private final Runner runner;

    CommandService(Runner runner) {
        this.runner = runner;
    }

    void handle(String input) throws Exception {
        runner.run(input.trim());
    }
}

class Runner {
    void run(String command) throws Exception {
        Runtime.getRuntime().exec(command);
    }
}
~~~

This is **insecure code for learning**, never for real applications. If the dataflow model understands calls between methods and `trim`, the path can be described as:

~~~mermaid
flowchart LR
    A["HTTP getParameter"] --> B["HttpController.submit"]
    B --> C["CommandService.handle"]
    C --> D["trim()"]
    D --> E["Runner.run"]
    E --> F["Runtime.exec(command)"]
~~~

Global analysis **does not mean infinite or all-encompassing**. Accuracy depends on:

- Whether the database extracted all relevant modules/files.
- How well call graphs and dynamic dispatch are modeled.
- Whether framework/library models are present and accurate.
- Whether the query chooses **value-preserving dataflow** or **taint tracking**.
- Whether barriers are placed correctly; whether reflection/native/external code exists.
- Timeouts/resources and query performance.

### Local/Global and Taint Are Two Orthogonal Dimensions

A common misinterpretation is equating **global** with **taint**. In reality there are two questions:

1. **Scope:** local or global (crossing multiple callables or not)?
2. **Flow relation:** value-preserving or tainted/influenced data?

| | Value-preserving | Taint tracking |
| --- | --- | --- |
| **Local** | Fits direct assignments/values in a function | Can follow certain transformations in a function |
| **Global** | Tracks values across functions per model | Tracks input influence across functions and transformations |

Not every capability has identical support across all languages, versions, or editions. Choose based on **vulnerability class** and rule testing.

## 10. Modern Taint Tracking: Configuring Sources and Sinks

For the question “can request input influence an argument to Runtime.exec?”, **TaintTracking** usually makes more sense than local value-preserving flow. Modern CodeQL libraries for many languages use **ConfigSig**-style configurations paired with analysis modules.

### 10.1. An Illustrative, Fairly Complete Path Query

~~~ql
/**
 * @name HTTP input may reach Runtime exec
 * @description Track potential flows from getParameter to Runtime.exec.
 * @kind path-problem
 * @problem.severity warning
 * @precision medium
 * @id java/example/request-to-runtime-exec
 */

import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

module RequestToExecConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(MethodAccess getParam |
      getParam.getMethod().hasName("getParameter") and
      source.asExpr() = getParam
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodAccess execCall |
      execCall.getMethod().hasName("exec") and
      execCall.getMethod().getDeclaringType()
        .hasQualifiedName("java.lang", "Runtime") and
      sink.asExpr() = execCall.getArgument(0)
    )
  }
}

module RequestToExecFlow =
  TaintTracking::Global<RequestToExecConfig>;

import RequestToExecFlow::PathGraph

from RequestToExecFlow::PathNode source,
     RequestToExecFlow::PathNode sink
where RequestToExecFlow::flowPath(source, sink)
select
  sink.getNode(), source, sink,
  "Data influenced by an HTTP parameter may reach a command argument."
~~~

**Scope and reliability:** this is a **pattern for learning how to structure queries under modern Java CodeQL APIs**, not compiled/executed on a specific version in this lesson. QL API names, method signatures, and module structures must be confirmed by **compiling/running query tests on a pinned CodeQL CLI and language library**. This rule **intentionally matches getParameter overly broadly by name**, which can match non-HTTP methods; nor does it cover all input mechanisms or OS command APIs. Do not deploy immediately as a blocking production rule.

### 10.2. Roles of Each Component

| Component | Function |
| --- | --- |
| **DataFlow::ConfigSig** | Interface defining sources, sinks, and modeled conditions |
| **isSource** | Selects nodes created by untrusted input |
| **isSink** | Selects command argument expression nodes at sensitive APIs |
| **TaintTracking::Global** | Analyzes data influence flow across modeled global scope |
| **PathGraph** | Provides relations to display dataflow paths in path queries |
| **PathNode** | Node along the modeled path for source/sink |
| **flowPath(source, sink)** | Requires a modeled flow path from source to sink |
| **select sink.getNode(), source, sink, message** | Columns for primary location, source path node, sink path node, and description |

Key point: **the source is the return expression node of `getParameter`**, not the actual string token inside a live HTTP request; **the sink is the `exec` argument**, not an observed shell process. This is a **static** path.

### 10.3. How to Read Path Query Output

An **illustrative** result, not actual executed output:

~~~text
Rule ID     : java/example/request-to-runtime-exec
Revision    : example-commit-18
Source      : HttpController.java:12 request.getParameter("cmd")
Step 1      : name = getParameter(...)
Step 2      : service.handle(name)
Step 3      : input.trim()
Step 4      : runner.run(...)
Sink        : Runner.java:28 Runtime.getRuntime().exec(command)
Confidence  : model-defined, needs review
Limitations : no runtime request/execution demonstrated
~~~

In the same example, a **structural query** only knows `Runtime.exec` exists; a **path query** helps reviewers explain **how data reaches it**. Both still require checking code, build scope, source/sink models, and runtime permissions.

## 11. Problem Queries vs. Path Queries

A query reporting:

~~~text
Potential command execution at Runner.java:28
~~~

can be very useful if policy bans the API. But to investigate input data, reviewers typically want:

~~~text
HTTP request -> Controller -> Service -> Runner.exec(argument)
~~~

The two query types have different objectives:

| Property | **Problem query** | **Path query** |
| --- | --- | --- |
| `@kind` | `problem` | `path-problem` |
| Main select | Location and message | Location + path source/sink + message |
| Goal | Report an issue at a point | Explain data path to a sink |
| Needs path graph? | Not necessarily | Yes, per path analysis library |
| Triage | Review code at location | Follow source–sink steps and guards |
| Risk | Lacks input context | Readers mistake the path for a runtime trace |

### 11.1. A Path Query Is Not an “Execution Log”

A path constructed by CodeQL from a static model may include:

- Calls occurring under different branches/conditions.
- Steps generalizing library behavior.
- Modeled potential paths that have never been triggered.
- Segments missing implementations due to external/native/reflective APIs.

Therefore, when reporting a finding:

> “CodeQL models a dataflow path from an HTTP source to a command execution sink.”

is more accurate than:

> “An attacker definitely executed commands on the server.”

To conclude runtime impact, an authorized test environment is needed to verify authentication/authorization and real behavior via **integration tests/DAST**, never testing against out-of-scope systems.

## 12. Source Modeling: Too Broad Adds Noise, Too Narrow Misses Bugs

Sources must reflect the **exact type of untrusted data** the rule seeks.

### 12.1. Matching Sources by Method Name Alone Is Too General

~~~ql
// Illustrative condition only inside ConfigSig.
getParam.getMethod().hasName("getParameter")
~~~

Many libraries have a `getParameter` method that does not receive HTTP input. A production query should further constrain **declaring type, receiver type, framework API**, or leverage trusted **remote source models** built into the query pack/language in use.

### 12.2. Sources Can Appear in Many Forms

| Input Source | Example | What Must Be Clarified |
| --- | --- | --- |
| Servlet request | `getParameter`, headers, body | Is it the right servlet API/version? |
| Spring controller | `@RequestParam`, `@RequestBody` | Framework annotations, binding, and DTOs |
| Message queue | message payload | Who publishes messages; was it validated earlier? |
| Database field | Previously stored user data | Is there a second-order flow? |
| File upload | Filename, file body, metadata | What is input and which parts are trusted? |
| Environment/config | Endpoint/secret setting | Admin-controlled or user-modifiable? |

Not all data from a database is trusted; a value saved from an earlier request can be a **second-order taint source**. Conversely, a server-generated resource ID checked for permissions cannot automatically be assumed attacker-controlled just because it has type `String`.

### 12.3. Expanding Sources with Discipline

1. Define the threat model and source list.
2. Write a **positive fixture** for each source framework/API.
3. Write a **negative fixture** having the same method name on an unrelated class.
4. Run query tests against the exact language pack/version.
5. Pilot on a repository and review false positives/false negatives.
6. Merge new sources into the rule only with rationale and regression coverage.

**Do not turn every String into a source**, as that makes every sink alert and destroys triageability.

## 13. Sink Modeling: Which APIs Actually Turn Data into Action?

A sink is a point where data is used in semantics that can cause risk:

| Risk Class | Typical Sinks | What to Check |
| --- | --- | --- |
| OS command | `Runtime.exec`, `ProcessBuilder`, and wrappers | Command vs arguments, shell semantics, process privileges |
| SQL injection | APIs executing dynamic query text | Is data bound as a parameter? |
| XSS | Raw HTML/DOM parsing, unsafe template rendering | Output encoding/sanitizer matching context? |
| SSRF | HTTP clients, `URLConnection`, sockets | URL/host/DNS/redirect/egress restrictions |
| Path traversal | `Files.read/write`, filesystem APIs | Root, symlink/TOCTOU, resource authorization |
| Deserialization | APIs reading objects from external data | Input trust, allowlist, object type/method side effects |

**A sensitive call can be acceptable in certain contexts.** Under a rule “forbid all Runtime.exec,” it is a finding. Under a rule “user input flows into Runtime.exec,” if the command is constant and uninfluenced by users, a taint query **should not alert**. Those are two different contracts.

### 13.1. Sinks on the Exact Argument

In the example:

~~~java
Runtime.getRuntime().exec(command);
~~~

The first argument holds the command. In other APIs, an **argument list** or **shell flag** may govern semantics. Do not treat every parameter as having the same meaning.

### 13.2. Wrappers Are Not Automatically Safe

~~~java
final class CommandExecutor {
    void run(String cmd) throws Exception {
        Runtime.getRuntime().exec(cmd);
    }
}
~~~

If a request value enters **CommandExecutor.run**, the wrapper must be analyzed or modeled. Do not exclude it from source–sink analysis merely because the helper is named **approvedRunner** or **safeExec**; inspect the implementation.

## 14. Sanitizers and Barriers: Must Be Proven per Sink

A **sanitizer/barrier** is not any function call containing the words **validate** or **sanitize**. A control should only be modeled as a barrier when it **prevents the specific dangerous data type from reaching the sink in the right context**.

### Insufficient Protection Pattern

~~~java
String cmd = request.getParameter("cmd");
cmd = cmd.trim().replace("\n", "");
Runtime.getRuntime().exec(cmd);
~~~

**trim()** and **replace()** do not turn an arbitrary command into an approved operation. If a custom query treats them as sanitizers, it may **miss real bugs**.

### Alternative Design Pattern

~~~java
enum Task {
    REFRESH_CACHE,
    REBUILD_INDEX
}

void handle(String taskInput) {
    Task task = Task.valueOf(taskInput); // Needs invalid-input handling.
    switch (task) {
        case REFRESH_CACHE:
            refreshCache();
            break;
        case REBUILD_INDEX:
            rebuildIndex();
            break;
    }
}
~~~

Production code must enforce **authorization** per action, quotas, and invalid enum/input handling; this example illustrates **server-owned fixed tasks** instead of passing raw input to a shell command. If the `USER` role is unauthorized for `REBUILD_INDEX`, enum validation still does **not** replace authorization.

### For SQL, Parameter Binding Is Key

~~~java
// RISK: concatenating external data into SQL text.
String sql = "SELECT id FROM users WHERE name='" + name + "'";
jdbcTemplate.queryForList(sql);

// SAFER APPROACH: fixed SQL template and bound value.
String sqlSafe = "SELECT id FROM users WHERE name=?";
jdbcTemplate.queryForList(sqlSafe, name);
~~~

Using **?** in a string alone does not prove safety: you must use an overload/API **that actually binds values as data**, rather than concatenating them into SQL. Query rules must model the **corresponding argument** and JDBC/helper semantics.

### When a Custom CodeQL Query Uses Barriers

Modern taint/dataflow configurations can provide hooks to designate nodes where flow should stop. Conceptually:

~~~text
isSource(node):
  node is verified external HTTP data

isSink(node):
  node is an argument entering a command execution API

isBarrier(node):
  only transformations/constraints proven
  to render input no longer dangerous for that sink

flowPath(source, sink):
  find modeled flow paths after applying boundaries
~~~

This is **policy pseudocode**, not compilable QL. When adding **isBarrier** or flow-step models, read the library/edition API and test both **safe negative fixtures** and **positive fixtures that must not be wrongly blocked**. A single faulty sanitizer model can make many findings disappear from reports.

## 15. Three Cases with the Same API Yet Different Verdicts

Do not assign every `Runtime.exec` call the same verdict in a **taint-based rule**.

### Case A — HTTP Source Reaches Sink

~~~java
void runA(jakarta.servlet.http.HttpServletRequest request) throws Exception {
    String untrusted = request.getParameter("cmd");
    Runtime.getRuntime().exec(untrusted);
}
~~~

**Expectation:** the structural query flags direct `Runtime.exec`; the taint query treats request input as source and command argument as sink, so it can report a flow if the model is complete.

### Case B — Sensitive API Present Without Defined Source

~~~java
void runB() throws Exception {
    Runtime.getRuntime().exec("echo diagnostics");
}
~~~

**Expectation:** the structural query still alerts under the API-review contract. A taint query targeting only **request input → exec** should not alert if the command is genuinely constant and uninfluenced by input. **This does not prove using OS commands in production is a good idea**; other rules may still ban it.

### Case C — HTTP Input Present Without Reaching Command Sink

~~~java
void runC(jakarta.servlet.http.HttpServletRequest request) {
    String name = request.getParameter("name");
    if (name != null) {
        System.out.println(name);
    }
}
~~~

**Expectation:** no flow to `Runtime.exec`. Other issues like log injection or data exposure may still exist depending on context, but they **lie outside the query contract** being taught.

### Minimum Test Matrix

| Case | Structural `Runtime.exec` | `HTTP→Runtime.exec` Taint |
| --- | --- | --- |
| A. request → exec | Positive | Positive |
| B. literal → exec | Positive | Negative |
| C. request → print | Negative | Negative |
| D. request → helper → exec | Positive at sink | Positive **if** interprocedural model supports |
| E. request → trim → exec | Positive at sink | Positive **if** taint step applies |
| F. request → approved operation, no exec | Negative | Negative |

When a rule fails to match D or E, distinguish **wrong query condition** from **unmodeled engine capability**. Do not delete an expected positive if the security contract still requires it.

## 16. Technique: Building Queries Incrementally Instead of Writing Overly Large Path Queries

A common learner mistake is immediately writing a 100-line query with sources, sinks, barriers, and paths, then not knowing why it returns 0 results. A better approach:

### Step 1 — Confirm the Database Contains the Target Code

Run a very broad structural query:

~~~ql
import java

from MethodAccess c
where c.getMethod().hasName("exec")
select c, "Call named exec."
~~~

If there are no results even though the fixture clearly contains the call, check **database extraction, Java language model, and build scope** rather than blaming taint analysis prematurely.

### Step 2 — Tighten the Exact Sink

Add the declaring type:

~~~ql
import java

from MethodAccess c
where
  c.getMethod().hasName("exec") and
  c.getMethod().getDeclaringType()
    .hasQualifiedName("java.lang", "Runtime")
select c, "Direct Runtime.exec call."
~~~

If results vanish, inspect method resolution/declaring type and check whether the code calls a wrapper or `ProcessBuilder`.

### Step 3 — Confirm the Source Exists in the Database

~~~ql
import java

from MethodAccess c
where c.getMethod().hasName("getParameter")
select c, "Potential input source; verify declaring type."
~~~

This is still only a **candidate source by name**; it may match non-HTTP APIs. Only combine the flow once both source and sink are found independently.

### Step 4 — Test localFlow on a Same-Function Example

For fixture A, use dataflow nodes and **DataFlow::localFlow** from Section 8. If the query does not report, inspect argument indices, `node.asExpr`, source expression locations, and dataflow semantics.

### Step 5 — Test Taint/Global and Path Queries

For fixtures D/E, add a `ConfigSig` module, global `TaintTracking`, and `PathGraph`. If runtime/query performance is unacceptable, measure scope, prioritize accurate models, and trim irrelevant matches.

### Step 6 — Test Negative Cases Before Expanding

Verify literals, same-named methods on other classes, parameterized SQL, or fixed operations. A query that catches positives yet alerts on every negative wastes review effort and is unfit for a blocking gate.

**This workflow isolates configuration, AST, source, sink, and dataflow bugs**, debugging much faster than staring at “0 results” on a complex query.

## 17. Preparing the CodeQL Database, Query Pack, and CLI

### 17.1. Required Components

- **CodeQL CLI** installed from a trusted source, version-pinned per policy.
- Supported languages and compatible **language query packs/libraries**.
- Repository and appropriate build/extraction environment for the language.
- Team-managed **.ql** queries or query pack.
- Fixture/test directory and benchmarking workflow.
- CI runner with sufficient CPU/RAM/disk and properly access-controlled report storage.

**Without a valid database, a QL query cannot prove that portion of code was analyzed.** Especially in Java, build/dependency setups affect coverage and type/method resolution.

### 17.2. Typical CodeQL CLI Commands

~~~bash
# Check CLI version; does not substitute for verifying query packs.
codeql version

# Initialize a database for a Java project with a valid build.
# This is an illustrative command; select language/build mode per project version.
codeql database create ./build/codeql-db \
  --language=java-kotlin \
  --source-root=. \
  --command="mvn -q -DskipTests compile"

# Compile the team's query before running on the database.
codeql query compile ./security/queries/ReviewRuntimeExec.ql

# Run a single query and output intermediate BQRS results.
codeql query run ./security/queries/ReviewRuntimeExec.ql \
  --database=./build/codeql-db \
  --output=./security-reports/runtime-exec.bqrs

# Decode BQRS to inspect result rows.
codeql bqrs decode ./security-reports/runtime-exec.bqrs \
  --format=csv \
  --output=./security-reports/runtime-exec.csv
~~~

These are **sample commands**, not commands executed in this lesson. Query paths, reports, Maven projects, and build outputs are **hypothetical**. For a specific CodeQL CLI, verify **codeql ... --help**, supported languages, query pack/library APIs, Java version, and actual build commands before use. Environments not using Maven must choose their own valid build commands; do not force Maven onto Gradle or mixed-language projects.

Some CodeQL environments use **no-build/autobuild/manual build** depending on language and tool capabilities. What matters is verifying **the database contains the code the query must inspect**, not merely seeing the database creation command exit 0.

### 17.3. Query Run vs. Database Analyze

| Operation | Goal | Typical Output |
| --- | --- | --- |
| **codeql query compile** | Check if QL query compiles | Success or syntax/library errors |
| **codeql query run** | Run a single query on a database | BQRS results |
| **codeql bqrs decode** | Inspect result rows for debugging | CSV/JSON/text per options |
| **codeql database analyze** | Run query/query suite/pack and export code scanning results | SARIF/corresponding format |
| **codeql test run** | Run tests for QL queries on fixtures | Test pass/fail/expected mismatches |

Not every command does the same job. **Query compile PASS** only proves syntax/library resolution for the version in use, **not that source/sink models are right**. **Query run returning zero rows** does not prove code is safe; the database may lack modules or the query may be too narrow.

### 17.4. Example SARIF Export with Context

~~~bash
# Example, with database and query location prepared.
codeql database analyze ./build/codeql-db \
  ./security/queries \
  --format=sarif-latest \
  --output=./security-reports/codeql-custom.sarif
~~~

When using query packs/custom queries to feed results into a code scanning UI, **valid metadata**, stable query IDs, proper publish permissions, and linkage to the exact **source revision** are needed. Analysis command flags can vary between CLI versions; do not copy into production without verifying the environment.

## 18. Organizing the Project and Testing CodeQL Queries

An **illustrative suggested layout**, not a mandatory structure:

~~~text
security/
  codeql/
    codeql-pack.yml
    queries/
      ReviewRuntimeExec.ql
      RequestToExecPath.ql
    tests/
      runtime-exec/
        Test.ql
        Test.java
        Test.expected
      request-to-exec/
        Test.ql
        Test.java
        Test.expected
ci/
  security/
    build-codeql-db.sh
    test-codeql-queries.sh
    analyze-codeql.sh
~~~

**Note:** file naming, query references (**.qlref** may be used in some layouts), qlpack structure, and test database creation depend on the **CodeQL test organization** of the version/pack in use. The layout above illustrates separating queries from test fixtures and **does not guarantee `codeql test run` automatically discovers every file** without appropriate configuration. Always verify the actual number of tests discovered.

### 18.1. Positive Test Input

~~~java
class CodeQlPositive {
    void requestToExec(
        jakarta.servlet.http.HttpServletRequest request
    ) throws Exception {
        String userValue = request.getParameter("cmd");
        Runtime.getRuntime().exec(userValue);
    }
}
~~~

For the structural rule, expect a match on `Runtime.exec`. For the taint/path query, expect source/`getParameter` and sink/`exec` if the database/flow model supports it.

### 18.2. Negative Test Input

~~~java
class CodeQlNegative {
    void noRequestSource() throws Exception {
        Runtime.getRuntime().exec("echo fixed");
    }

    void sourceWithoutSink(
        jakarta.servlet.http.HttpServletRequest request
    ) {
        String name = request.getParameter("name");
        System.out.println(name);
    }
}
~~~

**Under the structural contract** “find `Runtime.exec`,” the literal case is still **positive**; under the **taint contract** “HTTP→`Runtime.exec`,” it is **negative**. If contracts are mislabeled, all precision/recall conclusions are wrong from the start.

### 18.3. Test Fixtures Are Not Production Source

In CodeQL, query tests typically require **test code**, the **query under test**, and **expected results** in the supported format/test runner. Unlike Semgrep using **ruleid/ok** markers in many rule test suites, CodeQL can use **.expected** files and test databases to determine expected results. **Do not copy Semgrep markers into a Java fixture expecting CodeQL to understand them.**

Reference command:

~~~bash
# Use only after query pack and test layout are set up.
codeql test run ./security/codeql/tests
~~~

### 18.4. Testing Queries Like Testing Programs

| Case Type | Expectation |
| --- | --- |
| Direct structural `Runtime.exec` | Reports API location |
| Different method also named `exec` | Does not report if query filters type |
| HTTP `getParameter` → `exec` same function | Taint/path query reports |
| HTTP → helper → `exec` | Reports if global model is complete |
| HTTP → `trim` → `exec` | Taint query still needs to inspect |
| Literal → `exec` | Does not report under taint-only contract |
| HTTP → no sink | Does not report |
| SQL value bound via parameter | Does not report under accurate SQL injection contract |
| Test file missing Java dependency | Record build/extraction issue; do not treat as negative |
| Query compile error or timeout | `TEST_FAILURE/INCOMPLETE`; do not treat as no-findings |

**When a new test fails:** inspect the expected contract, database extraction, CodeQL API, source/sink flow, barrier model, query version, and result location. **Do not manually edit `.expected` files** to match output without understanding why.

## 19. Reading SARIF, Path Steps, and Evidence Limits

**SARIF** is a common static analysis results interchange format for code scanning. A CodeQL result may include:

- **ruleId** and metadata.
- **locations**: primary finding location in source.
- **message**: rule observation/recommendation.
- **codeFlows**: steps describing source → sink for path queries when present.
- **fingerprints/properties** and data supporting version/baseline correlation.

### Illustrative Simplified SARIF

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "CodeQL",
          "rules": [{"id": "java/example/runtime-exec"}]
        }
      },
      "results": [
        {
          "ruleId": "java/example/runtime-exec",
          "message": {
            "text": "Review OS command execution and its inputs."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/demo/Runner.java"
                },
                "region": { "startLine": 28 }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

This is an **illustrative sample and does not represent all fields/metadata of a production CodeQL SARIF run**. For path queries, **codeFlows** may be included depending on results and export options. **Not every finding has codeFlows**; structural rules do not automatically produce source/sink paths.

### Questions When Reading a CodeQL Finding

1. What are the Rule ID, tool/version, query pack, and **source commit**?
2. Is the finding placed at the **source** or **sink**? Are there primary and related locations?
3. If there is a **path**, does each step genuinely fit the code and control flow?
4. Is the source user-controlled? Is the sink the right sensitive API and argument?
5. Are there sanitizers/barriers or authorizations the query has not modeled?
6. Is this code path built/deployed in the actual product?
7. Did the query run across all required languages/modules without extraction errors?
8. What evidence is still needed to classify **true positive / false positive / needs information**?

### What Might CodeQL Not Have Verified?

- Whether the user has permission to invoke the route at runtime.
- Whether the input expression can bypass real validation.
- Whether data actually reached the sink in a specific request.
- Whether gateway/eBPF/egress policies block the connection in deployment.
- All response paths unmodeled by the query.

**Do not copy a path trace from SARIF into a description claiming “successfully exploited.”**

## 20. False Positives, False Negatives, and Model Quality

In SAST, a **false positive (FP)** is a finding that does not satisfy the dangerous condition described by the rule in the verified context. A **false negative (FN)** is a case that genuinely should be detected yet the query misses it. Both can arise from **AST conditions, dataflow models, library semantics, database scope**, or test data.

### 20.1. Typical False Positive

Suppose a structural query matches only the name `exec`:

~~~java
class Workflow {
    void exec() {
        // Simply updates business state.
    }
}

class Controller {
    void run() {
        new Workflow().exec();
    }
}
~~~

If the goal is detecting **OS command execution**, this is an FP caused by **overbroad name filtering**. Fix it by checking **declaring type/method signature**, not by suppressing all calls named `exec`.

Another FP can come from a **dataflow model**:

~~~java
String value = request.getParameter("choice");
String taskName = approvedTaskMapper.mapToFixedTask(value);
performInternalTask(taskName);
~~~

If `approvedTaskMapper` genuinely returns only a value from a **fixed allowlist** and the sink does not invoke a shell, an “input influences taskName” query may alert even though the impact does not match the original claim. You must **read the implementation and sink model**; never treat the mapper's name as proof of safety.

### 20.2. Typical False Negative

~~~java
class CommandService {
    void trigger(String command) throws Exception {
        new ProcessBuilder("sh", "-c", command).start();
    }
}
~~~

A query matching only **Runtime.exec** will **not cover ProcessBuilder**. If policy mandates “detect all OS command sinks receiving user input,” this is a gap requiring:

- Adding corresponding sinks.
- Expanding wrapper/framework models.
- Adding positive fixtures for sources flowing through Services.
- Checking performance and FPs after expansion.

This is a **risk illustration pattern**, not a command to deploy or run on real systems.

### 20.3. Do Not Fix FPs by Creating FNs

A dangerous shortcut is adding “ignore methods named `sanitize` or `approved`” because of a few FPs. This can drop real flows passing through helpers with safe-sounding names yet **unsafe implementations**.

A better process:

1. Re-examine the **rule contract**: the exact condition to detect.
2. Check a verified positive and negative.
3. Find why the model failed: source, sink, propagation, or barrier.
4. Write a fixture reproducing the FP/FN **before editing the query**.
5. Edit the query and rerun all positive, negative, and holdout cases.
6. Review results on a fixed source revision and query pack version.

### 20.4. When Should You Record needs-information?

If a query shows a path to a sink through an unfamiliar helper method:

~~~java
String safeValue = ValuePolicy.verifyAndMap(rawInput);
Runtime.getRuntime().exec(safeValue);
~~~

the reviewer does not yet know what **verifyAndMap** checks. Without the implementation/model or tests, the appropriate verdict may be **NEEDS_INFORMATION**, rather than guessing TP or FP.

## 21. Evaluating the Quality of a CodeQL Query

A query must not only compile, but also have an **independent positive/negative sample set and representative coverage**.

### 21.1. Basic Golden Set

| ID | Source/Sink Pattern | Test Type | Expected |
| --- | --- | --- | --- |
| Q-01 | Direct `Runtime.exec` literal | Structural | Positive |
| Q-02 | Custom `JobExecutor.exec` | Structural | Negative after filtering declaring type |
| Q-03 | Servlet `getParameter` → `exec` same method | Taint | Positive |
| Q-04 | Servlet request → service → `exec` | Taint/global | Positive if model supports |
| Q-05 | Servlet request → `trim` → `exec` | Taint | Positive if propagation model supports |
| Q-06 | Literal → `Runtime.exec` | Taint-only | Negative |
| Q-07 | Servlet request → print, no `exec` | Taint-only | Negative |
| Q-08 | `Request.form`/other framework source → `exec` | Coverage | Add model if within contract |
| Q-09 | Request → `ProcessBuilder` | Coverage | Add sink if policy requires |
| Q-10 | Request → fixed task mapping, no shell | Negative | Do not report under command-injection contract |

**Distinguish carefully:** Q-01 is positive for a structural rule banning/reviewing direct `Runtime.exec`, while Q-06 is negative for a taint rule finding **HTTP input→exec**. A label set is valid only when tied to **a specific rule contract**.

### 21.2. Basic Metrics

| | Actually Violates Contract | Does Not Violate Contract |
| --- | ---: | ---: |
| Query alerts | **TP** | **FP** |
| Query silent | **FN** | **TN** |

\[
\text{Precision} = \frac{TP}{TP+FP}, \qquad
\text{Recall} = \frac{TP}{TP+FN}
\]

For example, an **independently labeled test set of 40 cases** with 15 positives and 25 negatives. The query correctly flags 12 positives, misses 3, falsely flags 5 negatives, and correctly ignores 20 negatives:

- TP = 12, FN = 3, FP = 5, TN = 20.
- **Precision** = 12 / 17 ≈ **70.6%**.
- **Recall** = 12 / 15 = **80%**.
- **False Positive Rate** = 5 / 25 = **20%**.

These are **hypothetical numbers for learning**, not actual CodeQL performance. If measuring **F1**, use the harmonic mean of precision and recall; however, it never substitutes for evaluating the risk level of an FN at a critical sink.

### 21.3. Be Careful with Units of Measurement

One root cause can generate multiple **source–sink paths**. If a query reports 5 paths to the same sink, do not count them as 5 independent TPs if ground truth defines **one issue/root cause**. Decide beforehand:

- Which **callsite** is the unit?
- Which **source–sink pair** is the unit?
- How many findings correspond to one **root cause**?
- How many expected results belong to one **test fixture**?

When evaluating queries at large scale, combine **precision/recall, reviewer time, duplicate rate, scan completeness, query runtime, and false-negative coverage**.

## 22. Performance, Query Scope, and Stability

Short structural queries are usually faster than complex global taint analyses, yet no fixed time ratio applies across all repositories. Real cost depends on codebase size, extractors, library models, query logic, result volume, and hardware.

### What Makes Queries Expensive

- Overbroad source patterns, e.g., treating every `String` as a source.
- Overbroad sink patterns, e.g., every call to a method named `execute`.
- Unscoped/unfiltered global taint with massive source–sink pair counts.
- Generating multiple paths for the same root cause.
- Queries with many self-joins lacking necessary constraints.
- Databases full of irrelevant generated/build code.
- Unmodeled frameworks causing queries to fall back on raw string-name conditions.

### How to Optimize Without Losing Target Risks

1. Identify **accurate source/sink APIs** by type and privilege.
2. Use structural queries to discover/isolate candidates.
3. Retain only sources/sinks/paths genuinely within policy.
4. Compare performance on identical databases/versions before and after changes.
5. Keep **positive/negative regressions** to catch new FNs introduced by optimization.
6. Run resource-heavy queries in a **deep scheduled lane** if unsuitable for fast PRs, rather than dropping them completely.
7. Clearly report unextracted modules/branches or query timeouts.

### Timeout Does Not Mean “0 Findings”

~~~text
Run A:
  database extraction = complete
  structural query     = completed
  path query           = timed-out
  structural results   = 3
  path results         = unknown / incomplete

Wrong:
  "CodeQL scan PASS; 3 total findings; path query 0 issues."

Right:
  "Structural check completed with 3 results.
   Required path analysis incomplete due to timeout."
~~~

For quality gates, define whether path queries are **mandatory** on PR/release/scheduled events. Never treat incomplete results as passing.

## 23. Integrating CodeQL and Custom Queries into CI/CD

A quality pipeline must separate:

1. **Build/extract database** with sufficient scope.
2. **Query tests** verifying custom queries.
3. **Analyze** database using approved query sets.
4. **Publish/report** results and status with integrity.
5. **Triage/gate** by severity, confidence, root cause, and coverage.

~~~mermaid
flowchart TD
    A["PR / merge / scheduled"] --> B["Resolve source revision + query pack version"]
    B --> C["Build/extract CodeQL database"]
    C --> D{"Database covers required modules/languages?"}
    D -->|No| E["INCOMPLETE / BLOCK or owner alert"]
    D -->|Yes| F["Query tests + analysis"]
    F --> G{"Queries completed?"}
    G -->|No| E
    G -->|Yes| H["SARIF + coverage + run manifest"]
    H --> I["Triage new/existing findings"]
    I --> J{"Policy gate"}
    J -->|Needs fix| K["Fix + retest"]
    J -->|Passes| L["Merge / release within scope"]
~~~

### Fast and Deep Lanes

| Cadence | How CodeQL Can Participate | What Must Be Reported |
| --- | --- | --- |
| PR fast | Run PR analysis if budget permits; display new/PR-relevant findings | **Do not call it a diff-only scan** if the database analyzes broadly |
| Merge/main | Run approved profile and update baseline | Commit/source scope and query status |
| Scheduled deep | Analyze more modules/languages, deeper query suites | Full scope, extraction/query errors, backlog findings |
| Targeted retest | Run query and regression tests related to a fix | Exact query pack and source revision of the fix |
| Pre-high-risk release | Mandatory checks per policy if applicable | Complete DB/queries and triage decisions |

**0 new PR alerts** does not mean CodeQL only analyzed the diff; the tool may build a broad database while code scanning **compares results against the base**. Do not confuse new-alert display with analysis scope.

### Internal Check Contract Example

~~~yaml
codeql_check:
  schema_version: "example-v1"
  run_id: "ci-demo-ql-061"
  source_revision: "example-commit-61"
  tool_version: "pinned-cli-version"
  query_pack_revision: "security-queries-v2"
  event: "release-candidate"

  extraction:
    required_languages: ["java-kotlin"]
    required_modules: ["orders-api", "shared-auth"]
    completed_modules: ["orders-api", "shared-auth"]
    status: "completed"

  queries:
    structural:
      status: "completed"
      findings: 2
    request_to_exec:
      status: "completed"
      findings: 1

  artifacts:
    sarif_ref: "restricted://ci-demo-ql-061/results.sarif"
    report_valid: true

  gate:
    decision: "REVIEW_REQUIRED"
    owner: "application-security"
    reason: "Query findings require triage"
~~~

This is an **illustrative internal schema**, not a native CodeQL config file. IDs and finding counts do not represent a real system. If a query failed to run, **findings must be unknown/null or marked incomplete**, never filled in with `0`.

### Conceptual GitHub Actions Orchestration Template

~~~yaml
name: codeql-custom-query-gate

on:
  pull_request:
  schedule:
    - cron: "17 3 * * 3"

permissions:
  contents: read

jobs:
  codeql-custom:
    runs-on: ubuntu-latest
    timeout-minutes: 90
    steps:
      - uses: actions/checkout@v4
      - name: Check CodeQL CLI and query pack
        run: ./ci/security/check-codeql-toolchain.sh
      - name: Build/extract database
        run: ./ci/security/create-codeql-database.sh
      - name: Run custom query tests
        run: ./ci/security/test-codeql-queries.sh
      - name: Analyze and prepare SARIF plus manifest
        run: ./ci/security/analyze-codeql.sh
      - name: Evaluate scan completeness and findings policy
        if: always()
        run: ./ci/security/evaluate-codeql-gate.sh
~~~

This is a **workflow skeleton** and will not run unless the project creates the scripts, installs/pins the CodeQL CLI and query packs, and configures builds and reporting. For production, consider **pinning actions/scanners by reviewed SHA/digest**, limiting job permissions, and protecting PR workflows. If uploading SARIF to external services, grant specialized permissions only to authorized jobs.

**Specifically:** building a CodeQL database for a repository can **execute build scripts** from source. Never run untrusted PRs in runners with production secrets or broad network permissions; use isolation and appropriate approval policies.

## 24. Metadata, Query IDs, and Report Trustworthiness

A QL query can run for data exploration, but to become a **code scanning rule**, its metadata and output must conform to tool requirements.

| Field | Purpose | Notes |
| --- | --- | --- |
| **@name** | Short name seen by readers | Do not imply “exploited” when only a candidate |
| **@description** | Introduces condition and issue | State only what the query actually proves |
| **@kind problem** | Query returns location and message | Use when codeflow paths are unnecessary |
| **@kind path-problem** | Query outputs source–sink paths | Must match library path column layout |
| **@problem.severity** | Rule severity label | Does not replace context/impact triage |
| **@precision** | Estimated quality claim | Must reflect tested rule behavior |
| **@id** | ID for comparing/aggregating findings | Must be stable and collision-free |

A **query ID** is merely an identifier, **not a source code location**, and does not unilaterally dictate priority. When substantially changing detection logic, review baseline comparison capabilities and ID semantics to avoid misinterpreting “new/existing.”

### Why Do Reports Need the Query Pack Version?

~~~text
Before:
  source revision: commit-X
  query pack: org-codeql-1.0
  query: java/example/request-to-runtime-exec
  findings: 2

After:
  source revision: commit-X (unchanged)
  query pack: org-codeql-1.1
  query: java/example/request-to-runtime-exec
  findings: 5
~~~

Three new findings may result from **improved query/taint models**, not developers introducing new bugs. Compare query pack diffs, root causes, and FPs; use **newly detected** where appropriate instead of automatically labeling them **newly introduced by code**.

### A Report Can Have Zero Query Errors Yet Still Lack Coverage

~~~text
Expected: Java modules = orders-api, admin-api, shared-auth
Observed: Database extracted = orders-api, shared-auth
Queries completed: yes
Findings: 0

Conclusion: Query execution completed for the extracted scope,
but the required application coverage is INCOMPLETE.
~~~

Do not assume the entire app was inspected if `admin-api` is missing from the database. **Source revision, database coverage, and query pack version** are mandatory parts of the evidence.

## 25. Exercise 1 — Reading a Structural Query

Consider the query:

~~~ql
import java

from MethodAccess call
where
  call.getMethod().hasName("exec")
select call, "Review the exec() call."
~~~

And the Java code:

~~~java
class JobExecutor {
    void exec() {
        System.out.println("Execute a workflow step");
    }
}

class Demo {
    void run() throws Exception {
        new JobExecutor().exec();
        Runtime.getRuntime().exec("echo fixed");
    }
}
~~~

### Questions

1. Does the query find **method declarations** or **method calls**?
2. Could the query report both `exec` calls if the database is extracted properly?
3. Why can't every finding be called command injection?
4. Describe how to add a condition selecting only **java.lang.Runtime.exec**.
5. If the requirement is **“find user input reaching a command argument”**, which query type is more appropriate?

### Reference Answers

**1.** **MethodAccess** represents a **method invocation/call**, not a **declaration**; the query selects call sites.

**2.** It can report both `JobExecutor.exec()` and `Runtime.exec()` because it filters only **method name**, not declaring type.

**3.** `JobExecutor.exec()` may be ordinary business logic; `Runtime.exec()` with a literal has no user source. The query is a structural candidate finder, not proof of a bug or successful exploit.

**4.** Constrain **call.getMethod().getDeclaringType().hasQualifiedName("java.lang", "Runtime")** where supported by the QL library API in use, and compile/test to verify.

**5.** A **dataflow/taint query** with an HTTP source and command argument sink, using a path query if you want to explain the path.

## 26. Exercise 2 — Local, Global, and Taint

Given the program:

~~~java
class RequestHandler {
    private final Service service;

    RequestHandler(Service service) {
        this.service = service;
    }

    void handle(jakarta.servlet.http.HttpServletRequest request) throws Exception {
        String input = request.getParameter("cmd");
        service.submit(input);
    }
}

class Service {
    void submit(String raw) throws Exception {
        String modified = raw.trim();
        Runtime.getRuntime().exec(modified);
    }
}
~~~

### Questions

1. Does a structural `Runtime.exec` query need to know about HTTP input?
2. Why does `localFlow` inside `Service` struggle to prove the `request.getParameter` source in `Handler`?
3. Why might value-preserving global flow and taint tracking produce different results on `raw.trim()`?
4. Which query should be used to see `Handler.handle → Service.submit → Runtime.exec`?
5. If the query returns no path, what three things should be checked?
6. If `Runtime.exec` is replaced with another command API, must the query be expanded?

### Reference Answers

**1.** No. A structural query only finds `Runtime.exec` in the database regardless of command source.

**2.** The source is inside **handle** and the sink inside **submit**; local flow typically does not model arbitrary paths across caller/callee.

**3.** `trim` may alter the value, yet the output remains influenced by input. Taint tracking targets **influence**, not solely value-preserving relations.

**4.** A **Global TaintTracking path query** with accurate sources/sinks, interprocedural models, and `PathGraph`.

**5.** Verify the database contains both classes; source/sink APIs and argument indices are correct; and the engine model understands calls/`trim` and the query completed properly.

**6.** Yes, if the rule contract covers **all command execution sinks**. `ProcessBuilder`/wrappers and fixtures must be added; a query matching only `Runtime.exec` will not cover other APIs.

## 27. Exercise 3 — Reading Results and Diagnosing “0 Findings”

A CI job reports:

~~~text
CodeQL CLI:       pinned and installed
Source revision:  example-commit-a
Database build:   completed with warnings
Modules expected: api, worker, shared
Modules observed: api, shared
Structural query: completed, 1 result
Path query:       completed, 0 results
SARIF upload:     completed
~~~

A colleague concludes: **“CodeQL proved there is no command injection because the path query did not alert.”**

### Questions

1. Is that conclusion justified?
2. Why is the missing **worker** module important?
3. Is the structural finding invalidated because the path query is empty?
4. List at least four reasons the path query returned 0.
5. If policy requires all three modules, what status is appropriate?

### Reference Answers

**1.** No. A query returning zero results only states no matching path was found **under the scanned model and scope**.

**2.** `worker` may contain sources/sinks yet is **absent from the database**. Evidence lacks a mandatory part of the scope.

**3.** No. The structural finding remains; the path query may be empty due to a constant command, missing models, or an incomplete DB.

**4.** Unmodeled source; wrong sink type/argument; dataflow through an unmodeled helper; missing module; misplaced barrier; database/query version mismatch; or query failed to execute properly.

**5.** **INCOMPLETE_SAST_COVERAGE**; preserve real findings in the analyzed portion and do not grant full gate PASS.

## 28. Exercise 4 — Using SAST and DAST in Their Right Roles

A team receives two results:

| Observation | Description |
| --- | --- |
| **CodeQL** | HTTP query parameter may reach a call constructing SQL text without bind parameters, per static model |
| **ZAP** | Active DAST on staging reported no SQL injection on the tested routes |

### Questions

1. Do the two results directly contradict each other?
2. What DAST factors could cause ZAP to miss the flow reported by CodeQL?
3. What SAST factors could cause CodeQL to report a non-exploitable path?
4. Create a verification plan **without using production data or out-of-scope endpoints**.
5. When do you record false positive, needs information, or verified fixed?

### Reference Answers

**1.** Not necessarily. SAST analyzes possible code paths; DAST observes the behavior of a set of requests against a specific deployment.

**2.** ZAP may lack authentication/roles, the operation may be out of scope, fixtures may not reach the sink, active rules may not have run, a gateway may have blocked requests, or the deployment may run a different revision.

**3.** The query may lack sanitizer/parameter-binding models, misread a wrapper, ignore authorization, or the code path may be unreachable/undeployed.

**4.** Inspect code diffs, actual SQL API/parameter binding, and role/operation inventories; deploy an isolated test build, use synthetic data and harmless inputs, and observe query behavior via authorized integration tests. Record source SHA, image digest, scope, and retest evidence.

**5.** **False positive** when proving the rule applied with incorrect semantics; **needs information** when lacking guard/runtime evidence; **verified fixed** when the code condition is patched and regression-tested on the exact revision/deployment, not merely because the scanner stopped alerting.

## 29. Common Pitfalls When Learning CodeQL

| Pitfall | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Calling QL “SQL for customer databases” | CodeQL DB represents programs | Understand extractors/schemas/language libraries |
| Matching only method name and calling it injection | Different APIs can share names | Filter declaring types/signatures and rule contracts |
| Confusing `Method` with `MethodAccess` | Declaration differs from invocation | Use the right AST class |
| Treating a structural finding as a dataflow path | Lacks sources and propagation | Build sources/sinks and a dataflow query |
| Assuming `localFlow` solves all interprocedural cases | Scope is limited | Use global flow when needed |
| Equating global with taint | Scope and semantics are two axes | Distinguish value-preserving from taint |
| Treating `trim`/`replace` as sanitizers | Does not stop users from choosing commands | Control actual sinks and test |
| Treating a method named `safe` as a barrier | Names do not reflect implementation | Review and model true semantics |
| Modeling only `request.getParameter` | Misses `@RequestBody`, headers, queues, and wrappers | Expand sources with fixtures |
| Modeling only `Runtime.exec` | Misses other command APIs | Expand sinks per contract |
| Treating a path query as a runtime trace | Paths are static models | Separate CodeQL paths from DAST observations |
| Treating query compile PASS as bug-free | Compilation does not measure detection | Test fixtures and pilot |
| Treating `database create` exit 0 as full module coverage | Build/extraction can miss modules | Compare expected vs observed coverage |
| Counting multiple paths as multiple root causes | Causes duplicates and skewed precision | Deduplicate by benchmark unit |
| Editing `.expected` to match output to pass tests | Hides FPs/FNs | Review contracts and root causes |
| Optimizing queries by dropping critical sources/sinks | Cuts runtime but increases FNs | Keep golden/holdout regressions |
| Not pinning query pack/tool versions | Results hard to reproduce | Record CLI/library/query pack/commit |
| Calling CodeQL FP because DAST did not alert | DAST may lack auth/scope | Verify each evidence source |
| Claiming exploited because CodeQL alerted | Conclusion exceeds evidence | Triage hypothesis and runtime retest |
| Building PRs with secrets in privileged runners | Build scripts can read secrets | Sandboxed CI and least privilege |
| Storing SARIF/source snippets without RBAC | Leaks internal source/paths | Redaction, access control, retention |

## 30. Checklist Before Concluding a Query Is Good Enough

**Query design**

- [ ] Clear security question and rule ID/description.
- [ ] Correct type chosen: structural, local, global, taint, or path.
- [ ] Java AST **Method/MethodAccess/Expr** distinguished properly.
- [ ] Declaring type/signature filtered when API names are too broad.
- [ ] Sources and sinks match exact framework/API, argument index, and risk.
- [ ] Barriers/sanitizers modeled only with proof of safety.
- [ ] Limitations noted for reflection, dynamic dispatch, frameworks, and external code.

**Database and tests**

- [ ] CodeQL CLI, language library/query pack, and build are compatible.
- [ ] Database contains the exact source revision, languages, and mandatory modules.
- [ ] Query compiles/runs on the right database version.
- [ ] Separate positive/negative/edge fixtures exist for structural and taint rules.
- [ ] Tested across variables, helpers, string transforms, and wrappers.
- [ ] Query tests are actually discovered and run, not “0 tests pass.”
- [ ] Benchmarks have independent labels, clear TP/FP/FN/TN units, and deduplication.
- [ ] Parse/build/scan/query timeouts are never treated as 0 findings.

**Evidence and CI/CD**

- [ ] Findings include query ID, source revision, location, and path where present.
- [ ] SARIF `codeFlows` are not treated as runtime logs or confirmed exploits.
- [ ] Auth/roles/deployments are cross-checked during DAST verification.
- [ ] Owners exist for triaging false positives/false negatives.
- [ ] Tool/ruleset versions, scan scope, run ID, and query completion are recorded.
- [ ] Risk-based strategy for fast PR, deep scheduled, and targeted retests.
- [ ] SARIF/raw artifacts are protected, avoiding leaks of source/tokens/PII.
- [ ] Runners never execute untrusted PR builds with privileged secrets.
- [ ] Rollback plan exists if a query pack upgrade breaks or drops coverage.

## Key Takeaways

**Structural queries** in CodeQL answer **“does the code use this API/expression/type?”**; **dataflow queries** answer **“can data travel from a source to a sensitive point per the model?”**. **Local and global** differ in scope; **value-preserving dataflow and taint tracking** differ in how propagation is interpreted. When you need to explain source–sink flows, use **path queries**, but read the steps as **static evidence, not runtime logs**. A trustworthy custom query requires a **complete database, valid metadata, tested source/sink/barrier models, positive/negative fixtures, and CI/CD that never swallows scanner errors**. Use Semgrep for suitable structural/taint rules, CodeQL when deep modeling and dataflow paths are needed, and ZAP/API tests to verify running application behavior within authorized scope.
