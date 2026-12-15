# Null Values and Exceptions During Initialization or Closing in try-with-resources

try-with-resources automatically calls close() on resources when execution leaves the try block, whether the block exits normally or due to an exception. A resource's type must be a subtype of AutoCloseable (either a class or an interface); Closeable also works because it extends AutoCloseable.

This topic focuses on three situations that often cause confusion: a resource having a null value, a resource initializer expression throwing an exception, and the close() method throwing an exception. The handling rules below remain the rules of current Java. The syntax for using an externally declared resource variable has been supported since Java 9.

## 1. Resource Syntax and Requirements

You can declare a resource directly in the try header:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    // Read data from input.
}
~~~

Since Java 9, you can use a previously declared variable:

~~~java
InputStream input = Files.newInputStream(path);

try (input) {
    // Read data from input.
}
~~~

An existing variable in the resource specification must be assigned before entering try and must be final or effectively final, meaning it is not reassigned after initialization. The variable's type must be a subtype of AutoCloseable. If the variable is reassigned afterward, try (input) will not compile.

Multiple resources can be declared, separated by semicolons. Java initializes them from left to right and closes them in reverse order. Therefore, if the second resource depends on the first resource, declare the first resource first so it is closed last.

## 2. Null-Valued Resources

A resource may evaluate to null. If a resource's value is null, try-with-resources skips the close() call for that resource. A null value by itself does not trigger a NullPointerException when the try block finishes.

The try block still executes normally. Only the closing operation for the null resource is skipped.

~~~java
DemoResource optional = null;

try (optional) {
    System.out.println("The try block still runs");
}
~~~

This rule also applies when a resource initializer expression returns null:

~~~java
try (DemoResource resource = findOptionalResource()) {
    useResourceIfPresent(resource);
}
~~~

If findOptionalResource() returns null, the try body still runs and close() is not called for resource.

Distinguish optional resources from required resources. If business logic requires the resource to always exist, check for null explicitly rather than relying on try-with-resources skipping close():

~~~java
DemoResource required = Objects.requireNonNull(
    createRequiredResource(),
    "Required resource must not be null"
);

try (required) {
    useResource(required);
}
~~~

The example above requires importing java.util.Objects. If createRequiredResource() returns null, Objects.requireNonNull throws a NullPointerException before the try block begins.

## 3. Exceptions During Resource Initialization

Initializer expressions are evaluated sequentially from left to right. If an initializer expression throws an exception:

1. The try block body is not executed.
2. Resources successfully initialized earlier are still closed in reverse order.
3. The resource whose initializer failed is not considered initialized, so close() is not called for it.
4. Resources appearing after the failure point are not initialized and are not closed.
5. If closing an already-initialized resource also throws an exception, that closing exception is added to the suppressed list of the initial initialization exception.

For example: resource R1 is created successfully, while creating R2 fails. Java skips the try body, calls R1's close(), and then throws R2's initialization exception. If R1's close() also fails, the R1 closing error becomes a suppressed exception of the R2 initialization error.

A catch clause after try-with-resources can catch exceptions thrown during initialization, inside the try body, or while closing resources.

## 4. Exceptions During Resource Closing

When exiting the try body, Java sequentially calls close() in the reverse order of initialization. An exception from close() does not stop Java from continuing to close the remaining resources.

The outcome depends on whether a primary exception already existed before closing:

- **The try body finishes normally and close() fails:** the exception from the first failed close becomes the thrown primary exception. Exceptions thrown by subsequent closes are added to it as suppressed exceptions.
- **The try body already threw an exception:** the exception from the try body remains the primary exception. Any exceptions thrown while closing resources are added to the primary exception as suppressed exceptions.
- **Resource initialization failed:** the initialization exception remains the primary exception; exceptions from closing previously initialized resources are added to the suppressed list.

Suppressed exceptions can be retrieved using Throwable.getSuppressed(). Do not log only the primary exception and ignore this list, because resource-closing errors can contain important details about releasing files, sockets, connections, or system resources.

The catch and finally blocks of a try-with-resources statement execute after Java has attempted to close the resources. Therefore, catch can receive the primary exception after the closing phase; finally runs after the matching catch blocks.

## 5. Behavior Summary Table

| Situation | Try Body | Resources Closed | Primary Exception |
|---|---|---|---|
| A resource has a null value | Still runs | Null resource is skipped; other resources are still closed | No error solely from the null value |
| Initializer of the Nth resource fails | Does not run | Only resources initialized before N, in reverse order | Initialization exception; closing errors are suppressed |
| Try body throws an exception | Ran up to the throw point | All initialized non-null resources, in reverse order | Exception from try body; closing errors are suppressed |
| Try body normal, close() fails | Runs normally | Java still attempts to close the remaining resources | First closing error; later closing errors are suppressed |
| All operations succeed | Runs normally | All non-null resources, in reverse order | No exception |

## 6. Runnable Java Example

The following example demonstrates four cases: a null resource, an initialization failure, close failures when the try body succeeds, and simultaneous failures in the try body and close operations.

~~~java
public class TryWithResourcesNullAndExceptions {
    static final class DemoResource implements AutoCloseable {
        private final String name;
        private final boolean failOnClose;

        DemoResource(String name, boolean failOnClose) {
            this.name = name;
            this.failOnClose = failOnClose;
        }

        @Override
        public void close() throws Exception {
            System.out.println("close " + name);
            if (failOnClose) {
                throw new Exception("close " + name);
            }
        }
    }

    private static DemoResource createFailingResource() {
        System.out.println("initialize R2");
        throw new IllegalStateException("init R2");
    }

    public static void main(String[] args) throws Exception {
        nullResource();
        initializationFailure();
        closeFailuresWithoutPrimary();
        bodyAndCloseFailures();
    }

    private static void nullResource() throws Exception {
        System.out.println("-- null resource --");
        DemoResource optional = null;
        try (optional) {
            System.out.println("body");
        }
    }

    private static void initializationFailure() {
        System.out.println("-- initialization failure --");
        DemoResource first = new DemoResource("R1", true);
        try (first; DemoResource second = createFailingResource()) {
            System.out.println("body");
        } catch (Exception ex) {
            printException(ex);
        }
    }

    private static void closeFailuresWithoutPrimary() {
        System.out.println("-- close failures without body failure --");
        try (DemoResource first = new DemoResource("R1", true);
             DemoResource second = new DemoResource("R2", true)) {
            System.out.println("body");
        } catch (Exception ex) {
            printException(ex);
        }
    }

    private static void bodyAndCloseFailures() {
        System.out.println("-- body and close failures --");
        try (DemoResource first = new DemoResource("R1", true);
             DemoResource second = new DemoResource("R2", true)) {
            System.out.println("body");
            throw new IllegalStateException("body failure");
        } catch (Exception ex) {
            printException(ex);
        }
    }

    private static void printException(Exception ex) {
        System.out.println("primary: " + ex.getMessage());
        for (Throwable suppressed : ex.getSuppressed()) {
            System.out.println("suppressed: " + suppressed.getMessage());
        }
    }
}
~~~

Save the above content in the file TryWithResourcesNullAndExceptions.java. It can be compiled at Java 17 compatibility level and run with the commands:

~~~shell
javac --release 17 -encoding UTF-8 TryWithResourcesNullAndExceptions.java
java TryWithResourcesNullAndExceptions
~~~

Exact stdout output:

~~~text
-- null resource --
body
-- initialization failure --
initialize R2
close R1
primary: init R2
suppressed: close R1
-- close failures without body failure --
body
close R2
close R1
primary: close R2
suppressed: close R1
-- body and close failures --
body
close R2
close R1
primary: body failure
suppressed: close R2
suppressed: close R1
~~~

Output explanation:

- **null resource:** the try body prints body. There is no close line because optional is null.
- **initialization failure:** R2 throws an error right during initialization. The try body does not run. R1 is closed; the close R1 error is suppressed onto the init R2 error.
- **close failures without body failure:** the try body finishes running. R2 is closed before R1. The close R2 error is the primary error; the close R1 error is suppressed.
- **body and close failures:** the body failure error is the primary error. Java still closes R2 then R1; both closing errors are suppressed in the order they occurred.

In the example, the variable first is declared beforehand and not reassigned, so it is effectively final and can appear directly in the resource specification using Java 9+ syntax. The variable second is declared directly in the resource specification.

## 7. Handling in Application Code

### Preserving the Primary Exception and Suppressed Exceptions

When handling or logging exceptions, inspect both the primary exception and the suppressed exceptions. The following snippet is an illustrative skeleton; Resource, openResource(), process(), and logger are defined in the application:

~~~java
try (Resource resource = openResource()) {
    process(resource);
} catch (IOException ex) {
    logger.error("Unable to process resource", ex);

    for (Throwable closeError : ex.getSuppressed()) {
        logger.error("Additional error while closing resource", closeError);
    }

    throw ex;
}
~~~

This example assumes openResource() and process() can throw IOException. In real applications, catch the exception type appropriate to the API being used. If you need to wrap an exception to propagate it across another layer, keep the original exception as the cause so diagnostic information is not lost.

### Designing the close() Method

When implementing AutoCloseable yourself:

- Release underlying resources and update the closed state before throwing an exception indicating a closing failure, if possible.
- Declare the specific exception type that the close operation can actually throw; if closing cannot fail, no exception needs to be declared.
- Avoid having close() throw InterruptedException. When this exception is suppressed, the thread's interrupt status can be mishandled.
- Design close() to be idempotent when appropriate. AutoCloseable does not require close() to be idempotent, so never assume calling close() multiple times is always safe. Specifically, Closeable specifies that calling close() after a stream is already closed has no effect.

### Avoiding Manual Closing That Duplicates try-with-resources

Do not manually call close() on a resource managed by the same try-with-resources statement, unless the resource lifecycle design explicitly requires it and repeated closing is safely handled. When the try block ends, Java will still call close(). If close() is not idempotent, closing twice can cause errors or side effects.

If you need to end a resource's lifecycle early, consider narrowing the scope of the try block so the automatic closing timing matches your needs.

### Choosing Declaration Order When Resources Depend on Each Other

Suppose Writer needs an OutputStream to operate. Declare OutputStream first and then declare Writer. When exiting try, Writer is closed first, and then OutputStream is closed. This arrangement ensures the dependent resource is closed before the resource it uses.

### Distinguishing Optional and Required Resources

If null represents a valid "no resource" state, you can use try-with-resources directly and let Java skip close(). If null is an invalid state according to business logic, check immediately at the creation or reception boundary, for example using Objects.requireNonNull. Checking early surfaces the error at the exact location and avoids processing an invalid state inside the try body.

## 8. Common Misconceptions

- **Thinking a null resource will always throw NullPointerException on close:** false; Java skips close() for null resources.
- **Thinking an initialization failure leaks previously opened resources:** false; successfully initialized resources are still closed in reverse order.
- **Thinking a close() throwing an exception prevents other resources from closing:** false; Java continues attempting to close the remaining resources.
- **Thinking a close() error always replaces an error in the try body:** false; the try body error or earlier initialization error remains the primary exception, while closing errors are suppressed.
- **Reading only getCause() to find closing errors:** incorrect; closing errors are retrieved via getSuppressed().
- **Thinking an existing resource variable can be reassigned:** false; since Java 9, a variable used directly in a resource specification must be final or effectively final and assigned before entering try.
- **Calling close() manually and then letting try-with-resources close it again:** can cause duplicate closing and side effects if close() is not idempotent.

## 9. Official References

- [Java Language Specification, Java SE 26 — Section 14.20.3, try-with-resources](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.20.3): rules for initialization, resource closing, null handling, and suppressed exceptions.
- [AutoCloseable — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html): contract of close(), exceptions, implementation recommendations, and idempotency.
- [Java Language Changes by Release — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): history of the Java 9 syntax for previously declared final or effectively final variables.
- [Dev.java — Catching and Handling Exceptions](https://dev.java/learn/exceptions/catching-handling/): examples of resource closing order and reading suppressed exceptions.