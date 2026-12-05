# Expressions in mapping annotations and supported store scope

## 1. An annotation holding a string does not mean that string is executed

In the **Value Expressions** chapter of the **SPRING_DATA_COMMONS** module, a common misconception is seeing an annotation attribute of type `String` and assuming `${...}` or `#{...}` can be placed there everywhere.

For example, the following string can appear in an annotation that supports resource names via expressions:

~~~text
#{@collectionNames.orders}
~~~

However, for it to become an actual collection name, there must be a component that reads the annotation, recognizes the syntax, builds an evaluation context, and consumes the result.

Spring Data Commons provides shared abstractions for value expressions. Whether expressions can be used in a particular annotation belongs to the module and the component consuming that metadata.

This lesson answers four questions:

1. Is the annotation string a literal, a property placeholder, or an expression?
2. Does the store support evaluating this annotation attribute?
3. Which beans, properties, or variables are provided to the expression?
4. When is the result used, and which persistence operations does it affect?

This forms the foundation for applying expressions properly in mappings, repositories, and configuration, rather than extrapolating from a MongoDB example to every store.

## 2. Three value forms to distinguish

For a consumer supporting the corresponding syntax, you can distinguish:

| Form | Example | Meaning |
| --- | --- | --- |
| Literal | `orders` | Fixed name |
| Property placeholder | `${app.orders.collection}` | Retrieves a value from configuration accessible to the consumer |
| SpEL template | `#{@collectionNames.orders}` | Evaluates an expression in the supplied context |
| Combined value | `orders-${app.env}-#{@partitionNames.suffix}` | Combines static parts with resolved segments |

The combined row illustrates what a value expression can do when a consumer supports it; it is not a claim that every mapping annotation accepts both syntax forms.

### 2.1. Placeholders retrieve configuration

Following Spring's placeholder convention, an expression such as:

~~~text
${app.orders.collection:orders}
~~~

can retrieve a configuration value and use `orders` as a default when no matching property exists.

However, the `${...}` syntax does not trigger this mechanism on its own. The component reading the annotation attribute must perform resolution.

An annotation processed by a JPA provider does not automatically pass through the same resolver as a `@Value` parameter on a Spring bean.

### 2.2. SpEL requires an evaluation context

In the expression:

~~~text
#{@collectionNames.orders}
~~~

- `#{...}` marks the expression segment using template syntax.
- `@collectionNames` requests looking up a bean.
- `orders` is a property accessed on that bean, such as via the getter `getOrders()`.

Bean lookup only works when the evaluation context has a mechanism supporting bean access. Having an `ApplicationContext` in the application does not guarantee that every expression evaluator is wired to it.

Similarly:

~~~text
#{#tenantId}
~~~

is meaningful only if the consumer has placed the `tenantId` variable into the context. It does not automatically discover the tenant from an HTTP request.

### 2.3. The expression string must still be a valid Java constant in the annotation

Java requires annotation arguments to satisfy annotation value rules, such as a compile-time string constant for a `String` attribute.

The following uses a string constant:

~~~java
@Document(collection = "#{@collectionNames.orders}")
~~~

The getter call is not executed by Java at compile time. It sits inside the string and is processed later by an appropriate consumer.

Conversely, you cannot replace the annotation argument with an arbitrary runtime Java method call:

~~~text
collection = collectionNames.getOrders()
~~~

These are two different mechanisms: a valid annotation value at the language level and string content interpreted at the framework level.

## 3. Flow from annotation to persistence operation

The processing flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["String in annotation attribute"] --> B["Module or store metadata"]
    B --> C{"Does attribute support expressions?"}
    C -->|"Yes"| D["Parser and evaluation context"]
    D --> E["Result validated and converted if applicable"]
    E --> F["Resource name or mapping value"]
    F --> G["Read, write, or build query"]
    C -->|"No"| H["Handled per its own contract: literal or error"]
~~~

A parser being able to recognize an expression is not enough to guarantee database operations will behave correctly.

All of the following links must be in place:

1. The consumer actively reads and evaluates the exact annotation attribute.
2. The syntax is supported by that consumer.
3. The context supplies the dependencies required by the expression.
4. The result has a valid type and value.
5. The result enters the proper mapping or query path.
6. Evaluation and caching fit the application lifecycle.

If any link is missing, errors may surface during metadata initialization, when repository operations start, or when the store receives the command.

You should not test an expression solely with a standalone parser and conclude that a store's annotation supports it.

## 4. Commons provides the abstraction; the store decides integration points

Spring Data Commons has a value expression model for representing and evaluating values containing placeholders, SpEL, or combined text segments.

The roles to distinguish are:

- **Parser:** reads syntax and builds the expression representation.
- **Configuration source:** provides properties for placeholder segments.
- **Evaluation context:** provides the root object, variables, functions, or bean access depending on configuration.
- **Consumer:** decides when to evaluate and how to use the result.

A shared abstraction is not an automatic processor scanning every annotation across all modules.

For instance, the fact that one module uses Commons infrastructure for collection names does not imply any of the following:

- Every field-naming attribute supports the same syntax.
- Every variable available in queries is available in mapping.
- Table names of a JPA entity are evaluated in the same way.
- Data from the current entity is accessible in every annotation expression.

When extending repositories or writing metadata inspection tools, preserve this boundary as well. Reading annotation strings yourself via reflection does not reproduce the store's full pipeline.

## 5. MongoDB example: choosing a collection from a configuration bean

Spring Data MongoDB is an example of a module that supports SpEL for the collection name in `@Document`.

The example below assumes the application already has the corresponding Spring Data MongoDB infrastructure. It illustrates a collection determined from stable configuration, independent of requests.

### 5.1. Bean providing the collection name

Place this public type in a separate Java file when applying it:

~~~java
import java.util.Objects;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MappingNamesConfiguration {

    @Bean
    public CollectionNames collectionNames(
            @Value("${app.mongodb.orders-collection:orders}")
            String configuredName) {

        return new CollectionNames(configuredName);
    }

    public static final class CollectionNames {

        private final String orders;

        public CollectionNames(String orders) {
            Objects.requireNonNull(orders, "orders");

            if (!orders.matches("[a-z][a-z0-9_]{0,62}")) {
                throw new IllegalArgumentException(
                        "Invalid configured orders collection name");
            }

            this.orders = orders;
        }

        public String getOrders() {
            return orders;
        }
    }
}
~~~

The naming rule in the example is an application-chosen policy. It does not fully describe MongoDB's naming limits or those of every store.

This bean only provides a validated name. It does not call repositories, inspect the database, or read request state.

Illustrative configuration:

~~~properties
app.mongodb.orders-collection=orders_archive
~~~

### 5.2. Entity referencing that bean

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "#{@collectionNames.orders}")
public class OrderDocument {

    @Id
    private String id;

    private String orderNumber;

    public OrderDocument() {
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public void setOrderNumber(String orderNumber) {
        this.orderNumber = orderNumber;
    }
}
~~~

The expression looks up the bean named `collectionNames` and reads the `orders` property. With the configuration above, the expected value is `orders_archive` when the mapping path evaluates the collection name.

The repository is still declared in terms of the domain type:

~~~java
import org.springframework.data.repository.CrudRepository;

public interface OrderRepository
        extends CrudRepository<OrderDocument, String> {
}
~~~

There is no need to put expression strings into repository method names.

### 5.3. Two independent evaluation points in the same example

The example has two different consumers:

1. Spring processes `@Value("${app.mongodb.orders-collection:orders}")` when creating the configuration bean.
2. MongoDB mapping infrastructure processes the expression in `@Document`'s `collection` attribute.

The fact that the placeholder works in step 1 does not prove that the same placeholder is supported in another annotation attribute in step 2.

This organization also avoids relying on an unspecified collection evaluation timing: the bean returns a stable name throughout its lifecycle.

If the configuration file changes after the application is already running, do not assume the bean or metadata will automatically update. An explicitly configured refresh mechanism or restart is required per the application's operational contract.

## 6. Do not generalize support from collection to all mapping attributes

An annotation can have multiple attributes such as collection name, collation configuration, or other options. Each attribute has its own contract.

What must be checked is:

~~~text
module + fully qualified annotation package + attribute + version
~~~

Merely asking "does this annotation support SpEL?" is usually not precise enough.

For example:

- `@Document(collection = ...)` supporting expressions does not automatically prove every `@Field` annotation does too.
- An attribute accepting placeholders does not necessarily support bean access via SpEL.
- An attribute accepting SpEL does not necessarily use the current entity as the root object.
- Two annotations both named `Document` in different packages belong to different modules.

When writing code, read and write imports carefully to avoid confusing MongoDB and Elasticsearch:

~~~text
org.springframework.data.mongodb.core.mapping.Document
org.springframework.data.elasticsearch.annotations.Document
~~~

Having the same class name is not evidence of the same semantics or the same evaluation lifecycle.

## 7. Support scope by store and infrastructure

The table below helps identify where to check, rather than replacing the contract of the version you are using.

| Infrastructure | Related example | What can be concluded |
| --- | --- | --- |
| Spring Data Commons | Value expression abstraction | Shared infrastructure exists; does not guarantee every mapping annotation is processed automatically |
| Spring Data MongoDB | `@Document(collection = ...)` | Supports SpEL for collection name; requires corresponding module context and setup |
| Spring Data Elasticsearch | `@Document(indexName = ...)` | Supports SpEL expressions for index name; must also consider index lifecycle and mapping creation operations |
| Spring Data JDBC/R2DBC | Table, schema, and column name metadata | Must check the exact annotation and attribute in the Spring Data Relational version in use; do not infer from MongoDB examples |
| Spring Data JPA | `jakarta.persistence.Table`, `Column` | The JPA provider handles mapping; no generic Spring SpEL mechanism is automatically applied to these names |
| Spring Data Redis | Keyspace and keys | Must use the module's mapping or keyspace configuration mechanism; do not assume strings with `#{...}` will be evaluated |
| Spring bean configuration | `@Value` on beans | The consumer is the Spring container; this result does not prove support on persistence annotations |

### 7.1. Elasticsearch example must be read within the module's scope

One way to declare an index name via a bean:

~~~java
import org.springframework.data.elasticsearch.annotations.Document;

@Document(indexName = "#{@indexNames.orders}")
public class SearchOrder {

    private String id;
}
~~~

This snippet only illustrates the index name integration point. It does not configure the `indexNames` bean, the Elasticsearch connection, or the index creation lifecycle.

Changing the index name in the expression does not automatically guarantee the new index exists, has appropriate mappings, aliases, or storage policies.

Do not copy a MongoDB collection design verbatim to an Elasticsearch index merely because both annotations are named `Document`.

### 7.2. JPA does not automatically evaluate expressions in Table.name

The following string is a Java constant, not a general SpEL configuration contract for JPA:

~~~java
@jakarta.persistence.Table(name = "#{@tableNames.orders}")
~~~

You cannot rely on Spring Data JPA to automatically turn it into a table name fetched from a bean. Depending on the provider and mapping validation, it may be treated as a literal name or cause an error.

If you need schema selection or a multi-tenancy strategy with JPA, use a mechanism genuinely supported by the provider and persistence setup.

The ability to use expressions in some Spring Data JPA queries is a query-layer feature. It does not automatically extend to `Table.name` or `Column.name`.

### 7.3. Relational stores must distinguish SQL identifiers from parameter values

In JDBC or R2DBC, table, schema, and column names are SQL identifiers. They are not the same kind of thing as values in a `WHERE` condition.

Even if a module version supports expressions in a mapping attribute, you still need to check:

- Is the result processed through the module's identifier abstraction?
- What are the dialect's quoting and case-sensitivity rules?
- When is the value computed?
- Do repository paths and hand-written SQL paths share the same metadata?

Value parameter binding cannot be used to arbitrarily substitute table names. If resource names must be selected dynamically, constrain inputs and use the appropriate API for identifiers.

## 8. Mapping expressions do not have every query context available

Expressions are used in multiple places across Spring Data. Similar syntax does not mean they share the same context.

| Location | Consumer | Context to rely on only when contracted |
| --- | --- | --- |
| Collection or index name annotation | Store mapping | Beans, configuration, root object, or variables supported by mapping |
| Query with expressions | Module's query infrastructure | Method parameters and query-specific variables |
| Open projection | Projection infrastructure | Target object and values supplied by the projection |
| `@Value` on a bean | Spring container | Configuration, beans, and container-created context |
| Conversion when reading entities | Mapping converter | Document or data source and the store's constructor/property mechanism |

For example, a variable available in a query does not automatically appear in a collection expression.

Likewise, `target` in an open projection does not mean a table-name mapping expression also has a `target` object representing the entity about to be saved.

Do not take an expression that works in a projection and paste it into a mapping annotation without re-verifying the consumer and context.

## 9. Evaluation timing and caching determine behavior

A syntactically valid expression can still be a flawed design if the application misunderstands when it is evaluated.

Distinguish at least three kinds of retained data:

1. **Original expression string:** the annotation content.
2. **Parsed representation:** may be reused to avoid re-parsing.
3. **Evaluation result:** may be fixed or dynamic depending on the consumer and metadata lifecycle.

Caching the parsed representation is not the same as caching the evaluation result.

Conversely, the fact that an expression engine can evaluate multiple times does not guarantee the store will invoke it for every entity or every request.

Questions to answer via the module's contract and by verifying execution paths:

- Is metadata created at startup or on first use?
- Is the value computed once, per operation, or at another boundary?
- Are resolved resource names cached?
- Which operations bypass the default mapping path?
- Does configuration refresh update the related beans and metadata?

### 9.1. Avoid resource names that depend directly on the wall clock

An expression selecting a collection or index by the current date may look convenient, but it introduces time boundaries:

- Which name will an operation use if it starts before midnight and finishes after midnight?
- Which resource will reading back an older entity via the repository search?
- Do delete or count use the same routing rule?
- Has the new day's resource already been provisioned?

If data needs to be partitioned by event date, "the server's current date" is not necessarily the right criterion.

Model the partition key explicitly and choose access paths intentionally. Dynamic annotations are appropriate only when the evaluation contract truly matches the design.

### 9.2. Avoid performing I/O from a name-supplying bean

Getters used in expressions should be short, predictable, and free of circular dependencies.

If a name-supplying bean calls a repository to find a collection, and the repository needs collection metadata to operate, the application can create a dependency cycle or hard-to-diagnose behavior.

Metadata evaluation should also not unexpectedly make network calls, write data, or provision resources.

## 10. Dynamic tenancy is a complete routing problem

An expression like:

~~~text
#{@tenantNames.currentOrders}
~~~

does not by itself create a complete multi-tenant system.

Before using it, establish a contract for:

- The source of the tenant and when the tenant is authenticated.
- How the tenant maps to a valid resource name.
- Behavior when no tenant is present.
- Scope of beans and context data.
- Consistency across save, find, count, delete, and transactions.
- Provisioning indexes, schemas, or resources for each tenant.

In particular, metadata may be shared across multiple requests. Never assume a name computed in tenant A's context can be cached globally and used for tenant B.

Conversely, also do not assume the consumer always re-evaluates the name with a fresh context.

### 10.1. ThreadLocal does not automatically apply to reactive contexts

A bean reading the tenant from a `ThreadLocal` depends on the execution thread.

In a reactive application, work can switch threads and the tenant may be held in another context mechanism. A synchronous expression evaluator does not automatically see the subscriber's context.

If the infrastructure does not guarantee the required context, use a routing mechanism supported by the module or pass the resource selection explicitly at the operation layer.

Do not silently fall back to a default for a missing tenant if doing so causes data to land in an unintended shared collection.

## 11. Result types, null, and name validity

An expression that evaluates successfully does not necessarily produce a valid resource name.

Different situations must be handled separately:

| Situation | Example | What to determine |
| --- | --- | --- |
| Property not found | `${app.orders.collection}` is missing from config | Is there a default or an error? |
| Bean not found | `@collectionNames` is not registered | Is there a context or component-scan misconfiguration? |
| Property absent on bean | Bean lacks the corresponding getter | Is the property name in the expression right? |
| Null result | Getter returns `null` | Does the consumer reject it or apply its own rule? |
| Empty string | Getter returns `""` | Is it a valid name or does a fallback apply? |
| Wrong type | Expression returns a Java collection | Is type conversion supported? |
| Invalid identifier | Name contains disallowed characters | Due to application policy or store limits? |

Do not assume `null`, an empty string, and a missing property behave the same way.

If a resource name is required, validate configuration early and report a clear error.

Error messages should provide enough detail to identify the missing property or bean. Avoid dumping secret configuration values into logs just to explain a collection naming error.

## 12. Keep expressions within trusted configuration

An expression capable of invoking beans or methods is more powerful than simple string substitution.

The application should own the expression structure in source code or managed configuration. User input should be validated data, never turned into a new expression to evaluate.

For example, the user selects a data category:

~~~text
orders
archivedOrders
~~~

The application can map these keys to an allowed set of names. There is no need to accept a raw `#{...}` string from a request.

There are two separate checks:

1. Is the user authorized to select that resource?
2. Is the resource name valid under naming policies and store rules?

Validating allowed characters does not replace authorization checks. Another collection with a completely valid name may still be outside the permitted access scope.

Similarly, query parameter binding does not automatically protect collection, index, or table selection if that name comes from uncontrolled input.

## 13. Impact on shared Spring Data abstractions

### 13.1. CRUD and data access paths

Resource names in mapping can affect many CRUD operations. Verify the behavior of every API actually used.

A template call passing an explicit collection name may target a different resource than the repository path using entity metadata.

If the application mixes both approaches, document the rule clearly. Do not expect annotation expressions to override resource names passed directly as arguments.

### 13.2. Derived queries

Derived queries parse property names of the domain model.

Selecting a collection via an expression does not change `orderNumber` into a different Java name and does not replace property-path resolution rules.

Nor does it guarantee all derived query operators are supported by the store. Resource selection and query predicate construction are separate responsibilities.

### 13.3. Paging and sorting

`Pageable` and `Sort` do not automatically merge results from multiple collections or multiple indexes.

If an expression changes the resource per tenant or time period, a page of results is meaningful only within the scope actually accessed by that query path.

Global pagination across multiple partitions requires designing the query, ordering, and result-merging strategy accordingly. A name-selecting annotation does not do that work.

### 13.4. Projections

Expressions in projections are used to compute display values or result properties according to the supported projection mechanism.

They do not determine the entity's storage resource. Do not treat a projection's ability to access a variable as proof that a mapping expression can access it too.

### 13.5. Auditing

Auditing can populate the creator and creation timestamp when the infrastructure is properly enabled.

It does not automatically determine a tenant's collection, create new indexes, or ensure a resource-name expression has a valid tenant.

If the tenant is part of business data, model and validate it explicitly rather than expecting auditing metadata to handle routing.

### 13.6. Query by Example

A probe in Query by Example describes data to match according to matchers and store capabilities.

A `tenantId` field on a probe is not automatically exposed as a `#tenantId` variable to a mapping annotation expression. The two mechanisms relate only when an explicit, supported integration path exists.

## 14. Verifying support attribute by attribute

When introducing a mapping expression into a project, you can prepare a short checklist table:

| Item | Example to record |
| --- | --- |
| Module and version | Spring Data MongoDB at the project's active version |
| Fully qualified annotation | `org.springframework.data.mongodb.core.mapping.Document` |
| Attribute | `collection` |
| Syntax | SpEL template referencing a bean |
| Dependencies | `collectionNames` bean and configuration property |
| Result type | Non-empty collection name string |
| Result scope | Fixed per startup configuration in the example |
| Usage paths | Repositories and related template operations |
| Resource provisioning mechanism | Indexes, mappings, or schema per store plan |

Then verify meaningful scenarios:

- Valid configuration leads to reading and writing the right resource.
- Missing required bean or property produces an identifiable error.
- Count and delete operations follow the same rule as save and find.
- Template paths with explicit names behave as intended.
- Concurrent contexts do not mix tenants if dynamic routing is used.
- New resources have required indexes or mappings.
- Old records still have an access path when name configuration changes.

A test that only calls the `getOrders()` getter does not verify integration with mapping. A test that only parses the string does not verify that the repository uses the result.

The examples in this lesson are illustrative code and verification guidance. They are not a report of having run against a store or validated a specific project configuration.

## 15. Troubleshooting common issues

| Symptom | Possibilities to check | How to handle |
| --- | --- | --- |
| Resource name still contains literal `#{...}` | Attribute is not evaluated or goes through a different consumer | Verify exact annotation, package, attribute, and API path |
| Placeholder is not substituted | Consumer lacks support or configuration source is missing | Check the resolution mechanism of that integration point |
| Bean not found | Wrong bean name, missing config, or evaluator lacks bean resolver | Inspect the mapping's actual evaluation context |
| Getter runs but name never changes | Result was retained or operation path selects a different name | Check metadata lifecycle and explicit arguments |
| Writes succeed but reads find nothing | Two access paths select different resources | Compare resolved names for each operation |
| Data appears empty after config change | Application switched to a new collection or index | Identify read path for old data and migration plan |
| Count or delete differs from find | One API does not follow the same routing rule | Inspect each operation's execution path individually |
| Reactive path loses tenant | Thread-based context used or missing context integration | Choose a routing mechanism suited to the reactive pipeline |
| Index name is valid but query fails | Resource or mapping has not been provisioned | Check index lifecycle separately from expression evaluation |

Do not handle every evaluation error by silently falling back to a default resource. Doing so can turn a configuration error into reading from or writing to the wrong place.

Nor should you clear caches or complicate the expression before identifying which consumer actually processes the annotation.

## 16. Self-check questions

**Why does a String annotation attribute not automatically support SpEL?**

Because Java only stores the annotation string in metadata. A consumer must actively recognize and evaluate that content.

**Does Spring Data Commons make every mapping annotation support value expressions?**

No. Commons provides the infrastructure; each specific module and attribute determines how it integrates.

**Does MongoDB Document supporting collection expressions prove Field supports them too?**

No. The contract must be verified per attribute and for the exact version.

**Can variables from queries be used in mapping expressions?**

Only when the mapping consumer supplies that variable. Queries, projections, bean configuration, and mapping have separate contexts.

**Does caching an expression always make the resource name fixed?**

No. Caching the parsed representation and caching the evaluation result are two different things. Check which kind the consumer retains and for how long.

**Does changing a collection name via configuration automatically migrate old data?**

No. Selecting a different resource does not migrate data, create indexes, or update hand-written access paths.

**What should be kept in mind when extending repositories using dynamic metadata?**

Verify the exact store, annotation attribute, context, evaluation timing, and result scope. Then test read, write, and query operations to confirm they actually use the same resource contract.