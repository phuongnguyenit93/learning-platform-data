# PropertyPath vs. PersistentPropertyPath

## 1. Two Perspectives on the Same Path

In the **Mapping Metadata** chapter of the **SPRING_DATA_COMMONS** module, an important question is: when referring to the path `address.city`, are we describing the structure of the Java class or the property structure managed by the persistence system?

Spring Data Commons has two related abstractions that do not replace one another:

- `PropertyPath` describes and resolves a property path based on Java type information.
- `PersistentPropertyPath<P>` represents a chain of `PersistentProperty` instances resolved through the metadata of a `MappingContext`.

For example, a property can exist in the Java class yet be marked not to be persisted. `PropertyPath` may still find that property, while the store's persistence metadata can exclude it. Conversely, to know the field name mapped to a document, having only the Java property name is not enough.

This lesson focuses on choosing the right abstraction when working with repositories, derived queries, pagination, sorting, and metadata. The MongoDB examples below only illustrate one way a store uses metadata; do not generalize them into mandatory behavior for all Spring Data modules.

## 2. Starting from the Java Model

Consider a simple model:

```java
import java.util.List;

class Customer {

    String id;
    Address address;
    List<Order> orders;
}

class Address {

    String city;
    String postalCode;
}

class Order {

    String code;
}
```

Valid property paths on this model include:

| Path | Meaning on the Java Model |
| --- | --- |
| `id` | Direct property of `Customer` |
| `address.city` | `city` property of the `Address` object |
| `address.postalCode` | `postalCode` property of `Address` |
| `orders.code` | `code` property on the element type `Order` |

The path `orders.code` describes a type relationship. It does not specify which element in the list, does not select a specific order, and does not determine the database query operator.

To know whether a path is valid under the store's mapping, persistence metadata is also required. That is the boundary between the two abstractions.

## 3. PropertyPath: Resolving Paths from Type Information

### 3.1. What Does PropertyPath Hold?

`org.springframework.data.mapping.PropertyPath` represents a chain of path segments. Each segment is tied to a property and the type information needed to continue traversing.

The basic inputs are:

1. A path expression.
2. The root type to start resolution from.

Example:

```java
import org.springframework.data.mapping.PropertyPath;

PropertyPath path =
        PropertyPath.from("address.city", Customer.class);

String normalized = path.toDotPath();
String firstSegment = path.getSegment();
String leafSegment = path.getLeafProperty().getSegment();
boolean hasNext = path.hasNext();
```

With the given model:

```text
normalized   = address.city
firstSegment = address
leafSegment  = city
hasNext      = true
```

`getSegment()` returns the name of the current segment. It does not return the entire path.

`getLeafProperty()` returns the final segment as a `PropertyPath`; the method name does not mean the result is a `PersistentProperty`.

### 3.2. PropertyPath Does More Than Split Strings on Dots

The following operation merely creates two strings:

```java
String[] segments = "address.city".split("\\.");
```

Meanwhile, `PropertyPath.from(...)` also resolves each segment based on Java types. It needs to verify whether `Customer` has an `address` property, and whether that property's type has `city`.

If the path fails to find a matching property, resolution may throw `PropertyReferenceException`.

Therefore:

```java
PropertyPath.from("address.unknown", Customer.class);
```

does not merely construct a "path-like" string. It attempts to check the property relationship and fails because `Address` has no `unknown`.

However, resolving successfully on the Java model does not prove the path is persisted, allowed in queries, or permitted for sorting.

### 3.3. Dots, Camel Case, and Underscores

Beyond dotted expressions, `PropertyPath` supports resolution rules related to query method naming conventions.

For a simple model without ambiguous names:

```java
PropertyPath nested =
        PropertyPath.from("addressCity", Customer.class);

System.out.println(nested.toDotPath());
// address.city
```

But when the model has both a direct property and a nested property:

```java
class AmbiguousCustomer {

    String addressCity;
    Address address;
}
```

you must distinguish:

```java
PropertyPath direct =
        PropertyPath.from("addressCity", AmbiguousCustomer.class);

PropertyPath nested =
        PropertyPath.from("address_City", AmbiguousCustomer.class);

System.out.println(direct.toDotPath());
// addressCity

System.out.println(nested.toDotPath());
// address.city
```

The matching direct property takes precedence in this case. The underscore explicitly marks the point where traversal descends into the nested property.

In derived queries, this rule helps explain the difference between names like `findByAddressCity` and `findByAddress_City`. Property names that already contain underscores or special casing have additional resolution rules; do not build your own parser out of a few string-split calls.

When passing explicit paths into infrastructure code, the dotted form such as `address.city` usually makes intent clearer to read.

### 3.4. Collections and Type Information

`PropertyPath` can use element type information when traversing a collection:

```java
PropertyPath path =
        PropertyPath.from("orders.code", Customer.class);

boolean startsWithCollection = path.isCollection();
String leaf = path.getLeafProperty().getSegment();
```

In this example:

```text
startsWithCollection = true
leaf                 = code
```

`isCollection()` here refers to the current segment `orders`, not a global flag for every segment in the path.

Resolution depends on type information provided by the model. Declaring a collection as a raw type can lose the information needed to determine element properties.

`PropertyPath` does not inspect `Customer` objects currently in memory to find cities or order codes. It operates on type metadata, not by traversing runtime data of individual entities.

## 4. PersistentPropertyPath: Paths Through Persistence Metadata

### 4.1. A Chain of PersistentProperty Instances

`org.springframework.data.mapping.PersistentPropertyPath<P>` is the abstraction representing a path composed of `PersistentProperty` instances.

The type parameter has the form:

```java
P extends PersistentProperty<P>
```

Each element is the metadata of a property managed by the mapping context. Depending on the store, that metadata can provide additional details such as:

- Which entity the property belongs to.
- Whether the property is an ID or version.
- Whether the property is a collection or association.
- Corresponding annotations and mapping traits.
- Storage field name or supplementary information via store-specific APIs.

Not all specialized details reside in the generic `PersistentProperty` interface. For example, to read the MongoDB field name via a specialized API, you typically need the `MongoPersistentProperty` type.

### 4.2. Role of MappingContext

`MappingContext` manages `PersistentEntity` and `PersistentProperty` for the store's model.

Instead of constructing a list of names and treating it as a persistent path, we ask the context to resolve the path:

```java
import org.springframework.data.mapping.PersistentProperty;
import org.springframework.data.mapping.PersistentPropertyPath;
import org.springframework.data.mapping.context.MappingContext;

public final class PersistentPathResolver {

    private PersistentPathResolver() {
    }

    public static <P extends PersistentProperty<P>>
            PersistentPropertyPath<P> resolve(
                    MappingContext<?, P> context,
                    Class<?> rootType,
                    String dotPath) {

        return context.getPersistentPropertyPath(dotPath, rootType);
    }
}
```

Example input:

```text
rootType = Customer.class
dotPath  = address.city
```

The context checks each segment against the metadata it manages. If a property is not found or traversal cannot continue on the corresponding type, resolution fails.

The utility snippet above does not create or configure a mapping context itself. It accepts a context already configured appropriately for the application's store and model.

### 4.3. Reading a Resolved Path

After resolving successfully:

```java
PersistentPropertyPath<P> path =
        context.getPersistentPropertyPath("address.city", Customer.class);

P first = path.getBaseProperty();
P leaf = path.getLeafProperty();

String logicalPath = path.toDotPath();
String firstName = first.getName();
String leafName = leaf.getName();
```

The snippet sits within a generic context having `P extends PersistentProperty<P>`.

With the corresponding model:

```text
logicalPath = address.city
firstName   = address
leafName    = city
```

`PersistentPropertyPath.toDotPath()` uses logical property names. Do not assume the result is an SQL column name or a physical field path that has completed every store conversion step.

### 4.4. Having Metadata Does Not Guarantee a Valid Query

A valid persistent path confirms that the segments resolved through the corresponding metadata model. It does not yet confirm that:

- The store supports every comparison operator on that property.
- That path can be sorted efficiently.
- A join or collection condition already has the right semantics.
- The query has already performed parameter binding or value conversion.
- The actual schema is synchronized with the mapping model.

Metadata is an input to subsequent steps, not the final output of the entire query pipeline.

## 5. Side-by-Side Comparison Table

| Criterion | PropertyPath | PersistentPropertyPath |
| --- | --- | --- |
| Primary perspective | Property structure by Java types | Property structure by persistence metadata |
| Unit of the path | `PropertyPath` segments | `PersistentProperty` objects |
| Typical resolution input | Expression and root type | Path and store mapping context |
| Typical resolver | `PropertyPath.from(...)` | `MappingContext.getPersistentPropertyPath(...)` |
| Requires store mapping context | No | Yes in this usage flow |
| Knows store physical field names | Does not provide on its own | Accessible via specialized metadata |
| Can see properties excluded from persistence | May still resolve via Java types | Depends on metadata; excluded properties do not form a valid persistent path |
| Generates SQL or MongoDB queries on its own | No | No |
| Reads values from runtime entities on its own | No | No |
| Default `toDotPath()` format | Java property names | Logical property names from metadata |

Both abstractions can represent the string `address.city`, but identical strings do not mean identical information and guarantees.

## 6. MongoDB Example: Java Names Differ from Storage Names

### 6.1. Model with Aliases and a Transient Property

This example requires the corresponding Spring Data MongoDB dependencies. It uses MongoDB metadata for illustration, without adding a MongoDB requirement to every application using Commons.

Each public type is placed in its own Java file:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document("customers")
public class CustomerDocument {

    @Id
    String id;

    @Field("addr")
    AddressDocument address;

    @Transient
    String temporaryLabel;
}
```

```java
import org.springframework.data.mongodb.core.mapping.Field;

public class AddressDocument {

    @Field("town")
    String city;

    @Field("zip_code")
    String postalCode;
}
```

A corresponding document might look like:

```json
{
  "_id": "c-101",
  "addr": {
    "town": "Hue",
    "zip_code": "530000"
  }
}
```

In this example:

| Java Property | Storage Field |
| --- | --- |
| `address` | `addr` |
| `address.city` | `addr.town` |
| `address.postalCode` | `addr.zip_code` |
| `temporaryLabel` | Not persisted per declared mapping |

Values in the JSON only illustrate data structure.

### 6.2. PropertyPath Still Uses Java Names

```java
import org.springframework.data.mapping.PropertyPath;

PropertyPath javaPath =
        PropertyPath.from("address.city", CustomerDocument.class);

System.out.println(javaPath.toDotPath());
// address.city
```

`PropertyPath` does not turn `address` into `addr` or `city` into `town` just because `@Field` annotations exist.

Conversely, the following input uses storage names instead of Java names:

```java
PropertyPath.from("addr.town", CustomerDocument.class);
```

and will fail to find property `addr` in the declared Java model.

### 6.3. PersistentPropertyPath Enables Reading Mapping Metadata

Assuming `MongoMappingContext` below is the context configured by the application infrastructure for this model:

```java
import org.springframework.data.mapping.PersistentPropertyPath;
import org.springframework.data.mongodb.core.mapping.MongoMappingContext;
import org.springframework.data.mongodb.core.mapping.MongoPersistentProperty;

public class MongoPathExample {

    public void inspect(MongoMappingContext mappingContext) {

        PersistentPropertyPath<MongoPersistentProperty> path =
                mappingContext.getPersistentPropertyPath(
                        "address.city",
                        CustomerDocument.class);

        String logicalPath = path.toDotPath();
        String firstField = path.getBaseProperty().getFieldName();
        String leafField = path.getLeafProperty().getFieldName();

        System.out.println(logicalPath);
        System.out.println(firstField);
        System.out.println(leafField);
    }
}
```

Result matching the mapping in the example:

```text
address.city
addr
town
```

The input to `getPersistentPropertyPath` is still the logical property path. The difference is that the result holds metadata to access storage names.

### 6.4. Field Names Can Be Joined for Observation, Within Limits

For the exact simple embedded object case above, you can observe each segment's field name:

```java
import java.util.StringJoiner;
import org.springframework.data.mapping.PersistentPropertyPath;
import org.springframework.data.mongodb.core.mapping.MongoPersistentProperty;

public class EmbeddedFieldPathExample {

    public String inspectSimpleEmbeddedPath(
            PersistentPropertyPath<MongoPersistentProperty> path) {

        StringJoiner joined = new StringJoiner(".");

        for (MongoPersistentProperty property : path) {
            joined.add(property.getFieldName());
        }

        return joined.toString();
    }
}
```

For the example's `address.city` path, the result is `addr.town`.

This is a metadata illustration, not a general-purpose query translator. Real queries can involve IDs, associations/references, collections, maps, converters, or special field-naming rules. When building application queries, use the store's official query APIs and mapping mechanisms rather than replacing the entire mapper with string concatenation.

## 7. Transient Example: Valid in Java, Invalid for Persistence

In `CustomerDocument`, `temporaryLabel` is a real Java field:

```java
PropertyPath javaPath =
        PropertyPath.from("temporaryLabel", CustomerDocument.class);

System.out.println(javaPath.toDotPath());
// temporaryLabel
```

Java type resolution does not exclude this property under persistence rules.

However, when using the MongoDB mapping context from the example:

```java
mappingContext.getPersistentPropertyPath(
        "temporaryLabel",
        CustomerDocument.class);
```

the property has been excluded from persistent metadata by `@Transient`, so a valid persistent path cannot be formed.

From this follows a design principle: **a successful PropertyPath check is not enough to confirm a field can be used in a persistence query**.

The converse also needs to be understood properly: a successful persistent path resolution is not an access-control check. A persisted property might still not belong to the set of fields that the API allows users to filter or sort by.

## 8. Converting from PropertyPath to PersistentPropertyPath

The mapping context has an API to resolve a `PropertyPath` into a matching persistent path:

```java
import org.springframework.data.mapping.PropertyPath;
import org.springframework.data.mapping.PersistentPropertyPath;
import org.springframework.data.mongodb.core.mapping.MongoPersistentProperty;

PropertyPath javaPath =
        PropertyPath.from("address.city", CustomerDocument.class);

PersistentPropertyPath<MongoPersistentProperty> persistentPath =
        mappingContext.getPersistentPropertyPath(javaPath);
```

Conceptual flow:

```mermaid
flowchart TD
    A["Path expression and root type"] --> B["PropertyPath"]
    B --> C["Resolve via store MappingContext"]
    C --> D["PersistentPropertyPath"]
    D --> E["Per-property metadata"]
    E --> F["Store query builder or mapper"]
```

Understand this as a flow available when building infrastructure. Not every query module is forced through this exact sequence of classes; some stores have their own metamodel and query pipeline.

Conversion is also not guaranteed to succeed:

1. The path is valid in terms of Java types.
2. The mapping context begins checking against its metadata.
3. A segment may be transient, an unmanaged type, or unable to resolve further.
4. Creating the persistent path fails.

Therefore, the two checks should not be merged into an assumption that "if it parses, it can definitely be persisted."

## 9. Collections, Associations, and Limits to Understand

### 9.1. Collections Do Not Turn a Path into a Complete Query Expression

With `orders.code`, type information can tell us `orders` holds `Order` elements. Persistence metadata can additionally describe how that property is mapped.

Yet questions remain for the query layer:

- Does the condition mean at least one matching element exists, or all elements match?
- If there are two conditions, must they apply to the same element or can they apply to different elements?
- Is a join, element-match check, or store-specific operator needed?
- Will results multiply rows or need deduplication?

Neither `PropertyPath` nor `PersistentPropertyPath` fully answers these questions on its own.

### 9.2. Associations Are Not Equivalent to Embedded Objects

A reference relationship to another entity may be stored differently from an embedded object.

Therefore, do not assume every path `a.b` corresponds to a physical field `a.b`. The store's query builder or mapper also needs to consider relationship kind and corresponding query capabilities.

In JPA, traversing a property may involve association navigation or joins according to query semantics. In MongoDB, embedded fields and references do not share the same access mechanism solely because of a name string.

### 9.3. Property Paths Are Not JSONPath

The following strings belong to different expression languages:

```text
address.city
orders[0].code
$.orders[*].code
orders.$[item].code
```

This lesson uses property paths under the Java model and Spring Data metadata. Do not feed JSONPath syntax, array indices, or store positional operators directly into `PropertyPath` and expect identical semantics.

### 9.4. A Leaf Does Not Carry the Full Context

Taking only `getLeafProperty()` can lose information about preceding segments.

For example:

```text
billingAddress.city
shippingAddress.city
```

Both have a leaf named `city`, yet they are not the same path. When storing sort configurations, constructing error messages, or building cache keys for resolution, retain the root type and full path instead of keeping only the leaf name.

## 10. Relationship with Repositories and Derived Queries

Repository method names typically use domain property names:

```java
import java.util.List;
import org.springframework.data.repository.Repository;

public interface CustomerDocumentRepository
        extends Repository<CustomerDocument, String> {

    List<CustomerDocument> findByAddress_City(String city);
}
```

The method name expresses the traversal `address.city`. In the MongoDB example, the `@Field` annotation defines the storage name; the application does not rename the method to `findByAddr_Town` just because the document uses `addr.town`.

For a derived query to execute, multiple layers must coordinate:

1. Repository contract and domain type are identified.
2. Method name is parsed according to query derivation rules.
3. Property path is resolved.
4. Store determines operators and how to construct the query.
5. Parameter values are converted and bound to the query.
6. Store executes and converts the results.

`PropertyPath` is one part of property resolution. `PersistentPropertyPath` serves metadata work when the store's pipeline uses it. Neither abstraction alone guarantees the entire process succeeds.

Supported keywords, data types, and relationship limits must be checked per store. The fact that a path exists does not mean every form of derived query on that path is valid.

## 11. Relationship with Pagination, Sorting, Projection, and Auditing

### 11.1. Sort Uses Model Property Names When Passed Through Appropriate Repository APIs

Example:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by("address.city").ascending());
```

This snippet creates a pagination and sorting request using logical property names. It does not access the database itself.

How the path is validated and mapped at execution time depends on the store and the repository API invoked. Do not substitute storage names like `addr.town` everywhere just because you have inspected MongoDB metadata.

If the application has multiple APIs accepting sort arguments, clearly distinguish which API expects Java names and which expects query expressions or physical names. Parameter types both being `String` does not mean they belong to the same language.

### 11.2. Projection Is Not Just a Persistent Path

Projections can use property information and metadata to determine which data to read. However, result aliases, computed expressions, and DTO constructors have their own mechanisms.

A name used as a projection alias is not necessarily a property path on the entity. Conversely, a valid persistent path does not by itself produce every kind of projection.

### 11.3. Auditing Uses Metadata but Has Its Own Lifecycle

Property metadata can help identify auditing fields. Automatically populating created-by, created-at, or modified-at still requires configuration and the store's callbacks/listeners.

Creating a `PersistentPropertyPath` does not enable auditing or write values to entities. It remains a metadata description and resolution operation.

### 11.4. Query by Example Still Follows Store-Specific Rules

Query by Example relies on a probe, matchers, and the store's querying capabilities. Metadata recognizing a property does not automatically make all comparisons, collection conditions, or relationships supported in Query by Example.

In every case, separate three questions: whether the path exists, whether the path is persistent, and whether the query operation on the path is supported.

## 12. Handling User-Supplied Paths

Suppose an API allows sorting a customer list. You can design the external contract using an explicit set of keys:

| API Key | Internal Logical Path |
| --- | --- |
| `city` | `address.city` |
| `postalCode` | `address.postalCode` |

Appropriate processing flow:

1. Check whether the key belongs to the allowed API set.
2. Map the key to the logical path.
3. Use the sort/query API appropriate for the store.
4. Translate resolution errors into contract-compliant responses.

Do not simply call `PropertyPath.from(userInput, Entity.class)` and treat every resolvable path as permitted for use.

Using an external alias also decouples the API contract from renaming Java fields or storage names. However, API aliases, Java property names, and physical field names must be managed as three distinct naming layers.

For internal metadata administration tools, when you need to check whether a field is truly persistent, the mapping context provides better information than plain Java type resolution.

## 13. Diagnosing Common Errors

| Symptom | Possibility to Check | How to Handle |
| --- | --- | --- |
| Property `addr` not found | Passed MongoDB field name into Java name resolver | Use `address`; let mapping layer handle aliases |
| `addressCity` points to direct field | Model has ambiguous naming | Use dotted path or clarify boundary per API |
| PropertyPath succeeds but persistent path fails | Transient property or metadata does not support path | Check mapping context and annotations |
| Cannot continue traversing collection | Missing element type info or mapping limitation | Check generics and store model |
| Query wrong despite valid path | Operator, association, or collection semantics incorrect | Inspect the store's query pipeline |
| Storage names leaked into API | Confused Java names, API aliases, and physical names | Clarify input type expected by each API |
| Same leaf leads to wrong path | Kept only the final segment name | Preserve root type and all segments |

When catching errors, distinguish `PropertyPath` resolution errors from persistence metadata errors. For example, `PropertyReferenceException` relates to type-based property lookup; invalid paths in a mapping context may be reported via `InvalidPersistentPropertyPath` or a corresponding mapping exception.

Do not catch all mapping errors and return an empty result. "No matching data" and "invalid path" are two different states in the query contract.

## 14. How to Verify in a Real Project

When implementing metadata-based functionality, the following scenarios help verify the right boundaries:

| Scenario | Result to Verify |
| --- | --- |
| `address.city` on Java model | PropertyPath resolves segments accurately |
| Non-existent name | Resolver throws an error |
| Direct field `addressCity` exists | Resolution rules are not misunderstood |
| Path contains a transient property | Difference between Java type and persistence metadata is recognized |
| Field has a storage alias | Logical name and storage name keep their proper roles |
| Collection has explicit generics | Matching element type is resolved |
| Query on real store | Results match both mapping and query semantics |
| API accepts sort keys | Only keys in the contract are accepted |

Checking metadata can tell you whether an alias was recognized, but to confirm a query executes properly, test through the store's query infrastructure. An assertion that `toDotPath()` returns the right string cannot replace that.

The code snippets in this lesson are illustrative examples to apply in a project. They are not test execution reports or confirmation that a specific store configuration has been started.

## 15. Knowledge Self-Check

**When is PropertyPath enough?**

When analyzing or validating paths against the Java type model without yet needing store mapping information.

**When is PersistentPropertyPath needed?**

When working with properties recognized by a mapping context, such as reading ID metadata, associations, or store field information.

**Does PersistentPropertyPath.toDotPath() return physical names?**

By default it represents the path using logical property names. Storage names must be retrieved from corresponding metadata or through the store's official mapper.

**Can a transient field have a PropertyPath?**

Yes, if the Java type resolver finds that property. That does not prove the field belongs to persistent metadata.

**Does a path through a collection fully determine the query condition?**

No. The path determines traversal in terms of properties; operators, element scope, and query semantics are decided by the query layer.

**Do all stores use PersistentPropertyPath in every query?**

No. Modules may use their own metamodels and pipelines. Apply abstractions appropriate to the store's actual infrastructure.

**What should you remember when seeing the string address.city?**

First identify which contract it belongs to: a Java property name, a persistence metadata path, or an expression accepted by a specific query API. Only when the target layer is clear can you choose the right resolution and conversion approach.
