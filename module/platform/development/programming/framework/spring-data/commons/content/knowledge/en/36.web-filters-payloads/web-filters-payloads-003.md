# QuerydslBinderCustomizer for Repository-Level Rules

A customer search endpoint might receive `name=Lan`, `status=ACTIVE`, or multiple statuses at once. If you only enable Querydsl Web Support and accept all default rules, the API may not express the desired search semantics: names need partial matching, emails need exact case-insensitive matching, and internal fields should not become public filters.

In the **Web Filters and Payloads** chapter of **Spring Data Commons**, `QuerydslBinderCustomizer` is the extension point for describing how query parameter values are turned into Querydsl expressions per domain/repository. This lesson focuses on binding rules; actual querying, pagination, projections, and execution capabilities still need to be checked against the Querydsl-supporting storage module.

## 1. Where Does Binding Fit in the Query Path?

A typical processing path in Spring MVC:

```text
HTTP query parameter
    → convert value to property type
    → QuerydslBindings applies binding rules
    → client Predicate
    → service combines tenant scope and mandatory conditions
    → repository QuerydslPredicateExecutor
    → storage module query
```

`QuerydslBinderCustomizer` customizes the step that builds a predicate from web parameters. It is not a repository implementation, does not execute queries when declaring rules, and does not manage transactions on its own.

Main components:

| Component | Role |
|---|---|
| `@QuerydslPredicate` | Marks a controller argument to be resolved into a predicate |
| `QuerydslBindings` | Stores rules for paths, data types, and the set of allowed properties |
| `QuerydslBinderCustomizer<QType>` | Provides binding rules for the corresponding Querydsl root |
| Q-type, e.g., `QCustomer` | Typed descriptor of domain properties |
| `QuerydslPredicateExecutor<Customer>` | Executes predicates according to module capabilities |
| Business service | Determines data scope and conditions that clients cannot bypass |

A syntactically valid predicate does not mean the caller is authorized to view every record matching that predicate.

## 2. Example Prerequisites

The examples assume:

- The application uses Spring MVC and Spring Data Web with appropriate Querydsl integration.
- The persistence module supports Querydsl for the repository type in use.
- Q-types have been generated compatibly with the domain model and the project's libraries.
- The repository is instantiated as a bean and discovered by the Spring Data infrastructure.
- Required converters for property data types are configured.

`QuerydslBinderCustomizer` belongs to the common Spring Data mechanism, but does not give every module a `QuerydslPredicateExecutor`. Do not add an interface and assume the backend can execute all Querydsl operations.

With manual Spring MVC configuration, `@EnableSpringDataWebSupport` is one way to enable Spring Data Web support. Compatible Spring Boot applications may already have it auto-configured. Understand the active infrastructure before manually registering additional resolvers or replacing the conversion service.

The examples treat `QCustomer` as a generated class. Do not hand-write a Q-type to mask a metadata generation configuration issue. When applying in a real project, build configuration, namespaces, and Querydsl dependencies must match the version/module in use.

## 3. Illustrative Domain and Filter Contract

Suppose `Customer` has the following properties:

| Property | Illustrative Type | Role |
|---|---|---|
| `id` | `Long` | Identifier |
| `name` | `String` | Public name |
| `email` | `String` | Searchable email |
| `status` | `CustomerStatus` | Customer status |
| `age` | `Integer` | Age used in filter examples |
| `tenantId` | `UUID` | Application tenant scope |
| `deleted` | `boolean` | Soft-delete flag |
| `internalScore` | Numeric type | Internal data |

Enum used in the examples:

```java
enum CustomerStatus {
    TRIAL,
    ACTIVE,
    SUSPENDED
}
```

Assume the Q-type has corresponding paths such as `root.name`, `root.email`, `root.status`, and `root.age`.

The chosen public search contract is:

```text
name     → contains substring, case-insensitive
email    → equals value, case-insensitive
status   → belongs to submitted value set
age      → equals value by default, unless explicitly changed to a range rule
```

`tenantId`, `deleted`, and `internalScore` are not part of the public filters. Tenant and non-deleted conditions are added by the service based on application policy.

## 4. Declaring the Customizer Directly on the Repository

A repository can combine CRUD, predicate execution capability, and binding rules:

```java
import java.util.Optional;

import com.querydsl.core.types.dsl.StringPath;

import org.springframework.data.querydsl.QuerydslPredicateExecutor;
import org.springframework.data.querydsl.binding.QuerydslBinderCustomizer;
import org.springframework.data.querydsl.binding.QuerydslBindings;
import org.springframework.data.repository.CrudRepository;

interface CustomerRepository extends
        CrudRepository<Customer, Long>,
        QuerydslPredicateExecutor<Customer>,
        QuerydslBinderCustomizer<QCustomer> {

    @Override
    default void customize(QuerydslBindings bindings, QCustomer root) {
        bindings.excludeUnlistedProperties(true);
        bindings.including(
                root.name,
                root.email,
                root.status,
                root.age);

        bindings.bind(String.class)
                .first((StringPath path, String value) ->
                        path.containsIgnoreCase(value));

        bindings.bind(root.email)
                .first((path, value) -> path.equalsIgnoreCase(value));

        bindings.bind(root.status)
                .all((path, values) -> Optional.of(path.in(values)));
    }
}
```

This is an illustrative signature for a module supporting the corresponding interfaces. `Customer` still needs valid module mapping, and `QCustomer` must accurately reflect that model.

When the Querydsl Web infrastructure detects the repository's customizer for the matching domain, these rules can be used to resolve predicates without repeating configuration across every controller.

`customize(...)` describes expression-building rules; it is not a place to query the database to check individual filter values.

## 5. Type-Based Rules and Property-Specific Rules

The following rule applies to bindable string paths that have no path-specific rule:

```java
bindings.bind(String.class)
        .first((StringPath path, String value) ->
                path.containsIgnoreCase(value));
```

In the example, `name=Lan` is interpreted as name containing `Lan` case-insensitively, according to the semantics Querydsl and the module translate into a query.

Email has its own rule:

```java
bindings.bind(root.email)
        .first((path, value) -> path.equalsIgnoreCase(value));
```

The path-specific rule is used for `email` instead of the general string-type rule. Consequently, `email=lan@example.com` does not mean finding every email containing that substring.

Do not conclude that a substring rule is always fast or always uses indexes in the same way. Case-handling functions, collation, index structure, and query strategy depend on the data store.

Broad string rules should also have their scope carefully considered. If every new string field is automatically opened to binding, a convenient rule can alter the API as the domain evolves. An explicit allowlist separates the decision to expose a property from the property's Java type.

## 6. Allowlists and Denylists Solve Different Problems

With a denylist:

```java
bindings.excluding(root.tenantId, root.deleted, root.internalScore);
```

The application explicitly names the paths excluded from binding. However, a new domain property may still become a filter path if the default mechanism allows it.

With an allowlist:

```java
bindings.excludeUnlistedProperties(true);
bindings.including(root.name, root.email, root.status, root.age);
```

The application opens only the selected properties. This is a useful choice when the API needs to keep the filter surface stable while internal fields are added to the domain.

Two points to distinguish:

1. Not being bound does not mean the request is guaranteed to return HTTP 400.
2. Not being bound does not mean the server has added the corresponding data-protection condition.

If a client sends `internalScore=100`, the binding infrastructure may ignore the disallowed path. If the API contract requires rejecting all unsupported parameter names, a separate query parameter name validation step is required.

That validation step must account for other valid control parameters such as `page`, `size`, `sort`, qualifiers, or other endpoint parameters; do not mechanically reuse the domain property allowlist as the entire HTTP parameter allowlist.

In particular, excluding `tenantId` from binding only prevents the client from building a condition via that path. It does not automatically scope the query to the current tenant.

## 7. Repeated Values: first and all Do Not Share Semantics

### 7.1. first Uses a Single Value

With the rule:

```java
bindings.bind(root.email)
        .first((path, value) -> path.equalsIgnoreCase(value));
```

The application chooses the binding based on the first value processed for the path. Sending repeated `email` parameters does not automatically turn the condition into OR or IN.

If the API only accepts one email, document and validate cardinality instead of letting clients guess how multiple values are handled.

### 7.2. all Lets You Define Value-Set Semantics

For status:

```java
bindings.bind(root.status)
        .all((path, values) -> Optional.of(path.in(values)));
```

The request:

```http
GET /api/customers?status=ACTIVE&status=TRIAL
```

is configured to express a condition like:

```text
status IN (ACTIVE, TRIAL)
```

Not `status = ACTIVE AND status = TRIAL`.

`all(...)` does not automatically mean OR for every rule. The expression returned by the customizer determines how values are combined. You can write `in`, a range, or another suitable expression, provided the syntax and semantics are clearly documented.

Values are converted to the path's type via the conversion infrastructure. A string that cannot be converted to `CustomerStatus` is an input conversion error, not a new status added to the enum.

Do not assume `status=ACTIVE,TRIAL` is always equivalent to two repeated query parameters across every conversion setup. If the API chooses a syntax, publish and verify that exact syntax.

## 8. Combining Multiple Properties

An illustrative request:

```http
GET /api/customers?name=Lan&email=lan@example.com&status=ACTIVE&status=TRIAL&page=0&size=20&sort=name,asc&sort=id,asc
```

With the section 4 customizer, the filter portion has the conceptual meaning:

```text
name contains "Lan", case-insensitive
AND email equals "lan@example.com", case-insensitive
AND status in {ACTIVE, TRIAL}
```

The `page`, `size`, and `sort` parameter group is handled by the pagination/sorting infrastructure according to its configuration. They are not properties added to `QuerydslBindings` in this example.

Binding multiple properties typically forms a conjunction according to the predicate builder mechanism. If the API needs complex OR expressions across fields, nested parentheses, or a full search language, do not assume simply adding query parameter names will make this mechanism understand them.

A string path is not a place to inject arbitrary SQL, JPQL, or custom operators. Rules are encoded by the customizer using typed Querydsl APIs; clients only supply values per the published contract.

## 9. Using the Predicate in the Controller and Enforcing Scope in the Service

Illustrative controller:

```java
import com.querydsl.core.types.Predicate;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.querydsl.binding.QuerydslPredicate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CustomerController {

    private final CustomerSearchService service;

    CustomerController(CustomerSearchService service) {
        this.service = service;
    }

    @GetMapping("/api/customers")
    CustomerPageResponse search(
            @QuerydslPredicate(root = Customer.class) Predicate filter,
            Pageable pageable) {

        Page<CustomerView> result = service.searchVisible(filter, pageable);
        return CustomerPageResponse.from(result);
    }
}
```

`CustomerPageResponse` is an application page representation DTO, assumed to have a `from(Page<CustomerView>)` method. How web results are wrapped is a separate decision from filter binding.

Declaring `root = Customer.class` clarifies the domain used to resolve paths. This is especially useful when the controller's return type is a DTO and insufficient to infer the root domain.

The core logic in the service can be:

```java
import java.util.UUID;

import com.querydsl.core.BooleanBuilder;
import com.querydsl.core.types.Predicate;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public Page<CustomerView> searchVisible(
        Predicate clientFilter,
        Pageable pageable) {

    UUID tenantId = tenantContext.requireTenantId();
    QCustomer customer = QCustomer.customer;

    BooleanBuilder scoped = new BooleanBuilder(
            customer.tenantId.eq(tenantId));
    scoped.and(customer.deleted.isFalse());

    if (clientFilter != null) {
        scoped.and(clientFilter);
    }

    Pageable safePageable = pagingPolicy.normalize(pageable);

    return repository.findAll(scoped, safePageable)
            .map(customerEntity -> new CustomerView(
                    customerEntity.getId(),
                    customerEntity.getName()));
}
```

The dependencies `tenantContext`, `pagingPolicy`, and `repository` belong to the application service. The example assumes `CustomerView` is a DTO with an ID and name, and the module supports the corresponding `findAll(Predicate, Pageable)`.

The tenant and non-deleted conditions are added on the server even when the client sends no filters. Using `AND` preserves the mandatory scope; combining tenant with client filters using `OR` could widen the result set unintentionally.

The customizer does not know the full identity and business policy of each invocation. Never treat the presence of `@QuerydslPredicate` as proof that the query is access-scoped.

## 10. Extending a Range Rule for a Property

Suppose the endpoint wants to change the semantics of `age` to a closed range:

```text
age=18&age=65 → 18 <= age <= 65
```

You can replace the path's rule with a multi-value binding:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

bindings.bind(root.age).all((path, values) -> {
    List<Integer> bounds = new ArrayList<>(values);

    if (bounds.size() != 2) {
        throw new InvalidCustomerFilterException(
                "age requires exactly two bounds: lower bound and upper bound");
    }

    int lower = bounds.get(0);
    int upper = bounds.get(1);

    if (lower < 0 || upper > 150 || lower > upper) {
        throw new InvalidCustomerFilterException(
                "Invalid age range");
    }

    return Optional.of(path.between(lower, upper));
});
```

This snippet goes inside `customize(...)`, with `root.age` as an integer path. It is **an alternative contract choice** to the default age filter, not a rule automatically added to the section 4 example.

The 0–150 threshold is merely an illustrative rule. The contract must define the order of the two values as lower bound then upper bound, and the infrastructure must preserve the repeated-value handling used by the endpoint.

If the API needs clearer names like `minAge` and `maxAge`, design a filter DTO or an appropriate custom binding mechanism. Do not assume two arbitrary names will automatically combine into a range simply because the domain has an `age` property.

A common design mistake is returning `Optional.empty()` for an invalid range just to ignore the condition. If the user requests an age filter and the condition is skipped, the query can be broader than intended. For invalid input, an explicit error response per the contract is usually required.

## 11. Handling Invalid Values and Unsupported Parameter Names

Illustrative exception for the range rule:

```java
final class InvalidCustomerFilterException extends RuntimeException {

    InvalidCustomerFilterException(String message) {
        super(message);
    }
}
```

An advice can map intentional exceptions to HTTP 400:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class CustomerFilterAdvice {

    @ExceptionHandler(InvalidCustomerFilterException.class)
    ResponseEntity<FilterError> invalidFilter(
            InvalidCustomerFilterException exception) {

        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                .body(new FilterError(
                        "INVALID_CUSTOMER_FILTER",
                        exception.getMessage()));
    }
}

record FilterError(String code, String message) {
}
```

Exception messages in the example are controlled by the application. Do not use a catch-all handler that returns raw technical messages from Querydsl, drivers, or data stores.

Error categories to distinguish:

| Error category | Example | Remediation |
|---|---|---|
| Type conversion | `age=abc`, invalid enum | Input error via conversion mechanism and appropriate advice |
| Business value | Inverted age range | Intentional exception and 400 response |
| Unexposed filter name | `internalScore=100` | Ignore or reject per the chosen contract |
| Query infrastructure | Timeout, connection failure | Infrastructure error policy, do not disguise as bad filter |
| Metadata configuration | Q-type or repository mismatch | Fix configuration, do not turn into empty search results |

The illustrative handler only handles the custom exception. Infrastructure conversion exceptions must be integrated into the overall error policy according to the actual types thrown by your stack.

Do not catch every `IllegalArgumentException` across the entire application and treat them all as filter errors. The same exception type can originate from programming bugs or other layers.

## 12. Repository-Level Rules vs. Endpoint-Level Rules

Placing the customizer on the repository is appropriate when endpoints share the same filter contract for that domain. For example, every customer search screen searches names with contains-ignore-case and keeps internal fields private.

If admin endpoints and public endpoints need different contracts, you can specify a customizer on the annotation:

```java
@QuerydslPredicate(
        root = Customer.class,
        bindings = PublicCustomerBindings.class)
Predicate filter
```

An illustrative standalone configuration class:

```java
import com.querydsl.core.types.dsl.StringPath;

import org.springframework.data.querydsl.binding.QuerydslBinderCustomizer;
import org.springframework.data.querydsl.binding.QuerydslBindings;
import org.springframework.stereotype.Component;

@Component
class PublicCustomerBindings implements QuerydslBinderCustomizer<QCustomer> {

    @Override
    public void customize(QuerydslBindings bindings, QCustomer root) {
        bindings.excludeUnlistedProperties(true);
        bindings.including(root.name);

        bindings.bind(String.class)
                .first((StringPath path, String value) ->
                        path.containsIgnoreCase(value));
    }
}
```

An explicitly selected customizer should state the full set of properties and semantics it maintains. Do not assume it is always a union of all repository rules with all endpoint rules; understand how customizer selection works in your version.

Even if an endpoint only opens `name`, the service must still add tenant scope, visibility status, and mandatory conditions. Customizer selection does not replace access policies.

If the project has a shared default mechanism such as `QuerydslBinderCustomizerDefaults` in a supported version, clearly determine its scope and relationship to specific rules. A global default change can affect multiple repositories; each API's public property rules should still be explicitly documented.

## 13. Filter Binding Does Not Control All Inputs

`QuerydslBindings` in this lesson processes query parameters used to build predicates. It does not define the entire JSON payload of a request body, replace write DTOs, or replace Bean Validation.

Other policies still need handling at the appropriate layer:

| Policy | Why it is needed separately |
|---|---|
| Sort allowlist | Filterable properties do not automatically form the list of sortable properties |
| Page size limit | The binder does not limit the number of returned records |
| Repeated value limit | An `in` rule can still receive too many values without a cap |
| Search string length | Contains with overly short or very long strings may violate the contract |
| Tenant and permissions | Must be tied to identity and business rules, not taken from free-form filters |
| Response schema | A valid predicate does not automatically create a stable page representation |

Do not accidentally expose nested paths. Traversing relationships or collections can affect join generation, selectivity, and query cost depending on the module.

Also do not infer that Querydsl rules apply to derived queries, Query by Example, or every repository fragment. Only the processing path using the corresponding web binding applies these rules; other query mechanisms have their own contracts.

## 14. Integration Verification Scenarios

| Scenario | What to observe |
|---|---|
| `name=Lan` | Uses contains-ignore-case per the string rule |
| `email=lan@example.com` | Email's specific rule is used instead of the general string rule |
| Two `status` values | A single membership condition, not two conflicting equalities |
| Two email values with first rule | Follows published cardinality, does not implicitly become OR |
| No filters | Tenant/non-deleted conditions are still applied by the service |
| `tenantId` sent by client | Does not override the user's resolved tenant |
| New property added to domain | Does not automatically become a filter when using an allowlist |
| Excluded filter | Follows published ignore or reject policy |
| `age=abc` | Type conversion error distinguished from invalid age range |
| Inverted age range | Does not silently drop the condition |
| Sort uses out-of-policy field | Controlled by the separate sort policy |
| Endpoint picks a dedicated customizer | Does not accidentally expose paths from another contract |
| Module lacks desired Querydsl support | Capability limitation detected rather than assuming an interface is enough |

When diagnosing, identify the root domain, discovered repository, selected customizer, allowed paths, and the predicate after combining server scope. Only then compare against the module's executed query.

Do not use receiving HTTP 200 and an empty list as proof that binding works. That result could come from an ignored filter, mishandled invalid enum, or conditions combined differently than intended.

## 15. Self-Check Exercises

### Scenario 1: Excluded tenantId from binding and assumed the query is tenant-safe

The service calls `repository.findAll(clientFilter, pageable)` directly.

**Analysis:** Excluding the path only prevents the client from creating a filter for it. The service must still add the tenant condition from a trusted identity to every tenant-scoped query.

### Scenario 2: General rule uses containsIgnoreCase, but email needs exact match

The development team plans to remove the general string rule to fix email.

**Analysis:** You can keep the type-based rule and add a path-specific rule for `root.email`. The specific rule expresses the distinction without losing name search behavior.

### Scenario 3: Client sends multiple statuses but the customizer uses first

The application expects a set of statuses, yet the rule uses only one value.

**Analysis:** Define a multi-value binding using `all(...)` and an appropriate expression, such as `in(values)`. Also publish the syntax and value-count limit.

### Scenario 4: Invalid filter skipped via Optional.empty

An inverted age range is converted into no age condition at all.

**Analysis:** The query may become broader than the user requested. Distinguish invalid input from omitted input and return an intentional error when the contract requires it.

### Scenario 5: Filters are allowlisted, yet sorting by an internal field still works

The endpoint uses a `Pageable` built by another resolver.

**Analysis:** Predicate binding and sort binding are two separate processing paths. A dedicated sort policy is needed instead of expecting the filter allowlist to cover all web parameters.

### Scenario 6: A new field is added to Customer and unexpectedly appears as a filter

The repository only denylisted a few legacy fields.

**Analysis:** A denylist does not control future properties. If a stable public contract is needed, use an allowlist and explicitly decide whenever opening a new path.

`QuerydslBinderCustomizer` is valuable when turning filter rules into a typed, well-scoped contract. Control the exposed path set, single/repeated value semantics, and condition combination—while keeping tenant isolation, access permissions, sorting, and query limits in dedicated policies tailored to your storage module.
