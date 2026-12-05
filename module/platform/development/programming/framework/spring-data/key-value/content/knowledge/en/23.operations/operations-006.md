# Keeping Sensitive Data and Untrusted Expressions Out of Logs and Queries

Applications using Spring Data KeyValue often log storage activity to diagnose errors, monitor performance, and verify business behavior. Applications also accept parameters from APIs or messages to build query conditions. Both must be designed carefully: logs can leak sensitive data, while concatenating user-supplied expressions or property names directly into queries can alter query semantics or trigger unintended load.

With Spring Data KeyValue, services typically operate through `KeyValueTemplate` or repositories; queries are expressed with `KeyValueQuery` and `Criteria`, then executed by the query engine and adapter on a keyspace. Building queries through a structured API separates input values from condition structure. Still, the application must control property paths, operators, sorting, keyspaces, and backend-specific commands if a custom adapter calls a backend using its own command or query language.

## 1. Risks of Unsafe Logging and Query Construction

Logs and queries serve different purposes, yet both can receive data from entities or requests:

| Processing area | Risk | Example |
|---|---|---|
| Application logs | Secret disclosure | Logging an entire entity containing an access token or email |
| Application logs | Log forging | Input containing CR/LF injects fake log lines |
| Application logs | Bloat and cost | Logging large payloads or repeatedly logging inside loops |
| Queries | Altered condition semantics | Concatenating input strings into a hand-built query expression |
| Queries | Unintended property access | Using a client-supplied field path directly |
| Queries | Heavy load | Allowing arbitrary filters/sorts or unbounded limits |
| Custom adapter | Command injection | Concatenating values into a backend-specific command |

The fact that the Map adapter stores data inside the JVM does not eliminate these risks. Data can still appear in logs, and queries can still be constructed from untrusted input. If the Map adapter is later replaced with another backend, application-layer safety rules still need to hold.

Entity used in the query examples:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;
    private String customerName;
    private String status;
    private String state;
    private String accessToken;

    protected Session() {
    }

    public Session(String id, String customerName, String state) {
        this(id, customerName, state, null);
    }

    public Session(String id, String customerName, String state, String accessToken) {
        this.id = id;
        this.customerName = customerName;
        this.status = state;
        this.state = state;
        this.accessToken = accessToken;
    }

    public String getId() { return id; }
    public String getCustomerName() { return customerName; }
    public String getStatus() { return status; }
    public String getState() { return state; }
    public String getAccessToken() { return accessToken; }
}
```

## 2. Identifying Data That Should Not Be Logged

Never log full entities, request DTOs, Map entries, or query objects directly if they can contain sensitive data. Data to avoid logging verbatim includes:

- Passwords, password hashes, API keys, access tokens, refresh tokens, and session secrets.
- Cookies, authorization headers, private keys, credentials, or connection strings containing authentication details.
- Personal or sensitive business data such as addresses, phone numbers, emails, payment information, or private content.
- Full payloads, file contents, user-entered data, and fields unnecessary for diagnostics.
- Queries containing sensitive values or internal backend expressions.

Even IDs can reveal information if an ID contains an email, phone number, or customer code linkable to an individual. Classify data before deciding which fields are permitted in logs.

Information usually sufficient for operational logs includes the operation, entity type, fixed keyspace, success/failure outcome, execution duration, bounded result count, and a correlation ID generated for the request. Log business IDs only when data policy allows it and it is genuinely necessary.

## 3. Avoid Logging Entire Entities or Queries

Unsafe example:

```java
log.info("Saving session: {}", session);
log.debug("Executing query: {}", query);
log.error("Request failed: {}", requestDto, exception);
```

These calls invoke `toString()` or pass objects into the logging framework. If an entity's `toString()` includes tokens, personal data, or payloads, those values can be written to logs. Query objects can also contain filter values that should stay confidential.

Log selected metadata instead:

```java
log.info(
    "key_value_operation operation={} entityType={} keyspace={} outcome={} durationMs={}",
    "update",
    "Session",
    "sessions",
    "success",
    durationMs
);
```

This example logs the operation name, entity type, keyspace, outcome, and duration. It does not log the full entity, session ID, or query values. Fields like entity type and keyspace should come from trusted configuration or metadata, not arbitrarily from requests.

### Placeholders Do Not Automatically Redact

SLF4J placeholders (`{}`) avoid string concatenation when a log level is disabled, but they do not mask sensitive data. `log.info("token={}", token)` still writes the raw token if INFO level is enabled. Redaction must be performed per data policy before passing values to the logger; better yet, never pass secrets to the logger in the first place.

## 4. Logging Errors Without Leaking Data

When catching exceptions, do not automatically log the associated request or entity:

```java
try {
    template.update(session);
} catch (RuntimeException exception) {
    log.error("Update failed for session {}: {}", session.getId(), exception.getMessage());
    throw exception;
}
```

The example above can expose IDs or values inside exception messages, depending on the adapter and error type. A safer approach is logging the error code, exception type, and correlation ID; only log stack traces according to a logging policy that has evaluated exception contents:

```java
try {
    template.update(session);
} catch (RuntimeException exception) {
    log.error(
        "key_value_operation_failed operation={} entityType={} errorType={} correlationId={}",
        "update",
        "Session",
        exception.getClass().getSimpleName(),
        correlationId
    );
    throw exception;
}
```

If stack traces are needed for investigation, ensure adapter exceptions do not embed secrets or sensitive data in messages, and that log sinks have appropriate permissions, retention, and access policies. Do not swallow exceptions just to avoid logging; propagate errors according to the service contract and log safe tracing information.

## 5. Preventing Log Forging from Untrusted Data

If logging a client-supplied string, newline characters can forge log structure:

```text
input = "normal-value\nINFO authentication succeeded user=admin"
```

If the logger writes the input verbatim, one data line can appear as two separate log lines. Prefer not logging raw input. If a non-sensitive field must be logged, normalize control characters and cap its length:

```java
private String safeLogField(String value) {
    if (value == null) {
        return "null";
    }

    String normalized = value.replaceAll("[\\r\\n\\p{Cntrl}]", "_");
    return normalized.length() <= 80
        ? normalized
        : normalized.substring(0, 80);
}
```

This helper only mitigates log forging for a text field; it is not a secret-masking mechanism. Never use it to turn a password or token into "safe-to-log" data. Secrets must still be excluded from logs.

## 6. Building Queries with `Criteria`, Not String Concatenation

With Spring Data KeyValue, build conditions using the structured API:

```java
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

String requestedStatus = request.status();

KeyValueQuery<Criteria> query = new KeyValueQuery<>(
    Criteria.where("status").is(requestedStatus)
);

Iterable<Session> sessions = template.find(query, Session.class);
```

`status` is a fixed property defined by the application; `requestedStatus` is the value passed into the condition. The query model keeps condition structure separate from comparison values. A string containing special characters passed as a value remains data to compare against, not syntax appended to a query string.

Do not build a query language by concatenating input directly:

```java
// Unsafe pseudocode for a custom-built query parser.
String expression = "status = '" + request.status() + "'";
executeExpression(expression);
```

This illustrates the risk of a custom query parser or command builder, not the `KeyValueTemplate` API. If a custom adapter uses a backend command language, use the backend client's parameter/binding API or official encoding mechanism; never concatenate raw values into commands.

## 7. Property Paths and Operators Must Be Allowlisted

Comparison values can come from requests after validation. However, property names and operators determine query structure, so never accept them directly from clients:

```java
// Unsafe: client controls the entire query structure.
Criteria.where(request.field()).is(request.value());
```

Clients could submit internal properties, unintended nested paths, or fields with high query cost. Instead, map public choices to fixed properties:

```java
private String resolveSearchProperty(String requestedField) {
    return switch (requestedField) {
        case "status" -> "status";
        case "customerName" -> "customerName";
        default -> throw new IllegalArgumentException("Unsupported search field");
    };
}

public Iterable<Session> search(String field, String value) {
    String property = resolveSearchProperty(field);

    KeyValueQuery<Criteria> query = new KeyValueQuery<>(
        Criteria.where(property).is(value)
    );

    return template.find(query, Session.class);
}
```

An allowlist defines the exact properties permitted for querying. If each property has a different data type or allowed operators, map them to separate handling branches rather than using one generic path for everything.

Likewise, sort fields and directions must be controlled:

```java
private String resolveSortProperty(String requestedSort) {
    return switch (requestedSort) {
        case "createdAt" -> "createdAt";
        case "status" -> "status";
        default -> "createdAt";
    };
}
```

Then construct `Sort` from the mapped property and a validated sort direction. Never pass client-supplied class names, keyspace names, property paths, or operators directly into reflection or the query engine.

## 8. Validating Values and Bounding Query Cost

Separating values from query structure does not eliminate the need for validation. Input values can still make a query overly broad or cause heavy load:

- Cap search string lengths and collection sizes in `In`.
- Validate data types, numeric ranges, and date/time formats.
- Cap `offset`, `rows`, or `pageSize`; do not let clients request the entire keyspace outside permitted use cases.
- Allow only operators and properties appropriate for the API's function.
- Set timeouts or resource limits at the backend layer if the adapter supports them.
- Be cautious with regexes or expressions that can cause excessive processing time.

Example of validating page size limits:

```java
private static final int MAX_PAGE_SIZE = 100;

private int validatePageSize(int requestedSize) {
    if (requestedSize < 1 || requestedSize > MAX_PAGE_SIZE) {
        throw new IllegalArgumentException("Invalid pageSize");
    }
    return requestedSize;
}
```

With the Map adapter, querying by property may have to scan many values. A syntactically valid query can still generate heavy load if the keyspace grows quickly. Validating ranges and bounding results is part of operational protection.

## 9. Controlling Keyspaces and IDs

`@KeySpace` is entity metadata, for example:

```java
@KeySpace("sessions")
public class Session {
    @Id
    private String id;
}
```

Keyspaces should be determined in the application's model/configuration. Do not let clients pass arbitrary keyspace names and use them directly in `KeyValueOperations` or a custom adapter:

```java
// Unsafe if request.keyspace() is not controlled.
operations.findById(request.id(), request.keyspace());
```

Map business selections to a fixed set of keyspaces, or have services call repositories bound to known entity types. IDs must also be checked for length, format, and access permissions; knowing an ID does not mean the caller is allowed to read or modify that entity.

## 10. Do Not Execute User-Supplied Expressions or Class Names

A custom adapter or query service might need to support flexible filters. Never accept an expression snippet, Java class name, property path, or script snippet and execute it directly.

Instead:

1. Define a request DTO with explicitly supported fields.
2. Validate each field and data type.
3. Map fields/operators through an enum or internal allowlist.
4. Build `Criteria` from controlled code branches.
5. Pass values as data, without concatenating them into backend syntax.
6. Bound the number of conditions, collection sizes, and property path depth.

If the backend has its own query language, use parameter binding or the backend's builder API. `KeyValueQuery` does not guarantee that every adapter has the same binding mechanism or identical command-level injection protection.

## 11. Audit Logs and Diagnostic Logs Have Different Goals

Diagnostic logs help operations troubleshoot errors and measure performance. Audit logs record security- or business-significant actions, such as who changed an object's state and when.

Do not use debug logs containing full entities as a substitute for audit logs. Audit events must follow a controlled schema with read access control, retention policies, and tamper-detection capabilities if business requirements demand them. If audits must survive process termination, do not store them solely in the Map adapter or an in-memory log buffer.

Example minimal audit payload:

```java
import java.time.Instant;

public record SessionStateChangedAudit(
    String eventId,
    String actorReference,
    String entityType,
    String operation,
    String outcome,
    Instant occurredAt
) {
}
```

`actorReference` should be an internal identifier or pseudonymized per policy. Never put tokens, passwords, or entire sessions in audit events. When linking to a specific entity is needed, use a reference whose sensitivity has been evaluated.

## 12. Testing That Logs Do Not Contain Secrets

A test can catch accidentally logged secrets by using a dummy value and verifying log output does not contain it. Example with Spring Boot's `OutputCaptureExtension`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;

@ExtendWith(OutputCaptureExtension.class)
class SessionLoggingTest {

    private static final Logger log = LoggerFactory.getLogger(SessionLoggingTest.class);

    @Test
    void doesNotWriteSessionSecretToLogs(CapturedOutput output) {
        String secret = "test-secret-do-not-log";

        Session session = new Session("s-log-1", "customer-1", "ACTIVE", secret);
        log.info("session_operation operation={} entityType={} outcome={}",
            "update", Session.class.getSimpleName(), "success");

        assertThat(session.getAccessToken()).isEqualTo(secret);
        assertThat(output.getAll())
            .doesNotContain(secret)
            .doesNotContain("Authorization:");
    }
}
```

The example calls the logger directly to illustrate that the secret exists on the entity while being excluded from logs. In application tests, replace the direct logger call with the service call under test while keeping the assertion that output does not contain the secret. Beyond secrets, verify personal data, raw queries, and strings containing CR/LF do not create forged log entries.

## 13. Testing That Values Are Not Interpreted as Query Structure

For queries built with `Criteria`, verify that attack-like expression strings are treated as ordinary values:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

@SpringBootTest
class SessionQuerySafetyTest {

    @Autowired
    KeyValueTemplate template;

@Test
void treatsExpressionLikeInputAsAValue() {
    String literal = "ACTIVE' OR status = 'ADMIN";

    template.insert(new Session("s-1", "customer-1", literal));
    template.insert(new Session("s-2", "customer-2", "ACTIVE"));

    KeyValueQuery<Criteria> query = new KeyValueQuery<>(
        Criteria.where("state").is(literal)
    );

    List<Session> result = new ArrayList<>();
    template.find(query, Session.class).forEach(result::add);

    assertThat(result).extracting(Session::getId).containsExactly("s-1");
}
}
```

This test illustrates that a value containing syntax-like characters passed to `Criteria.is(...)` is treated as comparison data. Run tests against the actual query engine/adapter. If a custom adapter translates Criteria into custom commands, add integration tests verifying the adapter encodes/binds values properly.

Additional tests should cover:

1. Fields outside the allowlist are rejected before a query is constructed.
2. Unsupported operators cannot be arbitrarily enabled by clients.
3. Page size, offset, and value collection sizes stay within bounds.
4. Keyspaces cannot be chosen arbitrarily from requests.
5. Logs contain no passwords, tokens, payloads, or raw queries.
6. Strings containing CR/LF cannot forge another log entry.
7. Adapter exception messages do not leak secrets into logs.

## 14. Common Mistakes

**Logging entire entities for debugging.** `toString()` may contain secrets or personal data. Log selected metadata instead.

**Assuming `{}` placeholders mask data.** Placeholders only format log messages; they do not redact.

**Logging queries to see why results are empty.** Queries can contain sensitive values. Log operation name, query type, and result count rather than the raw query.

**Letting clients choose property paths.** Field names are query structure; use allowlists and internal mappings.

**Concatenating input strings into backend commands.** Use Criteria or the backend's parameter/binding API.

**Validating syntax without bounding cost.** A syntactically valid query can still scan an entire keyspace or process too many items.

**Assuming the Map adapter needs no query safety.** Data can still be queried out of scope or cause heavy load; future adapters also bring their own command languages.

**Swallowing exceptions to avoid logging sensitive data.** Log safe metadata, preserve error handling, and control exception messages/stack traces.

## 15. Safe Operations Checklist

- Never log entire entities, DTOs, Map entries, tokens, or query values.
- Log only classified and permitted fields.
- Use correlation IDs and operation metadata for tracing.
- Sanitize CR/LF, control characters, and length if non-sensitive input must be logged.
- Never treat SLF4J placeholders as a redaction mechanism.
- Build Criteria via the structured API; pass values as data.
- Allowlist properties, sort fields, and operators.
- Never execute client-supplied expressions, class names, or backend commands.
- Validate data types, lengths, offsets, page sizes, and value set sizes.
- Determine keyspaces from entity metadata or trusted configuration.
- Check entity access permissions; an ID is not proof of authorization.
- Separate audit logs from diagnostic logs and apply retention/access control.
- Test that logs contain no secrets and queries treat special input as values.
- Test custom adapters against the real backend if they have custom queries/commands.

Keeping sensitive data and untrusted expressions out of logs and queries is an end-to-end principle from services down to adapters. Log minimal metadata, construct queries from Criteria and property allowlists, validate query limits, and test both log leakage and how adapters handle input values.
