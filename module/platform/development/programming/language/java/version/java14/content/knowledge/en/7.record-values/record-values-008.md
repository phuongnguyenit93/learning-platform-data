# Preventing Sensitive Data Leaks Through a Record's String Representation

> **Topic:** Java 14 → Record values. Records were a *preview* feature in Java 14 and became **standard in Java 16** (JEP 395). This lesson uses only record semantics that still apply in modern Java. Examples compile with `--release 17` on up-to-date JDKs such as JDK 21/25; there is no need to install JDK 14 or pass `--enable-preview`.

## 1. What You Need to Understand and Be Able to Do

A `record` describes a typed, named set of data. Java automatically generates `toString()` for easy inspection, but that string can include **every component's value**. If a component holds a token, password, verification code, email, or personal data, simply logging the object can cause a leak.

After this lesson, you should be able to:

1. Explain how Java generates default `toString()` and why `private final` does not hide data in string output.
2. Identify paths that convert a record to text: `println`, string concatenation, `String.valueOf`, formatters, loggers, and exceptions.
3. Write an explicit `public String toString()` to omit sensitive data.
4. Design dedicated records for auditing/logging with safe components instead of relying on redaction everywhere.
5. Inspect nested records, lists, and referenced objects that have their own `toString()`.
6. Write tests preventing a sample marker token from appearing in strings; understand why this does **not** automatically protect JSON, component accessors, memory, or tracing systems.

## 2. How Java's Generated `toString()` Works

Example:

~~~java
record LoginData(String account, String accessToken) {}
~~~

The record gets a canonical constructor, two accessors `account()` and `accessToken()`, plus `equals`, `hashCode`, and `toString` unless explicitly declared. Java Language Specification §8.10.3 specifies that default `toString()` produces a string from the **record name and the names/string representations of its components**. For reference components, representation relies on the referenced value's `toString()`. Java cannot tell which component is a secret.

On modern JDKs, the string typically looks like this (**illustrative** only):

~~~text
LoginData[account=demo, accessToken=FAKE_TOKEN_FOR_LESSON]
~~~

**Do not depend on the exact brackets, commas, spacing, or formatting** of Java-generated `toString()`. The specification does not define a format for applications to parse like JSON/CSV. What matters for security is that **sensitive values appear in the output**.

In practice, a `record` is a class with `private final` component fields, yet its accessors are still `public` methods. Having no setters does not mean "values cannot be read" or "secrets are encrypted." The default string exists for observability, not information-control policy.

### Runnable Example: Detecting Exposure Without Printing Secrets

Create **`RecordLeakDemo.java`**:

~~~java
record LoginData(String account, String accessToken) {}

public class RecordLeakDemo {
    public static void main(String[] args) {
        String fakeToken = "FAKE_TOKEN_FOR_LESSON";
        LoginData data = new LoginData("demo", fakeToken);
        String description = data.toString();

        System.out.println(description.contains(fakeToken));
        System.out.println(description.contains("accessToken"));
    }
}
~~~

Compile and run with a JDK supporting target level 17:

~~~bash
javac --release 17 RecordLeakDemo.java
java RecordLeakDemo
~~~

**Exact output:**

~~~text
true
true
~~~

The code never prints the token; it prints only checks for the **fake** token's presence. Both `true` lines prove that sending `data` to the console or a log risks exposing component values.

**Never use real passwords or tokens in practice exercises**, even on a personal machine: terminals, CI logs, and test reports may be saved or shared.

## 3. Places Where `toString()` Can Be Invoked Unintentionally

| Expression / mechanism | What happens | Risk |
| --- | --- | --- |
| `System.out.println(record)` | Converts object to string, typically via `String.valueOf` and `toString` | Record contents are written to console. |
| `"value=" + record` | String concatenation requests string representation of object | Secrets can enter logs or exceptions. |
| `String.valueOf(record)` | Calls `toString()` when reference is non-`null` | Creates a `String` copy of the secret. |
| `String.format("%s", record)` | `%s` formats the object's string representation | Data may appear in messages or reports. |
| `logger.info("{}", record)` in some libraries | Formatter may call `toString()` or serialize object per config | Secrets may reach centralized logging systems. |
| `throw new IllegalStateException("Bad: " + record)` | Builds exception message from record's string | Stack traces or issue trackers may store secrets. |
| `record Wrapper(Inner inner)` | `Wrapper.toString()` can embed `Inner.toString()` | Indirect leaks through nested data. |

**Do not assume every logging framework behaves the same way.** One logger may call `toString()`, whereas a structured encoder may extract components as JSON fields. Never rely on a single redaction mechanism to assume every channel is protected.

The problem does not disappear just because a log level is `DEBUG`: debug logs can be enabled during incident response, collected by APM tools, or backed up. Prefer eliminating secrets **before they enter observability pipelines**.

## 4. Approach 1: Override `toString()` to Redact Everything

You can write `public String toString()` directly in the record. This controls only the **string representation** of the object.

When there is no reason to log components, return a **fixed string**. Avoid concatenating raw components inside this method.

### Standalone Example: Safe String Representation

Create **`RedactedRecordDemo.java`**:

~~~java
import java.util.Objects;

record ApiCredential(String clientId, String secret) {
    ApiCredential {
        Objects.requireNonNull(clientId, "clientId");
        Objects.requireNonNull(secret, "secret");
    }

    @Override
    public String toString() {
        return "ApiCredential[REDACTED]";
    }
}

public class RedactedRecordDemo {
    public static void main(String[] args) {
        String fakeSecret = "FAKE_SECRET_FOR_LESSON";
        ApiCredential credential =
                new ApiCredential("client-demo", fakeSecret);

        System.out.println(credential);
        System.out.println(credential.toString().contains(fakeSecret));
        System.out.println(credential.secret().equals(fakeSecret));
    }
}
~~~

Run:

~~~bash
javac --release 17 RedactedRecordDemo.java
java RedactedRecordDemo
~~~

**Exact output:**

~~~text
ApiCredential[REDACTED]
false
true
~~~

Key points:

- `println(credential)` invokes the explicit `toString()` and prints only the `REDACTED` label.
- `contains(fakeSecret)` evaluates to `false`: no secret appears in the string.
- `credential.secret()` **still returns the secret**; `toString()` does not erase data or change the accessor API.
- Java still generates `equals` and `hashCode` from the components if you do not declare them explicitly. **Overriding `toString()` does not change equality semantics**.
- `Objects.requireNonNull` in the constructor validates input; it is not a secret-protection mechanism.
- `@Override` lets the compiler verify the signature. An overridden `toString()` must be `public`, return `String`, and take no parameters.

Code that is **insecure** even though syntactically valid Java:

~~~java
@Override
public String toString() {
    return "ApiCredential[secret=" + secret + "]";
}
~~~

This is a **fragment inside a record** with a `secret` component, not a runnable program. It merely changes the wording while still exposing the entire secret.

**Never call `this.toString()` inside `toString()` itself** to build output: unbounded recursion throws `StackOverflowError`. Use literals or explicitly allowed fields.

## 5. Approach 2: Expose Only Approved Metadata

Sometimes a system needs to identify the **event type** and **outcome**, without tokens or personal identifiers. Select displayed fields using an *allowlist*: emit only approved fields rather than relying on a denylist of a few names like `password`/`token`.

### Standalone Example: Representing an Authentication Event

Create **`AllowedMetadataDemo.java`**:

~~~java
enum AuthAction {
    LOGIN,
    ROTATE_TOKEN
}

record AuthEvent(
        AuthAction action,
        boolean success,
        String accountId,
        String accessToken) {

    @Override
    public String toString() {
        return "AuthEvent[action=" + action
                + ", success=" + success
                + ", accountId=[REDACTED]"
                + ", accessToken=[REDACTED]]";
    }
}

public class AllowedMetadataDemo {
    public static void main(String[] args) {
        String fakeToken = "FAKE_TOKEN_FOR_LESSON";
        AuthEvent event = new AuthEvent(
                AuthAction.LOGIN, true, "user-demo", fakeToken);

        String rendered = event.toString();
        System.out.println(rendered);
        System.out.println(rendered.contains(fakeToken));
        System.out.println(rendered.contains("user-demo"));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 AllowedMetadataDemo.java
java AllowedMetadataDemo
~~~

**Exact output:**

~~~text
AuthEvent[action=LOGIN, success=true, accountId=[REDACTED], accessToken=[REDACTED]]
false
false
~~~

Why does `AuthAction` use an `enum`? Values `LOGIN` and `ROTATE_TOKEN` form a closed set. Never concatenate arbitrary user input directly into logs, because beyond data leaks it also risks **log injection** via newlines or control characters.

In real applications, even `accountId`, IP addresses, request IDs, or business states can be sensitive depending on log consumers and security policies. Decide which fields are **necessary and permitted** before constructing messages. An allowlist is easier to audit than printing every component by default and trying to mask a few values.

**For passwords, API keys, session tokens, and verification codes, prefer logging nothing at all**, not even the last four characters or a custom hash, unless governed by an explicit policy. Partial masking does not always make a value harmless.

## 6. Approach 3: Design a Dedicated Record for Logging

A domain record may need to hold data that an authorized component uses. A record dedicated to logging **does not need** those components at all. This design eliminates the risk of someone forgetting or accidentally deleting a redacted `toString()`.

### Standalone Example: Audit DTO Without Secrets

Create **`AuditOnlyDemo.java`**:

~~~java
enum EventKind {
    AUTH_ATTEMPT,
    TOKEN_ROTATION
}

record AuditEntry(EventKind kind, boolean success, int statusCode) {}

public class AuditOnlyDemo {
    public static void main(String[] args) {
        AuditEntry event =
                new AuditEntry(EventKind.AUTH_ATTEMPT, false, 401);

        System.out.println(
                event.kind() + " | "
                + event.success() + " | "
                + event.statusCode());
    }
}
~~~

Run:

~~~bash
javac --release 17 AuditOnlyDemo.java
java AuditOnlyDemo
~~~

Exact output:

~~~text
AUTH_ATTEMPT | false | 401
~~~

`AuditEntry` has no password, token, or email. Therefore, even **this record's** default `toString()` cannot pull them from its own components. The retained operational fields still identify the event kind and outcome.

When a correlation ID is needed, use a dedicated technical identifier evaluated for privacy rather than reusing access tokens or session cookies as trace IDs. Protect log access permissions and retention windows too, as metadata can still correlate activities.

**Design preference:** construct safe events where events occur and pass those events to the logger. Do not pass full credentials, request bodies, or PII-bearing objects across multiple layers hoping the logging layer will strip them out.

## 7. Pitfalls with Nested Records, `List`, and `Map`

Records can hold reference-type components. The outer record's default `toString()` can invoke the string representation of inner objects. If a component is a nested record, collection, or map containing secrets, a leak can happen **without the word "token" appearing in the top-level record**.

Example:

~~~java
record SecretPayload(String token) {}
record Envelope(String operation, SecretPayload payload) {}
~~~

`Envelope`'s representation can include `SecretPayload.toString()`, which in turn includes `token`. Naming a component `payload` or `context` does not make the data safe.

### Standalone Example: Seeing Two-Level Exposure

Create **`NestedRecordDemo.java`**:

~~~java
record UnsafePayload(String secret) {}

record UnsafeEnvelope(String kind, UnsafePayload payload) {}

record MaskedPayload(String secret) {
    @Override
    public String toString() {
        return "MaskedPayload[REDACTED]";
    }
}

record MaskedEnvelope(String kind, MaskedPayload payload) {
    @Override
    public String toString() {
        return "MaskedEnvelope[REDACTED]";
    }
}

public class NestedRecordDemo {
    public static void main(String[] args) {
        String fakeSecret = "FAKE_SECRET_FOR_LESSON";

        UnsafeEnvelope unsafe = new UnsafeEnvelope(
                "auth", new UnsafePayload(fakeSecret));

        MaskedPayload payload = new MaskedPayload(fakeSecret);
        MaskedEnvelope masked = new MaskedEnvelope("auth", payload);

        System.out.println(unsafe.toString().contains(fakeSecret));
        System.out.println(masked);
        System.out.println(masked.toString().contains(fakeSecret));
        System.out.println(payload.toString().contains(fakeSecret));
    }
}
~~~

Run:

~~~bash
javac --release 17 NestedRecordDemo.java
java NestedRecordDemo
~~~

Exact output:

~~~text
true
MaskedEnvelope[REDACTED]
false
false
~~~

Reasons:

- Neither `Unsafe...` record overrides `toString()`. The outer record includes the inner object's representation, which leaks the secret.
- `MaskedPayload` redacts its own representation.
- `MaskedEnvelope` redacts the entire outer representation so it does not depend on changes to `kind` or `payload`.
- Even with both strings masked, Java code can still read `masked.payload().secret()`. **Overriding `toString()` creates no access-control mechanism.**

With `record Batch(List<UnsafePayload> items)` or `record Metadata(Map<String, Object> values)`, a collection's default `toString()` can invoke `toString()` on its elements. A nested type with a custom `toString()` can also reveal data unintentionally. Review **the entire object graph reaching logging channels**, not just the outer record.

## 8. Exceptions and Loggers Are the Easiest Leak Points

During error handling, concatenating objects into exception messages is a risky habit:

~~~java
// Insecure illustration if credential holds sensitive data:
throw new IllegalArgumentException("Invalid credential: " + credential);
~~~

This is a **statement fragment** inside a method with a `credential` variable. If `credential.toString()` includes a token by default, the exception message will contain that token. That message can travel into stack traces, logs, monitoring tools, or API error responses.

Replace it with an error description containing no raw input:

~~~java
throw new IllegalArgumentException("Invalid credential");
~~~

If diagnostics are needed, include **an error code, processing step, or approved operation type**, never raw input data.

Example using logger placeholders `{}` (an **illustrative snippet**, not standalone Java SE):

~~~java
// Can leak data if the formatter renders the whole object:
logger.info("Credential: {}", credential);

// Pass only approved business outcome data:
logger.info("Authentication success: {}", success);
~~~

**Parameterized logging does not redact automatically.** Placeholder behavior depends on the framework, formatter, and encoder; if an argument contains a secret, it can still be written out. For JSON loggers or APM agents, verify **actual emitted output**, since they may inspect components directly rather than calling `toString()`.

Beyond data leaks, raw user input containing `\r` or `\n` can enable **log injection** in some text log formats. Use a consistent log schema, proper encoders/structured logging escaping, and input allowlists. Do not treat stripping newlines with empty strings as a complete solution.

**Do not treat disabling `DEBUG` as a security control:** debug logging can be re-enabled, logs can be forwarded to multiple sinks, and backups can outlive original records. Minimize sensitive data at the source.

## 9. What Overriding `toString()` Does NOT Protect

| Access path | Is redacted `toString()` sufficient? | How to handle |
| --- | --- | --- |
| `println(record)`, string concatenation, `String.valueOf(record)` | Effective when that path actually calls `toString()` | Return a redacted literal or avoid printing sensitive records. |
| Logger using text formatters | Effective depending on how formatter handles objects | Prefer audit DTOs; test the real logger. |
| JSON serialization reading record components | **No** | Configure serializer properly, use separate API response DTOs, test JSON output. |
| `record.secret()` | **No** | Restrict API surface, lifecycle, and code allowed to handle secrets. |
| Debuggers, heap dumps, automatic telemetry | **No** | Restrict tool access, configure APM, control dumps and sensitive data. |
| Record holding nested lists/maps | **Not guaranteed** | Inspect contents and representations of all referenced objects. |
| `equals` and `hashCode` of the record | Unchanged by overriding `toString()` | Components still govern value semantics. |
| HTTP request/response logging, headers | **No** | Strip `Authorization`, `Cookie`, tokens, passwords, and PII from middleware/tracing by policy. |

An annotation telling a JSON serializer to ignore a field **does not automatically** suppress `record.toString()`. Conversely, overriding `toString()` **does not automatically** make Jackson or another JSON library skip an accessor. Each library has its own API and configuration; test against the exact version in use.

If a record holds a `String` secret, redaction does not wipe the secret from memory. If using `char[]`, the array itself is mutable and can still be copied or printed via `Arrays.toString`. Never assume that switching component types or overriding `toString()` turns a record into a secure credential vault.

Records are designed as **transparent, shallowly immutable data carriers**. If protecting secrets at the level of memory, lifecycle, authorization, or serialization is required, design explicit security controls across the **entire data flow**.

## 10. Writing Regression Tests to Keep Secrets Out of Strings

Use a fixed **fake marker**. Tests should never print the marker or contain real credentials; on failure, emit only a generic error message. Multiple string-conversion paths can be verified together.

Create **`SafeRenderingTestDemo.java`**:

~~~java
record SafeToken(String value) {
    @Override
    public String toString() {
        return "SafeToken[REDACTED]";
    }
}

record AuditWrapper(String event, SafeToken token) {
    @Override
    public String toString() {
        return "AuditWrapper[REDACTED]";
    }
}

public class SafeRenderingTestDemo {
    static void requireSecretAbsent(
            String representation, String forbidden) {
        if (representation.contains(forbidden)) {
            throw new AssertionError("secret appeared in output");
        }
    }

    public static void main(String[] args) {
        String fakeSecret = "FAKE_SECRET_FOR_LESSON";
        SafeToken token = new SafeToken(fakeSecret);
        AuditWrapper wrapper = new AuditWrapper("issued", token);

        requireSecretAbsent(token.toString(), fakeSecret);
        requireSecretAbsent(String.valueOf(token), fakeSecret);
        requireSecretAbsent("event=" + wrapper, fakeSecret);
        requireSecretAbsent(String.format("%s", wrapper), fakeSecret);

        System.out.println("rendering checks passed");
    }
}
~~~

Run:

~~~bash
javac --release 17 SafeRenderingTestDemo.java
java SafeRenderingTestDemo
~~~

Exact output:

~~~text
rendering checks passed
~~~

These four checks catch regressions if someone edits `toString()` and accidentally concatenates a secret. They **do not prove** that JSON channels, specific loggers/frameworks, or request tracing are safe. In production systems, test the output of **every relevant serializer, encoder, logger, and HTTP response** using clearly labeled dummy data.

A memorable regression example:

~~~java
record Result(int status) {}
~~~

If later extended to:

~~~java
record Result(int status, String diagnostics) {}
~~~

default `toString()` immediately begins including `diagnostics`. If that new component holds raw requests, tokens, or personal information, a small schema change introduces a leak. Therefore, **every component addition is a reason to review logging pipelines**.

## 11. Design Checklist Before Logging

1. **Classify components:** which components are public, internal, PII, tokens, passwords, session IDs, financial data, or restricted?
2. **Define log purpose:** do you need the event kind, success/failure, or error code, or do you genuinely need specific values?
3. **Keep unnecessary data out of events:** can you create an audit record holding only safe fields instead of passing domain records to loggers?
4. **Control `toString()`:** if a record could still be converted to a string, write an explicit override using an allowlist or redacted literal.
5. **Check nested objects:** could any reference component hold collections, maps, other records, or library objects with their own `toString()`?
6. **Check all output sinks:** console, exceptions, loggers, debuggers, JSON, HTTP, APM, telemetry, reports, and tracing.
7. **Test with dummy tokens:** fail if a marker appears; for serializers, verify actual emitted output rather than assuming `toString()` is used.
8. **Govern log access:** enforce access control, retention, encryption where needed, and incident response if logs ever captured secrets.
9. **Review on schema changes:** adding a component, changing component types, or altering nested structures can change the whole object's output.

**Core design rule:** logs should answer **what happened**, without reconstructing credentials. For tokens, passwords, and verification codes, prefer **never logging values**. For PII, handle strictly according to legal rules, application policy, and least privilege.

## 12. Common Mistakes and Fixes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Assuming immutable records have safe `toString()` | Shallow immutability does not keep secrets out of logs | Classify components and control outputs. |
| Printing records containing `password`/`token` | Generated `toString()` includes every component | Do not log the record; use a separate DTO or redacted override. |
| Overriding `toString()` yet concatenating `secret` | String still exposes the exact secret | Return a literal or approved metadata. |
| Inspecting only the outer record | Nested objects/lists/maps can leak secrets | Audit the entire object graph. |
| Assuming `@Override toString` protects JSON | Serializers typically read components directly | Configure and test JSON serialization separately. |
| Putting raw records into exception messages | Error trackers can store secrets | Use error codes/messages with no raw data. |
| Believing parameterized logging redacts secrets | Formatters can still emit argument values | Pass only safe data. |
| Logging raw user input | Risks PII leaks and log injection | Use allowlists, proper structured encoders, and tests. |
| Disabling debug logs instead of fixing exposure | Debug can be turned back on; logs persist elsewhere | Remove secrets at the source. |
| Testing with real API keys | CI/terminals/saved logs can leak real keys | Use harmless dummy markers only. |
| Parsing record strings as a fixed format | Default `toString()` is not a stable protocol | Use JSON/schemas with explicit field policies. |
| Masking only all but the last few token characters | Partial tokens can still be abused or correlated | Do not log tokens without an explicit policy. |

## 13. Practice Exercises

### Exercise 1 — Keep Passwords Out of `toString()`

Create `record UserCredentials(String username, String password)`. Override `toString()` to return only `"UserCredentials[REDACTED]"`; instantiate it with a dummy marker; verify `toString().contains(fakePassword)` is `false`. Explain why `password()` still returns the value and why the override does not enforce access control.

### Exercise 2 — Design a Separate Audit Event

Given an authentication object with email, password, and outcome, design `record AuthenticationAudit` holding only **event kind** and **outcome**. Write `main` to print both values. Explain why omitting the password component is easier to verify than always redacting after passing the object around.

### Exercise 3 — Spot Nested Leaks

Create an outer record whose component holds an inner record containing a secret. Using a dummy marker, check `outer.toString().contains(marker)`; update the representation appropriately and re-check. Then state the limitation of overriding `toString()` with respect to the inner record's accessor.

### Exercise 4 — Distinguish Strings from JSON

If your project includes a JSON library, serialize a record that has a redacted `toString()`. Inspect the actual JSON output to see whether sensitive fields appear; if so, create a dedicated API response DTO. Never assume data is redacted just because `println(record)` looks safe.

### Exercise 5 — Test Schema Changes

Add `String rawPayload` to a record that was previously safe to log; re-check all `println`, concatenation, exception, logger, and serializer paths. Accept the change only after reviewing the new data type, confirming no secrets appear in outputs, and updating corresponding tests.

**Completion criteria:** you can explain (a) how default `toString()` uses components; (b) how to design safe strings or dedicated log DTOs; (c) nested leak risks; (d) redaction limits regarding JSON/accessors/memory; and (e) how dummy-marker tests prevent regressions.

## 14. Technical and Security Documentation That Still Applies

- [Java Language Specification, §8.10.3 — Record Members](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10.3): rules generating `toString()` from record name and component values; explicit method declarations allowed.
- [Oracle API — `java.lang.Record`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Record.html): contracts for `equals`, `hashCode`, and `toString`; default format is not a protocol to parse.
- [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395): records standardized in Java 16.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data to exclude from logs, logging limits, redaction, log injection, and empirical verification.
- [OWASP Security Logging and Monitoring](https://devguide.owasp.org/en/04-design/02-web-app-checklist/09-logging-monitoring/): guidance against logging passwords, session identifiers, and unnecessary sensitive data.

**Takeaway:** A record's default `toString()` is handy for debugging yet can expose **every component** in strings. To reduce risk, **keep secrets out of log-bound objects**, display only approved metadata, audit nested objects, and test each output channel. Overriding `toString()` protects only string formatting; accessors, serializers, and memory must still be protected separately.