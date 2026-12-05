# Nullability of Collection or Array Elements

## 1. A Non-Null Container Is Not Enough to Safely Use Every Element

A repository returning a non-null list lets callers iterate without checking the container first. However, that alone does not answer the following questions:

- Is the list permitted to contain null elements?
- If each element is an entity or DTO, which inner properties are allowed to be null?
- If the result is an array, has every slot been populated with a value?
- Do the annotations used only describe types, or is there also a corresponding runtime checking mechanism?

In Spring Data Commons, multi-element result contracts are shared across modules, while mapping and execution capabilities belong to the specific data store. Therefore, separate the container contract from the element contract and inspect how queries produce those elements.

This lesson uses Java as its primary language. JPA examples have their scope stated explicitly; JSpecify examples apply only when the project already uses a compatible annotation library and analysis tool. Do not assume all Spring Data versions use the exact same nullability mechanism.

## 2. Three Layers of Nullability to Distinguish

Consider a variable `customers` representing a list of customers:

```text
customers                    -> container
customers.get(0)             -> element
customers.get(0).getPhone()  -> property of element
```

There are at least three independent contracts:

| Layer | Question | Example violation or missing state |
| --- | --- | --- |
| Container | Can the list or array itself be null? | `customers == null` |
| Element | Can each slot contain null? | `customers.get(0) == null` |
| Property | Which data can an object lack? | Customer exists, yet `getPhone() == null` |

For example, a list with one customer missing a phone number differs from a list containing one null element:

```text
[ Customer(id=2, phone=null) ]

[ null ]
```

In the first line, there is still a customer object and an identifier to process. In the second line, there is no object at that position on which to call methods.

A contract of “non-null list, non-null Customers” can still permit null phones. Conversely, a non-null phone constraint in the schema does not prove that an array created by application code has no empty slots.

### 2.1. Empty Differs from Containing Null

```java
List<String> noRows = Collections.emptyList();
List<String> oneNullValue = Collections.singletonList(null);
```

This snippet uses `java.util.List` and `java.util.Collections`:

- `noRows.size()` equals 0.
- `oneNullValue.size()` equals 1.
- `oneNullValue.isEmpty()` is false.
- Calling methods on `oneNullValue.get(0)` hits a null value.

The notation `[null]` in this lesson represents a container holding one null element. Do not use `List.of(null)` to build this data, because the `List.of` factory rejects null elements.

## 3. Standard Java Types Do Not Fully Describe Nullability Contracts

Looking only at signatures without nullability rules attached:

```java
List<Customer> findCustomers();
Customer[] findCustomerArray();
```

Standard Java does not forbid a method from returning a null container or containing nulls inside. Additional guarantees must come from framework contracts, compatible annotations and tooling, or checks implemented by the application.

The same applies to parameters:

```java
void handleCustomers(List<Customer> customers);
```

You need to know both conditions: whether `customers` can be null and whether `customers` can contain null elements. If you only check `customers != null`, the following loop can still fail:

```java
for (Customer customer : customers) {
    processEmail(customer.getEmail());
}
```

It may fail because `customer` is null, or because a downstream processing method rejects a null email. The two causes belong to two different contract layers.

### 3.1. Element Type Declarations Are Not Automatic Runtime Checks

Java generics do not scan lists automatically to verify every value obeys a nullability policy. Annotations describing elements likewise do not create a validation loop merely by being present.

Do not infer that a repository proxy recursively validates every element, every field, and every nesting level. Determine the actual checking mechanism of the version, tooling, or adapter in use.

## 4. Two Annotation Groups Have Different Scopes

### 4.1. Annotations at the Method or Parameter Declaration Level

Projects using declaration-style Spring nullability, such as `@NonNullApi` and related annotations from that generation, can describe defaults for parameters and return values.

In this model, stating “the return value is non-null” does not automatically mean “every collection element, nested entry, or array slot is non-null”. Check the scope supported by the exact annotation and tool version.

In particular, do not place an annotation named `Nullable` everywhere and assume syntax and meaning are identical across libraries. Some annotations are designed for declarations and some for type uses; allowed positions and tool interpretations can differ.

### 4.2. Type-Use Annotations Express Generic Elements

An explicit illustration uses JSpecify. The example below assumes the JSpecify dependency and an analysis tool that understands `@NullMarked`/`@Nullable`:

```java
import java.util.List;
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
public interface CustomerResultShapes {
    List<Customer> nonNullListWithNonNullElements();

    List<@Nullable Customer> nonNullListWithNullableElements();

    @Nullable List<Customer> nullableListWithNonNullElements();

    @Nullable List<@Nullable Customer> nullableListWithNullableElements();
}
```

This interface illustrates type shapes, not a recommendation to create repository queries from these method names.

Within the example's null-marked scope:

| Type | Container | Elements |
| --- | --- | --- |
| `List<Customer>` | Non-null | Non-null |
| `List<@Nullable Customer>` | Non-null | May be null |
| `@Nullable List<Customer>` | May be null | Non-null when container exists |
| `@Nullable List<@Nullable Customer>` | May be null | May be null |

These types say nothing about the nullability of `Customer.phone`; that property has its own contract inside the Customer class.

This example explains the expressiveness of type-use annotations. It does not claim every module's query methods have corresponding runtime validation, nor does it require changing the annotation set already used in your project.

### 4.3. Having Annotations Still Requires an Appropriate Verification Path

Separate three mechanisms:

1. A static analysis tool detects using a potentially null element without handling it.
2. The framework checks parameters or return values at runtime under the contract it supports.
3. The application or a configured validator checks collection contents at a specific boundary.

Do not infer that the third mechanism exists automatically just because the first is declared. Nor should you treat a query running successfully as proof that annotations were analyzed by the compiler or IDE.

## 5. For Arrays, Type-Use Annotation Placement Matters

### 5.1. The Element and the Array Itself Are Two Related Types

Under the same JSpecify and `@NullMarked` assumptions, you can express:

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
public interface CustomerArrayShapes {
    Customer[] nonNullArrayWithNonNullElements();

    @Nullable Customer[] nonNullArrayWithNullableElements();

    Customer @Nullable [] nullableArrayWithNonNullElements();

    @Nullable Customer @Nullable [] nullableArrayWithNullableElements();
}
```

Reading the type-use syntax of the example:

| Type | Array | Customer elements |
| --- | --- | --- |
| `Customer[]` | Non-null | Non-null |
| `@Nullable Customer[]` | Non-null | May be null |
| `Customer @Nullable []` | May be null | Non-null |
| `@Nullable Customer @Nullable []` | May be null | May be null |

An annotation placed before the Customer type applies to the element type; an annotation placed right before `[]` applies to that array level.

Do not take this syntax rule and apply it mechanically to a same-named declaration annotation from another library. Check exact imports and tooling. An annotation appearing before the return type name can carry a different meaning when designed for declarations rather than type use.

With multidimensional arrays, each array dimension is also a separate container. “Outer array non-null” does not guarantee every inner subarray or leaf element has a value.

### 5.2. Java Initializes Reference Arrays with Null Slots

```java
Customer[] slots = new Customer[3];
```

By Java semantics, the array is allocated with length 3, yet all three slots initially hold null. Ordinary type declarations do not populate Customers into those slots.

If using a nullness tool with a non-null element contract, the tool may flag improper initialization or usage. Annotations do not change how the JVM initializes arrays.

Distinguish:

```text
null                 : no array yet
new Customer[0]      : empty array exists
new Customer[3]      : array exists with 3 null slots at initialization
array of 3 Customers : array exists with 3 present objects
```

If an adapter allocates an array for an expected count, populates only two of the three slots, and returns the entire array, callers can receive a null element even though the query only produced valid entities.

### 5.3. Primitive Arrays and Wrapper Arrays Differ

```java
long[] primitiveIds = new long[3];
Long[] boxedIds = new Long[3];
```

- Elements of `primitiveIds` start as 0; primitive elements cannot be null.
- Elements of `boxedIds` start as null.
- Each array itself is still a reference and has its own nullability contract.

If iterating `Long[]` and automatically unboxing a null slot to `long`, the program can hit `NullPointerException`. Do not switch wrappers to primitives just to hide missing values if the domain needs to distinguish missing from 0.

## 6. Sources of Null in Repository Results

### 6.1. Queries Selecting a Nullable Field

Assume JPA entity `Customer` has `id`, `city`, and `phone`; phone is permitted to lack a value. The following query selects only phone:

```java
@Query("select c.phone from Customer c "
     + "where c.city = :city order by c.id")
List<String> findPhoneValuesByCity(@Param("city") String city);
```

This snippet is placed in an appropriate repository interface, using `java.util.List`, `org.springframework.data.jpa.repository.Query`, and `org.springframework.data.repository.query.Param`. The signature here omits type-use annotations; if the project uses a nullability default, express nullable elements appropriately.

Suppose the city has two customers—one with phone `"0901000001"`, the other with a null phone. The scalar list can be:

```text
["0901000001", null]
```

The list has two elements, corresponding to two matching rows. A null element here is data selected by the query, not a signal that the repository found no rows at all.

If no customers match, the multi-element result is an empty container per supported contracts. Do not fabricate a null element to stand in for “no rows”.

### 6.2. Query Expressions or Joins Producing Missing Values

A select expression, aggregate, or unmatched side of an outer join can produce null values. For instance, a scalar aggregate with no values to aggregate can produce one row containing null; a grouped query might produce zero group rows.

When selecting data from optional relationships, inspect whether the query returns the root entity, the joined entity, or a tuple/DTO. Neither generalize that all lists from repositories contain null elements nor claim they can never contain null.

### 6.3. Custom Implementations or Mapping Steps Adding Null

A fragment might add null as a placeholder, a mapper might return null, or an oversized array might leave empty slots. These sources live in application code, not guarantees of the query engine.

When results require non-null elements, trace the query, mapping, and container conversions. Checking only that a DB column is `NOT NULL` is insufficient to rule out nulls introduced in later steps.

## 7. Container Conversions Can Preserve or Introduce Null Elements

### 7.1. Copying Does Not Mean Sanitizing Elements

The following example creates a new list while keeping null intact:

```java
List<String> source = Arrays.asList("0901000001", null);
List<String> copy = new ArrayList<>(source);
```

This snippet uses the corresponding types in `java.util`. The two lists have separate backing structures, yet the second element of both remains null. This is container copying, not data validation.

Wrapping or copying operations also do not check entity properties automatically. A Customer with a null phone still passes through a step requiring non-null Customer elements.

### 7.2. ToArray with an Oversized Array Has Slots Outside Query Data

```java
List<String> names = Arrays.asList("An", "Binh");

String[] buffer = new String[5];
String[] oversized = names.toArray(buffer);
```

`buffer` is large enough so it can be reused as the result array. With the initialization in this example, the contents are:

```text
["An", "Binh", null, null, null]
```

The source collection has only two non-null elements. The resulting array still has length 5. Per the `toArray(T[])` contract, when the target array is larger than the element count, the slot immediately following the collection's data is set to null; the remaining slots in this example are also null due to buffer initialization.

Do not read the full length 5 and conclude the repository returned five rows with three missing. The trailing three positions do not correspond to query records.

To obtain an array sized to match the result, use:

```java
String[] exact = names.toArray(new String[0]);
```

In this example, `exact` has length 2. However, if the source collection contains null elements, this conversion still preserves those null elements; exact sizing does not mean elements were validated as non-null.

### 7.3. Growing an Array Can Append Null Slots

```java
String[] original = { "An", "Binh" };
String[] expanded = Arrays.copyOf(original, 4);
```

`expanded` contains the two original values and two trailing null slots. This is standard allocation and copying behavior for reference arrays, not a change in semantics of the two source elements.

If an API needs to distinguish buffer capacity from valid element count, pass the valid count explicitly or return a structure containing only valid data. Do not treat an oversized array as if every slot were a result.

### 7.4. Ability to Hold Null Is Independent of Mutability

The following JDK utility examples fit the Java 17 or later baseline of this illustration:

| Creation or conversion | Handling of null elements | Contract to remember |
| --- | --- | --- |
| `new ArrayList<>(source)` | Preserves existing nulls | Creates a mutable container; does not sanitize data |
| `Arrays.asList(array)` | Preserves nulls in array | Fixed-size list backed by the source array |
| `Collections.unmodifiableList(source)` | Does not strip existing nulls | Blocks mutations through the wrapper; does not validate data or decouple from source |
| `List.of(...)` | Rejects null elements | Creates a structurally unmodifiable list |
| `List.copyOf(source)` | Rejects null elements | Structurally unmodifiable result; does not deeply check entity fields |
| `source.toArray(new T[0])` with matching concrete type | Preserves existing nulls | Pattern for creating a right-sized array, not validation |
| `Arrays.copyOf(array, largerLength)` on reference array | Can append trailing nulls | New size may exceed original data element count |

The symbol `T` in the array-conversion row represents a concrete type; in Java you cannot directly write `new T[0]` with an ordinary type parameter. The concrete example above uses `new String[0]`.

An unmodifiable list can still contain null if its construction permits it. It can also contain mutable objects. Do not equate container read-onlyness with non-nullness or deep immutability.

## 8. Using a DTO to Preserve Row Presence While Allowing Nullable Properties

If a scalar query can yield null yet callers need to know whom the null belongs to, keep the identifier in the result.

Example DTO using Java 17 or later:

```java
package com.example.customer;

public record CustomerPhone(Long customerId, String phone) {
}
```

In this example, `phone`'s contract is nullable. If the package enforces a non-null default, apply a compatible nullable annotation on that component.

A JPA query can be declared as:

```java
@Query("select new com.example.customer.CustomerPhone(c.id, c.phone) "
     + "from Customer c where c.city = :city order by c.id")
List<CustomerPhone> findCustomerPhonesByCity(@Param("city") String city);
```

Illustrative result:

```text
[
  CustomerPhone(customerId=1, phone="0901000001"),
  CustomerPhone(customerId=2, phone=null)
]
```

Two DTO elements are present, each with an identifier. Callers can handle it explicitly:

```java
for (CustomerPhone row : rows) {
    if (row.phone() == null) {
        showMissingPhone(row.customerId());
    } else {
        showPhone(row.customerId(), row.phone());
    }
}
```

This loop relies on a non-null DTO element contract; the phone property is checked separately. If a custom implementation returns null in place of a DTO, that is a separate violation, not a valid way to express a missing phone value.

A projection can also express optional properties if supported by the module. Whether choosing a DTO or a projection, the goal is preserving the right result unit and row identity when they matter to callers.

## 9. Do Not Filter Nulls Before Defining the Contract

A common NPE quick-fix is:

```java
List<Customer> cleaned = results.stream()
        .filter(Objects::nonNull)
        .collect(Collectors.toList());
```

This snippet uses `java.util.Objects` and `java.util.stream.Collectors`. It drops null elements. It does not explain why nulls appeared or prove that dropping them is correct.

Distinguish three situations:

1. **Null is valid data from a scalar query.** Filtering drops rows being represented.
2. **Null is a placeholder tied to an input position.** Filtering shifts positional pairing.
3. **Null violates a non-null element contract.** Filtering can hide mapping bugs or custom implementation bugs.

Filter only when the contract genuinely asks for “only populated values”. If that is a query requirement, express the appropriate condition in the query itself, such as selecting non-null phone values in JPA.

If you need the list of customers regardless of whether they have a phone, keep a DTO with a nullable property. Do not drop an entire row just because one field lacks a value.

### 9.1. Counts and Metadata Can Become Wrong

For example, a query returns 20 rows including 2 null scalar values. Filtering after the query leaves 18 values. That result no longer matches the count semantics of the 20 source rows.

If page contents were limited before filtering, the page can end up short on elements and total counts will no longer share the same unit as displayed items. You must decide whether the filter is a query condition, a presentation rule, or a contract-violation check.

### 9.2. Do Not Automatically Collapse Null into Default Values

Turning every null element into an empty string or 0 preserves container size yet can destroy semantics. A valid 0 value differs from a value with no data yet.

If an API needs a “missing” state, use a DTO or an explicit state model. Do not pick default values solely to avoid an NPE inside a loop.

## 10. Runtime Checking at Boundaries That Need Protection

If the contract requires both the container and every element to be non-null, the application can validate at the boundary receiving data from a custom implementation or adapter.

The following plain-Java helper does not depend on any nullability annotation library:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class RequiredElements {
    private RequiredElements() {
    }

    public static <T> List<T> copyOf(Collection<? extends T> source) {
        Objects.requireNonNull(source, "source");

        List<T> copy = new ArrayList<>(source.size());
        int index = 0;
        for (T element : source) {
            if (element == null) {
                throw new IllegalArgumentException(
                        "Null element at index " + index);
            }
            copy.add(element);
            index++;
        }
        return Collections.unmodifiableList(copy);
    }
}
```

This method:

- Rejects a null container.
- Rejects null elements with the position encountered during iteration.
- Accepts an empty collection.
- Produces a result container whose structure cannot be modified via the returned list.
- Keeps object references without deeply validating or copying their fields.

Assume the source is not mutated concurrently while copying. For collections without business ordering, the index in the message serves only to diagnose that traversal pass.

If you only need to reject nulls and your platform supports it, `List.copyOf` can satisfy many cases without a custom helper. The helper illustrates that element checking is concrete behavior, separate from declaring annotations.

Do not apply this check to a scalar query with valid null elements and treat it as a data error. Choose the right contract first. If you need to preserve rows while forbidding null elements, a DTO is usually better suited than a nullable scalar.

For arrays, the same principle applies: check the reference itself and each slot in the valid data range. If an array is over-allocated, identify the valid range first; checking the entire buffer can confuse unused capacity with result elements.

## 11. Input Collections Also Have Element Contracts

Element nullability does not appear only on return values. A method accepting a collection must define whether the collection is permitted to contain null.

For Spring Data CRUD operations such as `findAllById` or `saveAll`, the contract forbids a null input iterable or null elements within it.

Example violating input preconditions:

```java
Iterable<Long> ids = Arrays.asList(1L, null, 3L);
repository.findAllById(ids);
```

Making `ids` non-null does not make the null element valid. Applications should not expect repositories to silently ignore it.

Similarly, an entity with a null phone differs from a null entity element in `saveAll` input:

```text
[ Customer(id=1, phone=null) ] -> element is present; whether field is valid depends on model
[ null ]                     -> entity itself is missing, violates element contract
```

### 11.1. Nonexistent Ids Do Not Create Null Placeholders in CRUD Results

`findAllById` can return fewer entities than requested ids when some ids do not exist. Do not expect a null slot at each missing position or assume result order always matches input order.

If an application API needs per-id responses, match by identifier and represent not-found separately. Do not inject nulls into repository results and forget to document a nullable-element contract at the application layer.

### 11.2. Early Checks Do Not Replace Data Store Contracts

Input validation gives clearer error reports, yet it does not prove the entire write operation is atomic or all business constraints hold. Transactions, mapping, and data constraints still have their own roles.

Conversely, a column's `NOT NULL` constraint only governs values stored in that column. It does not validate that an incoming Java collection contains no null elements before application code touches each element.

## 12. Process for Designing an Explicit Result Type

You can follow this sequence for each query method or fragment:

1. **Identify the result unit:** entity, scalar value, tuple, DTO, or aggregate group.
2. **Choose no-row semantics:** use an empty container per multi-element contracts; do not invent placeholders.
3. **Specify container nullable vs. non-null:** read alongside repository contracts and the project's annotation mechanism.
4. **Specify elements nullable vs. non-null:** keep separate from nullability of fields inside elements.
5. **Audit sources of null:** nullable columns, outer joins, aggregates, converters, custom implementations, or partially filled arrays.
6. **Choose matching type expressions:** use type-use annotations where supported; do not confuse declaration annotations with element annotations.
7. **Choose runtime behavior:** keep valid nulls, return a DTO, reject contract violations, or filter intentionally.
8. **Review container conversions:** copying, creating unmodifiable lists, and converting to arrays can have different null policies.
9. **Verify counts, ordering, and pagination:** dropping elements must not break result contracts.
10. **Identify verification methods:** static analysis and runtime verification must target the exact promised properties.

A concise contract can be written like this:

> The method returns a non-null list. Each element is a non-null DTO containing customerId. The phone property is permitted to be null. When no rows match, an empty list is returned. No null element is added to represent a customer without a phone.

This description is far clearer than merely writing “the method does not return null”.

## 13. Cases to Verify in a Real Project

| Data or operation | What to protect |
| --- | --- |
| Null container | Accepted or rejected matching the container contract |
| Empty list | Not misinterpreted as an error or a null row |
| List with one null element | Not confused with an empty list |
| List of DTOs with null phone | Keeps identifier and handles missing property separately |
| Empty array | Length 0, no elements to inspect |
| `new Customer[2]` | Recognized as two null slots, not two Customers |
| Converting list to larger target array | Trailing slots not counted as query rows |
| `Arrays.copyOf` increasing length | Recognizes nulls added by buffer expansion |
| `List.copyOf` encountering a null element | Understands why it fails; not confused with a DB error |
| Input collection containing a null id | Detects element contract violation |
| Valid id that does not exist | Does not assume placeholder results or matching input ordering |
| Filtering nulls after pagination | Does not keep semantically wrong total metadata |

If the project uses a nullness checker, include verification that the configuration actually analyzes the chosen annotations. Importing annotations in source code does not prove tools check generic elements or arrays.

If you need to protect query mapping, verify against an appropriate real data store module. A mock always returning `List.of(customer)` cannot prove nullable scalar queries, outer joins, or custom converters do not produce nulls.

Verification tests should focus on observable contracts: empty container, element presence, property values, size, and violation behavior. Avoid depending on whichever concrete runtime collection class a particular run happens to return.

## 14. Self-Assessment Scenarios

### A. Method Marked Non-Null, Yet Still Hits NPE

A query selecting phone returns a non-null list. Callers iterate and call `phone.trim()` on each element, then hit an NPE when one customer lacks a phone.

Point out which contract layer was left unexpressed. Propose how to use a nullable element type or a DTO with an identifier and the corresponding handling rule.

### B. Array Has Null Slots Even Though DB Has No Nulls

An adapter takes two valid Customers, copies them into a new array of length 5, and returns the entire array. Callers encounter three null elements.

Explain the source of the nulls, distinguish data element count from capacity, and state how to return an appropriately sized array.

### C. Unmodifiable List Still Contains Null Elements

A team wraps results with `Collections.unmodifiableList` and assumes all null-element checks can now be dropped.

Distinguish container read-onlyness, element nullability, and object field nullability. Name which operations actually reject nulls if the contract forbids them.

### D. Changing Annotation Position on an Array

In a JSpecify null-marked scope, two signatures use `@Nullable Customer[]` and `Customer @Nullable []`.

Explain the difference between nullable elements and a nullable array. Explain why you must not copy this conclusion to a same-named annotation from a library with different targets.

### E. Filtering Nulls Corrupts Reports

A scalar query returns 20 rows with 2 null values. The service layer filters them out while still displaying totals and row counts as before.

Identify the result unit that changed, the impact on metadata, and how to design the query or DTO if all rows must be retained.

### F. Null in an Id List

Input to `findAllById` contains a null element. The author assumes that because the input is an iterable, the framework should skip invalid elements.

Distinguish container type from element preconditions of the CRUD contract. Propose where to validate and how to handle nonexistent ids separately without implicit null placeholders.