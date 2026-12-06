# Separating Generated Code from Handwritten SQL or Models

Code generation tools can produce Java models, Mapper interfaces, and basic SQL from a database schema. With MyBatis, this cuts repetitive work such as column mapping, CRUD declarations, and updating data types when table structures change. However, generated code does not inherently know your application's business rules, reporting queries, authorization requirements, or transaction boundaries.

If you edit custom SQL and domain models directly inside files owned by the generator, the next regeneration can overwrite them, merge inaccurately, or leave out-of-sync code behind. A reliable organization clearly defines what tools generate and what humans maintain, linking them through intentional contracts.

## 1. Distinguish the two sources of truth

In a sound workflow:

```text
Migrations + generator configuration + tool version
    → inputs for generating baseline data-access code.

Business requirements + query design
    → inputs for domain models, custom SQL, and handwritten adapters.
```

Generated code is a derived product of defined inputs. If a bug has to be patched manually after every regeneration, the fix does not live in the true source of ownership: you likely need to adjust configuration, customize generator templates/plugins, or move the behavior into a handwritten file.

Do not assume every project needs code generation. A small module with a handful of Mappers can be easier to maintain with handwritten SQL. Conversely, when many tables share identical basic operations, a generator can reduce errors and keep mappings uniform.

## 2. Tools and generation modes determine output artifacts

MyBatis Generator has multiple configurations and target runtimes. It does not produce the exact same file layout in every scenario.

| Output style | Notable characteristics |
|---|---|
| Classic MyBatis models, Mappers, and XML | May include `Example` classes, CRUD statements, and mapper XML |
| MyBatis Dynamic SQL code | May include table/column support classes and mappers with a different structure from classic XML |
| In-house generators or templates | Overwrite, merge, naming, and layout depend on that specific tool |

The examples in this guide follow layouts typical of `targetRuntime="MyBatis3"` with XML-mapper Java clients. Do not apply this exact file list verbatim to projects using MyBatis Dynamic SQL or a different generator.

Before drawing boundaries, establish:

- Which files the tool generates.
- Which files can be overwritten or merged.
- Which stale files can linger when tables or model names change.
- Whether outputs are stored in Git or generated during builds.
- Which settings affect Java types, property names, and statements.

## 3. Place generated and handwritten files in two clear areas

A structure when storing generated code in the repository:

```text
src/main/java/com/example/shop/
├── persistence/
│   └── generated/
│       ├── model/
│       │   ├── OrderRecord.java
│       │   └── OrderRecordExample.java
│       └── mapper/
│           └── OrderRecordMapper.java
└── order/
    ├── domain/
    │   └── Order.java
    └── persistence/
        └── mybatis/
            ├── OrderQueryMapper.java
            ├── OrderWriteMapper.java
            ├── OrderSummaryRow.java
            └── MyBatisOrderRepository.java

src/main/resources/
└── mybatis/
    ├── generated/
    │   └── OrderRecordMapper.xml
    └── order/
        ├── OrderQueryMapper.xml
        └── OrderWriteMapper.xml
```

Principles that matter more than specific package names:

1. Configure the generator to write exclusively into its designated area.
2. Keep domain models and custom SQL outside that area.
3. Reviewers can quickly tell which files are regenerated.
4. No two files from different sources define the same statement ID.
5. Both areas are properly registered and packaged in the build.

If you prefer keeping everything grouped by business domain, you can use:

```text
order/persistence/mybatis/generated/
order/persistence/mybatis/custom/
```

This still preserves ownership boundaries. You are not forced to dump all generated code across the whole application into one global package.

### A concise ownership convention

| Area | Primary source of change | Edited directly? |
|---|---|---|
| `generated/model` | Schema, configuration, and generator | By convention, no manual edits |
| `generated/mapper` and generated XML | Generator | Do not add business SQL directly |
| `order/domain` | Business rules | Yes |
| `order/.../OrderQueryMapper` | Business query design | Yes |
| Repository adapter | Persistence contract and model translation | Yes |

The convention against manual edits is a design choice to preserve reproducibility. If a team relies on an explicitly supported generator extension mechanism, document that scope rather than assuming every file is always safe to edit.

## 4. Separate namespaces protect handwritten statements

Suppose the generator produces the interface:

```text
com.example.shop.persistence.generated.mapper.OrderRecordMapper
```

Corresponding XML namespace:

```xml
<mapper namespace="com.example.shop.persistence.generated.mapper.OrderRecordMapper">
  <!-- Generator-managed statements -->
</mapper>
```

Custom search SQL should have a distinct interface and namespace:

```java
package com.example.shop.order.persistence.mybatis;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderQueryMapper {
    List<OrderSummaryRow> findByCustomer(
        @Param("tenantId") long tenantId,
        @Param("customerId") long customerId,
        @Param("limit") int limit
    );
}
```

```xml
<mapper namespace="com.example.shop.order.persistence.mybatis.OrderQueryMapper">
  <resultMap id="summary"
             type="com.example.shop.order.persistence.mybatis.OrderSummaryRow">
    <id property="id" column="id"/>
    <result property="orderNumber" column="order_number"/>
    <result property="totalAmount" column="total_amount"/>
    <result property="itemCount" column="item_count"/>
  </resultMap>

  <select id="findByCustomer" resultMap="summary">
    SELECT o.id,
           o.order_number,
           o.total_amount,
           COUNT(i.id) AS item_count
    FROM orders o
    LEFT JOIN order_item i
      ON i.order_id = o.id
     AND i.tenant_id = o.tenant_id
    WHERE o.tenant_id = #{tenantId}
      AND o.customer_id = #{customerId}
    GROUP BY o.id, o.order_number, o.total_amount
    ORDER BY o.id DESC
    LIMIT #{limit}
  </select>
</mapper>
```

The example uses a database supporting `LIMIT`, such as PostgreSQL. `OrderSummaryRow` is a handwritten DTO with appropriate properties and types; `itemCount` needs a type able to hold the count. The application layer validates tenant, access permissions, and limits before running the query.

The query returns a projection containing `itemCount`, not a single row of the `orders` table. Forcing this result into the generated model just to reuse an existing class obscures the data contract.

### Never share one namespace hoping two files cooperate automatically

MyBatis can load multiple resources, yet splitting statements of a single namespace across a generated file and a handwritten file blurs ownership. Duplicate IDs can break configuration; if the generator alters statements or fragments, handwritten SQL can break too.

Separate namespaces create a cleaner boundary. If a project intentionally splits a namespace, enforce non-overlapping ID rules and test resource loading rather than relying on distinct filenames alone.

## 5. Generated models do not automatically become domain models

A table-generated model typically reflects:

- Column names and types.
- Nullability as interpreted by the generator.
- Getters/setters and persistence properties.
- Java type selections from configuration.

It typically does not capture:

- Allowed state transitions.
- Who may modify the data.
- Which components form an aggregate.
- Invariants that must hold across multiple operations.
- Which data may be accepted from APIs or returned to clients.

Therefore, avoid using a single generated class by default for request bodies, domain objects, JOIN results, and API responses.

### Explicit conversion in adapters when needed

For example, a business-validated domain object can be mapped to a persistence model:

```java
private OrderRecord toRecord(NewOrder order) {
    OrderRecord row = new OrderRecord();
    row.setTenantId(order.tenantId());
    row.setCustomerId(order.customerId());
    row.setOrderNumber(order.orderNumber());
    row.setStatus(order.status().name());
    row.setTotalAmount(order.totalAmount());
    return row;
}
```

The example assumes the generator created these exact properties and types. If the table stores status codes differing from enum names, use the matching conversion convention rather than calling `.name()` blindly when that is not the storage contract.

The adapter can call generated mappers for suitable operations and translate results or generated keys back into application models per contract. Key generation must be configured explicitly; never assume an `INSERT` call always populates an object's ID identically across all databases and generator setups.

### You do not have to wrap every generated model

A simple CRUD app may accept broader internal use of generated models. Decisions should rest on contract stability, not merely a desire for extra classes.

What to avoid is letting a technical change—like altering a column's JDBC type—silently turn into a system-wide public API change without anyone noticing.

## 6. Inheritance or composition?

### Extending generated models

Writing `Order extends OrderRecord` may look like a way to add behavior without editing generated files. However:

- Generated setters can allow bypassing `Order`'s invariants.
- Domain structure becomes tightly coupled to table structure.
- When the generator changes class hierarchies or property types, the domain breaks too.
- Generated methods and mappings may continue accepting or returning `OrderRecord` rather than the business subclass.

Inheritance is not forbidden, yet it should not be treated as a shortcut to a good domain model.

### Extending generated Mapper interfaces

A custom Java interface can extend another interface, yet mapped-statement resolution, namespaces, registration, and annotations must be verified against your exact MyBatis setup. Never assume inherited methods are automatically cloned into the new namespace.

Without a specific inheritance contract, having an adapter coordinate two mappers is usually easier to read:

```text
MyBatisOrderRepository
    → OrderRecordMapper for suitable CRUD
    → OrderWriteMapper for business-conditional updates
    → OrderQueryMapper for specialized queries
```

This makes clear which operations come from the generator and which are maintained by the team.

## 7. Generated SQL still needs evaluation against each use case

### Primary keys do not always include tenant

A method like `selectByPrimaryKey(id)` may filter solely by the introspected primary key. If access policies require `tenant_id`, never assume the generator knows that policy.

You may need a handwritten query with tenant predicates, or matching generation configuration and data contracts. Never plug a generated method directly into a use case merely because its name sounds right.

### Selective updates do not express every update intent

In many generated styles, "selective" operations skip null properties. That differs from intending to set a column to SQL `NULL`.

A request wishing to clear a note cannot always be expressed by passing a model with `note = null` to a selective method. Patch contracts must distinguish "leave unchanged" from "clear value" and select appropriate SQL.

### Example criteria can be broader than intended

In styles providing `Example` classes, an empty condition or missing tenant predicate can trigger sweeping queries or updates. The generator does not inherently know each use case's minimum required conditions.

Services or repositories must constrain permitted operations. Never pass an arbitrary client-controlled criteria structure straight to the persistence layer.

### Optimistic locking is a separate contract

If the app needs `WHERE version = expectedVersion` plus incrementing `version`, verify whether SQL or generator config actually enforces it. A standard `updateByPrimaryKey` method does not prove concurrent contention is handled.

Specialized operations like conditional inventory reservation or state transitions usually warrant explicit handwritten SQL.

## 8. Register and package both areas

A Mapper scan setup can list both areas explicitly:

```java
@MapperScan(basePackages = {
    "com.example.shop.persistence.generated.mapper",
    "com.example.shop.order.persistence.mybatis"
})
```

Scanned packages should contain only Mapper interfaces or use appropriate filter rules. Avoid scanning every interface in domain/application packages just to be sure "nothing is missed."

If all XML files live under `mybatis`, resource configuration can be:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/**/*.xml
```

Loading interfaces and loading XML are separate steps. Verify generated XML resides on the artifact classpath and namespaces match generated interfaces after package renames.

### If generating into build directories

Another option is:

```text
build or target/
├── generated-sources/mybatis/
└── generated-resources/mybatis/
```

In that case, the build must:

- Run the generator before compilation tasks needing that code.
- Register generated Java source roots.
- Include generated XML resources on the runtime classpath.
- Produce consistent outputs on developer machines and CI.

Never compile both a generated copy saved in `src` and another copy in the build directory under the same package/class names. That can cause duplicate classes or make IDEs and CI build different versions.

## 9. Choosing between committing generated code or generating per build

| Option | Benefits | Requirements to solve |
|---|---|---|
| Commit to Git | Easy diff review; builds do not need to introspect a database every time | Regeneration workflow and checks ensuring generated files match sources |
| Generate during build | Avoids storing repetitive files; output follows build pipeline | Reproducible generation environment, stable schema source, proper source/resource roots |

There is no single default right for every team. What matters is having one authoritative output source and a build process explainable from a clean checkout.

When committing generated code, reviewers should still inspect those changes. A diff that is "all generated" can still reveal models flipping from nullable to primitive, dropped fields, or changed write methods.

When generating during builds, avoid introspecting a live production database to decide what code compiles. A reference database built from controlled migrations is a far more reproducible and verifiable input.

## 10. Ownership-safe regeneration workflow

### Step 1: identify the input set

Record and control:

- Generator version and plugins/templates.
- Target runtime configuration.
- Naming rules, type resolvers, and table/column lists.
- Reference database, schema/catalog, and required JDBC driver.
- Migrations defining the introspected structure.

Never store sensitive credentials in committed configuration files. Supply connection details in a way suited to the project's build environment.

### Step 2: generate into a generator-owned area

You can generate into a temporary directory or dedicated output root to inspect diffs before updating the main location. Never choose a parent directory containing handwritten SQL as the target cleanup zone.

Your workflow must handle stale files no longer generated. Overwriting identically named files will not delete models for renamed classes or mappers for dropped tables.

### Step 3: inspect diffs by impact

Questions to answer:

- Which Java types changed and why?
- Which columns were added, renamed, or removed?
- Which statements changed parameters or mappings?
- Do new methods broaden data-write scope?
- Are generated keys, enums, JSON, or timestamps still handled per convention?
- Were any handwritten files touched unintentionally?

### Step 4: update adapters and handwritten SQL intentionally

Property changes in generated models can break adapter compilation; that is a helpful signal of coupling points. A custom query using `SELECT *` or referencing generated fragments may not fail compile time in the same obvious way, so verify those separately.

### Step 5: compile and run targeted integration checks

Compilation catches broken Java links, yet does not prove XML mappers or SQL are valid. Verify the factory loads statements, mappings run properly, and affected use cases still pass.

### Step 6: verify repeatability

With identical inputs, re-running generation should produce no unintended diffs. If timestamps, introspection order, or formatting make diffs fluctuate constantly, adjust config or workflow to cut noise and keep reviews meaningful.

## 11. Do not rely completely on generator merge logic

Some modes or tools can merge XML and retain parts of custom content. That is no guarantee every manual edit survives across all versions.

Behavior can depend on:

- File type and how the tool parses Java/XML.
- Comments or markers identifying generated blocks.
- Overwrite settings, plugins, or how the generator is invoked.
- Changes to statement names, namespaces, and model structures.

Never remove markers just to tidy files if the tool relies on them to identify generated blocks. Nor should you conclude from one successful merge that every future regeneration will be safe.

Moving custom SQL to separate namespaces and files makes boundaries far less dependent on merge heuristics. Official generator extension points can be used when a team needs uniform custom behavior across many tables; in that case, the plugin/template itself becomes code to maintain and test.

## 12. Be cautious sharing generated fragments and resultMaps

Custom XML can reference a fragment or resultMap in a generated namespace. This cuts duplication yet creates coupling to generator outputs.

Risks include:

- The generator changing fragment IDs or column lists.
- Added columns feeding unnecessary data into custom queries.
- Aliases or JOINs making column names collide or mismatch.
- Generated models diverging from handwritten projections.

If a custom query needs a stable result shape, its own `resultMap` usually keeps the contract clearer. If choosing to reuse, treat that fragment/resultMap as a versioned dependency and re-test after every regeneration.

Splitting namespaces also interacts with second-level caching. Reading via a custom mapper and writing via a generated mapper does not automatically invalidate related caches by table name. If caching is enabled, design read/write policies and cache sharing intentionally; do not assume two mappers touching `orders` is enough.

## 13. Focus verification on meaningful integration points

There is no need to write unit tests for every generated getter and setter just to mirror tool output. Higher-value checks include:

- A clean checkout compiles or regenerates per the chosen workflow.
- Configuration loads both generated and custom mappers with no duplicate statement IDs.
- Representative CRUD operations bind and map accurately on an appropriate database.
- Adapters translate accurately between persistence models and domain models.
- Custom SQL still runs properly after schema or generator updates.
- Generated keys, nullable fields, and important `TypeHandler`s behave correctly.
- Operations requiring tenant, version, or conditional checks never omit those predicates.
- Re-running the generator leaves handwritten files untouched.

For migrations changing column types or dropping columns, test data upgrade paths before introspecting to generate new code. The generator mirrors whatever structure it inspects; it cannot verify that every environment's database was upgraded properly.

## 14. Signs ownership boundaries are blurry

| Symptom | How to improve |
|---|---|
| Business methods must be copied back after every run | Move them to handwritten mappers/adapters or controlled generator extensions |
| Multiple generated copies exist in source and build folders | Pick a single output source to compile and package |
| Domain extends generated model just to skip mapping | Re-evaluate invariants and coupling; consider composition |
| Custom SQL vanishes after regeneration | Separate output roots and owning namespaces |
| Services accidentally leak generated models to APIs | Define dedicated projections/DTOs or adapters |
| Generated files change on every run despite static schema | Pin versions, settings, and non-deterministic diff sources |
| Generated CRUD used despite missing tenant/version checks | Add explicit contracts and SQL suited to the use case |

The generator should handle repetitive boilerplate, while handwritten SQL and models express decisions the schema cannot describe on its own. When both areas have clear ownership zones, namespaces, and verification workflows, teams can regenerate code safely while keeping full control over MyBatis SQL and business rules.