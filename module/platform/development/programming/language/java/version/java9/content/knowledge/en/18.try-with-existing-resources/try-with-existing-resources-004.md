# Multiple Resources in try-with-resources and Reverse Closing Order

When an operation requires multiple resources such as files, streams, readers, writers, or database connections, Java can manage them within a single **try-with-resources** statement. When the try block finishes, Java automatically calls **close()** for each resource in the reverse order of declaration. This rule ensures proper release of resources that have dependency relationships.

## 1. Requirement for an Object to Become a Resource

An object placed in try-with-resources must implement **AutoCloseable**. This interface defines the close() method. **Closeable** extends AutoCloseable and is commonly used for I/O resources that may throw IOException when closing.

Examples of common types implementing AutoCloseable include InputStream, OutputStream, Reader, Writer, BufferedReader, Connection, Statement, and ResultSet. When exiting the try block, Java takes responsibility for calling close; manually calling close inside the block body is usually unnecessary.

## 2. Declaring Multiple Resources and Closing Order

Multiple resources can be declared in the same try header, separated by semicolons:

~~~java
try (ResourceA first = openFirst();
     ResourceB second = openSecond();
     ResourceC third = openThird()) {
    use(first, second, third);
}
~~~

Java processes them in two directions:

1. **Initialization from left to right:** first is created first, then second, then third.
2. **Closing from right to left:** when exiting try, Java closes third first, then second, and finally first.

With three resources, the order is always:

~~~text
Open:  first -> second -> third
Close: third -> second -> first
~~~

Reverse closing order is especially useful when one resource depends on a resource created before it. For example, a ResultSet depends on a Statement, and a Statement depends on a Connection. Declaring Connection first, Statement second, and ResultSet last causes Java to close ResultSet, Statement, and then Connection.

If initializing a resource in the middle fails, the try body does not execute. Resources that were successfully initialized earlier are still closed in reverse order.

## 3. Runnable Example: Observing Closing Order

Save the program as **ResourceCloseOrderDemo.java**. The example uses Java 17 or later and only records events to observe the order; it does not depend on external files or services.

~~~java
import java.util.ArrayList;
import java.util.List;

public class ResourceCloseOrderDemo {

    private static final class TrackedResource implements AutoCloseable {
        private final String name;
        private final List<String> events;

        TrackedResource(String name, List<String> events) {
            this.name = name;
            this.events = events;
            events.add("open " + name);
        }

        @Override
        public void close() {
            events.add("close " + name);
        }
    }

    public static void main(String[] args) {
        List<String> events = new ArrayList<>();

        try (TrackedResource first = new TrackedResource("first", events);
             TrackedResource second = new TrackedResource("second", events);
             TrackedResource third = new TrackedResource("third", events)) {

            events.add("body");
        }

        events.forEach(System.out::println);
    }
}
~~~

Compile and run:

~~~bash
javac ResourceCloseOrderDemo.java
java ResourceCloseOrderDemo
~~~

Stdout output:

~~~text
open first
open second
open third
body
close third
close second
close first
~~~

Three resources are created in the order first, second, third. After the try body finishes, Java closes third, second, first. You can change the declaration order to change the closing order; this order is determined by declaration position in the resource header, not by variable names.

## 4. Java 9 Syntax: Using Already Declared Resource Variables

Starting in Java 9, the resource header can reference previously declared variables if those variables are **final or effectively final** (not reassigned after initialization). This is useful when a method receives ownership of resources already opened by the caller or when existing variables need to be used in try-with-resources.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public class CopyStreams {

    public static void copy(InputStream input, OutputStream output)
            throws IOException {
        try (input; output) {
            input.transferTo(output);
        }
    }
}
~~~

This is a utility class that compiles with Java 9 or later. The two parameters input and output are not reassigned and are therefore effectively final, so they can be used directly in the resource header. When the method ends, Java closes output first and then closes input. The InputStream.transferTo(OutputStream) method has also been available since Java 9.

This method assumes responsibility for closing both streams. The caller must transfer lifecycle ownership of them to the method and not continue using them after the call. When opening multiple resources within the same method yourself, the simplest and safest approach is to declare them directly in the try header:

~~~java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
~~~

If a variable is reassigned after initialization, it is no longer effectively final and cannot be used with the try (variable) syntax. When a variable needs to be changed, declare the resource directly in the try header or use a separate final/effectively final variable.

## 5. Exceptions When Closing Multiple Resources

Try-with-resources clearly defines the primary exception and exceptions thrown during closing:

- **Try body throws an exception:** the exception from the try body is kept as the primary exception. Java still closes every initialized resource. Exceptions from close() are attached to the primary exception as *suppressed exceptions*.
- **Try body completes normally but close() fails:** the exception from the first failed close becomes the thrown primary exception. If subsequent closes also fail, those exceptions are added to the suppressed list of the primary exception.
- **Resource initialization fails:** resources successfully initialized before the failure are still closed. If closing them also fails, those closing errors are retained as suppressed exceptions on the initialization exception.

Suppressed exceptions can be inspected using Throwable.getSuppressed(). This preserves the original error without losing errors that occurred during cleanup.

The following example shows that the exception from the try body remains the primary exception, while closing errors are preserved in the exact closing order:

~~~java
import java.io.IOException;

public class SuppressedCloseDemo {

    private static final class FailingResource implements AutoCloseable {
        private final String name;

        FailingResource(String name) {
            this.name = name;
        }

        @Override
        public void close() throws IOException {
            throw new IOException("close " + name);
        }
    }

    public static void main(String[] args) {
        try (FailingResource first = new FailingResource("first");
             FailingResource second = new FailingResource("second")) {

            throw new IOException("body");
        } catch (IOException exception) {
            System.out.println("primary: " + exception.getMessage());

            for (Throwable suppressed : exception.getSuppressed()) {
                System.out.println("suppressed: " + suppressed.getMessage());
            }
        }
    }
}
~~~

Stdout output:

~~~text
primary: body
suppressed: close second
suppressed: close first
~~~

The try body throws the body error. Java closes second first, so the close second error is added first; next it closes first and adds the close first error. Both closing errors are preserved, while the body error remains the primary exception.

## 6. Choosing the Right Declaration Order in Practice

When arranging multiple resources, identify dependency relationships and declare from foundational resources to dependent resources:

- With JDBC, declare Connection first, PreparedStatement second, and ResultSet last. The closing order will be ResultSet, PreparedStatement, Connection.
- With independent resources, choose a clear and readable declaration order; Java still closes them in reverse order.
- If a wrapper closes its underlying resource itself, understand the wrapper's close() contract before registering both the wrapper and the underlying resource as two separate resources. Avoid repeated closing when the API does not guarantee that operation is safe.

Practical guidelines:

1. Use try-with-resources for every resource whose lifecycle must end with close().
2. Place dependent resources after the resources they rely on so that they are closed first.
3. Do not manually call close() inside the try body unless the API explicitly requires early termination; if closing early, understand that Java will still call close() upon exiting try.
4. When handling errors, check getSuppressed() if you need to find causes occurring during closing.
5. Include in the resource header only objects that implement AutoCloseable and whose lifecycle ownership the try block needs to manage.

## 7. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Assuming resources close in declaration order | Dependent resources may close too late or foundational resources may close first | Remember the right-to-left closing rule |
| Declaring a dependent resource before a foundational resource | Closing order may go against dependency relationships | Declare foundational resources first |
| Using a reassigned variable in Java 9 try (variable) syntax | Compile error because the variable is no longer effectively final | Do not reassign the variable or declare the resource in the try header |
| Checking only the primary exception and ignoring suppressed | Missing errors that occurred when closing resources | Inspect Throwable.getSuppressed() when diagnosing |
| Registering both a wrapper and the underlying object without checking the close contract | May call close() multiple times on the same resource | Check API documentation and resource ownership |

## 8. Key Takeaways

- Multiple resources can appear in a single try-with-resources statement, separated by semicolons.
- Java initializes resources from left to right and closes them from right to left.
- Resources declared later are closed first; use this rule to handle dependency relationships properly.
- Java 9 allows using previously declared resource variables if they are final or effectively final.
- Exceptions from the try body take precedence as the primary exception; closing errors are retained in getSuppressed().
- This mechanism applies to types implementing AutoCloseable and remains the current way to manage resource lifecycles in Java.