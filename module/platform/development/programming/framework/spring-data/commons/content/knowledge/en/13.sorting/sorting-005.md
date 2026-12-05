# Typed Sorting with TypedSort or TypedPropertyPath by Version

## Lesson Objectives

`Sort.by("lastName")` is concise, but the property name lives inside a string. If a getter is renamed or typed incorrectly, the Java compiler cannot directly detect the mismatch between that string and the domain. Typed sorting helps express properties using an API bound to the domain type and, in suitable APIs, via method references.

After this lesson, you will be able to:

- Build ordering with `Sort.TypedSort<T>` in API lines that support it.
- Combine multiple properties and directions while preserving priority order.
- Distinguish compile-time safety from actual store query capabilities.
- Recognize constraints caused by TypedSort's proxy-based getter recording mechanism.
- Choose the right API direction when a project uses `TypedSort` or a typed path API like `TypedPropertyPath` depending on version.

This lesson provides concrete Java examples with TypedSort. For TypedPropertyPath, use the exact path-creation entry point and Sort integration exposed by the actual dependency version; do not infer Java signatures from the class name alone.

## 1. Why string property names have limitations

Suppose the customer domain has the following properties:

```text
Customer
├── id: Long
├── tenantId: String
├── firstName: String
├── lastName: String
├── createdAt: Instant
├── active: boolean
└── address: Address
    └── city: String
```

An ordering using strings:

```java
Sort sort = Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("firstName"),
        Sort.Order.asc("id")
);
```

Java only knows that the arguments are strings. Values like `"lastNmae"` remain valid strings to the compiler, even though they are not valid properties.

An IDE may assist with refactoring or string checks in some contexts, but that is not a guarantee of the Java type system. If a getter name changes and the string is not updated, the error may only surface when the store parses or executes the query.

Typed sorting reduces part of that risk by linking the property selection expression to the domain. It still must produce a sort request that the storage module understands.

## 2. Choose the API based on the dependency in use

Do not mix examples from multiple documentation lines into the same snippet. The same goal of typed property selection may be expressed by different APIs across versions.

| Signal in the project's API | Approach to use |
| --- | --- |
| `Sort.sort(Class<T>)` and `Sort.TypedSort<T>` exist | Use TypedSort as shown in the lesson examples |
| Version provides `TypedPropertyPath` along with sort integration | Create a typed path and convert to Order/Sort using that version's exact API |
| Only property-name Sort overloads satisfy the current environment | Keep string-based Sort with centralized policy and proper mapping checks |
| Project already integrates a metamodel like Querydsl | Check that integration's sorting API and store support level |

A new class name in documentation does not mean every Spring Data application already has that class. Check the `spring-data-commons` version, store module, managed dependency BOM, and project Java level.

Being able to construct a typed path is also not enough: there must be a valid way to use that path in a sort request in that version. Do not convert a path using `toString()` and treat the debug string as a property-name contract.

### Distinguish two types of compatibility

- **API compatibility:** does the code use the exact classes, packages, overloads, and generics provided by the dependency?
- **Execution compatibility:** do the store and runtime environment support that path, query type, and sort construction mechanism?

You can pass the first kind and still fail at the second, such as when a getter exists but the property is unmapped.

## 3. Creating TypedSort from the domain type

In API lines providing TypedSort:

```java
import org.springframework.data.domain.Sort;

Sort.TypedSort<Customer> customer = Sort.sort(Customer.class);

Sort sort = customer.by(Customer::getLastName).ascending();
```

The example assumes `Customer` has the corresponding public JavaBean getter and the type can be recorded via TypedSort's proxy mechanism. Persistence mapping is configured separately per store.

Meaning:

1. `Sort.sort(Customer.class)` starts from the `Customer` domain type.
2. `by(Customer::getLastName)` selects the accessor of the property to sort.
3. `ascending()` creates an ascending ordering request.

With standard JavaBean getters, the expressed property is `lastName`. You do not need an actual Customer instance loaded from the database to write this expression.

### What method references help with

The compiler can catch several errors at the declaration site:

- The referenced getter does not exist.
- The method reference does not match the input type expected by the API.
- Renaming or deleting the getter makes the current expression invalid.

These guarantees are helpful during refactoring. However, the compiler does not verify that `lastName` is mapped to a column or field that the store can sort.

## 4. Multiple properties and different directions

Requirement:

```text
lastName ASC, firstName ASC, id ASC
```

Can be written as:

```java
Sort.TypedSort<Customer> customer = Sort.sort(Customer.class);

Sort byName = customer.by(Customer::getLastName).ascending()
        .and(customer.by(Customer::getFirstName).ascending())
        .and(customer.by(Customer::getId).ascending());
```

Another requirement:

```text
createdAt DESC, id DESC
```

```java
Sort newestFirst = customer.by(Customer::getCreatedAt).descending()
        .and(customer.by(Customer::getId).descending());
```

The accessor's return type does not dictate the direction. You still explicitly select `ascending()` or `descending()` according to the business requirement.

### Priority order remains left-to-right

In `byName`, `firstName` is evaluated only when `lastName` is equal; if both are equal, `id` distinguishes customers.

Method references do not change `Sort`'s multi-criteria principle. `.and()` still appends criteria after existing ones and does not automatically override by property name.

```java
Sort a = customer.by(Customer::getLastName).ascending();
Sort b = customer.by(Customer::getCreatedAt).descending();

Sort nameFirst = a.and(b);
Sort timeFirst = b.and(a);
```

These two orders have different priorities. Typed sorting does not make combination commutative.

### Keep the return value

```java
Sort sort = customer.by(Customer::getLastName).ascending();

sort = sort.and(customer.by(Customer::getId).ascending());
```

Ignoring the return value of `.and()` does not add criteria to the `sort` variable. Immutability of Sort values still applies when built from TypedSort.

## 5. Nested property paths

In TypedSort lines that support chaining accessor selection steps, you can express a nested path like:

```java
Sort.TypedSort<Customer> customer = Sort.sort(Customer.class);

Sort byCity = customer
        .by(Customer::getAddress)
        .by(Address::getCity)
        .ascending()
        .and(customer.by(Customer::getId).ascending());
```

The example assumes `Customer.getAddress()` returns `Address`, `Address.getCity()` returns `String`, and the required types are compatible with the API's recording mechanism.

A useful property is that each subsequent step is bound to the return type of the preceding step. If the address accessor changes to another type without `getCity`, the expression must be updated.

However, a path expressible in Java does not mean the backend supports it in every query:

- JPA may require relationship navigation and corresponding join rules.
- Document stores have their own nested-field navigation rules.
- Paths traversing collections can create different requirements from single-valued paths.
- Missing/null intermediate values can affect results and null ordering.

Do not automatically interpret a nested path as an inner join, outer join, or a specific null-placement policy just from the chain of method references.

If a version has different path-selection signatures, use that version's exact API. Do not mix a TypedSort accessor step with a TypedPropertyPath step without an explicit integration contract.

## 6. TypedSort's proxy mechanism and practical limitations

TypedSort uses a runtime proxy mechanism to record property invocations; in standard environments this mechanism can rely on class proxies such as CGLIB.

Method references in the example are used to record the accessor, not to read an actual value from an existing customer. This is why seeing the code compile is not enough to know that sort creation will succeed at runtime.

### 6.1. Types or methods incompatible with proxies

Final classes, records, and final methods can run into limitations with class-proxy mechanisms and block the corresponding invocations. Do not assume that a domain with valid Java accessors works with every TypedSort recording strategy.

For the TypedSort examples in this lesson, use domains/getters compatible with this mechanism and verify sort creation in the target execution environment. You should not strip `final` modifiers or redesign an entire domain model just to work around an issue that another sort construction approach solves cleanly.

### 6.2. Method references should only express accessors

Example to avoid:

```java
Sort sort = customer
        .by(c -> c.getLastName().toLowerCase())
        .ascending();
```

The expression above mixes property selection with string processing on a value that the recording mechanism may not provide as a real object. Nor does it automatically generate a `lower(lastName)` request in the database.

If you need case-insensitive comparison or a backend expression, use a mechanism supported by the store and an appropriate query contract. The fact that a Java lambda can perform a computation does not mean that computation is translated into query syntax.

### 6.3. Computed getters are not necessarily persistent properties

A getter like `getDisplayLabel()` might simply concatenate first and last names in Java. Referencing that getter may compile cleanly, but the store does not necessarily have a corresponding queryable property.

TypedSort does not automatically translate getter bodies into string concatenation, create computed columns, or determine indexes for those computed results.

### 6.4. AOT and native images

Runtime proxies can introduce additional constraints when applications use AOT or native images. Do not conclude that TypedSort always works or always fails across all native configurations; verify the exact API line, proxy mechanism, and build/run environment in use.

When choosing another API like TypedPropertyPath in versions that support it, evaluate that API's actual mechanism. Do not automatically apply all of TypedSort's proxy limitations to an API just because both perform typed property selection.

## 7. Approach when a version uses TypedPropertyPath

A typed path API such as TypedPropertyPath separates property selection into a path representation carrying type information. To use it for sorting, pay attention to the root type, the selected path, and how it converts into a directional criterion.

Conceptual flow:

```text
Domain type
    ↓ select property or chain path via supported API
Typed property path
    ↓ choose direction via the version's integration mechanism
Order or Sort
    ↓ combine criteria by priority
Sort request passed to repository
```

This is a description of the steps, not a set of Java factory names shared across all versions.

When applying a TypedPropertyPath example, clarify:

| Aspect | What to verify |
| --- | --- |
| Package and generics | Matches the artifact in use, not just the simple class name |
| Initialization | Actual factory/entry point published by that version |
| Property selection | Accessor, metamodel, or form supported by that API |
| Nested paths | How type information is preserved across steps |
| Sort integration | Appropriate overload/factory creating Order or Sort |
| Execution limits | Constraints defined by the API and store |

If your dependency does not yet include this API, keep a compatible TypedSort example or another Sort construction approach already supported by the project. Do not insert snippets with real-looking class names and guessed factories, because readers will not be able to compile them.

A general benefit of typed paths is centralizing property metadata for reuse. However, do not assume a valid path works for every query, projection, update, or sort operation. Each integration point may have its own support level.

## 8. The final return type still needs to be used with the right domain

An important detail in TypedSort is that the result passed to a repository is usually `Sort`, not a result type that still carries the `Customer` generic in the repository signature.

```java
Sort.TypedSort<Customer> customer = Sort.sort(Customer.class);
Sort customerSort = customer.by(Customer::getLastName).ascending();
```

Once you have a `Sort`, another repository method taking a `Sort` parameter can still accept that object at the Java type level. The compiler does not automatically know you are passing a Customer sort to a different domain.

Therefore, typed sorting protects better at construction time, but does not guarantee every downstream usage stays bound to the same domain.

A clean organizational pattern is centralizing sort factories in a domain-specific policy and exposing only the necessary business choices.

### Example policy with finite choices

```java
import java.util.Objects;

import org.springframework.data.domain.Sort;

enum CustomerOrder {
    NAME_ASC,
    NEWEST_FIRST
}

final class CustomerSorts {

    private CustomerSorts() {
    }

    static Sort forOrder(CustomerOrder order) {
        Objects.requireNonNull(order, "order");

        Sort.TypedSort<Customer> customer = Sort.sort(Customer.class);

        switch (order) {
            case NAME_ASC:
                return customer.by(Customer::getLastName).ascending()
                        .and(customer.by(Customer::getFirstName).ascending())
                        .and(customer.by(Customer::getId).ascending());

            case NEWEST_FIRST:
                return customer.by(Customer::getCreatedAt).descending()
                        .and(customer.by(Customer::getId).descending());

            default:
                throw new IllegalArgumentException(
                        "Unsupported sort option");
        }
    }
}
```

The policy gives callers an explicit set of choices, ties choice names to concrete orders, and keeps the secondary key in one place. Mapping an HTTP parameter to `CustomerOrder` still needs to happen at the API boundary.

If the domain or environment does not suit TypedSort, you can replace the implementation inside the policy with another supported Sort construction approach while keeping this option contract unchanged.

## 9. Using with repositories, pagination, and data scoping

Illustrative repository:

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.repository.Repository;

interface CustomerRepository extends Repository<Customer, Long> {

    List<Customer> findByTenantIdAndActiveTrue(
            String tenantId, Sort sort);

    Page<Customer> findByTenantIdAndActiveTrue(
            String tenantId, Pageable pageable);
}
```

Fetching a list:

```java
Sort sort = CustomerSorts.forOrder(CustomerOrder.NAME_ASC);

List<Customer> customers = repository.findByTenantIdAndActiveTrue(
        tenantId, sort);
```

Fetching a page:

```java
import org.springframework.data.domain.PageRequest;

Sort sort = CustomerSorts.forOrder(CustomerOrder.NEWEST_FIRST);
PageRequest pageable = PageRequest.of(0, 20, sort);

Page<Customer> page = repository.findByTenantIdAndActiveTrue(
        tenantId, pageable);
```

The example requires the store to support derived queries, Sort, and the corresponding return types. Domain mapping and connections are configured separately.

The secondary key `id` distinguishes customers with the same name or creation timestamp, provided id is unique within the result scope. It does not create a snapshot across multiple requests and does not prevent data from changing between page reads.

Tenant and status conditions come from the query method. Typed sorting does not replace authorization checks, automatically filter data, or determine which tenant a caller is allowed to access.

## 10. What the type system still does not guarantee

| What may be assisted at construction time | What must still be verified separately |
| --- | --- |
| Accessor exists on the Java type | Is the property mapped for the store? |
| Method reference matches the root type | Is Sort passed to the right repository downstream? |
| Navigation step matches return type | Does the backend support that nested path? |
| Refactoring getters exposes errors early | Do columns, fields, aliases, or declared queries still match? |
| Creating criteria from accessors | Do runtime proxies and native images work in the target environment? |
| Explicit direction selection | Do collation, null ordering, and performance meet requirements? |

Typed sorting also does not automatically create indexes. A valid order can still require an expensive sort if there is no suitable data access path. Evaluate filter conditions, selectivity, and criterion priority together on the backend.

Mapping changes may leave method references compiling cleanly while still altering how queries execute. For example, turning a property into a Java-only computed value requires revisiting the sort policy and corresponding queries.

## 11. How to verify the typed sorting contract

There are three areas to keep distinct:

1. **Compilation:** method references and API signatures match the dependency.
2. **Sort creation:** path recording works without hitting proxy or API restrictions.
3. **Query execution:** the store understands the properties and returns data in the right order.

A check in the first area does not replace the latter two.

You can inspect Sort metadata by iterating over its criteria:

```java
Sort sort = CustomerSorts.forOrder(CustomerOrder.NAME_ASC);

for (Sort.Order order : sort) {
    System.out.println(order.getProperty() + " " + order.getDirection());
}
```

With JavaBean getters as in the example, the expected order is:

```text
lastName ASC
firstName ASC
id ASC
```

For query behavior, test data should include customers sharing the same last name, sharing both last and first names, sharing the same creation timestamp, and sitting near page boundaries. When using nested paths, include data exercising the store's null/missing association policy.

If running native image or an AOT configuration different from a standard JVM environment, verify sort creation and usage in that exact environment.

## 12. Self-check exercises

### Exercise 1: Property refactoring

If `Customer::getLastName` is renamed while sort code is not updated, what is the advantage of TypedSort compared to the string `"lastName"`?

**Answer hint:** The old method reference becomes invalid and can surface the error at compile time. A string remains a valid Java argument even when it no longer matches the domain.

### Exercise 2: Computed getter

A getter `getFullName()` simply concatenates firstName and lastName in Java. Can you conclude TypedSort will translate the getter body into database string concatenation?

**Answer hint:** No. Selecting an accessor does not mean translating the getter body into a query expression. You need a property or sort mechanism supported by the store.

### Exercise 3: Final domain

A record has valid Java accessors. Is that enough to guarantee every TypedSort line's runtime proxy mechanism will work?

**Answer hint:** No. You must check the version's recording mechanism and proxy constraints. You may need a different path-selection API or a Sort policy compatible with the environment.

### Exercise 4: Sort used in the wrong place

After creating a `Sort` from Customer, does Java automatically prevent passing it into a repository of another domain that accepts a `Sort` parameter?

**Answer hint:** Not in standard Sort signatures. Because the final type is Sort, organize policies and usage by domain to avoid misuse.

### Exercise 5: Two API lines

Documentation for a newer version uses TypedPropertyPath, while the project's dependencies only have TypedSort. Should you guess TypedPropertyPath factories and add imports to try it?

**Answer hint:** No. Choose an API actually present in the dependency set, or perform a deliberate, compatible version upgrade. Do not mix signatures across documentation lines.

### Exercise 6: Secondary key

TypedSort selected `createdAt DESC`. Does that automatically guarantee order between two customers with the same timestamp?

**Answer hint:** No. You must add a sufficiently distinct secondary key per requirements, such as id within the scope where it is unique. Typed construction does not add criteria automatically.

## Key Takeaways

- Typed sorting binds property declarations to the domain, but the store still determines execution capability.
- With TypedSort, start from `Sort.sort(Domain.class)`, select accessors, and combine criteria in the right priority order.
- Runtime proxy mechanisms introduce constraints to check with final types, getters, AOT, and native images.
- TypedPropertyPath must be used according to the exact version's API and Sort integration point, not guessed signatures.
- Resulting Sort values, mappings, secondary keys, tenant scoping, and indexes still require explicit contracts just like string-based sorting.
