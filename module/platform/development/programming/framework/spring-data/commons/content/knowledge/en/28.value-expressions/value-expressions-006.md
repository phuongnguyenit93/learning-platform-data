# EvaluationContextExtension and extended data for expressions

## 1. Problem: an expression needs data beyond method parameters

In the **Value Expressions** chapter of **SPRING_DATA_COMMONS**, `EvaluationContextExtension` is an extension point for adding data and behavior to the expression evaluation context in supporting infrastructure.

Suppose an application manages orders per tenant. A repository method receives an order code, while the current tenant is determined at the application layer. A query needs both values:

```text
Order ID: comes from the method parameter
Tenant: comes from the application-authenticated context
```

When the module supports expressions at the corresponding query position, the application can supply the tenant via an extension instead of repeating tenant retrieval across many different expressions.

This lesson explains:

- What an extension contributes to the evaluation context.
- How to use extension IDs, properties, root objects, and functions.
- How to register an extension and use it in a concrete query example.
- Boundaries between expression data, query parameters, and store execution capabilities.
- How to handle lifecycles, caching, reactive flows, and configuration verification.

Shared repository and query abstractions in Spring Data do not give every store the same query language or the same expression integration points. Examples must be applied within the exact module and version set in use.

## 2. Distinguishing expression, context, and extension

An expression does not inherently have access to all application information. It is evaluated within a specific context.

| Component | Role | Example |
| --- | --- | --- |
| Expression | Describes the value to compute | `appTenant.tenantId` |
| Evaluation context | Provides root, variables, accessors, and resolvers for the expression | Context containing parameter data and extensions |
| Extension | Contributes additional properties, a root object, or functions | Current tenant, user info, pure helpers |
| Store query mapping | Places computed values into the query per the module's contract | Binding tenant into a query parameter |

An extension does not call repositories or execute queries itself. It supplies components that an extension-aware provider can place into the evaluation context.

Conceptual flow:

```mermaid
flowchart TD
    A[Repository method and parameters] --> B[Module query infrastructure]
    C[Registered extension] --> D[Provider creates evaluation context]
    A --> D
    D --> E[Evaluate expression]
    B --> E
    E --> F[Expression value]
    F --> G[Module binding and query mapping]
    G --> H[Execute at store]
```

The diagram illustrates responsibilities; it does not claim every module uses the same internal call order or the same number of evaluations.

## 3. Contract of `EvaluationContextExtension`

The interface resides in package:

```java
import org.springframework.data.spel.spi.EvaluationContextExtension;
```

Key extension points include:

| Method | Purpose |
| --- | --- |
| `getExtensionId()` | Provides a stable identifier name for the extension |
| `getProperties()` | Provides named extension values |
| `getRootObject()` | Provides an object for the infrastructure to inspect properties and methods |
| `getFunctions()` | Provides functions via Spring Data's `Function` abstraction |

An extension can implement only what it needs. You are not required to create a property map, a root object, and a function map for the same data.

### 3.1. Extension ID is the extension namespace

Suppose we choose the ID `appTenant`. In a context created by an extension-aware provider, the access intent can be expressed as:

```text
appTenant.tenantId
```

This name makes clear which extension the data comes from. It is especially helpful when multiple extensions expose properties with similar names, such as `id`, `name`, or `language`.

The ID should remain stable across evaluations. Do not use a dynamic tenant ID as the extension ID: `appTenant` is the functional name, whereas the current tenant is a value inside the extension.

### 3.2. Do not equate an extension ID with a SpEL variable

In SpEL, a variable is typically referenced with `#variableName`. An extension ID is wired into the context's resolution mechanism by an extension-aware provider; it does not automatically mean a variable registered with `setVariable`.

Therefore, do not arbitrarily replace:

```text
appTenant.tenantId
```

with:

```text
#appTenant.tenantId
```

and assume they are always equivalent. If the application explicitly registers a variable named `appTenant`, that is a separate setup that must be clearly identified.

### 3.3. Avoid relying on unqualified names

Some extension members may be resolvable directly by name in a supporting context. However, using a generic name like `tenantId` obscures the data source and invites collisions.

In the example, prefer `appTenant.tenantId`. Do not rely on registration order to resolve conflicts when two extensions expose the same name.

## 4. Example: supplying tenant via properties

### 4.1. Application tenant retrieval contract

Define a small abstraction at the application layer:

```java
public interface CurrentTenantProvider {

    String requireTenantId();
}
```

Implementations of this interface obtain the tenant from the mechanism chosen by the application. The example does not assume the tenant comes from an arbitrary header, a static field, or a specific security framework.

The contract of `requireTenantId()` is to return a valid tenant for the current operation or reject execution when no suitable context exists. Determining and authenticating the tenant occurs before the extension supplies the value to the expression.

### 4.2. Extension using `getProperties()`

```java
import java.util.Map;
import java.util.Objects;

import org.springframework.data.spel.spi.EvaluationContextExtension;

public final class TenantEvaluationContextExtension
        implements EvaluationContextExtension {

    private final CurrentTenantProvider tenantProvider;

    public TenantEvaluationContextExtension(
            CurrentTenantProvider tenantProvider) {

        this.tenantProvider = Objects.requireNonNull(tenantProvider);
    }

    @Override
    public String getExtensionId() {
        return "appTenant";
    }

    @Override
    public Map<String, Object> getProperties() {
        String tenantId = tenantProvider.requireTenantId();

        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalStateException("Current tenant is required");
        }

        return Map.of("tenantId", tenantId);
    }
}
```

`public` classes in these snippets should be placed in separate Java files when implemented. `Map.of` and `String.isBlank` require a compatible Java version for the project.

Three notable design choices:

1. The extension holds a provider, not a specific user's tenant in a field.
2. The tenant value is read when the infrastructure requests properties, rather than captured at singleton initialization.
3. The returned map holds data for that invocation, not a shared mutable map modified per request.

If no valid tenant exists, the example rejects the operation. It does not silently substitute a default tenant with broader data access.

### 4.3. Registering the bean

In a configuration supporting extension bean discovery:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.spel.spi.EvaluationContextExtension;

@Configuration
class ExpressionConfiguration {

    @Bean
    EvaluationContextExtension tenantEvaluationContextExtension(
            CurrentTenantProvider tenantProvider) {

        return new TenantEvaluationContextExtension(tenantProvider);
    }
}
```

The application must still supply an implementation of `CurrentTenantProvider`. This configuration snippet does not determine the tenant on its own.

Having the bean is the registration prerequisite in this integration model. The module's mapper or query infrastructure must also use an extension-aware provider. A manually created `StandardEvaluationContext` does not automatically receive extensions merely because the bean exists in the container.

## 5. Using in a query: Spring Data JPA-specific example

The following example uses **Spring Data JPA**'s query annotation. It illustrates the integration point at parameter expressions in JPQL; it is not universal syntax for MongoDB, JDBC, R2DBC, or every other module.

Suppose entity `PurchaseOrder` has properties `tenantId` and `externalCode`:

```java
import java.util.Optional;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    @Query("select o from PurchaseOrder o "
            + "where o.tenantId = :#{appTenant.tenantId} "
            + "and o.externalCode = :code")
    Optional<PurchaseOrder> findVisibleOrder(
            @Param("code") String code);
}
```

`PurchaseOrder` here is an application entity; the example omits the entity definition and persistence setup to focus on the expression. The `Optional` return type assumes the data model guarantees at most one matching result, such as via a corresponding unique constraint.

### 5.1. Reading each part of the query

| Part | Meaning |
| --- | --- |
| `o.tenantId` | Entity property in JPQL |
| `:#{appTenant.tenantId}` | Value expression position per the module's query syntax |
| `appTenant` | Extension ID resolved by the supporting context |
| `tenantId` after the extension | Property supplied by the extension |
| `:code` | Regular query parameter |

If the current tenant is `tenant-a` and the `code` parameter is `ORD-42`, the query means finding the order matching both values.

The extension is used to compute the **value** at the parameter position. It does not turn the entire query string, entity name, or property name into user-supplied data.

### 5.2. Expression data does not automatically widen query enforcement scope

The tenant predicate only constrains queries that actually include the matching condition. An extension does not automatically add predicates to every repository method.

Other paths such as other queries, direct updates, driver operations, batch jobs, or find-by-ID methods still must be designed according to the application's data-access contract. One sample query working does not prove all operations enforce the same tenant boundary.

### 5.3. Parameter values differ from structural query elements

A bound value such as a tenant ID plays a different role from a table name, collection name, column name, or query clause. Whether expressions can be used in structural positions depends on the specific module and API.

Do not take one `:#{...}` example and assume every part of SQL/JPQL can be replaced via the same mechanism. When query structure must vary, use a module-supported extension point with an application-controlled set of choices.

## 6. Using a root object when a typed context model is needed

A property map works well for a few simple values. A root object is useful when you want to group related getters and helpers into a clear API.

Immutable root example:

```java
import java.util.Objects;

public final class TenantExpressionRoot {

    private final String tenantId;

    public TenantExpressionRoot(String tenantId) {
        Objects.requireNonNull(tenantId, "tenantId");

        if (tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId must not be blank");
        }

        this.tenantId = tenantId;
    }

    public String getTenantId() {
        return tenantId;
    }

    public String scopedCode(String localCode) {
        Objects.requireNonNull(localCode, "localCode");
        return tenantId + ":" + localCode;
    }
}
```

An alternative extension can provide that root:

```java
import java.util.Objects;

import org.springframework.data.spel.spi.EvaluationContextExtension;

public final class RootBasedTenantExtension
        implements EvaluationContextExtension {

    private final CurrentTenantProvider tenantProvider;

    public RootBasedTenantExtension(CurrentTenantProvider tenantProvider) {
        this.tenantProvider = Objects.requireNonNull(tenantProvider);
    }

    @Override
    public String getExtensionId() {
        return "appTenant";
    }

    @Override
    public TenantExpressionRoot getRootObject() {
        return new TenantExpressionRoot(tenantProvider.requireTenantId());
    }
}
```

This is an **alternative** to the property-based extension, not a second bean to register simultaneously with the same `appTenant` ID.

### 6.1. Declare a concrete return type

`getRootObject()` in the example declares the return type `TenantExpressionRoot`. This helps the infrastructure discover getter and method metadata on the root rather than only seeing a generic `Object` type.

When a root involves interfaces, proxies, or special instantiation, check metadata discovery in the version you are using. Members exposed to expressions should have a clear, testable public contract.

### 6.2. Accessing properties and methods

In a context supporting that extension:

```text
appTenant.tenantId
appTenant.scopedCode('ORD-42')
```

The first expression uses the root's getter. The second invokes a pure helper to construct a tenant-scoped key, such as `tenant-a:ORD-42`.

If replacing the literal with a repository method parameter, parameter reference syntax must follow the mechanism provided by the module. Do not assume variable names, argument roots, and query expressions are identical across all stores.

The `scopedCode` helper only builds a string according to the example convention. It does not guarantee uniqueness, create indexes, or replace application key design.

### 6.3. A root object is not a bean holding every service

Provide the data and helpers needed by expressions through a narrow API. Placing a large service or an entire request into the root couples expressions to broad state, risks unintended data access, and makes testing harder.

In the tenant example, the root contains only a tenant snapshot and a pure key-formatting method. It has no methods that call repositories, mutate data, or alter the current tenant.

## 7. When to use `getFunctions()`?

`getFunctions()` exposes functions via `org.springframework.data.spel.spi.Function`. This mechanism fits when an extension wants to publish an intentional set of helpers rather than letting the infrastructure expose the entire public API of a root object.

Example of intent:

```text
Extension: appText
Exposed function: normalizeCode
Input: a string code
Output: code normalized per application convention
```

Constructing `Function`, selecting methods, and registering the map must follow the API of the version in use. Placing a Java lambda in a `Map<String, Object>` does not automatically turn it into an extension function under the same contract.

Also distinguish functions published by an extension from functions registered directly on a SpEL context by the application. The `#functionName(...)` syntax for a variable-registered function does not prove an extension function has the same name and resolution path.

| Supply mechanism | Appropriate when |
| --- | --- |
| `getProperties()` | You have a few named values such as tenant ID or locale |
| `getRootObject()` | You want getters and methods modeled by a typed class |
| `getFunctions()` | You want to selectively expose helpers via the function abstraction |

Do not publish the same name through multiple mechanisms and rely on implicit resolution precedence. Choose one clear naming contract for each piece of data or operation.

## 8. Distinguishing SpEL from configuration placeholders

Value expressions can involve both SpEL and placeholders, but they retrieve data through different mechanisms.

```text
#{...}  : SpEL expression in a supporting context
${...}  : configuration placeholder in a supporting context
```

For example, `appTenant.tenantId` belongs to extension SpEL resolution. It does not automatically create a configuration property readable by `${appTenant.tenantId}`.

| Need | Appropriate data source |
| --- | --- |
| A stable application configuration name | Environment or configured property sources |
| Tenant of the current operation | Application context supplied by an extension |
| Repository method parameters | Parameter binding and the module's query context |
| Entity metadata or query-specific info | Variables/extension points published by the module |

The syntax wrapping the expression also depends on where it is used. For instance, JPA uses `:#{...}` for parameter expressions; you cannot paste that exact string into every annotation or parser API.

## 9. Extension lifecycle, snapshots, and caching

An extension bean can outlive a single request. The data it supplies may vary by user, tenant, or operation.

### 9.1. Mistake: capturing the tenant in the constructor

An error-prone design is:

```text
Initialize singleton extension
  -> read current tenant
  -> store tenant in a field
  -> use that field for all subsequent evaluations
```

At initialization time there may be no request yet, or the tenant may belong to an operation that has already ended. The example in this lesson stores the provider in a field and reads the value when the context requests data.

Even so, this approach still requires the provider and context-building infrastructure to have the right lifecycle. Adding a dynamic getter to an extension cannot fix a context that is reused beyond its valid scope.

### 9.2. Distinguishing structural caching from data caching

| Item that might be cached | What to consider |
| --- | --- |
| Parsed expression result | Structure can be reused when supported by the API and free of per-call data |
| Root and extension metadata | Can be reused if types and naming contracts are stable |
| Evaluation context | May hold per-evaluation state; must be scoped appropriately |
| Properties map or root snapshot | May hold tenant/user-specific data; avoid leaking to other operations |
| Final expression value | Can only be reused if the cache key covers all relevant data sources |

Do not cache the result of `appTenant.tenantId` keyed only by the expression string. The same expression can yield different values across operations for two tenants.

### 9.3. Do not rely on how many times a getter is called

The infrastructure may use lazy evaluation, metadata caching, or select extensions based on expression dependencies. Do not treat `getProperties()` or `getRootObject()` as callbacks guaranteed to run exactly once per query.

Those methods should behave deterministically if invoked multiple times, produce no business state mutations, and not depend on call ordering across extensions.

### 9.4. Snapshots must remain consistent within an operation

If an expression needs multiple related values such as tenant ID and data region, reading each value from a source that can change mid-operation produces an inconsistent combination.

An immutable root built from a single snapshot can help express that contract. Ensure the snapshot source itself matches the application's execution scope.

## 10. Reactive contexts and background jobs

### 10.1. Do not assume `ThreadLocal` follows reactive operations

In a reactive flow, work can resume on another thread. A provider reading a `ThreadLocal` may see no tenant or see state belonging to a different operation.

Spring Data provides the `ReactiveEvaluationContextExtension` abstraction for reactive integration in supporting modules/versions. When using it, determine how data is read from the reactive context and how the module incorporates the extension into evaluation.

Do not turn a reactive data source into a blocking call inside a synchronous getter just to match an example. Choose the integration mechanism matching your actual pipeline and verify context propagation.

### 10.2. Background jobs need an explicit tenant

A job running outside a request may have no current tenant. Establish the tenant scope per the job's contract or use repository methods taking an explicit tenant when appropriate.

An extension does not infer the tenant from the entity about to be read or from an unrelated parameter. A clear missing-context error is easier to handle than silently running against another tenant's data.

## 11. Expression data and trust boundaries

Expression text and expression input serve different roles. In the example, the query contains an application-written expression, while the tenant ID is a value supplied to that expression.

Keep expression text in application-controlled configuration or code. When searching by a user-entered string, pass that string as a parameter value per the module's API rather than parsing it into an expression capable of invoking root methods.

Giving the root many methods or using a context with broad resolution capabilities widens the expression contract. Expose only the data and helpers the query needs.

An expression helper should be predictable:

- Do not mutate data or user state.
- Do not run extra queries per evaluation if data can be prepared beforehand.
- Do not include request payloads or sensitive values unnecessarily in error messages.
- Have clear rules when required data is missing.

These choices relate directly to the dynamic context example and make expression behavior easier to verify.

## 12. Verifying from the extension to real queries

The scenarios below guide implementation; this lesson does not report results from having run against a specific module or database.

### 12.1. Verifying data provided by the extension

With a mock provider, verify:

| Scenario | Expected result |
| --- | --- |
| Provider returns `tenant-a` | Properties contain `tenantId = tenant-a` |
| Provider returns `tenant-b` in another operation | New result belongs to `tenant-b` |
| Provider reports missing tenant | Operation is rejected per contract |
| Provider returns null or whitespace | Example extension rejects it |
| Root receives `tenant-a` | Getter returns `tenant-a` and helper uses the same snapshot |

Testing `getProperties()` alone is not enough to confirm that the query infrastructure uses the extension.

### 12.2. Verifying expression resolution with the real provider

Using the exact provider/context supported by your project's configuration, verify:

- `appTenant.tenantId` resolves through the registered extension.
- The ID and property name match between configuration and expression.
- Root getters and public helpers are discovered if using the root approach.
- Extensions sharing the same property name remain distinguishable via their IDs.
- Two evaluations in two tenant scopes do not reuse out-of-scope data.

A test that merely instantiates `StandardEvaluationContext` and adds properties manually may test plain SpEL while completely bypassing the extension mechanism the application relies on.

### 12.3. Verifying repository integration

Create data with the same code `ORD-42` in `tenant-a` and `tenant-b`. Then invoke the query method in both tenant scopes:

| Context | Expectation |
| --- | --- |
| Tenant A | Returns A's order |
| Tenant B | Returns B's order |
| No tenant | Rejects operation per design |

This test is more meaningful than merely inspecting the query string, because it confirms the extension, context, binding, and executed query work together.

If the application uses count queries for paging, projections, updates, native queries, or other access paths, verify the behavior of those paths as well. Do not assume one successful query proves the entire repository evaluates expressions the same way.

### 12.4. Verifying operational characteristics actually used

If asynchronous or reactive execution is present, test context across actual thread switches. If background jobs exist, check how jobs establish the tenant. If query results are cached, check that cache keys distinguish all required data scopes.

Extend verification only along paths the application actually uses; there is no need to invent assumptions across every store.

## 13. Common errors and how to isolate them

| Symptom | Causes to check | How to handle |
| --- | --- | --- |
| `appTenant` not found | Bean not discovered; wrong ID; provider does not support extensions | Identify the actual context and registration mechanism |
| Switching to `#appTenant` yields null | Using variable syntax without registering a matching variable | Check extension vs. variable resolution contracts |
| Extension bean exists but custom parser misses it | Context created outside extension-aware infrastructure | Configure an appropriate provider for that parse path |
| Root has getter but cannot be accessed | Root type metadata or public API not discovered properly | Check return type, proxies, and API version |
| Tenant stays sticky across requests | Improperly scoped snapshot/cache or singleton field | Trace the entire context creation and data retrieval path |
| Reactive query has no tenant | Context source tied to old thread | Use an appropriate context propagation mechanism |
| Query bind error or syntax error | Using another module's expression syntax or wrong position | Check the current module's query integration point |
| `${appTenant.tenantId}` does not work | Confusing placeholders with SpEL extensions | Use the right data source and syntax |
| Helper called more times than expected | Relying on evaluation count or having side effects | Make helpers pure and remove call-count assumptions |
| One query filters by tenant while another sees broader data | Tenant restriction only exists in the written query | Audit all methods and actual access paths |

When an error occurs, first pinpoint whether the failure lies in extension discovery, context creation, member resolution, value computation, or query binding. These failure layers have different causes and fixes.

## 14. Self-check understanding

**Should the extension ID change with the current tenant?**

No. The ID identifies the extension such as `appTenant`; the current tenant is data inside the extension.

**Does having an extension bean mean every SpEL expression in the application can access it?**

Not yet. The context used for evaluation must be configured through infrastructure that recognizes that extension.

**Are `appTenant.tenantId` and `#appTenant.tenantId` automatically equivalent?**

No. An extension-resolved name differs from a SpEL variable. Registration and syntax must match.

**When should you use properties vs. a root object?**

Properties fit a few named values. A root object fits a typed API with related getters and helpers. Avoid publishing the same name through multiple mechanisms.

**Why shouldn't you store the current tenant in a singleton constructor?**

Because the tenant is operation-scoped, while a singleton has a longer lifecycle. A value captured at initialization may be missing or belong to another operation.

**Does one query using a tenant extension automatically scope the entire repository by tenant?**

No. You must design and verify every data-access path that requires the same constraint.

**Can `${...}` be used to read a property provided by an extension?**

Not automatically. Configuration placeholders and SpEL resolution via extensions are two separate mechanisms.

## 15. Application principles

`EvaluationContextExtension` helps extend the data and behavior available to expressions in supporting Spring Data contexts. Choose stable IDs, expose small APIs, and clearly define data sources per execution scope.

When bringing extensions into repository queries, separately verify bean discovery, expression resolution, parameter binding, and store module behavior. For dynamic data such as tenants, correctness also depends on context lifecycles, caching, and context propagation across execution paths.

A complete integration aligns **discovered extensions, properly scoped values, valid expression syntax, and queries executed under the chosen contract**.