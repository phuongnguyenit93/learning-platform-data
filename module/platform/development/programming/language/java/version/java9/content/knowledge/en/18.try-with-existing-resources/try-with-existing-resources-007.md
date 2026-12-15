# Avoiding Use of Closed Resources via External References

## 1. The Problem to Avoid

In Java, a resource such as a `Reader`, `InputStream`, `Socket`, or `Connection` typically represents a resource with a finite lifecycle. When a resource is closed via `close()`, the object still exists in memory and variables still hold references to it, but the object is no longer in a state where it can be used as before.

This easily causes bugs when a variable is declared outside a `try` block, registered in try-with-resources, and then continues to be used through that variable or another reference after the block ends.

Java 9 allows placing a previously declared variable in the resource header of try-with-resources if that variable is `final` or *effectively final*:

```java
BufferedReader reader = ...;

try (reader) {
    // Use reader while the resource is still open.
}

// reader is still in scope, but the resource is already closed.
```

This syntax helps manage an existing resource variable without redeclaring it in `try (...)`. However, it does not extend the lifetime of the resource. When control leaves the `try` block, Java automatically calls `close()`.

## 2. A Remaining Reference Does Not Mean the Resource Is Still Open

A Java variable stores a reference to an object. Closing a resource acts on the object itself; it does not clear the reference pointing to that object.

If two variables point to the same object:

```java
BufferedReader reader = ...;
BufferedReader alias = reader;
```

then `reader` and `alias` are two references to the same `BufferedReader`. When try-with-resources closes the object through `reader`, the object that `alias` points to is also closed. Java neither sets `alias` to `null` nor creates an independent copy of the resource.

Therefore, all of the following situations must be avoided:

- Calling read, write, or resource-access methods via the original variable after the try-with-resources block finishes.
- Keeping an alias in another variable, field, collection, or object and using that alias after the resource has closed.
- Returning or passing a reference out of a method when that method has already closed the resource.
- Passing a reference into a callback or asynchronous task that may run after the try block finishes.

Depending on the resource type, operations after closing may throw `IOException`, `SQLException`, `IllegalStateException`, or another exception according to the class contract. Do not rely on a specific error message to determine resource state.

## 3. Example: An Alias Pointing to a Closed Resource

The following example uses the Java 9 try-with-resources syntax for existing variables. Two variables `reader` and `alias` point to the same `BufferedReader`. After the `try` block ends, an operation via `alias` fails because the object has already been closed.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.StringReader;

public class ClosedResourceReferenceDemo {
    public static void main(String[] args) throws IOException {
        BufferedReader reader =
                new BufferedReader(new StringReader("Java 9 try-with-resources"));
        BufferedReader alias = reader;

        try (reader) {
            System.out.println(reader.readLine());
        }

        try {
            alias.readLine();
        } catch (IOException ex) {
            System.out.println("Cannot read: resource is already closed.");
        }
    }
}
```

Save the source code in `ClosedResourceReferenceDemo.java`, then compile and run with Java 17 or later:

```bash
javac --release 17 ClosedResourceReferenceDemo.java
java ClosedResourceReferenceDemo
```

Output:

```text
Java 9 try-with-resources
Cannot read: resource is already closed.
```

The first line is printed while the resource is open. When the `try` block ends, Java calls `reader.close()`. Because `alias` still points to the same object, `alias.readLine()` executes on a closed `BufferedReader` and throws `IOException`. The program catches the exception and prints a stable message defined by the example itself, independent of JDK message wording.

## 4. How to Organize Lifecycles Safely

### Prefer Declaring Resources Directly Inside try-with-resources

When a resource is created and used only within a single operation, declare it in the resource header. The variable scope is confined to the try block, helping prevent accidental use after closing:

```java
try (BufferedReader reader =
         Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line = reader.readLine();
    process(line);
}
```

The corresponding imports are required:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
```

### If Using a Previously Declared Variable, Use It Only Inside the Managed Block

When you need to use the Java 9 `try (resource)` syntax, ensure the variable is `final` or *effectively final* and all operations on the resource complete before leaving the block:

```java
BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);

try (reader) {
    process(reader.readLine());
}

// Do not call reader.readLine() or use an alias of reader here.
```

Do not reassign the resource variable before or during use in a way that breaks *effectively final*. This Java 9 syntax only helps reuse an existing variable; it does not turn a resource into an object that can be used indefinitely.

### Do Not Close Resources Owned by the Caller

A method receiving a resource from elsewhere needs clear ownership. If the method only borrows the resource for processing, it should not close the resource itself. The party that creates and owns the resource is responsible for closing it:

```java
static void printFirstLine(BufferedReader reader) throws IOException {
    System.out.println(reader.readLine());
}

static void run(Path path) throws IOException {
    try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        printFirstLine(reader);
    }
}
```

In this example, `run` creates and owns `reader`, so `run` manages closing. `printFirstLine` only uses the passed-in resource and does not close it. If a method is designed to take ownership and close a resource, the method's contract must state that clearly.

### When a Resource Must Be Used Across Multiple Stages

If a resource must be used across multiple steps, place those steps in the same managed scope and close the resource only after its final use. If the lifecycle actually belongs to another component, let the owning component manage closing; do not keep an alias expecting the resource to stay open after the owner has closed it.

## 5. Key Points About try-with-resources

- The resource type must implement `AutoCloseable`; `Closeable` is a common subtype in I/O.
- Java automatically calls `close()` when the try block finishes, even when a `return` or exception causes control to leave the block.
- When declaring multiple resources, Java closes them in the reverse order of declaration.
- If the try body throws an exception and the close operation also throws an exception, the exception from the body is kept as the primary exception; the exception thrown during closing is recorded as a *suppressed exception*.
- Variables and aliases may still be syntactically accessible after closing. Variable accessibility does not prove the resource state is still valid.
- Do not manually call `close()` inside the block and then continue using the resource. Double closing is also not guaranteed to be safe for every `AutoCloseable` type.

## 6. Code Review Checklist

1. Identify which component creates and owns the resource.
2. Identify the point where try-with-resources will call `close()`.
3. Look for aliases, fields, collections, callbacks, or tasks that might hold references to the same object.
4. Ensure all operations on the resource finish before the closing point.
5. If a method only borrows a resource, do not close the resource inside that method.
6. If a method takes ownership, clearly document the closing responsibility in the API contract.
7. Prefer narrow resource scopes so the lifecycle can be read directly from the code structure.

Core principle: after try-with-resources finishes, treat the resource as closed across all references to that same object. To continue using one, you need a new resource or a managed scope with a longer lifetime and clearly defined ownership.