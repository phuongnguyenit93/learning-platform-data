# Redeclaration in JShell and Its Impact on Dependent Code

## 1. Snippets and Dependency Relationships in JShell

JShell is an interactive environment in the JDK that lets you enter declarations, expressions, or statements one by one and continue using them in the same session. Each unit of input is managed as a **snippet**. Common snippet kinds include:

- Variable declarations.
- Method declarations.
- Class, interface, enum, or record declarations.
- Import declarations.
- Executable expressions and statements.

One snippet can depend on another snippet. For example, a calculate method may call a missing method; an Order class may declare a field of type Customer. If a dependency does not exist yet, JShell can hold the snippet in a recoverable state. When the dependency is declared, JShell re-evaluates the affected snippets and updates their state.

Three situations must be distinguished:

1. **Redeclaration**: entering a new declaration that matches an existing declaration to update the snippet.
2. **Value change**: assigning a new value to an existing variable. This is an execution operation, not always a replacement of the variable declaration.
3. **Dependency change**: a declaration referenced by other snippets is replaced, dropped, or added. JShell can re-evaluate dependent snippets and change their status.

## 2. Redeclaring Variables and the Values of Dependent Code

When you redeclare a variable with the same name, JShell replaces the old variable declaration snippet. The value of another variable that was already computed earlier is not automatically recalculated.

Example in a JShell session:

~~~text
jshell> int price = 100;
price ==> 100

jshell> int total = price * 2;
total ==> 200

jshell> int price = 150;
price ==> 150

jshell> total
total ==> 200
~~~

After redeclaring price, the current value of price is 150. total remains 200 because the multiplication was executed when total was declared. JShell does not store the expression price * 2 as a formula that automatically updates with the value of price.

To recalculate total, re-evaluate the expression:

~~~text
jshell> int total = price * 2;
total ==> 300

jshell> total
total ==> 300
~~~

An assignment can also update a variable's value without redeclaring its type:

~~~text
jshell> price = 175;
price ==> 175
~~~

Whether using assignment or redeclaration, values already computed and stored in other variables still need to be recomputed when you want updated results. Do not confuse declaration-level dependencies with a reactive data-driven recalculation system.

## 3. Redeclaring a Method with the Same Signature

When you re-enter a method with the same signature, JShell replaces the previous method definition. Methods that call it can still use the new body the next time they are called.

Example:

~~~text
jshell> int fee(int base) {
   ...>     return base + 10;
   ...> }
|  created method fee(int)

jshell> int finalPrice(int base) {
   ...>     return fee(base);
   ...> }
|  created method finalPrice(int)

jshell> finalPrice(100)
$1 ==> 110

jshell> int fee(int base) {
   ...>     return base + 20;
   ...> }
|  modified method fee(int)

jshell> finalPrice(100)
$2 ==> 120
~~~

finalPrice does not need to be redeclared. Its body calls fee(int), and the new call uses the updated fee definition.

In Java, **a method signature does not include the return type**. A method signature is determined by the method name, type parameters, and parameter type list. The return type and throws clause are not used to distinguish overloads. Therefore, you cannot create two overloads merely by changing the return type.

If you want to change the implementation while keeping the calling pattern unchanged, keep the name and parameter types the same. When the signature remains unchanged, dependent code can still call the method under the old contract and receive the new implementation.

## 4. Overloading vs. Redeclaration

Two methods with the same name but different parameter type lists are two overloads. Adding a new overload does not mean replacing the old method.

~~~java
int twice(int value) {
    return value * 2;
}

int twice(long value) {
    return (int) value * 3;
}
~~~

Both methods coexist:

- twice(3) selects the overload taking int and returns 6.
- twice(3L) selects the overload taking long and returns 9.

When a dependent method calls twice(3), the compiler chooses the overload matching the argument type. Adding a long overload does not cause an existing call passing an int to switch to the long overload.

Important rules:

- Different parameter lists can create overloads.
- A different return type with the same name and same parameter types does not create a valid overload.
- When updating a method's body, keep the signature identical to replace the existing declaration properly.
- When adding overloads, check existing call sites to understand overload resolution rules and avoid ambiguous calls.

## 5. When a Dependency Is Dropped or Not Yet Declared

Consider a method that calls another method that does not exist yet:

~~~java
int calculate() {
    return missing();
}
~~~

JShell can recognize this as a method declaration, but cannot use it normally because missing is absent. The snippet may be in the RECOVERABLE_DEFINED state.

When the dependency is declared:

~~~java
int missing() {
    return 42;
}
~~~

JShell updates the status of calculate to VALID. The events returned when evaluating the missing declaration can include both the event for the new method and an event for calculate being recovered.

If the dependency is removed using /drop, dependent snippets can return to a recoverable state. For example:

1. Declare missing.
2. Declare calculate calling missing.
3. Use /drop with the ID of the missing snippet.
4. Check the status of calculate: the dependency is gone, so calculate transitions to RECOVERABLE_DEFINED.
5. Redeclare missing with a compatible signature.
6. JShell re-evaluates calculate and brings it back to VALID.

For a type dependency, the status may differ. For example:

~~~java
class Order {
    Customer customer;
}
~~~

If Customer does not exist yet, the Order declaration may be in the RECOVERABLE_NOT_DEFINED state. When the class Customer declaration appears, JShell can recover Order to VALID.

The key point to remember is that a dependent snippet is recovered based on the declarations it needs. Adding a dependency does not automatically cause every previously computed value in the session to change.

## 6. Snippet Statuses

The JShell API represents status using Snippet.Status. Common statuses to recognize:

| Status | Meaning |
|---|---|
| VALID | The snippet is valid and can be used |
| RECOVERABLE_DEFINED | The declaration is recognized, but still has unresolved references; it can recover when the dependency appears |
| RECOVERABLE_NOT_DEFINED | The snippet cannot yet produce a usable definition because of unresolved dependencies |
| REJECTED | The snippet was rejected due to an error that cannot be recovered merely by adding dependencies |
| OVERWRITTEN | The old snippet was replaced by a new declaration |
| DROPPED | The snippet was removed from the session state |

The two recoverable statuses do not mean the code ran successfully. They indicate that JShell can re-evaluate the snippet when the required dependencies are provided.

OVERWRITTEN and DROPPED also differ:

- OVERWRITTEN occurs when a new declaration replaces an old snippet, such as redeclaring a method with the same signature.
- DROPPED occurs when the user explicitly removes a snippet with the /drop command or the corresponding API.

You can use /list to view current snippets and /list -all to view overwritten or dropped ones as well.

## 7. Tracking Changes with SnippetEvent

The JShell API returns a list of SnippetEvent objects from the eval and drop methods. This list can contain the newly entered snippet as well as dependent snippets whose status changed.

Key members:

- **snippet()**: the snippet that the event describes.
- **previousStatus()**: the status before the event occurred.
- **status()**: the status after the event occurred.
- **isSignatureChange()**: indicates whether the snippet's signature changed.
- **causeSnippet()**: the snippet that caused the dependency change, if any.
- **value()**: the result value of an executable snippet, if any.
- **exception()**: the exception thrown when evaluating the snippet, if any.

For example, when declaring a method that depends on a nonexistent method, the first event indicates the new method is in RECOVERABLE_DEFINED status. When the dependency appears, the event list may contain another event for the dependent snippet, transitioning from RECOVERABLE_DEFINED to VALID, with causeSnippet pointing to the dependency declaration.

isSignatureChange() helps distinguish signature changes from implementation changes. For example, when changing only the body of fee(int) while keeping the signature identical, JShell replaces the old snippet without treating it as a signature change. When a declaration's signature changes, snippets referencing that declaration must be rechecked.

## 8. Complete Example with the JShell API

The following program creates a JShell session, declares a method with a missing dependency, adds the dependency, calls the method, and then drops the dependency. The program prints the snippet's status after each step.

File InspectDependencies.java:

~~~java
import jdk.jshell.JShell;

public class InspectDependencies {
    public static void main(String[] args) {
        try (JShell shell = JShell.create()) {
            var declaration = shell.eval(
                    "int calculate() { return missing(); }"
            );

            System.out.println(
                    "Before dependency: "
                    + shell.status(declaration.get(0).snippet())
            );

            var dependency = shell.eval(
                    "int missing() { return 42; }"
            );

            System.out.println(
                    "After dependency: "
                    + shell.status(declaration.get(0).snippet())
            );

            var result = shell.eval("calculate()");
            System.out.println(
                    "calculate() = " + result.get(0).value()
            );

            shell.drop(dependency.get(0).snippet());

            System.out.println(
                    "After drop: "
                    + shell.status(declaration.get(0).snippet())
            );
        }
    }
}
~~~

Compile and run on a JDK with the jdk.jshell module:

~~~bash
javac --add-modules jdk.jshell InspectDependencies.java
java --add-modules jdk.jshell -cp . InspectDependencies
~~~

Stdout:

~~~text
Before dependency: RECOVERABLE_DEFINED
After dependency: VALID
calculate() = 42
After drop: RECOVERABLE_DEFINED
~~~

The example illustrates the dependency lifecycle: the dependent declaration is held in a recoverable state, transitions to VALID when the dependency appears, executes successfully, and then returns to a recoverable state when the dependency is dropped.

In a modular application, declare the tool module:

~~~java
module com.acme.jshell.inspector {
    requires jdk.jshell;
}
~~~

This is the API for integrating JShell into a Java program. If you only want interactive experimentation, you can run the jshell command directly from the JDK.

## 9. Useful JShell Commands When Inspecting Dependencies

| Command | Purpose |
|---|---|
| /list | List snippets in the session |
| /list -all | List overwritten or dropped snippets as well |
| /vars | List variables |
| /methods | List methods |
| /types | List types |
| /drop <snippet-id> | Remove a snippet by ID |
| /help | View help |
| /exit | End the session |

A practical inspection workflow:

1. Use /list to find the snippet ID of the declaration to modify or remove.
2. Identify which snippets call that method or reference that type.
3. If updating a method body, keep the signature identical when you want existing callers to continue working.
4. If adding an overload, check argument types to determine which method is selected.
5. If removing a dependency, check the status of dependent snippets via the JShell API or re-enter a compatible dependency.
6. Re-evaluate expressions that stored results when values need to be recalculated.
7. Re-run important calls and verify the new results.

## 10. Common Mistakes

| Misconception | Correct Understanding |
|---|---|
| Redeclaring a variable automatically recalculates all dependent variables | Other variables already stored old results; expressions must be re-evaluated to update them |
| Modifying a method body requires redeclaring every method that calls it | When the signature remains unchanged, subsequent calls can use the new body |
| Changing the return type creates an overload | The return type is not part of the method signature and is not used to distinguish overloads |
| Adding a method with the same name always replaces the old method | Different parameter lists create overloads; the old method can still exist |
| RECOVERABLE_DEFINED means the snippet ran successfully | The snippet still has unresolved references and cannot yet be used normally |
| /drop only deletes a line from history | The command removes the snippet from session state and can affect dependent snippets |
| Only the event for the newly entered snippet needs checking | The event list can also contain dependent snippets that were re-evaluated |

When redeclaring in JShell, identify the exact snippet to change, distinguish same-signature replacement from overloading, and monitor the status of dependent snippets. JShell helps detect and recover dependencies at the declaration level; previously computed values still need to be re-evaluated when you want new results.