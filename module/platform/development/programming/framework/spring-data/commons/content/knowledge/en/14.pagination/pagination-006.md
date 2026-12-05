# map for Transforming Content While Preserving Pagination Metadata

A repository returns `Page<Customer>`, yet the API only wants to expose `CustomerDto`. If you take `page.getContent()` and convert it into a `List<CustomerDto>`, the application still has the data, but easily loses the page number, page size, total elements, and navigation metadata.

`Page.map` solves this need directly: it transforms each element in the page content to another type while preserving the pagination context of the source page. With `Slice`, the corresponding operation preserves the slice's metadata without inventing a total element count that was not present.

In the **Pagination** chapter of the `SPRING_DATA_COMMONS` module, this lesson guides using `map` to convert entities to DTOs or transform values, while clarifying its boundaries: `map` does not re-filter the entire dataset, does not recalculate totals, and does not re-execute queries.

## 1. A Page Consists of Content and Metadata

You can visualize a `Page<T>` as two parts traveling together:

```text
Page<T>
  content:
    element 1
    element 2
    ...
  metadata:
    page number
    page size
    number of elements on the current page
    total elements
    total pages
    Sort and Pageable
    previous/next page state
```

Commonly used APIs:

| API | Meaning |
| --- | --- |
| `getContent()` | List of elements in the current page |
| `getNumber()` | Page index, following the 0-based convention of the pagination API |
| `getSize()` | Page size represented in the object |
| `getNumberOfElements()` | Actual number of elements in the current page |
| `getTotalElements()` | Total number of elements per Page metadata |
| `getTotalPages()` | Total number of pages per Page metadata |
| `getPageable()` | Pagination request context |
| `getSort()` | Ordering requirement attached to the page |
| `hasNext()`, `hasPrevious()` | Navigation capabilities per metadata |

`getSize()` and `getNumberOfElements()` do not necessarily match. The last page can request size 10 yet contain only 5 elements.

`getTotalElements()` is also not the number of elements sitting inside the content list. A page of 10 elements may belong to a result set of thousands of elements.

## 2. The map Contract: Change Element Type, Preserve Page Structure

The core signature has the form:

```java
<U> Page<U> map(Function<? super T, ? extends U> converter);
```

Meaning of the types:

| Component | Role |
| --- | --- |
| `T` | Source element type |
| `U` | Element type after conversion |
| `converter` | Function taking a T and producing a U |
| `Page<U>` | Result page with transformed content |

Example:

```java
Page<CustomerDto> result = customers.map(customer ->
    new CustomerDto(customer.getId(), customer.getDisplayName())
);
```

With standard implementations like `PageImpl`, content is transformed in its existing order; one source element produces one result slot. Metadata is carried over to the result page according to the source page's context.

```mermaid
flowchart LR
    A["Page Customer"] --> B["map: Customer to CustomerDto"]
    B --> C["Page CustomerDto"]
    A --> D["Pageable, Sort, total, and navigation metadata"]
    D --> C
```

There is no store re-fetch operation inside `PageImpl`'s `map` itself. However, code inside the converter can trigger extra data access on its own; that aspect needs to be reviewed separately.

### 2.1. Keep the Return Value

`map` returns the result page. It does not change the type and replace the source variable's content in place:

```java
customers.map(CustomerMapper::toDto); // result is ignored
```

Usage must retain the returned value:

```java
Page<CustomerDto> result = customers.map(CustomerMapper::toDto);
```

This method reference snippet assumes `CustomerMapper.toDto(Customer)` returns a corresponding `CustomerDto`. The source page remains a `Page<Customer>`.

### 2.2. Not a Deep Clone

The converter decides the returned object. If it returns the same input reference, that element remains the same object even though it is placed inside the mapped result.

`map` does not automatically clone entities, detach entities, or deep-copy all associations. Creating a new DTO inside the converter is the application's mapping choice.

## 3. An Example Where Metadata Can Be Observed Without a Store

To focus on the Commons abstraction, this section uses plain Java records and `PageImpl`, without initializing a repository or database. These records are not assumed to be entities of any specific module.

```java
record CustomerValue(Long id, String displayName) {
}

record CustomerDto(Long id, String name) {
}
```

Creating the source page and transforming it, with Java 17:

```java
import java.util.List;
import java.util.stream.LongStream;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable request = PageRequest.of(
    1,
    10,
    Sort.by(Sort.Direction.ASC, "id")
);

List<CustomerValue> content = LongStream.rangeClosed(11, 20)
    .mapToObj(id -> new CustomerValue(id, "Customer " + id))
    .toList();

Page<CustomerValue> source = new PageImpl<>(content, request, 25);

Page<CustomerDto> mapped = source.map(value ->
    new CustomerDto(value.id(), value.displayName())
);
```

These are illustrative declarations and statements; when placing them in Java, put them inside an appropriate class/method structure. `PageImpl` stores and represents the provided data without querying or re-sorting `content` by `Sort` in the constructor.

### 3.1. Comparing Source and Target

| Information | `source` | `mapped` |
| --- | --- | --- |
| Element type | `CustomerValue` | `CustomerDto` |
| `getNumber()` | 1 | 1 |
| `getSize()` | 10 | 10 |
| `getNumberOfElements()` | 10 | 10 |
| `getTotalElements()` | 25 | 25 |
| `getTotalPages()` | 3 | 3 |
| Order | `id ASC` | `id ASC` |
| `hasPrevious()` | true | true |
| `hasNext()` | true | true |
| IDs in content | 11 through 20 | 11 through 20 |

Index 1 is the second page under 0-based counting. Data from the other two pages does not need to be loaded into `source` to perform this `map` operation.

### 3.2. Only Current Page Content Is Transformed

The converter is applied to the elements present in content. A total of 25 does not mean the converter runs for all 25 elements.

In the example, `source` has 10 elements, so the converter transforms 10 elements. `map` does not fetch the previous page, next page, or entire result set to convert to DTOs.

Total metadata is preserved from the source, not deduced from how many times the converter was invoked.

## 4. Using map in the Service Layer

Suppose the application has a store-mapped domain `Customer`, with accessors `getId()` and `getDisplayName()`. This is the application's domain, distinct from the plain Java record `CustomerValue` in the exercise above.

An illustrative repository:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

interface CustomerRepository extends Repository<Customer, Long> {

    Page<Customer> findByDisplayNameContaining(
        String term,
        Pageable pageable
    );
}
```

The example assumes the module supports the `Containing` derived query, `Page`, and corresponding pagination. Mapping and store configuration are handled separately.

Service transforming the result:

```java
final class CustomerService {

    private final CustomerRepository repository;

    CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    Page<CustomerDto> search(String term, Pageable pageable) {
        Page<Customer> page = repository.findByDisplayNameContaining(
            term,
            pageable
        );

        return page.map(customer -> new CustomerDto(
            customer.getId(),
            customer.getDisplayName()
        ));
    }
}
```

The calling layer receives `Page<CustomerDto>`, so it can still read total pages and navigation state while avoiding exposing entities as public data types.

### Converter Focused on Transforming One Element

A separate mapper can reuse logic:

```java
final class CustomerMapper {

    static CustomerDto toDto(Customer customer) {
        return new CustomerDto(
            customer.getId(),
            customer.getDisplayName()
        );
    }
}
```

Then the service only needs:

```java
return page.map(CustomerMapper::toDto);
```

If using a mapper generator, pick the single-element conversion method when calling `Page.map`. Do not turn `Page` into `List` just because the mapper also provides a collection-conversion method.

## 5. Why Not Just Map getContent and Construct a New Page?

### 5.1. Taking Only List Loses the Page Contract

```java
List<CustomerDto> items = page.getContent().stream()
    .map(CustomerMapper::toDto)
    .toList();
```

`items` contains only the elements of the current page. It does not carry `getTotalElements()`, `getTotalPages()`, or next-page information.

This can be the right result if the API intentionally only wants a `List`. If the API still needs metadata, using `Page.map` keeps it traveling with the content much more cleanly.

### 5.2. Content-Only Constructor Does Not Restore Original Metadata

An easy mistake:

```java
Page<CustomerDto> result = new PageImpl<>(items);
```

This constructor creates a `Page` from the passed list without knowing that list was the second page of a 25-element query. It cannot recover the `Pageable`, `Sort`, and total element count of the source page.

This approach fits when deliberately creating a `Page` from an entire list in an appropriate context; it is not a conversion that preserves metadata of an existing `Page`.

### 5.3. Passing Metadata Back Manually Works, but Is More Error-Prone

If content is genuinely mapped one-to-one, a manual approach is:

```java
Page<CustomerDto> result = new PageImpl<>(
    items,
    page.getPageable(),
    page.getTotalElements()
);
```

However, the author must personally ensure the list has the same element count, same ordering, and same result unit as the source. `page.map(...)` states the intent directly and avoids forgetting part of the metadata.

In addition, `PageImpl` has a mechanism to adjust total in certain last-page scenarios based on the supplied content and `Pageable`. Do not treat the constructor as a blind copier of all numbers regardless of how the list was altered.

## 6. One-to-One Relationship Is Required for Metadata to Remain Meaningful

### 6.1. map Is Not filter

If a query has 25 customers and each customer is converted into one DTO, total 25 still accurately describes the number of DTOs across the entire result set under the same conversion relation.

If only customers with an email are kept, the result set has changed. Filtering a single page's content alone cannot tell how many customers with an email exist on other pages.

Example that should not be used to represent a fully filtered result set:

```java
List<CustomerDto> filtered = page.getContent().stream()
    .filter(customer -> customer.getEmail() != null)
    .map(CustomerMapper::toDto)
    .toList();

return new PageImpl<>(
    filtered,
    page.getPageable(),
    page.getTotalElements()
);
```

Assuming the domain has `getEmail()`. The new list may be shorter than the source, while total still comes from the old query predicate or could even be adjusted by the constructor based on the last page's content. Neither replaces counting the entire filtered set.

If the email condition determines which elements belong to the result set, push that condition into the query or a data-retrieval mechanism with a matching total contract before pagination.

### 6.2. Returning null Does Not Remove an Element

```java
Page<CustomerDto> result = page.map(customer -> {
    if (customer.getEmail() == null) {
        return null;
    }
    return CustomerMapper.toDto(customer);
});
```

In `PageImpl`'s standard `map` behavior, `null` is not interpreted as a request to drop the element. A result slot can become `null`; the slot count does not shrink like a `filter` operation.

If DTOs must not be `null`, the mapper must adhere to that or reject non-conforming data. Do not use `null` as a secret signal to alter element counts.

### 6.3. map Is Not flatMap

If one source element is transformed into `List<U>`, the result can become:

```text
Page<List<U>>
```

It still has one outer element per source element. Metadata counts the outer elements, not the total number of `U` inside all lists.

Wanting to switch from an order page to a line-item page changes the pagination unit. Flattening the content of an order page does not produce a line-item page with accurate totals and page boundaries across the entire dataset.

Paginate the desired unit in the query or design another contract that explicitly represents the inner groups.

### 6.4. Grouping After Fetching a Page Also Changes the Unit

If customers on one page are grouped by city, the number of groups reflects only that page. Do not use the total customer count as the total city count, and do not treat each customer page as a page of city groups.

`map` is suitable when changing the representation of a single item. Filtering, multiplying, flattening, or grouping operations require revisiting count semantics and pagination strategy.

## 7. Preserving Order and Understanding Sort in Metadata

### 7.1. map Does Not Re-Run Sorting

The converter is applied in the existing content order in standard implementations. If the source has IDs `11, 12, 13`, creating DTOs does not reorder them into a different sequence.

If the mapper constructs a new display label, the result is not automatically re-sorted by that label. `Sort` still describes the ordering of the source query/page.

### 7.2. Renaming Fields in DTO Does Not Rename Sort Properties

Suppose the query sorts by domain property `displayName`, while the DTO exposes component `name`:

```java
record CustomerDto(Long id, String name) {
}
```

After `map`, `Sort` metadata may still contain `displayName`. `map` does not translate that name to `name` and does not know the API's public naming conventions.

If the response needs to expose public sort key names, map that metadata per a separate API contract. Do not assume query property names are always DTO property names.

### 7.3. Re-Sorting Only the Current Page Does Not Create Global Order

Fetching 10 elements of a page and then sorting the DTOs by name only reorders those 10 elements. It does not bring elements from other pages into the right position by name across the entire result set.

To paginate by a new criterion, that criterion must participate in creating the ordered result set before slicing, within what the store supports.

When formatting numbers or dates into display strings, distinguish the value used for sorting from the presentation string. `map` does not convert numeric ordering into lexicographical ordering of formatted strings.

## 8. Empty Pages Can Still Carry Meaningful Metadata

No special branch is needed just to skip mapping an empty page:

```java
return page.map(CustomerMapper::toDto);
```

If content is empty, there are no elements to transform. The source page's context still needs to be preserved.

### 8.1. Empty Content Does Not Always Mean Total Equals 0

Plain Java example:

```java
Page<CustomerValue> beyondEnd = new PageImpl<>(
    List.of(),
    PageRequest.of(5, 10, Sort.by("id")),
    25
);

Page<CustomerDto> mappedEmpty = beyondEnd.map(value ->
    new CustomerDto(value.id(), value.displayName())
);
```

The source describes a request at page index 5, beyond a result set totaling 25 elements with page size 10. Content is empty, yet total metadata remains 25.

In this `PageImpl` example, `map` preserves page index, page size, `Sort`, and source total. It does not pull the request back to page 0 or the valid last page.

### 8.2. Replacing with Page.empty Can Change the Contract

A branch like the following discards available information:

```java
if (page.isEmpty()) {
    return Page.empty();
}
```

Even `Page.empty(page.getPageable())` announces a page with total 0, failing to preserve the source total of 25 in the example above.

If you are only converting element types, simply map the source page. Only construct a new empty page when that is genuinely the data state and metadata the business logic intends to return.

## 9. Slice.map Preserves Slice Info Without Generating a Total

A repository can return `Slice` to support navigation without exposing total element count:

```java
Slice<Customer> findSliceByDisplayNameContaining(
    String term,
    Pageable pageable
);
```

This snippet uses `org.springframework.data.domain.Slice` and assumes the module supports the corresponding query. The `Slice` text in the method name is not what generates metadata; the return type and store infrastructure define the `Slice` contract.

Conversion:

```java
Slice<CustomerDto> result = slice.map(CustomerMapper::toDto);
```

The result preserves content in a one-to-one relation along with the pagination and navigation information the source `Slice` has, such as `hasNext()` in standard implementations.

| Source | Map result | Is there a total for the entire result set? |
| --- | --- | --- |
| `Page<T>` | `Page<U>` | Preserves the Page's existing total |
| `Slice<T>` | `Slice<U>` | Does not add a total |
| `List<T>` mapped to list | `List<U>` | No accompanying pagination metadata |

Do not coerce an arbitrary `Slice` into a `Page` to get a total. Nor should you use `slice.getNumberOfElements()` as `totalElements`, since it only counts elements in the current slice.

## 10. Converters Have Their Own Cost and Behavior

### 10.1. PageImpl map Transforms Content Eagerly When Called

In standard implementations, `map` creates the transformed content when the method is called. Do not read it as a `Stream.map` pipeline lacking a terminal operation and waiting for later evaluation.

If content has `n` elements, conversion iterates through those `n` elements. Actual cost also depends on what the converter does for each element, not directly on the total element count in metadata.

### 10.2. map Itself Does Not Re-Run Queries, but Getters Can Load Data

For example, a mapper reading only already-loaded IDs and names differs from a mapper reading a lazy association or calling another repository per element.

In JPA, accessing lazy data can trigger extra queries or fail if the required context is no longer valid. Other stores have their own loading mechanisms and lifecycles.

If the mapper performs a store or external service call per element, a 20-element page can generate many extra operations. Do not conclude "Page.map does not query" and ignore the code inside the converter.

The solution should fit the data the mapper actually uses: fetch sufficient data with an appropriate query, use projections when suitable, or batch-fetch extra data for the page's IDs and then map using already-loaded data. Choose based on the module and data access contract, not merely line count.

### 10.3. Mappers Should Avoid Mutating Source Entities

To produce a display DTO, compute values on the DTO instead of mutating the entity and returning it. Inside a persistence context managing entities, mutating the source can carry write semantics, not just presentation.

`Page.map` itself does not create a transaction boundary, does not roll back side effects, and does not turn operations inside the mapper into read-only operations.

### 10.4. Define a Policy When the Mapper Fails

If the converter throws an exception, `PageImpl`'s `map` call does not return a successful result `Page`. It does not skip the failing element and continue producing a page with missing items.

If business rules allow a DTO carrying a warning state, express that as a valid result item in a one-to-one relation. If business rules want to exclude the item, revisit the result set and metadata per the filtering principles described earlier.

Do not catch conversion errors and return `null` just to let the call finish; that creates a different element contract that callers may not be prepared to handle.

## 11. Page.map and Repository Projections Solve Two Different Stages

| Option | Primary stage | Purpose |
| --- | --- | --- |
| Repository returns entity then `Page.map` | After page content is available | Transform representation inside the application |
| Repository returns supported projection/DTO | During store query and mapping mechanism | Fetch and build an appropriate read shape |
| Projection followed by another map | After projection query | Convert to a public contract or custom format |

Converting `Page<Customer>` to `Page<CustomerDto>` via `map` does not automatically make the initial query read only the DTO's columns. Entities or other data may already have been loaded before the converter runs.

If the goal is to reduce data fetched from the store, check the module's projection and query capabilities. A projection must also be evaluated against the actual query; do not judge the entire loading behavior solely by the type name.

In the example, the domain has property `displayName` while the DTO has component `name`. `Page.map` explicitly expresses the mapping between the two names. If switching to a repository DTO projection, declare the corresponding mapping or query per module rather than assuming the store knows the renaming from the old converter.

`Page.map` remains useful after projection, for instance to unify multiple store result shapes into one application contract, provided one-to-one mapping and metadata semantics are preserved.

## 12. Building API Responses Without Accidentally Dropping Metadata

If the API wants a dedicated envelope, you can map content first and then convert `Page` into an explicit response:

```java
import java.util.List;

import org.springframework.data.domain.Page;

public record PageResponse<T>(
    List<T> items,
    int number,
    int size,
    int numberOfElements,
    long totalElements,
    int totalPages,
    boolean hasNext,
    boolean hasPrevious
) {
    public static <T> PageResponse<T> from(Page<T> page) {
        return new PageResponse<>(
            page.getContent(),
            page.getNumber(),
            page.getSize(),
            page.getNumberOfElements(),
            page.getTotalElements(),
            page.getTotalPages(),
            page.hasNext(),
            page.hasPrevious()
        );
    }
}
```

Usage:

```java
Page<CustomerDto> mapped = page.map(CustomerMapper::toDto);
PageResponse<CustomerDto> response = PageResponse.from(mapped);
```

The envelope above is an illustrative application contract, not a mandatory Commons type. An API can choose different fields, but should keep their meanings clear: `numberOfElements` counts current content, while `totalElements` describes the entire result set per source metadata.

If exposing `Sort`, revisit internal property names vs. public key names as discussed earlier. If wanting 1-based page numbers in the API, convert explicitly at the boundary; `map` does not change `Page`'s numbering convention.

This separation helps the API define its own JSON without accidentally returning just a `List` after losing pagination context.

## 13. Practice Scenarios for Verifying Behavior

The following scenarios are useful for clearly distinguishing content transformation from structural result changes:

| Scenario | What to verify |
| --- | --- |
| Middle page: index 1, size 10, total 25 | After map, still page 1, 10 items, total 25, and has next page |
| Last page: index 2, size 10, 5 items, total 25 | Item count stays 5; size stays 10; total stays 25 |
| Empty content on out-of-range page | Do not reset page index or total just because content is empty |
| Query with Sort by `displayName` | Mapping to DTO `name` does not rename Sort automatically |
| Mapper creates new DTO one-to-one | Element count and order match source |
| Mapper returns null | Not treated as a filter dropping items |
| Mapper throws exception | Does not return a successful Page with failing element skipped |
| Slice with `hasNext = true` | After map, preserves corresponding navigation state without adding a total |
| Mapper reads only preloaded data | Map does not re-run repository query/count |
| Mapper reads lazy data or calls another API | Observe cost and lifecycle of triggered accesses separately |

These are practice design scenarios, not results of a test suite executed in this lesson.

When comparing metadata, compare values and semantics rather than requiring source and target to be the same `Page` reference. Changing element type needs a matching result; container object identity is not the goal of the operation.

If implementing `Page` or `Slice` yourself, ensure the `map` implementation preserves the appropriate contract. Specific examples in this lesson rely on standard Commons implementations, especially `PageImpl`.

## 14. Diagnosing Unexpected Metadata After Transformation

| Symptom | What to check |
| --- | --- |
| Total elements equals current page item count | Was a List-only PageImpl constructor used |
| Page number lost or `hasNext` API gone | Was Page converted to List in an intermediate layer |
| Empty page suddenly becomes page 0, total 0 | Was source page replaced with `Page.empty()` |
| Fewer items yet total still from old query | Was filtering performed after fetching the page |
| Total adjusted when manually constructing PageImpl | Are content, Pageable, and total consistent, especially on the last page |
| DTO holds a list yet total is read as inner item count | Is the pagination unit confused between outer and inner elements |
| Sort metadata still has domain name | Map does not map public API key names |
| Many queries during map | Does converter read lazy fields or call store per element |
| Page mapped yet old variable still returns entity | Was map's return value kept and passed onward |

A targeted reading approach is to inspect the source page, mapper, and response construction point separately. Metadata can be lost in a step after `map`, such as an adapter taking only `getContent()`, even when `map` itself worked properly.

`map` also does not verify total against the latest store state. If the source was created from a content query and count at moments when data changed, `map` simply carries forward existing metadata; it does not create a snapshot or refresh the count.

## 15. Self-Check Comprehension

1. Why is `page.getContent().stream().map(...)` not enough to replace `Page.map` when the caller needs metadata?
2. In the example with total 25 and 10 items in content, how many items does the converter process?
3. Why does filtering after pagination leave the old total no longer accurately describing the new result set?
4. How does returning `null` in the converter differ from excluding elements via `filter`?
5. What units does a `Page<List<U>>` count?
6. Why does empty content not prove the total number of elements must be 0?
7. When a DTO renames a property, what happens to the property name in the source `Sort`?
8. Does `Page.map` reduce data already fetched from the store or automatically eliminate N+1 in the mapper?
9. What does `Slice.map` preserve, and what information does it not create on its own?

Use `map` when one source item becomes one result item and the paginated set retains the same meaning. Keeping `Page` or `Slice` through the transformation step keeps content and metadata traveling together; changes to filters, result units, or global ordering must be designed at the appropriate stage before slicing pages.
