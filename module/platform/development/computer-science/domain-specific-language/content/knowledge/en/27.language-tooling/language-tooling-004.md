# REPL

REPL stands for **Read-Eval-Print Loop**: read input, evaluate or execute it, print the result, and repeat. It is an interactive tool that lets users enter individual expressions, commands, or code snippets and receive immediate feedback without creating a full file and running the entire build process. For a Domain-Specific Language (DSL), a REPL makes it easy to quickly test syntax, inspect values, explore the domain model, run queries, or interact with a simulated environment.

A good REPL is more than a loop reading strings and calling a parser. It must manage sessions, state, and name scopes, recognize incomplete input, display clear diagnostics, support history and command completion, and control side effects during evaluation. If the DSL can alter configurations, create resources, or call external services, the REPL must also distinguish experimental operations from actions with real-world impact.

## 1. What is a REPL?

A REPL repeatedly executes four steps:

1. **Read:** read an expression or command from the user.
2. **Eval:** parse, validate, and evaluate the input within an environment.
3. **Print:** display the result, diagnostics, or status information.
4. **Loop:** wait for the next input until the user exits or the session terminates.

~~~mermaid
flowchart TD
    A[Prompt] --> B[Read input]
    B --> C{Input complete?}
    C -->|No| D[Read continuation line]
    D --> C
    C -->|Yes| E[Parse]
    E --> F[Resolve and validate]
    F --> G[Evaluate]
    G --> H[Print result or diagnostics]
    H --> A
    B -->|Exit command| I[Close session]
~~~

With a simple expression DSL, a user might type:

~~~text
> 2 + 3 * 4
14
> upper("hello")
"HELLO"
~~~

With a configuration DSL, the REPL might allow querying the model:

~~~text
dsl> service "catalog" { replicas = 3 }
Service(name="catalog", replicas=3)
dsl> get service "catalog".replicas
3
~~~

The exact syntax depends on the DSL. Some REPLs accept only expressions; others allow declarations, multi-line statements, and session management commands.

## 2. How Does a REPL Differ from a CLI and a Script Runner?

These tools may share a parser and evaluator, yet serve different interaction styles.

| Tool | Usage | Characteristics |
|---|---|---|
| REPL | Enter fragments and get immediate results | Has session, prompt, and interactive state |
| CLI command | Invoke a command with arguments | Usually performs one task and exits |
| Script runner | Read a program file and execute | Has complete input, usually needs no prompt |
| Debugger console | Evaluate expressions in a paused context | Has access to program/debug session state |
| Notebook | Run individual cells with saved outputs | Often retains cell history and rich outputs |

A REPL can be implemented as a CLI mode. For example, running `dsl` with no arguments opens a prompt; `dsl run file.dsl` executes a script; `dsl validate file.dsl` checks a file. Sharing the frontend keeps syntax and semantic rules consistent.

## 3. When Does a DSL Need a REPL?

A REPL is useful when users need rapid exploration or experimentation:

- Testing DSL expressions and operators.
- Inspecting library or built-in functions.
- Building a small domain model to view results.
- Testing queries or filters.
- Exploring default values and inferred types.
- Trying out a rule before placing it in an official file.
- Interacting with a simulated environment or sandbox.
- Learning syntax through instant feedback.
- Investigating errors without running the entire project.

A REPL is not necessarily suited to every DSL. A DSL that describes only full deployment graphs or workflows requiring many dependent files may be difficult to evaluate line by line. In such cases, the REPL can provide query, validation, or fragment-creation commands within a temporary workspace rather than executing isolated declarations.

## 4. Architecture of a DSL REPL

Separate the terminal interface from the parser, semantic analyzer, and evaluator. Conceptual architecture:

~~~mermaid
flowchart TD
    A[Terminal or editor input] --> B[REPL controller]
    B --> C[Input buffer]
    C --> D[Lexer and parser]
    D --> E[AST]
    E --> F[Name resolution and validation]
    F --> G[Evaluator or interpreter]
    G --> H[Session environment]
    G --> I[Result renderer]
    D --> J[Diagnostic renderer]
    F --> J
    G --> J
    I --> K[Next prompt]
    J --> K
~~~

Typical components:

- **Input reader:** reads lines, control keys, or cells.
- **Input buffer:** accumulates multiple lines until an expression is complete.
- **REPL controller:** coordinates the loop and special commands.
- **Lexer/parser:** uses the DSL's primary grammar.
- **Semantic services:** resolves names, checks types, and enforces domain rules.
- **Evaluator:** computes values or executes statements.
- **Session environment:** stores session variables, declarations, and state.
- **Renderer:** formats results, errors, warnings, and help.
- **History/completion service:** stores history and suggests input.
- **Execution policy:** restricts permissions, time, and side effects.

Do not write a separate parser just for the REPL if the DSL already has a file parser. Two different parsers easily lead to situations where a statement works in the REPL but is invalid in a file, or vice versa.

## 5. The Read-Eval-Print-Loop Cycle in Detail

### 5.1. Read

The reader takes data from the terminal. In simple mode, it reads line by line. For multi-line input, the reader can keep reading when the parser determines a construct is incomplete.

A blank line may end input, be ignored, or insert a newline depending on the mode. Avoid treating every blank line as a block terminator if the DSL allows multi-line strings or empty blocks.

### 5.2. Eval

Evaluation typically includes multiple steps:

1. Lex and parse the input.
2. Check whether input is complete or missing delimiters.
3. Resolve names in the session environment.
4. Check types and domain rules.
5. Determine whether it is safe to evaluate.
6. Execute or compute the value.
7. Update session state if the statement introduces changes.

Pure expressions like `2 + 3` can be evaluated directly. Declarations like `let total = 5` can update the environment. Side-effecting commands like `deploy` require dedicated policies.

### 5.3. Print

The renderer displays results according to data type and context. Numbers can print directly; domain objects can print as tables or compact summaries; large lists can cap the number of displayed elements.

When errors occur, distinguish syntax errors, name errors, type errors, validation errors, and runtime errors. Messages should include the location within the current input or the source filename if the REPL operates on a workspace.

### 5.4. Loop

After displaying results, the REPL presents the next prompt. It must continue operating after ordinary errors. An exception in the evaluator should not crash the entire REPL process if that error can be caught and converted into a diagnostic.

## 6. Prompts and Multi-Line Input Mode

The primary prompt indicates that the REPL is ready for a new statement. A secondary prompt (continuation prompt) indicates that the current input is still incomplete.

For example:

~~~text
dsl> service "catalog" {
...     replicas = 3
...     port = 8080
... }
Service(name="catalog", replicas=3, port=8080)
dsl>
~~~

The parser can return three statuses:

- **Complete:** input forms a complete syntactic structure.
- **Incomplete:** input could become valid if the user types more, e.g., missing a `}` or closing quote.
- **Invalid:** input already violates the grammar in a way that appending text at the end cannot fix.

Distinguishing incomplete from invalid is critical. If the parser reports an error the moment the user types an opening brace, the REPL will constantly show errors even though the user is merely mid-entry.

An illustrative result model:

~~~java
sealed interface ParseStatus {
    record Complete(AstNode node) implements ParseStatus {}
    record Incomplete(String expected) implements ParseStatus {}
    record Invalid(List<Diagnostic> diagnostics) implements ParseStatus {}
}
~~~

This is an illustrative model. A parser may use dedicated statuses or specialized exceptions, but the REPL must detect incomplete input to keep reading.

## 7. Detecting Complete Input

A simple approach is counting opening/closing delimiters like `{}`, `[]`, and `()`. However, that fails when brackets appear inside strings or comments.

For example:

~~~text
message = "text with } inside"
~~~

The `}` inside the string does not close a block. Therefore, using the DSL's lexer/parser to determine syntactic state is more reliable.

The parser can report the expected token set at EOF. If the parser ends due to a missing `}`, `)`, `]`, or closing quote, the REPL can request another line. If it encounters a token that cannot be valid in the current context, it can report an error and reset the buffer.

There must be a way to abort multi-line input, such as Ctrl+C or a reset command, so users do not get stuck inside an unclosed block.

## 8. Sessions and Execution Environments

A REPL usually maintains a session environment across inputs. For example:

~~~text
dsl> let base = 10
10
dsl> let tax = 2
2
dsl> base + tax
12
~~~

The environment can contain:

- Variables and values.
- User-defined functions.
- Type or schema declarations.
- Namespaces and imports.
- Domain objects under manipulation.
- Session configuration.
- History or tooling metadata.

An environment can be represented by a symbol table or scope chain. When a user declares a new variable, the REPL must define its lifetime: whole session, current block, or temporary module.

### 8.1. Duplicate Declarations

If the user enters again:

~~~text
dsl> let count = 1
dsl> let count = 2
~~~

The REPL needs a clear rule: reject duplicate declarations, allow shadowing in a new scope, or allow reassignment via assignment syntax. Do not silently overwrite values if DSL semantics distinguish declaration from assignment.

### 8.2. Resetting the Session

A reset command can clear user-created variables and declarations, returning the environment to its initial state. It must specify whether history, imports, settings, and connections are preserved.

A session can support multiple reset levels:

- Reset all temporary variables and declarations.
- Reset a single namespace.
- Remove a specific variable.
- Reinitialize the workspace context.
- Exit and start a new session.

## 9. Name Scoping and Shadowing

A REPL may have several scopes: built-in, workspace/module, session, and temporary block. Lookup rules should match the DSL when run from files.

For example:

~~~text
dsl> let rate = 0.1
dsl> {
...     let rate = 0.2
...     rate
... }
0.2
dsl> rate
0.1
~~~

If the DSL supports lexical scoping, a new block creates a child scope and can shadow outer names. Once the block ends, local names are no longer visible.

Clarify whether declarations in the REPL are exported to the workspace or exist only in the session. A temporary declaration should not accidentally become a module global or modify source files.

## 10. Expressions, Statements, and Meta-Commands

A REPL typically accepts three kinds of input:

1. **Expression:** evaluates to a value and prints the result.
2. **Statement/declaration:** performs an action or updates the environment.
3. **Meta-command:** controls the REPL itself, e.g., help, history, reset, or quit.

For example:

~~~text
dsl> 2 * 21
42
dsl> let name = "catalog"
"catalog"
dsl> :type name
String
dsl> :help
Available commands: :help, :type, :history, :reset, :quit
~~~

Meta-commands often use a dedicated prefix like a colon so they do not conflict with DSL grammar. Exact syntax varies by product. An alternative is DSL functions like `help()` or `typeOf(...)`, though those become part of language semantics and can be shadowed.

Distinguish meta-commands from DSL statements in the parser or controller. Avoid a simple prefix check if that character sequence can appear validly in strings or identifiers.

## 11. Designing a Useful REPL Command Set

A compact command set might include:

| Command | Purpose |
|---|---|
| `:help` | Display help |
| `:quit` or `:exit` | End the session |
| `:history` | View input history |
| `:clear` | Clear the terminal screen |
| `:reset` | Reset the session environment |
| `:type expr` | Show the type of an expression |
| `:ast` | Show the AST of the latest input |
| `:env` | List variables and declarations in the session |
| `:load path` | Load a file into the workspace/session per policy |
| `:save path` | Save session state if supported |
| `:undo` | Undo a reversible operation |
| `:set key value` | Change session settings |

Not all commands are necessary. Required commands depend on the use case. For instance, an expression-evaluation REPL may not need workspace load/save; a configuration DSL REPL may need model inspection, validation, and export.

## 12. Rendering Results by Data Type

REPL output should be readable without flooding the terminal.

Common display styles:

- Numbers and booleans: display values directly.
- Strings: display with quotes to distinguish them from plain text.
- Lists: show item count and the first few elements.
- Maps/objects: show field names and values.
- Domain objects: show a compact form with primary identifiers.
- Diagnostics: error code, location, severity, and message.
- Futures/async results: show running status or the value once completed.

For example:

~~~text
dsl> services()
[
  Service(name="catalog", replicas=3),
  Service(name="checkout", replicas=2)
]
2 items
~~~

For large datasets, the renderer should cap line count or depth. Users can invoke an `inspect` or `show` command for details. Avoid printing an entire object graph if it contains cycles or sensitive data.

## 13. Diagnostics in the REPL

Error messages should tell the user what to fix and where. Because inputs can span multiple lines, the REPL should report line/column coordinates relative to the current input block.

For example:

~~~text
dsl> service "catalog" {
...     replicas =
... }
error DSL-PARSE-EXPECTED-EXPRESSION at 2:16
Expected an expression after '='.
    replicas =
               ^
~~~

Error categories to distinguish:

- Lexical error: invalid character or escape.
- Syntax error: structure does not match grammar.
- Incomplete input: more lines needed.
- Name resolution error: undeclared name.
- Type error: incompatible types.
- Domain validation error: domain invariant violated.
- Runtime error: error during evaluation.
- Permission/policy error: disallowed operation.

If the REPL runs inside a workspace, diagnostics may refer to both temporary input positions and loaded file positions. The renderer must separate both sources so users do not confuse prompt line 2 with file line 2.

## 14. History and Line Navigation

History stores previously entered commands so users can recall them with arrow keys or a history command. A useful history system must decide:

- Whether erroneous inputs are saved.
- Whether multi-line inputs are saved as one entry.
- Whether sensitive commands are excluded.
- Whether history is stored in memory or on disk.
- Whether entry count is bounded.
- Whether history is separated per project or user.

Never save passwords, tokens, secrets, or sensitive data in history. If the DSL has credential-entry commands, use secure prompts or a secret store instead of writing them to a history file.

Multi-line inputs should be stored as a single complete entry rather than fragmented lines so recalling them preserves structure.

## 15. Tab Completion and Context Suggestions

Completion helps users explore the DSL without memorizing every name. A REPL can suggest:

- Valid keywords at the current cursor position.
- Variables and functions in the session.
- Properties of domain objects.
- Imported module or namespace names.
- Meta-commands.
- File paths after a load command.
- Valid enum values or options.

Completion must use the parser or context analyzer to know what token kinds are expected at the current position. A static keyword list can misfire inside strings, comments, or subexpressions.

For example:

~~~text
dsl> service "catalog" {
...     rep<TAB>
replicas
~~~

For domain names, respect scope and visibility. Do not suggest secrets or resources the user lacks permission to access.

## 16. History, Completion, and Terminal Input

Terminals can support line editing, history, completion, and signals like Ctrl+C. Some Java runtimes use terminal libraries like JLine for these features. Without a library, a basic reader can be built, though standard Java consoles do not provide a full interactive experience across all terminals.

Factors to consider:

- Whether the terminal supports ANSI colors.
- Non-interactive environments like CI or pipes.
- Windows Terminal, PowerShell, and Unix shells.
- Unicode and display character widths.
- Multi-line pasting.
- Ctrl+C and Ctrl+D or EOF.
- Terminal resizing.
- Input redirection.

If stdin is not an interactive terminal, the REPL can switch to batch mode or report that interactive mode is unavailable. Do not print prompts into output when data is being piped to another tool.

## 17. Side Effects and Transactions in Sessions

Not every statement merely computes a value. A DSL may allow:

- Creating or modifying domain objects.
- Writing files.
- Calling APIs.
- Launching jobs.
- Provisioning resources.
- Sending messages or emitting events.

The REPL should categorize operations by impact level. It can provide a safe default environment in which external operations are simulated or require confirmation.

For changes confined to the session, transactions can be used:

1. Start a temporary evaluation context.
2. Perform changes on a copy or transaction.
3. If successful, commit to the session.
4. On error, roll back the statement's changes.

Distinguish rolling back in-memory state from rolling back external side effects. An API call or sent email usually cannot be undone just by restoring session variables. Therefore, irreversible operations must be governed separately.

## 18. Undo and Change History

Undo can be helpful when the REPL allows mutating a model. One implementation saves a snapshot before each command or maintains a log of reversible commands.

Strategies:

- **Snapshot:** save a copy of the environment before each action.
- **Command undo:** each command provides an inverse action.
- **Transaction log:** record changes and commit states.
- **Persistent data structures:** create a new version of the environment without mutating the old one.

Snapshots are straightforward but can consume significant memory for large models. Command undo is leaner but requires an exact inverse for every operation. Not all actions are reversible, especially external system calls.

If a command cannot be undone, the REPL must say so explicitly rather than pretending it reverted. Undo can be offered solely for supported operations.

## 19. Load and Save in the REPL

A DSL REPL can allow loading files into the session:

~~~text
dsl> :load config/dev.dsl
Loaded 4 declarations.
dsl> :validate
No errors.
~~~

The load command must specify which scope receives the contents, whether existing declarations are overwritten, and how imports are resolved. If a file has errors, the session can reject the whole file, load valid parts in preview mode, or create a temporary workspace. The policy must be clear.

A save command can write the session model to DSL or another format:

~~~text
dsl> :save session.dsl
Wrote session.dsl
~~~

Before writing, validate the model, verify paths, and protect existing files. If the serializer cannot represent part of the session state, report an error instead of dropping data silently.

## 20. Workspace Context and Module Imports

A REPL can run standalone or attached to a workspace. In workspace mode, it can share module resolution, schemas, and symbol indexes with the project.

For example:

~~~text
dsl> :workspace open ./sample-project
Workspace loaded.
dsl> import module "services"
dsl> service "catalog"
Service(name="catalog", replicas=3)
~~~

Workspace context should remain separate from session-local declarations. Temporary variables should not be written into source modules unless the user runs an explicit save or export action.

If the workspace changes externally while the REPL is open, update indexes and determine which session values remain valid. You can keep a workspace snapshot for the current session or refresh on an explicit command.

## 21. Security and Sandboxing

A REPL can be a powerful interface because it evaluates arbitrary expressions within an environment. If the DSL allows file I/O, networking, process execution, reflection, or plugins, users can exert major impact.

Measures to consider:

- Run inside a sandbox or isolated process for untrusted inputs.
- Grant only necessary capabilities.
- Disable destructive actions by default or require confirmation.
- Limit execution time and step counts.
- Limit memory, output size, and recursion depth.
- Restrict file access to the workspace root.
- Control network and external process access.
- Never display or save secrets in output/history.
- Check runtime permissions for every action.
- Provide a cancellation mechanism for running commands.

A syntactically safe DSL is not automatically safe at runtime. Static validation does not replace sandboxing or authorization checks. If a REPL connects to a production environment, clearly separate read-only inspection from state-mutating actions.

## 22. Timeouts, Cancellation, and Long-Running Commands

An expression may loop infinitely, call a slow API, or wait on an incomplete task. The REPL needs limiting mechanisms:

- Per-command timeouts.
- Cancellation tokens.
- Evaluator step limits.
- Recursion or depth limits.
- Output limits.
- Concurrency limits on tasks.
- Running status indicators.

For example:

~~~text
dsl> deploy "production"
Running... (Ctrl+C to cancel)
Deployment cancelled.
~~~

Cancellation only works if the evaluator and invoked services support cooperative cancellation. If an external operation has already committed, cancelling on the client does not guarantee the action is rolled back.

## 23. REPLs for Declarative vs. Imperative DSLs

Declarative DSLs typically describe desired state rather than step-by-step execution. A REPL for this kind of DSL can:

- Accept declarative fragments.
- Merge fragments into a temporary model.
- Validate the whole model.
- Display a diff or execution plan.
- Run a simulation.
- Export configurations.

For example:

~~~text
dsl> service "catalog" { replicas = 3 }
Added service to session model.
dsl> :plan
CREATE service catalog
dsl> :validate
No errors.
~~~

Imperative DSLs can evaluate individual expressions or sequential statements. The REPL needs to maintain variables and execution state while defining error semantics within command sequences.

For declarative DSLs, evaluating an isolated fragment may be insufficient because domain rules depend on the entire model. Each entry can update the temporary model and revalidate the whole.

## 24. REPLs and Data Types

A helpful REPL can provide commands to inspect inferred types or values:

~~~text
dsl> let timeout = 30s
30s
dsl> :type timeout
Duration
dsl> timeout + 5s
35s
~~~

Type inspection helps users understand literals, overloads, generics, and domain types. If the DSL supports type inference, the REPL can show the inferred type along with its provenance:

~~~text
dsl> [1, 2, 3]
List<Integer>
~~~

Type results should use the same type checker as the compiler. If the REPL infers types with a separate set of rules, users will encounter inconsistent behavior between experiments and builds.

## 25. REPLs and Built-In Functions

DSLs can offer built-in functions for strings, numbers, dates/times, collections, or domain models.

For example:

~~~text
dsl> length("catalog")
7
dsl> contains(["dev", "test"], "dev")
true
dsl> now()
2026-11-15T...
~~~

Functions depending on time, randomness, or environment can make outputs non-deterministic. Clarify whether they are allowed in static configurations or restricted to REPL/runtime. If builds need reproducibility, time-reading functions may require an injected clock instead of reading the system clock directly.

## 26. Integrating the REPL with Language Servers and IDEs

A REPL can run standalone in a terminal or inside an IDE as a console. When integrated, it can leverage the language server to provide:

- Completion and hover on the input line.
- Syntax highlighting.
- Diagnostics before running.
- Inferred type display.
- Navigation to declarations.
- Running a selection or expression from the editor.
- Mapping runtime diagnostics back to source spans.

The console and editor must share the same language version, schemas, module paths, and position encoding. However, the REPL's session state usually differs from the editor's workspace state. A variable declared in the console may not exist in a file, and vice versa.

If the REPL shares the language server, assign a virtual document URI for temporary input or a separate session context. Do not pretend console input is a real file if doing so misleads file watchers or workspace indexes.

## 27. Logging and Observability

A REPL can record:

- Command start/end timestamps.
- Command types and evaluation duration.
- Error codes or outcomes.
- Session ID and workspace revision.
- Cancellations and timeouts.
- Aggregate resource usage.

Do not log full inputs by default if inputs may contain secrets or private data. If auditing is required, establish clear policies on what is stored, who can access it, and retention periods.

A command can display timing:

~~~text
dsl> :time 2 + 3
5
Completed in 0.4 ms
~~~

Timing info can be helpful when exploring performance, though single-run measurements should not be treated as reliable benchmarks. JIT compilation, caches, and background activity can affect results.

## 28. Example REPL Loop Implementation in Java

A simple loop can use `BufferedReader` and an evaluator interface:

~~~java
interface Evaluator {
    EvaluationResult evaluate(String input, Session session);
}

record EvaluationResult(
    boolean complete,
    Object value,
    List<Diagnostic> diagnostics
) {}

final class Repl {
    private final BufferedReader reader;
    private final PrintWriter output;
    private final Evaluator evaluator;
    private final Session session;

    Repl(
            BufferedReader reader,
            PrintWriter output,
            Evaluator evaluator,
            Session session) {
        this.reader = reader;
        this.output = output;
        this.evaluator = evaluator;
        this.session = session;
    }

    void run() throws IOException {
        StringBuilder buffer = new StringBuilder();

        while (true) {
            output.print(buffer.isEmpty() ? "dsl> " : "... ");
            output.flush();

            String line = reader.readLine();
            if (line == null) {
                break;
            }

            if (buffer.isEmpty() && line.equals(":quit")) {
                break;
            }

            buffer.append(line).append('\n');

            EvaluationResult result =
                evaluator.evaluate(buffer.toString(), session);

            if (!result.complete()) {
                continue;
            }

            render(result);
            buffer.setLength(0);
        }
    }

    private void render(EvaluationResult result) {
        for (Diagnostic diagnostic : result.diagnostics()) {
            output.println(diagnostic.message());
        }
        if (result.value() != null) {
            output.println(result.value());
        }
        output.flush();
    }
}
~~~

This is a simplified architectural example. A production evaluator must distinguish incomplete input from invalid input; when invalid, the REPL typically renders diagnostics and resets the buffer rather than accumulating indefinitely. Meta-commands must also be parsed beforehand or handled via a dedicated parser. Production code must also address Ctrl+C, history, completion, encoding, and cancellation.

## 29. Separating the Parser from the Evaluator

The parser should return an AST or parse status rather than executing statements while consuming tokens. Separating them enables the REPL to:

- Check syntax before running.
- Display ASTs or inferred types.
- Generate previews.
- Reject commands per execution policy.
- Share the same parser for files and the REPL.
- Wrap evaluation in transactions or rollbacks.

A pipeline can look like:

~~~text
Input
  -> Lexer
  -> Parser
  -> AST
  -> Name resolution
  -> Type checking
  -> Policy check
  -> Evaluator
  -> Result renderer
~~~

If the DSL supports meta-commands, the controller can recognize them prior to the language pipeline. However, a type inspection command may need to parse the trailing expression with the DSL parser so it follows the exact grammar.

## 30. Testing a REPL

Testing a REPL should cover the loop, session state, parser, and terminal interactions at appropriate levels.

### 30.1. Testing the Basic Cycle

- Enter a valid expression and receive the result.
- Enter multiple expressions consecutively.
- Enter a declaration and use the variable in a subsequent command.
- Exit via quit command or EOF.
- Errors in one statement do not terminate the whole REPL.

### 30.2. Testing Multi-Line Input

- Blocks opened and closed across multiple lines.
- Multi-line strings.
- Comments containing delimiters.
- Incomplete input followed by continuation.
- Invalid input and buffer reset.
- Aborting input via control keys.

### 30.3. Testing Sessions

- Variables persist across commands.
- Local scopes end properly.
- Duplicate declarations follow policy.
- Reset clears state correctly.
- Module imports and workspace context work properly.
- Evaluation errors leave no partial state if transactions are required.

### 30.4. Testing Output and Diagnostics

- Numbers, strings, lists, and objects.
- Syntax, name, type, and runtime errors.
- Multi-line row/column positions.
- Large outputs are bounded.
- Secrets never appear in history or logs.

### 30.5. Safety Testing

- Commands exceeding timeout.
- Cancellation.
- File access outside the workspace.
- Network or process execution blocked by policy.
- Output and memory limits.
- Multiple sessions do not inadvertently share state.

## 31. Process for Building a DSL REPL

Implementation can proceed in order:

1. **Define use cases:** whether the REPL is for learning syntax, evaluating expressions, exploring models, or manipulating workspaces.
2. **Reuse the frontend:** use the DSL's lexer, parser, type checker, and diagnostics.
3. **Define the input model:** expressions, statements, declarations, and meta-commands.
4. **Handle incomplete input:** the parser must report when another line is needed.
5. **Design Session:** manage scopes, variables, imports, and temporary state.
6. **Build the evaluator:** separate evaluation from parsing and control side effects.
7. **Design the renderer:** display values, errors, types, and domain objects legibly.
8. **Add history/completion:** use context-aware parsing and avoid saving secrets.
9. **Manage long-running commands:** timeouts, cancellation, and resource limits.
10. **Define policies:** sandboxing, file/network permissions, and actions requiring confirmation.
11. **Integrate workspace/IDE:** synchronize language versions and source locations.
12. **Test the lifecycle:** errors, multi-line input, reset, concurrency, and session state.

## 32. Design Principles

- **Share the frontend with the compiler:** avoid grammar divergence between the REPL and files.
- **Distinguish incomplete from invalid:** allow natural entry of multi-line blocks.
- **Keep session state intentional:** define scope and lifetime for declarations.
- **Separate meta-commands from grammar:** prevent syntactic conflicts and handle commands cleanly.
- **Separate parsing from evaluation:** validate, preview, and enforce policies before running.
- **Protect state on errors:** use transactions or snapshots for rollbackable changes.
- **Report diagnostics by source:** separate temporary input from workspace files.
- **Keep history secure:** never store secrets and bound storage size.
- **Context-aware completion:** suggest names and keywords valid at the current position.
- **Control side effects:** enforce read-only, simulation, or confirmation before critical actions.
- **Limit resources:** enforce timeouts, cancellation, memory, and output caps.
- **Isolate session from workspace:** temporary variables must not auto-write to project files.
- **Support recovery:** an error in one command must not crash the session.
- **Test as an interactive tool:** cover terminals, Unicode, multi-line input, and multiple sessions.

A REPL turns a DSL into an environment that can be explored and tested incrementally. When the read-parse-evaluate-print loop is cleanly organized, the parser recognizes incomplete input, sessions manage state consistently, and the evaluator is bounded by proper policies, users can learn syntax, inspect models, and investigate issues rapidly while preserving system correctness and safety.
