# Snippets, Scratch Variables, and Session State in JShell

JShell is an interactive tool in the JDK that lets you enter, evaluate, and test Java code piece by piece. It is useful for testing expressions, trying APIs, declaring small variables or methods, and exploring how a data type behaves. JShell was introduced in the JDK in Java 9 and remains available in current JDKs.

Three interrelated concepts in a JShell session:

- **Snippet** is a unit of code or command that JShell accepts and manages.
- **Scratch variable** is a variable created by JShell to hold the result of an expression that produces a value not assigned to a user-named variable.
- **Session state** consists of the active declarations, variables, methods, types, and snippets in the current JShell process.

## 1. Snippets as JShell's Unit of Code

When you enter code, JShell parses the input into snippets. Each snippet has an ID within the session so it can be viewed, saved, replaced, or dropped individually.

| Kind | Example | Effect |
|---|---|---|
| Import | `import java.time.LocalDate;` | Allows using the imported type in subsequent inputs. |
| Variable declaration | `int retryCount = 3;` | Creates a variable named `retryCount`. |
| Method declaration | `int square(int n) { return n * n; }` | Defines a method that can be called in other snippets. |
| Type declaration | `record Point(int x, int y) {}` | Adds the type to the session state. |
| Statement | `System.out.println("Hello");` | Executes an action, which may produce output or side effects. |
| Expression | `retryCount * 2` | Evaluates the expression; if it yields a value, JShell stores the result in a scratch variable. |

JShell lets you enter declarations, statements, and expressions directly at the top level, without writing a class containing a `main` method as required when running a normal Java program.

JShell control commands start with a `/`, such as `/list`, `/vars`, and `/reset`. These are tool commands, not Java syntax. They operate on the session state or input history.

## 2. Scratch Variables

When an expression returns a value and the user does not assign that value to a named variable, JShell creates a scratch variable to hold the result. The variable name has the form `$` followed by the snippet ID, such as `$1`, `$2`, `$4`.

Example entering inputs in order:

```
8 + 5
$1 * 2
String language = "Java";
language.substring(0, 2)
System.out.println("side effect")
/vars
```

JShell displays the values:

```
int $1 = 13
int $2 = 26
String language = "Java"
String $4 = "Ja"
```

How to read the result:

1. The expression `8 + 5` creates snippet 1 and scratch variable `$1` with value `13`.
2. The expression `$1 * 2` creates snippet 2, reads `$1`, and stores the result `26` in `$2`.
3. The declaration `String language = "Java";` creates a variable named `language`. This is snippet 3, and it does not create a scratch variable.
4. The expression `language.substring(0, 2)` creates snippet 4 and result variable `$4` with value `"Ja"`.
5. `System.out.println(...)` is a statement returning `void`. It prints `side effect` to output and does not create a scratch variable.

A scratch variable's ID is tied to the ID of the snippet that created it. The sequence of names may be non-consecutive: variable declarations or statements can consume IDs without creating scratch variables. Do not treat `$1`, `$2` as a separate counter for expressions that return values.

A scratch variable has a specific type and can be referenced in subsequent snippets of the same session. For example, after creating `$1`, you can enter `$1 + 100` to continue calculating without declaring a new intermediate variable.

Scratch variables belong to JShell's state. When the snippet that created the variable is dropped, replaced, or the session is reset, the state of the corresponding variable also changes. These are variable names for interactive use; you should not put names like `$1` into regular Java application source code.

### 2.1. Expressions, Declarations, and Statements

| Input | Scratch variable? | Explanation |
|---|---|---|
| `40 + 2` | Yes | Expression returning a numeric value. |
| `"Java".length()` | Yes | Expression returning a value of type `int`. |
| `String name = "Ada";` | No | This is a declaration of a variable named `name`. |
| `System.out.println("Hi");` | No | This is a statement with return type `void`. |
| `new java.util.ArrayList<String>()` | Yes | Expression creating and returning an object. |

If a result will be used multiple times or needs a meaningful name, declare an explicit variable:

```
int total = 40 + 2;
String upperName = "Ada".toUpperCase();
```

This clarifies the meaning of the data and makes subsequent snippets easier to read.

## 3. Inspecting State with JShell Commands

| Command | Purpose |
|---|---|
| `/vars` | List active variables along with their types and values. |
| `/vars <name>` | View a variable by name. |
| `/list` | List active code snippets, with IDs and contents. |
| `/list <id>` | View a snippet by ID. |
| `/list -all` | List all snippets including startup, failed, overwritten, and dropped ones. |
| `/methods` | List declared methods. |
| `/types` | List declared types. |
| `/imports` | List currently active imports. |
| `/history` | Display the history of commands and snippets entered in the session. |

`/vars` and `/list` provide two different views:

- `/vars` shows which variables can currently be referenced, along with their types and values.
- `/list` shows which snippets created the current state, along with their IDs and corresponding source code.

Example:

```
int quantity = 4;
quantity * 3
String label = "Order";
label.toLowerCase()
/vars
/list
```

After evaluation, `/vars` lists `quantity`, `label`, and the scratch variables created by the two expressions. `/list` shows the declaration and expression snippets by ID. Use the displayed ID to view a specific snippet instead of guessing the order.

## 4. Modifying and Dropping Snippets

Session state is updated as JShell evaluates snippets. Variable, method, and type declarations can be used in subsequent inputs. When a snippet is replaced or dropped, the corresponding elements are no longer active under the new state.

### 4.1. Using /drop

The `/drop` command removes a snippet by name or ID. Example:

```
int price = 100;
price + 20
/vars
/drop price
/vars
```

Before dropping, `/vars` lists the `price` variable and the scratch variable created by the expression. After dropping the `price` declaration, that named variable is no longer active.

A scratch variable created by an expression is a separate snippet. If it already holds a computed result, that value can continue to exist even if the source variable is dropped. After dropping, use `/vars` and `/list` to check the actual state.

You can use `/drop 1` to remove the snippet with ID 1. You should check `/list` first to identify the exact ID or name to operate on.

### 4.2. Using /reset

`/reset` removes entered code from JShell's execution state and restarts the execution state. Startup snippets are run again. User-created variables, methods, types, and scratch variables from the previous interactive part are no longer active.

This is a full refresh of the session state. Before resetting, if you need to keep entered code, save the snippets or history to a file.

### 4.3. Using /reload

`/reload` restarts the state and then replays valid snippets along with drop commands from the corresponding history. The `/reload -restore` option supports restoring history between session checkpoints according to JShell's mechanism.

`/reset` starts over from the default state; `/reload` rebuilds the state by re-evaluating the history. Choose the command based on whether you want to clear the session or recreate a previous one.

## 5. Saving and Loading Snippets

JShell provides commands to save source code or history:

- `/save <file>` saves currently active snippets to a file.
- `/save -all <file>` saves all snippets, including failed, overwritten, dropped, and startup snippets.
- `/save -history <file>` saves the sequential history of commands and snippets entered since JShell was launched.
- `/save <id> <file>` saves one or more snippets selected by ID.
- `/open <file>` reads a file and loads its contents as JShell input.

Example:

```
/save active-snippets.jsh
/save -history session-history.txt
/open active-snippets.jsh
```

`/save` saves source code for reuse; `/save -history` saves the sequence of commands in the order they were entered. `/open` evaluates the file contents in the current session. A file is not a full memory snapshot: existing objects, external system state, and side effects that already occurred are not automatically serialized.

If the file contains JShell commands such as `/drop` or `/reset`, those commands are also processed when loaded. Inspect the file contents before opening it to know what operations will be executed.

## 6. Runnable Practice Example

Create the file `ScratchSessionDemo.jsh`:

```
8 + 5
$1 * 2
String language = "Java";
language.substring(0, 2)
System.out.println("side effect")
/vars
/list
/drop 1
/vars
/reset
/vars
/exit
```

Run with the JDK:

```
jshell --feedback concise ScratchSessionDemo.jsh
```

Observed output:

```
side effect
  int $1 = 13
  int $2 = 26
  String language = "Java"
  String $4 = "Ja"

   1 : 8 + 5
   2 : $1 * 2
   3 : String language = "Java";
   4 : language.substring(0, 2)
   5 : System.out.println("side effect")
  int $2 = 26
  String language = "Java"
  String $4 = "Ja"
```

Explanation:

1. Snippet 1 computes `8 + 5` and creates `$1 = 13`.
2. Snippet 2 uses `$1`, creating `$2 = 26`.
3. Snippet 3 declares the variable `language`, creating no scratch variable.
4. Snippet 4 returns `"Ja"` in `$4`; ID 3 was used for the declaration, so the scratch variable numbering has a gap.
5. Snippet 5 prints `side effect`. Because the method returns `void`, there is no result variable.
6. `/vars` displays the active variables; `/list` displays snippet code and IDs.
7. `/drop 1` removes the first snippet, so `$1` disappears. `$2` still retains its already-computed value of 26.
8. `/reset` clears interactive code state; `/vars` after reset has no user-created variables left.

The transcript may vary in alignment or extra details depending on the JDK and feedback mode. The values, snippet IDs, and state changes in the example were verified on JDK 24 with feedback mode `concise`.

## 7. Common Mistakes

1. **Assuming `$1`, `$2` count only expressions:** scratch variable names are based on snippet IDs. Variable declarations or other snippets can cause gaps in the numbering.
2. **Confusing scratch variables with declared variables:** scratch variables are generated by JShell; user-declared named variables make code easier to understand.
3. **Thinking every input creates a scratch variable:** declarations do not create scratch variables; statements returning `void` do not create result variables either.
4. **Using `/vars` to view source code:** `/vars` focuses only on variables; use `/list` to view snippets.
5. **Dropping by ID without checking:** use `/list` to confirm the ID and contents before calling `/drop`.
6. **Resetting before saving work:** `/reset` clears execution state. Use `/save` or `/save -history` if you need to keep code and commands.
7. **Treating saved files as memory snapshots:** files only contain source code or history; runtime objects and side effects are not saved as a snapshot.
8. **Not checking side effects when reloading:** `/open` and `/reload` re-evaluate code, so print statements, file writes, or external operations can run again.

## 8. Key Takeaways

- A snippet is a unit of code or command that JShell manages by ID.
- Expressions that yield a value can create a scratch variable named after the snippet ID, such as `$1`.
- Named declarations, methods, and data types are kept in session state.
- `/vars` inspects variables; `/list` inspects snippets; `/drop` removes snippets.
- `/reset` refreshes the state; `/reload` replays history; `/save` and `/open` save and load code and commands.
- In-memory state belongs to the running JShell session. To reuse it in another session, save the code or history and reload it when needed.