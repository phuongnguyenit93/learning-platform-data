# Customizing `toString` to Redact Data and Avoid Treating Output as a Storage Format

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Record Semantics  
**Applies to:** Java 16 and later, including modern Java.

Records auto-generate a `toString()` method to produce a textual representation from the record name, component names, and their values. This is convenient for debugging, yet can accidentally put passwords, access tokens, payment details, or private data into logs.

Records allow overriding `toString()` to control displayed information, such as masking sensitive components. However, the returned string should only be regarded as a **human-readable representation**. Never use it as a storage format, interchange protocol, JSON, cache key, or string to parse back into an object. When structured data with a stable contract is needed, use a dedicated serializer or DTO/schema.

## 1. A Record's Default `toString` Displays Components

Consider the record:

```java
record LoginRequest(String username, String password) {}

LoginRequest request =
    new LoginRequest("linh", "correct-horse-battery-staple");

System.out.println(request);
```

A record's default representation is built from the record name along with component names and textual representations. Hence output can include the password. If the object is logged during error handling, debugging, or request tracing, sensitive data may appear in places accessible to many people or external systems.

This is not a compiler bug: the record is displaying its components as designed. It is the application's responsibility to decide which components are allowed to appear in representations meant for logging or debugging.

Components requiring careful review include:

- Passwords, access tokens, refresh tokens, API keys, secrets.
- Session cookies, authorization headers, one-time verification codes.
- Card numbers, bank account details, or payment data.
- Personal information, addresses, emails, or identifying data that logs need not retain.
- Request/response bodies that may contain secrets or user-supplied data.

Do not assume nested components automatically mask their own data. When a record's representation calls `toString()` on another component, that component can print its full state unless it has its own redaction rules.

## 2. Overriding `toString` to Mask Sensitive Components

You can override `toString()` in the record body and include only fields permitted for display:

```java
record LoginRequest(String username, String password) {
    @Override
    public String toString() {
        return "LoginRequest[username=" + username
            + ", password=<redacted>]";
    }
}

LoginRequest request =
    new LoginRequest("linh", "secret-value");

System.out.println(request);
// LoginRequest[username=linh, password=<redacted>]
```

This method changes only the textual representation. The `password` component still stores the original value; the `password()` accessor still returns that value; default `equals` and `hashCode` still operate on the original component.

Consequently:

```java
LoginRequest first = new LoginRequest("linh", "secret-A");
LoginRequest second = new LoginRequest("linh", "secret-B");

System.out.println(first); // Both may display password=<redacted>
System.out.println(first.equals(second)); // false
```

Two records have identical masked password displays yet still differ by value because their actual passwords differ. This is desirable: masking data during display must not alter object semantics.

## 3. Mask Secrets Completely or Show Only an Approved Portion

For tokens, passwords, and secrets, the safe choice is usually displaying no part at all:

```java
record ApiCredential(
    String clientId,
    String accessToken,
    String refreshToken
) {
    @Override
    public String toString() {
        return "ApiCredential[clientId=" + clientId
            + ", accessToken=<redacted>"
            + ", refreshToken=<redacted>]";
    }
}
```

For an identifier needed to support reconciliation, display only a trailing portion when security policy permits:

```java
record PaymentReference(String merchant, String accountNumber) {
    @Override
    public String toString() {
        String suffix = accountNumber == null
            || accountNumber.length() < 4
                ? "****"
                : "****" + accountNumber.substring(accountNumber.length() - 4);

        return "PaymentReference[merchant=" + merchant
            + ", accountNumber=" + suffix + "]";
    }
}
```

Do not assume the last four characters are always safe. Policy may require full masking, or permit showing trailing characters only in certain contexts. Also check re-identification risks when combining multiple fields.

## 4. `toString` Does Not Change Accessors, `equals`, or `hashCode`

Overriding `toString()` only controls textual representation. It is not a way to alter stored data, nor does it change the record's equality contract.

```java
record ApiCredential(String clientId, String accessToken) {
    @Override
    public String toString() {
        return "ApiCredential[clientId=" + clientId
            + ", accessToken=<redacted>]";
    }
}

ApiCredential credential =
    new ApiCredential("client-7", "token-secret");

System.out.println(credential.accessToken()); // token-secret
System.out.println(credential);               // accessToken masked
```

Points to distinguish:

| Element | Role | Does overriding `toString` change it? |
| --- | --- | --- |
| Record component | Value stored in instance | No |
| Accessor | Reads component value | No |
| `equals()` | Compares values per equality contract | No |
| `hashCode()` | Computes hash code consistent with equality | No |
| `toString()` | Textual representation for reading/debugging | Yes |

Do not override an accessor to mask passwords or tokens. Accessors exist to read components per the record contract; returning masked values can break the copy invariant and prevent business code from reading needed values. Redaction belongs in display or logging representations.

## 5. Do Not Use `toString` Output as a Storage Format

A common design mistake is saving `toString()` output directly and trying to parse it back later:

```java
record UserProfile(String name, int age) {}

UserProfile user = new UserProfile("Linh", 25);
String stored = user.toString();

// Do not parse stored by splitting on commas,
// brackets, or equals signs to reconstruct UserProfile.
```

This representation is designed for reading/debugging, not as a schema-backed serialization format. There is no promise that textual syntax will remain unchanged across edits to the record, components, or implementation. Even if current output looks parseable, it is not a data contract.

Problems when using `toString()` as a format:

- Renaming the record or a component changes output.
- Adding, removing, or reordering components alters the representation.
- Component values can contain commas, equals signs, brackets, newlines, or control characters.
- Nested components have their own representations and can change independently.
- Redacted strings no longer contain enough data to restore the object.
- The format lacks versioning, escaping, type metadata, or backward-compatibility rules.

Never use `toString()` as a database key, cache key, digital signature, API payload, or durable identifier. If a key is needed, construct it explicitly from normalized business fields. If data must be stored or transmitted, use a structured format with an explicit schema.

## 6. Use JSON or Serialization with Its Own Contract

If a record must be written as JSON, use an appropriate JSON library or serializer and explicitly configure:

- Field names and data types.
- Which fields are allowed to appear.
- Rules for masking or excluding secrets.
- How dates/times, decimals, and `null` values are represented.
- Schema versioning and backward-compatibility handling.

Example illustrating a dedicated DTO for logging:

```java
record LoginRequest(String username, String password) {}
record LoginLogView(String username, String passwordStatus) {}

LoginLogView toLogView(LoginRequest request) {
    return new LoginLogView(request.username(), "REDACTED");
}
```

A serializer can convert `LoginLogView` to JSON according to an application-managed schema. The log DTO carries only approved data, making redaction rules explicit at the logging boundary.

If persistence for later deserialization is needed, serialize a data DTO appropriate for storage requirements rather than debug strings. Storing sensitive data also requires proper safeguards such as access control, encryption, and retention policies; masking `toString()` does not replace those measures.

## 7. Be Careful When Logging Records

Logging with placeholders separates message template and values, yet passing an entire record still typically makes the logger call `toString()`:

```java
logger.debug("Received request: {}", request);
```

If the record has not overridden `toString()`, the log line may contain every component. After overriding, the string may be masked, yet consider this only an extra layer of defense.

A better practice is logging only approved fields useful for diagnostics:

```java
logger.info(
    "Login requested for username={}",
    request.username()
);
```

If `username` is also restricted data, use an internal identifier or value processed according to log policy. Do not log tokens, passwords, cookies, or authorization headers simply because they exist on the record.

Additionally, keep in mind that user-controlled data may contain newlines or control characters. Use a logging framework supporting structured logging and proper encoding; avoid assembling log strings without content controls.

## 8. `toString` of Nested Components Is Not Guaranteed to Be Masked

A record can contain another record or a custom class:

```java
record DatabaseConfig(String host, String username, String password) {}
record ApplicationConfig(String name, DatabaseConfig database) {}
```

If `ApplicationConfig` uses default `toString()`, rendering the `database` component can call `DatabaseConfig.toString()`. If the nested record has not masked `password`, that secret can still appear in outer output.

Therefore, inspect the entire object graph passed to logs, not just the outermost record. You can build a flat log view containing only an allowlist of fields:

```java
record DatabaseLogView(String host, String username) {}
record ApplicationLogView(String name, DatabaseLogView database) {}

ApplicationLogView toLogView(
    String appName,
    DatabaseConfig database
) {
    return new ApplicationLogView(
        appName,
        new DatabaseLogView(database.host(), database.username())
    );
}
```

The log view omits the password, so the logger does not have to rely on every nested class implementing redaction properly.

## 9. Misconceptions to Avoid

| Statement | True or False? | Explanation |
| --- | --- | --- |
| A record's default `toString` can display sensitive components. | **True** | The representation is built from component names and values. |
| Overriding `toString` deletes or alters stored secrets. | **False** | It only changes the string representation. |
| Overriding `toString` changes `equals` and `hashCode`. | **False** | The three methods have independent roles. |
| Accessors should return masked values to protect secrets. | **False** | Accessors must preserve component reading and the copy invariant. |
| `toString` strings are suitable as a database or API format. | **False** | It is not a stable serialization schema. |
| Logger placeholders always mask data inside objects. | **False** | Loggers can still call `toString` on passed objects. |
| Masking the outermost record guarantees all nested components are safe. | **False** | Nested components' `toString` can still leak data. |
| A dedicated log DTO helps restrict logged fields. | **True** | Only explicitly permitted data is placed into the view. |

## 10. Checklist Before Using `toString` in an Application

1. Does the record have sensitive components like passwords, tokens, cookies, or payment details?
2. Which components could default `toString` expose?
3. Do nested components print sensitive data on their own?
4. Should `toString` be overridden to mask fully or partially per policy?
5. Do accessors still return real components, and is the copy invariant preserved?
6. Are logs passing whole records instead of only allowlisted fields?
7. Could user-supplied data contain control characters or newlines?
8. Is `toString` output being used as storage, cache keys, signatures, or payloads?
9. If JSON or persistence is needed, is a dedicated serializer/schema used?
10. Does the log view omit secrets and retain only data needed for diagnostics?

**Key Takeaway:** Override `toString()` to control display and mask sensitive components, yet never treat it as a secret-erasure mechanism or serialization format. Keep accessors, `equals`, and `hashCode` true to component semantics; use dedicated DTOs/log views and schema-backed serializers for logs, JSON, persistence, and data exchange.

## Official Documentation

- [Java SE 26 API — `java.lang.Record`, record components and string representation](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html).
- [Java SE 26 API — `java.lang.Object.toString`, purpose of textual representation](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Object.html#toString()).
- [Java Language Specification, Section 8.10 — Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records, permanent feature in Java 16](https://openjdk.org/jeps/395).
