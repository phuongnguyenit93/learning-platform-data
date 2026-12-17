# From Parsing to Abstract Syntax Trees (AST)

When a SAST tool warns that a query statement is at risk of SQL injection, the tool does not necessarily search for string literals like `SELECT` or `req.query` using regular expressions. Many analyzers first **understand the syntactic structure of the code**: where function calls are, what the arguments are, which variable holds a string concatenation expression, and which operations the data passes through. A common representation for this step is the **Abstract Syntax Tree (AST)**.

This lesson belongs to the **SAST Mechanisms** chapter of the **DEVSECOPS_SAST_DAST** module. We will go from source code, tokens, and parsing to the AST; practice reading a tree for a JavaScript program; and then examine how the AST supports **Semgrep** security rules, lays the foundation for deeper analysis in **CodeQL**, and connects with **DAST** using **OWASP ZAP**. The goal is to understand **what the tool can detect and what it has not yet proven**, so you can verify and handle alerts with evidence.

## 1. Learning Objectives

After this lesson, you can:

1. Describe the steps **lexical analysis → parsing → AST generation** and the role of each step in SAST.
2. Distinguish **source text**, **tokens**, **concrete syntax tree (CST)**, and **AST**.
3. Read several common AST node types such as `CallExpression`, `MemberExpression`, `BinaryExpression`, `VariableDeclaration`, `IfStatement`, and `FunctionDeclaration`.
4. Explain why AST-based rules are more accurate than pure string searches in many situations, while understanding the limits of matching structure alone.
5. Trace from an **untrusted data source** (*source*) to a **sensitive operation** (*sink*) and distinguish AST, control-flow graph (CFG), and *data flow*.
6. Design test cases for SAST rules, classify false alerts, and select follow-up verification steps by testing the running application.

## 2. Why Does a Machine Need to Parse Code Before Finding Security Flaws?

Look at two JavaScript snippets:

```js
// A: The query is constructed by concatenating a value from the request.
db.query("SELECT * FROM users WHERE id = " + req.query.id);

// B: Data is passed as a parameter of a PostgreSQL query.
db.query("SELECT * FROM users WHERE id = $1", [req.query.id]);
```

Both snippets contain `db.query`, `SELECT`, and `req.query.id`. A rule like “alert on any line containing `db.query` and `req.query`” would equate A with B. However, in **A**, user-controlled data participates in constructing the SQL string; in **B**, the driver receives a SQL statement with a placeholder and the data in a separate parameter argument. If the PostgreSQL `pg` library is used properly, B avoids having `id` data interpreted as SQL syntax here.

To distinguish them, the tool needs to know that `+` is **concatenation inside the first argument**, whereas B's `[req.query.id]` array is the **second argument** of the call. This is **syntactic structure** information, not the mere occurrence of isolated keywords.

Another example:

```js
const description = "db.query(req.query.id)"; // Just string content.
// db.query(req.query.id);                 // Just a comment.
```

Raw string searches may trigger on string contents and comments, whereas an AST represents `description` as a variable declaration holding a string value; the comment typically does not become an executable node. This distinction is one reason SAST uses parsers.

**Important condition:** AST helps understand **code shape**; it does not by itself know whether a variable actually receives dangerous data or whether the code lies on a runtime path in the deployment. Later analysis stages must provide that context.

## 3. From Characters to AST: A Condensed Pipeline

```mermaid
flowchart TD
    A[Source code: characters and files] --> B[Lexer / tokenizer: token stream]
    B --> C[Parser: checks and assembles structure per grammar]
    C --> D[AST: program as syntactic nodes]
    D --> E[Name/type binding and semantic analysis]
    E --> F[CFG / data flow / taint / security rules]
    F --> G[Finding: location, evidence, and confidence]
```

This is a **conceptual model**, not a rigid pipeline for every tool. Some parsers integrate tokenization; some tools analyze directly on the AST, while others build an intermediate representation (IR), symbol table, or relational database. The same tool may support both syntactic pattern rules and data-flow rules.

### 3.1. Lexical Analysis: Tokenization

The **lexer** splits a character stream into elements that play roles in the programming language: keywords, identifiers, operators, delimiters, numbers, string literals. Example:

```js
const total = price + tax * quantity;
```

The main tokens can be interpreted as follows:

| Order | Characters in code | Illustrative token kind |
| --- | --- | --- |
| 1 | `const` | Declaration keyword |
| 2 | `total` | Identifier |
| 3 | `=` | Assignment/initialization operator |
| 4 | `price` | Identifier |
| 5 | `+` | Addition operator |
| 6 | `tax` | Identifier |
| 7 | `*` | Multiplication operator |
| 8 | `quantity` | Identifier |
| 9 | `;` | Statement terminator |

Whitespace and comments can be handled separately by the lexer; some parsers keep them for formatting, while others omit them from semantic structures. Tokens tell us the **language units**, but do not yet tell us for sure that `tax * quantity` is a sub-expression of the addition.

### 3.2. Syntactic Analysis: Parsing

The **parser** relies on the language grammar to determine which tokens group into expressions, statements, functions, classes, and nested structures. For JavaScript, the parser must know operator precedence: `*` has higher precedence than `+`, so the example corresponds to:

```js
const total = price + (tax * quantity);
```

If written as:

```js
const total = (price + tax) * quantity;
```

then the tree changes: the `*` operator becomes the expression root, while `+` sits in a child branch. **Parentheses change structure**, so an analyzer that only splits lines by characters cannot reason accurately in all cases.

For syntactically invalid code, such as `const total = price + ;`, the parser may return an error and location. Some tools support partial tree recovery to continue scanning, but this capability **depends on the parser and analysis mode**; a clean report on an unparseable file must never be treated as proof that the code is safe.

### 3.3. Building the Abstract Syntax Tree

An **AST** is a tree where each node represents a syntactic component meaningful for analysis: declaration, operation, call, condition, identifier, literal value, etc. Branches represent **parent–child** relationships in syntax.

For example, with `const total = price + tax * quantity`, the **simplified** tree is:

```text
Program
└── VariableDeclaration (const)
    └── VariableDeclarator
        ├── Identifier: total
        └── BinaryExpression: +
            ├── Identifier: price
            └── BinaryExpression: *
                ├── Identifier: tax
                └── Identifier: quantity
```

Key takeaway: from the tree, we can clearly identify `+` as the root operator in the initializer expression, and `*` as a sub-expression. The AST omits many presentation details such as whitespace counts, line-break styles, or parentheses that **do not change structural meaning**. However, ASTs from different parsers may retain or drop parentheses and other metadata differently.

## 4. CST and AST Are Not the Same Thing

During analysis, you may encounter two types of trees:

| Aspect | CST — *Concrete Syntax Tree* | AST — *Abstract Syntax Tree* |
| --- | --- | --- |
| Goal | Captures structure close to **original syntax** per grammar, typically keeping info for exact representation | Represents **key syntactic components** for analysis and processing |
| Parentheses, commas, auxiliary tokens | Usually present or linked to reconstruct text | May be omitted or stored in auxiliary properties |
| Whitespace/comments | Parser-dependent, often preserved for tooling/formatters | Usually absent from executable nodes; may be attached as metadata |
| Use cases | Formatters, format-preserving refactoring, IDEs | Structural analysis, pattern matching, transformations, or input to data-flow analysis |

For example, `a+b` and `a + b` can yield **equivalent addition AST structures**, even though the text differs. Do not absolutize that “ASTs never keep comments or locations”: many libraries attach `loc`, `range`, `comments`, and `tokens` to display alerts at the corresponding line and column.

## 5. Reading Common AST Node Types

In JavaScript, the following node names appear in familiar AST systems such as ESTree or Babel (with detail differences across tools):

| Node type | Example code | Meaning for a SAST analyst |
| --- | --- | --- |
| `Identifier` | `userId` | A variable/function/property name that may need linking to a definition |
| `StringLiteral` / `Literal` | `"hello"` | Fixed string value; node name depends on parser |
| `MemberExpression` | `req.query.id` | Object property access; need to distinguish request data from trusted values |
| `CallExpression` | `db.query(sql)` | Call with arguments; may be a sensitive *sink* |
| `BinaryExpression` | `prefix + input` | Represents an operation; SQL string concatenation may be a sign needing review |
| `VariableDeclarator` | `const sql = expr` | Where an expression is assigned to a variable for later use |
| `IfStatement` | `if (!allowed) return;` | Conditional branch; structure may relate to authorization checks |
| `FunctionDeclaration` | `function getOrder() {}` | Function boundary; need to examine parameters, calls, and data passing |
| `ReturnStatement` | `return result;` | Return path from a function; sensitive data may flow out to a response |

**Compatibility note:** node names are not a universal standard across all languages. Java has AST nodes for `MethodInvocation`, Python has `Call`, JavaScript has `CallExpression` depending on the parser. Even between ESTree and Babel, literals and some extended syntax are represented differently. When reading Semgrep or CodeQL output, check the exact syntax model for the **language and tool version**.

### 5.1. AST Illustration for a Risky Call

Examine the code:

```js
const sql = "SELECT * FROM users WHERE id = " + req.query.id;
db.query(sql);
```

A **conceptual** tree can be sketched as follows:

```text
Program
├── VariableDeclaration
│   └── VariableDeclarator
│       ├── Identifier(sql)
│       └── BinaryExpression(+)
│           ├── StringLiteral("SELECT * FROM users WHERE id = ")
│           └── MemberExpression
│               ├── MemberExpression
│               │   ├── Identifier(req)
│               │   └── Identifier(query)
│               └── Identifier(id)
└── ExpressionStatement
    └── CallExpression
        ├── MemberExpression
        │   ├── Identifier(db)
        │   └── Identifier(query)
        └── Identifier(sql)
```

In the tree, we see **an addition** producing the value assigned to `sql`, and **a call** to `db.query` using the `sql` variable. However, the two `Identifier(sql)` positions do not automatically carry a data-flow link in a pure syntax tree. The tool also needs to recognize that they refer to the same variable, and that the untrusted value from `req.query.id` can reach the argument the driver interprets as a SQL statement.

If the second statement is replaced with `db.query("SELECT * FROM users WHERE id = $1", [req.query.id])`, the AST representation for `CallExpression` will have **two arguments**: a fixed SQL string containing a placeholder and a data array. How SQL syntax is constructed has changed, even though the text still contains `req.query.id`.

### 5.2. Hands-On: Inspecting AST with a JavaScript Parser

An intuitive way to learn is using `@babel/parser` in a test project with dependencies installed and actively inspecting node types. The example below **only parses a code string**, without executing the analyzed program:

```js
// inspect-ast.mjs; requires installing @babel/parser in a test environment.
import { parse } from '@babel/parser';

const source = 'const total = price + tax * quantity;';
const ast = parse(source, { sourceType: 'module' });
const declaration = ast.program.body[0].declarations[0];
const expr = declaration.init;

console.log(declaration.id.name); // total
console.log(expr.type);            // BinaryExpression
console.log(expr.operator);        // +
console.log(expr.right.type);      // BinaryExpression
console.log(expr.right.operator);  // *
```

To run in a test project with Node.js:

```bash
npm install --save-dev @babel/parser
node inspect-ast.mjs
```

On TypeScript or JSX code, the parser requires corresponding syntax plugins; if using another parser, the API and node names may change. The goal of the experiment is to **observe nested relationships**, not to use this logging snippet directly as a vulnerability detector.

## 6. How Does AST Help SAST Match Structural Patterns?

### 6.1. Structural Matching Differs from Character String Search

A syntax-based rule can express: “Find calls to the `query` property on an object where the query argument is a `BinaryExpression` using `+`”. When matching against the AST, the tool recognizes equivalent structures even if the code has line breaks or added whitespace:

```js
db.query("SELECT * FROM users WHERE id = " + req.query.id);

db
  .query(
    "SELECT * FROM users WHERE id = " + req.query.id
  );
```

Conversely, merely having the characters `db.query(...)` inside a comment or string literal does not produce the corresponding `CallExpression` node. Structural rules also distinguish the first argument from the second, and parentheses can change how expressions nest.

However, AST-only can still false-alert if concatenation only involves constant strings, or miss cases where the query is built in another function and passed via a variable. The name `query` can also be a method that **does not execute SQL**, depending on the framework.

### 6.2. Example Semgrep Rule Using Structural Patterns

A minimal Semgrep rule for **JavaScript**:

```yaml
rules:
  - id: demo-direct-sql-concatenation
    languages: [javascript]
    severity: WARNING
    message: "Inspect direct string concatenation in SQL query argument."
    pattern: $DB.query($LEFT + $RIGHT)
```

This sample targets only **`.query(...)` calls with direct addition in the argument**. Semgrep matches the pattern by syntactic structure and uses metavariables `$DB`, `$LEFT`, `$RIGHT` to bind the corresponding expressions. The rule **does not know for sure** which object is truly a DB connection and which data is untrusted. This is an **academic illustration rule**, not a complete production security rule.

Given test code:

```js
function direct(req, db) {
  // Sign requiring inspection: input data participates in building SQL.
  return db.query("SELECT * FROM users WHERE id = " + req.query.id);
}

function indirect(req, db) {
  const sql = "SELECT * FROM users WHERE id = " + req.query.id;
  return db.query(sql); // May be missed by the direct pattern above.
}

function parameterized(req, db) {
  return db.query("SELECT * FROM users WHERE id = $1", [req.query.id]);
}

function constant(db) {
  return db.query("SELECT " + "1"); // May alert despite constant data.
}
```

Expected observations:

| Function | Likelihood of matching pattern rule | Interpretation |
| --- | --- | --- |
| `direct` | Yes | Direct string concatenation in `.query()` argument; need to verify source and sink |
| `indirect` | No, for the direct pattern | Data passes through `sql` variable; needs data-flow analysis or extended rule |
| `parameterized` | No | SQL argument is a fixed string, data is in a separate parameter array |
| `constant` | Possibly yes | Pattern sees concatenation, but both operands are constants; example of an alert to dismiss via context |

Assuming the rule is saved to `demo-semgrep.yml` in a test project, you can run:

```bash
semgrep scan --config demo-semgrep.yml path/to/test-files
```

This is an illustrative invocation: paths, CLI version, and file sets must match the actual environment. When writing real rules, create a **positive/negative test suite** and verify results on the chosen Semgrep version. Simple patterns help learn ASTs, but are **insufficient to reach a SQL injection conclusion**.

### 6.3. Metavariables and Ellipses

In the Semgrep rule language, constructs like `$X` are often used as **metavariables** to match matching expressions or components, while `...` can represent a syntactic span without fixing details at supported positions. Unlike text search, metavariables bind to **a syntactic structure with positional semantic meaning**.

For example, the idea `foo($X)` focuses on a call with a specific argument; `foo(...)` can focus on a call without needing the full argument list, depending on the tool's matching engine. Do not treat `...` in a pattern as the regular expression `.*`: Semgrep rules have their own syntax and semantics.

## 7. From AST to Data Flow: Where Detection Becomes Truly Useful

A reliable SAST result usually needs to answer more questions than “is there a `.query` call?”:

1. **Source:** does the data actually originate from an attacker-controlled location such as HTTP body/query/header or external data?
2. **Propagation:** did the data pass through variable assignments, string concatenation, function returns, function parameters, transformations, or containers?
3. **Sanitizer / validation:** is there a handling step appropriate for the **exact sink type**? For example, SQL data requires parameterization or an appropriate safe query builder.
4. **Sink:** does the value actually enter a position that can affect SQL syntax, system commands, file paths, HTML responses, or authorization operations?
5. **Control/context:** can the code path execute, which roles can access it, which conditional branches guard it, and which application version is deployed?

### 7.1. AST, Symbol Resolution, CFG, and Data Flow Complement Each Other

| Representation / analysis | What does it answer? | What cannot be concluded from it alone |
| --- | --- | --- |
| **AST** | What expressions, calls, conditions, and nested structures does the code have? | Does data reach the sink on all branches or can it be attacked? |
| **Name/symbol resolution** | Which definition does each variable/function name usage refer to? | What is the variable's value on each execution path? |
| **CFG — Control-Flow Graph** | In what order can blocks/branches execute? | Whether a value is produced by untrusted input |
| **Data-flow analysis** | How can values or info propagate through assignments, parameters, and calls? | Whether that data path is truly exploitable in the live application |
| **Taint analysis** | Can values from untrusted sources reach sensitive sinks without proper handling? | Certainty of a PoC or real impact; source/sink/sanitizer models may be incomplete |

Example:

```js
function makeSql(request) {
  return "SELECT * FROM users WHERE id = " + request.query.id;
}

function getUser(req, db) {
  const statement = makeSql(req);
  return db.query(statement);
}
```

From the AST, we see `makeSql` builds a string and `getUser` calls `db.query(statement)`. But to detect that source `req` affects the query argument, the tool must track the **parameter passing relationship `req → request`**, the return value from `makeSql`, and the assignment to `statement`. A syntactic pattern looking solely at the `db.query` call will not see direct concatenation; **interprocedural data analysis** has a chance to connect the pieces.

### 7.2. When Does CFG Help?

Consider:

```js
function find(req, db) {
  if (!req.user?.canSearch) {
    throw new Error('Forbidden');
  }
  return db.query("SELECT * FROM users WHERE id = " + req.query.id);
}
```

The AST indicates an `IfStatement` followed by a `CallExpression`; the CFG helps analyze the **execution paths** corresponding to the condition. Checking `req.user?.canSearch` may restrict who reaches the query, but **does not turn SQL concatenation into safe parameterization**. The exploit path may require a certain privilege, yet the weakness still needs evaluation.

Conversely, if a branch is unreachable under program semantics or a processing step guarantees the sink receives only safe data, semantic analysis can help reduce alerts. In practice, static analysis often has to **approximate** possible paths to balance coverage, precision, and runtime.

### 7.3. Why Does Static Analysis Have False Positives and False Negatives?

Common causes:

- **Incomplete models:** the tool does not know a custom wrapper already parameterizes SQL or does not know a new framework data source.
- **Dynamic function calls:** reflection, dynamic imports, callbacks, interface dispatch, or runtime-generated code make call paths hard to infer.
- **Complex data flow:** values pass through multiple layers, queues, serialization, template engines, or unmodeled library functions.
- **Runtime conditions:** configuration, feature flags, roles, secrets, and DB values determine whether a snippet runs.
- **Approximation level:** overly broad analysis may report infeasible paths; overly narrow analysis may miss real paths.
- **Context-appropriate defenses:** HTML escaping does not replace SQL parameterization; role checks do not replace order ownership checks.

When encountering an alert, verify the **data path, conditions, execution API, and version**. A finding is a technical signal worth reviewing, **not automatically proof of an exploitable vulnerability**.

## 8. How Do Semgrep and CodeQL Use Code Representations?

### 8.1. Semgrep: Syntactic Patterns, Rules, and Taint

Semgrep enables finding code structures using patterns close to the scanned language's syntax. With suitable rules, it can recognize calls, variable assignments, conditional expressions, or code blocks regardless of whitespace and line breaks. Semgrep also supports **taint analysis** in supported configurations and languages, where rule authors declare sources, sinks, and relevant processing steps.

Three typical scenarios:

- **Syntactic pattern:** finding dangerous API calls, such as a deserialization function with unreviewed parameters.
- **Structural conditions:** combining patterns and conditions to find code calling a function in a certain form while missing an attribute/condition.
- **Taint rule:** tracking untrusted input data to a sink through assignments, calls, or transformations within the analyzer engine's capabilities.

**Do not assume every Semgrep rule has full interprocedural analysis.** Data scope, supported languages, and features can vary across rule types, versions, and execution modes. Check the rule description and the specific evidence of the finding.

### 8.2. CodeQL: Representing Code to Query Structure and Relationships

CodeQL uses language-specific *extractors* to create a **code analysis database**. Query authors use the **QL** language and CodeQL libraries to search for relationships such as **which call expression uses which argument**, **which variable references which definition**, or **which paths data can take from source to sink**. AST and data-flow libraries are layers providing different analysis capabilities.

Think of a query like this — **pseudocode, not a runnable QL query**:

```text
FROM source = HTTP_REQUEST_INPUT
     sink   = SQL_QUERY_TEXT_ARGUMENT
WHERE source CAN_FLOW_TO sink
      AND no_effective_sql_parameterization_on_this_path
REPORT source, sink, relevant_path
```

In practice, a query must use **language-specific QL APIs**, define sources/sinks/sanitizers/barriers, and apply suitable flow analysis. One hypothetical generic query cannot be used for all languages. Database creation and code extraction must also match the project; a database missing built code or failing extraction creates a **coverage gap**.

### 8.3. Comparing Roles at the Mechanism Level

| Question | Semgrep (structural rules) | CodeQL (queries with code libraries) |
| --- | --- | --- |
| Is there a specific call or expression pattern? | Often suitable; rules are written close to code syntax | Can query AST and related relationships |
| Does request data pass through multiple functions to SQL? | Requires suitable taint rule, depending on mode and support scope | Can use data-flow/taint libraries to trace when models are complete |
| Do line breaks and formatting have major impact? | No, when patterns are parsed syntactically | Queries structures over extracted code, largely format-independent |
| Does the tool inherently know the product's tenant policy? | No, requires configuration/rules and verification | No, requires policy modeling and verification |
| Can an exploitable vulnerability be concluded immediately? | Not from the finding alone | Not from the finding alone |

Important distinction: both belong to **SAST** yet have different ways of authoring rules and analyzing; you should not claim they use **the exact same AST format** or have identical data-tracing capabilities across all languages.

## 9. Relationship Between AST in SAST and DAST

SAST operates on code, syntax, and analysis representations, so it can detect certain issues **before the application runs**. DAST operates on the **behavior of the deployed application** using requests/responses, confirming differences when test data crosses real boundaries like reverse proxies, authentication, and databases.

| Testing question | AST/data-flow-based SAST | DAST (e.g., ZAP) |
| --- | --- | --- |
| Is there code building SQL via input string concatenation? | Sees suspicious expressions and data paths | Does not directly see AST or code lines; observes application responses |
| Does an endpoint actually serve an unauthenticated request? | May see routes/middleware, though runtime context may be lacking | Can send test requests in an authorized environment |
| Does the API leak customer A's data to customer B? | Can help scan for missing authorization checks | Requires testing multiple sessions/accounts and specific data; default ZAP may not cover business logic |
| Does the SAST alert apply to this staging build? | Compare commit, code paths, calls, controls | Confirms execution route and behavior under specific deployment conditions |
| Does a scan reporting no errors prove safety? | No: depends on rules, parsing, extractors, data models | No: depends on crawl scope, auth, data, and check types |

For instance, a Semgrep finding flagging SQL concatenation in `searchUsers` requires checking whether the feature is still called, whether parameterization occurs at another layer, and whether the staging version contains that code. If real doubt exists, confirm via **safe testing in an authorized environment**. With ZAP, configure the right target, scope, identities, and data; passive scans do not replace active scans, and active scans must not be run indiscriminately on production systems.

## 10. Practice Triaging AST-Based Alerts

### Scenario A: Finding a String Inside a Comment

```js
// TODO: previously had db.query("SELECT ..." + userInput), replaced.
const sql = "SELECT * FROM users WHERE id = $1";
db.query(sql, [req.query.id]);
```

**Assessment:** the reminder in the comment is not an executing call; the remaining code uses a PostgreSQL parameter in the proper position. Raw string rules can cause noise; proper syntactic rules recognize calls and distinguish comments. Verify the actual driver and parameterization mechanism if unsure.

### Scenario B: Concatenation Inside an Intermediate Variable

```js
const statement = "SELECT * FROM users WHERE id = " + req.query.id;
db.query(statement);
```

**Assessment:** a structural rule looking only for concatenation directly inside `.query(...)` may miss this. Yet by **data flow** from `req.query.id` through `statement` to `db.query`'s SQL argument, this is a pattern worth verifying. Do not classify as “safe” merely because one rule produced no finding.

### Scenario C: Constructing a Parameterized Query

```js
const statement = "SELECT * FROM users WHERE id = $1";
db.query(statement, [req.query.id]);
```

**Assessment:** `req.query.id` is in the parameter array, not concatenated into the SQL string. If an alert arises from an overly broad rule, it may be a **false positive** for this location; document the rationale and maintain input/type validation per business requirements. This **does not conclude** that other functions are safe.

### Scenario D: Authorization Check Appearing in AST

```js
app.get('/orders/:id', requireAuthenticated, async (req, res) => {
  const order = await orders.findById(req.params.id);
  return res.json(order);
});
```

**Assessment:** the AST shows the `requireAuthenticated` middleware and the `orders.findById` call, but does not state whether `findById` checks **owner, tenant, and read permission** in the data layer. Having authentication does not guarantee authorization. Read the implementation or policy and test with two accounts having different permissions. If proper authorization is found inside `findById`, a “missing authorization check” alert on the route may be a false positive. If absent, it may be a BOLA/IDOR needing remediation.

### Summary Table

| Scenario | Available evidence type | Next verification step |
| --- | --- | --- |
| A | AST distinguishes real call from comment; arguments separated | Verify driver/placeholder; close raw finding with justification |
| B | Suspicious data path through intermediate variable | Use data flow, read code, check execution path; safe testing on staging |
| C | Proper parameterization pattern at inspected SQL sink | Record rationale if rule false-alerted; maintain rule/regression tests |
| D | AST shows authentication but lacks authorization context | Review authorization at deeper layers; test API with two principals |

## 11. Bringing AST Understanding into the CI/CD Workflow

A valuable SAST workflow needs to control both **analysis coverage** and **rule quality**. Do not simply set a criterion of “Semgrep/CodeQL runs with zero alerts” while ignoring the possibility that the parser or extractor failed to read part of the code.

```text
Specific pull request / commit
  ├─ Check file list, languages, generated code, and scan config
  ├─ Parse / extract / build analysis database (if required by tool)
  │    └─ On error: report incomplete analysis status, do not treat as PASS
  ├─ Semgrep: structural rules and appropriate taint rules
  ├─ CodeQL: language-appropriate AST, data-flow/taint queries
  ├─ Triage new findings by source, sink, flow, and controls
  └─ Fix code, add regression tests for confirmed vulnerabilities
                   │
                   ▼
Deploy same commit to authorized staging
  ├─ Context-aware API tests (e.g., two users for BOLA)
  └─ ZAP passive/active per approved scope and synthetic data
                   │
                   ▼
Aggregate findings, release decision, and archive evidence
```

### 11.1. Test Suite for the SAST Rule Itself

When adding an AST pattern-matching rule, create a minimal test suite including:

| Test group | Sample code | Expectation for illustrative direct-concatenation rule |
| --- | --- | --- |
| Positive | `db.query("SELECT " + req.query.id)` | Produces finding for human verification |
| Syntactic negative | `db.query("SELECT * FROM t WHERE id = $1", [req.query.id])` | No finding from this rule |
| Typical false positive | `db.query("SELECT " + "1")` | Sample rule may alert; needs refinement or triage |
| Typical miss | `const sql = "SELECT " + req.query.id; db.query(sql)` | Sample rule misses; needs supplemental rule/data flow |
| Non-executable code | `// db.query("SELECT " + value)` | No finding from AST matching |
| Formatting variation | `db.query(\n  "SELECT " + req.query.id\n)` | Same structure and expected to match |

Not all of the above need to become **application vulnerability regression tests**: these examples primarily test **rule behavior**. Only after confirming a real vulnerability should you add application tests covering **inputs, expected behavior, and consequences**.

### 11.2. Information to Retain with a Finding

```text
Rule ID: demo-direct-sql-concatenation
Engine / version / ruleset: specific Semgrep or CodeQL version
Commit / language / path / line: where detected in scanned code
Evidence: AST pattern or data-flow path cited by tool
Source / sink / sanitizer: specify when used by analysis
Reachability / runtime context: verified or missing
Disposition: confirmed / suspected / false positive / not applicable
Remediation: root-cause fix, owner, commit, and regression test
Re-scan / runtime verification: rescan results and DAST/API test if needed
```

If the scanner **cannot parse code**, record it as a coverage or analysis error, not as zero findings. When suppressed/ignored, record specific scope and rationale; do not disable an entire rule project-wide because of one false alert.

## 12. Common Misconceptions About AST and SAST

| Misconception | Accurate understanding |
| --- | --- |
| “AST is an advanced regex.” | AST is a **syntactic structural representation**; regex processes text by character patterns and cannot naturally represent general nested syntax. |
| “Seeing `db.query` in AST means SQL injection.” | Need to inspect **input data, query construction, parameterization, execution path, and context**. |
| “AST always contains runtime variable values.” | AST represents code; semantic/data-flow analysis is needed and still has limits against actual runtime behavior. |
| “SAST reporting no errors means the app is safe.” | Rules, languages, versions, parsers, extractors, and scanned code determine coverage. |
| “CodeQL and Semgrep share the same AST.” | Each tool has its own parsers, code representations, libraries, and rules; do not infer capabilities from the name AST. |
| “DAST reads the AST to confirm findings.” | DAST observes **requests/responses and live application behavior**, without needing AST access. |
| “Having auth middleware eliminates broken access control.” | Identity authentication does not replace **authorization on every action and object**. |
| “False alerts mean we must delete the whole rule.” | First verify evidence, scope suppressions, or improve rules and tests. |

## 13. Practical Exercises

### Exercise 1. Manually Draw an AST

Given JavaScript code:

```js
const result = (base + fee) * count;
```

**Prompt:** state the operator at the root of the initializer expression, its two child branches, and why it differs from the tree for `base + fee * count`.

**Reference answer:** root is `BinaryExpression(*)`; left branch is `BinaryExpression(+)` with `base`, `fee`; right branch is `Identifier(count)`. For `base + fee * count`, root is `+` and right branch is `*` due to operator precedence. Parentheses change the operation structure.

### Exercise 2. Choose the Appropriate Analysis Type

Given code:

```js
function makeCommand(req) {
  return req.query.file;
}

function run(req, executor) {
  const input = makeCommand(req);
  return executor.runFile(input);
}
```

**Question:** what does a standalone AST know? If `runFile` uses a sensitive file path, what additional steps are needed to investigate path traversal or out-of-scope file access risks?

**Reference answer:** AST shows there are functions, calls, the variable `input`, and the property source `req.query.file`. You need to resolve function/variable bindings and trace data flow from request through `makeCommand` to `runFile`; then inspect the **actual semantics of `runFile`**, path normalization, allowed-directory checks, and application privileges. Do not conclude path traversal solely from function names or the presence of `req.query.file`.

### Exercise 3. Design Three Tests for a Semgrep Rule

**Prompt:** propose one case that must alert, one case that should not alert, and one case proving a simple AST rule can miss risk.

**Reference answer:** `db.query("SELECT " + req.query.id)` should match the direct-concatenation rule; `db.query("SELECT ... $1", [req.query.id])` has no concatenation in the SQL argument so it should not match; `const sql = "SELECT " + req.query.id; db.query(sql)` illustrates risk via an intermediate variable that a call-site pattern rule may miss. For the third case, use taint rules or data-flow analysis for further inspection.

## 14. Checklist When Reading a Syntax-Based SAST Result

- [ ] Were the file, language, version, and parser/extractor analyzed successfully?
- [ ] Does the finding refer to the right **node type** and **code path** rather than an accidental string match?
- [ ] Does the rule pattern account sufficiently for **arguments, operations, execution order**, and nested structures?
- [ ] Is the data source truly untrusted and **controlled by which actor**?
- [ ] Is the sink actually sensitive in the specific framework/driver?
- [ ] Does the value pass through variables, functions, control branches, or libraries ignored by the current rule?
- [ ] Is the data handling valid for the **exact context** (SQL, HTML, command, path, authorization)?
- [ ] Is the code deployed and on an execution path related to assets needing protection?
- [ ] Have **suspicious pattern**, **confirmed vulnerability**, and **runtime exploitability** been distinguished?
- [ ] Are there positive, negative, false-positive, and false-negative tests for the rule?
- [ ] Have issues needing runtime verification been included in API tests or ZAP in an authorized environment?
- [ ] Are conclusions and suppressions (if any) tied to evidence, an owner, and a re-check date?

**Key takeaway:** parsers convert tokens into **structure**, AST helps SAST understand which expressions and calls code contains, while semantic analysis, CFG, and data flow help trace how values move through the program. Semgrep and CodeQL use these mechanisms differently to produce findings; ZAP and API testing provide complementary evidence from the running application. Understanding each analysis layer is the foundation for **writing useful rules, reading results accurately, and reducing false alerts** in DevSecOps.
