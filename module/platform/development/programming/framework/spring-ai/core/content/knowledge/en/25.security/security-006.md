# Validating Outputs Before Rendering HTML, Running Commands, or Building Queries

## Learning Objectives

After this lesson, you will be able to:

- Explain why model-generated content must be treated as untrusted data.
- Design structural, semantic, authorization, and policy validation steps before using outputs.
- Render content safely via HTML escaping or an allowlist-based sanitizer.
- Translate execution requests into permitted actions rather than running model-generated command strings.
- Build SQL queries using bound parameters and allowlisted identifiers.
- Test for XSS, command injection, SQL injection, and tenant privilege escalation.

## 1. Why Is Model Output Untrusted Data?

Spring AI enables applications to send prompts and receive results from models via `ChatModel`, `ChatClient`, and related APIs. Whether the output is free-form text or an object mapped with `.entity(...)`, that content is still model-generated and may be inaccurate, incomplete, contain malicious payloads, or be influenced by prompt injection in inputs and retrieved documents.

Risk escalates whenever the application uses output to perform an action with external side effects:

- Rendering HTML can introduce cross-site scripting (XSS).
- Running commands can execute unintended programs or filesystem operations.
- Building unsafe SQL queries can expose, modify, or delete data.
- Creating unrestricted search filters can bypass tenant isolation or overload the system.

Structured output merely shapes data to a schema. It does not prove values are accurate, safe, or authorized. For example, a model could return a valid record whose `command` field contains a data deletion command; the converter would still map it successfully.

Core principle: a model may propose content or intent; the application must verify, authorize, and translate that proposal into a permitted action through controlled code.

## 2. Validation Pipeline Before Using Output

Never pass strings from `.content()` or objects from `.entity(...)` directly into an impactful sink. A validation pipeline typically consists of:

1. **Parse:** read the response in the expected format and handle empty or malformed cases.
2. **Validate schema:** verify types, required fields, lengths, and value ranges.
3. **Validate semantics:** verify the content aligns with the task's purpose and source data.
4. **Authorize:** determine whether the user/tenant has permission to perform the action on the target resource.
5. **Apply sink-specific protection:** contextually encode HTML, use SQL parameter binding, or map commands through an allowlist.
6. **Execute or display:** proceed only after all required checks pass.
7. **Audit:** record the action, requester, policy version, and outcome without storing unnecessary secrets or sensitive data.

```mermaid
flowchart TD
    A[ChatClient / ChatModel output] --> B[Parse and validate schema]
    B --> C{Valid structure?}
    C -- No --> X[Reject output]
    C -- Yes --> D[Validate semantics and limits]
    D --> E{Valid?}
    E -- No --> X
    E -- Yes --> F[Check user and tenant permissions]
    F --> G{Permitted?}
    G -- No --> X
    G -- Yes --> H{Target sink}
    H -- HTML --> I[Encode or sanitize via allowlist]
    H -- Command --> J[Map action via allowlist]
    H -- Query --> K[Bind parameters and allowlist identifiers]
    I --> L[Display]
    J --> M[Execute in sandbox]
    K --> N[Run permission-scoped query]
```

Each sink requires its own protection. HTML escaping does not protect SQL; prepared statements do not protect shell commands; schema checks do not replace authorization.

## 3. Use Explicit Data Types for Outputs

If a task requires the model to propose an action, represent it with fields that have bounded value domains. Avoid asking the model to return arbitrary shell commands, SQL, or HTML snippets.

Example DTO for a customer search request:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

// Place public enums and records in separate Java files.
public enum CustomerSearchField {
    NAME,
    STATUS
}

public record CustomerSearchRequest(
        CustomerSearchField field,
        @NotBlank @Size(max = 100) String value) {
}
```

The application can use `ChatClient` to map the output into the DTO:

```java
CustomerSearchRequest request = chatClient.prompt()
        .system("""
                Convert the search request into an object matching the schema.
                Choose only field NAME or STATUS.
                Do not generate SQL or table names.
                """)
        .user(naturalLanguageRequest)
        .call()
        .entity(CustomerSearchRequest.class);
```

After `.entity(...)`, the application must still run Bean Validation and enforce business rules. Note that `@NotBlank` and `@Size` do not run automatically just because a converter constructs the record. Use `jakarta.validation.Validator` or validate in the service before using it.

For sensitive actions, DTOs should express intent via enums or finite fields. Never include `rawCommand`, `sql`, `html`, or arbitrary URLs in a DTO and treat it as safe simply because parsing succeeded.

## 4. Validate Semantics and Permissions Before Execution

An object can be structurally valid yet still inappropriate. For example:

- The model proposes `STATUS=DELETED` when search only allows `ACTIVE` or `PENDING`.
- The model returns a customer ID belonging to another tenant.
- The model proposes deleting a resource when the user only has read access.
- The model generates a huge query limit or overly broad time range.

Permissions must be checked against the server's security context and authorization system. Never trust model-populated fields like `userId`, `tenantId`, `isAdmin`, or `approved=true`.

For instance, `tenantId` must come from the authenticated user:

```java
String tenantId = currentUser.requireTenantId();
CustomerSearchRequest validated = validateSearchRequest(modelOutput);

return customerRepository.search(tenantId, validated);
```

Model output describes only search criteria. The repository always applies the server-supplied tenant condition so the model cannot request dropping data-partition filters.

## 5. Rendering HTML Safely

### Prefer Plain Text Rendering

If you only need to display the model's answer, keep it as plain text. In JavaScript, use `textContent` instead of `innerHTML`:

```javascript
answerElement.textContent = modelAnswer;
```

In Thymeleaf templates, use the `th:text` text expression:

```html
<p th:text="${answer}"></p>
```

These approaches apply HTML text-context escaping. Avoid `innerHTML`, `th:utext`, `v-html`, or `dangerouslySetInnerHTML` with unsanitized content.

### When the Product Must Support Rich Text

If you need to display Markdown converted into HTML, sanitize the HTML with a maintained library and an explicit allowlist policy. Example with OWASP Java HTML Sanitizer:

```java
import org.owasp.html.HtmlPolicyBuilder;
import org.owasp.html.PolicyFactory;

public final class SafeHtml {

    private static final PolicyFactory POLICY = new HtmlPolicyBuilder()
            .allowElements("p", "br", "strong", "em", "ul", "ol", "li",
                    "blockquote", "code", "pre", "a")
            .allowAttributes("href").onElements("a")
            .allowUrlProtocols("https")
            .requireRelNofollowOnLinks()
            .toFactory();

    private SafeHtml() {
    }

    public static String sanitize(String untrustedHtml) {
        return POLICY.sanitize(untrustedHtml);
    }
}
```

The policy above is only a minimal example. Review actual product needs, library versions, and browser rendering behavior. Disallow `script`, event handlers like `onclick`, arbitrary `style`, `javascript:` URLs, or uncontrolled iframes. If using a Markdown parser, converting Markdown to HTML does not automatically make content safe; still sanitize HTML after conversion.

Never write custom regexes to strip dangerous tags. HTML syntax is complex, and custom sanitizers are notoriously easy to bypass.

### Distinguishing Encoding and Sanitization

- **Output encoding** transforms special characters into safe representations for a specific context, such as a text node or attribute.
- **HTML sanitization** retains an allowed subset of HTML while stripping unsafe constructs and attributes.

For plain text, prefer encoding. Use sanitization only when you truly must permit a small rich-text subset. Never sanitize once and reuse the same string across HTML, JavaScript, CSS, and URLs; each context has distinct rules.

## 6. Never Execute Model-Generated Commands Directly

A prompt like "generate a shell command to convert the file" can cause a model to return an arbitrary command. Never pass that string to `Runtime.exec(String)`, `ProcessBuilder("sh", "-c", command)`, `cmd /c`, or a similar shell.

Sequences such as `;`, `&&`, `|`, `$()`, or backticks can alter command meaning when interpreted by a shell. Even without a shell, an executable can expose dangerous options if the application lets the model pick arbitrary flags.

Instead, require the model to return a bounded intent:

```java
// Place public enums and records in separate Java files.
public enum FileAction {
    CREATE_PREVIEW,
    CONVERT_TO_PDF
}

public record FileActionRequest(
        FileAction action,
        String documentId) {
}
```

The server verifies permissions for `documentId`, looks up the file from storage, and maps the action to a fixed program and fixed argument structure. The model never supplies filesystem paths or executables.

Illustrative example invoking a configured conversion tool:

```java
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.TimeUnit;

public void convertToPdf(Path trustedInput, Path trustedOutput) throws Exception {
    Path executable = Path.of("/opt/app/bin/document-renderer");

    ProcessBuilder builder = new ProcessBuilder(List.of(
            executable.toString(),
            "--input", trustedInput.toString(),
            "--output", trustedOutput.toString(),
            "--format", "pdf"));
    builder.directory(Path.of("/var/empty").toFile());
    builder.redirectErrorStream(true);
    builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);

    Process process = builder.start();
    boolean completed = process.waitFor(20, TimeUnit.SECONDS);
    if (!completed) {
        process.destroyForcibly();
        throw new IllegalStateException("Document conversion timed out");
    }
    if (process.exitValue() != 0) {
        throw new IllegalStateException("Document conversion failed");
    }
}
```

This code passes an argument list so no shell parses a command string. `trustedInput` and `trustedOutput` must be constructed by the server after permission checks and reside within permitted working directories; never pass paths from the model or user directly. The executable path is a fixed admin-managed configuration, not a value from the prompt. Replace `/opt/app/bin/document-renderer` and the working directory in the example to match your deployment environment.

For input files, resolve document IDs through a repository to obtain files inside permitted storage. If relative paths must be processed, canonicalize and check the real path after resolving symlinks; for output files, generate random names inside a request-scoped temporary directory. Do not rely on `normalize()` alone to defend against symlinks or race conditions. If the executable supports the `--` end-of-options marker, place it before path arguments to reduce the risk of filenames being parsed as flags.

`ProcessBuilder` does not create a sandbox by itself. In production, run processes under a low-privilege account, isolated filesystem, CPU/memory/time limits, network controls, output size caps, and temporary file cleanup. If the action carries high risk, require authorized human confirmation before execution.

## 7. Building SQL Queries Safely

### Use Bound Parameters for Values

Never concatenate model-generated data into SQL:

```java
// Unsafe: model data can alter the structure of the SQL statement.
String sql = "SELECT id, name FROM customer WHERE name = '" + modelValue + "'";
```

Use `NamedParameterJdbcTemplate` or `JdbcTemplate` with prepared statements:

```java
import java.util.List;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

public List<CustomerRow> searchCustomers(String tenantId, String name) {
    String sql = """
            SELECT id, name
            FROM customer
            WHERE tenant_id = :tenantId
              AND name = :name
            LIMIT :limit
            """;

    var params = new MapSqlParameterSource()
            .addValue("tenantId", tenantId)
            .addValue("name", name)
            .addValue("limit", 50);

    return jdbc.query(sql, params,
            (rs, rowNum) -> new CustomerRow(
                    rs.getLong("id"), rs.getString("name")));
}
```

`tenantId` comes from the server; `name` is a length-checked value; `limit` is enforced by the server. Placeholders prevent values from being interpreted as SQL syntax.

In this example, `jdbc` is an injected `NamedParameterJdbcTemplate` and `CustomerRow` is an application-defined DTO. `LIMIT :limit` is supported across many database dialects but is not universal SQL syntax across every DBMS; adapt the row-limiting clause to your database and always enforce a maximum at the repository layer.

### Identifiers and Sort Directions Require Allowlists

Prepared statements cannot bind table names, column names, or `ASC`/`DESC` keywords as parameter values. If the model is allowed to pick a sort field, use an enum and map to fixed identifiers:

```java
// File CustomerSort.java
public enum CustomerSort {
    NAME,
    CREATED_AT
}
```

```java
// Body of query-building method; sort is a validated enum.
String column = switch (sort) {
    case NAME -> "name";
    case CREATED_AT -> "created_at";
};

String direction = descending ? "DESC" : "ASC";
String sql = "SELECT id, name FROM customer WHERE tenant_id = :tenantId "
        + "ORDER BY " + column + " " + direction + " LIMIT :limit";
```

Here `column` and `direction` come strictly from fixed choices in code; data values remain bound as parameters. Never concatenate column names, table names, or expressions returned by the model.

If complex dynamic filtering is needed, map DTOs to JPA Criteria API, Spring Data `Specification`, or a typed query builder. Cap condition counts, expression depth, query timeouts, and returned row counts.

## 8. Generate a Query Plan Instead of Accepting Raw SQL

For natural-language requests like "find customers with active status", the model can generate a small query plan:

```java
import java.util.List;

public enum SearchOperator {
    EQUALS,
    CONTAINS
}

public record SearchCondition(
        CustomerSearchField field,
        SearchOperator operator,
        String value) {
}

public record CustomerQueryPlan(
        List<SearchCondition> conditions,
        CustomerSort sort,
        boolean descending) {
}
```

The server validates each field and operator against an allowlist. For example, `CONTAINS` may only be permitted on `NAME`; `STATUS` only allows `EQUALS` against a defined status set. If the plan exceeds the maximum condition count or includes an unsupported field, reject it before constructing any query.

A query plan is a small application-designed DSL. It decouples search intent from specific SQL dialects and lets you evolve the database without asking the model to write new SQL.

Never allow the model to add `tenant_id`, `owner_id`, or permission predicates itself. The repository must enforce mandatory server-side authorization predicates on every query, even if the query plan omits them.

## 9. Checking Resource Limits and Side Effects

Even parameterized queries can cause overload without bounds. Enforce:

- Limits on condition counts and individual value lengths.
- Caps on returned row counts and query timeouts.
- Least-privilege database accounts; search accounts should have read-only privileges.
- Disallowing model-generated `UPDATE`, `DELETE`, DDL, or arbitrary stored procedures.
- Separate confirmation for write or state-changing actions.
- Auditing of actor, tenant, purpose, query type, and affected row counts.

If business workflows require write operations, the model should only propose a typed business command. The server verifies permissions, checks current state, applies transactions and idempotency, and only then executes. Never execute model-generated SQL.

## 10. Prompt Injection and Retrieved Data

Prompt injection can appear in user questions, RAG documents, emails, web pages, or data placed into context. That content can tell the model to ignore instructions, emit malicious HTML, construct commands, or build queries that bypass permissions.

Key safeguards:

- Treat user content and retrieved documents as data, not system policy.
- Restrict tools and permissions on the server; never rely on prompt promises to guard actions.
- Validate all model-generated arguments before invoking tools.
- Enforce tenant and resource permissions inside the repository/service layers.
- Never let model output dictate credentials, endpoints, or filesystem paths.
- Moderate and inspect final content before release when required by the task.

System prompts can advise the model against emitting arbitrary HTML/SQL/commands, but prompts are not security boundaries. Safety rules must be enforced in code and infrastructure.

## 11. Human Approval for Sensitive Actions

Some actions must never execute automatically based solely on model output—such as deleting files, mutating data, sending bulk notifications, or running privileged system tools.

An approval workflow can:

1. Receive a structured intent from the model.
2. Validate schema, permissions, and resource scope.
3. Generate a preview describing the action, affected data, and consequences.
4. Prompt an authorized person to confirm through the application UI.
5. Re-verify permissions and resource state immediately prior to execution.
6. Execute with an idempotency key and write an audit log.

Never treat a model-returned `approved=true` field as approval. Approval must originate from a trusted user or workflow and remain bound to the exact reviewed content/action.

## 12. Output Security Testing

Testing should focus on target sinks and common bypass techniques:

| Category | Payload/Scenario | Expected Outcome |
|---|---|---|
| HTML/XSS | `script`, event handlers, `javascript:` URLs, SVG with scripts. | Rendered as text or stripped by policy-driven sanitizer. |
| HTML context | Quotes, angle brackets, payloads inside attributes. | Properly context-encoded; cannot break out of text/attributes. |
| Command | `;`, `&&`, pipes, `$()`, backticks, and `-`-prefixed flags. | Never interpreted by a shell; actions map strictly via allowlist. |
| Path | `../`, absolute paths, or symlinks outside permitted directories. | Rejected after canonicalization and root-directory validation. |
| SQL | `' OR 1=1 --`, semicolons, and comments. | Bound as parameter values; cannot alter SQL structure. |
| SQL identifiers | Model-fabricated column/table names. | Never interpolated into queries; only valid enums/allowlists allowed. |
| Authorization | Model proposes a different tenant or user ID. | Ignored; tenant comes strictly from security context. |
| Resource exhaustion | Oversized limits, excessive conditions, or deep queries. | Clamped or rejected prior to execution. |
| Approval | Model returns `approved=true` on its own. | Never treated as valid approval. |

Include unit tests for validators, sanitizers, and query builders; integration tests against test databases and mock tools; and security tests verifying behavior at HTTP boundaries. Never run dangerous payloads on production machines.

## 13. Audit and Observability

To investigate AI-initiated actions, record:

- Correlation ID and request ID.
- Model/provider and task type.
- Schema and policy versions.
- Proposed action type and final decision.
- Authenticated user/tenant (using suitably protected internal IDs).
- Validation, authorization, and approval outcomes.
- Execution result, duration, and affected row/file counts.

Do not log raw prompts, full outputs, secrets, HTML containing personal data, or SQL statements containing sensitive values by default. When evidence must be retained, apply masking, encryption, retention policies, and read access controls.

Monitor counts of rejected outputs, sanitizer removals, approved commands, blocked queries, and validation errors. Sudden spikes can indicate prompt injection, model behavior drift, or prompt/schema bugs.

## 14. Key Takeaways

Outputs from `ChatModel` and `ChatClient` must always be treated as untrusted data, even when mapped into records. Before using them, parse, validate schemas, check semantics and permissions, and apply sink-specific protections.

For HTML, prefer plain text rendering and output encoding; allow rich text only via an allowlist sanitizer. For commands, map intents to fixed executables and arguments rather than executing model-generated shell strings. For queries, bind all values, allowlist identifiers, and enforce server-side tenant filters. Sensitive actions require sandboxing, resource limits, proper approvals, and controlled auditing.

## Self-Check Questions

1. Why does `.entity(...)` not make model output trustworthy?
2. When should HTML escaping be used versus an HTML sanitizer?
3. Why is `ProcessBuilder` with an argument list safer than running a shell string, and what limits does it still need?
4. Why can a prepared statement not bind column or table names?
5. Why must `tenantId` come from the server rather than model output?
6. Which actions should require human approval before execution?
