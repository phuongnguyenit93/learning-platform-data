# KeyValuePartTreeQuery and Building Queries from PartTree

In Spring Data KeyValue, a repository method such as `findByLastname` does not contain a query string directly. Spring parses the method name into a **PartTree** structure, uses a **QueryCreator** to construct a `KeyValueQuery` object, and hands the query to a **QueryEngine** to execute against the corresponding keyspace.

**KeyValuePartTreeQuery** is the central coordinator for this process. It implements the `RepositoryQuery` contract, connecting method metadata, runtime invocation arguments, the QueryCreator, and `KeyValueOperations`. Understanding this class explains how a repository method name becomes query criteria and why QueryCreator must be compatible with QueryEngine.

## Objectives

After this lesson, you will be able to:

- Distinguish PartTree, KeyValuePartTreeQuery, QueryCreator, KeyValueQuery, and QueryEngine.
- Describe how Spring parses a repository method name into Subject, Part, and PropertyPath.
- Explain how ParameterAccessor supplies parameters to QueryCreator.
- Understand how PredicateQueryCreator combines AND, OR, and Sort conditions.
- Trace the path from a repository call to KeyValueTemplate and the adapter.
- Recognize the role of QueryCreatorFactory and the ability to swap QueryCreator.
- Identify version constraints and compatibility requirements with QueryEngine.

## 1. Components in the Architecture

Each component handles a distinct part of the workflow:

| Component | Responsibility |
|---|---|
| Repository interface | Declares query methods such as `findByLastname`. |
| QueryMethod | Metadata about the method, entity type, parameters, and return type. |
| PartTree | Parses the method name into a query structure. |
| ParameterAccessor | Provides actual parameter values in the method's declared order. |
| KeyValuePartTreeQuery | Coordinates building the KeyValueQuery and executing the RepositoryQuery. |
| AbstractQueryCreator | Algorithmic template for traversing PartTree and combining criteria. |
| PredicateQueryCreator | QueryCreator that creates `KeyValueQuery<Predicate<?>>`. |
| KeyValueQuery | Encapsulates query expressions and details such as sort/limit. |
| QueryEngine | Evaluates the query against the store's data. |
| KeyValueOperations / KeyValueTemplate | KeyValue operations API used by repository queries. |
| KeyValueAdapter | Bridge to the concrete storage structure. |

The flow can be summarized as follows:

~~~mermaid
flowchart TD
    A["Repository method call"] --> B["RepositoryQuery.execute"]
    B --> C["KeyValuePartTreeQuery"]
    C --> D["QueryMethod + runtime arguments"]
    D --> E["PartTree + ParameterAccessor"]
    E --> F["QueryCreator"]
    F --> G["KeyValueQuery"]
    G --> H["KeyValueOperations / KeyValueTemplate"]
    H --> I["KeyValueAdapter.find"]
    I --> J["QueryEngine"]
    J --> K["Adapter reads entries in keyspace"]
    K --> L["Query result"]
~~~

PartTree describes the condition structure, QueryCreator translates that structure into a query form understood by the store, and QueryEngine executes the constructed query.

### Repository Initialization and Method Execution Are Two Phases

**When the application context starts up**, `@EnableMapRepositories` scans packages, and the repository infrastructure creates proxies for repository interfaces and resolves each query method. `QueryLookupStrategy` determines how queries are resolved; with the `CREATE_IF_NOT_FOUND` strategy, Spring prefers declared queries if present and creates derived queries when no matching declared query is found. In the current Map repositories API, `@EnableMapRepositories` itself is annotated with `@QueryCreatorType(PredicateQueryCreator.class)`, thereby specifying the QueryCreator and RepositoryQuery type used for PartTree-based query methods.

**When the application calls the method**, the repository proxy passes runtime arguments into `RepositoryQuery.execute(...)`. KeyValuePartTreeQuery uses QueryMethod together with ParameterAccessor to build the query and executes it via KeyValueOperations. Thus, building the proxy and selecting the RepositoryQuery type happen at startup; retrieving parameter values and constructing concrete criteria happen when the method is called.

## 2. PartTree Parses the Method Name

PartTree belongs to Spring Data Commons. It parses method names according to query derivation conventions to identify the operation descriptor and the condition clause.

Example:

~~~java
List<Person> findByLastnameAndAgeGreaterThan(
    String lastname,
    int age
);
~~~

The method name can be read as:

- **Subject:** `find`, denoting a read operation.
- **Predicate:** the part after `By`.
- **First Part:** `Lastname`, an equality match condition on property `lastname`.
- **Second Part:** `AgeGreaterThan`, a greater-than condition on property `age`.
- **Logical connective:** `And`, requiring both Parts to hold.

PartTree does not access the Map or database itself. It only parses the method name structure based on the domain type.

### PropertyPath and Operators

Each Part corresponds to a property path and an operator. For example:

| Name Segment | PropertyPath | Operator |
|---|---|---|
| `Lastname` | `lastname` | Default equality match |
| `AgeGreaterThan` | `age` | GreaterThan |
| `NameContaining` | `name` | Containing |
| `StatusIn` | `status` | In |
| `DeletedIsTrue` | `deleted` | IsTrue |

PropertyPath is resolved against the properties of the domain class. If a property name is wrong or cannot be resolved, the repository query can fail as soon as Spring creates the repository or initializes the query.

### AND and OR Groups

PartTree splits the predicate into `OrPart` groups. Parts within the same OrPart are joined with AND; OrParts are joined with OR.

Example:

~~~java
List<Person> findByLastnameAndAgeGreaterThanOrStatus(
    String lastname,
    int age,
    String status
);
~~~

Logical structure:

~~~text
(lastname = ?0 AND age > ?1)
OR
(status = ?2)
~~~

This grouping matters when method names grow long. Verify the expression PartTree produces when business logic involves multiple branches.

## 3. What Does KeyValuePartTreeQuery Do?

`KeyValuePartTreeQuery` implements the `RepositoryQuery` interface. It receives the dependencies needed to turn a repository method into a KeyValue query and execute it.

Notable methods in the class API include:

| Method | Role |
|---|---|
| `execute(Object[] parameters)` | Entry point when the repository query is invoked. |
| `createQuery(ParameterAccessor accessor)` | Creates a `KeyValueQuery` from PartTree and parameters. |
| `prepareQuery(...)` | Prepares the query along with required runtime values. |
| `doExecute(...)` | Executes the query through KeyValueOperations. |
| `getQueryMethod()` | Returns metadata for the repository method. |

Its constructor accepts `QueryMethod`, `ValueExpressionDelegate`, `KeyValueOperations`, and either a QueryCreator class or a `QueryCreatorFactory`. These dependencies allow the coordinator to separate metadata, parameter expressions, and query construction.

### QueryMethod

QueryMethod describes the repository method being executed. It provides information such as:

- Method name.
- Domain type and entity type.
- Method parameters.
- Return type and related metadata.
- Query characteristics needed by the repository infrastructure.

KeyValuePartTreeQuery uses the method name and domain type to create PartTree.

### ParameterAccessor

When a caller invokes a repository method, runtime arguments are wrapped in a ParameterAccessor. QueryCreator uses the accessor to retrieve the value corresponding to each Part.

Example:

~~~java
List<Person> findByLastnameAndAgeGreaterThan(
    String lastname,
    int age
);
~~~

Call:

~~~java
people.findByLastnameAndAgeGreaterThan("Nguyen", 25);
~~~

ParameterAccessor provides:

- First parameter: `"Nguyen"`.
- Second parameter: `25`.

QueryCreator binds each value into its corresponding condition. Thus, the method name defines the structure while call-time arguments provide the concrete values.

## 4. Creating KeyValueQuery from PartTree

In the current API, `createQuery(ParameterAccessor)` returns a `KeyValueQuery<?>`. The conceptual process:

1. Obtain the method name from QueryMethod.
2. Obtain the domain type from QueryMethod metadata.
3. Build PartTree from the method name and domain type.
4. Instantiate QueryCreator with PartTree and ParameterAccessor.
5. QueryCreator iterates over Parts, reads parameters, and constructs criteria.
6. Finalize KeyValueQuery, optionally including Sort or result limits according to query metadata.

Repository example:

~~~java
public interface PersonRepository
        extends CrudRepository<Person, String> {

    List<Person> findByLastnameAndAgeGreaterThan(
        String lastname,
        int age
    );
}
~~~

With the call:

~~~java
people.findByLastnameAndAgeGreaterThan("Nguyen", 25);
~~~

PartTree describes two conditions. QueryCreator produces an expression equivalent to:

~~~text
lastname = "Nguyen"
AND
age > 25
~~~

The KeyValueQuery object holds this expression to pass down to the execution layer.

## 5. AbstractQueryCreator and PredicateQueryCreator

`AbstractQueryCreator` provides the algorithmic skeleton for traversing PartTree. Concrete QueryCreators define how to create a condition for one Part, how to combine via AND, how to combine via OR, and how to complete the query.

`PredicateQueryCreator` is the KeyValue implementation that creates `KeyValueQuery<Predicate<?>>`. It implements extension points such as:

- `create(part, iterator)`: builds a predicate for one Part.
- `and(part, base, iterator)`: combines predicates with an AND condition.
- `or(base, criteria)`: combines condition groups with OR.
- `complete(criteria, sort)`: wraps the predicate and Sort into a KeyValueQuery.

Conceptual diagram:

~~~mermaid
flowchart TD
    A["PartTree"] --> B["AbstractQueryCreator"]
    B --> C["PredicateQueryCreator.create"]
    C --> D["Part Predicate"]
    D --> E["and(...) within an OrPart"]
    E --> F["or(...) across OrParts"]
    F --> G["complete(predicate, sort)"]
    G --> H["KeyValueQuery<Predicate<?>>"]
~~~

A Predicate is a condition expression. It is not the data result yet; QueryEngine is the component that evaluates the expression against entities in the keyspace.

### PredicateQueryCreator Is Not QueryEngine

The two classes have distinct duties:

- PredicateQueryCreator constructs criteria from the method name.
- QueryEngine reads and evaluates criteria against data.

If QueryCreator produces a Predicate representation that QueryEngine does not understand, the query cannot execute properly. Replacing QueryCreator therefore must be paired with verifying QueryEngine capabilities.

## 6. From KeyValueQuery to Data

After KeyValuePartTreeQuery builds the query, execution continues through KeyValueOperations. In KeyValue repository configurations, this implementation is typically KeyValueTemplate.

The template receives the query and entity type to resolve metadata and keyspace, then calls the search operation on KeyValueAdapter. With `AbstractKeyValueAdapter`, the adapter holds a reference to QueryEngine and delegates `find`/`count` to the engine. The engine uses the adapter's data-reading operations to retrieve values in the keyspace and then evaluates criteria, sorting, and result limits.

~~~mermaid
sequenceDiagram
    participant Client
    participant Repo as Repository Proxy
    participant PartTreeQuery as KeyValuePartTreeQuery
    participant Creator as QueryCreator
    participant Template as KeyValueTemplate
    participant Engine as QueryEngine
    participant Adapter as KeyValueAdapter

    Client->>Repo: findByLastname("Nguyen")
    Repo->>PartTreeQuery: execute(parameters)
    PartTreeQuery->>Creator: create PartTree query
    Creator-->>PartTreeQuery: KeyValueQuery
    PartTreeQuery->>Template: find(query, Person.class)
    Template->>Adapter: find(query, keyspace, type)
    Adapter->>Engine: execute(query, keyspace)
    Engine->>Adapter: read entries in keyspace
    Adapter-->>Engine: stored values
    Engine-->>Adapter: matching values
    Adapter-->>Template: entities
    Template-->>PartTreeQuery: entities
    PartTreeQuery-->>Repo: result
    Repo-->>Client: List<Person>
~~~

Internal implementation details may change by version and adapter. The diagram illustrates conceptual responsibilities and ordering, not a guarantee that every implementation calls each class in an identical stack trace.

### QueryEngine

QueryEngine is responsible for executing query expressions over data. KeyValue documentation allows replacing QueryEngine with a custom implementation to leverage a store's native capabilities.

In Map repository configuration, `@EnableMapRepositories` provides the `queryEngineFactory` attribute to configure the factory that creates QueryEngine. The chosen QueryEngine must handle the query representation produced by QueryCreator.

`QueryEngine` is the base class for executing `KeyValueQuery` on a `KeyValueAdapter`. Its API accepts the query and keyspace, extracts criteria, sort, offset, and row limit, and forwards these components to the concrete implementation. It also provides the `count` execution path for matching records.

Spring Data KeyValue includes specialized implementations, such as:

- `PredicateQueryEngine`: executes `KeyValueQuery` containing a Predicate.
- `SpelQueryEngine`: executes `KeyValueQuery` containing a SpEL expression.

Because `PredicateQueryCreator` builds Predicate-based queries, the configured engine must understand that criteria type. Do not assume that a query built by PredicateQueryCreator can be passed unchanged to SpelQueryEngine.

### KeyValueAdapter

The adapter is the layer connecting to the storage structure. It provides an API to access values by keyspace and serves as the integration point for QueryEngine. `AbstractKeyValueAdapter` holds a QueryEngine to delegate search and count operations; QueryEngine reads data through primitives provided by the adapter. With the Map adapter, values reside in Map structures; another adapter may use a distinct storage system.

Do not conflate QueryEngine and Adapter into one component. QueryEngine decides how a query is evaluated; the adapter provides access to the store's data.

## 7. Configuring QueryCreator for Map Repositories

`@EnableMapRepositories` enables Map repository scanning. In the current API:

- `queryCreator` configures the AbstractQueryCreator class used to create PartTree queries.
- `queryEngineFactory` configures the factory that creates QueryEngine.
- The default QueryCreator is `PredicateQueryCreator`.
- QueryCreator must generate a query format supported by the corresponding QueryEngine.

Default configuration example:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.people")
public class MapRepositoryConfiguration {
}
~~~

If you want to specify QueryCreator explicitly:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.repository.query.PredicateQueryCreator;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    basePackages = "com.example.people",
    queryCreator = PredicateQueryCreator.class
)
public class MapRepositoryConfiguration {
}
~~~

The `queryCreator` and `queryEngineFactory` attributes were introduced in Spring Data KeyValue 3.3.1. `PredicateQueryCreator` was introduced in 3.3. When a project uses an older version, check the corresponding API and do not copy newer configuration attributes blindly.

## 8. QueryCreatorFactory and Extensibility

KeyValuePartTreeQuery supports two ways to receive a QueryCreator:

1. Passing the class of an AbstractQueryCreator so the query class instantiates it from PartTree and ParameterAccessor.
2. Passing a `QueryCreatorFactory` so the application controls how the creator is built.

The factory exposes the method:

~~~java
queryCreatorFor(PartTree partTree, ParameterAccessor accessor)
~~~

The factory takes PartTree and ParameterAccessor, and returns the appropriate AbstractQueryCreator.

This approach is useful when an application needs to pick a creator based on metadata or custom rules. Either way, the creator must produce a KeyValueQuery type that QueryEngine can execute.

Do not customize QueryCreator merely to alter a simple condition if existing derived queries or the Query API already meet your needs. Each customization increases testing overhead and engine compatibility requirements.

## 9. CachingKeyValuePartTreeQuery

Spring Data KeyValue also provides `CachingKeyValuePartTreeQuery`, a subclass of KeyValuePartTreeQuery. The API describes this class as an implementation that caches queries created once.

Distinguish two kinds of data:

- **Query structure:** the condition structure derived from the method name.
- **Runtime parameter values:** the data callers pass on each invocation.

When examining caching, verify which parts a specific implementation version caches and how it handles dynamic parameters. Do not assume that query caching means result data caching or that every repository call reuses the previous invocation's parameter values verbatim.

Query caching does not alter the core responsibilities of each component: PartTree describes the structure, QueryCreator builds the query, and QueryEngine executes the query.

## 10. Common Pitfalls When Reading the Architecture

**Assuming PartTree queries data directly.** PartTree only parses the method name into a structure. QueryCreator and QueryEngine handle the subsequent steps.

**Assuming KeyValuePartTreeQuery is the QueryCreator.** It is a RepositoryQuery coordinating query creation and execution. QueryCreator is the component it delegates to.

**Confusing QueryCreator with QueryEngine.** The creator builds the expression; the engine evaluates the expression over data.

**Overlooking ParameterAccessor.** QueryCreator needs runtime parameter values to build concrete criteria values.

**Assuming every Spring Data keyword is supported.** Support depends on the store's QueryCreator and QueryEngine, not just the general keyword list.

**Swapping QueryCreator without replacing or checking QueryEngine.** Both components must understand the same query form.

**Treating CachingKeyValuePartTreeQuery as a result cache.** The class name refers to caching the created query; do not interpret it as caching entity results without evidence in the implementation.

**Assigning query evaluation responsibility to MapKeyValueAdapter.** The adapter provides storage access; QueryEngine evaluates conditions according to the configured architecture.

## 11. Self-Check

1. Which interface does KeyValuePartTreeQuery implement and what role does it perform?
2. What inputs does PartTree take to parse a method name?
3. What is the role of ParameterAccessor?
4. What processing template does AbstractQueryCreator provide?
5. What kind of KeyValueQuery does PredicateQueryCreator create?
6. Why must QueryCreator and QueryEngine be compatible?
7. At which step does KeyValueTemplate participate?
8. What arguments does QueryCreatorFactory receive?
9. How does CachingKeyValuePartTreeQuery differ from query result caching?

**Answer hints:** KeyValuePartTreeQuery implements RepositoryQuery and coordinates creation/execution; PartTree uses the method name and domain type; ParameterAccessor supplies parameter values; AbstractQueryCreator traverses PartTree and combines criteria; PredicateQueryCreator builds a KeyValueQuery containing a Predicate; the engine must understand the query format built by the creator; the template accepts the query and entity type to delegate down to engine/adapter; the factory receives PartTree and ParameterAccessor; query caching does not itself imply that entity results are cached.

## References

- [KeyValuePartTreeQuery API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/query/KeyValuePartTreeQuery.html)
- [PredicateQueryCreator API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/query/PredicateQueryCreator.html)
- [EnableMapRepositories API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [QueryEngine API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/QueryEngine.html)
- [PredicateQueryEngine API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/PredicateQueryEngine.html)
- [AbstractKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/AbstractKeyValueAdapter.html)
- [QueryEngineFactory API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/QueryEngineFactory.html)
- [Map Repositories – Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [KeyValue Template – Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)

## Conclusion

KeyValuePartTreeQuery is the RepositoryQuery class that coordinates building and executing queries derived from method names. PartTree parses the method name, ParameterAccessor supplies runtime values, QueryCreator constructs a KeyValueQuery, and KeyValueOperations/KeyValueTemplate passes the query to QueryEngine and the adapter. PredicateQueryCreator is the default for Map repositories in the current API; QueryCreator and QueryEngine must be compatible. Understanding this boundary helps trace internal flows, configure repositories, and extend queries without conflating responsibilities across the parser, creator, engine, and storage adapter.
