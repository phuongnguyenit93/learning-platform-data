# PropertyPath and Accessing Nested Properties

A method such as `findByCustomerAddressZipCode(...)` contains no SQL, yet it still describes a traversal path in the domain model. Spring Data must determine whether that name refers to a direct property `customerAddressZipCode`, or the property chain `customer.address.zipCode`.

`PropertyPath` is an abstraction in Spring Data Commons that represents and resolves property paths based on Java types. Understanding this mechanism helps you write unambiguous derived queries, diagnose method-name errors, and avoid confusing domain structure with how data is stored in each store.

After this lesson, you should be able to:

- Read a method name and identify the property path the parser will choose.
- Explain the direct-property precedence rule and CamelCase splitting.
- Use `_` to explicitly mark nested property boundaries.
- Distinguish Java property names, storage column/field names, and path chains.
- Recognize limits when traversing associations, collections, or maps.
- Investigate path errors without assuming every store shares the same execution capabilities.

## 1. Where Does PropertyPath Fit in Derived Queries?

Spring Data Commons provides components supporting repository method name parsing. You can picture the derivation process as follows:

```text
findByCustomerAddressZipCodeAndStatus
             ↓
Split the subject and condition parts of the method
             ↓
Condition parts: CustomerAddressZipCode, Status
             ↓
Resolve PropertyPath based on domain types
             ↓
customer.address.zipCode, status
             ↓
Store module builds and executes the corresponding query
```

`PartTree` and related components recognize the method name structure, condition parts, operators, and sort order. `PropertyPath` focuses on the question: **on which Java types and through which segments can this property path be resolved?**

These are two separate tasks:

- `CustomerAddressZipCode` describes the property path.
- Suffixes such as `IsNull`, `Containing`, `GreaterThan` describe the condition operator, if supported by the module.

Do not pass the whole string `findByCustomerEmail` into `PropertyPath.from(...)` expecting it to recognize the entire derived query syntax. That API takes the path portion, such as `customerEmail` or `customer.email`.

### 1.1. Paths Are Based on Types, Not Current Data

The parser works with domain types and property information. It does not need to read a record to know whether `customer` has an `address` property.

Therefore:

- Having an order with `customer = null` does not make the path name invalid.
- Having no data in the database does not prevent the parser from catching an invalid property name.
- A path that is valid in Java does not guarantee the store supports executing that query.
- A Java property that exists yet is not part of the store's queryable mapping can still cause an error at a later stage.

## 2. Domain Model Used in This Lesson

The classes below describe type structure for learning how paths are resolved. Getters, constructors, identifier annotations, and per-store mappings are omitted; this is not yet a complete persistence application.

```java
import java.util.List;

class PurchaseOrder {
    Long id;
    String status;
    Customer customer;
    List<OrderLine> lines;
}

class Customer {
    String email;
    Address address;
}

class Address {
    String city;
    String zipCode;
}

class OrderLine {
    Product product;
    int quantity;
}

class Product {
    String sku;
}
```

Some valid paths in this model:

| Root Type | Path | Terminal Value Type |
|---|---|---|
| `PurchaseOrder` | `status` | `String` |
| `PurchaseOrder` | `customer.email` | `String` |
| `PurchaseOrder` | `customer.address.city` | `String` |
| `PurchaseOrder` | `customer.address.zipCode` | `String` |
| `PurchaseOrder` | `lines.product.sku` | `String`, after traversing the collection element |

The following paths do not exist in the model:

- `customer.zipCode`: `Customer` has no `zipCode` property.
- `customer.address.postalCode`: the actual property is `zipCode`.
- `customer.address.zip.code`: `zipCode` is a single property, not `zip` containing `code`.
- `lines.sku`: `OrderLine` has no `sku`; you must go through `product`.

### 2.1. Java Properties Are Not Column Names

Suppose a relational store saves the postal code in column `zip_code`, or MongoDB saves it in a custom-named field. A derived query still starts from the domain property name `zipCode`, and then the store module applies the mapping.

```text
Method name:   CustomerAddressZipCode
                     ↓
Domain path:   customer.address.zipCode
                     ↓
Store mapping
                     ↓
Table/column name, document field, or corresponding storage structure
```

Do not change it to `findByCustomerAddressZip_code` just because the column is named `zip_code`. The `_` character in path resolution has a dedicated role, not database snake_case syntax.

In stores that support persistence via getters, fields, or constructors, how persistent properties are identified also depends on module metadata. Do not interpret "property" as meaning every Java field is guaranteed to be queryable.

## 3. CamelCase Resolution Rules

### 3.1. Prefer Matching the Full Property Name

For a segment like `AddressZipCode`, the parser first tries to find a property matching the entire segment on the current type, following Java property naming conventions.

If a direct property `addressZipCode` exists, the parser prefers that property. It does not choose `address.zipCode` simply because the author might think it makes more sense.

This is why an existing valid method name can take on a different meaning after a new property is added to the domain model.

### 3.2. If No Match, Try Splitting from Right to Left

Suppose `Person` only has `address`, and `Address` has `zipCode`. For `AddressZipCode`, you can picture the steps as:

```text
1. Try direct property: addressZipCode
   → not found

2. Split: AddressZip | Code
   → try property addressZip on Person
   → not found

3. Split: Address | ZipCode
   → found address on Person
   → continue resolving ZipCode on type Address
   → found zipCode
```

The result is `address.zipCode`.

The principle is to try a longer head segment before moving the split point leftward. The parser does not merely break the name into single words and recombine them arbitrarily. In the example, `zipCode` remains a single property.

### 3.3. Repeat on the Type of the Found Property

For `CustomerAddressZipCode` on `PurchaseOrder`, resolution continues across each type:

```text
PurchaseOrder
  └─ customer : Customer
       └─ address : Address
            └─ zipCode : String
```

If at any step a required property is not found on the type being examined, the path is invalid. An error message may mention `String` instead of `PurchaseOrder` because the parser followed a branch where an intermediate type was `String`.

This rule relies on type structure, not guessing based on the business meaning of words like `Customer`, `Address`, or `Code`.

## 4. Two Common Kinds of Ambiguity

### 4.1. Direct Property Colliding with the Intended Path

Consider another type:

```java
class DeliveryContact {
    String addressZipCode;
    Address address;
}
```

Both of the following paths exist:

- `addressZipCode`: a direct property.
- `address.zipCode`: a nested property.

The name `findByAddressZipCode(...)` prioritizes the direct property `addressZipCode`. If the target is `address.zipCode`, the boundary must be made explicit:

```java
findByAddress_ZipCode(...)
```

This also matters during refactoring. Initially only `address.zipCode` exists, so `findByAddressZipCode` resolves along the nested path. Later, an `addressZipCode` field is added to the root type: the exact same method name can resolve to the direct property without any syntax error.

A test that only verifies the repository starts up will not catch this semantic shift.

### 4.2. A Longer Intermediate Branch Leading to a Dead End

Consider the following type, which lacks a direct `addressZipCode` property:

```java
class Recipient {
    String addressZip;
    Address address;
}
```

For `AddressZipCode`, the parser may select the head `addressZip` before `address`. Then it looks for `code` on the `String` type of `addressZip`, and fails to find it.

```text
Recipient
  ├─ addressZip : String
  │     └─ code ?       ← chosen branch leads to an error
  │
  └─ address : Address
        └─ zipCode     ← path the author actually wanted
```

Do not rely on an assumption that the parser will try every split and pick whichever end result makes the most business sense. Once a prefix resolves and the continuation fails, the path can be rejected on that branch.

The clear solution remains `Address_ZipCode`.

| Model on Root Type | Name Without Boundary | Consequence | Explicit Nested Path Form |
|---|---|---|---|
| Only `address` containing `zipCode` | `AddressZipCode` | Can resolve to `address.zipCode` | `Address_ZipCode` |
| Both `addressZipCode` and `address` | `AddressZipCode` | Picks direct property | `Address_ZipCode` |
| `addressZip` of type `String` and `address` | `AddressZipCode` | Can fail looking up `code` on `String` | `Address_ZipCode` |

## 5. Using Underscores to Explicitly Mark Boundaries

In derived queries, `_` can mark the transition point to the next property:

```java
findByCustomer_Address_ZipCode(...)
```

The intended path is:

```text
customer.address.zipCode
```

The underscore here is an instruction for the parser; it does not mean the classes must contain a field named `customer_address_zipCode`.

### 5.1. Choosing the Right Boundaries

```java
// With the basic model, all three may resolve to the intended path:
findByCustomerAddressZipCode(...)
findByCustomer_AddressZipCode(...)
findByCustomer_Address_ZipCode(...)
```

However, the degree of explicit boundary specification differs:

- The first form leaves all resolution to the parser.
- The second form fixes the boundary after `customer`, while still resolving `AddressZipCode` on `Customer` automatically.
- The third form explicitly marks both key boundaries.

If `Customer` also has `addressZipCode` or `addressZip`, splitting only after `Customer` does not resolve the inner ambiguity.

Do not split into `Customer_Address_Zip_Code` if the model has a `zipCode` property. That spelling asks for `Address` to have a `zip` property, whose type then has a `code` property.

### 5.2. Use Intentionally

It is not mandatory to add `_` to every method. For short, unambiguous paths, CamelCase is usually readable enough. Use explicit boundaries when:

- A direct property or prefix introduces ambiguity.
- Long compound names make the domain structure hard for readers to see.
- You want to lock in intent on a path prone to changing meaning if a new property is added.

A method that remains long and hard to understand even after adding `_` may be expressing too many conditions. In that case, consider a query-building mechanism or repository fragment instead of continuing to lengthen the method name.

## 6. Inspecting Directly with the PropertyPath API

API in Spring Data Commons:

```java
import org.springframework.data.mapping.PropertyPath;

PropertyPath path = PropertyPath.from(
    "customerAddressZipCode",
    PurchaseOrder.class
);

System.out.println(path.toDotPath());
// customer.address.zipCode

System.out.println(path.getSegment());
// customer

System.out.println(path.next().getSegment());
// address
```

A path has multiple segments. The first object represents the `customer` segment; calling `next()` moves to `address`. When writing general traversal code, check `hasNext()` before calling `next()`.

You can pass a path already separated by dots:

```java
PropertyPath explicit = PropertyPath.from(
    "customer.address.zipCode",
    PurchaseOrder.class
);

System.out.println(explicit.toDotPath());
// customer.address.zipCode
```

Or use underscores to specify boundaries:

```java
PropertyPath explicitBoundary = PropertyPath.from(
    "customer_address_zipCode",
    PurchaseOrder.class
);

System.out.println(explicitBoundary.toDotPath());
// customer.address.zipCode
```

In the last example, `zipCode` remains one segment. `customer_address_zip_code` has a different meaning because it introduces an extra boundary between `zip` and `code`.

These snippets demonstrate type resolution. They do not send queries to a database, verify indexes, or confirm the store's join capabilities.

### 6.1. Do Not Pass Column Names to the API Treating It as Storage Metadata

`PropertyPath.from("zip_code", Address.class)` is not a request to "find the property mapped to column `zip_code`." According to the delimiter rules, it will try to interpret segments `zip` and `code`.

To know which column or field a Java property is stored as, you need the mapping metadata of the corresponding module. `PropertyPath` does not replace per-store persistent metadata.

## 7. Naming Conventions and Edge Cases

### 7.1. CamelCase Is the Easiest Default to Control

For new application code, names like `customer`, `zipCode`, and `orderNumber` keep derived queries readable. Avoid using snake_case for Java property names merely to match column names. Place storage mappings where mappings belong.

Because `_` has meaning to the parser, you cannot assume it is always treated as an ordinary character inside a property name.

### 7.2. Properties Starting with an Underscore

A property might genuinely be named `_name`. When referencing it, the leading `_` belonging to the name must be preserved.

For a path from `user` to `_name`, the form `user__name` expresses the boundary plus the leading underscore of the name:

```text
user__name
    ↓
user._name
```

This is a special case to distinguish from `user_name`, which represents `user.name`. It is not a general escape rule for placing underscores arbitrarily inside any property name.

### 7.3. All-Uppercase Properties

A property actually named `USER` can be referenced using that exact name. The path `USER_name` can represent `USER.name` if the type of `USER` has a `name` property.

Do not arbitrarily change uppercase to lowercase: `USER` and `user` could be two distinct properties.

### 7.4. Properties Whose Second Letter Is Uppercase

Consider the model:

```java
class CodeHolder {
    String qCode;
    CodeValue q;
}

class CodeValue {
    String code;
}
```

The name segment `QCode` can resolve to the direct property `qCode`. It does not necessarily mean `q.code`.

To choose the nested path, use `Q_Code`.

| Name Segment | Resolution Intent |
|---|---|
| `QCode` | Direct property `qCode` when present |
| `Q_Code` | `q.code` |
| `USER_name` | `USER.name` with root property named `USER` |
| `user__name` | `user._name` |
| `user_name` | `user.name` |

Edge-case names should be examined against your project's exact model and version. Do not apply a mechanical case conversion rule in place of property resolution rules.

## 8. Writing Repository Methods with Nested Paths

The methods below illustrate names and parameter ordering. Actually creating the repository requires a store module that supports the operators and paths used, along with complete mappings.

```java
import java.util.List;

import org.springframework.data.repository.Repository;

interface OrderLookupRepository
        extends Repository<PurchaseOrder, Long> {

    List<PurchaseOrder> findByCustomer_Email(String email);

    List<PurchaseOrder> findByCustomer_Address_ZipCodeAndStatus(
        String zipCode,
        String status
    );

    List<PurchaseOrder> findByCustomer_Address_ZipCodeStartingWith(
        String prefix
    );

    boolean existsByCustomer_Email(String email);
}
```

Analyzing each name:

| Method | Path | Operator or Role |
|---|---|---|
| `findByCustomer_Email` | `customer.email` | Equality condition |
| `findByCustomer_Address_ZipCodeAndStatus` | `customer.address.zipCode`, `status` | Two conditions joined by `And` |
| `findByCustomer_Address_ZipCodeStartingWith` | `customer.address.zipCode` | Starts-with operator, if supported by the store |
| `existsByCustomer_Email` | `customer.email` | Existence check |

Underscores only delimit properties; they do not add extra method parameters. The name `Customer_Address_ZipCode` has three segments, yet the equality condition still requires only a single postal code value.

Parameter order in the two-condition method follows the condition parts: `zipCode` first, `status` second. Swapping two arguments that share the `String` type can yield wrong results with no compiler error.

### 8.1. Operators and Paths Are Two Separate Layers

For the name:

```java
findByCustomer_Address_ZipCodeIsNull()
```

the path part is `customer.address.zipCode`; `IsNull` is the operator and takes no value argument.

For:

```java
findByCustomerIsNull()
```

the path is `customer`, not the postal code. The two methods describe different conditions even though both may relate to missing data.

Similarly, `IgnoreCase` is not a property segment. Whether string operators apply and how they execute depend on the module, data types, and store configuration.

### 8.2. Long Paths Do Not Automatically Mean Clearer Queries

The following name can become hard to maintain:

```java
findByCustomer_Address_ZipCodeAndCustomer_EmailAndStatus(...)
```

If conditions grow further and vary per request, consider an appropriate module API, such as `Specification` in JPA, `Criteria`/`Query` in MongoDB, or a repository fragment.

Query by Example is also not a default drop-in replacement for every path and logical expression; check store capabilities and matcher configuration. Choosing an abstraction should be based on the use case rather than merely method name length.

## 9. Paths in Sorting

### 9.1. Static Sorting in the Method Name

If supported by the module, an `OrderBy` section can be added:

```java
List<PurchaseOrder>
findByStatusOrderByCustomer_Address_ZipCodeAscIdAsc(String status);
```

Intent:

1. Filter by `status`.
2. Sort ascending by `customer.address.zipCode`.
3. Use `id` as the secondary order.

The `OrderBy` section does not add an extra argument for the postal code. `Customer_Address_ZipCode` in this position is a sort path, not a comparison condition.

A secondary sort key helps when multiple orders share the same postal code, especially during pagination. It does not solve every issue with data changing between reads.

### 9.2. Dynamic Sort Using String Paths

Another contract:

```java
import org.springframework.data.domain.Sort;

List<PurchaseOrder> findByStatus(String status, Sort sort);
```

In a module context supporting dotted domain paths, such as a suitable JPA query:

```java
Sort sort = Sort.by("customer.address.zipCode")
    .ascending()
    .and(Sort.by("id").ascending());

repository.findByStatus("PAID", sort);
```

Keep these distinctions in mind:

- In a Java method name, you cannot write dots between name segments; CamelCase or `_` marks boundaries.
- In string arguments to path-supporting APIs, dots usually represent the traversal path.
- Successfully constructing a `Sort` object does not prove the property exists or that the store can execute that sort. Validation may happen when the module processes the query.
- Do not replace domain property names with arbitrary column names.
- Sorting across collections may require special rules because a single root object has multiple child values.

If accepting a sort field from a request, map public choices like `postalCode` to an allowlisted internal path. This keeps the API stable when the domain structure evolves.

## 10. Traversing Collections: Element Type and Result Semantics

With the model:

```text
PurchaseOrder.lines : List<OrderLine>
OrderLine.product   : Product
Product.sku         : String
```

the path:

```text
lines.product.sku
```

traverses through the element type `OrderLine`, rather than looking for `product` on the `List` collection class.

A method name expressing this intent:

```java
List<PurchaseOrder> findByLines_Product_Sku(String sku);
```

However, you must verify whether the module supports that query and what access mechanism it translates to.

### 10.1. No General Syntax for Picking the nth Element

Do not assume that `Lines0ProductSku` selects the first element, or that `LinesSize` always queries collection size. Those words or numbers must be understood by the parser and module through a supported mechanism; they do not automatically become Java element access.

### 10.2. Multiple Conditions on a Collection Need Same-Element Awareness

Suppose an order has two lines:

| Line | SKU | Quantity |
|---|---|---:|
| 1 | `A` | 1 |
| 2 | `B` | 10 |

Requirement: there is a line with SKU `A` and quantity greater than 5.

The order above does not meet the requirement, because the line with SKU `A` only has quantity 1.

In MongoDB, a filter consisting of two independent dotted-field conditions on an array can be satisfied by two different elements:

```javascript
{
  "lines.product.sku": "A",
  "lines.quantity": { "$gt": 5 }
}
```

To express a same-element requirement, a structure like the following may be needed:

```javascript
{
  "lines": {
    "$elemMatch": {
      "product.sku": "A",
      "quantity": { "$gt": 5 }
    }
  }
}
```

The examples above describe MongoDB semantics, not a universal Commons translation rule. For relational stores, inspect aliases, joins, and generated conditions; for Elasticsearch, distinguish `object` vs. `nested` mappings and their corresponding query types.

The name `findByLines_Product_SkuAndLines_QuantityGreaterThan(...)` by itself is not a portable guarantee that every store binds both conditions to the exact same element. If the use case requires that guarantee, verify the actual query and use a store-specific mechanism when needed.

### 10.3. One Root Object Can Correspond to Multiple Result Rows

When a relational store query traverses a collection, a join can produce multiple rows for the same root object. Check how the module handles results, counting, and pagination.

Adding `Distinct` should not be an automatic reflex. Determine whether you want to deduplicate root objects or child values, and verify what distinct/count means in the actual query.

## 11. Null in Intermediate Properties

A valid path like `customer.address.zipCode` does not imply every record has all three levels of data populated.

You may encounter:

| Data State | Meaning |
|---|---|
| No `customer` | Missing top-level object/association |
| Has `customer`, no `address` | Missing intermediate value |
| Has `address`, `zipCode = null` | Terminal value is null |
| Has address and postal code | Enough data to compare values |

Do not explain the query as a simple piece of Java calling chained getters and throwing `NullPointerException`. The module translates the path into a store query; joins, missing fields, and nulls follow their own rules.

Also do not assume `findByCustomer_Address_ZipCodeIsNull()` is equivalent to every case of "missing customer, missing address, or missing zipCode." You must check the mapping and actual query:

- Relational stores also depend on join structure and how null values are represented.
- MongoDB distinguishes a missing field from an existing field holding `null` in relevant operators.
- A field inside an external reference does not necessarily have the same access behavior as embedded data.

If business logic needs to separate these cases, express the conditions explicitly and test each case.

## 12. A Valid Path Is Not Enough for Store Execution

| Context | What to Check Beyond PropertyPath |
|---|---|
| JPA | Persistent properties, embedded/association, joins, result types, and fetch plan |
| MongoDB | Embedded data vs. reference, mapped field names, array conditions |
| JDBC/R2DBC | Aggregate mapping and module query capabilities; do not assume automatic JPA-style joins |
| Cassandra | Columns/UDTs and key model; Java paths do not create relational joins |
| Neo4j | Node/relationship mapping and path derivation capabilities |
| Elasticsearch | Document mapping, `object`/`nested`, query types, and sorting approach |

### 12.1. Filtering Through an Association Does Not Mean Fetching the Whole Association

In JPA, a condition traversing `customer.address.zipCode` does not mean the repository applies `JOIN FETCH` or always initializes the entire related graph. How associations are loaded also depends on mapping, entity graphs, and the query used.

Thus, a filtering method name is not proof that the N+1 problem has been solved.

### 12.2. References Do Not Automatically Become Portable Joins

A document holding a reference to a customer document is not the same as embedding the entire customer. Do not infer from the Java path `customer.address.zipCode` that the module automatically loads the referenced document to filter like a SQL join.

Similarly, a Java class containing another object does not guarantee a corresponding storage layout or an appropriate index exists.

### 12.3. Maps Are Not a Shared Dynamic-Key Namespace

For `Map<String, String> attributes`, there is no general contract that `findByAttributesPriority(...)` interprets `Priority` as the map key `"priority"`.

Data-driven map keys differ from properties declared on a Java type. If you need to query dynamic keys, choose an API and syntax supported by the store, along with a policy restricting queryable fields.

## 13. Diagnosing PropertyReferenceException

When a segment cannot be resolved, you may encounter `PropertyReferenceException` or a query/repository creation error wrapping it.

Key details typically include:

- The property name that could not be found.
- The Java type on which the parser was looking for that property.
- The portion of the path already resolved before the error.
- The relevant repository method, in the outer error layer.

With the `Recipient.addressZip` (`String`) example, diagnostic details might show:

```text
Property not found: code
Type being examined: String
Path traversed so far: Recipient.addressZip
```

Do not immediately conclude that the database is missing a `code` column. This is first and foremost a Java property resolution error. Check why the parser entered `addressZip`, then try marking the explicit boundary `Address_ZipCode`.

### 13.1. Inspection Sequence

1. Identify the root domain type of the repository, including when the interface inherits through generics.
2. Separate the path portion from `findBy`, operators, `And`/`Or`, and `OrderBy`.
3. Check whether a direct property matches the entire name segment.
4. Check for longer prefixes the parser might select.
5. Step through each property's type in order; for collections, inspect the element type.
6. Try marking boundaries with `_` or inspecting `PropertyPath.from(...).toDotPath()`.
7. Once the path is right, proceed to check mapping and module execution capabilities.

Do not rename columns or stored data merely to work around a misnamed domain property.

### 13.2. Distinguishing Error Layers

| Symptom | Layer to Inspect First | Example |
|---|---|---|
| Property not found on a Java type | Path resolution | `postalCode` while the class only has `zipCode` |
| Looking up `code` on `String` | Chosen parser branch | Entered `addressZip` instead of `address` |
| Path is valid yet module cannot build query | Mapping and store capability | Unsupported traversal across reference |
| Query runs yet root records repeat | Collection/join semantics | One order has multiple matching child lines |
| Query runs yet data is missing | Mapping and conditions | Missing field, null, or mismatched value type |
| Results returned yet too many queries run | Fetch plan and data usage | Filtering across an association does not fix N+1 |

Depending on the module and repository initialization mode, errors may appear at bootstrap or when the method is invoked. Do not use the timing of the error alone as the sole basis for classifying its cause.

## 14. Refactoring the Domain While Preserving Query Intent

A derived query is a contract tied to names and domain structure. Model changes require reviewing:

- Derived methods referencing a renamed property.
- Path strings in `Sort`, matchers, or query APIs.
- Compound names that could become ambiguous when a new property is added.
- Mapping and store capabilities after converting a value into an embedded object, association, or reference.
- Whether projections and return types depend on the old structure.

For example, renaming `Address.zipCode` to `Address.postalCode` does not automatically update `findByCustomer_Address_ZipCode`. An IDE may help partially, but you should not assume all path strings and method names have been refactored correctly.

Conversely, adding `PurchaseOrder.customerAddressZipCode` can leave `findByCustomerAddressZipCode` valid while silently changing its meaning. An explicit name like `findByCustomer_Address_ZipCode` helps preserve the intended boundary.

When verifying in a real project, distinguish:

- **Resolution check:** which property chain the path resolves to.
- **Store behavior check:** what data is selected and how associations/collections/nulls are handled.
- **Access requirements check:** ordering, pagination, indexes, and amount of data loaded.

You cannot infer the actual query structure solely by looking at a `toDotPath()` string.

## 15. Applied Exercises

### Exercise 1: Identify Property Segments Correctly

Using the lesson's base model, resolve:

```java
findByCustomerAddressZipCode(...)
findByCustomer_Address_ZipCode(...)
findByCustomer_Address_Zip_Code(...)
```

**Solution Hint:**

- The first two names can resolve to `customer.address.zipCode` in the current model.
- The third name asks for `Address.zip.code`, which does not match the model.
- Underscores do not merely make names easier to read; they change the boundaries the parser uses.

### Exercise 2: Find the Cause of an Error on String

Given:

```java
class Recipient {
    String addressZip;
    Address address;
}
```

The name `findByAddressZipCode(...)` fails with an error about property `code` on `String`. Why, and how do you fix it?

**Solution Hint:** The parser can select the prefix `addressZip` before `address`, then look for `code` on the chosen prefix's type. Use `findByAddress_ZipCode(...)` to express `address.zipCode` explicitly; do not fix it by adding a `code` column to the database.

### Exercise 3: Refactor Without Errors That Changes Meaning

Initially `PurchaseOrder` only has `customer.address.zipCode`. Later, this is added:

```java
String customerAddressZipCode;
```

Is `findByCustomerAddressZipCode(...)` guaranteed to keep filtering on the customer's address?

**Solution Hint:** No. The new direct property can take precedence. If the intent is the path through the customer, use `findByCustomer_Address_ZipCode(...)` and verify results with data where the two values differ.

### Exercise 4: Column Name vs. Property Name

Suppose `Address.zipCode` is mapped to column `zip_code`. Should you write `ZipCode` or `Zip_Code` in the method name path?

**Solution Hint:** Use `ZipCode` for the Java property `zipCode`. `Zip_Code` is only valid when the domain actually has `zip` containing `code`. Storage mapping handles translating property names to column names.

### Exercise 5: Identify What PropertyPath Does Not Guarantee

The path `lines.product.sku` resolves successfully. Can you conclude that the query will produce no duplicate rows, uses an index, and is supported by every store?

**Solution Hint:** No. Resolution only confirms the type traversal path. Execution capability, collection semantics, indexing, distinctness, and pagination belong to the module and actual storage model.

## 16. Key Takeaways

- `PropertyPath` resolves property paths based on domain types; it does not resolve column names.
- The parser prioritizes direct properties, then tries CamelCase splits from right to left.
- A longer prefix can lead to an invalid branch; do not assume the parser tries every possibility.
- Underscores `_` mark boundaries explicitly, such as `Customer_Address_ZipCode`; do not split `ZipCode` into `Zip_Code` unless the domain has that structure.
- Collections are traversed via their element type, while "same-element" semantics and deduplication depend on the store.
- A valid path does not guarantee identical join behavior, fetch graphs, indexing, or null handling across modules.
- When the domain changes, review both method names and path strings to preserve query intent.
