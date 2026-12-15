# Managing Resources with try-with-resources When Resource Names Are Unneeded in the Block Body

In Java 22, the *unnamed variables and patterns* feature allows using the underscore (`_`) to declare a variable that does not need a name. A useful case is declaring a resource in `try-with-resources` when the program only needs the action of opening, locking, or registering the resource, while a reference to the object is not used inside the `try` block body.

For example, when acquiring a `FileLock`, the program needs to hold the lock while writing data and automatically release the lock when finished. If no methods need to be called on the `FileLock` object, you can declare `var _ = channel.lock()` instead of giving it a name like `lock` and leaving that variable unused.

This syntax is a Java language feature finalized since JDK 22 under JEP 456. When compiling with Java 22 or later, there is no need to enable preview features.

## 1. The Issue When a Resource Does Not Need to Be Referenced

`try-with-resources` was introduced to manage the lifecycle of objects that must be closed or released after use. The resource must implement `AutoCloseable` (or a subtype such as `Closeable`).

Familiar example:

```java
try (var reader = Files.newBufferedReader(path)) {
    String line = reader.readLine();
    process(line);
}
```

Here, the `reader` variable needs a name because the `try` block body calls `reader.readLine()`.

However, there are cases where the program only needs to create a resource to trigger a behavior, keep that behavior active for the scope of the `try` block, and let `close()` complete cleanup. One example is acquiring a file lock: the program needs to hold the lock while operating on `FileChannel`, without needing to use the `FileLock` object directly.

Before Java 22, we typically named the resource variable even when not referencing it:

```java
try (var lock = channel.lock()) {
    channel.write(buffer);
}
```

The name `lock` is not used in the block body. This is still valid, yet does not clearly indicate that omitting references is intentional.

## 2. Using Unnamed Variables in Resource Declarations

Java 22 allows writing an underscore (`_`) in place of the variable name in a resource declaration:

```java
try (var _ = channel.lock()) {
    channel.write(buffer);
}
```

In this example:

- `channel.lock()` is still executed and returns a `FileLock` object.
- `var` lets the compiler infer the resource's type from the initializer expression.
- `_` indicates that the program does not need a name to reference the resource object.
- Upon leaving the `try` block, Java still calls `close()` on the declared resource. For `FileLock`, this operation releases the lock.

An unnamed variable does not discard the resource object and does not skip initialization. It only expresses that the source code does not need to access the object through a variable name.

An explicit type can be used instead of `var` if desired:

```java
try (FileLock _ = channel.lock()) {
    channel.write(buffer);
}
```

Both forms declare an unnamed resource variable. Using `var` is usually more concise when the return type is already clear from the method call.

## 3. Complete Example: Writing a File While Holding a Lock

Suppose an application needs to append data to a log file. The application opens a `FileChannel`, acquires an exclusive file lock while writing, then automatically releases the lock and closes the channel.

```java
package com.example;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class LockedAppender {

    public static void append(Path path, byte[] data) throws IOException {
        try (FileChannel channel = FileChannel.open(
                    path,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.APPEND);
             var _ = channel.lock()) {

            channel.write(ByteBuffer.wrap(data));
        }
    }
}
```

Two resources are declared in the same `try` statement:

1. `channel` has a name because the block body needs to call `channel.write(...)`.
2. `FileLock` is created by `channel.lock()`. The block body only needs the lock held during writing, so it is declared with `var _`.

When the `try` block ends, Java closes resources in reverse order of initialization: releasing `FileLock` first, then closing `FileChannel`. This order is appropriate because the lock was created on the channel and must be released before the channel closes.

In the example, `FileChannel` and `FileLock` are both resources manageable via try-with-resources. The method declares `throws IOException` because opening, locking, writing, and closing operations can throw `IOException`.

## 4. Multiple Unnamed Resources in the Same try

Java allows declaring multiple unnamed variables in the same resource list. This is useful when multiple resources only need to be created and automatically closed, without being referenced in the block body.

```java
try (var _ = openFirstResource();
     var _ = openSecondResource()) {

    performOperation();
}
```

The requirement is that the type of each initializer expression must implement `AutoCloseable`. Resources are still initialized from left to right and closed in reverse order. If initializing a later resource fails, resources that were already successfully initialized earlier are still closed.

Each `_` is a separate unnamed variable declaration. Because there is no name to reference, multiple unnamed variables can be declared in the same scope without name conflicts.

## 5. Resource Lifecycle and Exception Handling Remain Unchanged

Using `_` only changes how the variable name is written. The resource management rules of try-with-resources do not change:

- Resource initializer expressions are still evaluated upon entering the `try` statement.
- When the block body exits normally or completes abruptly due to an exception or `return`, Java still calls `close()` on all resources that were successfully initialized.
- Multiple resources are closed in reverse order of declaration.
- If the block body throws an exception and `close()` also throws an exception, the exception from closing is recorded as a *suppressed exception* on the primary exception. You can inspect them via `getSuppressed()`.

The example below shows that an unnamed resource is still closed when the block body throws an exception:

```java
try (var _ = acquireResource()) {
    doWork(); // If this throws an exception, the resource is still closed.
}
```

The variable name does not affect exceptions that the `close()` method may throw. If the resource type's `close()` declares a checked exception, calling code must still handle that exception with `catch` or declare an appropriate `throws`.

## 6. Limitations and How to Choose Between `_` and a Variable Name

An unnamed variable is suitable when the program only needs the resource's lifecycle effect, such as holding a lock within a block scope or ensuring an object is closed automatically. If the block body needs to read state, call methods, or pass the resource elsewhere, use a normal variable name.

| Need | Appropriate Declaration |
|---|---|
| Only need the resource to be closed automatically | `try (var _ = openResource())` |
| Need to call methods on the resource inside the block body | `try (var resource = openResource())` |
| Need to check lock status | `try (var lock = channel.lock())` |

Some limitations to remember:

- `_` can only be used in positions where Java allows declaring unnamed variables. It is not an ordinary variable name and cannot be referenced in expressions.
- In try-with-resources, use a declaration form such as `var _ = expression` or `ResourceType _ = expression`. You cannot use `_` as a reference to a resource declared elsewhere.
- The inferred or declared type of the resource must still satisfy try-with-resources requirements: implementing `AutoCloseable`.
- This syntax requires a Java 22 or later language level. Projects compiled with source/release lower than Java 22 cannot use this declaration style.
- Using `_` does not automatically handle checked exceptions, does not ignore initialization failures, and does not change when `close()` is called.

## 7. When Should It Be Used?

Use an unnamed resource variable when all of the following conditions hold:

1. The resource needs to be initialized to establish a state or perform an operation.
2. That state needs to be maintained for the scope of the `try` block.
3. The block body does not need to reference the resource object.
4. Cleanup can be performed via `AutoCloseable`'s `close()`.

Common examples include holding a file lock while operating on a channel, registering a resource scope with automatic release, or managing an object whose only purpose is its closing action when leaving scope.

If the object needs to be used inside the block body, keep a variable name so the source code clearly conveys the access intent.

## Conclusion

Unnamed variables in try-with-resources clearly express cases where a resource needs to be created and automatically closed without needing to be referenced in the block body. The `var _ = expression` syntax preserves the full initialization, resource-closing, and exception-handling mechanisms of try-with-resources. It is a cleaner and more expressive way to write resources that exist solely for lifecycle or scope management effects in Java 22 and later.

## References

- [JEP 456: Unnamed Variables & Patterns](https://openjdk.org/jeps/456)
- [Java Language Specification, Java SE 22 — try-with-resources](https://docs.oracle.com/javase/specs/jls/se22/html/jls-14.html#jls-14.20.3)
- [Java SE 22 API — AutoCloseable](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/AutoCloseable.html)
- [Java SE 22 API — FileLock](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/nio/channels/FileLock.html)
