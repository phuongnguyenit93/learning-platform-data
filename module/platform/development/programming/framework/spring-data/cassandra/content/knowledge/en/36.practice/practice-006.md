# Practice: Observing TTL, WRITETIME, and Null vs. UNSET Updates in Spring Data Cassandra

In **Apache Cassandra**, an update meant only to change a phone number can accidentally erase an email if the application sends `null` instead of **UNSET**. Similarly, rewriting the same value can alter the timestamp and expiration time even when the visible content looks identical. That is why when using **Spring Data Cassandra**, you need to observe data at the cell level using `TTL(column)` and `WRITETIME(column)` rather than only checking the outcome of `repository.save(...)`.

This exercise belongs to the **Practice** chapter. Learners will create a Cassandra table keyed by a partition key, run CQL to see TTL and writetime change, use `CqlSession` through Spring to distinguish `null` from `UNSET`, run tests against real Cassandra, and understand tombstone costs. These techniques apply to repositories, `CassandraTemplate`, entity mapping, CQL queries, and distributed applications with consistency, paging, and performance requirements.

## 1. Objectives to Achieve

After this lesson, you must be able to execute and prove:

1. `TTL(email)` represents the **remaining seconds to live** of the email value, not row age or record creation timestamp.
2. `WRITETIME(email)` represents the **cell write timestamp** in Unix epoch microseconds, not the time when `SELECT` was executed.
3. Updating one column can alter the writetime/TTL of **that column**, while other columns remain untouched.
4. Explicitly writing `null` to a regular column writes a **tombstone**; passing `UNSET` to a bind marker means **leave the column unchanged**.
5. Values expired by TTL read as absent; tombstone records may still reside in storage structures.
6. When building a PATCH API, distinguish **absent field** from **present field with null value** before translating into CQL.

**Practice deliverables:** a data table, a sequence of before/after observation queries, a Java service controlling NULL/UNSET, and two integration tests for expired data and partial updates.

## 2. Preparing the Table and Data

These statements run in `cqlsh` or any CQL execution tool. You need a running Cassandra instance and permissions to create tables in a dedicated keyspace. The example below uses the `lab_cassandra` keyspace for a **local single-node** environment:

```sql
CREATE KEYSPACE IF NOT EXISTS lab_cassandra
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 1
};

USE lab_cassandra;

CREATE TABLE IF NOT EXISTS learner_contact_by_id (
    user_id uuid PRIMARY KEY,
    display_name text,
    email text,
    phone text,
    otp_hint text
);
```

`SimpleStrategy` and RF=1 above are for local practice only; multi-datacenter production environments typically use `NetworkTopologyStrategy`, an appropriate replication factor, and suitable consistency levels. Never run destructive statements in a keyspace serving real users.

This table design serves queries by **partition key `user_id`**. The columns `display_name`, `email`, `phone`, and `otp_hint` are regular columns, each capable of having its own TTL and write timestamp. `TTL` and `WRITETIME` functions here are called on **scalar regular columns**, never on primary key columns.

Seed one user with a fixed UUID:

```sql
INSERT INTO learner_contact_by_id (
    user_id, display_name, email, phone
) VALUES (
    11111111-1111-1111-1111-111111111111,
    'An',
    'an@example.test',
    '0900000000'
);
```

Standard observation query:

```sql
SELECT user_id, display_name, email, phone, otp_hint,
       TTL(email) AS email_ttl,
       WRITETIME(email) AS email_written_at,
       TTL(phone) AS phone_ttl,
       WRITETIME(phone) AS phone_written_at,
       TTL(otp_hint) AS otp_ttl,
       WRITETIME(otp_hint) AS otp_written_at
FROM learner_contact_by_id
WHERE user_id = 11111111-1111-1111-1111-111111111111;
```

After seeding without `USING TTL` (and with no default TTL on the table), `email` and `phone` have values, `email_ttl` and `phone_ttl` are `null`, while the `..._written_at` columns have timestamp values. Because `otp_hint` has not been written yet, `otp_hint`, `otp_ttl`, and `otp_written_at` all read as `null`.

## 3. Experiment A — TTL Countdown and Expiration

Write a temporary value giving a TTL only to `otp_hint`:

```sql
UPDATE learner_contact_by_id
USING TTL 20
SET otp_hint = 'one-time'
WHERE user_id = 11111111-1111-1111-1111-111111111111;
```

Read immediately, then read again after a short interval:

```sql
SELECT display_name, email, otp_hint,
       TTL(otp_hint) AS otp_ttl,
       WRITETIME(otp_hint) AS otp_written_at,
       TTL(email) AS email_ttl
FROM learner_contact_by_id
WHERE user_id = 11111111-1111-1111-1111-111111111111;
```

| Observation Time | `otp_hint` | `otp_ttl` | `otp_written_at` | `email` |
|---|---|---|---|---|
| Immediately after write | `one-time` | Close to 20 seconds | New timestamp | `an@example.test` |
| Before expiration | `one-time` | Decreases over time | Unchanged if not rewritten | Unchanged |
| After expiration | `null` | `null` | `null` | Still present |

**Do not assert exact TTL = 20:** time elapses between write and read, and `TTL(...)` is reported in integer seconds. Once a cell expires, Cassandra stops returning a live value, even though the tombstone may not yet be reclaimed by compaction. `display_name` and `email` persist because they did not receive `otp_hint`'s TTL.

Now write again:

```sql
UPDATE learner_contact_by_id
USING TTL 45
SET otp_hint = 'second-code'
WHERE user_id = 11111111-1111-1111-1111-111111111111;
```

Now the TTL of the new version will be close to 45 seconds; `otp_hint`'s writetime also reflects the new write. If you overwrite the same column **without `USING TTL`**, the new version follows the statement's TTL and the table's `default_time_to_live` setting; never assume the old TTL is preserved.

To inspect the table default:

```sql
DESCRIBE TABLE learner_contact_by_id;
```

If `default_time_to_live` is greater than 0, statements without `USING TTL` still assign a TTL to written cells. Therefore, concluding "a cell has no TTL" must rely on both schema configuration and actual read output.

## 4. Experiment B — WRITETIME Is Per-Cell Timestamp

`WRITETIME(column)` returns the effective write timestamp of a cell value in **microseconds since Unix epoch**. It can be client-specified and does not necessarily equal system clock time at read time. The experiment below uses **a new user ID** to avoid colliding with timestamps from the earlier seeded user written at current wall-clock time.

```sql
INSERT INTO learner_contact_by_id
  (user_id, display_name, email, phone)
VALUES
  (22222222-2222-2222-2222-222222222222,
   'Binh', 'first@example.test', '0911111111')
USING TIMESTAMP 1735689600000000;

UPDATE learner_contact_by_id
USING TIMESTAMP 1735689600001000
SET email = 'second@example.test'
WHERE user_id = 22222222-2222-2222-2222-222222222222;

SELECT email, WRITETIME(email) AS email_written_at,
       phone, WRITETIME(phone) AS phone_written_at
FROM learner_contact_by_id
WHERE user_id = 22222222-2222-2222-2222-222222222222;
```

Expected result:

- `email` is `second@example.test`; email writetime is `1735689600001000`.
- `phone` remains `0911111111`; phone writetime is `1735689600000000`.
- Because only email changed, the phone column was not rewritten.

**Why use a new ID?** Cassandra arbitrates writes to the same cell by timestamp. A write with a **lower** timestamp than the current cell value may not win, even though CQL executes without error. A 2025 timestamp in an example can lose to real-clock writes from 2026. Never inject artificial timestamps in production just to "force a write to win"; establish consistent timestamp rules across writers and understand last-write-wins, tombstones, and clock skew.

Try writing the exact same phone string with a newer timestamp, then compare `WRITETIME(phone)`. Even when the phone string did not change, the new mutation updates the cell's timestamp. This reveals redundant write work that content-only assertions miss.

## 5. Experiment C — The Crucial Difference Between NULL and UNSET

In Cassandra, these two intents are distinct:

- **`NULL`:** the application explicitly removes the existing value; Cassandra writes a **tombstone** at the corresponding timestamp.
- **`UNSET`:** the application applies no mutation to that marker/column; the existing value, writetime, and remaining TTL of the column stay intact.

### 5.1. Deleting with NULL in CQL

```sql
UPDATE learner_contact_by_id
SET email = null
WHERE user_id = 11111111-1111-1111-1111-111111111111;

SELECT email, WRITETIME(email) AS email_written_at,
       phone, WRITETIME(phone) AS phone_written_at
FROM learner_contact_by_id
WHERE user_id = 11111111-1111-1111-1111-111111111111;
```

In the read result, `email` and `email_written_at` are `null`; `phone` remains. Tombstones do not appear as a `deleted` value column in `SELECT`. A `null` result alone does not distinguish whether the column was never written, was deleted, or expired via TTL. If business logic requires change history, store an audit/event record separately.

### 5.2. UNSET Is Not a Regular CQL Literal

Do not type `UPDATE ... SET email = UNSET` in `cqlsh` expecting driver-marker semantics. **UNSET is a special bind-marker value** in the Cassandra native protocol, supplied by the client/Java Driver when executing prepared statements.

| Operation | Intent | Effect on Existing Cell |
|---|---|---|
| `SET email = 'new@example.test'` | Replace value | Cell receives new value and write timestamp. |
| `SET email = null` / driver `setToNull` | Delete value | Tombstone; subsequent reads see `null`. |
| Driver `unset` on email marker | Do not modify email | Preserves existing value, writetime, and counting TTL. |
| Omit email completely from CQL `UPDATE` | Do not modify email | Column is untouched. |

To practice NULL and UNSET directly, use the Java Driver via Spring in the next step.

### 5.3. Using Spring Data Cassandra and CqlSession

The following service example uses the Spring Boot-managed `CqlSession`. The prepared statement has three markers in order: email (0), phone (1), user ID (2):

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import org.springframework.stereotype.Service;

@Service
public class ContactPatchService {
    private final CqlSession session;
    private final PreparedStatement patch;

    public ContactPatchService(CqlSession session) {
        this.session = session;
        this.patch = session.prepare(
            "UPDATE learner_contact_by_id " +
            "SET email = ?, phone = ? WHERE user_id = ?");
    }

    // Keep email, change phone.
    public void changePhoneOnly(UUID userId, String phone) {
        BoundStatement statement = patch.boundStatementBuilder()
            .unset(0)                  // Do not change email.
            .setString(1, phone)       // Write new phone.
            .setUuid(2, userId)
            .build();
        session.execute(statement);
    }

    // Delete email, keep phone.
    public void clearEmailOnly(UUID userId) {
        BoundStatement statement = patch.boundStatementBuilder()
            .setToNull(0)              // Write tombstone for email.
            .unset(1)                  // Do not change phone.
            .setUuid(2, userId)
            .build();
        session.execute(statement);
    }

    // Explicitly clear both fields.
    public void clearBoth(UUID userId) {
        BoundStatement statement = patch.boundStatementBuilder()
            .setToNull(0)
            .setToNull(1)
            .setUuid(2, userId)
            .build();
        session.execute(statement);
    }
}
```

Never `unset` primary key markers; Cassandra requires the full key to locate the partition. Calling `setToNull` and `unset` explicitly avoids ambiguity about how `bind(...)` overloads or mappers treat Java `null` in your library version.

**Verification steps:**

1. Re-seed the first user if you just cleared email: `email = 'an@example.test'` and `phone = '0900000000'`.
2. Read and record the initial `WRITETIME(email)`.
3. Call `changePhoneOnly(id, "0988888888")` and read again. Email and email writetime remain **unchanged**; phone has the new value.
4. Call `clearEmailOnly(id)` and read again. Email is `null`, while phone remains `0988888888`.
5. Write a temporary email with a TTL, perform an update with **email UNSET**, and confirm email is not rewritten and its TTL keeps counting down.

## 6. Experiment D — Combining TTL with NULL and UNSET

This experiment catches a bug that content comparisons miss. Write an email with a 120-second TTL:

```sql
UPDATE learner_contact_by_id
USING TTL 120
SET email = 'temporary@example.test'
WHERE user_id = 11111111-1111-1111-1111-111111111111;

SELECT email, TTL(email) AS email_ttl,
       WRITETIME(email) AS email_written_at
FROM learner_contact_by_id
WHERE user_id = 11111111-1111-1111-1111-111111111111;
```

Note the email, TTL, and writetime. Next, via the Java service, update **only phone** (`email` left UNSET). Query again:

- Email and `WRITETIME(email)` must stay unchanged.
- `TTL(email)` continues counting down, **not reset** to 120 seconds.
- Phone gets the new value.

Then call `clearEmailOnly(...)`; email, TTL(email), and WRITETIME(email) all return `null` on read. That is the consequence of **NULL writing a tombstone**, unlike UNSET which leaves the column untouched.

```mermaid
flowchart TD
    A[Email has value and counting TTL] --> B{Email marker in UPDATE}
    B -->|New value| C[Rewrite cell: timestamp/TTL from new mutation]
    B -->|NULL| D[Write tombstone: value no longer readable]
    B -->|UNSET| E[Keep cell unchanged]
    E --> F[Old WRITETIME preserved, TTL keeps counting down]
    C --> G[Inspect SELECT TTL and WRITETIME]
    D --> G
    F --> G
```

## 7. Be Careful with Entity Mapping, Repository, and CassandraTemplate

An entity mapping the table:

```java
import java.util.UUID;

import org.springframework.data.annotation.Id;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("learner_contact_by_id")
public class LearnerContact {
    @Id
    private UUID userId;
    @Column("display_name")
    private String displayName;
    @Column("email")
    private String email;
    @Column("phone")
    private String phone;
    @Column("otp_hint")
    private String otpHint;

    // Constructors, getters, and setters matching your project's Spring Data setup.
}
```

`CassandraRepository.save(entity)`, `CassandraTemplate.insert(entity)`, `CassandraTemplate.update(entity)`, and explicit CQL `UPDATE` can handle Java `null` properties differently depending on the API, mapping configuration, and Spring Data version. **Never** create an entity with only ID and phone and assume remaining fields will automatically be ignored. Write an integration test proving the exact emitted CQL and post-write column state.

For HTTP PATCH APIs, distinguish these two payloads:

```json
{"phone": "0988888888"}
```

Only phone is updated; email must be **UNSET** or omitted from the CQL statement. Whereas:

```json
{"email": null}
```

If explicitly defined by the API contract, this may mean **clear email**. Your DTO must preserve whether a field was **present** or **absent**; a plain Java field holding `null` usually cannot express both intents. When column-level precision is required, a prepared statement like the one above controls mutations explicitly.

Also, do not open/close `CqlSession` per request. Spring Data Cassandra and the driver use a long-lived session that shares connection pools and cluster routing.

## 8. Integration Testing with JUnit Against Real Cassandra

Mocking a repository tests Java logic only; it **does not prove** TTL, WRITETIME, tombstones, or native-protocol UNSET. Use **Testcontainers Cassandra** or a dedicated test keyspace. The example below assumes the Spring Boot test context already provides a `CqlSession` connected to the lab keyspace; the code uses JUnit 5 and the `Awaitility` test library to wait for TTL expiration.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ContactPatchIntegrationTest {
    @Autowired CqlSession session;

    private PreparedStatement insert;
    private PreparedStatement inspect;
    private ContactPatchService service;

    @BeforeEach
    void setup() {
        session.execute(
            "CREATE TABLE IF NOT EXISTS learner_contact_by_id (" +
            "user_id uuid PRIMARY KEY, display_name text, email text," +
            "phone text, otp_hint text)");
        insert = session.prepare(
            "INSERT INTO learner_contact_by_id " +
            "(user_id, display_name, email, phone) VALUES (?, ?, ?, ?)");
        inspect = session.prepare(
            "SELECT email, phone, otp_hint," +
            " WRITETIME(email) AS email_ts," +
            " TTL(otp_hint) AS otp_ttl " +
            "FROM learner_contact_by_id WHERE user_id = ?");
        service = new ContactPatchService(session);
    }

    private Row read(UUID id) {
        return session.execute(inspect.bind(id)).one();
    }

    @Test
    void unsetPreservesEmailButNullDeletesIt() {
        UUID id = UUID.randomUUID();
        session.execute(insert.bind(
            id, "An", "an@example.test", "0900000000"));

        Row before = read(id);
        assertNotNull(before);
        assertFalse(before.isNull("email_ts"));
        long initialEmailTime = before.getLong("email_ts");

        service.changePhoneOnly(id, "0988888888");
        Row afterUnset = read(id);
        assertEquals("an@example.test", afterUnset.getString("email"));
        assertEquals(initialEmailTime, afterUnset.getLong("email_ts"));
        assertEquals("0988888888", afterUnset.getString("phone"));

        service.clearEmailOnly(id);
        Row afterNull = read(id);
        assertNull(afterNull.getString("email"));
        assertTrue(afterNull.isNull("email_ts"));
        assertEquals("0988888888", afterNull.getString("phone"));
    }

    @Test
    void ttlColumnExpiresButOtherColumnsRemain() {
        UUID id = UUID.randomUUID();
        session.execute(insert.bind(
            id, "Binh", "binh@example.test", "0911111111"));

        PreparedStatement ttlUpdate = session.prepare(
            "UPDATE learner_contact_by_id USING TTL 5 " +
            "SET otp_hint = ? WHERE user_id = ?");
        session.execute(ttlUpdate.bind("otp", id));

        Row initially = read(id);
        assertEquals("otp", initially.getString("otp_hint"));
        assertFalse(initially.isNull("otp_ttl"));

        await()
            .atMost(Duration.ofSeconds(20))
            .pollInterval(Duration.ofMillis(500))
            .untilAsserted(() -> {
                Row after = read(id);
                assertNotNull(after);
                assertNull(after.getString("otp_hint"));
                assertTrue(after.isNull("otp_ttl"));
                assertEquals("binh@example.test", after.getString("email"));
            });
    }
}
```

**Execution prerequisites:** requires Spring Boot Test, JUnit 5, Awaitility dependencies, and real Cassandra. This snippet does not spin up a Cassandra container because host/credentials/local datacenter configuration varies by project; configure your test context to connect to a dedicated test instance. Never run concurrent `DROP TABLE` across tests. Use distinct UUIDs to avoid partition collisions.

**Why use Awaitility?** Sleeping for an exact 5 seconds and asserting immediately can be flaky due to network, scheduling, and when Cassandra evaluates TTL. Polling the condition within a bounded window verifies the actual outcome instead of relying on an exact wall-clock instant. You can add an `unsetKeepsTtlRunning` test to prove TTL is not reset when modifying phone.

### Required Test Matrix

| Case | What to Verify |
|---|---|
| `otp_hint` absent | OTP value, TTL, and WRITETIME are all `null`. |
| TTL unexpired | Value still readable, TTL positive or nearly expired, writetime present. |
| TTL expired | Value, TTL, and writetime of expired cell all read as `null`. |
| Rewriting same column | Writetime/TTL reflect new mutation; other columns unchanged. |
| `UNSET(email)`, update phone | Email and email writetime stay unchanged. |
| `NULL(email)`, phone UNSET | Email is deleted, phone remains intact. |
| `UNSET(email)` while email has TTL | TTL keeps counting down, does not reset. |
| Non-existent user ID | `SELECT` may return `Row == null`; guard against dereferencing. |

## 9. TTL, Tombstones, and Operational Costs

TTL is often useful for OTPs, ephemeral data, and certain projections. However, once a value expires, Cassandra treats it as deleted data and relies on tombstones to reconcile replicas. If an application continuously writes/deletes or scans across many expired cells, tombstones can degrade latency, compaction, disk I/O, and trigger read warnings.

- Design tables **from queries**, constraining partition keys; avoid scanning partitions filled with tombstones just to find a few live rows.
- Never use extremely short TTLs on hot partitions without measuring actual costs.
- Monitor p95/p99 latency, tombstone warnings, pending compactions, and replica load.
- Do not arbitrarily reduce `gc_grace_seconds` to purge tombstones faster; factor in repair schedules and the risk of deleted data resurrecting.
- If business expiration checks or audits are needed, store an explicit `expires_at` column and business events. `TTL(...)` only gives remaining seconds **at read time**.

### WRITETIME Does Not Replace Business Version / updatedAt Fields

`WRITETIME` exposes the timestamp Cassandra uses for per-cell conflict resolution, not a complete update history. Client-supplied timestamps, concurrent writers, and clock skew can make cell timestamps diverge from HTTP request arrival order. If you need lost-update prevention or monotonically increasing versions, design explicit versions, CAS/LWT, or event ordering. Never infer from one column's writetime that all other columns were updated together.

### Consistency Levels Do Not Change NULL/UNSET Semantics

`LOCAL_ONE` and `LOCAL_QUORUM` control replica acknowledgment requirements per RF/topology; they do not convert `NULL` into `UNSET`. On a timeout, the client may not know whether a tombstone or mutation was applied; retries must rely on idempotent semantics and stable keys rather than blindly replaying changes.

## 10. Self-Check Questions

**1. Why is `TTL(email)` `null` after the initial seed?** Because the insert did not set a TTL and the lab table has no default TTL. This differs from an email that was deleted.

**2. Why does `WRITETIME(phone)` stay unchanged when updating email?** Because timestamps apply per cell; updating one regular column does not force other regular columns in the partition to receive a new timestamp.

**3. Does a `{"email": null}` payload automatically mean "keep email as is"?** No. The API must define whether a field present with `null` means delete or an input error; if translated into `SET email = null`, Cassandra writes a tombstone.

**4. Can you run `SET phone = UNSET` in cqlsh?** Not with native-protocol UNSET semantics; use prepared statement bind markers and the corresponding driver API.

**5. Why does TTL keep counting down after email is UNSET?** Because no new write touched email, so the cell keeps the expiration deadline computed from its prior write.

**6. Why can't `WRITETIME(email)` read a tombstone's timestamp after deleting email?** The function inspects the write timestamp of a readable live cell value, and does not replace an audit log or internal tombstone inspection tools.

**7. Why are repository-mock tests insufficient?** Because they do not emulate real CQL execution, server-side TTL expiration, timestamp reconciliation, or native-protocol UNSET behavior.

## 11. Practice Completion Checklist

- [ ] Created the lab keyspace/table and seeded a fixed user.
- [ ] Observed TTL/WRITETIME of regular columns using CQL with `WHERE user_id = ?`.
- [ ] Wrote `otp_hint` with a short TTL, measured multiple times, and confirmed expiration.
- [ ] Proved email/display name do not automatically expire alongside OTP.
- [ ] Rewrote one column and compared its writetime against an untouched column.
- [ ] Executed `SET email = null` to observe deletion.
- [ ] Used `BoundStatementBuilder.unset(...)` and `setToNull(...)` in Java.
- [ ] Proved UNSET preserves the old value, writetime, and counting TTL.
- [ ] Proved NULL deletes the target column without altering columns marked UNSET.
- [ ] Ran integration tests on real Cassandra without asserting exact wall-clock TTL values.
- [ ] Verified in practice how Spring Data repository/template maps Java nulls into mutations.
- [ ] Can explain how tombstones affect queries, compaction, and operations.

**Takeaway:** In **Spring Data Cassandra**, a **new value** writes the cell, **NULL** deletes the cell via a tombstone, and **UNSET** skips that column in the mutation. `TTL` reveals remaining lifetime and `WRITETIME` reveals the write timestamp of an existing cell. Mastering these three update states lets you design safe PATCH APIs, test effectively, and avoid unintended tombstones or accidental TTL resets.
