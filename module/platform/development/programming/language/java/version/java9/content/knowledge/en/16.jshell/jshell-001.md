# Expression, Statement, and Declaration Testing Model in JShell

JShell is a Java REPL (read-eval-print loop) tool included with the JDK since Java 9. It lets you enter code fragments, compile them, and view results immediately within a session. Valid variables, methods, types, and imports are retained so subsequent snippets can use them.

Launch JShell from a terminal:

~~~text
jshell --version
jshell
~~~

JShell comes with the JDK; it is not a separate runtime and does not replace the Java compiler or a project's build process. The JDK version that launches JShell determines which language features can be used. For example, local variable type inference with var has been available since Java 10; records have been available since Java 16.

## 1. Snippets as the Unit of Work

A snippet is a unit of source code that JShell can parse and process. Common kinds include:

- **Expression:** an expression that evaluates to a value, such as 2 + 2.
- **Statement:** a statement that performs an action or controls flow, such as an assignment, if, for, or try.
- **Declaration:** a declaration of a variable, method, class, interface, enum, record, or annotation type.
- **Import declaration:** an import declaration so subsequent snippets can use the corresponding types or members.

JShell parses and compiles each snippet in the context of the current session state. If a snippet is valid and has executable behavior, JShell evaluates it immediately. Accepted declarations become part of the session state so subsequent snippets can reference them.

The normal prompt is:

~~~text
jshell>
~~~

If the code is incomplete, JShell switches to the continuation prompt as follows and waits for the rest:

~~~text
...>
~~~

For example, after entering a method declaration line without a closing brace, JShell continues waiting for the method body and closing brace. Once the syntax is complete, the snippet is processed.

## 2. Expressions

An expression evaluates to a value. When you enter an expression at the prompt, JShell evaluates and displays the result:

~~~text
jshell> 2 + 2
$1 ==> 4
~~~

A name such as $1 is a temporary variable created by JShell to hold an expression's result. The sequence number depends on the session's snippet history, so you should not write application code relying on a fixed $1 name.

You can use the result in subsequent expressions:

~~~text
jshell> $1 * 3
$2 ==> 12
~~~

An expression can also call a method, access a field, create an object, or produce side effects. For example:

~~~text
jshell> System.out.println("Hello")
Hello
~~~

The command above writes to standard output. It does not return a useful value for JShell to assign to a result variable. The feedback mode controls how JShell presents results and declarations; it does not change the semantics of Java expressions.

An important difference is that JShell accepts expression snippets directly. Some expressions are accepted at the prompt even though they cannot stand alone as an expression statement in a regular Java file.

## 3. Statements

A statement performs an action. Java has statement categories such as assignments, method calls, object creation, blocks, and control-flow constructs including if, switch, for, while, and try.

Example entering a variable declaration, a loop, and a conditional statement:

~~~java
int total = 0;

for (int i = 1; i <= 3; i++) {
    total += i;
}

if (total == 6) {
    System.out.println("complete");
}

System.out.println(total);
~~~

Standard output:

~~~text
complete
6
~~~

The total declaration is a declaration snippet. The for loop and if are statement snippets. The variable i has normal block scope and does not become a top-level JShell variable. Conversely, total is declared at session level, so it remains usable in subsequent snippets.

A complete statement is executed when entered. If a statement mutates an object, writes a file, or affects external state, that effect is real. JShell does not automatically roll back effects that already occurred just because a later statement encounters an error.

## 4. Declarations

A declaration introduces a name so later snippets can use it. JShell supports the top-level declarations commonly needed when experimenting with Java.

### 4.1. Variable Declarations

~~~java
int attempts = 3;
String language = "Java";
var status = "ready";
~~~

The initializer expression is executed when the variable declaration is entered. The var keyword instructs the compiler to infer the static type from the initializer expression; this is not dynamic typing. The type is determined at compile time, and var cannot infer a type from a null value alone.

### 4.2. Method Declarations

~~~java
int square(int value) {
    return value * value;
}
~~~

Declaring a method makes the name square immediately callable in the session. The method body runs only when called:

~~~text
jshell> square(5)
$1 ==> 25
~~~

You can declare multiple methods with the same name if their signatures differ, following Java's overloading rules.

### 4.3. Type Declarations

JShell accepts top-level class, interface, enum, and annotation type declarations. Modern JDKs also support records:

~~~java
class Counter {
    private int value;

    Counter(int initialValue) {
        value = initialValue;
    }

    int increment() {
        return ++value;
    }
}

record Point(int x, int y) {}
~~~

A type declaration creates a data type in the session state. Constructors run only when creating objects; methods run only when called. The record example requires Java 16 or later.

### 4.4. Import Declarations

~~~java
import java.time.LocalDate;
import static java.lang.Math.PI;
~~~

An import is a stateful snippet. Once an import is accepted, subsequent snippets can reference the type or static member without writing its fully qualified name.

Distinguish top-level declarations from local variables inside a method or block. Local variables still follow normal Java scoping rules and do not become top-level JShell variables.

## 5. Session State and Dependent Declarations

JShell maintains interactive state consisting of accepted imports, variables, methods, and types. Each new snippet is compiled against that state. A declaration can depend on a prior declaration; subsequent snippets can call methods or modify previously created values.

You can enter a new definition for an existing variable, method, or type. JShell checks the new definition and reports the snippet's status. Redefining can affect dependent snippets, so use /list, /vars, /methods, or /types when the state is unclear. Method overloading still works when signatures differ.

There are two error categories to distinguish:

- **Parse or compile errors:** JShell displays a diagnostic and rejects the invalid snippet. Fix the code and re-enter it; previously valid declarations remain usable.
- **Runtime exceptions:** the snippet compiled, but execution threw an exception. JShell displays the exception and keeps the session running. Side effects that occurred before the exception was thrown are not automatically rolled back.

Session state lives in memory. When you exit or reset, unsaved state is lost. You can use commands to save and open snippets to continue experimenting in another session.

## 6. Useful JShell Commands

JShell control commands start with a slash /. These are shell commands, not Java statements. Use /help or /help followed by a command name to view help.

| Command | Purpose |
| --- | --- |
| /vars | List declared variables and their current values. |
| /methods | List declared methods. |
| /types | List declared classes, interfaces, and other types. |
| /imports | Display currently active imports. |
| /list | List snippets in the session. |
| /list -all | Include inactive or overwritten snippets. |
| /drop id | Remove a snippet by name or snippet ID. |
| /reset | Clear interactive state and initialize a new session. |
| /save -all session.jsh | Save session snippets to a file. |
| /open session.jsh | Read a file and process its contents as JShell input. |
| /set feedback concise | Change the shell's feedback verbosity level. |
| /exit | End the JShell session. |

Use /list to find a snippet ID before dropping or inspecting a specific snippet. Saved snippet files are useful for replaying experiments, though they still differ from a standard Java project with source layout, build configuration, and tests.

## 7. Launching JShell with Dependencies

JShell uses the compiler and runtime of the JDK that launched it. If an experiment requires external libraries, provide their locations when opening the shell.

For dependencies on the classpath:

~~~text
jshell --class-path "lib/example.jar"
~~~

For named modules:

~~~text
jshell --module-path "mods" --add-modules com.example
~~~

Use jshell --help to view options supported by the installed JDK. Enclose paths in double quotes when they contain spaces. If a dependency is unavailable, JShell cannot resolve the corresponding types or members; fix the classpath/module path and reopen an appropriate session.

## 8. Practical Workflow and Limitations

JShell is suited for testing an expression, exploring an API, trying small algorithms, observing object behavior, or creating quick examples. A reliable workflow:

1. Launch JShell from the exact JDK you intend to use.
2. Import the required APIs and declare small helper variables or methods.
3. Enter each complete expression, statement, or declaration.
4. Check results and session state using /vars, /methods, /types, and /list.
5. Save useful snippets if you need to replay them.
6. Move verified code into regular source files and run the project's compiler, build, and tests.

JShell does not replace a project's compilation and testing workflow. The tool is designed for interactive snippets, not for building a complete multi-file application with a package layout, module descriptors, resource processing, annotation processing, or a test framework. Use javac or your project's build tool to verify code in an actual source structure.

Shell state can mask missing imports or declarations: code that works after many prior snippets may fail in a clean session. Re-run important examples from a fresh session or after a reset, and keep required imports and dependent declarations together with the code you want to preserve.

## 9. Combined Example

The following sequence combines declarations, statements, and expressions. The syntax works on modern JDKs:

~~~java
int[] values = {2, 4, 6};

int sum(int[] numbers) {
    int result = 0;
    for (int number : numbers) {
        result += number;
    }
    return result;
}

System.out.println(sum(values));
~~~

The final statement prints:

~~~text
12
~~~

The array declaration creates reusable state. The method declaration registers an operation. The loop is a statement inside the method body. The final method call is an expression used as the argument to the println call. Afterward, you can enter sum(values) directly to view the return value as the result of an expression snippet.

## Key Takeaways

- JShell processes complete snippets including expressions, statements, declarations, and imports.
- Accepted declarations and their state persist across subsequent snippets in the same session.
- Expressions produce values; statements perform actions; declarations introduce reusable names.
- JShell reports compile errors and runtime exceptions while keeping the shell active.
- Use commands starting with / to inspect, manage, save, and reset session state.
- The JDK version determines which language features can be used.
- Use the project's standard build and tests to verify code intended for production.