# Observing JShell Session State with /list, /vars, /methods, /types, and /imports

JShell lets you enter and evaluate Java snippet by snippet. When a session has many variables, methods, types, and imports, you need to know what is currently active, which code created them, and which imports are in use. The five commands /list, /vars, /methods, /types, and /imports provide different views for inspecting that state.

These commands are session observation tools. They do not automatically rerun snippets or change variable values. They belong to current JShell, introduced in the JDK in Java 9 and continuing in newer JDKs.

## 1. Overview of the Five Commands

| Command | Listed Content | Question Answered |
|---|---|---|
| `/list` | Code snippets entered or loaded with `/open`, along with ID and content | What code snippets have I entered? |
| `/vars` | Active variables, types, and values | Which variables can currently be used? |
| `/methods` | Methods, parameter types, and return types | Which methods have I declared? |
| `/types` | Class, interface, and type declarations | Which types exist in the session? |
| `/imports` | Active imports | Which packages or types are currently imported? |

Each command focuses on one type of information. For example, `/list` can show a method declaration snippet; `/methods` shows that method's signature. `/list` can show a statement or expression; `/vars` shows the variable created by the expression, if any.

## 2. /list: Viewing Snippet Source Code and IDs

`/list` displays active snippets that you entered directly or loaded with `/open`. Each line includes an ID and the corresponding source code.

Example:

```
jshell> int taskCount = 3
jshell> int scale(int value) { return value * 2; }
jshell> record Task(String title, boolean done) {}
jshell> /list

   1 : int taskCount = 3;
   2 : int scale(int value) { return value * 2; }
   3 : record Task(String title, boolean done) {}
```

IDs help identify the exact snippet when viewing or manipulating it. User-entered snippets typically have numeric IDs; JShell startup snippets typically use the `s` prefix, such as `s1`, `s2`.

Common invocation forms:

| Command | Purpose |
|---|---|
| `/list` | List currently active snippets. |
| `/list <name>` | List snippets by name; prefers the active snippet if multiple versions exist. |
| `/list <id>` | View a snippet by ID. |
| `/list 2-5` | View a range of IDs. |
| `/list -start` | List only startup snippets that were evaluated. |
| `/list -all` | List failed, overwritten, dropped, and startup snippets as well. |

Use `/list` when you need to find an ID before querying a specific variable, method, or type. If a snippet has been overwritten or dropped, it does not appear in the default list; use `/list -all` to view a fuller history.

## 3. /vars: Viewing Variables, Types, and Values

`/vars` lists currently active variables in the session. Each variable is shown along with its data type, name, and current value.

Example:

```
jshell> int taskCount = 3
jshell> String project = "JShell"
jshell> int doubled = taskCount * 2
jshell> /vars

  int taskCount = 3
  String project = "JShell"
  int doubled = 6
```

Explicitly declared variables and scratch variables created by JShell from expressions can both appear in `/vars`, as long as the snippet that created them remains active.

Invocation forms:

| Command | Purpose |
|---|---|
| `/vars` | List currently active variables. |
| `/vars <name>` | View a variable by name. |
| `/vars <id>` | View the variable created by the snippet with that ID. |
| `/vars -start` | List variables in evaluated startup snippets. |
| `/vars -all` | List variables from failed, overwritten, dropped, and startup snippets as well. |

`/vars` only reads variable state; it does not re-evaluate initializer expressions. If you want to inspect the code that created a variable, use `/list` with the corresponding ID.

### 3.1. How Variable Values Change

If a variable is assigned a new value, `/vars` displays the current value:

```
jshell> int retries = 2
jshell> retries = 5
jshell> /vars

  int retries = 5
```

In the example, the declaration snippet creates the `retries` variable; the subsequent assignment statement updates the variable's value. `/vars` displays the current state, not the full value history. Use `/history` or `/list -all` when you need to see the code entries that produced that state.

## 4. /methods: Viewing Method Signatures

`/methods` lists currently active methods. The output shows the method name, parameter types, and return type.

Example:

```
jshell> int scale(int value) { return value * 2; }
jshell> String label(String name, int count) {
   ...>     return name + ": " + count;
   ...> }
jshell> /methods

  int scale(int)
  String label(String,int)
```

The signature helps identify how to call the method. For `scale(int)`, the method takes one `int` parameter and returns `int`. For `label(String,int)`, the method takes two parameters in the order `String`, `int` and returns `String`.

Invocation forms:

| Command | Purpose |
|---|---|
| `/methods` | List currently active methods. |
| `/methods <name>` | List methods by name. |
| `/methods <id>` | View the method declared by the snippet with that ID. |
| `/methods -start` | List methods in startup snippets. |
| `/methods -all` | List methods from failed, overwritten, dropped, and startup snippets as well. |

Java allows method overloading. If there are multiple methods with the same name but different parameter lists, `/methods` displays each signature so you can tell them apart.

Example:

```
jshell> int twice(int value) { return value * 2; }
jshell> int twice(int value, int factor) { return value * factor; }
jshell> /methods twice

  int twice(int)
  int twice(int,int)
```

Use `/methods <name>` to inspect overloads by name; use `/methods <id>` when you need to identify the method created by a specific snippet.

## 5. /types: Viewing Declared Types

`/types` lists currently active type declarations, including classes and interfaces. Records are also a kind of class, so they can appear in the list.

Example:

```
jshell> class Ticket {}
jshell> interface Auditable { String id(); }
jshell> record Task(String title, boolean done) {}
jshell> /types

  class Ticket
  interface Auditable
  record Task
```

Invocation forms:

| Command | Purpose |
|---|---|
| `/types` | List currently active type declarations. |
| `/types <name>` | View a type declaration by name. |
| `/types <id>` | View the type declared by the snippet with that ID. |
| `/types -start` | List types in startup snippets. |
| `/types -all` | List types from failed, overwritten, dropped, and startup snippets as well. |

`/types` helps check which types are defined in the session without rereading all source code. If you need to see the full declaration, use `/list <id>` to get the corresponding snippet.

## 6. /imports: Viewing Active Imports

`/imports` lists imports currently in effect. The result includes imports set up by JShell's startup snippets.

Example:

```
jshell> import java.time.LocalDate;
/imports

  import java.io.*
  import java.math.*
  import java.net.*
  import java.nio.file.*
  import java.util.*
  import java.util.concurrent.*
  import java.util.function.*
  import java.util.prefs.*
  import java.util.regex.*
  import java.util.stream.*
  import java.time.LocalDate
```

The default imports let you use many common Java types without writing explicit imports. However, not every Java package is pre-imported. For example, `java.time.LocalDate` must be imported before using the simple name `LocalDate`.

Unlike the other four commands, current help syntax for `/imports` only provides a no-argument command. There are no `-all`, `-start`, or name/ID filter options in the command syntax published by current JShell. The command simply displays active imports, including startup imports.

## 7. Combining the Five Commands to Understand the Whole Session

The five commands complement one another. A useful inspection workflow:

1. Run `/list` to find snippets and IDs.
2. Run `/vars` to view variables along with their values.
3. Run `/methods` to view method signatures.
4. Run `/types` to view classes, interfaces, and records.
5. Run `/imports` to identify active imports.
6. Use name or ID filters if you need to inspect a specific item.
7. Use the `-all` or `-start` options on the commands that support them when you need to inspect dropped, overwritten, or startup snippets.

The complete example below creates several items and then runs all five commands.

**InspectionDemo.jsh**

```
import java.time.LocalDate;

int taskCount = 3;
String project = "JShell";
int doubled = taskCount * 2;

int scale(int value) {
    return value * 2;
}

record Task(String title, boolean done) {}

List<Task> tasks = List.of(
        new Task("Read", true),
        new Task("Build", false)
);

LocalDate releaseDate = LocalDate.of(2025, 1, 1);

/list
/vars
/methods
/types
/imports

/vars taskCount
/methods scale
/types Task
/list 2

/exit
```

Run with the JDK:

```
jshell --feedback concise InspectionDemo.jsh
```

Excerpt of observed output on JDK 24:

```
   1 : import java.time.LocalDate;
   2 : int taskCount = 3;
   3 : String project = "JShell";
   4 : int doubled = taskCount * 2;
   5 : int scale(int value) { return value * 2; }
   6 : record Task(String title, boolean done) {}
   7 : List<Task> tasks = List.of(new Task("Read", true), new Task("Build", false));
   8 : LocalDate releaseDate = LocalDate.of(2025, 1, 1);

  int taskCount = 3
  String project = "JShell"
  int doubled = 6
  List<Task> tasks = [Task[title=Read, done=true], Task[title=Build, done=false]]
  LocalDate releaseDate = 2025-01-01
  int scale(int)
  record Task
  import java.time.LocalDate
```

In this session:

- `/list` displays eight user-entered snippets.
- `/vars` displays five variables and their current values.
- `/methods` displays the signature `scale(int)`.
- `/types` displays `record Task`.
- `/imports` displays default imports along with `java.time.LocalDate`.
- `/vars taskCount`, `/methods scale`, `/types Task`, and `/list 2` illustrate filtering by name or ID.

Output may have minor differences in indentation or object value formatting across JDK versions and feedback modes. The types of information and signatures illustrated are real JShell results.

## 8. Distinguishing Active State from Snippet History

By default, `/list`, `/vars`, `/methods`, and `/types` focus on currently active items. When a declaration is overwritten or dropped, it may disappear from the default results.

The `-all` and `-start` options expand the inspection scope:

- `-all` includes failed, overwritten, dropped, and startup snippets.
- `-start` focuses only on evaluated startup snippets.

Example:

```
jshell> int score = 10;
jshell> int score = 20;
/vars
  int score = 20

/vars -all
  int score = (not-active)
  int score = 20
```

When a variable is redeclared, the previous declaration is overwritten. `/vars` shows the active variable; `/vars -all` lets you see the old version as well. Similarly, `/list -all` is useful when you need to see all entered snippets, while `/list -start` is for viewing startup snippets.

Not every command in the group supports the same options. `/imports` only lists current imports and does not have `-all` or `-start` forms. Use `/help` or each command's help to confirm syntax on the running JDK.

## 9. Common Mistakes and How to Avoid Them

1. **Using `/list` to find variable values:** `/list` shows snippet source code; use `/vars` to view current values.
2. **Using `/vars` to find method signatures:** use `/methods` to view names, parameters, and return types.
3. **Thinking `/types` only lists classes:** interfaces and records can also appear.
4. **Assuming `/imports` only shows user-entered imports:** results also include default imports from startup snippets.
5. **Not finding a dropped snippet:** check `/list -all`; by default only active snippets are listed.
6. **Not seeing an old declaration after overwriting:** use `/vars -all`, `/methods -all`, or `/types -all` as appropriate to view overwritten items.
7. **Using unsupported options:** `/imports` does not have `-all`, `-start`, or name filters. Check `/help /imports` when you need confirmation.
8. **Confusing snippet IDs with variable sequence numbers:** IDs are tied to source snippets. Use `/list` to identify an ID before filtering by ID.

## 10. Key Takeaways

- `/list` views snippet source code and IDs.
- `/vars` views active variables along with types and values.
- `/methods` views method signatures, including name, parameter types, and return type.
- `/types` views declared classes, interfaces, and records.
- `/imports` views currently active imports, including startup imports.
- Name/ID filters and `-all`, `-start` options enable deeper queries in the first four commands; `/imports` only has a form that lists current imports.
- Combining the five commands helps inspect session state without having to rerun snippets.