# Resource limits at the Database layer: Bounding resources to mitigate injection and DoS

## 1. What are resource limits at the database layer?

**Resource limits** are the enforcement of **verifiable budgets** on the work a single request, transaction, user, or tenant may consume at the database layer. Budgets can be measured in execution time, lock wait time, concurrent connections, rows scanned/returned, sort/hash memory, temporary disk, network bytes transferred, query frequency, or total cost of a task.

Resource limits matter because a request can be **syntactically valid, fully parameterized, and free of SQL injection** yet still overload the database: unindexed searches, huge sorts, multi-table JOINs, nested aggregations, indefinite lock waits, or exporting millions of records. Conversely, when an application suffers from SQL/NoSQL injection, these limits can **reduce the disruption** caused by a manipulated query, though they do not fix the underlying injection flaw.

This lesson belongs to the **Database layer** chapter of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. The module explores injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with defenses via parameterization, output encoding, testing, and context-aware controls.

> **Goal:** Every data-access path must have **work limits suited to business needs**, enforced across multiple layers, handling over-budget conditions safely, and never allowing request data to raise those limits itself.

### 1.1. After this lesson, you can

1. Distinguish **security correctness** (right permissions, right parameters) from **resource safety** (work stays within budget).
2. Identify exhaustible resources: CPU, RAM, I/O, temporary disk, locks, connections, network, and queue slots.
3. Apply **statement timeout, lock timeout, transaction/idle timeout**, understanding what each limit actually measures.
4. Bound **page size, rows, query shape, sort fields, aggregation depth**, and per-tenant workloads.
5. Design **connection pools, backpressure, admission control, cancellation, and deadlines** for the exact context.
6. Know engine-specific limits in PostgreSQL, MySQL/MariaDB, SQL Server, and MongoDB.
7. Combine **parameterization, query allowlists, least privilege, authorization**, and resource limits.
8. Write budget tests, monitor telemetry, and respond to resource-heavy query incidents.

## 2. From input to database: where are resource boundaries?

~~~mermaid
flowchart TD
    A["Untrusted client / batch / queue input"] --> B["API parse, schema, auth, and quotas"]
    B --> C["Query builder / ORM / parameterization"]
    C --> D["Connection-pool admission"]
    D --> E["Database execution: planner, locks, CPU, RAM, I/O"]
    E --> F["Rows/bytes returned + serialization"]
    F --> G["Response / object storage / downstream job"]
    B -. "Page size, filter, sort, tenant" .-> H["Resource budget policy"]
    H --> D
    H --> E
    H --> F
    E -. "Timeout / quota / DB overload" .-> X["Controlled rejection, cancellation, telemetry"]
~~~

Security analysis must ask questions at **every step**:

| Boundary | What an attacker can influence | Required limits |
| --- | --- | --- |
| HTTP/queue | Request rate, filter/ID sizes, jobs | Rate, bytes, input schema, queue depth. |
| Query construction | Columns, operators, joins, wildcards, sorts | Parameter binding, allowlisted query shapes. |
| Application pool | How much work competes for connections | Pool size, acquire timeout, per-tenant concurrency. |
| DB execution | Scans, sorts, hashes, locks, aggregations | Statement timeouts, indexes, work memory, workload policies. |
| Transaction | How long locks/connections are held | Transaction duration, lock timeout, idle transaction timeout. |
| Result handling | How many rows/bytes/objects are materialized | LIMIT/pagination, cursor/stream caps, response bytes. |
| Background jobs | How much data a job exports and how long it runs | Per-job quotas, cancellation, retries, checkpoints. |

### 2.1. A SQL statement is not a uniform unit of cost

~~~sql
SELECT id FROM orders WHERE id = $1;
~~~

and

~~~sql
SELECT *
FROM orders
ORDER BY created_at DESC;
~~~

are both `SELECT` statements, yet their costs can differ vastly depending on indexes, data volume, cardinality, caching, and execution plans. Counting **statements** alone is insufficient for resource budgeting.

### 2.2. Legitimate workloads can also cause DoS

An authorized reporting feature can still overload the system if a request asks for too many months of data or too many grouping dimensions. Risk stems from **query cost control**, without necessarily involving an injection payload.

### 2.3. Where should limits be enforced?

Effective limits must be enforced at **the authority controlling that resource**: the DB engine enforces query/lock timers, pools enforce connection concurrency, APIs enforce page sizes and authorization, gateways rate-limit requests, and workers enforce job deadlines. Never rely solely on frontend UIs to enforce limits; clients can call APIs directly.

## 3. Distinguishing DoS, SQL injection, and broken authorization

All three problem classes can coexist, yet **do not replace one another**.

| Flaw type | Example | Primary defense |
| --- | --- | --- |
| SQL injection | Concatenating client text into `WHERE`/`ORDER BY` syntax | Parameterization, allowlisted identifiers/query shapes. |
| NoSQL/operator injection | Letting clients supply arbitrary query operators | Typed query construction, operator allowlists. |
| Resource-heavy query DoS | Overly broad filters, huge sorts, heavy aggregations | Resource budgets, indexes, limits, quotas. |
| Authorization bypass | User reads another tenant via well-formed ID | Actor/tenant/resource checks in queries/services. |
| Overly broad data exfiltration | API exports entire table with wrong rights | Least privilege, row-level policies, export quotas. |
| Lock starvation | Long-open transaction holding locks | Lock/transaction/idle limits, short transactions. |

### 3.1. Why do statement timeouts not stop SQL injection?

If an attacker can alter the SQL statement, a query executing **within 10 ms** can still read or modify unauthorized data. Time limits help availability, yet **do not protect confidentiality/integrity** against fast queries.

### 3.2. Why does parameterization not stop all DoS?

A leading-wildcard `LIKE`, an `ORDER BY` on an unindexed column, or a valid aggregation can burn CPU/I/O even when all values are properly bound. **Query shapes, selected data, and budgets** must still be bounded.

### 3.3. Why are database roles alone insufficient?

A role with `SELECT` on a table can still read too many rows if the app permits arbitrary filters. DB privileges must pair with actor/tenant authorization, schemas, and query policies.

## 4. Resource types to manage

### 4.1. CPU and execution time

Common CPU-heavy operations: sorting, hash aggregation, regex matching, JSON path evaluation, procedural functions, large expression evaluations, or plans repeated many times. **Statement execution time limits** interrupt over-budget queries, though not every engine shares identical semantics.

### 4.2. I/O and buffer caches

Large sequential scans consume disk I/O, evict other data from caches, and raise system-wide latency. Limiting returned rows does not necessarily prevent large scans; **query plans and indexes** are an integral part of the budget.

### 4.3. Memory and temporary disk

Sort/hash/group operations consume RAM and then spill to temporary files. A valid query can exceed RAM budgets or fill temporary disks. Configure memory/temp-space accurately per DB engine; avoid setting per-query memory too high because **concurrency multiplies total consumption**.

### 4.4. Connections and worker slots

A pool of 100 connections does not mean the server has enough CPU for 100 heavy queries concurrently. Excessive connections also consume server memory/processes and lock resources. Use **pool quotas, queuing/backpressure, and request concurrency controls**.

### 4.5. Locks and transaction state

A fast statement can **wait on locks for a long time**; an idle transaction can hold locks/snapshots causing bloat and blocking other workers. Statement timeouts, lock timeouts, and idle transaction timeouts address **different cases**, never substituting for one another.

### 4.6. Response/network/object materialization

The database might finish a query quickly while the app loads too many rows, serializes JSON, exhausts RAM, or saturates the network. Query execution limits do not automatically bound **response bytes** or transmission times to slow clients.

## 5. Set budgets by workload instead of one global number

An ID-lookup API, a paginated list API, and an export job require **different budget profiles**.

| Workload | Illustrative budget | Observations |
| --- | --- | --- |
| Lookup by indexed ID | Short timeout, max 1 row | Low latency target; still authorize by tenant. |
| Paginated list | Page size cap 1–50, sort allowlist | Query plan/index matches filters. |
| Search/filter | Condition count, search text length, time budget | Full-text search or index instead of `LIKE '%...%'` where appropriate. |
| Batch update | Max records/job, transaction chunks | Idempotency and lock duration. |
| Aggregation report | Bounded date range, dimensions, job CPU | Can run offline/on replica/dedicated warehouse. |
| Export | Size/row/byte caps, async job quotas | Never stream unboundedly on request threads. |

*Numbers are design illustrations only, not universal caps.* Choose them after measuring workloads, hardware, tenant distributions, and SLAs, checking **worst-case and concurrency** rather than average queries alone.

### 5.1. Define budgets per actor/tenant

Per-request limits alone do not stop a user from firing thousands of requests right below the cap. Enforce per-actor/tenant **rates, concurrency, total rows/bytes/jobs**, and overall service query caps.

### 5.2. Never let clients raise their own budgets

JSON fields like `"timeoutMs": 600000` or `"limit": 1000000` must never become the new DB statement timeout/result cap. Clients may express a *requested preference*, yet the server must **clamp or reject** per defined policy. Watch especially for limit 0, negative, or null, avoiding silently treating them as "unlimited".

### 5.3. Accountable exceptions

An admin report may need a higher budget, yet **authenticated roles and permitted operations** must decide the budget, never an `isAdmin` body field. Monitor and bound privileged tasks too, as bugs or abuse can still happen.

## 6. Deadline propagation: the whole chain must share a clock

A request may flow:

~~~text
Client ──> Gateway ──> API ──> Pool queue ──> Database ──> API encode response
            3 s          2.5 s    0.3 s       1.5 s          0.5 s
~~~

**Budget illustration**, not an exact additive formula. If the gateway gives up after 3 seconds while the DB keeps executing for 20 seconds, CPU/connections stay tied up even after the client receives a timeout.

### 6.1. Milestones to define

- **Overall request deadline:** total workflow time.
- **Connection acquisition deadline:** max pool wait.
- **DB statement timeout:** max statement runtime per engine semantics.
- **Lock wait timeout:** max lock wait duration.
- **Transaction duration:** how long a transaction stays open/holds resources.
- **Streaming/response deadline:** bounds on writing responses, idle clients, and returned bytes.

### 6.2. Keep inner deadlines shorter than outer deadlines

If an API has 2 seconds remaining, never start a query budgeted at 30 seconds. Compute **remaining time** before acquiring connections and running DB work, reserving headroom for cleanup/response.

### 6.3. Cancellation must actually stop DB work

A client dropping its connection does not guarantee the DB halts the query. Drivers/pools must use **engine-supported cancellation mechanisms** and release connections in a clean state. An application-level `Promise.race` only picks whichever Promise settles first; it **does not necessarily stop a running query**.

### 6.4. Watch multi-layer timeouts

One query may time out at the DB, another at the driver, and pool acquisition before either. Logs must distinguish the **timeout source** to pinpoint real bottlenecks. Never raise every timeout just to mask database overload.

## 7. Statement timeout: bounding a single statement's time

### 7.1. Understand its scope

**Statement timeout** generally bounds the duration of one statement or operation on the DB engine, depending on how the engine measures time. It does not automatically bound:

- Total number of statements in one request;
- Time the app waits on the pool prior to querying;
- Time spent encoding/transmitting responses post-query;
- Total rows an API reads across multiple queries;
- A job retrying the same costly query repeatedly.

### 7.2. Use connection/session/transaction timeouts safely

If a pool reuses one connection across tenants, letting one request run `SET SESSION ...` to bump timeouts can **leak to the next request** unless reset. Prefer **per-statement or per-transaction** scopes, or defaults owned by roles/pools; test how drivers/pools return connections and transaction states on error.

### 7.3. Deadlines are not success criteria

A timed-out query must return a controlled error, never turning the error into "record not found" or an empty list that drives faulty authorization decisions. For search features, partial results may be permissible if the protocol explicitly defines them and incomplete results never drive authorization choices.

### 7.4. Cancellation cost

An engine may take time to receive cancel signals and roll back, particularly for complex operations or transactions. Timeouts **do not guarantee zero CPU the exact instant the clock expires**. Global quotas, concurrency caps, and monitoring remain necessary.

## 8. Lock timeouts and transaction timeouts differ from statement timeouts

### 8.1. Lock timeout

**Lock timeout** bounds how long a statement waits for a specific lock (semantics vary by DB). It shrinks queues of contending transactions. A query can burn heavy CPU without waiting on locks: lock timeouts **will not stop it**.

### 8.2. Idle-in-transaction timeout

An application may open a transaction, query or write data, and forget to commit/roll back while waiting on external network calls or async logic. Idle transactions hold locks/snapshots and block the system. DB engines may offer an **idle transaction timeout** to terminate sessions in that state.

### 8.3. Transaction deadlines and rollbacks

A workflow running multiple SQL statements in one transaction should have an **overall budget** to avoid holding resources too long. If any step fails, roll back properly and never leave connections in a transaction-failed state.

### 8.4. Avoid network calls while holding locks

Never hold a DB transaction/row lock while calling a slow HTTP API or waiting for user confirmation. Redesign around idempotent states, the outbox pattern, or separate steps where suitable. Shortening lock duration is usually far more effective than raising lock timeouts.

## 9. Result row limits do not equal database work limits

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = $1
ORDER BY created_at DESC
LIMIT 50;
~~~

`LIMIT 50` caps **returned rows**, yet does not guarantee the DB **reads only 50 rows**. Without an index matching `tenant_id` and `created_at`, the planner may have to read/sort huge numbers of rows to find the top 50.

### 9.1. Bounding result sets

Apply these rules:

- List APIs mandate pagination; `limit` has clear min/max bounds.
- Return only needed columns; avoid `SELECT *` on public lists.
- Define maximum response bytes and serialization budgets.
- For large exports, use async jobs, file/object stores, and quotas.
- Never let an ORM load all rows into RAM and paginate afterward.

### 9.2. Offset pagination can be very expensive

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = $1
ORDER BY created_at DESC, id DESC
LIMIT $2 OFFSET $3;
~~~

An `OFFSET 1000000` can force the DB to process/skip huge numbers of rows even for a 20-row page. **Offset caps** are a necessary resource control; for large datasets, consider **keyset pagination**.

### 9.3. Keyset pagination

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = $1
  AND (created_at, id) < ($2, $3)
ORDER BY created_at DESC, id DESC
LIMIT $4;
~~~

Here `($2,$3)` is a server-controlled/validated cursor across **two descending sort columns**, and `$4` is a clamped limit. Matching indexes can avoid skipping vast row counts. Ensure deterministic tie-breakers (e.g., `id`), validate cursor scope, and block using cursors to probe other tenants.

### 9.4. Count queries also need a budget

A list endpoint may run `COUNT(*)` over the same filter. Counting huge row sets burns I/O, especially with complex joins/filters. Consider **estimated counts**, policy-compliant caching, or omitting `totalCount` when unneeded, clearly noting estimates are not exact if business logic depends on them.

## 10. Query shape, indexes, and planner are part of resource limits

### 10.1. Never let clients choose arbitrary SQL structure

Fields like `sortBy`, `groupBy`, `join`, or `filterOperator` must never enter SQL text directly. They are **syntactic positions**, not ordinary SQL values bindable with placeholders in all cases.

~~~text
sortBy = "createdAt" -> server-selected created_at column
sortBy = "amount"    -> server-selected total_amount column
anything else        -> reject
~~~

Allowlisting query shapes cuts **SQL injection** while letting reviewers know which queries can be expensive.

### 10.2. Workload-appropriate indexes

Queries by `tenant_id` + `created_at` may need a matching composite index, yet adding indexes must weigh write costs, cardinality, selectivity, and actual execution plans. Never add indexes blindly and assume all queries become fast.

### 10.3. Planner estimates are not cost guarantees

`EXPLAIN` reveals plans and estimated rows/costs. Yet planner estimates depend on statistics and data distributions; they are **not hard execution budgets**. `EXPLAIN ANALYZE` actually executes the statement; use carefully in test environments and avoid running destructive DML/queries just to measure.

### 10.4. Parameterization and plan behavior

Prepared statements ensure **values are not interpreted as SQL syntax**. They do not guarantee an execution plan stays fast across all parameter distributions. Measure/observe **worst-case allowed values**, not just median parameters.

### 10.5. Bounded text filters

In-DB regexes, wildcards, and full-text searches can burn CPU. Cap filter lengths, pick proper search APIs/indexes, and disallow **arbitrary user regexes** without engine/resource policies. For untrusted patterns, inspect ReDoS/regex engine semantics inside the DB.

## 11. Connection pools are resource controls, not just performance tools

A connection pool can act as an **intentional bottleneck** preventing too many queries from running simultaneously, provided it pairs with queues/backpressure.

### 11.1. Pool size

Too small builds wait queues and latency; too large swamps the DB with sessions/queries/locks/working memory. Sizing must reflect **DB capacity and total service instance count**, not one application instance alone.

~~~text
10 app replicas × pool max 40
    = up to 400 client DB connections (excluding other workers)
~~~

This arithmetic illustrates config multiplication, **not a recommendation to use 400 connections**.

### 11.2. Pool acquisition timeout

Requests must never wait on a pool forever. When saturated, enforce **timeouts/fail-fast**, bounded queues, and **backpressure**. When the DB is overloaded, queuing unbounded requests usually worsens the outage.

### 11.3. Session state leakage across borrowers

If a request changes `search_path`, `role`, timeouts, transaction isolation, or tenant-specific settings on a session, it must **reset/roll back** before returning to the pool. Otherwise, the next request inherits unintended policies and state.

### 11.4. Do not hold connections while waiting on network/clients

Acquire connections as late as possible and release them as early as possible; never stream responses to slow clients while holding a DB connection open if architecture permits. When cursor streaming is required, enforce total byte/row/time limits and cleanup on client cancellation.

### 11.5. Per-tenant fairness

One tenant firing bursts of legitimate queries can monopolize a shared pool. Enforce concurrency semaphores/token buckets per tenant or workload class alongside global capacity limits. Never rely on IP-based rate limits alone when a tenant spans many IPs/service accounts.

## 12. Queries and transactions must have clear lifecycles

### 12.1. A single request should make bounded DB calls

A GraphQL/REST page can trigger N+1 queries: 1 list query + N per-row queries. `LIMIT 50` caps N only partially; nested relations multiply SQL calls. Use query batching/DataLoaders/joins appropriately and **cap total DB calls/request**.

### 12.2. Read vs. write pools

Some systems route heavy workloads to read replicas/reporting DBs. This reduces blast radius, yet requires checking **replication lag, consistency, failover, and data classification**. Replicas are not "infinite resource sinks".

### 12.3. Retries can multiply costs

If a query times out and the app immediately retries 5 times with the same parameters, CPU load spikes sharply. Enforce **retry budgets**, exponential backoff with jitter on appropriate errors, idempotency for writes, and never retry indefinitely when the root cause is an overly expensive query.

### 12.4. Scoped circuit breakers

Circuit breakers temporarily shed calls to failing dependencies, yet do not fix bad plans or SQL injection. Separate overload errors from syntax/authorization errors so security signals are never masked.

## 13. PostgreSQL: statement_timeout, lock_timeout, and per-transaction config

PostgreSQL offers several limit settings. When designing apps, distinguish **cluster, database, role, session, and transaction** scopes; prefer role-level defaults plus transaction-local `SET LOCAL` to avoid leaving stale state when connections return to the pool.

### 13.1. Statement timeout and lock timeout

~~~sql
BEGIN;

-- Limit for statements inside this transaction.
SET LOCAL statement_timeout = '750ms';

-- If an operation waits for locks too long, reject earlier.
SET LOCAL lock_timeout = '150ms';

SELECT id, created_at
FROM orders
WHERE tenant_id = $1
ORDER BY created_at DESC, id DESC
LIMIT 50;

COMMIT;
~~~

**This is PostgreSQL-style placeholder SQL**: `$1` must be supplied via a driver/prepared statement, never pasted literally in a SQL client and treated as bound. `SET LOCAL` applies inside the transaction; when the transaction ends, the local setting resets by scope.

### 13.2. Why set lock_timeout lower than statement_timeout?

If `statement_timeout` is 750 ms and waiting for a lock consumes that entire window, the query has zero budget left to execute once the lock clears. Setting a shorter `lock_timeout` helps separate **lock contention** from **expensive execution**.

Still, exact numbers depend on workloads and latency targets. **Never copy illustrative numbers into production without measuring.**

### 13.3. Role-level defaults

An administrator can configure defaults tailored to the application, e.g.:

~~~sql
-- Administrative config commands; require matching privileges.
ALTER ROLE api_reader SET statement_timeout = '2s';
ALTER ROLE api_reader SET lock_timeout = '250ms';
ALTER ROLE api_reader SET idle_in_transaction_session_timeout = '10s';
~~~

Do not apply the same short threshold to every role: migrations, reports, and maintenance need different profiles/budgets. Who holds permission to modify role/DB settings is itself a **security boundary**.

### 13.4. Idle transactions still matter even when running no SQL

`idle_in_transaction_session_timeout` targets sessions **sitting idle inside a transaction**, preventing long-held locks/snapshots. It is **not a total transaction timer**, nor does it replace statement timeouts. When the DB closes an idle-transaction connection, the pool must detect the dead connection and handle cleanup/retries per policy.

### 13.5. Temp space and memory limits

PostgreSQL has settings like `work_mem` and `temp_file_limit` per session/role:

- `work_mem` can be allocated by **multiple nodes in a single plan** across many concurrent queries; raising it casually risks RAM exhaustion.
- `temp_file_limit` bounds temporary files **per process/session for certain operations**, not a universal global disk quota; understand its scope and exceptions like explicit temporary tables.
- Indexes, query plans, query design, and global storage monitoring remain essential.

Never let clients directly pass `work_mem`, `temp_file_limit`, or worker counts to inflate their own budgets.

### 13.6. Result when a statement is canceled

A statement timeout triggers a cancellation error in PostgreSQL; inside a transaction, the error aborts the transaction until **rolled back**. Applications must never swallow the exception and keep reusing the connection as if nothing happened.

## 14. Python + psycopg: resources of a single DB request

Example using **psycopg 3** and PostgreSQL; the API endpoint assumes the actor is authenticated. `tenant_id` must come from trusted context, never arbitrarily from query strings.

~~~python
from datetime import datetime
import psycopg

MAX_PAGE_SIZE = 50
DEFAULT_PAGE_SIZE = 20

def validate_page_size(value) -> int:
    if type(value) is not int:
        raise ValueError("pageSize must be an integer")
    if not (1 <= value <= MAX_PAGE_SIZE):
        raise ValueError("pageSize out of range")
    return value

def list_orders(conn: psycopg.Connection, actor, page_size: int):
    size = validate_page_size(page_size)

    # actor.tenant_id must come from authentication context
    # and actor must be authorized to read that tenant's orders.
    tenant_id = actor.tenant_id

    with conn.transaction():
        # SET LOCAL prevents per-request timeouts from leaking to
        # another borrower of the connection pool.
        conn.execute("SET LOCAL statement_timeout = '750ms'")
        conn.execute("SET LOCAL lock_timeout = '150ms'")

        rows = conn.execute(
            """
            SELECT id, created_at, total_cents
            FROM orders
            WHERE tenant_id = %s
            ORDER BY created_at DESC, id DESC
            LIMIT %s
            """,
            (tenant_id, size)
        ).fetchall()

    # Never return out-of-contract fields such as payment tokens.
    return [
        {
            "id": row[0],
            "createdAt": row[1],
            "totalCents": row[2],
        }
        for row in rows
    ]
~~~

### 14.1. Safety points

- `LIMIT` is a **bound value** range-checked by the server.
- `tenant_id` is bound as a value, never concatenated into SQL syntax.
- `SET LOCAL` stays inside the transaction and does not let requests pick timeouts.
- Query fetches only required fields, avoiding `SELECT *`.
- When queries error, the context manager handles transactions per driver semantics; production also needs **error mapping, retry policies, and connection health checks**.
- `fetchall()` collects at most `size` rows from this query; that **does not prove the DB scanned only `size` rows**.

### 14.2. Limits omitted from the example

This snippet does not implement **HTTP byte caps, pool acquire timeouts, request deadlines, index checks, per-tenant concurrent request quotas, or pagination cursors**. Nor does it show `actor` construction; identity must come from auth middleware, not request bodies.

If an adapter supports multiple database dialects, placeholders differ; **never copy `%s` to another driver and fall back to string concatenation**.

### 14.3. Long transactions and lazy result consumption

With server-side cursors/streaming, iteration can hold transactions/connections open until consumption finishes. Enforce **max rows, max bytes, max elapsed time, and cleanup on cancellation**. For JSON APIs, reading one small page, closing the transaction, and then encoding the response is often safer.

### 14.4. Timeout errors differ from empty data

Never write:

~~~python
# DO NOT DO THIS:
# try: return query()
# except Exception: return []
~~~

A timeout or disconnect **does not mean** the user has zero orders. Distinguish errors so faulty business decisions are never made.

## 15. PostgreSQL: checking permissions and resource limits in the same query

A well-typed `tenant_id` controlled by the client can still reach a tenant the actor does not belong to. Enforce authorization in the **server data-access layer**, never relying on UIs.

### 15.1. Tenant-bounded query

~~~sql
SELECT id, total_cents
FROM orders
WHERE id = $1
  AND tenant_id = $2;
~~~

`$1` is a format-validated order ID from the request; `$2` is the tenant ID from **authenticated actor context**. Both values are bound; verify resource ownership/role in matching logic.

### 15.2. Row-Level Security (RLS)

PostgreSQL supports **Row-Level Security** on configured tables. RLS adds a DB-level boundary, yet check:

- Can the querying role bypass RLS or hit any exceptions?
- Do policies cover `SELECT`/`UPDATE`/`DELETE` and `WITH CHECK` for writes?
- Can session/transaction tenant identity be spoofed or leak across pools?
- How do migrations, service accounts, and job workers use different privileges?
- Does RLS align with business roles/hierarchies?

**RLS does not limit query CPU/I/O** and does not replace API authorization for all actions. When using a session GUC for tenant context, set it exclusively via trusted server code and tightly manage scope/resets.

### 15.3. Least-privilege DB roles

Separate **read-only APIs**, **write APIs**, **reporting**, and **migrations** where suitable. A user fetching a paginated list must not have `CREATE EXTENSION`, `COPY PROGRAM`, superuser privileges, or access to unneeded tables.

Least privilege shrinks impact if SQL injection exists, yet **does not make heavy queries fast**. Pair it with resource limits.

## 16. MySQL: max_execution_time and lock wait limits

MySQL has different limit mechanisms from PostgreSQL. Verify exact **version, storage engine, and statement class**.

### 16.1. MAX_EXECUTION_TIME for SELECT

In supported MySQL versions, an optimizer hint can apply:

~~~sql
SELECT /*+ MAX_EXECUTION_TIME(500) */
       id, created_at
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC
LIMIT ?;
~~~

Here `500` is an illustrative duration in **milliseconds**; values at `?` must be bound via the driver. **Do not treat this hint as a DB-wide timeout for all DML or transactions.** Scope depends on MySQL version, statement class, engine behavior, and optimizer support.

### 16.2. Session defaults

Some MySQL deployments configure `max_execution_time` for SELECTs; when setting session-level values, **reset them when returning connections to the pool**. Never raise thresholds from request inputs.

### 16.3. Lock waits differ from query runtime

MySQL/InnoDB has `innodb_lock_wait_timeout` governing **wait time on row locks**. Other locks such as metadata locks have separate settings. Just like PostgreSQL, **lock timeouts do not bound CPU time of a SELECT** and are not equivalent to transaction duration.

### 16.4. MariaDB is not identical to MySQL on every option

MariaDB provides mechanisms/system variables like `max_statement_time` depending on version; never copy MySQL `max_execution_time`/optimizer hints verbatim onto MariaDB without checking **dialect + version + documented semantics**.

### 16.5. Driver/client timeouts remain critical

Even with server query limits, drivers have socket/read timeouts, connect timeouts, and pool waits. They can throw **before or after** DB execution, requiring resource cleanup and avoiding unbounded retries.

## 17. Microsoft SQL Server: lock waits, command timeouts, and workload isolation

### 17.1. SET LOCK_TIMEOUT

In T-SQL, `SET LOCK_TIMEOUT` limits how long a statement **waits on a lock**:

~~~sql
-- 250 milliseconds; bounds lock waiting only.
SET LOCK_TIMEOUT 250;

SELECT TOP (50)
       OrderId, CreatedAt
FROM dbo.Orders
WHERE TenantId = @tenantId
ORDER BY CreatedAt DESC, OrderId DESC;
~~~

`@tenantId` must be passed via driver parameter. `TOP (50)` caps returned rows yet does not automatically bound rows scanned/sorted. **`LOCK_TIMEOUT` is not a statement CPU/runtime limit**, and session state must be managed across connection pools.

### 17.2. Client command timeout

.NET/SQL Server drivers commonly support `CommandTimeout`, e.g.:

~~~csharp
using Microsoft.Data.SqlClient;
using System.Data;

using var command = new SqlCommand(
    @"SELECT TOP (@maxRows) OrderId, CreatedAt
      FROM dbo.Orders
      WHERE TenantId = @tenantId
      ORDER BY CreatedAt DESC, OrderId DESC",
    connection);

command.CommandTimeout = 2; // seconds; budget illustration only

command.Parameters.Add("@tenantId", SqlDbType.NVarChar, 80)
                  .Value = trustedTenantId;
command.Parameters.Add("@maxRows", SqlDbType.Int)
                  .Value = validatedPageSize;

// Use ExecuteReaderAsync with an appropriate CancellationToken;
// never swallow errors or hold readers/connections when clients cancel.
~~~

`CommandTimeout` is a **client-driver contract**, not equivalent to a hard server CPU quota for the entire request. With async execution, pass cancellation and ensure readers/connections dispose/roll back cleanly.

### 17.3. Resource Governor and workload groups

Some SQL Server deployments offer **Resource Governor** or workload isolation features depending on version/edition. They help classify workloads and bound CPU/memory/concurrency per deployment policy, yet **do not replace query rewrites, indexes, or actor-based authorization**. Verify real feature availability on your edition before documenting it in architecture.

### 17.4. Plan regression

Plan caches, statistics, parameter distributions, and schema changes can turn previously fast queries slow. Track plan/latency regressions and bound per-workload resources; never treat every post-deploy `CommandTimeout` as an attack signal.

## 18. MongoDB: maxTimeMS, limits, and NoSQL query-shape allowlists

A MongoDB query can be costly due to collection scans, regex searches, sorts, or aggregations. Distinguish **MongoDB execution time**, **cursor reads**, **max returned rows**, and network/driver timeouts.

### 18.1. PyMongo example

~~~python
from pymongo.collection import Collection

MAX_PAGE_SIZE = 50

def list_orders(coll: Collection, tenant_id: str, page_size: int):
    if type(page_size) is not int or not (1 <= page_size <= MAX_PAGE_SIZE):
        raise ValueError("Invalid page size")

    # tenant_id must come from trusted actor/tenant context.
    query = {"tenantId": tenant_id, "status": "active"}
    projection = {"_id": 1, "createdAt": 1, "totalCents": 1}

    cursor = (
        coll.find(query, projection)
        .sort([("createdAt", -1), ("_id", -1)])
        .limit(page_size)
        .max_time_ms(500)
    )

    try:
        return list(cursor)
    finally:
        cursor.close()
~~~

### 18.2. Limits of maxTimeMS

`maxTimeMS` in MongoDB sets a server execution budget for an operation/cursor per DB server support, yet **does not necessarily halt every state instantaneously**, is not the total HTTP request deadline, and does not cap repeated app calls. `limit` reduces returned documents, yet an unindexed sort/filter can still scan many documents.

### 18.3. Never pass raw JSON filters as MongoDB queries

~~~python
# DO NOT DO THIS:
# query = request_body["filter"]
# coll.find(query)  # attacker can pick operators or fields
~~~

A request passing an arbitrary object into `find` can control operators outside business intent. Replace with a **typed filter DTO**, map `status`/`createdAfter`/sort keys via allowlists, and construct the query dictionary in server code. Add an independent tenant predicate and verify the actor.

### 18.4. Aggregation pipeline limits

For `aggregate`, bound stages, operators, grouped dimensions, scanned time ranges, output rows, and memory/disk-spill behavior. Never accept arbitrary pipelines from clients unless building a dedicated query engine with its own feature policies, authz, and resource quotas.

### 18.5. Shared cluster workloads

One heavy tenant can slow an entire cluster even if every operation finishes under 500 ms. Enforce **concurrency quotas, rate limits, indexes, proper read preferences, sharding strategies, and metrics**. Driver socket timeouts or `maxTimeMS` alone do not guarantee fairness.

## 19. ORMs/query builders: data binding and meaningful limits

ORMs reduce manual SQL writing yet do not automatically stop unbounded queries.

### 19.1. SQLAlchemy 2.x illustration

~~~python
from sqlalchemy import select

ALLOWED_SORTS = {
    "newest": ("created_at", "desc"),
    "oldest": ("created_at", "asc"),
}

def order_list(session, actor, sort_key, requested_limit):
    if sort_key not in ALLOWED_SORTS:
        raise ValueError("Unsupported sort")

    if type(requested_limit) is not int or not (1 <= requested_limit <= 50):
        raise ValueError("Invalid limit")

    # Example uses an application-defined mapped Order class.
    stmt = select(Order.id, Order.created_at).where(
        Order.tenant_id == actor.tenant_id
    )

    if sort_key == "newest":
        stmt = stmt.order_by(Order.created_at.desc(), Order.id.desc())
    else:
        stmt = stmt.order_by(Order.created_at.asc(), Order.id.asc())

    stmt = stmt.limit(requested_limit)
    return session.execute(stmt).all()
~~~

**This is pseudocode using SQLAlchemy 2.x**, requiring the `Order` model, `session`, and actor context from real code. The ORM builds query structure from **fixed choices**, handling values via its expression API. Never use `text(sort_key)` or string concatenation with user input to generate SQL fragments.

### 19.2. ORM pitfalls

- Lazy-loading N+1 patterns can generate far more queries than expected.
- `.all()` on an unlimited query can pull a huge collection into RAM.
- Eager loads/joins can cause huge fan-outs and duplicate rows.
- Raw SQL escape hatches in ORMs remain injectable.
- Long transaction/session lifetimes hold locks and connections.
- Filtering/sorting on unindexed attributes causes high latency despite clean-looking ORM code.

### 19.3. Guarding at the repository/service API

A repository like `getOrdersForActor(actor, filters, limit)` enforces invariants for **tenant scope + query shape + result cap**. Avoid letting controllers call `findAll(filtersFromClient)` with an arbitrary filter dictionary.

## 20. Memory, temp tables, sorts, and aggregation budgets

### 20.1. Why can a query returning 10 rows still be expensive?

~~~sql
SELECT category, COUNT(*) AS n
FROM events
WHERE tenant_id = $1
GROUP BY category
ORDER BY n DESC
LIMIT 10;
~~~

The database may have to read and aggregate **vast numbers of rows** before picking the top 10 categories. `LIMIT 10` does not guarantee doing only 10 units of work.

### 20.2. Bounding by business shape

For analytics endpoints, the server can enforce:

- Max date range of 7/30/90 days by workload class;
- Dimensions restricted to an allowlist;
- Max N metrics/aggregations;
- Pagination or quota-bounded async exports;
- Scans restricted by tenant or authorized scope;
- Indexes/materialized views/pre-aggregations matching traffic;
- Lower concurrent analytics job caps than simple lookups.

### 20.3. DB-specific limits

Some engines offer memory grants, sort/hash memory settings, temp-file limits, query workload groups, or spill monitoring. **Do not apply one universal "memory per query" setting across DBs** because scopes differ. For instance, PostgreSQL `work_mem` applies per plan node; setting it too high across concurrent sessions can exhaust RAM.

### 20.4. Total budgets must account for fan-out

If one request runs 20 SQL statements, each allocating 32 MB of work memory across 4 operators, total potential memory exceeds naive estimates. This is a **risk-estimation model**, not an exact formula for every plan. Monitor real allocations and concurrency.

## 21. Least privilege, RLS, and resource limits: complementary defenses

A role restricted to reading needed data without dangerous procedures limits injection **blast radius**. However:

- Read-only queries can cause DoS via scans, sorts, or locks.
- A role with `SELECT` on sensitive data can still leak data if application authorization fails.
- A DB-restricted role can still drive privileged backend services via forwarded input.
- RLS restricts tenant rows, yet does not cap CPU or network usage.
- Parameterized SQL stops data from becoming syntax, yet users can still submit costly search filters.

**Resource limits are a defense-in-depth layer** alongside **parameterization, authorization, role permissions, and data classification**. Never use them as an excuse to accept raw SQL text from clients.

## 22. Defending against multi-call abuse: quotas and admission control

A query capped at 500 ms can still overload the DB if 1,000 clients invoke it simultaneously. **Per-statement resource limits** must pair with aggregate policies.

### 22.1. Concurrency control

~~~text
Global DB concurrency budget
            |
    +-------+-------+
    |               |
Tenant A quota   Tenant B quota
    |               |
Search queue     Detail lookup queue
    |               |
Pool acquire with deadline
    |               |
DB statements with timeouts/limits
~~~

A single tenant can hold multiple access tokens/IPs; quotas should bind to **authenticated actor/tenant identity** per design, not source IP alone.

### 22.2. Token buckets and per-job budgets

Token buckets smooth average and burst request rates. For operations with varying costs, assign **cost units** by query type/page size/estimated work and deduct from budgets. If estimators miss, **hard caps at the database and worker** serve as backstops.

### 22.3. Fail-fast and overload responses

When queues fill or quotas exhaust, reject cleanly instead of queuing unboundedly. Return appropriate HTTP statuses/error codes and `Retry-After` headers when fitting; **never encourage clients to retry immediately** during overload.

### 22.4. Fairness and workload prioritization

Checkout/login lookups may need priority over ad hoc reports. Split pools/queues or workload classes where sensible, while preventing users from choosing higher priority via an unauthenticated `priority` field.

## 23. Case study: legitimate search API slowing the entire database

Suppose a SaaS exposes:

~~~http
GET /api/orders?search=abc&sort=createdAt&pageSize=100
~~~

The backend uses parameterized SQL, so **there is no SQL injection** in `search`. Yet the implementation might still:

1. Allow huge `pageSize` or treat 0 as "unlimited".
2. Use `ILIKE '%text%'` on an unindexed column.
3. Let users sort on any column.
4. Run an extra `COUNT(*)` for a very broad filter.
5. Allow huge OFFSETs.
6. Acquire a DB connection before calling another identity service.
7. Retry immediately upon driver timeout.

### 23.1. Identifying the risk

~~~text
Valid search text
   |
   v
Parameterized query yet large-scan plan
   |
   v
CPU + I/O spike, pool connections held
   |
   v
Normal lookup requests wait on connections
   |
   v
Cascading timeouts + retries => outage amplified
~~~

### 23.2. Defense strategy

- Clamp `pageSize` from 1 to 50; never treat any value as "unlimited".
- Restrict `sort` to allowlisted options backed by suitable indexes/plans.
- If arbitrary substring search is required, consider full-text/trigram indexes per DB and use case; never assume wildcard searches are "free".
- Bound date ranges, search text lengths, and filter complexity.
- Budget `COUNT(*)` or replace it as requirements permit.
- Use keyset pagination instead of huge offsets where ordering/snapshot semantics allow.
- Enforce DB statement/lock budgets, pool acquire timeouts, and per-tenant concurrency.
- Track query fingerprints, latency, rows examined/returned, and total DB calls.
- Enforce retry budgets, never retrying infinitely on queries timing out from sheer cost.

### 23.3. Success metrics

A solid fix does more than "query returns 200 in an isolated test"; it proves **P95/P99 latency, DB concurrency, temp disk, CPU, and timeout rates** stay within targets when multiple clients submit valid inputs near maximum limits.

### 23.4. Why is authorization still needed?

If `search` or `cursor` lets the backend query another tenant's orders, fast execution does not make it legitimate. The server must enforce **tenant predicates/authorization** alongside resource policies.

## 24. Case study: lock-waiting transactions and lock contention

An API updates order state inside a transaction:

~~~text
BEGIN
  SELECT/UPDATE order status
  call external payment API
  UPDATE invoice
COMMIT
~~~

If the external call slows down, the transaction holds row locks far too long; other requests wait, queues build, and pools exhaust.

### 24.1. The problem is not just statement_timeout

Each individual SQL statement may be fast, yet **the gap between them** inside the transaction stretches due to the external call. A statement timeout does not limit how long the application waits on the payment API while keeping the transaction open.

### 24.2. Better design

1. Authenticate requests, actors, and permissions prior to the transaction where possible, then recheck required invariants inside the transaction.
2. Avoid external network calls while holding database locks whenever feasible.
3. Use job states, outbox/events, and idempotency to coordinate work outside the transaction.
4. Keep transactions short and bound lock waits.
5. Set appropriate idle-transaction deadlines/monitoring.
6. If the transaction fails, roll back; never emit irreversible "success" emails/notifications before commit.
7. Verify race conditions and business consistency requirements.

### 24.3. Trade-offs to state clearly

Splitting a large transaction into multiple steps trades off **atomicity/consistency**. Design compensating actions or state machines intentionally, rather than splitting queries merely to reduce locks.

## 25. Case study: aggregation reports exceeding budget

A dashboard lets users choose:

~~~json
{
  "from": "2020-01-01",
  "to": "2026-11-30",
  "dimensions": ["tenant", "user", "product", "day", "region"],
  "export": true
}
~~~

The body can be completely valid, yet if all dimensions feed `GROUP BY` across years of events, **intermediate groups/rows** can explode.

### 25.1. Enforce via policy rather than timeouts alone

- Bound date ranges per workload class/actor authorization.
- Bound dimension count and allowed set, accounting for dimension cardinalities.
- Use pre-aggregations/materialized views where suitable.
- Cap rows/bytes and total jobs/tenant.
- Run heavy reports on dedicated workers/warehouses or read replicas per consistency contract.
- Set CPU/RAM/temp-disk limits at DB/worker layers if supported by the engine.
- Define timeouts/cancellation and backpressure.
- Log structured reason codes distinguishing "permission denied", "too expensive", and "DB error".

### 25.2. Why is a trailing LIMIT insufficient?

If the DB must group/sort tens of millions of events before picking 100 groups, **`LIMIT 100` does not shrink the upstream work performed**. Enforce query design/indexes/pre-aggregation and cap **the input range**.

### 25.3. Compute scope by authorized data

Even when a report includes a valid `tenant` dimension, the actor may view only authorized tenants. **Never let users widen scope by adding an optional field** that the service mistakes for administrative authority.

## 26. Failure behavior when hitting limits

A well-defended system handles timeouts/quotas as **expected operational cases**, not surprise exceptions triggering dangerous fallbacks.

| Situation | Desired behavior | Avoid |
| --- | --- | --- |
| Oversized page size | Reject or clamp per explicit API contract. | Silently treating 0 as unlimited. |
| Pool full | Fail fast or bounded wait, emit metric. | Unbounded queues holding requests forever. |
| Statement timeout | Cancel/roll back, return controlled error. | Catch-all returning "no data found". |
| Lock timeout | Roll back or budget-limited retry if safe. | Immediate tight-loop retries. |
| Client disconnect | Best-effort DB/worker cancellation, cleanup. | DB running unboundedly after 499/timeout. |
| Export exceeds quota | Halt job, report partial/failure per contract. | Raising caps because the job asked for more. |
| Temp disk/memory exhausted | Contain, alert, backpressure. | Blindly raising global RAM limits. |
| Transaction failed | Roll back, release healthy connection. | Returning failed-state connection to pool. |
| Authorization denied | Skip expensive query with zero side effects. | Relying on DB timeouts to hide permission errors. |
| Bad query plan | Alert/plan review/indexing work. | Raising timeouts globally across all requests. |

### 26.1. Meaningful error mapping

A DB timeout differs from "record nonexistent" and from "actor unauthorized". APIs should return contract-appropriate HTTP statuses (e.g., request timeout, service unavailable, or rate-limited) without exposing internal DB details.

### 26.2. Never leak SQL or PII in errors

Never return stack traces containing raw SQL, connection strings, literal values, secrets, or sensitive table names. Use **stable error codes** and correlation IDs. Internal logs require redaction and appropriate access controls.

### 26.3. Write operations and idempotency

If a client times out while a write committed, retrying can trigger double actions. Use scoped/expiring **idempotency keys** and matching transactional logic. Never treat a timeout as proof the DB rolled back without verifying outcome.

### 26.4. Never raise limits automatically after failure

An anti-pattern is "if a query times out at 1 second, rerun it with 10 seconds." When data sources are untrusted and query shape stays identical, this **amplifies DoS**. Retry only when justified, with backoff, budgets, and idempotent/controlled operations.

## 27. Observability: measuring what queries consume

Limits unmeasured are hard to verify. Observe metrics across layers:

### 27.1. API/worker metrics

- Request rate/tenant, accepted/rejected quotas, queue depth.
- Page sizes, filter complexity, export job counts.
- Total DB calls/request and output rows/bytes.
- Deadlines exceeded, client disconnects, and cancellation outcomes.
- Per-tenant concurrency and worker utilization.

### 27.2. Pool/driver metrics

- Active/idle connections, wait queue length, acquire duration.
- Connections timed out or closed due to broken state.
- Statements still running after request deadlines expire.
- Connection reset/rollback failures and retry counts.

### 27.3. Database metrics

- Query latency distributions and fingerprints/query digests.
- Rows examined/returned, plan changes, index usage.
- CPU, storage I/O, buffer/cache hits, and temporary files.
- Lock waits, deadlocks, long-running/idle transactions.
- Memory/temp-spill events and slow-query counts.
- Queries aborted due to statement/lock/resource limits.

### 27.4. Structured logging without sensitive data

~~~json
{
  "requestId": "req-db-009",
  "operation": "orders.list",
  "tenantScope": "authenticated",
  "decision": "reject",
  "reasonCode": "DB_STATEMENT_DEADLINE",
  "dbCalls": 1,
  "pageSize": 50,
  "elapsedMs": 762
}
~~~

This is an illustrative log; never put raw customer IDs, credentials, or SQL literals in logs by default. With multi-tenant metrics, avoid unbounded-cardinality labels or exposing tenant identifiers to unauthorized monitoring consumers.

### 27.5. Query fingerprints do not replace authorization

An identical query fingerprint can run fast for a small tenant and slowly for a large tenant. Inspect **distributions, indexes/plans, and cardinality**, not just overall averages.

## 28. Resource limits test matrix

Tests run in **authorized staging/lab environments** with bounded fixtures. Never intentionally induce DoS on production DBs to prove timeouts work.

| Category | Scenario | What must be proven |
| --- | --- | --- |
| Valid lookup | Read by indexed ID in right tenant | Query succeeds within budget. |
| Wrong tenant | ID exists in another tenant | Denied/no row leaked, zero side effects. |
| SQL injection input | Special chars in bind value | Does not alter SQL structure. |
| User-chosen sort | `sortBy` outside allowlist | Rejected before querying. |
| Negative/zero limit | `limit=-1` or `0` | Rejected, never treated as unlimited. |
| Oversized page | Requested limit > policy | Rejected/clamped per clear contract. |
| Large OFFSET | Offset past max | Rejected or routed to keyset workflow. |
| Missing pagination | List request lacks size | Uses small server default, not unlimited. |
| Bad search shape | Regex/wildcard exceeds policy | Rejected or routed via approved engine. |
| Query planner shift | Missing index or changed stats | Latency/cost regression detected. |
| Statement exceeds time | Bounded slow lab query | DB/driver returns timeout, clean connection cleanup. |
| Lock wait | Another lab worker holds lock with deadline | Exceeding lock limit cancels/rolls back. |
| Idle transaction | Transaction left idle past budget | Timed out or cleaned up per policy. |
| Pool exhaustion | Concurrent requests exceed slots | Bounded queue/acquire timeout, no memory blowup. |
| Tenant fairness | Tenant A sends many valid requests | Tenant B retains capacity per policy. |
| N+1 queries | Page has nested relations | Total DB calls/request remain within budget. |
| Row explosion | Large JOIN/eager-load fan-out | Response rows/bytes/work bounded. |
| Aggregation | Dimensions/range exceed policy | Rejected or quota-bounded async job. |
| Export | Output bytes exceed limit | Job halts/applies partial policy, cleans up. |
| Client cancellation | Disconnect mid-query/stream | Best-effort cancel and resource release. |
| Timeout in transaction | Statement errors inside transaction | Rollback, no session leak. |
| Session leakage | One request sets different timeout/role | Next request inherits nothing out of policy. |
| Driver vs. DB timeout | Driver cancels before server deadline | Distinguish error source and cancel behavior. |
| Retry behavior | DB overload/lock timeout | Bounded retries + backoff, no thundering herd. |
| Write uncertainty | Timeout near commit | Idempotency prevents double action. |
| RLS/least privilege | Query under API role | Only permitted rows/actions. |
| Stored job | Input from queue/DB reprocessed | Worker revalidates resource budget and authz. |
| Monitoring | Timeout/quota fires | Reason code, metrics, traces leak no secrets. |
| Resource cap update | Deploy new config/driver version | Tests confirm semantics have not drifted. |

### 28.1. Assertions must observe DB-side effects

An HTTP `504` response does not prove the DB stopped executing. Tests must observe **active queries/sessions, transaction state, rollbacks, and DB writes**, not status codes alone.

### 28.2. Positive tests also matter

An overly tight timeout can fail legitimate clients, trigger retries, and **increase load**. Test with representative datasets, hot/cold caches, and expected peaks, especially for queries whose cardinality varies by tenant.

### 28.3. Measure under concurrency

Single-query timings do not represent the database under load. Test with bounded concurrency and hard stops, watching pool waits, DB CPU, and lock waits. Halt immediately if resources approach unsafe thresholds in the lab.

## 29. Unit test example for application budget policy

In Python, isolate **budget policy** into a pure function testable without a live DB.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class QueryBudget:
    limit: int
    statement_timeout_ms: int
    pool_wait_ms: int

READ_MAX_LIMIT = 50
READ_TIMEOUT_MS = 750
POOL_WAIT_MS = 250

def read_budget(requested_limit: int, actor) -> QueryBudget:
    # Actor must come from trusted authentication middleware.
    if not actor.can_read_orders:
        raise PermissionError("Not allowed")

    if type(requested_limit) is not int or not (
        1 <= requested_limit <= READ_MAX_LIMIT
    ):
        raise ValueError("Invalid page size")

    return QueryBudget(
        limit=requested_limit,
        statement_timeout_ms=READ_TIMEOUT_MS,
        pool_wait_ms=POOL_WAIT_MS,
    )
~~~

Test:

~~~python
from types import SimpleNamespace

authorized = SimpleNamespace(can_read_orders=True)
unauthorized = SimpleNamespace(can_read_orders=False)

def test_budget_for_allowed_request():
    b = read_budget(20, authorized)
    assert b.limit == 20
    assert b.statement_timeout_ms == 750

def test_reject_unlimited_or_negative():
    for value in (0, -1, 100000, None, True, "50"):
        try:
            read_budget(value, authorized)
        except ValueError:
            pass
        else:
            raise AssertionError("Expected page-size rejection")

def test_reject_actor_without_permission():
    try:
        read_budget(20, unauthorized)
    except PermissionError:
        pass
    else:
        raise AssertionError("Expected permission denial")
~~~

### 29.1. Policy tests differ from DB enforcement tests

Pure functions verify **the server chooses budgets per policy**, not that the driver/DB enforces timeouts. Integration tests must check `SET LOCAL`/per-statement hints, pool settings, SQL parameter binding, lock wait behavior, and connection cleanup.

### 29.2. Do not run costly DB queries in unit policy tests

Unit tests only verify validation and configuration values. Test cancellation/timeouts via **controlled fixtures, test-specific locks, and sandbox limits** in the integration environment. Never run unbounded scans to "prove" limits.

### 29.3. Test zero side effects on rejected input

Use repository spies/mocks: for unauthorized actors, oversized page sizes, or invalid sort fields, DB query/write counts must be **0**. Blocking a request before the DB consumes far fewer resources than letting it execute and time out.

## 30. Process for rolling out resource limits into a running system

### Step 1 — Inventory every database entry point

Map:

- Public REST/GraphQL endpoints, batch imports/exports, crons, and queue workers.
- Direct SQL/NoSQL/ORM calls and intermediate data-access libraries.
- Database roles, pool configs, and replica counts per service.
- Places letting clients pick filters, sorts, ranges, page sizes, groupings, or raw query text.
- Admin-only tasks impacting shared clusters.

### Step 2 — Classify workloads and priorities

Group into classes like:

~~~text
Class A: lookup by ID, interactive, short deadline
Class B: paginated list/search, bounded data
Class C: reports/aggregations, async if expensive
Class D: exports/migrations/maintenance, separate quotas
~~~

Each class gets its own **statement/lock/overall budget, concurrency, result row/byte caps**, and permissions. Never enforce one ultra-short global timeout that breaks legitimate migrations or jobs.

### Step 3 — Define security invariants per API

Example list endpoint:

~~~text
- caller authenticated
- actor may read resource scope
- tenant ID obtained from trusted auth context
- only approved filters and sort fields
- pageSize in [1, 50]
- no unbounded offset
- query uses bound parameters
- pool acquire bounded
- statement/lock deadlines set in safe scope
- returned columns/rows/bytes bounded
- any rejected request has zero privileged side effects
~~~

### Step 4 — Enforce limits across layers

- API/DTO: types, ranges, allowed query shapes, actor authorization.
- HTTP gateway: rates, body sizes, request deadlines.
- Pool/worker: connection acquisition, concurrency, queues/backpressure.
- DB role/session/statement: work limits per engine capabilities.
- Result/serialization: max rows/bytes, pagination, and response timeouts.
- Background jobs: retry budgets, idempotency, and cancellation.

### Step 5 — Design errors and cleanup

Classify timeouts/errors by layer. Every failed transaction must roll back. Connections must never return to pools with broken session or transaction state. Retries must be bounded and restricted to safe/idempotent cases.

### Step 6 — Test representative and near-limit workloads

Use representative datasets, large/small tenants, queries of varying selectivity, lock test fixtures, and bounded concurrency. Observe **DB-side behavior** beyond HTTP responses.

### Step 7 — Canary and monitor

Enable limits by cohort/workload class where fitting. Watch timeout/error rates, P95/P99 latency, pool waits, lock waits, temp files, CPU, and client retry rates. If protections are too tight, **fix queries/indexes or tune policies deliberately**, never switch to unlimited in production.

### Step 8 — Document owners and budgets

Every resource policy should document **owner, rationale, feature scope, change procedure, tests, and alerts**. Critical limits must never be altered by configuration options sent by public clients.

## 31. Incident response when a query overloads the database

### 31.1. Identify and isolate

If query latency/CPU/lock waits spike abnormally:

1. Identify **operation class, query fingerprint, request IDs, and tenant scope** if telemetry allows.
2. Compare pool wait times against DB execution times to locate the bottleneck.
3. Inspect active queries/locks/transactions using organization-approved DB tools.
4. Determine whether clients are sending out-of-policy filters/page sizes or a bug/missing index hit.
5. Enable or tighten **rate/concurrency/resource caps** within approved boundaries.
6. Prioritize blocking abusive query shapes and pausing harmful jobs over shutting off all database traffic.

### 31.2. Controlled query cancellation

DBs offer administrative cancellation/termination APIs, yet distinguish:

- **Cancel statement**: requests stopping the statement; the session may survive.
- **Terminate session**: closes connection; transaction cleanup/rollback may take time.
- **Kill query/job**: semantics depend on DB and commit/rollback state.

Never run a generic "kill all active sessions" command that could sever healthy operations or cause cascading failures. In live operations, follow approvals and assess write transaction states.

### 31.3. Assess impact

- Was there data leakage or unauthorized writes?
- Were transactions canceled while external side effects already fired?
- Are locks/idle transactions still holding resources post-error?
- Are retry storms or queue poison messages continuing?
- Are workers/clients repeatedly timing out yet resending requests?
- Did a query plan regression occur after deployment or data shifts?

### 31.4. Durable remediation

Fix query shapes/indexes/validation, isolate heavy workloads, add quotas and fallback policies, and add regression tests. **Never just bump timeouts or max connections**, as doing so shifts saturation to CPU/RAM/disk and harms other tenants.

### 31.5. Postmortem

Document root cause across **trust boundaries**, DB engine semantics, trigger conditions, which controls held or failed, detection time, and recurrence prevention. If SQL injection contributed, investigate **confidentiality/integrity**, not just availability.

## 32. Misconceptions to avoid

**"Prepared statements mean queries are always fast."** False. Parameterization protects the syntax boundary, not indexes, plans, or cardinality.

**"Statement timeouts fix SQL injection."** No. Fast malicious queries still steal or alter data.

**"LIMIT 50 means the DB reads only 50 rows."** No. Sorts, scans, and aggregations can touch vast rows before returning 50.

**"Frontend pagination is enough."** No. APIs must enforce max page sizes and offset/cursor policies.

**"Statement timeout equals total request timeout."** No. Pool waits, retries, transaction overhead, and response serialization sit outside it.

**"HTTP 504 proves the DB query stopped."** No. The gateway may stop waiting while the DB keeps executing.

**"Promise.race cancels DB queries."** Not by default. Real driver/DB cancellation and cleanup are needed.

**"Lock timeout blocks CPU-heavy queries too."** No. It targets lock wait times, not general execution time.

**"Idle-in-transaction timeout caps all transactions."** No. It handles idle time inside transactions per engine semantics.

**"Larger pools always boost throughput."** No. Excessive sessions exhaust DB RAM/CPU and worsen contention.

**"Pool max 20 means the whole service opens at most 20 DB connections."** Not across multiple replicas and workers holding separate pools.

**"A read-only role cannot cause DoS."** False. Read-only scans, sorts, and aggregations can still be expensive.

**"RLS caps row counts/CPU automatically."** No. RLS governs data visibility per policy; cost budgets are separate.

**"MySQL MAX_EXECUTION_TIME covers all INSERT/UPDATE statements."** No. Scope and support vary, generally targeting SELECTs by engine/version.

**"SQL Server SET LOCK_TIMEOUT is a command timeout."** No. Waiting on locks differs from client command execution time.

**"MongoDB limit guarantees queries won't scan many documents."** No. The server may scan/sort many documents before returning the limit.

**"maxTimeMS is the overall API job deadline."** Not by default. It excludes app steps and multiple queries per request.

**"If large reports are needed, just increase work_mem."** No. Memory settings multiply across operators and concurrent statements.

**"EXPLAIN cost is a hard execution budget."** No. It is a planner estimate, not a hard quota; plans and stats can shift.

**"Retrying timed-out calls repeatedly harmlessly boosts success."** No. Retry storms multiply load and cause duplicate writes.

**"Timeout always means a write rolled back."** No. Clients can time out after the DB commits; use idempotency/outcome checks.

**"Checking `isAdmin` in the body allows raising deadlines."** No. Roles/privileges come from authenticated context, never untrusted JSON.

**"One tenant sends only valid queries so no quotas are needed."** False. Volume/concurrency of valid queries can still monopolize shared resources.

**"Raising timeouts after every error fixes slow queries."** No. Inspect plans, filters, locks, and resource pressure first.

**"Gateway WAF/rate limits replace tenant authorization."** No. Gateways lack knowledge of DB record ownership.

## 33. Pre-merge checklist

1. **Input sources:** Who controls filters, limits, date ranges, sorts, aggregations, and concurrency?
2. **Query construction:** Are values parameterized and identifiers/operators allowlisted?
3. **Authorization:** Do tenant/resource scopes come from trusted actor context?
4. **DB privileges:** Do roles hold minimal permissions without superuser/unneeded functions?
5. **Page size:** Does the API enforce min/max ranges where 0/negative never means unlimited?
6. **Pagination:** Are offsets bounded or keyset pagination implemented cleanly?
7. **Columns:** Does the query avoid `SELECT *` on sensitive/unneeded columns?
8. **Indexes:** Do allowed filters/sorts have matching execution plans?
9. **Work estimates:** Are query plans/statistics/row cardinalities measured on representative data?
10. **Statement budgets:** Are server-side timeouts enabled where supported by the engine?
11. **Lock budgets:** Are separate lock-wait policies set for writes/contended reads?
12. **Transaction duration:** Are transactions never held open across external network/user waits?
13. **Idle transactions:** Are idle-in-transaction sessions guarded?
14. **Pool sizing:** Is total capacity summed across all replicas/workers?
15. **Pool waits:** Are acquire timeouts and bounded queues configured?
16. **Cancellation:** Do request deadlines propagate to drivers/DBs where suitable?
17. **Cleanup:** Do timeouts/errors roll back, dispose, and reset session state?
18. **Result caps:** Are rows/bytes and response serialization bounded?
19. **Memory:** Are hash/sort/temp spills and per-query/operator limits evaluated?
20. **Temp disk:** Are monitoring/quotas in place if supported by the engine?
21. **Search:** Are wildcards/regexes/full-text filters bounded and indexed?
22. **Aggregations:** Are date ranges/dimensions/cardinalities bounded?
23. **N+1:** Are total DB calls/request observed and budgeted?
24. **Tenant fairness:** Are rates, concurrent jobs, and query quotas enforced per identity?
25. **Client params:** Are clients blocked from setting arbitrary timeouts, isolation/roles, or work memory?
26. **Retries:** Are budgets/backoff/idempotency set for failures and overload?
27. **Writes:** Do timeouts/partial commits avoid duplicate side effects?
28. **DB-specifics:** Do configs match your PostgreSQL/MySQL/SQL Server/Mongo version/dialect?
29. **Monitoring:** Do statement/lock/pool timeouts emit distinct reason codes?
30. **Confidentiality:** Do logs avoid raw SQL literals, tokens, or PII?
31. **Testing:** Are there tests for negative inputs, pools/locks/cancellations, and index regressions?
32. **Production:** Do canaries, backpressure, and rollback policies avoid falling back to unlimited?
33. **Operations:** Does every workload/budget have an owner and escalation path?
34. **Defense in depth:** Are resource limits never used as a substitute for parameterization/authz?

## 34. Review questions

**Q1.** Does bounding query duration solve SQL injection?

**Answer:** No. It reduces DoS impact, yet a fast injected query can still read or modify data. Prepared statements and authorization are required.

**Q2.** Why can `SELECT ... LIMIT 20` still burn heavy resources?

**Answer:** The DB may scan/sort/aggregate huge numbers of rows before returning 20 results. Indexes, query shapes, and workload limits govern actual cost.

**Q3.** How do `statement_timeout` and `lock_timeout` differ in PostgreSQL?

**Answer:** Statement timeout bounds statement execution per server semantics; lock timeout bounds lock wait duration. A CPU-heavy query waiting on no locks ignores lock timeout yet trips statement timeout.

**Q4.** Why is `SET LOCAL` needed in PostgreSQL with connection pools?

**Answer:** Scoping to the transaction prevents one request's session timeout override from leaking to subsequent borrowers; rollback/pool cleanup must still be managed.

**Q5.** Does a pool limit of 20 connections ensure the entire system opens at most 20 DB sessions?

**Answer:** No. Each replica/worker may hold its own pool. Total sessions must be summed across the full topology.

**Q6.** Does an HTTP timeout stop a running query on the DB?

**Answer:** Not guaranteed. Driver/DB cancellation and real session cleanup are needed; an HTTP gateway giving up does not automatically halt DB CPU work.

**Q7.** Why does a READ-only role still need resource limits?

**Answer:** SELECTs, sorts, aggregations, and unindexed scans can still exhaust CPU/I/O/RAM or hold locks/snapshots despite performing no writes.

**Q8.** If an API accepts `timeoutMs` from the client, what must be checked?

**Answer:** Clients must never raise thresholds themselves. The server selects timeouts from authenticated workload/role policy and clamps/rejects out-of-policy values.

**Q9.** Does MySQL `MAX_EXECUTION_TIME` replace general transaction deadlines?

**Answer:** No. Support/scope depend on version and target SELECTs; lock/transaction/driver budgets and tests are still needed.

**Q10.** When a DB reports timeout on a write, can you assume the write rolled back?

**Answer:** Not from a client timeout alone. Handle outcome/transaction semantics, use idempotency, and check state where needed to prevent duplicate actions.

**Q11.** Why doesn't MongoDB `limit(50)` guarantee a lightweight query?

**Answer:** An unindexed sort/filter may scan many documents before returning 50. Enforce indexes, query shape policies, `maxTimeMS`, and concurrency quotas.

**Q12.** Why must query-cost budgets consider concurrent requests?

**Answer:** Multiple concurrent queries each under timeout can still exhaust shared CPU/I/O/locks/pools. Enforce per-tenant and global concurrency and rate budgets.

## 35. Takeaways

**Database-layer resource limits are mechanisms that establish and enforce budgets for queries, connections, transactions, locks, memory, temporary I/O, and returned data.** They mitigate Denial of Service from complex queries, overly broad filters, batch jobs, and injection-manipulated statements. Yet **they do not prevent SQL/NoSQL injection, data leaks, or authorization bypasses on their own**.

**Design order should be:** authenticate actor → validate query shape and bound inputs → parameterized query/typed builder → admission control and pool deadlines → statement/lock/transaction budgets → row/byte caps → cleanup/cancellation → monitoring and bounded retries. Heavy workloads need separate policies, never letting clients raise limits or using huge timeouts to mask bad query plans.

This aligns with the core principle of **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **untrusted data must never dictate the syntax, permissions, or resource budget of an interpreter**. Resource limits are an essential **defense-in-depth** layer, yet protecting every trust boundary—across inputs, query engines, data authorization, and operations—is what yields a secure and resilient service.
