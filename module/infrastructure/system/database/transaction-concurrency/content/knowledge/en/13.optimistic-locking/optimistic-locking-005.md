# Limitations of Using Timestamps Instead of Version Numbers

In optimistic locking, an application typically reads a row, lets a user or processing flow modify the data, and writes only if the row is still at the version it read. One implementation uses an incrementing version number column. Another uses the last-updated timestamp, such as updated_at, as a token to detect whether the data changed.

Timestamps seem convenient because many tables already have created_at or updated_at columns. However, a time value generated from a clock is not inherently a unique version identifier. Two updates can receive the same timestamp value; clocks can drift or be adjusted; storage precision can be lower than the precision the application assumes it is using. When the token does not change after a write, a stale transaction can still pass the check condition and overwrite newer data.

**A timestamp describes a point in clock time; a version number describes the order of changes to an object.** These two meanings can be related, but they cannot be assumed interchangeable.

## 1. Using a Timestamp as an Optimistic Locking Token

A common optimistic locking pattern reads the version value alongside the data, then places the read version into the UPDATE condition.

Example documents table:

~~~sql
CREATE TABLE documents (
    document_id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    body TEXT NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
~~~

The application reads the row and receives:

~~~text
document_id = 42
title       = "Project Plan"
updated_at  = 2026-11-14 09:30:15.123456
~~~

When saving, the application asks the DBMS to update only if updated_at still equals the value that was read:

~~~sql
UPDATE documents
SET title = 'New Project Plan',
    body = 'Edited content',
    updated_at = CURRENT_TIMESTAMP
WHERE document_id = 42
  AND updated_at = TIMESTAMP '2026-11-14 09:30:15.123456';
~~~

If exactly one row is updated, the token still matches and the operation succeeds. If no row is updated, the row may have been edited, deleted, or no longer matches the condition.

This approach is only reliable when every content change produces an updated_at distinct from the previous value and every write path updates this column properly. If two updates are stored with the same timestamp, the token does not change. An old client can resend that token and its UPDATE statement will still match.

In addition, the application must distinguish zero updated rows from connection errors or SQL errors. An affected row count of 0 is usually a conflict signal or a missing row; it is not conclusive proof of a single specific cause.

## 2. Limitations of Time Resolution

A clock may read time with high precision, but the data column or driver might only store a certain number of fractional digits. For example, a system stores timestamps to the millisecond while two writes occur within the same millisecond.

Suppose the column stores only to the millisecond:

| Event | Actual time | Stored value |
|---|---|---|
| Client A reads row | 10:15:20.1231 | 10:15:20.123 |
| Transaction B updates | 10:15:20.1234 | 10:15:20.123 |
| Client A sends stale update | 10:15:20.1238 | Token is still 10:15:20.123 |

B modified the row, yet updated_at still equals the value A read. A's condition WHERE updated_at = old_timestamp still evaluates to true. A's UPDATE statement can overwrite what B just saved without detecting a conflict.

This is a timestamp collision: multiple distinct events map to the exact same stored time value.

### Declared Precision Is Not Actual Resolution

A timestamp type may allow six fractional digits, but that does not guarantee the clock or runtime environment produces distinct values one microsecond apart. Actual precision also depends on:

- The clock source of the DBMS or operating system.
- Hardware and OS timer resolution.
- How the DBMS obtains the time for a statement or transaction.
- The precision of the column's data type.
- Rounding, truncation, or type conversion by the driver or application layer.
- How data is serialized and deserialized across APIs.

Therefore, never conclude that a timestamp with six fractional digits cannot collide. Multiple writes within the same representable interval can still receive the same token.

### Rounding and Truncation Can Create Collisions or False Conflicts

Suppose the DBMS stores timestamps with three fractional digits, while the application receives values with six digits. If the driver converts inconsistently, the value the application sends back in the WHERE condition may differ from what the DBMS stores, causing false conflicts.

Conversely, if both values are rounded to the same timestamp, a new change may fail to produce a different token and cause missed conflicts.

Applications should use the same data type, precision, and conversion rules when reading and writing tokens. Do not convert timestamps to strings with differing formats or fractional digits and then use those strings for version comparisons.

## 3. A Clock Is Not a Version Counter

An incrementing version counter expresses a before-and-after relationship between changes. A wall clock expresses a point in time according to a timekeeping source. The two concepts have different properties.

For example, two updates can happen in order:

~~~text
Update A happens first
Update B happens second
~~~

A version counter can increment from 17 to 18 and then 19. A timestamp, however, does not necessarily increase correspondingly. Two updates can receive the same timestamp, or the later update can receive a smaller timestamp if the clock is adjusted.

### System Clocks Can Be Adjusted

A wall clock can change due to:

- NTP synchronization.
- An administrator adjusting the time.
- A virtual machine being restored from a snapshot.
- Hardware or OS clock drift correction.
- Time configuration changes or operational errors.

If the clock steps backward, a subsequent update can produce an updated_at smaller than the previous value. If the application assumes timestamps always increase, that assumption no longer holds.

Some APIs provide a monotonic clock for measuring elapsed time within a single process. A monotonic clock does not step backward on wall-clock adjustments, but it is typically not a calendar timestamp that can be stored in a database and compared across machines. It does not automatically form a shared version token across multiple instances.

### UTC Solves Time Zones, Not Uniqueness

Storing time in UTC avoids confusion when multiple services operate across different time zones. However, UTC does not give a clock infinite resolution and does not guarantee each write has a distinct value.

UTC answers the question "which time zone represents this instant?" It does not answer "which update number is this for the row?"

## 4. Clocks Across Multiple Machines Can Skew

If the application generates timestamps on the client side, multiple machines can have different times. Machine A may be a few seconds ahead of machine B; when B updates after A, the timestamp sent by B may be smaller than the stored timestamp.

Example:

| Machine | Approximate real time | Local clock |
|---|---|---|
| App server A | 12:00:00 | 12:00:03 |
| App server B | 12:00:01 | 11:59:58 |

B updates after A yet produces a smaller timestamp. If application logic uses the timestamp to determine the newest record or infer update ordering, the result can be wrong.

Even when both machines sync via NTP, synchronization error and update lag still exist. NTP reduces clock skew; it does not create a global, unique, strictly increasing counter for every write.

### Is Generating Timestamps in the DBMS Better?

Generating updated_at in the DBMS usually unifies the time source for writers going through the same database. For example:

~~~sql
UPDATE documents
SET body = 'New content',
    updated_at = CURRENT_TIMESTAMP
WHERE document_id = 42;
~~~

This avoids having each application server send a different clock reading. However, it still does not guarantee that two UPDATE statements within the same time interval receive distinct timestamps. Nor does it protect write paths that omit updating the updated_at column.

Some DBMSs also distinguish transaction start time, statement start time, and actual wall-clock time at function invocation. For instance, in PostgreSQL, CURRENT_TIMESTAMP/now() reflects transaction start time; clock_timestamp() reads the actual time when the function is called. Choosing a different time function changes the meaning of the recorded time, but does not turn a timestamp into a unique version counter.

## 5. Same Timestamp Causes Optimistic Locking to Miss Conflicts

Consider two clients reading a document with token T:

~~~text
Client A                         Client B
--------                         --------
Read body = "Draft 1"            Read body = "Draft 1"
updated_at = T                   updated_at = T
                                 |
                                 v
                                 Write "Draft 2"
                                 updated_at still = T
Submit edit based on "Draft 1"
WHERE updated_at = T
                                 |
                                 v
Condition still matches
A writes "Draft A"
~~~

If B and A are saved under the same timestamp value T, A does not realize B already updated the row. The final result can lose B's content.

An optimistic locking token must change whenever the object changes according to system rules. A timestamp satisfies this condition only if the system explicitly guarantees each update produces a value different from the previous token, even when multiple writers update very close together. Many systems lack that guarantee.

### Can Adding One Time Unit Avoid Duplicates?

A commonly suggested workaround is setting:

~~~sql
updated_at = GREATEST(CURRENT_TIMESTAMP, updated_at + INTERVAL '1 millisecond')
~~~

This attempts to force the new timestamp to be greater than the old timestamp. However, it has several limitations:

- The interval length must match the DBMS's data type and syntax.
- When clocks step backward, the value can drift ahead of real time.
- If multiple writers are not coordinated on the same row, the calculation still must execute atomically.
- The timestamp no longer reflects actual wall-clock time, but rather an artificial ordering.
- Every write path must follow the exact same formula.
- Comparisons with timestamps serialized over an API must still preserve full precision.

If the goal is to establish a unique change sequence for a row, incrementing a version counter in the same UPDATE statement is usually clearer and easier to safeguard.

## 6. Timestamps Can Encounter the ABA Problem

ABA is a situation where a data value changes from A to B and then back to A. A client that read value A earlier and only compares content may think the data has not changed.

Example:

1. Client X reads the title as "Draft".
2. Client Y changes the title to "Review".
3. Client Z changes the title back to "Draft".
4. Client X submits an update based on the "Draft" content read initially.

If comparing only the title value, X cannot tell the row underwent two modifications. A version counter incrementing from 5 to 7 detects this change even though the content returned to its initial state.

A timestamp can detect ABA if each change produces a distinct timestamp. However, if two changes happen within the same resolution window, or a timestamp is restored to an old value, the token can revert to its previous value. In that case, a timestamp does not provide the ABA protection of a version counter incremented on every write.

A good version token reflects the change history of the object, not merely its current content or an approximate point in time.

## 7. Timestamps Do Not Necessarily Represent Every Write Path

An updated_at column is often maintained by application code or triggers. If one write path forgets to update this column, the token fails to reflect data changes.

Example:

~~~sql
-- Write path A updates both data and timestamp.
UPDATE documents
SET body = 'New content',
    updated_at = CURRENT_TIMESTAMP
WHERE document_id = 42;

-- Write path B updates only data.
UPDATE documents
SET body = 'Other content'
WHERE document_id = 42;
~~~

Write path B modifies content while leaving updated_at untouched. A client holding the old token can fail to detect the change.

Write sources to audit include:

- Application APIs.
- Batch jobs and scheduled jobs.
- Message-processing workers.
- Admin scripts or migrations.
- Stored procedures.
- Other services sharing the database.
- Triggers or direct updates from operational tools.

If a timestamp is used as a concurrency token, ensure all relevant write paths update it. Triggers or a centralized database-layer convention can help, but you must still address timestamp resolution and uniqueness.

## 8. Comparing Timestamps, Version Counters, and DBMS-Issued Version Tokens

| Characteristic | Timestamp as token | Version counter | DBMS-issued version token |
|---|---|---|---|
| Meaning | Point in clock time | Change sequence number | Version token per DBMS mechanism |
| Can collide? | Yes, depending on resolution and clock source | No, if incremented atomically properly within object scope | Depends on mechanism; need to understand scope and contract |
| Guaranteed to increase? | Not inherently | Yes, if every write increments properly | Depends on DBMS |
| Clock dependent | Yes | No | Usually no if token is a counter |
| ABA protection | Only if token is guaranteed to change on every write | Yes, if every write increments | Depends on token and usage |
| Human-readable | Yes | Readable as a number | May be binary or an opaque technical token |
| Useful for auditing | Suitable for recording when a change occurred | Does not represent time | Does not necessarily represent time |
| Suitable for optimistic locking | Conditionally, requires strict control | Generally suitable | Suitable if DBMS guarantees token changes on update |

### Version Counter

A version counter is typically an integer incremented on each update:

~~~sql
UPDATE documents
SET body = 'New content',
    version = version + 1
WHERE document_id = 42
  AND version = 17;
~~~

If one row is updated, the version becomes 18. Another client still holding version 17 can no longer update it.

The comparison and increment happen in the same UPDATE statement, so the DBMS can coordinate writers. Ensure every write path increments the version; no service may edit body while skipping version.

For a frequently updated row, BIGINT provides a large value space. If overflow is a risk, define appropriate data type and token lifecycle policies. Never arbitrarily reset version while old clients may still send earlier tokens.

### SQL Server rowversion

SQL Server provides the rowversion data type, a DBMS-generated binary value that changes whenever a row containing a rowversion column is updated. The application can read that value and place it into the WHERE clause on update.

~~~sql
CREATE TABLE documents (
    document_id BIGINT PRIMARY KEY,
    body NVARCHAR(MAX) NOT NULL,
    row_version ROWVERSION
);
~~~

Update pattern:

~~~sql
UPDATE documents
SET body = @newBody
WHERE document_id = @id
  AND row_version = @versionRead;
~~~

If no row is updated, the token changed or the row no longer exists. SQL Server rowversion is not calendar time; it does not indicate update date or time. The legacy name TIMESTAMP in SQL Server is a synonym for rowversion, not a date/time storage type. Therefore, do not confuse SQL Server's timestamp with date/time timestamp types in other database engines.

### HTTP ETag

At the HTTP layer, an ETag can serve as a token for optimistic concurrency. The client reads the resource and receives an ETag, then sends PUT/PATCH with an If-Match condition:

~~~http
GET /documents/42
ETag: "v17"
~~~

~~~http
PATCH /documents/42
If-Match: "v17"
Content-Type: application/json
~~~

If the representation changed and the ETag no longer matches, the server returns a precondition failed error, typically HTTP 412. An ETag can be derived from a version counter, content hash, or another token. If an ETag is derived from a timestamp, it inherits that timestamp's collision and clock limitations.

## 9. If You Still Must Use a Timestamp as a Token

Some systems want to reuse an existing updated_at column to minimize schema changes or maintain API compatibility. In that case, clarify the token's contract and remaining limitations.

### Generate Time in One Unified Place

Prefer DBMS-generated timestamps if all writers use the same database. Avoid letting multiple application servers generate timestamps unnecessarily. Store UTC to reduce time zone representation errors.

Still, this only reduces certain sources of skew. It does not guarantee each write gets a unique token.

### Preserve Consistent Precision from Database to Client

Verify column precision, driver data types, JSON format, and how clients send the token back. Do not round or truncate values when serializing.

If timestamps are passed as strings, use a standard format with timezone/UTC and retain all fractional digits returned by the database. It is better to treat the API-issued token opaquely as-is rather than parsing and reconstructing it.

### Update the Token in the Same Conditional Statement

Do not check the timestamp with a separate SELECT followed by an unconditional UPDATE. Token comparison must occur in the same write operation:

~~~sql
UPDATE documents
SET body = :new_body,
    updated_at = CURRENT_TIMESTAMP
WHERE document_id = :id
  AND updated_at = :old_updated_at;
~~~

Check the affected row count. If zero rows are affected, return conflict or not found according to API conventions.

### Guarantee the Timestamp Changes on Every Write

If continuing to use a timestamp as a token, establish a mechanism guaranteeing the new value differs from the prior value on every write. You can combine a timestamp with a counter or secondary token, though once a counter exists, it is the counter that provides uniqueness and change ordering.

One option is using a pair (updated_at, version). The UPDATE condition compares version; the timestamp is solely for display and auditing. This keeps the two responsibilities distinct instead of forcing a single time value to do both jobs.

### Test Edge Cases

- Two transactions updating the same row within the same millisecond or microsecond.
- Multiple application instances with skewed clocks.
- Clock stepping backward or jumping forward.
- Driver rounding timestamps during reads and writes.
- A batch job updating data while forgetting updated_at.
- A client holding an old token for a long time before submitting an update.
- Data restored from backup or imported with old timestamps.
- Two updates returning content to its previous value (ABA).

If you cannot prove the timestamp changes uniquely for every write, do not treat it as a guaranteed concurrency token.

## 10. A Practical Design: Separating Update Time and Version

Usually it is best to maintain two fields with two separate responsibilities:

~~~sql
CREATE TABLE documents (
    document_id BIGINT PRIMARY KEY,
    body TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMP NOT NULL
);
~~~

UPDATE statement:

~~~sql
UPDATE documents
SET body = :new_body,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE document_id = :id
  AND version = :version_read;
~~~

Here:

- version detects concurrent updates.
- updated_at records the latest update time for display, search, or auditing.
- If affected rows equal 1, the update succeeded.
- If affected rows equal 0, the client used a stale version or the row does not exist.

Both version and updated_at can be returned together in the API. Clients do not need to infer update ordering from timestamps.

If the database supports a dedicated version token like SQL Server rowversion, that token can replace a self-managed version counter. Whichever option is chosen, all write paths must adhere to the same contract.

## 11. Common Mistakes When Using Timestamps Instead of Versions

### Assuming Timestamps Are Always Unique

Timestamps represent time, not sequences. Multiple writes can share the exact same value if they fall within the same resolution window.

### Merely Increasing Column Precision

Increasing from milliseconds to microseconds or nanoseconds may reduce collision probability, but does not eliminate it. Declared precision does not mean the time source produces unique values.

### Using Time from Application Servers

Multiple instances can have skewed clocks. Client B updates later yet gets a smaller timestamp than client A. UTC does not fix clock drift between machines.

### Comparing Converted Timestamps

Clients may truncate fractional digits or convert time zones when serializing. The returned token no longer matches the value the DBMS issued. Some cases trigger false conflicts; others leave the token unchanged after an update.

### Having a Write Path That Skips updated_at

A batch job or another service updates content without changing the timestamp. Optimistic locking fails to detect that change.

### Using Timestamps to Determine Global Ordering

Even if timestamps increase on a single row, they do not necessarily yield a consistent order across multiple rows or multiple databases. Do not use them as a global sequence unless the system has an appropriate ordering mechanism.

## 12. Choosing a Token for Optimistic Locking

| Requirement | Choice |
|---|---|
| Only need to know update time for display or audit | updated_at |
| Need to detect every change to a row | Version counter or DBMS-issued version token |
| Need to synchronize updates from HTTP clients | ETag based on version or hash with a clear contract |
| Want to reuse an existing timestamp column | Only if token change on every write is guaranteed; test precision and all write paths |
| Need change order within one object | Atomically incremented counter |
| Need global order across multiple objects or nodes | Sequence/ordering service suited to the required scope, not inferred from wall clocks |

When designing optimistic locking, ask whether the token changes on every update, whether it can be reused, what its uniqueness scope is, and whether token comparison is atomic with the write operation. These questions matter far more than how many fractional digits a timestamp has.

Timestamps remain very useful for describing when data was created or modified. However, when used in place of version numbers, the system faces finite resolution, collisions, clock skew, time adjustments, and write paths that omit updating the token. For concurrency control, an atomically incremented version counter or a dedicated version token usually provides a clearer contract. Separating updated_at for timekeeping and version for conflict detection makes data easier to understand, easier to test, and more reliable.
