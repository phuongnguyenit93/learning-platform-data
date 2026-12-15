# Using final or effectively final Variables in try-with-resources

## Objective

Starting in Java 9, the try-with-resources statement can accept a resource variable that was already declared and initialized outside:

~~~java
BufferedReader reader = createReader();

try (reader) {
    // Read data
}
~~~

This style is useful when a resource needs to be prepared before the try block, passed in from elsewhere, or checked before opening. A variable placed in the resource specification must be final or effectively final, and its type must implement AutoCloseable.

## 1. final and effectively final

These two concepts describe whether a variable is reassigned or not.

- **final:** a variable declared with the final keyword. Once assigned a value, the variable cannot point to a different object.
- **Effectively final:** a variable without the final keyword, but used like a final variable: after its initialization or single definite assignment, there is no reassignment and no increment or decrement operation on the variable itself.

Example:

~~~java
final BufferedReader fixedReader =
        new BufferedReader(new StringReader("fixed"));

BufferedReader effectiveReader =
        new BufferedReader(new StringReader("effective"));
~~~

Both variables can be used directly in the resource header:

~~~java
try (fixedReader) {
    System.out.println(fixedReader.readLine());
}

try (effectiveReader) {
    System.out.println(effectiveReader.readLine());
}
~~~

fixedReader is an explicit final variable. effectiveReader is an effectively final variable because it is not reassigned after initialization.

A variable declared first and assigned exactly once can also be effectively final, provided it is definitely assigned before use:

~~~java
BufferedReader reader;
reader = new BufferedReader(new StringReader("ready"));

try (reader) {
    System.out.println(reader.readLine());
}
~~~

The final keyword does not make an object immutable. It only prevents reassigning the variable so that it references a different object. Operations that mutate the internal state of the object can still be performed. For example, calling reader.readLine() changes the read position of the BufferedReader, but does not reassign the reader variable.

## 2. Using an Existing Variable in try-with-resources

The basic syntax places the resource variable name inside the parentheses of try:

~~~java
BufferedReader reader =
        new BufferedReader(new StringReader("Java resource"));

try (reader) {
    String line = reader.readLine();
    System.out.println(line);
}
~~~

At compile time, Java checks the following conditions:

1. The variable is definitely initialized at the start of the try statement.
2. The variable is final or effectively final.
3. The type of the variable implements AutoCloseable. Closeable extends AutoCloseable, so classes such as BufferedReader also satisfy this condition.
4. The resource specification references an existing variable, such as try (reader).

When the try block finishes, Java automatically calls close() on the resource. The variable declared outside remains in scope after the try block, but the object it references has already been closed. Do not continue using that resource as if it were still open.

## 3. Complete Runnable Example

File TryWithResourcesVariables.java:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.StringReader;

public class TryWithResourcesVariables {
    public static void main(String[] args) throws IOException {
        final BufferedReader finalReader =
                new BufferedReader(new StringReader("explicit final"));

        try (finalReader) {
            System.out.println(finalReader.readLine());
        }

        BufferedReader effectiveReader =
                new BufferedReader(new StringReader("effectively final"));

        try (effectiveReader) {
            System.out.println(effectiveReader.readLine());
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 TryWithResourcesVariables.java
java TryWithResourcesVariables
~~~

Expected output:

~~~text
explicit final
effectively final
~~~

The example illustrates two ways to satisfy the same rule: declaring final explicitly or letting the variable be effectively final. Both resources are closed automatically when their respective blocks end.

## 4. Using Multiple Resource Variables

Multiple externally declared variables can be listed, separated by semicolons:

~~~java
BufferedReader reader =
        new BufferedReader(new StringReader("input"));
StringWriter writer = new StringWriter();

try (reader; writer) {
    writer.write(reader.readLine());
}

System.out.println(writer.toString());
~~~

Each variable used as a resource must satisfy the final or effectively final requirement and have a type that implements AutoCloseable. Java closes the resources in the reverse order in which they are listed: writer is closed first, followed by reader.

## 5. When Is a Variable No Longer Effectively Final?

A variable is no longer effectively final if there is a reassignment after initialization. For example, after executing reader = anotherReader, reader cannot be used in try (reader) because the variable has been reassigned.

Operations that directly increment or decrement a variable, such as count++, ++count, count--, or --count, are also incompatible with the effectively final rule. A compound assignment such as count += 1 is also a reassignment.

Distinguish between these two situations:

- reader.readLine() or reader.close() invokes a method on the object; they do not reassign the reference variable.
- reader = anotherReader changes the object that the variable references; this operation breaks effectively final.

If a resource needs to be replaced with a different object, use a new variable appropriate for that resource's lifecycle. If a variable must be explicitly protected from reassignment, declare it with final.

## 6. Lifecycle and Exception Handling

Try-with-resources automatically closes resources when the try block finishes, even if the block throws an exception or exits via return, break, or continue. With multiple resources, closing occurs in the reverse order of declaration or listing.

If the try body throws an exception and close() also throws an exception, the exception from the body remains the primary exception. The exception thrown while closing is recorded as a suppressed exception and can be retrieved with getSuppressed() on the primary exception. If the body does not throw an exception but close() fails, the exception from the closing operation is propagated.

The final or effectively final rule only controls reassignment of the resource variable. It does not change the automatic resource closing and exception-handling mechanism of try-with-resources.

## 7. Common Errors

| Situation | Result or Resolution |
|---|---|
| Using try (reader) when the variable has been reassigned | Does not compile because the variable is no longer effectively final. |
| Thinking the object cannot mutate its state | Misconception. Methods that mutate object state can be called; only variable reassignment is prevented. |
| Using the variable after the try block finishes | The variable may still be accessible, but the resource is already closed. |
| Using a type that does not implement AutoCloseable | That type cannot be used as a try-with-resources resource. |
| Using a variable that is not definitely initialized | Does not compile because the resource has no value at the point of use. |

## 8. Implementation Checklist

Before using an externally declared variable in try-with-resources, verify that:

- The variable is definitely initialized before the try statement.
- The variable is declared final or is not reassigned, making it effectively final.
- The object's type implements AutoCloseable.
- No code needs to use the resource after the try block has closed it.
- If multiple resources are listed, the reverse closing order matches the dependency relationships among them.

The try (resourceVariable) syntax helps manage the lifecycle of a resource prepared outside the try block while preserving the automatic closing and exception-handling mechanisms of try-with-resources.