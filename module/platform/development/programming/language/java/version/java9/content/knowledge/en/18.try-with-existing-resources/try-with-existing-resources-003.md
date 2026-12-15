# Variable Scope and Ownership of Closed Resources

In Java, **variable scope** determines where in the source code a variable name may be referenced. **Resource lifecycle** determines when a resource such as an input stream, output stream, or connection must be closed. The two concepts are related but not identical: a variable can remain in scope after the resource it references has already been closed.

Java 9 extended the **try-with-resources** syntax to directly use a variable declared outside the `try` block, provided that the variable is `final` or *effectively final*. Understanding scope and closing responsibility properly helps prevent bugs such as using a resource after it is closed, closing a caller's resource by mistake, and resource leaks.

## Objectives

- Identify the scope of local variables, parameters, loop variables, `catch` variables, and resource variables.
- Distinguish variable name scope from object lifetime and open/closed resource state.
- Understand the `final` or *effectively final* requirement when using an existing variable in try-with-resources since Java 9.
- Identify which code is responsible for calling `close()` and how to handle resources borrowed from elsewhere.

## 1. Variable Scope, Object Lifetime, and Resource State

The following three concepts must be kept separate:

| Concept | Meaning | Example |
| --- | --- | --- |
| Variable scope | Region of source code where a variable name can be validly used | A variable declared inside a `{}` block can only be used inside that block and nested inner blocks |
| Object lifetime | Duration during which an object exists and can be referenced | An object can continue to be used via another reference after the original local variable goes out of scope |
| Resource state | Whether the resource is still open or closed | A `BufferedReader` may already be closed even though the `reader` variable is still in scope |

Scope is checked at compile time. Closing a resource is an action that happens at runtime. `close()` does not delete a variable, set the variable to `null`, or automatically cause the variable to leave scope.

An object no longer being referenced may make it eligible for garbage collection, but the timing of collection is nondeterministic. Do not use garbage collection as a substitute for closing resources tied to operating system handles or external services.

## 2. Scope of Common Variable Kinds

### 2.1. Local Variables in a Block

A variable declared inside a block can only be referenced from its declaration point to the closing `}` of that block. Nested inner blocks can use an outer block's variable if that variable is still in scope.

~~~java
if (ready) {
    int count = 1;
    System.out.println(count);
}

// count is no longer in scope here.
~~~

A local variable must be definitely assigned a value before being read. Java does not automatically assign default values to local variables. By contrast, object fields and `static` variables have type-specific default values if not explicitly initialized.

### 2.2. Method and Constructor Parameters

A parameter is scoped to the body of its corresponding method or constructor. Each method invocation has its own execution with that call's parameter values. A parameter cannot be referenced outside the body where it is declared.

### 2.3. Loop Variables

For a variable declared directly in the initialization section of a `for` loop, its scope includes the condition, the update section, and the loop body. The variable is no longer available after the loop.

~~~java
for (int index = 0; index < 3; index++) {
    System.out.println(index);
}

// index is not in scope here.
~~~

A variable declared in a `for-each` loop is also usable only within the loop body:

~~~java
for (String name : names) {
    System.out.println(name);
}

// name is not in scope here.
~~~

### 2.4. Exception Catch Variables

A variable declared in `catch` is scoped only to that `catch` block. It can be used to log, inspect the cause, or handle the exception; it cannot be referenced after the `catch` block ends.

~~~java
try {
    readFile();
} catch (IOException exception) {
    System.err.println(exception.getMessage());
}

// exception is not in scope here.
~~~

### 2.5. Resource Variables Declared in try-with-resources

When a resource is declared directly in the `try` header, the resource variable is available only in subsequent resource declarations and the `try` body. It is not available in an accompanying `catch` or `finally` block.

~~~java
try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    System.out.println(reader.readLine());
} catch (IOException exception) {
    System.err.println(exception.getMessage());
}

// reader is not in scope here.
~~~

### 2.6. Fields and Local Variables with the Same Name

A field belongs to an object or class; its accessibility scope is determined by its declaration location and access modifier. A local variable can shadow a field with the same name inside a method. Use `this.fieldName` to explicitly refer to the object's field when needed.

~~~java
public class Counter {
    private int value;

    public void setValue(int value) {
        this.value = value;
    }
}
~~~

Within an overlapping scope region, Java does not allow redeclaring a local variable with a name already used by another local variable in an enclosing scope. This prevents ambiguity about which variable is being referenced.

### 2.7. Variables Used by Lambdas

A lambda can read an enclosing local variable or parameter if that variable is `final` or *effectively final*. A variable is considered *effectively final* when, after its initial assignment, the program does not reassign it and does not increment or decrement it with `++` or `--`.

~~~java
String prefix = "file-";
names.forEach(name -> System.out.println(prefix + name));
~~~

The example above is valid because `prefix` is not reassigned. If `prefix` is changed after initialization, the lambda cannot capture that variable in this way.

## 3. Managing Resources with try-with-resources

### 3.1. Auto-Closeable Resources

Try-with-resources is designed for objects implementing `AutoCloseable`. `Closeable` is an interface that extends `AutoCloseable` and is commonly used for I/O streams. The `close()` method releases the resource managed by the object, such as a file descriptor, socket, or connection.

When exiting the `try` body, Java automatically calls `close()` for registered resources, even if the `try` body exits via `return` or throws an exception. This is the preferred way to manage closeable resources.

### 3.2. Resource Declaration Syntax

You can declare and initialize a resource directly in the `try` header:

~~~java
try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line = reader.readLine();
    System.out.println(line);
}
~~~

When the closing brace of the `try` block is reached, `reader.close()` is called automatically. The `reader` variable declared in the header is scoped only within that try-with-resources construct.

### 3.3. Java 9 Extension: Using an Externally Declared Variable

Since Java 9, the try-with-resources header can directly reference a previously declared resource variable. The variable must be `final` or *effectively final*, and its type must implement `AutoCloseable`.

~~~java
BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);

try (reader) {
    System.out.println(reader.readLine());
}
~~~

In this example, `reader` is assigned once and never reassigned, so it is *effectively final*. Java 9 allows using it in `try (reader)` without redeclaring the resource variable.

If the variable is reassigned after initialization, it is no longer *effectively final* and cannot be used with this syntax. When a reference needs to change, redesign where the resource is created or use a separate resource variable with a clear lifecycle.

### 3.4. Variable Scope and Closing Time Are Two Separate Things

Consider a `reader` variable declared before the `try (reader)` statement. After the `try` block ends:

- The name `reader` remains in the scope of the enclosing block where it was declared.
- The object referenced by `reader` has already been closed by try-with-resources.
- The variable still holds a reference to the object; Java does not automatically set `reader = null`.
- Do not continue reading or writing through the closed resource. Exact behavior after closing depends on each class's contract, so you should not rely on calling methods after `close()`.

Conversely, if the variable is declared directly in the `try` header, the variable name cannot be used after that try-with-resources construct.

### 3.5. Multiple Resources and Closing Order

When multiple resources appear in the same header, Java initializes them from left to right and closes them in the reverse order. A resource initialized later is closed first. This aligns with dependency relationships: a resource created later often depends on a resource created earlier.

~~~java
try (InputStream input = Files.newInputStream(path);
     BufferedReader reader = new BufferedReader(
         new InputStreamReader(input, StandardCharsets.UTF_8))) {
    System.out.println(reader.readLine());
}
~~~

In the example above, `reader` is closed first. Closing `reader` also closes the underlying `input` because the reader wraps the input stream. Therefore, avoid registering both a resource and a wrapper responsible for closing that resource simultaneously unless repeated closing is explicitly designed for. A simpler approach is to use `Files.newBufferedReader()` and manage the reader in a single place.

### 3.6. Exceptions Thrown During Closing

If the `try` body throws an exception and `close()` also throws an exception, the exception from the `try` body remains the primary exception. The exception from closing is recorded as a *suppressed exception* and can be inspected via `getSuppressed()`.

~~~java
try (SomeResource resource = openResource()) {
    performWork(resource);
} catch (IOException exception) {
    for (Throwable suppressed : exception.getSuppressed()) {
        System.err.println("Error closing resource: " + suppressed.getMessage());
    }
    throw exception;
}
~~~

If the `try` body completes normally but `close()` throws an exception, the closing exception is propagated outward. Therefore, do not ignore resource-closing errors when they affect program correctness.

## 4. Ownership of Closing Responsibility

Java does not have a statically checked ownership/borrow system like some other languages. Who is responsible for calling `close()` must be established through API design and program conventions.

### 4.1. Resources Created by a Method Itself

When a method opens a file, creates a stream, or acquires a new resource for internal use, that method is usually responsible for closing the resource before returning. Try-with-resources makes this responsibility explicit and guarantees closing on both normal and exceptional paths.

~~~java
public static String firstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        return reader.readLine();
    }
}
~~~

The `return` still causes Java to close `reader` before the method actually returns the result to the caller.

### 4.2. Resources Borrowed from a Caller

When a method receives a stream, reader, or connection from a caller, resource ownership must be clearly defined. If the contract states that the caller retains ownership and will continue using the resource, the receiving method should only use it and not close it itself.

~~~java
public static String readFirstLine(BufferedReader reader) throws IOException {
    // This method only borrows reader and does not close it.
    return reader.readLine();
}
~~~

The caller is responsible for opening and closing:

~~~java
try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line = readFirstLine(reader);
    System.out.println(line);
}
~~~

Do not use `try (reader)` inside `readFirstLine()` in this case, because doing so would close a resource that the caller is still managing. Passing a variable or reference into a method does not automatically transfer ownership.

### 4.3. Avoiding Multiple Places Sharing Closing Responsibility

A resource may be referenced by multiple variables, but that does not mean every place should close it. If multiple pieces of code believe they are the owner, one may close the resource while another is still using it, or an object may be closed repeatedly.

Practical guidelines:

- Clearly identify which code opens or receives responsibility for managing the resource.
- If a method creates a resource for internal use, that method should close it before returning.
- If a method only borrows a resource from its caller, document clearly that the method does not close that resource.
- If management responsibility is transferred to another object, the transfer convention must be explicit and only one party should be responsible for closing.
- Do not manually call `close()` inside a try-with-resources block unless a specific API requirement demands it.
- Do not use a resource after its management scope has ended.

## 5. Complete Example: Variable Remains in Scope After Resource Closes

The following example is compatible with Java 9 and later. The program creates a temporary file, reads a line using `BufferedReader`, uses the Java 9 `try (reader)` syntax, and then demonstrates that the variable still exists while the resource is already closed.

**File:** `ResourceScopeDemo.java`

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Collections;

public class ResourceScopeDemo {
    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("resource-scope-", ".txt");
        try {
            Files.write(
                file,
                Collections.singletonList("Hello from Java 9"),
                StandardCharsets.UTF_8
            );

            BufferedReader reader =
                Files.newBufferedReader(file, StandardCharsets.UTF_8);

            try (reader) {
                System.out.println(reader.readLine());
            }

            System.out.println("reader is still in scope: " + (reader != null));

            try {
                reader.readLine();
            } catch (IOException exception) {
                System.out.println("read after close: " + exception.getMessage());
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Compile and run with JDK 9 or later:

~~~text
javac ResourceScopeDemo.java
java ResourceScopeDemo
~~~

Output:

~~~text
Hello from Java 9
reader is still in scope: true
read after close: Stream closed
~~~

The output shows that `reader` can still be referenced after the `try` block, but the `BufferedReader` has closed so the subsequent read throws an `IOException`. The `finally` block is used only to delete the temporary file; closing the reader is already handled by try-with-resources.

## 6. Common Errors and How to Handle Them

| Error | Why It Happens | How to Handle |
| --- | --- | --- |
| Using a variable out of scope | A variable declared in a block or `try` header has left scope | Declare the variable in an enclosing block if needed in multiple places; widen scope only when truly necessary |
| Reading a local variable before assignment | Local variables have no default value | Assign a value on all branches before use |
| Using a resource after `close()` | The variable is still in scope, but the resource is closed | Limit usage to the try-with-resources block or open a new resource |
| Using `try (resource)` with a reassigned variable | The variable is no longer `final` or *effectively final* | Use a separate resource variable without changing the reference during management |
| Closing the caller's resource | A method mistakenly treats a borrowed resource as its own | Define ownership clearly in the method contract and let the owner close it |
| Closing the same resource in multiple places | Multiple aliases or wrappers perform `close()` | Choose one place to manage the lifecycle; understand whether a wrapper closes its underlying resource |
| Ignoring exceptions during closing | `close()` can throw an exception | Handle the primary exception and inspect `getSuppressed()` when diagnosing |

## 7. Practical Guidelines

1. Place variables in the narrowest scope that meets usage needs; narrow scope reduces confusion and limits accidental misuse.
2. Clearly distinguish between a variable still being accessible and an object still being in a valid state for use.
3. Use try-with-resources for objects implementing `AutoCloseable` when the current code is responsible for closing the resource.
4. Starting in Java 9, use `try (resource)` for an existing variable when it is `final` or *effectively final* and closing responsibility belongs to the current code.
5. If a method only borrows a resource from the caller, do not close it; document the convention in the name, documentation, or API contract.
6. With multiple resources, consider initialization order, closing order, and the relationship between wrappers and underlying resources.
7. Do not rely on garbage collection to close files, sockets, streams, or connections.

## 8. Self-Check

- Can a variable declared inside an `if` body be used after the closing `}` of the `if`? No, because it has gone out of scope.
- Is a `BufferedReader` variable declared before `try (reader)` still in scope after the `try` block? Yes, if the enclosing block is still active; however, the reader is already closed.
- What are the conditions for using an existing variable in the try-with-resources header starting in Java 9? The variable must be `final` or *effectively final*, and its type must implement `AutoCloseable`.
- In what order does try-with-resources close multiple resources? In reverse order of declaration, meaning the resource initialized last is closed first.
- Should a method receiving a stream opened by the caller close the stream itself? Only if the contract transfers closing responsibility to the method; if it is only borrowed, the caller retains responsibility.

Key takeaway: **scope determines where a variable name may appear; resource ownership determines who must close it; closed state determines whether the resource is still usable.** Java 9 allows existing `final` or *effectively final* variables in try-with-resources, but it does not automatically transfer resource ownership between parts of a program.