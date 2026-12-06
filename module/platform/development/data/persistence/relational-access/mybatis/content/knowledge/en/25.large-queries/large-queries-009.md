# Keeping Connections and Transactions Open During Streaming Reads

Streaming data reads only work while the underlying resources serving the read remain alive: `ResultSet`, statement, `SqlSession`, and connection. When using a transactional JDBC cursor, the transaction must also remain active for the entire duration the driver needs to continue fetching rows.

With MyBatis-Spring, a classic mistake is returning a `Cursor` from a `@Transactional` method and then starting to iterate over it in the caller. The transaction and session may already have completed before the first row is read. The right design is to consume the cursor inside the boundary that owns the session/transaction, or open that boundary inside the task that actually writes the output.

## 1. Resource chain of a streaming read

```mermaid
flowchart TD
    A[Read/export task] --> B[Spring transaction if needed]
    B --> C[SqlSession managed by MyBatis-Spring]
    C --> D[JDBC Connection]
    D --> E[Statement]
    E --> F[ResultSet]
    F --> G[Cursor or ResultHandler callback]
    G --> H[Data consumer]
```

A cursor does not preload the entire list so it can be used independently after the JDBC infrastructure closes. It is a result-consumption handle bound to open resources.

Time spent processing each row is also part of the time those resources stay occupied. If the consumer stalls for long periods between rows, the connection may stay held while waiting.

## 2. Comparing returning List vs. returning Cursor

| Return type | When required data is available | Relationship to session after method returns |
|---|---|---|
| `List<T>` | MyBatis has built the result list before returning | Flat data is already materialized and usable afterward; still account for lazy loading if present |
| `Cursor<T>` | Many rows may remain unread/unmapped | Must keep resources alive for subsequent reads |
| Method using `ResultHandler` | Callback runs while mapper is processing | Synchronous consumption completes before mapper returns |

`Cursor` avoids holding a big list, but shifts responsibility for consumption lifetime onto the user. Keeping a cursor object in a variable does not automatically extend the connection's lifetime.

## 3. Cursor mapper for a flat result

Mapper:

```java
package com.example.export.persistence;

import com.example.export.model.ExportRow;
import org.apache.ibatis.cursor.Cursor;

public interface ProductExportMapper {
    Cursor<ExportRow> scanActive();
}
```

DTO:

```java
package com.example.export.model;

public class ExportRow {
    private Long id;
    private String name;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}
```

Illustrative XML for a schema with a boolean column:

```xml
<mapper namespace="com.example.export.persistence.ProductExportMapper">
    <resultMap id="exportRowMap"
               type="com.example.export.model.ExportRow">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
    </resultMap>

    <select id="scanActive"
            resultMap="exportRowMap"
            resultSetType="FORWARD_ONLY"
            fetchSize="500"
            useCache="false">
        SELECT id, name
        FROM product
        WHERE active = TRUE
        ORDER BY id ASC
    </select>
</mapper>
```

The `FORWARD_ONLY` and fetch size options are part of the read configuration; they do not by themselves guarantee every driver fetches in streaming fashion. Verify cursor mode, auto-commit, and specific driver parameters for the project.

## 4. Anti-pattern: transaction ends before the cursor is consumed

```java
@org.springframework.stereotype.Service
public class IncorrectExportService {
    private final ProductExportMapper mapper;

    public IncorrectExportService(ProductExportMapper mapper) {
        this.mapper = mapper;
    }

    @org.springframework.transaction.annotation.Transactional(readOnly = true)
    public org.apache.ibatis.cursor.Cursor<ExportRow> openRows() {
        return mapper.scanActive();
    }
}
```

Caller:

```java
try (org.apache.ibatis.cursor.Cursor<ExportRow> rows = service.openRows()) {
    for (ExportRow row : rows) {
        process(row);
    }
}
```

When `openRows()` is invoked through a proxy and owns the outermost transaction, the transaction/session completes before the proxy returns the cursor to the caller. By the time the loop starts, the cursor may already be closed or lack a valid connection.

If the method happens to join an enclosing live transaction, the snippet might work along one call path. Yet the API hides its resource-scope requirement, causing it to break when invoked from another call path.

Even outside a Spring transaction, calling a cursor mapper via `SqlSessionTemplate` does not keep the session open for the caller after the mapper returns. The template typically releases the call's short-lived session, taking the session-managed cursor with it. Hence, removing the annotation is not a fix.

## 5. Proper pattern: consume inside the transactional service

```java
@org.springframework.stereotype.Service
public class ProductExportService {
    private final ProductExportMapper mapper;

    public ProductExportService(ProductExportMapper mapper) {
        this.mapper = mapper;
    }

    @org.springframework.transaction.annotation.Transactional(readOnly = true)
    public long consume(java.util.function.Consumer<ExportRow> sink)
            throws java.io.IOException {
        long count = 0;

        try (org.apache.ibatis.cursor.Cursor<ExportRow> rows =
                 mapper.scanActive()) {
            for (ExportRow row : rows) {
                sink.accept(row);
                count++;
            }
        }

        return count;
    }
}
```

In this example, the entire loop executes within the transactional method body. `try-with-resources` closes the cursor whether traversal finishes, exits on an exception, or encounters another error.

`Cursor.close()` declares `IOException` in its contract, so the example declares that exception. If the application translates errors into another exception, preserve the original cause and appropriate transaction policy.

The transaction annotation must take real effect: the service must be a Spring bean invoked via proxy. Self-invocation like `this.consume(...)` under standard proxy behavior does not create a new transaction boundary.

Do not call `commit()`, `rollback()`, or `close()` on `SqlSessionTemplate` to support a cursor. MyBatis-Spring manages session lifecycle, while application code closes the cursor it consumes.

## 6. Closing a cursor does not necessarily return the connection immediately

When the cursor closes, result-reading resources are released according to cursor/executor mechanics. Statement closure also depends on statement and session management paths.

If the Spring transaction is still alive, the connection bound to the transaction generally stays held until the transaction finishes. Therefore:

```text
Closing the cursor
    does not mean
Immediately committing/rolling back the transaction and returning the connection
```

Avoid having a transactional service finish reading a cursor and then continue running lengthy non-database work. When possible, move non-transactional work outside that boundary once the required data has been processed per contract.

Similarly, never return a connection to the pool via `connection.close()` while the transaction manager still owns it.

## 7. Transaction and driver configuration must align

Some drivers only use batched cursors/fetches under specific conditions, such as auto-commit disabled or dedicated connection parameters. Other drivers may buffer everything even though the Java API returns a cursor.

Items to verify on the target system:

| Configuration | Verification question |
|---|---|
| Fetch size | Does the driver honor the value, and how? |
| ResultSet type | Is it suited for unidirectional traversal? |
| Auto-commit | Does it permit the desired cursor mode? |
| Transaction | Does it keep resources alive across fetches? |
| Driver options | Are dedicated cursor/server-side fetch flags required? |
| Results with LOBs | Do large data fields have separate read lifecycles? |

`@Transactional(readOnly=true)` expresses a transaction attribute, not a JDBC streaming toggle. Nor should you set `autoCommit=false` everywhere while neglecting who completes the transaction.

Test both memory usage and fetch behavior on sufficiently large data. Checking only the `Cursor` return type does not prove memory usage.

## 8. Web streaming responses: open the transaction inside the execution callback

A controller may return a streaming callback for the web framework to run later. If the controller opens a transaction and returns a callback, the controller's transaction does not automatically extend until the callback executes, especially when the callback runs on another thread.

With Spring MVC, organize it along these lines:

```java
@org.springframework.web.bind.annotation.RestController
public class ProductExportController {
    private final ProductTextExportService exportService;

    public ProductExportController(ProductTextExportService exportService) {
        this.exportService = exportService;
    }

    @org.springframework.web.bind.annotation.GetMapping(
        value = "/products/ids",
        produces = "text/plain"
    )
    public org.springframework.web.servlet.mvc.method.annotation
            .StreamingResponseBody exportIds() {
        return output -> exportService.writeIds(output);
    }
}
```

The service is invoked through its proxy **inside the callback**:

```java
@org.springframework.stereotype.Service
public class ProductTextExportService {
    private final ProductExportMapper mapper;

    public ProductTextExportService(ProductExportMapper mapper) {
        this.mapper = mapper;
    }

    @org.springframework.transaction.annotation.Transactional(
        readOnly = true,
        rollbackFor = java.io.IOException.class
    )
    public void writeIds(java.io.OutputStream output)
            throws java.io.IOException {
        var writer = new java.io.BufferedWriter(
            new java.io.OutputStreamWriter(
                output, java.nio.charset.StandardCharsets.UTF_8
            )
        );

        try (org.apache.ibatis.cursor.Cursor<ExportRow> rows =
                 mapper.scanActive()) {
            for (ExportRow row : rows) {
                writer.write(Long.toString(row.getId()));
                writer.newLine();
            }
            writer.flush();
        }
    }
}
```

The example outputs one ID per line and is not a general-purpose CSV writer. The writer does not close the stream supplied by the web layer; output stream ownership must follow the web framework's contract. The cursor is closed inside the service.

The transaction is created on the thread actually calling `writeIds`, rather than expecting a controller transaction to carry over. If the application has multiple transaction managers, specify the appropriate manager on the service.

## 9. Slow consumers create long transactions

When each row is written to a slow client, the flow can look like:

```text
Read a slice of data
    -> wait for output write
    -> read more
    -> wait for output again
```

Meanwhile, the connection and transaction may remain held. An export that runs in 10 seconds locally can stretch to many minutes when the client reads slowly or the network stalls.

Consequences to consider:

- Connection pool stays occupied for a long time.
- Read transactions or snapshots remain open for a long time.
- The database may have to retain row versions or other resources under its isolation mechanism.
- Idle or network timeouts may close resources before the task completes.

Not all read-only transactions block writers equally; behavior depends on the database and isolation level. However, read-only does not mean zero resource consumption.

An unbounded queue between DB and client merely shifts the problem into memory. To decouple speeds on both sides, use a bounded buffer or generate an export artifact independently of the HTTP connection.

## 10. Avoid waiting on coordination while holding a connection when possible

If the system needs to limit concurrent export tasks, perform admission control before opening the read transaction.

Example structure:

```text
Non-transactional coordinator
  -> acquire/check export concurrency slot
  -> call transactional service to read and consume cursor
  -> release concurrency slot
```

If a semaphore or wait queue is placed inside an already-started transactional method, the task can tie up transaction resources just waiting for permission to proceed. Even with lazy connection acquisition setups where actual checkout timing differs, keeping explicit boundaries remains much easier to reason about.

Do not grow the pool indefinitely to absorb slow streaming reads. Evaluate database connection limits, active task counts, and per-task connection hold times together.

## 11. Distinguish types of timeouts

| Timeout type | Primarily limits what? |
|---|---|
| Pool connection acquisition wait | Time spent waiting for an available connection |
| Statement/query timeout | SQL execution duration per JDBC/driver support |
| Transaction timeout | Transaction time limit per manager and resource enforcement |
| Driver socket/read timeout | Waiting on network communication with the database |
| Web/output timeout | Processing or response write duration per web infrastructure |
| DB idle-in-transaction timeout | Idle intervals inside a transaction per DB policy |

One timeout does not replace all the others. For instance, a connection acquisition timeout does not bound a cursor that already acquired a connection and reads for many minutes.

Nor should you assume a transaction timeout creates a background timer capable of interrupting arbitrary code waiting on a sink. Timeout enforcement and statement cancellation depend on the transaction manager, driver, and execution/fetch timing.

When configuring timeouts, identify which layer must stop the task and test the cleanup path after a timeout fires.

## 12. Client cancellation or sink errors: close resources and record partial state

If the client disconnects, writing output can throw `IOException`. The exception must propagate per contract so the task stops reading and `try-with-resources` closes the cursor.

Do not swallow output errors and keep scanning the entire database when no receiver remains. That wastes connections and CPU while producing no useful result.

JDBC rollback does not retract bytes already sent over HTTP or written to a file. A streaming task may have produced partial output before failing. The system needs clear success/failure states, and if retries are supported, a defined way to avoid duplicates or handle partial output.

For tasks requiring a complete, re-downloadable result, writing to a temporary file and publishing only upon completion may fit better than wiring DB directly to HTTP. That is an export architecture choice rather than a property unique to Cursor.

## 13. Avoid secondary queries on a streaming connection unless verified

Inside the loop:

```java
for (ExportRow row : rows) {
    Detail detail = detailMapper.findByProductId(row.getId());
    process(row, detail);
}
```

the secondary mapper may share the same session/connection holding the open result set. Some streaming modes forbid executing another statement while the previous result is unconsumed; other setups may buffer extra data or alter execution behavior.

In addition, this pattern causes N+1 queries and greatly extends transaction duration.

Consider projections containing all needed data, batched queries, or a keyset-based read workflow. Do not open a raw session mid-loop simply to dodge driver restrictions without designing transactions and caching: a raw session could still share Spring's connection or unexpectedly start an independent transaction.

## 14. Batching to shorten transaction duration

When a single long transaction is unacceptable, you can read by keyset:

```text
Transaction 1: fetch up to 500 rows after key K0, process, finish
Transaction 2: fetch up to 500 rows after key K1, process, finish
...
```

Each fetch can return a small `List` and release the connection before downstream processing, depending on design. The tradeoff is that batches no longer share a single snapshot automatically.

Define:

- Stable key/ordering for continuation.
- Whether new data arriving during export should be included.
- How updates or deletes between batches are handled.
- Which checkpoint is persisted after the sink acknowledges.
- Whether a batch can be replayed without producing duplicate output.

A high-watermark max ID captured at the start can help bound newly inserted rows in certain models, yet does not freeze updates or deletes to older rows. If a consistent snapshot is needed, pick a mechanism meeting that requirement rather than just batching.

## 15. How does ResultHandler differ in lifecycle?

With `ResultHandler`, the synchronous callback runs inside the mapper call, so the session serving the call stays alive while the callback processes. This contrasts with returning a cursor and consuming it after the mapper returns.

Even so, a handler still needs proper driver/configuration settings to avoid full buffering. If the callback is slow, the connection is likewise held longer. If the callback dispatches work asynchronously by pushing context to another thread, it loses the synchronous consumption contract and transactions do not propagate automatically.

Both APIs therefore demand the same questions: who owns the resources, who consumes the data, and at what exact point is all reading finished?

## 16. Testing lifecycle, not just returned data

Scenarios to verify:

| Test case | What to observe |
|---|---|
| Full cursor traversal in service | Complete data and resources released after completion |
| Early stop or exception inside loop | Cursor closes without leaking connections unexpectedly |
| Returning cursor outside transaction | Reproduces the lifecycle violation rather than relying on an accidental enclosing call |
| Intentionally slow sink | Connection hold time, pool behavior, and timeouts behave as expected |
| Client cancels output | Task stops reading and cleans up promptly |
| Driver in target configuration | Memory/fetch behavior matches streaming goals |
| Concurrent exports | Admission limits and resources meet design constraints |

Monitor active connections, transaction duration, and resource close traces in integration tests. A mocked mapper returning a fake cursor does not prove the driver holds and releases resources properly.

Streaming reads avoid holding all data in memory by extending a live resource chain over the consumption window. Good design keeps that chain within an explicit scope, provides exit paths for completion, cancellation, and errors, and bounds how slow consumers impact connections and transactions.