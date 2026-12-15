# Single Underscore Cannot Be Used as an Ordinary Identifier in Java

## Objective

In Java, the underscore character (`_`) can appear in variable names, method names, class names, and in certain language constructs. However, a standalone underscore is not an ordinary identifier.

Starting from Java 9, `_` is a reserved keyword, so it cannot be used as the name of a variable, parameter, method, class, or ordinary identifier component. Starting from Java 22, Java further standardized **unnamed variables** and **unnamed patterns**: `_` is used in certain syntactic positions to indicate a value that is intentionally unused. This new usage does not turn `_` into a referencable identifier name.

## 1. What is an identifier in Java?

An identifier is a name given to elements such as:

- Local variables, instance variables, and static variables.
- Method, constructor, or lambda parameters.
- Classes, interfaces, enums, and records.
- Methods, constructors, and data fields.
- Packages and other named components in a program.

Identifiers allow a program to refer to the right component within its allowed scope. For example:

~~~java
int totalCount = 10;
String user_name = "Lan";

class OrderService {
    void processOrder() {
        System.out.println(user_name);
    }
}
~~~

The names `totalCount`, `user_name`, `OrderService`, and `processOrder` are meaningful identifiers in source code. Java is case-sensitive, so `totalCount` and `TotalCount` are two different names.

## 2. Rule for a standalone underscore

Starting from Java 9, `_` is reserved as a keyword. Consequently, it cannot be used as an ordinary identifier.

For example, the following declarations are invalid:

~~~java
int _ = 10;

class _ {
}

void _() {
}
~~~

The compiler rejects these declarations because `_` is no longer allowed as an ordinary identifier name.

This rule applies to a standalone name in many positions, not only variable names. You cannot name an ordinary class, method, field, or parameter with just a single underscore.

### Names containing underscores remain valid

Reserving `_` does not mean Java forbids the underscore character in all identifiers. Names containing additional characters can still be valid:

~~~java
int _count = 10;
int count_ = 20;
int user_name = 30;
int __ = 40;
~~~

These names do not consist solely of a single `_` character, so they do not violate the Java 9 reservation rule. When writing application code, choose meaningful descriptive names rather than overusing underscores or choosing hard-to-read names.

## 3. Using underscores in names and numbers

Distinguish underscores in identifiers from underscores in certain literal forms.

### Underscores in identifiers

An underscore can appear at the start, middle, or end of an identifier as long as the name still satisfies Java's identifier rules and is not the single character `_` itself:

~~~java
String _firstName = "An";
String last_name = "Binh";
String account_id_ = "A102";
~~~

These are distinct identifiers and can be used like ordinary variable names.

### Underscores in numeric literals

Java allows underscores to group digits in numeric literals, making long values easier to read:

~~~java
int oneMillion = 1_000_000;
long hexValue = 0xCAFE_BABE;
int binaryValue = 0b1010_0001;
~~~

In these examples, the underscore is only a digit separator within a numeric literal. It is not an identifier and is unrelated to using `_` as a variable name.

## 4. Unnamed variables and unnamed patterns since Java 22

Starting from Java 22, unnamed variables and unnamed patterns became an official Java feature. They allow explicitly signaling that a value is declared or matched without needing to be used in the remainder of the program.

This is an intentional use of the `_` symbol, distinct from naming ordinary variables.

### Unnamed variables

An unnamed variable can be declared in Java-supported contexts, such as a local variable or an enhanced for loop variable:

~~~java
int processed = 0;

for (int _ : List.of(10, 20, 30)) {
    processed++;
}

System.out.println(processed);
~~~

The loop variable receives each element, yet the program does not need to read the element's value. The `_` symbol clearly expresses the intent to ignore that value.

An unnamed variable cannot be referenced like a named variable. For example, even though declaring an unnamed variable can be valid in Java 22+, attempting to read its value using `_` remains invalid:

~~~java
int _ = 10;
System.out.println(_); // Invalid: unnamed variable cannot be referenced
~~~

### Unnamed patterns

An unnamed pattern lets you ignore a component when testing or deconstructing a value via pattern matching. Example with a record:

~~~java
record Point(int x, int y) {
}

Object value = new Point(7, 9);

if (value instanceof Point(int _, int y)) {
    System.out.println(y);
}
~~~

The pattern matches a `Point` object. The first component is checked to be of type `int` without being bound to a usable name; the second component is bound to the variable `y` so the program can read its value.

This syntax clearly indicates which components are needed and which are intentionally ignored.

### Common contexts

| Context | Meaning of `_` |
|---|---|
| Local variable declaration | Receives a value without creating a name to reference |
| Enhanced for | Receives loop element when the value is not needed |
| Lambda parameter | Ignores an unnecessary parameter |
| Catch parameter | Receives an exception without needing a reference to the exception object |
| Try-with-resources | Manages and auto-closes a resource even when the resource variable is unused in the body |
| Pattern matching | Ignores a matched component or value |

These usages require a source level that supports unnamed variables and unnamed patterns, namely Java 22 or later. They still obey the specific syntactic scope of each context.

## 5. Complete example with Java 22+

File `UnderscoreIdentifierDemo.java`:

~~~java
import java.util.List;

public class UnderscoreIdentifierDemo {
    record Point(int x, int y) {
    }

    public static void main(String[] args) {
        int processed = 0;

        for (int _ : List.of(10, 20, 30)) {
            processed++;
        }

        Object value = new Point(7, 9);

        if (value instanceof Point(int _, int y)) {
            System.out.println("processed=" + processed);
            System.out.println("y=" + y);
        }
    }
}
~~~

Compile and run with JDK 22 or later:

~~~bash
javac --release 22 UnderscoreIdentifierDemo.java
java UnderscoreIdentifierDemo
~~~

Standard output:

~~~text
processed=3
y=9
~~~

The example demonstrates two appropriate uses of underscore: a loop that does not need each element's value and a record pattern that does not need the first component. The program can still use the second component via the name `y`.

## 6. Common errors and how to fix them

| Syntax or situation | Result | How to fix |
|---|---|---|
| Using `_` as an ordinary variable name | Invalid | Choose a meaningful name such as `count` or `unusedValue` if you actually need to reference it |
| Using `_` as a class or method name | Invalid | Name the class or method according to identifier rules |
| Declaring an unnamed variable then trying to read `_` | Invalid | If you need to use the value, give it an ordinary variable name |
| Using unnamed variables at a source level prior to Java 22 | Not supported by the language | Choose an ordinary variable name when older source-level compatibility is needed |
| Confusing `user_name` with a name consisting only of `_` | Misunderstanding of the rule | Distinguish multi-character identifiers from the unnamed symbol |

### Comparison example

~~~java
int _count = 1;  // Valid identifier name
int count_ = 2;  // Valid identifier name
int __ = 3;      // Valid identifier name
int _ = 4;       // Unnamed variable since Java 22, not an ordinary name

System.out.println(_count);
System.out.println(count_);
System.out.println(__);
// Cannot write System.out.println(_);
~~~

## 7. Notes when reviewing and upgrading source code

When reviewing current Java code, check underscore usage according to its context:

- Do not use a single `_` as an ordinary identifier name.
- Use a clear variable name if the value needs to be read or modified.
- Only use unnamed variables or unnamed patterns in syntactic positions supported by Java.
- Check the project's source level and JDK version before using the new unnamed syntax.
- Do not reference an unnamed variable in an expression, because it provides no name to access the value.
- Do not confuse digit separators in literals with the unnamed symbol.

When migrating code to Java 9 or later, legacy identifiers consisting solely of a single underscore must be renamed to comply with the keyword rule. In Java 22 or later code, `_` can be used in supported unnamed contexts to clearly indicate values that do not need to be used.

## 8. Key takeaways checklist

- A standalone `_` is not an ordinary identifier in Java 9 or later.
- Names such as `_count`, `user_name`, `count_`, and `__` can still be valid identifiers.
- Java 22 standardized unnamed variables and unnamed patterns, using `_` to discard values in supported contexts.
- An unnamed variable cannot be read or referenced via the `_` symbol.
- Underscores in numeric literals act solely as digit separators.
- Always check the source level when using new language features.

Understanding the distinction between ordinary identifiers and unnamed syntax helps prevent compile errors, clarifies code intent, and ensures modern Java features are used accurately.