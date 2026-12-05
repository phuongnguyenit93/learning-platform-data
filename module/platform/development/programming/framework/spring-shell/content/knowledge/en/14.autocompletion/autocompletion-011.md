# Limiting Latency, Result Counts, and Sensitive Data in Suggestions

Autocompletion helps users discover commands and option values faster, yet every Tab press can trigger a data lookup. If a provider calls a database or remote service, a slow query can freeze the terminal; returning too many results makes the list hard to use; and placing sensitive data in suggestions can expose information directly on screen or in the command buffer.

In Spring Shell 4.x, `CompletionProvider` receives a `CompletionContext` and returns a list of `CompletionProposal` instances. This API focuses on generating proposals; it does not automatically set query timeouts, cap the number of proposals, or filter data by user permissions. Those bounds must be designed into the provider and its backing data service. This article explains how to set time budgets, limit result counts, protect data, and test autocomplete behavior.

## 1. Understanding the Path of a Single Tab Press

In a JLine-based shell, users can press Tab while typing a command to ask Spring Shell to propose the missing part. Spring Shell uses a default completion provider for commands and options; applications can register a custom `CompletionProvider` at the command level.

High-level processing flow:

```text
User presses Tab
        |
        v
JLine reads input buffer and cursor position
        |
        v
Spring Shell creates CompletionContext
        |
        v
CompletionProvider reads context and prefix
        |
        v
Data lookup / user filtering / result cap
        |
        v
Returns List<CompletionProposal>
        |
        v
JLine displays suggestion list
```

`CompletionProvider` is a functional interface extending `Function<CompletionContext, List<CompletionProposal>>`. Consequently, provider calls are synchronous: they must return a list of proposals. Spring Shell does not enforce a built-in timeout parameter or `maxResults` in this interface. If a provider performs slow I/O, completion slows down with it.

Autocomplete primarily serves the JLine-based interactive shell. When an application runs non-interactively or via scripts, do not assume users can press Tab in the same way; test execution flows separately and integrate OS shell completion if required.

## 2. Setting a Time Budget per Completion

Users frequently press Tab several times in a row while typing. A provider should respond quickly with a clear time bound. An autocomplete query should never wait indefinitely for perfect data.

Recommended principles:

- **Enforce timeouts where I/O happens:** configure connect timeouts and request/read timeouts on HTTP clients; configure query or statement timeouts on databases.
- **Use a small budget:** pick a timeout aligned with terminal UX and system latency. For example, an application might target around 100–200 ms for a fast lookup; this is a design budget to measure in practice, not a Spring Shell default.
- **Avoid multi-retry loops:** retries multiply wait times and let every Tab press stall the shell. If retries are needed at all, bound them tightly or omit retries on the autocomplete path.
- **Safe fallback:** when a timeout occurs or the suggestion service is temporarily unavailable, return an empty list or still-valid cached data. Users can still enter the full value manually.
- **Keep the provider lightweight:** do not run business operations, load full entity graphs, or perform side effects.

Timeouts must be applied at the client or repository executing the query. Merely measuring elapsed time with `System.nanoTime()` after a call finishes does not stop a provider from hanging; that is measurement, not a timeout.

### Example Service Contract with Timeout

You can define a suggestion lookup service with explicit result and time bounds:

```java
public interface DocumentSuggestionService {

    List<DocumentSuggestion> findVisibleSuggestions(
            String principalId,
            String prefix,
            int limit,
            Duration timeout);
}
```

This contract requires the implementation to:

1. Search only documents that `principalId` is allowed to view.
2. Filter by `prefix` directly at the data source.
3. Apply `limit` in the query rather than loading everything and truncating afterward.
4. Establish a real deadline for the query or HTTP call.
5. Throw a clearly typed timeout exception or return empty results per a consistent convention.

`Duration timeout` in the example is an application-defined abstraction parameter; Spring Shell does not read this parameter automatically. The implementation must translate it into timeouts that the driver or HTTP client actually enforces.

## 3. Query Only When the Prefix Is Long Enough

An overly short prefix often matches very many records. Searching from a single character may force the provider to scan a large result set and produce an unhelpful list.

Set a minimum threshold suited to your data:

- For structured identifiers, you can require the first 2–3 characters.
- For enums or small fixed option sets, no prefix threshold is needed since the dataset is already bounded.
- For usernames, emails, or private data, do not enable broad suggestions simply because the prefix is long enough; check permissions and privacy policies first.
- If the user deletes the prefix back to empty, return an empty list instead of querying all resources.

Example:

```java
private static final int MIN_PREFIX_LENGTH = 2;

if (prefix == null || prefix.strip().length() < MIN_PREFIX_LENGTH) {
    return List.of();
}
```

This threshold reduces load and limits resource list exposure when the user has not provided enough context. Do not treat it as a security mechanism: every query must still be scoped by principal, tenant, and access permissions.

## 4. Limiting Proposal Counts in Both Queries and Providers

An overly long completion list is hard to navigate and wastes time querying, mapping, sorting, and rendering. Set a small, stable limit—such as 10–20 results for resource name lists.

Limits should be applied in two places:

1. **Data source:** databases use `LIMIT`/`FETCH FIRST`, `Pageable`, or equivalent; remote APIs take a page size or limit parameter.
2. **Provider:** apply a final cap before returning `List<CompletionProposal>` to protect the shell if the service returns too many results due to a bug or implementation change.

Conceptual database query example:

```sql
SELECT public_id, display_name
FROM documents
WHERE tenant_id = :tenantId
  AND owner_id = :principalId
  AND normalized_name LIKE :prefixPattern
ORDER BY normalized_name, public_id
FETCH FIRST :limit ROWS ONLY
```

Column names and pagination syntax depend on the database engine. The key point is enforcing permissions, prefix filtering, ordering, and result limits inside the query itself. Calling `stream().limit(20)` after loading hundreds of thousands of rows does not eliminate database or network overhead.

Use deterministic ordering, such as normalized name followed by public ID. Stable results help users predict choices and avoid lists shifting due to arbitrary return order.

## 5. Implementing a `CompletionProvider` with Timeouts and Limits

The following example uses a service abstraction responsible for enforcing timeouts and query limits. `CurrentUserProvider` is an application component supplying the currently authenticated principal.

```java
import java.time.Duration;
import java.util.List;

import org.springframework.stereotype.Component;
import org.springframework.shell.core.command.completion.CompletionContext;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;

@Component("documentCompletionProvider")
public class DocumentCompletionProvider implements CompletionProvider {

    private static final int MIN_PREFIX_LENGTH = 2;
    private static final int MAX_RESULTS = 20;
    private static final Duration LOOKUP_TIMEOUT = Duration.ofMillis(150);

    private final DocumentSuggestionService suggestionService;
    private final CurrentUserProvider currentUser;

    public DocumentCompletionProvider(
            DocumentSuggestionService suggestionService,
            CurrentUserProvider currentUser) {
        this.suggestionService = suggestionService;
        this.currentUser = currentUser;
    }

    @Override
    public List<CompletionProposal> apply(CompletionContext context) {
        String currentWord = context.currentWordUpToCursor();
        if (currentWord == null) {
            return List.of();
        }

        String prefix = extractDocumentIdPrefix(currentWord).strip();
        if (prefix.length() < MIN_PREFIX_LENGTH) {
            return List.of();
        }

        try {
            String principalId = currentUser.principalId();
            return suggestionService.findVisibleSuggestions(
                            principalId, prefix, MAX_RESULTS, LOOKUP_TIMEOUT)
                    .stream()
                    .limit(MAX_RESULTS)
                    .map(document -> new CompletionProposal(
                                    "--document-id=" + document.publicId())
                            .displayText(document.safeDisplayName())
                            .description("Accessible document"))
                    .toList();
        }
        catch (CompletionLookupTimeoutException
                | CompletionLookupUnavailableException ex) {
            return List.of();
        }
    }

    private String extractDocumentIdPrefix(String currentWord) {
        int separator = currentWord.indexOf('=');
        return separator >= 0
                ? currentWord.substring(separator + 1)
                : currentWord;
    }
}
```

Attaching the provider to the command:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class DocumentCommands {

    private final DocumentService documentService;

    public DocumentCommands(DocumentService documentService) {
        this.documentService = documentService;
    }

    @Command(
            name = "document-show",
            description = "Show an accessible document",
            completionProvider = "documentCompletionProvider")
    public String show(@Option(longName = "document-id") String documentId) {
        return documentService.show(documentId);
    }
}
```

Types such as `DocumentSuggestionService`, `DocumentSuggestion`, `CurrentUserProvider`, `CompletionLookupTimeoutException`, and `CompletionLookupUnavailableException` are application abstractions/types in the example. The `DocumentSuggestionService` implementation must enforce timeouts and bounded queries as specified in the earlier contract. Option names and prefix extraction must match the actual command context; `CompletionContext` provides the current word, cursor position, option, and command being completed.

The proposal example above assumes the user completes the option in `--document-id=prefix` form. If the CLI permits separate-token syntax `--document-id prefix`, the provider should use `CompletionContext.getCommandOption()` along with the current word index to return only the ID value without re-inserting the option name at the value position. For commands with multiple options requiring distinct suggestions, branch on the option in context rather than relying solely on the current string content.

`CompletionProposal` separates:

- `value`: string inserted into the input when the user selects the proposal.
- `displayText`: text displayed in the list.
- `description`: additional description.
- `category`: proposal group if needed.

Do not confuse a masked `displayText` with a safe `value`. `value` is still inserted into the command buffer and may be saved in history or logs depending on terminal configuration.

## 6. Enforcing Time Limits on HTTP or Database Calls

If a suggestion service calls a remote API, configure timeouts on the HTTP client rather than relying on an assumed timeout in the provider. Example with Java `HttpClient`:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(80))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofMillis(150))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

`connectTimeout` limits connection establishment time; `HttpRequest.timeout` limits how long to wait for a response to the request. On timeout, the implementation should translate the error into `CompletionLookupTimeoutException` or empty results per the application's contract. Never write URLs containing sensitive query parameters or response bodies containing personal data into autocomplete logs.

For databases, configure query or statement timeouts via the appropriate JDBC/ORM/driver settings. Connection pool timeouts only cap waiting to acquire a connection; they do not necessarily bound SQL execution time. Clearly identify which timeout protects each segment of the call path.

If using `Future.get(timeout, unit)` to bound a synchronous task, use an executor with a bounded thread count and queue, cancel the task upon expiration, and ensure the underlying client also has a timeout. `Future.cancel(true)` only sends an interrupt signal; it does not guarantee an I/O query will abort if the driver does not support cancellation.

## 7. Using Caches with Clear Scope and Expiration

Caching helps reduce repeated queries when users press Tab consecutively with the same prefix. However, an autocomplete cache can leak data if the key omits identity or tenant information.

A proper cache key typically includes:

- Authenticated principal or subject.
- Current tenant/workspace.
- Resource type and relevant permission filters.
- Normalized prefix.
- Permission version or scope if permissions can change during the cache window.

Principles:

1. Set a short TTL matched to freshness needs, such as a few seconds to tens of seconds for frequently changing data.
2. Bound entry counts and cache size to prevent memory growth across prefixes.
3. Never share caches across users or tenants when results depend on permissions.
4. Evict or invalidate cache entries on logout, tenant switch, role change, or permission revocation if immediate reflection is required.
5. Never cache secrets, tokens, passwords, or credential values.
6. Never treat cache entries as authorization decisions; when a user picks a value, the service must re-check permissions.

Caching is strictly a performance optimization. On a cache miss, the provider must still obey timeouts and result limits. When a cache entry expires, fallbacks must never expose stale data belonging to another principal.

## 8. Never Put Sensitive Data in Proposals

Completion lists can appear on screen, in command buffers, shell history, logs, terminal recordings, or screenshots. Therefore, never use autocomplete as a channel to distribute secrets.

Never suggest values such as:

- Passwords, API keys, access tokens, refresh tokens, session IDs, or private keys.
- Connection strings containing usernames/passwords.
- Recovery codes, OTP codes, or temporary credentials.
- Secret values from environment variables or configuration files.
- Personal information or customer data that the current principal is not permitted to view.

For resource data, suggest only records the user is authorized to access. Preferably, apply tenant, owner, ACL, and record status conditions directly in the query. Do not fetch all document names and filter permissions in memory afterward; doing so wastes resources and can create side channels through result counts or response timing.

When displaying resources, use a `publicId` or non-sensitive identifier as `value`, and a safe label as `displayText`. Review `description` and `category` as well, since they may contain customer names, emails, internal paths, or private statuses.

Example:

```java
new CompletionProposal(document.publicId())
        .displayText(document.safeDisplayName())
        .description("Accessible document");
```

Avoid writing:

```java
new CompletionProposal(document.apiToken())
        .displayText(document.ownerEmail())
        .description(document.connectionString());
```

Partially masking `displayText` offers no protection if `value` still contains a secret. If a value must remain secret, exclude it from every field of the proposal.

## 9. Filter by Permissions Before Limiting Results

Filtering order matters. Queries should apply principal/tenant/ACL scopes first, then prefix matching, sorting, and result limiting. If you fetch the system-wide top 20 records and filter permissions afterward, users may receive fewer than 20 suggestions even when valid resources remain; worse, pagination and caching logic can inadvertently leak information about unauthorized records.

Recommended order:

```text
Principal + tenant + authorization scope
                 |
                 v
          Prefix matching
                 |
                 v
          Stable ordering
                 |
                 v
          Query limit (N)
                 |
                 v
     Safe CompletionProposal mapping
                 |
                 v
      Final defensive limit (N)
```

Even after suggestions are filtered, command execution must still verify permissions for the submitted ID. Users can edit the command buffer manually, pass an ID not in the list, or reuse an old value after permissions were revoked. Autocomplete only aids discovery; it is not an authorization mechanism.

## 10. Prevent Logs and Telemetry from Leaking Data

Providers can be invoked very frequently. Logging full `CompletionContext` objects, prefixes, or proposal lists generates high log volume and can inadvertently store sensitive information.

Log aggregate metrics instead:

- Provider/command name.
- Processing latency in buckets or histograms.
- Number of returned proposals.
- Timeout, service error, and cache hit/miss rates.
- Whether results were truncated by the limit.

Avoid logging:

- Raw input buffers or entire `CompletionContext` instances.
- Prefixes containing emails, customer codes, tokens, or user data.
- Full `CompletionProposal.value`, `displayText`, or `description` fields.
- Response bodies from suggestion services.

If a correlation ID is needed for troubleshooting, use a random non-identifying ID and follow your application's log retention policy. Telemetry should show where a provider is slow without collecting what users are typing.

## 11. Common Errors

| Error | Consequence | Resolution |
|---|---|---|
| Provider calls API without timeout | Pressing Tab can hang the terminal | Configure connect/request timeouts on the HTTP client |
| Only measuring duration after query completes | Does not limit wait time | Enforce real timeouts on the client/driver |
| Loading all records then calling `limit()` | Wastes database, network, and memory | Push the limit into the query |
| Returning hundreds of proposals | List is unwieldy and slow | Choose a small, stable cap such as 10–20 |
| Querying on an empty prefix | Can return the entire resource set | Require a minimum prefix or return empty |
| Caching solely by prefix | User A's data can appear to User B | Include principal, tenant, and scope in the cache key |
| Masking only `displayText` | `value` or description can still leak secrets | Exclude secrets from every proposal field |
| Fetching data first then filtering ACLs | Risks leaks via results or timing | Filter permissions inside the source query |
| Assuming suggested means authorized | Users can manually invoke another ID | Re-check permissions inside command/service |
| Logging full context and proposals | Logs store prefixes and private data | Log aggregate metrics only, never values |
| Multiple retries on each Tab press | Increases latency and service load | Omit retries or bound them strictly |

## 12. Testing Limits and Data Protection

Test the provider independently of the terminal, then run JLine integration tests to verify the Tab experience.

| Case | Condition | Expectation |
|---|---|---|
| Prefix too short | Fewer than `MIN_PREFIX_LENGTH` | Does not call service; returns empty list |
| Many results | Service returns more than the cap | Provider returns at most `MAX_RESULTS` |
| Slow query | Service exceeds deadline | Provider returns fallback within the configured budget |
| Service error | API/database unavailable | Does not hang shell; returns empty or valid cache |
| Two principals | Same prefix, different tenant/ACL | No proposals from the other principal appear |
| Secret in source data | Record contains token or credential | No secret in value/displayText/description/category |
| Permission revoked | Stale cache entry exists | Cache invalidated per policy; command still rejects at execution |
| Prefix holds private data | Email or customer code | Raw prefix is not written to logs/telemetry |
| Duplicate results | Multiple records produce the same proposal | Deduplicate by stable identifier |
| No matches | Prefix matches nothing | Returns empty list, throws no errors |

Tests should verify both service call counts and returned data. For example, an overly short prefix must not call the repository; timeouts must finish within the chosen budget; limits must be enforced at both query and provider layers; cross-tenant data must never appear in proposals.

For security tests, do not inspect only `displayText`. Assert across `value`, `displayText`, `description`, and `category`, and inspect logs if the provider emits any. After selecting a proposal, also invoke the command with an ID outside the list to confirm the service still performs authorization.

## 13. Pre-Release Checklist for Completion

- [ ] Provider performs only the work needed for suggestions.
- [ ] Real timeouts are configured for all HTTP/database I/O.
- [ ] Time budget was chosen based on real terminal measurements.
- [ ] Empty or overly short prefixes do not trigger broad queries.
- [ ] Database/API limits record counts directly at the source.
- [ ] Provider applies a final defensive cap before returning proposals.
- [ ] Results have deterministic ordering and no duplicates.
- [ ] Data is filtered by principal, tenant, and permissions before returning.
- [ ] Caches have TTLs, size caps, and keys scoped by principal/tenant/scope.
- [ ] No passwords, tokens, keys, or credentials appear in any proposal field.
- [ ] `value`, `displayText`, `description`, and `category` have all been reviewed.
- [ ] Command/service re-checks permissions when executing the selected value.
- [ ] Logs and telemetry record neither raw input nor sensitive proposals.
- [ ] Tests cover timeouts, result caps, short prefixes, cache isolation, and access permissions.
- [ ] Tested autocomplete with JLine in a real runtime environment.

## References

1. [Spring Shell 4 – Command Completion](https://docs.spring.io/spring-shell/reference/commands/completion.html) – custom `CompletionProvider`, default provider, enum, file, and composite providers.
2. [Spring Shell 4 – `CompletionProvider` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProvider.html) – contract from `CompletionContext` to `List<CompletionProposal>`.
3. [Spring Shell 4 – `CompletionContext` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionContext.html) – current word, cursor position, command, and option context.
4. [Spring Shell 4 – `CompletionProposal` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProposal.html) – distinguishing value, display text, description, category, and quoting flags.
5. [Spring Shell – v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) – command-level completion via `CompletionProvider`, supporting cross-option context.

A well-designed completion provider responds quickly, offers a small set of choices, and reveals only values the current user is allowed to see. Enforce timeouts at the query layer, limit data right at the source, keep secrets out of proposals, and always re-validate values when the command actually runs.
