# QuerydslPredicateArgumentResolver and @QuerydslPredicate

## 1. Objectives and Scope

In the **Web Filters and Payloads** chapter of the **Spring Data Commons** module, Querydsl web support enables converting HTTP query parameters into a structured predicate. Controllers can accept the predicate and pass it to the application layer instead of manually parsing each parameter string.

The two central components are:

~~~java
org.springframework.data.web.querydsl.QuerydslPredicateArgumentResolver
org.springframework.data.querydsl.binding.QuerydslPredicate
~~~

The resolver participates in the Spring MVC infrastructure. The annotation helps specify the domain root and binding rules for the predicate parameter.

After this lesson, you should be able to:

- Properly distinguish Querydsl's predicate and Spring Data's annotation.
- Understand default binding rules for single values, multiple values, and multiple properties.
- Explicitly declare the domain root when the response uses a DTO.
- Restrict filterable properties using QuerydslBindings.
- Combine client predicates with server-determined access scopes.
- Distinguish Querydsl filters from pagination, sorting, and JSON body binding.
- Verify the actual executed queries rather than relying solely on the expression string.

The examples use **Spring MVC, Spring Data JPA, and Querydsl**, with Java 17 or higher and a compatible JPA configuration using the Jakarta namespace. The web binding portion belongs to Spring Data Commons; the ability to execute predicates still depends on the backing store module.

Do not assume that every repository of every store can execute Querydsl simply because the interface or annotation is present in the dependencies.

## 2. From Request to Query

A request to search for books:

~~~http
GET /books?title=Spring&category=BOOKS&active=true&page=0&size=20
~~~

can follow this flow:

~~~text
Query parameters
        |
        v
QuerydslPredicateArgumentResolver
        |
        +-- Determine root Book and QBook
        +-- Apply QuerydslBindings
        +-- Convert string values to property types
        +-- Build Querydsl Predicate
        |
        v
Controller receives Predicate + Pageable
        |
        v
Service combines mandatory data scope
        |
        v
Repository executes predicate according to store support
~~~

`page`, `size`, and `sort` are handled by the corresponding pagination/sorting mechanism. They do not automatically turn into business conditions inside the Querydsl predicate.

The resolver builds conditions. It does not automatically call `findAll`, enforce user permissions, or choose the response DTO.

## 3. Prerequisites

### 3.1. Querydsl and Q-types

The domain type needs a corresponding Querydsl path, typically a Q-type generated during compilation:

~~~text
Book -> QBook
~~~

Examples of type-safe expressions:

~~~java
QBook.book.title.eq("Spring");
QBook.book.price.goe(new BigDecimal("100.00"));
~~~

The Q-type enables referencing property names and value types in Java. It does not imply that every expression is accepted over HTTP.

The application needs annotation processing configured along with Querydsl dependencies compatible with the Spring Data version, JPA, and namespace in use. With Jakarta JPA, do not mechanically mix code-generation components intended for the javax namespace into the configuration.

If QBook has not been generated or is not included in the required source set, the error lies in the Querydsl infrastructure before query parameters even come into play.

### 3.2. Spring Data Web Support

The application must register Spring Data Web integration and have the required Querydsl components on the classpath. In an appropriate configuration, Spring Data Web can register the corresponding resolver.

A manually configured application can use:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

@Configuration(proxyBeanMethods = false)
@EnableSpringDataWebSupport
class DataWebConfiguration {
}
~~~

When Spring Boot auto-configures this infrastructure, understand the existing configuration before adding manual annotations. The goal is to confirm that the resolver is actually registered in MVC, not to stack multiple configuration mechanisms.

The examples in this lesson use MVC. Do not assume that registering an MVC resolver will resolve parameters in WebFlux.

### 3.3. Repository Executing Querydsl

In the JPA example:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.querydsl.QuerydslPredicateExecutor;

public interface BookRepository
        extends JpaRepository<Book, Long>,
                QuerydslPredicateExecutor<Book> {
}
~~~

`QuerydslPredicateExecutor` provides the predicate querying contract. The corresponding store and repository factory must have a supporting implementation.

`QuerydslPredicateArgumentResolver` does not create an executor implementation for a store that does not support it.

## 4. Controller Signature and Correct Imports

~~~java
import com.querydsl.core.types.Predicate;

import org.springframework.data.domain.Pageable;
import org.springframework.data.querydsl.binding.QuerydslPredicate;
import org.springframework.data.web.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class BookSearchController {

    private final BookSearchService service;

    public BookSearchController(BookSearchService service) {
        this.service = service;
    }

    @GetMapping("/books")
    public PagedModel<BookView> search(
            @QuerydslPredicate(root = Book.class) Predicate predicate,
            Pageable pageable) {

        return new PagedModel<>(
                service.search(predicate, pageable));
    }
}
~~~

`PagedModel` in the snippet is the page DTO from Spring Data Web, not PagedModel from Spring HATEOAS. The example requires a Spring Data version that supports this class; projects with a different response contract can swap the representation class without changing the meaning of the predicate.

Three easily confused imports:

| Name | Correct import in the example | Do not replace with |
| --- | --- | --- |
| Predicate | `com.querydsl.core.types.Predicate` | `java.util.function.Predicate` |
| QuerydslPredicate | `org.springframework.data.querydsl.binding.QuerydslPredicate` | A JPA annotation or validation annotation |
| Pageable | `org.springframework.data.domain.Pageable` | A custom query DTO with the same name |

A Querydsl Predicate is a query expression, not a Java function that takes an object and returns a boolean.

### 4.1. Why Declare root = Book.class?

The predicate must be constructed against the domain that contains the paths used for querying.

The controller above returns `PagedModel<BookView>`. Relying on type inference from the response signature may result in a root that is not the domain to be queried, or one that cannot be inferred as intended.

Declaring:

~~~java
@QuerydslPredicate(root = Book.class)
~~~

explicitly states that the filter parameters are interpreted against `Book`, not against the BookView DTO.

The root is not an SQL table name and is not an arbitrary expression from the client.

## 5. Default Binding Rules to Understand Before Customizing

With default bindings and allowed properties:

| Property and input | Typical semantics |
| --- | --- |
| Scalar property, single value | Equality comparison |
| Scalar property, multiple values | Membership in value set, equivalent to in |
| Collection property, single value | Condition that collection contains the value |
| Multiple distinct properties | Combines conditions with AND |

Example:

~~~http
GET /books?category=BOOKS&active=true
~~~

has semantics close to:

~~~text
category = 'BOOKS' AND active = true
~~~

Whereas:

~~~http
GET /books?category=BOOKS&category=COURSE
~~~

with a scalar `category` and default binding has semantics close to:

~~~text
category IN ('BOOKS', 'COURSE')
~~~

That does not mean every repeated property produces the same operation. Custom bindings can change the rule.

### 5.1. Default String Binding Is Not Automatically containsIgnoreCase

Without a custom binding, you should not assume:

~~~http
GET /books?title=Spring
~~~

will find every title containing the word Spring, case-insensitively.

The default binding for a scalar is typically equality. If you want contains, prefix, or another rule, you need to declare it explicitly.

### 5.2. No Arbitrary Condition Language from the Annotation Alone

The request:

~~~http
GET /books?price.goe=100
~~~

does not automatically become a contract for "price greater than or equal to 100" simply because Querydsl has a `goe` method.

Property names, aliases, and value interpretation must be supported by the bindings. The annotation does not provide a general-purpose query language with arbitrary ORs, parentheses, operators, and nested expressions.

When complex search is needed, a filter DTO or a dedicated query contract may be easier to control.

## 6. Illustrative Model for the JPA Example

Required fields:

~~~java
import java.math.BigDecimal;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
public class Book {

    @Id
    @GeneratedValue
    private Long id;

    private Long tenantId;
    private String title;
    private String category;
    private boolean active;
    private BigDecimal price;

    protected Book() {
    }

    public Book(
            Long tenantId,
            String title,
            String category,
            boolean active,
            BigDecimal price) {

        this.tenantId = tenantId;
        this.title = title;
        this.category = category;
        this.active = active;
        this.price = price;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public String getCategory() {
        return category;
    }

    public boolean isActive() {
        return active;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
~~~

QBook is generated from the corresponding model. The example does not cover migrations or schema constraint policies of a specific database.

Public DTO:

~~~java
import java.math.BigDecimal;

public record BookView(
        Long id,
        String title,
        String category,
        boolean active,
        BigDecimal price) {
}
~~~

The DTO does not need to expose tenantId just because the entity has that property.

Each public type in the examples requires its own Java file in real implementation. The snippets are educational content in this lesson, not a requirement to create additional files while writing this Markdown.

## 7. Restricting Properties and Customizing Bindings on the Repository

A repository can provide a customizer:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.querydsl.QuerydslPredicateExecutor;
import org.springframework.data.querydsl.binding.QuerydslBinderCustomizer;
import org.springframework.data.querydsl.binding.QuerydslBindings;

public interface BookRepository
        extends JpaRepository<Book, Long>,
                QuerydslPredicateExecutor<Book>,
                QuerydslBinderCustomizer<QBook> {

    @Override
    default void customize(
            QuerydslBindings bindings, QBook root) {

        bindings.excludeUnlistedProperties(true);
        bindings.including(
                root.title,
                root.category,
                root.active,
                root.price);

        bindings.bind(root.title)
                .first((path, value) ->
                        path.containsIgnoreCase(value));
    }
}
~~~

This is the complete repository declaration replacing the simplified version from the earlier section.

### 7.1. What Does the Allowlist Do?

Only four properties are included in the filter contract:

~~~text
title
category
active
price
~~~

`tenantId` and `id` are not in the list of properties allowed to construct predicates from query parameters in this example.

An allowlist prevents the endpoint from automatically exposing every accessible property on the model. When a new field is added to the entity, that field does not automatically become a public filter under this policy.

However, an allowlist does not automatically return HTTP 400 for every unbound parameter. Unrecognized or excluded parameters may simply contribute no condition to the predicate.

Therefore:

~~~http
GET /books?tenantId=999
~~~

is not treated as a mechanism to request data for tenant 999. Still, excluding it from binding is not sufficient on its own to guarantee that data is restricted to the user's tenant. The service still needs its own mandatory scoping.

### 7.2. Binding title Changes Request Semantics

After the customizer:

~~~http
GET /books?title=spring
~~~

means searching for titles containing the substring according to Querydsl's containsIgnoreCase rule and the store's corresponding execution capability.

Do not equate this with a natural-language search policy or Vietnamese diacritic-insensitive matching. Database collation and string comparison capabilities still affect actual results.

### 7.3. first Is Not Validation for "Sent Only Once"

The code:

~~~java
bindings.bind(root.title).first(...);
~~~

specifies that the binding uses the first value for that path.

If the client sends title multiple times, do not assume the system will automatically return HTTP 400:

~~~http
GET /books?title=Spring&title=Kotlin
~~~

If the contract must reject repeated title parameters, you must validate the value count at the request boundary using an appropriate mechanism. Do not rely on the name `first` to implicitly promise "all values are combined".

Conversely, `category` has no custom binding, so a multi-valued scalar can still follow the default in rule.

### 7.4. Single-Value Binding vs. Multi-Value Binding

`first` is convenient when the policy only uses a single value.

`all` lets you process a collection of values and return a custom predicate, typically via `Optional<Predicate>`. This is the extension point when a clear multi-value contract is required.

Do not write a price range binding and assume any two values are always valid min and max bounds. You need to decide the allowed count, ordering, missing endpoints, and the condition that min does not exceed max.

For APIs with many such rules, an explicit filter DTO can make validation easier than stuffing all logic into bindings.

## 8. Specifying a Dedicated Customizer at the Endpoint

If multiple endpoints query the same domain with different filter contracts, you can specify the customizer class via the annotation:

~~~java
@QuerydslPredicate(
        root = Book.class,
        bindings = PublicBookBindings.class)
Predicate predicate
~~~

Example of a policy allowing only title and category:

~~~java
import org.springframework.data.querydsl.binding.QuerydslBinderCustomizer;
import org.springframework.data.querydsl.binding.QuerydslBindings;

public class PublicBookBindings
        implements QuerydslBinderCustomizer<QBook> {

    @Override
    public void customize(
            QuerydslBindings bindings, QBook root) {

        bindings.excludeUnlistedProperties(true);
        bindings.including(root.title, root.category);

        bindings.bind(root.title)
                .first((path, value) ->
                        path.containsIgnoreCase(value));
    }
}
~~~

The application must allow the binding infrastructure to instantiate or obtain the customizer under the active configuration mechanism. The example class has no dependencies and has a default constructor.

Choose clearly where policies are defined. When specifying an explicit customizer, do not assume repository and endpoint customizers will automatically merge as expected.

If you want to reuse a base policy, organize that reuse in code and verify the resulting bindings rather than relying on an unverified configuration order.

## 9. Client Predicates Must Be Combined with Mandatory Server Conditions

Suppose a user may only view data for the current tenant.

An abstraction retrieving the tenant from the authenticated context:

~~~java
public interface CurrentTenant {
    long requiredTenantId();
}
~~~

The implementation must obtain the scope from the application's authentication/authorization mechanism, and never treat a tenantId query parameter as proof of access rights.

Service:

~~~java
import com.querydsl.core.BooleanBuilder;
import com.querydsl.core.types.Predicate;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BookSearchService {

    private final BookRepository books;
    private final CurrentTenant currentTenant;

    public BookSearchService(
            BookRepository books,
            CurrentTenant currentTenant) {

        this.books = books;
        this.currentTenant = currentTenant;
    }

    @Transactional(readOnly = true)
    public Page<BookView> search(
            Predicate clientPredicate,
            Pageable pageable) {

        long tenantId = currentTenant.requiredTenantId();

        BooleanBuilder scoped = new BooleanBuilder(
                QBook.book.tenantId.eq(tenantId));

        if (clientPredicate != null) {
            scoped.and(clientPredicate);
        }

        return books.findAll(scoped, pageable)
                .map(book -> new BookView(
                        book.getId(),
                        book.getTitle(),
                        book.getCategory(),
                        book.isActive(),
                        book.getPrice()));
    }
}
~~~

The resulting semantics are:

~~~text
tenantId = current tenant
AND
allowed client filters
~~~

Do not use OR to combine the tenant condition with the client predicate:

~~~text
tenantId = current tenant OR title contains 'Spring'
~~~

That expression could retrieve books outside the tenant simply because the title matches.

The service example focuses on combining scope and mapping to a DTO. The application still needs appropriate Pageable/Sort policies before executing the query.

### 9.1. Requests Without Filters

A request with no bound conditions may produce an empty predicate. Depending on the call path, the code may also receive a value with no effective conditions.

Do not treat an "empty predicate" as implying that the user has been denied access. If you pass an empty predicate directly to a query without mandatory conditions, it can be equivalent to querying the dataset unfiltered.

The example service always starts with the tenant condition. When there are no client filters, the scope remains:

~~~text
tenantId = current tenant
~~~

### 9.2. Filter Allowlist Does Not Restrict Sort

Properties added to QuerydslBindings control the predicate. They do not simultaneously create an allowlist for:

~~~http
GET /books?sort=tenantId,asc
~~~

Sort goes through a different mechanism. If sorting is only allowed by title, price, and id, you must validate Sort against that policy before querying.

Similarly, you need to cap page size, consider offset depth, and establish an appropriate deterministic tie-breaker order. The QuerydslPredicate annotation does not enforce these policies automatically.

## 10. Type Conversion, Invalid Input, and Unbound Parameters

### 10.1. Property-Based Type Conversion

For a boolean property active and BigDecimal property price:

~~~http
GET /books?active=true&price=120.00
~~~

the resolver and corresponding conversion infrastructure produce values matching the property types before binding.

Not every string value is valid:

~~~http
GET /books?price=not-a-number
~~~

The application needs a policy for turning conversion errors into an appropriate client response, typically HTTP 400 with a consistent format.

Do not assume that a `@RestControllerAdvice` catching only one common `@RequestParam` exception type will catch all errors originating from Querydsl binding. You must verify the actual exception types thrown along the resolver path and active configuration.

Do not catch all Exceptions and return an empty list; doing so masks query failures, connection errors, and programming bugs as "no results".

### 10.2. Empty Does Not Mean IS NULL

~~~http
GET /books?title=
~~~

does not automatically establish a contract for finding NULL titles.

Similarly, omitting title usually expresses "do not apply a title filter", not "title must be NULL".

If the API needs to filter NULL, blank, or missing with distinct semantics, design explicit parameters and bindings and test each case.

### 10.3. Business Validation Does Not Happen Automatically

Converting price to BigDecimal does not automatically validate that price is non-negative. QuerydslPredicate also does not automatically ensure a category belongs to an application-allowed set.

Distinguish between:

| Check type | Example |
| --- | --- |
| Syntax/type conversion | Can price be converted to BigDecimal |
| Input domain | Is price negative |
| Query contract | Is title allowed to repeat |
| Data scope | Which tenant can the user view |
| Store capability | Can the module execute the predicate |

If the contract becomes complex, having the controller accept a search DTO and letting the service proactively build the predicate may be more suitable.

### 10.4. Unknown Parameters Can Widen Requests Beyond Client Expectations

For example, if the client makes a typo:

~~~http
GET /books?catgory=BOOKS
~~~

If this name is not bound and there is no mechanism rejecting unknown parameters, the query may run without the category filter.

An allowlist protects which properties are permitted for use, but it is not a validator for the entire query string.

If the API requires a strict contract, validate allowed query parameter names while keeping page/size/sort and valid business parameters in the corresponding allowed list.

## 11. Sample Results for Semantic Verification

Suppose the test data is:

| Id | Tenant | Title | Category | Active | Price |
| --- | --- | --- | --- | --- | --- |
| 1 | A | Spring Data Basics | BOOKS | true | 120.00 |
| 2 | A | Spring MVC in Practice | BOOKS | true | 90.00 |
| 3 | A | Advanced Spring Data | COURSE | false | 120.00 |
| 4 | B | Spring Data Basics | BOOKS | true | 120.00 |

The current user belongs to tenant A, and the title binding uses containsIgnoreCase as in the example.

| Query | Expected results under filters and scope |
| --- | --- |
| No filters | Id 1, 2, 3 |
| `title=Spring&category=BOOKS&active=true` | Id 1, 2 |
| `title=Spring&category=BOOKS&active=true&price=120.00` | Id 1 |
| `category=BOOKS&category=COURSE` | Id 1, 2, 3 |
| `active=false` | Id 3 |
| `title=non-existent` | No results |
| `tenantId=B` | Must not expand scope to tenant B |

In the last row, tenantId is excluded from binding in the example policy. Do not claim the request automatically returns 400; without strict parameter validation, the query scope must still be constrained by the server to tenant A.

The id order in the table represents the expected result set, not a guarantee of query ordering. To assert an ordered list, a deterministic Sort is required.

## 12. Layer-by-Layer Verification

### 12.1. Binding Verification

Verify that:

- The chosen root is Book.
- Title uses containsIgnoreCase.
- Repeated category follows the published multi-value rule.
- TenantId cannot be bound by the client.
- Endpoints with a dedicated customizer expose only their own properties.
- Invalid input values are not silently turned into an overly broad query outside the contract.

Do not use `predicate.toString()` alone as sufficient proof of the executed query. The expression string does not verify mapping, collation, or store capabilities.

### 12.2. MVC Verification

An illustrative request:

~~~java
mockMvc.perform(get("/books")
        .param("title", "Spring")
        .param("category", "BOOKS")
        .param("active", "true")
        .param("page", "0")
        .param("size", "20"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.content").isArray());
~~~

The snippet assumes MockMvc, service, and test imports are already configured. Asserting only the content array is not sufficient to prove the predicate is correct.

You need an MVC configuration that actually includes the Querydsl resolver and binding factory. A standalone test missing the resolver does not represent the application's request path.

With a mocked service, you can verify the predicate and Pageable passed down. However, mocks do not prove that the repository executes the predicate correctly against the database.

### 12.3. Store Integration Verification

Use a fixture like the table above and execute requests or invoke the appropriate query path to verify the set of ids:

- User A never receives id 4 across all filter variations.
- No filters still enforces tenant A.
- Multiple properties are combined with AND.
- Multiple categories work according to the contract.
- Both the total count and Page content match the scoped predicate.
- The DTO does not expose out-of-contract fields.

Also verify invalid syntax, repeated parameters, and ignored parameters according to the API policy. Do not treat an HTTP 200 as proof that all parameters were applied.

## 13. Common Pitfalls

| Symptom | Cause to check | Remediation |
| --- | --- | --- |
| Predicate is not resolved | Missing web or Querydsl integration | Check resolver in MVC configuration |
| QBook not found | Q-type not generated/included in build | Fix project code generation configuration |
| Desired root is not inferred | Response signature uses DTO or wrapper type | Explicitly declare root |
| Predicate has wrong type | Imported java.util.function.Predicate | Use Querydsl's Predicate |
| Title only matches exact full string | Using default equality binding | Declare contains/prefix per contract |
| Repeated title does not produce OR | Customizer uses first | Document or change multi-value rule |
| Query includes unexpected fields | Properties not restricted | Use allowlist |
| Typo in query still returns 200 | Unbound parameters are ignored | Add strict parameter validation if needed |
| Sort still allows properties outside allowlist | Confusing QuerydslBindings with Sort policy | Validate Sort independently |
| Unfiltered request exposes all data | Empty predicate used without scoping | Combine mandatory condition on the server |
| Client can switch tenant scope | Treating query parameter as access permission | Derive scope from authenticated context |
| Module cannot execute predicate | Inferring store capability from Commons API | Choose an executor/template supported by the store |

## 14. Hands-on Exercise

1. Create the book domain and ensure the Q-type is generated in a compatible project setup.
2. Declare a Querydsl repository for a module that supports execution.
3. Create an endpoint accepting `@QuerydslPredicate(root = Book.class) Predicate` together with Pageable.
4. Allow filtering only by title, category, active, and price.
5. Change title to containsIgnoreCase and clearly document how repeated title parameters are handled.
6. Combine the tenant condition in the service using AND before querying.
7. Test requests with no filters, multi-property filters, and multi-valued category.
8. Distinguish unbound parameters, type conversion errors, and business validation errors.
9. Restrict Sort and page size using separate policies.
10. Explain when to switch to a filter DTO proactively handled by the application.

The exercise is complete when you can demonstrate that **requests produce predicates matching the published bindings**, **clients can only use allowed properties**, and **every query preserves the server-determined data scope**.
