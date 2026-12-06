# Custom Types with UserType or Type SPIs When Converters Are Not Enough

## 1. Context: When Java Types and SQL Types No Longer Match Simply

In Java, entity attributes commonly use `String`, `Long`, `BigDecimal`, `LocalDate`, `UUID`, or enums. Jakarta Persistence (JPA) and Hibernate ORM already map these common types to relational database columns. However, real-world applications also use developer-defined **value objects** or database-specific column types:

- `ProductCode` is a format-validated product code rather than an arbitrary string.
- `Money` stores an amount and currency, potentially requiring multiple columns.
- `InetNetwork` stores an IP address and prefix in a PostgreSQL `inet` column.
- `Map<String, Object>` or POJOs stored as JSON/JSONB.
- Specialized SQL types such as ranges, geometry, or binary formats with custom JDBC protocols.

The challenge is not merely converting data into a string. Hibernate must also choose a JDBC type code, bind parameters to a `PreparedStatement`, read from a `ResultSet`, compare values for dirty checking, create snapshots, and handle caching.

This lesson shows how to pick the right extension level, from standard converters to `UserType<T>` and Hibernate's type SPIs. The primary example uses PostgreSQL `inet` because it clearly demonstrates why **returning a `String` from a converter does not necessarily make JDBC bind the database's native type**.

> **Scope:** The `UserType<T>` implementation examples are based on Hibernate ORM **6.x**, Jakarta Persistence (`jakarta.persistence.*`), and Java 17+. Hibernate 5.x uses different method signatures and type organization; always verify APIs against your running version.

After this lesson, you should be able to distinguish: value conversion, single-column vs. multi-column mapping, JDBC binder/extractor selection, mutability plans, registration, and provider-coupling risks.

## 2. Layered Type Mapping Model

Conceptual diagram when Hibernate writes or reads an attribute:

~~~text
     Domain object in Java
          InetNetwork
               |
          JavaType<T>
  equals / hash / wrap / unwrap
        MutabilityPlan
               |
         Basic mapping
               |
           JdbcType
      binder / extractor
               |
  PreparedStatement / ResultSet
               |
          JDBC driver
               |
       PostgreSQL inet
~~~

Each concept has a distinct responsibility:

| Component | API Source | Primary Responsibility |
|---|---|---|
| `AttributeConverter<X, Y>` | Jakarta Persistence | Converts Java type X to column type Y and vice versa |
| `@Embedded` / `@Embeddable` | Jakarta Persistence | Groups multiple attributes into a value object, usually stored across multiple columns |
| `UserType<T>` | Hibernate | Describes a basic mapping, directly controlling JDBC read/write and value semantics |
| `JavaType<T>` | Hibernate SPI | Describes the Java type: equality, wrap/unwrap, mutability |
| `JdbcType` | Hibernate SPI | Describes the JDBC type and bind/extract mechanism |
| `BasicType<T>` | Hibernate SPI | Combines a Java type descriptor and a JDBC type descriptor |
| `MutabilityPlan<T>` | Hibernate SPI | Defines deep copying and disassembling/assembling values |
| `@JdbcTypeCode` | Hibernate | Selects a Hibernate-supported JDBC type code |

**Java type**, **JDBC type**, and **SQL column type name** are three related yet distinct concepts. For example, `InetNetwork` is the Java class; `Types.OTHER` is a usable JDBC type code; and `inet` is PostgreSQL's column type.

Good custom type design clarifies which responsibilities Hibernate already handles and which ones genuinely need custom code.

## 3. Starting Point: Jakarta Persistence AttributeConverter

Suppose we want to avoid passing product codes around as arbitrary strings:

~~~java
package example.types;

import java.io.Serializable;

public record ProductCode(String value) implements Serializable {
    public ProductCode {
        if (value == null || !value.matches("[A-Z0-9-]{4,30}")) {
            throw new IllegalArgumentException("Invalid product code");
        }
    }
}
~~~

The database only needs `VARCHAR(30)`. A standard converter is normally sufficient:

~~~java
package example.types;

import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class ProductCodeConverter
        implements AttributeConverter<ProductCode, String> {

    @Override
    public String convertToDatabaseColumn(ProductCode code) {
        return code == null ? null : code.value();
    }

    @Override
    public ProductCode convertToEntityAttribute(String stored) {
        return stored == null ? null : new ProductCode(stored);
    }
}
~~~

Applied in an entity:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
public class Product {
    @Id
    @GeneratedValue
    private Long id;

    @Convert(converter = ProductCodeConverter.class)
    @Column(name = "product_code", nullable = false, unique = true, length = 30)
    private ProductCode code;

    protected Product() {}
}
~~~

The converter transforms the value data, while Hibernate continues using its standard JDBC mapping for `String`. The domain model never needs to know about `PreparedStatement.setString`.

Key traits:

- `X` is the domain type (`ProductCode`), `Y` is the storage representation (`String`).
- `autoApply = true` can apply a converter automatically to eligible attributes of the same type, though scope must be weighed carefully.
- `@Convert` declares the converter explicitly on an attribute, unless governed otherwise by JPA mapping rules.
- Converters do not replace validation, database constraints, schema migrations, or transactions.
- A JPA converter is generally appropriate when its output is a basic type already well-supported by the provider/JDBC.

### Limitations of a Converter

The `AttributeConverter` interface offers only two conversions:

~~~java
Y convertToDatabaseColumn(X attribute);
X convertToEntityAttribute(Y dbData);
~~~

It gives the application no direct access to `PreparedStatement`, `ResultSet`, JDBC type codes, binders/extractors, or mutability plans. If a converter returns `String`, Hibernate binds it in the standard way for `String`; this may not satisfy a specialized database type.

For instance, `@Column(columnDefinition = "inet")` can help generate DDL for a PostgreSQL column, yet by itself **does not ensure parameters of a custom domain type bind using the `inet` protocol**. If a query sends a string bound as `VARCHAR`, PostgreSQL may reject the data type depending on the SQL context and cast rules.

Nor is a converter the primary tool for splitting one object across multiple columns: for `Money(amount, currency)` needing two separate columns, `@Embeddable` is usually more appropriate.

## 4. Choosing the Right Tool Based on Requirements

| Mapping Need | Tool to Consider First | Points to Watch |
|---|---|---|
| Value object ↔ `VARCHAR`, `INTEGER`, etc. | `AttributeConverter` | Output must be a column/JDBC type already understood by the provider |
| Enum ↔ string | `@Enumerated(EnumType.STRING)` | No need to write a custom type for ordinary enums |
| Value object ↔ multiple columns | `@Embeddable`, `@AttributeOverride` | Do not force a single-column basic mapping to manage multiple columns |
| Java object ↔ JSON | `@JdbcTypeCode(SqlTypes.JSON)` if supported | Verify dialect, serialization library, and version |
| Java object ↔ specialized JDBC/driver type | `UserType<T>` or `JdbcType` | Requires custom bind/extract control |
| Mutable Java type needing dedicated snapshots | `MutabilityPlan` or suitable custom type | Dirty checking and caching depend on copying/equality |
| Multiple domain types sharing one JDBC protocol | `JavaType` + `JdbcType` | Allows sharing descriptors instead of duplicating code |
| Single field needing custom type, rarely reused | `@Type(CustomUserType.class)` | Keeps mapping scope local |

Do not pick `UserType` merely because the Java type is a custom class. When Hibernate's built-in mappings or standard converters meet your needs, adding SPI code increases coupling and upgrade effort.

## 5. Example: Mapping PostgreSQL `inet` with UserType

### 5.1. Problem and Schema

An application records client IPs on login events. PostgreSQL has the `inet` type supporting IPv4/IPv6 addresses and prefix lengths. The domain layer wants to use `InetNetwork` without leaking PostgreSQL JDBC's `PGobject` into business services.

Example DDL:

~~~sql
CREATE TABLE login_events (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    client_address inet NOT NULL,
    note VARCHAR(200)
);

INSERT INTO login_events (client_address, note)
VALUES ('192.0.2.20/32', 'Example login');
~~~

The goal is binding and extracting directly via the JDBC protocol PostgreSQL's driver expects for `inet`. Before building one, check whether your Hibernate version/dialect already offers the desired mapping; the example below demonstrates custom implementation when built-in features do not fit.

### 5.2. Immutable Domain Value Object

File `InetNetwork.java`:

~~~java
package example.network;

import java.io.Serializable;

public record InetNetwork(String notation) implements Serializable {

    public InetNetwork {
        if (notation == null || notation.isBlank()) {
            throw new IllegalArgumentException("IP notation is required");
        }
        notation = notation.trim();
    }
}
~~~

You can construct `new InetNetwork("192.0.2.20/32")`. The object only trims whitespace and checks emptiness; **it is not yet a full parser validating IP address and prefix syntax**. In production, add proper validation/canonicalization or use a well-defined network address library. PostgreSQL will enforce `inet` rules on write.

Using a record with an immutable `String` simplifies deep copying and snapshot semantics.

### 5.3. Implementing UserType in Hibernate 6.x

File `PostgresInetUserType.java`:

~~~java
package example.network;

import java.io.Serializable;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.util.Objects;

import org.hibernate.engine.spi.SharedSessionContractImplementor;
import org.hibernate.usertype.UserType;
import org.postgresql.util.PGobject;

public class PostgresInetUserType implements UserType<InetNetwork> {

    @Override
    public int getSqlType() {
        return Types.OTHER;
    }

    @Override
    public Class<InetNetwork> returnedClass() {
        return InetNetwork.class;
    }

    @Override
    public boolean equals(InetNetwork x, InetNetwork y) {
        return Objects.equals(x, y);
    }

    @Override
    public int hashCode(InetNetwork x) {
        return Objects.hashCode(x);
    }

    @Override
    public InetNetwork nullSafeGet(
            ResultSet rs,
            int position,
            SharedSessionContractImplementor session,
            Object owner) throws SQLException {

        String stored = rs.getString(position);
        return stored == null ? null : new InetNetwork(stored);
    }

    @Override
    public void nullSafeSet(
            PreparedStatement st,
            InetNetwork value,
            int index,
            SharedSessionContractImplementor session) throws SQLException {

        if (value == null) {
            st.setNull(index, Types.OTHER);
            return;
        }

        PGobject pgValue = new PGobject();
        pgValue.setType("inet");
        pgValue.setValue(value.notation());
        st.setObject(index, pgValue);
    }

    @Override
    public InetNetwork deepCopy(InetNetwork value) {
        return value; // Immutable
    }

    @Override
    public boolean isMutable() {
        return false;
    }

    @Override
    public Serializable disassemble(InetNetwork value) {
        return value;
    }

    @Override
    public InetNetwork assemble(Serializable cached, Object owner) {
        return (InetNetwork) cached;
    }

    @Override
    public InetNetwork replace(
            InetNetwork detached,
            InetNetwork managed,
            Object owner) {
        return detached;
    }
}
~~~

This code depends on Hibernate 6.x and the PostgreSQL JDBC driver (common artifact: `org.postgresql:postgresql`). `UserType<T>` is a Hibernate-specific API, making this type coupled to the framework version/provider and PostgreSQL driver.

### 5.4. Attaching UserType to an Entity

~~~java
package example.network;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.Type;

@Entity
@Table(name = "login_events")
public class LoginEvent {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Type(PostgresInetUserType.class)
    @Column(
        name = "client_address",
        nullable = false,
        columnDefinition = "inet"
    )
    private InetNetwork clientAddress;

    @Column(length = 200)
    private String note;

    protected LoginEvent() {}

    public LoginEvent(InetNetwork clientAddress, String note) {
        this.clientAddress = clientAddress;
        this.note = note;
    }

    public Long getId() { return id; }
    public InetNetwork getClientAddress() { return clientAddress; }
    public String getNote() { return note; }
}
~~~

- `@Type(PostgresInetUserType.class)` attaches the Hibernate `UserType` to the Java attribute.
- `@Column(columnDefinition = "inet")` describes the column definition for DDL; it does not replace `@Type`.
- The `NOT NULL` constraint and `inet` type must physically exist in the DB schema. When using migrations, changing annotations alone does not alter live tables.
- The PostgreSQL driver must be on the classpath; `PGobject` is not part of standard JDBC.

### 5.5. Saving and Querying

With a properly initialized `EntityManager` in Java SE:

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();
try {
    LoginEvent event = new LoginEvent(
        new InetNetwork("192.0.2.20/32"),
        "Successful login"
    );
    entityManager.persist(event);
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) tx.rollback();
    throw ex;
}
~~~

In Spring or Jakarta EE, transactions are managed by the framework/container; never manually invoke `begin()/commit()` on a container-managed entity manager.

JPQL query using the entity attribute name:

~~~java
List<LoginEvent> events = entityManager.createQuery(
        "select e from LoginEvent e where e.clientAddress = :address",
        LoginEvent.class)
    .setParameter("address", new InetNetwork("192.0.2.20/32"))
    .getResultList();
~~~

In the context of `e.clientAddress`, Hibernate infers the parameter type from the attribute's mapping and uses the matching binder. In native SQL or queries where Hibernate cannot infer the type, evaluate specifying the bind type explicitly per your Hibernate version's API.

**Equality definitions must be consistent:** `"192.0.2.20"` and `"192.0.2.20/32"` are two distinct strings in the record, even though PostgreSQL treats them identically in appropriate contexts. If the application must consider them equal, canonicalize IP/prefix strings in the value object and align equality accordingly.

## 6. Analyzing the UserType Contract

A custom type must describe the Java value, the JDBC path, and how Hibernate compares or snapshots state. That is why `UserType` defines more methods than a converter.

### 6.1. returnedClass and getSqlType

~~~java
@Override
public Class<InetNetwork> returnedClass() {
    return InetNetwork.class;
}

@Override
public int getSqlType() {
    return Types.OTHER;
}
~~~

`returnedClass()` declares the mapped Java type. `getSqlType()` returns the JDBC type code; here, the PostgreSQL driver handles `inet` columns via `Types.OTHER`.

Distinguish `Types.OTHER` from the SQL name `inet`. A type code does not create a column and is not synonymous with a specific database type. DDL syntax belongs to the schema, dialect, and migrations.

### 6.2. nullSafeGet: The Read Path

~~~java
String stored = rs.getString(position);
return stored == null ? null : new InetNetwork(stored);
~~~

In Hibernate 6, `position` is the 1-based `ResultSet` column index. `getString()` returns Java `null` for SQL `NULL`. When reading primitives via `getInt()` or `getBoolean()`, you sometimes must call `rs.wasNull()` to distinguish SQL `NULL` from primitive default values.

PostgreSQL may normalize network representations on storage or retrieval. If equality should reflect network-address semantics rather than literal strings, build proper parsing/canonicalization, as trimming whitespace alone does not guarantee two equivalent notations produce identical strings.

### 6.3. nullSafeSet: The Write Path

~~~java
if (value == null) {
    st.setNull(index, Types.OTHER);
} else {
    PGobject pgValue = new PGobject();
    pgValue.setType("inet");
    pgValue.setValue(value.notation());
    st.setObject(index, pgValue);
}
~~~

`index` is the 1-based `PreparedStatement` parameter index. `PGobject` informs the driver of both the value and the `inet` type. This is what a converter cannot control directly.

The write path covers SQL `INSERT`, `UPDATE`, and parameter binding in queries. A mapping whose `ResultSet.getString()` read path succeeds does not prove parameter binding is compatible. If queries fail with messages like "column is of type inet but expression is of type character varying," inspect the JDBC binder and type inference.

Always use SQL parameters rather than concatenating user inputs into SQL statements.

### 6.4. equals and hashCode

~~~java
@Override
public boolean equals(InetNetwork x, InetNetwork y) {
    return Objects.equals(x, y);
}

@Override
public int hashCode(InetNetwork x) {
    return Objects.hashCode(x);
}
~~~

Hibernate must compare old and new values during dirty checking. Both methods must agree: equal values must produce equal hash codes.

For value objects, reference equality `==` is usually wrong. Structural comparison must also account for semantics: `BigDecimal("1.0")` and `BigDecimal("1.00")` have equal numeric values while `BigDecimal.equals()` checks scale; JSON may vary key ordering; IPv6 addresses have multiple equivalent notations. Depending on business rules, define stable normalization and comparison.

### 6.5. isMutable and deepCopy

~~~java
@Override
public boolean isMutable() {
    return false;
}

@Override
public InetNetwork deepCopy(InetNetwork value) {
    return value;
}
~~~

`InetNetwork` is a record wrapping an immutable `String`. Returning the same reference is safe because the object's state cannot be mutated through its public API.

For types containing mutable `byte[]` or `ArrayList`, returning the input directly is wrong:

~~~java
byte[] current = {1, 2, 3};
byte[] snapshot = current; // No copy created
current[0] = 9;

// snapshot[0] is also 9
~~~

If the snapshot shares memory with the live value, Hibernate can miss internal mutations or corrupt cached entries. Mutable types need true deep copies, consistent equality, and controlled mutation boundaries.

### 6.6. disassemble, assemble, and replace

~~~java
@Override
public Serializable disassemble(InetNetwork value) {
    return value;
}

@Override
public InetNetwork assemble(Serializable cached, Object owner) {
    return (InetNetwork) cached;
}

@Override
public InetNetwork replace(
        InetNetwork detached,
        InetNetwork managed,
        Object owner) {
    return detached;
}
~~~

`disassemble` produces the representation stored in caches; `assemble` reconstructs the value; `replace` handles merge/replacement flows.

For an immutable, `Serializable` record, the example uses the object itself. Mutable types must copy appropriately. Implementing `Serializable` does not automatically solve all second-level cache concerns: serialization formats, class versioning, distributed caches, and invalidation still require explicit design.

## 7. Dirty Checking, Mutability, and Caching

### 7.1. Mutating an Attribute of a Managed Entity

Suppose the entity has a setter for the network address:

~~~java
LoginEvent managed = entityManager.find(LoginEvent.class, eventId);
managed.changeAddress(new InetNetwork("198.51.100.25/32"));
~~~

On flush, Hibernate compares the current attribute against its snapshot to decide whether an `UPDATE` is needed. If `UserType.equals` gets equality wrong or `deepCopy` shares mutable data, Hibernate may fail to detect changes or emit spurious updates.

Keep these separate:

- **Dirty checking** detects changes inside the persistence context.
- **Optimistic locking** with `@Version` detects concurrent update conflicts.
- **Database constraints** enforce data rules inside the DB.

A correct `UserType` does not replace optimistic locking or database constraints.

### 7.2. MutabilityPlan in Hibernate 6

When using the `JavaType<T>` model, `MutabilityPlan<T>` defines immutability, snapshot creation, and disassemble/assemble behavior. Separating mutability from the binder lets the same value rules be reused across different JDBC mappings.

~~~text
JavaType<CustomValue>
    |
    +-- equality / hash
    |
    +-- MutabilityPlan
    |     +-- isMutable
    |     +-- deepCopy
    |     +-- disassemble / assemble
    |
    +-- wrap / unwrap
~~~

If a custom type holds nested lists, maps, or byte arrays, copying only the outer wrapper is insufficient. By contrast, immutable value objects are simpler and more reliable.

### 7.3. Second-Level Cache Is Not Automatically Safe

The first-level cache is bound to the persistence context. The second-level cache is an optional mechanism sharing state across sessions when enabled/configured. When a custom type is cached, check:

- Can the cached representation be serialized and deserialized?
- Does it leak shared mutable references to callers?
- Does the value contain sensitive or frequently updated data?
- Do external systems writing directly to the DB render the cache stale?
- After upgrading domain classes, are previously cached entries still compatible?

Never enable caching just because `UserType` has a `disassemble` method.

## 8. When Multiple Columns Are Needed: Prefer Embeddable

Hibernate 6's basic `UserType<T>` maps one value through one JDBC type—it is not a general-purpose mechanism for splitting objects across multiple columns.

For example, `Money` with an amount and currency code:

~~~text
Money(100.00, USD)
    |
    +-- total_amount DECIMAL(14,2)
    +-- currency_code VARCHAR(3)
~~~

This model fits Jakarta Persistence `@Embeddable`:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.math.BigDecimal;
import java.util.Currency;

@Embeddable
public class Money {

    @Column(name = "total_amount", precision = 14, scale = 2)
    private BigDecimal amount;

    @Column(name = "currency_code", length = 3)
    private String currencyCode;

    protected Money() {}

    public Money(BigDecimal amount, Currency currency) {
        this.amount = amount;
        this.currencyCode = currency.getCurrencyCode();
    }

    public BigDecimal getAmount() { return amount; }

    public Currency getCurrency() {
        return Currency.getInstance(currencyCode);
    }
}
~~~

Used in an entity:

~~~java
@Embedded
private Money total;
~~~

To embed the same class in multiple places with different column names, use `@AttributeOverrides`. Hibernate also provides `CompositeUserType` for complex composite mappings; this API changed substantially between Hibernate 5 and 6. Choose it only when standard tools cannot express the data model.

If `Money` is genuinely stored inside a single binary or JSON column, that returns to single-column basic mapping where converters, built-in mappings, or a `UserType` apply per JDBC protocol.

## 9. JavaType, JdbcType, BasicType: Compositional Extension

A concise `UserType` may suffice for one field. When multiple Java types share the same PostgreSQL binding approach, or one Java type is stored via different JDBC protocols, splitting descriptors eliminates duplication.

### 9.1. JavaType<T>

`JavaType<T>` describes the Java side:

- The mapped Java class and equality/hash semantics.
- How to convert the value to the representation needed by the JDBC type (`unwrap`).
- How to construct the Java value from the extracted representation (`wrap`).
- The `MutabilityPlan` and hints helping Hibernate select types.

An `InetNetworkJavaType` can handle address notation without knowing anything about PostgreSQL `PreparedStatement`s.

### 9.2. JdbcType

`JdbcType` describes the JDBC side:

- The JDBC type code.
- `ValueBinder`: sets the value onto a `PreparedStatement`.
- `ValueExtractor`: extracts the value from a `ResultSet`.
- Other type and SQL metadata used by Hibernate/dialects.

A `PostgresInetJdbcType` can encapsulate creating `PGobject(type="inet")`, letting multiple compatible domain types reuse the same binder/extractor.

### 9.3. BasicType<T> and the Registry System

~~~text
JavaType<InetNetwork> ----------+
                                 +--> BasicType mapping
JdbcType(PostgreSQL inet) ------+
                                        |
                                 SQL/JDBC/Database
~~~

Hibernate uses `TypeConfiguration` and registries to select, combine, and apply descriptors. Type registration mechanisms, precedence between annotations and registries, and dialect customizations vary by version.

An example **illustrating how descriptors wire together**, without complete implementations:

~~~java
// InetNetworkJavaType and PostgresInetJdbcType
// are custom classes that the application must define.
@org.hibernate.annotations.JavaType(InetNetworkJavaType.class)
@org.hibernate.annotations.JdbcType(PostgresInetJdbcType.class)
@Column(name = "client_address", columnDefinition = "inet")
private InetNetwork clientAddress;
~~~

You cannot copy and compile this snippet as-is because those two descriptor classes do not exist yet. To implement SPIs at this level, fulfill Hibernate's contract interfaces, including binders/extractors and mutability semantics.

A custom `UserType` can be easier to follow for a single simple attribute. Compositional SPIs make sense when you need **deep reuse and coordination** across Java types, JDBC protocols, and dialects.

## 10. Choosing the Scope of a Custom Type

Three common organization patterns:

1. **Local per attribute:** attach `@Type(PostgresInetUserType.class)` to the field. Makes Hibernate coupling explicit, though repetitive across many entities.
2. **Shared registration:** use Hibernate's type registration/registry mechanism so matching attributes pick up the mapping automatically. Reduces boilerplate, yet requires managing scope, precedence, and version nuances.
3. **Reusable descriptors:** define shared `JavaType` and `JdbcType` descriptors and apply them per mapping/dialect. Suited for complex type infrastructures.

Never register a mapping globally if the same Java type is sometimes stored as `VARCHAR` and other times as PostgreSQL `inet`. In that situation, local annotations or context-scoped setup prevent misapplication.

Hibernate 5 documentation often shows legacy `UserType` registration and API signatures. When upgrading, never swap imports and assume equivalent behavior; verify Hibernate 6's registration mechanics.

## 11. Checking Built-In Mappings Before Writing Custom SPIs

### 11.1. JSON

In supported Hibernate 6 versions, you can use:

~~~java
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;
import jakarta.persistence.Column;
import java.util.Map;

@JdbcTypeCode(SqlTypes.JSON)
@Column(name = "attributes")
private Map<String, Object> attributes;
~~~

This selects a JDBC type Hibernate already understands. The application needs a JSON serialization mechanism matching the Hibernate version and classpath. The database/dialect picks the column type, such as `jsonb` or another JSON type. Writing a custom `UserType` just to call your own serializer duplicates work when built-in mapping suffices.

Built-in JSON storage **does not** mean JPQL understands every vendor JSON operator or creates optimal indexes automatically. Deep JSON queries still involve SQL dialects and schema design.

### 11.2. Enums

~~~java
@Enumerated(EnumType.STRING)
@Column(name = "order_status", nullable = false, length = 20)
private OrderStatus status;
~~~

Simple enums rarely need custom types. When stable storage codes differ from enum names, an `AttributeConverter<OrderStatus, String>` is usually enough. Avoid combining `@Enumerated` and a converter in conflicting ways on the same attribute.

### 11.3. Other Common Types

Hibernate/JDBC supports many types such as `UUID`, Java Time, `byte[]`, and `BigDecimal`. Check default mappings, built-in annotations, and dialect behavior first. A custom `UserType` for an already well-supported type can hinder upgrades and subtly alter null semantics, DDL, or query parameter behavior with no real gain.

## 12. Driver, DDL, and SQL Queries Are Three Separate Responsibilities

Consider the entity:

~~~java
@Type(PostgresInetUserType.class)
@Column(name = "client_address", columnDefinition = "inet")
private InetNetwork clientAddress;
~~~

and the `UserType`:

~~~java
@Override
public int getSqlType() {
    return Types.OTHER;
}
~~~

Three layers must align:

| Layer | What It Controls | Where to Inspect |
|---|---|---|
| Java mapping | Which `UserType` the `InetNetwork` field uses | Annotations, registration, Hibernate metadata |
| JDBC | How the value is bound/extracted | JDBC driver, `UserType`/`JdbcType`, prepared statement |
| Database schema | Physical column type `inet`, constraints, and indexes | Migrations, DB catalog, dialect |

Having `columnDefinition = "inet"` without a proper binder will not guarantee writes succeed. Having a proper binder when the physical schema column is still `VARCHAR` will also fail or misbehave. With migrations, changing annotations does not alter live DB columns.

### SQL Extensions Do Not Automatically Become JPQL Extensions

PostgreSQL provides dedicated network operators. Example SQL query:

~~~sql
SELECT id, client_address
FROM login_events
WHERE client_address <<= inet '192.0.2.0/24';
~~~

`<<=` is a PostgreSQL network operator; verify its exact syntax and semantics against your DB version. `UserType` teaches the ORM how to map a value type—**it does not teach JPQL every vendor-specific SQL operator**. For specialized network queries, use HQL extensions, registered functions, or native SQL depending on Hibernate version and requirements.

In native queries, watch parameter binding if the provider cannot infer the `UserType` from an entity path. Column types, parameter types, indexes, and execution plans govern query performance.

### Database Portability Considerations

If you must support both PostgreSQL and MySQL, a custom type relying on `PGobject` cannot work across all JDBC drivers. Options include:

- Standardizing the schema portably, e.g., storing IP notation as validated strings if acceptable to the business.
- Defining an infrastructure type abstraction that maps differently per dialect.
- Restricting the system to PostgreSQL and documenting the dependency.
- Using built-in multi-dialect mappings if suitable for the purpose.

Distinguish portability across **ORM provider**, **JDBC driver**, **SQL schema**, and **query semantics**. Using Jakarta Persistence APIs for CRUD does not make custom columns or SQL extensions portable.

## 13. Differences Between Hibernate 5 and Hibernate 6 UserType

A frequent source of build errors when learning custom types is copying snippets from a different Hibernate generation.

Many Hibernate 5 examples show interfaces like:

~~~java
// Illustrating legacy Hibernate 5 signatures only;
// do not use verbatim in Hibernate 6.
int[] sqlTypes();
Object nullSafeGet(ResultSet rs, String[] names, ...);
~~~

Hibernate 6's type system introduced major changes:

- `UserType<T>` is generic.
- The new API uses `getSqlType()` returning a single JDBC type code for basic `UserType`s.
- `nullSafeGet()` takes a `ResultSet` column `int position`.
- Type responsibilities are cleanly separated into `JavaType`, `JdbcType`, and `MutabilityPlan`.
- `@Type`, registration mechanisms, and many legacy type APIs changed.
- Modern Hibernate/JPA stacks use `jakarta.persistence.*` instead of `javax.persistence.*`.

Changing imports alone is rarely enough. Read the target Hibernate version's migration guide, check whether built-in mappings now replace old extensions, and adapt code to the new contracts.

**Scope note:** not every 6.x or 7.x release shares identical APIs, helpers, defaults, and registration hooks. This lesson uses Hibernate 6.x mechanisms as the conceptual foundation; production code must follow the exact project Javadocs and dependencies.

## 14. Process for Designing a Custom Type

When you must extend the type system, follow these steps:

1. **Define the domain value:** is it immutable or mutable? What validation and canonicalization are needed? What does equality mean?
2. **Determine column count:** single column or multiple columns? If multiple columns, check `@Embeddable` first.
3. **Determine storage representation:** SQL column type, JDBC type code, and what the driver actually accepts/returns.
4. **Check existing capabilities:** Hibernate/dialect built-in mappings, `@JdbcTypeCode`, `@Enumerated`, `AttributeConverter`.
5. **Choose extension depth:** `UserType` for a custom basic mapping, or `JavaType`/`JdbcType` for compositional reuse.
6. **Design read/write/null handling:** avoid mismatched bind types; handle SQL `NULL` and invalid representations.
7. **Design state handling:** equality, hash code, mutability/deep copying, cache representation.
8. **Define scope:** local per property or shared registration.
9. **Align database constraints:** migrations, indexes, constraints, dialects, and SQL queries.
10. **Prepare version compatibility:** matching Hibernate dependencies, JDBC driver, Jakarta Persistence, and migration guides.

This is an **engineering design checklist**. Writing a `UserType` class alone does not resolve schema, historical data, concurrency, and operational concerns.

## 15. Typical Errors and Their Meanings

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Hibernate reports unknown basic type | Java class lacks a matching mapping | `@Type`, `@JdbcTypeCode`, converter, or registration |
| PostgreSQL `inet` column rejects `VARCHAR` | Converter returns a string, binder sends JDBC String | Custom `JdbcType`/`UserType` or suitable built-in mapping |
| `SELECT` works, `INSERT` fails | Extract path succeeds, bind JDBC type is wrong | `nullSafeSet`, driver, physical DDL |
| `INSERT` works, `WHERE` query fails | Parameter fails to infer the custom type | Typed path, HQL/native binding, Hibernate version |
| Mutable object modified yet no `UPDATE` occurs | Snapshot/deepCopy/equality mismatch | `isMutable`, `deepCopy`, dirty checking |
| Hibernate always emits `UPDATE` even unchanged | Inconsistent equality or canonicalization | `equals`, `hashCode`, value returned by DB |
| Cache returns object mutated elsewhere | Shared mutable reference, improper disassemble | `MutabilityPlan`, cache representation |
| Schema generates wrong column | JDBC code differs from DDL/dialect expectations | Migrations, `columnDefinition`, DB schema |
| Mapping works on PostgreSQL, fails on H2/MySQL | Relies on `PGobject` or `inet` type | Multi-DB strategy and JDBC driver |
| `PGobject` class not found | Missing PostgreSQL JDBC dependency | Compile/runtime classpath |
| `UserType` example fails to compile | Hibernate 5 code pasted into Hibernate 6 | `UserType<T>` signatures and version Javadoc |
| Multiple fields share Java type yet need different columns | Global registration is too broad | Local mapping or context-scoped descriptors |
| JPQL rejects network operator | DB SQL operator is not JPQL syntax | Native SQL, HQL extensions, or functions |

When diagnosing errors, separate the stages: Hibernate metadata, parameter preparation, ORM-generated SQL, physical schema, and DB semantics. One annotation alone rarely tells the whole story.

## 16. Case Study Exercises

### Exercise 1 — ProductCode

You have a record `ProductCode(String value)` stored in `VARCHAR(30)`. Domain logic needs format validation and uppercase normalization. Do you need to write a `UserType`?

**Hint:** A converter to `String` is usually enough, paired with validation and DB constraints. There is no special JDBC type/binder requirement.

### Exercise 2 — Money Across Two Columns

A `Money` value with `amount` and `currency` must be stored in `DECIMAL(14,2)` and `VARCHAR(3)`. Choose a single-column `UserType` or an embeddable?

**Hint:** `@Embeddable` because the model requires two separate columns. Use `@AttributeOverrides` when renaming columns per embedding site.

### Exercise 3 — PostgreSQL `inet`

The DB already has an `inet` column. A converter returns `String`, and `INSERT` fails with a type mismatch. Will setting `@Column(columnDefinition="inet")` definitely fix it?

**Hint:** Not necessarily. Check whether the binder is sending `VARCHAR`. Use a matching built-in mapping or a `UserType`/`JdbcType` that binds the driver's expected type.

### Exercise 4 — Mutable Value

A custom type manages a `ByteBuffer`, yet `deepCopy(value)` returns the same reference. What can go wrong?

**Hint:** The snapshot and live object can share mutable state; dirty checking and caches become unreliable. Define mutability accurately and implement proper copy semantics.

### Exercise 5 — Global Registration

The same `NetworkValue` class is stored as `inet` in a new PostgreSQL table but as `VARCHAR` in a legacy table. Should you apply one custom `UserType` globally to all fields of that class?

**Hint:** No, because the two JDBC mappings differ. Use local mappings or scope-restricted registration.

### Exercise 6 — Switching Hibernate Versions

A project uses Hibernate 6, while reference code calls `sqlTypes()` and `nullSafeGet(ResultSet, String[], ...)`. What should you fix first?

**Hint:** Confirm the snippet comes from Hibernate 5, consult the target version's Javadoc/migration guide, and update the `UserType` contract and mapping registration. Also check whether the custom extension is still needed.

## 17. Takeaways

- `AttributeConverter` converts a domain value to a target type already supported by the provider/JDBC. It is simple and part of Jakarta Persistence.
- `UserType<T>` enables Hibernate-level custom basic mapping: JDBC type code, reading/writing, null handling, equality, copying, and cache representation.
- `JavaType`, `JdbcType`, `BasicType`, and `MutabilityPlan` split responsibilities into composable pieces, helpful for complex or widely reused type infrastructures.
- Mapping a value object across multiple columns should usually start with `@Embeddable`.
- Hibernate includes built-in support for JSON, enums, and UUIDs; check those before writing custom extensions.
- SQL DDL, JDBC binders/extractors, query semantics, and database constraints must be designed consistently.
- Driver/dialect dependencies like PostgreSQL `PGobject` must be declared clearly; Hibernate 5 and 6 code cannot be treated as compatible just by swapping imports.

**Bottom line:** pinpoint specifically what a converter lacks. If you only need to turn a value object into a `String`, a converter suffices. When the application must control **how Hibernate talks to the JDBC driver** or manage the mutability of a complex value, `UserType`/SPIs are the right tools.

### Official Documentation for Deeper Study

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — standard converters, basic mappings, and embeddables.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — basic value mapping, the type system, and custom types.
- [Hibernate ORM 6.6 UserType Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/usertype/UserType.html) — interface signatures used in the examples.
- [Hibernate ORM 6.6 JavaType Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/type/descriptor/java/JavaType.html) — Java side of the type system.
- [Hibernate ORM 6.6 JdbcType Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/type/descriptor/jdbc/JdbcType.html) — JDBC side and binders/extractors.
- [PostgreSQL Network Address Types](https://www.postgresql.org/docs/current/datatype-net-types.html) — `inet`, `cidr`, and network query semantics.

All code containing `PGobject` depends on PostgreSQL JDBC. When applying these patterns, rely on your project's exact Hibernate, Jakarta Persistence, and driver versions rather than treating extension APIs as immutable across releases.
