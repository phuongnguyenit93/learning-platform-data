# Query API, Fragment Metadata, and Value Expression Changes

## 1. Scope and Version Baseline

In the **SPRING_DATA_COMMONS** module, the Repository, CRUD, derived query, pagination, sorting, projection, and auditing abstractions form a shared foundation across many Spring Data stores. When upgrading versions, application repository declarations and query infrastructure extensions are impacted to different degrees. This lesson focuses on three intersection points: the query creation API, fragment invocation metadata, and the value expression mechanism.

The goal is to read deprecation warnings accurately, know where to update extensions, and understand what data is available only while a repository is being invoked. The examples use **Spring Data Commons 3.4 as the API baseline**, while also pointing out several changes introduced in 3.3. This serves as a baseline for learning and signature comparison, not a claim about the latest version.

| Milestone | What to Recognize |
| --- | --- |
| 3.3 | Introduces `ValueExpression`, `ValueExpressionParser`, and `ValueExpressionQueryRewriter`; older SpEL-only APIs begin to be replaced. |
| 3.4 | Query APIs transition to providing a value evaluation context; metadata for repository invocations and a marker for fragments are added. |
| When upgrading to another line | Check the Javadoc of the exact target version and actual dependencies; deprecation alone does not indicate which release removed an API. |

Deprecations and replacement APIs are recorded in the [Commons 3.4 deprecated list](https://docs.spring.io/spring-data/commons/docs/3.4.x/api/deprecated-list.html). The introduction of the parser and expression types is documented at [ValueExpressionParser](https://docs.spring.io/spring-data/commons/docs/3.4.x/api/org/springframework/data/expression/ValueExpressionParser.html) and [ValueExpression](https://docs.spring.io/spring-data/commons/docs/3.4.x/api/org/springframework/data/expression/ValueExpression.html).

## 2. Distinguishing Application APIs from Query Infrastructure SPIs

Consider an application repository:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

interface CourseRepository extends CrudRepository<Course, Long> {
    List<Course> findByPublishedTrueOrderByTitleAsc();
}
```

`Course` is a domain type mapped according to the application's store. Here the application developer describes conditions and ordering through the method name. They do not directly construct a parser or a query lookup strategy.

On the infrastructure side, components handle different responsibilities:

| Component | Responsibility |
| --- | --- |
| `QueryMethod` | Describes the query method, parameters, and return type information. |
| `QueryLookupStrategy` | Finds or creates a `RepositoryQuery` for a repository method. |
| `RepositoryQuery` | Represents an executable query given argument values. |
| `ValueExpressionDelegate` | Provides a parser and a mechanism to create contexts for expressions in queries. |
| Fragment implementation | Implements additional behavior composed into the repository. |

One query processing branch can be pictured as:

```text
Repository declaration
  -> method metadata
  -> QueryLookupStrategy
  -> store RepositoryQuery
  -> arguments of the current invocation
  -> evaluate expressions and bind values if the query contains expressions
  -> execute through the store
```

This diagram describes responsibilities and does not claim every store creates and executes queries at the same moment. A fragment with its own implementation also does not necessarily pass through the finder query creation mechanism.

When an upgrade warning points to `RepositoryFactorySupport` or an evaluation context provider, inspect custom factories, integration libraries, and extensions. Renaming `findBy...` methods alone will not resolve an issue located in the SPI. The roles of query classes are summarized in [package repository.query](https://docs.spring.io/spring-data/commons/docs/3.4.x/api/org/springframework/data/repository/query/package-summary.html).

## 3. Query API Changes: From SpEL Context to Value Context

### 3.1. Why Does the Context Need to Be Broader?

A query may need both values computed via SpEL and configuration read from `Environment`. Providing only a SpEL `EvaluationContext` object does not adequately represent both data sources.

Business example: a course catalog uses the configuration `catalog.locale=vi` while also receiving `category` from a method parameter. Configuration and arguments have different lifecycles. Query infrastructure must retain access to the configuration source while still evaluating parameter values per invocation.

Notable transitions in this API line:

| Legacy API | Replacement Direction |
| --- | --- |
| `QueryMethodEvaluationContextProvider` | `QueryMethodValueEvaluationContextAccessor` |
| `ExtensionAwareQueryMethodEvaluationContextProvider` | `QueryMethodValueEvaluationContextAccessor` |
| `ReactiveQueryMethodEvaluationContextProvider` | `QueryMethodValueEvaluationContextAccessor`, supporting an appropriate reactive provider |
| `SpelQueryContext`, `SpelEvaluator` | `ValueExpressionQueryRewriter` |
| `getQueryLookupStrategy(Key, QueryMethodEvaluationContextProvider)` | Overload accepting `ValueExpressionDelegate` |
| `setEvaluationContextProvider(QueryMethodEvaluationContextProvider)` | Overload accepting `org.springframework.data.spel.EvaluationContextProvider` |

This is a shift in responsibilities and data types, not a mass find-and-replace of imports. The replacement relationships are listed in the [3.4 deprecated Javadoc](https://docs.spring.io/spring-data/commons/docs/3.4.x/api/deprecated-list.html).

### 3.2. Custom Factory Signatures Need Review

For a custom subclass of `RepositoryFactorySupport`, the signature change can be represented as follows. This is only a signature diff; the body must suit the factory and store being integrated:

```diff
 protected Optional<QueryLookupStrategy> getQueryLookupStrategy(
     QueryLookupStrategy.Key key,
-    QueryMethodEvaluationContextProvider evaluationContextProvider)
+    ValueExpressionDelegate valueExpressionDelegate)
```

Keep `@Override` on the implementing method so the compiler catches signature mismatches against the target version. Then inspect how the body forwards the delegate to the query implementation. If the body ignores the delegate and builds an empty SpEL context itself, changing the signature alone has not preserved behavior.

The old overload was deprecated as of 3.4. The new signature is documented in [RepositoryFactorySupport](https://www.springframework.org/spring-data/commons/docs/3.4.11/api/org/springframework/data/repository/core/support/RepositoryFactorySupport.html).

### 3.3. Roles of the Accessor and Delegate

`QueryMethodValueEvaluationContextAccessor` creates a `ValueEvaluationContextProvider` based on the `Parameters` descriptor of a query method. The provider then uses actual argument values to build a context for a single execution. The accessor also supports a reactive variant if the underlying evaluation context provider is reactive. Do not assume that merely changing the declared type finishes migrating reactive context retrieval. See the [accessor Javadoc](https://docs.spring.io/spring-data/commons/docs/3.4.x/api/org/springframework/data/repository/query/QueryMethodValueEvaluationContextAccessor.html).

`ValueExpressionDelegate` pairs a parser with a context accessor. It can parse expressions and create a provider for a query method's parameter set. That provider is bound to the exact parameter set used to create it, so do not reuse a provider from method A for method B.

When the framework passes a delegate configured for the application down to an extension, use that delegate. `ValueExpressionDelegate.create()` constructs a default configuration with `StandardEnvironment` and an evaluation context without extensions; it is not an equivalent substitute for an application context with registered extensions. These details are documented at [ValueExpressionDelegate](https://docs.spring.io/spring-data/commons/docs/3.4.x/api/org/springframework/data/repository/query/ValueExpressionDelegate.html).

## 4. Value Expressions: Syntax, Parsing, and Evaluation

### 4.1. Three Input Forms

Value expressions combine SpEL evaluation capabilities with property placeholders:

| Input | Interpretation |
| --- | --- |
| `#{#kind}` | Reads variable `kind` from the SpEL evaluation context. |
| `${catalog.region:vn}` | Reads configuration `catalog.region`, using `vn` as the default value. |
| `catalog-${catalog.region:vn}-#{#kind}` | Combines literals, placeholders, and SpEL into one value. |

This is expression syntax at the Commons level. When placed inside a query, the store determines prefixes and binding behavior. Expression support in mapping annotations is also module-dependent; do not assume every JPA annotation supports it merely because Commons has a parser. This scope is explained in [Value Expressions Fundamentals](https://docs.spring.io/spring-data/commons/reference/value-expressions.html).

### 4.2. Database-Independent Example

The example below uses APIs present at the 3.4 milestone and does not require store query annotations. No-arg `ValueExpressionParser.create()` is available from 3.4; when comparing against 3.3, check the overload accepting `ValueParserConfiguration`.

```java
import java.util.Map;

import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.StandardEnvironment;
import org.springframework.data.expression.ValueEvaluationContext;
import org.springframework.data.expression.ValueExpression;
import org.springframework.data.expression.ValueExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

public class ValueExpressionExample {

    private static final ValueExpression RESOURCE_NAME =
            ValueExpressionParser.create().parse(
                    "catalog-${catalog.region:vn}-#{#kind}");

    public static void main(String[] args) {
        var environment = new StandardEnvironment();
        environment.getPropertySources().addFirst(
                new MapPropertySource("demo", Map.of("catalog.region", "sg")));

        var bookContext = new StandardEvaluationContext();
        bookContext.setVariable("kind", "book");

        var courseContext = new StandardEvaluationContext();
        courseContext.setVariable("kind", "course");

        Object bookResource = RESOURCE_NAME.evaluate(
                ValueEvaluationContext.of(environment, bookContext));
        Object courseResource = RESOURCE_NAME.evaluate(
                ValueEvaluationContext.of(environment, courseContext));

        System.out.println(bookResource);   // catalog-sg-book
        System.out.println(courseResource); // catalog-sg-course
    }
}
```

The key observation is that the same parsed expression is reused across two contexts. The region name comes from `Environment`; the resource kind comes from a SpEL variable. The expression object itself does not retain the `book` or `course` choice from a single use.

The parser creates an expression meant to be evaluated repeatedly. `ValueExpression.evaluate(...)` returns `Object`, so caller code must handle the result type appropriately instead of assuming every expression returns a string. The example above produces a string due to the template literals. The evaluation contract is documented at [ValueExpression](https://docs.spring.io/spring-data/commons/docs/3.4.x/api/org/springframework/data/expression/ValueExpression.html), and parser factory overloads at [ValueExpressionParser](https://docs.spring.io/spring-data/commons/docs/3.4.x/api/org/springframework/data/expression/ValueExpressionParser.html).

### 4.3. Caching Expressions vs. Caching Results Are Two Different Decisions

Parsed expressions can be reused safely across threads; evaluation still requires the appropriate context per call. Expression caching is recommended in the [value expressions documentation](https://docs.spring.io/spring-data/commons/reference/value-expressions.html).

In the example, `RESOURCE_NAME` can be kept as a shared constant. If instead you evaluate once and cache the result `catalog-sg-book`, a subsequent call for courses will receive the wrong resource. Likewise, keeping a mutable `StandardEvaluationContext` in a field and mutating `kind` repeatedly causes concurrent calls to share state.

A clean design keeps parsed templates in shared scope while keeping argument-dependent data in the evaluation-time context. If result caching is genuinely needed, the cache key must reflect every input affecting the result along with an appropriate expiration policy.

Only parse templates from sources trusted by the application. User-supplied inputs should flow through parameters rather than becoming new expression code.

## 5. How Are Value Expressions in Queries Bound?

`ValueExpressionQueryRewriter` identifies expressions in a query, replaces them with bind variables, and records the mapping between generated variables and their corresponding expressions. Evaluator variants use parameter metadata and current arguments to compute values. This contract is documented at [ValueExpressionQueryRewriter](https://docs.spring.io/spring-data/commons/docs/3.4.x/api/org/springframework/data/repository/query/ValueExpressionQueryRewriter.html).

The following example only illustrates SQL structure and markers; in practice, choose `@Query` and syntax supported by the store:

```sql
select * from course_record
where locale = :${catalog.locale:vi}
  and category = :#{#category}
```

One way to represent the processing output is:

```text
Template query
  locale = :${catalog.locale:vi}
  category = :#{#category}

Query using bind variables, names for illustration only
  locale = :generated_0
  category = :generated_1

Values for one invocation
  generated_0 -> "vi"
  generated_1 -> "backend"
```

Actual bind variable names are determined by the integration infrastructure. The example assumes `category` has been placed in the evaluation context; accessing it by name also depends on how the framework detects parameter names or parameter-binding annotations. Do not assume `#category` exists in every custom-built context.

In this scenario, expressions supply **values** for conditions. Do not use bind values to substitute table names, column names, or sort keywords. If dynamic sort fields are needed, use a store-appropriate `Sort` abstraction or a controlled allowlist.

The example also highlights two stages to keep separate in extensions: the query template can be parsed ahead of time, whereas the `category` value must be recomputed per argument. Using data from the first invocation to finalize a shared query will cause subsequent calls to use the wrong filter.

## 6. Fragment Metadata: Knowing Which Repository Is Calling

### 6.1. The Reuse Problem

Suppose a fragment serves both `CourseRepository` and `BookRepository`. The fragment may need the domain type to select a converter, search configuration, or external resource namespace. Hardcoding `Course.class` inside the shared implementation prevents the fragment from serving the book repository properly.

Since 3.4, `RepositoryMethodContext` provides repository metadata along with the method currently being invoked. The context belongs to the current invocation. `getMethod()` reflects the method on the repository interface, not necessarily the `Method` object on the receiving implementation. Usage conditions are described at [RepositoryMethodContext](https://docs.spring.io/spring-data/data-commons/docs/current/api/org/springframework/data/repository/core/RepositoryMethodContext.html).

### 6.2. Declaring the Fragment and Implementation

The snippets below correspond to separate Java types in the same package discovered by repository scanning. `Course` continues to be an application domain type.

```java
public interface DomainTypeFragment<T> {
    Class<?> repositoryDomainType();
}
```

```java
import org.springframework.data.repository.core.RepositoryMethodContext;
import org.springframework.data.repository.core.support.RepositoryMetadataAccess;

public class DomainTypeFragmentImpl<T>
        implements DomainTypeFragment<T>, RepositoryMetadataAccess {

    @Override
    public Class<?> repositoryDomainType() {
        RepositoryMethodContext context = RepositoryMethodContext.getContext();
        return context.getMetadata().getDomainType();
    }
}
```

```java
import org.springframework.data.repository.CrudRepository;

public interface CourseRepository
        extends CrudRepository<Course, Long>, DomainTypeFragment<Course> {
}
```

With the fragment properly composed into the repository, calling `courseRepository.repositoryDomainType()` through the repository proxy returns `Course.class`. If a similar `BookRepository` uses `DomainTypeFragment<Book>`, the implementation can rely on metadata to obtain `Book.class` without hardcoding a branch per repository.

`RepositoryMetadataAccess` is a marker for **fragment implementations**. When composition includes a fragment carrying this marker, infrastructure enables invocation metadata exposure for the corresponding repository. Place the marker on the implementation as in the example. See [RepositoryMetadataAccess](https://docs.spring.io/spring-data/data-commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryMetadataAccess.html).

### 6.3. Enabling Metadata and Its Cost

Invocation metadata is not exposed by default because it adds interception overhead. Besides the marker, the factory bean can be configured with `setExposeMetadata(true)`. If using a `BeanPostProcessor`, target only the repositories that need this feature instead of enabling it on all repositories out of habit. Both configuration options are presented in [Custom Repository Implementations](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html).

You do not need to enable metadata merely because a repository has a fragment. For example, a fragment injected with all required configuration, or whose behavior does not depend on which repository called it, can operate without accessing context.

### 6.4. Context Lifecycle

The following call has no surrounding repository proxy:

```java
var fragment = new DomainTypeFragmentImpl<Course>();
fragment.repositoryDomainType();
```

This case does not satisfy the contract of `RepositoryMethodContext.getContext()`. The method throws `IllegalStateException` if no context is active or the repository does not expose metadata. That condition is part of the API contract, not an indication that the domain type is unmapped. See [getContext Javadoc](https://docs.spring.io/spring-data/data-commons/docs/current/api/org/springframework/data/repository/core/RepositoryMethodContext.html).

The factory exposes metadata via `ThreadLocal`, according to [RepositoryFactorySupport](https://www.springframework.org/spring-data/commons/docs/3.4.11/api/org/springframework/data/repository/core/support/RepositoryFactorySupport.html). Therefore, do not assume the context automatically follows tasks running on another executor or reactive processing deferred after the initial call returns.

If later work only needs the domain type, extract `Class<?>` while the context is valid and pass that value into the task. Do not store the invocation context in a singleton field. A shared fragment can serve multiple repositories and concurrent invocations.

Also keep two concepts distinct: `RepositoryMetadata` describes the repository; `RepositoryMethodContext` is the entry point to the current invocation's metadata. It is not an auditing context and does not automatically supply the logged-in user or tenant identity.

## 7. Relationship to AOT

In the "Versions and AOT" chapter, these three changes have practical consequences for how extensions are designed. AOT neither turns per-invocation metadata into globally available static data nor turns an argument-dependent expression into a constant.

In the course example, the query template and `Course` type can be recognized early, yet the `category` value of the next request remains runtime data. Hence, designs should maintain the boundary between information preparable ahead of time and data that must be supplied per call.

| Information | Appropriate Usage in the Example Design |
| --- | --- |
| Developer-declared expression template string | Parse and reuse the expression where appropriate. |
| Repository type, domain type, and declared methods | Preserve sufficient type info for infrastructure analysis. |
| `category` argument | Supply again via context on each execution. |
| Fragment invocation context | Access only within the scope of an invocation exposing metadata. |
| Type names built from strings or custom reflection | Identify runtime hint needs per actual version and execution path. |

This table is a design reasoning guide, not a guarantee that every fragment or every SpEL expression is native-image compatible. If an extension targets native, verify repository call paths, expressions, reflection, and the store's own dependencies in the appropriate build workflow. A single successful JVM run does not verify the native execution path.

## 8. Migration Sequence in an Application with Extensions

Consider an internal library with a custom repository factory, a multi-domain search fragment, and queries reading region configuration. Changes can be handled in this sequence:

1. **Identify the compatible version set.** Record Commons, store modules, and extension libraries in resolved dependencies; use the application's dependency management to keep them aligned.
2. **Classify API usage sites.** Separate application repository declarations from custom factories, providers, and query rewriters so each layer is updated properly.
3. **Update query integration points.** Use the signature accepting `ValueExpressionDelegate` per target version and pass required configuration down to implementations.
4. **Preserve data sources.** Ensure `Environment`, extension contexts, and method arguments still reach evaluation.
5. **Enable fragment metadata selectively.** Place `RepositoryMetadataAccess` on implementations that need it or configure the factory accordingly.
6. **Review data lifecycles.** Reuse parsed expressions; do not share call-dependent results or mutable invocation contexts.
7. **Verify behavior in the project workflow.** Call two repositories with different domains, vary arguments and configuration, and test the native path if that is a deployment target.

One sign of an incomplete fix is the compiler clearing warnings while queries no longer receive application properties. Another sign is a fragment working when called through the repository while tests calling the implementation directly fail on context access. Both cases require inspecting configuration and call paths accordingly.

## 9. Symptom-Based Diagnosis

| Symptom | Possibilities to Examine | Reference Point |
| --- | --- | --- |
| `@Override` no longer matches | Factory signature changed or target dependency differs from expected | Javadoc of the exact `RepositoryFactorySupport` in use. |
| `NoSuchMethodError` on startup | Commons, store, or extension artifacts are not from the same compatible set | Actually resolved dependencies in the application. |
| Queries lose configuration values after migration | Creating a default delegate drops the application's `Environment` | Delegate and accessor passed into the query implementation. |
| Variable not found in expression | Context lacks variable or parameter name is not recognized | Context creation, variable names, and store parameter declaration mechanisms. |
| Fragment throws `IllegalStateException` | Called outside a repository invocation or metadata not exposed | Composition, marker, factory, and `getContext()` call timing. |
| Two repositories receive the same wrong domain type | Previous call's metadata stored in a shared field | Fragment lifecycle and where metadata is read. |
| Filter value never changes across calls | Evaluated result cached instead of the template | Cache key and when arguments enter the context. |

The symptoms in this table are pointers for scoping the problem, not definitive conclusions from an exception name alone. For instance, `NoSuchMethodError` still requires inspecting the missing signature and the caller's artifact to pinpoint the mismatched component.

After this lesson, the thread to keep in mind when reading a migration is the chain of responsibility: the factory chooses how queries are created; the delegate supplies the parser and context factory; the context carries data for a single evaluation; and fragments read invocation metadata only while a repository call is actively providing it. Understanding each boundary helps extensions continue serving the right repositories and argument sets across version changes.