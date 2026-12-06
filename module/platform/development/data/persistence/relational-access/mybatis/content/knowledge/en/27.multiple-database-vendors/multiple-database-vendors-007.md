# Mapping JSON Data or Vendor-Specific Types with TypeHandler

`TypeHandler` is the conversion point between a Java value and how JDBC writes/reads that value. For JSON, UUID, database-specific enums, or types lacking a uniform JDBC representation, handlers keep driver details in the persistence layer instead of leaking them into business models.

A proper handler aligns three contracts: Java type, column data representation, and the JDBC API supported by the driver. Sharing the name "JSON" does not mean PostgreSQL, MySQL, Oracle, and SQL Server accept the same object or the same `JdbcType`.

## 1. Separate Business Models from Driver Types

Example extended product attributes:

```json
{
  "labels": {"color": "blue", "size": "M"},
  "tags": ["sale", "summer"]
}
```

The Java model can use clear types:

```java
package example.catalog;

import java.util.List;
import java.util.Map;

public class ProductMetadata {
    private Map<String, String> labels;
    private List<String> tags;

    public Map<String, String> getLabels() {
        return labels;
    }

    public void setLabels(Map<String, String> labels) {
        this.labels = labels;
    }

    public List<String> getTags() {
        return tags;
    }

    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
```

The model does not need to contain `PGobject`, driver JSON classes, or a JDBC connection. Those details belong in a handler or an appropriate persistence component.

A `Map<String, Object>` is more flexible but also widens the runtime types that can appear. When data has a stable structure, a strongly typed model usually makes contract checking and schema evolution easier.

## 2. JSON Has Multiple Storage Forms Across Vendors

| Environment | Common Storage Form | Points to Check |
|---|---|---|
| PostgreSQL | `json` or `jsonb` | Accepted input type, `PGobject`, JDBC `OTHER`, JSON operators and indexes |
| MySQL | JSON column | String/value binding per driver and how the server validates JSON |
| Oracle | JSON type or representations such as CLOB/BLOB with JSON contracts | Server/driver version, API, and actual read/write type handling |
| SQL Server | Many schemas use `NVARCHAR` with JSON check rules; other capabilities depend on version | Unicode, JSON functions, and deployed column type |

Do not choose `JdbcType.OTHER` for every vendor simply because the data is JSON in business terms. `JdbcType` describes the JDBC binding contract, not a generic business label.

Conversely, a column storing text does not mean the application can skip JSON validation. Decide who validates structure, size limits, and accepted fields.

## 3. Define the Null and Invalid Data Contract

The following values do not inherently mean the same thing:

| Value | Meanings That May Need Distinguishing |
|---|---|
| SQL `NULL` | Column has no value |
| JSON `null` | A JSON null literal stored in the column |
| `{}` | An empty JSON object |
| `{"tags": null}` | Object exists; one property is null |
| Empty string | Not a valid JSON object per the example contract |

This guide adopts the rule: SQL null maps to Java null; a non-null column value must decode into `ProductMetadata`, rejecting root-level JSON null.

Other rules can still be valid, provided they are expressed in the model and tested. Do not let a handler accidentally collapse states the business needs to tell apart.

Similarly, decide how to handle unknown or missing JSON fields. JSON library settings can be strict or lenient, but must be consistent across read/write paths.

## 4. TypeHandler Example for PostgreSQL jsonb

The following example uses Jackson 2 APIs (`com.fasterxml.jackson...`) and the PostgreSQL JDBC driver. Projects using another JSON library must adjust the APIs accordingly without mixing classes from different library generations.

```java
package example.catalog.persistence;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import example.catalog.ProductMetadata;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;
import org.postgresql.util.PGobject;

@MappedTypes(ProductMetadata.class)
@MappedJdbcTypes(value = JdbcType.OTHER, includeNullJdbcType = true)
public final class PostgresMetadataTypeHandler
        extends BaseTypeHandler<ProductMetadata> {

    private final ObjectMapper objectMapper;

    public PostgresMetadataTypeHandler(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public void setNonNullParameter(PreparedStatement statement,
                                    int index,
                                    ProductMetadata parameter,
                                    JdbcType jdbcType) throws SQLException {
        try {
            PGobject value = new PGobject();
            value.setType("jsonb");
            value.setValue(objectMapper.writeValueAsString(parameter));
            statement.setObject(index, value);
        } catch (JsonProcessingException ex) {
            throw new SQLException("Failed to encode product metadata", ex);
        }
    }

    @Override
    public ProductMetadata getNullableResult(ResultSet resultSet,
                                              String columnName)
            throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public ProductMetadata getNullableResult(ResultSet resultSet,
                                              int columnIndex)
            throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public ProductMetadata getNullableResult(CallableStatement statement,
                                              int columnIndex)
            throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private ProductMetadata decode(String json) throws SQLException {
        if (json == null) {
            return null;
        }

        try {
            ProductMetadata value =
                    objectMapper.readValue(json, ProductMetadata.class);
            if (value == null) {
                throw new SQLException("Metadata does not accept root JSON null");
            }
            return value;
        } catch (JsonProcessingException ex) {
            throw new SQLException("Failed to decode product metadata", ex);
        }
    }
}
```

`PGobject` describes a PostgreSQL value with type name `jsonb`; this is a driver-specific detail, not a shared JDBC object across all databases.

If the column is `json` instead of `jsonb`, design and verify the corresponding binding. Do not just rename the handler while keeping a type name that no longer matches the schema.

The handler holds a configured `ObjectMapper`, does not mutate JSON settings per request, and stores no per-row state in fields. Shared conversion objects must be used safely across concurrent calls.

## 5. Registering an Instance with Dependencies in Spring Boot

The handler above receives `ObjectMapper` via constructor, so it must be created through a path able to supply that dependency:

```java
@Configuration
public class PostgresJsonConfig {

    @Bean
    public PostgresMetadataTypeHandler postgresMetadataTypeHandler(
            ObjectMapper objectMapper) {
        return new PostgresMetadataTypeHandler(objectMapper);
    }
}
```

The example assumes an `ObjectMapper` bean compatible with the Jackson API in use and that the starter is building the PostgreSQL factory via handler-bean integration.

Do not simultaneously add package scanning for the same class expecting MyBatis to construct an instance with Spring dependencies. When instantiating a handler directly from a class, MyBatis does not inject arbitrary Spring constructor dependencies.

For manual factories, pass the exact instance to the factory:

```java
factoryBean.setTypeHandlers(postgresMetadataTypeHandler);
```

This must sit on the intended factory-creation path. A handler bean existing in the context does not prove every factory uses it.

## 6. Mapping Parameters and Results

Suppose `product.metadata` is a `jsonb` column and model `ProductRow` has property `ProductMetadata metadata`:

```xml
<resultMap id="productMap" type="example.catalog.ProductRow">
    <id property="id" column="id"/>
    <result property="metadata"
            column="metadata"
            javaType="example.catalog.ProductMetadata"
            jdbcType="OTHER"/>
</resultMap>

<select id="findById" resultMap="productMap">
    SELECT id, metadata
    FROM product
    WHERE id = #{id}
</select>

<update id="updateMetadata">
    UPDATE product
    SET metadata = #{metadata,javaType=example.catalog.ProductMetadata,jdbcType=OTHER}
    WHERE id = #{id}
</update>
```

The mapper can declare:

```java
ProductRow findById(@Param("id") long id);

int updateMetadata(@Param("id") long id,
                   @Param("metadata") ProductMetadata metadata);
```

Statements reside in the right namespace and the handler is registered for the matching Java type/JDBC type. You can specify `typeHandler` explicitly in mappings when distinguishing multiple representations of the same model.

For null Java parameters, `BaseTypeHandler` uses its null-binding mechanism instead of calling `setNonNullParameter`. Declaring an appropriate `jdbcType` helps the driver understand the associated type; nulls must still be verified against actual columns and drivers.

`includeNullJdbcType=true` in the handler registration annotation also covers lookups where no JDBC type is specified. It is not a flag that turns JSON null into SQL null.

## 7. Text-Based JSON Representation on Other Vendors

A handler for JSON columns accepting strings or text columns can use the same Jackson encoding idea with a different bind API:

```java
statement.setString(index, objectMapper.writeValueAsString(parameter));
```

This only illustrates the difference on the write side; a complete handler still needs error handling and read methods like the example above, while selecting appropriate Java/JDBC types.

For SQL Server Unicode columns, corresponding APIs or JDBC types such as `setNString`/`NVARCHAR` may be needed depending on driver and schema design. For CLOB/BLOB on Oracle, consider size, encoding, and LOB APIs rather than assuming `setString` solves every case.

Do not use a handler containing `PGobject` for those sources. Business JSON logic can be reused, while the JDBC binding layer generally needs separation per actual storage form.

## 8. Choose Handlers by Factory, Not Only by databaseId

`databaseIdProvider` selects SQL per vendor, but does not swap the entire TypeHandler registry per request.

With multiple factories, a clean design is:

```text
PostgreSQL Factory
    ProductMetadata --> PostgreSQL jsonb handler

Text-storage Source Factory
    ProductMetadata --> text handler fitting that source
```

Each factory has its own configuration and registry. Register the right handler on the corresponding factory; avoid scanning all vendor handlers into every registry and relying on registration order for selection.

If one factory stores the same Java type in multiple representations, use explicit `typeHandler` mapping on each column or parameter. When doing so, ensure the instance and dependencies are registered properly rather than just writing a class name in XML.

## 9. Other Vendor-Specific Types Follow the Same Principle

| Type or Need | Points the Handler Must Address |
|---|---|
| UUID | Actual JDBC type, native/text/binary representation, driver-supported get/set APIs |
| Native database enum | Vendor type name, enum code/name, and binding; do not look only at `Enum.name()` |
| SQL array | Element type, `java.sql.Array`, data conversion, and resource lifecycle |
| Spatial types | Geometry format, coordinate system, and driver-specific APIs |
| Special numeric or currency types | Precision, scale, rounding, and Java value domain |
| Special temporal types | Presence/absence of timezone, offset meaning, and driver conversion |

Do not automatically force every unfamiliar type into `String` while ignoring its original meaning. Reading a string does not guarantee precision, timezone, or data structure was preserved.

For JDBC objects holding resources, the handler should convert data into a Java value with an appropriate lifecycle and release resources per the driver contract. Do not return a wrapper tied to a closed connection without explicit intent.

## 10. JSON Serialization Does Not Replace the Data Contract

An object can serialize to valid JSON while still violating business rules, such as missing required fields or having too many items. Validation is needed at the appropriate layer along with necessary database constraints.

Model changes also require a compatibility policy: older data may lack new fields, have renamed fields, or carry unsupported enum values. Do not reconfigure serialization to ignore all errors merely so reads avoid throwing exceptions.

With second-level cache, the decoded Java model must also satisfy the chosen cache contract, such as serializability if cache reads/writes require it. JSON conversion and caching values are two separate steps.

Do not retain per-request customized JSON state in a shared handler. A handler should be a stable conversion rule, not a holder of user state.

## 11. Whole-Document Updates and Concurrency

`updateMetadata` in the example rewrites the entire JSON value. Two transactions reading the same document and modifying different parts can still overwrite each other if updates match only by ID.

You may need a version check in the UPDATE condition, vendor-specific partial JSON updates, or appropriate locking. TypeHandler only encodes the provided value; it does not merge concurrent edits.

JSON query and update operators are vendor-specific SQL syntax. Do not try to hide all those differences inside a handler, since a handler is not a full-statement rewriter.

If only a few JSON fields are needed for search or reporting, you can extract/convert them in SQL per DB capabilities instead of always decoding the entire document. That choice must preserve the same result contract and be performance-tested.

## 12. Two-Way Verification on Real Drivers

A worthwhile test suite goes through the Mapper and real columns:

| Case | What to Confirm |
|---|---|
| Write object with labels/tags | Stored data is properly structured JSON, not accidentally double-encoded as a nested JSON string |
| Read back in a new session | Java fields retain the same meaning after conversion |
| SQL null | Becomes Java null per contract |
| Root JSON null | Rejected or represented accurately per chosen policy |
| Unicode and escaped characters | Content is not lost or altered |
| Legacy data with missing/unknown fields | Compatibility behavior follows policy |
| Multiple factories | Each source uses the right JDBC handler |
| Large payloads | Parse cost, heap usage, and query time are acceptable |

When reading back to verify, avoid letting local cache return the same object just written/read within one session. Finish the transaction and read in a fresh session to verify the JDBC decoding path too.

Compare JSON by structural meaning when that is the contract. Storage types like `jsonb` may not preserve original whitespace formatting or key ordering, so raw string comparison is not always an appropriate check.

Mocking handlers or calling `ObjectMapper` alone does not verify `PGobject`, JDBC types, nulls, or how the driver transmits data. At least representative integration tests are needed for each supported representation.

## 13. Signs of Misconfiguration

| Symptom | Where to Check |
|---|---|
| No matching handler found | Factory registry, Java type/JDBC type, and explicit mapping |
| Handler fails to instantiate | Constructor dependencies, Spring beans, and class vs. instance registration |
| Database reports wrong parameter type | Bind API, `JdbcType`, vendor type name, and target column |
| Writes succeed, reads fail | Legacy content, Jackson model, root type, and decoder settings |
| Unexpected extra quotes/escapes in content | Value is already a JSON string and gets serialized as a string a second time |
| Only one data source works | Handler miswired across factories/vendors |
| Concurrent updates lose each other's fields | UPDATE/version policy, not just the handler |

## 14. Implementation Principles

Design clear Java models, specify column representations along with null rules, and use JDBC APIs matching the driver. Keep vendor details in the persistence layer, register handlers on the right factory, and avoid relying on accidental scan order for selection.

Then verify both write and read paths with representative data. A TypeHandler adds value when it preserves data semantics across the Java–JDBC boundary while letting SQL differences, transactions, and concurrent updates be handled in the right places.
