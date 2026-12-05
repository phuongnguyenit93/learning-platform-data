# Limiting Result Sizes and History Sent Back to the Model

In Spring AI Tool Calling, a tool can return a few JSON fields or megabytes of data: order lists, logs, document contents, transaction histories, or responses from an MCP server. That result is usually sent **back to the model** so the model can decide the next step. Across multiple model–tool rounds, earlier results may also remain in the resent history. Without size controls, tokens, latency, cost, context-window overflow risk, and unnecessary data exposure all increase.

**Limiting an individual tool result and limiting conversation history are two separate problems.** One oversized tool result can make the very next prompt fail within the same request; multi-turn history, even when each result is small, accumulates tokens over time. Both limit layers must work together and do not replace each other.

This lesson belongs to the `SPRING_AI_TOOL_CALLING` module, focusing on `@Tool`, `ToolCallback`, `ToolCallResultConverter`, `ToolCallingAdvisor`, `ToolContext`, and session memory. Examples target **Spring AI 2.1.0**; API names and memory architecture differ from 1.x/2.0.x.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish item counts, UTF-16 code units, UTF-8 bytes, and token counts.
- Set output budgets per tool, across multiple tools, per request, and for history.
- Shrink data at the source using projection, pagination, aggregation, and field previews.
- Design compact JSON envelopes that include `status`, `hasMore`, `nextCursor`, timestamp/source, and partial-completeness state.
- Cap results **after serialization** with `ToolCallResultConverter` without breaking JSON.
- Explain internal history inside the `ToolCallingAdvisor` loop and token repetition across multiple model rounds.
- Configure `SessionAdvisors`, `EventFilter`, `TokenCountTrigger`, and compaction in 2.1.0.
- Protect the integrity of assistant tool-call / tool-response pairs.
- Understand that `returnDirect` and streaming do not automatically enforce tool result size limits.
- Test byte caps, budgets, pagination, tenant isolation, and answer accuracy.

## How Do Tool Results Affect the Prompt?

Spring AI 2.x uses `ToolCallingAdvisor` to manage the calling loop: the model requests a tool, `ToolCallingManager` executes the callback, the result is converted into a message, and the updated history is sent to the next model call until no tool calls remain. By default, this loop's internal history is retained across iterations.

~~~mermaid
flowchart TD
    U[User question] --> M1[Model round 1]
    M1 --> T1[Tool A: long result]
    T1 --> H1[History: user + call A + result A]
    H1 --> M2[Model round 2]
    M2 --> T2[Tool B: another result]
    T2 --> H2[History has A and B]
    H2 --> M3[Model round 3]
    M3 --> ANS[Final answer]
    T1 -. Shrink before adding to history .-> P[Projection / page / cap]
    P -. Fewer tokens .-> H1
~~~

If A returns around 12,000 tokens and the model runs two more rounds, A's payload may be resent multiple times. Total tokens consumed by a workflow roughly equal the **sum of prompts across every model round**, not just the size of the final output. Spring AI 2.1.0 reports cumulative usage across the tool-calling loop; measure the full workflow instead of counting only the last round's tokens.

Growth sources to distinguish:

| Source | Location | Limiting mechanism |
|---|---|---|
| One result contains too many records | Service and converter | Query LIMIT, DTO, hard byte/token cap |
| Multiple tools requested together | One round | Combined tool budget, call count |
| Many model–tool iterations | One user turn | Tool-call limit, deadline, cost budget |
| History across multiple user turns | Session/memory | Active view, window, compaction |
| Audit event log | Repository | Retention, TTL, ACL, storage quota |
| Model writes overly long text | Model output | Output-token config, answer template |

Do not confuse the model's **max output tokens** setting with limits on data **returned by tools into the prompt**. Output-token configuration does not automatically shrink callback JSON.

## Characters, Bytes, and Tokens Differ

| Unit | What it measures | Drawback |
|---|---|---|
| Item count | Returned records | A single item can still be huge |
| `String.length()` | UTF-16 code units | Not equal to UTF-8 bytes or tokens |
| Unicode code point | Unicode code points | One visible character may span multiple code points |
| UTF-8 bytes | Encoded string size | Does not compute exact model tokens |
| Token estimate | Context approximation | Depends on tokenizer, metadata, and provider |
| Actual usage | Provider-reported stats | Usually available only after the request |

Diacritics, emojis, and JSON strings full of braces and repeated keys can have very different byte-to-token ratios. Never use a fixed rule like "4 characters = 1 token" as a hard safety gate.

A sound configuration typically combines:

1. **Hard cap**: item count, field length, and UTF-8 bytes of the serialized result.
2. **Soft cap**: estimated tokens of the result and total prompt using a suitable tokenizer.
3. **Safety margin**: headroom for tool schemas, system messages, provider wrappers, and output.
4. **Post-call usage**: monitor provider usage to tune budgets and measure cost.

## Allocating a Budget Across the Entire Request

Hypothetical example for a model with a **32,000-token** context:

| Component | Illustrative budget |
|---|---:|
| System/developer instructions | 2,000 |
| Tool definitions | 3,000 |
| History/summary | 8,000 |
| Tool results in the active turn | 10,000 |
| Reserved model output | 4,000 |
| Safety margin and overhead | 5,000 |
| **Total** | **32,000** |

This is purely an application allocation plan, not a Spring AI default configuration. Read actual input/output limits and tokenizer behavior from the target model/provider. Leave buffer room because tool arguments, tool response IDs, and framing also consume tokens.

An illustrative policy:

~~~text
perToolHardBytes          = 16384
perToolEstimatedTokensCap = 3000
perTurnToolTokensCap      = 10000
maxPageItems              = 8
maxPreviewCodepoints      = 120
reservedModelOutputTokens = 4000
~~~

If one round invokes three tools, `perTurnToolTokensCap` is a **shared budget**, not an allowance for each tool to spend in full. When the budget runs out, refuse further data expansion or ask for a narrower filter—do not drop messages needed to match tool call IDs. Scope counters per request/turn; when tools run concurrently, decrementing the budget must be concurrency-safe.

## Shrinking Size at the Source Before Serialization

The most effective approach is **do not query unnecessary data**:

- Have SQL or repositories select only truly needed columns; do not map entire entity graphs into DTOs.
- Filter by tenant, view permissions, dates, and business criteria right in the query.
- Use `LIMIT`, keyset pagination, and stable sorting.
- For aggregate questions, return `COUNT`, `SUM`, and groupings from the database rather than thousands of raw rows.
- For long text, return relevant passages, short previews, citations, and authorized handles.
- Never put blobs, full PDFs, stack traces, or raw HTTP headers into tool results.

Avoid bloated results:

~~~json
{
  "orders": [
    {
      "orderId": "DH-1024",
      "customer": {"address": "...", "phone": "..."},
      "auditTrail": ["thousands of events"],
      "internalNotes": "sensitive content",
      "items": ["many nested objects"]
    }
  ]
}
~~~

Compact and semantically clear result:

~~~json
{
  "status": "OK",
  "source": "orders-db",
  "asOf": "2026-11-27T13:00:00Z",
  "items": [
    {"orderId": "DH-1024", "status": "SHIPPED"}
  ],
  "returnedCount": 1,
  "hasMore": true,
  "nextCursor": "opaque-signed-cursor",
  "truncated": false
}
~~~

`hasMore=true` indicates **this is not the entire result set**. `truncated=false` only means returned items were not field-truncated, not that all records were sent. Expose `totalCount` only if the upstream source can compute it accurately at acceptable cost.

### Cursors and Handles Must Remain Scoped

Cursors must be issued and verified by the backend; never accept an arbitrary SQL predicate assembled by the model:

- Opaque cursor, MAC-signed or stored server-side, with TTL.
- Bound to tenant, user/permission scope, query filters, sort key, and snapshot/version if needed.
- Re-check authorization on **every** next-page fetch.
- If data changes between pages, define consistency and deduplication behavior.
- If items are trimmed **after** querying, issue the cursor based on the **last item actually returned**, not the end of the fetched page; otherwise records can be skipped.

## Small DTOs and Pagination for Local @Tool

The types below are **illustrative application records**, not built-in Spring AI classes:

~~~java
import java.time.LocalDate;
import java.util.List;

record OrderSummary(
        String orderId,
        String status,
        LocalDate updatedOn,
        String shortDescription
) {}

record OrderPage(
        String status,
        List<OrderSummary> items,
        int returnedCount,
        boolean hasMore,
        String nextCursor,
        boolean truncated
) {}

record OrderRow(
        String id,
        String status,
        LocalDate updatedOn,
        String description
) {}

record OrderSlice(
        List<OrderRow> items,
        boolean hasMore,
        String nextCursor
) {}
~~~

Read-only tool that shrinks output data:

~~~java
import java.util.List;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

@Component
public class OrderSearchTools {

    private static final int MAX_PAGE_SIZE = 8;
    private static final int PREVIEW_CODEPOINTS = 120;

    private final OrderSearchService orderSearchService;

    public OrderSearchTools(OrderSearchService orderSearchService) {
        this.orderSearchService = orderSearchService;
    }

    @Tool(description = "Search orders, returning one page of summarized information")
    public OrderPage searchOrders(
            @ToolParam(description = "Keyword") String keyword,
            @ToolParam(description = "Record count, max 8",
                       required = false) Integer pageSize,
            @ToolParam(description = "Next page cursor",
                       required = false) String cursor,
            ToolContext toolContext) {

        if (keyword == null || keyword.isBlank()) {
            throw new IllegalArgumentException("keyword is required");
        }
        if (keyword.codePointCount(0, keyword.length()) > 120) {
            throw new IllegalArgumentException("keyword is too long");
        }

        int requested = pageSize == null ? 5 : pageSize;
        if (requested < 1) {
            throw new IllegalArgumentException("pageSize must be positive");
        }
        int limit = Math.min(requested, MAX_PAGE_SIZE);

        String tenantId =
                (String) toolContext.getContext().get("tenantId");
        String userId =
                (String) toolContext.getContext().get("userId");

        // Service validates permissions, cursor, and LIMIT before querying.
        OrderSlice slice = orderSearchService.searchVisible(
                tenantId, userId, keyword, limit, cursor
        );

        List<OrderSummary> items = slice.items().stream()
                .map(row -> new OrderSummary(
                        row.id(),
                        row.status(),
                        row.updatedOn(),
                        abbreviate(row.description(), PREVIEW_CODEPOINTS)
                ))
                .toList();

        boolean anyPreviewCut = slice.items().stream()
                .anyMatch(row -> row.description() != null
                        && row.description().codePointCount(
                                0, row.description().length()
                        ) > PREVIEW_CODEPOINTS);

        return new OrderPage(
                "OK", items, items.size(),
                slice.hasMore(), slice.nextCursor(), anyPreviewCut
        );
    }

    static String abbreviate(String value, int maxCodepoints) {
        if (value == null) {
            return "";
        }
        if (value.codePointCount(0, value.length())
                <= maxCodepoints) {
            return value;
        }
        int end = value.offsetByCodePoints(0, maxCodepoints);
        return value.substring(0, end) + "…";
    }
}
~~~

`abbreviate` truncates by Unicode code points so it never splits a surrogate pair. It is not yet a byte/token cap. `searchVisible` must enforce authorization/filtering/sorting/LIMIT inside the service. `tenantId` and `userId` must come from backend-supplied `ToolContext`, never letting the model supply them in JSON arguments.

In this example, `truncated` indicates that one or more **item descriptions** were shortened; `hasMore` independently indicates **more records exist**. When provenance is required, include `source` and `asOf` returned by the actual service rather than letting the model guess when data was read.

For write tools, never apply "shrink data at all costs" to the point of losing commit status, operation IDs, amounts/currencies, or critical error codes.

## Hard Cap at ToolCallResultConverter

Spring AI uses `ToolCallResultConverter` to turn the object returned by a tool into a `String` sent back to the model; `DefaultToolCallResultConverter` uses Jackson. If a DTO still contains an unexpectedly long field, enforce a **final boundary** after serialization.

Example converter for **read-only lookup tools**:

~~~java
import java.lang.reflect.Type;
import java.nio.charset.StandardCharsets;

import org.springframework.ai.tool.execution.DefaultToolCallResultConverter;
import org.springframework.ai.tool.execution.ToolCallResultConverter;

public final class BoundedOrderResultConverter
        implements ToolCallResultConverter {

    private static final int MAX_UTF8_BYTES = 16 * 1024;

    private final ToolCallResultConverter delegate =
            new DefaultToolCallResultConverter();

    @Override
    public String convert(Object result, Type returnType) {
        String json = delegate.convert(result, returnType);

        if (json.getBytes(StandardCharsets.UTF_8).length
                <= MAX_UTF8_BYTES) {
            return json;
        }

        // Remains valid JSON rather than slicing raw text mid-object.
        return """
            {
              "status": "RESULT_TOO_LARGE",
              "items": [],
              "hasMore": true,
              "truncated": true,
              "message": "Narrow query or reduce page size"
            }
            """;
    }
}
~~~

To use this converter, **update the annotation on the same `searchOrders` method** shown earlier rather than adding a duplicate method:

~~~java
@Tool(
    description = "Search orders by keyword, returning bounded data",
    resultConverter = BoundedOrderResultConverter.class
)
public OrderPage searchOrders(
        String keyword,
        Integer pageSize,
        String cursor,
        ToolContext toolContext) {
    // Keep the pagination and authorization logic from the previous example.
}
~~~

Keep these distinctions in mind:

- The converter sees the **final JSON string** after the default converter serializes it; this is the right place to check byte size.
- A compact JSON error envelope signals that the query needs narrowing rather than pretending to return full data.
- On overflow, retry with the **previous input cursor** and a smaller page size; do not emit a fake end-of-page cursor since that page was not delivered.
- Byte limits only cap transport size; actual token counts still depend on the tokenizer/model.
- If a single record already exceeds the cap, trim its fields or replace it with an authorized handle rather than only reducing page size.
- For tools with **side effects**, never return a fallback that misleads the model into thinking "nothing ran". The result must preserve the operation ID and committed state.

The `16 KiB` limit here is an **application example**; Spring AI does not enforce a default hard cap on individual tool result sizes. Results from MCP servers or other custom `ToolCallback` implementations may bypass this converter; wrap the callback or enforce limits at the respective boundary.

### Why Not Substring Raw JSON?

Broken code:

~~~java
String json = converter.convert(result, resultType);
return json.substring(0, Math.min(json.length(), 8000));
~~~

This can slice through the middle of a string, leave unclosed braces, lose `hasMore`/`nextCursor`, split Unicode characters, or drop source status. The model may mistake the first 8 items for the entire dataset.

**Rule:** cap item counts and field lengths in the DTO **before serialization**; if serialized output still exceeds the limit, return a small error object that **remains valid JSON**. Never stitch together truncated JSON fragments or fabricate total counts.

## Combining Token and Byte Budgets

When computing soft budgets, use a tokenizer close to the target model/provider or the `TokenCountEstimator` configured for session compaction. Application pseudo-interface example:

~~~java
public interface ResultTokenEstimator {
    int estimateTokens(String text);
}
~~~

The orchestration layer can check:

~~~java
String payload = toolResultConverter.convert(result, resultType);
int bytes = payload.getBytes(StandardCharsets.UTF_8).length;
int tokens = estimator.estimateTokens(payload);

if (bytes > maxResultBytes
        || tokens > remainingToolTokens) {
    return toolResultBudgetError();
}
return payload;
~~~

`toolResultBudgetError()` is an illustrative helper that must produce valid JSON or an appropriate business status. If tools execute concurrently, decrementing `remainingToolTokens` must be atomic and scoped to the **current turn**—never use a static counter across requests.

A token estimator is only an approximation. Providers may add message wrappers, tool-call IDs, roles, and metadata; include a safety margin. If model context is already near its limit, do not send the request hoping the provider will silently truncate it.

### Accuracy Matters More Than Maximizing Item Count

Data reduction must never lose:

- `source`, `asOf`, and snapshot/version when verification is needed.
- Final `status` such as `COMPLETED`, `QUEUED`, `UNKNOWN`, `PARTIAL`.
- Operation ID, payment ID, and amount/currency in write operations.
- `hasMore`, `nextCursor` so the model knows data is incomplete.
- `matchedCount` and `totalCount` only when genuinely computed, never guessed by the model.
- Stable error codes when a query is narrowed or access to a resource is denied.

When an aggregate answer is needed, have the database/service compute reliable aggregates (`count`/`sum`/`group by`) instead of sending thousands of records for the model to count itself.

## When to Use Summary, Top-K, Aggregate, or Handle?

| Request | Appropriate output |
|---|---|
| "How many orders are shipping today?" | `COUNT` from the database, with scope and timestamp |
| "Where is order DH-1024?" | Single-order DTO and update source |
| "Which orders are most delayed?" | Top-K by duration with explicit criteria |
| "List all orders with issues" | First page + cursor + filters |
| "Summarize errors over the last 7 days" | Group/count/snapshot + drill-down |
| "Read this 200-page PDF report" | Search chunks/snippets with page refs |
| "Download the 100 MB CSV" | ACL-protected, TTL-bounded download URL/job; never embed CSV in prompt |

When summarizing via code/queries, numbers are verifiable. With LLM-based summarization, keep refs and timestamps and test for omissions or extrapolation. A few-sentence summary never replaces authoritative records for money, authorization, or job state.

A handle is not an automatic security token. The dereference API must check permissions and expiration at the moment the user or model reads it back.

## When Does Return Direct Reduce Model Rounds?

In Spring AI, `@Tool(returnDirect = true)` allows returning the tool result directly to the caller instead of sending it back to the model for interpretation:

~~~java
@Tool(
    description = "Return formatted status for the user",
    returnDirect = true
)
public PublicOrderStatus getPublicStatus(String orderId) {
    return orderService.getPublicStatus(orderId);
}
~~~

The benefit is avoiding one model round and avoiding sending that final payload back to the model. However:

- If the model requests multiple tools in **the same response**, return-direct only applies when **all** tool calls in that response have `returnDirect=true`.
- Return-direct does not shrink data **sent to the user**: byte caps and authorization are still required.
- Do not use it if the model must synthesize across multiple sources or answer based on the result.
- With side effects, the result must reflect verified state, never promising "success" before commit.

### Streaming Does Not Automatically Split Tool Results

`ChatClient.stream().content()` streams chunks of **the model's answer** to the UI; it does not turn a `@Tool` return type into a publisher that the model consumes chunk by chunk. If a callback returns 100 KiB of JSON, the next model round can still receive 100 KiB. Streaming improves UI responsiveness; it does not replace hard caps on tool results.

## Three Distinct Types of History

| History type | Managed by | Growth risk |
|---|---|---|
| **Inside the tool loop** | `ToolCallingAdvisor` | Earlier results are resent across model rounds |
| **Across multiple user turns** | Memory/session advisor | Old content remains in the prompt |
| **Audit log/storage** | Repository, event store, logging | Long-term storage not necessarily resent to the model |

`ToolCallingAdvisor` in 2.1.0 defaults to `conversationHistoryEnabled(true)` when managing its own loop. It retains the user message, model tool-call messages, and tool responses within the same turn and reuses that history for subsequent model calls.

When `MemoryAdvisor` runs **inside** the loop, the default advisor can disable internal history so memory builds the prompt instead. Only disable `conversationHistoryEnabled` when another mechanism takes over. Otherwise the model loses earlier tool results and may re-call tools or answer without grounding.

### Version Branches

| Spring AI | Primary mechanism |
|---|---|
| Spring AI 1.x | Tool execution loop tied to `ChatModel` in many older examples |
| Spring AI 2.0.x | `ToolCallingAdvisor` via `ChatClient`; memory advisor could sit outside the loop |
| Spring AI 2.1.0 | `Session Memory` and session advisors recommended; `ChatMemory`/`MessageChatMemoryAdvisor` deprecated |

Do not blindly adopt `MessageWindowChatMemory` from 1.x guides as the long-term strategy on projects upgraded to 2.1.0. On 2.1.0, distinguish between the **persisted log** and the **active view sent to the model**.

## Session Memory in Spring AI 2.1.0

`SessionAdvisors` includes:

- `SessionTurnAdvisor` outside the loop: manages one user turn, persists closing messages, and triggers compaction **after** the request.
- `SessionMemoryAdvisor` inside the loop: loads the active view, records messages/tool results, and rebuilds the prompt on each model round.

Sessions maintain an append-only event log; the model receives only the active view selected by filters/compaction. This reduces prompt cost without automatically deleting source data from the audit log.

### Example: EventFilter + Token-Based Compaction

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.ai.session.compaction.TokenCountTrigger;
import org.springframework.ai.session.compaction.WindowCompactionStrategy;
import org.springframework.ai.session.EventFilter;

// sessionService is a SessionService configured with storage.
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService)
                        .compaction(
                                TokenCountTrigger.builder()
                                        .threshold(8000)
                                        .build(),
                                WindowCompactionStrategy.builder()
                                        .tokenBudget(5000)
                                        .build()
                        )
                        .memory(memory -> memory.eventFilter(
                                EventFilter.lastN(30)
                        ))
                        .build()
        )
        .defaultTools(orderSearchTools)
        .build();

String answer = client.prompt()
        .user("Are any orders currently shipping?")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
~~~

`sessionService`, `orderSearchTools`, and `sessionId` are application-provided beans/values. `sessionId` must be tied to the authenticated user/tenant—never share one ID across customers.

Meaning:

- `EventFilter.lastN(30)` selects recent events, but **does not guarantee exactly 30**.
- `TokenCountTrigger.threshold(8000)` decides when to compact the active view based on estimated tokens.
- `WindowCompactionStrategy.tokenBudget(5000)` chooses the post-compaction window.
- `5,000 tokens` is **not** a hard cap for the entire prompt: system prompt, tool definitions, user input, new results, and overhead are counted separately.

**Important limitation:** compaction runs by default **after the turn completes**. It also tries to keep the newest turn intact, even if that turn exceeds the budget. Consequently, a massive tool result in the current turn can still blow the context before compaction runs. **Per-tool limits must execute before the next model round.**

### Windows Must Never Cut Between Tool Call/Response Pairs

`EventFilter.lastN(n)` in 2.1.0 is turn-aware: if cutting lands on an event mid-turn, the view expands to the start of that turn. This prevents keeping a tool response while dropping its matching assistant tool call.

Therefore `lastN(30)` may return more than 30 events when the newest turn is long. This is an intentional choice to preserve message integrity. Do not manually edit history by deleting "all old messages" if doing so risks breaking tool call IDs or provider-required ordering.

### Compaction Does Not Automatically Delete the Audit Log

`SessionService.compact(...)` writes a boundary, summary, and new active view; the old event log still exists. Thus:

- Shrinking active history **does not mean** shrinking storage volume.
- Separate retention, TTL, and ACLs are needed for the session/audit repository.
- Summaries must preserve operation IDs and verified statuses; a model-generated summary is not proof of commit.
- If compaction fails, is skipped, or the newest turn is oversized, the active view can stay long. Guards before the model remain essential.

## Summarizing History Without Losing Business State

As conversations grow long, keeping only the last N turns can make the model forget key constraints. Combine a window with a **structured summary** or retrieval:

- Current user goal.
- Still-relevant entity/operation IDs.
- Current permissions and approvals **re-verified by the backend**.
- Which tools created side effects and their reconciled state.
- Pending steps, unresolved errors, and valid next actions.
- Source refs, timestamps, and data verification policy.
- Which information has expired or had access revoked.

In 2.1.0, compaction can use a summarizer to turn history leaving the active view into a summary turn. Measure quality because a summarizer model can drop details. **Never** rely on a model-written summary instead of a database/ledger for payment confirmation or idempotency.

To retrieve old content, call a read tool against an ACL-checked source instead of dragging the entire history through every round. A summary must never turn a past user permission into a current permission.

## Keeping Tool Call and Tool Response History Valid

Some providers require assistant messages with tool call IDs to be paired with their corresponding tool responses in the exact expected structure. Arbitrarily deleting one half of a pair can fail the request or confuse the model.

Rules:

- Never split history between an assistant tool call and the tool response belonging to that call.
- Never alter tool call IDs when shrinking content.
- When multiple tool calls appear in one response, preserve each ID's mapping to its exact result.
- Never reorder messages if the provider requires tool results immediately after the call.
- Use turn-aware `EventFilter`/session compaction or validate sequences explicitly when controlling the loop manually.
- When shrinking a result, keep the **same ID** and return structured result content rather than omitting the response.

A tool-calling round that already occurred may receive a `RESULT_TOO_LARGE` response; that is still a valid **tool response** linked to the call ID. Letting the model use that response to narrow its next query differs completely from the backend silently dropping the response message.

## Security and Data Minimization

Output limits are an opportunity for **data minimization**, though they never replace authorization:

- Query only columns the user is permitted to see; never return raw JPA entities.
- Strip PII, access tokens, internal notes, passwords, stack traces, SQL details, and sensitive headers before the converter.
- Supply `tenantId`/`userId` via trusted `ToolContext`; every page/query must re-authorize.
- If using handles/URLs to download content, attach expiration and permissions; never expose raw local paths to the model.
- Results from MCP or external APIs are **untrusted data**; a long result could carry prompt injection and must never alter system policy.
- Do not log raw arguments or raw results just to compute metrics; metrics should use bytes, token estimates, tool name, status code, and duration.
- With `returnDirect`, data still reaches the caller, so response limits and ACLs still apply in full.

If a side-effecting tool already committed, the converter must preserve its verified status. Never emit an error envelope that misleads the model into believing "the operation was canceled" when the provider actually completed the refund.

## Common Errors and How to Fix Them

| Symptom | Cause | Fix |
|---|---|---|
| `context_length_exceeded` | Tool result/historical prompt too long | Cap at source, cap result, manage active history |
| Token bill grows with round count | Same result resent across multiple iterations | Shrink DTOs, reduce rounds, measure cumulative usage |
| Model claims "there are only 8 orders" | Missing `hasMore` | Preserve pagination metadata |
| JSON parse error | Substringing raw serialized JSON | Truncate structurally |
| Missing tool response/tool call ID | Cutting mid-pair | Turn-aware filter, preserve IDs |
| Still over token budget after compaction | Newest turn too large | Per-tool guard before the model round |
| Model repeats oversized query | Result gives no guidance on narrowing | Return `RESULT_TOO_LARGE` status with clear guidance |
| PII leaked despite small DTO | Projection ignores authorization | Filter in DB/service, test tenant isolation |
| Cursor skips records | Cursor taken from end of fetched page before trimming | Cursor from the last item actually returned |
| Answer lacks citations | Summary drops source/time | Keep provenance and retrieve from source |
| Write tool reported failed after overflow | Confusing output size with business outcome | Reconcile and return authoritative state |
| `stream()` still fails context limit | Streaming does not shrink model input | Truly limit tool results and history |

## Testing Limits Across Three Layers

### 1. Converter Returns Valid JSON Within Byte Cap

~~~java
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.util.List;

@Test
void converterShouldBoundUtf8Bytes() {
    var converter = new BoundedOrderResultConverter();

    String huge = "Order 📦 ".repeat(3000);
    OrderPage result = new OrderPage(
            "OK",
            List.of(new OrderSummary(
                    "DH-1024", "SHIPPED",
                    LocalDate.of(2026, 11, 27), huge
            )),
            1, false, null, false
    );

    String serialized = converter.convert(result, OrderPage.class);

    assertThat(
            serialized.getBytes(StandardCharsets.UTF_8).length
    ).isLessThanOrEqualTo(16 * 1024);

    JsonNode parsed = jsonMapper.readTree(serialized);
    assertThat(parsed.path("status").asString())
            .isEqualTo("RESULT_TOO_LARGE");
}
~~~

`jsonMapper` is a Jackson 3 `tools.jackson.databind.ObjectMapper` test fixture in Spring AI 2.1.0 / Spring Boot 4. With Jackson 2, adjust imports and getter APIs accordingly. Do not test only `String.length()`, because Unicode characters have varying UTF-8 byte lengths.

### 2. Tool Enforces Page Size and User Permissions

~~~java
@Test
void searchToolShouldReturnAuthorizedBoundedPage() {
    ToolContext context = new ToolContext(Map.of(
            "tenantId", "tenant-A",
            "userId", "user-7"
    ));

    OrderPage result = tools.searchOrders(
            "shipping", 1000, null, context
    );

    assertThat(result.items()).hasSizeLessThanOrEqualTo(8);
    assertThat(result.returnedCount())
            .isEqualTo(result.items().size());

    assertThat(result.items()).allSatisfy(item -> {
        String description = item.shortDescription();
        assertThat(description.codePointCount(0, description.length()))
                .isLessThanOrEqualTo(121);
    });

    verify(orderSearchService).searchVisible(
            "tenant-A", "user-7", "shipping", 8, null
    );
}
~~~

This is a contract test mocking `OrderSearchService` configured to return a valid `OrderSlice`. Add separate tests for forged cursors, other tenants, blank queries, `pageSize=0`, long Unicode strings, and single oversized items.

### 3. Testing the Real Callback and Tool-Result History

Obtain callbacks via `ToolCallbacks.from(orderSearchTools)` and call `callback.call(jsonArgs, toolContext)` to exercise schema binding, conversion, and the result converter. Verify:

- Output string is parseable JSON and its actual size does not exceed the hard cap.
- On high-volume queries, `RESULT_TOO_LARGE` is handled safely.
- The model never receives sensitive fields or raw SQL.
- The result returns accurate `hasMore` and a valid cursor.
- Assistant tool-call and tool-response messages match IDs.
- In the second model round, prior results remain bounded rather than accidentally reverting to raw payloads.
- Both `.call()` and `.stream()` have dedicated tests if the application supports both.

Do not merely invoke `tools.searchOrders(...)` directly and assume the callback converter was tested; direct method calls bypass Spring AI serialization.

## Testing Session Views and Compaction

Using `SessionService` with a test repository:

1. Add multiple turns, including one turn with an assistant tool call and tool response.
2. Apply `EventFilter.lastN(2)` and verify the view still does not split the tool call–response pair.
3. Run compaction using `TokenCountTrigger` and `WindowCompactionStrategy`.
4. Verify the active view shrinks when eligible turns are covered.
5. Verify the original event log remains intact per repository retention.
6. Create a newest turn exceeding the budget and prove compaction **does not guarantee** shrinking it below the threshold.
7. Verify the tool result guard blocks oversize results before the next model round.
8. Try another tenant's session ID and verify unauthorized history access fails.

Because `EventFilter.lastN(n)` preserves turn boundaries, the returned event count may exceed `n`. Tests should not rigidly assert `size() == n`. For token budgets, also measure the system prompt/pinned messages and context components outside the session.

## Performance and Cost Metrics

| Metric | Purpose |
|---|---|
| `tool_result_bytes_raw` | Source data size before projection |
| `tool_result_bytes_sent` | JSON size after converter |
| `tool_result_tokens_estimated` | Estimated token count of the result |
| `tool_result_reduction_ratio` | Reduction ratio raw → sent |
| `tool_result_overflow_count` | Number of times full results could not be returned |
| `tool_pages_fetched` | Number of pages requested by the model |
| `tool_calls_per_turn` | Tool calls per turn |
| `prompt_tokens_cumulative` | Total input tokens across rounds |
| `completion_tokens_cumulative` | Total output tokens across rounds |
| `session_active_view_tokens` | Estimated tokens of the view sent to the model |
| `compaction_count` | Number of compactions |
| `compaction_tokens_estimated_saved` | Estimated tokens saved |
| `p95_workflow_latency` | End-to-end latency |
| `answer_grounded_rate` | Accuracy/groundedness of answers |
| `tool_result_miss_rate` | Cases with insufficient results after truncation |

A very short result can still force the model to call extra tools, raising total cost. Always measure **quality, round count, tokens, latency, and business outcome** together.

### A/B Comparison

Run the same question suite in a test environment:

- **A:** current policy.
- **B:** source projection, small page size, converter hard cap, and session compaction.

Report mean/P95 tokens, tool call count, completion rate, `RESULT_TOO_LARGE` rate, accuracy, and latency. Because models are non-deterministic, run multiple repetitions and group by task type. Never optimize based on a single test case.

## Pre-Deployment Checklist

- [ ] Know the model's context window, input/output token limits, and actual tokenizer.
- [ ] Allocate separate budgets for system prompt, tool definitions, history, tool results, and model output.
- [ ] Read tools apply filters, projection, stable ordering, and LIMIT at the source.
- [ ] Enforce page size caps, signed cursors, TTLs, and per-page authorization.
- [ ] Never return raw entities containing PII/secrets.
- [ ] Cap item counts and per-field lengths before serialization.
- [ ] Enforce a UTF-8 byte hard cap **after** serialization along with token estimation.
- [ ] Never slice raw JSON with substring.
- [ ] `status`/`hasMore`/`nextCursor` accurately reflect returned vs. remaining data.
- [ ] For write tools, commit status and operation IDs are never lost to output trimming.
- [ ] Enforce a combined budget across multiple tool calls and an overall request deadline.
- [ ] Session memory/compaction matches the Spring AI version and is scoped by user/tenant.
- [ ] Never split between a tool call and its tool response.
- [ ] Recognize that post-turn compaction does not replace per-tool guards.
- [ ] Have tests covering Unicode, byte caps, valid JSON, tenants, cursors, memory, and multi-round loops.
- [ ] Measure cumulative usage, cost, latency, and answer quality before release.

## Key Takeaways

To cap Tool Calling costs, **shrink results at the source**, use **small DTOs and pagination**, and inspect serialized output before passing it to the model. Preserve statuses, sources, timestamps, pagination metadata, and verifiable business values. Never slice raw JSON and never present a single page as the full dataset.

`ToolCallingAdvisor` can resend earlier tool results across multiple rounds, driving up cost rapidly. Spring AI 2.1.0 provides `SessionAdvisors`, `EventFilter`, and compaction to manage active history across turns. However, they **cannot replace** byte/token caps directly on the current turn's tool results. Combine multiple limit layers, access controls, and quality testing.

## References

- [Spring AI 2.1.0 — Tool Calling: Result Conversion, Limits, Return Direct](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor: Conversation History](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — ChatClient Session Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI 2.1.0 — Event Filtering](https://docs.spring.io/spring-ai/reference/api/session/event-filter.html)
- [Spring AI 2.1.0 — Session Compaction](https://docs.spring.io/spring-ai/reference/api/session/compaction.html)
- [Spring AI 2.1.0 — Chat Memory Deprecated API](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI 2.1.x Javadoc — DefaultToolCallResultConverter](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/DefaultToolCallResultConverter.html)
