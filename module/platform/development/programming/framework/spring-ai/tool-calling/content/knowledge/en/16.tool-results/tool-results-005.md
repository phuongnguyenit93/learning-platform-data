# Limiting Result Size, Pagination, and Trimming Returned Data

A tool's result is serialized to a string and typically sent back to the model within the same conversation history. If a tool returns too many records, overly long fields, or a huge payload, the next request can burn excess tokens, increase latency, exceed context window limits, or cause the model to miss important data. Therefore, size limits must be enforced at the business query and result DTO level; you should not wait until after serialization to truncate the JSON string.

This lesson establishes a strategy for returning right-sized data: setting hard server-side caps, selecting exact fields via projections, paginating with stable cursors, using top-K and summaries where appropriate, splitting large content into controlled chunks, and explicitly signaling when results have been bounded. The goal is for the model to receive enough data to answer the question while retaining the ability to retrieve the rest when needed.

## 1. Why must tool results be bounded?

In the tool calling loop, a callback returns a Java object. Spring AI turns that object into a `String` via `ToolCallResultConverter` (which uses Jackson by default), and the tool response is appended to history for the model to process next. Consequently, the tool result payload consumes context-window tokens just like any other message.

Oversized results cause multiple problems:

- Increased input tokens on the next model turn, raising cost and latency.
- Displacing space needed for the system prompt, user query, conversation history, and other tool results.
- Important facts getting lost in the middle of repetitive records.
- Large JSON increasing memory usage, serialization/parsing time, and load on downstream services.
- Potentially exceeding the model's request/context limit or the provider's response limit.
- Increasing the risk of leaking excess PII, internal data, or unnecessary information.

There is no single byte or token number that works for every model. Context windows, tokenizers, output budgets, and how providers count tool messages all vary. Applications must set their own budgets based on the active model, actual prompts, and safety headroom reserved for the final answer.

## 2. Setting a budget before querying

Limits should be designed in layers rather than relying solely on a SQL `limit` clause:

| Limit layer | Example | Purpose |
| --- | --- | --- |
| Item count | Max 20 customers per page | Avoid returning too many records |
| Per-field size | Max 500 characters for description | Block abnormally long text fields |
| Total payload | e.g., 32 KB JSON per tool result | Bound serialization/transfer cost |
| Token budget | e.g., 4,000-token target per tool result | Leave room for prompt and answer |
| Query duration | Timeout per tool SLA | Prevent a tool from stalling the conversation loop |
| Call rounds | Cap pages/chunks per turn | Prevent the model from looping indefinitely |

The numbers in the table are starting examples, not Spring AI or provider defaults. Measure on real data and configure according to the actual model and context window.

You can calculate available budget in principle as:

\[B_{tool} = W_{context} - T_{system} - T_{user} - T_{history} - B_{answer} - B_{safety}\]

Here `W_context` is the model's context window; the remaining terms are tokens reserved for the system prompt, user question, history, expected answer, and safety buffer. The sum of tool results in a single turn must fit within the remaining budget. If multiple tool calls occur in the same turn, do not grant the full budget independently to each tool.

Counting JSON bytes is a useful technical check, though it is not equivalent to token counts. Tokens depend on the tokenizer and content; Vietnamese text, identifiers, JSON keys, and long strings can have different byte-to-token ratios. For critical data, use a tokenizer matching the model or set conservative byte limits and monitor token usage from response metadata.

## 3. Designing small DTOs and choosing fields intentionally

Do not return database entities or full internal DTOs just because they already exist. Create a projection tailored to the question the tool solves:

```java
public record CustomerSummary(
        String customerId,
        String displayName,
        String status,
        String city) {
}
```

If the query only needs customer name and status, do not return full street addresses, phone numbers, internal notes, transaction history, or ORM relationships. A compact DTO shrinks the payload, lowers data-exposure risk, and helps the model focus on the relevant fields.

You can truncate strings during mapping:

```java
static String abbreviate(String value, int maxChars) {
    if (value == null || value.length() <= maxChars) {
        return value;
    }
    return value.substring(0, maxChars);
}

CustomerSummary toSummary(Customer customer) {
    return new CustomerSummary(
            customer.getCode(),
            abbreviate(customer.getDisplayName(), 120),
            customer.getStatus().name(),
            customer.getCity());
}
```

String truncation needs clear rules. If the omitted portion could alter meaning, return a `descriptionTruncated` flag or a `contentPreview` field indicating that the full content can be fetched via the next page/chunk. Never silently truncate an important field and let the model assume it has the complete content.

## 4. Limiting at the query layer, not only in the DTO

Trimming a DTO after querying does not prevent the database from reading hundreds of thousands of rows. Apply `LIMIT`, `Pageable`, projections, or top-K queries directly in the repository/service to bound work upfront.

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;
import com.example.Customer;
import com.example.CustomerSummary;
public interface CustomerRepository extends Repository<Customer, Long> {

    @Query("""
        select new com.example.CustomerSummary(
            c.code, c.displayName, c.status, c.city)
        from Customer c
        where c.tenantId = :tenantId
          and c.status = :status
        order by c.displayName asc, c.id asc
        """)
    Slice<CustomerSummary> findSummaries(
            @Param("tenantId") String tenantId,
            @Param("status") String status,
            Pageable pageable);
}
```

At the service layer, enforce server-side limits even if the model requests a large page size:

```java
private static final int DEFAULT_PAGE_SIZE = 10;
private static final int MAX_PAGE_SIZE = 25;

int effectiveSize(int requestedSize) {
    if (requestedSize <= 0) {
        return DEFAULT_PAGE_SIZE;
    }
    return Math.min(requestedSize, MAX_PAGE_SIZE);
}
```

Never let the model dictate `MAX_PAGE_SIZE`, timeouts, or the total number of records returned. Model-generated arguments are merely requests; the server always enforces hard caps.

## 5. Offset and cursor pagination

When many results match, return a small page with metadata so the model can decide whether it needs the next page.

### Offset pagination

Offset pagination uses `page`/`size` or `offset`/`limit`. It is simple to understand and suits small datasets with a stable sort order:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;
Slice<CustomerSummary> slice = customerService.search(
        tenantId,
        status,
        PageRequest.of(pageNumber, effectiveSize(requestedSize),
                Sort.by("displayName").ascending().and(Sort.by("id").ascending())));
```

Drawbacks: large offsets can be expensive; when rows are inserted or deleted between calls, records may be duplicated or skipped. Do not use an unstable order such as sorting only by name when names can collide; add a unique key as a tie-breaker.

In Spring Data, `Page` typically runs a count query to learn total elements, whereas `Slice` only checks whether a next page exists. If the tool only needs `hasMore` and does not need `totalElements`, prefer `Slice` to avoid the count query. For large queries, consider keyset scrolling.

### Cursor/keyset pagination

Cursor pagination fits large or frequently changing datasets better. A cursor encodes the last position of the previous page, such as `(displayName, id)`, and the next page queries records after that position:

```sql
SELECT id, code, display_name, status
FROM customer
WHERE tenant_id = :tenantId
  AND status = :status
  AND (display_name, id) > (:lastName, :lastId)
ORDER BY display_name ASC, id ASC
LIMIT :pageSizePlusOne;
```

Tuple comparison syntax varies by database; it can also be written as `display_name > :lastName OR (display_name = :lastName AND id > :lastId)`. Fetch `pageSize + 1` rows to detect whether a next page exists without counting the entire table.

Cursors should be opaque tokens to the model. The application can encode and digitally sign the cursor or store cursor state server-side. Never allow clients/models to tamper with the tenant, filter, or sort inside a cursor. Upon receiving a cursor, verify it belongs to the current subject/tenant, query filter, and search version; set an expiration if cursors can persist long-term.

## 6. DTOs for result pages

A page DTO should indicate how many items were returned, whether more pages exist, and how to request the next page:

```java
public record PageInfo(
        int pageSize,
        boolean hasMore,
        String nextCursor) {
}

public record CustomerSearchResult(
        List<CustomerSummary> items,
        PageInfo page) {
}

public record CustomerSearchRequest(
        String keyword,
        Integer pageSize,
        String cursor) {
}
```

Example tool accepting a cursor-based request:

```java
@Tool(description = "Search customers by keyword. Returns at most 25 results per call; use nextCursor to fetch the next page when needed.")
public ToolResult<CustomerSearchResult> searchCustomers(
        @ToolParam(description = "Search keyword") String keyword,
        @ToolParam(description = "Cursor from previous page; omit for first page", required = false) String cursor,
        @ToolParam(description = "Desired result count, capped at 25 by server", required = false) Integer pageSize,
        ToolContext toolContext) {

    CallerContext caller = requireCaller(toolContext);
    int size = effectiveSize(pageSize == null ? DEFAULT_PAGE_SIZE : pageSize);
    return customerSearchService.search(caller, keyword, cursor, size);
}
```

`ToolContext` is not a field in the input schema. `CallerContext` comes from the context holding the authenticated tenant/user; the service must check permissions before querying. The cursor and keyword are model-suggested arguments and must be validated and bound to the current tenant.

Example result JSON:

```json
{
  "status": "SUCCESS",
  "code": "CUSTOMERS_PAGE",
  "data": {
    "items": [
      {"customerId":"C-100","displayName":"Nguyen An","status":"ACTIVE","city":"HCMC"},
      {"customerId":"C-101","displayName":"Tran Binh","status":"ACTIVE","city":"HCMC"}
    ],
    "page": {
      "pageSize": 2,
      "hasMore": true,
      "nextCursor": "cursor_v1_7f31a9c2.signature"
    }
  },
  "meta": {
    "returnedCount": 2,
    "truncated": false
  }
}
```

Avoid `totalElements` if an exact count is expensive and unnecessary. `hasMore` together with `nextCursor` is usually enough to orchestrate subsequent pages.

## 7. Cursors must be bound to the query and caller

A cursor is not an authorization token. A syntactically valid cursor could still be replayed across tenants or with different filters. When minting a cursor, bind the required context server-side:

- `tenantId` and the caller's authorized scope.
- Normalized filters, e.g., keyword/status.
- Sort keys and tie-breaker key.
- Last-page position or snapshot/version.
- Expiration timestamp and cursor format version.

When receiving a cursor, match those fields against the current request and re-verify authorization. If the cursor is HMAC-signed, the signature only guarantees tamper-resistance; it does not replace caller authentication or permission checks.

Do not place personal data or secrets into a base64-encoded cursor and treat it as encrypted. Base64 is only an encoding. If a cursor must reference sensitive state, use a random token backed by server-side state or verified encryption.

## 8. Top-K and ranking instead of returning everything

For questions like "top 5 best-selling products" or "customers with the highest balance," the model usually only needs top-K. Push ranking and aggregation down to the database/search engine instead of loading all rows and sorting in Java:

```sql
SELECT product_code, SUM(quantity) AS sold_quantity
FROM order_line
WHERE tenant_id = :tenantId
  AND created_at >= :fromDate
GROUP BY product_code
ORDER BY sold_quantity DESC, product_code ASC
LIMIT :topK;
```

Cap `topK` with a server-side maximum. The result should state the ranking criterion and time window clearly:

```json
{
  "status": "SUCCESS",
  "code": "TOP_PRODUCTS",
  "data": {
    "rankingMetric": "soldQuantity",
    "period": {"from":"2026-11-01","to":"2026-11-27"},
    "items": [
      {"rank":1,"productCode":"P-01","soldQuantity":920},
      {"rank":2,"productCode":"P-07","soldQuantity":810}
    ]
  },
  "meta": {"returnedCount":2,"limit":10,"hasMore":false}
}
```

When returning top-K, make clear it is the leading list by the stated metric and period, not the entire dataset. If the user wants subsequent entries, provide a cursor or a tool for fetching the next page.

## 9. Summarizing with aggregations and summaries

Not every question requires individual records. For overview questions, returning an aggregation is usually far more useful:

| Question | Preferred result |
| --- | --- |
| Total revenue this month? | Total, currency, date range, and source |
| How many orders per status? | Count grouped by status |
| Inventory trends? | Daily/weekly aggregates, not every transaction |
| Any notable issues? | Top anomalies with metrics and thresholds |
| Compare two branches? | Comparison table of relevant metrics |

Example summary DTO:

```java
public record StatusCount(String status, long count) {
}

public record OrderSummaryData(
        long totalOrders,
        List<StatusCount> countsByStatus,
        Instant dataAsOf) {
}
```

Aggregations should be computed from source data or dedicated queries. Do not make the model sum thousands of records itself when the database can return the exact total. If returning an algorithmically generated summary, state the method/metric definition to prevent misinterpretation.

## 10. Chunking for large content

Some tools must read long content such as documents, logs, or conversation transcripts. Instead of returning the entire content, split it into bounded chunks and provide an identifier to fetch the next piece:

```java
public record TextChunk(
        String documentId,
        int chunkIndex,
        int totalChunks,
        String content,
        String nextCursor) {
}
```

Chunk size should be measured in tokens or conservative character limits, not just line counts. Keep metadata about the document, position, and order so the model knows where the chunk sits. Avoid splitting in the middle of a JSON structure or sentence/paragraph whenever possible; prefer heading, paragraph, record, or event boundaries.

For logs, return lines near the relevant timestamp/event along with a window of surrounding context. For documents, return the most relevant passages for the query. If the user requests the full content, the model can call the tool again using the cursor; limit chunks per turn and stop once sufficient evidence is gathered.

## 11. Truncation must be explicit

You may need to truncate a long field or stop adding results when hitting a budget. When that happens, the response must clearly state what was omitted:

```json
{
  "status": "PARTIAL",
  "code": "RESULT_TRUNCATED",
  "message": "Results were limited; additional data can be fetched using the cursor.",
  "data": {
    "items": [
      {"id":"R-1","summary":"..."},
      {"id":"R-2","summary":"..."}
    ]
  },
  "meta": {
    "returnedCount": 2,
    "truncated": true,
    "truncationReason": "PAGE_LIMIT",
    "nextCursor": "opaque-token"
  }
}
```

Distinguish the reasons:

- `PAGE_LIMIT`: more results remain on subsequent pages.
- `FIELD_LIMIT`: one or more text fields were shortened.
- `BYTE_BUDGET`: stopped adding items because total payload reached the threshold.
- `TOKEN_BUDGET`: stopped per estimated/measured token budget.
- `TIME_BUDGET`: stopped due to query or processing time limits.

Never truncate a serialized JSON string using `substring`. Doing so can produce invalid JSON, split a Unicode surrogate pair, or drop essential metadata. Bound the data before serialization, then serialize the complete DTO. If it still exceeds the byte budget, drop items deterministically, update `truncated` and `nextCursor`, and serialize again.

If an individual text field is truncated, mark that field specifically—for example `descriptionTruncated=true`—rather than setting only a page-level truncation flag.

## 12. Checking byte limits before returning

You can measure the serialized JSON size to verify the DTO stays within technical limits. Simple example:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import java.nio.charset.StandardCharsets;
import com.fasterxml.jackson.databind.ObjectMapper;
public String serializeWithinLimit(
        Object result,
        ObjectMapper objectMapper,
        int maxBytes) throws JsonProcessingException {

    String json = objectMapper.writeValueAsString(result);
    if (json.getBytes(StandardCharsets.UTF_8).length > maxBytes) {
        throw new ResultTooLargeException("Tool result exceeds limit.");
    }
    return json;
}
```

This snippet only detects an oversized payload; it does not shrink the result automatically. When trimming is needed, perform it on the DTO/list before serializing rather than slicing the JSON string. For lists, trim items in priority order and recompute `returnedCount`, `hasMore`, and the cursor. For an oversized single object, reduce fields or return a preview paired with a tool to fetch full details.

The byte budget must account for JSON keys, brackets, escaping, metadata, and UTF-8 encoding. Reserve headroom for data-dependent payload variation. Also enforce limits at the HTTP/provider layer if responses could be rejected before reaching the model.

## 13. Maintaining consistency across pages

When data changes between fetching the first page and the next page, results may duplicate or skip items. Choose an appropriate consistency strategy:

- **Keyset pagination:** more stable than offset when new records are inserted before the current position, though updates/deletes on sort keys still require attention.
- **Snapshot/version:** bind the cursor to a snapshot or query timestamp if the database supports it and strong consistency is required.
- **Watermark:** filter queries up to a `createdAt`/version boundary so subsequent pages do not include newer records outside the initial scope.
- **Best-effort:** tolerate changing data, but document it clearly in metadata when the business domain allows it.

For reports or financial data, snapshots or appropriate transactions are usually required. For routine customer searches, keyset pagination with a stable sort order may suffice. Never hold a database transaction open across multiple conversation turns just to maintain pagination; use a snapshot token, version, or watermark query instead.

## 14. Orchestrating incremental data retrieval

A small tool result should give the model the information needed to decide the next step. For example:

1. A search tool returns 10 results with `hasMore=true` and `nextCursor`.
2. The model inspects the first results and determines whether they are sufficient to answer.
3. If needed, the model calls the tool for the next page with the cursor.
4. The application validates the cursor, tenant, permissions, and page limits.
5. Once sufficient data is gathered or the budget is reached, the model answers the user.

Do not let the model fetch subsequent pages indefinitely. Enforce limits on total pages/chunks, tool call rounds, and overall deadline for the task. If the limit is reached, return a `PARTIAL` result explaining why, along with pagination info if continuation is still possible.

For tools querying multiple sources, give each source its own budget plus an overall budget for the turn. Avoid having three independent tools each return 20 KB and collectively blow through the context budget.

## 15. Security during pagination and trimming

Size limits do not replace authorization. Every subsequent page must re-check tenant and permissions; a cursor is not a credential.

- Apply the tenant filter directly inside the query, not only after fetching data.
- Check permissions on every resource or result set.
- Bind cursors to the verified tenant, filter, and sort order.
- Never put PII/secrets into a cursor if the token is only encoded.
- Never leak extra sensitive fields in summaries or previews.
- Never allow the model to raise `pageSize`, `topK`, chunk size, or max bytes above server ceilings.
- Bound query cost, timeouts, page counts, and total payload size.

When trimming, prioritize keeping relevant evidence, statuses, units, timestamps, and sources. Do not strip metadata such that the model loses track of which tenant, time period, or metric the data belongs to, while keeping unnecessary internal identifiers out of the result.

## 16. Testing size limits and pagination

Tests should cover both JSON content and query behavior:

| Case | What to verify |
| --- | --- |
| Negative/zero/huge page size request | Server applies default or caps at max |
| Empty dataset | Returns `items=[]`, `hasMore=false` |
| Exactly one page | Null cursor, `hasMore=false` |
| Next page exists | `hasMore=true`, valid cursor |
| Invalid/tampered/expired cursor | Rejected safely |
| Cross-tenant cursor | Never returns another tenant's data |
| Duplicate sort keys | Tie-breaker yields deterministic order |
| Data mutated between pages | Consistency behavior matches contract |
| Overly long text field | Bounded and flagged with truncation indicator |
| Total JSON exceeds byte budget | Items/fields trimmed before serialization; JSON remains valid |
| Tool result exceeds token budget | Page/chunk reduced or explicit partial result returned |
| Multiple tools in the same turn | Combined payload stays within total budget |
| Payload with PII/secrets | Sensitive fields absent from JSON |

Example test for server-side page size limits:

```java
@ParameterizedTest
@CsvSource({
        "-5, 10",
        "0, 10",
        "1, 1",
        "25, 25",
        "500, 25"
})
void shouldEnforcePageSizeLimit(int requested, int expected) {
    assertThat(customerSearchService.effectiveSize(requested))
            .isEqualTo(expected);
}
```

Example byte-budget check:

```java
String json = objectMapper.writeValueAsString(result);
int bytes = json.getBytes(StandardCharsets.UTF_8).length;

assertThat(bytes).isLessThanOrEqualTo(MAX_TOOL_RESULT_BYTES);
assertThat(objectMapper.readTree(json).isObject()).isTrue();
```

Beyond unit tests, measure actual token counts on target models using the corresponding tokenizer or usage metadata. Track p50/p95/p99 percentiles of tool result size and token counts to tune budgets against production data.

## 17. Bounded tool result design checklist

- [ ] Set a total budget for tool results within a conversation turn.
- [ ] Enforce server-side limits on item counts, field lengths, bytes, tokens, and duration.
- [ ] Use dedicated DTOs/projections; do not serialize internal entities.
- [ ] Apply limits directly in queries/repositories.
- [ ] Choose offset or cursor pagination based on dataset size and volatility.
- [ ] Keep cursors opaque, signed/expiring, and bound to tenant/filter/sort.
- [ ] Use top-K or aggregations when questions do not require every record.
- [ ] Split chunks along meaningful content boundaries.
- [ ] Explicitly flag `truncated`, its reason, and how to fetch the next portion.
- [ ] Never slice serialized JSON strings.
- [ ] Preserve metadata for units, timestamps, sources, and consistency.
- [ ] Re-verify authorization on every page/chunk.
- [ ] Limit page counts, call rounds, and total execution time.
- [ ] Test payload bytes, token usage, cursors, concurrency, and sensitive data.

## References

- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — ToolCallResultConverter API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/ToolCallResultConverter.html)
- [Spring AI 2.1 — DefaultToolCallResultConverter API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/DefaultToolCallResultConverter.html)
- [Spring Data — Scrolling and Keyset Filtering](https://docs.spring.io/spring-data/commons/reference/repositories/scrolling.html)
- [Spring Data JPA — Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)

A good tool result is not the one containing the most data. It is a result small enough for the model to process, clear enough to prevent misinterpretation, and informative enough to fetch more when needed. Bound data from the query through to the DTO, apply pagination or aggregation according to the goal, represent truncation transparently, and re-verify permissions on every data fetch.
