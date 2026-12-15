# Auto-Generated `toString` and the Risk of Exposing Sensitive Data

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Record Semantics  
**Applies to:** Java 16 and later, including modern Java.

Records became a permanent feature in Java 16. When `toString()` is not explicitly declared, a record is given a compiler-generated method representing the object based on the record name, component names, and string representations of component values. This mechanism is very convenient for debugging, yet it also creates a security risk: **every component can appear in strings written to logs or error messages**, including passwords, tokens, account numbers, or personal data.

`toString()` is solely a human-readable representation. The default string should not be treated as sanitized data, a stable interchange format, or a boundary protecting secrets.

## 1. How Does a Record's Default `toString()` Work?

Example:

```java
record UserProfile(String username, int age) {}

UserProfile user = new UserProfile("minh", 28);
System.out.println(user);
```

A commonly observed representation looks like:

```text
UserProfile[username=minh, age=28]
```

This illustrates a familiar format. The specification guarantees that the string representation contains the record class name, the component names, and string representations of the components, but **does not prescribe the exact text format**. Do not rely on brackets, commas, spaces, or specific presentation order to parse the string.

If a record has multiple components, the default method includes information from all components in the representation:

```java
record PaymentRequest(
    String requestId,
    String customerId,
    long amountInCents,
    String currency
) {}

PaymentRequest request =
    new PaymentRequest("req-42", "customer-7", 12500, "VND");

System.out.println(request);
```

The string usually looks similar to:

```text
PaymentRequest[requestId=req-42, customerId=customer-7, amountInCents=12500, currency=VND]
```

Even if the program only intends to print a brief diagnostic message, the default `toString()` can still include all components in the string.

## 2. Why Can Printing All Components Cause Data Leaks?

Consider a record representing a login request:

```java
record LoginRequest(
    String username,
    String password,
    String accessToken
) {}

LoginRequest request =
    new LoginRequest("minh", "example-password", "example-access-token");

System.out.println(request);
```

With the default `toString()`, the representation may contain `username`, `password`, and `accessToken`. In a real-world scenario, the last two components may be active credentials. If this string is written to logs, anyone with log read access can obtain data they are not authorized to use.

Categories of data requiring special attention include:

| Data category | Example components | Risk when appearing in logs |
| --- | --- | --- |
| Credentials | `password`, `accessToken`, `refreshToken`, API key | May allow logging in or calling APIs on behalf of the user/system. |
| Personal data | Email, phone number, address, date of birth | Exposes private information and expands the scope of data that must be protected. |
| Financial data | Account number, card number, verification code | May be abused if logs are accessed or stored improperly. |
| Internal data | Config secrets, encryption keys, connection strings | May reveal implementation details and infrastructure access. |
| Sensitive business data | Customer profiles, transaction details, HR data | May exceed the diagnostic purpose of logs. |

The risk does not arise only when a developer explicitly calls `System.out.println`. A string produced by `toString()` can enter:

- Application logs when passing the entire object to a logger.
- Exception messages when concatenating the object into an error message.
- Collection logs when printing lists or maps containing the record.
- Monitoring tools, log collectors, error reports, or traces if the application puts the object into displayed fields.
- Debuggers or developer tools when they choose to display the object via `toString()`.

Example with a logger:

```java
logger.debug("Received login request: {}", request);
```

A parameterized message with placeholders can still invoke `request.toString()` when the logger formats the message. Parameterized logging avoids premature string concatenation when a log level is disabled, but **does not automatically redact sensitive data**.

Similarly:

```java
throw new IllegalArgumentException("Invalid request: " + request);
```

Exception messages may be written to logs or sent to error-tracking systems. Therefore, the object's representation should be controlled by design.

## 3. Overriding `toString()` to Produce a Safe Representation

Records allow explicitly declaring `toString()`. When this method is declared, the compiler does not generate a default version to replace it. Proactively select information useful for diagnostics and omit or mask secret values.

```java
record LoginRequest(
    String requestId,
    String username,
    String password,
    String accessToken
) {
    @Override
    public String toString() {
        return "LoginRequest[requestId=" + requestId
            + ", username=<redacted>"
            + ", password=<redacted>"
            + ", accessToken=<redacted>]";
    }
}

LoginRequest request = new LoginRequest(
    "req-42",
    "minh",
    "example-password",
    "example-access-token"
);

System.out.println(request);
```

The representation now contains only the request ID and `<redacted>` markers. In a real system, evaluate `requestId` as well: keep it only if it is a safe correlation ID, not a token or information that can be used to access data.

Sensitive components can also be omitted entirely from the string:

```java
record PaymentCommand(
    String operationId,
    String cardNumber,
    String verificationCode,
    long amountInCents
) {
    @Override
    public String toString() {
        return "PaymentCommand[operationId=" + operationId
            + ", amountInCents=" + amountInCents
            + ", paymentDetails=<omitted>]";
    }
}
```

This override only changes the `toString()` representation. It does not remove components from the object, does not block access through accessors, and does not encrypt data in memory. If a public record has a `password` component, the `password()` accessor remains a public method. **Do not treat a redacted `toString()` as sufficient to protect secrets stored in a record.**

## 4. Avoid Including the Current Object Again in an Overridden `toString()`

A common mistake is overriding `toString()` while still concatenating the current object into the string. There is no separate default `toString()` to call back into once you have replaced it.

Unsafe example:

```java
record Credentials(String username, String password) {
    @Override
    public String toString() {
        // Do not do this: recurses into the representation that may expose password.
        return "Credentials[details=" + this + "]";
    }
}
```

The snippet above causes infinite recursion because `this` in string concatenation calls the record's own `toString()`. Another variant is manually assembling all components and masking only a few, which easily misses fields added to the record later or nested components that themselves render sensitive data.

Build safe strings from an *allowlist* of fields to display:

```java
record Credentials(String username, String password) {
    @Override
    public String toString() {
        return "Credentials[username=<redacted>, password=<redacted>]";
    }
}
```

When partial display of a username is needed, use a masking function with clear rules and test it against short strings, `null`, Unicode, and various formats. Do not write ad-hoc substring slicing and assume it fits every identifier format.

## 5. Nested Components and Collections Can Also Leak Data

A record not having a component literally named `password` does not mean its generated string is safe. A component can be another object, a collection, or a nested record. The representation of the inner object can still expose sensitive information.

```java
record Credentials(String username, String password) {}
record LoginEnvelope(String requestId, Credentials credentials) {}

LoginEnvelope envelope = new LoginEnvelope(
    "req-42",
    new Credentials("minh", "example-password")
);

System.out.println(envelope);
```

`LoginEnvelope`'s representation can call `toString()` on `Credentials`. If `Credentials` uses the default version, the password can appear in the outer record's string.

Collections behave similarly:

```java
record BatchRequest(java.util.List<Credentials> entries) {}

BatchRequest batch = new BatchRequest(java.util.List.of(
    new Credentials("minh", "example-password")
));

System.out.println(batch);
```

`List.toString()` renders the elements of the list; if an element is a record, the element's representation can continue rendering its components. Therefore, examine the entire `toString()` path, not only component names on the outermost record.

Risk can be mitigated at multiple layers:

- Records holding sensitive data should have a safe `toString()`.
- Enclosing records should not print sensitive components or secret-holding objects.
- Logs should pick only needed fields instead of passing whole objects/collections.
- Classes participating in nested representations must also follow appropriate display policies.

## 6. Designing Allowlist-Based Logging

Instead of logging the entire request:

```java
logger.info("Login request: {}", request);
```

Log only the attributes needed for operations:

```java
logger.info(
    "Login attempt requestId={}, outcome={}",
    request.requestId(),
    "REJECTED"
);
```

Even selected fields must be evaluated for sensitivity. A username or request ID can link to an individual or session; in some systems, pseudonymous IDs, random correlation IDs, or masked values are required.

With structured logging, emit separate log fields according to an allowlist instead of placing an entire record into an object field. Control log storage locations, access permissions, retention periods, and forwarding to external systems according to application policy.

## 7. Separate Secret Data from Display Data

If a record is passed across multiple layers, consider whether it actually needs to carry secrets. Information intended for logging/observability can be separated into a distinct type containing only approved data:

```java
record LoginRequest(
    String requestId,
    String username,
    String password,
    String accessToken
) {}

record LoginRequestLogView(String requestId, String outcome) {}

class LoginLogging {
    static LoginRequestLogView toLogView(
        LoginRequest request,
        String outcome
    ) {
        return new LoginRequestLogView(request.requestId(), outcome);
    }
}
```

`LoginRequestLogView` carries only the fields selected for logging. Because this record also gets a default `toString()`, continue ensuring all of its components are safe to display.

For credentials, it is generally better to limit storage locations, access scope, and lifetime; do not copy secrets into DTOs, events, or logs merely for diagnostic convenience. If a record must hold secret data briefly, consider a dedicated type with a safe display policy and controlled access.

## 8. `toString()` Is Not a Serialization Format

Do not use strings produced by `toString()` to:

- Persist data long-term and parse it back like a file format.
- Send over HTTP, message brokers, or inter-service protocols.
- Generate digital signatures, business hashes, or stable cache keys.
- Parse by splitting strings on commas, brackets, or equals signs.
- Compare data versions across runs or JDK versions.

The default `toString()` format is not fixed by the specification; it serves human-readable display. When exchanging data, use a format with an explicit schema and contract such as JSON/Protocol Buffers or a system-defined format. When logging, build structured messages with an allowlist of fields.

## 9. Misconceptions to Avoid

| Statement | True or False? | Explanation |
| --- | --- | --- |
| A record's default `toString()` prints only the class name. | **False** | The representation includes the class name, component names, and string representations of components. |
| The default format is always identical across JDK versions. | **False** | The specification does not fix the exact textual format. |
| Because records have `toString()`, logging the whole object is safe. | **False** | Sensitive components can appear in the string. |
| Loggers using `{}` placeholders automatically mask passwords. | **False** | Placeholders are not a redaction mechanism. |
| Overriding `toString()` makes secret components inaccessible. | **False** | Record accessors still expose component values. |
| Nested records or collections can pull sensitive data into an outer string. | **True** | Component/element `toString()` methods may be called transitively. |
| Default `toString()` can be used as JSON or a stable protocol. | **False** | It is not a schema-backed serialization format. |

## 10. Checklist Before Logging a Record

1. Does the record have any component that is a password, token, API key, cryptographic key, financial data, or personal information?
2. Which components could the default `toString()` include in logs?
3. Do nested components or collections have `toString()` methods that expose sensitive data?
4. Can logging the entire object be replaced by an allowlist of safe fields?
5. If `toString()` is overridden, are newly added components excluded by default from the safe representation?
6. Is `toString()` being mistaken for serialization or a stable log format?
7. Are accessors and other storage sites of the record appropriately protected?

**Key Takeaway:** Default `toString()` makes records readable when debugging, yet can expose component values in logs and error messages. Override it with an allowlist/redacted representation when needed, control logging at call sites, and remember that redaction in `toString()` does not protect data from accessors or other access paths.

## Official Documentation

- [Java SE 26 API — `java.lang.Record`, `toString()` contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html).
- [Java Language Specification, §8.10 — Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records, permanent feature in Java 16](https://openjdk.org/jeps/395).
