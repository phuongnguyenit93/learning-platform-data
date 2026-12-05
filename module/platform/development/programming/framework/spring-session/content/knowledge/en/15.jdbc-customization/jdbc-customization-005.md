# Storing Attributes as JSON with ConversionService and Matching SQL

Spring Session JDBC stores each session attribute as binary data in the `SPRING_SESSION_ATTRIBUTES` table. By default, attribute data is serialized using Java serialization. When a system needs more observable data, multi-language compatibility, or explicit schema control, you can replace this mechanism with JSON through `ConversionService`.

Switching to JSON involves both conversion directions: object to bytes when writing to the database and bytes to object when restoring the session. At the same time, the column type and SQL statements must be compatible with the data the repository binds into JDBC. A safe approach is typically storing UTF-8 JSON in the existing binary column; if you want to use a native database JSON column type, additional differences in JDBC binding and result types must be handled.

## 1. Where ConversionService Sits in the JDBC Flow

`JdbcIndexedSessionRepository` uses `ConversionService` to convert session attributes during writes and reads. The flow for saving an attribute can be described as follows:

1. The application calls `HttpSession.setAttribute(name, value)`.
2. `SessionRepositoryFilter` records the change and passes the session to the JDBC repository according to the flush/save policy.
3. The repository asks `ConversionService` to convert `value` to `byte[]`.
4. JDBC writes the byte array into the `ATTRIBUTE_BYTES` column.
5. When restoring the session, the repository reads the byte array from the database.
6. `ConversionService` converts the byte array back into an attribute object for the application to use.

```mermaid
flowchart TD
    A[HttpSession attribute object] --> B[ConversionService]
    B --> C[JSON UTF-8 byte array]
    C --> D[SQL INSERT/UPDATE]
    D --> E[(SPRING_SESSION_ATTRIBUTES)]
    E --> F[SQL SELECT]
    F --> G[JSON byte array]
    G --> H[ConversionService]
    H --> I[Object attribute]
```

`ConversionService` is the data-type conversion boundary; the repository still manages session lifecycle, queries, and its transactions. Changing only the serializer does not automatically alter how the repository looks up sessions, computes timeouts, or indexes principals.

## 2. Default JDBC Schema Stores Attributes as Bytes

Spring Session JDBC typically uses two tables:

- `SPRING_SESSION`: session metadata, including ID, creation time, last access time, timeout duration, and principal name.
- `SPRING_SESSION_ATTRIBUTES`: one row per attribute, containing the session primary ID, attribute name, and serialized data.

Illustrative PostgreSQL schema:

```sql
CREATE TABLE SPRING_SESSION (
    PRIMARY_ID CHAR(36) NOT NULL,
    SESSION_ID CHAR(36) NOT NULL,
    CREATION_TIME BIGINT NOT NULL,
    LAST_ACCESS_TIME BIGINT NOT NULL,
    MAX_INACTIVE_INTERVAL INTEGER NOT NULL,
    EXPIRY_TIME BIGINT NOT NULL,
    PRINCIPAL_NAME VARCHAR(100),
    CONSTRAINT SPRING_SESSION_PK PRIMARY KEY (PRIMARY_ID)
);

CREATE UNIQUE INDEX SPRING_SESSION_IX1
    ON SPRING_SESSION (SESSION_ID);
CREATE INDEX SPRING_SESSION_IX2
    ON SPRING_SESSION (EXPIRY_TIME);
CREATE INDEX SPRING_SESSION_IX3
    ON SPRING_SESSION (PRINCIPAL_NAME);

CREATE TABLE SPRING_SESSION_ATTRIBUTES (
    SESSION_PRIMARY_ID CHAR(36) NOT NULL,
    ATTRIBUTE_NAME VARCHAR(200) NOT NULL,
    ATTRIBUTE_BYTES BYTEA NOT NULL,
    CONSTRAINT SPRING_SESSION_ATTRIBUTES_PK
        PRIMARY KEY (SESSION_PRIMARY_ID, ATTRIBUTE_NAME),
    CONSTRAINT SPRING_SESSION_ATTRIBUTES_FK
        FOREIGN KEY (SESSION_PRIMARY_ID)
        REFERENCES SPRING_SESSION (PRIMARY_ID)
        ON DELETE CASCADE
);
```

This is an illustrative schema for PostgreSQL; you must use the exact script matching your project's Spring Session version and database platform. MySQL may use `BLOB`, SQL Server has `VARBINARY(MAX)`, and Oracle has a corresponding LOB type. Do not copy `BYTEA` verbatim to another database system.

The key point is that `ATTRIBUTE_BYTES` is designed to store a byte array. JSON can also be encoded as UTF-8 bytes and stored in this column. That way, the repository still binds `byte[]` in the default manner and the attribute insert/select SQL statements do not need to change merely because the byte payload is now JSON.

## 3. Configuring a Dedicated ConversionService for Spring Session

Spring Session JDBC allows customizing the `ConversionService` used for attributes. In Spring Boot configuration, you can provide a `springSessionConversionService` bean following the convention of the version in use; if configuring `JdbcIndexedSessionRepository` manually, you can set the conversion service directly on the repository via the corresponding API.

Bean configuration example:

```java
@Configuration
class JdbcSessionSerializationConfiguration {

    @Bean("springSessionConversionService")
    ConversionService springSessionConversionService(ObjectMapper objectMapper) {
        GenericConversionService conversionService =
                new GenericConversionService();

        conversionService.addConverter(
                new SessionAttributeToJsonBytesConverter(objectMapper));
        conversionService.addConverter(
                new JsonBytesToSessionAttributeConverter(objectMapper));

        return conversionService;
    }
}
```

The converters must support both conversion directions:

| Source | Target | Role |
|---|---|---|
| Allowed attribute object | `byte[]` | Serialize as UTF-8 JSON for JDBC persistence |
| `byte[]` read from JDBC | Attribute object | Parse JSON and reconstruct an allowed data type |

The bean name, how Spring Boot discovers the bean, and customizer APIs may vary across Spring Boot/Spring Session lines. If configuring manually, confirm that the actual repository receives the right `ConversionService`; do not merely declare an arbitrary bean and assume it is used.

## 4. Designing JSON with an Explicit Type Discriminator

When the repository restores an attribute, it needs to know what type the object belongs to. An `ATTRIBUTE_BYTES` column only holds bytes; a plain JSON object does not necessarily indicate its corresponding Java class. You can use an envelope containing a logical type code and data:

```json
{
  "type": "cart-snapshot-v1",
  "data": {
    "cartId": "CART-204",
    "itemCount": 3
  }
}
```

`type` is an application-defined code, not an arbitrary Java class name. On read, the converter maps this code to an allowlist of DTOs. Example:

```java
Map<String, Class<?>> allowedTypes = Map.of(
        "cart-snapshot-v1", CartSnapshot.class,
        "preferences-v1", UserPreferencesSnapshot.class
);
```

This keeps the storage format more stable when packages or class names change. It also prevents the payload itself from specifying arbitrary classes for the deserializer to instantiate.

Do not enable unrestricted Jackson default typing merely to solve the missing type information problem. Broad polymorphic deserialization can introduce security risks if database records are tampered with or written from an untrusted source. Use a type ID allowlist, schema validation, and payload size limits.

## 5. Example Converter from Object to JSON Byte Array

The write converter should reject unsupported types instead of silently serializing arbitrary objects:

```java
final class SessionAttributeToJsonBytesConverter
        implements Converter<Object, byte[]> {

    private final ObjectMapper mapper;
    private final Map<Class<?>, String> typeIds;

    SessionAttributeToJsonBytesConverter(ObjectMapper mapper) {
        this.mapper = mapper;
        this.typeIds = Map.of(
                CartSnapshot.class, "cart-snapshot-v1",
                UserPreferencesSnapshot.class, "preferences-v1"
        );
    }

    @Override
    public byte[] convert(Object source) {
        String typeId = this.typeIds.get(source.getClass());
        if (typeId == null) {
            throw new IllegalArgumentException(
                    "Unsupported session attribute type: "
                            + source.getClass().getName());
        }

        ObjectNode envelope = this.mapper.createObjectNode();
        envelope.put("type", typeId);
        envelope.set("data", this.mapper.valueToTree(source));

        try {
            return this.mapper.writeValueAsBytes(envelope);
        }
        catch (JsonProcessingException ex) {
            throw new IllegalArgumentException(
                    "Cannot serialize session attribute as JSON", ex);
        }
    }
}
```

`ObjectMapper.writeValueAsBytes` produces a UTF-8 byte array. The example uses exact class mapping to make the allowlist explicit; if subclasses must be supported, design controlled mapping and avoid accepting arbitrary types. Types such as `String`, `Integer`, or `Boolean` can be added to the map with dedicated type IDs if the application genuinely stores them.

If the application stores a `List` or `Map`, prefer a DTO with a defined element type instead of serializing untyped collections. Java type erasure makes safely and accurately restoring `List<Object>` harder than restoring a concrete DTO.

## 6. Example Converter from JSON Byte Array to Object

The read converter should validate the envelope, type ID, and data structure before returning an object:

```java
final class JsonBytesToSessionAttributeConverter
        implements Converter<byte[], Object> {

    private final ObjectMapper mapper;
    private final Map<String, Class<?>> allowedTypes;

    JsonBytesToSessionAttributeConverter(ObjectMapper mapper) {
        this.mapper = mapper;
        this.allowedTypes = Map.of(
                "cart-snapshot-v1", CartSnapshot.class,
                "preferences-v1", UserPreferencesSnapshot.class
        );
    }

    @Override
    public Object convert(byte[] source) {
        try {
            JsonNode root = this.mapper.readTree(source);
            String typeId = root.path("type").asText(null);
            JsonNode data = root.get("data");

            Class<?> targetType = this.allowedTypes.get(typeId);
            if (targetType == null || data == null || data.isNull()) {
                throw new IllegalArgumentException(
                        "Unsupported or invalid session attribute payload");
            }

            return this.mapper.treeToValue(data, targetType);
        }
        catch (IOException ex) {
            throw new IllegalArgumentException(
                    "Cannot deserialize session attribute JSON", ex);
        }
    }
}
```

This is an illustrative converter template. Add input byte-size limits, required-field checks, and appropriate business validation. For corrupted data or unsupported type IDs, reject the payload and handle the session according to a safe policy; never return a default object that could cause an authentication state to be accepted erroneously.

## 7. Matching SQL When JSON Is Stored in a Binary Column

When storing UTF-8 JSON in `ATTRIBUTE_BYTES`, the SQL statements can retain the default structure. PostgreSQL example:

```sql
-- Save or replace an attribute
INSERT INTO SPRING_SESSION_ATTRIBUTES
    (SESSION_PRIMARY_ID, ATTRIBUTE_NAME, ATTRIBUTE_BYTES)
VALUES (?, ?, ?);

-- Read all attributes of a session
SELECT ATTRIBUTE_NAME, ATTRIBUTE_BYTES
FROM SPRING_SESSION_ATTRIBUTES
WHERE SESSION_PRIMARY_ID = ?;
```

The JDBC driver receives the third parameter as a byte array and stores it in `BYTEA`. When reading, the driver returns data as a byte array for `ConversionService` to convert into an object. Session metadata queries continue operating on the `SPRING_SESSION` table as before.

If renaming tables or columns, update both the schema and all SQL used by the repository. Do not edit only the `INSERT` statement and overlook `SELECT`, `UPDATE`, `DELETE`, principal queries, and cleanup. SQL statements must preserve the exact number, order, and types of parameters bound by the repository. With `JdbcIndexedSessionRepository`, use the customization mechanisms supported by the version (such as a repository customizer and corresponding SQL setters) rather than modifying the library directly.

## 8. Should You Use a Native JSON/JSONB Column?

Some databases provide native JSON types, such as PostgreSQL `JSONB` or `JSON` types in certain systems. These types support querying JSON in SQL, indexing by content, and validating structure in the database. However, the default Spring Session JDBC repository works with `byte[]` for `ATTRIBUTE_BYTES`.

Simply changing the column from `BYTEA` to `JSONB` is not enough for proper integration:

- A prepared statement may bind `byte[]` as a binary value instead of JSON text.
- PostgreSQL JDBC may return a `PGobject` for JSONB rather than the `byte[]` the converter expects.
- SQL statements need to cast or bind the JSON data type properly.
- Result mapping needs to convert the native JSON type into the input format `ConversionService` supports.
- Schema, migrations, and all related SQL must be updated.

If the goal is solely storing attributes in JSON format, storing UTF-8 bytes in `BYTEA`/`BLOB` is usually a lower-change and more compatible approach. If you genuinely need to query attribute contents with JSON operators or index JSON fields, design a custom repository/JDBC mapping, or extend SQL customization and row-conversion points tested against the target database. Do not assume `ConversionService` alone suffices to turn a binary column into a native JSON column.

## 9. Customizing SQL Statements and Table Names

`JdbcIndexedSessionRepository` has queries for creating, reading, updating, and deleting sessions, manipulating attributes, looking up by principal, and cleaning up expired sessions. When the schema uses custom table or column names, the entire set of related queries must match the new schema.

Example when renaming tables:

```sql
CREATE TABLE APP_SESSION (
    PRIMARY_ID CHAR(36) NOT NULL PRIMARY KEY,
    SESSION_ID CHAR(36) NOT NULL UNIQUE,
    CREATION_TIME BIGINT NOT NULL,
    LAST_ACCESS_TIME BIGINT NOT NULL,
    MAX_INACTIVE_INTERVAL INTEGER NOT NULL,
    EXPIRY_TIME BIGINT NOT NULL,
    PRINCIPAL_NAME VARCHAR(100)
);

CREATE INDEX APP_SESSION_EXPIRY_IX ON APP_SESSION (EXPIRY_TIME);
CREATE INDEX APP_SESSION_PRINCIPAL_IX ON APP_SESSION (PRINCIPAL_NAME);

CREATE TABLE APP_SESSION_ATTRIBUTES (
    SESSION_PRIMARY_ID CHAR(36) NOT NULL,
    ATTRIBUTE_NAME VARCHAR(200) NOT NULL,
    ATTRIBUTE_BYTES BYTEA NOT NULL,
    PRIMARY KEY (SESSION_PRIMARY_ID, ATTRIBUTE_NAME),
    FOREIGN KEY (SESSION_PRIMARY_ID)
        REFERENCES APP_SESSION (PRIMARY_ID) ON DELETE CASCADE
);
```

The table name can be configured via properties or repository customization depending on the version. If only renaming the tables while keeping columns and data types unchanged, the default SQL can be adjusted via the repository's table-name support. If renaming columns, changing types, or altering relationships, configure the corresponding SQL through the provided API or implement a custom repository.

When writing custom SQL, preserve the repository's semantics:

- `SESSION_ID` must be unique so one ID maps to one session.
- `PRIMARY_ID` must link properly to the attributes table.
- Update operations must update `LAST_ACCESS_TIME`, `MAX_INACTIVE_INTERVAL`, and `EXPIRY_TIME` properly.
- Principal queries must use the `PRINCIPAL_NAME` column to support `FindByIndexNameSessionRepository`.
- Cleanup must delete expired sessions and related attributes without leaving orphaned data.
- Statements must preserve the parameter order and data types expected by the repository.

Do not replace SQL with a simplistic query that only stores `ATTRIBUTE_BYTES` while omitting foreign keys, indexes, or expiry metadata. Those details are necessary for sessions to work correctly with multiple instances.

## 10. Managing Schema with Migrations

In production, manage the session schema with Flyway or Liquibase. A migration must create tables, primary keys, unique indexes, expiry/principal indexes, and foreign keys tailored to the database.

Boot configuration example when the schema is already managed by migrations:

```yaml
spring:
  session:
    jdbc:
      initialize-schema: never
      table-name: APP_SESSION
```

The `table-name` property and namespace location may differ by Boot version. Check configuration metadata before deploying. Avoid letting individual instances run schema initialization in a multi-instance environment, as concurrent startups can race on DDL or make migrations hard to control.

When switching the attribute format from Java serialization to JSON, existing data in `ATTRIBUTE_BYTES` does not convert automatically. If the application deploys a new version that only reads JSON while Redis/JDBC still holds Java serialization, old sessions can fail to restore. Choose a transition strategy:

1. Support reading both old and new formats in parallel during a transition window, if it can be done safely.
2. Use a version marker to distinguish payloads; do not guess formats simply by catching all exceptions and trying multiple deserializers uncontrollably.
3. Migrate data in batches or let old sessions reach their TTL before dropping support for the old format.
4. Plan for rolling deployments when old and new instances run simultaneously.
5. Test rollback: older versions may not read new JSON, so coordinate rollout order and writes.

If existing sessions do not need to be preserved, you can proactively invalidate old sessions and ask users to log in again at cutover time. This is often simpler than maintaining two serializers long-term.

## 11. Security and JSON Data Limits

JSON is easier to inspect than Java byte streams, but it is not automatically safe. Protect the parsing and type-mapping pipeline:

- Allow only defined DTOs and type IDs.
- Do not enable broad Jackson default typing on untrusted session data.
- Limit byte size, JSON nesting depth, element counts, and string lengths.
- Validate required fields and values after parsing.
- Do not store passwords, access tokens, or sensitive data unnecessarily.
- Protect the database with dedicated accounts, least privilege, network isolation, and TLS.
- Do not log plaintext session payloads or raw session IDs.

If an untrusted service has write access to the session table, it can alter valid JSON to manipulate business state even when the deserializer only permits DTOs. An allowlist protects object types; database authorization and integrity checks protect data provenance. These two layers address different risks.

## 12. Round-Trip and SQL Testing

An integration test suite should verify both conversion and the repository:

1. Create a session and set an allowed DTO, such as `CartSnapshot`.
2. Save the session through `JdbcIndexedSessionRepository`.
3. Verify that `ATTRIBUTE_BYTES` contains UTF-8 JSON with the expected type ID rather than a Java serialization stream.
4. Reload the session via the repository and confirm the DTO has the exact values.
5. Verify that an unsupported type ID is rejected.
6. Test malformed JSON, oversized payloads, and missing required fields.
7. Confirm principal-based lookup queries still work.
8. Confirm session deletion also deletes attributes via foreign key/cascade.
9. Test expired session cleanup and database indexes.
10. Verify that a new-version instance can read data written by another instance.

Do not test the converter in isolation alone. The converter may work while the repository uses the wrong bean, SQL binds the wrong type, or the schema mismatches. Include at least one integration test using the same database engine as the deployment environment or a compatible container version.

## 13. Common Errors and Diagnostics

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Attributes remain Java-serialized | Repository is using the default conversion service or custom bean was not injected | Check bean name, customizer, and actual repository |
| Converter not found error | Missing converter for Object → `byte[]` or `byte[]` → Object | Check both conversion directions and the target types required by the repository |
| JSON saves but fails to read back | Missing type ID, schema changed, or decoder lacks matching DTO | Check envelope, allowlist, and schema version |
| Native JSON column bind error | JDBC driver receives `byte[]` instead of JSON/JSONB type | Check SQL cast, JDBC parameters, and row mapping |
| Missing column or table error | Migrations out of sync with `table-name`/SQL | Compare actual schema against all repository queries |
| New instance reads fine, old instance fails | Two versions have incompatible attribute formats | Design a versioned transition or controlled rollout |
| Session loses attributes or fails on delete | Incorrect foreign key/cascade or custom delete SQL | Check delete order and table relationships |
| Cannot find session by principal | Incorrect principal SQL query or `PRINCIPAL_NAME` index | Check column, index, and how principal is stored |

When debugging, record converter type, serializer version, table name, and SQL error codes. Do not log session contents, byte payloads, or full session IDs. For large databases, inspect execution plans and indexes for `SESSION_ID`, `EXPIRY_TIME`, and `PRINCIPAL_NAME`; avoid full-table scans on the attributes table to search JSON data unless appropriate indexes are designed.

## 14. Practical Implementation Workflow

1. Identify the attribute types that truly need storage and model them as small, stable DTOs.
2. Choose a JSON envelope format with an explicit type ID and a type allowlist.
3. Write bidirectional Object ↔ `byte[]` converters and register them in the `ConversionService` actually used by the JDBC repository.
4. Keep `ATTRIBUTE_BYTES` as a binary column if you only need to store JSON; choose the type matching your database platform.
5. If renaming tables/columns or using a native JSON type, update the schema and all corresponding SQL/binding/row mappings.
6. Manage the schema with migrations; verify indexes, primary keys, and foreign keys.
7. Plan compatibility for legacy data and rolling deployments.
8. Test round-trips through the repository, principal lookup, expiry cleanup, and multiple instances.
9. Monitor conversion errors, SQL errors, session size, and database latency after deployment.

## 15. Technical Conclusion

`ConversionService` enables `JdbcIndexedSessionRepository` to convert session attributes between application objects and database-stored bytes. When using JSON, design an envelope with an explicit allowed type ID, bidirectional converters, and stable DTOs. Storing UTF-8 JSON in a `BYTEA`/`BLOB` `ATTRIBUTE_BYTES` column typically preserves default SQL binding and reduces required changes.

If you want to use native JSON/JSONB columns or rename columns, you must customize the schema, SQL, JDBC binding, and result mapping together; replacing the converter alone is insufficient. In all cases, preserve keys, indexes, expiry metadata, and attribute relationships so the repository continues managing sessions accurately. Testing through the real repository and across application versions is essential before deploying JSON serialization in a multi-instance environment.
