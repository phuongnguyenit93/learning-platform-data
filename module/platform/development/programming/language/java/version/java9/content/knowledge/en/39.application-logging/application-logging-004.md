# Logging Throwable and Format Parameters with System.Logger in Java

## 1. Purpose of the Two Overload Groups

`System.Logger` provides the standard logging API in the Java Platform. When recording an event, applications typically need two kinds of information:

- **Parameterized messages**: inserting data such as an order ID, customer name, or duration into a message template.
- **Accompanying Throwable**: attaching the exception that caused an error so the backend can record the error type, stack trace, and cause chain.

`System.Logger` has dedicated overloads for each purpose. Format parameters are passed to the varargs overload group; `Throwable` is passed to dedicated overloads. Distinguishing these two groups properly ensures logs retain both sufficient context and the underlying cause.

`System.Logger` and the overloads below have existed since Java 9. Examples in this article use Java 17 or later to compile and run.

## 2. Obtaining a Logger and Choosing a Level

Obtain a logger by class name:

~~~java
private static final System.Logger LOG =
    System.getLogger(OrderService.class.getName());
~~~

Common levels:

- `TRACE`: very detailed diagnostic information.
- `DEBUG`: information for debugging.
- `INFO`: normal operational events.
- `WARNING`: unusual situations requiring attention.
- `ERROR`: failed operations or serious errors.

`System.Logger` is a facade. `LoggerFinder` selects the actual backend; the backend may be `java.util.logging` or a custom provider. The logging API does not require calling code to depend directly on that backend.

## 3. Logging Parameterized Messages

Use the overload:

~~~java
log(Level level, String format, Object... params)
~~~

The format template uses `java.text.MessageFormat` syntax. Placeholders are zero-indexed:

~~~java
LOG.log(
    System.Logger.Level.INFO,
    "Order {0} processed for customer {1}",
    orderId,
    customerName
);
~~~

If `orderId` is `731` and `customerName` is `"An"`, the formatted message is:

~~~text
Order 731 processed for customer An
~~~

You can pass an explicit parameter array:

~~~java
Object[] params = { orderId, customerName };

LOG.log(
    System.Logger.Level.INFO,
    "Order {0} processed for customer {1}",
    params
);
~~~

Using an explicit array is helpful when parameters are already in an `Object[]` or when you want to avoid overload ambiguity.

## 4. Common MessageFormat Syntax

`System.Logger` uses `MessageFormat` for parameterized overloads, not `String.format`'s `%s` syntax.

| Pattern | Meaning |
|---|---|
| {0} | Inserts the first parameter |
| {1} | Inserts the second parameter |
| {0,number} | Formats a number |
| {0,number,currency} | Formats currency according to locale |
| {0,number,percent} | Formats a percentage |
| {0,date,short} | Formats a date |
| {0,time,short} | Formats a time |
| {0,choice,...} | Selects a message by value range |

Example:

~~~java
LOG.log(
    System.Logger.Level.INFO,
    "Order {0}: total={1,number,currency}, discount={2,number,percent}",
    orderId,
    total,
    discount
);
~~~

The displayed output depends on the locale and the backend's formatter. If stable output is needed for machine-readable logs, consider explicit formatting or a structured log format supported by the backend.

`MessageFormat` uses single quotes to quote special syntax. To emit a literal single quote in a pattern, write two consecutive single quotes. Therefore, patterns containing apostrophes should be checked carefully; a misplaced single quote can cause placeholders to be interpreted differently than intended.

## 5. Attaching Throwable to Logs

Use the dedicated overload:

~~~java
log(Level level, String msg, Throwable thrown)
~~~

Example:

~~~java
try {
    repository.save(order);
} catch (IllegalStateException exception) {
    LOG.log(
        System.Logger.Level.ERROR,
        "Unable to save order " + order.getId(),
        exception
    );
}
~~~

`Throwable` is attached separately to the log record. With the JUL backend, it is stored in the `thrown` field of `LogRecord`, not in the `parameters` array. A formatter can use this field to output the stack trace or exception details.

This is an important distinction:

- `msg` is the message or message key.
- `thrown` is the `Throwable` associated with the event.
- `Throwable` is not automatically substituted into placeholder `{0}`.

Do not log only `exception.getMessage()` when error investigation is needed. Doing so loses the stack trace and cause information that the backend can record when receiving the full `Throwable`.

## 6. Overload Resolution: Trap When the Last Argument Is Throwable

`System.Logger` has two overloads both starting with `Level` and `String`:

~~~java
log(Level level, String msg, Throwable thrown)
log(Level level, String format, Object... params)
~~~

When the third argument has type `Throwable`, Java prefers the fixed-arity overload taking `Throwable`. Example:

~~~java
Throwable failure =
    new IllegalStateException("database unavailable");

LOG.log(
    System.Logger.Level.ERROR,
    "Order {0} failed",
    failure
);
~~~

The call above is interpreted as a message with an attached `Throwable`. `failure` is not a format parameter; placeholder `{0}` remains unreplaced if the backend has no `parameters` to substitute.

If the goal is to pass the `Throwable` itself into the format parameter list, you must force the compiler to choose the varargs overload:

~~~java
LOG.log(
    System.Logger.Level.INFO,
    "Diagnostic object: {0}",
    new Object[] { failure }
);
~~~

This only formats the object's representation according to the formatter. It does not attach the exception as a `Throwable` on the log record. When you need a stack trace, use the overload taking `Throwable`.

With a normal non-`Throwable` parameter, such as `Integer` or `String`, the varargs overload is selected:

~~~java
LOG.log(
    System.Logger.Level.INFO,
    "Order {0} accepted",
    orderId
);
~~~

## 7. Formatting a Message and Attaching a Throwable Together

`System.Logger` does not have a single overload that simultaneously takes `format`, `Object... params`, and `Throwable`. There are two clear ways to preserve both formatted content and the exception.

**Approach 1: pre-format using MessageFormat**

~~~java
String message = MessageFormat.format(
    "Could not process order {0} for customer {1}",
    orderId,
    customerName
);

LOG.log(System.Logger.Level.ERROR, message, failure);
~~~

The message is built beforehand; the `Throwable` is still attached separately to the record.

**Approach 2: use Supplier together with Throwable**

~~~java
LOG.log(
    System.Logger.Level.ERROR,
    () -> MessageFormat.format(
        "Could not process order {0} for customer {1}",
        orderId,
        customerName
    ),
    failure
);
~~~

The `Supplier` is invoked only when the logger enables `ERROR`. This avoids building the message and running `MessageFormat` when the log level is disabled.

If message formatting is simple and inexpensive, Approach 1 is easy to read. If building the message requires queries or significant computation, Approach 2 can save unnecessary work.

## 8. Supplier for Lazy Message Construction

Overloads taking `Supplier` are useful when building the message is costly:

~~~java
LOG.log(
    System.Logger.Level.DEBUG,
    () -> buildDiagnosticReport(order)
);
~~~

If the logger does not enable `DEBUG`, the `Supplier` is not called under the contract of the default implementation. Thus, you do not need to build the string beforehand before calling `log`.

There is an overload combining `Supplier` and `Throwable`:

~~~java
LOG.log(
    System.Logger.Level.ERROR,
    () -> "Order " + orderId + " failed after validation",
    failure
);
~~~

This overload both constructs the message lazily and attaches the `Throwable`. If `MessageFormat` placeholders are needed, you can call `MessageFormat` inside the `Supplier`.

Do not place important side effects inside a `Supplier`. The backend may skip calling the `Supplier` if the log level is disabled; a `Supplier` should only produce diagnostic content.

## 9. Combining ResourceBundle and Parameters

When message localization is needed, use the `ResourceBundle` overloads:

~~~java
log(Level level, ResourceBundle bundle, String format, Object... params)
log(Level level, ResourceBundle bundle, String msg, Throwable thrown)
~~~

Example formatting a localized message:

~~~java
ResourceBundle messages =
    ResourceBundle.getBundle("com.example.Messages");

LOG.log(
    System.Logger.Level.INFO,
    messages,
    "order.processed",
    new Object[] { orderId, customerName }
);
~~~

In the `ResourceBundle`, `order.processed` might have the pattern `Order {0} processed for {1}` in one locale and a different translation in another locale. After selecting the message from the bundle, parameters are processed using `MessageFormat` syntax.

Attaching a `Throwable` with a message key:

~~~java
LOG.log(
    System.Logger.Level.ERROR,
    messages,
    "order.save.failed",
    failure
);
~~~

In this overload, the message key is looked up in the bundle and the `Throwable` is still attached separately.

You can obtain a localized logger:

~~~java
System.Logger localizedLogger =
    System.getLogger(OrderService.class.getName(), messages);
~~~

With the default localized logger, overloads that do not take a bundle are routed through the attached bundle. However, a string returned by a `Supplier` is treated as an already-complete message, not by default as a message key requiring localization. If key lookup is needed, use an overload taking an explicit `ResourceBundle`.

## 10. When Should You Log a Throwable?

Attach a `Throwable` when the exception is an important part of understanding the event:

- An I/O operation or database access fails.
- A request cannot complete due to an underlying error.
- A data-processing step raises an exception requiring investigation.
- An error is translated into another exception and the cause needs to be preserved.

Example:

~~~java
try {
    paymentGateway.charge(payment);
} catch (PaymentException exception) {
    LOG.log(
        System.Logger.Level.ERROR,
        "Payment failed for order " + payment.orderId(),
        exception
    );
    throw exception;
}
~~~

Log only where there is responsibility for handling or terminating the error flow. If a lower layer already logged the same exception and an upper layer logs the full stack trace again, a single error can appear multiple times and create noise. When propagating an error upward, preserve the cause:

~~~java
throw new OrderProcessingException(
    "Unable to complete order " + orderId,
    exception
);
~~~

Do not catch `Throwable` just to log and continue as if no error occurred. `Error` usually indicates a serious JVM or environment condition; catch it only when there is a specific reason and you know how to handle it.

## 11. The Backend Decides How Throwable and Format Are Displayed

`System.Logger` defines what data is sent to `LoggerFinder`. The backend decides how to turn that data into output.

With default JUL:

- The message and parameters are placed into `LogRecord`.
- The `Throwable` is stored in `LogRecord.getThrown()`.
- The formatter typically uses `MessageFormat` to substitute parameters.
- The handler decides where to write logs and how to emit the stack trace.

One formatter may write both the formatted message and the stack trace. Another formatter may write JSON, send data to a centralized system, or redact certain fields.

Do not assume every backend displays stack traces identically. When integrating a custom backend, verify that the adapter preserves `Throwable` rather than converting it to a string and losing the cause.

## 12. Complete Example: Parameters, Throwable, and Supplier

The program below configures JUL to demonstrate `System.Logger`. The formatter prints the formatted message and the `Throwable`'s type/message so the output is easy to inspect.

**File SystemLoggerThrowableDemo.java:**

~~~java
import java.text.MessageFormat;
import java.util.logging.ConsoleHandler;
import java.util.logging.Formatter;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class SystemLoggerThrowableDemo {
    private static final class CompactFormatter extends Formatter {
        @Override
        public String format(LogRecord record) {
            StringBuilder result = new StringBuilder();
            result.append(record.getLevel().getName()).append(": ")
                    .append(formatMessage(record));

            if (record.getThrown() != null) {
                result.append(" [thrown=")
                        .append(record.getThrown().getClass().getSimpleName())
                        .append(": ")
                        .append(record.getThrown().getMessage())
                        .append("]");
            }

            return result.append(System.lineSeparator()).toString();
        }
    }

    public static void main(String[] args) {
        String loggerName = SystemLoggerThrowableDemo.class.getName();
        Logger jul = Logger.getLogger(loggerName);
        jul.setUseParentHandlers(false);
        jul.setLevel(Level.ALL);

        ConsoleHandler handler = new ConsoleHandler();
        handler.setLevel(Level.ALL);
        handler.setFormatter(new CompactFormatter());
        jul.addHandler(handler);

        System.Logger logger = System.getLogger(loggerName);
        int orderId = 731;
        String customer = "An";

        logger.log(
                System.Logger.Level.INFO,
                "Order {0} processed for customer {1}",
                new Object[] { orderId, customer }
        );

        IllegalStateException failure =
                new IllegalStateException("database unavailable");

        logger.log(
                System.Logger.Level.ERROR,
                "Could not save order " + orderId,
                failure
        );

        String formatted = MessageFormat.format(
                "Could not process order {0}",
                orderId
        );
        logger.log(System.Logger.Level.ERROR, formatted, failure);

        logger.log(
                System.Logger.Level.DEBUG,
                () -> "diagnostic for order " + orderId
        );
    }
}
~~~

Compile and run on JDK 17 or later:

~~~bash
javac --release 17 -Xlint:all SystemLoggerThrowableDemo.java
java -cp . SystemLoggerThrowableDemo
~~~

Output:

~~~text
INFO: Order 731 processed for customer An
SEVERE: Could not save order 731 [thrown=IllegalStateException: database unavailable]
SEVERE: Could not process order 731 [thrown=IllegalStateException: database unavailable]
FINE: diagnostic for order 731
~~~

JUL maps `System.Logger.Level.ERROR` to `SEVERE` and `DEBUG` to `FINE`. The example's formatter only prints the exception type and message; a production formatter can output the full stack trace using `printStackTrace` or the corresponding export format.

## 13. Common Pitfalls

- **Using %s instead of {0}:** `System.Logger` parameter overloads use `MessageFormat` syntax.
- **Passing a Throwable as the last argument expecting it to replace a placeholder:** The compiler chooses the overload taking `Throwable`; the exception is attached rather than placed in `parameters`.
- **Omitting Throwable and only concatenating exception.getMessage():** Loses the stack trace and cause.
- **Using Throwable as a format parameter when a stack trace is needed:** `new Object[] { throwable }` only turns it into a parameter; use the `Throwable` overload when attaching an error.
- **Forgetting to pre-format before calling the Throwable overload:** If both placeholders and an exception are needed, build the message with `MessageFormat` and pass the message with `Throwable`, or use `Supplier`+`Throwable`.
- **Formatting expensive messages before checking the level:** Use `Supplier` to build the message only when the log level is enabled.
- **Putting side effects inside Supplier:** `Supplier` might not be invoked; use it only to build messages.
- **Forgetting to pass an explicit Object[] when data is already an array:** Pass the array to varargs so its elements become format parameters.
- **Confusing formatting with localization:** `ResourceBundle` selects the template by locale; `MessageFormat` substitutes placeholders in that template.
- **Logging the same exception at every layer:** Creates duplicate records; pick one boundary responsible for logging.
- **Backend losing Throwable:** Adapters should place the exception in the record's `thrown` field rather than only concatenating it as a string.
- **Logging secret data in messages:** Do not log passwords, tokens, credentials, or unnecessary personal data.

## 14. Key Takeaways

Use `log(level, format, params...)` to substitute `MessageFormat` placeholders. Use `log(level, message, throwable)` to attach an exception for the backend. If both are needed, pre-format the message with `MessageFormat` and call the `Throwable` overload, or use `Supplier` combined with `Throwable` for lazy message construction. Watch out for overload resolution: a last argument of type `Throwable` selects the `Throwable` overload, not a format parameter. For localization, use the `ResourceBundle` overloads to translate the message key and then format parameters. Log at the proper boundary, preserve the cause, and avoid repeating the same stack trace across multiple layers.

## 15. References

- [System.Logger – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.Logger.html)
- [System.LoggerFinder – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.LoggerFinder.html)
- [MessageFormat – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/MessageFormat.html)
- [LogRecord – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.logging/java/util/logging/LogRecord.html)
- [Formatter – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.logging/java/util/logging/Formatter.html)