# Reducing Logic Duplication Across `default` Methods Using `private` Interface Methods

An interface can provide multiple `default` methods so that implementing classes share behavior. When these methods all need to validate data, normalize input, or produce output according to the same rule, that processing logic is easily duplicated across multiple places. Each copy must be updated separately, so they can gradually yield different results as rules change.

Java has supported `private` methods inside interfaces since Java 9. This remains a supported capability in modern Java versions. You can extract the repeated processing into a `private` helper, and then have the `default` methods call that helper. The shared logic is consolidated in one place without becoming part of the public API.

## 1. Why Do `default` Methods Easily Duplicate Logic?

Suppose an interface has two operations for building notification content: one that builds a creation notification and one that builds a reminder notification. Both need to:

- Check whether the recipient is valid.
- Strip leading and trailing whitespace.
- Combine the channel name, notification type, and recipient into a single string.

If each `default` method rewrites these steps itself, a small change such as how data is validated or how the string is formatted will have to be edited in multiple locations. Missing one location can cause the two operations to process the same kind of data in two different ways.

Because this processing only serves methods within the same interface, a `private` method is the right boundary: `default` methods can reuse it, while implementing classes and external callers cannot call the helper directly.

## 2. Extracting Shared Logic into a `private` Method

An interface can declare either a `private` instance method or a `private static` method:

- A `private` instance method can use the object's context and call other instance methods of the interface. It is suitable when the shared processing needs to rely on behavior provided by the implementing class.
- A `private static` method has no `this` and does not depend on a specific object. It is suitable for pure utility operations such as validating or normalizing data.

Both kinds must have a method body. A `private` method is not an extension point for implementing classes to override and is not inherited like a public interface method.

## 3. Complete Example

The example below uses a private instance method to format the notification and a private static method to normalize the recipient. Both `default` methods share the workflow, while each implementing class still provides its own channel name via `channelName()`.

`private` methods in interfaces have existed since Java 9. The example runs on Java 17+ and uses `String.isBlank()` along with `String.strip()`.

Create the file `Main.java`:

```java
interface Notification {
    String channelName();

    default String createdMessage(String recipient) {
        return formatMessage("Created", recipient);
    }

    default String reminderMessage(String recipient) {
        return formatMessage("Reminder", recipient);
    }

    private String formatMessage(String event, String recipient) {
        return channelName() + ": " + event + " notification for "
                + normalizeRecipient(recipient);
    }

    private static String normalizeRecipient(String recipient) {
        if (recipient == null || recipient.isBlank()) {
            throw new IllegalArgumentException("recipient must not be blank");
        }
        return recipient.strip();
    }
}

final class EmailNotification implements Notification {
    @Override
    public String channelName() {
        return "Email";
    }
}

final class SmsNotification implements Notification {
    @Override
    public String channelName() {
        return "SMS";
    }
}

public class Main {
    public static void main(String[] args) {
        Notification email = new EmailNotification();
        Notification sms = new SmsNotification();

        System.out.println(email.createdMessage("  Linh  "));
        System.out.println(sms.reminderMessage("  An  "));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 Main.java
java Main
```

Standard output on stdout:

```text
Email: Created notification for Linh
SMS: Reminder notification for An
```

The program only builds message strings to demonstrate logic sharing; it does not actually send emails or SMS messages.

## 4. Tracing the Call Flow in the Example

1. The caller invokes `createdMessage()` or `reminderMessage()`. These are public `default` methods and can be inherited or overridden by implementing classes.
2. Each `default` method delegates formatting to `formatMessage()`. Because this is a private instance method, it is used inside the interface and can call `channelName()`.
3. The call to `channelName()` is resolved against the actual object. `EmailNotification` returns `Email`, while `SmsNotification` returns `SMS`; the shared processing is still reused.
4. `formatMessage()` calls `normalizeRecipient()`. This is a private static method because checking and stripping whitespace does not require object state.

As a result, the two `default` methods do not have to repeat the validation, normalization, and string concatenation. When formatting rules change, there is only a single helper to inspect.

## 5. Choosing Between a Private Instance Method and a Private Static Method

Use a private instance method when the shared processing needs to call an instance method of the interface, needs to rely on behavior provided by the implementing class, or needs the object's context. In the example, `formatMessage()` calls `channelName()`, so it is an instance method.

Use a private static method when the operation does not need a specific object. The normalization function in the example only takes input data and returns normalized data, so `normalizeRecipient()` is static. A private static method can be called from other static or instance methods in the same interface.

There is no need to make every helper static out of habit. Choose the method kind based on whether the helper needs an instance context.

## 6. Access Scope and Limits to Keep in Mind

- A `private` method only serves code inside the interface that declares it. Callers cannot invoke `email.formatMessage(...)` or `email.normalizeRecipient(...)`.
- Implementing classes do not inherit and cannot override private helpers. If an implementing class declares a method with the same name, that is not overriding the interface's private helper.
- A `default` method is a public instance method with a body; a `private` method is an internal implementation detail. Do not use `private default` or `private abstract`: a private helper must have an implementation body.
- Private helpers do not resolve conflicts between two `default` methods with the same signature coming from two independent interfaces. The implementing class must still resolve that conflict by providing an appropriate implementation.
- Private interface methods are only appropriate when the shared logic belongs to that interface itself. If multiple interfaces or multiple unrelated classes need the same algorithm, place that processing in a shared component with a clear responsibility.

Avoid creating a helper just to rename a simple one-liner or creating overly deep chains of nested calls. A helper should encapsulate a meaningful rule that can be reused and has a name accurately describing its responsibility.

## 7. How to Apply This When Refactoring

When you see multiple `default` methods with similar processing blocks, identify the exact shared part and differing parts. Move the shared part into a private helper; keep the differing parts in parameters or in instance methods that the interface requires implementing classes to provide. Afterward, test valid data, empty data, and invalid data cases to ensure the `default` methods preserve the right behavior.

Private methods in interfaces help organize shared implementation logic without expanding the public contract. Use private instance methods for logic that needs an object context, private static methods for logic independent of an object, and keep `default` methods focused on the behavior that interface users actually need.
