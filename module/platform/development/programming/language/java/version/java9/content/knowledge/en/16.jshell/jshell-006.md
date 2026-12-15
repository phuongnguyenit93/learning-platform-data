# Editing, Dropping, and Rerunning Snippets in JShell

JShell manages each entered unit of Java code as a snippet with its own ID. While experimenting, you may need to edit content, drop an unused declaration, or rerun a piece of code to check the result. The three main command groups for these operations are `/edit`, `/drop`, and rerun commands such as `/!`, `/-n`, `/<id>`.

The operations below belong to current JShell in the JDK. JShell was introduced in Java 9 and continues to be supported in newer JDKs.

## 1. Lifecycle of a Snippet

Each snippet is assigned a unique ID within the session by JShell. A snippet can be an import, a variable, method, or type declaration, a statement, or an expression.

A snippet can be in different states:

- **Active:** the content was evaluated successfully and is currently in effect in the session.
- **Overwritten:** a new declaration replaced an old declaration with the same name.
- **Dropped:** the user explicitly invalidated the snippet with `/drop`.
- **Rejected:** JShell could not evaluate the content; failed snippets can still be viewed in the full list.
- **Startup:** content JShell loads automatically on startup, typically with IDs starting with `s`.

Use `/list` to view active snippets and `/list -all` to view failed, overwritten, dropped, and startup snippets as well. The ID is the basis for selecting the right snippet when editing, dropping, or rerunning.

## 2. Editing Snippets with /edit

The `/edit` command opens snippets in an external editor so you can modify the source code. When you exit the editor, JShell reads the edited content and re-evaluates the affected snippets.

### 2.1. How to Open Snippets

| Command | Purpose |
|---|---|
| `/edit` | Open active snippets entered by the user or loaded with `/open`. |
| `/edit <name>` | Open a snippet by name; prefers the active version if multiple versions exist. |
| `/edit <id>` | Open a snippet by ID. |
| `/edit 3-7` | Open a range of IDs. |
| `/edit -start` | Open startup snippets; changes apply only to the current session and do not modify startup configuration. |
| `/edit -all` | Open all snippets, including failed, overwritten, dropped, and startup snippets. |

Before choosing an ID, use `/list` to view contents and ID numbers. When there are multiple declarations with the same name, you can use `/list -all` to identify the exact version.

### 2.2. Example Editing a Variable

Start a JShell session and enter:

```
jshell> int limit = 10
limit ==> 10

jshell> /list
   1 : int limit = 10;
```

Enter `/edit 1`. In the editor, change the line `int limit = 10;` to `int limit = 12;`, save the temporary file, and close the editor.

After JShell receives the new content, inspect:

```
jshell> /vars
  int limit = 12
```

In this edit, JShell creates a new snippet for the modified content. Test runs on JDK 24 show that `/list -all` retains both the old snippet and the new snippet; `/vars` displays the active value as `12`. Therefore, after editing, use `/list`, `/list -all`, and `/vars` to confirm both the contents and current state.

### 2.3. Configuring the Editor

The `/set editor` command selects the program JShell invokes when running `/edit`.

| Syntax | Meaning |
|---|---|
| `/set editor` | Display the current editor configuration. |
| `/set editor <command>` | Select the program and arguments to open the temporary file. |
| `/set editor -retain <command>` | Select the editor and retain the configuration for future JShell runs. |
| `/set editor -wait <command>` | Use wait mode, useful when an editor opens a separate window and returns control immediately. |
| `/set editor -default` | Select the simple editor built into JShell. |
| `/set editor -delete` | Delete the current editor selection and return to default discovery. |

When no editor is configured, JShell checks the `JSHELLEDITOR`, `VISUAL`, and `EDITOR` environment variables in order. If no suitable program is found, the tool uses the built-in simple editor.

Example configuration on Windows PowerShell:

```
/set editor notepad
```

Example configuration in an environment with nano:

```
/set editor nano
```

The program name must exist on the machine and be launchable from JShell's environment. If an editor launches a separate window and exits immediately, the `-wait` option allows JShell to prompt for confirmation when edit mode finishes. Use `/help /set editor` to see detailed syntax for the running JDK.

## 3. Dropping Snippets with /drop

The `/drop` command invalidates a snippet in the current session. It does not physically delete input history; a dropped snippet can still be viewed with `/list -all`.

Syntax:

```
/drop <name>
/drop <id>
/drop <id-range>
```

Example:

```
jshell> int price = 100
price ==> 100

jshell> /list
   1 : int price = 100;

/drop price

/vars
```

After dropping, the `price` variable is no longer in the list of active variables and cannot be used in new snippets. If you need to inspect history, use `/list -all`.

You can drop by ID instead of name:

```
/drop 4
/drop 4-7
```

A single command can take a name, ID, or ID range. IDs help select the right snippet when multiple declarations share the same name.

### 3.1. How Does Dropping a Snippet Affect State?

Dropping a variable, method, or type declaration invalidates that element for subsequent inputs. Other snippets that have already been evaluated may still retain their own results.

For example, an expression that computed a scratch variable can still hold its value even if the source variable is dropped. Similarly, dropping a method does not automatically erase values returned by previous calls to that method.

After dropping, you should inspect:

- `/vars` to see variables still active.
- `/methods` to see methods still in effect.
- `/types` to see types still declared.
- `/list -all` to view dropped snippets and other snippets.

If you need to rerun a dropped declaration, view its contents with `/list -all`, then use `/<id>` to re-evaluate that snippet if it can still be referenced in the session.

## 4. Rerunning Snippets

JShell supports multiple ways to rerun entered code. A rerun command evaluates the snippet again and creates a new snippet with a new ID.

| Syntax | Meaning |
|---|---|
| `/!` | Rerun the most recent snippet in history. |
| `/-<n>` | Rerun the nth snippet counting backward in history, e.g., `/-4`. |
| `/<id>` | Rerun a snippet by ID. |
| `/<id-range>` | Rerun a range of IDs, e.g., `/3-7`. |
| `/history` | Display the history of entered commands and snippets. |
| `Ctrl+R` | Reverse search history by character string. |

Distinguish `/-n` and `/<id>`:

- `/-n` selects a snippet by its relative position in history.
- `/<id>` selects a snippet by the ID assigned to it by JShell.

For example, if a snippet has ID `3`, `/3` reruns that exact snippet. If you want to rerun the fourth snippet counting from the end of history, use `/-4`; this number is not necessarily ID `4`.

### 4.1. Rerunning the Most Recent Snippet with /!

Example:

```
jshell> 2 + 2
$1 ==> 4

jshell> /!
2 + 2
$2 ==> 4
```

The `/!` command re-evaluates the most recent expression. The new result is stored in a new scratch variable, `$2` in the example above. The old result `$1` remains part of session state if the snippet that created it is still active.

### 4.2. Rerunning by ID or ID Range

If you know an ID from `/list`, you can rerun one or more snippets:

```
/3
/3-5
```

Snippets are processed by ID. Use `/list` before running to inspect the source code, especially when an ID range might contain statements with side effects.

### 4.3. Rerunning by History Position

The `/-n` syntax uses relative position:

```
/-1
/-4
```

`/-1` reruns the most recent snippet recorded in history; `/-4` reruns the fourth snippet counting backward according to JShell's history rules. Use `/history` or `Ctrl+R` to find the right code before rerunning.

## 5. Complete Example: Rerunning and Dropping a Method

This example has a counter that increments each time the method is called. It shows `/!` and `/3` rerunning the same snippet and producing new results; then `/drop 2` removes the `next` method.

**EditDropRerunDemo.jsh**

```
int counter = 0;
int next() { return ++counter; }
next()
/!
/3
/vars
/list
/drop 2
/methods
/vars
/list -all
/exit
```

Run with the JDK:

```
jshell --feedback concise EditDropRerunDemo.jsh
```

Observed output on JDK 24:

```
next()
next()
  int counter = 3
  int $3 = 1
  int $4 = 2
  int $5 = 3

   1 : int counter = 0;
   2 : int next() { return ++counter; }
   3 : next()
   4 : next()
   5 : next()
  int counter = 3
  int $3 = 1
  int $4 = 2
  int $5 = 3

  s1 : import java.io.*;
  s2 : import java.math.*;
  s3 : import java.net.*;
  s4 : import java.nio.file.*;
  s5 : import java.util.*;
  s6 : import java.util.concurrent.*;
  s7 : import java.util.function.*;
  s8 : import java.util.prefs.*;
  s9 : import java.util.regex.*;
 s10 : import java.util.stream.*;
   1 : int counter = 0;
   2 : int next() { return ++counter; }
   3 : next()
   4 : next()
   5 : next()
```

Explanation:

1. Snippet `1` declares `counter` with initial value `0`.
2. Snippet `2` declares the `next()` method. Each time it is called, the method increments `counter` and returns the new value.
3. Snippet `3` calls `next()`, creating `$3 = 1`.
4. `/!` reruns the most recent snippet, creating snippet `4` and `$4 = 2`.
5. `/3` reruns the snippet with ID `3`, creating snippet `5` and `$5 = 3`.
6. `/vars` displays `counter = 3` along with the three scratch variables.
7. `/drop 2` invalidates the `next()` method. Therefore `/methods` no longer lists an active method.
8. `/vars` still displays the values that were created. `/list -all` shows all snippets, including the dropped method declaration.

The example shows that rerunning a snippet can mutate program state. Each call to `next()` increments the counter, so three evaluations produce three different values.

## 6. Combining /edit, /drop, and Rerun

During an API exploration session, you can use the following workflow:

1. Run `/list` to view snippet IDs and contents.
2. Run `/vars`, `/methods`, or `/types` to identify the item that needs changing.
3. Use `/edit <id>` or `/edit <name>` to modify the content in the editor.
4. Save and close the editor; verify the result with `/list`, `/list -all`, and the appropriate inspection commands.
5. Use `/drop <id>` or `/drop <name>` to invalidate a snippet when it is no longer needed.
6. Use `/!`, `/-n`, or `/<id>` to re-evaluate the snippet to test.
7. Use `/vars` and `/list` to confirm state after the operation.

There is no need to drop every old snippet just to fix one line. `/edit` is suitable when you want to change source code; `/drop` is suitable when you want to remove a declaration from active state; rerun commands are suitable when you want to re-evaluate existing code.

## 7. Common Mistakes and How to Avoid Them

1. **Selecting the wrong snippet to edit:** use `/list` or `/list -all` to identify the ID and name before calling `/edit`.
2. **Thinking `/drop` deletes history:** dropping only invalidates the snippet; `/list -all` can still display it.
3. **Confusing `/-n` with `/<id>`:** one command uses history position, the other uses snippet ID. Check `/history` and `/list` before choosing.
4. **Assuming rerun preserves the ID:** each re-evaluation creates a new snippet and receives a new ID.
5. **Forgetting to check state after editing:** use `/vars`, `/methods`, `/types`, and `/list -all` to confirm which version is active.
6. **Accidentally dropping a declaration still in use:** after dropping, new snippets can no longer access that variable, method, or type name. Check dependencies before removing.
7. **Rerunning snippets with side effects:** operations that write files, update data, send network requests, or increment counters can repeat. Read the content before using `/!`, `/-n`, or `/<id>`.
8. **Editor does not open or changes are not picked up:** check `/set editor`, the `JSHELLEDITOR`, `VISUAL`, and `EDITOR` environment variables, and save the file before closing the editor.

## 8. Key Takeaways

- `/edit` opens snippets in an editor to modify; they can be selected by name, ID, ID range, or snippet scope.
- `/set editor` configures an external editor or the built-in editor.
- `/drop` invalidates a snippet; `/list -all` can still display its history.
- `/!` reruns the most recent snippet; `/-n` selects by history position; `/<id>` selects by ID.
- Each rerun creates a new snippet and can change session state or produce new side effects.
- After editing, dropping, or rerunning, recheck with `/list`, `/vars`, `/methods`, and `/types` to know the current state.