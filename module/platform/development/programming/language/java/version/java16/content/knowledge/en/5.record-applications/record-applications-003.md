# Designing Nested Records for Structured Data

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** Record Applications. Records were standardized in Java 16 and remain a fitting tool in modern Java. This lesson explains how to organize multi-layered data using nested records, from DTOs and API responses to data trees and projections, while keeping clear boundaries between data structure, immutability, and public contracts.

## Objectives

After this lesson, you will be able to:

- Distinguish **nested record declarations** from **a record containing another record** (composition).
- Choose where to declare child types: nested inside a record, top-level, or as a local record inside a method.
- Build multi-layered data structures where each layer enforces its own invariants.
- Design record lists and trees, handle mutable collections, and avoid overly deep nesting.
- Understand how record structure affects JSON/API contracts, reusability, and compatibility when contracts evolve.

## 1. Two Concepts to Distinguish

The phrase "nested record" can refer to two different things:

1. **Nested type declaration:** declaring a record inside the body of another class or record to scope the type name under the enclosing type.
2. **Nested data:** a record component whose type is another record, or a collection containing such records. This is *composition*.

These two techniques are often used together, though neither requires the other.

Example:

```java
record Address(String city, String postalCode) {}

record Customer(String id, Address address) {}
```

`Address` and `Customer` are two separate top-level records; `Customer`'s data is still structurally nested because its `address` component has type `Address`.

If `Address` belongs strictly to `Customer` and has no standalone meaning elsewhere, we can declare it inside:

```java
public record Customer(String id, Customer.Address address) {
    public record Address(String city, String postalCode) {}
}
```

The full type name is now `Customer.Address`. Both examples use composition; only the second has a nested record declaration.

**First decision:** is the child type a shared concept across many parts of the application? If yes, a top-level record is usually easier to reuse. If the child type is simply part of the enclosing type's contract, a nested record groups them cleanly and avoids polluting the namespace.

## 2. Rules for Nested Records in Java

A member record declared inside another class or record **is implicitly static**. You do not need to write the `static` keyword in the declaration. This has several important consequences:

- You can instantiate it via the enclosing type name, such as `new Customer.Address(...)`; no `Customer` instance is needed first.
- A nested record does not hold an implicit reference to an enclosing instance.
- A nested record cannot directly access instance fields of the enclosing object; it only uses data passed through components or parameters.
- A nested record can access `static` members of the enclosing type according to Java access rules, including `private` members when permitted.
- A nested record can have its own components, constructors, methods, and nested types just like a regular record.

Example:

```java
public record CustomerProfile(String customerId, CustomerProfile.Address address) {
    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value.strip();
    }

    public record Address(String city, String postalCode) {
        public Address {
            city = CustomerProfile.requireText(city, "city");
            postalCode = CustomerProfile.requireText(postalCode, "postalCode");
        }
    }
}
```

Instantiation:

```java
CustomerProfile.Address address =
        new CustomerProfile.Address("Ho Chi Minh City", "700000");

CustomerProfile profile =
        new CustomerProfile("CUS-100", address);
```

`Address` does not need a `CustomerProfile` instance to exist. This is a property of nested records being implicitly static, unlike a regular inner class that can be bound to an enclosing instance.

### 2.1. Nested Records Inside Generic Classes

Because a nested record is static, it cannot use type parameters of an enclosing instance. The following example is **invalid**:

```java
class Box<T> {
    // Invalid: nested records are static and cannot use Box<T>'s type parameter T.
    // record Snapshot(T value) {}
}
```

If the child type needs generics, declare its own type parameter on the record:

```java
class Box<T> {
    record Snapshot<U>(U value) {}

    Snapshot<T> snapshot(T value) {
        return new Snapshot<>(value);
    }
}
```

`Snapshot` has its own type parameter `U`. Instance methods of `Box<T>` can use `T` to construct `Snapshot<T>`, while the nested record itself does not depend on any `Box` instance.

### 2.2. Local Records Inside Methods

Java also allows declaring a record inside a block or method. A local record has local scope, making it useful for intermediate data types serving a single processing step.

The following example assumes `CustomerProfile` is declared as shown in the next section:

```java
import java.util.List;

public class CustomerReports {
    public static List<String> distinctRegions(
            List<CustomerProfile> customers) {

        record RegionKey(String city, String postalCode) {}

        return customers.stream()
                .map(customer -> new RegionKey(
                        customer.address().city(),
                        customer.address().postalCode()))
                .distinct()
                .map(key -> key.city() + " / " + key.postalCode())
                .toList();
    }
}
```

`RegionKey` exists only within the scope of the method. Local records are also implicitly static, so they cannot capture local variables or access the enclosing instance like a local inner class. Required data must be passed through the constructor. In this example, `distinct()` uses equality across both city and postal code to retain unique region pairs.

Use a local record when intermediate data has multiple components and requires value equality. If only a single variable or simple mapping is needed, there is no need to declare an extra type.

## 3. Designing Multi-Layered DTOs

An API often returns a composite object containing primary information, related details, and a list of items. Instead of packing every field into a flat record with long field names, model meaningful groups of data.

Example customer profile response:

This is a fuller version of `CustomerProfile`, replacing the shorter declaration in section 2 when practicing in a separate file:

```java
import java.util.List;
import java.util.Objects;

public record CustomerProfile(
        String customerId,
        CustomerProfile.Address address,
        List<CustomerProfile.Contact> contacts
) {
    public CustomerProfile {
        customerId = requireText(customerId, "customerId");
        Objects.requireNonNull(address, "address");
        contacts = List.copyOf(
                Objects.requireNonNull(contacts, "contacts"));
    }

    private static String requireText(String value, String field) {
        Objects.requireNonNull(value, field);
        String normalized = value.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return normalized;
    }

    public record Address(
            String street,
            String city,
            String postalCode
    ) {
        public Address {
            street = requireText(street, "street");
            city = requireText(city, "city");
            postalCode = requireText(postalCode, "postalCode");
        }
    }

    public record Contact(String type, String value) {
        public Contact {
            type = requireText(type, "type");
            value = requireText(value, "value");
        }
    }
}
```

Child types can be reused under the `CustomerProfile` namespace:

```java
CustomerProfile profile = new CustomerProfile(
        "CUS-100",
        new CustomerProfile.Address(
                "12 Nguyen Hue",
                "Ho Chi Minh City",
                "700000"),
        List.of(
                new CustomerProfile.Contact("EMAIL", "customer@example.com"),
                new CustomerProfile.Contact("PHONE", "+84000000000")
        )
);

System.out.println(profile.address().city());
System.out.println(profile.contacts().get(0).value());
```

The corresponding JSON structure looks like:

```json
{
  "customerId": "CUS-100",
  "address": {
    "street": "12 Nguyen Hue",
    "city": "Ho Chi Minh City",
    "postalCode": "700000"
  },
  "contacts": [
    {
      "type": "EMAIL",
      "value": "customer@example.com"
    },
    {
      "type": "PHONE",
      "value": "+84000000000"
    }
  ]
}
```

Each layer expresses a group of data with a clear name and responsibility. API consumers can read the nested structure without memorizing flat names such as `addressCity`, `addressPostalCode`, or `contact1Value`.

### 3.1. Separating Validation by Layer

In the example above:

- `CustomerProfile` validates the customer ID, requires an address, and copies the contacts list.
- `Address` validates the address components.
- `Contact` validates the contact type and value.

When `CustomerProfile` is constructed, the constructors of `Address` and `Contact` have already enforced their own invariants. The outer constructor still checks required components and collections. Avoid pulling all validation of child records into the parent constructor, as doing so couples the parent type to the internal details of each child type.

`List.copyOf` creates a list that cannot be modified via the returned reference and ignores subsequent changes to the source list. However, it is a **shallow copy**: if elements are mutable objects, their internal state can still change. This example is safer because `Contact` and `Address` contain only immutable `String`s.

### 3.2. Do Not Confuse Nested Data with an Arbitrary Wrapper Component

Component names should reflect a meaningful concept. For example:

- `address` is a group of address fields.
- `contacts` is a set of contact methods.
- `pagination` holds pagination metadata.
- `items` is the list of result elements.

If an outer record merely wraps a single list of child records and adds no extra meaning, consider whether the wrapper type is genuinely necessary or if the collection can be returned directly. Adding an outer wrapper is only helpful when it carries metadata, rules, or a distinct contract.

## 4. Modeling Record Lists and Trees

Records can be nested across multiple levels via components that are records or collections of records. This works well for hierarchical structures such as catalogs, menus, org charts, taxonomies, and document outlines.

### 4.1. Recursive Records for Data Trees

Category tree example:

```java
import java.util.List;
import java.util.Objects;

public record CategoryNode(
        String code,
        String name,
        List<CategoryNode> children
) {
    public CategoryNode {
        code = requireText(code, "code");
        name = requireText(name, "name");
        children = List.copyOf(
                Objects.requireNonNull(children, "children"));
    }

    private static String requireText(String value, String field) {
        Objects.requireNonNull(value, field);
        String normalized = value.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return normalized;
    }

    public boolean isLeaf() {
        return children.isEmpty();
    }
}
```

Building the tree:

```java
CategoryNode root = new CategoryNode(
        "ROOT",
        "Products",
        List.of(
                new CategoryNode(
                        "BOOKS",
                        "Books",
                        List.of(
                                new CategoryNode("JAVA", "Java Books", List.of()),
                                new CategoryNode("DB", "Database Books", List.of())
                        )
                ),
                new CategoryNode(
                        "DEVICES",
                        "Devices",
                        List.of()
                )
        )
);
```

Each node shares the same structure: code, name, and a list of child nodes. The `isLeaf()` method depends solely on components, so a record remains a good fit; there is no need for a mutable class just because the data is recursive.

### 4.2. Traversing the Tree Recursively

```java
public static void printTree(CategoryNode node, int depth) {
    System.out.println("  ".repeat(depth) + node.name());

    for (CategoryNode child : node.children()) {
        printTree(child, depth + 1);
    }
}
```

Calling `printTree(root, 0)` traverses from the root down through child nodes. The immutable structure ensures the tree cannot mutate unexpectedly during traversal. For very deep trees coming from untrusted input, consider enforcing a depth limit or using an iterative traversal algorithm to avoid stack overflow.

### 4.3. Additional Rules for Trees

`List.copyOf` prevents modifying child lists after node creation, but does not automatically enforce whole-tree invariants. Depending on the domain, additional checks may be needed:

- Must node codes be unique across the entire tree or only within each level?
- Can a node appear in multiple branches?
- Is there a maximum node count or depth limit?
- Must the structure be a strict tree or a graph with shared links?
- Do child nodes require a stable ordering?

If you need parent references, in-place node updates, or cyclic links between nodes, a pure recursive record model may no longer fit. In those cases, consider classes/entities managing identity and lifecycle, or modeling the graph using IDs and lookup tables. Avoid cramming every relationship into a deeply nested JSON tree.

## 5. Combining Generic Records and Metadata

Many API responses share the same outer envelope while carrying different payloads. Generic records let you reuse the envelope structure while preserving concrete element types.

```java
import java.util.List;
import java.util.Objects;

public record Page<T>(
        List<T> items,
        Page.Pagination pagination
) {
    public Page {
        items = List.copyOf(Objects.requireNonNull(items, "items"));
        Objects.requireNonNull(pagination, "pagination");
    }

    public record Pagination(
            int pageNumber,
            int pageSize,
            long totalElements
    ) {
        public Pagination {
            if (pageNumber < 0 || pageSize <= 0 || totalElements < 0) {
                throw new IllegalArgumentException("Invalid pagination");
            }
        }
    }
}
```

Using it with multiple payload types:

```java
Page<CustomerProfile> customerPage = new Page<>(
        List.of(profile),
        new Page.Pagination(0, 20, 1)
);

Page<CategoryNode> categoryPage = new Page<>(
        List.of(root),
        new Page.Pagination(0, 10, 1)
);
```

`Page<T>` keeps the common list and pagination layout. `Page.Pagination` is a nested record because it is metadata belonging to the page envelope and does not need a `Page` instance to exist.

One caveat: the `items` component only copies the list shallowly. If `T` is a mutable type, callers can still observe mutations inside the elements. When a page must act as an immutable snapshot, use immutable payloads or convert each element into a snapshot type.

## 6. Choosing Where to Declare Child Types

Not every child record should be placed inside a parent record. Choose based on usage scope and API meaning.

| Declaration style | When to use | Example |
|---|---|---|
| Public nested record | The child type is part of the parent's contract and rarely used standalone | `CustomerProfile.Address` |
| Top-level record | The child type is shared across multiple APIs, modules, or domain areas | `Address` used in profiles, orders, and shipping |
| Package-private nested record | The child type serves internal package needs and does not need to be public API | Internal projection types |
| Local record | Intermediate type meaningful only within a single method or block | `RegionKey` used when grouping data |

### 6.1. When Nested Records Clarify the API

Use `CustomerProfile.Address` when reading the type name immediately conveys ownership. Grouping also avoids cluttering the package with generic top-level names such as `Address`, `Metadata`, or `Item`.

### 6.2. When to Extract to a Top-Level Record

If `Address` is used in `CustomerProfile`, `ShippingRequest`, and `InvoiceResponse` with identical semantics, consider a shared top-level record. If each context has different meanings or rules, do not force them to share one type just because they happen to share a few fields.

Type reuse can couple APIs together. Changing a shared record affects multiple places; sometimes creating two structurally similar records with independent contracts is easier to maintain.

### 6.3. Keeping Structure Reasonably Shallow

Example of a clear structure:

```text
CustomerProfile
├── Address
└── Contacts
    ├── Contact
    └── Contact
```

If the data turns into multiple layers with meaningless wrapper names:

```text
Response
└── Data
    └── Payload
        └── Details
            └── Items
```

re-evaluate the wrapper layers. Each layer should represent a concept meaningful to API consumers or the business domain. Depth alone does not make a structure better; it can make data access and contract evolution harder.

## 7. Integrating JSON, APIs, and Persistence Layers

### 7.1. Recursive JSON Mapping

Modern JSON libraries with record support can map nested structures by instantiating outer and inner records through their constructors. However, the level of support depends on library version, configuration, property naming rules, and specific data types.

When integrating:

- Choose a library version with explicit record support.
- Test both deserialization and serialization for outer records, child records, and collections.
- Ensure JSON property names match component names, or declare explicit mappings where names differ.
- Verify handling of missing fields, `null` values, enums, date/time types, and numeric types.
- Place validation in constructors so invalid data cannot construct valid objects, while translating errors into appropriate API responses.

Do not assume every legacy framework supports records merely because the Java code compiles cleanly.

### 7.2. Nested Records Are Not Automatically Database Schemas

A DTO record containing nested records does not mean an ORM will automatically persist the entire structure into tables or embedded columns. Entities, embeddables, projections, and DTOs are distinct persistence concepts. Check the capabilities of your ORM version and define clear mapping boundaries.

Typically, records can be used to receive query results or construct responses, while managing entities with identity and lifecycle remains the responsibility of an appropriate persistence model.

### 7.3. Structural Changes Are Contract Changes

Adding, removing, renaming, or changing the type of a component can affect:

- Canonical constructor call sites.
- Code calling accessors.
- JSON mappings and API clients.
- Serialization/deserialization and stored data.
- Projections or repository mappings.

For public APIs, evaluate backward compatibility before making changes. If a group of fields changes on a different cadence, consider a separate child type or a new endpoint/version instead of repeatedly modifying the outer record. Avoid adding components solely to satisfy a single client if doing so makes the shared contract harder to understand.

## 8. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Nested record directly holds a mutable collection | Data can be mutated via external references | Use defensive copies; consider immutable elements |
| Validating only the outer record | Child records can exist with invalid data | Enforce invariants in each record's constructor |
| Nesting records too deeply | Hard to read, access, and version APIs | Name layers after domain concepts; extract shared types |
| Using a nested record for a cross-domain shared type | Domains become coupled to an enclosing API | Promote shared types to top-level when appropriate |
| Assuming a nested record needs an outer instance | Wrong instantiation syntax and lifecycle confusion | Use `Outer.Inner` because nested records are implicitly static |
| Treating nested records as ORM entities | Wrong expectations around mapping and lifecycle | Distinguish DTOs/projections from entities/embeddables |
| Assuming `List.copyOf` performs a deep copy | Mutable elements can still change | Use immutable element types or transform each element |
| Exposing unnecessary internal components | Hard to refactor structure without breaking API | Expose only components belonging to the contract |

## 9. Design Checklist

Before introducing a nested record structure into an application, check:

1. Does each layer represent a clearly named data concept?
2. Does the child type belong solely to the enclosing type, or does it need to be reused elsewhere?
3. Is the nested record used as an independent static type, without depending on an outer instance?
4. Does every record validate its own invariants?
5. Are collections defensively copied? Are their elements immutable?
6. If modeling a tree, have uniqueness, depth, node count, and parent/child rules been defined?
7. Do your actual JSON/persistence frameworks support the record structure being used?
8. Will changing a component alter the public API or break client compatibility?
9. Can an unnecessary wrapper layer be removed while preserving clear semantics?

## 10. Practice Exercises

**Exercise 1 — Profile DTO:** Design `EmployeeProfile` containing an employee ID, `PersonalInfo`, `DepartmentInfo`, and a list of `EmergencyContact`. Decide which types should be nested records and which should be top-level. Write compact constructors that validate required data and copy the list.

**Exercise 2 — Category tree:** Create `CategoryNode` with code, name, and a list of child nodes. Write recursive functions to count total nodes, compute maximum depth, and print the tree by level. Test with empty data, leaf nodes, and multi-level trees.

**Exercise 3 — Generic pagination:** Create `Page<T>` with an items list and nested `Pagination`. Test edge cases where page size is 0, page number is negative, and the input list is mutated after creating the `Page`.

**Exercise 4 — Local record:** Inside a reporting method, declare a local record as a grouping key by city and postal code. Use `distinct()` or `groupingBy()` to deduplicate and explain why component-based equality is helpful.

**Exercise 5 — JSON contract:** Serialize `CustomerProfile` to JSON and deserialize it back. Test missing fields, `null` for `address`, `contacts` containing a `null` element, and mismatched property names. Document how your chosen library reports errors.

---

**Remember:** Nested records help scope child types appropriately and describe multi-layered data via composition. Java 16 standardized nested and local records; they remain valuable in modern Java whenever each layer has a clear name, invariant, and role. Keep collections and elements safe, avoid meaningless deep nesting, and treat exposed components as part of your data contract.
