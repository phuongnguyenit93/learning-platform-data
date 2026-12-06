# When Extensions Are Needed Instead of Built-in Configuration

MyBatis provides extensive capabilities through SQL, `resultMap`, dynamic SQL, settings, built-in TypeHandlers, and Spring integration mechanisms. You should only write an extension when you have identified a necessary behavior that those tools cannot express clearly or consistently.

Extending MyBatis is not just about writing an interceptor. You might need a `TypeHandler`, `ObjectFactory`, `LanguageDriver`, custom cache, or another extension point. Choosing the right layer keeps the scope of change small and avoids accidentally interfering with caching, transactions, or SQL across the entire application.

## 1. Distinguishing Built-in Capabilities from Behavior Extensions

Writing custom SQL for a business operation is the normal way to use MyBatis, not a reason to add a plugin. Similarly, an explicit `resultMap` can handle column names, constructors, or relationships without modifying the mapping mechanism.

| Approach | Type of change |
|---|---|
| Adding `WHERE`, JOIN, or dynamic SQL in a Mapper | Expressing business queries with built-in capabilities |
| Setting `mapUnderscoreToCamelCase` | Configuring behavior supported by MyBatis |
| Declaring aliases or constructor mapping | Configuring mapping metadata |
| Writing a class to convert a domain type to JDBC | Extending via TypeHandler |
| Intercepting an execution point with an Interceptor | Extending the execution flow |
| Writing a new SQL script language processor | Extending how SQL is generated |

The goal is not to avoid all custom code. The goal is to avoid writing a generic mechanism when direct configuration already expresses the requirement accurately.

## 2. Start with a Specific Gap

Before choosing an interface to implement, describe three things:

1. What are the expected inputs and outputs?
2. Which exact part is missing from the current behavior?
3. Which built-in settings, mappings, or APIs have already been considered?

Example of a clear description:

```text
The VARCHAR column stores code P, while the model uses OrderStatus.PAID.
Two-way reading and writing according to the business code table is required.
The default enum handler by enum name does not represent this P rule.
```

From there, a TypeHandler can be chosen. Conversely, a description like “want to automate Mappers” is too broad to decide whether to intervene in the Executor, dynamic SQL, or service layer.

A requirement appearing in multiple statements may indicate a need for sharing, but repetition count is not the sole criterion. A small conversion rule still belongs in a TypeHandler even if only one column uses it; a business condition repeated across a few SQL statements should not necessarily become a global interceptor.

## 3. Cases Where Configuration Is Usually Enough

### 3.1. Column Names Differ from Property Names

If they only differ by underscore conventions:

```yaml
mybatis:
  configuration:
    map-underscore-to-camel-case: true
```

Or explicit mapping:

```xml
<resultMap id="productMap" type="example.ProductRow">
    <id property="id" column="product_id"/>
    <result property="displayName" column="product_name"/>
</resultMap>
```

You do not need an interceptor to rename every column or a custom reflection mechanism for this difference.

### 3.2. Optional Query Conditions

```xml
<where>
    <if test="status != null">
        status = #{status}
    </if>
    <if test="minimumPrice != null">
        AND price &gt;= #{minimumPrice}
    </if>
</where>
```

Built-in dynamic SQL handles the presence or absence of conditions. You do not need a plugin to modify the SQL string after MyBatis has built it just to add a standard condition that the Mapper already knows.

### 3.3. Dialect Differences Selectable by Statement

If PostgreSQL and SQL Server require two pagination syntaxes, `databaseIdProvider` along with separate statements or `_databaseId` may be suitable.

You do not need to write a full SQL translator across vendors just because one clause differs. A provider also does not replace writing the variants properly and testing each driver.

### 3.4. Standard Object Creation Models

If a DTO uses a constructor instead of setters, check the constructor mapping capability of `resultMap`. If multiple JOIN columns produce associations/collections, check built-in relationship mapping before writing a custom graph builder.

Creating an `ObjectFactory` class just to invoke a constructor that standard mapping already supports usually makes configuration harder to understand without providing any needed new behavior.

## 4. When Is a TypeHandler the Right Choice?

A TypeHandler fits when the problem lies at the boundary of **one Java value ↔ one JDBC value**:

| Requirement | Reason a custom handler may be needed |
|---|---|
| Enum with business codes differing from name/ordinal | Needs an explicit conversion table |
| JSON mapped into a specific model | Needs serialization, parsing, null handling, and an error contract |
| UUID stored in a specialized representation | Needs appropriate API and JDBC type selection |
| Vendor-specific type | Needs to keep driver details in the persistence layer |

Example:

```text
OrderStatus.NEW  <--> N
OrderStatus.PAID <--> P
```

The handler keeps that rule in one place, instead of having every Mapper and service perform the conversion independently.

Before writing one, check the built-in handlers and the enum type configuration the project is using. If a standard handler already satisfies the contract, you only need to register or select it.

Do not put a business workflow inside a TypeHandler. Emitting events, calling another service, or running extra queries to decide access permissions is generally not pure JDBC value conversion.

## 5. When Is an Interceptor Needed?

An Interceptor fits a cross-cutting behavior across supported MyBatis execution points. The groups of points typically involve `Executor`, `StatementHandler`, `ParameterHandler`, and `ResultSetHandler`.

Requirements worth considering include observing execution time per mapped statement, integrating a tracing tool, or applying a shared execution policy that no built-in setting addresses.

Before doing so, check whether standard logging, infrastructure instrumentation, or a wrapper at the repository layer is already sufficient. Simply wanting to inspect SQL and parameters in a development environment does not necessarily require a custom plugin.

### 5.1. Choose the Right Observation Semantics

If measured at `Executor`, the measurement may include caching or the time to add commands to a batch, not necessarily just the time the database server spends executing SQL. If measured at a lower JDBC point, the scope differs.

The extension must name and interpret metrics accurately for the point it observes. Do not put a timer on an arbitrary method and label it generically as “database query time”.

### 5.2. Preserve the Call Contract

An observing interceptor should not swallow exceptions, auto-commit, alter return values, or repeat write operations outside of policy. It must forward the execution flow according to the contract and preserve the original failure cause.

If modifying SQL or parameters, the risk scope is much larger. You must consider placeholders, binding order, cache keys, generated keys, batching, and other plugins operating together.

## 6. Shared SQL Such as Tenant or Soft Delete: Requires Careful Consideration

A common requirement is automatically adding a tenant or not-deleted condition to every query. You should not start with simple string concatenation like “append `AND tenant_id = ...` to the end of the SQL”.

SQL can contain subqueries, UNIONs, aliases, JOINs, CTEs, and multiple WHERE locations. A seemingly minor change can cause syntax errors or alter query semantics.

Before extending, review the options:

- Write explicit conditions in Mappers and use fragments to reduce duplication when appropriate.
- Organize views, data sources, or database-level guard mechanisms according to the system design.
- Use an evaluated SQL parsing/transformation solution if the requirement is genuinely a broad policy.

If you still choose a plugin, you need a clear contract covering supported SQL shapes and how unrecognized shapes are handled. You must ensure the tenant is included in the appropriate cache key generation logic; modifying SQL too late after a cache key lacking the required context has already been generated can lead to reusing wrong data.

This is an example of an extension that must be evaluated across the entire processing chain, not just verified by confirming the final SQL runs in a simple Mapper.

## 7. Other Extension Points and Their Scopes

| Extension point | When it may be needed | What to check first |
|---|---|---|
| `ObjectFactory` | Special object creation rules that the default mechanism cannot meet | Built-in constructor/`resultMap` support |
| `ObjectWrapperFactory` | Special property access models requiring integration | JavaBean, Map, and standard mapping |
| `ReflectorFactory` | Specialized requirements in reflection metadata mechanisms | Default reflection capabilities and model contracts |
| `LanguageDriver` | Need to support a different SQL script language or processing style | XML dynamic SQL or appropriate SQL providers |
| Custom `DatabaseIdProvider` | Need to detect DB capabilities beyond typical vendor mapping | `VendorDatabaseIdProvider` and supported version ranges |
| Custom `Cache` | Need a cache backend/policy that built-in implementations do not satisfy | First-level/second-level cache and built-in properties |

These points are not interchangeable. A JSON decoding rule should not be hidden inside an `ObjectFactory`; a transaction coordination policy should not live inside a cache.

Each extension interface must be understood in terms of its invocation lifecycle, shared objects, and error contract. Simply finding a method that can mutate data is not enough to prove it is the right point.

## 8. LanguageDriver and SQL Providers: Choosing by SQL Generation Needs

If you want to write part of your SQL in Java instead of XML, SQL provider mechanisms can fulfill that need without requiring a new `LanguageDriver`.

`LanguageDriver` makes sense when you need a different parser or script language to produce SQL/parameter handling under the MyBatis contract. That is a deeper level of extension than assembling a business query.

Before choosing it, identify who will write and maintain the queries, SQL checking tools, how parameters are bound, and observability of the final SQL. A new language adds learning overhead along with a place where behavioral differences can arise.

Do not build your own string-replacement mechanism for `${...}` and assume you have created a safe SQL generation solution. The extension must preserve the boundary between SQL syntax and bound values.

## 9. Custom Cache Is More Than Changing Storage Location

A different cache backend may be worth considering when there are sharing, memory limit, or operational requirements that the built-in cache does not meet. However, the implementation must preserve the storage, retrieval, eviction, and lifecycle coordination contracts that MyBatis uses.

You must also consider serialization, mutable values, cache keys, namespaces, and transaction-scoped publication/clearing timing. Moving data to a shared store does not automatically inform every other write source how to invalidate it.

If the actual problem is a slow query, check the SQL, indexes, row counts, and mapping first. Adding a custom cache for an unexamined query may mask read costs while creating a harder-to-control stale data problem.

## 10. Requirements That Usually Belong Outside the MyBatis Extension Layer

| Requirement | Layer usually worth considering |
|---|---|
| Multiple DataSources and transaction manager selection | Data source / Spring transaction configuration |
| Retrying an entire business operation on deadlock | Coordinator and transaction boundaries |
| Preventing duplicate business keys | Unique constraints along with write-result handling |
| Preventing lost updates | Conditional/versioned SQL and transaction policies |
| Reducing N+1 | Query design, JOINs, key-set reads, and `resultMap` |
| Limiting memory on large reads | Batched SQL / Cursor / driver and data consumption |
| Updating audit fields | Service layer, defaults/triggers, or properly designed shared mechanisms |

There may be partial support in MyBatis, but an interceptor should not be used as the owner of all application rules. Place logic in the layer that has the corresponding information and decision authority.

For example, a plugin retrying an UPDATE command cannot know on its own whether preceding read steps must be re-executed or whether an external event was already emitted. The business coordinator and transaction boundary determine the unit that must be retried.

## 11. Starter Extension Points Are Configuration Tools

In Spring Boot, `ConfigurationCustomizer` and `SqlSessionFactoryBeanCustomizer` can help register or configure components without rebuilding the factory from scratch.

They participate during initialization and do not automatically become per-query plugins. If the requirement is merely calling a setter according to a configuration policy, a customizer may suffice; if the requirement is observing every execution, a corresponding behavioral component is needed.

When manually creating factories, starter customizers are not automatically applied to all user-provided factories. You must clarify the factory creation path and which registry receives the extensions.

Avoid registering the same plugin/handler simultaneously via bean, package scan, XML, and customizer unintentionally. Duplicate execution or overwritten registrations usually stem from unclear configuration ownership.

## 12. Evaluate Scope Before Implementing

An extension is beneficial when its behavior can be clearly described, has narrow boundaries, and is verifiable. You need to answer:

1. Does it affect one column, one statement, a group of Mappers, or every factory?
2. Is the object shared across multiple threads?
3. Does it alter SQL, parameter binding, cache keys, or execution timing?
4. How does it preserve exceptions, transactions, and call results?
5. Which drivers, dialects, and library versions are supported?
6. When encountering an unsupported case, does it fail with an error or continue under what rule?

If the answers require handling every SQL statement and every transaction while the initial need belongs to only one Mapper, narrow the design before writing code.

Do not extend based on internal details that may change when a public API already suffices. The more an extension depends on unguaranteed structures, the harder upgrade costs are to predict.

## 13. Verify Extensions by Actual Impact

| Type of change | Key checks |
|---|---|
| TypeHandler | Two-way write/read, null, invalid data, real driver |
| Observing plugin | Exact invocation count, accurate metric scope, no result alteration or error swallowing |
| SQL-modifying plugin | Dynamic SQL, parameters, JOIN/subquery, cache, batch, multiple plugins |
| Object creation/wrapping | Constructors, collections, unsupported models, and thread safety |
| New SQL language | Parsing, binding, final SQL, and error diagnostics |
| Cache | Hit/miss, eviction, serialization, transactions, and concurrency |

Unit tests are useful for pure Java rules. Effects passing through JDBC, cache, and transactions require representative integration tests.

For extensions cutting across multiple Mappers, use a representative set of statements instead of only a simple SELECT. Passing a favorable example does not verify that the plugin leaves other flows unaffected.

## 14. A Practical Decision Process

First try expressing the requirement with built-in SQL, mappings, and settings. If a gap remains, choose the extension point closest to the nature of the problem: value conversion uses TypeHandler, object creation uses the corresponding mechanism, execution behavior uses plugins, and script languages use LanguageDriver.

Next, limit the registration scope and write a clear input/output/error contract. Only introduce it into the application after verifying the data paths it affects.

A good extension solves a specific gap while keeping SQL and the MyBatis lifecycle easy to understand. It should reduce the scattering of a shared rule while keeping business decisions, transactions, and data correctness in the proper layers.
