# PRIMARY_ID, SESSION_ID, and the Meaning of Each Identifier

In Spring Session JDBC, a session is typically represented by two distinct identifiers in the **SPRING_SESSION** table: **PRIMARY_ID** and **SESSION_ID**. These two columns do not share the same role. **PRIMARY_ID** is the internal primary key of the session record in the database; **SESSION_ID** is the session identifier that the client sends in a cookie or HTTP header so the server can locate the session on subsequent requests.

Separating these two identifiers helps Spring Session maintain stable data relationships in JDBC, especially when the session ID is rotated after authentication to protect against session fixation. Misunderstanding the two columns can cause an application to design foreign keys incorrectly, query the wrong record, break session attribute links, or inadvertently expose internal identifiers.

This lesson focuses on **JdbcIndexedSessionRepository** and Spring Session's standard JDBC schema. Table names, data types, and SQL statements can be customized by database management system and version, yet the distinction between the internal primary key and the session ID remains an essential principle to grasp.

## 1. Two Identifiers Solve Two Different Needs

An HTTP request needs to carry a value so the server can recognize the client's session. In cookie configuration, the browser sends the session ID in a cookie; with a header resolver, the client sends the ID in a header. Spring Session takes that value and looks up the session record in the repository.

On the JDBC side, the database also needs a stable key to identify the session record and link child tables. That is the role of **PRIMARY_ID**.

| Identifier | Primary role | Where used | Sent to client? |
|---|---|---|---|
| **PRIMARY_ID** | Internal primary key of a session record in JDBC | Primary key of **SPRING_SESSION**, foreign key from attributes table | No |
| **SESSION_ID** | Session identifier in the client–server exchange protocol | Cookie/header and lookup condition in the repository | Yes, as a credential to protect |
| User ID / principal name | User or account identity in business logic | Spring Security, per-principal session lookup, account logic | Does not replace the two IDs above |

You can picture it as:

    Client
      |
      | Cookie / Header containing SESSION_ID
      v
    Spring Session
      |
      | Look up record by SESSION_ID
      v
    SPRING_SESSION
      |
      | PRIMARY_ID
      v
    SPRING_SESSION_ATTRIBUTES

**SESSION_ID** locates the session from the request. Once the record is found, **PRIMARY_ID** lets the database link the session record with attributes stored in the child table.

## 2. SESSION_ID: The Client-Facing Exchange Identifier

**SESSION_ID** is the value representing the session across HTTP requests. The client receives the ID from the response—usually via a **SESSION** cookie or a header configured by **HttpSessionIdResolver**—and sends it back on subsequent requests.

Example request using a cookie:

~~~http
GET /account HTTP/1.1
Host: app.example.test
Cookie: SESSION=<session-id>
~~~

Example request using a header:

~~~http
GET /account HTTP/1.1
Host: api.example.test
X-Auth-Token: <session-id>
~~~

The **<session-id>** value is a placeholder. The actual ID is generated and managed by Spring Session. When the repository receives a request, it uses the session ID to find the matching session.

Key characteristics to remember:

- A session ID is tied to a specific session, not a user account.
- One principal can hold multiple session IDs across multiple devices.
- A session ID may be rotated under session fixation protection policies.
- Once a session is invalidated or expired, the old ID can no longer restore a valid session.
- A session ID is sensitive information; anyone holding a valid ID can hijack the session.

Never place session IDs in URLs, logs, trace tags, or error messages. When verifying requests, only confirm that the header/cookie was sent and the server restored the session without printing the full ID value.

## 3. PRIMARY_ID: Internal Primary Key of the JDBC Record

In the standard schema, **PRIMARY_ID** is the primary key of the **SPRING_SESSION** table. This column is used to stably identify a row in the database and serve as the reference target for session attribute records.

Conceptual structure example:

~~~sql
CREATE TABLE SPRING_SESSION (
    PRIMARY_ID CHAR(36) NOT NULL,
    SESSION_ID CHAR(36) NOT NULL,
    CREATION_TIME BIGINT NOT NULL,
    LAST_ACCESS_TIME BIGINT NOT NULL,
    MAX_INACTIVE_INTERVAL INT NOT NULL,
    EXPIRY_TIME BIGINT NOT NULL,
    PRINCIPAL_NAME VARCHAR(100),
    CONSTRAINT SPRING_SESSION_PK PRIMARY KEY (PRIMARY_ID)
);
~~~

In the standard schema, **PRIMARY_ID** is typically a UUID stored as a 36-character string. It is a storage identifier managed by Spring Session, not an auto-increment number or account ID. Custom schemas may use a different data type if the repository and SQL statements are configured accordingly.

Roles of **PRIMARY_ID**:

1. Uniquely identifies a session row in **SPRING_SESSION**.
2. Acts as the referenced key from the **SPRING_SESSION_ATTRIBUTES** table.
3. Keeps the relationship between a session and its attributes stable when **SESSION_ID** changes.
4. Allows the repository to update or delete session data by its internal storage identifier.

Regular business code does not need to know **PRIMARY_ID**. When working through **HttpSession**, **SessionRepository**, or Spring Security, code uses the session ID and corresponding APIs. Do not query **PRIMARY_ID** yourself and send that value to clients.

## 4. Relationship Between the Two JDBC Tables

Standard Spring Session JDBC typically stores session metadata in **SPRING_SESSION** and attributes in **SPRING_SESSION_ATTRIBUTES**.

The attributes table has the general structure:

~~~sql
CREATE TABLE SPRING_SESSION_ATTRIBUTES (
    SESSION_PRIMARY_ID CHAR(36) NOT NULL,
    ATTRIBUTE_NAME VARCHAR(200) NOT NULL,
    ATTRIBUTE_BYTES BLOB NOT NULL,
    CONSTRAINT SPRING_SESSION_ATTRIBUTES_PK
        PRIMARY KEY (SESSION_PRIMARY_ID, ATTRIBUTE_NAME),
    CONSTRAINT SPRING_SESSION_ATTRIBUTES_FK
        FOREIGN KEY (SESSION_PRIMARY_ID)
        REFERENCES SPRING_SESSION(PRIMARY_ID)
        ON DELETE CASCADE
);
~~~

The **BLOB** type in this example fits certain database engines; PostgreSQL typically uses **BYTEA**. Use the schema script bundled with your exact module and project dialect. Do not copy column types verbatim from an example into every database.

Primary relationships:

- **SPRING_SESSION.PRIMARY_ID** is the session's primary key.
- **SPRING_SESSION_ATTRIBUTES.SESSION_PRIMARY_ID** is the foreign key pointing to **PRIMARY_ID**.
- A session can have many attributes, each identified by the pair **SESSION_PRIMARY_ID** and **ATTRIBUTE_NAME**.
- When a session row is deleted, **ON DELETE CASCADE** in the matching schema can delete related attribute rows.

Because the foreign key references **PRIMARY_ID**, attribute rows do not need to reference **SESSION_ID** directly. This is important when the session ID is rotated: the relationship between the session record and its attributes remains anchored on the internal primary key.

## 5. Why Not Use SESSION_ID as the Primary Key?

At first glance, using **SESSION_ID** as the primary key looks simpler because the client already sends this value on every request. However, the session ID can change during a session's lifecycle, such as right after a user logs in successfully.

If the primary key were also the rotating ID, rotating the ID could force foreign key updates across the attributes table and auxiliary tables. That complicates data relationships and increases the risk of inconsistent updates.

Separating **PRIMARY_ID** and **SESSION_ID** solves this:

- **PRIMARY_ID** keeps internal database relationships stable.
- **SESSION_ID** can be replaced whenever the client-facing identifier needs rotation.
- The attributes table continues referencing the same **PRIMARY_ID**.
- Client-driven lookups still use **SESSION_ID**, without needing to know the internal primary key.

Example before changing the session ID:

| Column | Illustrative value |
|---|---|
| **PRIMARY_ID** | **p-7f21...** |
| **SESSION_ID** | **s-a111...** |

After Spring Security requests a session ID change:

| Column | Illustrative value |
|---|---|
| **PRIMARY_ID** | **p-7f21...** |
| **SESSION_ID** | **s-b222...** |

**PRIMARY_ID** does not change over the record's lifecycle; **SESSION_ID** is replaced with a new value. Attribute records remain linked to **p-7f21...**.

The values above merely illustrate the relationship, not a fixed ID format that applications should generate manually.

## 6. Flow for Creating a Session and Saving Attributes

When an application creates a new session, Spring Session JDBC must generate identifiers for the internal record and the session ID. The repository saves session metadata into **SPRING_SESSION**, then saves attributes into **SPRING_SESSION_ATTRIBUTES** linked to **PRIMARY_ID**.

High-level flow:

1. A controller or Spring Security calls **request.getSession()** and creates a new session.
2. Spring Session generates **SESSION_ID** so the client can identify the session.
3. The repository has **PRIMARY_ID** to identify the session row in JDBC.
4. Metadata is saved into **SPRING_SESSION**.
5. Attributes such as **cart**, **locale**, or **SPRING_SECURITY_CONTEXT** are serialized and stored in **SPRING_SESSION_ATTRIBUTES**.
6. **SESSION_PRIMARY_ID** on each attribute receives the parent row's **PRIMARY_ID**.
7. The response sends **SESSION_ID** to the client via a cookie or header.

Example of a controller needing no knowledge of the two internal identifiers:

~~~java
@PostMapping("/cart")
public ResponseEntity<Void> saveCart(HttpServletRequest request) {
    HttpSession session = request.getSession();
    session.setAttribute("cartCount", 3);

    return ResponseEntity.noContent().build();
}
~~~

The controller only interacts with **HttpSession**. Spring Session handles saving metadata, IDs, and attributes according to the JDBC schema. Do not manually generate **PRIMARY_ID** or write to both tables with JDBC inside a controller.

## 7. Flow for Looking Up a Session from a Request

When the client sends back **SESSION_ID**, Spring Session uses that ID to look up the matching record. Conceptually, the process consists of:

1. **HttpSessionIdResolver** reads the session ID from the cookie or header.
2. **SessionRepositoryFilter** passes the ID to the repository.
3. The JDBC repository locates the row in **SPRING_SESSION** by **SESSION_ID**.
4. From the located row, the repository obtains **PRIMARY_ID**.
5. The repository uses **PRIMARY_ID** to load attribute rows from **SPRING_SESSION_ATTRIBUTES**.
6. Attribute bytes are deserialized into objects in the JVM.
7. The application continues processing the request with the restored **HttpSession**.

Illustrative lookup query example:

~~~sql
SELECT PRIMARY_ID, SESSION_ID, CREATION_TIME,
       LAST_ACCESS_TIME, MAX_INACTIVE_INTERVAL,
       EXPIRY_TIME, PRINCIPAL_NAME
FROM SPRING_SESSION
WHERE SESSION_ID = ?;
~~~

Once **PRIMARY_ID** is obtained, the repository can load attributes:

~~~sql
SELECT ATTRIBUTE_NAME, ATTRIBUTE_BYTES
FROM SPRING_SESSION_ATTRIBUTES
WHERE SESSION_PRIMARY_ID = ?;
~~~

This SQL is illustrative to explain the data relationship. Actual queries, how last access time is updated, expiration handling, and batching strategies depend on the repository and version. Do not replace the repository's internal SQL statements without understanding the implementation's contract.

## 8. What Happens When the Session ID Is Changed?

Spring Security provides session fixation protection strategies. After successful authentication, a strategy may request changing the session ID so an attacker cannot keep using an ID known before login.

With Spring Session JDBC, this operation involves **SESSION_ID**. The repository updates the client-exchanged ID on the current session row. **PRIMARY_ID** remains the internal primary key, so attribute rows continue referencing the same parent record.

High-level flow:

    Before authentication:
      PRIMARY_ID = P-1
      SESSION_ID = S-OLD
      ATTRIBUTES -> SESSION_PRIMARY_ID = P-1

    After session ID change:
      PRIMARY_ID = P-1
      SESSION_ID = S-NEW
      ATTRIBUTES -> SESSION_PRIMARY_ID = P-1

The client must receive the new ID in the response and replace the old ID. The next request sends **S-NEW**; the repository finds the row by the new **SESSION_ID**, then loads attributes by the existing **PRIMARY_ID**.

Do not change **SESSION_ID** via direct SQL while the application is running. Direct modification may fail to update the response cookie/header, internal caches, events, or other auxiliary structures. Let Spring Security and Spring Session perform ID rotation through supported APIs.

## 9. Deleting a Session and Deleting Related Attributes

When a user logs out or the application calls **session.invalidate()**, the repository must delete the session. From a relational data standpoint, deleting the parent row in **SPRING_SESSION** must handle child attribute rows.

If the schema has an **ON DELETE CASCADE** foreign key, the database deletes the **SPRING_SESSION_ATTRIBUTES** rows referencing the corresponding **PRIMARY_ID**. If a custom schema lacks cascade delete, deletion statements or workflows must handle the child table first or follow the strategy supported by the repository.

Items to verify:

- The foreign key points to the exact **SPRING_SESSION.PRIMARY_ID**.
- The data type of **SESSION_PRIMARY_ID** is compatible with **PRIMARY_ID**.
- Table/column names match the SQL schema used by the repository.
- Deleting a session through the repository removes both metadata and attributes.
- Expired session records are cleaned up by the corresponding cleanup task.

Do not arbitrarily delete only the **SPRING_SESSION** row with SQL and leave orphaned attributes behind if the database lacks cascading. Conversely, do not delete from **SPRING_SESSION_ATTRIBUTES** by **SESSION_ID**, because the child table links via **SESSION_PRIMARY_ID**.

## 10. Important Constraints and Indexes

The standard JDBC schema uses constraints to protect the relationship between the two identifiers:

| Constraint / index | Purpose |
|---|---|
| Primary key on **PRIMARY_ID** | Guarantees every session row has a unique internal key |
| Unique constraint/index on **SESSION_ID** | Prevents two session rows from sharing the same client ID |
| Index on **EXPIRY_TIME** | Supports finding and cleaning up expired sessions |
| Index on **PRINCIPAL_NAME** (if supported by schema) | Supports querying sessions by principal |
| Primary key on (**SESSION_PRIMARY_ID**, **ATTRIBUTE_NAME**) | Each attribute name appears only once per session |
| Foreign key from **SESSION_PRIMARY_ID** to **PRIMARY_ID** | Ensures attributes belong to a valid session row |

**SESSION_ID** must be unique because the repository looks up sessions from the value sent by the client. If two rows shared the same **SESSION_ID**, lookups could no longer identify a unique session, leading to data errors or unpredictable behavior.

**PRIMARY_ID** must remain the primary key because all attribute rows depend on it. Do not drop or alter this constraint merely because application code does not query that column directly.

## 11. Common Misconceptions

| Misconception | Consequence | Correct understanding |
|---|---|---|
| Thinking **PRIMARY_ID** is the cookie session ID | Application might mistakenly send the internal key to clients | Clients exchange **SESSION_ID** |
| Thinking **SESSION_ID** is the table's primary key | Foreign key design and ID rotation are easily broken | **PRIMARY_ID** is the PK; **SESSION_ID** normally has a unique constraint |
| Using user ID in place of **SESSION_ID** | Multiple sessions of the same user collapse into one | One user can have many session IDs |
| Linking the attributes table using **SESSION_ID** | Changing the session ID complicates or breaks links | **SESSION_PRIMARY_ID** references **PRIMARY_ID** |
| Manually editing both IDs via SQL | May bypass repository logic and response updates | Use Spring Session/Spring Security APIs |
| Deleting parent row without handling child rows | May leave orphaned attributes if cascade is absent | Keep proper foreign keys and deletion policies |
| Logging **PRIMARY_ID** or exposing it in APIs | Leaks internal details and increases schema coupling | Keep internal IDs inside the persistence layer |

Another key point: **PRIMARY_ID** is not an authentication secret. However, not sending it to clients does not mean it can be casually exposed in logs or APIs. Keeping it confined to the persistence layer reduces coupling and avoids leaking internal details.

## 12. Schema Customization and Migrations

Spring Session provides schema scripts for supported database management systems. When using the default schema, initialize with the exact script for the running dialect. If an organization needs to rename tables, change data types, or add constraints, the repository's SQL statements must be customized accordingly.

During schema migrations:

- Keep **PRIMARY_ID** as a stable primary key.
- Keep **SESSION_ID** unique so repository lookups remain unambiguous.
- Keep the foreign key from **SESSION_PRIMARY_ID** to **PRIMARY_ID**.
- Ensure compatible data types on both sides of the foreign key.
- Keep necessary indexes for expiration and principal lookups.
- Verify **ON DELETE CASCADE** or an equivalent attribute deletion mechanism.
- Run migrations on a data copy before applying to production.
- Check rollback plans if altering column types or column names.

Do not rename **PRIMARY_ID** or **SESSION_ID** solely to match internal application naming conventions without updating the repository SQL. Column names are part of the contract between the repository and the schema. If a custom schema is required, use the customization mechanism supported by Spring Session and test against the actual database.

## 13. Diagnosing Errors Using the Two Identifiers

When a session cannot be restored, determine whether the failure occurs at the session lookup step or the attribute loading step.

| Symptom | Area to inspect |
|---|---|
| Request sends cookie/header but repository finds no session | **SESSION_ID** value, cookie path/domain, resolver, and **SPRING_SESSION** row |
| Query by **SESSION_ID** returns no row | Session expired/deleted, wrong ID, or lost data |
| Session row exists but attributes fail to load | **PRIMARY_ID**, foreign key, and **SPRING_SESSION_ATTRIBUTES** table |
| Unique constraint violation when writing session | Duplicate **SESSION_ID** or competing/stale data not properly cleaned |
| Foreign key violation when saving attributes | **SESSION_PRIMARY_ID** does not point to an existing **PRIMARY_ID** |
| Session lost on next request after session ID change | Client has not received/sent new ID or rotation did not complete |
| Session deleted but attribute rows remain | Missing cascade or cleanup process fails to delete child table |

You can use read-only queries to inspect the relationship:

~~~sql
SELECT PRIMARY_ID, SESSION_ID, EXPIRY_TIME
FROM SPRING_SESSION
WHERE SESSION_ID = ?;
~~~

Then use the **PRIMARY_ID** found:

~~~sql
SELECT SESSION_PRIMARY_ID, ATTRIBUTE_NAME
FROM SPRING_SESSION_ATTRIBUTES
WHERE SESSION_PRIMARY_ID = ?;
~~~

In production, diagnostic queries should be tightly permissioned, avoiding selecting or printing **ATTRIBUTE_BYTES** because that data may contain `SecurityContext` and sensitive details. Do not place full session IDs in tickets or logs; use masked values or hashes when cross-referencing is needed.

## 14. Testing PRIMARY_ID and SESSION_ID Behavior

Test against a real database or an integration environment compatible with the production dialect. A mock repository cannot verify constraints, foreign keys, and real SQL queries.

Cases to include:

1. Create a session via **HttpSession**, confirm a row exists in **SPRING_SESSION**.
2. Confirm **PRIMARY_ID** is unique and **SESSION_ID** has a unique constraint.
3. Write a session attribute, confirm the attribute row references the parent row's **PRIMARY_ID**.
4. Send a follow-up request with **SESSION_ID**, confirm the repository locates the right session and loads the attribute.
5. Rotate the session ID after authentication, confirm **SESSION_ID** changes while **PRIMARY_ID** and attribute links remain stable.
6. Send the old ID after rotation, confirm the old ID no longer restores the session.
7. Invalidate the session, confirm the parent row and attribute rows are deleted per the schema.
8. Let a session expire, confirm cleanup properly handles parent and child rows.
9. Attempt to insert duplicate **SESSION_ID** data, confirm the unique constraint rejects it.
10. Test schema migrations on a copy of existing data before rollout.

In addition to database tests, run end-to-end HTTP tests through **SessionRepositoryFilter**. That confirms the cookie or header carries **SESSION_ID**, while **PRIMARY_ID** remains completely inside the storage layer.

## 15. Design and Operational Rules

When working with Spring Session JDBC, follow these principles:

- Use **SESSION_ID** for session identification from requests and repository APIs.
- Keep **PRIMARY_ID** as the stable internal key for the session row.
- Use **SESSION_PRIMARY_ID** to link attributes to the parent row.
- Never send **PRIMARY_ID** to clients and never use it in place of the session ID.
- Never use a user ID as either of these persistence identifiers.
- Never manually edit or delete rows with SQL during normal business flows.
- Keep unique constraints, primary keys, foreign keys, and indexes aligned with the repository schema.
- Protect the session ID like a credential and restrict permissions to read session data.
- Test ID rotation, expiration, invalidation, and schema migrations.

In multi-instance environments, all instances must use the same session database or cluster and the same schema interpretation. If one instance uses a different schema, it may fail to find rows by **SESSION_ID**, fail to load attributes by **PRIMARY_ID**, or fail writes due to incompatible constraints. Schema migrations must be rolled out in a safe order before different application versions access them concurrently.

## Conclusion

In Spring Session JDBC, **SESSION_ID** is the session identifier sent by the client via cookie or header so the repository can locate the session. **PRIMARY_ID** is the stable internal primary key of the **SPRING_SESSION** row, and also the key referenced by **SPRING_SESSION_ATTRIBUTES** via **SESSION_PRIMARY_ID**. Separating these two identifiers allows the session ID to rotate while keeping the relationship between the session and its attributes intact. Use Spring Session APIs to create, look up, rotate, and delete sessions; preserve schema constraints; never send **PRIMARY_ID** to clients; and test both the HTTP flow and JDBC relationships when deploying across multiple instances.
