# Naming Strategies and Avoiding Unexpected Renames When Upgrading Hibernate

A Hibernate application may run stably for years with tables `purchase_order`, `order_item`, and column `customer_id`. After upgrading Spring Boot, Hibernate ORM, or changing naming strategy configuration, the application suddenly generates SQL targeting `purchase_orders`, `order_item_id`, or `customerId`. The database still keeps the old names; only **the naming model Hibernate expects has changed**. The result is `"relation/table/column does not exist"` errors, failed schema validation, or—worse—the schema update tool creates new objects, making old data appear lost.

This topic requires distinguishing:

1. **Logical name:** the name supplied by mapping or inferred by Hibernate.
2. **ImplicitNamingStrategy:** how names are inferred when mappings do not declare them explicitly.
3. **PhysicalNamingStrategy:** how logical identifiers are converted into physical names.
4. **Database identifier rules:** quoting, case folding, reserved words, and length limits.
5. **Schema migration:** how the actual database is altered, not merely changing annotations.
6. **Upgrade compatibility:** how to keep table, column, foreign key, sequence, and other object names stable across Hibernate/Spring Boot versions.

Overarching principle: **database object names are part of the data contract between the application and the schema. Never let a library upgrade silently alter that contract.**

## 1. Why Does Hibernate Need a Naming Strategy?

Java conventionally uses PascalCase for classes and camelCase for fields. Many database projects use lowercase snake_case.

| Java | Database Under a Common Convention |
|---|---|
| `PurchaseOrder` | `purchase_order` |
| `createdAt` | `created_at` |
| `customerId` | `customer_id` |
| `OrderLine` | `order_line` |
| `billingAddress` | `billing_address` |

Not every name is written in annotations:

```java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;
}
```

You cannot definitively conclude whether the final table is named `PurchaseOrder`, `purchase_order`, or `purchase_orders` without knowing the naming strategies and Hibernate bootstrap configuration. Likewise, association FK names depend on implicit naming combined with the referenced PK column and physical transformation.

Distinguish the names Hibernate intends to use in SQL from the names actually existing in the database. **Changing a naming strategy does not automatically `RENAME TABLE` or `RENAME COLUMN` in the database.**

## 2. Two Stages: Logical Then Physical

```text
Entity class / @Table / @Column / @JoinColumn ...
                     |
                     v
              Logical identifier
                ^           ^
                |           |
    Explicit annotation     |
                  ImplicitNamingStrategy
                  (only when name omitted)
                     |
                     v
             PhysicalNamingStrategy
                     |
                     v
              Physical identifier
                     |
                     v
          SQL handled by Dialect/database
```

- `ImplicitNamingStrategy` answers: **"What should the logical name be if undeclared?"**
- `PhysicalNamingStrategy` answers: **"Which physical identifier does this logical identifier become?"**

One strategy cannot substitute for the other. Changing the implicit strategy mostly impacts names lacking annotations; changing the physical strategy can affect even explicit names.

## 3. Example of Name Inference Without Annotations

```java
@Entity
public class CustomerOrder {

    @Id
    private Long orderId;

    private Instant submittedAt;
}
```

Assuming implicit naming picks `CustomerOrder`, `orderId`, and `submittedAt`, and physical naming converts camelCase/PascalCase to lowercase snake_case:

| Java Element | Logical Identifier | Physical Identifier |
|---|---|---|
| Class `CustomerOrder` | `CustomerOrder` | `customer_order` |
| Property `orderId` | `orderId` | `order_id` |
| Property `submittedAt` | `submittedAt` | `submitted_at` |

This is an **outcome under assumed configuration**. Hibernate core with the standard physical strategy does not by default turn every PascalCase name into snake_case, whereas Spring Boot may apply a different strategy depending on version.

## 4. Explicit Names Do Not Necessarily Bypass the Physical Strategy

```java
@Entity
@Table(name = "OrderHeader")
public class PurchaseOrder {

    @Id
    @Column(name = "OrderID")
    private Long id;

    @Column(name = "SubmittedAt")
    private Instant submittedAt;
}
```

Annotations provide logical names, yet a physical strategy may convert:

```text
@Table("OrderHeader")
     -> logical OrderHeader
     -> physical order_header

@Column("SubmittedAt")
     -> logical SubmittedAt
     -> physical submitted_at
```

`OrderID` may be converted to `order_id` or another form depending on acronym handling. Hence, **having `@Column(name=...)` does not guarantee the SQL identifier equals that exact literal string**.

If you want to preserve exact character-for-character physical names, choose an appropriate physical strategy and check generated SQL. Quoted identifiers also have specific effects, though they are not a universal mechanism forcing every custom strategy to skip transformation.

## 5. Key Hibernate Naming APIs

Familiar interfaces/classes in `org.hibernate.boot.model.naming` include:

```java
org.hibernate.boot.model.naming.ImplicitNamingStrategy
org.hibernate.boot.model.naming.PhysicalNamingStrategy
org.hibernate.boot.model.naming.Identifier
org.hibernate.boot.model.naming.ImplicitNamingStrategyJpaCompliantImpl
org.hibernate.boot.model.naming.PhysicalNamingStrategyStandardImpl
```

In addition, depending on version there are:

- `ImplicitNamingStrategyLegacyJpaImpl`.
- `ImplicitNamingStrategyLegacyHbmImpl`.
- `ImplicitNamingStrategyComponentPathImpl`.
- `CamelCaseToUnderscoresNamingStrategy`.

Do not assume every class exists under the same fully qualified name across all Hibernate major versions. When upgrading, check the target version's dependencies and Javadocs.

## 6. What Does `ImplicitNamingStrategy` Decide?

It can infer logical identifiers for:

- Entity primary tables.
- Basic attribute columns.
- Association join columns.
- Many-to-many join tables.
- Element collection tables and columns.
- Mapping paths and implicit constraint names per related APIs.

Example:

```java
@Entity
public class Customer {
    @Id
    private Long id;
}

@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne
    private Customer customer;
}
```

Without `@JoinColumn`, JPA naming conventions typically combine the association property `customer` and the referenced identifier column `id`. Joining them can produce a logical identifier similar to `customer_id`; the physical strategy then transforms it further.

Renaming `Customer`'s PK or changing the association property can shift the implicit join column name. With composite keys, multiple join columns, and embedded attributes, the impact is even harder to spot.

## 7. Legacy Implicit Naming and Migration Across Versions

A legacy project might use `ImplicitNamingStrategyLegacyJpaImpl` or `ImplicitNamingStrategyLegacyHbmImpl`, whereas newer versions use a JPA-compliant strategy. Rules for inferring join tables, foreign-key columns, or collection names may differ.

Hypothetical scenario:

```text
Old implicit strategy:
    customer_products

New implicit strategy:
    customers_products

Database:
    only has customer_products
```

The new Hibernate version may query a nonexistent join table name. This illustrates the phenomenon, **not an exact default conversion table across all versions**.

Solution:

1. Identify the effective implicit strategy before upgrading.
2. Inventory mappings relying on implicit names.
3. Compare old and new physical schema mappings.
4. To preserve the schema: pin a compatible strategy or add explicit names.
5. To change the schema: execute an intentional migration and test.

## 8. `PhysicalNamingStrategyStandardImpl` and Case Folding

`PhysicalNamingStrategyStandardImpl` essentially preserves logical identifiers as received rather than generating snake_case.

If a logical table is `CustomerOrder`, the standard physical strategy typically keeps the text `CustomerOrder`. However, databases also apply unquoted name parsing rules:

- PostgreSQL typically folds unquoted identifiers to lowercase.
- Oracle typically folds unquoted identifiers to uppercase.
- MySQL has table-casing behavior tied to OS and `lower_case_table_names`.
- SQL Server has case-sensitivity behavior tied to collation/configuration.

Therefore, **Hibernate preserving exact text** does not mean **the database catalog stores the exact same case**. Understanding table-not-found errors requires knowing both the naming strategy and the DBMS's quoting/case rules.

## 9. `CamelCaseToUnderscoresNamingStrategy` and Acronyms

In supported Hibernate versions, `CamelCaseToUnderscoresNamingStrategy` provides camelCase/PascalCase-to-underscore conversion.

Example property:

```properties
hibernate.physical_naming_strategy=org.hibernate.boot.model.naming.CamelCaseToUnderscoresNamingStrategy
```

However, do not assume this implementation exists in older Hibernate versions. Verify the exact algorithm on names such as:

```text
firstName
customerID
URLValue
HTTPStatus
already_snake_case
XML2Parser
```

Different snake_case strategies can produce different outputs for acronyms, digits, Unicode characters, or quoted names. Spring Boot and Hibernate core may also use different implementations/defaults.

**Testing `firstName` → `first_name` is insufficient to conclude a new strategy matches an old one.**

## 10. Spring Boot Defaults Differ from Hibernate Core Defaults

An application bootstrapping Hibernate directly may use a different physical strategy from one auto-configured by Spring Boot, even with identical entity classes.

Effective configuration is also shaped by:

- Spring Boot and Hibernate major versions.
- `spring.jpa.hibernate.naming.*`.
- `spring.jpa.properties.hibernate.*`.
- `HibernatePropertiesCustomizer`.
- JPA persistence-unit properties.
- Profile-specific overrides.
- Environment variables and deployment configuration.
- Library auto-configuration.

Before upgrading, document clearly:

```text
Spring Boot version:
Hibernate ORM version:
ImplicitNamingStrategy:
PhysicalNamingStrategy:
Dialect:
DDL setting:
Identifier quoting setting:
ID generator / implicit sequence naming:
```

After upgrading, inspect **the actual effective values** instead of reading only one `application.yml` file. An environment variable or customizer can override file settings.

## 11. Plain Hibernate Configuration

Example if pinning specific strategies:

```properties
hibernate.implicit_naming_strategy=org.hibernate.boot.model.naming.ImplicitNamingStrategyJpaCompliantImpl
hibernate.physical_naming_strategy=org.hibernate.boot.model.naming.PhysicalNamingStrategyStandardImpl
```

This avoids relying on shifting defaults. However, it is valid only if the class names/properties match the Hibernate version in use.

Never change both strategies simultaneously in production just to rename a single column. Find the mapping root cause and change only the necessary scope.

## 12. Spring Boot Configuration

Two common configuration approaches:

```properties
spring.jpa.hibernate.naming.implicit-strategy=org.hibernate.boot.model.naming.ImplicitNamingStrategyJpaCompliantImpl
spring.jpa.hibernate.naming.physical-strategy=org.hibernate.boot.model.naming.PhysicalNamingStrategyStandardImpl
```

Or passing Hibernate settings directly:

```properties
spring.jpa.properties.hibernate.implicit_naming_strategy=org.hibernate.boot.model.naming.ImplicitNamingStrategyJpaCompliantImpl
spring.jpa.properties.hibernate.physical_naming_strategy=org.hibernate.boot.model.naming.PhysicalNamingStrategyStandardImpl
```

Choose **one authoritative location** per setting. If configured in both places with conflicting values, verify precedence in the running Spring Boot version.

Test all profiles: dev, test, staging, production. A local H2 database may accept identifiers differently from production PostgreSQL.

## 13. A Custom `PhysicalNamingStrategy`

When an organization needs a custom convention, it can implement the interface. Illustrative example using snake_case for unquoted identifiers while keeping quoted identifiers untouched:

```java
import java.util.Locale;
import org.hibernate.boot.model.naming.Identifier;
import org.hibernate.boot.model.naming.PhysicalNamingStrategy;
import org.hibernate.engine.jdbc.env.spi.JdbcEnvironment;

public final class CompanyNamingStrategy
        implements PhysicalNamingStrategy {

    private Identifier convert(Identifier id) {
        if (id == null || id.isQuoted()) {
            return id;
        }
        String snake = id.getText()
            .replaceAll("([A-Z]+)([A-Z][a-z])", "$1_$2")
            .replaceAll("([a-z0-9])([A-Z])", "$1_$2")
            .toLowerCase(Locale.ROOT);

        return Identifier.toIdentifier(snake, false);
    }

    @Override
    public Identifier toPhysicalCatalogName(
            Identifier name, JdbcEnvironment env) {
        return convert(name);
    }

    @Override
    public Identifier toPhysicalSchemaName(
            Identifier name, JdbcEnvironment env) {
        return convert(name);
    }

    @Override
    public Identifier toPhysicalTableName(
            Identifier name, JdbcEnvironment env) {
        return convert(name);
    }

    @Override
    public Identifier toPhysicalSequenceName(
            Identifier name, JdbcEnvironment env) {
        return convert(name);
    }

    @Override
    public Identifier toPhysicalColumnName(
            Identifier name, JdbcEnvironment env) {
        return convert(name);
    }
}
```

This is an **illustrative implementation**. It does not handle name collisions, reserved words, identifier length limits, organization-specific acronym conventions, or dialect-specific rules.

When writing a custom strategy:

- Accept and return `Identifier` without losing the `isQuoted()` flag.
- Handle `null`.
- Use `Locale.ROOT` instead of the default locale.
- Do not auto-pluralize names without an explicit contract.
- Test acronyms, lowercase/uppercase, Unicode, and names already containing underscores.
- Ensure two distinct logical names do not collide on the same physical name unintentionally.
- Watch schema/catalog methods so you do not inadvertently alter namespaces.

If the strategy uses `JdbcEnvironment`, tests must supply an appropriate environment; do not assume every implementation accepts `null`.

## 14. Naming Strategies Must Be Deterministic Across Builds and Environments

Good physical naming must produce identical output for identical input regardless of:

- Developer machine vs. CI.
- OS locale.
- Timezone.
- Class scanning order.
- Entity initialization order.
- Node A vs. Node B in a cluster.
- New builds on the same pinned version.

Avoid generators relying on runtime counters, randomness, or locale-dependent casing.

A collision bug:

```java
private String orderID;
private String orderId;
```

Both properties can collapse to `order_id` depending on the snake_case algorithm. Hibernate mapping may fail or two fields may target the same physical column.

**A naming strategy is a name transformation, yet it must be engineered as a testable part of the schema contract.**

## 15. Naming Strategy Is Not a Schema Migration

Switching the physical strategy from standard to snake_case:

```text
Before:
  Hibernate uses table PurchaseOrder

After:
  Hibernate uses table purchase_order

Database:
  PurchaseOrder still exists, not RENAMED
```

This upgrade **does not automatically rename the database table**. If `hbm2ddl.auto=update` is enabled, Hibernate may treat the new table as a missing object and attempt to create it, leaving real data behind in the old table.

Consequences:

- An empty new table makes the app appear to have lost data.
- FKs/indexes remain attached to the old table.
- ETL or reports continue referencing the old name.
- Rolling back the Java binary does not undo executed DDL.
- Data easily splits across two different tables.

The solution must be **preserving old physical names** or **writing an intentional migration**. Never let auto-update decide new names.

## 16. Hibernate Schema Management: `validate`, `update`, `create`

Familiar schema management modes:

| Mode | Purpose | Notes During Upgrade |
|---|---|---|
| `none` | Does not touch schema | Requires independent migration/validation |
| `validate` | Checks some mapping/schema expectations | Useful for catching missing names |
| `update` | Attempts to adjust schema per metadata | Unsafe for production renames |
| `create` | Creates schema from mapping | Do not use with production data |
| `create-drop` | Creates and drops per lifecycle | Suitable only for controlled test/dev |

Common configuration:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

Or plain Hibernate:

```properties
hibernate.hbm2ddl.auto=validate
```

`validate` is not a complete schema diff across all indexes, unique constraints, FK names, triggers, procedures, grants, or sequence settings. Thus **passing `validate` does not mean every DDL object is identical**.

For production, use Flyway/Liquibase or an equivalent DB migration process to manage schemas; Hibernate `validate` acts as a layer for catching mapping drift.

## 17. Impact on Join Columns

```java
@Entity
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private PurchaseOrder purchaseOrder;
}
```

Without `@JoinColumn`, the FK column name depends on implicit naming and the referenced PK column. Renaming the association from `purchaseOrder` to `order` can change the implicit column name even if the database schema has not changed.

Preserve the physical name via explicit mapping:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(
    name = "purchase_order_id",
    referencedColumnName = "id",
    foreignKey = @ForeignKey(name = "fk_order_line_purchase_order")
)
private PurchaseOrder purchaseOrder;
```

You must still verify whether the physical strategy transforms these literal strings.

With composite primary keys, use `@JoinColumns` to declare all column pairs completely. Refactoring a field name or embedded ID can affect implicit column naming in multiple places.

## 18. Join Tables in Many-to-Many

```java
@Entity
public class Student {

    @Id
    private Long id;

    @ManyToMany
    private Set<Course> courses = new HashSet<>();
}
```

Hibernate must infer both the join table name and both foreign-key columns. If the naming strategy changes, not just one table but multiple names can change.

An explicit mapping:

```java
@ManyToMany
@JoinTable(
    name = "student_courses",
    joinColumns = @JoinColumn(
        name = "student_id",
        referencedColumnName = "id"
    ),
    inverseJoinColumns = @JoinColumn(
        name = "course_id",
        referencedColumnName = "id"
    )
)
private Set<Course> courses = new HashSet<>();
```

The `mappedBy` side should not declare a competing join table. The owning side of the association must be clearly identified so Hibernate does not map the relationship incorrectly.

When the join table already holds data, renaming the table/columns is a real data migration, not merely editing Java annotations.

## 19. `ElementCollection` and Collection Tables

```java
@Entity
public class Customer {

    @Id
    private Long id;

    @ElementCollection
    private Set<String> tags = new HashSet<>();
}
```

Without `@CollectionTable`/`@Column`, Hibernate infers the table, owner join column, and value column. To lock down the schema:

```java
@ElementCollection
@CollectionTable(
    name = "customer_tags",
    joinColumns = @JoinColumn(name = "customer_id")
)
@Column(name = "tag_value", nullable = false)
private Set<String> tags = new HashSet<>();
```

Annotations like `@OrderColumn` and `@MapKeyColumn` can also use implicit names. If column `position_index` already exists, specify `@OrderColumn(name="position_index")` where appropriate.

## 20. Embeddables and `AttributeOverride`

An embedded type may be reused multiple times:

```java
@Embeddable
public class Address {
    private String city;
    private String postalCode;
}

@Entity
public class Customer {

    @Id
    private Long id;

    @Embedded
    private Address billingAddress;

    @Embedded
    private Address shippingAddress;
}
```

Both embedded values have properties `city` and `postalCode`. Relying on implicit names may cause a mapping collision or require an implicit naming strategy using component paths. In suitable Hibernate versions, `ImplicitNamingStrategyComponentPathImpl` is an option, though compatibility must be verified.

Explicit mapping:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "city",
        column = @Column(name = "billing_city")
    ),
    @AttributeOverride(
        name = "postalCode",
        column = @Column(name = "billing_postal_code")
    )
})
private Address billingAddress;

@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "city",
        column = @Column(name = "shipping_city")
    ),
    @AttributeOverride(
        name = "postalCode",
        column = @Column(name = "shipping_postal_code")
    )
})
private Address shippingAddress;
```

For associations inside embeddables, `@AssociationOverride` may be needed to control join columns.

## 21. Secondary Tables and Inheritance

Mappings frequently overlooked in schema diffs:

- `@SecondaryTable`/`@SecondaryTables`.
- `@PrimaryKeyJoinColumn`.
- `@Inheritance(strategy = JOINED)`.
- `@DiscriminatorColumn`.
- `TABLE_PER_CLASS` entities.
- Subtype association/collection tables.

Example:

```java
@Entity
@Table(name = "employees")
@SecondaryTable(
    name = "employee_details",
    pkJoinColumns = @PrimaryKeyJoinColumn(
        name = "employee_id",
        referencedColumnName = "id"
    )
)
public class Employee {

    @Id
    private Long id;

    @Column(table = "employee_details", name = "passport_no")
    private String passportNo;
}
```

If the physical strategy changes, both tables and the primary-key join column must be verified. With `JOINED` inheritance, a wrong subclass table name can cause polymorphic queries to fail on `JOIN`, which is hard to catch if tests only cover root entities with base-type data.

## 22. Index, Unique, and Foreign-Key Constraint Names

Constraint/index names are part of the schema:

```java
@Entity
@Table(
    name = "users",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_users_email",
        columnNames = "email"
    ),
    indexes = @Index(
        name = "ix_users_status_created",
        columnList = "status, created_at"
    )
)
public class UserAccount {

    @Id
    private Long id;

    @Column(name = "email")
    private String email;

    @Column(name = "status")
    private String status;

    @Column(name = "created_at")
    private Instant createdAt;
}
```

`@UniqueConstraint(name=...)`, `@Index(name=...)`, and `@ForeignKey(name=...)` allow specifying DDL names. However, generated constraint naming, hashing, dialect quoting, and database normalization vary across versions and providers.

A schema diff may propose:

```text
DROP CONSTRAINT FK_OLD_HASH
ADD CONSTRAINT fk_order_customer
```

even when the FK definition is equivalent. On large tables, dropping/recreating an FK can lock data or trigger expensive validation scans. Distinguish **cosmetic renames** from actual changes in referential semantics.

## 23. `@Index.columnList` and Physical Names

```java
@Table(
    name = "purchase_orders",
    indexes = @Index(
        name = "ix_orders_customer_created",
        columnList = "customer_id, created_at"
    )
)
```

Indexes must reference the actual physical columns in the database. If mappings and naming strategies alter a column to a different name, either the annotation above or migration DDL may break.

When schemas are managed by Flyway/Liquibase, indexes can be defined in migrations. Do not let annotations and migration scripts describe two different schemas and expect Hibernate to resolve them.

## 24. Hibernate 5 → 6: Implicit Sequence Naming Changes

A notable change when upgrading Hibernate 5 to Hibernate 6 is **implicit database sequence names** in certain generator configurations.

Some Hibernate 5 applications defaulted to `hibernate_sequence` shared across many entities when sequence-based ID generation did not explicitly specify a sequence name. In Hibernate 6, the default rule for implicit database sequences can shift to per-entity-hierarchy sequences.

Illustrative example:

```text
Old: hibernate_sequence

New:
  Product_SEQ
  Customer_SEQ
  PurchaseOrder_SEQ
```

Exact names depend on `@GeneratedValue`, Dialect, implicit database object naming strategy, and physical naming. Do not assume every project sees those exact names.

### Consequences

- `INSERT` fails with `"sequence does not exist"`.
- Startup schema validation fails.
- Auto-update creates new extra sequences.
- ID allocation becomes incompatible with existing data.
- When two versions run side by side, generators risk drawing from separate ID pools.

### Compatibility Configuration

Some Hibernate 6 versions support:

```properties
hibernate.id.db_structure_naming_strategy=legacy
```

Depending on version, other strategy options exist. Read the target version's migration guide rather than treating `legacy` as a universal fix. **Sequence naming is a separate axis from entity/table physical naming.**

## 25. Explicit `SequenceGenerator` and Database Increment

A stable mapping:

```java
@Entity
public class Product {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "product_id_generator"
    )
    @SequenceGenerator(
        name = "product_id_generator",
        sequenceName = "product_id_seq",
        allocationSize = 50
    )
    private Long id;
}
```

Verify against the database:

- Does `product_id_seq` exist in the right schema?
- Is the Hibernate allocation optimizer compatible with the DB sequence increment?
- Is the current value/range safe relative to existing IDs?
- Do external writers share the same sequence?
- During rolling deploys, do both versions share generator semantics?

**Do not blindly set the sequence value to `MAX(id)+1` without understanding pooled allocation semantics.** With pooled optimizers and multiple app nodes, a naive adjustment can create ID collisions or gaps. Explicit sequence names may also pass through physical naming transformation depending on implementation.

## 26. `@GeneratedValue(AUTO)` Lacks a Fixed Sequence Name

`GenerationType.AUTO` lets the provider pick an identifier generation mechanism. Hibernate may pick a sequence, identity, or another mechanism depending on DBMS, mapping, and version.

Therefore, when upgrading:

- Check the actual generator strategy selected.
- Inspect SQL emitted on `INSERT`.
- Check sequence/table generator names if present.
- Compare behavior against existing data.
- Do not assume all `AUTO` usages share `hibernate_sequence`.

For long-lived applications, if the generator is part of a contract shared with jobs or other services, explicit `@SequenceGenerator`/`@TableGenerator` is usually easier to control.

## 27. Quoted Identifiers and Reserved Words

Names like `order`, `user`, or `group` can be reserved words or special keywords in DBMSs.

Mapping:

```java
@Entity
@Table(name = "order")
public class PurchaseOrder {
    @Id
    private Long id;
}
```

may produce invalid SQL if unquoted.

Hibernate supports quoting identifiers in mappings, e.g., using Hibernate's backtick syntax:

```java
@Entity
@Table(name = "`order`")
public class PurchaseOrder {
    @Id
    private Long id;
}
```

Backticks in the annotation are Hibernate's marker for a quoted identifier—not meaning SQL on every DBMS uses backticks. The Dialect picks the right quoting syntax for the target database.

### Quoted vs. Unquoted Differ

In PostgreSQL:

```sql
-- Unquoted identifiers are typically lowercased:
select * from CustomerOrder;

-- Quoted identifiers preserve exact case:
select * from "CustomerOrder";
```

These two queries can look up two different database objects.

### Global Quoting

A Hibernate setting in certain versions:

```properties
hibernate.globally_quoted_identifiers=true
```

Enabling global quoting can prevent Hibernate from finding tables previously created with unquoted lowercase names. It also affects schemas/catalogs, column definitions, and migration scripts. Never turn on global quoting in production just to fix one keyword.

## 28. Identifier Length Limits and Collisions

DBMSs enforce identifier length limits. PostgreSQL commonly limits identifiers to 63 bytes in standard builds; other DBMSs have version-specific limits.

Very long names:

```text
foreign_key_purchase_order_line_product_catalog_variant_composite_identifier
```

may be truncated by the DBMS or handled specially by the ORM/DDL generator. If two names collide after truncation, constraint creation fails.

Other risks:

- Unicode names have byte lengths differing from character counts.
- Case folding collapses two identifiers to the same name.
- Snake_case converters collide `orderID` and `orderId`.
- Auto-generated hashed FK/index names differ across tool versions.

Establish length-bounded naming conventions, use explicit short names for important constraints, and verify in the database catalog.

## 29. Composite Keys and `@MapsId`

```java
@Embeddable
public class OrderLineId implements Serializable {
    private Long orderId;
    private Integer lineNo;
}

@Entity
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    @MapsId("orderId")
    @ManyToOne
    @JoinColumn(name = "order_id")
    private PurchaseOrder order;
}
```

Composite IDs tightly couple join and PK columns. Changing a Java property or implicit strategy can impact multiple columns simultaneously.

Check:

- All components of the composite PK.
- Referenced PK columns of FKs.
- Join column ordering.
- Indexes for composite keys.
- Physical column names and constraints.
- Never generating two separate columns for the same physical key.

Do not treat naming upgrades as cosmetic for composite-key mappings.

## 30. Distinguishing Java Type, JPQL Entity Name, and Database Table

```java
@Entity(name = "AccountUserEntity")
@Table(name = "users")
public class AccountUser {

    @Id
    private Long id;
}
```

There are three names:

- Java class: `AccountUser`.
- JPQL entity name: `AccountUserEntity`.
- Database table logical name: `users`, which then goes through the physical strategy.

Renaming the Java class can affect implicit table names. Changing `@Entity(name=...)` affects JPQL query names, **not the database table naming mechanism**.

For code refactoring:

```java
// Java name changes, physical schema remains fixed.
@Entity
@Table(name = "users")
public class AccountUser {
    @Id
    private Long id;
}
```

Keeping an explicit table name allows Java refactoring without a migration. Conversely, removing this annotation during cleanup can redirect the mapping to a different name.

## 31. Renaming a Java Field Does Not Force Renaming the Column

Before refactoring:

```java
@Column(name = "customer_id")
private Long customerId;
```

After:

```java
@Column(name = "customer_id")
private Long buyerId;
```

The DB column can remain `customer_id`, subject to physical naming transformation. This lets you refactor domain naming without a data migration.

If `@Column` is removed:

```java
private Long buyerId;
```

Hibernate may use implicit name `buyerId` and physical name `buyer_id`. Deleting the annotation has become a schema-breaking change.

**Never "clean up" explicit annotations from entities merely because they resemble the current naming convention.**

## 32. Are Explicit Names Always Better Than Implicit Ones?

In greenfield projects, a stable convention reduces annotation boilerplate. However, with shared schemas, external consumers, or migration scripts, physical names are a public contract.

Prefer explicit names for:

- Important tables/columns with external SQL/reporting consumers.
- Join tables and join columns.
- Collection/secondary tables.
- Sequences and generators.
- Operationally significant constraints/indexes.
- Inheritance mappings.
- Columns with exceptional names or requiring quoting.

A balanced approach:

1. Pin naming strategies.
2. Follow conventions for new objects.
3. Use explicit names to preserve legacy schemas.
4. Keep physical identifiers unchanged during Java-only refactors.
5. Accompany every physical name change with a dedicated migration.

## 33. Schema Diff Before and After Upgrade

Organize a comparison:

```text
OLD Hibernate + old config
     |
     +--> export mapping/DDL snapshot
                     |
                     v
                Compare
                     ^
                     |
NEW Hibernate + new config
     |
     +--> export mapping/DDL snapshot
```

Objects to compare:

- Catalog/schema names.
- Entity tables, columns, types, and nullability.
- Join tables, collection tables, secondary tables.
- Composite keys, PK/FK, unique constraints.
- Index names and index columns.
- Sequences and identifier generator assumptions.
- Inheritance/discriminator mappings.
- Quoted/unquoted behavior.
- Default expressions/collations.

The goal is not byte-identical generated DDL—Dialects can change formatting. The goal is verifying **the physical schema contract remains compatible with existing data**.

## 34. Schema Validation and Integration Tests

Against a test database built from production-equivalent migrations:

1. Run all Flyway/Liquibase migrations.
2. Start the candidate Hibernate setup with `ddl-auto=validate`.
3. Test persisting/loading entities with explicit and implicit names.
4. Test many-to-one, many-to-many, and element collections.
5. Test composite keys and inheritance/secondary tables.
6. Test `@GeneratedValue`/sequences.
7. Capture SQL and inspect physical identifiers.
8. Verify Hibernate does not silently create new tables/columns.
9. Compare database catalog against expected schema.
10. Test with the exact profile/configuration used in production.

If production uses PostgreSQL, prefer PostgreSQL in integration tests, e.g. Testcontainers. H2 may fail to reproduce the case folding, sequence, or DDL behavior of the production engine.

## 35. Unit Testing a Custom Physical Naming Strategy

For `CompanyNamingStrategy` above:

```java
@Test
void convertsPascalCase() {
    var strategy = new CompanyNamingStrategy();

    Identifier result = strategy.toPhysicalTableName(
        Identifier.toIdentifier("PurchaseOrder"),
        null
    );

    assertEquals("purchase_order", result.getText());
}

@Test
void preservesQuotedName() {
    var strategy = new CompanyNamingStrategy();

    Identifier result = strategy.toPhysicalTableName(
        Identifier.toIdentifier("OrderHeader", true),
        null
    );

    assertEquals("OrderHeader", result.getText());
    assertTrue(result.isQuoted());
}
```

Passing `null` for `JdbcEnvironment` is only acceptable in this example because the implementation above does not use it. Real custom strategies may require `Dialect`/`JdbcEnvironment`, so tests must supply matching metadata.

Also test:

```text
firstName          -> first_name
URLValue           -> url_value
already_snake_case -> already_snake_case
OrderID            -> order_id
quoted OrderID     -> OrderID
orderID/orderId    -> detect collision if identical result
```

Beyond unit tests, integration tests are needed to prove Hibernate metadata and the DBMS handle the results properly.

## 36. Flyway/Liquibase Must Be the Explicit Source of Schema Changes

Example rename migration in PostgreSQL:

```sql
-- Illustrative only when rename is an intentional decision.
alter table purchase_order rename to purchase_orders;
alter table purchase_orders
    rename column created_at to submitted_at;
```

Do not copy into production without checking real object names, FKs/indexes/triggers, quoting, privileges, and downstream consumers.

A good migration should:

- Have its own version and undergo review.
- Be tested on a database clone with production-equivalent data.
- Account for app/migration deployment order.
- Have a rollback/roll-forward strategy.
- Avoid losing data while older Hibernate versions still run.
- Account for DBMS lock durations and table rewrites.
- Confirm external SQL callers remain compatible or are migrated.

An annotation or naming property **does not replace a migration script**.

## 37. Separating Framework Upgrades from Schema Renames

Upgrading Hibernate, Spring Boot, mapping conventions, and the DB schema all at once makes the change scope far too broad.

### Phase A — Upgrade Framework, Keep Schema

- Pin implicit/physical naming strategies.
- Keep old table/column names via explicit mappings where needed.
- Keep sequence/generator semantics.
- Run `validate` and integration tests.
- Do not perform renames solely to make code "prettier".

### Phase B — Intentional Rename

- Define target physical names.
- Write Flyway/Liquibase migrations.
- Identify external consumers.
- Plan when to switch application mappings.
- Design zero-downtime/rollback where needed.
- Verify permissions, indexes, and dependencies.

The two phases do not always have to be separate releases, yet separating the two concerns aids root-cause analysis and reduces risk.

## 38. Rolling Deployment and Expand–Contract

Suppose you want to rename column `customerCode` to `customer_code` while blue/green deployment requires old/new versions to run concurrently.

One model:

```text
1. EXPAND:
   create new column, keep old column

2. TRANSITION:
   backfill data and sync writes to both columns
   or use a verified DB view/trigger design

3. SWITCH:
   new app uses customer_code
   old app continues using customerCode

4. CONTRACT:
   once no old app remains, remove compatibility column
```

Expand–contract is not mandatory for every rename. With a maintenance window and fast DBMS metadata renames, a direct rename can be simpler. However, **naming strategies do not automatically provide backward compatibility when two application versions share a database**.

## 39. Binary Rollback Does Not Roll Back the Schema

A new release renames a table via migration. If the new Java version hits a bug, simply rolling back the old binary can leave the old app looking for the renamed table.

Therefore you need:

- A DB rollback or roll-forward plan.
- Testing the old version on the expanded schema if rolling deploys are required.
- Backups/snapshots per policy.
- Not dropping old columns/tables before consumers are gone.
- Never letting `hbm2ddl.auto=update` add objects that make rollbacks unpredictable.

A committed database migration can be difficult or impossible to fully reverse if data conversions occurred.

## 40. Case Study: Refactoring an Association Property

Initially:

```java
@Entity
public class Invoice {

    @Id
    private Long id;

    @ManyToOne
    private Customer owner;
}
```

The database currently has column `owner_id` from the old mapping. A developer renames the property to `billingCustomer`:

```java
@ManyToOne
private Customer billingCustomer;
```

Without `@JoinColumn`, Hibernate may expect `billing_customer_id`. A Java refactor unintentionally turned into a DB change.

To preserve the schema:

```java
@ManyToOne
@JoinColumn(name = "owner_id")
private Customer billingCustomer;
```

To rename in the DB for real:

- Write a migration from `owner_id` → `billing_customer_id`.
- Update FKs/indexes/queries and external callers.
- Update mappings per the deployment plan.
- Use compatibility migrations if old/new app versions run concurrently.

## 41. Case Study: Empty Table Appears After Upgrade

Suppose:

```text
Old app:
  logical UserProfile
  physical UserProfile

New app:
  physical user_profile

Database:
  already has old table UserProfile with data
```

If auto-update schema is enabled, Hibernate may create an empty `user_profile` table. The new app queries the empty table and operators think data was lost.

Investigation:

1. Disable schema auto-update in the environment under analysis.
2. Inspect the DB catalog: do two distinct tables exist?
3. Inspect naming strategies before/after upgrade.
4. Inspect generated SQL and DDL logs.
5. Identify the authoritative data source.
6. Restore compatible mapping or execute a safe migration.

Do not rush to copy rows from the old table to the new table before understanding primary keys, foreign keys, sequences, and write synchronization.

## 42. Case Study: Missing Sequence After Hibernate 6 Upgrade

```text
Old database:
  table orders
  sequence hibernate_sequence

Mapping:
  @GeneratedValue(strategy = SEQUENCE), no sequenceName

After upgrade:
  Hibernate expects Order_SEQ or equivalent new name
```

The outcome can be insert failures or schema update creating a new sequence with an unsuitable starting value. If old and new applications write simultaneously, using two different generators is even more dangerous.

Resolution:

- Pin a compatible implicit generator naming strategy, or specify explicit `sequenceName`.
- Check DB sequence increment, `allocationSize`, and optimizer.
- Align sequence state per actual semantics rather than guessing.
- Test inserts on a database clone with existing data.
- Verify compatibility during rolling deployment.

This illustrates why comparing only table/column names is insufficient.

## 43. Common Errors

### `"relation/table does not exist"`

Check physical table name, schema/search path, quoted/unquoted casing, Dialect, environment profile, and database connection. Do not assume data was deleted.

### `"column does not exist"`

Check snake_case conversion, implicit FK naming, Java field refactoring, and quoted identifier casing.

### `"Sequence does not exist"`

Check Hibernate 6 implicit sequence naming, `@SequenceGenerator`, schema/permissions, and generator configuration.

### `"@Column was specified yet still changed"`

Explicit annotations supply the logical identifier; the physical strategy can still transform that name.

### `"Schema update created new tables/columns"`

Disable auto-update, compare mappings against the DB, and resolve via compatible mappings or intentional migrations.

### `"Schema validate passes yet FK/index is wrong"`

Validation is incomplete for all objects. Use DB metadata and migration diffs.

### `"Dev passes yet production fails"`

Compare DBMSs, identifier case sensitivity, configuration, migrations, schemas, privileges, and dialects.

### `"Two Java properties map to the same column"`

Custom snake_case conversion can collide; test naming strategies with acronyms.

### `"Class refactor changed table name"`

Without explicit `@Table`, implicit table names depend on the class name.

### `"Foreign key dropped/recreated despite unchanged semantics"`

Constraint naming drift; distinguish cosmetic renames from definition changes and avoid unnecessary risky DDL.

## 44. Pre-Upgrade Checklist

| Category | What to Check |
|---|---|
| Versions | Hibernate ORM, Spring Boot, JDBC driver, DBMS |
| Effective config | Implicit strategy, physical strategy, Dialect, quoting |
| Core mappings | Explicit and implicit table/column names |
| Associations | Join columns, join tables, collection tables |
| Complex mappings | Embeddables, composites, inheritance, secondary tables |
| ID generators | Sequence names, `allocationSize`, increment/optimizer |
| Constraints | Primary key, foreign key, unique, index names/definitions |
| Case | Quoted/unquoted, DB case folding, and filesystem rules |
| Migration | Flyway/Liquibase source of truth and deployed versions |
| DDL policy | Production forbids uncontrolled auto-create/update |
| Validation | Candidate app boots against existing migrated schema |
| Integration | CRUD, relationship, and generator tests on real DBMS |
| Rollout | Old/new app compatibility, blue/green, rolling upgrade |
| Consumers | Reports, ETL, stored procedures, external services |
| Recovery | Rollback/roll-forward plan, backups, and monitoring |

## 45. Decision Workflow Diagram

```mermaid
flowchart TD
    A["Upgrade Hibernate/Spring Boot"] --> B["Record naming + schema baseline"]
    B --> C["Boot new version on migrated DB"]
    C --> D{"Any physical identifier drift?"}
    D -->|No| E["Validate and integration tests"]
    D -->|Yes| F{"Intentional rename?"}
    F -->|No| G["Pin strategies/explicit names"]
    G --> C
    F -->|Yes| H["Write migration and compatibility plan"]
    H --> I{"Rolling deployment?"}
    I -->|Yes| J["Expand/transition/contract"]
    I -->|No| K["Rename during maintenance plan"]
    J --> E
    K --> E
    E --> L["Deploy, monitor, and keep rollback ready"]
```

A difference in generated DDL does not by itself prove a migration is needed. You must decide whether drift is a compatibility bug or an intended change.

## 46. Naming Conventions for New Projects

Before creating a new schema, the team should agree on:

- Table names: singular/plural, lowercase snake_case.
- Column names: lowercase snake_case.
- Primary key convention: `id` or `<entity>_id`.
- Foreign key columns: `<relationship>_id`.
- Join table naming: stable owner/inverse order.
- Sequence names: `<entity>_id_seq` if DBMS supports sequences.
- FK/unique/index prefixes: `fk_`, `uk_`, `ix_`.
- Identifier length limits per DBMS.
- Rules for acronyms and collisions.
- Avoiding reserved words or unnecessary case-sensitive quoting.
- Migration script ownership and review workflows.

A convention does not need to match Hibernate defaults. What matters is that it is **stable, testable, and compatible with deployed schemas**.

## 47. Summary: Keep the Schema Contract Stable

In Hibernate:

- **`ImplicitNamingStrategy`** decides logical names when explicit annotations are omitted.
- **`PhysicalNamingStrategy`** turns logical names into physical identifiers, potentially transforming even explicit names.
- **Database/Dialect** further applies quoting, casing, and identifier limits.
- **Migration scripts** are where actual schema changes belong intentionally.

Key principles:

1. **Do not rely on undocumented defaults.** Hibernate core and Spring Boot can differ across versions.
2. **Explicit `@Table`/`@Column` does not guarantee fixed SQL names** if a physical strategy transforms them.
3. **Renaming Java classes/properties can alter implicit schemas** unintentionally.
4. **Evaluate all object names**, not just tables/columns: joins, collections, indexes, constraints, sequences.
5. **Upgrading Hibernate 5→6 requires checking sequence naming and allocation semantics** when using implicit generators.
6. **Quoting and DB case folding are separate concerns**, especially across PostgreSQL, Oracle, and MySQL on different OSs.
7. **Never use `hbm2ddl.auto=update` as a production rename tool.**
8. **Pin naming strategies or explicit mappings to preserve compatibility** when the goal is purely a framework upgrade.
9. **When genuinely changing the schema, use reviewed Flyway/Liquibase/DDL** with rollout/rollback plans.
10. **Run schema validation and integration tests against a real DBMS**, rather than assuming safety from annotations.
11. **Check external consumers and rolling deployments** before renaming.
12. **Prefer preserving data over renaming to match a new style** unless there is substantial business benefit.

Treat the naming strategy as part of the contract between the Java application and the relational database. When upgrading Hibernate or Spring Boot, the default goal is **not altering existing physical identifiers**. When you do want to rename, perform it as a controlled database migration—never let an ORM configuration change make that decision for you.
