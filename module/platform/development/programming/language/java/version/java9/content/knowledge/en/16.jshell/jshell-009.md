# Handling Compilation Errors, Exceptions, and Unresolved States in JShell

JShell lets you experiment with Java snippet by snippet inside an interactive session. When a snippet fails, you need to identify which stage it failed at: the compiler rejected the code, the code compiled but threw an exception at runtime, or a declaration was temporarily accepted because it still has undefined references. These three situations have different remedies. JShell usually keeps the session running after an error, so you can fix the cause and continue immediately.

## 1. Distinguishing the Three Problem Types

| Type | When It Occurs | Sign in JShell | Primary Remedy |
|---|---|---|---|
| Compilation error | Before the snippet is executed | `Error`, type, syntax, name, or access diagnostics; snippet is rejected | Fix the code, type, import, or signature and resubmit the snippet |
| Runtime exception | After the code compiled and started executing | `Exception ...` with stack trace or message printed by `try/catch` | Read the exception type and stack trace; check data, conditions, and side effects |
| Unresolved reference | When a declaration depends on a variable, method, or type that does not exist yet | JShell may report the declaration was created but cannot be invoked until the dependency is defined | Supply the right definition or dependency; recheck snippet status |

A compilation error usually means the current snippet was not accepted. An exception indicates the program ran up to a certain point and then failed. An unresolved reference is an intermediate state for some declarations: JShell can hold that declaration and attempt to resolve it again when the session receives a matching definition.

## 2. Reading and Fixing Compilation Errors

The compiler checks syntax, data types, member names, accessibility, and language rules before running a snippet. The following example assigns a string to an `int` variable, so JShell emits a type diagnostic:

```text
jshell> int quantity = "12";
|  Error:
|  incompatible types: java.lang.String cannot be converted to int
```

No valid value is assigned to `quantity` from the rejected snippet. Convert the data explicitly:

```java
int quantity = Integer.parseInt("12");
System.out.println(quantity);
```

Stdout:

```text
12
```

When reading diagnostics, start from the first message and the marked location. Subsequent messages are sometimes only consequences of the initial error. Check in order:

- Are names spelled accurately and with the correct capitalization?
- Is the expression type compatible with the target or parameter type?
- Has the right package been imported, or has a fully qualified name been used?
- Does the method call have the right number, order, and types of arguments?
- Is the member accessible from the current location?
- Is the syntax of declarations, braces, semicolons, and generics valid?

Do not fix multiple places at once before knowing the root error. Fix one cause, resubmit the snippet, and then read the new diagnostic if errors remain.

### Nonexistent Name Errors

For example, `new LocalDate()` is invalid because `LocalDate` has no public no-argument constructor. Read the Javadoc to choose an appropriate factory or constructor; for the current date, use `LocalDate.now()`. If the type name is not recognized, check imports or use the fully qualified name `java.time.LocalDate` to determine whether only an import is missing.

### Type and Overload Errors

When a call has multiple overloads, the actual types of the arguments determine which method is selected. Do not cast arbitrarily just to silence an error. Check the signature in Javadoc or use Tab to view callable members on the current expression.

## 3. Handling Runtime Exceptions

A snippet can compile successfully yet fail during execution due to runtime data or state. For example, the integer division method below is syntactically and type valid, but a denominator of 0 causes `ArithmeticException`:

```java
int divide(int numerator, int denominator) {
    return numerator / denominator;
}
```

Try two calls:

```text
jshell> divide(10, 0)
|  Exception java.lang.ArithmeticException: / by zero

jshell> divide(10, 2)
$... ==> 5
```

`$...` represents the scratch variable name allocated by JShell; the exact sequence number varies by session. After the exception, the session remains usable and the next call can succeed.

### Catching Exceptions When Handled Locally

If input is untrusted, use `try/catch` to handle expected cases instead of letting a stack trace appear every time:

```java
try {
    int value = Integer.parseInt("not-a-number");
    System.out.println(value);
} catch (NumberFormatException ex) {
    System.out.println("Input is not a valid integer");
}
```

Stdout:

```text
Input is not a valid integer
```

Only catch the exception type that the code can meaningfully handle. If you need to log diagnostic info, you can print the exception type or message; avoid swallowing errors with an empty `catch` block. Do not catch `Throwable` to mask all errors, as `Error` usually indicates a serious condition that the application should not try to continue past normally.

### Checking Side Effects Before Rerunning

JShell does not automatically roll back operations performed before an exception occurs. If a snippet already incremented a counter, wrote a file, updated a database, or sent a network request before throwing an exception, those side effects may still persist. For example:

```java
int[] attempts = {0};
attempts[0]++;
throw new IllegalStateException("demo");
```

After JShell displays the exception, inspect:

```text
jshell> attempts[0]
$... ==> 1
```

This shows the counter increment completed before the exception occurred. Before rerunning a snippet with side effects, determine what already executed and whether repeating it is safe.

## 4. Understanding Unresolved References

JShell supports declaring certain methods even when their bodies still reference undefined names. The declaration is held in a recoverable state, but cannot be called until the dependency is supplied. For example, open a fresh JShell session and enter the following method first:

```java
long calculateTaxCents(long subtotalCents) {
    return Math.round(subtotalCents * taxRate);
}
```

JShell reports that the method was created, but cannot be invoked until the variable `taxRate` is declared. This is an unresolved reference, unlike a syntax or type error that causes the snippet to be rejected.

Define the dependency with an appropriate type:

```java
double taxRate = 0.08;
calculateTaxCents(2500);
```

The result of the call is `200`, since 8% of 2,500 cents equals 200 cents. When `taxRate` appears, JShell re-resolves the method declaration and the method can be called.

### What Might Be Missing?

Unresolved references typically stem from one of the following causes:

- A variable or method was declared after the method referencing it.
- A required user type has not been defined in the session yet.
- A name is misspelled or has different capitalization.
- A library containing the required type is not on the class path or module path.
- A required import is missing, or the type name is confused with a different type.

For variables or methods in the same session, declare the dependency first and recheck. For external libraries, launch JShell with the class path/module path of the right version; if the launch environment does not contain the library, renaming inside the snippet cannot fix the cause.

### Snippet Status in the Java Shell API

At the `jdk.jshell` API level, `Snippet.Status` represents the status of each snippet. A method with unresolved references can be in status `RECOVERABLE_DEFINED`; when the dependency appears and the declaration resolves, its status can transition to `VALID`. A snippet rejected by the compiler has status `REJECTED`. These statuses belong to the programmatic JShell API; they are not commands to type at the `jshell>` prompt.

Do not confuse snippet status with the outcome of a single run. A method can have status `VALID`, yet a specific call can still throw an exception due to invalid runtime data.

## 5. Reviewing the Session and Finding the Snippet to Fix

When a session already has many declarations, check the actual state before creating duplicate names:

```text
jshell> /vars
jshell> /methods
jshell> /types
jshell> /imports
jshell> /list -all
jshell> /history
```

- `/vars` lists declared variables.
- `/methods` lists methods in the session.
- `/types` lists user-declared types.
- `/imports` shows active imports.
- `/list -all` lists snippets and IDs so you can locate declarations.
- `/history` displays commands entered in the session.

Use `/help` or `/help <command>` to view the syntax of a JShell command. If you need to change a snippet, `/edit` opens JShell's editor; use `/help edit` to see how to select snippets. The `/drop <id>` command removes a snippet by the ID shown in the list. After removing a declaration, snippets that depend on it may return to an unresolved state.

`/reset` restarts the JShell session and removes declarations in the session. Only use it when you want to start over; this command does not undo side effects that already occurred outside JShell, such as data written to files or services.

## 6. Step-by-Step Diagnostic Workflow

1. **Read the message kind.** `Error` before execution is usually a compilation error; `Exception` with a stack trace is a runtime error; a notice that a method cannot be called until a variable or type is declared indicates an unresolved dependency.
2. **Identify the relevant snippet.** Use `/list -all`, `/vars`, `/methods`, `/types`, and `/imports` to find the declaration, ID, and session state.
3. **Fix the exact cause.** Compilation errors require fixing syntax or types; unresolved references require adding dependencies; exceptions require checking data, conditions, and where the error was thrown.
4. **Retry with small inputs.** Use one boundary value and one normal value to verify both the error branch and success branch.
5. **Check state after fixing.** Call the method again, inspect variables, or list snippets to ensure the dependency is resolved.
6. **Assess side effects.** Before rerunning operations that write data or call services, confirm how far the previous run got.

## 7. Combined Example

In a new session, enter the fee-calculation method before the configuration variable:

```java
long calculateTaxCents(long subtotalCents) {
    return Math.round(subtotalCents * taxRate);
}
```

After JShell reports that `taxRate` is unresolved, declare the variable:

```java
double taxRate = 0.08;
calculateTaxCents(2500);
```

The expected result of the calculation is `200`. Next, try passing the wrong type of data to observe a compilation error:

```java
int subtotal = "2500";
```

The last snippet is rejected because `String` cannot be directly assigned to `int`; the previously declared method and variable remain in the session. Finally, test a runtime error:

```java
int divide(int a, int b) { return a / b; }
divide(10, 0);
divide(10, 2);
```

The first call throws `ArithmeticException`; the second returns `5`. The three situations show why you must classify errors before choosing how to fix them.

## 8. Common Errors and Remedies

| Symptom | Cause | Remedy |
|---|---|---|
| Method created but cannot be invoked yet | Body still uses an undefined variable, type, or method | Declare the dependency with the right name and type; then call again |
| `cannot find symbol` or unrecognized name | Missing declaration, import, or dependency | Check `/vars`, `/methods`, `/types`, `/imports`; add appropriate import or class path/module path |
| `incompatible types` | Return value or argument type is incompatible | Fix the type or perform an explicit, checked conversion |
| `NoSuchMethodError` or `NoClassDefFoundError` at runtime | Runtime loaded a different library version or is missing a class | Align dependencies and class path/module path with the runtime environment |
| `ArithmeticException` | Integer division by 0 or invalid arithmetic operation | Check the denominator and input conditions before the operation |
| `NumberFormatException` | String does not represent a number in the expected format | Validate input data or catch the specific exception |
| Rerunning a snippet modifies data again | Previous run partially executed side effects | Check external state and design operations to be safely repeatable when needed |

## 9. Safe Working Principles in JShell

- Read the first diagnostic and fix one cause at a time.
- Use meaningful variable, type, and method names to identify dependencies easily.
- Separate pure computation from file writes, network calls, or data updates to make retrying easier.
- Catch specific exceptions and handle them only when there is a sensible recovery action.
- Use `/list -all` and session inspection commands before deleting or redefining snippets.
- Only use `/reset` when you accept discarding all state in the session.
- Record the JDK version and dependencies when sharing error reproductions.

## Conclusion

In JShell, a compilation error means the snippet was not accepted; an exception means the code ran and hit an error condition; an unresolved reference means some declarations need additional dependencies before they can be used. Properly distinguishing these three cases, inspecting session state, and verifying side effects will help you fix errors with control without having to restart every experiment.