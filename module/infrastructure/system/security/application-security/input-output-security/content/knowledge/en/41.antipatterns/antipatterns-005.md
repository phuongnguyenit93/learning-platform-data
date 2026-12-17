# Concatenating SQL, Shell Commands, or Template Sources

## Objective

Concatenating untrusted data into SQL, shell commands, or template source code is an anti-pattern because the application mixes **data** with **syntax executed by an interpreter**. When input can alter the structure of a statement, query, or template, the application can perform unintended operations: SQL injection, command injection, argument/option injection, or server-side template injection (SSTI).

What these bugs share is a broken boundary between code and data. A string that looks harmless in the UI can be interpreted by a parser as a SQL operator, shell token, option name, or template expression. Filtering a few characters, escaping manually, or checking with regex is rarely sufficient because each language has its own grammar, quoting rules, encoding, and parsing behavior.

The safe design keeps statements or templates fixed, passes data through dedicated binding/parameter mechanisms, invokes processes via APIs with separated executable and arguments, and renders templates with data variables handled for the right context. When part of the structure must vary dynamically—such as column names, sort directions, or subcommands—select from an application-controlled allowlist. Never treat parameterization as a substitute for authorization, validation, or privilege restrictions.

After completing this lesson, learners can:

1. Explain why concatenating data into SQL, shell commands, or template sources creates injection vulnerabilities.
2. Distinguish SQL parameter binding from manual string concatenation or escaping.
3. Use parameterized queries and allowlists for dynamic SQL identifiers or structures.
4. Invoke processes using separated executable and arguments instead of concatenating command strings.
5. Recognize argument injection, option injection, path risks, and environment risks even without a shell.
6. Separate fixed template sources from render data and control user-authored template features.
7. Determine when output encoding, sanitization, validation, or canonicalization is required.
8. Review call sites, write regression tests, and restrict permissions of databases, processes, and template engines.

## 1. Why Concatenation Breaks the Code/Data Boundary

### 1.1. Parsers Analyze Syntax Without Knowing Application Intent

SQL engines, shells, and template engines each have their own parser. When an application builds a complete string and hands that string to the parser, the parser separates syntax from data according to the language's grammar, not the developer's intent.

High-level view:

~~~text
Static program structure + untrusted value
                 |
                 v
          String concatenation
                 |
                 v
       Parser receives one source string
                 |
                 v
     Data may change the parsed structure
~~~

When values are passed via parameter binding or true data APIs, the parser receives a fixed structure and receives data over a separate channel. Data is not reinterpreted as statement syntax.

### 1.2. Three Surfaces with Different Grammars

| Surface | Syntax to protect | Appropriate data channel |
|---|---|---|
| SQL | Keywords, operators, expressions, identifiers, clauses | Bound parameters; identifier allowlists |
| Shell/process | Command tokens, options, arguments, redirection, pipelines | Fixed executable and argument array; avoid invoking a shell when unnecessary |
| Template source | Directives, expressions, helpers, includes, evaluation | Fixed template and context data; restricted DSL if users author templates |

One technique cannot cover all three. SQL parameters do not protect a shell. A shell argument array does not automatically prevent a child program from interpreting a value as an option. HTML encoding does not make a template source safe.

### 1.3. Validation and Escaping Do Not Fix a Flawed Design

Common but insufficient approaches:

- Stripping quotes or semicolons with regex.
- Blocking only a few keywords such as SELECT, UNION, or DROP.
- Hand-escaping based on one example and reusing it across multiple contexts.
- Using shell quoting while still concatenating a command string.
- Checking that a template string contains only certain characters and compiling it as source.
- Using one generic sanitize function for SQL, shell, and HTML.

Parsers can have different syntax, encodings, or interpretations than the filter. An input may also be decoded or normalized after the check. Prefer API-level separation of code and data; validation serves as an additional layer enforcing schemas and business rules.

## 2. SQL: Do Not Concatenate Input into Queries

### 2.1. Anti-pattern: Concatenating Values into SQL Source

Illustrative unsafe pattern:

~~~javascript
const sql =
  "SELECT id, email FROM users WHERE email = '" +
  emailFromRequest +
  "'";

const rows = await db.query(sql);
~~~

`emailFromRequest` becomes part of the SQL source. If the value changes how the parser interprets the string, expression, or rest of the statement, the query may execute logic different from what was intended.

Do not fix this by stripping quotes or blocking a keyword list. The right approach is letting the driver transmit values via parameter binding.

### 2.2. Using Parameterized Queries

Example with placeholder API:

~~~javascript
const sql = "SELECT id, email FROM users WHERE email = ?";
const rows = await db.query(sql, [emailFromRequest]);
~~~

Or named parameter API:

~~~javascript
const sql = "SELECT id, email FROM users WHERE email = :email";
const rows = await db.query(sql, { email: emailFromRequest });
~~~

Python example:

~~~python
cursor.execute(
    "SELECT id, email FROM users WHERE email = %s",
    (email_from_request,)
)
~~~

.NET example:

~~~csharp
using var command = new SqlCommand(
    "SELECT id, email FROM users WHERE email = @email",
    connection
);
command.Parameters.Add("@email", SqlDbType.NVarChar, 320).Value = email;
~~~

Placeholder syntax depends on the driver/database. Always use the official parameter binding API; never replace placeholders yourself with string formatting. Check documentation to confirm parameters are bound as values rather than merely interpolated into query text.

### 2.3. Parameter Binding Protects Values, Not Schema Validation

Parameter binding prevents values from being parsed as SQL syntax, but it does not guarantee data is valid in business terms. The application still needs to:

- Validate data type, length, and value range.
- Verify the user is authorized to read or modify the record.
- Use appropriate transactions and constraints.
- Limit returned row counts and query execution time.
- Avoid returning raw database errors to the client.
- Avoid logging sensitive parameters.

For instance, an account ID may be safely bound yet the user still has no permission to access that account. Authorization must be checked independently.

### 2.4. Identifiers Are Not Value Parameters

Most drivers only allow binding values, not table names, column names, keywords, or sort directions. This is where developers often revert to string concatenation.

Do not do this:

~~~javascript
const sql =
  "SELECT id, name FROM products ORDER BY " +
  request.query.sort;
~~~

Instead, map external choices to fixed, application-controlled identifiers:

~~~javascript
const sortColumns = {
  name: "name",
  created: "created_at",
  price: "price"
};

const sortColumn = sortColumns[request.query.sort] ?? "created_at";
const direction = request.query.direction === "asc" ? "ASC" : "DESC";

const sql =
  "SELECT id, name, price FROM products ORDER BY " +
  sortColumn + " " + direction;

const rows = await db.query(sql);
~~~

In this example, the identifier and direction can only take values from fixed branches. If dynamic table or schema names are used, map them from a corresponding allowlist as well. Never place raw input into an identifier.

Some databases offer identifier-quoting APIs. Quoting keeps identifiers syntactically valid, but it does not establish a business allowlist; you must still determine which identifiers the user is permitted to select.

### 2.5. Dynamic Query Builders Still Require Review

ORMs or query builders generally support parameterization, but that does not mean every API is safe. Check:

- Raw SQL, literal, fragment, or expression APIs.
- APIs accepting column/table names.
- Order/group/join expressions.
- Stored procedures constructing dynamic SQL internally.
- Client-supplied filter objects.
- Search features allowing expressions or operators.
- Query logging and error reporting.

Do not pass an entire client filter object into an ORM if it can dictate fields, operators, relations, or expressions outside an allowlist. Define a server-side schema and map valid fields/operators.

### 2.6. Stored Procedures Are Not Automatically Immune to SQL Injection

A stored procedure can be safe if it uses parameter binding internally. If the procedure concatenates parameters into dynamic SQL and executes it, the risk remains.

Review procedure sources and database helpers:

- Does dynamic SQL use parameter binding?
- Are dynamic identifiers properly allowlisted and quoted?
- Are execution privileges minimal?
- Can the procedure access tables or schemas beyond its need?
- Do errors or results leak data?

### 2.7. Safe SQL Injection Testing

Use a test database with fixture data. Verify:

- Values with quotes, Unicode, and delimiter characters are still handled as single values.
- Query structure does not change based on input.
- Filters, sorting, and pagination accept only permitted fields/operators.
- Identifiers outside the allowlist are rejected or mapped to defaults.
- Records belonging to other users/tenants cannot be accessed merely by changing an ID.
- Error responses do not contain SQL source, schemas, or credentials.
- Regression tests confirm accurate results and no unintended side effects.

There is no need to run destructive statements to prove a vulnerability. Use fixtures and inspect queries/results in a test environment.

## 3. Shell Commands: Do Not Concatenate Command Strings

### 3.1. Anti-pattern: Passing a String to a Shell

Unsafe example:

~~~javascript
const command =
  "convert " + uploadedFilePath + " -resize " + requestedSize + " output.png";

exec(command);
~~~

If an `exec` API passes the string through a shell, characters significant to the shell can alter tokenization, redirection, pipelines, or the invoked command. Risk also depends on the shell, OS, quoting, and encoding.

Do not fix this by stripping semicolons or pipe characters. Shell grammar is complex and varies across POSIX shells, CMD, PowerShell, and batch files.

### 3.2. Use Process APIs with Separated Executable and Arguments

Node.js example:

~~~javascript
import { execFile } from "node:child_process";

execFile(
  "/usr/bin/convert",
  [inputPath, "-resize", validatedSize, outputPath],
  {
    shell: false,
    timeout: 5000,
    windowsHide: true
  },
  (error, stdout, stderr) => {
    if (error) {
      handleProcessFailure(error);
      return;
    }
    handleSuccess(stdout);
  }
);
~~~

Python example:

~~~python
import subprocess

result = subprocess.run(
    ["/usr/bin/convert", input_path, "-resize", validated_size, output_path],
    shell=False,
    check=True,
    capture_output=True,
    text=True,
    timeout=5
)
~~~

.NET example:

~~~csharp
var start = new ProcessStartInfo
{
    FileName = "/usr/bin/convert",
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true
};

start.ArgumentList.Add(inputPath);
start.ArgumentList.Add("-resize");
start.ArgumentList.Add(validatedSize);
start.ArgumentList.Add(outputPath);

using var process = Process.Start(start);
~~~

These examples need executable paths, options, and APIs adjusted to the OS, library, and product. The key point is a fixed executable, arguments passed as separate elements, and shell disabled.

### 3.3. Argument Arrays Prevent Shell Parsing but Do Not Eliminate All Injection

When no shell is invoked, metacharacters like semicolons or pipes are typically passed as data within a single argument. Nevertheless, the target program still has its own parser and grammar. A value can be interpreted as:

- An option or flag.
- A special filename.
- A subcommand.
- An expression or filter language.
- A URL or resource reference.
- A tool-specific pattern.
- A child application's own script or template.

This is commonly called argument injection or option injection. Never conclude code is safe solely because `shell: false` or `shell=False` is set.

### 3.4. Preventing Option Injection

If an input is a filename starting with a dash, a program may interpret it as an option. Controls:

- Use server-generated absolute paths or verified paths.
- Place input after the end-of-options marker if supported by the program.
- Verify the program's documentation on how it handles end-of-options markers.
- Never let users pick arbitrary executables or options.
- Map modes/formats/operations to fixed enums.
- Use library APIs instead of subprocesses whenever possible.

The end-of-options marker is not a universal rule, and some tools do not support it. Confirm the semantics of each executable. If unsupported, use a server-controlled working directory and server-generated filenames alongside a format allowlist.

### 3.5. Controlling Executables and Options

Do not take command names from requests. Use a fixed mapping:

~~~javascript
const operations = {
  thumbnail: {
    executable: "/usr/bin/convert",
    fixedArgs: ["-strip"]
  },
  metadata: {
    executable: "/usr/bin/exiftool",
    fixedArgs: ["-json"]
  }
};

const operation = operations[request.body.operation];
if (!operation) {
  throw new Error("Unsupported operation");
}
~~~

Then build the argument list from `fixedArgs` and validated values. Do not allow users to supply an entire option string or an unbounded list of arguments.

For executables that have plugins, delegates, config files, or environment variables controlling behavior, review those mechanisms as well. A fixed executable can still load untrusted plugins or configs if its execution environment is uncontrolled.

### 3.6. Controlling Paths and Filesystem Access

Path inputs must be treated as untrusted data. Check:

- Path traversal and absolute paths.
- Separator differences between Windows and POSIX.
- Drive letters, UNC paths, and device paths on Windows.
- Symlinks or junctions.
- Race conditions between checking and opening files.
- File modifications after validation.
- Read/write access outside the working directory.
- Duplicate filenames or collisions.
- Paths generated by the child process.

Prefer server-side object IDs mapped to files inside a dedicated directory. If path canonicalization is required, resolve against the filesystem and verify it stays within the permitted root; do not merely compare string prefixes. In threat models involving symlinks/races, use safe file-opening APIs and handle-based access if supported by the platform.

### 3.7. Controlling Environment and Process Lifecycle

Child processes run with the application's privileges unless restricted. Review:

- Absolute executable paths, avoiding reliance on client-influenced PATH.
- Minimal environment variables, stripping unnecessary secrets.
- Dedicated working directory with minimal permissions.
- Low-privilege user/service account.
- Timeouts and cancellation.
- CPU, memory, file size, and output limits.
- Process tree termination on timeout.
- Concurrency limits on child processes.
- Bounded and redacted stdout/stderr.
- Never log raw command arguments containing secrets.
- Deny network or unneeded filesystem access via sandboxing where possible.

Do not set a timeout solely on the parent process if child processes can keep running. Verify how the runtime terminates the process tree on the target OS.

### 3.8. When Should Shells Be Avoided Entirely?

Prefer library APIs or runtime APIs whenever the task can be performed directly:

- Use an image library instead of the `convert` command.
- Use filesystem APIs instead of copy/move/delete commands.
- Use a database driver instead of a command-line client.
- Use an HTTP client instead of `curl`/`wget`.
- Use an archive API with an extraction policy instead of a generic `unzip` command.
- Use a crypto library instead of calling `openssl` via a shell when a separate process is unnecessary.

Libraries still require reviewing parsers, resource limits, and dependencies; however, avoiding shells removes a layer of complex grammar and quoting.

## 4. Template Sources: Do Not Compile User Data as Code

### 4.1. Separating Templates from Render Data

Template engines typically support expressions, directives, helpers, includes, and logic. Template source is code written in the engine's grammar; template data consists of values passed into placeholders.

Safe pattern:

~~~javascript
const template = "<p>Hello, {{ displayName }}</p>";
const html = render(template, {
  displayName: untrustedDisplayName
});
~~~

The template source is fixed, while `displayName` is data. The engine must auto-escape for the HTML context and `displayName` must not be marked as trusted HTML.

Dangerous pattern:

~~~javascript
const templateSource =
  "<p>Hello, " + untrustedDisplayName + "</p>";

const html = compile(templateSource)({});
~~~

Here, input is concatenated into the template source prior to compilation. If the engine supports expression or directive syntax, data can become template structure.

### 4.2. Server-Side Template Injection (SSTI)

SSTI occurs when untrusted data is interpreted as template source. Impact depends on the engine, configuration, exposed helpers, and process privileges. Some engines only permit simple expressions; others may access objects, helpers, or broader capabilities.

Never test payloads that attempt to read files, environment variables, secrets, or execute commands on live systems. In a test environment, use harmless markers to determine whether data is compiled/evaluated as source.

### 4.3. Use Fixed Templates and Context Data

Design:

- Template sources reside in controlled code/repositories or a template registry.
- User input is passed strictly as data variables.
- Auto-escaping is enabled by default.
- Never use raw/safe HTML helpers for untrusted data.
- Never allow data to determine template paths, include names, or helpers.
- Never recompile templates per request from user content.
- Never disable escaping to fix display bugs without reviewing context.

Example:

~~~javascript
const template = loadApprovedTemplate("welcome-email");
const html = render(template, {
  recipientName: validatedName,
  message: untrustedMessage
});
~~~

`loadApprovedTemplate` only looks up administrator-approved templates. Never take a template name directly from a request to read arbitrary files.

### 4.4. When the Product Needs User-Authored Templates

Some products allow tenants to author email, report, or document templates. In such cases, do not compile content with a general-purpose template engine running with application privileges.

Design a restricted template language:

- Allow only predefined placeholders.
- Disallow arbitrary function calls.
- Disallow traversing unapproved object graphs or properties.
- Disallow arbitrary file includes or module imports.
- Disallow filesystem, network, environment, or process access.
- Limit placeholder count, nesting depth, and render time.
- Escape output for the final context.
- Separate authoring, review, and publishing permissions.
- Version templates and maintain an audit trail.
- Render inside a sandbox or dedicated low-privilege service when needed.

If user-authored templates need logic, use a DSL with a small grammar and bounded evaluator instead of enabling a full programming language.

### 4.5. Template Escaping Is Not a Complete HTML Policy

Auto-escaping typically protects certain HTML contexts such as text and attributes, but it does not automatically solve:

- JavaScript strings or inline scripts.
- CSS blocks/styles.
- URL schemes and destinations.
- Raw HTML helpers.
- HTML fragments mishandled by a sanitizer.
- Template output placed into another context after rendering.

Review the output context of every placeholder. If rich HTML is required, use a dedicated allowlist-based sanitizer. If only text is needed, let the template engine escape it and do not mark the value as safe.

### 4.6. Controlling Template Paths and Includes

Template names, paths, and include targets are also structural inputs. Do not concatenate a template name from a request into a filesystem path or include directive.

Use a fixed mapping:

~~~javascript
const templates = {
  receipt: "receipt-v2",
  welcome: "welcome-v3",
  summary: "summary-v1"
};

const selected = templates[request.body.templateType];
if (!selected) {
  throw new Error("Unsupported template");
}
~~~

If template inheritance or includes exist, references must belong to an approved registry. Never allow user-authored templates to include internal templates containing secrets or privileged helpers.

## 5. Distinguishing Injection Controls from Other Data Controls

| Control | Role | Does not replace |
|---|---|---|
| Validation | Checks type, value range, and business rules | Parameter binding or safe APIs |
| Canonicalization | Normalizes representation before policy comparison | Authorization or context encoding |
| Parameter binding | Keeps SQL values separate from SQL syntax | Identifier allowlists and authorization |
| Argument array | Keeps arguments separate from shell tokenization | Option allowlists, path policies, and process sandboxes |
| Output encoding | Safely represents data in an output context | SQL binding or shell safety |
| Sanitization | Permits only policy-approved rich content structures | Context-wide encoders or parser hardening |
| Parser hardening | Bounds how input is parsed and resources consumed | Business validation or authorization |

No single sanitization step makes data safe across every sink. Identify the final parser or interpreter and choose the corresponding mechanism.

## 6. Anti-patterns and Alternatives

### 6.1. SQL

| Anti-pattern | Alternative |
|---|---|
| Concatenating request values into queries | Parameterized queries |
| Formatting strings to build SQL | Driver binding APIs |
| Using input as column/table names | Map from an allowlist |
| Concatenating sort direction from client | `ASC`/`DESC` enum |
| Passing arbitrary filter objects into ORM | Server-side schema and operator allowlist |
| Stored procedures concatenating dynamic SQL | Parameter binding inside the procedure |

### 6.2. Shell/Process

| Anti-pattern | Alternative |
|---|---|
| `exec` with input-concatenated strings | Process API with separated executable and `argv` |
| Enabling shell for convenient quoting | `shell: false` or equivalent API |
| Taking command names from requests | Fixed executable registry |
| Taking raw option strings | Option enum and argument builder |
| Accepting arbitrary absolute paths | Server-generated object IDs/paths |
| Only stripping metacharacters | Avoid shells; validate arguments per tool |
| Setting timeout only on parent process | Manage process trees and quotas |

### 6.3. Templates

| Anti-pattern | Alternative |
|---|---|
| Concatenating user input into template source | Fixed templates and data binding |
| Compiling user content as source | Restricted DSL or placeholder-only engine |
| Disabling auto-escaping | Enable auto-escaping and review contexts |
| Using raw HTML helpers for input | Text binding or allowlist sanitizer |
| Concatenating template paths from requests | Template registry |
| Allowing templates arbitrary helper/file/network access | Capability allowlist and sandbox |

## 7. Code Review and Finding Call Sites

### 7.1. Locating SQL Construction

Review patterns:

- String concatenation or interpolation in queries.
- ORM raw query/literal/fragment APIs.
- Dynamic tables, columns, ordering, grouping, and filters.
- Stored procedures with dynamic SQL.
- Search/filter endpoints accepting fields or operators from clients.
- Error/log paths recording SQL and parameters.

Do not search only for the `SELECT` keyword. Queries can be built inside repositories, helpers, query builders, or other abstractions.

### 7.2. Locating Process Invocations

Review:

- `exec`, shell invocations, command runners, or similar APIs.
- `ProcessStartInfo`, `subprocess`, `child_process`, and internal wrappers.
- `shell=true` or `UseShellExecute`.
- Executable names and arguments originating from input.
- `PATH`, `cwd`, and environment variables.
- Temp files, archive extraction, and output paths.
- `stdout`/`stderr`, timeouts, and process trees.
- Batch files, PowerShell scripts, and platform-specific invocations.

Evaluate commands invoked indirectly via wrappers or plugins as well.

### 7.3. Locating Template Compilation and Raw Rendering

Review:

- Compile/render APIs accepting source strings.
- Templates loaded from databases or uploads.
- User-controlled template names/paths/includes.
- Raw HTML or safe/trusted wrappers.
- Disabled auto-escaping.
- Dynamic helpers or expression evaluation.
- Client-side template compilers.
- Email/PDF/report rendering.
- Error templates and preview routes.

A template compiled at startup can still be unsafe if its source comes from a database that users can edit.

### 7.4. Reviewing Full Data Flows

For every potential finding, document:

1. Who controls the source.
2. What validation/canonicalization was applied.
3. Where the query, command, or template source is constructed.
4. Which parser/interpreter actually receives the data.
5. What privileges that parser/process holds.
6. What output or side effects could occur.
7. The fix and tests proving code and data are separated.

Do not draw conclusions from a single concatenation line if the values are constants or the API has a different contract. Conversely, do not ignore a risk simply because a variable is named `safe` or `sanitized`.

## 8. Security Testing and Regression

### 8.1. Testing SQL

Use a test database with fixtures and least privilege:

- Inputs containing quotes and delimiters are stored/queried as data.
- Query results include only matching records.
- Filters/sorting accept only keys in the allowlist.
- Wrong-type or oversized parameters are rejected.
- No query structure changes based on input.
- No access to records belonging to other tenants or outside authorization.
- Raw passwords, tokens, or sensitive parameters are not logged.

### 8.2. Testing Process Invocations

In the test harness, replace the real executable with a fixture program that simply records `argv`, environment, and working directory:

- Each input appears in exactly one argument.
- No unexpected shell process is spawned.
- Invalid options are rejected.
- Filenames containing spaces or Unicode are passed intact.
- Names starting with a dash are not interpreted as out-of-policy options.
- Paths outside the permitted root are rejected.
- Timeouts terminate the entire process tree.
- `stdout`/`stderr` are bounded and free of secrets.
- The executable cannot be swapped via input.

Never use real commands that delete files, modify data, or access the network to test for injection.

### 8.3. Testing Templates

In an isolated fixture:

- User values render as data, never as directives.
- HTML text/attributes are escaped per context.
- Raw HTML is accepted only via an approved sanitizer policy.
- Template names cannot access files outside the registry.
- User-authored DSLs cannot call helpers outside the allowlist.
- Rendering has time, depth, and output size limits.
- Template errors do not expose environment variables or secrets.
- Regression tests confirm markers appear strictly as text.

Never use test templates to read system files, environment variables, or execute commands.

### 8.4. Platform-Specific Testing

Shell and process APIs behave differently between Linux/macOS and Windows. Test on the actual runtime:

- POSIX argument handling.
- Windows process command-line serialization.
- CMD, PowerShell, and batch files if invoked.
- Encoding and Unicode paths.
- Path separators, drive letters, and UNC paths.
- Executable lookup and `PATH` behavior.

Prefer APIs that do not invoke a shell to minimize differences, while still testing the target program's argument semantics.

## 9. Defense in Depth

### 9.1. Least Privilege

Database accounts should hold only the permissions needed for their function. Worker processes should run under dedicated service accounts without administrative privileges. Template renderers should not have access to secrets or the network unless required.

### 9.2. Isolation and Resource Limits

- Separate file-processing workers from web processes.
- Limit CPU, memory, file descriptors, and execution time.
- Use dedicated temporary directories, quotas, and cleanup.
- Block network egress when unnecessary.
- Enforce database statement timeouts and connection pool limits.
- Limit template recursion, output size, and execution time.
- Terminate the process tree when a request is canceled or times out.

### 9.3. Error Handling and Logging

Do not return raw SQL errors, command lines, or template stack traces to clients. Log structured events with error codes, request IDs, and operation names. Redact credentials, tokens, sensitive query parameters, and unnecessary process output.

Do not log full command arguments or SQL parameters if they contain personal data or secrets.

## 10. Example Safe Architecture

~~~text
Untrusted request
      |
      v
Schema validation + authorization
      |
      +-------------------+-------------------+
      |                   |                   |
      v                   v                   v
SQL data values       Process input       Template data
      |                   |                   |
      v                   v                   v
Bound parameters      Fixed executable     Fixed template
+ identifier map      + argv allowlist     + auto-escaping
      |                   |                   |
      v                   v                   v
Database             Restricted worker     Renderer
      |                   |                   |
      +-------------------+-------------------+
                          |
                          v
              Context-specific output handling
                          |
                          v
                    Response / result
~~~

Additional control layers:

- Database authorization and tenant isolation.
- Process sandboxing, timeouts, quotas, and minimal environment.
- Template capability allowlists, versioning, and review.
- Structured logging, redaction, and auditing.
- Regression tests at every trust boundary.

## 11. Common Mistakes

- **Concatenating SQL and escaping quotes:** error-prone across dialects, encodings, and contexts; use parameter binding.
- **Parameterizing identifiers:** many drivers do not bind table/column names as values; use identifier allowlists.
- **Assuming ORMs are always safe:** raw queries, expressions, and dynamic fields can still concatenate source.
- **Assuming stored procedures are immune to injection:** internal dynamic SQL can still concatenate strings.
- **Manual shell quoting:** varies by shell and platform; avoid shells.
- **Assuming `argv` arrays solve everything:** target tools still have option and expression parsers.
- **Using end-of-options markers universally:** use only when the executable supports them and semantics are verified.
- **Validating paths only by prefix string:** symlinks, canonicalization, and races can defeat prefix checks.
- **Using `PATH` to locate executables:** environment variables can swap the executed binary.
- **Concatenating input into templates then compiling:** turns data into source and causes SSTI.
- **Disabling auto-escaping:** can turn placeholders into active HTML/JavaScript.
- **Treating a template sandbox as sufficient:** capability allowlists and resource limits are also needed.
- **Using an HTML encoder for SQL or shell:** each interpreter has its own grammar and protective APIs.
- **Testing only blocked strings:** you must verify the parser receives data separately with no side effects.
- **Running destructive tests:** unnecessary to prove injection and risks damaging data.
- **Ignoring process/database privileges:** injection impact scales with the component's privileges.
- **Not testing on the target platform:** process behavior differs between POSIX and Windows.

## 12. Review Checklist

Before approving code that builds SQL, processes, or templates, confirm:

- [ ] SQL values are bound via driver APIs; input is never formatted or concatenated into query source.
- [ ] Dynamic identifiers, sort directions, tables, and columns are mapped from allowlists.
- [ ] ORMs, raw queries, stored procedures, and query builders have been reviewed.
- [ ] Authorization and tenant scope are checked independently of parameter binding.
- [ ] Executables are fixed via trusted paths; command names are never taken from requests.
- [ ] Process APIs pass `argv` separately and do not enable a shell unless strictly necessary.
- [ ] Options, subcommands, formats, and modes are allowlisted.
- [ ] Argument injection and option injection are evaluated for the target tool.
- [ ] Paths are verified against filesystem, root, symlink, and race policies.
- [ ] Environment, `PATH`, `cwd`, process privileges, and network access are restricted.
- [ ] Timeouts, process trees, CPU, memory, and output size are bounded.
- [ ] Template sources live in controlled registries/repositories.
- [ ] User input is passed strictly via data binding, never compiled as source.
- [ ] Auto-escaping is enabled; raw HTML goes only through a policy-compliant sanitizer.
- [ ] Template names/includes/helpers and user-authored DSLs enforce allowlists/capability limits.
- [ ] Output is encoded for the actual HTML, URL, JavaScript, or CSS context.
- [ ] Errors and logs do not expose queries, commands, secrets, or sensitive raw inputs.
- [ ] Regression tests exist for SQL binding, `argv` boundaries, and template data binding.
- [ ] Tests use safe fixtures with no destructive side effects.
- [ ] Databases, process workers, and renderers run with least privilege.

Concatenating SQL, shell commands, or template sources turns untrusted data into syntax that parsers can execute. Keep SQL structure fixed and bind values; use allowlists for identifiers. Invoke processes with fixed executables and separate arguments while controlling the target tool's options, paths, environment, and privileges. Keep template sources governed and pass inputs via data binding with context-appropriate escaping. When dynamic structure is required, use mappings or bounded DSLs. Finally, test code/data boundaries and minimize privileges of databases, processes, and renderers so a single bug cannot escalate into a full-system compromise.
