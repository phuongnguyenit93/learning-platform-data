# Localized Messages via ResourceBundle in Java Logging

**ResourceBundle** lets you separate message text from source code so an application can choose wording by **Locale**. In Java Logging (**java.util.logging**), a logger can record a message key along with parameters; the formatter uses the `ResourceBundle` to resolve the key into text in the right language when displaying the log.

This approach allows a business event to keep the same meaning and log level across all languages, while the wording can vary by operator or log viewer interface. For systems requiring automated analysis, keep the event key, logger name, and level stable; translations belong to the presentation layer, not the event identifier.

## 1. What Problem Does ResourceBundle Solve?

If wording is hard-coded directly in source code:

~~~java
logger.info("User signed in");
~~~

then every place using that message must modify code when adding a language. Wording can also easily be duplicated inconsistently across modules.

`ResourceBundle` externalizes wording as data:

~~~java
logger.logrb(
    Level.INFO,
    MyService.class.getName(),
    "login",
    bundle,
    "user.login",
    new Object[] {"An"}
);
~~~

Here:

- **bundle** is the message set for a specific locale.
- **user.login** is the stable key in the resource file.
- **An** is the parameter inserted into the message pattern.
- **Level.INFO** and the logger name remain unchanged even though the message is translated.

Business code emits the same event. The resource bundle determines the wording for Vietnamese, English, or another locale.

## 2. Locale and Bundle Lookup Rules

`Locale` describes a language, region, and optionally a script or variant. Use BCP 47 language tags:

~~~java
Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale english = Locale.forLanguageTag("en-US");
~~~

Suppose the base name is **messages.LogMessages**; Java looks up files by convention:

~~~text
messages/
  LogMessages.properties
  LogMessages_vi.properties
  LogMessages_vi_VN.properties
  LogMessages_en.properties
~~~

File names are built from the base name and locale parts:

| File | Purpose |
|---|---|
| LogMessages.properties | Root bundle, used as fallback |
| LogMessages_vi.properties | General Vietnamese |
| LogMessages_vi_VN.properties | Vietnamese for Vietnam |
| LogMessages_en.properties | English |

For locale **vi-VN**, Java tries the most specific matching bundle first, then falls back to a less specific locale such as **vi**, and then to the root bundle. Candidate rules may also include script and variant if the locale has those components.

Creating a bundle:

~~~java
ResourceBundle bundle =
    ResourceBundle.getBundle("messages.LogMessages", vietnamese);
~~~

**bundle.getLocale()** indicates the locale of the bundle actually selected. If only **LogMessages_vi.properties** exists, the result is locale **vi**, even though the requested locale was **vi-VN**.

If no bundle matches the requested locale, the lookup mechanism may also try the JVM's default locale before using the root bundle. Therefore, provide a root bundle and the needed translations; do not rely on the server's default locale to determine the business language.

## 3. Properties File Structure and UTF-8

A root file might be:

~~~properties
app.started=Application started.
user.login=User {0} signed in.
requests.processed=Processed {0} requests.
connection.closed=Connection closed: {0}
~~~

Vietnamese version:

~~~properties
app.started=Ứng dụng đã khởi động.
user.login=Người dùng {0} đã đăng nhập.
requests.processed=Đã xử lý {0} yêu cầu.
~~~

Points to note:

- Each line contains a `key=value` pair.
- Keys should be stable, carry business meaning, and be language-independent.
- Values are translated text; preserve placeholders such as `{0}` and `{1}`.
- Save files in UTF-8, especially when Vietnamese diacritics are present.
- Avoid duplicate keys because a later declaration can overwrite an earlier value.
- `=`, `:`, leading whitespace, `#`, and `!` have special escape rules in properties files; if text starts with special characters or spans multiple lines, escape them properly.

Since Java 9, properties bundles loaded by `ResourceBundle` default to UTF-8. This is convenient for Unicode translations without converting characters to `\uXXXX` escapes. This rule applies to resource bundle properties; do not infer that every way of reading files via `Properties.load(InputStream)` automatically uses UTF-8. With `Properties`, encoding still depends on the overload: `load(InputStream)` has its own rules, whereas `load(Reader)` uses the `Reader`'s encoding.

## 4. Retrieving Messages by Key

Example loading a bundle and reading a string:

~~~java
Locale locale = Locale.forLanguageTag("vi-VN");
ResourceBundle bundle =
    ResourceBundle.getBundle("messages.LogMessages", locale);

String title = bundle.getString("app.started");
~~~

`getString(key)` searches for the key in the selected bundle and its parent bundles along the fallback chain. If the key is absent from the specific bundle but exists in a parent bundle, the parent value is used.

If the key does not exist anywhere in the chain, `getString` throws `MissingResourceException`. This is usually a configuration or resource-packaging bug; do not silently replace it with an empty string because logs would lose information.

You can check beforehand:

~~~java
if (bundle.containsKey("user.login")) {
    String pattern = bundle.getString("user.login");
}
~~~

Do not call `containsKey` for every message on a hot path if bundles and keys are already verified during build/test. It is better to validate bundle completeness when packaging the application.

## 5. Integrating ResourceBundle with java.util.logging

Java Logging supports resource bundles directly on `LogRecord`.

### Using logrb with a Specific Bundle

Overload accepting `ResourceBundle`:

~~~java
logger.logrb(
    Level.INFO,
    MyService.class.getName(),
    "login",
    bundle,
    "user.login",
    new Object[] {"An"}
);
~~~

The parameters include level, source class name, source method name, bundle, message key, and parameter array.

When a handler uses `Formatter.formatMessage(record)`, the formatter gets the key from `LogRecord`, looks up the text in the resource bundle, and substitutes the placeholders with the parameters. For example, the key `user.login` can be formatted as:

~~~text
Người dùng An đã đăng nhập.
~~~

Using the overload with a specific bundle is useful when the locale is selected per user, tenant, or request. Each log call can carry the appropriate bundle without mutating the JVM-wide default locale.

### Attaching a Bundle Name to a Logger

You can obtain a logger with a bundle name:

~~~java
Logger logger =
    Logger.getLogger("com.example.account", "messages.LogMessages");
~~~

Then regular `log` methods can use message keys from the bundle attached to the logger:

~~~java
logger.log(Level.INFO, "user.login", new Object[] {"An"});
~~~

This approach fits when a logger always uses a single bundle and locale according to the logging configuration. If you need to choose a bundle by locale on each log call, `logrb` with an explicit `ResourceBundle` object is easier to control.

### Formatter Is Responsible for Presentation

`LogRecord` stores the message key, parameters, and resource bundle metadata. The formatter decides how to turn the record into text.

A simple formatter can use `formatMessage`:

~~~java
final class MessageOnlyFormatter extends java.util.logging.Formatter {
    @Override
    public String format(LogRecord record) {
        return formatMessage(record);
    }
}
~~~

The JDK's default formatter also has a mechanism to format messages through a resource bundle. Applications can create custom formatters if they need timestamps, logger names, threads, event IDs, or JSON formatting.

Do not manually call `bundle.getString(key)` everywhere and log the already-translated string if the logging system can carry the bundle and key in `LogRecord`. Keeping full metadata on the record lets handlers choose the appropriate display or export format.

## 6. MessageFormat and Dynamic Parameters

Messages often contain data that varies per event:

~~~properties
user.login=Người dùng {0} đã đăng nhập.
file.deleted=Đã xóa tệp {0} khỏi thư mục {1}.
requests.processed=Đã xử lý {0} yêu cầu.
~~~

Logging with parameters:

~~~java
logger.logrb(
    Level.INFO,
    MyService.class.getName(),
    "login",
    bundle,
    "user.login",
    new Object[] {"An"}
);
~~~

`Formatter.formatMessage` uses `MessageFormat` rules when the record has parameters. When formatting outside logging, you can create a `MessageFormat` with a specific locale:

~~~java
MessageFormat format =
    new MessageFormat(bundle.getString("user.login"), locale);

String message = format.format(new Object[] {"An"});
~~~

Common placeholder types:

| Placeholder | Meaning |
|---|---|
| {0} | Inserts the first argument |
| {0,number} | Formats a number |
| {0,number,integer} | Formats an integer |
| {0,date,short} | Formats a date |
| {0,time,short} | Formats a time |
| {0,choice,...} | Chooses a pattern by value range |

### Formatting Numbers and Dates by Locale

Do not format numbers or dates by manual string concatenation. Use a formatter bound to the display locale:

~~~java
NumberFormat numbers = NumberFormat.getIntegerInstance(locale);
String countText = numbers.format(12500);
~~~

If you pass an already-formatted string into `{0}`, the result does not depend on the default locale of the thread processing the record. In a custom formatter, you can construct `MessageFormat(pattern, locale)` so `MessageFormat` uses the intended locale.

For dates/times, consider `DateTimeFormatter` with an appropriate locale and `ZoneId`. Locale determines presentation; time zone determines local wall-clock time. These two concepts are not interchangeable.

### Escaping Quotes in MessageFormat

`MessageFormat` uses single quotes to quote special syntax. To display a single quote in the output, write two consecutive single quotes in the pattern:

~~~properties
quote.example=Người dùng ''{0}'' đã đăng nhập.
~~~

When translating, do not remove or reorder placeholders arbitrarily. Translators may reorder `{0}`, `{1}` to fit a language's grammar, but the count and meaning of parameters must be preserved.

## 7. Fallback and Translation Completeness

Suppose the root bundle has:

~~~properties
connection.closed=Connection closed: {0}
~~~

but the Vietnamese bundle does not declare that key. When calling `bundle.getString("connection.closed")`, Java searches the parent bundle and retrieves the English sentence from the root file.

Key-level fallback prevents the application from failing just because one translation is missing. However, it can produce logs mixing multiple languages in the same session. For production applications, verify the completeness of each bundle and decide clearly which keys are allowed to fall back.

Some principles:

- The root bundle must contain all standard keys.
- Translations should be checked against the root key list in CI.
- Missing keys causing fallback should be surfaced during testing or monitoring.
- Do not use a single generic default translation for every key; it destroys semantics.
- Do not let keys change by language or by translated wording.

`ResourceBundle` is cached by base name, locale, and class loader/module. Do not reload bundles on every log call. When updating resource files while an application is running, establish a clear reload strategy; `ResourceBundle.clearCache()` should only be used when cache refresh is truly needed, never on a hot path.

## 8. Where Should Log Locale Be Chosen?

Log locale is an architectural decision. One server may serve users with different locales, while operational logs are typically read by support teams in one common locale.

Options:

1. **Service-fixed locale:** server logs always use one standard language for easy searching and operations.
2. **Per-tenant or per-user locale:** suitable when logs are surfaced in a tenant/user-specific UI; select the bundle explicitly per request.
3. **Viewer-side locale:** store the event key and parameters, then translate in the dashboard. This is often best when the same log must be viewed in multiple languages.

Do not call `Locale.setDefault()` per request. It is JVM-wide state and can affect other threads, other formatters, and other libraries. Pass `Locale` or `ResourceBundle` explicitly to where formatting occurs.

## 9. Structured Logs and Translated Messages

Localized messages should not sacrifice log searchability and analysis.

For example, if you only store:

~~~text
Người dùng An đã đăng nhập.
~~~

an analytics system must understand multiple translations of the same event. It is better to keep a stable event key:

~~~text
event=user.login
userId=...
locale=vi-VN
message=Người dùng An đã đăng nhập.
~~~

`java.util.logging` provides `LogRecord` with level, logger name, source class/method, message, parameters, throwable, and resource bundle. A custom handler can export these stable fields to JSON or a centralized system.

Recommendations:

- Keep event keys stable, such as `user.login` or `payment.declined`.
- Keep `Level` and logger name independent of translation.
- Put variable data in `parameters` or structured fields.
- Translate wording only at the formatter or log-viewer layer.
- Do not put passwords, tokens, session secrets, or unnecessary personal data in logs.
- Do not use translated wording as the primary query key.

For technical logs and server alerts, a standard language paired with stable event keys generally makes on-call response, alerting, and cross-service analysis easier. Translations can be rendered in the admin UI if needed.

## 10. Applications in Named Modules

In classpath applications, bundle files are typically placed along a path matching the base name, such as `messages/LogMessages_vi.properties`.

In applications using the Java Platform Module System, resource lookup is also subject to module packaging and encapsulation rules. Bundles should reside in an appropriate module relative to calling code; when bundles need to be provided from another module, you can use the `ResourceBundleProvider` SPI and declare `uses`/`provides` in `module-info.java`.

Do not assume a resource bundle visible on the classpath will be discovered identically when migrating an application to named modules. Test module packaging and resource paths in the actual deployment configuration.

## 11. Runnable Java Example: Java Logging with a Vietnamese Bundle

File structure:

~~~text
project/
  LocalizedLoggingExample.java
  messages/
    LogMessages.properties
    LogMessages_vi.properties
~~~

`messages/LogMessages.properties`:

~~~properties
app.started=Application started.
user.login=User {0} signed in.
requests.processed=Processed {0} requests.
connection.closed=Connection closed: {0}
~~~

`messages/LogMessages_vi.properties`:

~~~properties
app.started=Ứng dụng đã khởi động.
user.login=Người dùng {0} đã đăng nhập.
requests.processed=Đã xử lý {0} yêu cầu.
~~~

Program `LocalizedLoggingExample.java`:

~~~java
import java.text.NumberFormat;
import java.util.Locale;
import java.util.ResourceBundle;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class LocalizedLoggingExample {
    private static final class MessageOnlyFormatter
            extends java.util.logging.Formatter {
        @Override
        public String format(LogRecord record) {
            return formatMessage(record);
        }
    }

    public static void main(String[] args) {
        Locale locale = Locale.forLanguageTag("vi-VN");
        ResourceBundle bundle =
            ResourceBundle.getBundle("messages.LogMessages", locale);

        Logger logger = Logger.getLogger("example.localized");
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.INFO);

        Handler handler = new Handler() {
            {
                setLevel(Level.ALL);
                setFormatter(new MessageOnlyFormatter());
            }

            @Override
            public void publish(LogRecord record) {
                if (isLoggable(record)) {
                    System.out.println(getFormatter().format(record));
                }
            }

            @Override
            public void flush() {
            }

            @Override
            public void close() {
            }
        };
        logger.addHandler(handler);

        System.out.println(
            "bundle locale=" + bundle.getLocale().toLanguageTag()
        );

        logger.logrb(Level.INFO, LocalizedLoggingExample.class.getName(),
            "main", bundle, "app.started", new Object[0]);

        logger.logrb(Level.INFO, LocalizedLoggingExample.class.getName(),
            "main", bundle, "user.login", new Object[] {"An"});

        String formattedCount =
            NumberFormat.getIntegerInstance(locale).format(12500);
        logger.logrb(Level.INFO, LocalizedLoggingExample.class.getName(),
            "main", bundle, "requests.processed",
            new Object[] {formattedCount});

        logger.logrb(Level.INFO, LocalizedLoggingExample.class.getName(),
            "main", bundle, "connection.closed",
            new Object[] {"api.example.test"});
    }
}
~~~

Compile and run from the `project` directory with Java 17 or later:

~~~shell
javac --release 17 -Xlint:all -d out LocalizedLoggingExample.java
cp -R messages out/
java -cp out LocalizedLoggingExample
~~~

Exact `stdout` output:

~~~text
bundle locale=vi
Ứng dụng đã khởi động.
Người dùng An đã đăng nhập.
Đã xử lý 12.500 yêu cầu.
Connection closed: api.example.test
~~~

Explanation:

1. The requested locale is `vi-VN`, but only `LogMessages_vi.properties` exists; therefore `bundle.getLocale()` returns `vi`.
2. The logger disables parent handlers so the example prints only the message, without adding the default `ConsoleHandler`'s timestamp or metadata.
3. `logrb` takes the explicit bundle and key; `MessageOnlyFormatter` uses `formatMessage` to look up the key and insert parameters.
4. The number `12.500` is formatted using `NumberFormat` with locale `vi-VN` before being passed into the message. This avoids relying on the formatter's default locale.
5. The key `connection.closed` is absent from the Vietnamese bundle, so `ResourceBundle` retrieves the value from the root bundle. This demonstrates key-based fallback; real applications should verify translation completeness to avoid unintended mixed languages.

The example uses `logrb` rather than logging already-translated sentences directly so that `LogRecord` retains the resource bundle and message key. The formatter determines the final wording when the record is emitted.

## 12. Common Pitfalls

- **Hard-coding wording everywhere:** Hard to translate consistently and hard to update text.
- **Using translated text as keys:** Keys should be stable and language-independent.
- **Forgetting the root bundle:** Locales without translations may fail to find a suitable resource.
- **Missing keys in a specific bundle:** Java may pull keys from a parent bundle, leading to mixed-language logs.
- **Altering placeholders while translating:** Can cause formatting errors or display wrong data.
- **Confusing ResourceBundle with Properties.load(InputStream):** Encoding rules differ; Java 9's UTF-8 default for `ResourceBundle` does not make all `Properties` reading methods automatically use UTF-8.
- **Calling Locale.setDefault() inside a request:** Mutates JVM-wide state and affects other threads.
- **Formatting numbers using the machine's default locale:** Results may differ from the locale requested by the log viewer.
- **Storing only translated sentences:** Makes aggregating the same event across languages difficult; keep event keys and structured fields.
- **Loading bundles for every log record:** `ResourceBundle` is cached; no need to recreate it or clear the cache on hot paths.
- **Using logrb while the formatter ignores the bundle:** Having a bundle on a record does not guarantee every custom formatter displays it properly; the formatter must format the message from `LogRecord`.
- **Putting sensitive data in placeholders:** Translation does not make log data safe; redaction policies and access controls are still required.

## 13. Official References

- ResourceBundle — Java SE 26 API: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.html — bundle lookup, locale candidates, parent fallback, caching, and `ResourceBundleProvider`.
- Logger — Java SE 26 API: https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Logger.html — `logrb`, logger resource bundles, and parameterized logging.
- Formatter — Java SE 26 API: https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Formatter.html — `formatMessage` and how formatters resolve bundle keys.
- MessageFormat — Java SE 26 API: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/MessageFormat.html — placeholders, number/date formatting, and pattern syntax.
- JEP 226: UTF-8 Property Resource Bundles: https://openjdk.org/jeps/226 — change to UTF-8 default encoding for properties resource bundles since Java 9.