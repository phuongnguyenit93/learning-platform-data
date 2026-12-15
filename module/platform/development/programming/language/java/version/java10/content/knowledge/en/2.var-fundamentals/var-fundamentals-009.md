# Local Variable Scope and Name Shadowing with `var` in Java

**Topic:** `var` Fundamentals (Java 10 and later). The rules below still apply in modern Java; complete programs are written to run on Java 17+.

## 1. `var` only infers the type; it does not change scope

`var` lets the compiler infer the **static type** of a local variable from its initializer expression:

~~~java
var quantity = 3;           // type int
var title = "Java";         // type String
var prices = new int[]{5, 8}; // type int[]
~~~

Once inferred, the variable's type is fixed. For example, `quantity = 4;` is valid while `quantity = "bốn";` is invalid. `var` does not turn Java into a dynamically typed language, does not automatically make a variable `final`, and **does not create an extra scope**. Rules for naming, accessibility, and where a variable goes out of scope are identical to writing an explicit type (`int quantity = 3;`).

To infer the type, the variable must have an appropriate initializer expression. Declarations such as `var x;` and `var x = null;` do not compile; for a `null` value, write an explicit type if needed: `String x = null;`.

## 2. Scope runs from the declaration to the end of the enclosing block

**Local variables** are declared inside a method body, constructor, or statement block. Their scope is determined by the source structure, primarily by curly braces `{ ... }`:

- A variable declared in a block can be referenced only at valid locations after the declaration **inside that block** and nested sub-blocks without name conflicts.
- A variable cannot be used before it is declared, or after the block containing its declaration has ended.
- A local variable must be definitely assigned before being read (*definite assignment*). With `var`, the requirement to initialize right at declaration is even stricter.

The following example **only illustrates a scope error** and is not a standalone compilable program:

~~~java
if (true) {
    var message = "Inside if";
    System.out.println(message); // valid
}
// System.out.println(message);  // error: message is out of scope
~~~

Curly braces create a new block, yet not every pair of braces introduces a new variable name that can collide with an outer local variable. The rules for redeclaring the same name are explained in section 4.

### Scope in common constructs

| Declaration position | Region where the variable can be used |
| --- | --- |
| `var x = ...;` inside a method body | From the declaration to the end of the enclosing block, except positions violating assignment rules |
| `var x = ...;` inside an `if`/`else` block with braces | That branch's block; cannot be used outside the branch |
| `for (var i = 0; ...; i++)` | Condition, update, and loop body; cannot be used after the `for` loop |
| `for (var item : items)` | Body of the `for-each` loop; cannot be used after the loop |
| `try (var resource = ...)` | Resource declaration section and the associated `try` body; `resource` cannot be used in `catch`/`finally` |
| Lambda parameter `(var x) -> ...` | Lambda expression or block body; `var` syntax for lambda parameters is supported since Java 11 |

`var` also cannot be used in place of a field type, method return type, or regular method parameter. The lambda parameter case in the last row of the table is a currently supported exception.

## 3. Runnable example: block scope, `if`, `for`, and field access

Save the following snippet as **`VarScopeDemo.java`**:

~~~java
public class VarScopeDemo {
    private final String label = "FIELD";

    public static void main(String[] args) {
        new VarScopeDemo().run();
    }

    void run() {
        var label = "LOCAL";
        System.out.println(label);
        System.out.println(this.label);

        if (label.startsWith("L")) {
            var detail = "IN_IF";
            System.out.println(detail);
        }

        for (var index = 0; index < 2; index++) {
            System.out.println("index=" + index);
        }

        {
            var temp = "BLOCK";
            System.out.println(temp);
        }

        var temp = "OUTER";
        System.out.println(temp);
    }
}
~~~

Compile and run:

~~~bash
javac VarScopeDemo.java
java VarScopeDemo
~~~

Exact output:

~~~text
LOCAL
FIELD
IN_IF
index=0
index=1
BLOCK
OUTER
~~~

How to read the program:

1. `var label = "LOCAL";` sits inside `run` and shares the name of the `label` field. The unqualified name `label` refers to the local variable; `this.label` refers to the object's field, printing two different values.
2. `detail` exists only inside the `if` block. Moving `System.out.println(detail);` after the closing `}` of the `if` block prevents compilation.
3. `index` is declared in the `for` initializer; it can be used in the condition, increment, and loop body, but cannot be used after the loop.
4. The first `temp` is in the nested inner block. Once that block ends, its scope ends. Declaring `var temp = "OUTER";` afterward is therefore valid: the two scopes do not overlap at the declaration point.

A quick note: **variable name scope** is a concept about where source code can reference a name; it is not synonymous with an object's lifetime or when the garbage collector frees memory.

## 4. Name shadowing and duplicate declarations

**Name shadowing** occurs when a declaration in a closer scope prevents a simple name from directly referring to a declaration in an enclosing scope. With `var`, the classic case is a **local variable shadowing a field of the same name**:

~~~java
class Account {
    private String status = "FIELD";

    void printStatus() {
        var status = "LOCAL";  // shadows field status
        System.out.println(status);      // LOCAL
        System.out.println(this.status); // FIELD
    }
}
~~~

This is an **illustrative snippet** inside a class, without a standalone `main`. Using `this.status` makes it explicit that you want to read the field. Method parameters can also shadow fields of the same name.

**Do not confuse field shadowing with redeclaring a local variable:** Java forbids declaring another local variable with the same name in a nested block while the outer block's local variable is still in scope. Example that **does not compile**:

~~~java
void invalid() {
    var score = 10;
    {
        // var score = 20; // ERROR: outer local score is still in scope
    }
}
~~~

Similarly, within a method body, you cannot declare a local variable with the same name as a method parameter:

~~~java
void invalid(int score) {
    // var score = 20; // ERROR: collides with parameter name score
}
~~~

The two examples above are **rule-illustration snippets**; the offending lines are commented out. If you want two local variables with the same name, place them in **two independent blocks with non-overlapping scopes**:

~~~java
{
    var score = 10;
    System.out.println(score);
}
{
    var score = 20; // valid: score from the previous block is already out of scope
    System.out.println(score);
}
~~~

In real code, choose names that express their roles (`localStatus`, `savedStatus`, `currentScore`) instead of intentionally reusing the same name in multiple places. When a parameter name intentionally matches a field (e.g., in constructors or setters), use `this.field = field;` to avoid ambiguity.

## 5. Runnable example: parameter shadowing a field and lambda using a `var` variable

Save as **`ShadowingDemo.java`**:

~~~java
public class ShadowingDemo {
    private final int count = 100;

    void show(int count) {
        System.out.println("parameter=" + count);
        System.out.println("field=" + this.count);
    }

    public static void main(String[] args) {
        var demo = new ShadowingDemo();
        demo.show(3);

        var base = 7;
        Runnable printBase = () -> System.out.println("base=" + base);
        printBase.run();
    }
}
~~~

Run:

~~~bash
javac ShadowingDemo.java
java ShadowingDemo
~~~

Output:

~~~text
parameter=3
field=100
base=7
~~~

In `show(int count)`, the parameter `count` shadows the field `count`, so `this.count` is used to refer to the field. In `main`, `base` is a local variable inferred as type `int`. The lambda can **capture** that local variable because `base` is *effectively final* (assigned once and never reassigned). If you add `base = 8;` after the declaration while still capturing it in the lambda, the code will not compile. Writing `var` does not waive the lambda *final/effectively final* rule.

A lambda may declare parameters with `var` (e.g., `(var a, var b) -> a + b`) when all parameters are declared consistently; naming a lambda parameter the same as a local variable currently in an enclosing scope is also forbidden. These rules still apply in modern Java.

## 6. Common mistakes and how to fix them

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Using a variable declared in `if` after the `if` block ends | Outside the block's scope | Declare outside if needed in both places; assign values along appropriate branches |
| Using `index` after `for (var index = ... )` | The loop-initializer variable's scope has ended | Compute/store the value needed after the loop into an outer variable |
| Declaring `var count` in a sub-block while an outer local `count` is still in scope | Java forbids two same-named local variables in nested scopes | Rename the inner variable or reuse the outer one appropriately |
| Assuming `var status` automatically reads the `status` field | New declaration shadows the field | Use `this.status` to read the field or rename the local variable |
| `var value;` or `var value = null;` | No initializer type to infer | Assign a concrete value at declaration, or write an explicit type |
| Reassigning a `var` variable captured by a lambda | Lambdas only capture `final` or *effectively final* local variables | Keep the variable unassigned afterward, or create a separate variable for changing computations |
| Assuming `var` changes type on a later assignment | Type is inferred at compile time | Choose a suitable explicit type or create a new variable |

When accessing a name, check in order: **where was it declared, is it still in scope on the current line, and is a same-named field being shadowed?** Then check whether it has been definitely assigned and whether the type inferred for `var` fits the operation.

## 7. Self-check

1. In `for (var i = 0; i < 3; i++)`, why can you use `i` in the condition and loop body, yet not on the line after the loop?
2. Why can `var name = "local";` inside a method share the name of a field `name`, while `var name` in a sub-block generally cannot share the name of an outer block's local `name`?
3. If you want to print a field when a method parameter has the same name, what syntax do you use?
4. Why can a lambda read `var base = 7;` yet report an error if `base` is reassigned?

**Brief answers:** (1) `i` exists only within the scope of the `for` construct; (2) Java allows locals/parameters to shadow fields, but forbids duplicate local variable declarations in nested overlapping scopes; (3) `this.name` in an instance method; (4) local variables captured by a lambda must be `final` or *effectively final*.